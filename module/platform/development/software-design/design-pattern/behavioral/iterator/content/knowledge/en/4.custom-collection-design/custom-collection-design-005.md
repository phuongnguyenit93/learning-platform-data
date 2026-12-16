# Choosing Nested Iterator Classes or Standalone Iterator Classes

## Lesson Objectives

When designing a custom collection in Java, the collection class is typically responsible for storing and managing elements, while the iterator is responsible for holding the state of a single traversal. You can place the iterator class inside the collection class or design it as a standalone class.

The Iterator pattern lets client code traverse elements sequentially without knowing the internal storage structure. Where you place the iterator class affects data access rights, coupling between classes, reusability, and how tests are written.

After this lesson, you can:

- Distinguish a non-static inner class, a static nested class, and a standalone iterator class.
- Choose where to place an iterator based on how tightly it couples to the storage structure.
- Implement a custom collection returning a new iterator for each traversal.
- Extract a reusable traversal algorithm into a standalone iterator class.
- Evaluate issues related to encapsulation, lifecycle, collection modification, and testing.

Examples use Java 11 or later. When assembling individual snippets into a complete class, add imports from `java.util` or the packages named in the examples.

## 1. Roles of the Two Classes

A custom collection typically has two distinct responsibilities:

- **The collection** manages data: adding elements, storing them, checking size, and protecting structural invariants.
- **The iterator** manages a single traversal: current position, next element, termination condition, and operations permitted by the iterator contract.

For example, a collection storing integers in an array may need an iterator holding the current index. Each time `iterator()` is called, the collection creates a new iterator instance. Iterators have separate cursors so they can traverse the same collection independently.

The design question is not merely "which file should the class live in?" You need to decide whether the iterator needs direct knowledge of how the collection stores data, and whether that traversal rule is useful beyond the current collection.

## 2. Non-Static Nested Iterator

A non-static nested class (inner class) is declared inside the collection class and bound to a specific collection instance. It can directly access members, including `private` fields, of the enclosing instance.

This approach fits when the iterator needs to read the internal storage structure without forcing the collection to expose public accessor methods solely for traversal.

### Example: Integer Collection Backed by an Array

