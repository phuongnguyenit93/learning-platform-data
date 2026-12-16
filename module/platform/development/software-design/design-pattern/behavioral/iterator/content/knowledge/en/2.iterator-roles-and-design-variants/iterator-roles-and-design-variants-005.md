# Collaboration Flow from Iterator Creation to End of Traversal

## Learning Objectives

After this lesson, you can:

- Distinguish the responsibilities of `Aggregate`, `ConcreteAggregate`, `Iterator`, `ConcreteIterator`, and `Client`.
- Describe the call sequence from the moment the client requests an iterator until traversal completes.
- Explain where an iterator stores traversal state and why each traversal usually needs its own state.
- Read and design flows for external iteration, internal iteration, lazy iteration, and data-structure-specific variants.
- Choose an appropriate policy when the data source changes or resources need to be released.

## Participating Roles

The Iterator pattern separates data management from controlling a traversal pass. In the classic model, there are five roles:

| Role | Responsibility | Question the Role Answers |
|---|---|---|
| `Aggregate` | Declares the iterator creation operation. | How do I request a traversal? |
| `ConcreteAggregate` | Manages data and creates an iterator suited to the storage structure. | How is the data organized and which iterator can traverse it? |
| `Iterator` | Declares the traversal protocol, usually checking for the next element and retrieving it. | What is the client allowed to do with a traversal? |
| `ConcreteIterator` | Implements the traversal algorithm and holds the state of one concrete traversal. | Where is the next element located and how should state transition? |
| `Client` | Requests an iterator, calls protocol operations, and processes each received element. | When should we continue, stop, or process each element? |

In Java, `Iterable<E>` typically plays the `Aggregate` role; `Iterator<E>` is the iterator interface. A collection class such as `Playlist` or `Catalog` plays the `ConcreteAggregate` role, while the object returned from `iterator()` is the `ConcreteIterator`. The `Client` may be a business method, a `for-each` loop, or a data processing component.

It is important not to move traversal state into a shared variable on the aggregate. The aggregate manages data; the iterator manages the position or auxiliary structure for its own traversal pass. Thus, two clients can traverse the same aggregate independently.

## End-to-End Collaboration Sequence

The typical flow begins when the client calls the factory method `iterator()` on the aggregate. The aggregate constructs a concrete iterator, initializes the necessary state, and returns the iterator to the client. Then the client loops over two operations: asking whether elements remain and retrieving the next element.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as ConcreteAggregate
    participant I as ConcreteIterator
    C->>A: iterator()
    A->>I: create iterator with initial state
    I-->>A: new iterator
    A-->>C: return Iterator
    loop Each traversal step
        C->>I: hasNext()
        I->>I: check traversal state
        I-->>C: true or false
        opt If element remains
            C->>I: next()
            I->>A: read element (if needed)
            A-->>I: current element
            I->>I: update cursor
            I-->>C: return element
        end
    end
    Note over C,I: When hasNext() returns false, the client ends the loop
