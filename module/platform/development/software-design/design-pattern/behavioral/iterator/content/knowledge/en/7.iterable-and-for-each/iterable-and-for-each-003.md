# Relationship Between for-each on Iterable and the Iterator Protocol

Java's `for-each` loop is a syntax that lets you traverse elements without manually writing `hasNext()` and `next()`. When the expression after `:` is an object implementing `Iterable<T>`, the compiler translates this loop into getting an `Iterator<T>` and then calling `hasNext()` and `next()` in order. Thus, `Iterable` is the entry point to start a traversal, while `Iterator` is the protocol controlling each step of that traversal.

Understanding this relationship helps you see how `for-each` works, design your own collections that work with familiar syntax, and recognize the loop's limitations such as modifying the collection during traversal, cursor state, single-use data sources, and the difference between arrays and `Iterable`.

## 1. Two Abstractions Handle Two Roles

`Iterable<T>` signifies that an object can provide an iterator:

```java
public interface Iterable<T> {
    Iterator<T> iterator();
}
```

This is the core part of the interface; in modern Java, `Iterable` also has default methods such as `forEach` and `spliterator`.

`Iterator<T>` represents an ongoing traversal. Its basic methods include:

- `hasNext()` indicates whether there are elements left to read.
- `next()` returns the next element and advances the traversal state.
- `remove()` is an optional operation to remove the most recently returned element.

The two interfaces answer two different questions:

| Abstraction | Question | State Typically Held |
| --- | --- | --- |
| `Iterable<T>` | How can a traversal be started? | Data source or collection |
| `Iterator<T>` | In this traversal, what is the next element? | Cursor, current node, or reading state |

A collection usually implements `Iterable<T>` and creates a new iterator each time `iterator()` is called. That iterator holds its own cursor. Therefore, two traversals on the same collection can advance independently:

```java
List<String> names = List.of("An", "Binh", "Chi");

Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

System.out.println(first.next());  // An
System.out.println(first.next());  // Binh
System.out.println(second.next()); // An
```

`first` has read two elements, while `second` is still at the beginning. Cursor state resides in each iterator, not shared in the collection.

## 2. How Does the Compiler Translate for-each on Iterable?

For an expression of type `Iterable`, the loop:

```java
for (String name : names) {
    System.out.println(name);
}
```

can be understood as semantically equivalent to code using an explicit iterator:

```java
for (Iterator<String> iterator = names.iterator(); iterator.hasNext();) {
    String name = iterator.next();
    System.out.println(name);
}
```

This is an interpretation for learning and reading code; compiler-generated code may use synthetic variable names and different type details, but the core behavior is calling `iterator()` once at the start of the loop, then checking `hasNext()` and fetching elements with `next()`.

Each `for-each` loop on an `Iterable` creates a traversal by calling `iterator()` on the source expression. If another loop is run on the same object, Java calls `iterator()` again. Whether the new traversal is independent and starts from the beginning depends on the contract of the `Iterable` itself.

### Call Flow of for-each

```mermaid
sequenceDiagram
    participant Client as for-each
    participant Source as Iterable
    participant Cursor as Iterator
    Client->>Source: iterator()
    Source-->>Client: Iterator
    loop While hasNext() is true
        Client->>Cursor: hasNext()
        Cursor-->>Client: true
        Client->>Cursor: next()
        Cursor-->>Client: next element
        Client->>Client: execute loop body
    end
```

This explains why an object implementing only `Iterator<T>` cannot be placed directly after `:` in `for-each`: this syntax requires an `Iterable<T>` (or an array), meaning it needs a way to obtain an iterator or array access.

## 3. for-each on Arrays vs. for-each on Iterable

Java supports `for-each` for both arrays and `Iterable`, but the underlying traversal mechanism differs.

For an array:

```java
String[] names = {"An", "Binh", "Chi"};
for (String name : names) {
    System.out.println(name);
}
```

The compiler uses an index variable and accesses each position in the array. There is no call to `iterator()`, and arrays do not need to implement `Iterable`.

For an `Iterable`:

```java
List<String> names = List.of("An", "Binh", "Chi");
for (String name : names) {
    System.out.println(name);
}
```

The compiler uses the `Iterator` protocol. The collection decides how to obtain the next element—for example, reading from an internal array, following linked nodes, traversing a tree, or fetching data page by page.

| Feature | Array | `Iterable<T>` |
| --- | --- | --- |
| Traversal mechanism | Array index | `iterator()`, `hasNext()`, `next()` |
| Requires implementing an interface | No | Yes |
| Can customize traversal state | Not via array syntax; index order | Can provide a custom iterator |
| Elements | By array slots | Per the data source's contract |
| `null` | A slot may contain `null` | An iterator may also return `null` if the source permits |

