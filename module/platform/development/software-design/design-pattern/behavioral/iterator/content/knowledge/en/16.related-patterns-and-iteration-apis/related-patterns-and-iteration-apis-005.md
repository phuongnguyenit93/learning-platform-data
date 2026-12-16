# Iterator and Enumeration in Legacy Java APIs

In Java, Iterator<E> is the standard traversal protocol for modern collections. However, many older APIs still return Enumeration<E>, an interface dating back to the earliest Java versions. You may encounter Enumeration when working with Vector, Hashtable, or StringTokenizer.

The two interfaces share a similar purpose: allowing elements to be retrieved sequentially without exposing the storage structure. The differences lie in method names and manipulation capabilities. Enumeration only provides ways to check for and fetch elements; Iterator adds an optional remove() operation and integrates with Iterable, enabling use in for-each loops.

When integrating legacy code, it is important to understand the Enumeration contract, know how to convert between Enumeration and Iterator, and avoid assuming Enumeration has fail-fast or snapshot guarantees like some modern iterators.

## What is Enumeration?

java.util.Enumeration<E> is a sequential traversal interface introduced in Java 1.0. It defines two methods:

| Method | Meaning |
|---|---|
| hasMoreElements() | Returns true if there are remaining elements to retrieve |
| nextElement() | Returns the next element; throws NoSuchElementException if exhausted |

Basic example:

~~~java
Enumeration<String> names = legacySource();

while (names.hasMoreElements()) {
    String name = names.nextElement();
    process(name);
}
~~~

Enumeration has no remove() method. Therefore, consuming code can only read elements through this interface. To remove from or update the collection, you must use the collection's own modification API or an Iterator that supports that operation.

The name Enumeration here refers to a traversal interface. It is not the enum keyword used to declare enumerated types in Java.

## Legacy Java APIs that commonly return Enumeration

### Vector.elements()

Vector<E> is an ordered list-like collection with operation-level synchronized methods. The elements() method returns an Enumeration to traverse elements in index order:

~~~java
import java.util.Enumeration;
import java.util.Vector;

Vector<String> names = new Vector<>();
names.add("An");
names.add("Binh");
names.add("Chi");

Enumeration<String> enumeration = names.elements();
while (enumeration.hasMoreElements()) {
    System.out.println(enumeration.nextElement());
}
~~~

The code above fits when integrating with a legacy API that already exposes the Enumeration type. In new code, you can use Vector as an Iterable and traverse with for-each or call iterator():

~~~java
for (String name : names) {
    System.out.println(name);
}
~~~

Do not choose Vector merely because it provides Enumeration. If you need a regular list, ArrayList is usually a better choice; if you need a concurrent structure, choose a collection according to the concurrency contract your application requires.

### Hashtable.keys() and Hashtable.elements()

Hashtable<K, V> is a legacy map. It does not implement Iterable, but provides Enumeration for keys and values:

~~~java
import java.util.Enumeration;
import java.util.Hashtable;

Hashtable<String, Integer> stock = new Hashtable<>();
stock.put("BOOK-01", 12);
stock.put("BOOK-02", 5);

Enumeration<String> keys = stock.keys();
while (keys.hasMoreElements()) {
    String key = keys.nextElement();
    Integer quantity = stock.get(key);
    System.out.println(key + ": " + quantity);
}

Enumeration<Integer> quantities = stock.elements();
while (quantities.hasMoreElements()) {
    System.out.println(quantities.nextElement());
}
~~~

keys() returns keys; elements() returns values. If you need both keys and values in a single pass, the modern Map API provides entrySet():

