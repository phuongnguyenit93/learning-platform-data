# Promising Ordering or Snapshots Beyond the Collection's Contract

## Objectives

An API that returns elements for callers to traverse often leads readers to infer two things: element order will be stable, and data will remain unchanged throughout traversal. Those two inferences hold only when the collection and API contracts actually guarantee them.

For instance, a report pulling data from a HashSet and returning a List can inadvertently expose the hash table's current iteration order. A method returning Collections.unmodifiableList(source) may appear to return a fixed list, yet that list still reflects changes in source. A fail-fast iterator can throw ConcurrentModificationException, but that does not turn it into a snapshot or synchronization mechanism.

This lesson falls under the scope of SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR: applying Iterator for sequential traversal without client code needing to know internal storage structures. After this lesson, you can:

- Distinguish contract-guaranteed ordering from incidental implementation ordering.
- Choose the appropriate collection when an API needs insertion order, access order, or sorted order.
- Distinguish live iterators, snapshot iterators, structural copies, and unmodifiable views.
- Accurately describe behavior when a collection changes during traversal.
- Write tests that verify the contract rather than depending on implementation details.

## 1. Traversal Order Is Part of the Contract

A collection can hold the exact elements an application needs without necessarily promising the order in which they are returned. If calling code relies on that order, the order must be specified in the API contract.

Common Java examples:

| Collection type | Ordering behavior |
|---|---|
| ArrayList | Traverses in list element order, starting from index 0 |
| LinkedList | Traverses in list node order |
| LinkedHashSet | Traverses in insertion order |
| LinkedHashMap | Traverses in insertion order by default; can be configured for access-order mode |
| TreeSet | Traverses in natural order or Comparator order |
| TreeMap | Traverses keys in natural order or Comparator order |
| HashSet | No traversal order guaranteed |
| HashMap | No traversal order guaranteed |

Do not infer the ordering of HashSet or HashMap from a single successful run. Observed order can change when element count, table capacity, key hash code patterns, insertion/removal history, or JDK version change. Results that look stable on a small dataset may still be merely a byproduct of current internal state.

Similarly, traversal order is not insertion order by default. If business logic requires displaying items in the order users added them, choose a structure with that contract such as LinkedHashSet or LinkedHashMap in insertion-order mode. If ordering by name, date, or score is needed, define a Comparator and use an ordered collection or sort the result before returning.

### Three Frequently Confused Orderings

**Insertion order:** elements are traversed in the order they were added. LinkedHashSet and LinkedHashMap support this ordering by default. If using LinkedHashMap in access-order mode, access operations can alter the relative positions of entries; therefore, choose the right mode.

**Sorted order:** elements are traversed according to natural ordering or a Comparator rule. TreeSet and TreeMap maintain this ordering. The Comparator is a critical part of the contract because it determines the order callers observe.

**Unspecified (unguaranteed) order:** the collection only commits to holding elements under its rules, without committing to traversal sequence. HashSet and HashMap belong to this group. If callers need a specific order, they must ask the API to produce that order explicitly.

Even a guaranteed traversal order is not necessarily immutable forever. In a mutable list, adding or removing elements alters the sequence. In LinkedHashMap in access-order mode, accesses can alter the order. API documentation should state the scope of the guarantee.

## 2. Pitfall One: Turning Incidental Order into an API Promise

Consider a method accepting a Set and converting it into a List:

~~~java
public List<String> getBookTitles(Set<Book> books) {
    List<String> titles = new ArrayList<>();

    for (Book book : books) {
        titles.add(book.getTitle());
    }

    return titles;
}
~~~

If books is a HashSet, the returned list preserves the sequence HashSet's iterator happened to yield during that pass. Returning a List does not make that order insertion order or sorted order. Callers may begin relying on the observed order, until an unrelated change in the collection alters the order and breaks UI rendering or tests.

Another example is constructing a list directly from HashMap.keySet():

~~~java
List<String> keys = new ArrayList<>(map.keySet());
~~~

The new list has a concrete order at copy time, but that order is only keySet()'s iterator order at that instant. It does not automatically become a stable API guarantee.

### How to Design When Specific Order Is Needed

If insertion order is required, store data using LinkedHashSet or LinkedHashMap and document that in the contract:

~~~java
Set<String> recentlyAdded = new LinkedHashSet<>();
recentlyAdded.add("A");
recentlyAdded.add("B");
recentlyAdded.add("C");

for (String code : recentlyAdded) {
    System.out.println(code); // A, B, C
}
~~~

If ordering by title and ISBN is needed to handle two books sharing the same title, sort with a Comparator that has a tie-breaker criterion:

~~~java
List<Book> ordered = new ArrayList<>(books);
ordered.sort(
    Comparator.comparing(Book::getTitle)
              .thenComparing(Book::getIsbn)
);
~~~

If the Comparator only compares title, two books with the same title are considered equal under comparison order. When the source is an unordered collection, the relative order of books sharing a title can remain indeterminate. Adding ISBN as a secondary criterion produces a total order if ISBN is unique and stable.

If you only need a deduplicated set without ordering, keep Set in the contract or return a collection whose documentation explicitly states ordering is not guaranteed. Do not convert to a List and leave callers to infer order themselves.

## 3. Pitfall Two: Confusing an Unmodifiable View with a Snapshot

The phrase "read-only" is often misinterpreted as "fixed data." In Java, a view that prevents callers from mutating through the view can still be backed by the original collection. When the original collection changes, the view changes too.

~~~java
List<String> source = new ArrayList<>();
source.add("A");

List<String> readOnlyView =
    Collections.unmodifiableList(source);

source.add("B");

System.out.println(readOnlyView); // [A, B]
~~~

readOnlyView does not allow add(), remove(), or set() calls to succeed through the view itself. However, source can still be modified, and those modifications appear when reading the view. This is an unmodifiable view with a backing collection, not a snapshot.

### Comparing the Options

| Creation approach | Can the caller mutate via the result? | Do source structural changes reflect in the result? | Notes |
|---|---|---|---|
| Return source directly | Yes, if type and visibility permit | Yes | Exposes original collection |
| Collections.unmodifiableList(source) | No | Yes | Unmodifiable view, still tied to source |
| new ArrayList<>(source) | Yes | No | Modifiable structural copy |
| Collections.unmodifiableList(new ArrayList<>(source)) | No | No | Structural copy unmodifiable via result |
| List.copyOf(source) | No | No | Unmodifiable list, available since Java 10 |

All copies in the table are shallow copies: the new list holds references to the same element objects. If a Book in the source changes its title, the copied list still points to that Book and readers will see the new title. A structural snapshot does not equal a deep snapshot of the entire object graph.

### Unmodifiable Structural Copy

In Java 8, you can create a copy and then wrap it:

~~~java
public List<Book> snapshotBooks(Collection<Book> source) {
    return Collections.unmodifiableList(
        new ArrayList<>(source)
    );
}
~~~

In Java 10 and later, List.copyOf() can be used:

~~~java
public List<Book> snapshotBooks(Collection<Book> source) {
    return List.copyOf(source);
}
~~~

List.copyOf() returns an unmodifiable list and does not reflect later structural changes to the source collection. This method does not accept null elements. Neither example deep-copies each Book.

If a truly immutable snapshot at the business level is needed, use immutable elements or copy each value into an immutable data type:

~~~java
public record BookSnapshot(String isbn, String title) {}

public List<BookSnapshot> snapshotBooks(Collection<Book> source) {
    List<BookSnapshot> result = new ArrayList<>();

    for (Book book : source) {
        result.add(
            new BookSnapshot(book.getIsbn(), book.getTitle())
        );
    }

    return List.copyOf(result);
}
~~~

The record example requires Java 16 or later. On older Java versions, a final value class with only final fields and getters can be used. The key point is that the snapshot captures the required values at snapshot time rather than retaining references to the original mutable objects.

## 4. Iterators Can Reflect Changing Data in Multiple Ways

Iterator is a traversal interface. The collection's contract determines how the iterator reacts when data changes. No single policy applies universally to all collections.

| Policy | Meaning | Java examples |
|---|---|---|
| Fail-fast | May detect unauthorized structural modification and throw ConcurrentModificationException | ArrayList, HashMap |
| Snapshot | Traverses the state captured when the iterator was created | CopyOnWriteArrayList |
| Weakly consistent | May reflect some updates occurring during traversal, not a fixed snapshot | ConcurrentHashMap |
| Backing-source view | View reflects changes in its backing collection; iterators created from the view follow the source's iterator contract | Unmodifiable view of a List still reflects changes from the original List |

### Fail-Fast Is Not a Snapshot

Iterators of ArrayList and HashMap typically check structural modification counts to detect certain changes not performed through the iterator. When detected, they may throw ConcurrentModificationException.

The fail-fast mechanism is best-effort only. There is no guarantee that all concurrent modifications are detected. Do not use this exception as a locking mechanism, synchronization protocol, or proof that the iterator read a consistent state. If concurrent access control is needed, use proper synchronization or a concurrent collection with well-defined semantics.

### Snapshot Iterator

