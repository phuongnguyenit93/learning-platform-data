# Reusing the Same Iterator for Multiple Independent Traversals

An iterator is a stateful cursor. Each call to `next()` advances the cursor to the next element; once the source is traversed, the iterator is in an exhausted state. Java's `Iterator` interface has no method to move the cursor back to the beginning. Consequently, an iterator instance already used for one traversal cannot by default be reused as a second independent traversal.

To traverse the same data multiple times, two things must be distinguished:

- **Reusing the data source:** requesting a new iterator from an `Iterable` object capable of creating a fresh cursor.
- **Reusing the same iterator instance:** continuing to call methods on the same already-advanced cursor. This resumes from the current position or finds no elements remaining, rather than starting a new pass.

Distinguishing these two concepts helps avoid empty results on the second pass, nested-loop bugs, and API designs that hold a shared cursor.

## 1. An Iterator Is a One-Way Forward Cursor

An iterator typically holds internal state corresponding to the next position to return. For example:

```java
List<String> colors = List.of("red", "green", "yellow");
Iterator<String> iterator = colors.iterator();

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}

System.out.println(iterator.hasNext()); // false
```

After the loop, the cursor is exhausted. Calling `hasNext()` again still returns `false`; calling `next()` will throw `NoSuchElementException`. Calling `hasNext()` does not reset the position, and the `Iterator` interface defines no `rewind()` or `reset()` operation.

A common mistake is saving an iterator and calling a processing method on it again:

```java
Iterator<String> iterator = colors.iterator();

printAll(iterator); // Prints all three colors
printAll(iterator); // Prints nothing because the iterator is exhausted
```

```java
static <T> void printAll(Iterator<T> iterator) {
    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
```

The second call is not a new traversal. The `printAll` method receives an exhausted cursor, so the loop does not execute. If `printAll`'s contract requires that it can be called multiple times to re-traverse data, accepting an `Iterable<T>` or an iterator factory is more appropriate.

## 2. Requesting a New Iterator from Iterable

`Iterable<T>` provides the `iterator()` method for callers to request a cursor. For standard collections like `ArrayList`, each call to `iterator()` creates a new iterator with an independent starting position:

```java
List<String> colors = List.of("red", "green", "yellow");

Iterator<String> firstPass = colors.iterator();
Iterator<String> secondPass = colors.iterator();

System.out.println(firstPass.next());  // red
System.out.println(firstPass.next());  // green
System.out.println(secondPass.next()); // red
```

Both cursors read the same source while tracking their own positions. Advancing `firstPass` does not advance `secondPass`. After one cursor is exhausted, `colors.iterator()` can be called to obtain a new cursor for the next pass.

Pass `Iterable<T>` to methods that need to traverse data multiple times:

```java
static void printTwice(Iterable<String> source) {
    System.out.println("Pass 1:");
    for (String value : source) {
        System.out.println(value);
    }

    System.out.println("Pass 2:");
    for (String value : source) {
        System.out.println(value);
    }
}

List<String> colors = List.of("red", "green", "yellow");
printTwice(colors);
```

Each `for-each` loop requests an iterator from `source`. With a `List`, both loops therefore start from the beginning. The method also states its requirement clearly: it needs a source capable of supplying an iterator for each traversal pass, not a cursor already advanced by the caller.

However, the `Iterable` type alone does not guarantee that every implementation creates a new cursor or can be re-traversed. A custom class might return the same iterator stored in a field. If an API promises multi-pass traversal, that class itself must fulfill the contract and have corresponding tests.

## 3. Do Not Store a Shared Iterator Inside an Iterable

An anti-pattern is creating an iterator once in the constructor and returning that exact object on every call to `iterator()`:

```java
// Wrong design if the class promises multi-pass traversal
public final class BadCatalog implements Iterable<String> {
    private final Iterator<String> cursor;

    public BadCatalog(List<String> values) {
        this.cursor = values.iterator();
    }

    @Override
    public Iterator<String> iterator() {
        return cursor;
    }
}
```

Every loop over `BadCatalog` receives the same cursor. The first pass consumes the data, causing the next pass to start at an already-advanced or exhausted position. Two nested loops over the same object can also cause the inner loop to consume elements needed by the outer loop.

The solution is to store the data source or necessary immutable state, then create a new iterator on each call:

```java
public final class Catalog implements Iterable<String> {
    private final List<String> values;

    public Catalog(List<String> values) {
        this.values = List.copyOf(values);
    }

    @Override
    public Iterator<String> iterator() {
        return values.iterator();
    }
}
```

Here, `Catalog` stores an immutable list and returns a new iterator of the list on every call. Callers can traverse multiple times or create two concurrent cursors. Using `List.copyOf()` also prevents the source data structure from being modified via the input list after constructing the catalog; this is a shallow copy, so mutable element objects can still change internal state.

