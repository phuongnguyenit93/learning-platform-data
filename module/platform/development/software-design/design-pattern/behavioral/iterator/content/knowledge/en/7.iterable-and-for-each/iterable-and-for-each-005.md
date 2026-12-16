# Returning a New Iterator on Each Call to iterator()

## Objectives

After this lesson, you will be able to:

- Distinguish the responsibilities of `Iterable<E>` and `Iterator<E>` in Java.
- Explain why a repeatable collection should create a new iterator for each call to `iterator()`.
- Implement per-iterator cursor state instead of storing a shared traversal cursor in the collection.
- Predict the behavior of multiple enhanced for loops, including when nested or interleaved.
- Choose an appropriate policy when data changes: live fail-fast iterators or snapshot iterators.
- Test creating new iterators, repeated traversal, exhausted state, and collection modification.

## Iterable and Iterator Have Different Responsibilities

In Java, `Iterable<E>` represents an object that can provide a traversal. This interface has the method:

~~~java
Iterator<E> iterator();
~~~

`Iterator<E>` represents a specific traversal. It holds the current state and provides operations such as `hasNext()` and `next()`.

They can be distinguished as follows:

| Type | Role | State Typically Held |
|---|---|---|
| `Iterable<E>` | Provides the ability to start a traversal. | Data and storage structure of the collection. |
| `Iterator<E>` | Performs a specific traversal. | Current position, last returned element, and other needed state. |

A collection that can be traversed multiple times typically creates a new iterator each time client code calls `iterator()`. Each iterator starts from the beginning according to the collection's traversal contract and advances independently of other iterators.

For example, a list with three elements A, B, C:

~~~text
Shared list:
[A] -> [B] -> [C]

First traversal:
iterator1: ^ A -> B -> C

Second traversal:
iterator2: ^ A -> B -> C
~~~

Both iterators read the same collection while holding two separate states. When `iterator1` retrieves A and B, `iterator2` can still start at A.

## Why Does Each iterator() Call Need Fresh State?

Imagine a task list management application. One screen needs to display all tasks; another computation needs to count incomplete tasks; another operation needs to find high-priority tasks.

If all operations shared a single traversal cursor, one operation reading data would shift the position seen by another operation. One loop could cause the next loop to skip elements or terminate immediately.

Example of a flawed design:

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class BadTaskList<E>
        implements Iterable<E>, Iterator<E> {

    private final List<E> items = new ArrayList<>();
    private int cursor;

    public void add(E item) {
        items.add(item);
    }

    @Override
    public Iterator<E> iterator() {
        return this;
    }

    @Override
    public boolean hasNext() {
        return cursor < items.size();
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        return items.get(cursor++);
    }
}
~~~

Here, the collection is simultaneously the iterator. The `iterator()` method returns the same object holding `cursor`. Consequently, two calls to `iterator()` do not create two independent traversals.

Suppose the list contains A, B, C:

~~~java
BadTaskList<String> tasks = new BadTaskList<>();
tasks.add("A");
tasks.add("B");
tasks.add("C");

for (String task : tasks) {
    System.out.println(task);
}

for (String task : tasks) {
    System.out.println(task);
}
~~~

The first loop consumes the entire shared state. The second loop receives the same iterator already at the end, so it prints nothing. If the first loop only reads partway, the next loop starts from the remaining position rather than restarting from the beginning.

The fix is to have the collection only manage data, while each `iterator()` call creates a new iterator object with its own cursor.

## Implementing a Collection That Returns a New Iterator on Each Call

The example below creates `TaskList<E>`. The list keeps data in an `ArrayList`; the iterator is a separate object holding `cursor` and the structural version it observes.

~~~java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class TaskList<E> implements Iterable<E> {
    private final List<E> items = new ArrayList<>();
    private int modCount;

    public void add(E item) {
        items.add(item);
        modCount++;
    }

    public int size() {
        return items.size();
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            private int cursor;
            private final int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor < items.size();
            }

            @Override
            public E next() {
                checkForComodification();

                if (cursor >= items.size()) {
                    throw new NoSuchElementException();
                }

                return items.get(cursor++);
            }

            @Override
            public void remove() {
                throw new UnsupportedOperationException(
                    "TaskList only supports traversal"
                );
            }
        };
    }
}
~~~

