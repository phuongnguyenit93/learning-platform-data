# Modifying Through subList(), keySet(), and entrySet() Views

## Learning Objectives

After this lesson, you can:

- Explain why `subList()`, `keySet()`, and `entrySet()` are views backed by the original collection.
- Distinguish modifying through a view or a view's iterator from modifying the original collection directly during traversal.
- Safely remove elements through the iterators of `subList`, `keySet`, and `entrySet`.
- Update map values via `Map.Entry.setValue()` without altering the map's structure.
- Understand the limitations of `subList` when the backing list is modified elsewhere.
- Choose snapshot, fail-fast, or concurrent collections according to requirements and test edge cases.

## What Is a View and Why Does It Matter?

Some Java APIs return an object representing a portion or a perspective of another collection. That object is commonly called a **view**. A view lets clients work with data through a narrower interface without creating an independent collection.

Three important examples:

- `List.subList(fromIndex, toIndex)` returns a view of a range within a list.
- `Map.keySet()` returns a set view of the map's keys.
- `Map.entrySet()` returns a set view of the map's key-value pairs.

These views are typically **backed by** the original collection: changes made through the view are reflected in the original collection, and compatible changes in the original collection can also be seen through the view. Thus, a view is not an independent copy.

This matters during traversal. A view's iterator tracks the state of the underlying data. If a client modifies the original collection directly while the view's iterator is active, the iterator may become invalid or the view's behavior may become undefined. The safe approach is usually to perform mutations through the active iterator or view being traversed, or to take a snapshot before iterating.

```mermaid
flowchart TD
    A[Original collection] --> B[View]
    B --> C[View iterator]
    C --> D[Read elements]
    C --> E[Modify via iterator]
    E --> A
    F[Modify original collection directly] --> G{Iterator/view active?}
    G -->|Yes| H[May invalidate iterator or render view invalid]
    G -->|No| A
```

## Distinguishing Views from Copies

| Way of obtaining data | Relationship to original collection | Consequence when original collection changes |
|---|---|---|
| `list.subList(a, b)` | View with a backing list. | Changes through the view reflect in the list; structural modification of the list outside the view can make the view's semantics undefined. |
| `map.keySet()` | Key set view backed by the map. | Adding/removing mappings in the map reflects in the view and vice versa via supported operations. |
| `map.entrySet()` | Entry set view backed by the map. | Mapping updates reflect in the view; removal via the view's iterator removes the corresponding mapping. |
| `new ArrayList<>(list.subList(a, b))` | Structurally independent copy. | Adding/removing in the original list does not alter the copied list. |
| `new ArrayList<>(map.keySet())` | Copy of key references at copy time. | Subsequent mapping additions/removals do not alter the copied key list. |

A copy is usually only structurally independent. If elements are mutable objects, both the copy and the original collection can still reference those same objects. Copying a list of keys also does not make the key objects themselves immutable.

## Modifying Through subList()

### subList is a view of a contiguous range

For `List<E>`, the call:

```java
List<E> range = list.subList(fromIndex, toIndex);
```

creates a view of the range from `fromIndex` (inclusive) to `toIndex` (exclusive). The indices must satisfy:

\[
0 \leq fromIndex \leq toIndex \leq list.size()
\]

The initial size of the view equals `toIndex - fromIndex`. Adding, removing, or replacing elements through the view affects the corresponding range in the original list.

```java
List<String> names = new ArrayList<>(Arrays.asList(
    "An", "Bình", "Chi", "Dung", "Giang"
));

List<String> middle = names.subList(1, 4);
middle.set(0, "Bình mới");
middle.remove(1);

System.out.println(names);
// [An, Bình mới, Dung, Giang]
```

`middle` is not an independent list. `set` replaces the value at the corresponding position in the original list; `remove` deletes that element from the original list and shifts subsequent indices.

### Removing elements in a range via the view's iterator

If conditional removal is needed, obtain an iterator from `subList` itself and call `Iterator.remove()` after reading the element:

