# UnsupportedOperationException for Unsupported Operations

In the Java Collections Framework, an interface can describe many operations without requiring every implementation to support all of them. Operations such as adding, removing, or replacing elements are called **optional operations**. If an implementation does not support an invoked operation, it can throw `UnsupportedOperationException` to signal that the capability is not part of that object's contract.

In the Iterator pattern, this is clearly visible in `Iterator.remove()`. One iterator may only allow reading elements; another iterator may allow deleting the most recently returned element. Clients must rely on the specific iterator's contract instead of assuming every iterator can modify the collection. The same principle applies to `ListIterator.add()`, `ListIterator.set()`, and mutating methods of `Collection`.

## 1. Why Can an Interface Operation Be Unsupported?

A common interface needs to represent many collection types and data sources. Yet concrete structures have different constraints:

- An `ArrayList` can add, remove, and replace elements.
- A fixed-size list such as `Arrays.asList(...)` allows replacing elements with `set`, but does not support resizing via `add` or `remove`.
- An unmodifiable list such as `Collections.unmodifiableList(...)` allows reading, but blocks mutating operations through its wrapper.
- An iterator reading data from a read-only source may not support deleting already-read elements.

Forcing every implementation to support every operation would force some implementations to provide fake behavior, copy data unnecessarily, or break the constraints of the data source. Optional operations let a general abstraction serve many structures while allowing each implementation to declare its actual capabilities.

`UnsupportedOperationException` is an unchecked exception extending `RuntimeException`. Methods do not need to declare `throws UnsupportedOperationException`, though API documentation should clearly state that the operation may be unsupported and implementations must adhere to that contract.

## 2. The Contract of `Iterator.remove()`

`Iterator<E>` defines the basic traversal protocol consisting of `hasNext()` and `next()`. The `remove()` method is an optional operation:

```java
public interface Iterator<E> {
    boolean hasNext();
    E next();
    default void remove() {
        throw new UnsupportedOperationException("remove");
    }
}
```

The snippet above illustrates the part of the contract related to `remove()`; the actual interface also has other methods such as `forEachRemaining`. The default implementation of `remove()` throws `UnsupportedOperationException`, so a read-only iterator does not have to write a removal method itself.

When an iterator supports `remove()`, this operation removes the last element returned by the most recent `next()` call. Each element can be removed only once via the iterator. After calling `remove()`, the client must call `next()` to retrieve another element before calling `remove()` again.

Example with `ArrayList`, whose iterator supports deleting the just-read element:

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "", "Binh", "")
);

Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isEmpty()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Binh]
```

Deletion is performed through the iterator itself, so the implementation can update the cursor and internal state consistently. If replaced with `names.remove(name)` during traversal, the iterator may detect an external structural modification and throw `ConcurrentModificationException`.

A read-only iterator can reject that operation:

```java
List<String> readOnlyNames = Collections.unmodifiableList(
    new ArrayList<>(Arrays.asList("An", "Binh"))
);

Iterator<String> iterator = readOnlyNames.iterator();
System.out.println(iterator.next());
iterator.remove(); // UnsupportedOperationException
```

The client can read elements normally. The exception appears when invoking the removal operation that the iterator does not support.

## 3. Distinguishing Unsupported Operations from Invalid Call States

`UnsupportedOperationException` and `IllegalStateException` carry different meanings:

- **`UnsupportedOperationException`:** the implementation does not provide the requested capability. For example, a read-only iterator does not support `remove()`.
- **`IllegalStateException`:** the capability exists, but the current state does not allow executing the operation. For example, `ArrayList`'s iterator supports removal, yet the client calls `remove()` before calling `next()`.

For an iterator supporting `remove()`, the key state rules are:

1. `remove()` cannot be called before the first `next()` call.
2. After one `next()`, `remove()` can be called to delete the just-received element.
3. `remove()` cannot be called twice consecutively without calling `next()` to retrieve a new element.
4. `hasNext()` does not on its own revoke permission to remove the element just returned by `next()`.

```java
List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
Iterator<String> iterator = values.iterator();

iterator.remove(); // IllegalStateException: next() not called yet

