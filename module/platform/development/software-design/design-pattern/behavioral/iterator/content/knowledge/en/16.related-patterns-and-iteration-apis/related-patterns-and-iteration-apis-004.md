# Iterator and Adapter When Unifying Data Source Protocols

The **Iterator** pattern provides a sequential traversal protocol so clients can fetch elements one by one without knowing whether a collection stores data in an array, linked list, or another structure. In real systems, however, data sources do not always expose the exact protocol a client expects. A legacy API might use **Enumeration**, an external library might use its own cursor, or a source might only expose **hasMoreElements()** and **nextElement()**.

The **Adapter** pattern resolves that incompatibility by wrapping an existing object and translating its protocol into the protocol the client requires. When combining both patterns, Adapter converts the data source to **Iterator<E>** or **Iterable<E>**, while Iterator remains responsible for representing traversal state and operations.

A classic Java example is converting **Enumeration<E>** into **Iterator<E>**. Both APIs have equivalent intent but different method names: **hasMoreElements()** corresponds to **hasNext()**, and **nextElement()** corresponds to **next()**. This lesson builds bidirectional adapters, distinguishes single-pass sources from repeatable Iterables that create fresh iterators, and identifies what Adapter does not change on its own, such as null policies, synchronization, or resource lifecycles.

## 1. Distinguishing the roles of Iterator and Adapter

The two patterns work together but solve different problems:

| Aspect | Iterator | Adapter |
|---|---|---|
| Goal | Provide a way to traverse elements via a unified protocol | Convert an existing interface into an interface the client expects |
| Core problem | How to retrieve the next element and know when traversal ends | How to use an object with an incompatible protocol |
| Typical participants | **Iterator<E>**, **Iterable<E>**, collection | Adapter holding a reference to the wrapped object |
| Responsibility | Manage cursor, state, order, and exhaustion condition | Map operations, arguments, results, and exceptions between two protocols |
| Example | Traversing **List<E>** using **hasNext()** and **next()** | Wrapping **Enumeration<E>** as **Iterator<E>** |

Iterator is a behavioral pattern because it focuses on sequential access to elements. Adapter is a structural pattern because it connects two incompatible interfaces through an intermediary object.

Not every wrapper is an Adapter. If a wrapper keeps the exact interface the caller already uses and only adds responsibilities such as logging, caching, or permission checks, it is closer to a Decorator. Adapter is used when the client requires a different protocol.

## 2. Enumeration and Iterator: two corresponding protocols

**Enumeration<E>** is a legacy traversal API in Java. It has two main methods:

- **hasMoreElements()** indicates whether more elements remain.
- **nextElement()** returns the next element.

**Iterator<E>** has:

- **hasNext()** indicates whether more elements remain.
- **next()** returns the next element.
- **remove()** is an optional operation that may be unsupported.

Basic mapping:

| Enumeration | Iterator | Meaning |
|---|---|---|
| **hasMoreElements()** | **hasNext()** | Check if elements remain |
| **nextElement()** | **next()** | Retrieve the next element |
| No equivalent operation | **remove()** | Adapter cannot invent removal if the source does not support it |

Both protocols allow null elements if the specific source allows them. Null is not an end-of-data signal; exhaustion is determined by the check method, and a retrieval call past the end must follow the exception contract.

## 3. Object Adapter: wrapping Enumeration as Iterator

In Java, the common approach is an **object adapter**: the adapter class holds a reference to an Enumeration and delegates each call to the corresponding method.

~~~java
import java.util.Enumeration;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class EnumerationIterator<E> implements Iterator<E> {
    private final Enumeration<? extends E> source;

    public EnumerationIterator(Enumeration<? extends E> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    @Override
    public boolean hasNext() {
        return source.hasMoreElements();
    }

    @Override
    public E next() {
        if (!source.hasMoreElements()) {
            throw new NoSuchElementException("Enumeration is exhausted");
        }
        return source.nextElement();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "Enumeration does not support removal");
    }
}
~~~

