# Clearly Specifying Ordering Guarantees, Mutability, and Thread-Safety Limits

The Iterator pattern decouples element traversal from storage structure. Calling code can use the same `hasNext()` and `next()` protocol to walk through a list, set, or custom data structure without directly accessing its internals. However, the `Iterator` interface only describes how to obtain the next element; it does not by itself specify traversal order, mutability permissions, or thread-safety level under concurrent access.

When designing or using a traversal API, clarify three questions:

1. In what order are elements returned, and is that order guaranteed?
2. Does the iterator allow removing or replacing elements? Can the collection change during traversal?
3. What happens if another thread reads or modifies the collection while an iterator is active?

The answers belong to the contract of the concrete collection and iterator. Do not infer them merely from the name `Iterator` or from the fact that the current loop happens to succeed.

## 1. Traversal Order Depends on the Collection

`Iterator` returns elements in the sequence provided by the collection. The `Iterator` interface itself does not require every collection to traverse in insertion order, ascending order, or a stable order across runs.

Some collections have explicit ordering:

| Collection | Typically guaranteed traversal order |
| --- | --- |
| `ArrayList`, `LinkedList` | By element position in the list, from head to tail. |
| `LinkedHashSet` | By insertion order. |
| `TreeSet` | By natural element order or supplied `Comparator`. |
| `LinkedHashMap` | By insertion order by default; can be configured for access order. Views like `keySet()` and `entrySet()` follow the map's order. |
| `TreeMap` | By natural key order or `Comparator`. Map views follow that key order. |

Conversely, `HashSet` and `HashMap` do not promise any traversal order. Observed order can vary with data, hashing, capacity, or implementation version. If results must be deterministic, do not rely on their incidental order.

For example, the following code has a deterministic order because `LinkedHashSet` preserves insertion order:

```java
Set<String> steps = new LinkedHashSet<>();
steps.add("Analysis");
steps.add("Design");
steps.add("Testing");

for (String step : steps) {
    System.out.println(step);
}
// Analysis
// Design
// Testing
```

If you swap `LinkedHashSet` for `HashSet`, the program still traverses the elements, yet loses the ordering guarantee above. When ordering is a business requirement, pick an ordered collection or sort the data by a documented criterion before traversing.

For custom iterators, clearly document the order: insertion order, key order, depth-first, breadth-first, or another rule. If the collection can change, also state whether that order holds or whether the iterator traverses a captured snapshot of the data.

## 2. Mutability: Collection and Iterator Are Two Different Contracts

A collection may permit modification while its iterator still imposes separate limits. Conversely, an iterator may be read-only even though the underlying data is still managed by a component with write access.

### 2.1. Iterator Mutation Operations

`Iterator.remove()` is an optional operation. When supported, it removes the element most recently returned by `next()`. `next()` must be called before `remove()`, and `remove()` must not be called twice in a row for the same element; violating this call-state rule causes `IllegalStateException`. If an iterator does not support removal, the method throws `UnsupportedOperationException`.

```java
List<String> names = new ArrayList<>(
    List.of("An", "Bình", "Chi", "Dũng")
);

Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.length() <= 3) {
        iterator.remove();
    }
}

System.out.println(names); // [Bình, Dũng]
```

Removing through the iterator is the appropriate way to discard elements right during traversal. Calling `names.remove(...)` directly inside a loop using `ArrayList`'s iterator may cause the iterator to detect a structural modification and throw `ConcurrentModificationException`.

`ListIterator` extends list traversal bidirectionally and adds `add()` and `set()`:

- `next()` and `previous()` move the cursor in either direction.
- `remove()` removes the element most recently returned by `next()` or `previous()`.
- `set(value)` replaces the most recently returned element, if supported.
- `add(value)` inserts an element at the cursor position, if supported.

These operations remain governed by the list's policy. A method existing on an interface does not mean every implementation must support every mutation operation.

### 2.2. Modifiable, Fixed-Size, or Immutable Collections

Java has several mutability policies that are easy to confuse:

| How the collection is created | Typical mutability behavior |
| --- | --- |
| `new ArrayList<>(...)` | Allows adding, removing, and replacing elements. |
| `Arrays.asList(array)` | Fixed-size list backed by the array; allows `set()` but forbids adding or removing. |
| `Collections.unmodifiableList(list)` | Read-only view; mutating operations via the view or its iterator are rejected. Changes to the backing list may still be visible through the view. |
| `List.of(...)` | Immutable list; forbids replacing, adding, or removing elements. |

