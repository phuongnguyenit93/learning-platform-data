# The Element Traversal Problem When Client Code Depends on Storage Structure

## Learning Objectives

After this lesson, you will be able to:

- Recognize the dependency between client code and storage structure when traversing data.
- Explain how the Iterator pattern separates traversal operations from how a collection organizes elements.
- Implement a simple `Iterator` and `Iterable` in Java.
- Choose the appropriate `Iterator`, `ListIterator`, `for-each` loop, or collection traversal API.
- Handle adding and removing elements during traversal; distinguish fail-fast, snapshot, and weakly consistent iterators.
- Identify edge cases that need testing.

## The Problem: Client Code Knows Too Much About Where Data Is Stored

Suppose an application manages books in a library. The initial version stores books in an array or `ArrayList`, so the listing code is typically written as follows:

```java
for (int i = 0; i < books.size(); i++) {
    System.out.println(books.get(i).title());
}
```

This code assumes that the collection supports index-based element access. If the library later switches to a linked list, a search tree, or a data structure that generates elements only on demand, that traversal approach may no longer be appropriate. With `LinkedList`, for example, each call to `get(i)` must walk through nodes to reach the corresponding position; looping from start to end using `get(i)` can increase total cost from linear to quadratic.

A deeper issue than performance is that **client code depends on the storage representation**. Every place that needs traversal may have to know:

- Which index, linked node, or branch an element resides in.
- How to move from the current element to the next element.
- What condition indicates that the end of the structure has been reached.
- How to handle changes to the structure during traversal.

When the storage structure changes, many client-side code segments may need to be modified accordingly. If each data type has its own traversal mechanism, traversal logic is also duplicated in multiple places. This increases coupling between components and makes replacing data structures difficult.

Some structures do not even have a natural concept of an index. When traversing a tree, the program must choose preorder, inorder, postorder, or breadth-first order. When traversing a graph, the program needs to track visited vertices to avoid infinite loops. When reading data from a stream, the next element may only be produced when requested. Forcing all of these structures into an index-based loop is unreasonable.

## Idea of the Iterator Pattern

The Iterator pattern provides an object representing a traversal process. Client code requests the next element through a unified interface instead of directly accessing the internal structure of the collection.

Two responsibilities are separated:

1. **The collection (aggregate)** manages the data and creates an appropriate iterator.
2. **The iterator** maintains traversal state, knows how to retrieve the next element, and detects when no elements remain.

Client code only needs to know how to invoke the iterator's operations. It does not need to know whether the data resides in an array, a linked list, a tree, or a lazily generated data source.

```mermaid
classDiagram
    class Aggregate~E~ {
        +iterator() Iterator~E~
    }
    class ConcreteAggregate~E~ {
        -storage
        +iterator() Iterator~E~
    }
    class Iterator~E~ {
        +hasNext() boolean
        +next() E
    }
    class ConcreteIterator~E~ {
        -position
        -aggregate
        +hasNext() boolean
        +next() E
    }
    class Client
    Aggregate <|.. ConcreteAggregate
    Iterator <|.. ConcreteIterator
    ConcreteAggregate --> ConcreteIterator : creates
    ConcreteIterator --> ConcreteAggregate : traverses
    Client --> Iterator : uses
```

In the model above, `Aggregate` describes the capability to create an iterator; `ConcreteAggregate` knows the specific storage structure; `Iterator` defines the traversal protocol; `ConcreteIterator` implements the protocol and holds the current position. Depending on the language and design, the iterator may hold a reference to the collection, a current node, an auxiliary stack, or a data snapshot.

An important point is that traversal state belongs to each individual iterator. Two calls to `iterator()` typically create two independent traversal processes. One iterator may be at the beginning of the collection while another has already moved past several elements. Therefore, traversal does not need to share a single global index variable inside the collection.

## Iterator and Iterable Interfaces in Java

Java provides two core built-in interfaces to realize this idea:

- `java.util.Iterator<E>` represents a traversal process. The main operations are `hasNext()` and `next()`; `remove()` is an optional operation.
- `java.lang.Iterable<E>` represents an object that can provide an iterator via `iterator()`.

A class implementing `Iterable<E>` can be used in a `for-each` loop:

```java
for (Book book : library) {
    System.out.println(book.title());
}
```

With an `Iterable` object, the loop above essentially uses an iterator: obtaining the iterator, checking `hasNext()`, and calling `next()` to retrieve each element. Thus, a collection class only needs to provide a valid traversal mechanism to support `for-each` syntax.

### The Iterator Contract

