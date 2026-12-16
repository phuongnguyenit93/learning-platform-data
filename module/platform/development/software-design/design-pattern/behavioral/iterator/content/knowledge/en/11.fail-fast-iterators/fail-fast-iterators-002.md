# Fail-Fast Is Best-Effort Error Detection

*Chapter: Fail-Fast Iterators and Structural Modification Detection*

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR** module, the Iterator pattern allows client code to sequentially traverse elements without knowing the internal storage structure. Many iterators in the Java Collections Framework have a *fail-fast* mechanism: they attempt to detect when a collection is structurally modified outside the operations permitted by the iterator and may throw `ConcurrentModificationException`.

Fail-fast helps detect programming bugs early during traversal. However, it is only a *best-effort* detection mechanism. Java does not guarantee that every invalid modification will be detected, so programs must not rely on this exception to ensure correctness, thread synchronization, or concurrency control.

## 1. What Problem Does Fail-Fast Solve?

An iterator typically stores state to determine the next element. That state can be an array index, a reference to the next node, or a position within a data structure. If elements are added to or removed from the collection directly while the iterator is active, the traversal state may no longer match the current structure.

For example, suppose an `ArrayList` has three elements. The iterator has read the first element and is preparing to read the next. If client code calls `list.add(...)` directly, the list size and structural state change while the iterator still holds old state. A fail-fast iterator can detect this inconsistency and throw `ConcurrentModificationException` instead of continuing traversal under false assumptions.

Fail-fast serves three practical purposes:

- Signal early that the collection was modified in a way incompatible with the current traversal.
- Help developers locate where the collection is being updated improperly inside a loop.
- Reduce the risk of an algorithm continuing with unreliable traversal state.

Fail-fast does not automatically repair the collection, restore the iterator, or resolve data contention between threads. When the exception occurs, you must review how read and write operations are organized.

## 2. When Can Structural Changes Cause an Iterator to Fail-Fast?

For common collections such as `ArrayList`, `HashSet`, and `HashMap`, iterators typically detect structural modifications performed outside the iterator after the iterator was created.

Common structural modifications include:

- Adding an element to a list or set.
- Removing an element from a list or set.
- Adding a new mapping or removing a mapping in a map.
- Changing link structures or traversal order that the implementation considers a structural modification.

Not every value change is a structural modification. For example, `ArrayList.set(index, value)` replaces a value at an existing position without changing the list size. `HashMap.put(existingKey, newValue)` replaces the value of an existing key without adding or removing a mapping. Those operations do not normally cause an iterator to fail-fast solely because they are executed.

| Operation | Typically a structural change? | Notes |
|---|---|---|
| `ArrayList.add(value)` | Yes | Adds a new element |
| `ArrayList.remove(index)` | Yes | Removes element and shifts subsequent positions |
| `ArrayList.set(index, value)` | No | Replaces value at an existing position |
| `HashMap.put(newKey, value)` | Yes | Adds a new mapping |
| `HashMap.put(existingKey, newValue)` | No | Replaces value of an existing mapping |
| `HashMap.remove(key)` | Yes | Removes a mapping |
| Modifying a regular field of an object in a `List` | No | Does not alter the list structure |

These are typical examples, not rules applicable to every collection class. The contract of the specific collection is the decisive reference. An implementation with special ordering might treat an operation that looks read-only as changing the traversal order.

## 3. Fail-Fast Example with ArrayList

The following code modifies the list directly while an iterator is traversing it:

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi")
);

Iterator<String> cursor = names.iterator();
while (cursor.hasNext()) {
    String name = cursor.next();
    if (name.equals("Binh")) {
        names.add("Dung"); // structural change outside the iterator
    }
}
```

With the standard JDK `ArrayList` implementation, the next call to `next()` detects that the collection has been structurally modified and throws `ConcurrentModificationException`. This example illustrates the fail-fast mechanism of that implementation. This exception must not be treated as a guaranteed outcome for every `List` or every modification scenario.

A `for-each` loop can encounter the same issue because it uses an iterator underneath:

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi")
);

for (String name : names) {
    if (name.equals("Binh")) {
        names.add("Dung");
    }
}
```

Do not conclude that `for-each` can automatically manage all list modifications. When you need to remove or add elements during traversal, choose an API with an explicit modification contract.

## 4. Why the Exception Name Does Not Mean Multi-Threaded Only

`ConcurrentModificationException` can occur in a single-threaded program. The word "concurrent" in the exception name refers to the collection being modified while a traversal is in progress, not necessarily two CPU threads running simultaneously.