~~~java
for (var entry : stock.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
~~~

In new code, leverage Map<K, V> and its keySet(), values(), or entrySet() views instead of designing new APIs around Hashtable and Enumeration.

### StringTokenizer

StringTokenizer is a legacy API for splitting a string into tokens and implements Enumeration. Example:

~~~java
import java.util.Enumeration;
import java.util.StringTokenizer;

StringTokenizer tokenizer =
    new StringTokenizer("red,green,blue", ",");

while (tokenizer.hasMoreElements()) {
    String token = tokenizer.nextElement().toString();
    System.out.println(token);
}
~~~

StringTokenizer may still appear in legacy code, but for new string processing, String.split(), regex, or dedicated parsing APIs usually express intent more clearly. Choose the tool based on actual escaping rules, delimiters, and data format; not every format can be split accurately with split alone.

## Comparing Enumeration and Iterator

Iterator was introduced after Enumeration and became the standard protocol for collections. The corresponding methods have different names:

| Enumeration | Iterator | Role |
|---|---|---|
| hasMoreElements() | hasNext() | Check whether elements remain |
| nextElement() | next() | Retrieve the next element |
| None | remove() | Remove the element last returned by next() if supported by the implementation |

Key differences:

- **Modifiability:** Enumeration is read-only. Iterator has remove(), though this operation is optional; implementations that do not support it may throw UnsupportedOperationException.
- **Collection integration:** Iterable<E> returns Iterator<E>. Enumeration is not an Iterator and cannot be passed directly to a for-each loop.
- **Exhaustion contract:** both nextElement() and next() throw NoSuchElementException when no elements remain.
- **Traversal state:** each Enumeration or Iterator object typically holds its own state. Avoid sharing a single instance across multiple consumers unless you intend for them to consume the same traversal together.
- **Modification detection:** Iterators of fail-fast collections such as ArrayList may throw ConcurrentModificationException when structural modification outside the iterator is detected. Enumeration provides no equivalent general fail-fast guarantee.

Example of an Iterator supporting removal:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi")
);

Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("B")) {
        iterator.remove();
    }
}
~~~

There is no equivalent call on Enumeration. If you need to remove during traversal, switch to the collection's Iterator or collect the elements to remove and update the collection after the Enumeration completes.

## Why can Enumeration not replace Iterable?

The for-each loop requires an array or an object implementing Iterable<T>. Enumeration only has hasMoreElements() and nextElement(), so you cannot write:

~~~java
// Invalid: Enumeration does not implement Iterable.
for (String name : names.elements()) {
    System.out.println(name);
}
~~~

You can use a while-loop directly or convert the Enumeration to an Iterator/Collection. For APIs you design yourself, return Iterable<T> or Iterator<T> to remain compatible with the Java collections ecosystem.

One distinction to keep in mind:

- Iterable<T> represents a source capable of producing iterators; each call to iterator() typically starts a new traversal.
- Iterator<T> is a specific traversal with current state.
- Enumeration<T> is also a stateful traversal, but it does not belong to the Iterable protocol.

Do not return a single Iterator from a method whose name implies a multi-pass data source. If multiple passes are needed, return an Iterable that creates a fresh iterator on each call.

## Converting Enumeration to Iterator

When a legacy library only returns an Enumeration but a modern consumer expects an Iterator, you can use an adapter. The adapter holds the Enumeration internally and maps the two methods:

- hasNext() calls hasMoreElements().
- next() calls nextElement().
- remove() is unsupported because Enumeration has no removal operation.

~~~java
import java.util.Enumeration;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class EnumerationIterator<E> implements Iterator<E> {
    private final Enumeration<? extends E> enumeration;

    public EnumerationIterator(Enumeration<? extends E> enumeration) {
        this.enumeration = Objects.requireNonNull(
            enumeration, "enumeration"
        );
    }

    @Override
    public boolean hasNext() {
        return enumeration.hasMoreElements();
    }

    @Override
    public E next() {
        if (!enumeration.hasMoreElements()) {
            throw new NoSuchElementException();
        }
        return enumeration.nextElement();
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
            "Enumeration does not support removal"
        );
    }
}
~~~

This adapter lets you use an Enumeration with an API that accepts an Iterator:

