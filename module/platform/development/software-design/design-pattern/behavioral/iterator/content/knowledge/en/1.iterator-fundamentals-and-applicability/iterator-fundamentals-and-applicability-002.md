# Goal of Decoupling Element-Consuming Algorithms from Traversal Mechanisms

The **Iterator** design pattern belongs to the Behavioral Design Patterns group. The goal of the pattern is to provide a way to traverse elements sequentially without requiring element-consuming code to know how the data is stored. In Java, the two most common abstractions for achieving this goal are `Iterable<T>` and `Iterator<T>`; for lists, Java also provides `ListIterator<T>` for bidirectional traversal and element updates.

The core idea is to separate two responsibilities:

- **The client-side algorithm** decides what to do with each element, such as summing, filtering, printing a report, or checking a condition.
- **The iterator** decides how to retrieve the next element, such as incrementing an array index, following list links, traversing a tree in inorder, or reading data in batches.

When these two responsibilities are decoupled, the same algorithm can work with multiple data sources; at the same time, the storage structure can change without forcing business logic to rewrite its traversal code.

## 1. The Problem When the Algorithm Controls Traversal Directly

Suppose an application needs to count how many names are longer than five characters. If the algorithm takes a `List<String>` and accesses elements by index itself, it directly depends on the `List` API:

```java
static int countLongNames(List<String> names) {
    int count = 0;
    for (int index = 0; index < names.size(); index++) {
        if (names.get(index).length() > 5) {
            count++;
        }
    }
    return count;
}
```

This code works for a list, but cannot directly accept a `Set`, a custom tree data structure, or a data source that can only be read sequentially. If the data type changes, the client must change its access method. Repeating specialized loops also mixes business logic with storage details.

With Iterator, the algorithm only needs a source capable of providing elements sequentially:

```java
static int countLongNames(Iterable<String> names) {
    int count = 0;
    for (String name : names) {
        if (name.length() > 5) {
            count++;
        }
    }
    return count;
}
```

This method can accept an `ArrayList`, `LinkedList`, `HashSet`, or a custom class implementing `Iterable<String>`. The algorithm does not call `get(index)`, does not know whether the source uses an array or linked nodes, and does not manage a traversal pointer itself. A `for-each` loop over an `Iterable` object uses the `Iterator` protocol underneath.

That does not mean every source has the same ordering. `ArrayList` traverses in list element order, whereas `HashSet` does not guarantee traversal order. If the business result depends on order, the data source contract must explicitly state the order to be guaranteed.

## 2. Roles in the Iterator Pattern

The Iterator pattern typically has the following roles:

| Role | Responsibility | Common Manifestation in Java |
| --- | --- | --- |
| Aggregate | Provides an iterator to begin traversal | `Iterable<T>` |
| Concrete Aggregate | Stores data and creates an iterator suited to its structure | `ArrayList<T>`, `HashSet<T>`, or a custom class |
| Iterator | Defines the protocol for accessing the next element | `Iterator<T>` |
| Concrete Iterator | Maintains traversal state and knows how to retrieve the next element | The iterator returned by a collection |
| Client | Uses the iterator to process elements without depending on storage structure | A `for-each` loop or code calling `hasNext()`/`next()` |

The relationships between roles can be visualized as follows:

```mermaid
classDiagram
    class Client
    class Iterable
    class Iterator
    class Shelf
    class ShelfIterator
    Client --> Iterable : receives data source
    Iterable <|.. Shelf
    Iterator <|.. ShelfIterator
    Shelf --> ShelfIterator : creates iterator
```

`Iterable<T>` does not necessarily have to be a collection. It simply indicates that an object can provide an `Iterator<T>`. An iterator usually keeps its own state, such as the current position in an array or the current node in a tree. Therefore, two calls to `iterator()` typically produce two independent traversals.

## 3. Implementing `Iterable` and `Iterator` Yourself

The following example creates a `Shelf<T>` that stores elements in an `ArrayList<T>`. The class only exposes adding elements and traversal capability. `ShelfIterator` manages the current position, checks whether elements remain, and returns the next element.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class Shelf<T> implements Iterable<T> {
    private final List<T> items = new ArrayList<>();
    private int structuralVersion;

    public void add(T item) {
        items.add(Objects.requireNonNull(item, "item"));
        structuralVersion++;
    }

    public int size() {
        return items.size();
    }

    @Override
    public Iterator<T> iterator() {
        return new ShelfIterator();
    }

    private final class ShelfIterator implements Iterator<T> {
        private int cursor;
        private final int expectedVersion = structuralVersion;

        private void checkForComodification() {
            if (expectedVersion != structuralVersion) {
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
                throw new NoSuchElementException();
            }
            return items.get(cursor++);
        }

        @Override
        public void remove() {
            throw new UnsupportedOperationException(
                "Shelf does not support removal via iterator"
            );
        }
    }
}
```

A client can use `Shelf` without knowing it uses an `ArrayList` internally:

```java
Shelf<String> shelf = new Shelf<>();
shelf.add("An");
shelf.add("Binh Nguyen");
shelf.add("Chi");

