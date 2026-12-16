# Object Creation Cost, State Management, and Interface Extension

The Iterator pattern separates traversal operations from a collection's storage structure. Client code only needs to request the next element, so it can sequentially traverse a list, tree, data stream, or custom data source without knowing how elements are organized internally. This separation has design value, but it also introduces engineering decisions: where each traversal's state should live, how many resources an iterator consumes, and what capabilities the interface should expose.

This lesson focuses on those three decisions in Java. We will examine iterator creation cost, keeping state independent across traversals, the differences among **Iterator**, **Iterable**, and **ListIterator**, and the effects of modifying a collection while traversing it.

## 1. An Iterator Adds a Control Object per Traversal

A collection typically acts as a data source. When a client calls **iterator()**, the data source returns an iterator object representing a specific traversal. The iterator holds the current position and provides operations to check for or retrieve the next element.

~~~mermaid
flowchart LR
    A["Data source<br/>Iterable&lt;T&gt;"] -->|"iterator()"| B["First iterator<br/>cursor = 0"]
    A -->|"iterator()"| C["Second iterator<br/>cursor = 0"]
    B -->|"hasNext() / next()"| D["Elements"]
    C -->|"hasNext() / next()"| D
~~~

Two iterators can reference the same data source while maintaining two different traversal positions. This is why traversal state usually belongs to the iterator, rather than being stored as a single pointer inside the collection.

In Java:

- **Iterable<T>** describes a source capable of providing an iterator via **iterator()**.
- **Iterator<T>** describes a traversal pass, primarily through **hasNext()** and **next()**.
- **ListIterator<T>** extends **Iterator<T>** for lists, adding backward movement and certain modification operations.

A **for-each** loop over an **Iterable** object uses an iterator underneath. Therefore, each time a **for-each** loop starts on a standard collection, it starts a new traversal. Java arrays are a special case: **for-each** syntax on an array compiles into index-based access, because arrays do not implement **Iterable**.

## 2. Object Creation Cost and Traversal Cost

### 2.1. An Iterator Is Usually Small, but Not Free

For many collections in the Java standard library, creating an iterator takes constant time and auxiliary memory. An iterator object typically holds state such as:

- A reference to the data source or current node.
- The position of the next element to return.
- The most recently returned element, if **remove()** or **set()** is supported.
- Information to check for structural modifications, if the implementation has a fail-fast mechanism.

For example, an **ArrayList** iterator needs to know the next index. A linked list iterator needs to hold a reference to the next node. An iterator over a lazy data source may hold state to compute the next element when requested by the client.

Actual cost depends on the implementation. Do not infer that every **iterator()** call merely allocates a small object or always runs in O(1). A custom iterator might copy data, open resources, or prepare a snapshot; those tasks can take O(n) time and memory.

### 2.2. Comparing Several Common Implementations

The characteristics below describe typical implementations in the Java Collections Framework; they are not complexity guarantees for every class implementing **Iterable**.

| Data Source | Iterator Creation | Sequential Traversal | Key Notes |
|---|---:|---:|---|
| **ArrayList** | O(1) | O(n) | The iterator tracks array position and detects certain structural modifications. |
| **LinkedList** | O(1) | O(n) | The iterator steps from node to node; it does not search from the start for each element. |
| **CopyOnWriteArrayList** | O(1) | O(n) | The iterator holds an array snapshot at creation time; write operations must copy the array. |
| Self-snapshotting custom iterator | Potentially O(n) | O(n) | Preparing the snapshot may consume memory and time before returning the first element. |

With **LinkedList**, using an index loop that calls **get(i)** repeatedly can increase total cost to O(n²), because each lookup must walk through nodes. Using an iterator typically traverses the whole list in O(n). With **ArrayList**, index access is O(1), so an index loop still generally has O(n) total cost. Choose a traversal approach suited to the actual structure instead of assuming every **List** has identical access costs.

### 2.3. Separating Iterator Creation Cost from Element Creation Cost

The iterator object and the returned elements represent two different kinds of cost. The example below creates a new iterator for each traversal, without pre-building a collection holding all numbers in the range.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class IntRange implements Iterable<Integer> {
    private final int fromInclusive;
    private final int toExclusive;

    IntRange(int fromInclusive, int toExclusive) {
        if (toExclusive < fromInclusive) {
            throw new IllegalArgumentException("End must not be before start");
        }
        this.fromInclusive = fromInclusive;
        this.toExclusive = toExclusive;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int current = fromInclusive;

            @Override
            public boolean hasNext() {
                return current < toExclusive;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return current++;
            }
        };
    }
}
~~~

