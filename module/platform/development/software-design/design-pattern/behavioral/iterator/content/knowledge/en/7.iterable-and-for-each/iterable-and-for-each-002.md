# Implementing Iterable<T> for a Custom Collection

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of `Iterable<T>` and the `iterator()` method in Java.
- Implement `Iterable<T>` for a custom collection without exposing its internal storage structure.
- Use the `for-each` loop, `Iterator`, and `Iterable.forEach()` properly.
- Design each `iterator()` call to create an independent traversal so the collection can be traversed again.
- Choose and document the policy when the collection is modified during traversal.
- Test empty collections, multiple traversals, independent iterators, and edge cases.

## From Iterator to Iterable

`Iterator<T>` represents a specific traversal. It holds the current state and provides operations such as `hasNext()` and `next()`. `Iterable<T>` represents an object that can provide that traversal.

In Java, the `Iterable<T>` interface has the core method:

```java
public interface Iterable<T> {
    Iterator<T> iterator();
}
```

This is a simplified form to clarify the contract; the standard interface also has default methods such as `forEach` and `spliterator`. A class implementing `Iterable<T>` promises that clients can request an `Iterator<T>` to traverse elements of type `T`.

The two roles should not be mixed:

- **Collection (`Iterable<T>`)** manages the data and creates iterators.
- **Iterator (`Iterator<T>`)** manages the state of a single traversal and returns each element.

The collection does not need to expose arrays, linked nodes, trees, or internal structures. Clients only need to know that the collection can provide an iterator.

```mermaid
classDiagram
    class Iterable~T~ {
        +iterator() Iterator~T~
    }
    class CustomCollection~T~ {
        -elements
        +add(T)
        +size() int
        +iterator() Iterator~T~
    }
    class Iterator~T~ {
        +hasNext() boolean
        +next() T
        +remove() void
    }
    class Client
    Iterable <|.. CustomCollection
    CustomCollection --> Iterator : creates
    Client --> Iterable : requests traversal
    Client --> Iterator : receives elements
```

In the diagram, `CustomCollection<T>` is the custom collection class. The `iterator()` method creates a concrete iterator. The client depends on the `Iterable<T>` or `Iterator<T>` interfaces, not on how `elements` is stored.

## Why Should a Collection Implement Iterable<T>?

If a class holds multi-element data but only provides `get(index)` and `size()` methods, clients must write index-based loops themselves:

```java
for (int i = 0; i < catalog.size(); i++) {
    Book book = catalog.get(i);
    display(book);
}
```

This code assumes the collection supports indexed access. It also forces clients to know how to manage the index and stopping condition. If the storage structure changes to a linked list or tree, the traversal approach may need to change.

When the class implements `Iterable<Book>`, clients can write:

```java
for (Book book : catalog) {
    display(book);
}
```

Key benefits:

- **Hides storage structure:** clients only use the traversal protocol.
- **Reuses Java syntax:** supports `for-each`, `Iterable.forEach()`, and APIs accepting `Iterable`.
- **Separates traversal state:** each iterator has its own cursor.
- **Easy to change implementation:** the collection can switch from an array to a list or another structure without clients rewriting loops.
- **Improves composability:** the object can be passed to methods accepting `Iterable<T>` for sequential processing.

If only traversal capability is needed, implementing `Iterable<T>` is sufficient. If the class needs to provide the full collection contract such as `add`, `remove`, `contains`, `size`, and other operations, it can implement `Collection<T>` or extend `AbstractCollection<T>`. `AbstractCollection` already implements many operations based on `iterator()` and `size()`, reducing boilerplate code.

## How Does the for-each Loop Work?

With an object implementing `Iterable<T>`, the enhanced `for-each` loop uses the iterator provided by the object. Example:

```java
for (String title : catalog) {
    System.out.println(title);
}
```

Semantically, the compiler translates the loop above into an equivalent form:

```java
for (Iterator<String> iterator = catalog.iterator(); iterator.hasNext();) {
    String title = iterator.next();
    System.out.println(title);
}
```

This is an equivalent representation to understand control flow, not a mandatory character-by-character source translation. The key point is that `iterator()` is called to start the traversal, `hasNext()` checks if elements remain, and `next()` retrieves the next element.

The `for-each` loop on Java arrays is handled separately by index; it does not require arrays to implement `Iterable`. For regular objects, the expression after `:` must be a compatible `Iterable`.

