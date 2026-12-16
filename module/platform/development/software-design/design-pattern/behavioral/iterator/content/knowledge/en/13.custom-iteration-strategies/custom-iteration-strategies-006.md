# Mapping Iterator Element Types and Propagating Converter Exceptions

## Objectives

After this lesson, you will be able to:

- Explain how a mapping iterator transforms elements of source type `S` into values of target type `T` without creating an intermediate collection.
- Design the adapter using `Function<? super S, ? extends T>`.
- Distinguish checking for the next element from performing the transformation.
- Determine how exceptions from the source iterator and the mapper propagate to callers.
- Understand the checked-exception limitation of `Iterator.next()`.
- Choose between propagating runtime exceptions, wrapping checked exceptions, or using a dedicated cursor interface.
- Test laziness, ordering, `null`, exhaustion state, and mapper failures.

## The Problem: Iterating Over One Type While Returning Another

A collection may store `Customer` objects, whereas a screen only needs display names. You could build a new list of names before rendering, but that requires allocating and storing all results upfront.

Another option is creating an iterator adapter. The adapter holds a source iterator and a conversion function. Whenever client code calls `next()`, the adapter fetches one source element, applies the conversion function, and returns the result.

~~~text
Iterator<Customer>
       |
       | next() -> Customer
       v
  MappingIterator
       |
       | mapper.apply(customer)
       v
     String
       |
       v
Iterator<String>
~~~

Example:

~~~java
List<Customer> customers = loadCustomers();

Iterator<String> displayNames =
    new MappingIterator<>(
        customers.iterator(),
        Customer::displayName
    );

while (displayNames.hasNext()) {
    System.out.println(displayNames.next());
}
~~~

Client code only sees `Iterator<String>`. It does not need to know the source iterator traverses `Customer`, nor does it need to build an intermediate `List<String>`.

This is an iterator adapter: it preserves Java's standard traversal interface while changing the returned value type.

## Type Contract of a Mapping Iterator

A general-purpose design takes two arguments:

- A source iterator that can return `S` or a subtype of `S`.
- A conversion function that accepts `S` or a supertype of `S`, and returns `T` or a subtype of `T`.

The appropriate signature is:

~~~java
Iterator<? extends S> source
Function<? super S, ? extends T> mapper
~~~

The wildcards express variance compatibility in both directions:

| Component | Meaning | Rationale |
|---|---|---|
| `Iterator<? extends S>` | Source iterator returning `S` or a subtype of `S`. | The adapter only reads source elements, so it can accept an iterator of a subtype. |
| `Function<? super S, ? extends T>` | Function accepting `S` or a supertype of `S` and returning `T` or a subtype of `T`. | A more general function can still process source elements; a more specific result is still assignable to `T`. |

For example, a function accepting `CharSequence` can process `String` source elements. A function returning `StringBuilder` can also supply results for target type `CharSequence`.

~~~java
Iterator<String> source = List.of("An", "Binh").iterator();

Function<CharSequence, StringBuilder> toBuilder =
    value -> new StringBuilder(value);

Iterator<CharSequence> result =
    new MappingIterator<>(source, toBuilder);
~~~

Omitting wildcards and accepting only `Function<S, T>` makes the API less flexible when a function has a broader parameter type or a narrower return type.

## Implementing MappingIterator

The first version is read-only. It does not store all transformed results; each `next()` call transforms a single element on demand.

~~~java
import java.util.Iterator;
import java.util.Objects;
import java.util.function.Function;

public final class MappingIterator<S, T> implements Iterator<T> {
    private final Iterator<? extends S> source;
    private final Function<? super S, ? extends T> mapper;

    public MappingIterator(
            Iterator<? extends S> source,
            Function<? super S, ? extends T> mapper) {

        this.source = Objects.requireNonNull(source, "source");
        this.mapper = Objects.requireNonNull(mapper, "mapper");
    }

    @Override
    public boolean hasNext() {
        return source.hasNext();
    }

    @Override
    public T next() {
        S value = source.next();
        return mapper.apply(value);
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
            "MappingIterator is read-only"
        );
    }
}
~~~

There are four key points:

1. The adapter holds a reference to the source iterator without copying the collection.
2. `hasNext()` only asks the source whether elements remain. It does not invoke the mapper.
3. `next()` retrieves one source element and calls the mapper exactly once for that element.
4. `remove()` is explicitly rejected so the adapter does not have to resolve deleting source elements when conversion fails.

When the source is exhausted, `source.next()` throws `NoSuchElementException` per the iterator contract. The adapter does not use `null` as an end signal.