| Operation | Meaning | Key Notes |
|---|---|---|
| `hasNext()` | Indicates whether there are remaining elements to read. | Does not advance the iterator; can be called multiple times consecutively. |
| `next()` | Returns the next element and advances traversal state. | If no elements remain, must throw `NoSuchElementException`. |
| `remove()` | Removes the most recent element returned by `next()`. | Optional operation; may be called at most once per `next()` call. |

An exhausted iterator remains in the exhausted state. Calling `hasNext()` continues to return `false`; calling `next()` must throw `NoSuchElementException`. `null` should not be used to signal the end of data, because `null` can be a valid element in some collections.

`remove()` has its own state rules. Calling it before the first `next()`, or calling it twice consecutively without an intervening `next()`, must result in `IllegalStateException`. An iterator that does not support removal can keep the default implementation and throw `UnsupportedOperationException`.

## Implementing a Custom Iterable and Iterator

The following example demonstrates a `Catalog<E>` that stores elements in an `ArrayList`, without exposing the internal list directly to client code. The class creates its own iterator; the iterator maintains the current position and checks for structural modifications to the catalog.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class Catalog<E> implements Iterable<E> {
    private final List<E> elements = new ArrayList<>();
    private int modCount;

    public void add(E element) {
        elements.add(element);
        modCount++;
    }

    public int size() {
        return elements.size();
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            private int cursor;
            private int lastReturned = -1;
            private int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor < elements.size();
            }

            @Override
            public E next() {
                checkForComodification();
                if (cursor >= elements.size()) {
                    throw new NoSuchElementException();
                }

                lastReturned = cursor;
                return elements.get(cursor++);
            }

            @Override
            public void remove() {
                checkForComodification();
                if (lastReturned < 0) {
                    throw new IllegalStateException();
                }

                elements.remove(lastReturned);
                cursor = lastReturned;
                lastReturned = -1;
                modCount++;
                expectedModCount = modCount;
            }
        };
    }
}
```

`cursor` is the position to be read next. `next()` records the index just returned in `lastReturned`, then increments `cursor`. When the iterator itself removes that element, subsequent elements shift left, so `cursor` must move back to the removed position. `lastReturned` is reset to prevent repeated removal before calling `next()` again.

`modCount` increments each time the catalog undergoes a structural change. The iterator captures this value at creation time in `expectedModCount`. If other code adds an element to the catalog while the iterator is active, the two values no longer match and the iterator throws `ConcurrentModificationException`. When the iterator itself calls `remove()`, it updates both values so traversal can continue validly.

This example is not a thread-safe collection: `modCount` does not provide synchronization or guarantee visibility of changes across threads. The check merely illustrates how to detect external modifications outside the iterator in a simple collection. If multiple threads access it concurrently, locking is required or a collection designed for concurrent access should be chosen.

The class can be used as follows:

```java
Catalog<String> catalog = new Catalog<>();
catalog.add("Object-Oriented Design");
catalog.add("Design Patterns");
catalog.add("Data Structures");

// Client code only needs Iterable, without knowing catalog uses ArrayList.
for (String title : catalog) {
    System.out.println(title);
}

// Safely remove matching elements through the iterator.
Iterator<String> iterator = catalog.iterator();
while (iterator.hasNext()) {
    String title = iterator.next();
    if (title.equals("Design Patterns")) {
        iterator.remove();
    }
}
```

This is a pedagogical example to clarify the iterator contract and state. In real applications, prefer standard Java collections if they already meet requirements. If writing a custom collection, clearly define whether the iterator supports removal, what modifications it observes, and whether thread safety is required.

## Traversing Standard Collections in Java

### List, Set, and Queue

Common collections such as `ArrayList`, `LinkedList`, `HashSet`, `TreeSet`, and `Queue` implementations all provide iterators. Client code can traverse them through `Iterable` without knowing structural details.

```java
List<String> names = List.of("An", "Binh", "Chi");
Set<String> uniqueNames = new java.util.HashSet<>(names);
Queue<String> queue = new java.util.ArrayDeque<>(names);

for (String name : names) {
    System.out.println(name);
}

Iterator<String> setIterator = uniqueNames.iterator();
while (setIterator.hasNext()) {
    System.out.println(setIterator.next());
}

while (!queue.isEmpty()) {
    System.out.println(queue.remove());
}
```

Traversal order depends on the collection type. `ArrayList` traverses by index order; `LinkedHashSet` preserves insertion order; `TreeSet` traverses in sorted order; `HashSet` does not guarantee a stable order. If order is a business requirement, choose a collection with an appropriate ordering contract or sort the data explicitly.

### Map

`Map<K, V>` does not implement `Iterable` directly. To traverse a map, choose one of the views provided by the map:

```java
Map<String, Integer> stock = Map.of(
    "Pen", 12,
    "Notebook", 25,
    "Ruler", 8
);

