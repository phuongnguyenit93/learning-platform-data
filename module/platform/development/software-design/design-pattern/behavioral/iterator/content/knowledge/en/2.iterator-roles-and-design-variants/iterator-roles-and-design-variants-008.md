# Traversal Order, Modification Rights, and Lifecycle Are Per-Iterator Decisions

*Chapter: Iterator Roles, Collaboration, and Design Variants*

In module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, the Iterator pattern helps client code traverse elements sequentially without knowing the internal storage structure. However, a common traversal interface does not mean every iterator behaves the same way. Each implementation must clearly define element return order, collection modification rights, and how the iterator reacts when data changes during traversal.

Some examples use `List.of`, supported since Java 9.

These three decisions directly shape how clients use an iterator. One iterator may be read-only in insertion order; another may move backward, permit removing the last returned element, or traverse a snapshot captured at the start. Good design makes those policies explicit through the collection and iterator contracts.

## 1. Roles in Iterator Design

The Iterator pattern typically involves four design roles plus a consumer side:

- **Aggregate:** advertises how to create an iterator.
- **Concrete Aggregate:** manages elements and creates an iterator matching the traversal style it supports.
- **Iterator:** defines the traversal operations clients can invoke.
- **Concrete Iterator:** holds traversal state and implements the order, modification rights, and data consistency policy.
- **Client:** requests an iterator and consumes elements through the published contract.

In Java, `Iterable<T>` typically fills the traversable aggregate role via its `iterator()` method, while `Iterator<T>` defines the basic traversal contract. Collections such as `ArrayList`, `LinkedHashSet`, or `TreeSet` provide concrete iterators whose behavior suits each collection type.

```mermaid
flowchart LR
    Client["Client"] -->|"iterator()"| Aggregate["Iterable<T>"]
    Aggregate -. "implemented by" .-> ConcreteAggregate["Concrete Collection"]
    ConcreteAggregate -->|"creates iterator"| ConcreteIterator["Concrete Iterator"]
    ConcreteIterator -. "conforms to" .-> Iterator["Iterator<T>"]
    ConcreteIterator -->|"reads / updates per policy"| Data["Collection Data"]
```

A collection can provide multiple traversal options. For instance, a tree can support pre-order, in-order, and post-order traversal; a list can support forward and reverse traversal. Each concrete iterator keeps its own state to execute the requested variant accurately.

## 2. Traversal Order Is Part of the Contract

`Iterator<T>` only specifies how to ask whether elements remain and retrieve the next element. The interface itself does not impose a universal order across all collections. Order depends on the collection's contract and how the concrete iterator is implemented.

| Java Collection | Guaranteed Traversal Order |
|---|---|
| `ArrayList`, `LinkedList` | Element order in the list, from start to end |
| `LinkedHashSet` | Defined link order, insertion order by default |
| `TreeSet` | Natural order or the configured `Comparator` |
| `HashSet` | No specific traversal order guaranteed |

For example, both snippets below use `Iterator<String>`, yet the order means different things because the collections establish different policies:

```java
Set<String> insertionOrder = new LinkedHashSet<>();
insertionOrder.add("C");
insertionOrder.add("A");
insertionOrder.add("B");

Set<String> sortedOrder = new TreeSet<>();
sortedOrder.add("C");
sortedOrder.add("A");
sortedOrder.add("B");

insertionOrder.forEach(System.out::println); // C, A, B
sortedOrder.forEach(System.out::println);    // A, B, C
```

If clients require a stable order, the API must explicitly state that order. Do not rely on an accidental order observed from `HashSet` or `HashMap`; that order can change with data, implementation, or runtime version.

### 2.1. A Collection Can Provide Multiple Order Variants

For `List`, `ListIterator` supports traversal in both directions. The iterator starts at a specified position; if started at `list.size()`, the client can step backward from the end of the list:

```java
List<String> stages = List.of("draft", "review", "publish");
ListIterator<String> cursor = stages.listIterator(stages.size());

while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
// publish, review, draft
```

For trees or graphs, variants can represent different algorithms such as depth-first search (DFS), breadth-first search (BFS), or returning only nodes matching a predicate. The client picks the variant suited to its need while structural details remain managed by the collection.

## 3. Modification Rights During Traversal

An iterator must advertise what the client is permitted to do to the data. Behavior falls into three groups:

1. **Read-only:** the iterator yields elements without allowing removal or replacement through the iterator.
2. **Controlled removal:** the iterator allows removing the element just returned.
3. **Bidirectional modification:** the iterator supports adding, replacing, or removing elements at the traversal position.

### 3.1. `Iterator.remove()` Removes the Most Recently Returned Element

In Java, `Iterator.remove()` is an optional operation. On iterators supporting removal, it deletes the element most recently returned by `next()`. Each `next()` call permits only one corresponding `remove()`. Calling `remove()` before `next()`, or calling it twice consecutively without a new `next()`, throws `IllegalStateException`.

