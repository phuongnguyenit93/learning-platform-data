# Limitations of `Map.Entry.setValue()` and Mutating Mapping Elements

In the **Collection Mutation During Iteration** chapter of the `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR` module, we often traverse a `Map` through `entrySet()` to read both keys and values. When an in-flight value update is needed, `Map.Entry.setValue()` can be an appropriate operation, though it is optional and not every entry supports it. Moreover, replacing a mapping's value differs from adding or removing a mapping; understanding this distinction helps avoid corrupting traversal or relying on unspecified behavior.

## 1. `Map.Entry` Represents a Mapping

A `Map<K, V>` stores mappings from keys `K` to values `V`. When traversing `map.entrySet()`, each element has type `Map.Entry<K, V>` and provides three primary operations:

- `getKey()` returns the mapping's key.
- `getValue()` returns the mapping's current value.
- `setValue(value)` requests replacing the value of the corresponding mapping; this operation is optional.

Example:

```java
Map<String, Integer> inventory = new HashMap<>();
inventory.put("Pen", 12);
inventory.put("Book", 5);

for (Map.Entry<String, Integer> entry : inventory.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

`entrySet()` lets you process both keys and values in a single traversal. If only values are needed, traverse `values()`; if only keys are needed, traverse `keySet()`.

## 2. `setValue()` Replaces the Mapping's Value, Not Its Key

The `setValue(newValue)` method replaces the value associated with the current entry's key. It does not change the key, add a new key, or remove the mapping.

```java
Map<String, Integer> scores = new HashMap<>();
scores.put("An", 7);
scores.put("Bình", 8);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    if (entry.getKey().equals("An")) {
        Integer oldValue = entry.setValue(9);
        System.out.println(oldValue); // 7
    }
}

System.out.println(scores.get("An")); // 9
```

For entries that support updating, `setValue()` returns the old value prior to replacement. The number of mappings in the map does not change: the key `An` still exists, and only its value changes from `7` to `9`.

You cannot change a key through `Map.Entry`. If a key needs to change, in data terms that is removing the old mapping and adding a new mapping. Perform that operation in a separate workflow, avoiding direct additions or removals of mappings while traversing `entrySet()`.

## 3. `setValue()` Is an Optional Operation

The `Map.Entry` interface declares `setValue()`, but does not require every implementation to support it. If an entry does not support value replacement, calling `setValue()` throws `UnsupportedOperationException`.

For example, with `HashMap`, entries obtained from `entrySet()` support value updates:

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("Pen", 12);

Map.Entry<String, Integer> entry = stock.entrySet().iterator().next();
entry.setValue(15);

System.out.println(stock.get("Pen")); // 15
```

Conversely, `Map.of()` creates an unmodifiable map. Entries of this map disallow replacing values:

```java
Map<String, Integer> fixed = Map.of("Pen", 12);
Map.Entry<String, Integer> entry = fixed.entrySet().iterator().next();

entry.setValue(15); // UnsupportedOperationException
```

Entries obtained from `Collections.unmodifiableMap(map)` also disallow modification via `setValue()`, even if the original backing map is a modifiable `HashMap`. The wrapper blocks update operations through the view.

Do not infer modifiability solely from the variable type `Map.Entry<K, V>`. The interface type does not tell you whether a concrete entry supports `setValue()`; consult the map's contract and how the entry was created.

## 4. Distinguishing Map-Backed Entries from Standalone Entries

Not every `Map.Entry` object represents a mapping currently stored in a map. Java provides ways to create standalone entries:

```java
Map.Entry<String, Integer> mutablePair =
    new AbstractMap.SimpleEntry<>("Pen", 12);

mutablePair.setValue(15);
System.out.println(mutablePair.getValue()); // 15
```

`AbstractMap.SimpleEntry` allows replacing the value of the entry object itself, but this entry does not automatically update any `Map`. It is a standalone key-value pair.

Meanwhile:

```java
Map.Entry<String, Integer> immutablePair = Map.entry("Pen", 12);
immutablePair.setValue(15); // UnsupportedOperationException
```

`Map.entry(key, value)` creates an immutable entry, not a view capable of updating a backing map. Distinguish these cases:

| Entry source | `setValue()` | Does it update a backing map? |
|---|---|---|
| Entry from `HashMap.entrySet()` | Supported | Yes, updates the value of the corresponding mapping. |
| Entry from an unmodifiable map or unmodifiable view | Not supported | No. |
| `new AbstractMap.SimpleEntry<>(key, value)` | Supported | No, changes only the value inside the standalone entry. |
| `Map.entry(key, value)` | Not supported | No, standalone immutable entry. |