`break` and `continue` statements still work just like in a normal loop:

```java
for (Book book : catalog) {
    if (book.isArchived()) {
        continue;
    }
    if (book.title().equals("Kết thúc")) {
        break;
    }
    display(book);
}
```

When the loop terminates early, the current iterator is not automatically reset to the beginning. To traverse again, the client starts a new loop and the collection needs to provide a new iterator.

## Implementing Iterable<T> for a Custom Collection

The following example builds `Catalog<T>` to store items in insertion order. The class uses `ArrayList<T>` as its internal storage structure, but clients only see `Iterable<T>` and the catalog's public operations.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Catalog<T> implements Iterable<T> {
    private final List<T> elements = new ArrayList<>();
    private int modCount;

    public void add(T element) {
        elements.add(element);
        modCount++;
    }

    public int size() {
        return elements.size();
    }

    public T get(int index) {
        return elements.get(index);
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
                return cursor < elements.size();
            }

            @Override
            public T next() {
                checkForComodification();
                if (cursor >= elements.size()) {
                    throw new NoSuchElementException();
                }
                return elements.get(cursor++);
            }

            @Override
            public void remove() {
                throw new UnsupportedOperationException("Catalog iterator is read-only");
            }
        };
    }
}
```

Key points to note:

1. `Catalog<T>` implements `Iterable<T>`, so the `iterator()` method must return `Iterator<T>`.
2. `elements` is an internal detail. Clients do not receive this list directly and cannot modify it through an internal reference.
3. `cursor` belongs to the created iterator, not to `Catalog`. Each new iterator starts at the first position.
4. `expectedModCount` records the structural modification count at the time the iterator is created. If `add` is called while the iterator is active, subsequent operations detect the change and throw `ConcurrentModificationException`.
5. This iterator is read-only. `remove()` throws `UnsupportedOperationException`, which aligns with the contract since the class does not provide removal through the iterator.

`modCount` and fail-fast in this example illustrate a structural modification detection policy. The fail-fast mechanism is only best-effort, is not thread synchronization, and does not make `Catalog` safe when multiple threads read/write concurrently. In real-world applications, you can delegate directly to `elements.iterator()` if `ArrayList`'s policy already meets your requirements; write a custom iterator when you need explicit control over behavior or a custom traversal algorithm.

## Using the Collection with for-each

Because `Catalog<T>` implements `Iterable<T>`, clients can traverse it directly without knowing the class uses `ArrayList`:

```java
Catalog<String> topics = new Catalog<>();
topics.add("Iterator");
topics.add("Iterable");
topics.add("ListIterator");

for (String topic : topics) {
    System.out.println(topic);
}
```

The output is printed in insertion order: `Iterator`, `Iterable`, `ListIterator`. This order is `Catalog`'s policy because it stores elements in an `ArrayList` and the iterator advances by increasing index. If the storage structure changes, the class must preserve that ordering contract or update the documentation if the policy changes.

A business method can accept `Iterable<T>` instead of specifically accepting `Catalog<T>`:

```java
static <T> void printAll(Iterable<T> source) {
    for (T item : source) {
        System.out.println(item);
    }
}

printAll(topics);
```

This design allows the method to work with `List`, `Set`, `Catalog`, or any type implementing `Iterable<T>`. It depends only on traversability, not on the specific API of a concrete class.

## Reusing the Collection and Creating Multiple Independent Iterators

A collection often needs to be traversed multiple times. Each call to `iterator()` should create a new iterator object with its own state. This allows:

- Traversing again from the beginning after a previous pass has finished.
- Creating two iterators on the same collection and advancing each independently.
- Nesting traversals without altering the outer pass's cursor.

Example:

```java
Catalog<String> colors = new Catalog<>();
colors.add("Đỏ");
colors.add("Xanh");
colors.add("Vàng");

// First traversal.
for (String color : colors) {
    System.out.println("Lần 1: " + color);
}

// Second traversal starts again from the first element.
for (String color : colors) {
    System.out.println("Lần 2: " + color);
}

// Two iterators advance independently.
Iterator<String> first = colors.iterator();
Iterator<String> second = colors.iterator();

System.out.println(first.next());  // Đỏ
System.out.println(first.next());  // Xanh
System.out.println(second.next()); // Đỏ
```

A common mistake is placing the cursor on the collection itself and returning the same iterator for every call:

```java
// Incorrect design: traversal state is shared across all clients.
private int cursor;
private final Iterator<T> sharedIterator = ...;