```java
List<String> tasks = new ArrayList<>(Arrays.asList(
    "Draft", "Temporary note", "Review", "Temporary tag", "Publish"
));

List<String> editableRange = tasks.subList(1, 4);
Iterator<String> iterator = editableRange.iterator();

while (iterator.hasNext()) {
    String task = iterator.next();
    if (task.startsWith("Temporary")) {
        iterator.remove();
    }
}

System.out.println(tasks);
// [Draft, Review, Publish]
```

The iterator works on the view, yet the deletion is reflected in the original list. The iterator also updates its own state after removal so it can continue without skipping the next element.

For simple filtering conditions, `removeIf` on the view is often more concise:

```java
tasks.subList(1, tasks.size()).removeIf(task -> task.startsWith("Temporary"));
```

`removeIf` deletes matching elements from the view and therefore from the backing list. Avoid mutating `tasks` directly inside the predicate, as that introduces another modification path while the view is performing traversal.

### Removing an entire range

A concise way to delete a contiguous range is calling `clear()` on the view:

```java
List<String> queue = new ArrayList<>(Arrays.asList(
    "A", "B", "C", "D", "E", "F"
));

queue.subList(2, 5).clear();

System.out.println(queue); // [A, B, F]
```

This deletes the elements at indices 2, 3, and 4 of the original list. It expresses intent more clearly than manually shifting elements in a loop.

### Do not structurally modify the original list outside the view while the view is in use

The `List.subList` contract specifies that the semantics of the view become undefined if the backing list is structurally modified in any way other than through the returned view. Common implementations such as `ArrayList` often detect this and throw `ConcurrentModificationException`, but do not rely on that exception as a universal guarantee.

Example to avoid:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Bình", "Chi", "Dung"));
List<String> range = names.subList(1, 3);
Iterator<String> iterator = range.iterator();

names.add("Giang"); // Structural modification of backing list outside the view.
iterator.next();     // With ArrayList, typically detects and throws ConcurrentModificationException.
```

If you need to modify the original list independently of the view, finish using the view first, create a new view after modifying, or create a copy if a stable sequence is needed:

```java
List<String> snapshot = new ArrayList<>(names.subList(1, 3));
names.add("Giang");

for (String name : snapshot) {
    System.out.println(name);
}
```

The snapshot holds the elements copied at creation time. It no longer reflects subsequent additions or deletions on `names`.

## Modifying Through Map's keySet()

### keySet is a view backed by the Map

`Map<K, V>.keySet()` returns a `Set<K>` containing the existing keys. This set is backed by the map:

- Adding or removing mappings in the map causes the view to reflect the new key set.
- Removing a key through the view removes the corresponding mapping from the map.
- The view does not support adding keys independently because a new key requires an associated value.

Example:

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("Pen", 12);
stock.put("Book", 5);
stock.put("Ruler", 8);

Set<String> keys = stock.keySet();
keys.remove("Ruler");

System.out.println(stock.containsKey("Ruler")); // false
System.out.println(stock.size());                // 2
```

Calling `keys.remove("Ruler")` removes the mapping from `stock`, not just the key name from an independent list.

### Safely removing keys during traversal

While traversing `keySet`, call `remove()` on the view's iterator:

```java
Iterator<String> keyIterator = stock.keySet().iterator();
while (keyIterator.hasNext()) {
    String key = keyIterator.next();
    if (key.startsWith("Old")) {
        keyIterator.remove();
    }
}
```

`keyIterator.remove()` deletes the corresponding mapping from the map and keeps the iterator in a valid state per the iterator contract. With `HashMap`, the iterator is fail-fast with respect to structural modifications outside the iterator; fail-fast is best-effort.

You can use `removeIf` directly on the view if the predicate only reads the key and does not mutate the map through another path:

```java
stock.keySet().removeIf(key -> key.startsWith("Old"));
```

Do not do the following while traversing `keySet`:

```java
for (String key : stock.keySet()) {
    if (key.startsWith("Old")) {
        stock.remove(key); // Modifies map directly outside the iterator.
    }
}
```

