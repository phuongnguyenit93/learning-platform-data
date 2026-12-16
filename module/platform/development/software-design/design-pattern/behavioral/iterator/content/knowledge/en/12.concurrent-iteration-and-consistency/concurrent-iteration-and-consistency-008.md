# ConcurrentHashMap: Weakly Consistent Iterators and Change Visibility

## Lesson Objectives

**ConcurrentHashMap<K, V>** allows multiple threads to read and update a map without locking the entire map for every operation. Iterators obtained from views such as **keySet()**, **values()**, and **entrySet()** are designed to operate while the map may continue changing.

The iterator of `ConcurrentHashMap` is **weakly consistent**. It does not create an immutable snapshot at the exact moment **iterator()** is called. The traversal reflects the state of the table at some point at or after the iterator was created; it may observe some updates occurring after that point, but does not guarantee observing all ongoing updates.

In the Iterator module, the goal is to allow client code to traverse elements sequentially without knowing the internal storage structure. With `ConcurrentHashMap`, you must understand the iterator's consistency policy to properly interpret data seen while other threads add, update, or remove mappings.

After this lesson, you will be able to:

- Explain the weakly consistent iterator of `ConcurrentHashMap`.
- Distinguish weakly consistent iterators from fail-fast iterators and snapshot iterators.
- Describe which changes may or may not be observed after an iterator is created.
- Traverse keys, values, and entries while the map is being updated.
- Understand the limits of happens-before guarantees for mappings and objects stored as values.
- Write tests that do not assume an iterator must see every concurrent update.

The examples use Java 11 or later. The testing section uses JUnit 5.

## 1. ConcurrentHashMap and Its Iterators

**ConcurrentHashMap** is an implementation of **ConcurrentMap** and **Map**. It supports concurrent read and update operations on mappings. Common methods include:

- **put(key, value)**: adds or replaces the mapping for a key.
- **get(key)**: reads the value corresponding to a key.
- **remove(key)**: removes a mapping.
- **putIfAbsent(key, value)**: adds a mapping if the key is not yet present.
- **computeIfAbsent(key, function)**: computes a value when the key is absent.
- **entrySet()**, **keySet()**, **values()**: provide views for traversing data.

Example:

~~~java
ConcurrentHashMap<String, Integer> scores =
        new ConcurrentHashMap<>();

scores.put("An", 8);
scores.put("Bình", 9);
scores.put("Chi", 7);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
~~~

`for-each` over **entrySet()** uses the view's iterator. This iterator can traverse while other threads continue updating the map.

`ConcurrentHashMap` provides weakly consistent iterators:

- The iterator does not throw **ConcurrentModificationException** solely because the map is updated concurrently.
- The iterator reflects the state of the map at some point at or after iterator creation.
- The iterator may see some mappings added or updated after it was created.
- The iterator may also miss changes occurring after creation time.
- The result is not an atomic snapshot of the entire map at a single point in time.

That last point is critical: a single traversal can observe mappings from different moments in time. The full result must not be treated as a single consistent snapshot of the map.

## 2. What Does Weakly Consistent Mean?

Consider an initial map:

~~~text
{A=1, B=2, C=3}
~~~

The main thread creates an iterator:

~~~java
Iterator<Map.Entry<String, Integer>> iterator =
        map.entrySet().iterator();
~~~

Afterward, another thread modifies the map:

~~~java
map.put("D", 4);
map.remove("B");
map.put("C", 30);
~~~

As the main thread continues traversing, the iterator may observe some changes or miss them. For example, depending on timing and how the iterator progresses across regions of the table, the result may include the new mapping D, may still return the removed B, or may return the old or new value of C.

These are possibilities illustrating the weakly consistent policy, not outcomes a program is permitted to rely on deterministically. There is no guarantee that the iterator must see D, must skip B, or must see C=30.

This can be summarized:

| Situation | Weakly Consistent Iterator |
|---|---|
| Map does not change during traversal | Traverses existing mappings according to the view's contract |
| New mapping added after iterator creation | May or may not be observed |
| Mapping removed after iterator creation | May still be observed if traversal already passed or is passing through that region |
| Value replaced after iterator creation | May observe a value at a point consistent with the traversal |
| Map continues changing | The iterator can keep traversing and does not throw `ConcurrentModificationException` solely for those updates |
| Exact whole-map snapshot at one point in time needed | This iterator does not provide that guarantee |

