# Restricting Access to Arrays, Linked Nodes, and Internal State

## Objectives

After this lesson, you can:

- Explain why backing arrays, linked nodes, and traversal state must remain encapsulated inside the collection.
- Design a public API for a custom collection with meaningful operations such as adding elements, retrieving elements, checking size, and creating iterators.
- Implement Iterable<E> so client code traverses elements without receiving references to storage structures.
- Distinguish data copies, unmodifiable views, and iterators reading directly from a collection.
- Verify encapsulation through test cases that mutate returned arrays, create multiple iterators, and modify the collection during traversal.

## Why Must a Collection Protect Its Internal Structure?

A custom collection typically stores data using an array, linked list, tree, or specialized structure. That structure relies on internal invariants to ensure data stays valid.

For example, an array-backed collection might maintain these invariants:

- The backing array is never accessed directly from outside.
- Valid size always lies between 0 and the array's capacity.
- Valid elements sit contiguously from index 0 to size - 1.
- Slots from size onward do not belong to currently stored data.

A linked list also has its own invariants: the first node must be referenced by head, the node count must match size, the tail node must have next equal to null, and no unintended cycles may be introduced.

If client code obtains the internal array or nodes, it can directly mutate fields and break those invariants. Once that happens, the collection loses control over how data is added, removed, or traversed. A bug in one place can corrupt the behavior of many other methods.

The Iterator pattern solves the traversal part: the collection provides an object implementing the Iterator<E> protocol, while client code only sees elements of type E in the defined order. Client code does not need to know whether the iterator uses an array index, a linked-node reference, or a buffer.

## Principles for Designing Access Boundaries

A collection can be organized into three layers of responsibility:

| Component | Responsibility | Access rights |
|---|---|---|
| Collection public API | Provide domain operations such as add, get, size, and iterator. | Client code may call published methods. |
| Storage structure | Manage arrays, nodes, links, size, and invariants. | Accessible only to the collection and necessary internal classes. |
| Concrete iterator | Hold the state of one traversal and return elements one by one. | Client code receives Iterator<E>, not the concrete implementation class or storage structure. |

In Java, language tools supporting this boundary include:

- **private**: restricts fields and methods to the declaring class.
- **private nested class**: keeps the iterator class or Node class as an implementation detail.
- **interface**: exposes the Iterator<E> or Iterable<E> contract instead of a concrete class.
- **defensive copy**: returns a copy when providing array- or list-shaped data that callers might modify.
- **immutable value**: uses immutable objects or copies when callers must not mutate inner elements either.

Encapsulation is more than marking fields private. The API must also avoid returning references that allow callers to bypass the collection's controlling methods.

## Never Return the Backing Array Directly

Suppose a collection uses an Object[] array to store elements. The following code leaks internal structure:

~~~java
public Object[] getElements() {
    return elements;
}
~~~

Client code can mutate the array without calling any method on the collection:

~~~java
Object[] values = catalog.getElements();
values[0] = "Replaced data";
values[1] = null;
~~~

If the collection depends on element types, order, count, or other invariants, direct modification can break those invariants. Client code might also retain a reference to the array long-term, preventing the collection from freely changing its storage representation.

If you truly need to provide data in array form, return a copy:

~~~java
public Object[] toArray() {
    return Arrays.copyOf(elements, size);
}
~~~

The returned array can be modified by the caller without altering the collection's storage slots. This is a shallow copy: references to element objects are copied, not the objects themselves.

For example, if an element is a mutable object such as Customer, mutating properties of a Customer obtained from the copied array still affects the same object held by the collection. If element state must also be isolated, use immutable types, copy the elements, or return a specialized read object per domain rules.

## Example: Collection with a Private Backing Array

The example below defines Catalog<E>. The collection manages its private array, size, and structural modification count. The public API never returns the internal array; the iterator only yields individual elements.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class Catalog<E> implements Iterable<E> {
    private Object[] elements = new Object[4];
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    public void add(E element) {
        ensureCapacity();
        elements[size] = element;
        size++;
        modCount++;
    }

    public E get(int index) {
        checkIndex(index);
        return elementAt(index);
    }

    public Object[] toArray() {
        return Arrays.copyOf(elements, size);
    }

    private void ensureCapacity() {
        if (size == elements.length) {
            int newCapacity = Math.max(1, elements.length * 2);
            elements = Arrays.copyOf(elements, newCapacity);
        }
    }

    private void checkIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException(
                "index=" + index + ", size=" + size
            );
        }
    }

    @SuppressWarnings("unchecked")
    private E elementAt(int index) {
        return (E) elements[index];
    }

    @Override
    public Iterator<E> iterator() {
        return new CatalogIterator();
    }

    private final class CatalogIterator implements Iterator<E> {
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
            return cursor < size;
        }

        @Override
        public E next() {
            checkForComodification();

            if (cursor >= size) {
                throw new NoSuchElementException();
            }

            E result = elementAt(cursor);
            cursor++;
            return result;
        }

        @Override
        public void remove() {
            throw new UnsupportedOperationException(
                "Catalog iterator does not support remove"
            );
        }
    }
}
~~~