## 5. Replacing Values While Traversing `entrySet()`

If the map and entry support updates, you can call `entry.setValue()` directly inside the traversal loop to replace the value of the current mapping:

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("Pen", 4);
stock.put("Book", 2);
stock.put("Bag", 7);

for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    if (entry.getValue() < 5) {
        entry.setValue(entry.getValue() + 10);
    }
}
```

With `HashMap`, replacing the value of an existing mapping via `Map.Entry.setValue()` does not alter the map's structure: the key count stays the same and no new buckets or mappings are added or removed. Therefore, this operation is not a structural modification like adding or removing mappings. It is the appropriate way to update the current entry's value during traversal, if supported by the implementation.

However, do not generalize that every map has the same internal behavior or that every entry supports `setValue()`. Rely on the specific map's contract. When portability across multiple implementations is needed, checking mutability and reading the map's documentation is essential.

## 6. Do Not Arbitrarily Use `map.put()` to Replace Values During Traversal

With `HashMap`, calling `put(existingKey, newValue)` to replace the value of an existing key normally does not alter the map's structure. Nevertheless, the `Map.Entry` contract states that the behavior of an entry is undefined if the backing map is modified after the entry was returned by the iterator, except through that entry's own `setValue()`. Consequently, while processing an entry obtained from an iterator, use `entry.setValue(newValue)` rather than calling `map.put()` for the same mapping.

Preferred usage:

```java
for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    if (entry.getKey().equals("Pen")) {
        entry.setValue(20);
    }
}
```

Avoid relying on the following style while holding the current entry:

```java
for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    if (entry.getKey().equals("Pen")) {
        stock.put("Pen", 20); // Should not be used to update the currently traversed entry
    }
}
```

Even if a specific implementation permits replacing an existing key's value without causing the iterator to fail-fast, mutating the map through another path can leave the current `Map.Entry` object's state without guarantees under the general contract.

## 7. Value Replacement Differs from Adding or Removing Mappings

During collection traversal, distinguish updating a mapping's value from modifying the map's structure:

| Operation | What changes | Structural modification? | How to handle during traversal |
|---|---|---|---|
| `entry.setValue(newValue)` | Value of the current mapping | Does not add/remove mappings | Use if the entry supports it. |
| `map.put(existingKey, newValue)` | Value of an existing mapping | Usually no for `HashMap`, though the held entry may lose guarantees under the `Map.Entry` contract | Prefer `entry.setValue()`. |
| `map.put(newKey, value)` | Adds a new mapping | Yes | Avoid direct modification during traversal; use a separate pass or different design. |
| `map.remove(key)` | Removes a mapping | Yes | If the current mapping must be removed, use `Iterator.remove()` when supported. |
| `iterator.remove()` on `entrySet()` | Removes the mapping just returned by the iterator | Yes | Valid if the iterator supports it and calling state rules are respected. |

`HashMap` iterators are fail-fast on a best-effort basis. If the map is structurally modified outside the iterator during traversal, the iterator may throw `ConcurrentModificationException`. Do not rely on this exception as a synchronization mechanism or as a guarantee that every modification is detected.

Example removing mappings via iterator:

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("Pen", 4);
stock.put("Book", 2);
stock.put("Bag", 7);

Iterator<Map.Entry<String, Integer>> iterator = stock.entrySet().iterator();
while (iterator.hasNext()) {
    Map.Entry<String, Integer> entry = iterator.next();
    if (entry.getValue() < 5) {
        iterator.remove();
    }
}
```

`Iterator.remove()` deletes the mapping just returned by `next()`. It has its own state rules: do not call it before a successful `next()` and do not call it repeatedly for the same entry. If the iterator does not support removal, the operation throws `UnsupportedOperationException`.

## 8. Mutating the Mapped Object Differs from Replacing the Mapping

A map can map keys to mutable objects such as `List`, `Set`, or domain classes. Distinguish:

1. **Replacing the mapping value:** using `entry.setValue(newValue)` to replace the object associated with the key.
2. **Mutating the value's internal state:** calling methods on the current object without replacing the value reference in the map.

Example:

```java
Map<String, List<String>> teams = new HashMap<>();
teams.put("Backend", new ArrayList<>(List.of("An", "Bình")));

for (Map.Entry<String, List<String>> entry : teams.entrySet()) {
    // Mutate the contents of the mapped List.
    entry.getValue().add("Chi");

    // Replace the entire List object mapped to the Backend key.
    entry.setValue(new ArrayList<>(List.of("Dũng", "Hà")));
}
```