Do not write tests requiring a mapping added after iterator creation to definitely appear in the results. Nor should you require a removed mapping to definitely disappear from an ongoing traversal. Both exceed the iterator's guarantees.

## 3. Example: Updating the Map After Creating an Iterator

The following example creates the iterator first, then modifies the map, and then continues traversing:

~~~java
import java.util.Iterator;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public class WeaklyConsistentExample {
    public static void main(String[] args) {
        ConcurrentHashMap<String, Integer> map =
                new ConcurrentHashMap<>();

        map.put("A", 1);
        map.put("B", 2);
        map.put("C", 3);

        Iterator<Map.Entry<String, Integer>> iterator =
                map.entrySet().iterator();

        map.put("D", 4);
        map.remove("B");
        map.put("C", 30);

        while (iterator.hasNext()) {
            Map.Entry<String, Integer> entry = iterator.next();
            System.out.println(
                    entry.getKey() + "=" + entry.getValue()
            );
        }

        System.out.println("Current map: " + map);
    }
}
~~~

The program does not need to lock the whole map to traverse. The iterator does not throw **ConcurrentModificationException** just because **put()** and **remove()** occurred after the iterator was created.

However, you cannot rely on a specific order or exact result set for what is printed from the iterator. The **Current map** line printed after the updates in this sequential example reflects the map state after those statements; the list of traversed entries need not match the final state.

The example highlights two different questions:

- **What did the iterator observe during traversal?** The result depends on when the iterator was created and what updates occurred during traversal.
- **What does the map contain after updates finish?** You can query the map after update operations complete to inspect current state.

Do not use iterator results as an exact report of the map's final state while the map is still changing.

## 4. Observing Changes While Two Threads Are Active

A practical scenario is one thread traversing entries for display or aggregation while another thread adds and removes mappings.

~~~java
import java.util.Iterator;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public class ConcurrentTraversalExample {
    public static void main(String[] args) throws InterruptedException {
        ConcurrentHashMap<Integer, String> users =
                new ConcurrentHashMap<>();

        users.put(1, "An");
        users.put(2, "Bình");
        users.put(3, "Chi");

        Iterator<Map.Entry<Integer, String>> iterator =
                users.entrySet().iterator();

        Thread updater = new Thread(() -> {
            users.put(4, "Dũng");
            users.put(2, "Bình mới");
            users.remove(1);
        });

        updater.start();

        while (iterator.hasNext()) {
            Map.Entry<Integer, String> entry = iterator.next();
            System.out.println(
                    entry.getKey() + " -> " + entry.getValue()
            );
        }

        updater.join();

        System.out.println("State after updater finishes:");
        users.forEach((id, name) ->
                System.out.println(id + " -> " + name)
        );
    }
}
~~~

While the iterator is active, the **updater** thread mutates the map. The traversal may reflect some updates, but the program must not assume deterministically that:

- ID 4 will appear in the iterator.
- ID 1 will definitely not appear.
- ID 2 will definitely carry value "Bình mới".
- The traversed set of entries forms a consistent map state at a single point in time.

After **updater.join()** completes, the updater thread's operations have finished. Traversing the map at the end of the example happens after those updates, so it can observe the state established after the thread completes.

If every update event must be processed accurately, record events using a separate mechanism such as a message queue or change log. A weakly consistent iterator is not an event log and does not guarantee every change is reported to the traverser.

## 5. Not a Snapshot Iterator

A snapshot iterator traverses data captured at a specific point in time. Changes after the capture point do not appear in that snapshot.

`ConcurrentHashMap`'s iterator has a different contract:

- It does not copy the entire map when the iterator is created.
- It may observe changes occurring after creation.
- It does not guarantee seeing every change.
- It does not provide an atomic snapshot of the entire map.

Comparison:

| Characteristic | ConcurrentHashMap iterator | Snapshot iterator |
|---|---|---|
| Copies all data | No | Typically yes |
| Observes updates after creation | Possibly | No |
| Reflects state at a single capture time | Not guaranteed | Yes |
| Can continue when source changes | Yes | Traverses snapshot data |
| Snapshot creation cost | No whole-map copying overhead | Incurs cost to create and store snapshot |

Example of an application-created snapshot:

~~~java
import java.util.AbstractMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collectors;