### Reading the Boundaries in the Example

- **elements** is a private array. Client code cannot access this field.
- **size** and **modCount** are also private state. Callers can only inspect the size through size().
- **ensureCapacity()**, **checkIndex()**, and **elementAt()** are internal operations. They centralize allocation rules, bounds checking, and casting in one place.
- **toArray()** returns a copy containing only the current elements, not the backing array.
- **CatalogIterator** is a private class. Client code receives the Iterator<E> type via the iterator() method.
- **cursor** and **expectedModCount** belong to each iterator instance. The collection does not use a shared cursor across traversals.

The collection can replace its array with another structure in the future. As long as public methods and traversal order continue honoring the contract, client code keeps using Catalog<E> without knowing about internal changes.

### Usage from Client Code

~~~java
Catalog<String> catalog = new Catalog<>();
catalog.add("Iterator");
catalog.add("Iterable");
catalog.add("ListIterator");

for (String name : catalog) {
    System.out.println(name);
}

Object[] exported = catalog.toArray();
exported[0] = "Modified value in copy";

System.out.println(catalog.get(0)); // Iterator
~~~

The enhanced for loop works because Catalog<E> implements Iterable<E>. The compiler obtains the iterator and uses the traversal protocol. Client code never receives the array or needs to know what class CatalogIterator is.

Modifying exported only mutates the copied array. The first element in Catalog remains "Iterator".

## Never Expose Linked-List Nodes

A linked list commonly uses a Node<E> class to hold a value and a reference to the next node. Nodes are an implementation detail; collection users only need values of type E.

Do not publish an API like:

~~~java
public Node<E> getHead() {
    return head;
}
~~~

If Node is a public type and its next or value fields can be modified, client code can sever the chain, mislink nodes, or create cycles. Even if Node fields are immutable, exposing the node type couples the API to the current storage mechanism.

Keep Node within private scope:

~~~java
public final class LinkedCatalog<E> implements Iterable<E> {
    private static final class Node<E> {
        private final E value;
        private Node<E> next;

        private Node(E value) {
            this.value = value;
        }
    }

    private Node<E> head;
    private Node<E> tail;
    private int size;
    private int modCount;

    @Override
    public Iterator<E> iterator() {
        return new LinkedIterator();
    }

    // Methods for adding, retrieving, and checking data go here.
}
~~~

The iterator can access nodes inside the collection, yet returns only values:

~~~java
private final class LinkedIterator implements Iterator<E> {
    private Node<E> nextNode = head;
    private final int expectedModCount = modCount;

    private void checkForComodification() {
        if (expectedModCount != modCount) {
            throw new ConcurrentModificationException();
        }
    }

    @Override
    public boolean hasNext() {
        checkForComodification();
        return nextNode != null;
    }

    @Override
    public E next() {
        checkForComodification();

        if (nextNode == null) {
            throw new NoSuchElementException();
        }

        E result = nextNode.value;
        nextNode = nextNode.next;
        return result;
    }
}
~~~

Here, nextNode is an internal reference of the iterator. Client code only receives E from next(). It never receives Node<E>, cannot follow next links, and cannot alter the chain structure.

An iterator can still hold references to private structures without leaking them into the API. What must be controlled are the types and references returned to callers.

## Keep Traversal State Inside Each Iterator

Another design mistake is storing a single traversal cursor inside the collection:

~~~java
public final class BadCatalog<E> implements Iterable<E> {
    private int currentIndex;
    // ...
}
~~~

If two callers start two traversals on the same collection, both mutate the same currentIndex. One traversal can cause the other to skip elements or terminate early.

Each call to iterator() should create an iterator instance with its own state:

~~~java
Iterator<String> first = catalog.iterator();
Iterator<String> second = catalog.iterator();

System.out.println(first.next());  // Iterator
System.out.println(first.next());  // Iterable
System.out.println(second.next()); // Iterator
~~~

In this example, first has advanced two elements, yet second still begins at the first element. Each iterator owns its own cursor, while the collection continues owning the shared data.

Internal state must be cleanly partitioned:

| State | Appropriate location | Reason |
|---|---|---|
| Backing array, head, tail | Collection | This is the collection's storage structure. |
| size | Collection | Size must reflect actual data. |
| modCount | Collection | Tracks structural changes so iterators enforce a consistent policy. |
| cursor or nextNode | Each iterator | Each traversal must advance independently. |
| lastReturned | Each iterator if remove() is supported | Only that iterator knows which element was just returned. |
| expectedModCount | Each iterator | Records the structural version when the traversal was created. |

Do not expose public methods such as setCursor(), setHead(), setSize(), or getModCount(). Such methods let client code alter state without obeying the collection's rules.