Each call to `iterator()`, the expression `new Iterator<E>() { ... }` creates a new object. The fields `cursor` and `expectedModCount` belong to that iterator object, so they are not shared with iterators created in other calls.

The collection still owns `items`. The iterator only holds the reading position and uses the necessary methods to retrieve elements. Client code receives the `Iterator<E>` type without needing to know the concrete iterator class.

### Interleaving Two Iterators

~~~java
TaskList<String> tasks = new TaskList<>();
tasks.add("A");
tasks.add("B");
tasks.add("C");

Iterator<String> first = tasks.iterator();
Iterator<String> second = tasks.iterator();

System.out.println(first.next());  // A
System.out.println(first.next());  // B
System.out.println(second.next()); // A
System.out.println(first.next());  // C
System.out.println(second.next()); // B
~~~

The output shows that `first` and `second` advance independently:

| Operation | `first` will return next | `second` will return next |
|---|---|---|
| Create both iterators | A | A |
| `first.next()` returns A | B | A |
| `first.next()` returns B | C | A |
| `second.next()` returns A | C | B |
| `first.next()` returns C | Exhausted | B |
| `second.next()` returns B | Exhausted | C |

If the collection stored `cursor` directly in `TaskList`, this table could not happen: every traversal would modify the same single position.

## How Does Enhanced For Create an Iterator?

With an object implementing `Iterable<E>`, the enhanced for loop is concise syntax for traversing elements:

~~~java
for (String task : tasks) {
    System.out.println(task);
}
~~~

Conceptually, the compiler translates this loop into obtaining an iterator, checking `hasNext()`, and calling `next()`:

~~~java
for (Iterator<String> iterator = tasks.iterator();
     iterator.hasNext(); ) {

    String task = iterator.next();
    System.out.println(task);
}
~~~

For each execution of an enhanced for loop, the source expression is evaluated and an iterator is obtained once. Therefore, two separate loops on the same `Iterable` object invoke `iterator()` separately.

~~~java
for (String task : tasks) {
    display(task);
}

// A new call to iterator(), starting a new traversal.
for (String task : tasks) {
    audit(task);
}
~~~

This allows client code to loop again without manually resetting a cursor. The collection is responsible for creating iterators according to its contract.

### Nested Loops

A clear benefit of independent iterators is the ability to nest two loops over the same `Iterable`:

~~~java
TaskList<String> tasks = new TaskList<>();
tasks.add("A");
tasks.add("B");

for (String outer : tasks) {
    for (String inner : tasks) {
        System.out.println(outer + "-" + inner);
    }
}
~~~

With a new iterator on each `iterator()` call, the inner loop has its own traversal and does not change the outer loop's position. The output consists of:

~~~text
A-A
A-B
B-A
B-B
~~~

If both loops shared one iterator, the inner loop would consume elements needed by the outer loop. The result would miss elements or end prematurely.

Not every object of type `Iterable` guarantees loops can be nested this way. A one-shot data source's contract might only allow consumption in a single pass. For a repeatable collection, returning a new iterator with independent state is the expected behavior and should be tested.

## Creating a New Iterator Object Is Not Enough if State Is Still Shared

A subtle bug is creating a new iterator wrapper where all wrappers read from a single cursor stored in the collection or consume the same single-pass data source.

Example of a flawed design:

~~~java
public final class SharedCursorIterable<E> implements Iterable<E> {
    private final List<E> items;
    private int sharedCursor;

    public SharedCursorIterable(List<E> items) {
        this.items = items;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            @Override
            public boolean hasNext() {
                return sharedCursor < items.size();
            }

            @Override
            public E next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return items.get(sharedCursor++);
            }
        };
    }
}
~~~

Each `iterator()` call creates a new object, but all objects still mutate the same collection's `sharedCursor`. Therefore, they do not have independent state.

