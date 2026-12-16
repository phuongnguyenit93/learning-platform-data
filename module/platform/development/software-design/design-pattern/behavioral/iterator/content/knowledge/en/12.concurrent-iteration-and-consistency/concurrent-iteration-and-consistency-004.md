# Choosing the Right Lock Object When Traversing Synchronized Collection Views

Synchronized wrappers in `Collections` protect individual collection operations with a shared lock. However, iterators, spliterators, and streams do not automatically hold that lock across the entire traversal. Therefore, application code must synchronize the whole traversal on **the exact lock object that the wrapper uses**.

With `Collections.synchronizedList(...)`, the lock object is the returned list wrapper itself. With `Collections.synchronizedMap(...)`, when traversing the `keySet()`, `values()`, or `entrySet()` views, you must lock on the map wrapper, not on the view. Locking on the wrong object creates a separate synchronization scope and fails to protect the shared map structure.

After this lesson, you will be able to:

- Explain why synchronized individual operations still do not protect a traversal.
- Choose the right monitor for `synchronizedList`, `synchronizedSet`, and the views of `synchronizedMap`.
- Identify bugs where code locks on `keySet()`, `entrySet()`, or the backing collection instead of the wrapper.
- Hold the lock throughout the entire traversal and ensure writer threads follow the same policy.
- Create a snapshot under the lock when long data processing is needed outside the synchronized region.
- Test traversing lists and map views according to their contracts.

## 1. Synchronized Wrappers Protect Operations, Not Entire Loops Automatically

`Collections.synchronizedList`, `synchronizedSet`, `synchronizedCollection`, and `synchronizedMap` create wrappers with synchronization. Method calls like `get()`, `put()`, `add()`, or `remove()` are protected by the wrapper using a shared internal monitor.

An iterator loop consists of multiple distinct operations: obtaining the iterator, checking `hasNext()`, calling `next()`, and processing the element. If each call locks only for the duration of that method execution and then releases the lock, another thread can still modify the collection structure between two steps. The traversal is then not protected as a whole unit of work.

For example, the following snippet is not safe merely because `list` is a synchronized wrapper:

```java
List<String> list = Collections.synchronizedList(
    new ArrayList<>(Arrays.asList("An", "Binh", "Chi"))
);

for (String name : list) {
    System.out.println(name);
}
```

The `for-each` loop uses an iterator. The wrapper does not hold its monitor throughout the loop. If another thread adds or removes elements during traversal, the iterator may detect the change and throw `ConcurrentModificationException`, or the application may observe behavior that fails to satisfy its consistency requirements.

The contract of synchronized collections requires calling code to synchronize manually on the collection wrapper while traversing with an iterator, spliterator, or stream. The lock must be held from before traversal begins until the traversal finishes.

## 2. Locking the Wrapper Itself When Traversing a Synchronized List or Set

For a synchronized list, use the list object returned by `Collections.synchronizedList(...)` itself as the monitor:

```java
List<String> list = Collections.synchronizedList(
    new ArrayList<>(Arrays.asList("An", "Binh", "Chi"))
);

synchronized (list) {
    Iterator<String> iterator = list.iterator();
    while (iterator.hasNext()) {
        String name = iterator.next();
        System.out.println(name);
    }
}
```

The lock is held for the entire loop. Another thread calling `list.add(...)` or `list.remove(...)` through the same wrapper must acquire the same monitor, so it will wait until the traversal releases the lock.

The same rule applies to `Collections.synchronizedSet(...)` and `Collections.synchronizedCollection(...)`: lock on the returned collection wrapper itself.

```java
Set<String> names = Collections.synchronizedSet(new HashSet<>());
names.add("An");
names.add("Binh");

synchronized (names) {
    for (String name : names) {
        System.out.println(name);
    }
}
```

Do not create a wrapper and then continue locking on the original backing collection. For example:

```java
List<String> backing = new ArrayList<>();
List<String> synchronizedList = Collections.synchronizedList(backing);

// Wrong: backing's monitor is not the wrapper's internal monitor.
synchronized (backing) {
    for (String value : synchronizedList) {
        System.out.println(value);
    }
}
```