```

The diagram depicts the logical collaboration; not every iterator has to call back into the aggregate on every step. An array iterator may hold a reference to the array and read directly. A tree iterator may keep a stack of nodes to visit. A snapshot iterator may traverse a copy created at initialization. In all cases, the client uses the exact same protocol.

### Step 1: Client Requests a Traversal

The client calls `aggregate.iterator()`. This is the creation point for an object with dedicated state. The aggregate decides how to initialize it based on the data structure and chosen traversal policy.

For a list, the initial state may be a cursor at index zero. For an in-order binary tree traversal, the iterator may prepare a stack containing the path to the next node. For a graph, it may need a queue and a set of visited vertices. The client does not need to know those details.

A standard design returns a new iterator for each `iterator()` call, preventing traversals from sharing a cursor. A single-use data source, such as an event stream or query cursor, may have different constraints; in that case, the API must explicitly document that it can only be traversed once.

### Step 2: Iterator Starts Before the First Element

Once created, the iterator has not returned any elements yet. It stores enough information to locate the first element when the client calls `next()`. State may be an index, a current node, a stack, a queue, a snapshot, or a buffer for a lazily generated element.

Do not assume a cursor is always an integer. A linked-list iterator usually holds a reference to the next node; a tree iterator may keep multiple nodes in a stack; a query-result iterator may hold an offset within a data buffer.

### Step 3: Client Queries `hasNext()`

`hasNext()` answers whether another element can be retrieved. This call must not cause the client to lose an element. If the client calls `hasNext()` multiple times consecutively and the underlying data source has not changed, the result must remain consistent and the subsequent `next()` call must still return the expected next element.

A lazy iterator may need to read one value ahead to know whether more data exists. When doing so, it must store the pre-read value in a buffer. Subsequent `hasNext()` calls simply check the buffer without asking the source to produce another element or discarding the pending value.

### Step 4: Client Calls `next()` to Retrieve an Element

When `hasNext()` returns `true`, the client calls `next()`. The iterator retrieves the next element according to the defined traversal order, updates its internal state so the following call advances further, and returns the element to the client.

If no elements remain, `next()` must throw `NoSuchElementException`. You should not return `null` to signal the end, because `null` can be valid data in some collections. `hasNext()` and `next()` have two separate roles: checking whether continuation is possible and executing a single traversal step.

### Step 5: Client Processes the Element and Decides Whether to Continue

The client receives the value and runs business logic: displaying, summing, filtering, writing to a file, or forwarding to another component. Afterward, the client queries `hasNext()` again. The client may stop early once a condition is satisfied, such as finding a target item or collecting enough results.

The iterator does not need to know how the client processes elements. Conversely, the client does not need to know what auxiliary structure the iterator used to locate the next element. This is the core collaboration boundary of the pattern.

### Step 6: Ending the Traversal

When `hasNext()` returns `false` and the data source has not changed in a way that extends traversal, the loop finishes. For a stable collection, the iterator is in an exhausted state; subsequent `hasNext()` calls keep returning `false`, and `next()` continues throwing `NoSuchElementException`. For weakly consistent iterators or mutable sources, rely on the specific contract rather than assuming every iterator sees the same terminal state.

Java's standard `Iterator` interface does not have a `close()` operation. For iterators traversing an in-memory collection, no separate cleanup step is usually needed. If an iterator holds external resources such as a database cursor, file, or connection, the API must define how to close those resources. You can provide an iterator type extending `AutoCloseable`, or use an abstraction with an explicit lifecycle like `Stream` inside `try-with-resources`. Do not assume exiting a `for-each` loop automatically closes every resource held by an iterator.

## Java Collaboration Example

The `Playlist` example below (Java 10 or later due to `List.copyOf`) creates an iterator with an independent cursor. Each call to `iterator()` snapshots the track list at iterator creation time. Thus, an ongoing traversal is unaffected by later track additions; a new iterator sees the new data.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Playlist implements Iterable<String> {
    private final List<String> tracks = new ArrayList<>();

    public void add(String title) {
        tracks.add(title);
    }

    @Override
    public Iterator<String> iterator() {
        List<String> snapshot = List.copyOf(tracks);

        return new Iterator<>() {
            private int cursor;

            @Override
            public boolean hasNext() {
                return cursor < snapshot.size();
            }

            @Override
            public String next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return snapshot.get(cursor++);
            }
        };
    }
}
```

You can clearly observe iterator creation timing and how two iterators maintain two independent cursors:

```java
Playlist playlist = new Playlist();
playlist.add("Prelude");
playlist.add("Main Theme");

Iterator<String> first = playlist.iterator();
Iterator<String> second = playlist.iterator();

System.out.println(first.next()); // Prelude
System.out.println(first.next()); // Main Theme

playlist.add("Postlude");

// second holds a snapshot created before the new track was added.
while (second.hasNext()) {
    System.out.println(second.next());
}

// A new iterator created after the addition will see the new track.
for (String title : playlist) {
    System.out.println(title);
}
```

In this example, `Playlist` is the concrete aggregate; `iterator()` is the creation point; the anonymous object is the concrete iterator; `cursor` is the traversal state; and the code calling `next()` and `hasNext()` is the client. `List.copyOf` creates an unmodifiable structural snapshot and rejects `null` elements; it is a shallow copy, so mutable objects inside are still shared. The example assumes only a single thread modifies `Playlist` while creating the snapshot; `ArrayList` itself and this copy operation are not safe for concurrent access. If multiple threads are involved, synchronization must be added or a data structure with an appropriate concurrency policy must be chosen.

## External vs. Internal Iteration

Two common collaboration styles differ in which side controls each step of traversal.

| Traversal Style | Who Controls Progress | Java Example | When Appropriate |
|---|---|---|---|
| External iteration | Client actively calls `hasNext()` and `next()`. | Using `Iterator` directly, or a `for-each` loop where the client controls breaking out. | Need early termination, interleaving multiple traversals, or exact control over when elements are pulled. |
| Internal iteration | Aggregate or pipeline accepts an action to perform and controls stepping through elements. | `Iterable.forEach(...)`, `Stream.forEach(...)`, `map`, `filter`, `reduce`. | Want concise expression of data processing operations and to delegate coordination to the abstraction. |

External iteration example:

```java
Iterator<String> iterator = playlist.iterator();
while (iterator.hasNext()) {
    String title = iterator.next();
    if (title.equals("Main Theme")) {
        break; // Client decides to stop early.
    }
    System.out.println(title);
}
```

Internal iteration example:

```java
playlist.forEach(System.out::println);

playlist.stream()
        .filter(title -> title.startsWith("P"))
        .forEach(System.out::println);
```

In Java, `Iterable.forEach` may be implemented internally using an iterator, yet the client only passes the action to perform. With the Stream API, the pipeline describes the processing stages and the stream orchestrates element consumption. Internal iteration expresses operations at a higher level; external iteration gives the client direct cursor control.

## ConcreteIterator Variants

The external interface can stay identical while internal state and algorithms change with the data structure.

### Index-Based vs. Node-Based Cursor

For arrays or random-access lists, the iterator can hold an index `cursor`. For linked lists, it can hold a reference to the next node. The node-based approach avoids searching from the head on every element fetch. The client does not need to know about this choice.