Each call to **iterator()** creates an iterator object with its own **current** variable. Returned **Integer** values may incur boxing cost; that is the cost of representing elements, not the cost of creating the iterator. On a very hot arithmetic code path, primitive-specialized APIs such as **PrimitiveIterator.OfInt** or **IntStream** may be considered, though only when profiling shows boxing is an actual issue.

### 2.4. When Is Allocation Cost Worth Caring About?

An iterator is typically a short-lived, small object created once per traversal. In most applications, this cost is smaller than the work of processing elements. The JVM may also optimize some allocations via JIT and escape analysis, depending on runtime context; do not rely on that optimization as an API guarantee.

Pay attention to iterator allocation when a profiler shows an extremely hot loop generating large volumes of short-lived objects, or when an iterator retains large buffers/snapshots. Measure using an appropriate benchmarking tool such as JMH and use a profiler to identify allocation sources. Avoid drawing conclusions from a simple **System.nanoTime()** measurement around a small loop, because JIT, warm-up, boxing, and dead-code elimination can skew results.

Do not reuse a stateful iterator across traversals just to avoid allocation. Doing so can cause two clients to overwrite each other's positions, break nested loops, or cause a traversal to start at an old position. If the data source needs to support repeated traversals, have each **iterator()** call create fresh state, except in special cases with a clear contract for immutable or exhausted iterators.

## 3. Managing Iterator State

### 3.1. State Belongs to the Traversal

An iterator is typically a small state machine. For a one-way forward iterator, minimum state can be the position of the next element. When removal or element replacement is supported, the implementation also needs to know which element was just returned and which operations are valid next.

The basic contract of **Iterator** must be kept consistent:

1. **hasNext()** answers whether there are elements left to retrieve. Repeatedly calling **hasNext()** must not advance the traversal position by itself.
2. **next()** returns the next element and advances state exactly once.
3. If no elements remain, **next()** must throw **NoSuchElementException**.
4. **remove()** is an optional operation. If the implementation does not support it, calling it must throw **UnsupportedOperationException**.

For an iterator supporting **remove()**, clients may only call this operation after a successful **next()** and only once for the element just returned. Calling **remove()** before **next()** or calling it repeatedly without a new **next()** results in **IllegalStateException**.

In the **IntRange** example, **current** is private state of the iterator. **IntRange** holds only two immutable bounds. Thus, two clients can interleave operations without altering each other's positions:

~~~java
Iterable<Integer> values = new IntRange(1, 4);

Iterator<Integer> first = values.iterator();
Iterator<Integer> second = values.iterator();

System.out.println(first.next());  // 1
System.out.println(first.next());  // 2
System.out.println(second.next()); // 1
~~~

If a shared **currentIndex** variable were placed inside the data source object, the second traversal would continue or alter the first traversal. That breaks the independence expected when an API provides multiple iterators.

### 3.2. Do Not Mutate State Inside hasNext()

A common mistake is writing **hasNext()** to both check and increment the position. A client can call **hasNext()** multiple times before **next()**, causing some elements to be skipped. The safe rule is that **hasNext()** only inspects current state; consuming the element and updating position happen inside **next()**.

For data sources that need to read one element ahead to determine whether data remains, the iterator can use a one-element buffer. In that case, **hasNext()** can load data into the buffer but must record the result so subsequent calls do not read away elements. **next()** takes the element from the buffer and then clears the loaded state. This is still explicitly managed state, not a reason for every **hasNext()** call to read an additional element.

### 3.3. Modifying a Collection During Traversal

A collection may change while an iterator is active. Modifications through the iterator itself must be distinguished from direct modifications on the collection:

- If the iterator supports **remove()**, use that operation to remove the element just returned. The implementation can update its position and modification-tracking state accordingly.
- If code calls **add()**, **remove()**, or a structurally modifying operation directly on the collection while an iterator is traversing, behavior depends on the collection's contract.
- With many collections like **ArrayList**, structural modification from outside the iterator typically makes the iterator fail-fast and may throw **ConcurrentModificationException**.

Example of safe removal via the iterator when the implementation supports it:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<String> names = new ArrayList<>(Arrays.asList("An", "", "Binh"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isEmpty()) {
        iterator.remove();
    }
}
~~~