Not every `Iterable` needs to create a snapshot. If the backing collection is allowed to change, new iterators can observe that same collection while still obeying the implementation's modification rules, such as fail-fast. Choose and publish a data policy appropriate to the API.

## 4. When Only a One-Shot Iterator Exists: Materialize for Re-Traversal

Not every source can create a new iterator. An iterator reading from an open file, socket, database cursor, or online analytics result may only be consumable once. When multiple processing passes are needed over that data, one option is to read the iterator once and store the elements in a collection:

```java
static <T> List<T> materialize(Iterator<T> source) {
    List<T> values = new ArrayList<>();
    while (source.hasNext()) {
        values.add(source.next());
    }
    return List.copyOf(values);
}

Iterator<String> incoming = readIncomingValues();
List<String> snapshot = materialize(incoming);

printAll(snapshot.iterator());
printAll(snapshot.iterator());
```

`materialize` consumes the original iterator once. The snapshot list can then produce multiple independent iterators. This approach fits when data is finite and can fit in memory.

In return, memory cost grows with the number of elements, and the entire source must be read before subsequent processing passes can start. For very large, unbounded, or high-latency sources, you should not materialize everything by default. Single-pass streaming, spilling intermediate data to disk, pagination, or algorithms that retain only the minimal data needed for the next pass may be required.

A structural snapshot also does not equal a deep snapshot. `List.copyOf()` protects the list structure, but if elements are mutable objects, changes to those objects are still visible across traversal passes. If each pass requires completely independent element state, copy or transform elements according to an explicit policy.

## 5. Using Supplier When an Iterator Factory Is Needed

Sometimes a method needs the ability to create a cursor rather than receiving a full `Iterable`. This can be expressed with `Supplier<Iterator<T>>`:

```java
static <T> void printTwice(Supplier<Iterator<T>> iteratorFactory) {
    printAll(iteratorFactory.get());
    printAll(iteratorFactory.get());
}

List<String> colors = List.of("red", "green", "yellow");
printTwice(colors::iterator);
```

Each call to `get()` must supply a fresh iterator under the factory contract. If the supplier merely returns a saved iterator variable, the old bug remains:

```java
Iterator<String> shared = colors.iterator();
Supplier<Iterator<String>> wrongFactory = () -> shared;
```

This snippet is not a factory creating fresh cursors; it keeps returning the same object. When using `Supplier`, test the independence of results across multiple calls to `get()`.

Choose `Iterable<T>` when the object naturally represents a source from which iterators can be requested, especially when `for-each` support is needed. Choose `Supplier<Iterator<T>>` when the API genuinely needs a cursor-creation function and wants to make creation timing explicit. Both approaches depend on the source's contract; the parameter type does not by itself make the data re-readable.

## 6. Distinguishing Iterator, Iterable, and Stream

These APIs are related but not interchangeable:

| Type | Meaning | Reusability |
| --- | --- | --- |
| `Iterator<T>` | A stateful cursor traversing a source. | Continues from the current position; no standard reset operation. |
| `Iterable<T>` | An object that provides an iterator when requested. | Can be re-traversed if the implementation returns an appropriate cursor and the source supports it. |
| `Stream<T>` | A declarative data-processing pipeline. | A stream can be consumed only once; a terminal operation ends use of that stream. |

Example showing a stream cannot be reused after a terminal operation:

```java
Stream<String> stream = colors.stream();
long count = stream.count();

// stream.forEach(System.out::println);
// IllegalStateException: stream has already been operated upon or closed
```

If two independent pipelines are needed, create a new stream from a repeatable source:

```java
Supplier<Stream<String>> streamFactory = colors::stream;

long count = streamFactory.get().count();
streamFactory.get().forEach(System.out::println);
```

Just like an iterator factory, a supplier only creates a fresh stream if the underlying source can supply the data again. A stream created from a one-shot source or an already-consumed iterator does not automatically become repeatable.

## 7. Nested Loops Need a Fresh Cursor for Each Inner Pass

When computing a Cartesian product or comparing every element with every other element, the inner loop must start over from the beginning for each outer-loop element. With a repeatable `Iterable`, using `for-each` expresses the intent directly:

```java
List<Integer> values = List.of(1, 2, 3);
List<String> pairs = new ArrayList<>();

for (int left : values) {
    for (int right : values) {
        pairs.add(left + ":" + right);
    }
}
```

If controlling cursors manually, create the inner iterator inside the outer loop:

```java
Iterator<Integer> outer = values.iterator();
while (outer.hasNext()) {
    int left = outer.next();
    Iterator<Integer> inner = values.iterator();

    while (inner.hasNext()) {
        int right = inner.next();
        process(left, right);
    }
}
```

Do not create `inner` once before the outer loop and reuse it. After the first pass, the inner iterator will be exhausted; subsequent outer iterations will have no data left to pair. Also do not share a single iterator across both loops, because the inner loop will consume the cursor the outer loop needs.

