# Choosing removeIf() or Collecting Elements and Updating Later

When removing elements from a collection, the approach you take directly affects the correctness of the traversal. Calling remove() on a collection while an iterator over that same collection is still active can invalidate the iterator and throw ConcurrentModificationException. Java provides two common ways to handle this: using removeIf() to filter and remove based on a condition, or traversing first to collect elements requiring changes and updating the collection after traversal finishes.

For simple removal conditions on a modifiable collection, removeIf() is usually concise and readable. The collect-then-update approach fits when you need information from the entire traversal, perform multi-step decision logic, record a report before deleting, or update another structure once traversal is complete.

## Why Not Modify Structure Directly Inside a Loop?

An iterator typically maintains state about the traversal position and may record the collection's structural version at creation time. With fail-fast collections like ArrayList, HashSet, and HashMap, adding or removing elements directly through the collection while an iterator is active can cause the iterator's next operation to throw ConcurrentModificationException.

The following example has a design flaw:

~~~java
List<String> files = new ArrayList<>(Arrays.asList(
    "report.tmp", "summary.txt", "cache.tmp"
));

for (String file : files) {
    if (file.endsWith(".tmp")) {
        files.remove(file); // Structural modification outside the iterator
    }
}
~~~

The for-each loop uses an iterator under the hood. When files.remove(file) alters the list's structure, the iterator still holds its old state. The next call to hasNext() or next() may detect the change and throw ConcurrentModificationException.

Do not rely on whether a particular run throws an exception. The fail-fast mechanism is only best-effort error detection, not a synchronization guarantee. The goal is to use an update strategy that conforms to the collection and iterator contract.

## Approach 1: Use removeIf() for Direct Filtering Conditions

removeIf(Predicate<? super E> filter) is a Collection method introduced in Java 8. It traverses the collection, tests each element against the predicate, and removes elements for which the predicate returns true. The return value is a boolean indicating whether the collection was modified.

~~~java
List<String> files = new ArrayList<>(Arrays.asList(
    "report.tmp", "summary.txt", "cache.tmp", "readme.md"
));

boolean changed = files.removeIf(file -> file.endsWith(".tmp"));

System.out.println(changed); // true
System.out.println(files);   // [summary.txt, readme.md]
~~~

The code directly expresses intent: keep files that do not have the .tmp extension. The caller does not have to manage iterators, indices, or individual element deletions.

removeIf() is suitable when:

- The removal condition can be clearly expressed as a Predicate.
- The collection is allowed to be modified.
- No extra per-element processing is needed before or after removal.
- Retaining the specific position of each removed element is not required.

The Predicate should focus on evaluating the element and avoid mutating the structure of the collection being filtered. For instance, do not call files.remove(...) or files.add(...) inside the predicate of files.removeIf(...). Doing so creates a nested modification on the same collection and can corrupt traversal or cause an exception.

### Filtering objects by property

Suppose an application manages user sessions and needs to remove expired ones:

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

final class Session {
    private final String id;
    private final Instant expiresAt;

    Session(String id, Instant expiresAt) {
        this.id = id;
        this.expiresAt = expiresAt;
    }

    String id() {
        return id;
    }

    Instant expiresAt() {
        return expiresAt;
    }
}

Instant now = Instant.now();
List<Session> sessions = new ArrayList<>(loadSessions());

boolean removed = sessions.removeIf(
    session -> !session.expiresAt().isAfter(now)
);
~~~

The timestamp now is captured once before filtering so every element is compared against the same point in time. Calling Instant.now() separately for each element could shift the time boundary between evaluations and make results hard to reproduce in tests.

removeIf() returns false if no elements were removed, and true if the collection changed. A null Predicate triggers NullPointerException. If the collection does not support removal, the operation may throw UnsupportedOperationException.

## Using removeIf() with Map via entrySet()

Map does not implement Collection, but entrySet() provides a Set<Map.Entry<K, V>> backed by the map. Therefore, you can use removeIf() to remove mappings based on both key and value:

~~~java
Map<String, Integer> stock = new HashMap<>();
stock.put("SP-01", 12);
stock.put("SP-02", 0);
stock.put("SP-03", 5);

