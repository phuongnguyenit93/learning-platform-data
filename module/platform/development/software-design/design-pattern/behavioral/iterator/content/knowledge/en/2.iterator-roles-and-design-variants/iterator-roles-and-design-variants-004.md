# Client: Using a Common Protocol Instead of Storage Details

In the Iterator design pattern, the **Client** is the code that needs to read the elements of a collection sequentially. The Client only needs to know how to ask for the next element and how to tell when traversal has finished. It does not need to know whether the data is stored in an array, a linked list, a tree, or an application-specific structure.

To achieve this, the Client works against a common protocol: the collection object provides an Iterator, and the Iterator provides the traversal operations. In Java, the two common interfaces for this protocol are **Iterable<T>** and **Iterator<T>**. When the Client depends only on those interfaces, the internal data organization can change while the consuming code remains unchanged.

## Why Should the Client Not Depend on the Storage Structure?

Suppose an application has a list of tracks. If the Client fetches the internal array directly and manages the index itself, it depends on how `Playlist` stores its data:

~~~java
String[] tracks = playlist.getTracks();
for (int i = 0; i < tracks.length; i++) {
    System.out.println(tracks[i]);
}
~~~

This snippet only works with an API that exposes an array. If `Playlist` switches to a linked list, tree, or structure with a different access mechanism, the Client must change as well. Many Clients doing this will scatter storage details throughout the application.

Even when the Client does not retrieve the raw array, requiring a specialized API like **get(index)** can still impose index-based access. That does not suit every data structure and can incur high cost on a linked list.

Identify the Client's actual need: if it only needs to read elements in sequence, provide sequential traversal. The Client does not need to know how elements are located or how the next element is computed.

## Collaborating Roles

| Role | Responsibility | Typical Java Representation |
| --- | --- | --- |
| Client | Requests a traversal and processes each element received. | A method accepting **Iterable<T>** or using **Iterator<T>**. |
| Aggregate | Defines how the Client requests an Iterator. | The **Iterable<T>** interface with its **iterator()** method. |
| ConcreteAggregate | Provides data and creates an Iterator suited to its structure. | A custom class implementing **Iterable<T>**, or a built-in collection. |
| Iterator | Defines the protocol to check for and retrieve the next element. | The **Iterator<T>** interface. |
| ConcreteIterator | Holds the state of a traversal and executes the concrete traversal algorithm. | The object returned by **iterator()**. |

These roles represent design responsibilities; a project is not required to have classes literally named `Aggregate` or `ConcreteIterator`. A built-in Java collection class can fill the `ConcreteAggregate` role; the iterator object it returns fills the `ConcreteIterator` role.

**Iterable<T>** serves as the collection-side protocol. It tells the Client that an Iterator can be requested. **Iterator<T>** serves as the traverser-side protocol. It tells the Client how to check for and fetch the next element. The two interfaces separate the responsibility of initiating a traversal from the responsibility of executing it.

## How Does the Client Use the Protocol?

An explicit traversal typically has four steps:

1. The Client calls **iterator()** on an `Iterable` object to obtain an `Iterator`.
2. The Client calls **hasNext()** to ask whether any untraversed elements remain.
3. If so, the Client calls **next()** to retrieve the next element. This call advances the Iterator's state.
4. The Client processes the received value and repeats until **hasNext()** returns **false**.

**hasNext()** only checks whether continuation is possible; it does not fetch or consume an element. **next()** is the operation that retrieves the element and moves the traversal cursor. By Java's contract, calling **next()** when no elements remain must throw **NoSuchElementException**.

For example, a Client can accept any data source implementing `Iterable`:

~~~java
static void printAll(Iterable<String> source) {
    Iterator<String> iterator = source.iterator();
    while (iterator.hasNext()) {
        String item = iterator.next();
        System.out.println(item);
    }
}
~~~

A parameter of type **Iterable<String>** expresses exactly what the Client needs: a traversable source of strings. The Client does not need to know whether that source is a `Playlist`, an `ArrayList`, or another collection type. Java's `for-each` loop builds on the same mechanism:

~~~java
static void printAll(Iterable<String> source) {
    for (String item : source) {
        System.out.println(item);
    }
}
~~~

Both styles use the `Iterable`/`Iterator` protocol. The explicit form is useful when you need to control the `Iterator` directly; `for-each` is usually more concise when you only need to traverse from start to finish.

## Java Example: Playlist Hiding an Internal Array

