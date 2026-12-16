# Element Type E, Generics, and Type Safety During Iteration

In Java, `Iterator<E>` is a generic interface. The symbol `E` represents the element type returned by the iterator. When a collection holds strings, the corresponding iterator has type `Iterator<String>`; when a collection holds integers, the iterator has type `Iterator<Integer>`. Thanks to this type declaration, the compiler can check data types right at collection creation and element retrieval, sparing iteration code from manual casting.

The type `E` runs through the contract between the aggregate and the iterator: `Iterable<E>.iterator()` returns `Iterator<E>`, and `Iterator<E>.next()` returns a value of type `E`. When implementing an iterator, keep the same type parameter from the collection to the iterator so the client receives the right element type without knowing the internal storage structure.

## Objectives

After this lesson, you will be able to:

- Explain the meaning of the type parameter `E` in `Iterator<E>` and `Iterable<E>`.
- Implement generic aggregates and iterators for type-safe element traversal.
- Recognize errors caused by raw types, unsafe casts, and generic invariance.
- Use wildcards when you need to traverse collections with related element types.
- Understand how `ListIterator<E>` preserves element types during bidirectional traversal and list updates.

## `E` in the Iterator<E> Contract

`E` is the name of a type parameter, not a fixed Java type. This name could be `T`, `TElement`, or another name; `E` is commonly used to suggest “Element”. Generic declarations allow the same interface to work with many element types while retaining compile-time type checking.

| Component | Contract involving `E` | Meaning |
|---|---|---|
| `Iterable<E>` | `Iterator<E> iterator()` | Aggregate provides an iterator with the same element type |
| `Iterator<E>` | `E next()` | Each time an element is retrieved, the client receives a value of type `E` |
| `ListIterator<E>` | `E next()`, `E previous()`, `void set(E e)`, `void add(E e)` | Bidirectional list traversal and element updates using the same type `E` |
| `Collection<E>` | Operations to add, retrieve, and traverse elements using `E` | Collection maintains a consistent element type through its generic API |

The type flow can be visualized as follows:

```mermaid
flowchart LR
    A[Collection<E>] -->|iterator()| B[Iterator<E>]
    B -->|next() returns E| C[Client receives E]
```

For example, if `names` has type `List<String>`, then `names.iterator()` returns `Iterator<String>`. Because `next()` returns `String`, the client can directly call string methods without casting:

```java
import java.util.Iterator;
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi");
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name.toUpperCase());
}
```

If the collection has type `List<Integer>`, the corresponding iterator is `Iterator<Integer>` and `next()` returns `Integer`. The element type is carried from the aggregate to the iterator, and then from the iterator to the client.

## Implementing a Generic Aggregate

A custom aggregate should declare a type parameter at the class level, use that type for its internal data, and return `Iterator<E>` from `iterator()`.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

final class Shelf<E> implements Iterable<E> {
    private final List<E> items = new ArrayList<>();

    public void add(E item) {
        items.add(item);
    }

    @Override
    public Iterator<E> iterator() {
        return items.iterator();
    }
}
```

`Shelf<E>` can store any element type chosen at object creation. The field `items` is `List<E>`, so the `add` method only accepts `E`, and `iterator()` returns an iterator of the same type. The ConcreteAggregate delegates traversal to its internal list while keeping that list private.

The client chooses a concrete type when declaring the aggregate:

```java
Shelf<String> bookTitles = new Shelf<>();
bookTitles.add("Clean Code");
bookTitles.add("Refactoring");

for (String title : bookTitles) {
    System.out.println(title);
}

Shelf<Integer> scores = new Shelf<>();
scores.add(8);
scores.add(10);