// When both key and value are needed, entrySet is usually the right choice.
for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}

// When only keys or values are needed, traverse the corresponding view.
for (String item : stock.keySet()) {
    System.out.println(item);
}

for (Integer quantity : stock.values()) {
    System.out.println(quantity);
}
```

`entrySet()`, `keySet()`, and `values()` are views backed by the map. Iterator characteristics and map modification during traversal depend on the specific map implementation.

## When Bidirectional Traversal Is Needed: ListIterator

`Iterator<E>` moves in only one direction. For `List`, Java provides `ListIterator<E>` to traverse forward or backward and update elements at the current position. In addition to `hasNext()` and `next()`, this interface has `hasPrevious()`, `previous()`, `nextIndex()`, `previousIndex()`, `add()`, and `set()`.

```java
List<String> steps = new ArrayList<>(List.of("Analysis", "Design", "Testing"));
ListIterator<String> cursor = steps.listIterator();

while (cursor.hasNext()) {
    String step = cursor.next();
    if (step.equals("Design")) {
        cursor.set("Detailed Design");
        cursor.add("Design Review");
    }
}

while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
```

You can create a `ListIterator` starting at a specific position with `list.listIterator(index)`. Valid indices range from `0` to `list.size()`; out-of-range values cause `IndexOutOfBoundsException`.

Choose `ListIterator` when the problem genuinely requires moving backward, inserting, or replacing elements at the traversal position. If only sequential reading is needed, `Iterator` or `for-each` is simpler.

## Modifying a Collection During Traversal

Adding or removing elements can change the next position the iterator expects to read. When using a fail-fast collection such as `ArrayList` or `HashSet`, directly modifying the structure through the collection while an iterator is traversing usually leads to `ConcurrentModificationException`.

Unsafe example:

```java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));

for (String name : names) {
    if (name.equals("An")) {
        names.remove(name); // The next call to next() detects the structural change.
    }
}
```

If you need to remove during traversal, use `Iterator.remove()`:

```java
Iterator<String> it = names.iterator();
while (it.hasNext()) {
    String name = it.next();
    if (name.equals("Binh")) {
        it.remove();
    }
}
```

For simple filter conditions, `removeIf` is often more concise:

```java
names.removeIf(name -> name.equals("Binh"));
```

Do not call `remove()` before `next()`, or call it twice consecutively after a single `next()`. Do not assume every iterator supports removal; for example, an iterator created from `List.of(...)` does not allow modification and the remove operation will throw `UnsupportedOperationException`.

Replacing an element's value is not necessarily a structural modification. For instance, `List.set(index, value)` replaces the value at an existing position and does not change the list's size. However, specific rules should be checked against the contract of the collection and iterator being used.

## Concurrent Traversal and the Meaning of Fail-Fast

The name `ConcurrentModificationException` can easily lead learners to think the error only occurs when multiple threads are involved. In fact, a single thread can also trigger the error if it modifies the collection structure directly while an iterator is active.

Fail-fast is a mechanism for detecting certain disallowed structural modifications during traversal. It exposes programming bugs early, but **it is not a thread-synchronization mechanism**. Java documentation treats this detection as best-effort; you must not rely on the exception always being thrown to guarantee program correctness.

Common traversal policies include:

| Policy | Examples | Behavior When Collection Changes |
|---|---|---|
| Fail-fast | `ArrayList`, `HashMap`, `HashSet` | The iterator may throw `ConcurrentModificationException` when it detects structural changes outside the iterator. This is not a thread-synchronization guarantee. |
| Snapshot | `CopyOnWriteArrayList` | The iterator traverses a snapshot of the array at creation time; it does not see changes made afterward. The iterator does not support removal. |
| Weakly consistent | `ConcurrentHashMap` | The iterator may reflect some changes occurring during traversal, does not throw `ConcurrentModificationException` solely due to those changes, and does not represent a consistent point-in-time snapshot. |

Example with a collection supporting concurrent updates:

```java
ConcurrentMap<String, Integer> counters = new ConcurrentHashMap<>();
counters.put("login", 3);
counters.put("search", 7);