The `Playlist` class below stores tracks in a private array. Both the array and storage index are internal details. The class exposes only the ability to add tracks and create an `Iterator`. Because the Client accepts `Iterable`, it does not depend on the array.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

final class Playlist implements Iterable<String> {
    private String[] tracks;
    private int size;
    private int modCount;

    Playlist(String... initialTracks) {
        Objects.requireNonNull(initialTracks, "initialTracks");
        tracks = Arrays.copyOf(initialTracks, initialTracks.length);
        for (String track : tracks) {
            Objects.requireNonNull(track, "track");
        }
        size = tracks.length;
    }

    void add(String track) {
        Objects.requireNonNull(track, "track");
        if (size == tracks.length) {
            int newCapacity = Math.max(4, tracks.length * 2);
            tracks = Arrays.copyOf(tracks, newCapacity);
        }
        tracks[size++] = track;
        modCount++;
    }

    @Override
    public Iterator<String> iterator() {
        return new Iterator<String>() {
            private int cursor;
            private final int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException(
                        "Playlist changed during iteration");
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor < size;
            }

            @Override
            public String next() {
                checkForComodification();
                if (cursor >= size) {
                    throw new NoSuchElementException();
                }
                return tracks[cursor++];
            }
        };
    }
}

public final class PlaylistClient {
    static void printAll(Iterable<String> source) {
        Iterator<String> iterator = source.iterator();
        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }
    }

    public static void main(String[] args) {
        Playlist roadTrip = new Playlist("First song", "Second song");
        printAll(roadTrip);

        List<String> favorites = Arrays.asList("Quiet song", "Final song");
        printAll(favorites);
    }
}
~~~

Three points are worth noting:

- `Playlist` implements `Iterable` and creates a new `Iterator` each time the Client requests **iterator()**. Each `Iterator` has its own **cursor** variable, so two traversals can start independently.
- The Client accepts only `Iterable`. The same **printAll** method handles both `Playlist` and `List` without downcasting, concrete type checks, or accessing the **tracks** field.
- The algorithm for finding the next element lives in the `Iterator` created by `Playlist`. If storage changes, `Playlist` can replace the internal algorithm without forcing the Client to rewrite its loop.

In the example, **modCount** is incremented when `Playlist` adds a track. The `Iterator` captures this value at creation time and checks it in both **hasNext()** and **next()**. This is a mechanism for detecting structural modification during traversal, discussed further below. It does not make `Playlist` safe for concurrent access across multiple threads.

## Choosing the Right Abstraction Level for Client APIs

The parameter type should accurately reflect the operations the Client needs to perform:

| Parameter Type | When to Use | Capabilities the Client Receives |
| --- | --- | --- |
| **Iterable<T>** | The Client needs to start a sequential traversal itself. | Can call **iterator()** or use `for-each`. Has no size query or index-based access. |
| **Iterator<T>** | Another component has already created the traversal and the Client only consumes remaining elements. | Can call **hasNext()** and **next()** on the exact traversal state passed in. |
| **Collection<T>** or **List<T>** | The Client genuinely needs broader operations such as checking size, adding/removing elements, or indexed access. | Gains operations that `Iterable` does not provide. |
| **ListIterator<T>** | The Client needs bidirectional traversal or element updates in a `List` under the `ListIterator` contract. | Gains **hasPrevious()**, **previous()**, **add()**, **set()**, and related operations. |

Do not declare a parameter as **List<T>** if the Client only needs traversal. A more specific type restricts callers to data sources implementing `List`, even though the operation does not need `List` capabilities. Conversely, do not use `Iterable` if the Client truly needs to add elements or look up elements by index; in that case, pick the interface that expresses the real need.

`Iterable` provides a single default entry point: **iterator()**. For structures with multiple traversal orders—such as a tree requiring pre-order or post-order traversal—the API can provide additional methods like **preOrderIterator()** and **postOrderIterator()**, each returning an `Iterator`. The Client selects the desired order through the public protocol without accessing the tree's internal nodes or links.

Another way to organize this is via an adapter: a class that wraps an existing data structure and implements `Iterable`. The adapter translates **iterator()** into an appropriate traversal. This is useful when you cannot or do not want to modify the original storage class, yet the Client still needs a uniform traversal interface.

## When Structure or Data Changes

Suppose `Playlist` switches from an array to a linked list. The Client can still call **printAll(playlist)** because the `Iterable` contract has not changed. What changes is how `Playlist` creates its `Iterator`: instead of reading **tracks[cursor]**, the `Iterator` can hold a reference to the current node and advance to the next node. The Client does not need to know about that change.

