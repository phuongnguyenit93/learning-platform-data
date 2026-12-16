# Iterating over a Set According to Each Collection Type's Ordering Guarantees

*Chapter: Using Iterator with the Java Collections Framework*

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR** module, the Iterator pattern enables sequential traversal of elements without client code needing to know the internal storage structure. In the Java Collections Framework, `Set<E>` represents a collection containing no duplicate elements as defined by the set implementation. However, `Set` itself does not guarantee any general traversal order. The observed order depends on the implementing class and its contract.

This lesson explains how to choose and use an `Iterator` to traverse a `Set`, distinguishing among no guaranteed order, insertion order, sorted order, and enum declaration order. You will also learn how to test contracts properly, handle modifications during traversal, and recognize concurrent collections that have their own iterator policies.

The code snippets are standalone examples with `import` statements omitted to focus on traversal; test examples use JUnit's `assertEquals`.

## 1. The Set Contract and Traversal Order

The `Set<E>` interface extends `Collection<E>`. It mandates element uniqueness, but `Set` itself does not specify the iteration order over elements. Therefore, you cannot infer the traversal order from the declared variable type:

```java
Set<String> names = ...;
```

To know the order, you must know which concrete class the object is instantiated from and what that class's documentation guarantees. For example:

- `HashSet` makes no guarantee about traversal order.
- `LinkedHashSet` iterates in linked order, which by default is insertion order.
- `TreeSet` iterates in natural order or according to the configured `Comparator`.
- `EnumSet` iterates in the declaration order of the enum constants.

This difference matters when displaying data, generating reports, processing by priority, or writing tests. If an algorithm requires a specific order, choose a set type with the appropriate guarantee or explicitly sort the data before processing.

## 2. Traversing a Set with Iterator

`Set` inherits the `iterator()` method from `Iterable`. An iterator provides basic operations:

- `hasNext()` indicates whether more elements remain to be read.
- `next()` returns the next element and advances the traversal state.
- `remove()` removes the last element returned by `next()` if the iterator supports this operation.

Example of traversing a set using an iterator:

```java
Set<String> tags = new LinkedHashSet<>();
tags.add("java");
tags.add("iterator");
tags.add("collections");

Iterator<String> cursor = tags.iterator();
while (cursor.hasNext()) {
    String tag = cursor.next();
    System.out.println(tag);
}
```

The `for-each` loop also uses an iterator under the hood:

```java
for (String tag : tags) {
    System.out.println(tag);
}
```

Both approaches iterate in the order provided by `tags`. `Iterator` does not sort elements on its own; it simply exposes elements one by one in the order of that specific iterator.

A method accepting `Set` can handle many set types, but if the method requires a specific order, the parameter type `Set` does not express enough of the contract. In that case, accept `SortedSet`/`NavigableSet`, accept a collection with a well-defined order, or require the caller to pass a `Comparator` or a sorted list.

## 3. HashSet: Do Not Rely on Observed Order

`HashSet<E>` stores elements based on hash codes and equality comparisons. This class is optimized for fast average-case operations such as adding, finding, and removing elements given proper hash code distribution. In exchange, it guarantees no traversal order.

```java
Set<String> codes = new HashSet<>();
codes.add("B2");
codes.add("A1");
codes.add("C3");

for (String code : codes) {
    System.out.println(code);
}
```

The code above is valid, but the program must not assume the output will always be `B2`, `A1`, `C3`, or any specific order. The order can change when elements change, when the hash table resizes, or when the implementation changes. Even if one run appears stable, that is not an API guarantee.

Use `HashSet` when order does not matter and you need a deduplicated set. If you need to print in alphabetical order, you can create a `TreeSet` or copy into a list and sort it:

```java
List<String> sortedCodes = new ArrayList<>(codes);
Collections.sort(sortedCodes);

for (String code : sortedCodes) {
    System.out.println(code);
}
```

In this case, the sorted list provides an explicit order. Sorting it does not change the iterator order of `codes`.

## 4. LinkedHashSet: Preserving Insertion Order

`LinkedHashSet<E>` combines the uniqueness of `Set` with linked ordering. Under typical usage, the iterator returns elements in the order in which they were successfully added to the set.

```java
Set<String> steps = new LinkedHashSet<>();
steps.add("create");
steps.add("review");
steps.add("approve");
steps.add("review"); // element already exists, no new element created

for (String step : steps) {
    System.out.println(step);
}
// create, review, approve
```

Adding `review` a second time does not create a duplicate and does not change the element's existing position. If an element is removed and then re-added, the new insertion places it at the end of the insertion order:

```java
steps.remove("review");
steps.add("review");
// Current order: create, approve, review
```

`LinkedHashSet` is suitable when you need deduplication while preserving input order, such as removing duplicate keywords in a file while keeping their first occurrence. It also makes testing insertion-ordered output straightforward.

