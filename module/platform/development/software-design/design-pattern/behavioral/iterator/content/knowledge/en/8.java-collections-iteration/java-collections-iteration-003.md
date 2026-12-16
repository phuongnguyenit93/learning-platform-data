# Iterating over a Map via keySet(), values(), and entrySet()

In the Java Collections Framework, Map stores data as mappings between keys and values. Map does not implement Iterable directly because a mapping can be viewed in three ways: a set of keys, a collection of values, or a set of key-value pairs. The three methods keySet(), values(), and entrySet() provide the corresponding views so client code can iterate using for-each or an Iterator.

Choosing the right view makes a loop clearly express the data being processed. If you only need keys, iterate over keySet(). If you only need values, iterate over values(). If you need both keys and values, iterate over entrySet() to receive each Map.Entry without performing another value lookup by key.

## Why Does Map Need Views for Iteration?

A list can return elements one by one in a linear sequence. Map, on the other hand, holds key-value pairs and does not define an iterator() method directly. Instead, it provides three collection views:

- keySet() returns a Set<K> containing the map's keys. Each key appears once because keys in a map are unique under the map's equality rules.
- values() returns a Collection<V> containing the values. Multiple keys can map to the same value, so this view can contain duplicate values.
- entrySet() returns a Set<Map.Entry<K, V>> containing the key-value pairs. Each entry lets you read both the key and the value of a mapping.

These three views are **views backed by the map**, not independent copies. Changes to the map are reflected in the views; supported removal operations on a view also remove the corresponding mapping from the map.

| Method | Return type | When to use | Can contain duplicates? |
|---|---|---|---|
| keySet() | Set<K> | Only keys are needed | No duplicate keys under the Map contract |
| values() | Collection<V> | Only values are needed | Yes |
| entrySet() | Set<Map.Entry<K, V>> | Both keys and values are needed | No two entries share the same key in a map |

Map has no direct iterator, yet each view is an iterable collection. Thus, you can write:

~~~java
for (String key : map.keySet()) {
    System.out.println(key);
}
~~~

Or obtain an explicit iterator:

~~~java
Iterator<Map.Entry<String, Integer>> iterator =
    map.entrySet().iterator();
~~~

## Iterating over Keys with keySet()

keySet() is appropriate when an algorithm only needs the keys, such as checking a list of customer IDs, generating a report by order ID, or finding keys that satisfy a condition.

~~~java
Map<String, Integer> tonKho = new HashMap<>();
tonKho.put("SP-01", 12);
tonKho.put("SP-02", 5);
tonKho.put("SP-03", 20);

for (String maSanPham : tonKho.keySet()) {
    System.out.println(maSanPham);
}
~~~

If you also need the corresponding value, you could call map.get(key) inside the loop, but doing so performs an extra lookup for each key. When an algorithm needs both parts, entrySet() usually expresses intent better and avoids that extra lookup step.

The iterator from keySet() can also remove the current mapping if the implementation supports remove():

~~~java
Iterator<String> keys = tonKho.keySet().iterator();

while (keys.hasNext()) {
    String key = keys.next();
    if (key.endsWith("02")) {
        keys.remove();
    }
}
~~~

After the loop, the mapping with key SP-02 has been removed from tonKho. The iterator's remove() operation removes the element most recently returned by next(). Do not call tonKho.remove(key) directly inside the loop if the map's iterator has a fail-fast policy, because structural modification outside the iterator can invalidate the traversal.

## Iterating over Values with values()

values() is appropriate when an algorithm only needs the stored data and does not need to know which key belongs to each value. For example, summing total inventory or finding the maximum value:

~~~java
int tongSoLuong = 0;

for (Integer soLuong : tonKho.values()) {
    tongSoLuong += soLuong;
}

System.out.println("Total inventory: " + tongSoLuong);
~~~

Unlike keySet(), values() can return the same value multiple times. For example, two products may both have an inventory count of 5. This is not duplicate key data: the two mappings remain distinct because their keys differ.

If you remove an element via the values() iterator, the iterator removes the mapping corresponding to the occurrence just returned:

~~~java
Iterator<Integer> values = tonKho.values().iterator();

while (values.hasNext()) {
    Integer quantity = values.next();
    if (quantity == 0) {
        values.remove();
    }
}
~~~

Do not use values() when you need to identify which key owns a value. One value can belong to multiple keys; the values() view does not include the associated key. When decisions depend on both key and value, use entrySet().