CopyOnWriteArrayList creates an iterator based on the array at the time the iterator is created. Structural modifications occurring afterward do not appear in the current traversal pass. The iterator continues traversing the held snapshot and does not support remove().

~~~java
CopyOnWriteArrayList<String> names =
    new CopyOnWriteArrayList<>();

names.add("An");
names.add("Bình");

Iterator<String> iterator = names.iterator();
names.add("Chi");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// Current iterator only sees An, Bình.

for (String name : names) {
    System.out.println(name);
}
// New traversal sees An, Bình, Chi.
~~~

This snapshot is a snapshot of the reference array. If elements are mutable objects, changes to fields inside an object can still be observed through that reference. Write operations on CopyOnWriteArrayList must create a new array copy, so this structure fits read-heavy, write-rare workloads; write cost can be significant when the list is large.

### Weakly Consistent Iterator

ConcurrentHashMap's iterator does not behave like standard fail-fast iterators and does not represent a fixed snapshot. It may reflect some updates that occur during or after iterator creation, but callers should not rely on every update appearing in the same pass.

~~~java
ConcurrentHashMap<String, Integer> scores =
    new ConcurrentHashMap<>();

scores.put("An", 10);
scores.put("Bình", 20);

Iterator<Map.Entry<String, Integer>> iterator =
    scores.entrySet().iterator();

scores.put("Chi", 30);