~~~java
Enumeration<String> legacyNames = names.elements();
Iterator<String> iterator = new EnumerationIterator<>(legacyNames);

while (iterator.hasNext()) {
    consume(iterator.next());
}
~~~

The adapter does not create a snapshot and does not alter the concurrency policy of the source Enumeration. It only renames the methods and makes clear that remove() is unsupported.

In next(), checking hasMoreElements() before calling nextElement() makes exhaustion exception behavior consistent and clear for Iterator. However, if a source Enumeration is modified concurrently, those two calls do not necessarily form an atomic operation; the adapter does not add synchronization on its own.

## Converting Iterator to Enumeration

The reverse direction is useful when a legacy API requires an Enumeration while a modern data source only provides an Iterator:

~~~java
import java.util.Enumeration;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class IteratorEnumeration<E> implements Enumeration<E> {
    private final Iterator<? extends E> iterator;

    public IteratorEnumeration(Iterator<? extends E> iterator) {
        this.iterator = Objects.requireNonNull(iterator, "iterator");
    }

    @Override
    public boolean hasMoreElements() {
        return iterator.hasNext();
    }

    @Override
    public E nextElement() {
        if (!iterator.hasNext()) {
            throw new NoSuchElementException();
        }
        return iterator.next();
    }
}
~~~

Example:

~~~java
List<String> names = List.of("An", "Binh", "Chi");
Enumeration<String> legacyApiInput =
    new IteratorEnumeration<>(names.iterator());

legacyConsumer(legacyApiInput);
~~~

This adapter likewise does not create a fresh traversal. The passed-in Iterator already has state; the Enumeration wrapping it continues from its current position. If legacyConsumer consumes part of the elements, calling code cannot restart from the beginning with the same adapter.

## Using built-in Collections utilities

Java provides two utility methods in Collections for conversion:

### Collections.list(Enumeration)

This method consumes the Enumeration and creates an ArrayList containing the elements read:

~~~java
Enumeration<String> enumeration = names.elements();
List<String> copy = Collections.list(enumeration);

for (String name : copy) {
    System.out.println(name);
}
~~~

This is a simple approach if the consumer needs a Collection or wants to use for-each. The conversion exhausts the original Enumeration; that Enumeration cannot be reused to start a new pass.

Time and memory cost is O(n) for n copied elements. The copy is structurally independent of the source, though element references remain the same; it is a shallow copy.

### Collections.enumeration(Collection)

This method creates an Enumeration from a Collection:

~~~java
Collection<String> names = List.of("An", "Binh", "Chi");
Enumeration<String> enumeration = Collections.enumeration(names);

while (enumeration.hasMoreElements()) {
    System.out.println(enumeration.nextElement());
}
~~~

The created Enumeration traverses the given collection. It does not imply copying the collection. If the backing collection can change, follow that collection's synchronization contract or traversal policy.

### Choosing an adapter or Collections

| Need | Suitable choice |
|---|---|
| Need an Iterator from an Enumeration | EnumerationIterator adapter |
| Need an independent list for multiple traversals | Collections.list(enumeration) |
| Need an Enumeration for a legacy API from a Collection | Collections.enumeration(collection) |
| Need to wrap an existing Iterator as an Enumeration | IteratorEnumeration adapter |
| Need to remove elements during traversal | Use an Iterator supporting remove() or a separate update API |

Prefer standard utilities when they meet requirements. Write a custom adapter when you need to encapsulate the conversion inside an API or need specific behavioral control.

## Enumeration and collection modifications

Do not infer that Enumeration is always a snapshot or always detects modifications. The Enumeration contract does not specify general fail-fast behavior like some Iterators. How an Enumeration reacts when the source collection changes depends on the concrete implementation.

For example, Vector and Hashtable synchronize many individual methods, but that does not turn a check-then-fetch sequence into a transaction. Another thread can update the collection between hasMoreElements() and nextElement(). Nor does Enumeration provide an immutable copy of all data on its own.