Calling `entry.getValue().add("Chi")` mutates the `List` object stored in the map; it does not replace the mapping from the `Backend` key to that object. Calling `entry.setValue(...)` replaces the `List` object attached to the key. Either operation may be unsupported if the value is immutable or the entry disallows updates.

Mutating a value's internal state can affect other components holding the same reference. When data consistency is required, consider immutability and object sharing rather than only the iterator contract.

## 9. Do Not Retain `Map.Entry` for Use After Map Changes

An entry obtained from an iterator is typically tied to the backing map. The `Map.Entry` contract warns that the entry's behavior is undefined if the backing map is modified after the entry was returned, other than via that entry's own `setValue()`.

Therefore:

- Use the entry immediately within the current traversal.
- If keys and values must be saved for later processing, copy them into variables or create standalone entries.
- Do not retain an entry from an iterator and keep using it after deleting or structurally modifying the map.
- Do not assume entries from all maps are immutable snapshots.

Example copying data to keep:

```java
List<Map.Entry<String, Integer>> saved = new ArrayList<>();

for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    saved.add(new AbstractMap.SimpleImmutableEntry<>(
        entry.getKey(), entry.getValue()
    ));
}
```

`SimpleImmutableEntry` stores an independent key-value pair and disallows value replacement. It fits when you need a shallow snapshot of pairs at copy time. If values are mutable objects, the copied entry still holds the same reference to that object.

## 10. Testing `Map.Entry.setValue()` Behavior

The following JUnit 5 tests verify value updates on `HashMap`, unsupported behavior on immutable maps, and the difference between map-backed entries and standalone entries:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.AbstractMap;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

class MapEntrySetValueTest {
    @Test
    void setValueUpdatesTheMappingInHashMap() {
        Map<String, Integer> scores = new HashMap<>();
        scores.put("An", 7);

        Map.Entry<String, Integer> entry = scores.entrySet().iterator().next();
        Integer oldValue = entry.setValue(9);

        assertEquals(Integer.valueOf(7), oldValue);
        assertEquals(Integer.valueOf(9), scores.get("An"));
        assertEquals(1, scores.size());
    }

    @Test
    void setValueIsUnsupportedForMapOfEntry() {
        Map<String, Integer> scores = Map.of("An", 7);
        Map.Entry<String, Integer> entry = scores.entrySet().iterator().next();

        assertThrows(UnsupportedOperationException.class,
            () -> entry.setValue(9));
    }

    @Test
    void unmodifiableMapEntryCannotChangeBackingMap() {
        Map<String, Integer> backing = new HashMap<>();
        backing.put("An", 7);
        Map<String, Integer> view = java.util.Collections.unmodifiableMap(backing);
        Map.Entry<String, Integer> entry = view.entrySet().iterator().next();

        assertThrows(UnsupportedOperationException.class,
            () -> entry.setValue(9));
        assertEquals(Integer.valueOf(7), backing.get("An"));
    }

    @Test
    void simpleEntryChangesItsOwnValueButNotAMap() {
        Map.Entry<String, Integer> entry =
            new AbstractMap.SimpleEntry<>("An", 7);

        entry.setValue(9);

        assertEquals(Integer.valueOf(9), entry.getValue());
    }
}
```

You can add a test that traverses multiple mappings and updates values via `entry.setValue()` to confirm the mapping count stays unchanged. When testing mutations during traversal, distinguish value updates from adding or removing keys, because the two kinds of operations have different contracts and impacts on iterators.

## 11. Checklist When Updating a Map During Traversal

- Determine whether the entry came from the traversed map's `entrySet()` or is a standalone entry.
- Check whether the map/entry supports `setValue()`.
- Use `entry.setValue()` to replace the value of the current mapping if supported.
- Do not use `setValue()` to change keys; this API only replaces values.
- Do not add or remove mappings directly via the map inside the traversal loop; if the current entry needs to be removed, use `Iterator.remove()` when supported.
- Do not retain entries from an iterator for use after the backing map has changed.
- Distinguish replacing a mapping from mutating the internal state of a value object.
- Do not treat fail-fast as synchronization or a guarantee to detect all modifications.

## Key Takeaways

`Map.Entry.setValue()` replaces only the current mapping's value; it does not change the key and does not increase or decrease the mapping count. It is an optional operation: entries from `HashMap` support it, while entries from `Map.of()` or unmodifiable maps do not and throw `UnsupportedOperationException`. When traversing `entrySet()`, prefer `entry.setValue()` to update the current value; use `Iterator.remove()` to remove the current entry if supported, and avoid structurally mutating the map through another reference. Entries should not be retained after the backing map changes.