```java
List<String> jobs = new ArrayList<>(
    List.of("done", "running", "done", "queued")
);

Iterator<String> cursor = jobs.iterator();
while (cursor.hasNext()) {
    String job = cursor.next();
    if (job.equals("done")) {
        cursor.remove();
    }
}

System.out.println(jobs); // [running, queued]
```

Here, the iterator updates the collection in a way supported by the collection. The client does not remove directly on `jobs` while the iterator is traversing. Doing so avoids desynchronizing traversal state in collections with fail-fast iterators.

If an iterator does not support removal, `remove()` throws `UnsupportedOperationException`. For example, iterators of certain immutable collections or snapshot iterators do not allow mutating the collection.

### 3.2. `ListIterator` Supports Adding and Replacing

`ListIterator<E>` extends `Iterator<E>` for lists. Besides `hasNext()` and `next()`, it provides `hasPrevious()`, `previous()`, `nextIndex()`, `previousIndex()`, `add(E)`, and `set(E)`.

- `add(value)` inserts an element at the current cursor position; the new element sits before the element that `next()` will return next.
- `set(value)` replaces the element most recently returned by `next()` or `previous()`.
- `remove()` deletes the most recently returned element, following similar state rules as `Iterator`.

The following example replaces step `review` with `approval`, then inserts step `notify` right after it:

```java
List<String> stages = new ArrayList<>(
    List.of("draft", "review", "publish")
);

ListIterator<String> cursor = stages.listIterator();
while (cursor.hasNext()) {
    String stage = cursor.next();
    if (stage.equals("review")) {
        cursor.set("approval");
        cursor.add("notify");
    }
}

System.out.println(stages); // [draft, approval, notify, publish]
```

`ListIterator` lets the client modify the list right at the active traversal position without manually managing indices. However, these modification operations can still be unsupported by a specific list implementation, in which case they throw `UnsupportedOperationException`.

### 3.3. Separating Read Access and Modification Rights

An API can expose only `Iterable<T>` for users to traverse while keeping mutation rights behind domain methods such as `addTask`, `completeTask`, or `removeTask`. This design limits what clients can do and protects collection invariants.

For example, `Collections.unmodifiableList(source)` creates a view that forbids modification through that view. Iterators obtained from the view cannot remove elements. This is an unmodifiable view, not a snapshot: valid changes made to `source` can still be observed through the view, and the iterator remains subject to the underlying collection's traversal policy.

## 4. Lifecycle and Data State During Traversal

An iterator typically holds its own cursor or state. Calling `iterator()` again generally creates a new traversal starting per the collection's rules. Once an iterator reaches the end, `hasNext()` returns `false`; calling `next()` afterward must throw `NoSuchElementException`. The `Iterator` interface has no reset operation.

More importantly, an iterator can observe changing data under different policies. Three common behaviors are fail-fast, weakly consistent, and snapshot.

### 4.1. Fail-Fast: Detecting Structural Changes Outside the Iterator

Iterators of `ArrayList` and many standard collections use a fail-fast mechanism. If the collection is structurally modified during traversal in a way not supported by the iterator, the iterator may throw `ConcurrentModificationException`.

```java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi", "Dung"));

for (String name : names) {
    if (name.equals("Binh")) {
        names.remove(name); // may cause the iterator to fail-fast
    }
}
```

The `for-each` loop uses an iterator underneath. Thus, removing directly on `names` inside the loop can cause the iterator to detect a structural change. If you need to remove during traversal, use `Iterator.remove()` when supported, or an appropriate method like `removeIf`.

Fail-fast is a best-effort bug-detection mechanism. Java documentation does not treat `ConcurrentModificationException` as a thread-synchronization guarantee or concurrency control mechanism; programs must not rely on the exception deterministically occurring to ensure correctness.

### 4.2. Weakly Consistent: Allowing Traversal During Concurrent Updates

Some concurrent collections, such as views of `ConcurrentHashMap`, provide weakly consistent iterators. The iterator may observe some changes occurring after traversal began, continues traversing as the collection updates, and does not throw `ConcurrentModificationException` merely because of those updates.

This is useful when multiple threads must read and update data concurrently. In exchange, the traversal does not represent a point-in-time consistent snapshot. Clients must not assume they will see all new updates or an atomic state of the collection.

### 4.3. Snapshot: Traversing a Snapshot Taken at Iterator Creation

`CopyOnWriteArrayList` uses a snapshot iterator. The iterator holds a reference to the array state at creation time; subsequent updates allocate a new array state without altering the contents currently being traversed by the iterator.

