# Distinguishing Traversal Order of HashMap, LinkedHashMap, and TreeMap

When iterating over a `Map` in Java, element order depends on the concrete implementation. `HashMap` guarantees no order; `LinkedHashMap` maintains linked order, typically insertion order or access order; `TreeMap` iterates over keys in natural order or according to a provided `Comparator`. If an algorithm, report, or user interface depends on order, you must choose the appropriate map type and test against the contract that type guarantees.

The methods `keySet()`, `values()`, and `entrySet()` all provide views for traversing map contents. The traversal order of these views matches the traversal order of the map. When both keys and values are needed, `entrySet()` is usually the best choice because each element is a `Map.Entry<K, V>`.

## 1. Traversal Order Is Part of the Contract

A `Map<K, V>` stores mappings between keys and values. Keys must be unique under the implementation's comparison rules, whereas values may repeat. The `Map` interface does not require every implementation to maintain the same order. Therefore, clients should rely on the concrete implementation's contract rather than assuming all maps iterate in insertion order.

The three common implementations serve different purposes:

| Implementation | Traversal order | When appropriate |
| --- | --- | --- |
| `HashMap<K, V>` | Not guaranteed | Key-based lookup when order is not needed |
| `LinkedHashMap<K, V>` | Insertion order or access order | Preserving input order or building an LRU-style cache |
| `TreeMap<K, V>` | Key order by natural ordering or `Comparator` | Keeping data sorted by key, range queries |

The examples in this lesson use names as keys and scores as values so ordering is easy to observe.

## 2. HashMap: Do Not Rely on Traversal Order

`HashMap<K, V>` organizes data based on the key's hash code. When calling `put(key, value)`, the map uses `hashCode()` and `equals()` to determine storage placement and recognize equivalent keys. During traversal, the order depends on internal bucket organization and can change as the map changes or across Java implementations.

```java
Map<String, Integer> scores = new HashMap<>();
scores.put("Binh", 9);
scores.put("An", 8);
scores.put("Chi", 10);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

There is no guarantee that the output will be `Binh`, `An`, `Chi`, alphabetical order, or any specific order. One run might coincidentally produce insertion order, but that is not part of `HashMap`'s contract. Do not write business logic or tests that depend on the order observed in a single run.

If a stable order is needed, choose `LinkedHashMap` or `TreeMap`, or extract data from the map and sort it separately before display.

### Iterating over HashMap Views

```java
// Iterate over keys
for (String key : scores.keySet()) {
    System.out.println(key);
}

// Iterate over values
for (Integer value : scores.values()) {
    System.out.println(value);
}

// Iterate over both keys and values
for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
}
```

The three views reflect the map's ordering policy. `values()` may contain duplicate values because different keys can map to the same value. `keySet()` contains no duplicate keys under the map's key-identity rules.

## 3. LinkedHashMap: Preserving Insertion Order

`LinkedHashMap<K, V>` extends the idea of `HashMap` by maintaining links among entries. In default mode, traversal order is the order in which keys were first inserted.

```java
Map<String, Integer> scores = new LinkedHashMap<>();
scores.put("Binh", 9);
scores.put("An", 8);
scores.put("Chi", 10);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
// Binh: 9
// An: 8
// Chi: 10
```

Traversal order reflects initial insertion order. Writing a new value for an existing key neither creates an extra entry nor moves that key to the end of the list in insertion-order mode:

```java
scores.put("An", 11); // Updates the value; An's position is preserved.
```

If you remove a key and then re-add it, the new entry is inserted at the end:

```java
scores.remove("Binh");
scores.put("Binh", 12);
```

`LinkedHashMap` still allows a `null` key and `null` values, just like `HashMap`. Keys must still be unique under `equals()` and `hashCode()`.

## 4. LinkedHashMap in Access Order

`LinkedHashMap` also has an access-order mode. When enabled, entries are ordered from least-recently accessed to most-recently accessed. This mode is useful when building an LRU (Least Recently Used) cache.

The constructor takes an `accessOrder` parameter:

```java
LinkedHashMap<String, Integer> cache =
    new LinkedHashMap<>(16, 0.75f, true);

cache.put("An", 8);
cache.put("Binh", 9);
cache.put("Chi", 10);

cache.get("An");