Single-threaded example:

```java
List<Integer> values = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4)
);

Iterator<Integer> cursor = values.iterator();
while (cursor.hasNext()) {
    Integer value = cursor.next();
    if (value == 2) {
        values.remove(value); // direct collection modification
    }
}
```

Both the iterator and client code exist on a single thread, yet the client code structurally modified the list outside the iterator. `ArrayList`'s fail-fast iterator can detect that modification.

Conversely, concurrent access by multiple threads does not guarantee `ConcurrentModificationException` will be thrown. The exception might not appear, appear late, or go undetected in certain situations. Therefore, do not use this exception to detect how many threads are active.

## 5. What Does Best-Effort Mean?

Java documentation describes fail-fast behavior as best-effort. A collection may use a modification-detection mechanism to throw an exception, but it does not commit to detecting every unauthorized structural modification under all conditions.

This is especially important when multiple threads are involved. If one thread modifies a collection while another traverses it without proper synchronization, the program can suffer a data race. Reads and writes are not guaranteed to observe state in the intended order. The fail-fast mechanism is not a memory barrier, does not lock the collection, and does not establish a happens-before relationship.

Understand these three points accurately:

1. **May throw an exception:** when an iterator detects an external structural modification, it may throw `ConcurrentModificationException`.
2. **Detection is not guaranteed:** there is no commitment that every unauthorized change will be detected.
3. **Thread safety is not guaranteed:** even if the iterator does not throw an exception, the program can still have concurrency bugs or inconsistent data.

Thus, fail-fast is a diagnostic tool for programming errors, not a synchronization mechanism or part of business logic.

## 6. Why You Should Not Catch the Exception to Continue the Loop

A common anti-pattern is catching `ConcurrentModificationException` and continuing to use the old iterator:

```java
try {
    while (cursor.hasNext()) {
        process(cursor.next());
    }
} catch (ConcurrentModificationException ex) {
    // Do not continue using the old cursor here.
}
```

Once the exception occurs, traversal state is no longer reliable under the contract client code depends on. An iterator provides no general operation to re-synchronize or restore its position. Catching the exception and continuing can skip elements, process duplicates, or produce undefined results relative to application expectations.

If the application needs to process new data, end the current traversal and create a new traversal under the chosen consistency policy. If the collection must be updated during traversal, use the iterator's modification methods or organize updates into a separate phase.

## 7. Safely Modifying a Collection Through Iterator

If the goal is to remove elements during traversal, use `Iterator.remove()` when the collection supports it:

```java
List<String> jobs = new ArrayList<>(
    Arrays.asList("done", "running", "done", "queued")
);

Iterator<String> cursor = jobs.iterator();
while (cursor.hasNext()) {
    String job = cursor.next();
    if (job.equals("done")) {
        cursor.remove();
    }
}

System.out.println(jobs); // [running, queued]
```

The iterator manages state after removal and updates the information needed to continue. `remove()` only removes the element most recently returned by `next()`. Calling it before `next()` or calling it twice consecutively without a new `next()` throws `IllegalStateException`.

If you need to replace the element just read, use `ListIterator.set(value)` when the list supports it:

```java
List<String> stages = new ArrayList<>(
    Arrays.asList("draft", "review", "publish")
);

ListIterator<String> cursor = stages.listIterator();
while (cursor.hasNext()) {
    String stage = cursor.next();
    if (stage.equals("review")) {
        cursor.set("approval");
    }
}
```

`set()` replaces the value of the most recently returned element without adding or removing elements. `ListIterator.add(value)` can insert an element at the cursor position. These operations are defined by `ListIterator`; they can still throw `UnsupportedOperationException` if the list does not support modification.

## 8. Using removeIf or Creating a New Result Collection

If you only need to remove elements matching a condition, `Collection.removeIf(predicate)` usually expresses intent more clearly than manually modifying the list in a loop:

```java
List<String> jobs = new ArrayList<>(
    Arrays.asList("done", "running", "done", "queued")
);

jobs.removeIf(job -> job.equals("done"));
System.out.println(jobs); // [running, queued]
```

`removeIf` is designed to remove elements matching a predicate according to the collection's contract. If the collection does not support removal, the method may throw `UnsupportedOperationException`.

Another option is keeping the source collection unchanged during traversal and building a result list:

```java
List<String> source = Arrays.asList("done", "running", "queued");
List<String> remaining = new ArrayList<>();

for (String job : source) {
    if (!job.equals("done")) {
        remaining.add(job);
    }
}
```

This approach is useful when original data must be preserved or when the transformation is more complex than simple removal. Consider memory cost and the fact that elements are references to potentially mutable objects.