The adapter forwards **hasMoreElements()** to **hasNext()** and **nextElement()** to **next()**. It does not copy elements into a new collection, so data is pulled one element at a time when the caller requests it.

**Enumeration** has no remove operation. Therefore, the adapter throws **UnsupportedOperationException** when the client calls **remove()**. Do not silently ignore this call or try to remove elements by copying the entire source into another list, because that would produce different semantics from the original source.

### 3.1. Checking exhaustion state

By the **Iterator** contract, when no elements remain, **next()** throws **NoSuchElementException**. The adapter checks **hasMoreElements()** before calling **nextElement()** to make this contract explicit.

If the source is exhausted, subsequent calls continue to throw **NoSuchElementException**. The adapter does not return a fake null to signal the end, because null may be a valid element.

### 3.2. Preserving null elements

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Enumeration;
import java.util.Iterator;
import java.util.List;

List<String> values = Arrays.asList("An", null, "Binh");
Enumeration<String> enumeration = Collections.enumeration(values);
Iterator<String> iterator = new EnumerationIterator<>(enumeration);

while (iterator.hasNext()) {
    String value = iterator.next();
    System.out.println(value);
}
~~~

The traversal yields all three elements, including null in the middle. The adapter only translates the protocol; it does not alter the source's element policy.

## 4. Bidirectional adapters between Iterator and Enumeration

Sometimes a legacy library expects an **Enumeration**, while modern code already has an **Iterator**. You can create an adapter in the reverse direction:

~~~java
import java.util.Enumeration;
import java.util.Iterator;
import java.util.Objects;

public final class IteratorEnumeration<E> implements Enumeration<E> {
    private final Iterator<? extends E> source;

    public IteratorEnumeration(Iterator<? extends E> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    @Override
    public boolean hasMoreElements() {
        return source.hasNext();
    }

    @Override
    public E nextElement() {
        return source.next();
    }
}
~~~

In this direction, **nextElement()** calls **Iterator.next()** directly. When the iterator is exhausted, **NoSuchElementException** is propagated according to the contracts of both APIs.

Bidirectional adapters help integrate legacy and modern APIs incrementally. However, each adapter should translate only the required protocol. Avoid creating one generic class with multiple conditional branches for every source type, as that blurs responsibilities and complicates testing.

## 5. Wrapping Enumeration into a multi-pass Iterable

An **Enumeration** is a stateful cursor. Once an element is retrieved, the cursor advances and cannot rewind. Thus, an adapter wrapping a single Enumeration instance usually works for only one traversal pass.

To return an **Iterable<E>** that can create a new iterator per pass, you need a factory supplying a **fresh Enumeration** on every **iterator()** call. A **Supplier** can be used:

~~~java
import java.util.Enumeration;
import java.util.Iterator;
import java.util.Objects;
import java.util.function.Supplier;

public final class EnumerationAdapters {
    private EnumerationAdapters() {
    }