Primitive arrays also work with `for-each`:

```java
int[] scores = {8, 9, 10};
for (int score : scores) {
    System.out.println(score);
}
```

You cannot convert a primitive array like `int[]` to `Iterable<Integer>` simply by casting. If you need to pass it to an API expecting `Iterable<Integer>`, you must convert or wrap the data source appropriately.

## 4. Implementing Iterable Yourself to Use for-each

The `Shelf<E>` example below holds elements in an `ArrayList<E>`. The class implements `Iterable<E>` and returns the internal list's iterator:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class Shelf<E> implements Iterable<E> {
    private final List<E> items = new ArrayList<>();

    public void add(E item) {
        items.add(Objects.requireNonNull(item, "item"));
    }

    public int size() {
        return items.size();
    }

    @Override
    public Iterator<E> iterator() {
        return items.iterator();
    }
}
```

Because `Shelf<E>` implements `Iterable<E>`, clients can use both `for-each` and an explicit iterator:

```java
Shelf<String> shelf = new Shelf<>();
shelf.add("Clean Code");
shelf.add("Effective Java");
shelf.add("Refactoring");

// Concise approach: for-each
for (String title : shelf) {
    System.out.println(title);
}

// Explicit approach: obtain iterator
Iterator<String> iterator = shelf.iterator();
while (iterator.hasNext()) {
    String title = iterator.next();
    System.out.println(title);
}
```

The client only depends on the `Iterable<E>` contract. If `Shelf` later changes its storage from `ArrayList` to a tree structure, clients can still keep the same loop as long as the new iterator adheres to the same ordering and behavioral contract.

The example above does not allow `null` because `add()` uses `Objects.requireNonNull`. To support `null`, remove that check and ensure the iterator distinguishes a `null` element from the exhausted state using a cursor or another internal mechanism.

## 5. for-each vs. Explicit Iterator Loop

`for-each` is suitable when you need to process every element sequentially and do not need direct cursor control. An explicit iterator loop is suitable when you need to interact with the iterator or want to remove the current element via `Iterator.remove()`.

Example of removing empty titles using an iterator:

```java
List<String> titles = new ArrayList<>(
    Arrays.asList("Clean Code", "", "Effective Java", "")
);

Iterator<String> iterator = titles.iterator();
while (iterator.hasNext()) {
    String title = iterator.next();
    if (title.isEmpty()) {
        iterator.remove();
    }
}
```

You cannot call `iterator.remove()` directly from a `for-each` loop, because the compiler-generated iterator variable is not exposed to the loop body. If removal is needed, use an explicit iterator or an appropriate API like `removeIf`:

```java
titles.removeIf(String::isEmpty);
```

`removeIf` describes the removal condition and lets the collection perform the operation. Support still depends on the collection; an unmodifiable collection may throw `UnsupportedOperationException`.

## 6. break, continue, and return in for-each

Loop control statements still work just like in a regular `for` loop:

- `break` terminates the current loop.
- `continue` skips the remainder of the current loop body and proceeds to check the next element.
- `return` exits the enclosing method.

```java
for (String title : shelf) {
    if (title.isBlank()) {
        continue;
    }
    if (title.equals("Effective Java")) {
        break;
    }
    process(title);
}
```

When a loop uses `Iterable`, `break` stops calling `hasNext()` and `next()` for that traversal. It does not automatically call a resource-closing method on the iterator. If the data source holds a file, socket, or database cursor, a clear resource lifecycle management API is needed; `for-each` syntax does not automatically close every iterator.

With nested loops, an unlabeled `break` only exits the innermost loop. Labels can be used when exiting multiple levels, though you should consider extracting the logic into a separate method to keep control flow readable.

## 7. Reusing Iterable and Single-Use State

With regular collections like `ArrayList`, each call to `iterator()` creates a new iterator starting at the beginning of the collection. Therefore, it can be traversed again:

```java
List<String> names = List.of("An", "Binh");

for (String name : names) {
    System.out.println(name);
}

for (String name : names) {
    System.out.println(name);
}
```

However, the `Iterable` interface only requires providing an iterator; it does not guarantee that every implementation creates a new, independent traversal. A one-shot source may only allow being consumed once, such as a wrapper around an external connection or cursor. For this type of source, calling `iterator()` a second time may be rejected or continue from the current state depending on the contract documented by the class.

Therefore, when designing a custom `Iterable`, explicitly specify:

- Does each call to `iterator()` create a new cursor?
- Can the source be traversed multiple times?
- Does the iterator share state with the source or other iterators?
- Does the traversal consume external data or resources?

Java's `Stream<T>` is a helpful example for distinction: a stream does not implement `Iterable`, is typically consumed only once, and is designed for processing pipelines. You can obtain an `Iterator` via `stream.iterator()`, but once the stream is consumed, that stream cannot be reused like a collection.

## 8. Modifying the Collection During for-each

Because `for-each` on an `Iterable` uses an iterator, the rules for modifying the collection are the rules of the iterator provided by the source. With `ArrayList`, adding or removing directly on the list during traversal usually causes the fail-fast iterator to throw `ConcurrentModificationException` on a subsequent iterator operation.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
for (String name : names) {
    if (name.equals("Binh")) {
        names.remove(name); // May cause ConcurrentModificationException
    }
}
```