Since Java 21, `LinkedHashSet` also participates in the `SequencedSet` hierarchy, providing operations for sets with an encounter order, including reversed-view access and operations to add at both ends. If your project uses this API, state the required Java version explicitly; the basic examples in this lesson stick to traditional `Set` and `LinkedHashSet`.

## 5. TreeSet: Iterating in Sorted Order

`TreeSet<E>` implements `NavigableSet<E>`. Its standard iterator traverses elements in ascending order based on natural ordering (`Comparable`) or a `Comparator` provided when creating the set.

```java
NavigableSet<String> priorities = new TreeSet<>();
priorities.add("medium");
priorities.add("low");
priorities.add("high");

for (String priority : priorities) {
    System.out.println(priority);
}
// high, low, medium (lexicographical order)
```

You can pass a comparator to define domain-specific ordering:

```java
Comparator<String> byLengthThenAlphabetically =
    Comparator.comparingInt(String::length)
              .thenComparing(Comparator.naturalOrder());

Set<String> labels = new TreeSet<>(byLengthThenAlphabetically);
labels.add("pear");
labels.add("fig");
labels.add("plum");
labels.add("apple");

System.out.println(labels); // [fig, pear, plum, apple]
```

The comparator first compares string length, then compares lexicographically to break ties among strings of equal length. Thus, traversal order reflects the defined rule.

### 5.1. Comparator Determines Both Order and Uniqueness

In `TreeSet`, two elements are considered at the same sort position when the comparator returns `0` (or when natural ordering deems them equivalent). In that case, the second element is not added to the set, even if `equals()` between the two objects returns `false`.

For example, a case-insensitive comparator:

```java
Set<String> words = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
words.add("Java");
boolean addedAgain = words.add("JAVA");

System.out.println(addedAgain); // false
System.out.println(words);      // contains only one element
```

This is intentional `TreeSet` behavior, but a comparator should be consistent with `equals()` so the set fully adheres to the general `Set` contract. If the comparator considers two distinct objects equal while `equals()` does not, set operations can produce surprises when combined with other `Set` implementations.

`TreeSet` also supports operations such as `first()`, `last()`, `lower()`, `higher()`, `headSet()`, and `tailSet()`. Use `descendingIterator()` or `descendingSet()` when descending order is needed:

```java
Iterator<String> descending = priorities.descendingIterator();

while (descending.hasNext()) {
    System.out.println(descending.next());
}
```

Declaring the variable as `NavigableSet<String>` clearly expresses that the client needs the navigation operations of an ordered set.

```java
NavigableSet<Integer> scores = new TreeSet<>();
scores.add(72);
scores.add(95);
scores.add(81);

Iterator<Integer> descendingScores = scores.descendingIterator();
while (descendingScores.hasNext()) {
    System.out.println(descendingScores.next());
}
// 95, 81, 72
```

## 6. EnumSet: Enum Declaration Order

`EnumSet<E extends Enum<E>>` is a specialized set for a single enum type. Its iterator traverses constants in the order they are declared in the enum, not the order in which they were added.

```java
enum Permission {
    READ,
    WRITE,
    EXECUTE,
    ADMIN
}

Set<Permission> permissions = EnumSet.noneOf(Permission.class);
permissions.add(Permission.ADMIN);
permissions.add(Permission.READ);
permissions.add(Permission.EXECUTE);

for (Permission permission : permissions) {
    System.out.println(permission);
}
// READ, EXECUTE, ADMIN
```

Here the order follows the declaration `READ`, `WRITE`, `EXECUTE`, `ADMIN`, retaining only the values present in the set. `EnumSet` is useful for representing flags or permission groups with a finite number of values known at compile time.

## 7. Other Sets and Iterator Policies

Beyond the common classes above, several sets have notable traversal policies:

| Set type | Iterator order | Notable characteristics |
|---|---|---|
| `Set.of(...)`, `Set.copyOf(...)` | Not guaranteed | Unmodifiable set; do not rely on display order |
| `Collections.unmodifiableSet(source)` | Follows `source`'s iterator | An unmodifiable view; valid changes in the source may be reflected |
| `ConcurrentSkipListSet` | Sorted order | Weakly consistent iterator under concurrent updates |
| `CopyOnWriteArraySet` | Insertion order | Snapshot iterator; does not reflect updates made after iterator creation |
| `Collections.synchronizedSet(source)` | Follows `source`'s order | Must manually synchronize on the wrapped set during iteration |

`Set.of` and `Set.copyOf` were added in Java 9. They do not allow adding, removing, or replacing elements. The API documentation makes no guarantee on traversal order; observed order may vary across runs. If order matters, copy into a set type with the appropriate ordering contract.

`Collections.unmodifiableSet` only creates a view that prevents modification through the view. It does not create an independent copy. If `source` is a `LinkedHashSet`, the view's iterator still follows the `LinkedHashSet` order; if the source is validly modified, the view may reflect those changes.

