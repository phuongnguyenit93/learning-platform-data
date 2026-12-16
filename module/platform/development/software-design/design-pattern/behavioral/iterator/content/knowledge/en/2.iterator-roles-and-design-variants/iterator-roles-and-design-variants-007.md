# Multiple Independent Iterators on the Same Collection

In the **Iterator Roles, Collaboration, and Design Variants** chapter of module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, we examine a common scenario: multiple pieces of code need to traverse the same collection, yet each must maintain its own progress. The Iterator pattern solves this by placing the state of each traversal inside a separate iterator object, while the iterators can still read from data managed by one collection.

## 1. Why Are Multiple Iterators Needed?

Suppose an application has a list of books in a library. One component is displaying the list from start to finish; another needs to search for a specific book; at the same time, a report also needs to traverse the entire list. If all of them shared a single traversal cursor, each time one component read the next element, it would shift the position seen by the others. The traversals would interfere with each other.

With the Iterator pattern, the collection provides one iterator per traversal. Each iterator manages its own state—such as current position, the most recently returned element, and whatever information is needed to determine the next element. Iterators can advance at different rates without altering each other's cursors.

It is important to distinguish between **independent traversal state** and **independent data**:

- Independent traversal state: each iterator has its own cursor and progress.
- Shared data: iterators may reference the same collection and read the same elements.
- Data copies: exist only when the design explicitly creates a snapshot or copy; creating a new iterator does not by itself imply copying the collection.

## 2. Roles of the Collection and Iterator

In the Iterator pattern structure, responsibilities for multiple traversals are divided as follows:

| Role | Responsibility with Multiple Traversals |
|---|---|
| Aggregate | Provides the entry point to create an iterator. |
| Concrete Aggregate | Manages data and creates a new iterator for each traversal request. |
| Iterator | Defines traversal operations such as `hasNext()` and `next()`. |
| Concrete Iterator | Holds the cursor and private state of a specific traversal. |
| Client | Can create, hold, and use multiple iterators without knowing the storage structure. |

In Java, `Iterable<E>` usually serves as the traversable collection interface; the `iterator()` method supplies an `Iterator<E>` object. The standard implementation creates a new iterator instance on each call to `iterator()`. Each instance keeps its own state, while the underlying data remains managed by the collection.

## 3. Example: Two Iterators Advancing Independently

The `Shelf` class below stores an unmodifiable list of books after creation. Each time `iterator()` is called, it returns the list's iterator, which has its own cursor. The example uses `List.copyOf`, available since Java 10, to create an immutable list from the input data.

```java
import java.util.Collection;
import java.util.Iterator;
import java.util.List;

final class Shelf implements Iterable<String> {
    private final List<String> books;

    Shelf(Collection<String> books) {
        this.books = List.copyOf(books);
    }

    @Override
    public Iterator<String> iterator() {
        return books.iterator();
    }
}
```

Two iterators can be interleaved:

```java
Shelf shelf = new Shelf(List.of("Dune", "Solaris", "Neuromancer"));

Iterator<String> first = shelf.iterator();
Iterator<String> second = shelf.iterator();

System.out.println(first.next());  // Dune
System.out.println(first.next());  // Solaris
System.out.println(second.next()); // Dune
System.out.println(second.next()); // Solaris
System.out.println(first.next());  // Neuromancer
```

The output shows that `first` has reached `Neuromancer`, while `second` has only read up to `Solaris`. Calling `next()` on `first` does not change `second`'s position. Both read the `books` list, yet each iterator instance maintains its own progress.

Progress after each operation can be represented as follows:

| Operation Just Performed | `first` Will Read Next | `second` Will Read Next |
|---|---|---|
| Created both iterators | `Dune` | `Dune` |
| `first.next()` | `Solaris` | `Dune` |
| `first.next()` | `Neuromancer` | `Dune` |
| `second.next()` | `Neuromancer` | `Solaris` |
| `second.next()` | `Neuromancer` | Exhausted |

This table illustrates the next read position, not a separate copy of the data for each iterator.

## 4. Multiple Iterators Enable Nested Traversal Loops

An obvious use case is nested loops. With an `Iterable` object capable of creating new iterators, each `for-each` loop receives its own iterator:

```java
List<String> shelves = List.of("Science", "History");
Shelf shelf = new Shelf(List.of("Dune", "Solaris"));

for (String section : shelves) {
    for (String book : shelf) {
        System.out.println(section + ": " + book);
    }
}
```

The inner loop starts a fresh traversal on `shelf` each time the outer loop moves to the next section. Thus, both sections traverse starting from the first book. If `Shelf.iterator()` returned a pre-created shared iterator, the second pass might start mid-list or have no remaining elements. That would break standard expectations when using `Iterable` in nested loops.

Multiple iterators are also useful when components have different lifecycles. For instance, a UI component can pause after a few `next()` calls and resume later; a reporting component can still traverse the entire dataset using its own iterator.

## 5. Avoid Sharing a Single Stateful Iterator

A design mistake is storing a single iterator inside the collection and returning that same object on every `iterator()` call:

```java
// Demonstrates a problematic design; do not use for an Iterable needing multiple traversals.
private final Iterator<String> sharedIterator = books.iterator();

@Override
public Iterator<String> iterator() {
    return sharedIterator;
}
```

In this design, callers receive the exact same object. If the first component calls `next()`, the second component also sees the advanced cursor. The second traversal does not start from the beginning, and nested loops can miss data.