If the source only provides a one-shot iterator, calling `iterator()` again is not feasible. Convert the source into a snapshot if the data is finite and fits in memory, or design a single-pass algorithm instead of assuming the inner loop can restart.

## 8. Is a Resettable Iterator the Solution?

Java does not provide a reset operation in `Iterator`. An application can define its own interface:

```java
public interface ResettableIterator<T> extends Iterator<T> {
    void reset();
}
```

This is an application-defined extension contract, not standard behavior for all iterators. Its documentation must answer: does reset return the cursor to the start of the source or to a checkpoint; can the source data change between passes; does reset re-read an external source; and how does a previous `remove()` affect it? For file or network sources, resetting may require reopening resources rather than merely reassigning an index.

If you only need to traverse a collection multiple times, requesting a new iterator from `Iterable` is usually simpler. Create a resettable iterator only when retaining a single cursor with rewind capability is genuinely needed and can be cleanly implemented in the application domain.

## 9. Testing the Multi-Pass Traversal Contract

A test suite should verify the behavior promised by the API rather than checking only a single loop. For an `Iterable` designed to be repeatable, you can test:

1. Two calls to `iterator()` create cursors with independent progression.
2. Each new pass starts at the published position, usually the first element.
3. Exhausting the first iterator does not exhaust the second iterator.
4. Nested loops create a fresh inner iterator on each outer pass.
5. An empty source yields empty results on every pass; a single-element source produces the same result on subsequent passes.
6. An exhausted iterator returns `false` from `hasNext()` and throws `NoSuchElementException` if `next()` is called.
7. If the source is documented as single-use, the API does not promise repeatability; tests verify the documented behavior.

JUnit 5 example verifying two independent cursors on an `Iterable`:

```java
@Test
void iterableCreatesIndependentIteratorsForRepeatedPasses() {
    Iterable<Integer> source = List.of(10, 20, 30);
    Iterator<Integer> first = source.iterator();
    Iterator<Integer> second = source.iterator();

    assertEquals(Integer.valueOf(10), first.next());
    assertEquals(Integer.valueOf(10), second.next());
    assertEquals(Integer.valueOf(20), first.next());
    assertEquals(Integer.valueOf(20), second.next());

    assertEquals(List.of(10, 20, 30), collect(source.iterator()));
}

private static <T> List<T> collect(Iterator<T> iterator) {
    List<T> result = new ArrayList<>();
    while (iterator.hasNext()) {
        result.add(iterator.next());
    }
    return result;
}
```

Place the test method and helper in the same test class, with JUnit 5, `ArrayList`, `Iterator`, and `List` imports. Interleaving `next()` calls catches implementations that return the same cursor; the third pass confirms a fresh iterator still reads the entire source after two other cursors have advanced.

When testing a factory, invoke the factory multiple times and test the results the same way. You should not rely solely on `assertNotSame()` as proof: two iterators can be distinct objects yet still erroneously share cursor state. What matters is testing independent progression behavior.

## 10. Collection Modification and Thread Safety

Fresh iterators can have independent positions while still sharing the backing collection. That does not make them snapshots or thread-safe.

- If a collection such as `ArrayList` is structurally modified while an iterator is active, a fail-fast iterator may throw `ConcurrentModificationException`. This mechanism is best-effort only and is not a lock.
- If one iterator removes an element using `remove()`, the backing collection changes; other iterators over the same collection may be affected according to the implementation's policy.
- If a stable snapshot across multiple passes is needed, create an appropriate data copy before traversal.
- Do not share a single iterator across multiple threads calling `next()` concurrently without an explicitly designed synchronization mechanism.
- Concurrent collections may provide weakly consistent or snapshot iterators; read and test the exact guarantees of the specific implementation.

When data can change between passes, you must decide whether the second pass should see the latest data or traverse the exact snapshot of the first pass. Creating a new iterator from a mutable collection typically observes the collection state at cursor-creation time, whereas a snapshot copy freezes data at copy time. The API contract should state this choice explicitly.

## 11. Choosing the Right Design Approach

| Need | Suitable approach |
| --- | --- |
| Traverse a collection multiple times | Accept `Iterable<T>` and call `iterator()` for each pass. |
| Create cursors on demand | Pass `Supplier<Iterator<T>>` with a contract to create fresh iterators. |
| Input data can only be read once, multiple subsequent passes needed | Materialize into a collection or store an appropriate snapshot. |
| Large or unbounded source | Design single-pass processing, pagination, or intermediate storage; avoid holding all data in RAM. |
| Rewinding to a checkpoint needed | Define a specialized cursor with an explicit reset contract. |

Do not pass an `Iterator<T>` to an API that needs to initiate multiple independent traversals itself. Pass an `Iterable<T>` source or a factory if fresh cursors can be created; if the source is single-use, express that limitation clearly and choose a buffering or single-pass strategy. Clarifying the difference between source, cursor, and snapshot makes Iterator APIs easier to use correctly, easier to test, and less prone to shared-state bugs.
