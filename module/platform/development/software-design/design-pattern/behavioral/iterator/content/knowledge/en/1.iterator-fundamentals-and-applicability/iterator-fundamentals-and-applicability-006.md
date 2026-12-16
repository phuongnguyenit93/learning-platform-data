# Benefits of Encapsulating Storage Structure and Reducing Client Code Coupling

*Chapter: Fundamentals and Applicability of the Iterator Pattern*

In module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, the Iterator pattern is used to sequentially traverse elements without client code needing to know how data is stored internally. This lesson focuses on that design benefit: the collection object manages data and provides a way to start traversal, while client code works only with each returned element.

## 1. The Problem When Client Code Knows Too Much About Storage Structure

Suppose a program needs to print song titles in a playlist. If client code directly receives an `ArrayList`, it can traverse by index:

```java
List<String> tracks = new ArrayList<>();
tracks.add("Spring");
tracks.add("New Day");

for (int index = 0; index < tracks.size(); index++) {
    System.out.println(tracks.get(index));
}
```

This style works well for `ArrayList`, because accessing an element by index typically has O(1) complexity. But if the internal structure is replaced with `LinkedList`, `get(index)` must walk through nodes to find the element. Traversing the entire list by calling `get` repeatedly can cost O(n²), even though the program's purpose is merely to read each song in sequence.

A deeper problem arises when the data-holding class exposes internal arrays, concrete lists, linked nodes, or internal manipulation methods. Client code may then:

- Depend on access mechanisms such as indices, node pointers, or internal keys.
- Re-implement the logic for finding the next element in multiple places.
- Require modification whenever the storage structure or traversal algorithm changes.
- Accidentally rely on implementation details that were never promised in the API.

This is unnecessary coupling. Client code usually only needs to know what the next element is, not which array slot it occupies or which node it is linked to.

## 2. Iterator Creates a Boundary Between Traversal and Storage

Iterator separates two responsibilities:

1. **The collection** owns the data, controls the storage structure, and creates a traversal object.
2. **The iterator** holds traversal state, determines the next element, and provides that element through a unified interface.

Client code calls the Iterator interface's operations to retrieve each element. It does not directly access internal fields or nodes.

```mermaid
flowchart LR
    Client["Client code"] -->|"iterator(), hasNext(), next()"| Cursor["Iterator<T>"]
    Aggregate["Collection / Iterable<T>"] -->|"creates iterator"| Cursor
    Cursor -->|"accesses in its own way"| Storage["Internal storage structure"]
```

In Java, the two commonly encountered interfaces are:

- `Iterable<T>` represents an object capable of providing an iterator via `iterator()`.
- `Iterator<T>` represents a traversal pass. `hasNext()` indicates whether elements remain; `next()` returns the next element and advances traversal state.

The `for-each` loop uses the `Iterable` mechanism:

```java
for (String track : playlist) {
    System.out.println(track);
}
```

Semantically, the loop above is equivalent to obtaining an iterator and then calling `hasNext()` and `next()` until no elements remain. Because client code only needs the `Iterable<String>` contract, it does not have to know whether the iterator walks an array, a linked list, or another structure.

## 3. Example: A Playlist Hiding Its Linked Node Structure

The following example implements a `Playlist` using a singly linked list. The `Node` class and the `head` and `tail` references are all private details. Outside callers only see the ability to add songs and traverse via `Iterable<String>`.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class Playlist implements Iterable<String> {
    private static final class Node {
        private final String value;
        private Node next;

        private Node(String value) {
            this.value = value;
        }
    }

    private Node head;
    private Node tail;

    public void add(String value) {
        Node node = new Node(value);
        if (head == null) {
            head = node;
        } else {
            tail.next = node;
        }
        tail = node;
    }

    @Override
    public Iterator<String> iterator() {
        return new Iterator<String>() {
            private Node current = head;

            @Override
            public boolean hasNext() {
                return current != null;
            }

            @Override
            public String next() {
                if (!hasNext()) {
                    throw new NoSuchElementException("Playlist has no more elements");
                }

                String value = current.value;
                current = current.next;
                return value;
            }
        };
    }
}
```

Client code does not need to know that `Playlist` has `head`, `tail`, or `Node`:

```java
Playlist playlist = new Playlist();
playlist.add("Spring");
playlist.add("New Day");

for (String track : playlist) {
    System.out.println(track);
}
```

`iterator()` creates a new traversal object with its own `current` cursor. Therefore, two traversals have independent state:

```java
Iterator<String> first = playlist.iterator();
Iterator<String> second = playlist.iterator();