ConcurrentHashMap<String, Integer> source =
        new ConcurrentHashMap<>();

source.put("A", 1);
source.put("B", 2);

List<Map.Entry<String, Integer>> snapshot =
        source.entrySet().stream()
                .map(entry -> new AbstractMap.SimpleImmutableEntry<>(
                        entry.getKey(),
                        entry.getValue()
                ))
                .collect(Collectors.toList());
~~~

The snippet above illustrates the idea of creating a copied list of key/value pairs for independent traversal afterward, using APIs available since Java 11. This is a **shallow snapshot**: key/value pairs are recreated, but objects stored as values are not deep-copied.

Note: creating a snapshot from a `ConcurrentHashMap` that is actively being updated does not automatically guarantee the captured list corresponds to a single atomic point in time. Entries can be read at different points in time. If the domain requires a whole-map consistent snapshot, coordinate updates and data capture with an appropriate synchronization mechanism or data versioning.

## 6. Not a Fail-Fast Iterator

Fail-fast iterators are commonly used by collections like **ArrayList** and **HashMap** in ordinary usage. If the collection is structurally modified from outside the iterator, the iterator may throw **ConcurrentModificationException**.

`ConcurrentHashMap` is designed for concurrent updates, so its iterators do not use that fail-fast policy.

~~~java
Map<Integer, String> ordinaryMap = new HashMap<>();
ordinaryMap.put(1, "A");
ordinaryMap.put(2, "B");

Iterator<Integer> failFast = ordinaryMap.keySet().iterator();

ordinaryMap.put(3, "C");

// With HashMap, the next iterator operation may throw
// ConcurrentModificationException.
~~~

Comparison:

| Characteristic | Fail-fast iterator | ConcurrentHashMap iterator |
|---|---|---|
| Policy when source is structurally modified | May throw `ConcurrentModificationException` | Does not throw this exception solely due to concurrent updates |
| Can continue while map changes | Must not rely on it | Yes |
| Guarantees seeing all updates | Not applicable | No |
| Is a snapshot | No | No |
| Purpose | Detect improper collection modification bugs | Support traversal in concurrent update environments |

Fail-fast is a best-effort bug-detection mechanism, not a synchronization lock. Weakly consistent is a different traversal contract, not a "less strict" version of fail-fast.

## 7. Per-Key Visibility and Happens-Before

In addition to concurrent traversal, `ConcurrentHashMap` provides memory consistency guarantees.

Under the `ConcurrentMap` contract, actions in a thread prior to placing an object into a map as a key or value **happen-before** actions subsequent to the access or removal of that object in another thread after the object is found via the map.

With `ConcurrentHashMap`, an update operation for a key has a happens-before relationship with a non-null retrieval for the same key if that retrieval reports the updated value.

Example:

~~~java
final class Configuration {
    final String endpoint;
    final int timeoutSeconds;

    Configuration(String endpoint, int timeoutSeconds) {
        this.endpoint = endpoint;
        this.timeoutSeconds = timeoutSeconds;
    }
}

ConcurrentHashMap<String, Configuration> configs =
        new ConcurrentHashMap<>();

// Writer thread:
Configuration config =
        new Configuration("https://service.example", 10);

configs.put("service", config);

// Reader thread:
Configuration found = configs.get("service");

if (found != null) {
    System.out.println(found.endpoint);
    System.out.println(found.timeoutSeconds);
}
~~~

If the reader thread receives the object from **get()**, initialization actions occurring before the object was placed into the map are safely published through `ConcurrentMap`'s synchronization mechanism.

However, this guarantee does not make every object stored in the map safe to mutate after publication. If one thread continues modifying mutable fields of the object while another thread reads them, you need **volatile**, atomic types, locks, or an appropriate immutable design.

Also distinguish the guarantee for a single per-key retrieval from the consistency of an entire traversal. A weakly consistent iterator does not create an atomic read transaction across all mappings. Do not infer that all returned entries belong to the same whole-map version.

## 8. ConcurrentHashMap Does Not Allow Null Keys or Values

**ConcurrentHashMap** does not allow **null** as a key or value:

~~~java
ConcurrentHashMap<String, String> map =
        new ConcurrentHashMap<>();

map.put(null, "value"); // Throws NullPointerException
map.put("key", null);   // Throws NullPointerException
~~~