Fail-fast is only a bug-detection mechanism during development and normal usage. Java documentation describes this as best-effort behavior; programs must not rely on **ConcurrentModificationException** to guarantee correctness. The absence of an exception also does not prove that concurrent access is safe.

### 3.4. Concurrent Traversal

A standard **Iterator** does not become thread-safe automatically. Sharing the same iterator across multiple threads can cause threads to contend and corrupt traversal order or state. Even when each thread has its own iterator, concurrent modifications to the collection must still obey that collection's synchronization contract.

Common options include:

- Use locks or external synchronization if you need to protect a collection that does not support concurrent access.
- Use a concurrent collection when coordinating reads and writes from multiple threads. Iterators of these classes may have a weakly consistent contract, meaning the traversal can reflect some changes occurring during traversal without necessarily being a consistent snapshot.
- Use **CopyOnWriteArrayList** when reads are frequent, writes are rare, and the cost of copying the array on writes is acceptable. Its iterator traverses a snapshot from the time the iterator was created and does not reflect changes after that point.

Choose a collection according to the consistency semantics the application needs, not merely based on whether its iterator throws an exception.

## 4. Extending Interfaces Without Making Contracts Bloated

### 4.1. Choosing the Right Level of Abstraction

Three core interfaces serve three distinct needs:

| Interface | Role | When to Use |
|---|---|---|
| **Iterator<T>** | A one-way forward traversal cursor | Client needs control over a specific traversal pass. |
| **Iterable<T>** | Source capable of providing an iterator | API wants to let clients use **for-each** or obtain an iterator themselves. |
| **ListIterator<T>** | Iterator specialized for **List**, supporting backward movement and edits | Client truly needs bidirectional traversal, indices, or updates at the current position. |

If the API only needs to permit sequential reading, **Iterable<T>** is usually a sufficient contract. If the API returns **Iterator<T>**, the client receives a specific traversal pass immediately and cannot request a new pass from that object. If the API returns **List<T>**, the client also receives capabilities such as index access and list modification; do not widen the contract that far if callers do not need it.

An **Iterable** also does not automatically guarantee that the data source can be traversed infinitely many times or yields the same results on every pass. For one-shot sources such as external cursors or event streams, state explicitly in documentation that only a single traversal is supported. If the API promises multiple independent passes, each call to **iterator()** must allocate separate state and describe how underlying data changes between passes.

### 4.2. Keep Interfaces Small and Separate Optional Capabilities

Not every iterator can remove elements. **Iterator.remove()** is an optional operation; the default implementation throws **UnsupportedOperationException**. This design lets read-only sources provide an iterator without pretending to support mutation.

**ListIterator** is an example of a specialized interface for broader needs. It adds **hasPrevious()**, **previous()**, **nextIndex()**, **previousIndex()**, **add()**, and **set()**. These operations suit lists, but lack general meaning across all data structures. Putting them into a general iterator interface would force other implementations to provide inappropriate operations or throw exceptions in too many places.

With **ListIterator**, **next()** retrieves the element at the cursor position and advances the cursor; **previous()** retrieves the element immediately before the cursor and moves the cursor backward. **add(e)** inserts an element immediately before the element that **next()** would return next. **set(e)** replaces the most recent element returned by **next()** or **previous()**. These rules allow clients to edit a list at the current traversal position without recalculating indices manually.

When extending an API, consider in order:

1. Keep the base interface limited to operations every implementation can execute properly.
2. Split specialized capabilities into a sub-interface or dedicated API, just as **ListIterator** extends **Iterator**.
3. Use default methods when a semantically sound default implementation exists for all existing implementations.
4. Clearly document which operations are optional, valid call preconditions, and exceptions that may occur.

Adding an abstract method to a public interface can force existing implementing classes to update. Default methods since Java 8 can help add behavior without requiring every implementation to rewrite immediately, but are only safe when the default behavior genuinely fits the contract. A default method cannot validly guess how to remove an element from every kind of data source.

### 4.3. Avoid Leaking Storage Details

Clients should depend on published traversal behavior, not on whether the data source uses an array, linked list, or tree. Returning a concrete implementation type may cause clients to start relying on that class's specific methods and make changing the storage structure harder later.

For example, an API that only permits sequential reading can expose **Iterable<Task>**:

~~~java
public interface TaskCatalog {
    Iterable<Task> tasks();
}
~~~

The implementation may use an **ArrayList**, a tree structure, or a lazily computed data source. The client depends only on the traversal contract:

~~~java
for (Task task : catalog.tasks()) {
    process(task);
}
~~~

If snapshot guarantees, stable ordering, re-traversability, or removal capability are needed, those properties must be explicitly described in the contract. Exposing the **Iterable** type alone does not automatically convey all these guarantees.

Another note: **Iterator** has no **close()** method. If each traversal owns resources such as files or connections, design an explicit resource lifecycle, such as using a **Stream** closeable via try-with-resources or a specialized interface combining **Iterator** and **AutoCloseable**. Do not leave clients guessing when resources are released.

## 5. Testing State and Edge Cases

Testing an iterator requires verifying both returned data and state-transition rules. For **IntRange** above, key cases include:

- Empty range: **hasNext()** returns **false** from the start.
- Single-element range: returns that element and then ends.
- Calling **hasNext()** multiple times: does not skip elements.
- Creating two iterators: their states are independent.
- Calling **next()** after exhaustion: throws **NoSuchElementException**.
- Invalid input range: constructor rejects an end bound smaller than the start bound.

Example tests using JUnit 5:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class IntRangeTest {
    @Test
    void emptyRangeHasNoNextElement() {
        Iterator<Integer> iterator = new IntRange(5, 5).iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void repeatedHasNextDoesNotAdvanceIterator() {
        Iterator<Integer> iterator = new IntRange(1, 2).iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals(Integer.valueOf(1), iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void singleElementRangeReturnsExactlyOneValue() {
        Iterator<Integer> iterator = new IntRange(7, 8).iterator();

        assertTrue(iterator.hasNext());
        assertEquals(Integer.valueOf(7), iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void eachIteratorOwnsIndependentState() {
        Iterable<Integer> values = new IntRange(1, 4);
        Iterator<Integer> first = values.iterator();
        Iterator<Integer> second = values.iterator();

        assertEquals(Integer.valueOf(1), first.next());
        assertEquals(Integer.valueOf(2), first.next());
        assertEquals(Integer.valueOf(1), second.next());
    }

    @Test
    void reversedRangeIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> new IntRange(4, 1));
    }
}
~~~

For iterators over mutable collections, add tests for **remove()** if supported, external structural modifications, and snapshot or weakly consistent contracts if the collection has concurrent access. Do not write tests requiring every iterator to throw **ConcurrentModificationException**, because fail-fast is not a synchronization guarantee.

## 6. Selection Guidelines in Practical Design

| Need | Design Direction |
|---|---|
| Sequential reading, no modification needed | Expose **Iterable<T>** or accept **Iterator<T>** depending on which side owns starting the traversal. |
| Multiple traversals or nested loops | Have each **iterator()** call create independent state; document clearly if the source supports only one pass. |
| Bidirectional traversal and updates at current position | Use **ListIterator<T>** when the source is truly a list. |
| Removing elements during traversal | Use **Iterator.remove()** if the implementation supports it and follow call rules. |
| Traversing large or lazily generated data | Avoid materializing all data if unnecessary; control buffers and resource lifecycles. |
| Concurrent reading and writing | Choose a collection by consistency contract, or synchronize access; do not use fail-fast instead of locks. |
| Optimizing a hot loop | Measure time, allocations, and GC before replacing an iterator with specialized traversal. |

When reviewing an Iterator design, ask yourself: which objects are created per traversal; which state belongs to the data source and which belongs to the iterator; whether two traversals can run interleaved; how the collection is allowed to change during traversal; and what operations clients genuinely need. These answers determine API cost and stability far more than trying to shave off a single small allocation.

## 7. Self-Assessment

1. Why should traversal position state usually reside inside the iterator rather than inside the collection?
2. Why might a custom iterator have an O(n) creation cost, even though an **ArrayList** iterator is typically created in O(1)?
3. If **hasNext()** is called three times before **next()**, what behavior must a correct iterator exhibit?
4. Why cannot **ConcurrentModificationException** be used as a data-protection mechanism when multiple threads access a collection concurrently?
5. When should **ListIterator<T>** be exposed instead of only exposing **Iterator<T>**?
6. If an API needs to support re-traversal, what must be determined about the state of each **iterator()** call?

A good Iterator keeps each traversal's state independent, faithfully obeys the **Iterator** contract, and exposes only capabilities the data source can support. Such a design lets clients traverse sequentially without depending on storage structure, while keeping API cost and behavior predictable.