## Iterating over Key-Value Pairs with entrySet()

entrySet() is the most suitable choice when processing each mapping as a unit. Each element is a Map.Entry<K, V>, providing getKey() and getValue():

~~~java
for (Map.Entry<String, Integer> entry : tonKho.entrySet()) {
    String maSanPham = entry.getKey();
    Integer soLuong = entry.getValue();

    System.out.println(maSanPham + " -> " + soLuong);
}
~~~

Compared to iterating over keySet() and calling map.get(key), entrySet() retrieves both the key and the value from the same entry. This makes code clearer when printing reports, filtering mappings by both components, or transforming data into another structure.

A practical example is removing out-of-stock products:

~~~java
Iterator<Map.Entry<String, Integer>> entries =
    tonKho.entrySet().iterator();

while (entries.hasNext()) {
    Map.Entry<String, Integer> entry = entries.next();

    if (entry.getValue() == 0) {
        entries.remove();
    }
}
~~~

entrySet() lets the algorithm inspect the entry's value while keeping its corresponding key in the same step. Calling entries.remove() removes the mapping of the just-fetched entry from the map.

Map.Entry provides a setValue() method on some implementations to replace the value of the current mapping without looking up the key again. However, this operation is optional under the Map.Entry contract; do not assume every entry supports it. If you use it, check the documentation of the specific implementation and do not continue using an entry after the map has been structurally modified in an unsupported way.

## Comprehensive Example: Choosing a View by Purpose

The example below uses LinkedHashMap to preserve insertion order and demonstrates all three traversal approaches:

~~~java
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;

public class MapIterationDemo {
    public static void main(String[] args) {
        Map<String, Integer> tonKho = new LinkedHashMap<>();
        tonKho.put("SP-01", 12);
        tonKho.put("SP-02", 5);
        tonKho.put("SP-03", 20);

        System.out.println("1. Keys:");
        for (String key : tonKho.keySet()) {
            System.out.println(key);
        }

        System.out.println("2. Values:");
        for (Integer value : tonKho.values()) {
            System.out.println(value);
        }

        System.out.println("3. Key-value pairs:");
        for (Map.Entry<String, Integer> entry : tonKho.entrySet()) {
            System.out.println(entry.getKey() + " = " + entry.getValue());
        }

        System.out.println("4. Remove out-of-stock products:");
        Iterator<Map.Entry<String, Integer>> iterator =
            tonKho.entrySet().iterator();

        while (iterator.hasNext()) {
            Map.Entry<String, Integer> entry = iterator.next();
            if (entry.getValue() == 0) {
                iterator.remove();
            }
        }
    }
}
~~~

In this example, keySet() represents the list of product codes, values() represents the quantities, and entrySet() represents each complete record. The final loop uses an explicit iterator because it needs to remove elements during traversal.

A quick selection rule:

| Need | View to use |
|---|---|
| Only inspect or process keys | keySet() |
| Only aggregate or filter values | values() |
| Need both key and value together | entrySet() |
| Need to remove mappings during traversal | Iterator of the corresponding view, calling iterator.remove() |

## Traversal Order Depends on the Implementation

The Map contract does not guarantee that every implementation traverses in the same order. You must distinguish the underlying data structures:

| Implementation | Typically guaranteed traversal order |
|---|---|
| HashMap | No specific order guaranteed |
| LinkedHashMap | Linked order, typically insertion order; can be configured for access-order |
| TreeMap | Natural key order or Comparator |
| ConcurrentHashMap | No specific order guaranteed |

Do not write tests that depend on HashMap's iteration order. If output needs to be stable in insertion order, choose LinkedHashMap. If keys need to be sorted, choose TreeMap or sort the data after collecting it.

The order of the three views reflects the traversal order provided by the map implementation. keySet(), values(), and entrySet() do not impose an order of their own.

## Modifying a Map During Traversal

The three views are collections backed by the map, so modifying the map structure while an iterator is active must obey the implementation's contract.

- For HashMap, LinkedHashMap, and TreeMap, iterators are typically fail-fast. Adding or removing mappings directly via the map during traversal can cause the iterator to throw ConcurrentModificationException.
- If you need to remove the current element, call iterator.remove() after a valid next(). This operation is supported by the iterators of the standard views on common implementations such as HashMap.
- Do not call remove() twice in a row without a new next() call; the Iterator will throw IllegalStateException.
- Replacing the value of the entry under consideration must respect the capabilities of Map.Entry.setValue() or the map's API. setValue() is an optional operation.
- For ConcurrentHashMap, the iterator is weakly consistent: it may reflect some changes occurring during traversal and does not throw ConcurrentModificationException merely due to concurrent updates. It is not an immutable snapshot at start time.

