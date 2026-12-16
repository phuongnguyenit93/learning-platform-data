# ConcreteIterator: Holding State and Implementing Traversal Strategy

In the Iterator design pattern, the client traverses a collection through operations such as `hasNext()` and `next()`. The client does not need to know whether elements are stored in an array, a linked list, or a tree structure. **ConcreteIterator** implements that traversal protocol: it holds the state of a single traversal pass and decides how to locate the next element.

This lesson focuses on how to design the state and algorithm inside a ConcreteIterator, how it collaborates with `Iterable`/`Iterator` in Java, and how to handle collection modifications and edge cases.

## 1. Where Does ConcreteIterator Fit in the Iterator Pattern?

A typical implementation has four roles:

| Role | Responsibility |
|---|---|
| `Iterator` | Declares the traversal protocol, such as `hasNext()`, `next()`, and optionally `remove()`. |
| `ConcreteIterator` | Holds the state of one traversal pass and implements the algorithm to obtain the next element. |
| `Aggregate` | Provides the iterator creation point for the client. |
| `ConcreteAggregate` | Manages the actual data and creates an iterator suited to its storage structure. |

The collaboration flow typically proceeds as follows:

1. The client calls `iterator()` on the aggregate.
2. ConcreteAggregate creates a new ConcreteIterator and returns it as the `Iterator` interface type.
3. The client calls `hasNext()` to ask whether more elements remain.
4. The client calls `next()` to receive the next element.
5. ConcreteIterator updates its own state after each step.

The aggregate may store data in an array, yet the client only sees `Iterable` or `Iterator`. Storage details remain encapsulated inside the aggregate and iterator. This is what allows changing the data structure with minimal impact on client code.

In Java, `Iterable<E>` has the `iterator()` method; `Iterator<E>` defines the traversal protocol. The `for-each` loop works with any `Iterable` object by obtaining an iterator and invoking the corresponding traversal operations.

## 2. Choosing State for ConcreteIterator

The state to store depends on the traversal strategy. For a linear collection traversed from start to end, you typically need:

- **cursor**: the position of the element to be returned on the next `next()` call. After returning an element, the cursor advances by one position.
- **lastReturned**: the position of the most recently returned element. This state is necessary if the iterator supports `remove()`, because only the element just traversed can be removed through the iterator.
- **expectedModCount**: the structural version of the collection at the time the iterator was created. The iterator compares this value against the current version to detect external structural modifications.

The iterator also needs to know the traversal boundary. The example below reads the collection's current size directly through the enclosing class; checking the version before each operation protects the traversal from using a stale boundary.

The cursor should have one consistent meaning. In the example, the cursor always points to the next element to be read, rather than the element just read. As a result, `hasNext()` only needs to check `cursor < size`, while `next()` reads at `cursor` and then increments `cursor`.

For other structures, the state can look completely different: a tree traversal iterator may hold a stack of pending nodes; a breadth-first iterator may hold a queue; a filtering iterator may buffer a found element that has not yet been returned.

## 3. Implementing an Iterator for a Linear Collection

The following example creates a small integer collection backed by an array. `IntSequence` implements `Iterable<Integer>`; the inner iterator class is the ConcreteIterator. To make the data-modification policy explicit, the example supports adding elements and allows removing the most recently returned element via `Iterator.remove()`.

```java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntSequence implements Iterable<Integer> {
    private int[] elements = new int[4];
    private int size;
    private int modCount;

    public void add(int value) {
        if (size == elements.length) {
            int[] expanded = new int[elements.length * 2];
            System.arraycopy(elements, 0, expanded, 0, size);
            elements = expanded;
        }

        elements[size++] = value;
        modCount++;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new SequenceIterator();
    }

    private void removeAt(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index);
        }

        int moved = size - index - 1;
        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }

        elements[--size] = 0;
        modCount++;
    }

    private final class SequenceIterator implements Iterator<Integer> {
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
            return cursor < size;
        }

        @Override
        public Integer next() {
            checkForComodification();

            if (cursor >= size) {
                throw new NoSuchElementException();
            }

            lastReturned = cursor;
            return elements[cursor++];
        }

        @Override
        public void remove() {
            checkForComodification();

            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "next() must be called before remove(), and remove() is allowed only once per next()."
                );
            }

            IntSequence.this.removeAt(lastReturned);
            cursor = lastReturned;
            lastReturned = -1;
            expectedModCount = modCount;
        }
    }
}
```

Several implementation details are worth noting:

- `iterator()` creates a new iterator instance. Each iterator has its own `cursor` and `lastReturned`, even though all of them read the same collection.
- `hasNext()` only checks whether elements remain; it does not move the cursor. Calling `hasNext()` multiple times consecutively does not lose elements.
- `next()` must throw `NoSuchElementException` when exhausted. It should not return a sentinel value like `null` to signal the end, because that value might be valid data in other collections.
- `remove()` deletes only the most recently returned element. After removal, `cursor` steps back to the removed index because subsequent elements shifted left. The iterator updates `expectedModCount` so it stays valid after the modification it performed itself.
- `add()` increments `modCount`. If the collection is structurally modified externally during traversal, the iterator detects the version mismatch and throws `ConcurrentModificationException`.

You can use the collection with `for-each`:

```java
IntSequence numbers = new IntSequence();
numbers.add(10);
numbers.add(20);
numbers.add(30);

for (int number : numbers) {
    System.out.println(number);
}
```

If you need to remove elements during traversal, keep a reference to the iterator to call `remove()`:

```java
Iterator<Integer> iterator = numbers.iterator();

while (iterator.hasNext()) {
    int number = iterator.next();
    if (number == 20) {
        iterator.remove();
    }
}
```

Each call to `numbers.iterator()` creates fresh traversal state. Therefore, two iterators can start independently:

```java
Iterator<Integer> first = numbers.iterator();
Iterator<Integer> second = numbers.iterator();

System.out.println(first.next());  // 10
System.out.println(second.next()); // 10
System.out.println(first.next());  // 20
```

The two iterators have separate cursors while sharing the underlying data. If one iterator removes an element using `remove()`, the other iterator will detect the structural change on its next operation.

## 4. Tracing the Cursor Through a Traversal

Suppose the collection contains `[10, 20, 30]` and the cursor starts at `0`:

| Operation | Cursor Before | Result | Cursor After |
|---|---:|---|---:|
| `hasNext()` | 0 | `true` | 0 |
| `next()` | 0 | 10 | 1 |
| `hasNext()` | 1 | `true` | 1 |
| `next()` | 1 | 20 | 2 |
| `next()` | 2 | 30 | 3 |
| `hasNext()` | 3 | `false` | 3 |

This table shows that `hasNext()` does not consume an element. Only `next()` moves the cursor. Once the cursor equals the collection size, `hasNext()` returns `false`; a subsequent call to `next()` must throw `NoSuchElementException`.

When designing an iterator, write down the exact meaning of the cursor and update it in exactly one place. If you advance the cursor in both `hasNext()` and `next()`, elements will be skipped.

## 5. Different Traversal Strategies

A ConcreteIterator is not required to use an index variable. It chooses the state and auxiliary data structures suited to the traversal order it needs to provide.

| Strategy | Typical State | How It Works |
|---|---|---|
| Forward traversal | Incrementing cursor | Reads elements from start to end; fits the array example above. |
| Reverse traversal | Decrementing cursor | Starts at the last element and steps backward toward the start. |
| Bidirectional traversal | Cursor and last returned element | Supports both `next()` and `previous()`, similar to `ListIterator<E>`. |
| Filtered traversal | Cursor plus look-ahead buffer | Skips elements that fail a condition and returns only matching elements. |
| Depth-first tree traversal | Stack of nodes or child iterators | Stores the path and pending branches to visit. |
| Breadth-first tree traversal | Queue of nodes | Processes nodes level by level. |
| Snapshot traversal | Data copy or reference | Traverses over the state captured when the iterator was created. |

For a filtering iterator, `hasNext()` often needs to find the next matching element ahead of time. The iterator should store the found element in a buffer along with a flag indicating whether the buffer is populated. That way, repeated `hasNext()` calls still return the same result; only `next()` consumes the buffered element.

With `ListIterator<E>`, the cursor represents the boundary between the previous element and the next element. `next()` reads the element after the cursor and advances; `previous()` moves the cursor back first and then reads the element before it. Beyond bidirectional traversal, `ListIterator` provides `nextIndex()`, `previousIndex()`, `set()`, and `add()`. Because modification operations complicate state, you must clearly specify which element can be modified or removed after each traversal step.

When choosing a strategy, consider whether traversal order is stable, whether backtracking is needed, whether filtering/flattening is required, and what the memory cost of auxiliary state is. A good iterator keeps only the state needed to satisfy the protocol correctly.

## 6. Collection Modification and Concurrent Traversal

An iterator needs an explicit policy when data changes during traversal. Common policies include:

- **Fail-fast**: the iterator records the structural version when created. If elements are added or removed externally, the iterator detects the version mismatch and throws `ConcurrentModificationException`. The `IntSequence` example above uses this approach.
- **Snapshot**: the iterator traverses a copy created when traversal begins. Subsequent changes to the original collection do not alter the current traversal, though copying costs additional memory and time.
- **Weakly consistent**: some concurrent collections permit traversal during updates. The iterator may reflect some changes according to the collection's contract, without necessarily representing a point-in-time consistent snapshot.