This code may throw `ConcurrentModificationException` on fail-fast iterators like `HashMap`. Use `keyIterator.remove()` or `removeIf` so removal goes through the view being traversed.

## Modifying Through Map's entrySet()

### entrySet enables working with both keys and values

`entrySet()` returns a set view of `Map.Entry<K, V>`. Each entry represents a mapping in the map. When you need to inspect both keys and values, this is usually more suitable than `keySet()`.

```java
Map<String, Integer> scores = new HashMap<>();
scores.put("An", 8);
scores.put("Bình", 5);
scores.put("Chi", 9);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

Loop order depends on the map implementation. `HashMap` does not guarantee order; `LinkedHashMap` preserves insertion or access order depending on configuration; `TreeMap` traverses in key order.

### Removing mappings via the entrySet iterator

When you need to remove based on both key and value, use the `entrySet` iterator:

```java
Iterator<Map.Entry<String, Integer>> entryIterator = scores.entrySet().iterator();
while (entryIterator.hasNext()) {
    Map.Entry<String, Integer> entry = entryIterator.next();
    if (entry.getValue() < 6) {
        entryIterator.remove();
    }
}
```

`entryIterator.remove()` deletes the just-returned mapping from the map. After this operation, the iterator can continue traversing according to its contract.

You can use `entrySet().removeIf` for filtering:

```java
scores.entrySet().removeIf(entry -> entry.getValue() < 6);
```

The view removes mappings whose entries match the condition. Avoid calling `scores.remove(...)` or adding new keys to `scores` inside the predicate, because that mutates the backing map through a different path.

### Updating values with Map.Entry.setValue

If you only want to replace the value of the current mapping without adding or removing keys, you can use `Map.Entry.setValue()` if the implementation supports it:

```java
for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    if (entry.getValue() < 10) {
        entry.setValue(entry.getValue() + 1);
    }
}
```

This replaces the value associated with the entry's key. It does not change the number of mappings and normally is not a structural modification of the map. With standard implementations like `HashMap`, updating an existing value via `entry.setValue()` does not make the iterator fail-fast because the structural `modCount` is not incremented.

However, `Map.Entry.setValue()` is an optional operation; implementations that do not support modification may throw `UnsupportedOperationException`. The `Map.Entry` documentation also warns that the behavior of an entry is undefined if the backing map is modified after the entry was returned, except through that entry's own `setValue()`. Therefore, during traversal, prefer updating the current entry with `setValue()` rather than calling `map.put(key, value)` elsewhere.

### How do keySet, values, and entrySet differ?

Map also provides `values()`, a collection view of the values. The three views have these characteristics:

| View | Contents | Effect of removing through view? | Can elements be added through view? |
|---|---|---|---|
| `keySet()` | Unique keys. | Removes the mapping with that key. | No, because an associated value is missing. |
| `values()` | Values; duplicate values may appear multiple times. | `remove(value)` removes one mapping with a matching value; iterator/removeIf can remove each matching mapping. | No, because there is no key to form a mapping. |
| `entrySet()` | Key-value pairs. | Removes the mapping corresponding to the entry. | No, standard views do not support adding mappings via `add`. |

Modification operations may throw `UnsupportedOperationException` if the map or view does not support modification, such as views of `Map.of(...)` or `Collections.unmodifiableMap(...)`.

## Structural modification vs. non-structural modification

To understand why some changes invalidate an iterator, distinguish structural modifications from value updates.

| Collection | Changes typically considered structural | Changes typically non-structural |
|---|---|---|
| `ArrayList` | Adding or removing elements; changing size. | `set(index, value)` replacing a value at an existing position. |
| `HashMap` | Adding a new key or removing a mapping. | Replacing the value of an existing key. |
| `LinkedHashMap` | Adding/removing mappings; in access-order maps, access can change link order. | Replacing an existing value. |

These descriptions apply to common implementations; consult the specific contract when using another implementation. Fail-fast iterators generally check a structural modification counter, not every value change. Therefore, not every modification leads to `ConcurrentModificationException`.

For `Map.Entry`, distinguish updating the currently traversed entry via `setValue()` from modifying the map via an external call. `setValue()` is designed for updating the current entry's value. Mutating the map outside the iterator can invalidate the entry or iterator according to the implementation's contract.

## Snapshots When You Need to Modify the Original Collection Differently

Sometimes a business operation requires traversing a captured set of keys or a list slice while independently mutating the original collection. In that case, create a snapshot first:

```java
Map<String, Integer> counters = new HashMap<>();
counters.put("active", 3);
counters.put("obsolete-a", 0);
counters.put("obsolete-b", 0);