This rule matters when interpreting lookup results. With `ConcurrentHashMap`, **get(key) == null** indicates there is no mapping for that key at the time of lookup; it is not a validly stored null value.

The iterators of **keySet()**, **values()**, and **entrySet()** therefore never return null keys or values from valid mappings.

If the application needs to represent "no value" as a data state, use a sentinel object, **Optional** at an appropriate API layer, or a data type representing state explicitly. Do not use null as a value in `ConcurrentHashMap`.

## 9. ConcurrentHashMap Iterators and Sharing Across Threads

The map supports concurrent operations, but that does not mean you should share a single iterator instance across multiple threads concurrently calling **hasNext()** and **next()**.

An iterator is designed to be used by one thread at a time. If multiple threads call methods on one iterator simultaneously, traversal progress state will suffer contention and the outcome is undefined under normal usage.

If multiple threads need to traverse simultaneously, create a separate iterator for each thread:

~~~java
Iterator<Integer> first = map.keySet().iterator();
Iterator<Integer> second = map.keySet().iterator();
~~~

The two iterators have independent cursors and observe the same map. Because the map can change while each traversal runs, the two iterators do not necessarily return the exact same set of elements.

If the requirement is to partition work for parallel processing, consider **ConcurrentHashMap.forEach()**, bulk operations, or an appropriate **Spliterator** and **Stream**. Those APIs also have their own consistency contracts; do not assume they create an atomic snapshot.

## 10. When Is a Weakly Consistent Iterator Appropriate?

A weakly consistent iterator is useful when an application needs to traverse data while other threads still update the map and can accept results that do not reflect a single exact point in time.

Suitable examples:

- Displaying service status lists on a dashboard where the next refresh will update again.
- Traversing active sessions to perform idempotent maintenance tasks.
- Generating near-real-time reports where data may acceptably change during collection.
- Traversing a handler registry while the system continues registering or unregistering handlers.

Unsuitable examples without additional mechanisms:

- Summing account balances that must reconcile to a single exact transaction instant.
- Creating backups requiring all mappings to belong to one consistent version.
- Checking a whole-map invariant where even a single mismatched mapping causes a business error.
- Processing every update event without missing any change.

For requirements needing stronger consistency, design an application-level snapshot or synchronization protocol. Do not try to infer atomic state from a weakly consistent traversal.

## 11. Testing Without Assuming the Iterator Must See Every Change

Tests for `ConcurrentHashMap` must verify the guarantees the API actually provides. Do not require an iterator to always see new mappings or always omit mappings removed after the iterator was created.

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.Test;

class ConcurrentHashMapIteratorTest {

    @Test
    void iteratorCanContinueAfterMapChanges() {
        ConcurrentHashMap<Integer, String> map =
                new ConcurrentHashMap<>();

        map.put(1, "A");
        map.put(2, "B");
        map.put(3, "C");

        Iterator<Map.Entry<Integer, String>> iterator =
                map.entrySet().iterator();

        map.put(4, "D");
        map.remove(2);
        map.put(3, "C-updated");

        List<Integer> observedKeys = new ArrayList<>();

        assertDoesNotThrow(() -> {
            while (iterator.hasNext()) {
                observedKeys.add(iterator.next().getKey());
            }
        });

        assertTrue(map.containsKey(1));
        assertFalse(map.containsKey(2));
        assertEquals("D", map.get(4));

        // Do not assert that observedKeys must include or omit a key
        // modified after the iterator was created.
    }

    @Test
    void stableMapCanBeTraversedNormally() {
        ConcurrentHashMap<String, Integer> map =
                new ConcurrentHashMap<>();

        map.put("A", 1);
        map.put("B", 2);
        map.put("C", 3);

        List<String> keys = new ArrayList<>();
        map.keySet().forEach(keys::add);

        assertEquals(3, keys.size());
        assertTrue(keys.containsAll(List.of("A", "B", "C")));
    }

    @Test
    void concurrentHashMapRejectsNullKeysAndValues() {
        ConcurrentHashMap<String, String> map =
                new ConcurrentHashMap<>();

        assertThrows(NullPointerException.class,
                () -> map.put(null, "value"));

        assertThrows(NullPointerException.class,
                () -> map.put("key", null));
    }