boolean changed = stock.entrySet().removeIf(
    entry -> Integer.valueOf(0).equals(entry.getValue())
);

System.out.println(changed); // true
System.out.println(stock);   // SP-02 has been removed
~~~

entrySet() is suitable when the condition depends on both key and value. If you only need to remove by key, use keySet().removeIf(...). If you only need to check values, values().removeIf(...) can also remove mappings containing occurrences of the selected value.

The keySet(), values(), and entrySet() views are backed by the original map. Removing an element from a view removes the corresponding mapping from the map. Choose the view that represents the exact data to inspect so you avoid extra key lookups or losing the association between key and value.

## Approach 2: Collect First, Update Later

Sometimes you should not delete an element immediately upon finding it. The application may need to:

- Record a list of removed items for reporting or auditing.
- Compute results across the entire collection before deciding what to update.
- Collect keys or identifiers to update another map or data source.
- Run multiple validation steps where early deletion would alter data needed by later steps.

In such cases, split the work into two phases:

1. Traverse the collection and gather the necessary information into an auxiliary collection.
2. Finish the traversal, then perform the update operations.

For example, with a Map, suppose we need to remove expired sessions while also recording their IDs for a report:

~~~java
Map<String, Instant> sessions = loadSessionExpiry();
Instant cutoff = Instant.now();
List<String> expiredIds = new ArrayList<>();

// Phase 1: read-only traversal of the map to collect keys to remove.
for (Map.Entry<String, Instant> entry : sessions.entrySet()) {
    if (!entry.getValue().isAfter(cutoff)) {
        expiredIds.add(entry.getKey());
    }
}

// Phase 2: traversal has ended, now update the map.
for (String id : expiredIds) {
    sessions.remove(id);
}

writeExpirationReport(expiredIds);
~~~

In the first phase, the entrySet() iterator is not invalidated because the map undergoes no structural changes. Phase two starts after the loop completes, so that iterator is no longer traversing. The expiredIds list can also be reused for reporting or downstream processing.

If the application only needs to delete based on a simple predicate and does not need auxiliary data, removeIf() typically requires less code. If the collected data serves multiple purposes, the two-phase approach makes the processing order explicit.

## Collecting List Elements: Store Values or Store Indices?

For a List, there are two common collection strategies. The choice depends on whether elements define value-based equals() and whether the application wants to remove all equal elements or only specific positions.

### Collect values, then call removeAll()

~~~java
List<String> names = new ArrayList<>(Arrays.asList(
    "An", "Binh", "An", "Chi"
));
List<String> rejected = new ArrayList<>();

for (String name : names) {
    if (name.equals("An")) {
        rejected.add(name);
    }
}

names.removeAll(rejected);

System.out.println(names); // [Binh, Chi]
~~~

removeAll() removes every element in the target list that equals() an element in the passed collection. In this example, both occurrences of "An" are removed. This is appropriate when the business rule intends to eliminate all elements with matching values.

However, removeAll() does not express removing a single occurrence by identity. If two distinct objects return true for equals(), both may be removed. If you need to remove exact marked positions, collect indices instead.

### Collect indices, then remove from end to beginning

With ArrayList, removing an element shifts subsequent elements to the left. If you store indices to remove and then delete in ascending order, subsequent indices shift and may point to the wrong elements.

The solution is to collect indices in traversal order, then remove from highest index down to lowest:

~~~java
List<String> values = new ArrayList<>(Arrays.asList(
    "keep-1", "drop-A", "keep-2", "drop-B", "keep-3"
));
List<Integer> indexesToRemove = new ArrayList<>();

// Phase 1: identify positions to remove.
for (int i = 0; i < values.size(); i++) {
    if (values.get(i).startsWith("drop-")) {
        indexesToRemove.add(i);
    }
}

// Phase 2: remove from back to front so remaining indices stay unchanged.
for (int i = indexesToRemove.size() - 1; i >= 0; i--) {
    values.remove((int) indexesToRemove.get(i));
}

System.out.println(values); // [keep-1, keep-2, keep-3]
~~~