Fail-fast is only a best-effort usage-error detection mechanism, not a thread-synchronization mechanism. Do not use ConcurrentModificationException to coordinate multiple threads. If multiple threads update the data concurrently, choose an appropriate concurrent structure or synchronize access according to application requirements.

## Empty Maps and Null Values

An empty map still provides three valid views:

- keySet() returns an empty set of keys.
- values() returns an empty collection of values.
- entrySet() returns an empty set of entries.

Iterators obtained from these views remain valid. hasNext() returns false and next() throws NoSuchElementException. There is no need to check whether the view or iterator is null.

Null policies depend on the implementation. HashMap allows one null key and null values; TreeMap generally does not accept a null key under natural ordering unless a comparator supports it; ConcurrentHashMap allows neither null keys nor null values. Therefore, when iterating over values(), a null value can be real data in some maps. Do not use null to represent that an iterator has run out of elements.

If you need to distinguish a missing key from a key mapped to null in a map that permits null, containsKey(key) is the explicit check. get(key) returns null in both cases and is therefore insufficient to distinguish them.

## Testing the Three Views and Removal

Tests should verify that all three views reflect the same map, values() can contain duplicate values, entrySet() preserves key-value associations, and iterator.remove() deletes the right mapping:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

class MapIterationTest {
    @Test
    void baViewCungPhanAnhCacAnhXaTrongMap() {
        Map<String, Integer> map = new LinkedHashMap<>();
        map.put("A", 10);
        map.put("B", 10);

        assertEquals(2, map.keySet().size());
        assertEquals(Arrays.asList(10, 10),
            new java.util.ArrayList<>(map.values()));
        assertEquals(2, map.entrySet().size());
        assertTrue(map.entrySet().contains(
            new java.util.AbstractMap.SimpleEntry<>("A", 10)
        ));
    }

    @Test
    void xoaAnhXaBangIteratorCuaEntrySet() {
        Map<String, Integer> map = new HashMap<>();
        map.put("A", 0);
        map.put("B", 5);

        Iterator<Map.Entry<String, Integer>> iterator =
            map.entrySet().iterator();

        while (iterator.hasNext()) {
            if (iterator.next().getValue() == 0) {
                iterator.remove();
            }
        }

        assertFalse(map.containsKey("A"));
        assertEquals(Integer.valueOf(5), map.get("B"));
    }

    @Test
    void iteratorCuaMapRongVanHopLe() {
        Map<String, Integer> map = new HashMap<>();

        assertFalse(map.keySet().iterator().hasNext());
        assertFalse(map.values().iterator().hasNext());
        assertFalse(map.entrySet().iterator().hasNext());
    }

    @Test
    void valuesCoTheChuaGiaTriTrungNhau() {
        Map<String, Integer> map = new HashMap<>();
        map.put("A", 7);
        map.put("B", 7);

        assertEquals(2, map.values().size());
        assertEquals(2, map.keySet().stream().filter(
            key -> map.get(key).equals(7)
        ).count());
    }
}
~~~

In the last test, the key filter condition returns the number of keys with value 7, so the expected result must be 2. If you want to check the number of unique values, convert values() into a Set; do not confuse the count of distinct values with the count of mappings. This test also serves as a reminder that values() can contain duplicate elements even though keySet() has no duplicate keys.

## Guidelines for Application

- Map does not implement Iterable directly; traverse via keySet(), values(), or entrySet().
- Choose keySet() when only keys are needed, values() when only values are needed, and entrySet() when both are needed.
- Prefer entrySet() over keySet() plus map.get(key) when processing each mapping pair.
- Remember that values() can contain duplicate values; only keys are unique in a map.
- Do not assume HashMap has a specific traversal order; choose an appropriate implementation if order matters.
- When removing during traversal, use iterator.remove() after a valid next().
- Understand the implementation's fail-fast or weakly consistent policy; they do not replace thread synchronization.

The three views allow Map to participate in Java's general iteration model while preserving key-value semantics. Choosing the view that matches the data you need to process makes loops clearer and reduces the risk of modifying the map improperly during traversal.