### Creating a Factory Method

You can provide a utility method so call sites do not need to write the class name directly:

~~~java
import java.util.Iterator;
import java.util.function.Function;

public final class Iterators {
    private Iterators() {
    }

    public static <S, T> Iterator<T> map(
            Iterator<? extends S> source,
            Function<? super S, ? extends T> mapper) {

        return new MappingIterator<>(source, mapper);
    }
}
~~~

Usage:

~~~java
Iterator<String> names = Iterators.map(
    customers.iterator(),
    Customer::displayName
);
~~~

The factory method keeps the return type as `Iterator<T>`. Client code depends on the standard contract rather than the `MappingIterator` implementation class.

## Lazy Conversion: Mapper Runs Only When next() Is Called

A mapping iterator is lazy because it does not transform all elements when constructed.

~~~java
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

List<Integer> numbers = List.of(2, 4, 6);
AtomicInteger calls = new AtomicInteger();

Iterator<String> labels = new MappingIterator<>(
    numbers.iterator(),
    number -> {
        calls.incrementAndGet();
        return "item-" + number;
    }
);

System.out.println(calls.get()); // 0
System.out.println(labels.hasNext()); // true
System.out.println(calls.get()); // 0

System.out.println(labels.next()); // item-2
System.out.println(calls.get()); // 1
~~~

This sequence matters:

- Creating the adapter does not traverse the source.
- Calling `hasNext()` performs no conversions.
- Each successful `next()` pass through the mapper produces one result.
- If client code only needs the first few elements, the remaining elements are never converted.

Lazy mapping is useful when the source is large, conversions are expensive, or clients may stop early. It also means results are produced on demand; the mapper does not run upfront to detect all errors.

## How Are Exceptions from the Mapper Propagated?

`Function.apply()` does not declare checked exceptions. Even so, a conversion function can throw runtime exceptions such as `IllegalArgumentException`, `NullPointerException`, or any subclass of `RuntimeException`.

In the simple implementation, the adapter does not catch exceptions:

~~~java
@Override
public T next() {
    S value = source.next();
    return mapper.apply(value);
}
~~~

Without a `catch` block, runtime exceptions from the mapper propagate directly to the caller. The adapter does not alter the exception type, wrap it in another exception, or silently skip failing elements.

Example:

~~~java
List<String> codes = List.of("A12", "B-INVALID", "C30");

Iterator<Integer> lengths = new MappingIterator<>(
    codes.iterator(),
    code -> {
        if (code.startsWith("B-")) {
            throw new IllegalArgumentException(
                "Invalid code: " + code
            );
        }
        return code.length();
    }
);

System.out.println(lengths.next()); // 3
System.out.println(lengths.next()); // IllegalArgumentException
~~~

The caller can catch the exact exception type at an appropriate boundary:

~~~java
try {
    int length = lengths.next();
    process(length);
} catch (IllegalArgumentException exception) {
    logInvalidInput(exception.getMessage());
}
~~~

Do not catch every `RuntimeException` and return `null` or a default value unless the contract explicitly defines a recovery rule. Doing so hides conversion failures and makes it hard for callers to distinguish valid data from fallback values.

### Exceptions from the Source Iterator Also Propagate

The mapper is not the only place where exceptions can occur. `source.hasNext()` or `source.next()` can also throw exceptions per the source's contract, such as `ConcurrentModificationException` from a fail-fast iterator.

Because the simple adapter forwards calls directly, source exceptions also reach the caller:

~~~java
@Override
public boolean hasNext() {
    return source.hasNext();
}

@Override
public T next() {
    S value = source.next();
    return mapper.apply(value);
}
~~~

Do not convert every source exception into a generic mapper failure. The two causes mean different things:

- The source failed while accessing data or detecting modifications.
- The mapper failed while converting an already-retrieved value.

Preserving the original exception lets the caller choose the right handling.

## What Happens When the Mapper Fails?

An important detail of lazy conversion is that the source advances before the mapper executes:

~~~java
S value = source.next();
return mapper.apply(value);
~~~

If `source.next()` returns an element and `mapper.apply(value)` throws an exception, that source element has already been consumed from the source iterator's position. The adapter cannot rewind the source iterator to retry the same element.

Example:

~~~java
Iterator<Integer> source = List.of(1, 2, 3).iterator();

Iterator<Integer> mapped = new MappingIterator<>(
    source,
    value -> {
        if (value == 1) {
            throw new IllegalStateException("Cannot map 1");
        }
        return value * 10;
    }
);