However, preserving the protocol does not automatically guarantee all behaviors stay identical. **Traversal order is part of the observable behavior for the Client.** If the new structure returns elements in a different order, the Client's processing results may differ as well. When changing storage representation, explicitly decide whether traversal order must remain stable.

Behavior when the collection is modified during traversal also depends on the `Iterator`'s design. Common options include:

- **Fail-fast:** The `Iterator` detects certain structural modifications and throws **ConcurrentModificationException**. `ArrayList` uses this kind of detection, though detection is only best-effort. It helps catch common usage errors, not serve as thread synchronization.
- **Snapshot:** The `Iterator` traverses a data snapshot taken at creation time. Later modifications do not change the elements seen by that traversal, though creating snapshots can cost memory and time.
- **Weakly consistent:** Some concurrent collections allow traversal while data changes. The `Iterator` may reflect some changes according to the collection's contract, without necessarily being an exact point-in-time snapshot.
- **Externally synchronized:** The application locks the collection for the entire duration needed for traversal to prevent unwanted edits. This requires careful design to avoid holding locks too long or causing deadlocks.

The `Playlist` example above chooses fail-fast for **add**. If the Client creates an `Iterator` and then adds a track before finishing traversal, the next **hasNext()** or **next()** call detects that **modCount** changed and throws an exception. This illustrates one specific policy; it is not a requirement for every `Iterator`.

In particular, **ConcurrentModificationException does not mean the data structure is thread-safe**. In the example, **modCount**, **size**, and the array are not protected by locks or synchronization. Multiple threads modifying or reading `Playlist` concurrently can still cause race conditions. If concurrent access is needed, choose a concurrent collection, use snapshots, or design synchronization appropriate to your data requirements.

## Limitations of Iterator and the Role of ListIterator

Java's standard `Iterator` supports unidirectional traversal. The **remove()** method is an optional operation; if an `Iterator` does not support removal, calling it throws **UnsupportedOperationException**. Clients should not assume every `Iterator` allows mutating the collection.

When a Client needs to move backward and forward within a `List`, **ListIterator<T>** provides a richer protocol. It can check the previous element with **hasPrevious()**, retrieve the previous element with **previous()**, and support **add()** or **set()** according to the `ListIterator` contract. In return, the Client is requesting `List`-specific capabilities rather than general sequential traversal.

Choose the smallest protocol that meets the need. A Client that simply prints each element should use `Iterable`. A processor handed an existing stream of elements can accept `Iterator`. A list editor that must step backward and replace elements may require `ListIterator`.

## Edge Cases to Test

When implementing or using an `Iterator`, test at least the following scenarios:

| Scenario | What to Verify |
| --- | --- |
| Empty collection | **hasNext()** returns **false**; calling **next()** throws **NoSuchElementException**. |
| Single-element collection | Retrieves that element once; the next check indicates exhaustion. |
| After retrieving the last element | **hasNext()** returns **false**; does not return the last element a second time. |
| Creating two Iterators from the same Iterable | Each `Iterator` has its own state and can traverse independently. |
| Creating an Iterator after adding elements | The new traversal sees data according to the collection's policy. |
| Adding elements after an Iterator is created | Verify the advertised policy; for the example `Playlist`, the next operation throws **ConcurrentModificationException**. |
| Calling **remove()** when unsupported | Verify **UnsupportedOperationException** is thrown per contract. |
| Changing the storage structure | The Client continues using the same protocol and traversal order still meets the API guarantee. |

These checks help catch common bugs: **hasNext()** accidentally dropping an element, **next()** failing to signal exhaustion, multiple Iterators sharing a single cursor, or Clients silently relying on an unpromised order or storage representation.

## Design Self-Check

Before finalizing a traversal API, ask yourself four questions:

1. Does the Client only need sequential traversal, or does it also need size, indexed access, or data mutation?
2. Who creates the `Iterator`, and does each traversal pass have independent state?
3. Are the traversal order and behavior when data changes clearly specified?
4. If an array is replaced by a linked list or tree structure, will Client code continue working through the same protocol?

You can practice by keeping the **printAll(Iterable<String>)** method unchanged, replacing `Playlist`'s storage with a different structure, and implementing the corresponding `Iterator`. If the Client needs no changes while results still honor the advertised order and policy, the boundary between the Client and storage details is placed correctly.