System.out.println(cache.keySet());
// [Binh, Chi, An]
```

Initially the order is `An`, `Binh`, `Chi`. After accessing `An`, that entry is moved to the end, becoming the most recently accessed entry. Thus, the traversal order of an access-order map can change even when calling read-only methods like `get()`.

This has a consequence for iterators: changing link order in an access-order map is treated as a structural modification. If an iterator is active and an access operation alters the order, the fail-fast iterator can throw `ConcurrentModificationException` on the next operation. Avoid iterating over an access-order map and calling `get()` on that same map inside the loop body if access can relocate entries.

### Using LinkedHashMap to Build a Simple LRU Cache

You can bound the number of entries by overriding `removeEldestEntry`:

```java
Map<String, Integer> cache = new LinkedHashMap<String, Integer>(16, 0.75f, true) {
    private static final int MAX_ENTRIES = 3;

    @Override
    protected boolean removeEldestEntry(Map.Entry<String, Integer> eldest) {
        return size() > MAX_ENTRIES;
    }
};

cache.put("An", 8);
cache.put("Binh", 9);
cache.put("Chi", 10);
cache.get("An");
cache.put("Dung", 7); // Binh is the least recently accessed entry.
```

When the fourth entry is added, `removeEldestEntry` instructs the map to evict the entry at the front of the access order. This example illustrates ordering and eviction policy; a production cache must also specify null-value behavior, synchronization, expiration, and data loading.

## 5. TreeMap: Iterating in Key Order

`TreeMap<K, V>` stores keys in a balanced tree structure. Keys are traversed in natural ordering if no comparator is passed, or according to the order defined by `Comparator<? super K>`.

Example using `String` natural ordering:

```java
Map<String, Integer> scores = new TreeMap<>();
scores.put("Binh", 9);
scores.put("An", 8);
scores.put("Chi", 10);

System.out.println(scores.keySet());
// [An, Binh, Chi]
```

The order does not depend on the order of `put()` calls. During traversal, keys are sorted according to the key type's natural ordering.

### Customizing Order with Comparator

If descending order is needed, pass a comparator when constructing the map:

```java
Map<String, Integer> descending = new TreeMap<>(Comparator.reverseOrder());
descending.put("Binh", 9);
descending.put("An", 8);
descending.put("Chi", 10);

System.out.println(descending.keySet());
// [Chi, Binh, An]
```

A comparator can express domain rules, such as sorting by string length and then alphabetically:

```java
Comparator<String> byLengthThenName =
    Comparator.comparingInt(String::length)
              .thenComparing(Comparator.naturalOrder());

Map<String, Integer> byNameLength = new TreeMap<>(byLengthThenName);
byNameLength.put("An", 8);
byNameLength.put("Chi", 10);
byNameLength.put("Binh", 9);

System.out.println(byNameLength.keySet());
// [An, Chi, Binh]
```

In `TreeMap`, the comparator determines not only ordering, but also whether two keys are considered to occupy the same position. If `compare(a, b) == 0`, the map treats them as the same key and the new value replaces the previous mapping. Therefore, the comparator should be consistent with `equals()` to fully adhere to the general `Map` contract.

### Null Keys in TreeMap

Under natural ordering, `TreeMap` does not accept a `null` key because `compareTo()` cannot be called on it. If a custom comparator that supports null is used, it can define a position for null, for example:

```java
Comparator<String> nullsFirst = Comparator.nullsFirst(Comparator.naturalOrder());
Map<String, Integer> map = new TreeMap<>(nullsFirst);
map.put(null, 0);
map.put("An", 8);
map.put("Binh", 9);
```

Do not assume every `TreeMap` allows null keys; the behavior depends on the comparator.

## 6. Comparing Key Identification and Null Handling

The three implementations have different key-identification rules:

| Characteristic | `HashMap` | `LinkedHashMap` | `TreeMap` |
| --- | --- | --- | --- |
| Key identification | `hashCode()` and `equals()` | `hashCode()` and `equals()` | `compareTo()` or `Comparator` |
| `null` key | Allows one null key | Allows one null key | No with natural ordering; a comparator may allow it |
| `null` value | Allowed | Allowed | Allowed |
| Duplicate keys | Overwrites mapping per `equals()` | Overwrites mapping per `equals()` | Overwrites when comparator returns `0` |
| Traversal order | Not guaranteed | Insertion or access | By key order |

For `HashMap` and `LinkedHashMap`, if two key objects are equal according to `equals()`, they must have compatible `hashCode()` values. For `TreeMap`, the comparator must establish a consistent ordering and should be consistent with `equals()` to avoid unexpected behavior when two objects differ under `equals()` yet are treated as equal by the comparator.

## 7. Complexity and Traversal Cost

The implementations also differ in operation costs:

| Operation | `HashMap` | `LinkedHashMap` | `TreeMap` |
| --- | --- | --- | --- |
| `get` / `put` / `remove` | Average `O(1)` with well-distributed hashes | Average `O(1)` | `O(log n)` |
| Full traversal | `O(capacity + size)` | `O(size)` | `O(size)` |
| Order maintenance | None | Entry links | Sorted tree |
| Extra memory | Buckets and entries | Additional prev/next links per entry | Tree nodes and parent/child links |

`HashMap` complexity depends on hash distribution and table size; frequent collisions can degrade performance. `LinkedHashMap` maintains extra links to preserve order, though traversal only visits existing entries. `TreeMap` pays `O(log n)` for search, insertion, and removal to keep keys sorted at all times.

Do not choose `TreeMap` solely to display results alphabetically if the map is small and you can sort a result list when needed. Conversely, if you frequently need min/max key queries, key-range slices, or sorted traversal, `TreeMap` provides specialized operations such as `firstKey()`, `lastKey()`, `headMap()`, `tailMap()`, and `subMap()`.

## 8. Traversal Order of Views

The views provided by `Map` share the same ordering policy as the map:

```java
Map<String, Integer> scores = new LinkedHashMap<>();
scores.put("Binh", 9);
scores.put("An", 8);
scores.put("Chi", 10);