@Override
public Iterator<T> iterator() {
    return sharedIterator;
}
```

In that case, the second traversal may continue from the middle or already be exhausted. Two nested loops can alter each other's cursors. Keep the state inside the iterator and return a new iterator for each `iterator()` call.

### Nested Traversal

When iterators are independent, nested traversal on the same collection is possible:

```java
for (String outer : colors) {
    for (String inner : colors) {
        System.out.println(outer + " - " + inner);
    }
}
```

The outer loop and inner loop call `iterator()` separately. With n elements, the example produces n² pairs and has O(n²) cost; the purpose here is to illustrate two traversal states that do not interfere with each other.

## Iterable and Default Methods

Since Java 8, `Iterable<T>` provides additional useful default methods.

### forEach(Consumer<? super T>)

`forEach` accepts an action applied to each element:

```java
topics.forEach(System.out::println);

topics.forEach(topic -> {
    if (topic.startsWith("L")) {
        System.out.println("Chủ đề bắt đầu bằng L: " + topic);
    }
});
```

The default implementation iterates via the iterator and invokes the action for each element in the order provided by the iterator. If the client needs to stop early with `break`, or needs to control `Iterator.remove()`, a `for-each` loop or an explicit iterator loop is more suitable than the `forEach` lambda.

You should not modify the collection's structure directly inside the `forEach` action if the iterator does not allow it. With a fail-fast collection, structural modification can trigger `ConcurrentModificationException`. If conditional removal is needed, use an API designed for it such as `removeIf` on `Collection`, or use `Iterator.remove()` in an explicit loop if the iterator supports it.

### spliterator()

`Iterable<T>` also provides `spliterator()`, which describes how to traverse and supports APIs such as Stream. The default implementation creates a spliterator based on the iterator with an unknown size and advertises no additional characteristics. If the collection knows its exact size, is ordered, or can be split efficiently, you can override `spliterator()` to declare appropriate characteristics such as `SIZED`, `ORDERED`, or splitting capability.

With an `Iterable<T>` that is not a `Collection<T>`, you can create a stream using `StreamSupport`:

```java
import java.util.stream.StreamSupport;

StreamSupport.stream(topics.spliterator(), false)
        .filter(topic -> topic.length() > 5)
        .forEach(System.out::println);