List<String> keysSnapshot = new ArrayList<>(counters.keySet());
for (String key : keysSnapshot) {
    if (key.startsWith("obsolete")) {
        counters.remove(key);
    }
}
```

The `keysSnapshot` iterator traverses an independent list, so removing mappings from `counters` does not alter the structure of the snapshot list. This costs O(n) memory to store the captured keys.

For a list slice:

```java
List<String> rangeSnapshot = new ArrayList<>(names.subList(1, 4));
names.add("New item");
```

`rangeSnapshot` holds the sequence of elements copied at creation time. Choose a snapshot when stability is required; choose a view when intentional changes should reflect in the original collection.

## Synchronized Collections and Concurrent Collections

### Synchronized map

Wrappers like `Collections.synchronizedMap(map)` require synchronizing on the wrapped map throughout the entire view traversal. Simply obtaining an iterator and iterating without holding the lock is insufficient.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> synchronizedMap =
        Collections.synchronizedMap(new HashMap<>());

synchronized (synchronizedMap) {
    for (Map.Entry<String, Integer> entry : synchronizedMap.entrySet()) {
        System.out.println(entry.getKey() + " = " + entry.getValue());
    }
}
```

The `synchronized` block holds the lock on the wrapped map for the entire loop. If the lock is released mid-traversal, another thread could modify the map while the iterator is active. When modifications are needed, perform them within the same synchronized region and obey the view/iterator contract.

### ConcurrentHashMap

`ConcurrentHashMap` provides weakly consistent iterators. Iterators for `keySet()` and `entrySet()` do not throw `ConcurrentModificationException` merely because the map is updated concurrently; the iterator may reflect some updates occurring during traversal. It does not represent a consistent snapshot at a single point in time.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<String, Integer> counts = new ConcurrentHashMap<>();
counts.put("read", 10);
counts.put("write", 4);