Fail-fast helps catch common usage mistakes, but it does not make a collection thread-safe. Checking `modCount` does not replace locks, synchronization, or memory visibility guarantees. In Java, fail-fast behavior is regarded as a best-effort bug-detection mechanism; you should not rely on `ConcurrentModificationException` to coordinate threads or guarantee correctness when multiple threads modify data concurrently.

The name `ConcurrentModificationException` can also be misleading: the error can occur when a single thread traverses and directly modifies the collection itself, without multiple threads being involved. For instance, adding an element to a collection inside a `for-each` loop can cause the iterator to fail-fast on the next operation. If you want to remove an element during traversal, use `Iterator.remove()` when supported. If multiple threads need access, choose a concurrent collection with a suitable iterator contract, use snapshots, or guard both traversal and updates with the same synchronization mechanism.

## 7. Testing State and Edge Cases

Do not test only the element order in the happy path. Test the contract of every operation and uncommon state transitions as well.

| Scenario | Expected Outcome |
|---|---|
| Empty collection | `hasNext()` returns `false`; `next()` throws `NoSuchElementException`. |
| Single-element collection | Returns the single element, then `hasNext()` returns `false`. |
| Multi-element collection | Returns all elements in order, without duplicates or omissions. |
| Repeated `hasNext()` calls | Result does not change and cursor does not advance. |
| Calling `next()` after exhaustion | Throws `NoSuchElementException`. |
| Calling `remove()` before `next()` | Throws `IllegalStateException`. |
| Calling `remove()` twice after one `next()` | Second call throws `IllegalStateException`. |
| Removing via iterator then continuing | The following element is not skipped. |
| External structural modification | Fail-fast iterator detects version mismatch. |
| Creating two iterators | Each iterator has an independent cursor. |

JUnit 5 test example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class IntSequenceTest {
    @Test
    void emptySequenceHasNoNextElement() {
        IntSequence sequence = new IntSequence();
        Iterator<Integer> iterator = sequence.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotAdvanceCursor() {
        IntSequence sequence = new IntSequence();
        sequence.add(10);
        sequence.add(20);
        Iterator<Integer> iterator = sequence.iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(10, iterator.next());
        assertEquals(20, iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void eachIteratorHasItsOwnCursor() {
        IntSequence sequence = new IntSequence();
        sequence.add(10);
        sequence.add(20);

        Iterator<Integer> first = sequence.iterator();
        Iterator<Integer> second = sequence.iterator();

        assertEquals(10, first.next());
        assertEquals(10, second.next());
        assertEquals(20, first.next());
    }

    @Test
    void removeUpdatesCursorAndCanOnlyFollowNextOnce() {
        IntSequence sequence = new IntSequence();
        sequence.add(1);
        sequence.add(2);
        sequence.add(3);
        Iterator<Integer> iterator = sequence.iterator();

        assertEquals(1, iterator.next());
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(2, iterator.next());
        assertEquals(3, iterator.next());
    }

    @Test
    void externalStructuralChangeIsDetected() {
        IntSequence sequence = new IntSequence();
        sequence.add(1);
        sequence.add(2);
        Iterator<Integer> iterator = sequence.iterator();

        assertEquals(1, iterator.next());
        sequence.add(3);

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }
}
```

These tests verify that the cursor does not shift unexpectedly, iterator states remain independent, removal updates position accurately, and external structural modifications are detected. When implementing another strategy such as reverse, filtered, or tree traversal, add test cases for that strategy's specific boundaries and auxiliary state.

## 8. ConcreteIterator Design Checklist

Before finalizing a ConcreteIterator, check these points:

1. Does the cursor represent the next element or the most recently returned element? Is that meaning consistent across every method?
2. Does `hasNext()` only check traversability without consuming data?
3. Does `next()` handle exhaustion properly and update state after retrieving the element?
4. If `remove()` is supported, does the iterator prevent out-of-order removal and adjust the cursor after the collection shifts?
5. Is the collection modification policy fail-fast, snapshot, or weakly consistent? Is this contract clearly stated?
6. Does each new iterator hold its own state and behave correctly when multiple iterators coexist?
7. Have empty collections, single-element collections, exhaustion, modification, and concurrent traversal cases been tested?

ConcreteIterator is where a traversal strategy turns into a stable protocol that clients can rely on. When state is minimized, cursor semantics are unambiguous, and the modification policy is decided upfront, the iterator becomes easy to test, easy to extend to other traversal orders, and preserves the encapsulation of the Iterator pattern.