In the standard case, the wrapper uses itself as the mutex. Locking `backing` does not force synchronized methods of `synchronizedList` to wait for that lock. After wrapping a collection, share and use the wrapper as the single access point; avoid continuing to modify the collection through the backing reference.

## 3. When Traversing a Synchronized Map's Views, Lock the Map Wrapper

`Map` provides three primary collection views:

- `keySet()` returns a view of the keys.
- `values()` returns a view of the values.
- `entrySet()` returns a view of the key-value pairs.

These views are backed by the underlying map; they are not independent copies. When the map changes, the contents of the views also change. For a map created with `Collections.synchronizedMap(...)`, you must synchronize on **the map wrapper** when traversing any of those three views.

```java
Map<String, Integer> scores = Collections.synchronizedMap(
    new HashMap<>()
);
scores.put("An", 8);
scores.put("Binh", 9);

// Traverse keySet: lock the map wrapper.
synchronized (scores) {
    for (String key : scores.keySet()) {
        System.out.println(key);
    }
}

// Traverse values: still lock the same map wrapper.
synchronized (scores) {
    for (Integer value : scores.values()) {
        System.out.println(value);
    }
}

// Traverse entrySet: still lock the same map wrapper.
synchronized (scores) {
    for (Map.Entry<String, Integer> entry : scores.entrySet()) {
        System.out.println(entry.getKey() + " = " + entry.getValue());
    }
}
```

The three views may be three distinct objects, but they all represent the data of one map and rely on the mutex of the synchronized map wrapper. Therefore, all traversals must coordinate using the same monitor: `scores`.

| Object Being Traversed | Object That Must Be Locked |
| --- | --- |
| `synchronizedList` directly | List wrapper |
| `synchronizedSet` directly | Set wrapper |
| `synchronizedCollection` directly | Collection wrapper |
| `synchronizedMap.keySet()` | Map wrapper |
| `synchronizedMap.values()` | Map wrapper |
| `synchronizedMap.entrySet()` | Map wrapper |

## 4. Why Is Locking on `keySet()` or `entrySet()` Wrong?

A common mistake is locking on the view being traversed:

```java
Map<String, Integer> scores = Collections.synchronizedMap(new HashMap<>());
Set<String> keys = scores.keySet();

// Wrong: keys is not the synchronized map's mutex.
synchronized (keys) {
    for (String key : keys) {
        System.out.println(key);
    }
}
```

The `synchronized (keys)` block only locks the monitor of the `keys` view object. Operations like `scores.put(...)` or `scores.remove(...)` synchronize on the map wrapper's mutex, not on `keys`'s monitor. Because the two threads do not contend on the same lock, a writer can still modify the map while a reader is traversing.

Similarly, the snippet below is also wrong:

```java
Set<Map.Entry<String, Integer>> entries = scores.entrySet();

// Wrong: locking entrySet instead of the map wrapper.
synchronized (entries) {
    for (Map.Entry<String, Integer> entry : entries) {
        System.out.println(entry);
    }
}
```

The correct way is:

```java
synchronized (scores) {
    for (Map.Entry<String, Integer> entry : scores.entrySet()) {
        System.out.println(entry.getKey() + " = " + entry.getValue());
    }
}
```

Remember: **the object being traversed and the object that needs to be locked can be different**. With a synchronized map view, the view is the source of elements, while the map wrapper is the monitor.

## 5. The Lock Must Encompass the Entire Traversal

Locking only when creating the iterator is insufficient:

