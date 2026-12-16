# Concepts of Collection, Iterator, Traversal Cursor, and Current Element

In the chapter **Fundamentals and Applicability of the Iterator Pattern** of module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, we explore how to traverse a collection sequentially without client code needing to know whether data is stored in an array, a linked list, or another structure. To understand that benefit, we first need to distinguish the collection, the iterator, the traversal cursor position, and the element that a traversal step has just returned.

## 1. A Collection Is Where Data to Traverse Resides

In the Iterator pattern, a **collection** (aggregate) is an object that manages a group of elements and provides a way to access them. A collection can store data using various structures:

- Arrays or array lists: elements are typically accessed by index.
- Linked lists: elements are connected via links between nodes.
- Duplicate-free sets: organization and traversal order depend on the set type.
- Specialized structures: trees, graphs, queues, query results, or paginated data.

Client code usually only needs to know how to request the next element and when traversal ends. It does not necessarily need to know whether the collection uses an array or linked list, or how that structure locates the next element.

In Java, `Collection<E>` represents many common collection types and extends `Iterable<E>`. `Iterable<E>` describes the capability to provide an iterator via the `iterator()` method. An object can implement `Iterable` without being a `Collection`; for example, an application-defined class representing a number sequence can allow traversal using `for-each`.

Not every traversable data source should be equated with `Collection`: Java arrays also work in a `for-each` loop, yet arrays themselves do not implement `Iterable`. `Map<K, V>` is also not a `Collection`; to traverse its data, we typically obtain `keySet()`, `values()`, or `entrySet()`.

## 2. An Iterator Is an Object Controlling a Traversal

An **iterator** is an object representing the state and operations of a single traversal over a collection. It hides the details of finding the next element behind a small, consistent interface. In Java, the `Iterator<E>` interface has two core operations:

- `hasNext()` indicates whether the traversal has a next element. This method does not retrieve an element and does not advance the cursor.
- `next()` returns the next element and then advances the traversal state past that element. If no elements remain, `next()` must throw `NoSuchElementException`.

`Iterator<E>` also declares `remove()`, an optional operation to remove the most recently returned element. Not every iterator supports removal; if unsupported, calling it can throw `UnsupportedOperationException`. The rules for using `remove()` are covered in the section on modifying collections.

An iterator typically holds a reference to the collection or data source, the traversal position, and sometimes auxiliary state such as the most recently returned element. These details belong to the concrete iterator; client code works only with the operations published by the interface.

### `Iterable` and `Iterator` Have Different Roles

| Component | Role | Question It Answers |
|---|---|---|
| Collection (aggregate) | Manages the elements | What data is being held? |
| `Iterable<E>` | Provides an iterator | How do you start a traversal? |
| `Iterator<E>` | Tracks and executes a traversal | Are there elements left, and what is the next element? |

Accordingly, `iterator()` creates or provides an iterator object, whereas `hasNext()` and `next()` are called on that iterator itself. A collection can provide multiple iterators so multiple traversals maintain separate state.

## 3. A Traversal Cursor Is a Position Between Elements

The **traversal cursor** represents the position from which the iterator will continue reading. A helpful mental model is to view the cursor as sitting **between elements**, rather than always pointing directly at an element. For the sequence `A`, `B`, `C`, the states can be illustrated as follows:

```text
Before first next():        ^ A   B   C
After next() returns A:       A   ^ B   C
After next() returns B:       A   B   ^ C
After next() returns C:       A   B   C   ^
```

The `^` symbol indicates the next position the iterator will read. Initially, it stands before the first element. Each successful `next()` call returns the element at that position and moves the cursor past the element just read. Once the cursor has passed the last element, `hasNext()` returns `false`.

This is a conceptual model, not a requirement that every iterator store an integer index. An array iterator can use an index; a linked list iterator can hold a reference to the next node; a tree iterator can use a stack to record the traversal path; a paginated data iterator can hold the next-page token.

## 4. The Current Element Is the Element Just Returned

In a forward traversal, the **current element** is usually understood as the element returned by the most recent `next()` call. This concept must be distinguished from the cursor position:

- Before the first `next()` call, no element has been returned yet.
- After `next()` returns `A`, `A` is the element just visited; the cursor is already positioned after `A`.
- After the following `next()` call, the element just visited becomes `B`; the cursor advances another position.
- `hasNext()` only checks whether continuation is possible and does not change the element just returned.

Java's `Iterator` interface **does not have a `current()` method** to re-query the current element. If the program needs to use that value after calling `next()`, it should store the returned value in a variable. Do not assume an iterator always stores an externally accessible `current` field.

For example, after `Integer value = iterator.next();`, the variable `value` holds the element just retrieved. The cursor inside the iterator has already moved to the next position; therefore, `value` and the cursor position are two distinct concepts.

## 5. Implementing a Simple Iterator in Java

The example below defines `IntSequence`, a small collection storing integers in an array. The class implements `Iterable<Integer>` and returns an iterator with a separate cursor for each traversal.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class IntSequence implements Iterable<Integer> {
    private final int[] values;

    IntSequence(int... values) {
        this.values = values.clone();
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int cursor = 0;

            @Override
            public boolean hasNext() {
                return cursor < values.length;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException("End of number sequence reached");
                }

                return values[cursor++];
            }
        };
    }
}
```

In this example:

1. `IntSequence` holds the data and implements `Iterable<Integer>` to provide traversal capability.
2. Each time `iterator()` is called, a new iterator object is created with `cursor = 0`.
3. `hasNext()` compares the cursor against the array length without mutating state.
4. `next()` checks whether data remains, retrieves the element at `cursor`, and then increments `cursor` by one.
5. Once exhausted, `next()` throws `NoSuchElementException` instead of returning a sentinel value like `null` or `0`.

We can use the iterator directly:

```java
IntSequence sequence = new IntSequence(10, 20, 30);
Iterator<Integer> iterator = sequence.iterator();

while (iterator.hasNext()) {
    Integer current = iterator.next();
    System.out.println(current);
}
```

Or use `for-each` since `IntSequence` implements `Iterable`:

```java
for (Integer value : sequence) {
    System.out.println(value);
}
```

Conceptually, the `for-each` loop obtains an iterator, checks `hasNext()`, and calls `next()` for each element. The loop author does not have to manually manage array indices or linked list nodes. This is the core benefit of the Iterator pattern: separating traversal logic from how data is organized.

## 6. A Collection Can Have Multiple Independent Iterators

Cursor state belongs to each individual iterator, not to a single global traversal position in the collection. For example:

```java
IntSequence sequence = new IntSequence(10, 20, 30);
Iterator<Integer> first = sequence.iterator();
Iterator<Integer> second = sequence.iterator();

System.out.println(first.next());  // 10
System.out.println(first.next());  // 20
System.out.println(second.next()); // 10
```

`first` has moved past two elements, while `second` is just starting. Using `first` does not automatically move `second`'s cursor. This enables two pieces of code to perform separate traversals over the same data source.

However, **independent traversal state does not mean independently copied data**. Two iterators may reference the same underlying collection. If the collection changes during traversal, what is observed depends on the contract of the iterator and that collection type.

## 7. `ListIterator` Extends the Cursor Model for Lists

The standard `Iterator` traverses in one direction. For `List`, Java also provides `ListIterator<E>`, enabling forward and backward movement. The cursor of `ListIterator` is likewise understood as a position between elements:

- `hasNext()` and `next()` check and retrieve elements in the forward direction.
- `hasPrevious()` and `previous()` check and retrieve elements in the backward direction.
- `nextIndex()` and `previousIndex()` report indices relative to the next movement.
- `set(value)` replaces the most recent element returned by `next()` or `previous()`.
- `add(value)` inserts an element at the cursor position.

Example:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi")
);

ListIterator<String> cursor = names.listIterator();
String current = cursor.next(); // "An", cursor sits between "An" and "Binh"
cursor.set(current.toUpperCase());
cursor.add("Bao");

System.out.println(names); // [AN, Bao, Binh, Chi]
```

`ListIterator` is useful when bidirectional traversal or updating a list right at the current traversal position is needed. It applies only to `List`; not every `Iterable` has an index concept or supports moving backward.