```

The `false` argument requests a sequential stream. Do not declare `ORDERED` if the collection does not guarantee ordering. Do not declare `SIZED` if the size is inaccurate or can change in ways incompatible with that characteristic.

## Policies When the Collection Changes During Traversal

An `Iterable<T>` needs to document what happens if elements are added to or removed from the collection while an iterator is active. Common policies include:

| Policy | Behavior | When Appropriate |
|---|---|---|
| Fail-fast | The iterator detects certain structural modifications outside the iterator and may throw `ConcurrentModificationException`. | Detecting programming errors in collections that do not support mid-traversal updates. |
| Snapshot | The iterator traverses data captured at creation time; subsequent changes are not visible. | When a stable traversal is desired and copying cost is acceptable. |
| Weakly consistent | The iterator may observe some concurrent updates during traversal, without representing a consistent snapshot. | Collections designed for concurrent updates. |

The `Catalog<T>` example above chooses fail-fast for structural modifications. Modifying via `add` increments `modCount`; the iterator compares it against `expectedModCount` before each step. This is a best-effort mechanism, not a synchronization guarantee, and should not be used in place of locks or thread-safe collections.

If a collection needs to be updated during traversal, consider providing a snapshot or choosing a concurrent data structure. Never arbitrarily modify the internal list from outside because it breaks state control and the iterator contract.

## Single-Pass Sources

Not every object that can emit elements can be traversed again. An iterator reading from a socket, an open file, or a forward-only query result may be a single-use source. If each call to `iterator()` cannot create a new traversal, the API must clearly document this limitation.

Do not confuse `Iterable<T>` with `Stream<T>`. A Stream is a single-consumption pipeline; after a terminal operation, the same stream cannot be reused. A regular collection can create new iterators multiple times. For external data sources, the design can use `Supplier<Iterator<T>>` or a method that opens a new read session to clarify who is responsible for creating and closing resources.

If an iterator holds resources that need closing, the standard `Iterator<T>` interface does not have `close()`. You can design a dedicated abstraction combining `Iterator<T>` with `AutoCloseable`, or use a `Stream` with an explicit lifecycle and close it with `try-with-resources`. The `for-each` loop does not automatically call `close()` when finishing or on `break`.

## Common Mistakes When Implementing Iterable<T>

| Mistake | Consequence | Fix |
|---|---|---|
| Forgetting to implement `iterator()` | Class does not satisfy the `Iterable<T>` contract. | Override the method properly and return `Iterator<T>`. |
| Using raw types `Iterable` or `Iterator` | Loses compile-time type checking, easily leads to wrong casts. | Use generic `Iterable<T>` and `Iterator<T>`. |
| Returning the same iterator for every call | Cannot traverse again independently; nested loops interfere with cursors. | Create a new iterator and keep the cursor inside the iterator. |
| `hasNext()` advances the cursor | Calling it multiple times can skip elements. | `hasNext()` only checks state or buffers the lookahead element. |
| `next()` returns `null` when exhausted | Cannot distinguish valid null elements from the end state. | Throw `NoSuchElementException` when exhausted. |
| Not documenting traversal order | Clients rely on incidental ordering of the storage structure. | Explicitly document insertion, sorted, or unguaranteed order. |
| Modifying collection directly inside loop | May skip elements or throw `ConcurrentModificationException`. | Use documented modification policy and appropriate removal APIs. |
| Assuming Iterable is always repeatable | A single-use source may already be consumed or closed. | Document single-use semantics or create a new source for each iterator. |

## Testing the Iterable<T> Contract

When testing a custom collection, verify both the contents and how traversals are created:

| Case | Expectation |
|---|---|
| Empty collection | `hasNext()` returns `false`; `next()` throws `NoSuchElementException`. |
| Multi-element collection | `for-each` returns all elements in the documented order. |
| Traversing the same collection twice | Each pass starts from the first element if the collection supports repeatability. |
| Two coexisting iterators | Their cursors are independent. |
| Nested traversal | The inner loop does not alter the outer loop's position. |
| Structural change outside iterator | Behavior follows the documented policy. |
| Calling `remove()` on read-only iterator | Throws `UnsupportedOperationException`. |
| Null element | Traversed as normal data if the collection permits null. |
| Calling `next()` after exhaustion | Throws `NoSuchElementException`. |

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class CatalogTest {
    @Test
    void enhancedForUsesInsertionOrder() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");
        catalog.add("C");

        List<String> actual = new ArrayList<>();
        for (String item : catalog) {
            actual.add(item);
        }

        assertEquals(java.util.Arrays.asList("A", "B", "C"), actual);
    }

    @Test
    void iterableForEachUsesIteratorOrder() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");

        List<String> actual = new ArrayList<>();
        catalog.forEach(actual::add);

        assertEquals(java.util.Arrays.asList("A", "B"), actual);
    }

    @Test
    void eachIteratorStartsAtTheBeginning() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");

        assertEquals("A", catalog.iterator().next());
        assertEquals("A", catalog.iterator().next());
    }

    @Test
    void iteratorsHaveIndependentCursors() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");
        Iterator<String> first = catalog.iterator();
        Iterator<String> second = catalog.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void emptyIteratorReportsNoElements() {
        Catalog<String> catalog = new Catalog<>();
        Iterator<String> iterator = catalog.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void structuralChangeIsDetected() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        Iterator<String> iterator = catalog.iterator();
        catalog.add("B");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }

    @Test
    void readOnlyIteratorDoesNotSupportRemove() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        Iterator<String> iterator = catalog.iterator();
        iterator.next();

        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }
}
```

In the example above, `Catalog` allows `null` elements because `ArrayList` supports null and the `add` method does not reject it. If the domain does not permit null, validate and reject it immediately in `add`, and add tests for that contract. Never use `null` to signal the end of an iterator.

## Conclusion

Implementing `Iterable<T>` allows a custom collection to participate in Java's standard traversal mechanism. The collection manages data and creates iterators; the iterator holds the cursor and provides each element; `for-each` uses the iterator to traverse without exposing the storage structure. For a repeatable collection, each call to `iterator()` should create independent state. Document ordering, data modification policies, and reusability; then test repeated traversals, concurrent iterators, empty collections, and edge cases.