`ConcurrentSkipListSet` maintains sorted order and provides a weakly consistent iterator. The iterator can continue traversing while another thread updates the set; it does not represent an atomic snapshot of the entire state at a single point in time.

`CopyOnWriteArraySet` is based on copy-on-write. Its iterator traverses a snapshot taken at iterator creation time, in insertion order. Subsequent changes do not appear in an ongoing traversal. This approach works well for read-heavy, write-light workloads, though writes incur array-copy overhead.

With `Collections.synchronizedSet`, individual method calls are synchronized, but iterating with an iterator must be guarded by a `synchronized` block on the wrapped set:

```java
Set<String> synchronizedTags =
    Collections.synchronizedSet(new HashSet<>());

synchronizedTags.add("java");
synchronizedTags.add("collections");

synchronized (synchronizedTags) {
    Iterator<String> cursor = synchronizedTags.iterator();
    while (cursor.hasNext()) {
        System.out.println(cursor.next());
    }
}
```

The synchronized block must span the entire traversal. Releasing the lock partway allows another thread to modify the set while the iterator is in use.

## 8. Modifying a Set During Traversal

For standard collections such as `HashSet`, `LinkedHashSet`, and `TreeSet`, iterators are generally fail-fast. If the set structure is modified outside the operations permitted by the iterator during traversal, the iterator may throw `ConcurrentModificationException`.

Do not remove directly using `set.remove(value)` inside a loop using an iterator. Use `Iterator.remove()` if the set type supports it:

```java
Set<String> states = new LinkedHashSet<>(
    Arrays.asList("done", "pending", "done", "failed")
);

Iterator<String> cursor = states.iterator();
while (cursor.hasNext()) {
    String state = cursor.next();
    if (state.equals("done")) {
        cursor.remove();
    }
}

System.out.println(states); // [pending, failed]
```

`Iterator.remove()` is an optional operation. If an iterator does not support it, it throws `UnsupportedOperationException`. Not every `Set` permits modification; for example, `Set.of` is unmodifiable and `CopyOnWriteArraySet`'s iterator does not allow removal.

Fail-fast is only a best-effort bug-detection mechanism. It is not a thread-safety guarantee. When concurrent updates are required, choose an appropriate concurrent collection and understand its iterator policy; do not rely on `ConcurrentModificationException` to coordinate threads.

## 9. Testing Traversal Order Properly

Tests should reflect the exact contract of the set type:

- For `LinkedHashSet`, you can assert that the traversed list matches insertion order.
- For `TreeSet`, you can assert the sorted order according to the comparator.
- For `EnumSet`, you can assert enum declaration order.
- For `HashSet`, do not assert a specific sequence order. Assert membership, size, or set equality.
- For `Set.of` and `Set.copyOf`, do not write tests that depend on iterator order.
- For snapshot or weakly consistent iterators, test according to their respective update policies rather than assuming identical behavior.

Example of testing an ordered set:

```java
Set<String> expectedOrder = new LinkedHashSet<>(
    Arrays.asList("first", "second", "third")
);

List<String> actualOrder = new ArrayList<>();
Iterator<String> cursor = expectedOrder.iterator();
while (cursor.hasNext()) {
    actualOrder.add(cursor.next());
}

assertEquals(
    Arrays.asList("first", "second", "third"),
    actualOrder
);
```

For a `HashSet`, tests should assert contents in an order-independent manner:

```java
Set<String> actual = new HashSet<>(Arrays.asList("red", "green", "blue"));
Set<String> expected = new HashSet<>(Arrays.asList("blue", "red", "green"));

assertEquals(expected, actual);
```

By the `Set.equals` contract, two sets are equal when they contain the same elements, regardless of iteration order. Conversely, `List.equals` is order-sensitive. Therefore, when you need to test order, convert the traversal result into a `List` and compare it against the expected list.

## 10. Choosing a Set Based on Problem Requirements

| Requirement | Commonly suitable choice |
|---|---|
| Only need deduplication, order does not matter | `HashSet` |
| Preserve element insertion order | `LinkedHashSet` |
| Iterate in natural order or custom rule | `TreeSet` |
| Store a group of values from an enum | `EnumSet` |
| Sorted iteration while multiple threads update | `ConcurrentSkipListSet` |
| Frequent stable reads, infrequent updates | `CopyOnWriteArraySet` |

Before choosing, clarify:

1. Does traversal order affect business results or the UI?
2. If so, does the required order need to be insertion order, sorted order, or enum declaration order?
3. Does the set need to be modified during traversal or from multiple threads?
4. Does the iterator need to allow element removal?
5. Are any tests relying on an order that the API does not guarantee?

`Set` guarantees uniqueness; the implementation class determines the order and traversal policy. When client code calls `iterator()`, it receives the exact order advertised by that set. Choosing the right `Set` type and writing tests against its contract keeps programs stable, readable, and free from unintended reliance on implementation details.