int result = countLongNames(shelf);
System.out.println(result); // 1
```

In this example:

1. `Shelf<T>` plays the aggregate role and implements `Iterable<T>`.
2. Each time `iterator()` is called, `Shelf` creates a new `ShelfIterator`.
3. `ShelfIterator` maintains `cursor`, so it knows where the next element is located.
4. `hasNext()` indicates whether elements remain; `next()` returns the element and advances the pointer.
5. `next()` throws `NoSuchElementException` if the client calls it after elements are exhausted.
6. `remove()` is explicitly declared unsupported, so it throws `UnsupportedOperationException`.

`structuralVersion` is the structural version counter. The iterator records the version when created and compares it before each operation. If `add()` modifies the structure during traversal, the iterator detects the mismatch and throws `ConcurrentModificationException`. This is a fail-fast mechanism illustrating how to detect modifications outside the iterator; it is not a synchronization lock and does not make `Shelf` safe when multiple threads modify data concurrently.

## 4. Using Built-in Java Abstractions

### `Iterable<T>`

`Iterable<T>` declares the `iterator()` method. An object implementing this interface can be used in a `for-each` loop:

```java
for (String name : shelf) {
    System.out.println(name);
}
```

The client only needs to know that the source can provide an iterator. This is the appropriate abstraction when an algorithm only needs to traverse sequentially and process each element.

### `Iterator<T>`

Key operations of `Iterator<T>` include:

- `hasNext()`: checks whether there are elements left to read; this operation should not consume elements itself.
- `next()`: returns the next element and advances traversal state. If no elements remain, the method must throw `NoSuchElementException`.
- `remove()`: optionally removes the element just returned; an iterator that does not support removal can throw `UnsupportedOperationException`.
- `forEachRemaining(action)`: applies an action to the remaining elements, available since Java 8.

When explicit step-by-step control is needed, the client can use the protocol directly:

```java
Iterator<String> iterator = shelf.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
```

Do not call `next()` assuming an element is always available. Check `hasNext()` or handle `NoSuchElementException` according to the API contract.

### `ListIterator<T>`

`ListIterator<T>` is dedicated to `List<T>` and extends the capabilities of `Iterator<T>`. It supports forward traversal, backward traversal, and list updates through the iterator:

- `hasPrevious()` and `previous()` to traverse backward.
- `nextIndex()` and `previousIndex()` to inspect the next index in either direction.
- `add(element)` to insert at the cursor position.
- `set(element)` to replace the element just returned.
- `remove()` to remove the element just returned.

Example of removing empty names and normalizing names starting with lowercase `a`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;
import java.util.Locale;

List<String> names = new ArrayList<>(
    Arrays.asList("an", "", "Binh", "anh")
);

ListIterator<String> iterator = names.listIterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.trim().isEmpty()) {
        iterator.remove();
    } else if (name.startsWith("a")) {
        iterator.set(name.toUpperCase(Locale.ROOT));
    }
}

while (iterator.hasPrevious()) {
    System.out.println(iterator.previous());
}
```

`ListIterator` update operations are coordinated through the iterator itself, avoiding direct structural modification of the list while the iterator is active. `remove()` and `set()` are only valid after a call to `next()` or `previous()` returns an element; neither operation can be called repeatedly without moving the iterator first. `add()` inserts an element at the cursor position and changes which element will be returned on the next traversal step.

## 5. Modifying a Collection During Traversal

Structurally modifying a collection while an iterator is active can invalidate traversal state. With fail-fast collections like `ArrayList`, adding or removing directly on the collection during traversal usually leads to `ConcurrentModificationException` on a subsequent iterator operation.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
for (String name : names) {
    if (name.equals("Binh")) {
        names.remove(name); // May throw ConcurrentModificationException
    }
}
```

If removal during traversal is needed, use `Iterator.remove()` when the iterator supports it, `ListIterator.remove()` for lists, or `removeIf()` when the filter condition fits:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    if (iterator.next().isEmpty()) {
        iterator.remove();
    }
}
```

In the `Shelf` example above, `remove()` is intentionally unsupported, so the client must use an alternative API provided by the collection or redesign the contract if removal through the iterator is required.