~~~java
import java.util.Arrays;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntSequence implements Iterable<Integer> {
    private int[] elements = new int[4];
    private int size;
    private int modCount;

    public void add(int value) {
        if (size == elements.length) {
            elements = Arrays.copyOf(elements, elements.length * 2);
        }

        elements[size++] = value;
        modCount++;
    }

    public int size() {
        return size;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Itr();
    }

    private final class Itr implements Iterator<Integer> {
        private int cursor;
        private final int expectedModCount = modCount;

        private void checkForComodification() {
            if (expectedModCount != modCount) {
                throw new java.util.ConcurrentModificationException();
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

            return elements[cursor++];
        }
    }
}
~~~

The `Itr` class directly accesses `elements`, `size`, and `modCount`. These fields remain `private`; the collection does not need extra public getters just for the iterator to read data.

Usage:

~~~java
IntSequence sequence = new IntSequence();
sequence.add(10);
sequence.add(20);
sequence.add(30);

for (int value : sequence) {
    System.out.println(value);
}
~~~

The for-each loop works because `IntSequence` implements `Iterable<Integer>`. Java calls `iterator()`, then uses `hasNext()` and `next()` to traverse.

### Advantages

- The iterator accesses internal state without exposing the storage structure in the public API.
- Collection code and traversal code live close together, making changes to the data structure convenient.
- The iterator can be restricted to `private` if callers only need `Iterator<E>` via `iterator()`.
- Each iterator instance has its own state, avoiding a shared traversal cursor in the collection.

### Considerations

A non-static inner class holds an implicit reference to the enclosing instance. This makes sense when the iterator needs direct access to the collection's data, but it also means the iterator keeps that collection alive throughout its own lifetime.

The iterator is also tightly coupled to the collection's implementation. If the traversal algorithm can apply to multiple data sources, placing the entire algorithm inside an inner class can make reuse harder.

Do not turn every helper class into an inner class merely because it relates to the collection. Place it inside only when ownership and direct internal data access are genuinely required.

## 3. Static Nested Class

A static nested class is also declared inside the collection class, but holds no implicit reference to an enclosing instance. If it needs to read a specific collection's data, it must receive that reference explicitly.

For example, `Itr` above can be replaced with the following form:

~~~java
private static final class Itr implements Iterator<Integer> {
    private final IntSequence owner;
    private int cursor;
    private final int expectedModCount;

    private Itr(IntSequence owner) {
        this.owner = owner;
        this.expectedModCount = owner.modCount;
    }

    private void checkForComodification() {
        if (expectedModCount != owner.modCount) {
            throw new java.util.ConcurrentModificationException();
        }
    }

    @Override
    public boolean hasNext() {
        checkForComodification();
        return cursor < owner.size;
    }

    @Override
    public Integer next() {
        checkForComodification();

        if (cursor >= owner.size) {
            throw new NoSuchElementException();
        }

        return owner.elements[cursor++];
    }
}
~~~

The iterator factory method then returns:

~~~java
@Override
public Iterator<Integer> iterator() {
    return new Itr(this);
}
~~~

A static nested class can still access `private` members of the enclosing class through the `owner` reference. The main difference is that the association with the collection instance is explicit in the iterator's constructor and fields.

Choose a static nested class when you want to keep the iterator close to the collection in code organization without an implicit enclosing-instance reference. This approach also makes it clear to readers which collection instance the iterator operates on.

## 4. Standalone Iterator Class

A standalone iterator class is declared outside the collection class. It may be a top-level class in the same package or in a separate package. If the standalone class needs to read collection data, the design must provide an explicit access boundary.

There are two common scenarios:

1. The standalone iterator needs to read a specific data source. In that case, pass an interface or source object with the minimal required operations, rather than expanding the collection's public API just to serve the iterator.
2. The iterator implements a traversal algorithm reusable across multiple sources. In that case, pass an existing `Iterator<E>` or `Iterable<E>`. The standalone class needs no knowledge of the storage structure.

The second scenario suits an iterator that filters elements by a condition.

### Example: Standalone FilteringIterator

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

final class FilteringIterator<E> implements Iterator<E> {
    private final Iterator<? extends E> source;
    private final Predicate<? super E> predicate;

    private E nextValue;
    private boolean ready;
    private boolean finished;

    FilteringIterator(
            Iterator<? extends E> source,
            Predicate<? super E> predicate) {
        this.source = Objects.requireNonNull(source, "source");
        this.predicate = Objects.requireNonNull(predicate, "predicate");
    }

    private void prepare() {
        if (ready || finished) {
            return;
        }

        while (source.hasNext()) {
            E candidate = source.next();

            if (predicate.test(candidate)) {
                nextValue = candidate;
                ready = true;
                return;
            }
        }

        finished = true;
    }

    @Override
    public boolean hasNext() {
        prepare();
        return ready;
    }

    @Override
    public E next() {
        prepare();

        if (!ready) {
            throw new NoSuchElementException();
        }

        E result = nextValue;
        nextValue = null;
        ready = false;
        return result;
    }
}
~~~

Using this iterator with any source:

~~~java
List<String> names =
        Arrays.asList("An", null, "Bình", "Chi", null);

Iterator<String> filtered = new FilteringIterator<>(
        names.iterator(),
        name -> name == null || name.startsWith("C")
);

while (filtered.hasNext()) {
    System.out.println(filtered.next());
}
~~~

This example retains `null` elements and names starting with "C". `FilteringIterator` does not know whether the source is an `ArrayList`, `LinkedList`, or a custom collection. It depends solely on the `Iterator` and `Predicate` contracts.

The class uses two flags, `ready` and `finished`, to manage buffered state. This is an important detail: `nextValue` may be `null`, so `nextValue == null` cannot be used to infer that no element has been prepared. The `ready` flag indicates an element is waiting, even when that element's value is `null`.

In this example, `remove()` is not overridden, so it inherits `Iterator`'s default behavior of throwing `UnsupportedOperationException`. If a filtering algorithm needs to support removal, you must clearly decide whether removing from the source is supported and design the contract accordingly; never automatically assume every iterator supports removal.

### Advantages

- The algorithm can be reused across multiple data sources.
- It can be unit-tested independently using mock iterators or small collections.
- Reduces coupling to a specific storage structure.
- Allows turning the traversal algorithm into a dedicated component if it is meaningful enough in the application's API.

### Considerations

- If the iterator needs direct access to `private` collection fields, a standalone class will require an access interface or a different data-source design.
- Adding many getters solely for a standalone iterator to read data can inadvertently leak implementation details.
- A standalone public class increases the API surface area and introduces another type whose compatibility must be maintained.
- If the algorithm only makes sense for one specific data structure, separating it can force code to pass around extra parameters and intermediate classes.

## 5. Comparing the Options

| Criterion | Non-static inner class | Static nested class | Standalone iterator |
|---|---|---|---|
| Access to collection's private fields | Directly via enclosing instance | Via passed-in collection reference | Requires an API or passed-in source |
| Implicit reference to collection | Yes | No | No |
| Coupling to a storage structure | Usually high | Usually high | Can be low if based on Iterator/Iterable |
| Algorithm reuse across multiple sources | Harder | Possible, if designed generically | Favorable |
| Code organization | Inside collection class | Inside collection class | Outside collection class |
| Visibility | Can be private | Can be private | Can be package-private or public |

No single choice is best in every scenario. Choose based on the relationship between the iterator and the data source, the scope of reuse, and the level of complexity the API should expose.

## 6. Rules for Choosing the Iterator Class Placement

You can use the following steps to decide:

**Step 1: Does the iterator need direct access to internal structures?**

If the iterator needs to read arrays, tree nodes, pointers, or other internal fields, an inner class is usually a clean fit. If you want to avoid an implicit reference to the collection, consider a static nested class with an explicitly passed reference.

**Step 2: Is the traversal algorithm usable across multiple sources?**

If the algorithm merely filters, maps, merges, or transforms an existing iterator, a standalone class is usually easier to reuse. Depend on the `Iterator` interface rather than a concrete collection type.

**Step 3: Does the iterator class need to be public as part of the API?**

Most users only need to receive `Iterator<E>` from `iterator()`. The implementation class can be `private` or package-private. Only make a concrete iterator type public if callers genuinely need additional capabilities not expressed by the standard interface.

**Step 4: Who owns traversal state?**

The traversal cursor belongs to each iterator instance. Do not place a shared index in the collection if you want to support multiple independent traversals. Source data can be shared, but each iterator's progression state must be separate.

**Step 5: Define behavior when the source changes.**

If the collection permits structural modification during traversal, choose and document the semantics: fail-fast, snapshot, weakly consistent, or another contract suited to the structure. Where you place the iterator class does not by itself determine the concurrency policy.

## 7. Implementation Principles to Maintain

Whether choosing a nested class or a standalone class, the iterator must satisfy the Java contract:

- `hasNext()` returns `true` when a next element exists and does not consume elements.
- `next()` returns the next element, advances state exactly once, and throws `NoSuchElementException` when exhausted.
- A `null` value can be a valid element if the source allows it. Do not use `null` as an end-of-stream signal.
- Each call to `iterator()` typically creates a new iterator with independent traversal state.
- `remove()` is an optional operation. Support it only when the collection can perform it under a clear contract.
- If the iterator uses a fail-fast mechanism, structural modification counters like `modCount` are best-effort bug detection, not synchronization locks.
- Do not let external code directly modify the collection's internal arrays or nodes; doing so can break invariants and prevent the iterator from guaranteeing its behavior.

An iterator may retain a reference to the collection for its entire lifetime. For large collections or long-lived iterators, factor this into object lifecycle management. If using snapshots, weigh the data-copying cost and when the snapshot is taken.

## 8. Testing and Edge Cases

Test observable behavior through the API, not just the iterator class in isolation.

| Case | What to verify |
|---|---|
| Empty collection | `hasNext()` returns false; `next()` throws `NoSuchElementException` |
| Single-element collection | The element is returned exactly once |
| Multiple elements | Traverses in exact contract order |
| Two iterators on the same collection | Progress of the first iterator does not alter the progress of the second |
| Null elements | Null values are returned as data if the source allows them |
| Calling hasNext() multiple times | Does not alter the current position |
| Structural modification during traversal | Behavior matches the chosen policy |
| Filter with no matching elements | Filtering iterator terminates cleanly and next() throws exception |
| Filter with null elements | Buffered state still distinguishes null from having no element |

Example testing two independent iterators:

~~~java
IntSequence sequence = new IntSequence();
sequence.add(4);
sequence.add(8);

Iterator<Integer> first = sequence.iterator();
Iterator<Integer> second = sequence.iterator();

System.out.println(first.next());  // 4
System.out.println(first.next());  // 8

System.out.println(second.next()); // 4
~~~

The second iterator starts from the beginning even though the first iterator has already finished traversing. If both shared a cursor stored inside `IntSequence`, this example would not work correctly.

For the fail-fast example of `IntSequence`, you can test that adding an element after creating an iterator causes the next call to `hasNext()` or `next()` to detect the structural modification. Do not treat that as a multi-threaded synchronization test; it only verifies the fail-fast policy under normal usage.

## 9. Common Design Mistakes

- **Storing the cursor in the collection:** iterators share state, causing two traversals to interfere with each other.
- **Making the iterator class public without an API need:** increases the number of types users must understand and maintain.
- **Adding public getters solely so a standalone iterator can read private fields:** leaks unnecessary storage details.
- **Splitting classes prematurely:** a simple algorithm used for a single structure is often clearer inside a private nested class.
- **Using null to represent exhaustion:** makes valid null data indistinguishable from end-of-iteration state.
- **Confusing fail-fast with thread-safe:** detecting some structural modifications does not mean concurrent access is safe.
- **Failing to specify `remove()` support:** callers may expect an operation the iterator does not implement.

## Self-Check

1. When an iterator needs to read a collection's private array directly, why is an inner class a natural fit?
2. How does a static nested class differ from a non-static inner class regarding its reference to the enclosing object?
3. When a filtering algorithm can apply to multiple data sources, why is a standalone iterator class taking an `Iterator<E>` usually appropriate?
4. Why should you not store a shared traversal cursor in the collection?
5. When should you keep an iterator class private instead of exposing it as a public API type?
6. What should a standalone iterator class do if it needs internal data without exposing the storage structure?

**Suggested Answers:** A non-static inner class can directly access members of the enclosing collection object and holds an implicit reference to it. A static nested class has no implicit reference; it must explicitly receive the collection instance if it needs to read state. A filtering iterator is reusable when it depends only on the `Iterator<E>` interface. The cursor must belong to each iterator so traversals stay independent. Keep the class private when users only need the `Iterator<E>` interface; if a standalone class needs internal data, pass a source or minimal interface rather than exposing storage fields in the public API.