for (Map.Entry<String, Integer> entry : counters.entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
    counters.put("export", 1); // Weakly consistent iterator.
}
```

The example above illustrates the ability to traverse while the map is being updated; you should not infer that the loop will always see the newly added `export` entry. Observed results depend on timing and the iterator's policy.

If a stable snapshot is required, you can copy the data before traversing or choose a structure with snapshot semantics. If using a synchronized collection such as `Collections.synchronizedList`, follow its synchronization guidelines; specifically, traversal typically requires holding the lock on the collection itself for the entire loop:

```java
List<String> synchronizedNames =
    java.util.Collections.synchronizedList(new ArrayList<>());

synchronized (synchronizedNames) {
    for (String name : synchronizedNames) {
        System.out.println(name);
    }
}
```

Choose the policy according to data requirements: whether you need a consistent snapshot, can tolerate seeing updates gradually, or need locking to prevent modifications throughout the traversal. Do not use fail-fast as a substitute for locking, snapshots, or thread-safe data structures.

## When to Choose Iterator?

Iterator is especially useful when:

- You want client code to traverse data without depending on the storage representation.
- A data structure needs to offer multiple traversal orders, such as depth-first or breadth-first traversal on a tree.
- You want to encapsulate traversal state in a separate object, allowing multiple independent traversals.
- You want lazy traversal, generating or fetching the next element only when requested by the client.
- You want to provide a unified sequential interface over different data sources.

Iterator is not always the necessary choice. If you are only working with an array and need index-based operations, an index loop may express intent more clearly. If you need declarative filtering, mapping, or aggregation, the Stream API may be more appropriate. If bidirectional traversal on a list is needed, use `ListIterator`. If processing by priority order is required, element retrieval operations on `Queue` or `PriorityQueue` may reflect business semantics better than writing a custom iterator.

Iterator also does not make access operations faster by itself. It only decouples the traversal protocol from the storage structure. The cost of `next()` still depends on how the iterator is implemented. With `LinkedList`, traversing via an iterator is linear overall; looping by index and calling `get(i)` repeatedly can be inefficient. When traversing a tree, the iterator may need an auxiliary stack and incur corresponding memory cost.

## Edge Cases to Test

When implementing a custom iterator, test both the data and the state of the traversal process. The following table provides a starting checklist:

| Case | Expected Behavior |
|---|---|
| Empty collection | `hasNext()` returns `false`; `next()` throws `NoSuchElementException`. |
| Single-element collection | Reads exactly once; the next read throws `NoSuchElementException`. |
| Multiple `hasNext()` calls | Does not skip elements; result remains unchanged if data does not change. |
| Reading up to the last element | Iterator transitions to exhausted state after returning the last element. |
| Calling `next()` after exhaustion | Throws `NoSuchElementException`, does not return a dummy value to signal completion. |
| Element with `null` value | If the collection allows `null`, the iterator still distinguishes that element from the exhausted state. |
| Calling `remove()` before `next()` | Throws `IllegalStateException`. |
| Calling `remove()` twice consecutively | The second call throws `IllegalStateException`. |
| Removing via iterator then continuing traversal | Does not skip the element following the removed element. |
| Collection modified externally | Behavior matches the documented policy: fail-fast, snapshot, or weakly consistent. |
| Creating two iterators | Each iterator has an independent position and traversal progress. |
| `ListIterator` at start/end | `previous()` or `next()` is guarded by `hasPrevious()`/`hasNext()`; boundary indices are valid. |

Example JUnit tests for several key contracts of `Catalog`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class CatalogTest {
    @Test
    void emptyCatalogHasNoNextElement() {
        Catalog<String> catalog = new Catalog<>();
        Iterator<String> iterator = catalog.iterator();

        assertEquals(false, iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void iteratorRemoveDoesNotSkipFollowingElement() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");
        catalog.add("C");
        Iterator<String> iterator = catalog.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        assertEquals(false, iterator.hasNext());
    }

    @Test
    void externalStructuralChangeIsDetected() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        Iterator<String> iterator = catalog.iterator();
        catalog.add("B");

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }
}
```

When testing iterators of standard collections, avoid asserting behaviors that the contract does not guarantee. For example, fail-fast is best-effort, so you should not write multithreaded tests expecting `ConcurrentModificationException` to always be thrown. Test the policy documented by the collection and use appropriate synchronization mechanisms for threading requirements.

## Conclusion

Iterator solves the storage-structure dependency problem by moving traversal operations into a separate interface. The collection is responsible for providing an iterator; the iterator is responsible for maintaining state and returning the next element; client code works against a common protocol. In Java, `Iterable`, `Iterator`, and `ListIterator` allow applying this separation directly. When implementing or using an iterator, understand the `hasNext()`/`next()`/`remove()` contract, collection modification policies, concurrency characteristics, and edge cases.
