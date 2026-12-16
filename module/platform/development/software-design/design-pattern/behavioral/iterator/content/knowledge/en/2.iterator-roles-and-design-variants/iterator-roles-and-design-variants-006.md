# External Iterators and Collection-Controlled Iteration

An iterator can be designed around two ways of organizing control: an **external iterator** where the client actively pulls each element, and an **internal iterator** where the collection or traverser invokes an action provided by the client. Both approaches separate the element-processing algorithm from the storage structure, but they differ in which side sets the pace of traversal, how stopping works, how state is held, and how much flexibility the client has.

In Java, `Iterator<T>` is the standard protocol for external traversal. Callback-accepting APIs such as `Iterable.forEach`, `Collection.forEach`, `Stream.forEach`, or a custom `traverse` method on a class represent traversal controlled by the data provider. Understanding this difference helps you choose the right abstraction instead of assuming every loop requires exposing an iterator.

## 1. Two Ways to Organize Control

### External Iterator: Client Pulls Each Element

With an external iterator, the aggregate provides an iterator object. The client calls `hasNext()` to ask whether an element remains, then calls `next()` to retrieve the element and advance state. The client controls when elements are fetched and decides what to do between calls.

```java
Iterator<String> iterator = shelf.iterator();
while (iterator.hasNext()) {
    String bookTitle = iterator.next();
    System.out.println(bookTitle);
}
```

The client pulls each element from the source. It can pause between calls, process an element across multiple steps, or break out of the loop when a condition is met:

```java
Iterator<String> iterator = shelf.iterator();
while (iterator.hasNext()) {
    String title = iterator.next();
    if (title.equals("Java Programming")) {
        break;
    }
    process(title);
}
```

The iterator holds traversal state, such as the current position or next node. The client does not need to know whether that state is represented by an index, a link, or another cursor.

### Internal Iteration: Source Pushes Elements to an Action

With an internal iterator, the client passes an action (callback) to the data source. The data source invokes that action for each element and controls the loop itself. The client describes what to do with a single element; the traversal method decides when to advance to the next element.

```java
shelf.forEachBook(title -> System.out.println(title));
```

Here, `forEachBook` controls the traversal and pushes each title to the callback. The client never calls `hasNext()` or `next()` directly. This style is often concise when applying the same action to every element.

A traversal method can accept a `Predicate<T>` instead of a `Consumer<T>` if the callback needs the ability to request stopping. The following example returns `true` when it finishes traversing everything and `false` when the callback requests a stop:

```java
public boolean traverseWhile(Predicate<? super String> action) {
    Objects.requireNonNull(action, "action");
    for (String title : books) {
        if (!action.test(title)) {
            return false;
        }
    }
    return true;
}
```

Clients can use it like this:

```java
boolean completed = shelf.traverseWhile(title -> {
    if (title.equals("Java Programming")) {
        return false; // Stop when encountering this title
    }
    process(title);
    return true;      // Continue to the next element
});
```

The callback is invoked for the current element before a `false` return halts traversal. In this example, the element matching the stop title is not passed to `process` because the callback returns immediately on that branch.

## 2. Comparing External Iterator and Internal Iterator

| Criterion | External Iterator | Internal Iterator |
| --- | --- | --- |
| Who drives the traversal? | Client calls each step | Data source or traverser invokes callback |
| How elements are received | Client pulls via `next()` | Source pushes elements into action |
| Traversal state | Held inside the iterator the client is using | Usually inside the traversal call or pipeline executor |
| Early termination | Natural via `break`, `return`, or exiting the loop | Requires short-circuit API support, callback returning a stop signal, or equivalent mechanism |
| Pause and resume | Can hold the iterator and resume later | Typically unavailable if the API only takes a `Consumer` and finishes in one call |
| Multiple interleaved traversals | Can hold multiple iterators with separate cursors | Usually requires multiple calls or separate per-pass APIs |
| Code style | Explicit, more steps | Concise when simply applying an action per element |

The two approaches are not mutually exclusive. A collection can provide `iterator()` for clients needing fine-grained control, while also offering `forEach` or query operations so other clients do not have to manage cursors.