for (Map.Entry<String, Integer> entry : counts.entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
    counts.putIfAbsent("export", 1);
}
```

This example demonstrates safe concurrent operations at `ConcurrentHashMap`'s API level; do not assume the loop will always see the newly added `"export"` key. If a snapshot is needed for a consistent computation, create a copy under an appropriate synchronization workflow or use a structure with snapshot semantics.

## Common Mistakes

| Mistake | Why it is problematic | How to handle it |
|---|---|---|
| Treating `subList()` as a copy | Changes through the view modify the original list. | Use `new ArrayList<>(subList)` if a copy is needed. |
| Modifying the original list outside an active `subList` | View semantics become undefined; implementations may fail-fast. | Modify through the view, finish using the view before modifying the original, or create a snapshot. |
| Calling `map.remove(key)` in a `keySet()` loop | Mutates the backing map outside the iterator. | Use `iterator.remove()` or `keySet().removeIf()`. |
| Calling `map.remove(key)` in an `entrySet()` loop | Can invalidate the active iterator. | Use `entryIterator.remove()` or `entrySet().removeIf()`. |
| Adding new keys while traversing `entrySet()` | Constitutes a structural modification of the map. | Collect data to add and insert after the loop, or use a concurrent collection if appropriate. |
| Calling `entry.setValue()` on an unmodifiable view | The operation may not be supported. | Check the map/view type and handle `UnsupportedOperationException`. |
| Using fail-fast as a synchronization mechanism | Does not guarantee detection of all changes and does not block other threads. | Use locks or collections designed for concurrent access. |
| Assuming ConcurrentHashMap iterators are snapshots | May miss or observe updates during traversal. | Accept weak consistency or create an explicit snapshot. |

## Testing Views and Iterators

Tests should verify the bidirectional relationship between a view and its original collection, along with how iterators handle valid mutations.

| Case | Expected outcome |
|---|---|
| `subList.set()` | Corresponding value in the original list changes. |
| `subList` iterator removes element | Element is removed from the original list and iterator continues properly. |
| `subList.clear()` | Corresponding range is removed from the original list. |
| Structural modification of original list outside subList | Do not rely on view semantics afterward; implementation may throw `ConcurrentModificationException`. |
| `keySet().remove(key)` | Corresponding mapping is removed from the map. |
| `keySet` iterator removes | Mapping is removed and iterator continues. |
| `entrySet` iterator removes | Corresponding entry disappears from the map. |
| `entry.setValue()` | Value of the current mapping changes if supported by implementation. |
| Unmodifiable map view | Modification operations throw `UnsupportedOperationException`. |
| Snapshot created before map modification | Snapshot structure does not change when the map is updated afterward. |

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class CollectionViewMutationTest {
    @Test
    void subListMutationChangesBackingList() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C", "D"));
        List<String> view = values.subList(1, 3);

        view.set(0, "B2");
        view.clear();

        assertEquals(Arrays.asList("A", "D"), values);
    }

    @Test
    void removeThroughSubListIteratorIsSafe() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "temp-1", "B", "temp-2"));
        Iterator<String> iterator = values.subList(1, 4).iterator();

        while (iterator.hasNext()) {
            if (iterator.next().startsWith("temp")) {
                iterator.remove();
            }
        }

        assertEquals(Arrays.asList("A", "B"), values);
    }

    @Test
    void keySetIsBackedByMap() {
        Map<String, Integer> values = new HashMap<>();
        values.put("A", 1);
        values.put("B", 2);

        values.keySet().remove("A");

        assertFalse(values.containsKey("A"));
        assertEquals(1, values.size());
    }

    @Test
    void entryIteratorCanRemoveMapping() {
        Map<String, Integer> values = new HashMap<>();
        values.put("A", 1);
        values.put("B", 2);
        Iterator<Map.Entry<String, Integer>> iterator = values.entrySet().iterator();

        while (iterator.hasNext()) {
            if (iterator.next().getValue() == 1) {
                iterator.remove();
            }
        }

        assertFalse(values.containsKey("A"));
        assertEquals(1, values.size());
    }

    @Test
    void entrySetValueUpdatesCurrentMapping() {
        Map<String, Integer> values = new HashMap<>();
        values.put("A", 1);
        Iterator<Map.Entry<String, Integer>> iterator = values.entrySet().iterator();

        Map.Entry<String, Integer> entry = iterator.next();
        entry.setValue(10);

        assertEquals(Integer.valueOf(10), values.get("A"));
    }

    @Test
    void snapshotKeysAreIndependentFromMapStructure() {
        Map<String, Integer> values = new HashMap<>();
        values.put("A", 1);
        values.put("B", 2);
        List<String> keys = new ArrayList<>(values.keySet());

        values.remove("A");
        values.put("C", 3);

        assertEquals(2, keys.size());
        assertFalse(keys.contains("C"));
    }
}
```

The tests above verify valid operations through views and iterators. Do not write tests that depend on fail-fast always throwing an exception in every situation; it is a best-effort detection mechanism. With `subList`, in particular, do not use a view after structurally modifying the backing list through another path.

## Conclusion

`subList()`, `keySet()`, and `entrySet()` are views that let you operate on part of a collection or one aspect of a map while still reflecting into the original data. During traversal, perform mutations through the active iterator or view: `Iterator.remove()` for deletion, `Map.Entry.setValue()` for updating the current value when supported, and `removeIf()` for filtering. With `subList`, avoid modifying the backing list's structure outside the view because the view's semantics can become undefined. When stable traversal is needed while modifying the original collection independently, create a snapshot; when concurrent updates are needed, choose synchronization or a collection with an explicit concurrency policy.