for (Integer score : scores) {
    System.out.println(score + 1);
}
```

In `Shelf<String>`, the compiler checks that calls to `add` accept `String` and the loop receives each element as `String`. In `Shelf<Integer>`, the same implementation code works with `Integer`. The `<>` syntax lets the compiler infer the type parameter from the left-hand side.

Calls with the wrong type are caught at compile time:

```java
Shelf<String> names = new Shelf<>();
names.add("Lan");
// names.add(42); // Compile error: int cannot be used as String.
```

This is the main benefit of generics: type mismatch errors are caught early, close to where data is placed into the collection.

## Implementing a Custom Iterator While Preserving Type E

When custom traversal rules are needed, a ConcreteAggregate can create a generic iterator class. The iterator's `E` parameter must be consistent with the aggregate's `E` parameter.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class SnapshotIterator<E> implements Iterator<E> {
    private final List<E> snapshot;
    private int cursor;

    SnapshotIterator(List<E> items) {
        this.snapshot = new ArrayList<>(items);
    }

    @Override
    public boolean hasNext() {
        return cursor < snapshot.size();
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException("No more elements to iterate");
        }
        return snapshot.get(cursor++);
    }
}

final class SnapshotShelf<E> implements Iterable<E> {
    private final List<E> items = new ArrayList<>();

    public void add(E item) {
        items.add(item);
    }

    @Override
    public Iterator<E> iterator() {
        return new SnapshotIterator<>(items);
    }
}
```

`SnapshotIterator<E>` does not need to know whether `E` is `String`, `Integer`, or an application-defined class. It only stores `List<E>` and returns `E`. `SnapshotShelf<E>` creates a new iterator for each traversal; the iterator's constructor copies the list to fix the element set at creation time. This is a shallow copy, so the element objects inside can still be mutated through other references.

The `Iterator<E>` contract also specifies behavior when elements are exhausted: `hasNext()` returns `false`, and calling `next()` when no elements remain must throw `NoSuchElementException`. Returning the right `E` does not replace the requirement to obey these state rules.

## Generics Help Avoid Unsafe Casting

With a generic collection, the element type is declared once and checked on subsequent operations:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List<String> cities = new ArrayList<>();
cities.add("Hà Nội");
cities.add("Đà Nẵng");

Iterator<String> it = cities.iterator();
while (it.hasNext()) {
    String city = it.next();
    System.out.println(city.length());
}
```

If you drop generics and use raw types, the compiler no longer checks element type consistency:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

List rawCities = new ArrayList(); // Raw type: compiler emits a warning.
rawCities.add("Hà Nội");
rawCities.add(42);                // Still accepted.

Iterator<String> it = rawCities.iterator(); // Unchecked conversion.
while (it.hasNext()) {
    String city = it.next();      // May throw ClassCastException.
    System.out.println(city);
}
```

The call `rawCities.add(42)` slips past compilation because `rawCities` has no type parameter. When `next()` returns an `Integer` element while client code expects `String`, the cast inserted by the compiler can fail at runtime and cause a `ClassCastException`.

Therefore:

- Declare collections and iterators with concrete type parameters, such as `List<String>` and `Iterator<String>`.
- Avoid raw types in new code; only use them when interacting with legacy non-generic APIs and handle conversion warnings in a controlled manner.
- Do not replace generic type checking with manual casts after each `next()` call.

## Generic Invariance and Wildcards

Generics in Java are invariant. Even though `Integer` is a subtype of `Number`, `Iterator<Integer>` is not a subtype of `Iterator<Number>`. `Iterator` primarily supplies values for reading, yet Java still applies the general invariance rule to type parameters. When an API wants to accept an iterator of any subtype of `Number`, express that with an upper-bounded wildcard `? extends Number`. For collections with element-adding operations like `List<E>`, invariance also prevents code from adding a `Double` to a list intended to hold only `Integer` through a `List<Number>` reference.

```java
Iterator<Integer> integers = List.of(1, 2, 3).iterator();
// Iterator<Number> numbers = integers; // Compile error.
```

When you need to read values belonging to multiple subtypes of a common type, use an upper-bounded wildcard `? extends`:

```java
import java.util.List;

static double sum(Iterable<? extends Number> values) {
    double total = 0;
    for (Number value : values) {
        total += value.doubleValue();
    }
    return total;
}

double integerTotal = sum(List.of(1, 2, 3));
double decimalTotal = sum(List.of(1.5, 2.5));
```

`Iterable<? extends Number>` allows the method to accept `Iterable<Integer>`, `Iterable<Double>`, or an iterable of another subtype of `Number`. Each element read out is guaranteed to be a `Number`, so the method can safely call `doubleValue()`. The exact element type is hidden behind the wildcard, so you should not assume the retrieved value is always `Integer` or `Double`.