### Tree and Graph Iterators

An iterator traversing a tree in pre-order, in-order, or post-order can keep a stack to remember the path. Breadth-first traversal typically uses a queue. Graph iterators usually also need a set of visited vertices to avoid infinite loops around cycles.

Each traversal order is a distinct policy. You can provide separate factory methods like `preOrderIterator()` and `breadthFirstIterator()`, or pass a traversal strategy into the aggregate. API names should clarify the order because order can directly affect business outcomes.

### Live vs. Snapshot Iterators

An iterator reading directly from the data source observes collection state according to the implementation's policy. With fail-fast collections like `ArrayList`, structural modifications outside the iterator are typically detected and may throw `ConcurrentModificationException`; this mechanism is only best-effort.

A snapshot iterator traverses a copy captured at a point in time. `CopyOnWriteArrayList` is an example: the iterator traverses an array snapshot and does not see subsequent changes. This is useful for read-heavy, write-rare workloads, though copying increases memory and write cost.

Some concurrent collections like `ConcurrentHashMap` provide weakly consistent iterators. The iterator can observe some updates occurring during traversal without representing a consistent snapshot. Therefore, the API must explicitly state whether traversal reflects new updates.

### Read-Only vs. Modifiable Iterators

Read-only iterators do not provide removal operations. Standard Java `Iterator` has `remove()`, which is optional; implementations that do not support it can throw `UnsupportedOperationException`. `ListIterator` extends traversal to two directions and may support `add()` or `set()`.

If an iterator permits modification, the contract must specify exactly which operations are valid after each `next()` or `previous()`. For example, `Iterator.remove()` can only be called once after a `next()` call; calling it before `next()` or repeatedly without a new `next()` causes `IllegalStateException`.

## Responsibility Boundaries When the Data Source Changes

The aggregate owns the data and decides the policy for providing iterators. The concrete iterator enforces that policy; the client abides by the published contract. Three common policies are:

| Policy | Responsibility and Behavior |
|---|---|
| Fail-fast | The iterator checks for certain external structural modifications and may throw `ConcurrentModificationException`. This is a best-effort bug-detection mechanism, not a thread lock. |
| Snapshot | The iterator continues traversing the created copy; subsequent aggregate changes do not affect that traversal. |
| Weakly consistent | The iterator permits concurrent updates and may reflect partial changes; traversal does not necessarily correspond to a single point-in-time state. |

Clients should not infer a policy from a class name or from a single run not throwing an exception. Read the collection's contract. If you need consistent results, choose a snapshot or proper synchronization. If concurrent updates are required, use a collection designed for that purpose. Do not rely on fail-fast to prevent race conditions.

## Common Collaboration Mistakes

| Design Mistake | Consequence | Fix |
|---|---|---|
| Aggregate keeps a single iterator and returns it to every client | Two clients mutate each other's cursor; the second traversal may start mid-way or already exhausted. | Create an independent iterator per traversal, unless the API explicitly documents a single-use source. |
| Client directly accesses internal arrays, nodes, or indices | Client becomes coupled to storage layout and changing the data structure becomes hard. | Move next-element retrieval into the iterator. |
| `hasNext()` drops an element or increments the cursor on every call | Repeated checks skip elements. | Keep `hasNext()` idempotent; if look-ahead is needed, store the element in a buffer. |
| `next()` returns `null` when exhausted | Cannot distinguish a `null` element from termination state. | Throw `NoSuchElementException` when exhausted. |
| Iterator does not state source modification policy | Client does not know whether adding/removing during traversal is allowed. | Document fail-fast, snapshot, weakly consistent, or other rules. |
| Iterator holds external resources with no way to close them | Cursors, files, or connections may leak when the client stops early. | Design a lifecycle with `close()` or use a resource-managing abstraction. |

## How to Review an Iterator Design

When reviewing an implementation, trace a concrete traversal and answer these questions:

1. Which method does the client call to obtain an iterator? Does the factory return fresh traversal state?
2. What state does the concrete iterator store: index, node, stack, queue, snapshot, or buffer?
3. Can `hasNext()` be called multiple times without losing an element?
4. Does `next()` return the right next element, update state, and throw `NoSuchElementException` when exhausted?
5. Can two iterators on the same aggregate advance independently?
6. Are the traversal order and collection modification policy clearly documented?
7. If the client stops early, how are resources held by the iterator released?

You can test with scenarios such as: empty aggregate; single element; repeated `hasNext()` calls; `next()` after exhaustion; creating two iterators; modifying the collection between traversal steps; and stopping early when the iterator holds resources. For modifiable iterators, add cases calling `remove()` or `ListIterator.add()`/`set()` out of sequence.

## Conclusion

The Iterator collaboration flow starts when the client asks the aggregate to create a traversal. The concrete iterator initializes its own state, answers `hasNext()`, supplies elements via `next()`, and signals completion when no elements remain. The client only controls the traversal pace and processes values; together, the aggregate and iterator hide the storage structure and step transition algorithm. When selecting a variant, clarify who drives the loop, how cursor state is represented, the traversal order, the source update policy, and resource lifecycles.