Rule to remember: **a new iterator object must own its own traversal state**. It is not just about having different object references; the position and buffered data used for the traversal must also be independent according to the contract documented by the `Iterable`.

For a re-readable data source, the iterator can hold its own index or node reference. For a single-use source such as a socket, input stream, or event generator, multiple iterators might not be able to re-read the same data. In such cases, clearly document its one-shot nature and avoid describing that source as an arbitrarily repeatable collection.

## Data Modification Policies Across Traversals

Having two iterators with separate state does not mean they always see the same version of the data. That depends on the collection's policy.

### Live Iterator with Fail-Fast

The `TaskList` example stores `expectedModCount` when the iterator is created. If elements are added to the collection while the iterator exists, the iterator can detect the difference and throw `ConcurrentModificationException`.

~~~java
TaskList<String> tasks = new TaskList<>();
tasks.add("A");

Iterator<String> iterator = tasks.iterator();
tasks.add("B");

iterator.next(); // ConcurrentModificationException
~~~

A new iterator created after adding B will start from the beginning on the collection's new state:

~~~java
Iterator<String> fresh = tasks.iterator();

System.out.println(fresh.next()); // A
System.out.println(fresh.next()); // B
~~~

The old and new iterators have their own positions, yet the old iterator still obeys the fail-fast policy. Creating a new iterator does not revive the old iterator or automatically reset its state.

Fail-fast is a best-effort mechanism to detect certain modification errors outside the iterator. It does not guarantee detecting all concurrent modifications and does not make the collection thread-safe.

### Snapshot Iterator

If you want each traversal to see a snapshot of the data at the time the iterator was created, the collection can copy the list and return an iterator over the copy:

~~~java
@Override
public Iterator<E> iterator() {
    List<E> snapshot = new ArrayList<>(items);
    return snapshot.iterator();
}
~~~

Each call to `iterator()` creates a copy and a separate iterator. If the collection changes afterward, the snapshot iterator still traverses the captured data.

Snapshots incur extra memory and copying time. They are also shallow copies: if elements are mutable objects, the objects' internal state can still be shared.

### Comparing the Policies

| Policy | Data Seen by the Iterator | Consequence |
|---|---|---|
| Live, fail-fast | Collection at traversal time, with best-effort structural modification checks. | Does not copy the entire data; may throw ConcurrentModificationException. |
| Snapshot | Copy taken when the iterator was created. | Traversal is stable against subsequent structural changes, but incurs copying cost. |
| Weakly consistent | May observe partial concurrent updates per the collection's contract. | Not a fixed snapshot; behavior depends on the collection type. |

Choose a policy based on application requirements and document it in the API docs. Never assume every new iterator is automatically a snapshot.

## When Can an Iterable Not Be Traversed Again?

`Iterable<E>` only defines a way to obtain an iterator. An `Iterable` object does not necessarily have to be a data-storing collection that can be repeated infinitely many times.

For example, a data source might be single-consumption:

- A reader from a socket or byte stream.
- Results generated on demand from an external service.
- A forward-only event generator.
- An adapter wrapping an existing iterator and consuming that iterator itself.

In these cases, creating a new iterator wrapper does not create new data. If the source can only be read once, the next iterator may continue from the current position or report an error depending on the designed contract.

Therefore, when designing a custom `Iterable`, explicitly decide:

1. **Reusable:** each `iterator()` starts an independent traversal in the defined order.
2. **One-shot:** only one traversal is meaningful; subsequent calls are restricted or continue consuming the same source.
3. **Snapshot per call:** each `iterator()` creates a new snapshot and traverses independently over that snapshot.

Do not leave client code guessing which behavior applies. State it explicitly in Javadoc or API documentation.

## Testing New Iterators and Independent State