With an iterator directly, the corresponding declaration is:

```java
import java.util.Iterator;
import java.util.List;

Iterator<? extends Number> numbers = List.of(1, 2, 3).iterator();
Number value = numbers.next();
```

The `? extends Number` wildcard fits when the iterator acts as a producer of values to read. `Iterator` has no element-adding operation taking parameter `E`; `remove()`, if supported, only removes the most recently traversed element from the underlying collection without accepting a new value. With `Iterator<?>`, the element type is unknown, so the result of `next()` can only be safely used as `Object`.

## `ListIterator<E>` Also Preserves Type Safety

`ListIterator<E>` extends `Iterator<E>` for lists. In addition to `hasNext()` and `next()`, it supports `hasPrevious()` and `previous()` for backward traversal, along with optional update operations such as `set(E)` and `add(E)`. These operations still use the same list element type `E`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;

List<String> steps = new ArrayList<>(List.of("Analysis", "Deployment"));
ListIterator<String> cursor = steps.listIterator();

while (cursor.hasNext()) {
    String step = cursor.next();
    if (step.equals("Deployment")) {
        cursor.set("Coding");
        cursor.add("Testing");
    }
}
```

Here `next()` returns `String`, while `set` and `add` only accept `String`. The compiler prevents putting a value of an incompatible type into the list through the iterator. `ListIterator` does not support every operation in every implementation; if an update operation is unsupported, calling it may throw `UnsupportedOperationException`.

## Runtime Limitations of Generics

Java implements generics using type erasure (removing type parameter information in the runtime representation). Therefore, generics mainly provide compile-time type checking; you should not treat `Iterator<String>` as a runtime object capable of verifying on its own that every element is a string.

Several consequences to remember:

- You cannot directly check `value instanceof Iterator<String>` because `Iterator<String>` is not a reifiable type at runtime. You can check `value instanceof Iterator<?>` when you need to determine whether an object is an iterator.
- You cannot directly create an array using `new E[capacity]` in an ordinary generic class because type `E` is erased at runtime. Consider using `List<E>` or a design taking a `Class<E>`/factory if you truly need to create a typed array.
- Raw types and unchecked casts can break the guarantees generics provide, causing errors to surface when elements are retrieved.
- Type parameters do not automatically forbid `null`. If a collection allows `null`, `next()` can return `null`; the application should clearly specify and check for null when needed.

Therefore, preserve generic types throughout the API and avoid letting unchecked data enter the collection. Type erasure does not eliminate the benefits of compile-time type checking, but it makes mixing raw types and casts dangerous.

## Cases Worth Testing

When testing generic aggregates and iterators, verify both element types and traversal behavior:

| Case | What to verify |
|---|---|
| Empty aggregate | `hasNext()` returns `false`; `next()` throws `NoSuchElementException` |
| Aggregate with one or more elements | Each element is returned with the right type `E` and in the promised order |
| Multiple type arguments | Same implementation works with `String`, `Integer`, or domain types |
| Passing an element of the wrong type | Compiler rejects the call with concrete generics |
| Two iterators on the same aggregate | Each iterator keeps independent traversal state according to the designed policy |
| Wildcard `? extends` | Each element can be read as the bounded supertype, such as `Number` |
| Raw type or unchecked cast | Warnings are recognized; no `ClassCastException` leaks into normal processing flows |
| `ListIterator<E>` | `next`, `previous`, `set`, and `add` obey type `E` and cursor state |
| `null` values | Behavior is defined according to the aggregate and client policy |

A useful test is to create `Shelf<String>` and `Shelf<Integer>`, add valid elements, and then traverse using `for-each`. Also verify that calling `add` with an incompatible type is rejected at compile time. For an API accepting `Iterable<? extends Number>`, pass both integer and floating-point lists to verify that the method relies solely on the `Number` contract.

## Key Takeaways

`E` connects the aggregate's element type with the element type returned by the iterator. Declare `Iterable<E>`, `Iterator<E>`, and the internal collection with the same type parameter so clients receive properly typed elements without manual casting. The `? extends` wildcard is useful when reading from multiple subtypes; raw types and unchecked casts weaken type safety. `ListIterator<E>` continues to preserve the same type contract during bidirectional traversal and list updates.