    public static <E> Iterable<E> asIterable(
            Supplier<? extends Enumeration<E>> sourceFactory) {
        Objects.requireNonNull(sourceFactory, "sourceFactory");

        return () -> {
            Enumeration<E> enumeration = Objects.requireNonNull(
                    sourceFactory.get(),
                    "sourceFactory returned null");
            return new EnumerationIterator<>(enumeration);
        };
    }
}
~~~

Example:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<String> names = Arrays.asList("An", "Binh", "Chi");

Iterable<String> iterable = EnumerationAdapters.asIterable(
        () -> Collections.enumeration(names));

for (String name : iterable) {
    System.out.println(name);
}

// Each for loop creates a new Enumeration and Iterator.
for (String name : iterable) {
    System.out.println(name);
}
~~~

Both loops start from the first element because the factory creates a fresh Enumeration from the same underlying source. If the factory were replaced by returning the same already-used Enumeration instance, the second pass would resume from the old position or see an exhausted source.

**Iterable** does not automatically guarantee that every implementation is repeatable. An Iterable can be one-shot if it always returns the same cursor. Repeatability must be documented; the factory needs to produce a fresh source with independent state if clients are allowed to traverse multiple times.

### 5.1. Do not confuse a single-pass adapter with a multi-pass adapter

| Wrapped source | Result | Number of passes |
|---|---|---|
| A specific **Enumeration<E>** | **Iterator<E>** | Single pass over that cursor |
| A factory creating a new Enumeration | **Iterable<E>** | Repeatable; each pass creates a new cursor |
| A specific **Iterator<E>** wrapped as Enumeration | **Enumeration<E>** | Single pass over that iterator |

If the underlying source can only be read once, such as a socket or network stream, a factory cannot automatically replay fresh data. Make it clear whether callers may consume only once or whether data must be buffered if business logic truly requires replay.

### 5.2. When should you materialize into a List?

Java also provides **Collections.list(enumeration)** to convert an entire Enumeration into a List:

~~~java
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;

Enumeration<String> enumeration = legacySource.elements();
List<String> snapshot = Collections.list(enumeration);

// The snapshot can be traversed multiple times.
for (String value : snapshot) {
    process(value);
}
~~~

This differs from an Adapter:

| Approach | Behavior | Cost and limitations |
|---|---|---|
| **EnumerationIterator** | Reads one element at a time on caller demand | Does not copy the collection; suited for single-pass or large sources |
| **Collections.list()** | Consumes the entire Enumeration and stores results in a List | Requires O(n) memory, but allows repeated passes and List API usage |
| Factory creating new Enumerations | Creates a new cursor on each pass | Only works if the source can genuinely recreate its initial state |

Choose Adapter when the client only needs the traversal protocol and lazy reading. Choose materialization when you need a saved snapshot, repeated passes over the same data, indexed access, or List API operations. Do not materialize a large source just to rename two methods.

## 6. Adapter does not change source semantics on its own

An adapter should translate the protocol without silently altering ordering, data, or error policies. Several aspects deserve attention:

### 6.1. Element order

If the source returns elements in a defined order, the adapter must preserve that order. The adapter should not sort, deduplicate, or group elements unless that transformation is explicitly specified in its contract.

### 6.2. Nulls and duplicates

The adapter should not use null as a sentinel. If the source allows null, **next()** returns null as normal data. If the source allows duplicates, the adapter preserves every occurrence.

### 6.3. Exceptions

| Condition | Behavior |
|---|---|
| Null input source when creating the adapter | Throw **NullPointerException** immediately at the boundary |
| Source exhausted when calling **next()** | Throw **NoSuchElementException** |
| Calling **remove()** on an Enumeration adapter | Throw **UnsupportedOperationException** |
| Underlying source throws another runtime error | Propagate the original error unless the adapter has a published translation rule |

Do not catch every exception and convert it into one generic type. That prevents clients from distinguishing an exhausted source from an actual read failure.

### 6.4. Synchronization and thread safety

An adapter does not make the underlying source thread-safe on its own. If the underlying Enumeration or Iterator does not support concurrent access, multiple threads calling the same adapter can still cause race conditions or advance the cursor out of expected order.

If an adapter must be shared across threads, define clearly who owns the cursor and how access is coordinated. Typically, each consumer should have its own cursor if the source supports creating new ones; if the source has only one cursor, synchronize across the entire check-and-fetch operation.

### 6.5. Resource lifecycle

**Iterator** and **Iterable** have no **close()** method. If the data source holds resources such as a file, socket, or JDBC **ResultSet**, the Adapter should not hide the responsibility of closing those resources. You can use a **Stream** with **close()**, a dedicated **AutoCloseable** abstraction, or a callback API managing resources with try-with-resources.

## 7. Comparing Adapter with Decorator and Facade

These patterns can all use composition to hold another object, but their goals differ:

| Pattern | Interface relationship | Purpose |
|---|---|---|
| Adapter | Provides a different interface from the wrapped object | Allows a client to use an incompatible API |
| Decorator | Keeps the same interface as the wrapped object | Adds behavior such as logging, caching, or timing |
| Facade | Provides a simpler interface for a group of components | Reduces complexity when using a subsystem |

For example, **EnumerationIterator** is an Adapter because the client expects **Iterator** while the source only provides **Enumeration**. A **LoggingIterator** that implements **Iterator** and logs before/after each **next()** call is typically a Decorator because it keeps the Iterator interface and adds behavior.

## 8. Testing Adapter with JUnit 5

Tests should verify protocol mapping, exhaustion state, nulls, unsupported operations, reverse adaptation, and creating fresh iterators from a factory.

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Enumeration;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class EnumerationAdaptersTest {
    @Test
    void adaptsEnumerationToIteratorInOriginalOrder() {
        List<String> values = Arrays.asList("An", "Binh", "Chi");
        Iterator<String> iterator = new EnumerationIterator<>(
                Collections.enumeration(values));

        assertEquals("An", iterator.next());
        assertEquals("Binh", iterator.next());
        assertEquals("Chi", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void adapterPreservesNullElements() {
        List<String> values = Arrays.asList("An", null, "Chi");
        Iterator<String> iterator = new EnumerationIterator<>(
                Collections.enumeration(values));

        assertEquals("An", iterator.next());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertEquals("Chi", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void removeIsUnsupportedBecauseEnumerationHasNoRemove() {
        Iterator<String> iterator = new EnumerationIterator<>(
                Collections.enumeration(Collections.singletonList("An")));

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }

    @Test
    void nullEnumerationIsRejectedAtConstruction() {
        assertThrows(NullPointerException.class,
                () -> new EnumerationIterator<String>(null));
    }

    @Test
    void iterableFactoryCreatesFreshEnumerationForEachTraversal() {
        List<String> values = Arrays.asList("An", "Binh");
        Iterable<String> iterable = EnumerationAdapters.asIterable(
                () -> Collections.enumeration(values));

        assertEquals(values, drain(iterable.iterator()));
        assertEquals(values, drain(iterable.iterator()));
    }

    @Test
    void iteratorCanBeAdaptedBackToEnumeration() {
        Enumeration<String> enumeration = new IteratorEnumeration<>(
                Arrays.asList("An", "Binh").iterator());

        assertTrue(enumeration.hasMoreElements());
        assertEquals("An", enumeration.nextElement());
        assertEquals("Binh", enumeration.nextElement());
        assertFalse(enumeration.hasMoreElements());
        assertThrows(NoSuchElementException.class, enumeration::nextElement);
    }

    private static <E> List<E> drain(Iterator<E> iterator) {
        java.util.ArrayList<E> result = new java.util.ArrayList<>();
        iterator.forEachRemaining(result::add);
        return result;
    }
}
~~~

These tests do not require the adapter to copy data. They verify that the adapter forwards methods properly, preserves order and null elements, and respects the source's operation limits.

## 9. Design checklist for traversal protocol Adapters

Before writing an adapter, answer:

1. Which interface does the client need: **Iterator**, **Iterable**, **Enumeration**, or a specialized cursor?
2. What operations does the existing source expose, and how is exhaustion represented?
3. Is the source a single-pass cursor, or can a new cursor be created for each pass?
4. Are ordering, nulls, duplicates, and exceptions preserved?
5. Are optional operations like **remove()** supported by the source?
6. Who is responsible for synchronization and closing resources?
7. Is the adapter only translating the protocol, or has it inadvertently changed the source's data and policies?

Iterator and Adapter work well together when a system has multiple data sources with different APIs but clients need a unified way to traverse them. Iterator defines the traversal operations; Adapter converts legacy sources to that protocol. A proper adapter preserves the source's order, data, and limits, clearly documents whether the source is single-pass or multi-pass, and does not claim capabilities that the wrapped object does not provide.