String first = iterator.next();
iterator.remove(); // Valid: removes element "A"
iterator.remove(); // IllegalStateException: already removed that element
```

This example illustrates the state behavior of an iterator that supports removal. If the iterator does not support `remove()`, the operation is rejected under the capability contract, typically with `UnsupportedOperationException`. Clients should not rely on trial-calling the method to probe capability in normal business flow; read the implementation's documentation or design the API to state that capability explicitly.

Other common exceptions also signify specific situations:

| Exception | Meaning in traversal context |
| --- | --- |
| `UnsupportedOperationException` | The operation is not supported by the implementation |
| `IllegalStateException` | The operation is supported, but the current iterator state is invalid |
| `NoSuchElementException` | Calling `next()` when no elements remain |
| `ConcurrentModificationException` | A fail-fast iterator detects structural modification outside allowed update mechanisms |
| `NullPointerException` | A null argument or reference is forbidden by the method's contract |

Properly distinguishing exceptions helps pinpoint the root cause: missing capability, wrong call order, exhausted data, or unexpected structural change.

## 4. `ListIterator` Also Has Optional Operations

`ListIterator<E>` extends `Iterator<E>` for lists. Beyond forward and backward traversal, this interface defines `add`, `set`, and `remove`. These update operations are also optional operations; not every list iterator supports them.

- `remove()` deletes the element most recently returned by `next()` or `previous()`.
- `set(element)` replaces the element most recently returned by `next()` or `previous()`.
- `add(element)` inserts the element at the cursor position. The added element sits before the element `next()` returns and after the element `previous()` returns.

Example with an `ArrayList`, where all three operations are supported:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

String first = iterator.next();
iterator.set(first.toUpperCase(Locale.ROOT)); // [AN, Binh]
iterator.add("Chi");                         // [AN, Chi, Binh]

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

`set()` is only valid after `next()` or `previous()` returns an element and before an `add()` or `remove()` revokes permission to update that element. Similarly, `remove()` requires a valid recently returned element that has not been deleted or invalidated by another operation.

An unmodifiable list will reject these operations:

```java
List<String> fixed = Collections.unmodifiableList(
    new ArrayList<>(Arrays.asList("An", "Binh"))
);
ListIterator<String> iterator = fixed.listIterator();

String first = iterator.next();
iterator.set(first.toUpperCase(Locale.ROOT)); // UnsupportedOperationException
```

Clients can still call `hasNext`, `next`, `hasPrevious`, and `previous` to read. Bidirectional traversal capability does not imply list modification capability.

## 5. Common Collection Types and Mutability

| Creation method | Replace elements | Add/remove elements | Meaning |
| --- | --- | --- | --- |
| `new ArrayList<>(...)` | Yes | Yes | List capable of resizing and changing contents |
| `Arrays.asList(...)` | Yes, via `set` | No | Fixed-size list backed by the input array |
| `Collections.unmodifiableList(list)` | Not via wrapper | Not via wrapper | Read-only view of the backing list |
| `List.of(...)` | No | No | Unmodifiable list, available since Java 9 |
| `List.copyOf(collection)` | No | No | Unmodifiable copy, available since Java 10 |

Two easily confused cases:

**Fixed-size list:** `Arrays.asList` allows replacing values at existing positions, but cannot grow or shrink the number of elements. Thus `set()` works, whereas `add()` and `remove()` throw `UnsupportedOperationException`.

**Unmodifiable view:** `Collections.unmodifiableList` blocks mutating operations through the view and the view's iterator. This is a wrapper over a backing list, not an independent copy. If other code still holds a reference to the backing list and modifies it, the view will reflect those changes when read.

```java
List<String> backing = new ArrayList<>(Arrays.asList("An", "Binh"));
List<String> view = Collections.unmodifiableList(backing);

backing.add("Chi");
System.out.println(view); // [An, Binh, Chi]

view.remove("An"); // UnsupportedOperationException
```

If you need an unmodifiable copy that does not reflect subsequent changes to the source collection, you can use `List.copyOf` on Java 10 or later. Choosing a collection type should stem from requirements for mutability, data ownership, and consistency.

## 6. Designing a Read-Only Iterator Yourself

When an aggregate only permits reading, express that constraint in the iterator. The following example copies input data and returns an iterator that does not support removal:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class ReadOnlyShelf<E> implements Iterable<E> {
    private final List<E> items;

    public ReadOnlyShelf(Collection<? extends E> source) {
        Objects.requireNonNull(source, "source");
        this.items = new ArrayList<>(source);
    }

    @Override
    public Iterator<E> iterator() {
        Iterator<E> delegate = items.iterator();
        return new Iterator<E>() {
            @Override
            public boolean hasNext() {
                return delegate.hasNext();
            }

            @Override
            public E next() {
                return delegate.next();
            }

            @Override
            public void remove() {
                throw new UnsupportedOperationException(
                    "ReadOnlyShelf does not support removing elements"
                );
            }
        };
    }
}
```

The wrapper class delegates the inner iterator and only forwards the two read operations. `remove()` is overridden to clearly publish the API's constraint. This approach is also useful when you want to add logging, permission checks, or metrics without exposing an iterator capable of mutating data.