mapped.next(); // Throws IllegalStateException; source already moved past 1
mapped.next(); // Returns 20
~~~

This behavior must be clearly documented in the adapter's contract: the mapper runs after the source returns an element; a mapper failure does not roll back source state.

If an application needs to retry a failing element, it must choose a different design, such as:

- Buffering the fetched source value and discarding the buffer only after conversion succeeds.
- Using a source capable of replay or mark/reset positioning.
- Separating reading and consumption acknowledgment into two explicit operations.

A retry buffer requires defining additional state: which element is pending conversion, whether the mapper may be re-invoked, and what happens if the mapper has side effects. Do not add implicit retries to a general-purpose iterator because the mapper might not be idempotent.

## hasNext() Should Not Perform the Conversion

A simple mapping iterator lets `hasNext()` merely delegate to the source. This avoids two issues:

1. Calling `hasNext()` multiple times does not run the mapper repeatedly.
2. If the mapper fails or has side effects, the error surfaces only when a value is actually requested via `next()`.

Verification example:

~~~java
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger mappedCount = new AtomicInteger();

Iterator<Integer> mapped = new MappingIterator<>(
    List.of(10, 20).iterator(),
    value -> {
        mappedCount.incrementAndGet();
        return value / 10;
    }
);

mapped.hasNext();
mapped.hasNext();

System.out.println(mappedCount.get()); // 0

mapped.next();

System.out.println(mappedCount.get()); // 1
~~~

Another adapter might intentionally cache results to support filtering, lookahead, or peeking. In that case, it needs buffer state and must ensure `hasNext()` neither drops nor re-converts an element. That is a separate strategy and should not be mixed into a basic one-to-one mapping iterator.

## Distinguishing Mapping from Filtering

Both mapping and filtering can produce iterator adapters, but their contracts differ:

| Adapter | Cardinality Relationship | Role of hasNext() |
|---|---|---|
| Mapping | Each source element yields one result if the mapper completes normally. | Delegates to `source.hasNext()`. |
| Filtering | Returns only source elements matching a condition. | May have to read ahead and cache a matching element. |

Mapping does not search for the next matching element; it knows each `next()` call corresponds to one source element. Filtering often has to consume multiple source elements in `hasNext()` to find one satisfying the predicate.

Do not make a mapper return `null` to mean "skip element." `null` can be a valid mapped value. If elements need to be skipped, build a filtering iterator with its own predicate and contract.

## Checked Exceptions and the Iterator Limitation

An important rule in Java is that `Iterator.next()` does not declare arbitrary checked exceptions. When a class implements `Iterator<T>`, an overridden method cannot add broader checked exceptions to its signature.

Therefore, `Function<S, T>` cannot declare `throws IOException` on `apply()`. Three design approaches are commonly used.

### Approach 1: Wrap checked exceptions in unchecked exceptions

If the API must keep the `Iterator<T>` interface, the mapper can wrap checked exceptions in an unchecked exception preserving the root cause.

For I/O, Java provides `UncheckedIOException`:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

Function<Path, String> readText = path -> {
    try {
        return Files.readString(path);
    } catch (IOException exception) {
        throw new UncheckedIOException(exception);
    }
};
~~~

Callers can still catch the unchecked exception and inspect the cause:

~~~java
try {
    String content = readText.apply(path);
} catch (UncheckedIOException exception) {
    IOException cause = exception.getCause();
    reportReadFailure(cause);
}
~~~

The advantage is that the adapter remains compatible with `Iterator<T>`, enhanced `for` loops, and Java APIs taking iterators. The drawback is that the checked exception becomes unchecked; the compiler no longer forces callers to handle it.

For domain errors, you can define `MappingException extends RuntimeException` and attach the original checked exception as the cause.

### Approach 2: Define a cursor interface with checked exceptions

If a checked exception is a central part of the contract, do not force it into `Iterator<T>`. Define a dedicated interface instead:

~~~java
import java.util.NoSuchElementException;

@FunctionalInterface
interface CheckedFunction<S, T, E extends Exception> {
    T apply(S value) throws E;
}

interface CheckedIterator<T, E extends Exception> {
    boolean hasNext();
    T next() throws E;
}
~~~

Corresponding adapter:

~~~java
import java.util.Iterator;
import java.util.Objects;
import java.util.NoSuchElementException;