For an `Iterable` representing a repeatedly traversable data source, the proper design creates a new iterator on each `iterator()` call. If a data source can truly only be read once—such as a consumable stream—the API should make that single-use nature explicit rather than leading callers to believe multiple independent traversals can be started.

## 6. Multiple Iterators Do Not Mean the Collection Is Copied

Consider two iterators over the same `ArrayList`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

System.out.println(first.next());  // An
System.out.println(second.next()); // An
```

Both iterators start at the beginning of the list. However, both reference `names`. If the underlying data changes, each iterator's behavior depends on the contract of that collection and iterator.

With `ArrayList`, iterators are best-effort fail-fast. If one iterator structurally modifies the list via its own `remove()`, the other iterator may detect a structural modification outside its own traversal and throw `ConcurrentModificationException` on a subsequent operation. `hasNext()` is not necessarily where the change is detected; do not rely on a specific call deterministically throwing the exception. Java documentation also emphasizes that fail-fast is not a synchronization mechanism and cannot guarantee detection of all concurrent modifications.

Practical rules:

- Do not structurally modify a collection directly while traversing with an iterator, unless the collection's contract permits it.
- If you need to remove an element via a standard iterator and the operation is supported, use that iterator's own `remove()` after a valid `next()` call.
- Do not assume `remove()` on the first iterator updates the internal state of the second iterator.
- Check the collection type's documentation to see whether its iterator is fail-fast, snapshot, or weakly consistent.

## 7. Sharing Iterators Across Threads

Each iterator having its own cursor does not make the underlying collection object safe for multithreaded access. Two separate issues must be considered:

1. **Iterator state:** if two threads simultaneously call `next()` on a single iterator, they contend over the same cursor state. Do not share a stateful iterator across threads unless the API commits to supporting it.
2. **Collection data:** two different iterators may still read the same mutable collection. One thread modifying data while another traverses can cause errors or inconsistent results depending on the collection's contract.

Common approaches include:

- **Immutable data:** create an immutable snapshot and share that snapshot; each thread creates its own iterator on the snapshot. The `Shelf` example above uses `List.copyOf`.
- **Synchronization:** use the same lock for both traversal and mutation if the application requires a consistent view.
- **Concurrent collections:** select a data type with a traversal contract suited to your application. Some concurrent collection iterators are weakly consistent, meaning they may reflect some changes made after the iterator was created, according to the specific collection's rules.
- **On-demand snapshots:** copy data when starting work if a stable traversal is needed and memory and copy time are acceptable.

No single choice fits every application. The decision depends on whether data is allowed to change while being read, whether new changes need to be visible, and whether the cost of taking a snapshot is acceptable.

## 8. Each Iterator Can Carry Its Own Traversal Strategy

Independent iterators do not have to traverse in the same way. A collection can provide multiple iterator factory methods for different purposes, such as:

- A forward iterator traversing from start to end.
- A reverse iterator traversing from end to start, if the data structure supports it.
- A filtering iterator returning only elements matching a condition.
- A paginated iterator loading or emitting one batch of elements at a time.

Each strategy must maintain its own state. For example, a filtering iterator can hold the next matching element already found so `hasNext()` does not lose it; a paginated iterator can hold the page number and offset within the current page. These details are hidden behind the iterator interface, allowing clients to use different traversal styles without depending on storage layout.

When creating multiple iterators with different strategies over the same mutable data, clearly define whether iterators see the same data version or each uses its own snapshot. This is part of the API contract and should not be left for users to guess.

## 9. Testing Iterator Independence

An iterator might work properly when used alone yet still have bugs when multiple clients traverse simultaneously. Therefore, test independence between traversals alongside regular `hasNext()` and `next()` tests.

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShelfTest {
    @Test
    void iteratorsKeepIndependentPositions() {
        Shelf shelf = new Shelf(List.of("Dune", "Solaris", "Neuromancer"));
        Iterator<String> first = shelf.iterator();
        Iterator<String> second = shelf.iterator();

        assertEquals("Dune", first.next());
        assertEquals("Solaris", first.next());

        // The second iterator still starts from the first element.
        assertEquals("Dune", second.next());

        // The first iterator's progress is unchanged by the second iterator.
        assertEquals("Neuromancer", first.next());
        assertEquals("Solaris", second.next());
        assertFalse(first.hasNext());
    }
}
```

Scenarios to include in your test suite:

| Scenario | What to Verify |
|---|---|
| Creating two iterators consecutively | Both start according to the collection's contract. |
| Advancing the first iterator multiple times | The second iterator's cursor does not advance on its own. |
| Interleaving two iterators | Each iterator returns the right order and does not skip elements read by the other. |
| Nesting two `for-each` loops | Each inner loop starts a fresh traversal as expected. |
| Creating an iterator on an empty collection | Exhaustion behavior matches the contract, typically `hasNext()` returning `false`. |
| Modifying collection structure during traversal | Behavior matches the specific contract; do not assume every iterator reacts identically. |
| Multiple threads reading the same source | Data sharing and synchronization satisfy the application's consistency requirements. |

## Key Takeaways

- Each traversal needs an iterator with its own state; multiple iterators can read the same collection concurrently.
- `iterator()` should normally create a new iterator to support independent traversals and nested loops.
- Independent cursors do not mean data is copied. Changes to the underlying collection can affect other iterators according to the collection's contract.
- Do not share a stateful iterator across multiple threads if it is not designed to support concurrent access.
- Test by creating at least two iterators, advancing them interleaved, and verifying that one iterator's position does not affect the other's.