    @Test
    void independentIteratorsHaveIndependentTraversalState() {
        ConcurrentHashMap<Integer, String> map =
                new ConcurrentHashMap<>();

        map.put(1, "A");
        map.put(2, "B");

        Iterator<Integer> first = map.keySet().iterator();
        Iterator<Integer> second = map.keySet().iterator();

        assertNotSame(first, second);
        assertTrue(first.hasNext());
        assertTrue(second.hasNext());

        first.next();

        // Advancing the first iterator does not consume the second iterator's element.
        assertTrue(second.hasNext());
    }
}
~~~

The first test creates an iterator and then modifies the map. It verifies that traversal can continue without requiring a specific outcome for the changed mappings. Assertions on the map check the state after those sequential updates complete, rather than inferring that state from the iterator.

The second test runs on a stable map, so it can assert that all present keys are traversed. The third test verifies the no-null rule. The last test verifies that two calls to **iterator()** produce two independent traversal objects.

If writing tests with real concurrent threads, use **CountDownLatch**, **CyclicBarrier**, or an equivalent synchronization tool to control the starting point. Even with controlled ordering, do not assert that the iterator must observe a specific update if the contract does not guarantee it.

## 12. Common Misconceptions

- **"Weakly consistent means the iterator always sees the latest update."** False. It may see some updates after creation, but is not guaranteed to see all of them.
- **"The iterator is a snapshot."** False. The iterator does not copy the whole map and does not represent a single atomic state.
- **"A ConcurrentHashMap iterator can throw ConcurrentModificationException on updates."** No. Concurrent updates do not cause this iterator to throw that fail-fast exception.
- **"No exception thrown means the traversal is completely exact."** False. The output may reflect states from different moments in time.
- **"The map is thread-safe, so value objects are also thread-safe."** False. The map protects mapping operations; mutable state inside values requires its own safety mechanisms.
- **"A single iterator can be shared across multiple threads."** Should not be done. Each iterator is designed for use by one thread at a time.
- **"Iterator output can serve as a complete log of all changes."** False. A weakly consistent iterator does not guarantee observing every update event.
- **"ConcurrentHashMap allows nulls just like HashMap."** False. `ConcurrentHashMap` does not accept null keys or null values.

## 13. Checklist When Using a ConcurrentHashMap Iterator

1. Can the application tolerate traversal results reflecting states at different points in time?
2. Is it assuming the iterator must see every mapping added after creation?
3. Is it assuming a mapping removed after iterator creation will definitely vanish from the traversal?
4. Is a weakly consistent iterator being confused with a snapshot?
5. Is the absence of `ConcurrentModificationException` being confused with a whole-map consistency guarantee?
6. If data at an exact point in time is needed, has an appropriate snapshot or synchronization been designed?
7. If values are mutable objects, do updates inside those objects have their own visibility and synchronization mechanisms?
8. Is each iterator used by one thread at a time?
9. Is any logic relying on null as a key or value?
10. Do tests avoid asserting that modified mappings must appear or disappear in the iterator?

## Self-Assessment

1. What consistency property does `ConcurrentHashMap`'s iterator have?
2. Why might the iterator observe some changes that occur after it is created?
3. Why cannot the result of a single traversal be treated as an atomic snapshot of the whole map?
4. Does a `ConcurrentHashMap` iterator throw `ConcurrentModificationException` when the map is updated concurrently?
5. If a mapping is added after an iterator is created, can the program assert that the iterator will return that mapping?
6. What does the per-key happens-before guarantee mean when an object is placed into the map and later retrieved by another thread?
7. Why does `ConcurrentHashMap` not automatically make mutable fields inside values safe for multithreaded access?
8. Why should a single iterator not be shared across multiple threads calling `next()` concurrently?
9. When the domain requires whole-map state at an exact point in time, what additional mechanism is needed?
10. Why is a weakly consistent iterator unsuitable as a complete log of update events?

**Answer Key:** `ConcurrentHashMap`'s iterator is weakly consistent: it reflects the state of the map at some point at or after creation, may see some subsequent updates, but does not guarantee seeing all of them. It does not create an atomic snapshot and does not throw `ConcurrentModificationException` solely because the map is updated concurrently. A new mapping may or may not be observed. The per-key happens-before guarantee safely publishes actions prior to inserting an object into the map to a non-null retrieval reporting that mapping; mutable changes after publication still require separate synchronization. Each iterator should only be used by one thread at a time. If a whole-map snapshot or complete log is needed, a separate data-capture, synchronization, or event-recording mechanism must be designed.