while (iterator.hasNext()) {
    Map.Entry<String, Integer> entry = iterator.next();
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
~~~

This example should not be tested by requiring the iterator to see or omit the Chi entry. A weakly consistent contract allows the iterator to proceed during updates without promising an exact point-in-time snapshot.

## 5. Copying a Concurrent Collection Does Not Automatically Produce an Atomic Snapshot

A subtle bug is copying a collection being modified by multiple threads and assuming the result is a point-in-time consistent snapshot.

~~~java
List<Entry> copy = new ArrayList<>(concurrentSource);
~~~

The copy operation reads elements via source's traversal mechanism. If source provides neither a snapshot nor synchronization locking, the copy process can observe data at different instants. With a concurrent collection having a weakly consistent iterator, the copy may contain a valid set of elements per traversal without corresponding accurately to the state at any single instant.

If an atomic snapshot is required, the snapshot-creation mechanism must be defined explicitly:

- Hold the same lock throughout copying and across all related write operations.
- Use a collection providing snapshots by contract, such as CopyOnWriteArrayList for list reads.
- Build a new immutable version of the data and publish that version via an appropriate synchronization mechanism.
- Use transactions or snapshot APIs of the storage system if data originates from a database or external service.

No universal copy method turns every collection into an atomic snapshot on its own. Atomicity must be guaranteed by the data source or synchronization protocol.

## 6. Ordering in Stream and Spliterator

When a collection produces a Stream, the stream's encounter order typically derives from the source's traversal order. If the source has no guaranteed order, do not assume the pipeline carries business ordering.

Spliterator has the ORDERED characteristic to indicate that the source has a defined encounter order. This characteristic differs from merely being iterable. With parallel streams, forEach() does not guarantee executing actions in encounter order. If preserving the observed order of results is needed, use forEachOrdered() or a terminal operation suited to the requirement.

~~~java
List<String> orderedNames = names.stream()
    .sorted()
    .toList();

orderedNames.forEach(System.out::println);
~~~

toList() in the example requires Java 16 or later. sorted() establishes encounter order according to the chosen sort order, though if specific rules for complex data are required, pass an explicit Comparator. When streaming from an unordered source, do not treat incidental output order as a contract.

When writing APIs that accept a Stream, document whether the pipeline depends on encounter order. If the algorithm only processes each element independently, there is no need to impose ordering. If the algorithm requires ordering, check whether the source is ORDERED or sort proactively before processing.

## 7. Writing Clear Enough API Contracts

An API should state three distinct things clearly:

1. **Ordering:** insertion order, sorted order, source encounter order, or unguaranteed.
2. **Data timing:** whether the result is a live view, live iterator, structural snapshot, or value snapshot.
3. **Mutability:** whether the caller can mutate via the result, and whether external sources can cause the result to change.

The following descriptions have different meanings:

~~~java
/**
 * Returns books in insertion order.
 * The returned collection is backed by this shelf.
 * Changes to the shelf are visible through the returned view.
 * The caller cannot modify the returned view.
 */
Collection<Book> booksView();

/**
 * Returns an unmodifiable shallow snapshot of the books
 * in their current iteration order.
 * Later structural changes to this shelf are not reflected.
 */
List<Book> booksSnapshot();

/**
 * Returns all books. Iteration order is unspecified.
 */
Set<Book> allBooks();
~~~

The first example describes an unmodifiable view still backed by the shelf. The second describes an unmodifiable structural copy preserving the order at copy time; the Books remain the same objects if they are mutable. The third explicitly states the API makes no ordering promise.

If sorted order is required, documentation should state the fields and tie-breaking rules for equal keys. If a deep snapshot is required, state which fields are copied and whether element objects are immutable.

## 8. Testing the Contract, Not Incidental Behavior

Tests should verify the published policy. If a collection does not guarantee ordering, do not write assertions comparing against a specifically ordered List.

### Unordered Collections

For example with HashSet, verify membership and size:

~~~java
Set<String> actual = new HashSet<>();
actual.add("An");
actual.add("Bình");
actual.add("Chi");

assertEquals(3, actual.size());
assertEquals(
    Set.of("An", "Bình", "Chi"),
    actual
);
~~~

Set.of() requires Java 9 or later. In Java 8, you can build expected using a HashSet and compare the two Sets. Do not assert that the first element is always An or the last element is always Chi.

### Order-Guaranteeing APIs

If the API guarantees insertion order, test the concrete order:

~~~java
LinkedHashSet<String> actual = new LinkedHashSet<>();
actual.add("An");
actual.add("Bình");
actual.add("Chi");

assertEquals(
    List.of("An", "Bình", "Chi"),
    new ArrayList<>(actual)
);
~~~

If the API guarantees sorted order, test against the published Comparator, including cases where two elements share the primary key.

### Distinguishing Views and Snapshots

~~~java
List<String> source = new ArrayList<>();
source.add("A");

List<String> view =
    Collections.unmodifiableList(source);
List<String> snapshot =
    Collections.unmodifiableList(new ArrayList<>(source));

source.add("B");

assertEquals(List.of("A", "B"), view);
assertEquals(List.of("A"), snapshot);
assertThrows(
    UnsupportedOperationException.class,
    () -> view.add("C")
);
~~~

This test shows that views and snapshots have different semantics even though neither allows mutation through the returned result.

### Testing Snapshot Iterators

With CopyOnWriteArrayList, create an iterator before adding elements, then verify the old iterator reads the old snapshot while a new iterator reads the new state. Also verify that remove() on the snapshot iterator throws UnsupportedOperationException.

With ConcurrentHashMap, test documented guarantees, such as the iterator continuing to operate while the map is updated. Do not require a specific update to appear in a running iterator when the contract is only weakly consistent.

### Testing Fail-Fast

With ArrayList, you can test structural modification after creating an iterator to verify the implementation typically detects it with ConcurrentModificationException. However, do not write production logic that depends on the exception always being thrown. The fail-fast mechanism is a bug-detection aid, not a synchronization guarantee.

## 9. Design Bugs to Catch During Review

- Returning a List built from a HashSet and describing it as insertion-ordered.
- Documenting a snapshot while code only calls Collections.unmodifiableList(source).
- Documenting immutability while only copying the list, leaving internal elements mutable when the API requires a value snapshot.
- Using ConcurrentModificationException as a cross-thread synchronization signal.
- Copying a concurrent collection and claiming the result corresponds to an atomic point in time without guarantees from the source.
- Using LinkedHashMap in access-order mode while documenting results as insertion-ordered.
- Writing unit tests that depend on HashMap or HashSet order.
- Using a parallel stream with forEach() when processing order is a business requirement.
- Relying on incidental ordering in one JDK version and treating it as a long-term guarantee.

## 10. Checklist for Evaluating Iterator and Collection Contracts

Before publishing an API, verify:

- [ ] Does the collection type guarantee the ordering promised by the API documentation?
- [ ] Is that ordering insertion order, access order, sorted order, or encounter order?
- [ ] If two elements are equal by the primary criterion, does a secondary rule determine order?
- [ ] Is the returned result the original collection, a view, a structural copy, or a value snapshot?
- [ ] Do structural changes to the source after creating an iterator affect traversal?
- [ ] Are element objects mutable and shared between source and snapshot?
- [ ] If multiple threads modify data concurrently, where does the synchronization or atomic snapshot mechanism live?
- [ ] Do tests verify the contract itself and avoid depending on incidental ordering?
- [ ] Does documentation clarify whether the iterator is fail-fast, snapshot, or weakly consistent when relevant?

A good API promises only what the collection and iterator actually guarantee. When stronger ordering or snapshot guarantees are needed, build them intentionally via a structure, Comparator, copy, or synchronization protocol. Clearly distinguishing ordering, views, and snapshots helps callers use iterators properly and allows implementations to evolve without breaking public commitments.
