# `forEachRemaining()`: Traversing Remaining Elements from the Current Position

In the **Java `Iterator<E>` Contract** chapter of module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, we explore the `forEachRemaining()` method of `Iterator<E>`. This method lets you sequentially process all remaining elements of a traversal using an action (`Consumer`), starting right from the iterator's current position. It is useful when you have already read part of the data with `next()` and want to process the rest without writing another loop.

## 1. Signature and Purpose

Since Java 8, `Iterator<E>` provides the default method:

```java
default void forEachRemaining(Consumer<? super E> action)
```

The method takes a `Consumer` to process each element. The type `Consumer<? super E>` lets you pass an action accepting `E` or a supertype of `E`. The method returns `void`: it executes the action on the remaining elements and does not produce a result list.

The method's contract can be stated as follows:

- Invoke `action` for each remaining element of the iterator.
- Stop when all elements are processed or when `action` throws an exception.
- Preserve iteration order if the iterator defines an order.
- Relay any exception thrown by `action` to the caller.
- Throw `NullPointerException` if `action` is `null`.

`forEachRemaining()` is a `default method`, so a class implementing `Iterator` can inherit the built-in implementation without rewriting this method. A specialized iterator class may still override it if an optimized traversal exists, provided it upholds the contract.

## 2. The Method Starts from the Current Position

An iterator holds the state of a traversal. On each successful `next()`, the iterator returns the next element and advances its state past that element. `forEachRemaining()` continues from this position; it does not rewind to the start of the collection.

For example, with the sequence `10, 20, 30, 40`:

```text
Initially:               ^ 10  20  30  40
After iterator.next():   10 ^ 20  30  40
After forEachRemaining(): 10  20  30  40 ^
```

The `^` marker represents the next position to be read. After `next()` returns `10`, `forEachRemaining()` only processes `20`, `30`, and `40`. Element `10` has already been consumed from the remainder of the traversal.

`ListIterator<E>` also inherits this method. When `forEachRemaining()` is called on a `ListIterator`, it continues forward via `next()` from the current cursor position; it does not traverse backward via `previous()`.

## 3. Usage Examples with `Iterator`

The following snippet reads the first element with `next()`, then collects the remaining elements with `forEachRemaining()`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<Integer> numbers = Arrays.asList(10, 20, 30, 40);
Iterator<Integer> iterator = numbers.iterator();

Integer first = iterator.next();
System.out.println(first); // 10

List<Integer> remaining = new ArrayList<>();
iterator.forEachRemaining(remaining::add);

System.out.println(remaining); // [20, 30, 40]
System.out.println(iterator.hasNext()); // false
```

`remaining::add` is a method reference equivalent to the lambda `value -> remaining.add(value)`. For each remaining element, `forEachRemaining()` invokes this action to add the value to the `remaining` list.

You can also process elements directly without storing results:

```java
Iterator<String> iterator = Arrays.asList("An", "Bình", "Chi").iterator();

iterator.next(); // Already retrieved "An".
iterator.forEachRemaining(name -> System.out.println("Hello " + name));
```

The action is invoked for `Bình` and then `Chi`. No call processes `An` again within the same traversal.

## 4. How the Default Implementation Works

The default implementation of `Iterator` is essentially equivalent to the following loop:

```java
import java.util.Objects;
import java.util.function.Consumer;

default void forEachRemaining(Consumer<? super E> action) {
    Objects.requireNonNull(action);

    while (hasNext()) {
        action.accept(next());
    }
}
```

This expresses the idea behind the default implementation; when writing a custom iterator, you typically do not need to rewrite this code. The loop checks `hasNext()`, retrieves the element via `next()`, and passes that element to `action.accept()`.

Three points follow from how this works:

1. `hasNext()` only checks whether elements remain; it does not advance the iterator on its own.
2. `next()` retrieves the element and updates the traversal position before the action receives the value.
3. When `hasNext()` returns `false`, the loop ends and the iterator has no remaining elements.

## 5. Custom Iterators Still Work with `forEachRemaining()`

Because `forEachRemaining()` is a default method on `Iterator`, a custom iterator only needs to implement the basic operations suited to its data source. The example below creates an integer range from `start` up to (excluding) `endExclusive`:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class NumberRange implements Iterable<Integer> {
    private final int start;
    private final int endExclusive;

    NumberRange(int start, int endExclusive) {
        this.start = start;
        this.endExclusive = endExclusive;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int current = start;

            @Override
            public boolean hasNext() {
                return current < endExclusive;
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
```

Using `NumberRange`'s iterator:

```java
NumberRange range = new NumberRange(1, 5);
Iterator<Integer> iterator = range.iterator();

System.out.println(iterator.next()); // 1
iterator.forEachRemaining(System.out::println); // 2, 3, 4
```

`NumberRange` does not need to override `forEachRemaining()`. The anonymous iterator created by `iterator()` inherits the default implementation, which uses the `hasNext()` and `next()` provided by the class.

Each call to `range.iterator()` creates a fresh traversal starting from `start`. However, if you call `forEachRemaining()` a second time on the **same iterator** after the first call has already processed all elements, the second call processes no additional values.

## 6. Comparison with `while` Loops and `Iterable.forEach()`

The three traversal approaches below have similar goals but different starting points:

| Traversal approach | Starts from where? | Can stop early on normal condition? |
|---|---|---|
| `while (iterator.hasNext())` | Current position of the iterator | Yes, using `break` or loop condition. |
| `iterator.forEachRemaining(action)` | Current position of the iterator | No direct `break` inside `Consumer`. |
| `iterable.forEach(action)` | Start of the traversal provided by `Iterable` | No direct `break` inside `Consumer`. |

For example, `Iterable.forEach()` normally processes all elements of a collection:

```java
List<String> names = Arrays.asList("An", "Bình", "Chi");
names.forEach(System.out::println);
```

Meanwhile, `Iterator.forEachRemaining()` only processes the remainder of a specific iterator:

```java
Iterator<String> iterator = names.iterator();
System.out.println(iterator.next()); // An
iterator.forEachRemaining(System.out::println); // Bình, Chi
```

If you need to stop when a condition is met—for instance, finding only the first name starting with a certain letter—a `while` loop is usually more appropriate:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("B")) {
        System.out.println("Found: " + name);
        break;
    }
}
```

A `return` inside a lambda only ends the current lambda invocation; it does not terminate the entire `forEachRemaining()` call. Therefore, do not use `return` as a substitute for `break`.

## 7. Exceptions and Action Side Effects

`forEachRemaining()` executes the action supplied by the client. The action may print data, update an accumulator, or call another method. Note the following scenarios:

- **The action throws an exception:** the exception is relayed to the caller and traversal stops there. The method does not catch the exception to continue with subsequent elements.
- **The action is `null`:** the call throws `NullPointerException`.
- **The iterator has no elements left:** no element is passed to the action; the call does not fabricate a dummy element.
- **The action modifies the collection:** the `forEachRemaining()` contract specifies undefined behavior if the action modifies the collection during traversal, including calling `remove()` or other mutating methods on the iterator, unless the overriding class has specified its own policy. Do not rely on fail-fast to treat this as a safe way to mutate data.

Example to avoid:

```java
// Do not structurally modify names inside the forEachRemaining callback.
Iterator<String> iterator = names.iterator();
iterator.forEachRemaining(name -> {
    if (name.startsWith("B")) {
        names.remove(name);
    }
});
```

If you need to remove elements while iterating, use an explicit loop and `Iterator.remove()` when the iterator supports this operation:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("B")) {
        iterator.remove();
    }
}
```

`remove()` is an optional operation. If the iterator does not support it, it may throw `UnsupportedOperationException`. With `ListIterator`, you can consider `remove()`, `set()`, or `add()` in an explicit loop according to each operation's contract.

## 8. Concurrent Traversal and Post-Processing State

`forEachRemaining()` does not acquire locks and does not make an iterator safe for concurrent access by multiple threads. If multiple threads call the method on the same iterator, cursor state can race. If one thread modifies the underlying collection while another runs `forEachRemaining()`, behavior depends on the collection and iterator contract.

With `ArrayList`, the iterator has a best-effort fail-fast mechanism when detecting structural modifications not performed through the iterator itself. This is a bug-detection mechanism, not a synchronization guarantee and not a guarantee to catch every concurrent modification. Some concurrent collections provide weakly consistent or snapshot iterators; check the contract of the specific data type.

After `forEachRemaining()` finishes processing all elements, `hasNext()` normally returns `false`. Calling `next()` afterward throws `NoSuchElementException` per the `Iterator` contract. `Iterator` has no method to reset its cursor; if you need to re-traverse an `Iterable` source, request a new iterator via `iterable.iterator()`.

## 9. Testing Edge Cases

When testing `forEachRemaining()`, verify that the method starts from the current position, properly processes remaining elements, and handles the empty case. Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ForEachRemainingTest {
    @Test
    void processesOnlyElementsAfterCurrentPosition() {
        Iterator<Integer> iterator = Arrays.asList(10, 20, 30).iterator();
        assertEquals(Integer.valueOf(10), iterator.next());

        List<Integer> visited = new ArrayList<>();
        iterator.forEachRemaining(visited::add);

        assertEquals(Arrays.asList(20, 30), visited);
        assertFalse(iterator.hasNext());
    }

    @Test
    void emptyIteratorDoesNotInvokeAction() {
        Iterator<Integer> iterator = new ArrayList<Integer>().iterator();
        List<Integer> visited = new ArrayList<>();

        iterator.forEachRemaining(visited::add);

        assertEquals(0, visited.size());
        assertFalse(iterator.hasNext());
    }

    @Test
    void nullActionIsRejected() {
        Iterator<Integer> iterator = Arrays.asList(1, 2).iterator();

        assertThrows(NullPointerException.class,
            () -> iterator.forEachRemaining(null));
    }
}
```

These tests cover three key points: the iterator may have already advanced partway before calling the method; an empty iterator does not invoke the action; and an invalid action must be rejected with an error. You can add a test where the `Consumer` throws an exception to verify that the exception is relayed to the client.

## Key Takeaways

- `Iterator.forEachRemaining(action)` processes all remaining elements starting from the current position.
- The method has existed since Java 8, takes `Consumer<? super E>`, and returns `void`.
- The default implementation loops using `hasNext()` and `next()`, then passes each value to `action.accept()`.
- The method stops when elements are exhausted or when the action throws an exception; it has no direct `break` mechanism.
- Do not modify the collection inside the callback unless the specific iterator explicitly defines how that is handled.
- After traversing to the end, create a new iterator from `Iterable` if another traversal is needed.
