# Role of `Iterable<T>` and the `iterator()` Method

In Java, `Iterable<T>` is the contract for an object that can provide a traversal over elements of type `T`. The `iterator()` method creates and returns an `Iterator<T>`, the object responsible for holding the current position in the traversal. By separating these two roles, a collection can provide a standard way to traverse its elements without clients needing access to its internal storage structure.

`Iterable<T>` is typically implemented by a collection that can be traversed multiple times, while `Iterator<T>` represents a specific traversal. For a reusable collection, each call to `iterator()` should return a new iterator with independent state. This convention allows multiple clients to traverse the same collection without shifting each other's cursors.

## Objectives

After this lesson, you will be able to:

- Explain the role of `Iterable<T>` and the `iterator()` method.
- Distinguish the responsibilities of `Iterable<T>` from those of `Iterator<T>`.
- Describe how the `for-each` loop works with an `Iterable<T>` object.
- Design a custom collection that provides a new iterator for each traversal.
- Explain independent state between iterators and policies when a collection is modified.
- Write tests for repeatability, ordering, and edge cases.

## What is Iterable<T>?

`Iterable<T>` belongs to `java.lang` and defines the minimal contract for an object to be traversed using the enhanced `for` loop:

```java
public interface Iterable<T> {
    Iterator<T> iterator();
}
```

The declaration above expresses a type relationship: if an object implements `Iterable<String>`, its `iterator()` method must provide an `Iterator<String>`. The client receives elements of the exact type `String` without manual casting.

Collections in Java such as `List<T>`, `Set<T>`, and `Queue<T>` implement `Iterable<T>` through the `Collection<T>` hierarchy. Therefore, clients can traverse them using the same syntax:

```java
List<String> names = List.of("An", "Bình", "Chi");

for (String name : names) {
    System.out.println(name);
}
```

The client only needs to know that the object can provide an iterator. It does not need to know whether the collection uses an array, linked list, hash table, or another structure.

## Distinguishing Iterable<T> and Iterator<T>

The two interfaces are related but handle two different responsibilities:

| Component | Role | State Held |
|---|---|---|
| `Iterable<T>` | Represents an element source that can provide an iterator | Typically does not hold a traversal cursor |
| `iterator()` | Entry point to create or obtain an iterator for a traversal | Determines how a traversal is initialized |
| `Iterator<T>` | Performs a sequential traversal | Holds the current position and related state |
| Client | Requests the next element and processes it | May hold one or more separate iterators |

`Iterator<T>` has the core operations:

- `boolean hasNext()`: returns `true` if there are remaining elements to retrieve.
- `T next()`: returns the next element; if no elements remain, throws `NoSuchElementException`.
- `void remove()`: an optional operation to remove the last element returned. Implementations that do not support removal may throw `UnsupportedOperationException`.
- `forEachRemaining(Consumer<? super T> action)`: processes the remaining elements in traversal order.

The relationship can be visualized as follows:

```mermaid
flowchart LR
    A[Client] -->|requests iterator| B[Iterable<T>]
    B -->|iterator()| C[Iterator<T>]
    A -->|hasNext() / next()| C
    C -->|returns T| A
```

A collection can outlive many traversals. Each iterator represents a separate traversal progress, typically starting from the first element according to the collection's rules.

## Contract of the iterator() Method

The `iterator()` method is the connection point between the collection and the client. When designing a custom collection, you must clearly define:

1. Where the iterator starts: the beginning of the list, the highest-priority element, or a selected position.
2. Element order: insertion order, by key, chronological, or according to domain rules.
3. Modification policy: whether the traversal is fail-fast, a snapshot, or observes changes under a live contract.
4. Mutation permission: whether the iterator supports `remove()` or is read-only.
5. Reusability: whether each call to `iterator()` creates a new traversal or the source is single-use.

For a typical collection that can be traversed repeatedly, the design should create a new iterator on each call:

```java
Iterator<T> first = collection.iterator();
Iterator<T> second = collection.iterator();
```

These two iterators should have independent cursors. If client A has already read the first element, client B can still start from the first element of its own traversal.

You must distinguish a design convention from what the interface type enforces. The `Iterable<T>` contract requires the `iterator()` method to return an iterator, but the interface itself does not express a universal guarantee that every implementation must create a new, independent, or repeatable iterator. Some stream-like data sources may only be usable once. Therefore, a reusable custom collection should clearly document and test its policy of returning a new iterator.

## How Does the for-each Loop Work?

With an object implementing `Iterable<T>`, the enhanced `for` loop uses `iterator()`, then calls `hasNext()` and `next()` until there are no elements left.

Example:

```java
for (String name : names) {
    System.out.println(name);
}
```