Clients can traverse normally:

```java
ReadOnlyShelf<String> shelf = new ReadOnlyShelf<>(
    Arrays.asList("An", "Binh", "Chi")
);

for (String name : shelf) {
    System.out.println(name);
}
```

If a client needs to delete data, it must call a dedicated API published by the aggregate, with the corresponding business rules and access permissions. You should not allow modification through an iterator merely because the interface happens to include a `remove()` method.

## 7. How to Handle UnsupportedOperationException

When the exception occurs, identify the exact operation and concrete implementation:

1. Find the exact call causing the exception: `Iterator.remove`, `ListIterator.set`, `Collection.add`, `removeIf`, or another operation.
2. Identify the actual object being traversed or modified. The declared type may be `List`, while the actual object could be `Arrays$ArrayList`, an unmodifiable wrapper, or a custom collection.
3. Read the implementation's contract to learn whether that operation is supported.
4. Choose a handling approach matching requirements: read-only, create a modifiable collection, mutate via a supported API, or build a new collection and replace the old data.
5. Add tests so behavior does not depend on assumptions about collection types.

Do not catch `UnsupportedOperationException` and ignore it if the mutation is required. Doing so can let the program continue with un-updated data and produce hard-to-detect wrong results. Only catch the exception when the application has a clearly defined fallback and skipping the operation is valid according to business rules.

For example, if empty elements need to be removed but the source may be unmodifiable, creating a new result list is one option:

```java
List<String> filtered = new ArrayList<>();
for (String name : source) {
    if (!name.isEmpty()) {
        filtered.add(name);
    }
}
```

If business logic requires updating the original collection itself, you must receive a modifiable collection or invoke an update method provided by the data owner. Copying to a new list only changes the copy, not the original source.

## 8. Testing the Optional Operation Contract

Tests should verify both supported operations and rejected operations. JUnit 5 provides `assertThrows` to verify exceptions:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class OptionalIteratorOperationTest {
    @Test
    void arrayListIteratorCanRemoveLastReturnedElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("B"), values);
    }

    @Test
    void readOnlyIteratorRejectsRemove() {
        ReadOnlyShelf<String> shelf = new ReadOnlyShelf<>(
            Arrays.asList("A", "B")
        );
        Iterator<String> iterator = shelf.iterator();

        assertEquals("A", iterator.next());
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }

    @Test
    void supportedRemoveRejectsInvalidState() {
        Iterator<String> iterator = new ArrayList<>(
            Arrays.asList("A", "B")
        ).iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals("A", iterator.next());
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void fixedSizeListAllowsSetButRejectsAdd() {
        List<String> values = Arrays.asList("A", "B");
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.set("X");
        assertEquals("X", values.get(0));
        assertThrows(UnsupportedOperationException.class,
            () -> values.add("C"));
    }

    @Test
    void unmodifiableListRejectsIteratorRemove() {
        List<String> values = Collections.unmodifiableList(
            new ArrayList<>(Arrays.asList("A", "B"))
        );
        Iterator<String> iterator = values.iterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }
}
```

These tests distinguish three crucial outcomes: successful removal with a supporting iterator; `UnsupportedOperationException` when the capability is not provided; and `IllegalStateException` when the iterator supports removal but the client calls it in the wrong state. The test on a fixed-size list also shows that an implementation may support some update operations while rejecting others.

## 9. API Design Checklist

Before publishing an iterator or collection, answer these questions:

- Is `remove()` supported? If yes, which element is removed and what are the valid call states?
- For `ListIterator`, are `add()` and `set()` supported?
- Is the collection mutable, fixed-size, or unmodifiable?
- If returning a view, are changes to the backing collection reflected?
- When will an unsupported operation throw `UnsupportedOperationException`?
- Do API documentation and tests clearly convey the implementation's capabilities?
- Does the client have an alternative way to fulfill the business logic when an operation is unsupported?

Declare capabilities consistently. If a class is read-only, its iterator should not unexpectedly allow removal. If a class allows updates via an iterator, state rules must be enforced accurately and backed by tests. This enables clients to use the abstraction by contract rather than depending on implementation details.

## Conclusion

`UnsupportedOperationException` indicates an operation outside the capabilities provided by an implementation. In the Iterator contract, `remove()` is an optional operation; `ListIterator` may likewise omit support for `add()` or `set()`. Distinguishing this exception from `IllegalStateException`, `NoSuchElementException`, and `ConcurrentModificationException` helps diagnose the exact cause. When designing and using iterators, clearly publish which operations are supported, test both success and rejection cases, and choose a data update approach compatible with the collection's contract.