## 3. Roles and Collaboration

In an external Iterator design, the classic roles collaborate as follows:

| Role | Responsibility | Java Example |
| --- | --- | --- |
| Aggregate | Declares the ability to create an iterator | `Iterable<T>` |
| Concrete Aggregate | Stores elements and creates an appropriate iterator | `ArrayList<T>`, `HashSet<T>`, `BookShelf` |
| Iterator | Declares the traversal protocol | `Iterator<T>` |
| Concrete Iterator | Holds the cursor and implements getting the next element | Iterator created by `ArrayList` or `BookShelf` |
| Client | Creates an iterator and consumes elements per protocol | A `while (iterator.hasNext())` loop |

Basic collaboration flow:

```mermaid
sequenceDiagram
    participant Client
    participant Shelf as Aggregate
    participant Cursor as Iterator
    Client->>Shelf: iterator()
    Shelf-->>Client: Iterator
    loop While elements remain
        Client->>Cursor: hasNext()
        Cursor-->>Client: true
        Client->>Cursor: next()
        Cursor-->>Client: next element
        Client->>Client: process element
    end
```

In an internal iterator, the traversal call reverses the direction of control. The client passes an action into the aggregate; the aggregate invokes that action sequentially for the elements. The callback serves as an extension point for the client to inject business logic into the traversal.

```mermaid
sequenceDiagram
    participant Client
    participant Shelf as Aggregate
    participant Action as Callback
    Client->>Shelf: forEachBook(action)
    loop For each element
        Shelf->>Action: accept(element)
        Action-->>Shelf: processing complete
    end
    Shelf-->>Client: traversal finished
```

The difference lies in the direction of method calls. External iterators hand step-by-step control to the client; internal iterators keep the loop inside and call back into the client's action. Callbacks enable reusing traversal logic, though they introduce additional call frames in execution flow.

## 4. Java Example: A Collection Supporting Both Traversal Styles

The `BookShelf` class below stores titles in a list. It implements `Iterable<String>` to support external iterators and provides two internal traversal methods: `forEachBook` accepting a `Consumer`, and `traverseWhile` accepting a `Predicate` to allow early stopping.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Predicate;

public final class BookShelf implements Iterable<String> {
    private final List<String> books;

    public BookShelf(List<String> titles) {
        Objects.requireNonNull(titles, "titles");
        this.books = new ArrayList<>(titles);
    }

    @Override
    public Iterator<String> iterator() {
        return books.iterator();
    }

    public void forEachBook(Consumer<? super String> action) {
        Objects.requireNonNull(action, "action");
        books.forEach(action);
    }

    public boolean traverseWhile(Predicate<? super String> action) {
        Objects.requireNonNull(action, "action");
        for (String title : books) {
            if (!action.test(title)) {
                return false;
            }
        }
        return true;
    }
}
```

Creating the collection and traversing in three ways:

```java
BookShelf shelf = new BookShelf(List.of(
    "Clean Code",
    "Java Programming",
    "Object-Oriented Design"
));

// 1. External iterator: client controls each step.
Iterator<String> iterator = shelf.iterator();
while (iterator.hasNext()) {
    String title = iterator.next();
    System.out.println(title);
}

// 2. Internal iterator: shelf invokes the action for every element.
shelf.forEachBook(System.out::println);