The loop above can be understood through its semantically equivalent form:

```java
for (Iterator<String> iterator = names.iterator();
     iterator.hasNext(); ) {
    String name = iterator.next();
    System.out.println(name);
}
```

The compiler translates the enhanced `for` loop on an `Iterable` into operations using an iterator. The source expression is evaluated to obtain an iterator for the loop; each loop has its own iterator. This syntax helps clients focus on processing elements rather than manually managing cursors.

Arrays also work with enhanced `for`, but the translation mechanism for arrays is based on index and array length, without calling `Iterable.iterator()`. This lesson focuses on the case where the traversal source implements `Iterable<T>`.

### Iterable.forEach()

Since Java 8, `Iterable<T>` also has a default method `forEach(Consumer<? super T> action)`. This method applies an action to each element in the order provided by the iterator:

```java
names.forEach(name -> System.out.println(name.toUpperCase()));
```

Each call to `forEach` performs a traversal. For a reusable custom collection, repeated calls must follow the documented iterator policy. If the source is single-use, clients need to know that before calling it again.

On the iterator side, `forEachRemaining(action)` processes the remaining elements from the current cursor position. When this method finishes, the iterator has consumed the rest of the traversal.

## Designing a Reusable Custom Collection

The following example defines `Playlist<T>`, a simple collection storing items in insertion order. The class implements `Iterable<T>`, provides a method to add elements, and returns a read-only iterator. Each call to `iterator()` creates a new iterator.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class Playlist<T> implements Iterable<T> {
    private final List<T> items = new ArrayList<>();

    public void add(T item) {
        items.add(Objects.requireNonNull(item, "item"));
    }

    public int size() {
        return items.size();
    }

    @Override
    public Iterator<T> iterator() {
        return Collections.unmodifiableList(items).iterator();
    }
}
```

Some design decisions in the example:

- `Playlist<T>` implements `Iterable<T>`, so it can be used in a `for-each` loop.
- The internal list is `private`; clients cannot access it directly to break the structure.
- `iterator()` creates a new iterator over an unmodifiable wrapper. The iterator's cursor is created independently at the beginning of the list.
- Calling `remove()` on the iterator throws `UnsupportedOperationException`, because modifying the playlist must go through the collection's API.
- The wrapper does not create a data snapshot. The iterator reads from the underlying list and exhibits the fail-fast behavior of `ArrayList`'s iterator when detecting structural modification outside the iterator.

Returning a new iterator keeps the state of two traversals separate. However, independent cursor state does not mean the underlying data is copied or safe when multiple threads modify it concurrently. If the playlist is structurally modified while an iterator is active, that iterator may throw `ConcurrentModificationException`. The fail-fast mechanism is best-effort bug detection, not synchronization.

## Reusing Traversals and Independent State

Consider a playlist with three items A, B, and C. Two iterators are created from the same playlist:

```java
Playlist<String> playlist = new Playlist<>();
playlist.add("A");
playlist.add("B");
playlist.add("C");

Iterator<String> first = playlist.iterator();
Iterator<String> second = playlist.iterator();

System.out.println(first.next());  // A
System.out.println(first.next());  // B
System.out.println(second.next()); // A
```

After two calls to `next()` on `first`, the cursor of `first` is at C. The cursor of `second` is still at A because the two iterators do not share traversal state.

Similarly, a collection can be traversed again with a second loop:

```java
for (String item : playlist) {
    System.out.println(item);
}

for (String item : playlist) {
    System.out.println(item);
}
```

Each loop calls `playlist.iterator()` to get an iterator for that pass. This is the expected behavior of a typical reusable collection.

You should not store a shared iterator in a field and return that same object every time:

```java
// Error-prone design: all clients share the same cursor.
private Iterator<T> sharedIterator;