final class CheckedMappingIterator<S, T, E extends Exception>
        implements CheckedIterator<T, E> {

    private final Iterator<? extends S> source;
    private final CheckedFunction<? super S, ? extends T, E> mapper;

    CheckedMappingIterator(
            Iterator<? extends S> source,
            CheckedFunction<? super S, ? extends T, E> mapper) {

        this.source = Objects.requireNonNull(source);
        this.mapper = Objects.requireNonNull(mapper);
    }

    @Override
    public boolean hasNext() {
        return source.hasNext();
    }

    @Override
    public T next() throws E {
        if (!source.hasNext()) {
            throw new NoSuchElementException();
        }

        S value = source.next();
        return mapper.apply(value);
    }
}
~~~

Callers must handle the declared checked exception type:

~~~java
CheckedIterator<String, IOException> texts =
    new CheckedMappingIterator<>(
        paths.iterator(),
        path -> Files.readString(path)
    );

while (texts.hasNext()) {
    try {
        String text = texts.next();
        process(text);
    } catch (IOException exception) {
        reportReadFailure(exception);
    }
}
~~~

This interface does not implement `Iterator<T>`, so it cannot be used directly in an enhanced `for` loop. In return, the signature explicitly communicates the checked errors that can occur.

In this example, the source iterator is still a standard iterator; only the mapper declares checked exceptions. If reading from the source itself can also throw checked exceptions, design a source cursor with a matching signature instead of forcing `Iterator`.

### Approach 3: Represent errors as a result value

Some applications want to skip invalid records or turn them into typed error results. In that case, the mapper can return a result type such as `Result<T>` or `Either<Error, T>` instead of throwing exceptions.

~~~java
Iterator<Result<CustomerView>> views =
    Iterators.map(
        customers.iterator(),
        customer -> validateAndCreateView(customer)
    );
~~~

This works well when errors are an expected part of input data and the application needs to keep iterating. However, it changes the iterator's element type; client code must inspect each result's success or failure status.

Do not turn every exception into an error value if the exception indicates a critical failure such as corrupted source state or a programming bug.

## Should a Mapping Iterator Support or Reject remove()?

An adapter must explicitly decide whether `remove()` affects the source iterator.

The version in this lesson rejects the operation:

~~~java
@Override
public void remove() {
    throw new UnsupportedOperationException(
        "MappingIterator is read-only"
    );
}
~~~

This choice is simple and avoids ambiguity when the mapper fails. If the adapter transforms a source element and the mapper throws after the source has advanced, client code lacks a successful target value to clarify which element removal should apply to.

You can design a mapping iterator that supports removal by delegating `source.remove()` after the most recent successful `next()`. Doing so requires specifying everything clearly:

- Removal is permitted at most once per successful `next()`.
- Calling `remove()` before `next()` or calling it twice in a row must enforce `IllegalStateException`.
- After a mapper failure, is the consumed source element considered the last removable element?
- Must the adapter disable `remove()` after a conversion failure?
- If the source does not support `remove()`, what exception propagates?

Do not blindly write `source.remove()` without specifying these states. Start with a read-only adapter unless domain requirements call for mutating the source.

## Preserving Ordering and Policies of the Source Iterator

A one-to-one mapping iterator preserves element count and source order, assuming the mapper completes normally:

~~~text
Source:      A  -> B  -> C
Mapper:      f     f     f
Result:    f(A)->f(B)->f(C)
~~~

The adapter does not sort, filter, or snapshot. Therefore:

- If the source is a fail-fast iterator, the adapter can still propagate `ConcurrentModificationException` from the source.
- If the source is a snapshot iterator, the adapter transforms the elements in that snapshot.
- If the source is a weakly consistent iterator, the adapter inherits the source's update visibility policy.
- If the source has an unspecified order, mapping does not make that order deterministic.

Mapping also does not make the source iterator thread-safe. If two threads call `next()` concurrently on an adapter whose source does not support concurrent access, the adapter adds no locking of its own.

## Testing a Mapping Iterator

Tests should verify both transformed values and when the mapper is invoked.

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

class MappingIteratorTest {

    @Test
    void mapsEachSourceElementInOrder() {
        Iterator<Integer> source = List.of(2, 4, 6).iterator();
        Iterator<String> mapped =
            new MappingIterator<>(source, value -> "n=" + value);

        assertEquals("n=2", mapped.next());
        assertEquals("n=4", mapped.next());
        assertEquals("n=6", mapped.next());
        assertFalse(mapped.hasNext());
        assertThrows(NoSuchElementException.class, mapped::next);
    }