```java
Iterator<String> iterator;
synchronized (list) {
    iterator = list.iterator();
}

// Wrong: the lock was released before elements were traversed.
while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Locking individual `hasNext()` or `next()` calls separately also does not protect the entire traversal. A writer thread can interleave between two lock acquisitions and modify the collection. You must hold the same monitor across the entire block that creates and uses the iterator:

```java
synchronized (list) {
    Iterator<String> iterator = list.iterator();
    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
```

For a map view, use the map wrapper for the entire block:

```java
synchronized (scores) {
    Iterator<Map.Entry<String, Integer>> iterator =
        scores.entrySet().iterator();

    while (iterator.hasNext()) {
        Map.Entry<String, Integer> entry = iterator.next();
        process(entry.getKey(), entry.getValue());
    }
}
```

Writer threads must also modify the map through the same synchronized wrapper or obey the same monitor. If a thread retains a reference to the backing map and modifies it directly without locking the wrapper, the synchronization rule has been broken.

## 6. Synchronizing Streams and Spliterators

The synchronized collection contract also requires synchronization when traversing via `Spliterator` or `Stream`, not only with iterators and `for-each`. With a sequential stream, hold the wrapper's monitor while the terminal operation executes:

```java
synchronized (scores) {
    scores.entrySet().stream()
        .forEach(entry -> System.out.println(
            entry.getKey() + " = " + entry.getValue()
        ));
}
```

`parallelStream()` requires separate consideration. A `synchronized` block keeps holding the monitor on the calling thread while the terminal operation waits for tasks to complete, so writers obeying the same monitor cannot modify the collection during that interval. However, worker threads do not own that monitor themselves; if a pipeline callback invokes a method on the synchronized wrapper itself, a worker may block waiting for the monitor that the calling thread is holding while waiting for the worker to finish. To avoid this kind of dependency and shorten lock hold time, a clearer approach is to create a snapshot under the lock and process the snapshot in parallel outside.

## 7. Reducing Lock Hold Time with a Snapshot

Holding the lock throughout the entire traversal guarantees that threads obeying the same lock do not modify the collection while reading. However, if processing each element takes a long time, holding the lock for long periods can force writers to wait too long.

One option is to copy the data while holding the lock, then process the copy outside:

```java
List<String> snapshot;
synchronized (list) {
    snapshot = new ArrayList<>(list);
}

// Process outside the lock; writers can continue working with the original list.
for (String value : snapshot) {
    process(value);
}
```

For a map, if a snapshot of key-value pairs is needed, copy both keys and values while holding the map wrapper lock:

```java
List<Map.Entry<String, Integer>> snapshot = new ArrayList<>();
synchronized (scores) {
    for (Map.Entry<String, Integer> entry : scores.entrySet()) {
        snapshot.add(new AbstractMap.SimpleImmutableEntry<>(
            entry.getKey(), entry.getValue()
        ));
    }
}

// The snapshot no longer depends on the original map's entry view.
for (Map.Entry<String, Integer> entry : snapshot) {
    process(entry.getKey(), entry.getValue());
}
```

This is a shallow snapshot: a new list or new entries are created, but if keys or values are mutable objects, the copy still holds references to those objects. If a deep snapshot is needed, the application must define how to copy element objects.

The snapshot represents the data at the moment copying finishes under the lock. Subsequent changes to the original collection do not alter the snapshot's structure. In return, the snapshot carries an O(n) memory cost and does not automatically reflect new data.

## 8. Choosing the Right Consistency Policy

Synchronized wrappers are one option for serializing access through a shared monitor. They are not the only choice for every workload.

| Solution | Traversal Method | Suitable When |
| --- | --- | --- |
| `Collections.synchronizedList/Map` | Lock the wrapper across the entire traversal | A single shared lock is needed and collection operations should be protected |
| Custom snapshot | Copy under lock, traverse copy outside lock | Stable data is needed during long processing |
| `CopyOnWriteArrayList` | Iterator traverses a snapshot taken at creation time | Read-heavy, write-rare, and it is acceptable for iterators not to see new changes |
| `ConcurrentHashMap` | Weakly consistent iterator | Concurrent access is needed with a traversal policy that permits observing partial changes |

`CopyOnWriteArrayList`'s iterator does not support `remove()`, `set()`, or `add()`; those operations throw `UnsupportedOperationException`. `ConcurrentHashMap`'s iterator is weakly consistent: it is not a single point-in-time snapshot and does not fail-fast in the manner of an ordinary `HashMap`. Choose the solution based on consistency requirements, read/write ratio, and memory cost.

## 9. Locking Design Rules and Avoiding Deadlocks

For locking to be effective, all threads must agree on the same monitor object:

1. Create the synchronized wrapper once and share that exact wrapper.
2. When traversing a list/set/collection wrapper, lock the corresponding wrapper.
3. When traversing `keySet()`, `values()`, or `entrySet()` of a synchronized map, lock the map wrapper.
4. Do not modify the backing collection via a raw reference outside the wrapper.
5. Keep locks held only as briefly as necessary; if processing is slow, consider a snapshot.

If an operation needs to lock multiple collections, all threads must acquire locks in the same fixed order. Two threads acquiring locks in opposite orders can wait on each other and cause a deadlock. You should also avoid invoking callbacks or uncontrolled external code while holding a lock, as a callback might perform slow work or attempt to acquire other locks.

## 10. Testing Correct Object Locking

Tests should clearly demonstrate how to traverse each wrapper type and how to create a snapshot. Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.AbstractMap;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class SynchronizedCollectionIterationTest {
    @Test
    void traversesSynchronizedListWhileHoldingListMonitor() {
        List<String> list = Collections.synchronizedList(
            new ArrayList<>(Arrays.asList("A", "B", "C"))
        );
        List<String> visited = new ArrayList<>();

        synchronized (list) {
            for (String value : list) {
                visited.add(value);
            }
        }

        assertEquals(Arrays.asList("A", "B", "C"), visited);
    }

    @Test
    void traversesAllMapViewsWhileHoldingMapMonitor() {
        Map<String, Integer> map = Collections.synchronizedMap(
            new LinkedHashMap<>()
        );
        map.put("A", 1);
        map.put("B", 2);

        List<String> keys = new ArrayList<>();
        List<Integer> values = new ArrayList<>();
        List<String> entries = new ArrayList<>();

        synchronized (map) {
            for (String key : map.keySet()) {
                keys.add(key);
            }
            for (Integer value : map.values()) {
                values.add(value);
            }
            for (Map.Entry<String, Integer> entry : map.entrySet()) {
                entries.add(entry.getKey() + "=" + entry.getValue());
            }
        }

        assertEquals(Arrays.asList("A", "B"), keys);
        assertEquals(Arrays.asList(1, 2), values);
        assertEquals(Arrays.asList("A=1", "B=2"), entries);
    }

    @Test
    void snapshotEntriesRemainStableAfterMapChanges() {
        Map<String, Integer> map = Collections.synchronizedMap(
            new LinkedHashMap<>()
        );
        map.put("A", 1);
        map.put("B", 2);

        List<Map.Entry<String, Integer>> snapshot = new ArrayList<>();
        synchronized (map) {
            for (Map.Entry<String, Integer> entry : map.entrySet()) {
                snapshot.add(new AbstractMap.SimpleImmutableEntry<>(
                    entry.getKey(), entry.getValue()
                ));
            }
        }

        map.put("C", 3);
        map.remove("A");

        assertEquals(2, snapshot.size());
        assertEquals("A=1", snapshot.get(0).getKey() + "=" + snapshot.get(0).getValue());
        assertEquals("B=2", snapshot.get(1).getKey() + "=" + snapshot.get(1).getValue());
    }
}
```

The tests above confirm that data is read inside the appropriate lock block and that the snapshot does not depend on structural changes made after copying. When testing multi-thread coordination, use `CountDownLatch` or `CyclicBarrier` to control ordering rather than relying on `sleep()` and accidental scheduling.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Traversing a synchronized collection without locking | A writer thread can interleave between traversal steps | Lock the wrapper across the entire traversal |
| Locking `keySet()` or `entrySet()` of a synchronized map | Wrong monitor locked; writers can still modify the map | Lock the map wrapper |
| Locking the backing collection prior to wrapping | Does not use the same mutex as the wrapper | Lock the returned wrapper object |
| Locking only when creating the iterator | Lock is released before the iterator reads elements | Hold the lock until the loop completes |
| Locking only each individual `next()` call | Writers can interleave between calls | Lock the entire traversal operation |
| Using `parallelStream()` under the caller's monitor | Worker threads do not automatically own that monitor | Create a snapshot under the lock and process in parallel outside the lock |
| Holding the lock too long for business processing | Writers must wait, reducing responsiveness | Copy a snapshot and process outside the lock |
| Treating fail-fast as a synchronization mechanism | Does not guarantee safety across threads | Use the proper monitor or an appropriate concurrent collection |

When traversing views of a synchronized collection, identify the object that owns the mutex before writing the loop. For a list or set wrapper, lock that wrapper itself. For `keySet()`, `values()`, and `entrySet()` of a synchronized map, lock the map wrapper. Hold the lock throughout the traversal so write operations obey the same monitor; if you do not want to hold the lock long, create a snapshot inside the synchronized region and process the copy outside.