If removal during traversal is needed, use `Iterator.remove()` when supported or `removeIf()` when appropriate. If concurrent structural modification from multiple threads is required, you must follow the collection's contract: fail-fast is not synchronization; concurrent collections may provide snapshots or weakly consistent iterators.

Not every modification behaves the same way. Replacing a value at an existing position with `List.set()` is not considered a structural modification in `ArrayList`, though the iterator may observe the new value if that position has not yet been read. Do not generalize this behavior to every `Iterable`; read the contract of the specific data source.

## 9. How Do Iterable.forEach and Stream Differ from for-each?

`Iterable` has the default method `forEach(Consumer<? super T>)`. The default implementation traverses the elements and invokes the callback for each element. An implementation may override this method, so actual behavior depends on the concrete class.

```java
shelf.forEach(title -> System.out.println(title));
```

Comparison:

| Traversal Approach | Mechanism | When to Use |
| --- | --- | --- |
| `for (T item : iterable)` | Compiler uses `iterator()` and the `Iterator` protocol | Sequential processing, with `break`, `continue`, `return` |
| `iterable.forEach(action)` | Calls callback for each element; default may use iterator | Simple actions, passing a method reference or lambda |
| `iterable.stream()` | Builds a processing pipeline over the data source | Filtering, transforming, aggregating, or parallel processing when appropriate |

Stream is not just another syntax for `for-each`. Intermediate operations like `filter` and `map` are typically lazy; terminal operations like `count`, `collect`, or `findFirst` trigger the pipeline. Streams also follow single-consumption rules.

## 10. Testing the Relationship Between Iterable and Iterator

Tests should verify that `for-each` traverses in the right order, calls `iterator()` to start a traversal, and reflects the iterator's contract. With `Shelf<E>` above, JUnit 5 can be used:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IterableForEachTest {
    @Test
    void forEachVisitsItemsInIteratorOrder() {
        Shelf<String> shelf = new Shelf<>();
        shelf.add("An");
        shelf.add("Binh");
        shelf.add("Chi");
        List<String> visited = new ArrayList<>();

        for (String item : shelf) {
            visited.add(item);
        }

        assertEquals(List.of("An", "Binh", "Chi"), visited);
    }

    @Test
    void eachForEachLoopRequestsAnIterator() {
        CountingIterable source = new CountingIterable();

        for (int value : source) {
            assertTrue(value > 0);
        }
        for (int value : source) {
            assertTrue(value > 0);
        }

        assertEquals(2, source.iteratorCalls);
    }

    private static final class CountingIterable implements Iterable<Integer> {
        private int iteratorCalls;

        @Override
        public Iterator<Integer> iterator() {
            iteratorCalls++;
            return List.of(1, 2).iterator();
        }
    }
}
```

The second test demonstrates that each start of a `for-each` loop on an `Iterable` expression calls `iterator()`. Additional tests should include an empty collection, single element, `null` elements if permitted, traversal order, independent iterators, `next()` after exhaustion, and modifying the collection during traversal.

## 11. Common Mistakes

- Assuming `for-each` works with any object having `hasNext()` and `next()`. In reality, the source expression must be an array or an `Iterable`.
- Assuming `Iterable` and `Iterator` are the same abstraction. `Iterable` creates an iterator; an iterator manages a single traversal.
- Reusing a consumed iterator and expecting the loop to start from the beginning. To start a new pass, call `iterator()` on a source that supports repeatability.
- Modifying the collection directly inside a `for-each` body without considering the iterator contract.
- Assuming `break` automatically closes resources used by the iterator.
- Assuming every `Iterable` supports multiple independent traversals.
- Assuming `for-each` on an array also calls `iterator()` like on a collection.

## Conclusion

`for-each` on `Iterable<T>` is syntax built on the `Iterator<T>` protocol: it gets an iterator at the start, checks `hasNext()`, and fetches each element with `next()`. `Iterable` provides the ability to start a traversal; the iterator holds the state of that traversal. Arrays also support `for-each` but are traversed by index, not via `Iterator`. When designing or using a data source, clearly specify ordering, repeatability, collection modification, `null` support, and resource lifecycle so `for-each` behaves predictably.