    @Test
    void conversionIsLazyAndHasNextDoesNotCallMapper() {
        AtomicInteger calls = new AtomicInteger();

        Iterator<Integer> mapped = new MappingIterator<>(
            List.of(10, 20).iterator(),
            value -> {
                calls.incrementAndGet();
                return value / 10;
            }
        );

        assertEquals(0, calls.get());
        assertTrue(mapped.hasNext());
        assertTrue(mapped.hasNext());
        assertEquals(0, calls.get());

        assertEquals(1, mapped.next());
        assertEquals(1, calls.get());
    }

    @Test
    void mapperRuntimeExceptionIsPropagatedUnchanged() {
        IllegalArgumentException expected =
            new IllegalArgumentException("bad source value");

        Iterator<Integer> mapped = new MappingIterator<>(
            List.of(1).iterator(),
            value -> {
                throw expected;
            }
        );

        IllegalArgumentException actual = assertThrows(
            IllegalArgumentException.class,
            mapped::next
        );

        assertSame(expected, actual);
    }

    @Test
    void sourceAdvancesWhenMapperThrows() {
        Iterator<Integer> mapped = new MappingIterator<>(
            List.of(1, 2).iterator(),
            value -> {
                if (value == 1) {
                    throw new IllegalStateException("cannot map one");
                }
                return value * 10;
            }
        );

        assertThrows(IllegalStateException.class, mapped::next);

        // Source element 1 was already consumed; next call receives 2.
        assertEquals(20, mapped.next());
    }

    @Test
    void nullMappingResultIsAValidElement() {
        Iterator<String> mapped = new MappingIterator<>(
            List.of("skip", "keep").iterator(),
            value -> value.equals("skip") ? null : value
        );

        assertTrue(mapped.hasNext());
        assertNull(mapped.next());
        assertEquals("keep", mapped.next());
    }

    @Test
    void removeIsExplicitlyUnsupported() {
        Iterator<Integer> mapped = new MappingIterator<>(
            List.of(1, 2).iterator(),
            value -> value * 10
        );

        assertEquals(10, mapped.next());
        assertThrows(
            UnsupportedOperationException.class,
            mapped::remove
        );
    }

    @Test
    void emptySourceDoesNotCallMapper() {
        AtomicInteger calls = new AtomicInteger();

        Iterator<Integer> mapped = new MappingIterator<>(
            List.<Integer>of().iterator(),
            value -> {
                calls.incrementAndGet();
                return value;
            }
        );

        assertFalse(mapped.hasNext());
        assertThrows(NoSuchElementException.class, mapped::next);
        assertEquals(0, calls.get());
    }

    @Test
    void mapperCanAcceptSupertypeAndReturnSubtype() {
        Iterator<String> source = List.of("An", "Binh").iterator();

        Function<CharSequence, StringBuilder> mapper =
            value -> new StringBuilder(value);

        Iterator<CharSequence> mapped =
            new MappingIterator<>(source, mapper);

        assertEquals("An", mapped.next().toString());
        assertEquals("Binh", mapped.next().toString());
    }
}
~~~

These tests verify:

1. Values are transformed in exact source order.
2. The mapper runs only when `next()` is called, never inside `hasNext()`.
3. Runtime exceptions propagate as the exact same exception instance to callers.
4. The source has already advanced past the element when the mapper throws; the adapter does not roll back automatically.
5. A `null` result is treated as a valid element value, not an end-of-iterator signal.
6. `remove()` is explicitly rejected.
7. An empty source never calls the mapper and `next()` throws `NoSuchElementException`.
8. Generic variance allows a function accepting a supertype and returning a subtype.

Test snippets can be placed in the same package as `MappingIterator` or import the adapter class according to your project structure.

## Checklist When Designing a Transforming Iterator

Before publishing a mapping adapter, confirm:

- Source and target types are clearly expressed via generics.
- The mapper signature uses `Function<? super S, ? extends T>` where appropriate.
- Does `hasNext()` only check the source, or does it also cache/consume elements?
- Does the mapper run once per successfully retrieved element, or could it run repeatedly?
- Are runtime exceptions propagated unchanged?
- Are checked exceptions wrapped, modeled as a result type, or handled via a dedicated cursor interface?
- When the mapper fails, how far has the source advanced and can callers retry?
- Is `remove()` supported or rejected? How is state defined after a conversion failure?
- Is the source iterator fail-fast, snapshot, or weakly consistent?
- Does the adapter preserve the source iterator's ordering and policies?
- Do tests cover empty sources, mapper errors, `null` results, and compatible generic variance?

A mapping iterator separates how data is fetched from how data is represented. By transforming each element inside `next()`, the adapter provides a new iterator type without creating an intermediate collection. A sound contract clearly states how exceptions propagate, that the source advances on mapper errors, and whether removal is allowed.