For example, `Arrays.asList()` is not a resizable `ArrayList`:

```java
List<String> fixed = Arrays.asList("red", "green");
fixed.set(0, "yellow");     // Valid
// fixed.add("purple");     // UnsupportedOperationException
// fixed.remove("green");   // UnsupportedOperationException
```

With `Collections.unmodifiableList`, remember this is a view prohibiting writes through that view itself, not an independent copy of the data:

```java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);

source.add("C");
System.out.println(view); // [A, B, C]
```

Therefore, when publishing an API, explicitly state whether the iterator is read-only, supports `remove()`, or supports full `ListIterator` operations. Also distinguish an unmodifiable view from an immutable snapshot: the two behave differently when the source data changes.

## 3. Modifying the Collection During Traversal and Fail-Fast Behavior

Many standard Java collection iterators, such as those of `ArrayList` or `HashMap`, are fail-fast. If the collection is structurally modified outside the iterator during traversal, the iterator usually detects it and throws `ConcurrentModificationException`.

```java
List<String> tasks = new ArrayList<>(List.of("read", "write", "test"));
Iterator<String> it = tasks.iterator();

while (it.hasNext()) {
    String task = it.next();
    if (task.equals("write")) {
        tasks.remove(task); // Direct collection modification
    }
}
```

The snippet above violates safe usage of a fail-fast iterator. The proper fix is calling `it.remove()` if iterator policy allows it, or using an operation designed for filtering such as `removeIf()`:

```java
tasks.removeIf(task -> task.equals("write"));
```

Fail-fast is a best-effort programming-error detector, not an absolute guarantee. Java does not promise that every external change will be caught, and programs should not depend on `ConcurrentModificationException` reliably firing. In particular, fail-fast does not turn `ArrayList` or `HashMap` into thread-safe collections.

Some changes do not structurally modify the collection—for example, replacing a value at an existing index in an `ArrayList` via `set()`. Such updates typically do not trigger structural-change fail-fast checks. Still, whether the observed element reflects the new value depends on timing and how the iterator reads data. Rely on the implementation's contract rather than generalizing from a single test run.

## 4. Iterators and Thread Safety

An iterator is usually a stateful object: it retains the current position in a traversal. Thus, you should not share the same iterator across multiple threads concurrently calling `next()` or `remove()` without proper synchronization. Even when a collection supports multiple threads, that does not automatically make every iterator obtained from it safe to share.

### 4.1. Standard Collections

`ArrayList`, `LinkedList`, `HashSet`, and `HashMap` do not provide built-in synchronization for concurrent reads and writes. If one thread modifies the collection while another traverses it, the program can fail, observe inconsistent data, or throw exceptions. Explicit data ownership, locking, or snapshot mechanisms are required.

### 4.2. Synchronized Wrappers

A collection can be wrapped with `Collections.synchronizedList()` or equivalent wrappers. When traversing, Java documentation requires synchronizing on the wrapper object itself across the entire loop:

```java
List<String> shared = Collections.synchronizedList(
    new ArrayList<>(List.of("A", "B", "C"))
);

synchronized (shared) {
    Iterator<String> it = shared.iterator();
    while (it.hasNext()) {
        System.out.println(it.next());
    }
}
```

The lock must be held for the whole traversal to prevent other threads from modifying the collection through the wrapper during that interval. Synchronizing only when calling `iterator()` and releasing the lock before the loop still exposes the traversal to concurrent writes.

### 4.3. Concurrent Collections

Collections in `java.util.concurrent` define traversal policies designed for concurrent access. Read the exact guarantee each implementation provides:

- `ConcurrentHashMap`'s iterator is *weakly consistent*: it may reflect some changes occurring after iterator creation, does not necessarily reflect all of them, and does not represent a point-in-time snapshot. This iterator is not fail-fast in the way a standard `HashMap` is.
- `CopyOnWriteArrayList`'s iterator traverses a snapshot of the array at the time the iterator was created. Later changes do not appear in that traversal. The iterator does not support `remove()`, `set()`, or `add()`.

`CopyOnWriteArrayList` fits when reads and traversals vastly outnumber writes, because each write typically allocates a new array copy. With frequent writes, copying and memory costs can be large.

Example of a snapshot iterator:

```java
CopyOnWriteArrayList<String> events =
    new CopyOnWriteArrayList<>(List.of("open", "read"));

Iterator<String> snapshot = events.iterator();
events.add("close");

while (snapshot.hasNext()) {
    System.out.println(snapshot.next());
}
// This traversal prints only "open" and "read".
```

An iterator snapshot does not mean every collection operation is free or every element object is immutable. The snapshot here is a structural capture of element references; if an element itself is a mutable object, its internal state can still change.

## 5. Designing an Iterator API with a Clear Contract

When writing a class that implements `Iterable<T>` or returns `Iterator<T>`, document at least the following points in Javadoc or API docs:

- **Ordering:** whether order is guaranteed; if so, whether by insertion order, position, key, or another rule.
- **Stability:** whether modification during traversal is forbidden, detected fail-fast, reflected weakly consistently, or does not affect an existing snapshot.
- **Mutability:** whether the iterator is read-only or supports `remove()`; for `ListIterator`, whether `add()` and `set()` are supported.
- **Thread safety:** whether the iterator can be used concurrently with writes; whether a single iterator can be shared across threads; whether callers must hold a lock.
- **Cost:** full traversal time, per-step cost if significant, and snapshot creation cost if any.

Example of a class storing a playlist and exposing an unmodifiable snapshot:

```java
public final class Playlist implements Iterable<String> {
    private final List<String> tracks;

    public Playlist(List<String> tracks) {
        this.tracks = List.copyOf(tracks);
    }

    @Override
    public Iterator<String> iterator() {
        return tracks.iterator();
    }
}
```

This class keeps a copy of the input list preserving the element order of the passed list. `List.copyOf()` produces an unmodifiable list, so the iterator cannot remove elements. Each call to `iterator()` creates a separate cursor, allowing multiple callers to traverse independently. Because the structural data does not change, multiple threads can traverse using separate iterators; do not share a single advancing iterator across threads. This is a shallow snapshot: if the element type is mutable, internal state of individual objects is not deep-copied.

If the input comes from an unordered source such as `HashSet`, the copy preserves whatever sequence the source yielded at copy time; it does not invent a deterministic business order. If deterministic ordering is needed, accept a `List` with defined ordering or sort using a documented comparator.

## 6. Traversal Performance

With `ArrayList`, the iterator steps through elements in index order and full list traversal cost is linear in element count. With `LinkedList`, using an iterator also steps sequentially in linear total cost. By contrast, looping by index and calling `get(i)` on a `LinkedList` can incur quadratic cost because each indexed lookup must walk nodes.

```java
// Suitable for both ArrayList and LinkedList when sequential traversal suffices
for (String value : values) {
    process(value);
}

// Can cost O(n^2) if values is a LinkedList
for (int i = 0; i < values.size(); i++) {
    process(values.get(i));
}
```

A `for-each` loop over an `Iterable` uses an iterator under the hood. Choose the traversal mechanism according to the operations needed: `Iterator` for sequential traversal and controlled removal; `ListIterator` when bidirectional movement or cursor updates are needed; streams when expressing processing pipelines. Do not select a collection based only on a small benchmark while ignoring ordering and mutability contracts.

## 7. Testing Contracts and Edge Cases

Iterator tests should verify the guarantees the API actually publishes:

1. **Ordering:** verify element sequence for ordered collections; for unordered collections, verify the element set or order-independent business behavior.
2. **Empty and single-element:** `hasNext()` must return `false` on an empty collection; after the last element, `next()` throws `NoSuchElementException`.
3. **Removal:** test `remove()` before `next()`, calling `remove()` twice consecutively, and removing after each `next()`; verify behavior matches the published policy.
4. **Unsupported modification:** verify forbidden operations throw `UnsupportedOperationException` on immutable collections or read-only iterators.
5. **External modification:** if using a fail-fast iterator, you may test detection in implementation-defined cases, without building application correctness on the exception always firing.
6. **Concurrency:** test according to the published consistency model, such as snapshot not seeing post-creation additions or weakly consistent not assuming an absolute snapshot. Avoid tests relying on arbitrary thread timing.

When applying the Iterator pattern, treat ordering, mutability permissions, and thread safety as independent parts of the contract. Stating them clearly lets API consumers know whether traversal output is deterministic, which operations are permitted, and how threads must coordinate. That lets the iterator fulfill its design-pattern role: providing consistent sequential traversal without forcing client code to know internal storage structures.
