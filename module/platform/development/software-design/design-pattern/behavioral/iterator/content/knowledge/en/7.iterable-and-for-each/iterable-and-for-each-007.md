# Distinguishing Repeatable Sources from Single-Pass Iterators

In the **`Iterable<T>`, `for-each` Loop, and Traversal Reuse** chapter of the `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR` module, we need to distinguish two things that are often confused: a data source that can create multiple traversals and an iterator object holding the state of a specific traversal. The Iterator pattern separates how elements are retrieved from how they are stored; understanding this boundary helps choose the right API type for re-readable lists, file-reading cursors, query results, or single-consumption data streams.

## 1. `Iterable<T>` Is a Source Providing Iterators

In Java, `Iterable<T>` represents an object that can provide an iterator via the `iterator()` method:

```java
public interface Iterable<T> {
    Iterator<T> iterator();
}
```

An `Iterable` object typically represents a collection or data source. Clients request an iterator when they want to start a traversal. With common collections such as `List`, each call to `iterator()` creates a new iterator, starting at the beginning of the list with its own cursor state.

```java
List<String> names = List.of("An", "Bình", "Chi");

Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

System.out.println(first.next());  // An
System.out.println(first.next());  // Bình
System.out.println(second.next()); // An
```

`first` has advanced past two elements, yet `second` still starts at `An`. Both iterators read the same list, but each iterator keeps its own state. Creating a new iterator does not mean copying the list; it merely creates a new traversal over that data source.

With a repeatable data source, each call to `iterator()` needs to provide a new iterator or a new cursor with an appropriate starting state. That is what enables clients to traverse multiple times, nest loops, or let multiple components track separate progress.

## 2. `Iterator<T>` Is the Cursor of a Single Traversal

`Iterator<T>` holds the state of a specific traversal. The key operations are:

- `hasNext()` checks whether there is a next element.
- `next()` returns the next element and advances the iterator state.
- `remove()` is an optional operation to remove the element most recently returned by `next()`.

Once an iterator has passed through all elements, it is in an exhausted state. The `Iterator` interface has no standard operation to reset the cursor to the beginning. Calling `hasNext()` continues to return `false`; calling `next()` continues to throw `NoSuchElementException`.

```java
Iterator<String> cursor = names.iterator();

while (cursor.hasNext()) {
    System.out.println(cursor.next());
}

System.out.println(cursor.hasNext()); // false
// cursor.next() now throws NoSuchElementException.
```

If you want to start over on a repeatable source, request a new iterator from the source:

```java
Iterator<String> anotherCursor = names.iterator();
System.out.println(anotherCursor.next()); // An
```

You cannot reset the old `cursor` by calling `iterator()` on it; `iterator()` is a method of the `Iterable` object, while `cursor` is an `Iterator` object.

## 3. How Do a Repeatable Source and a Single-Pass Cursor Differ?

| Characteristic | Repeatable Source | Single-Pass Iterator |
|---|---|---|
| Represents | A collection or source that can create new read passes | Progress of one specific read pass |
| Starting point | Can request a new iterator to restart | Starts at the cursor's current state |
| State | Typically does not store a single shared traversal cursor | Has its own cursor and state |
| Multiple traversals | Can create multiple iterators, per the source's contract | One iterator only advances along its own pass |
| Examples | `List`, immutable collections, in-memory data structures | An `Iterator` object, file cursor, or sequentially read result |

The key point is that an iterator can only advance once even when its source can be traversed repeatedly. For instance, a `List` can provide multiple iterators; each iterator cannot return to the beginning after exhaustion, but you can call `list.iterator()` again to start a new pass.

Conversely, a source such as a cursor reading data from a connection or an event stream might not be able to replay old data. Once elements have been consumed, the source might only continue from the new position. To replay, the application must have a separate mechanism such as storing a snapshot, re-reading the original source, or creating a new query session.

## 4. Implementing a Repeatable `Iterable`

The following example wraps an immutable list. Each call to `iterator()` obtains a new iterator from the internal list:

```java
import java.util.Collection;
import java.util.Iterator;
import java.util.List;

final class ReusableNames implements Iterable<String> {
    private final List<String> values;

    ReusableNames(Collection<String> values) {
        this.values = List.copyOf(values);
    }

    @Override
    public Iterator<String> iterator() {
        return values.iterator();
    }
}
```