`ConcurrentModificationException` is a signal for detecting usage errors, not a synchronization mechanism. Fail-fast behavior is only best-effort; a program must not rely on the exception definitely being thrown to guarantee correctness. Even if a collection has a fail-fast iterator, that does not mean the collection is safe for multiple threads.

## 6. Concurrent Traversal and Multiple Iterators

Two scenarios must be distinguished:

**Multiple independent traversals:** each call to `iterator()` typically creates an iterator object with its own cursor. Two iterators can start from the beginning and advance at different paces without sharing cursor state:

```java
Iterator<String> first = shelf.iterator();
Iterator<String> second = shelf.iterator();

System.out.println(first.next());  // An
System.out.println(first.next());  // Binh Nguyen
System.out.println(second.next()); // An
```

The two iterators still read the same underlying data source. If the source is modified, the collection's contract determines how the iterators react.

**Concurrent access by multiple threads:** Iterator does not automatically guarantee thread safety. If one thread modifies a collection while another traverses it, errors, inconsistent data, or exceptions may occur depending on the collection. Choose a policy based on requirements:

- If a consistent lock is required for the entire traversal, synchronize both traversal and update operations on the same lock. For `Collections.synchronizedList`, Java documentation requires synchronizing on the list itself throughout the loop.
- If traversing a snapshot taken at iterator creation time is acceptable, `CopyOnWriteArrayList` provides a snapshot-based iterator; in return, write operations incur array copying cost.
- If results reflecting state changing over time are acceptable, some concurrent collections such as `ConcurrentHashMap` provide weakly consistent iterators according to their own contract.

Do not choose a concurrent collection just to avoid exceptions. Determine upfront whether the client needs a snapshot, needs locking to observe a consistent state, or accepts observing data as it changes.

## 7. When Should Iterator Be Applied?

Iterator is suitable when:

- Multiple algorithms need to traverse the same data source, but each algorithm processes elements differently.
- You want to change the storage structure without modifying clients that use the traversal abstraction.
- You need to hide complex traversal logic such as traversing trees, graphs, paginated data, or sequential-only data sources.
- Multiple traversal policies are needed, such as ordered, reverse, or depth-first traversal, while clients continue using one clear protocol.

There is no need to create a custom iterator if standard collections already provide the exact behavior. For a simple loop over a `List`, `Set`, or standard collection, leverage `Iterable` and existing iterators. If the algorithm requires index-based random access or `Map`-specific operations, the `Iterable` abstraction may not suffice; use an API tailored to that requirement.

When designing a custom iterator, clearly document the traversal order, when the iterator starts observing data, how collection modifications are handled, element removal capability, behavior upon exhaustion, and thread-safety guarantees. These details form part of the contract that clients rely on.

## 8. Testing Edge Cases

A correct iterator needs to be tested on both normal flows and error-prone states:

| Case | Expected Result |
| --- | --- |
| Empty collection | `hasNext()` returns `false`; `next()` throws `NoSuchElementException` |
| Single element | Returns that element once, then `hasNext()` returns `false` |
| Calling `hasNext()` multiple times | Does not lose or consume elements |
| Calling `next()` after the last element | Throws `NoSuchElementException` |
| Creating two iterators | Each iterator has an independent cursor |
| Structural collection modification | Behavior matches contract; a fail-fast iterator may throw `ConcurrentModificationException` |
| Calling `remove()` when unsupported | Throws `UnsupportedOperationException` |
| `null` elements | Behavior matches the null policy documented by the collection |

For `Shelf<T>` above, JUnit 5 tests can be written as follows:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ShelfTest {
    @Test
    void emptyShelfHasNoNextElement() {
        Iterator<String> iterator = new Shelf<String>().iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotSkipAnElement() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("An");
        Iterator<String> iterator = shelf.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void iteratorsKeepIndependentCursors() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("An");
        shelf.add("Binh");
        Iterator<String> first = shelf.iterator();
        Iterator<String> second = shelf.iterator();

        assertEquals("An", first.next());
        assertEquals("Binh", first.next());
        assertEquals("An", second.next());
    }

    @Test
    void structuralChangeIsDetectedByAnExistingIterator() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("An");
        Iterator<String> iterator = shelf.iterator();
        shelf.add("Binh");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }
}
```

These tests verify the contract of the `Shelf` example: empty collection, end boundary, stability of `hasNext()`, independent state across iterators, and detection of structural modification. Additional tests can be added for `null` policy, `remove()`, and the standard collections that the actual algorithm will accept.

## Conclusion

Iterator separates element-processing logic from the logic of finding the next element. The client depends on a stable traversal protocol, while the collection is responsible for creating an iterator suited to its storage and contract. When applying the pattern, clearly define ordering, iterator state, collection modification handling, and concurrency policy so that this abstraction genuinely reduces coupling between algorithms and data structures.