When removing an element at a higher index, elements at lower indices keep their positions. Hence, the index list collected in phase one remains accurate in phase two. This is useful when position matters or when an audit trail by original index is needed.

On the downside, each ArrayList.remove(index) in the middle of the list may shift many elements. Removing many indices can take O(n²) in the worst case. If you are simply filtering by condition, removeIf() is usually better and allows the implementation to optimize array compaction.

## Comparing the Two Approaches

| Criterion | removeIf() | Collect then update |
|---|---|---|
| Number of phases | Single filtering operation | Two explicit phases |
| Source code | Concise, focused on predicate | Longer, uses auxiliary collection |
| Best suited for | Direct removal conditions | Auditing, multi-step logic, or multiple update types |
| Retaining removed item info | Predicate does not store results by itself | Can retain values, keys, indices, or records |
| Removing by specific position | Not direct | Can collect indices |
| equals() risk | No auxiliary collection needed for matching | removeAll() relies on equals() |
| Extra memory | Usually minimal | Needs storage for items to update |
| Unmodifiable collection | May throw UnsupportedOperationException | Update phase still cannot delete if collection does not support it |

Practical guidance:

- Choose **removeIf()** when the predicate is simple, deletion is the main goal, and the collection is modifiable.
- Choose **collect then update** when you need to record elements, run multi-step checks, delete by index, or update multiple structures after traversal.
- Choose **Iterator.remove()** or **ListIterator.remove()** when the algorithm needs to delete the just-returned element immediately and continue traversing from the current iterator state.
- Choose creating a new collection when the source collection must stay unchanged or an independent filtered result is desired.

## Unmodifiable Collections

Not every collection supports deletion. Some examples:

- List.of(...) returns an unmodifiable list.
- Collections.unmodifiableList(...) returns a view that disallows modifications through that view.
- Arrays.asList(...) has fixed size: elements can be replaced with set(), but elements cannot be added or removed.

Calling removeIf(), removeAll(), or iterator.remove() on a collection that does not support deletion can throw UnsupportedOperationException. If you need a modifiable result, make a copy:

~~~java
List<String> source = List.of(
    "report.tmp", "summary.txt", "cache.tmp"
);

List<String> editable = new ArrayList<>(source);
editable.removeIf(name -> name.endsWith(".tmp"));

System.out.println(source);   // Source unchanged
System.out.println(editable); // [summary.txt]
~~~

Collecting elements and updating later does not magically make an unmodifiable collection mutable. The update phase still requires a collection that supports deletion, or a new result collection must be created.

## Predicate Errors and Atomicity

removeIf() is not a transaction with rollback. The Collection contract does not guarantee that the entire operation will be undone if the predicate throws an exception. How an implementation performs filtering may vary; do not rely on the collection definitely staying intact or definitely being partially deleted when an error occurs.

If a predicate can fail, keep it pure and predictable. Avoid calling external services, writing data, or mutating business state inside the predicate. If all steps must succeed before deleting, collect decisions first, validate the results, and only then update.

Example:

~~~java
List<Order> orders = loadOrders();
List<Order> toArchive = new ArrayList<>();

// Evaluate and collect first.
for (Order order : orders) {
    if (archivePolicy.shouldArchive(order)) {
        toArchive.add(order);
    }
}

// Can validate, log, or check counts before updating.
validateArchiveBatch(toArchive);

// Update only after the decision phase completes.
orders.removeAll(toArchive);
~~~

If validateArchiveBatch() fails, the orders list has not been modified yet. However, if removeAll() fails mid-update, Collection still provides no universal rollback guarantee across implementations. When business requirements demand atomicity, use transactions or build a copy and swap the data via an appropriate commit operation.

## Concurrent Modifications from Multiple Threads

Splitting into two phases prevents our own iterator from being invalidated by changes made by the same loop. It does not guarantee safety if another thread modifies the collection between collection and update.

For example, while traversing a map to collect expired session IDs, another thread might renew a session before the removal phase begins. Simply storing IDs and calling map.remove(id) could delete the newly renewed session.

With ConcurrentMap, you can collect both the observed key and value, then use remove(key, expectedValue) to remove only if the mapping still holds the observed value:

~~~java
ConcurrentMap<String, Instant> sessions = loadConcurrentSessions();
Instant cutoff = Instant.now();
List<Map.Entry<String, Instant>> expired = new ArrayList<>();

for (Map.Entry<String, Instant> entry : sessions.entrySet()) {
    if (!entry.getValue().isAfter(cutoff)) {
        expired.add(new AbstractMap.SimpleImmutableEntry<>(
            entry.getKey(), entry.getValue()
        ));
    }
}

for (Map.Entry<String, Instant> candidate : expired) {
    sessions.remove(candidate.getKey(), candidate.getValue());
}
~~~

remove(key, value) deletes only if the key currently still maps to the expected value. If the session was renewed and its value changed, the call returns false and preserves the new mapping. This is a useful conditional update for ConcurrentMap; it does not turn the entire multi-step workflow into a transaction.

Iterators of some concurrent collections are weakly consistent, meaning they may observe some changes during traversal without throwing ConcurrentModificationException. That does not mean the iterator is a snapshot or that all removal decisions are based on a single consistent point in time. When strong consistency is needed, use locks, transactions, or a snapshot created by an appropriate mechanism.

## Testing Both Update Approaches

Tests should verify the final outcome, the case where no elements match, unmodifiable collections, and index-based collection:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

class CollectionMutationTest {
    @Test
    void removeIfLoaiBoTatCaPhanTuThoaDieuKien() {
        List<String> values = new ArrayList<>(Arrays.asList(
            "keep", "drop-A", "drop-B", "keep-too"
        ));

        boolean changed = values.removeIf(value -> value.startsWith("drop-"));

        assertTrue(changed);
        assertEquals(Arrays.asList("keep", "keep-too"), values);
    }

    @Test
    void removeIfTraFalseNeuKhongCoPhanTuCanXoa() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));

        boolean changed = values.removeIf(value -> value.startsWith("drop-"));

        assertFalse(changed);
        assertEquals(Arrays.asList("A", "B"), values);
    }

    @Test
    void thuThapChiSoVaXoaTuCuoiVeDau() {
        List<String> values = new ArrayList<>(Arrays.asList(
            "drop-1", "keep-1", "drop-2", "keep-2"
        ));
        List<Integer> indexes = new ArrayList<>();

        for (int i = 0; i < values.size(); i++) {
            if (values.get(i).startsWith("drop-")) {
                indexes.add(i);
            }
        }

        for (int i = indexes.size() - 1; i >= 0; i--) {
            values.remove((int) indexes.get(i));
        }

        assertEquals(Arrays.asList("keep-1", "keep-2"), values);
    }

    @Test
    void removeIfKhongDuocHoTroTrenDanhSachBatBien() {
        List<String> values = List.of("A", "B");

        assertThrows(
            UnsupportedOperationException.class,
            () -> values.removeIf(value -> value.equals("A"))
        );
    }
}
~~~

Tests for removeIf() should cover both cases where elements are removed and cases where the predicate matches nothing. For index collection, verify that deleting from back to front preserves the remaining elements properly. If business logic uses removeAll(), add tests for objects with equal equals() to confirm whether all occurrences are meant to be removed.

## Guidelines for Application

- Use removeIf() when the removal condition is clear and the collection supports modification.
- Do not mutate collection structure inside the predicate of removeIf().
- Collect first and update later when auditing, multi-step decisions, keys/identifiers, or specific indices are required.
- Remember that removeAll() relies on equals(); index-based deletion must account for position shifting, typically in descending order.
- Unmodifiable collections must be copied to a modifiable collection or produce a new result.
- Two phases do not create a transaction and do not protect against concurrent modification; use synchronization or conditional operations when needed.
- If you only need to remove the element just returned by an iterator, use iterator.remove() or ListIterator.remove() according to contract.

Both removeIf() and collect-then-update help avoid modifying collection structure through an inappropriate path during traversal. Choose between them based on what information must be retained and how many business steps are involved: use removeIf() for direct filtering; split into two phases when decisions or multiple updates must be coordinated.
