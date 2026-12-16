# Distinguishing Structural Modifications from Element Value Updates

*Chapter: Collection Mutation During Iteration*

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR** module, the Iterator pattern allows client code to traverse elements sequentially without knowing the internal storage structure. When a collection changes while an iterator is active, it is important to determine whether that change alters the traversal structure or merely updates the value of an existing element.

These two kinds of changes can lead to very different behaviors. Adding or removing elements is typically a structural modification and can cause the iterator to fail-fast. Replacing a value at an existing position usually does not change the structure of a list. However, the exact rules depend on the collection's contract and implementation; one should not infer behavior solely from whether a call is named `set`, `put`, or `remove`.

The code snippets are standalone examples with `import` statements omitted; the test snippets use JUnit assertions. `List.of(...)` requires Java 9 or later.

## 1. Structural modifications and value updates

A **structural modification** alters the structure that the iterator is traversing—for example, adding or removing elements, changing the number of elements, or changing how elements are linked and ordered in the collection. With standard Java collections, iterators often detect certain structural modifications made outside the iterator and may throw `ConcurrentModificationException`.

A **non-structural value update** changes the data associated with an existing position or mapping without altering the collection's structure. Common examples include replacing an element at an index in an `ArrayList` with `set(index, value)`, changing the value of an existing key in a `HashMap`, or modifying a field of an object stored in a list.

| Operation | Typical change | Implication for standard iterators |
|---|---|---|
| `ArrayList.add(value)` | Adds a new position/element | Structural modification; a fail-fast iterator may detect it |
| `ArrayList.remove(index)` | Removes an element and shifts subsequent positions | Structural modification |
| `ArrayList.set(index, value)` | Replaces the value at an existing position | Does not change the size or structure of the list |
| `HashMap.put(existingKey, newValue)` | Replaces the value of an existing mapping | Does not add or remove a mapping |
| `HashMap.put(newKey, value)` | Adds a new mapping | Structural modification |
| `HashMap.remove(key)` | Removes a mapping | Structural modification |
| Modifying a regular field of an object in a `List` | Changes the object's state | Does not change the list's structure |

The descriptions in the table reflect typical behavior for the stated collections. Another collection class may define its own behavior. Read the API contract of the specific class, especially when using collections with special ordering or concurrent collections.

## 2. Why does the iterator care about structure?

An iterator typically stores state to know where the next element is located. That state may be an index, a reference to the next node, or a position in a data structure. If elements are added to or removed from the collection outside the iterator, the next position stored by the iterator may no longer be valid or may no longer represent the original traversal.

For example, a linked list iterator might hold a reference to the next node. If an element is removed directly through the collection, links may change without the iterator being notified. With an array-based list, adding or removing elements can shift positions. The fail-fast mechanism is how some iterators detect suspicious usage instead of silently continuing with potentially incorrect state.

```mermaid
flowchart TD
    A["Collection being traversed"] --> B{"Type of change?"}
    B -->|"Add / remove / restructure"| C["Structural modification"]
    B -->|"Replace existing value"| D["Non-structural update"]
    C --> E["Fail-fast iterator may detect and throw ConcurrentModificationException"]
    D --> F["Iterator usually continues; new value may be observed"]
    E --> G["Use iterator mutation operations or design a different traversal"]
    F --> H["Determine read timing and collection policy"]
```

Not all iterators are fail-fast. Iterators of concurrent collections may be weakly consistent or snapshot-based. Therefore, the question to ask is: what does the specific collection guarantee when data changes during traversal?

## 3. Updating values in ArrayList

`ArrayList.set(index, value)` replaces the element at an existing position. The number of elements does not change, and other positions are not shifted. Therefore, this is not a structural modification of `ArrayList` and does not cause the iterator to fail-fast solely because of that `set` operation.

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi")
);

Iterator<String> cursor = names.iterator();
System.out.println(cursor.next()); // An

names.set(1, "Binh Nguyen");

while (cursor.hasNext()) {
    System.out.println(cursor.next());
}
// Binh Nguyen
// Chi
```

In this example, the `ArrayList` iterator can continue because the list's size and structure have not changed. When the iterator reads the second position, it sees the new value. This is the behavior of the `ArrayList` iterator; one should not generalize that every collection must reflect updates in the same way.

The timing of the update also matters. If the iterator has already returned the element at a position, changing the value at that position does not make the iterator go back and return the element a second time. The iterator advances according to its current state.

### 3.1. Using ListIterator.set() during traversal

If the goal is to replace the element just read, `ListIterator.set(value)` expresses that operation clearly without needing to access the list by index:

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

System.out.println(stages); // [draft, approval, publish]
```