System.out.println(scores.keySet());
// [Binh, An, Chi]

System.out.println(scores.values());
// [9, 8, 10]

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + " -> " + entry.getValue());
}
```

`keySet()` traverses keys in map order; `values()` traverses values in the order corresponding to those keys; `entrySet()` traverses key-value pairs. These views are backed by the map, not independent copies. Changes to the map may be reflected in the views and may affect active iterators according to the implementation's policy.

When you need an independent result for sorting or display, you can copy entries or keys into a separate list. Copying also decouples the result's lifecycle from subsequent map changes, though you should decide whether value objects need deep copying or reference copying suffices.

## 9. Modifying a Map During Traversal

The iterators of `HashMap`, `LinkedHashMap`, and `TreeMap` all exhibit fail-fast behavior for certain structural modifications made outside the iterator. If entries are added or removed while directly iterating over a view, the iterator may throw `ConcurrentModificationException` at the next check. This is a best-effort error-detection mechanism, not a synchronization guarantee.

If you need to remove the entry being traversed, use `Iterator.remove()` when supported by the iterator:

```java
Map<String, Integer> scores = new HashMap<>();
scores.put("An", 8);
scores.put("Binh", 4);
scores.put("Chi", 10);

Iterator<Map.Entry<String, Integer>> iterator = scores.entrySet().iterator();
while (iterator.hasNext()) {
    Map.Entry<String, Integer> entry = iterator.next();
    if (entry.getValue() < 5) {
        iterator.remove();
    }
}
```

If you only need to filter data, you can construct a new map or use `entrySet().removeIf(...)` when the collection supports it. Do not call `scores.remove(key)` directly inside a loop using an iterator on `scores`.

With an access-order `LinkedHashMap`, calling `get()` can alter entry order. Therefore, even a read operation can invalidate an active iterator if access order changes. This is a key difference from an insertion-order `LinkedHashMap`.

## 10. Concurrent Traversal and Synchronization

`HashMap`, `LinkedHashMap`, and `TreeMap` are not synchronized for concurrent reads/writes across multiple threads. If multiple threads may update the map, choose an explicit strategy:

- Synchronize all operations on the same lock, and hold the lock for the entire traversal if a consistent state is required.
- Create a snapshot under appropriate synchronization and then iterate over the copy.
- Use a concurrent collection such as `ConcurrentHashMap` when requirements fit, remembering that its iterator is weakly consistent and guarantees no traversal order.

`Collections.synchronizedMap(...)` synchronizes individual operations. When iterating over a view of such a map, Java documentation requires synchronizing on the wrapper map for the entire loop:

```java
Map<String, Integer> synchronizedScores =
    Collections.synchronizedMap(new HashMap<>());

synchronizedScores.put("An", 8);
synchronizedScores.put("Binh", 9);