```java
CopyOnWriteArrayList<String> listeners =
    new CopyOnWriteArrayList<>(List.of("A", "B"));

Iterator<String> snapshot = listeners.iterator();
listeners.add("C");

while (snapshot.hasNext()) {
    System.out.println(snapshot.next());
}
// The current iterator only traverses A, B.

System.out.println(listeners); // [A, B, C]
```

A snapshot iterator does not reflect elements added after it was created. It also does not support `remove()`. This policy fits when reads need stability and writes are infrequent, since `CopyOnWriteArrayList` write operations must copy the array.

### 4.4. Comparing Consistency Policies

| Policy | External Changes During Traversal | Typical Behavior | Appropriate When |
|---|---|---|---|
| Fail-fast | May be detected | May throw `ConcurrentModificationException` | Catching improper collection modifications early in single-threaded flows |
| Weakly consistent | Permitted concurrently | Continues traversing, may see partial updates | Multiple threads need concurrent traversal and updates |
| Snapshot | Do not alter the active traversal snapshot | Iterator continues seeing state from creation time | Stable reads are needed while underlying data continues changing |

No policy is universally best. Design must select the behavior matching consistency requirements, performance, read/write frequency, and the complexity clients can accept.

## 5. Iterator Lifecycle and External Resources

Standard `Iterator` has no `close()` method. For iterators that only hold a cursor to an in-memory collection, this usually causes no issue: once the client drops references to the iterator, the object can be reclaimed by Java's memory management.

A data source may need to hold external resources such as files, sockets, or database cursors. If an iterator itself opens and holds such resources, the plain `Iterator` interface does not tell the client when to close them. The design must advertise an explicit lifecycle, such as providing an object implementing `AutoCloseable` or a closeable `Stream`-style API.

For example, when iterating lines from `Files.lines`, you must close the stream using `try-with-resources`. Obtaining an iterator from the stream does not replace the responsibility to close the stream:

```java
try (Stream<String> lines = Files.lines(Paths.get("input.txt"))) {
    Iterator<String> cursor = lines.iterator();
    while (cursor.hasNext()) {
        System.out.println(cursor.next());
    }
}
```

In this example, the `try` block closes the `Stream` after traversal finishes, even if an exception occurs. If you design a custom iterator that reads from external resources, document who owns the resource, who closes it, and what happens if the client stops traversing mid-way.

## 6. Choosing an Iterator Variant by Requirement

Java interfaces and collections provide different levels of capability. Choosing the right type helps the API express exactly what the client requires:

| Type | Primary Capability | Points to Consider |
|---|---|---|
| `Iterable<T>` | Supplies an iterator for traversal with `for-each` | Does not describe modification rights or specific order; check the collection's contract |
| `Iterator<T>` | Forward traversal via `hasNext()` and `next()`; may support `remove()` | No reverse traversal or reset |
| `ListIterator<T>` | Bidirectional traversal, position queries, add, replace, and remove | Lists only; modification operations may be unsupported |
| `Enumeration<T>` | Legacy forward-traversal interface, primarily read-only | No `remove()`; often seen in older Java APIs |
| `Spliterator<T>` | Element traversal, splittable work, and source characteristics | Useful for sequential/parallel processing; contract and characteristics must be considered separately |

When designing an API, answer these questions before selecting a variant:

1. Is the order stable and meaningful to the business domain? Are multiple traversal orders needed?
2. Is the client read-only, or allowed to remove, add, or replace elements?
3. Can data change during traversal? Does the client need fail-fast, weakly consistent, or snapshot behavior?
4. Does each iterator have independent state? Once exhausted, how should the client start a new traversal?
5. Does the iterator hold external resources requiring closure? Who is responsible for ending that lifecycle?

## 7. Edge Cases to Test

When implementing an iterator or publishing a new variant, test these scenarios:

| Scenario | Outcome or Contract to Verify |
|---|---|
| Empty collection | `hasNext()` returns `false`; `next()` throws `NoSuchElementException` |
| Single element | Element is returned exactly once; iterator is then exhausted |
| Repeated `hasNext()` calls | Does not skip or consume elements |
| Out-of-order `remove()` | Throws `IllegalStateException` per contract when no valid element was just returned |
| Read-only iterator | Modification operations are unsupported and throw `UnsupportedOperationException` |
| `ListIterator` at start or end | `hasPrevious()` / `hasNext()` accurately reflect cursor position |
| Collection modified outside iterator | Behavior matches published fail-fast, weakly consistent, or snapshot policy |
| Creating two iterators | Each traversal maintains separate state per the collection's contract |
| Stopping traversal mid-way | External resources, if any, are still closed properly |

An easy-to-use iterator is one with a consistent, predictable, and well-documented policy. Clients need to know the order elements are returned, how data can be modified, and how concurrent changes take effect. Those decisions define the concrete Iterator variant and preserve the boundary between the collection and consuming code.
