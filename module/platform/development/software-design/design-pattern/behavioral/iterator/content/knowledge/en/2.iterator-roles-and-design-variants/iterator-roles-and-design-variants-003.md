# Aggregate and ConcreteAggregate: Providing the Iterator Creation Point

In the Iterator design pattern, the **Aggregate** is the object that groups elements and provides an access point for creating an iterator. **ConcreteAggregate** is the concrete implementation class: it manages the data, decides which iterator is appropriate, and returns that iterator to the caller. Consequently, client code simply requests an iterator and traverses elements one by one; the client does not need to know whether the collection stores data using an array, list, tree, or another data source.

In Java, this role is commonly expressed by `Iterable<T>` and the `iterator()` method. `Iterable` describes an object that can provide an iterator; `Iterator<T>` describes how to step through the elements. These two types have separate responsibilities: the aggregate creates the starting point for traversal, while the iterator holds the state and performs the traversal.

## Objectives

After this lesson, you can:

- Explain the responsibilities of Aggregate and ConcreteAggregate in the Iterator pattern.
- Identify where iterators are created and why returning the `Iterator<T>` interface type is preferred.
- Implement a simple aggregate using `Iterable<T>` in Java.
- Choose an iterator creation approach consistent with the collection's data modification policy.

## What Do Aggregate and ConcreteAggregate Do?

Aggregate represents a collection that can be traversed. In the GoF description, this interface typically declares an operation such as `createIterator()`. ConcreteAggregate implements that operation and instantiates a ConcreteIterator matching the data structure it manages.

| Role | Responsibility | Java Example |
|---|---|---|
| Aggregate | Declares the iterator creation point and hides storage representation | A custom interface or `Iterable<T>` |
| ConcreteAggregate | Manages elements and decides how to create the iterator | `ArrayList<T>`, `TaskBoard<T>` |
| Iterator | Defines traversal operations | `Iterator<T>` |
| ConcreteIterator | Holds current position and executes a specific traversal order | `ArrayList`'s iterator, or a custom iterator class |
| Client | Requests an iterator and uses it via the interface | A `for-each` loop or code calling `hasNext()`/`next()` |

Basic interaction flow:

```mermaid
sequenceDiagram
    participant Client
    participant Aggregate as ConcreteAggregate
    participant Iterator as ConcreteIterator
    Client->>Aggregate: iterator()
    Aggregate->>Iterator: create iterator
    Iterator-->>Aggregate: new iterator
    Aggregate-->>Client: Iterator<T>
    loop While elements remain
        Client->>Iterator: hasNext()
        Iterator-->>Client: true
        Client->>Iterator: next()
        Iterator-->>Client: next element
    end
```

The crucial point is that ConcreteAggregate is responsible for **providing** the iterator, while the client depends only on the `Iterator<T>` contract. The client never needs to downcast to a concrete iterator class or directly access the internal list.

## Iterator Creation Point in Java

Java provides two built-in interfaces suited to this pattern:

- `Iterable<T>` declares `iterator()` and represents an object capable of providing a traversal.
- `Iterator<T>` declares operations such as `hasNext()` and `next()` to carry out traversal. `remove()` is an optional operation; iterators that do not support removal can keep the default behavior that throws `UnsupportedOperationException`.

`Collection<T>` extends `Iterable<T>`, so standard collections like `List`, `Set`, and `Queue` can all be traversed with an iterator. `ListIterator<T>` extends iterator capabilities for lists, such as reverse traversal and updating the element at the current position.

For example, an aggregate class can delegate iterator creation to an internal collection:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

final class TaskBoard<T> implements Iterable<T> {
    private final List<T> tasks = new ArrayList<>();

    public void add(T task) {
        tasks.add(task);
    }

    @Override
    public Iterator<T> iterator() {
        return tasks.iterator();
    }
}
```

`TaskBoard` is the ConcreteAggregate. It owns the `tasks` list and decides that `ArrayList`'s iterator satisfies traversal needs. The return signature is `Iterator<T>`, so clients are not coupled to `ArrayList`'s internal iterator class.

Clients can use the aggregate without knowing the `tasks` field exists:

```java
TaskBoard<String> board = new TaskBoard<>();
board.add("Analyze requirements");
board.add("Design API");
board.add("Write tests");

for (String task : board) {
    System.out.println(task);
}
```

The `for-each` loop calls `iterator()` to obtain an iterator, then repeatedly checks `hasNext()` and fetches elements via `next()`. This is how Java applies the `Iterable` and `Iterator` contracts on the client side.

## When ConcreteAggregate Creates ConcreteIterator Itself

Delegating to a standard collection is a good choice when the default order and traversal policy already fit. If the aggregate needs a custom order, element filtering, tree traversal, or strict control over which data belongs to a pass, it can construct a specialized iterator.

The following example creates an iterator backed by a snapshot of the list taken when `iterator()` is called:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

interface Aggregate<T> extends Iterable<T> {
    @Override
    Iterator<T> iterator();
}

final class TaskBoard<T> implements Aggregate<T> {
    private final List<T> tasks = new ArrayList<>();

    public void add(T task) {
        tasks.add(task);
    }

    @Override
    public Iterator<T> iterator() {
        return new SnapshotIterator<>(new ArrayList<>(tasks));
    }
}

final class SnapshotIterator<T> implements Iterator<T> {
    private final List<T> snapshot;
    private int cursor;

    SnapshotIterator(List<T> snapshot) {
        this.snapshot = snapshot;
    }

    @Override
    public boolean hasNext() {
        return cursor < snapshot.size();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException("No more elements to iterate");
        }
        return snapshot.get(cursor++);
    }
}
```

In this example:

1. `Aggregate<T>` defines the iterator creation contract via `iterator()`.
2. `TaskBoard<T>` manages the data and creates a new `SnapshotIterator<T>` each time a client requests one.
3. `SnapshotIterator<T>` holds the copied list along with `cursor`, so traversal state belongs to each individual iterator.
4. `next()` throws `NoSuchElementException` if called past the last element, adhering to the `Iterator` contract.

With the snapshot policy, elements added to `TaskBoard` after an iterator is created will not appear in that traversal. An iterator created later receives a fresh snapshot. This is a shallow copy: the order and set of element references are fixed, though the internal state of individual element objects can still change.

## Choosing an Iterator Creation Policy

ConcreteAggregate must choose how to create iterators based on the collection's requirements and how the application mutates data.

| Creation Approach | How It Works | When Appropriate | Considerations |
|---|---|---|---|
| Delegate to internal collection | Returns `items.iterator()` | Storage structure already provides a suitable iterator | Behavior when the collection changes depends on the underlying implementation |
| Custom iterator | Instantiates an iterator object with its own cursor and traversal rules | Need tree traversal, filtering, custom ordering, or incremental loading | Must satisfy the `hasNext()` and `next()` contract |
| Snapshot iterator | Copies elements and traverses the copy | Want traversal unaffected by additions or removals from the aggregate after creation | Copying costs memory; the copy is usually shallow |
| Lazy iterator | Fetches elements as the client requests the next item | Large sources, data streams, or sequentially readable queries | Must clearly specify errors, resources, and when the source is consumed |

An aggregate can offer multiple traversal styles. `Iterable<T>` has only one `iterator()` method for the default traversal. If an application needs another order, ConcreteAggregate can provide explicitly named methods, such as `descendingIterator()` or `filteredIterator(...)`, still returning `Iterator<T>`.

## Why Create a New Iterator for Each Traversal?

An iterator contains state that changes during traversal, typically the current position. If an aggregate stores a shared iterator in a field and returns that same instance to every client, traversals will interfere with each other:

```java
// Avoid: all clients share a single cursor.
private Iterator<T> sharedIterator;

@Override
public Iterator<T> iterator() {
    return sharedIterator;
}
```

Suppose client A reads the first element, advancing the shared cursor. When client B begins traversing, B may receive the second element instead of the first. Starting a new traversal also fails to reset from the beginning automatically.

Therefore, `iterator()` should normally create or obtain a new iterator with independent traversal state. You can verify this with two iterators:

```java
Iterator<String> first = board.iterator();
Iterator<String> second = board.iterator();

System.out.println(first.next());  // First element
System.out.println(second.next()); // Still the first element
```

This holds true for the `SnapshotIterator` example because each `iterator()` call creates a new object with its own cursor. For iterators delegated to standard collections, rely on the contract and documentation of that specific implementation.

## Modifying the Collection During Traversal

Where ConcreteAggregate creates the iterator is also the key place to determine how a traversal reacts when data changes:

- With `ArrayList`, the standard iterator uses a fail-fast mechanism: certain external structural modifications during traversal may cause the next operation to throw `ConcurrentModificationException`. This is a best-effort bug-detection mechanism, not a synchronization guarantee or thread-safety protection.
- With a snapshot iterator, changes to the original list after iterator creation do not alter that snapshot's elements.
- With a lazy iterator or external data source, results may depend on read timing and source state.

Do not assume every iterator supports modifying the collection during traversal. Read the contracts of the specific collection and iterator, and define clearly whether the application allows additions, removals, or updates while iterating. If multiple threads access the data concurrently, design proper synchronization or choose an appropriate concurrent data structure; fail-fast does not replace those measures.

## Common Design Mistakes

- **Exposing the internal collection directly to clients:** clients become coupled to the storage structure and can freely mutate data, defeating Iterator encapsulation.
- **Returning the ConcreteIterator type in a public API:** clients become coupled to a single implementation. Prefer the `Iterator<T>` interface type unless the API truly needs to expose specialized functionality.
- **Sharing a single iterator across multiple traversals:** the cursor is shared and clients can corrupt each other's state.
- **Failing to handle exhaustion:** `next()` must throw `NoSuchElementException` when no elements remain; clients should check `hasNext()` before calling it.
- **Omitting a clear data-modification policy:** clients cannot easily tell whether a traversal will see new elements, detect mutations, or preserve a snapshot.

## Testing the Iterator Creation Point

When testing a ConcreteAggregate, test both the iterator creation contract and the traversal policy the aggregate advertises:

| Scenario | What to Verify |
|---|---|
| Empty aggregate | New iterator has `hasNext() == false`; calling `next()` throws `NoSuchElementException` |
| Single element | Element is returned exactly once, after which `hasNext()` is `false` |
| Multiple elements | Returned order matches the order promised by the aggregate |
| Two iterators created | Each iterator starts at the beginning and maintains independent state |
| Aggregate modified after iterator creation | Behavior matches the chosen policy, e.g., snapshot or fail-fast |
| Traversing to the end | No repeated elements and out-of-bounds `next()` calls are handled properly |

For the snapshot example, you can create a first iterator, add a new item to the board, and then create a second iterator. The first iterator must traverse the original elements; the second iterator must include the newly added item. This test verifies that the snapshot policy is enforced at iterator creation time.

## Key Takeaways

Aggregate defines the starting point for traversal; ConcreteAggregate manages the data and decides which concrete iterator is created. In Java, `Iterable<T>.iterator()` is the standard way to represent that creation point, while `Iterator<T>` holds the traversal contract. When designing a ConcreteAggregate, return iterators with independent state, keep the storage structure private, and clearly state how traversals react to collection changes.