synchronized (synchronizedScores) {
    for (Map.Entry<String, Integer> entry : synchronizedScores.entrySet()) {
        System.out.println(entry.getKey() + " = " + entry.getValue());
    }
}
```

If ordering is needed while handling concurrent updates, `ConcurrentHashMap` does not provide ordering on its own. You can take a snapshot of entries and sort by key, or coordinate synchronization with a structure that maintains the required order.

## 11. Testing Order According to the Contract

Tests should verify only what the implementation guarantees. For `HashMap`, test key membership and mappings, not order. For insertion-order `LinkedHashMap`, test insertion order. For `TreeMap`, test key order by natural ordering or comparator.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;
import org.junit.jupiter.api.Test;

class MapIterationOrderTest {
    @Test
    void hashMapContainsMappingsWithoutAnOrderAssumption() {
        Map<String, Integer> map = new HashMap<>();
        map.put("Binh", 9);
        map.put("An", 8);
        map.put("Chi", 10);

        assertEquals(3, map.size());
        assertEquals(8, map.get("An"));
        assertEquals(9, map.get("Binh"));
        assertEquals(10, map.get("Chi"));
    }

    @Test
    void linkedHashMapUsesInsertionOrderByDefault() {
        Map<String, Integer> map = new LinkedHashMap<>();
        map.put("Binh", 9);
        map.put("An", 8);
        map.put("Chi", 10);

        assertEquals(Arrays.asList("Binh", "An", "Chi"),
            new ArrayList<>(map.keySet()));
    }

    @Test
    void treeMapUsesNaturalKeyOrder() {
        Map<String, Integer> map = new TreeMap<>();
        map.put("Binh", 9);
        map.put("An", 8);
        map.put("Chi", 10);

        assertEquals(Arrays.asList("An", "Binh", "Chi"),
            new ArrayList<>(map.keySet()));
    }

    @Test
    void treeMapCanUseAReverseComparator() {
        Map<String, Integer> map = new TreeMap<>(java.util.Comparator.reverseOrder());
        map.put("Binh", 9);
        map.put("An", 8);
        map.put("Chi", 10);

        assertEquals(Arrays.asList("Chi", "Binh", "An"),
            new ArrayList<>(map.keySet()));
    }
}
```

Do not write tests like `assertEquals(Arrays.asList("An", "Binh", "Chi"), ...)` for `HashMap`. A different JDK version or table size can return a different order while still obeying the contract. If you need to assert order, test `LinkedHashMap` or `TreeMap` according to the chosen policy.

### Testing Access-Order LinkedHashMap

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import org.junit.jupiter.api.Test;

class LinkedHashMapAccessOrderTest {
@Test
void accessOrderMovesRecentlyReadEntryToTheEnd() {
    LinkedHashMap<String, Integer> map =
        new LinkedHashMap<>(16, 0.75f, true);
    map.put("An", 8);
    map.put("Binh", 9);
    map.put("Chi", 10);

    map.get("An");

    assertEquals(Arrays.asList("Binh", "Chi", "An"),
        new ArrayList<>(map.keySet()));
}
}
```

This test verifies access-order mode. You can add a test verifying that an iterator fails fast when an access operation alters the order during traversal.

## 12. Choosing an Implementation by Need

Start from your ordering requirements and frequent operations:

- Choose `HashMap` when you need key-based lookup and do not care about traversal order.
- Choose `LinkedHashMap` when insertion order must be preserved, such as data imported from a file that must be displayed in the original input order.
- Choose `LinkedHashMap` in access-order mode when tracking recency of access, such as a bounded LRU cache.
- Choose `TreeMap` when keys must remain continuously sorted, for range traversal, or for retrieving min/max keys.
- If order is only needed for a one-off report, consider copying entries to a list and sorting it rather than maintaining an ordered structure on every update.

Do not rely on `HashMap`'s observed order as a feature. If business requirements change and ordering becomes required, switch implementations or add an explicit sorting step.

## Conclusion

`HashMap` is optimized for lookup when order is unnecessary and makes no guarantee about traversal order. `LinkedHashMap` maintains insertion order or access order, depending on the constructor. `TreeMap` iterates over keys in natural ordering or by comparator. The `keySet()`, `values()`, and `entrySet()` views reflect the same ordering policy. When designing and testing, rely on the concrete contract, distinguish insertion-order from access-order, and never assume `HashMap` will always return the same order.