## Live Iterators, Snapshots, and Unmodifiable Views

Encapsulating the storage structure does not mean every iterator shares the same policy when the collection changes. You must clarify whether an iterator traverses live data or a snapshot.

| Data provision approach | Behavior | Cost and limitations |
|---|---|---|
| Live iterator | Reads from the collection managing the data. Structural changes outside the iterator may be detected via fail-fast or another contract. | Typically avoids copying the entire dataset. Iterator depends on the collection's lifecycle and mutation policy. |
| Snapshot iterator | Traverses a copy created at start time. | Costs extra memory and copying time; traversal stays stable against subsequent structural changes. |
| Unmodifiable view | Prevents mutation through the view, but underlying data can still change if the original collection is modified through another reference. | Does not necessarily create a copy; not a snapshot. |

For example, Collections.unmodifiableList(source) creates a view that blocks mutations through the wrapper. If other code still holds source and adds elements, the view can observe those changes.

By contrast, creating a copy first and wrapping the copy with Collections.unmodifiableList decouples the list structure from source. This remains a shallow copy: mutable element objects may still be shared. List.copyOf() also creates an unmodifiable list, but rejects null elements.

Therefore, when designing an API, explicitly tell users whether they receive a live iterator, a snapshot, or a view. Do not use the phrase "read-only" if the actual contract still allows underlying data to change via another alias.

## Collection Modifications and the Fail-Fast Policy

In the Catalog<E> example, the iterator stores expectedModCount at creation time. When add() modifies the structure, modCount increments. The next call to hasNext() or next() compares the two values and throws ConcurrentModificationException if they differ.

~~~java
Catalog<String> catalog = new Catalog<>();
catalog.add("A");

Iterator<String> iterator = catalog.iterator();
catalog.add("B");

iterator.next(); // ConcurrentModificationException
~~~

The fail-fast mechanism helps catch certain collection misuse bugs, but it is only best-effort. It does not guarantee detection of all concurrent modifications and does not make the collection thread-safe. modCount in this example is not synchronized.

If the collection must support multiple threads, choose and document an explicit policy: access locking, snapshots, weakly consistent iterators, or a specialized concurrent structure. Hiding an array or nodes with private does not solve synchronization by itself.

## Verifying Encapsulation with Tests

Tests should confirm that client code can only interact with the collection through its published API.

JUnit 5 example for Catalog<E>:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;

import org.junit.jupiter.api.Test;

class CatalogTest {

    @Test
    void changingExportedArrayDoesNotChangeCatalog() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");

        Object[] copy = catalog.toArray();
        copy[0] = "Changed";

        assertEquals("A", catalog.get(0));
        assertEquals("B", catalog.get(1));
    }

    @Test
    void iteratorsKeepIndependentPositions() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");
        catalog.add("B");

        Iterator<String> first = catalog.iterator();
        Iterator<String> second = catalog.iterator();

        assertEquals("A", first.next());
        assertEquals("B", first.next());
        assertEquals("A", second.next());
    }

    @Test
    void iteratorReturnsValuesAndNotStorageArray() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");

        Iterator<String> iterator = catalog.iterator();

        assertEquals("A", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void iteratorDetectsExternalStructuralChange() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");

        Iterator<String> iterator = catalog.iterator();
        catalog.add("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void iteratorDoesNotExposeMutationThroughRemove() {
        Catalog<String> catalog = new Catalog<>();
        catalog.add("A");

        Iterator<String> iterator = catalog.iterator();
        iterator.next();

        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
    }
}
~~~

These tests focus on boundaries:

1. Modifying the returned array does not change the collection.
2. Two iterators on the same collection have independent state.
3. Client code receives element values through Iterator<E>.
4. The fail-fast policy detects external structural modification in the example.
5. A read-only iterator does not allow element removal via remove().

For a linked-list-backed collection, add tests for traversal order, empty state, first and last elements, and verifying that the iterator does not return Node<E>. You do not need to make the Node class public to test behavior; verify the values returned by the API.

## Checklist When Designing a Custom Collection

Before publishing a custom collection, check:

- Are the backing array or head/tail references declared private?
- Is the Node type kept within private scope?
- Do any public methods return the raw array, Node, or mutable internal references?
- Are invariants for size, capacity, links, and ordering protected by the collection's methods?
- Does the collection implement Iterable<E> and return Iterator<E> instead of a concrete iterator class?
- Does each iterator hold its own cursor or nextNode?
- Is the collection modification policy during traversal clearly defined?
- Are returned copies shallow or deep? Are elements mutable?
- Does an unmodifiable view reflect changes from the underlying collection?
- Does the iterator support remove() or explicitly reject that operation?

A well-encapsulated collection stays in control of its structure and state. The iterator exposes element traversal through a small, stable contract so client code does not depend on arrays, linked nodes, or how the collection manages internal positions.