`set()` replaces the element most recently returned by `next()` or `previous()`. This operation does not add or remove elements, so it does not alter the list's structure. It is only valid after the iterator has returned an element and before that element state is invalidated by `add()` or `remove()`. If the list does not support replacement, the call may throw `UnsupportedOperationException`.

## 4. Updating values in Map

With `HashMap`, changing the value of an existing key does not add or remove a mapping. This is a non-structural update. Conversely, adding a new key or removing a key changes the set of mappings and is considered a structural modification.

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("book", 4);
stock.put("pen", 10);

Iterator<Map.Entry<String, Integer>> cursor =
    stock.entrySet().iterator();

Map.Entry<String, Integer> first = cursor.next();
String firstKey = first.getKey();

stock.put(firstKey, 20); // update value of an existing key

while (cursor.hasNext()) {
    Map.Entry<String, Integer> entry = cursor.next();
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

`HashMap` does not guarantee traversal order, so do not assume the first key is `book` or `pen`. The example uses `first.getKey()` only to obtain a key that is guaranteed to exist and then replaces the value for that same key.

Another approach is using `Map.Entry.setValue()` to replace the value of the current mapping:

```java
for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    if (entry.getKey().equals("pen")) {
        entry.setValue(25);
    }
}
```

For entries provided by `HashMap` during traversal, `setValue()` updates the mapped value without adding or removing keys. Entry behavior may differ for immutable maps or other map implementations; follow the implementation's contract.

If `stock.put("notebook", 3)` is called while the iterator is traversing, a new mapping is added. The fail-fast iterator of `HashMap` may throw `ConcurrentModificationException` on the next iterator operation. Similarly, removing a key directly through the map during traversal can cause the iterator to fail-fast.

## 5. Mutating the state of an object stored in a collection

A collection stores references to objects. Modifying a field of such an object does not automatically add or remove elements from the collection.

```java
final class Task {
    private String title;
    private boolean completed;

    Task(String title) {
        this.title = title;
    }

    String getTitle() {
        return title;
    }

    boolean isCompleted() {
        return completed;
    }

    void complete() {
        completed = true;
    }
}

List<Task> tasks = new ArrayList<>();
tasks.add(new Task("Write tests"));
tasks.add(new Task("Review code"));

Iterator<Task> cursor = tasks.iterator();
while (cursor.hasNext()) {
    Task task = cursor.next();
    task.complete();
}
```

The iterator is still traversing the same references in the list. The `completed` state of each object changes, while the number and order of elements in `tasks` remain unchanged.

This does not mean all object updates are safe when accessed concurrently by multiple threads. A fail-fast iterator only relates to the collection's modification-detection policy; it does not protect an object's fields from data races. If multiple threads read and write the same object, synchronization, appropriate thread-safe fields, or an immutable design is required.

### 5.1. Caution with objects used as Set elements or Map keys

If an object's `equals()` and `hashCode()` depend on mutable fields, modifying those fields while the object is stored in a `HashSet` or used as a key in a `HashMap` can break lookup and deduplication. The object remains in the bucket determined by its old hash code, while subsequent lookups may compute a new hash code.

Example of the design principle:

```java
// Do not mutate fields participating in equals()/hashCode()
// while the object is used as a HashMap key or HashSet element.
```

If those fields must change, remove the object from the set/map first, update its state, and then re-insert it in a separate operation. During traversal, plan updates for after the traversal or use an iterator and API with an appropriate contract; do not re-insert into the same collection while a fail-fast iterator is active.

## 6. Structural modification via iterator vs. via collection

Adding or removing elements can be a structural modification, yet an iterator may provide methods that allow certain modifications to be performed safely during the traversal itself.

With `Iterator`, `remove()` deletes the element most recently returned by `next()` if the implementation supports it:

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

The iterator manages its internal state after deletion and updates the information needed to continue the traversal. Calling `jobs.remove(job)` directly is an operation outside the iterator; with `ArrayList`, it can cause the iterator to fail-fast.

With `ListIterator`, `add()`, `set()`, and `remove()` can be used according to the interface's state rules. `set()` is a non-structural value update; `add()` and `remove()` change the structure but are managed by the iterator. These operations may still throw `UnsupportedOperationException` if the list does not support modification.

## 7. Do not infer guarantees from ConcurrentModificationException

Fail-fast iterators of standard collections like `ArrayList` and `HashMap` typically store an expected value for the structural state. When they detect a structural modification outside the iterator, they may throw `ConcurrentModificationException`.

In many JDK implementations, this mechanism is implemented using a modification counter such as `modCount` and an expected value in the iterator. This is an implementation detail to help understand the mechanism, not an API that programs are allowed to rely on. Java documentation describes fail-fast as best-effort: there is no guarantee that every invalid modification will be detected.

Therefore:

- Do not use the presence or absence of `ConcurrentModificationException` to determine whether a program is thread-safe.
- Do not assume every value change will make an iterator throw an exception.
- Do not assume every operation named `set` is always non-structural in every collection.
- Read the specific class documentation to know which operations are allowed while an iterator is active.

A notable detail is that `LinkedHashMap` can be configured in access-order mode. In that configuration, accessing an entry can move the entry in the linked order. Thus, a `get()` call that appears to only read a value can change the traversal order and is considered a structural modification for this map's iterator. This is why one must examine the specific implementation's policy rather than just the method name.

## 8. Types of iterators when a collection changes

Not all collections use a fail-fast policy. Some concurrent collections have different iterator contracts:

| Policy | Reaction to modifications outside the iterator | Examples |
|---|---|---|
| Fail-fast | May detect structural modifications and throw `ConcurrentModificationException` | `ArrayList`, `HashMap` |
| Weakly consistent | Can continue traversing while the collection is updated; may see some updates | `ConcurrentHashMap`, `ConcurrentSkipListSet` |
| Snapshot | Traverses the state at the time the iterator was created; does not reflect subsequent updates | `CopyOnWriteArrayList`, `CopyOnWriteArraySet` |

Weakly consistent does not mean the iterator will see every new change or represent an atomic snapshot. Snapshot does not mean the collection stops changing; only the current traversal holds its own snapshot. Choose the collection type based on consistency requirements, read/write frequency, and memory cost.

## 9. Decision workflow before updating during traversal

Before modifying data inside a loop, answer these questions in order:

1. **Is there a structural modification?** Adding, removing, or changing links or traversal order can invalidate an iterator's state.
2. **What does the specific collection guarantee?** Check documentation regarding iterators, fail-fast, snapshot, or weakly consistent behavior.
3. **Is there a mutation API on the iterator?** Use `Iterator.remove()` or `ListIterator.add/set/remove()` if the operation is supported.
4. **Only updating an existing value?** For `List`, consider `ListIterator.set()`; for `Map`, update the value of an existing key or use `Map.Entry.setValue()` if the entry supports it.
5. **Are multiple threads accessing concurrently?** Choose synchronization or a concurrent collection with an appropriate contract; fail-fast does not replace synchronization.
6. **Does the element participate in equals/hashCode?** Avoid modifying those fields while the object is stored in a `HashSet` or used as a `HashMap` key.

## 10. Testing the difference between the two kinds of changes

Tests should verify behavior according to the specific collection type. For example, with `ArrayList`, you can verify that replacing a value at an existing position does not break the iterator and that the iterator reads the new value if that position has not yet been traversed:

```java
List<String> values = new ArrayList<>(
    Arrays.asList("one", "two", "three")
);
Iterator<String> cursor = values.iterator();

assertEquals("one", cursor.next());
values.set(1, "TWO");

assertEquals("TWO", cursor.next());
assertEquals("three", cursor.next());
assertFalse(cursor.hasNext());
```

A separate test verifies removal through the iterator:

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

When testing direct structural modifications, you can verify that a specific implementation's fail-fast iterator detects the change under test conditions. However, do not write production logic that depends on this exception for correctness, because fail-fast is best-effort.

## 11. Edge cases to verify

| Case | What to verify |
|---|---|
| Replacing a value at an unvisited position in `ArrayList` | The iterator continues and can read the new value |
| Replacing a value at an already-visited position | The iterator does not automatically go back to read it again |
| Modifying a field of an object in a `List` | The list structure stays intact; object synchronization policy still needs separate consideration |
| Updating the value of an existing key in `HashMap` | Does not add or remove a mapping |
| Adding a new key or removing a key in `HashMap` | Structural modification; a fail-fast iterator may detect it |
| Removing an element via `Iterator.remove()` | The iterator continues according to the updated state |
| Calling `remove()` before `next()` or twice in a row | Throws `IllegalStateException` per the `Iterator` contract |
| Collection does not support modification | Modification operations throw `UnsupportedOperationException` |
| Modifying a field participating in `hashCode()` while in `HashSet` | May break lookup or deduplication |
| Concurrent collection modified during traversal | Behavior follows the published weakly consistent or snapshot policy |

## Conclusion

Structural modifications affect how an iterator advances to the next element; value updates generally preserve the collection's count and structure. For standard collections, replacing an existing value such as with `ArrayList.set()` or updating an existing key's value in `HashMap` typically does not trigger fail-fast behavior, whereas adding or removing elements can do so. Clearly distinguish the two types of changes, use the iterator's modification API when adding or removing during traversal, and always rely on the specific collection's contract.