## 9. Detection Mechanism in Implementations

Many JDK collections implement fail-fast using a structural modification counter, commonly called `modCount`. The iterator stores an expected value when created. When the iterator performs an operation that checks for modifications, it compares the expected value with the current counter. If they differ, the implementation throws `ConcurrentModificationException`.

Conceptual model:

```text
Create iterator:
    expectedModCount = collection.modCount

Each checked iterator operation:
    if expectedModCount != collection.modCount:
        throw ConcurrentModificationException

After the iterator performs a valid self-removal:
    expectedModCount = collection.modCount
```

This is a common explanatory model, not pseudocode for the `Iterator` contract and not mandatory for every collection. `modCount` is an internal implementation detail; clients must not access or depend on this value.

An iterator might only check in certain operations such as `next()` or `remove()`. Therefore, do not assume every call to `hasNext()` checks for structural modifications. Exact detection timing depends on the implementation.

## 10. How Fail-Fast Differs from Concurrent Collection Iterators

Some concurrent collections do not use a fail-fast policy like `ArrayList` or `HashMap`. They provide iterators with different contracts to allow a certain level of concurrent updates.

| Iterator type | Behavior when collection changes | Examples |
|---|---|---|
| Fail-fast | May throw `ConcurrentModificationException` when an external structural change is detected | `ArrayList`, `HashMap` |
| Weakly consistent | Continues traversing while collection changes; may observe some updates | `ConcurrentHashMap`, `ConcurrentSkipListSet` |
| Snapshot | Traverses state at iterator creation time; does not reflect subsequent updates | `CopyOnWriteArrayList`, `CopyOnWriteArraySet` |

A weakly consistent iterator does not represent an atomic snapshot and does not necessarily see every new update. A snapshot iterator preserves stable traversal state, but writes to a copy-on-write collection can incur copying overhead. Choose a collection based on consistency requirements, read/write frequency, and performance.

## 11. Testing and Interpreting Results

You can write a test example to observe fail-fast behavior for a specific implementation, such as `ArrayList` in the active JDK:

```java
List<Integer> values = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4)
);
Iterator<Integer> cursor = values.iterator();

assertEquals(Integer.valueOf(1), cursor.next());
values.add(5);

assertThrows(ConcurrentModificationException.class, cursor::next);
```

This tests the behavior of the running `ArrayList` implementation. Do not use it to assert that every `Iterator` must throw an exception after a structural change. Also do not use this check as an application control-flow mechanism.

Other important tests should verify supported modification paths:

```java
List<String> values = new ArrayList<>(
    Arrays.asList("remove", "keep")
);
Iterator<String> cursor = values.iterator();

assertEquals("remove", cursor.next());
cursor.remove();
assertEquals("keep", cursor.next());
assertEquals(List.of("keep"), values);
```

When testing a general API accepting `Collection`, do not require all implementations to share the same fail-fast behavior. Verify the contract required by the API: elements are processed properly, modifications go through supported paths, and the collection has a clearly documented consistency policy.

## 12. Edge Cases to Consider

| Case | What to verify |
|---|---|
| Element added to collection outside iterator | Fail-fast iterator may detect on a later operation; do not rely on guaranteed throwing |
| Element removed from collection outside iterator | Traversal state may no longer be valid; behavior depends on implementation |
| Existing element value replaced | Do not assume it is a structural change by default; check collection contract |
| Removal via `Iterator.remove()` | Iterator continues with updated state if supported |
| Calling `remove()` before `next()` | Throws `IllegalStateException` per removal-supporting iterator contract |
| Unmodifiable collection | Modification operations throw `UnsupportedOperationException` |
| Single thread modifies collection during traversal | `ConcurrentModificationException` can still occur |
| Multiple threads reading and writing unsynchronized | Fail-fast cannot be used to guarantee thread safety |
| Weakly consistent iterator | Do not assume traversal is a complete point-in-time snapshot |
| Snapshot iterator | Do not expect current traversal to see updates made after iterator creation |

## Conclusion

Fail-fast is a best-effort detection mechanism that reports certain external structural changes early. `ConcurrentModificationException` can appear in single-threaded programs, is not guaranteed to appear in all situations, and proves neither the presence nor absence of concurrency bugs. When needing to modify a collection during traversal, use iterator-supported operations like `Iterator.remove()` or an appropriate `ListIterator`; when needing concurrent updates, choose synchronization or a collection with a concurrent contract. Treat fail-fast as a debugging signal, not a data-protection mechanism.