// 3. Internal iterator with an early-stop signal.
boolean completed = shelf.traverseWhile(title -> {
    System.out.println(title);
    return !title.equals("Java Programming");
});
System.out.println("Traversed all: " + completed);
```

`List.of` requires Java 9 or later. If the project targets Java 8, you can replace initialization with `Arrays.asList(...)` and import `java.util.Arrays`.

The class copies the input list so that mutating the list retained by the caller does not directly alter internal state. However, the iterator still reads `BookShelf`'s internal list; if the class adds mutation methods, it must specify how active iterators respond to those changes. Simply providing callbacks does not automatically solve concurrency or structural modification issues.

## 5. Common Design Variants

### Positional Cursor vs. Protocol-Based Iterator

Some legacy APIs or specialized data structures represent traversal state via a position (cursor) that clients can read or manipulate directly. `ListIterator<T>` is a richer variant: it supports bidirectional traversal, querying the next index, and updating elements through the iterator. With standard `Iterator<T>`, cursor state is encapsulated inside the object and the client interacts only via `hasNext()`/`next()`.

Prefer encapsulating the cursor behind a protocol when you want clients minimally coupled to state representation. Expose positions only when the position itself is a meaningful concept in the API, such as an editor that needs to move a cursor within a list.

### Unidirectional and Bidirectional Iterators

Standard `Iterator<T>` traverses in one direction. `ListIterator<T>` adds `hasPrevious()` and `previous()` to move backward, while also allowing `add`, `set`, and `remove` per its state rules. Do not require every aggregate to support reverse traversal: structures like network streams or data generators may only produce the next element and cannot step backward.

### Filtering or Transforming Iterators

An iterator can wrap another iterator to add a policy without modifying the source collection. For instance, a `FilteringIterator<T>` returns only elements satisfying a `Predicate<T>`, while a mapping iterator can transform each source element into another value. This composes traversal behaviors: the outer iterator calls the inner iterator to pull data and then applies the filter or transformation.

When implementing a filtering iterator, you must pre-fetch and store the next matching element so `hasNext()` can answer without losing elements. `hasNext()` may have to read ahead from the source iterator, but it must never cause the client to skip a found element. Handle empty sources, zero matching elements, and consecutive `hasNext()` calls explicitly.

### Snapshot Iterators vs. Iterators Observing Changing Data

A snapshot iterator traverses a point-in-time snapshot of data. Subsequent modifications to the original collection do not alter the element set seen by that iterator. `CopyOnWriteArrayList` is a Java library example: its iterator uses a snapshot and does not support updating the collection via `remove()`.

Some concurrent collections provide weakly consistent iterators: the iterator may observe some updates occurring after creation without reflecting all updates in a single consistent snapshot. For example, `ConcurrentHashMap`'s iterator has this property. The exact contract depends on the collection; do not infer that every iterator is snapshot-based or fail-fast.

## 6. Callback Traversal and Java Streams

Java provides several internal-traversal APIs. `Iterable.forEach(Consumer)` accepts an action for each element. `Collection.forEach` inherits this usage. `Stream` extends the idea into a pipeline composed of intermediate operations such as `filter`, `map`, and `sorted`, plus terminal operations such as `forEach`, `count`, `findFirst`, or `collect`.

```java
long longTitles = shelf.stream()
    .filter(title -> title.length() > 12)
    .count();

Optional<String> firstJavaTitle = shelf.stream()
    .filter(title -> title.contains("Java"))
    .findFirst();