@Override
public Iterator<T> iterator() {
    return sharedIterator;
}
```

In that case, one client reading elements changes the position seen by another client. After one traversal finishes, the next pass may receive an exhausted iterator. Store the data in the collection and create separate iterator state for each traversal.

## Modifying the Collection During Traversal

Having a new iterator with an independent cursor does not determine how it reacts to data changes. This policy depends on the implementation:

| Policy | Typical Behavior | What Must Be Documented |
|---|---|---|
| Fail-fast | Certain structural changes outside the iterator may cause the next operation to throw `ConcurrentModificationException` | Which operations invalidate the iterator |
| Snapshot | The iterator traverses a copy of the elements made at creation time | Shallow or deep copy; new data does not appear in the current pass |
| Live | The iterator reads underlying data in its current state | How additions/removals affect an active traversal |
| Weakly consistent | Iterators of some concurrent collections observe concurrent data under a specific contract | Whether new elements may be visible, which elements may be missed, and what ordering guarantees exist |

The `Playlist<T>` example above uses `ArrayList`'s iterator through an unmodifiable wrapper. Adding an item to the playlist after an iterator is created may cause the next `next()` operation to throw `ConcurrentModificationException`. You should not rely on this exception to coordinate multiple threads; if concurrent access is needed, design proper synchronization or choose a concurrent data structure with an appropriate contract.

If you want each traversal to have stable data, you can replace iterator creation with a snapshot:

```java
@Override
public Iterator<T> iterator() {
    return List.copyOf(items).iterator();
}
```

This approach requires importing `java.util.List`, creates an unmodifiable copy at the time `iterator()` is called, and does not reflect subsequent additions or removals. `List.copyOf` rejects `null` elements; if the collection must allow `null`, another snapshot mechanism must be chosen. A snapshot of an object list is also typically a shallow copy.

## Testing a Custom Iterable with JUnit 5

Tests should verify the behavior the collection documents, especially traversal order, repeatability, and independence between iterators.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class PlaylistTest {
    @Test
    void enhancedForVisitsItemsInInsertionOrder() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("A");
        playlist.add("B");
        playlist.add("C");

        List<String> actual = new ArrayList<>();
        for (String item : playlist) {
            actual.add(item);
        }

        assertEquals(List.of("A", "B", "C"), actual);
    }

    @Test
    void eachIteratorHasAnIndependentCursor() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("A");
        playlist.add("B");

        Iterator<String> first = playlist.iterator();
        Iterator<String> second = playlist.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void collectionCanBeTraversedMoreThanOnce() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("A");
        playlist.add("B");

        List<String> firstPass = new ArrayList<>();
        List<String> secondPass = new ArrayList<>();
        playlist.forEach(firstPass::add);
        playlist.forEach(secondPass::add);

        assertEquals(List.of("A", "B"), firstPass);
        assertEquals(firstPass, secondPass);
    }

    @Test
    void emptyIteratorHasNoNextElement() {
        Playlist<String> playlist = new Playlist<>();
        Iterator<String> iterator = playlist.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void iteratorDoesNotAllowRemoval() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("A");
        Iterator<String> iterator = playlist.iterator();
        iterator.next();

        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertEquals(1, playlist.size());
    }

    @Test
    void structuralChangeIsDetectedByAnExistingIterator() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("A");
        Iterator<String> iterator = playlist.iterator();

        playlist.add("B");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void hasNextCanBeCalledRepeatedlyWithoutAdvancing() {
        Playlist<String> playlist = new Playlist<>();
        playlist.add("A");
        Iterator<String> iterator = playlist.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
        assertFalse(iterator.hasNext());
    }
}
```

These tests cover important contracts:

| Test | What Is Verified |
|---|---|
| `enhancedForVisitsItemsInInsertionOrder` | `for-each` receives the exact elements in the exact order |
| `eachIteratorHasAnIndependentCursor` | Two iterators do not share a cursor |
| `collectionCanBeTraversedMoreThanOnce` | The collection creates a new traversal when `forEach` is called again |
| `emptyIteratorHasNoNextElement` | An empty iterator returns `false` and `next()` throws the proper exception |
| `iteratorDoesNotAllowRemoval` | A read-only iterator API does not allow removing elements |
| `structuralChangeIsDetectedByAnExistingIterator` | Structural modification is detected by the underlying iterator under the fail-fast policy |
| `hasNextCanBeCalledRepeatedlyWithoutAdvancing` | `hasNext()` does not advance the cursor |

## Common Design Mistakes

- **Confusing Iterable with Iterator:** the collection is the source providing traversals; the iterator holds the cursor for a specific traversal.
- **Returning the same shared iterator:** clients interfere with each other's positions and a subsequent traversal may already be exhausted.
- **Exposing the internal collection:** clients can mutate data outside the rules that the custom collection intends to enforce.
- **Not documenting repeatability:** a single-use data source may not behave like a repeatedly traversable collection.
- **Assuming every iterator supports remove:** this is an optional operation; implementations may throw `UnsupportedOperationException`.
- **Treating fail-fast as thread-safe:** `ConcurrentModificationException` does not replace locks or concurrent data structures.
- **Not testing a second loop:** a collection sharing an iterator may pass the first traversal but fail when the client traverses it again.

## Summary

`Iterable<T>` defines an object that can provide an iterator via `iterator()`; `Iterator<T>` holds the state of a traversal and provides operations to retrieve elements. The `for-each` loop on an `Iterable` uses an iterator behind the scenes, so a custom collection only needs to implement this contract to support standard traversal syntax. For a reusable collection, create a new iterator with an independent cursor on each call, keep internal data encapsulated, and clearly document the policy when the collection changes.