Tests should verify behavior rather than only checking the number of objects created. An `assertNotSame` check can show that two iterators are two different objects, but it does not prove they have independent traversal state. Interleave `next()` calls and verify each iterator receives the expected elements.

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class TaskListTest {

    @Test
    void eachIteratorCallReturnsANewIterator() {
        TaskList<String> tasks = new TaskList<>();
        tasks.add("A");
        tasks.add("B");

        Iterator<String> first = tasks.iterator();
        Iterator<String> second = tasks.iterator();

        assertNotSame(first, second);
    }

    @Test
    void iteratorsAdvanceIndependently() {
        TaskList<String> tasks = new TaskList<>();
        tasks.add("A");
        tasks.add("B");
        tasks.add("C");

        Iterator<String> first = tasks.iterator();
        Iterator<String> second = tasks.iterator();

        assertEquals("A", first.next());
        assertEquals("B", first.next());
        assertEquals("A", second.next());
        assertEquals("C", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void enhancedForCanTraverseTheListAgain() {
        TaskList<String> tasks = new TaskList<>();
        tasks.add("A");
        tasks.add("B");

        StringBuilder firstPass = new StringBuilder();
        for (String item : tasks) {
            firstPass.append(item);
        }

        StringBuilder secondPass = new StringBuilder();
        for (String item : tasks) {
            secondPass.append(item);
        }

        assertEquals("AB", firstPass.toString());
        assertEquals("AB", secondPass.toString());
    }

    @Test
    void nestedEnhancedForUsesIndependentIterators() {
        TaskList<String> tasks = new TaskList<>();
        tasks.add("A");
        tasks.add("B");

        StringBuilder pairs = new StringBuilder();

        for (String outer : tasks) {
            for (String inner : tasks) {
                pairs.append(outer).append("-").append(inner).append(";");
            }
        }

        assertEquals("A-A;A-B;B-A;B-B;", pairs.toString());
    }

    @Test
    void emptyAndExhaustedIteratorsBehaveCorrectly() {
        TaskList<String> tasks = new TaskList<>();
        Iterator<String> iterator = tasks.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void externalStructuralChangeIsDetected() {
        TaskList<String> tasks = new TaskList<>();
        tasks.add("A");

        Iterator<String> iterator = tasks.iterator();
        tasks.add("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

These tests verify:

1. Each call to `iterator()` creates a new iterator object.
2. Two iterators advance independently even when `next()` calls are interleaved.
3. Two separate enhanced for loops each start a new traversal.
4. Nested loops do not consume the outer loop's state.
5. Empty and exhausted iterators adhere to the contract.
6. The example's fail-fast iterator detects external structural modifications on a best-effort basis.

You can add tests for `null` elements if the collection permits storing null. The iterator must return null as a valid value; the end state is determined by `hasNext()` and must not be represented by a null value.

## Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `iterator()` returns `this` when the collection is also an iterator | Every traversal shares the same cursor. | Separate the collection and iterator into two objects. |
| Storing the cursor inside the collection | Two iterators affect each other's positions. | Move the cursor into each iterator. |
| Creating a new iterator wrapper that uses `sharedCursor` | Different objects still share state. | Keep separate traversal state for each pass. |
| Resetting a shared cursor on every `iterator()` call | Creating a new iterator disrupts an ongoing traversal. | Do not reset shared state; create a new cursor. |
| Assuming every `Iterable` is repeatable | A one-shot source may be exhausted or unreadable again. | Clearly document reusable vs. one-shot. |
| Assuming a new iterator is always a snapshot | Collection changes can still affect or fail-fast the iterator. | Clearly document live, snapshot, or weakly consistent data policy. |

## Process for Designing iterator() for a Collection

When implementing `Iterable<E>`, review in order:

1. Determine whether the collection is repeatable or a one-shot source.
2. Choose traversal order and policy when data changes.
3. Create a new iterator object in each `iterator()` call if the contract requires independent traversals.
4. Place `cursor`, `nextNode`, buffers, and related state inside that iterator.
5. Keep arrays, nodes, and size in the collection; do not expose the storage structure in the API.
6. Specify whether the iterator reads live, snapshot, or weakly consistent data.
7. Test two interleaved iterators, two consecutive loops, and nested loops.
8. Test an empty collection, exhausted state, and structural modification.

A repeatable `Iterable` provides a fresh starting point for each traversal. When iterators hold their own state, enhanced for can be used multiple times or nested without traversals interfering with one another. This is the foundation for collections to support simple client code while retaining control over internal storage structures.