```

In a pipeline, the client describes transformations and predicates; the stream implementation orchestrates pulling elements through the pipeline. `count()` consumes the entire stream needed to compute the result, whereas `findFirst()` can terminate early once the first match in encounter order is found. Intermediate operations are lazy: they execute only when a terminal operation runs.

Do not view `Stream` as just another name for `Iterator`. `Iterator` gives clients control to pull individual elements and hold a cursor; `Stream` describes a computation over a data source, can optimize the pipeline, and can execute in parallel when configured. Streams also have their own constraints: a stream can usually be consumed only once, and order-dependent operations behave differently between `forEach` and `forEachOrdered` in parallel streams.

## 7. Choosing a Traversal Style Based on Requirements

Choose an external iterator when the client needs to:

- Decide the exact moment to fetch the next element.
- Pause, keep the cursor, and resume traversal later.
- Interleave two or more independent traversals.
- Use `break`, `return`, or multi-step element processing before pulling the next item.
- Mutate the collection via `Iterator.remove()` or `ListIterator` when the contract permits.

Choose an internal iterator or callback when you want to:

- Apply one action across all elements with a concise call.
- Let the aggregate retain loop control and hide traversal mechanics.
- Express stopping conditions via an API like `Predicate`, or use a pipeline with short-circuit operations.
- Provide a specialized traversal operation without making clients write loops themselves.

If an API only accepts `Consumer<T>`, make it clear that the callback has no built-in stop signal; clients cannot use `break` to exit the loop inside that method. If early termination is important, design the API to return a continue/stop signal, return a search result, or provide a pipeline with short-circuit operations.

## 8. Contract Points to Specify

Whether using external or internal iterators, the API must define the behaviors clients can rely on:

1. **Traversal order:** is insertion order, sorted order, tree order, or unspecified order guaranteed?
2. **Element visibility:** does the iterator see data at creation time, live data, or follow a weakly consistent policy?
3. **Structural modification:** are direct updates during traversal permitted; is the iterator fail-fast or snapshot-based?
4. **Mutation through the iterator:** are `remove`, `set`, and `add` supported, and what are their preconditions?
5. **Early termination:** how can the client stop; can the callback return a stop signal?
6. **Callback exceptions:** are exceptions thrown by the action propagated to the caller, translated, or handled at the source?
7. **Thread safety:** under what policy can multiple clients or threads traverse and update concurrently?
8. **Resources:** does the iterator hold files, sockets, database cursors, or other closable resources; who is responsible for releasing them?

In particular, for iterators reading from files or networks, ending the loop does not necessarily close the resource automatically. The API should express resource ownership explicitly, such as using `try-with-resources` if the traversal object implements `AutoCloseable`.

## 9. Testing Each Variant's Behavior

Do not only check returned elements. Test control flow and the contract of the chosen traversal style:

| Scenario | External Iterator | Internal Iterator |
| --- | --- | --- |
| Empty source | `hasNext()` is `false`; `next()` throws `NoSuchElementException` | Callback is never invoked |
| Single element | Element appears exactly once | Action is invoked exactly once |
| Early stop | `break` fetches no further elements | Short-circuit API returns the proper stop status |
| Callback throws exception | Not applicable if client handles directly; processing exception propagates along call stack | Verify exception propagates to caller per contract |
| Two traversals | Two iterators have separate state if aggregate guarantees it | Two traversal calls have independent state per contract |
| Source mutates | Verify fail-fast, snapshot, or weak consistency per collection | Verify the same policy advertised by the traversal method |

A JUnit 5 test example for `BookShelf` verifying that the action is not invoked on an empty source, callbacks run in order, and `traverseWhile` stops at the right element:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class BookShelfTraversalTest {
    @Test
    void internalTraversalVisitsEveryTitleInOrder() {
        BookShelf shelf = new BookShelf(List.of("A", "B", "C"));
        List<String> visited = new ArrayList<>();

        shelf.forEachBook(visited::add);

        assertEquals(List.of("A", "B", "C"), visited);
    }

    @Test
    void emptyShelfDoesNotInvokeCallback() {
        BookShelf shelf = new BookShelf(List.of());
        List<String> visited = new ArrayList<>();

        shelf.forEachBook(visited::add);

        assertTrue(visited.isEmpty());
    }

    @Test
    void predicateCanStopInternalTraversal() {
        BookShelf shelf = new BookShelf(List.of("A", "B", "C"));
        List<String> visited = new ArrayList<>();

        boolean completed = shelf.traverseWhile(title -> {
            visited.add(title);
            return !title.equals("B");
        });

        assertFalse(completed);
        assertEquals(List.of("A", "B"), visited);
    }
}
```

For external iterators, add tests for repeated `hasNext()` calls, `next()` past the last element, two coexisting iterators, and modifying the collection during traversal. For internal iterators, focus on callback invocation count, invocation order, stop signals, exceptions thrown from callbacks, and whether new calls start independent traversals.

## Conclusion

External iterators give the client control over each element-retrieval step; internal iterators keep the loop inside the data source and invoke a client-supplied action. Java supports both approaches via `Iterator`/`ListIterator`, `forEach` methods, and the Stream API. Your choice should be guided by cursor control, pausing, early termination, callback handling, and data modification contracts. When these behaviors are clearly documented, clients can focus on business logic without depending on storage structures.