System.out.println(first.next());  // Spring
System.out.println(first.next());  // New Day
System.out.println(second.next()); // Spring
```

Advancing `first` does not advance `second`. This is an important benefit when multiple parts of the code need to traverse the same collection in separate passes.

## 4. Dependencies That Are Reduced

When the public API only requires `Iterable<T>` or returns `Iterator<T>`, the collection class can change how it stores data while most client code remains intact.

| Aspect | When Exposing Storage Structure | When Providing an Iterator |
|---|---|---|
| Element access | Client code may rely on indices or internal nodes | Client code requests the next element |
| Structure change | May force updates to loops and algorithms on the caller side | Usually requires changes only to the collection and iterator implementation |
| Traversal state | May be shared or duplicated across multiple code blocks | Each iterator holds its own traversal state |
| Responsibility | Client code must know how to step to the next element | Collection and iterator manage traversal |

Key benefits include:

### 4.1. Hiding Data Representation

The collection class can store elements in an array, linked list, tree, or fetch them sequentially from a data source. As long as the traversal contract remains stable, calling code does not need to change with the internal representation.

### 4.2. Reducing Coupling Between Classes

Client code depends on a small contract (`Iterable`/`Iterator`) rather than a concrete implementation class. This makes replacing storage strategies, internal refactoring, and independent component testing easier.

### 4.3. Centralizing Traversal Logic

Rules for finding the next element reside inside the iterator. If the structure is a tree or graph, the iterator can encapsulate depth-first or breadth-first traversal algorithms; the caller still simply consumes elements one by one. Multiple traversal orders can also be offered via separate iterators.

### 4.4. Supporting Multiple Independent Traversals

Each call to `iterator()` can create its own cursor. One piece of code can traverse from start to finish while another performs its own pass, provided the collection's data-modification policy allows it.

## 5. Iterator Does Not Eliminate All API Commitments

Hiding the storage structure does not mean client code no longer depends on any characteristics. The API must still clearly document what callers are allowed to rely on:

- **Traversal order:** if callers need a stable order, the collection class must commit to that order. Switching from one structure to another can alter order if the contract does not specify it.
- **Complexity:** Iterator hides the access mechanism, but does not automatically guarantee all operations have the same cost. If performance matters, document the traversal and element-retrieval costs.
- **Modification during traversal:** some iterators in Java standard collections have a fail-fast mechanism and may throw `ConcurrentModificationException` when detecting structural modifications outside the iterator. This is a best-effort bug-detection mechanism, not a thread-synchronization guarantee.
- **Removal capability:** `Iterator.remove()` is an optional operation; iterators that do not support it can throw `UnsupportedOperationException`.
- **Random access:** if an algorithm genuinely requires index-based access or moving backward, `Iterable` alone may not suffice. In that case, choose a richer contract such as `List` or `ListIterator`, and accept depending on those capabilities.

Therefore, the goal is to expose the exact level of abstraction callers need. If an API only needs sequential traversal, callers should not be forced to depend on a concrete storage type.

## 6. When to Apply

Iterator is particularly useful when:

- An object contains multiple elements and wants to keep its storage structure private.
- Storage representation may change in the future without wanting to modify data-consuming components.
- Multiple traversal methods are needed over the same data, such as forward, reverse, filtered, or tree traversal.
- Processing functions should accept `Iterable<T>` to work with multiple data sources sharing the same traversal contract.

There is no need to add a custom iterator class if standard collections already provide the exact behavior required. Likewise, do not force every operation into sequential traversal when the problem truly needs index-based lookup, key-based updates, or random access.

## 7. Verifying Contracts and Edge Cases

When implementing or using an iterator, verify at least the following scenarios:

| Case | What to Verify |
|---|---|
| Empty collection | `hasNext()` returns `false` from the start |
| Single element | `next()` returns that element; the next call indicates no more elements |
| Multiple elements | Each element is returned once in the committed order |
| Calling `next()` after exhaustion | Throws `NoSuchElementException` per the `Iterator` contract |
| Calling `iterator()` multiple times | Each iterator starts an independent traversal |
| Modifying collection during traversal | Behavior adheres to documented policy; do not assume an iterator is always thread-safe |
| Changing storage structure | Client code relying only on the public contract continues to work |

A useful design check is to replace the internal storage with a different structure, then re-run the same client code. If calling code must be modified solely because the storage representation changed, review whether the API is leaking implementation details.

## Conclusion

Iterator encapsulates traversal state and algorithms behind a small interface. The collection retains control over storage; client code simply receives elements in the published order. This boundary reduces coupling, eases implementation changes, and allows multiple independent traversals, while still requiring the API to clearly specify ordering, performance, and data modification policies.