If you need a stable traversal over a Vector, you can synchronize on the Vector itself across both creating the Enumeration and traversing it:

~~~java
synchronized (vector) {
    Enumeration<String> enumeration = vector.elements();
    while (enumeration.hasMoreElements()) {
        process(enumeration.nextElement());
    }
}
~~~

This synchronized block prevents other Vector operations requiring the same monitor from modifying the collection during traversal. In return, writers must wait until the loop finishes. If processing each element takes considerable time, consider copying under the same lock and traversing the copy after releasing the lock:

~~~java
List<String> snapshot;
synchronized (vector) {
    snapshot = new ArrayList<>(vector);
}

for (String value : snapshot) {
    process(value);
}
~~~

The snapshot here copies only the list structure. If elements are mutable objects, internal state mutations on those objects may still be observed through the snapshot. Use a deep snapshot or immutable elements if business requirements demand freezing element state as well.

## Testing conversion contracts

The Enumeration -> Iterator adapter must preserve order, exhaustion state, and the restriction of not supporting remove(). The Iterator -> Enumeration adapter must forward the two corresponding methods properly.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.Collections;
import java.util.Enumeration;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Vector;
import org.junit.jupiter.api.Test;

class EnumerationAdapterTest {
    @Test
    void enumerationIteratorGiuThuTuPhanTu() {
        Vector<String> values = new Vector<>(
            Arrays.asList("A", "B", "C")
        );
        Iterator<String> iterator =
            new EnumerationIterator<>(values.elements());

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void enumerationIteratorNemNoSuchElementKhiHet() {
        Enumeration<String> empty =
            Collections.enumeration(List.of());
        Iterator<String> iterator = new EnumerationIterator<>(empty);

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void enumerationIteratorKhongHoTroRemove() {
        Enumeration<String> source =
            Collections.enumeration(List.of("A"));
        Iterator<String> iterator = new EnumerationIterator<>(source);

        assertEquals("A", iterator.next());
        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
    }

    @Test
    void iteratorEnumerationChuyenHasNextVaNext() {
        Iterator<String> source = List.of("A", "B").iterator();
        Enumeration<String> enumeration =
            new IteratorEnumeration<>(source);

        assertTrue(enumeration.hasMoreElements());
        assertEquals("A", enumeration.nextElement());
        assertEquals("B", enumeration.nextElement());
        assertFalse(enumeration.hasMoreElements());
        assertThrows(
            NoSuchElementException.class,
            enumeration::nextElement
        );
    }

    @Test
    void collectionsListTieuThuEnumerationVaTaoDanhSach() {
        Enumeration<String> source =
            Collections.enumeration(List.of("A", "B"));

        List<String> copy = Collections.list(source);

        assertEquals(List.of("A", "B"), copy);
        assertFalse(source.hasMoreElements());
    }
}
~~~

These tests guard observable behavior rather than adapter internals. You can add tests for an empty source Enumeration, null elements if the source permits them, and modified sources according to the specific implementation's policy.

## Design principles for new APIs

- Use Iterable<T> for a source that can produce multiple traversals.
- Use Iterator<T> for a single specific traversal.
- Keep Enumeration only when compatibility with legacy APIs already publishing that type is required.
- Do not assume Enumeration has remove(), fail-fast, or snapshot behavior.
- Use adapters to bridge legacy and modern APIs without leaking internal types.
- Use Collections.list() when you need to materialize an Enumeration into a list; keep in mind that it consumes the source and copies in O(n).
- Use Collections.enumeration() when a legacy API requires an Enumeration from a Collection.
- When synchronization is required, protect the entire traversal or take a snapshot under the same lock as writers.

Enumeration helps maintain compatibility with long-standing Java APIs, while Iterator and Iterable provide a more flexible protocol for modern collections. Understanding the differences enables controlled legacy code integration, incremental migration, and keeping new APIs focused on clear traversal contracts.