Clients can traverse multiple times:

```java
ReusableNames names = new ReusableNames(List.of("An", "Bình", "Chi"));

for (String name : names) {
    System.out.println(name);
}

for (String name : names) {
    System.out.println(name);
}
```

Both loops start from `An`, because each loop requests a new iterator. `List.copyOf` creates an immutable copy of the element references from the input collection; it does not automatically deep-copy element objects. In this example with `String`, that is appropriate because `String` is immutable.

## 5. The `for-each` Loop Uses `Iterable`

With an object implementing `Iterable<T>`, Java allows using the `for-each` loop:

```java
for (String name : names) {
    System.out.println(name);
}
```

Conceptually, the compiler translates this loop into obtaining an iterator, checking `hasNext()`, and calling `next()`:

```java
for (Iterator<String> iterator = names.iterator(); iterator.hasNext(); ) {
    String name = iterator.next();
    System.out.println(name);
}
```

The second snippet clarifies that on each execution of the loop, `iterator()` is called once to get the cursor for that loop. When the loop ends, the corresponding iterator has been consumed. A subsequent `for-each` loop only restarts from the beginning if `names.iterator()` provides a new iterator.

The `for-each` loop also supports Java arrays, but arrays do not implement `Iterable`. The compiler handles arrays by index; therefore, do not infer that every object usable with `for-each` is an `Iterable`.

An `Iterator` itself is also not a direct target of `for-each`. If you only have an iterator, use a `while` loop with `hasNext()` and `next()`, or wrap the source in an `Iterable` with a clearly defined contract.

## 6. An `Iterable` Returning the Same Iterator Exhibits Single-Pass Behavior

Consider the following implementation:

```java
final class OneShotNames implements Iterable<String> {
    private final Iterator<String> cursor;

    OneShotNames(Collection<String> values) {
        this.cursor = values.iterator();
    }

    @Override
    public Iterator<String> iterator() {
        return cursor;
    }
}
```

This object returns the exact same cursor on every call to `iterator()`. The first loop consumes the cursor. The second loop receives the same cursor already at the end, so it prints no elements:

```java
OneShotNames source = new OneShotNames(List.of("An", "Bình"));

for (String name : source) {
    System.out.println(name); // An, Bình
}

for (String name : source) {
    System.out.println(name); // No elements
}
```

This is an API prone to surprise because the `Iterable` type usually leads clients to expect they can request a new traversal. If a source is genuinely single-use, express that clearly in its name, documentation, and API contract. A simple approach is to return `Iterator<T>` directly from the cursor-creating method, so callers understand they are receiving a specific traversal.

If you must represent a one-shot source as an `Iterable`, you can check the second request and throw an exception instead of silently returning an exhausted cursor:

```java
final class ExplicitOneShot<T> implements Iterable<T> {
    private final Iterator<T> cursor;
    private boolean claimed;

    ExplicitOneShot(Iterator<T> cursor) {
        this.cursor = cursor;
    }

    @Override
    public Iterator<T> iterator() {
        if (claimed) {
            throw new IllegalStateException("This source only supports a single traversal");
        }

        claimed = true;
        return cursor;
    }
}
```

This is an illustrative example of a one-shot contract, not a thread-safe shared collection. The `claimed` variable would need synchronization if multiple threads might request the iterator concurrently. In new API design, if only providing a single cursor, returning `Iterator<T>` directly usually expresses intent more clearly.

## 7. Re-Traversability Does Not Imply Snapshot or Concurrency Safety

Creating a new iterator on each `iterator()` call only speaks to cursor state. It does not guarantee the underlying data is immutable, does not guarantee two iterators see the same version of data, and does not make the collection safe when multiple threads modify it simultaneously.

For example, `ArrayList` normally creates an independent iterator for each `iterator()` call, but its iterator is best-effort fail-fast. If the list structure is modified outside the iterator during traversal, the next operation may throw `ConcurrentModificationException`. This mechanism helps catch certain programming bugs; it is not a locking mechanism and does not guarantee detecting all concurrent changes.

If multiple stable traversals are needed, create a snapshot first:

```java
List<String> snapshot = List.copyOf(mutableNames);

for (String name : snapshot) {
    // Traversal over the snapshot.
}

for (String name : snapshot) {
    // A new iterator over the same snapshot.
}
```

This snapshot does not reflect changes after creation time. If observing fresh data is needed, create a new snapshot or use a data structure with an appropriate concurrency contract. Some concurrent collections provide weakly consistent iterators; read the specific collection's documentation to know how the iterator sees changes.

## 8. Choosing the API Type Based on Data Lifecycle

| Situation | Appropriate API | Reason |
|---|---|---|
| In-memory list needing multiple traversals | `Iterable<T>` or `Collection<T>` | Each pass can obtain a new iterator. |
| Single sequential processing pass in a method | `Iterator<T>` | API clearly expresses a stateful cursor. |
| Reading an event stream or open cursor | Iterator or dedicated cursor API | Data is consumed as it progresses, possibly non-replayable. |
| Needing to repeat reading an external source | Provider creating a new source, e.g. `Supplier<Stream<T>>` | Each call to the provider creates a new read session per contract. |
| Needing multiple traversals over the same data version | Immutable snapshot implementing `Iterable<T>` | Each pass gets a new iterator over stable data. |

Java's `Stream<T>` is also a single-use abstraction: once a terminal operation has consumed a stream, that same stream cannot be reused for another pipeline. If you need to rerun a pipeline, create a new stream from the source or use a supplier that creates a new stream, rather than storing a consumed stream.

## 9. Testing Repeatability

Tests should verify both cases: that the source can create new traversals and that an individual iterator does not automatically rewind to the beginning.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ReusableNamesTest {
    @Test
    void eachIteratorStartsAtTheBeginning() {
        ReusableNames names = new ReusableNames(List.of("An", "Bình"));
        Iterator<String> first = names.iterator();
        Iterator<String> second = names.iterator();

        assertEquals("An", first.next());
        assertEquals("Bình", first.next());
        assertFalse(first.hasNext());

        assertEquals("An", second.next());
        assertEquals("Bình", second.next());
        assertFalse(second.hasNext());
    }

    @Test
    void enhancedForCanTraverseReusableSourceTwice() {
        ReusableNames names = new ReusableNames(List.of("An", "Bình"));
        List<String> firstPass = new java.util.ArrayList<>();
        List<String> secondPass = new java.util.ArrayList<>();

        for (String name : names) {
            firstPass.add(name);
        }
        for (String name : names) {
            secondPass.add(name);
        }

        assertEquals(List.of("An", "Bình"), firstPass);
        assertEquals(firstPass, secondPass);
    }

    @Test
    void oneShotIterableRejectsASecondIteratorRequest() {
        ExplicitOneShot<String> source = new ExplicitOneShot<>(
            List.of("An", "Bình").iterator()
        );

        Iterator<String> cursor = source.iterator();
        assertEquals("An", cursor.next());
        assertEquals("Bình", cursor.next());
        assertFalse(cursor.hasNext());

        assertThrows(IllegalStateException.class, source::iterator);
    }
}
```

In the test snippet, `ReusableNames` and `ExplicitOneShot` are the two classes defined in earlier sections. The first test confirms that two cursors have separate progress. The second test confirms that `for-each` starts a new traversal when the source provides a new iterator. The last test confirms that a one-shot source fails explicitly when a client requests a cursor a second time.

## 10. Checklist When Designing a Traversable Source

- Determine whether the data can be re-read or is only consumed once.
- If the source is repeatable, each call to `iterator()` must provide a new cursor starting per the documented contract.
- Do not store one used iterator as the sole state and return it to all clients if multiple traversals are intended.
- If only providing one cursor, consider returning `Iterator<T>` directly and documenting its lifecycle.
- Clearly explain whether data can change during traversal and under what rules the iterator sees changes.
- Test two independent iterators, two `for-each` loops, an exhausted iterator, and the behavior of requesting a second traversal.

## Summary

`Iterable<T>` is the point for requesting an iterator; `Iterator<T>` is the stateful cursor of a single traversal. An exhausted iterator does not automatically return to the beginning. A repeatable source provides a new iterator when requested, whereas a single-use source must clearly document its consumption semantics. The `for-each` loop obtains an iterator from `Iterable` for each execution, so repeatability depends on how the source implements `iterator()` and the contract it commits to.