## 8. Relating Concepts to the Iterator Design Pattern

In design pattern descriptions, the roles are generally understood as follows:

| Role | Responsibility |
|---|---|
| Aggregate | Defines how to create an iterator for the collection. |
| Concrete Aggregate | Stores concrete data and creates an iterator suited to that structure. |
| Iterator | Publishes the traversal operations that client code needs to know. |
| Concrete Iterator | Manages the cursor, finds the next element, and handles the state of a traversal. |
| Client | Requests an iterator and uses the traversal interface without depending on internal storage structure. |

In Java, `Iterable` and `Iterator` are the standard interfaces commonly used to realize this idea. Even so, the Iterator design pattern is a broader architectural idea than these two interfaces: another system might use a custom traversal interface, an asynchronous iterator, or a paginated reader while preserving the same goal of separating traversal from storage.

This pattern is suitable when a data structure needs to provide a consistent traversal mechanism, when multiple traversal strategies are desired, or when internal structure must remain hidden. For simple data types that already have standard traversal mechanisms, prefer built-in interfaces rather than writing a custom iterator just to replicate similar functionality.

## 9. Modifying the Collection During Traversal

An iterator and its collection may both reference data that is changing. Therefore, it is necessary to understand the contract of the specific iterator type:

- For many iterators of common collections such as `ArrayList`, directly modifying the collection structure during traversal may cause a fail-fast iterator to throw `ConcurrentModificationException` when it detects modifications not made through the iterator.
- Fail-fast is a best-effort bug-detection mechanism; it is not a synchronization lock and does not guarantee catching every contention across threads.
- If the iterator supports `remove()`, use that operation to remove the element just returned by `next()`. According to the `Iterator` contract, `remove()` cannot be called before a successful `next()` or called twice for the same element; these invalid usages result in `IllegalStateException`.
- Some iterators do not support removal. Some concurrent collections have iterators with different contracts, such as weakly consistent iterators. Do not assume by default that every iterator is snapshot-based or fail-fast.

When multiple threads access and modify data concurrently, select a data structure and synchronization mechanism suited to the application's requirements. Simply creating two iterators does not make the underlying collection safe for concurrent access.

## 10. Edge Cases to Test

When implementing a custom iterator, test both data states and method-call sequences:

| Case | Expected Result |
|---|---|
| Empty collection | `hasNext()` returns `false` from the start. |
| Single-element collection | `next()` returns that element; the subsequent check returns `false`. |
| Multi-element collection | Each element is returned once in the order specified by the iterator. |
| Consecutive `hasNext()` calls | Does not advance the cursor. |
| Calling `next()` after elements are exhausted | Throws `NoSuchElementException`. |
| Creating two iterators from the same collection | Each iterator starts and advances its own state. |
| Calling `remove()` at the wrong time | If the operation is supported, contract violations must be reported via `IllegalStateException`. |
| Collection modified during traversal | Behavior must match the iterator type's contract; do not assume all iterators behave identically. |

Example testing the empty case and reading past the end using JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IntSequenceTest {
    @Test
    void emptySequenceHasNoNextElement() {
        Iterator<Integer> iterator = new IntSequence().iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nextReturnsEachElementAndThenEnds() {
        Iterator<Integer> iterator = new IntSequence(7, 9).iterator();

        assertEquals(Integer.valueOf(7), iterator.next());
        assertEquals(Integer.valueOf(9), iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

These tests verify that the iterator maintains the correct boundary between the last element and the finished state. When implementing iterators for more complex data structures, add tests for traversal order, cursor state when moving backward, supported update operations, and behavior when the data source changes.

## Key Takeaways

- The collection manages data; `Iterable` provides a way to create an iterator; `Iterator` controls a single traversal.
- The traversal cursor is the position to be read next. In a forward traversal model, `next()` returns the element at that position and advances the cursor.
- The current element, in the common sense, is the value most recently returned by `next()`. Java's `Iterator` does not provide a `current()` method.
- Each iterator holds independent traversal state, though multiple iterators can still access the same underlying collection.
- Always follow the contract of the specific iterator when traversing, removing, or modifying a collection.
