# Confusing Fail-Fast with Thread Safety or Using Unjustified Retry Loops

Fail-fast iterators help detect certain structural changes occurring while traversing a collection. When an iterator detects that state no longer matches the version it recorded, it may throw `ConcurrentModificationException` (CME). This mechanism is useful for finding iterator usage bugs, but it does not synchronize access, does not prevent other threads from modifying data, and does not guarantee that every modification is detected.

A common design mistake is treating CME as proof that a collection is protected from race conditions, or catching the exception and re-running the loop until no error occurs. Both approaches place unwarranted expectations on fail-fast. When reviewing an Iterator design, clearly determine who is allowed to modify the collection, which data version readers need to see, and whether the task can be safely retried.

## What Does Fail-Fast Actually Mean?

Fail-fast iterators typically record a marker of the collection's structure when created. For collections like `ArrayList`, the internal marker is usually represented by a structural modification counter. If the collection has elements added or removed outside the iterator, a subsequent operation on the iterator can detect that the marker changed and throw CME.

The name `ConcurrentModificationException` easily leads readers to think multiple threads are required for the exception to occur. In reality, improper modification can come from the very thread doing the traversal:

```java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));

for (String name : names) {
    if (name.startsWith("B")) {
        names.remove(name); // structurally modifies collection outside iterator
    }
}
```

The for-each loop uses an iterator underneath. Calling `names.remove()` mutates the collection directly while the iterator is still active. With an implementation like `ArrayList`, this three-element example may even finish without throwing CME: after removing `Binh`, the next read position may equal the new size, causing `hasNext()` to return `false` before the iterator checks the modification marker. If another element remained for `next()` to be called, the implementation could detect the change on that call. This detail depends on the implementation; the fail-fast contract does not guarantee an exception always occurs. Not seeing CME does not prove the collection modification is safe.

If the goal is to remove elements during traversal, use `Iterator.remove()`:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.startsWith("B")) {
        iterator.remove();
    }
}
```

The removal goes through the active iterator itself, allowing the implementation to update traversal state accordingly. For collections supporting bulk operations, `removeIf()` can also express filtering and removal intent clearly:

```java
names.removeIf(name -> name.startsWith("B"));
```

Both approaches handle removal according to the collection's contract. They do not by themselves make the collection safe when accessed concurrently by multiple threads.

## Fail-Fast Is Not a Synchronization Mechanism

Fail-fast is a best-effort bug-detection mechanism. Java documentation specifies that unsynchronized modification detection cannot be guaranteed in all cases; correct programs must not rely on CME reliably occurring. Therefore, "not seeing CME" cannot be used to conclude that:

- No other thread modified the collection.
- The iterator always reads a consistent data snapshot.
- Elements already read were not modified during processing.
- Collection operations are atomic or ordered across threads.
- The program has no race conditions or memory visibility bugs.

A collection's internal version counter is also not a lock. It does not retain data ownership throughout traversal, does not force other threads to wait, and does not replace the happens-before relationship provided by Java synchronization primitives.

Even when a collection detects a structural modification, the exception only signals that the iterator cannot continue under its initial assumptions. It does not roll back work performed before the exception occurred and does not restore the collection to its prior state.

## Why Catch-CME Retry Loops Are Usually Wrong

A frequently seen workaround is catching CME and repeating the entire operation:

```java
while (true) {
    try {
        for (Order order : sharedOrders) {
            sendReminder(order);
        }
        break;
    } catch (ConcurrentModificationException ex) {
        // Retry the entire traversal.
    }
}
```

This retry loop lacks enough information to know which parts already completed. If `sendReminder()` sent notifications for some orders before the iterator threw CME, the next attempt may resend those notifications. If the task writes data, debits funds, creates orders, or emits events, re-running can produce duplicate side effects.

Retrying also does not produce a consistent snapshot. The collection can keep changing during the new run; an element may have been added, removed, or modified in content. Under continuous writes, the loop can fail repeatedly and never finish. Adding `sleep()` or capping attempt counts only changes frequency or waiting limits; it does not establish which data constitutes the valid business input.

Several risks to spot during review:

| Approach | Risk |
|---|---|
| Catch CME and keep using the old iterator | The iterator is invalidated under the fail-fast contract; subsequent calls may keep failing |
| Create a new iterator and restart from the beginning | Already-processed elements may be processed again |
| Re-run the remainder using old indices | The collection may have shifted positions, so indices no longer point to the same elements |
| Infinite retry until CME stops | May make no progress if the collection is continuously mutated |
| Treat a non-throwing run as consistent success | Best-effort fail-fast provides no snapshot or synchronization guarantee |

Retry can be considered only when the application has an explicit retry protocol: each attempt's input data is well-defined, side effects are idempotent or deduplicated by key, attempt counts are bounded, and stop conditions are specified. Merely catching CME provides none of those properties.

## Choosing an Access Policy Based on Data Requirements

Before choosing an Iterator or collection, answer: during traversal, are writers allowed to modify data, and what do readers need to see?

### A Consistent Traversal While Holding a Lock

If the collection must be traversed while disallowing other operations from changing structure, use the same lock for both traversal and all write operations. With `Collections.synchronizedList`, documentation requires synchronizing on the list object itself during traversal:

```java
List<String> sharedNames = Collections.synchronizedList(
        new ArrayList<>(List.of("An", "Binh", "Chi")));

synchronized (sharedNames) {
    Iterator<String> iterator = sharedNames.iterator();
    while (iterator.hasNext()) {
        process(iterator.next());
    }
}
```

Wrapper methods synchronize individual operations. The `synchronized` block above holds the lock for the entire traversal, so operations through the wrapper must wait until the block ends. Every other access path to the collection must follow the same policy; do not retain and directly mutate the underlying list outside the wrapper.

Holding a lock while processing each element can make writer threads wait for a long time, especially if `process()` performs I/O or calls external services. Whenever possible, copy the data under the lock and process the copy outside the lock.

### Taking a Snapshot and Processing Outside the Lock

If business logic accepts processing data as of capture time, create a copy inside the guarded region and iterate over the copy:

```java
List<String> snapshot;
synchronized (sharedNames) {
    snapshot = new ArrayList<>(sharedNames);
}

for (String name : snapshot) {
    process(name);
}
```

In this example, `sharedNames` is the synchronized list from the previous section. Copying occurs under the same lock used by write operations through the wrapper. After copying, other threads can modify the original list without invalidating the iterator over `snapshot`. The snapshot is a shallow copy: if elements are mutable objects, references in the copy still point to the same objects. If a snapshot of internal object state is also needed, use immutable objects or copy data per the business contract.

Do not copy an `ArrayList` being mutated by multiple threads without synchronization and assume the copy is always safe. Creating the snapshot itself also requires a protection mechanism consistent with all writers.

### Choosing Dedicated Concurrent or Snapshot Collections

Some collections have iterator contracts designed for concurrent access:

| Structure | Traversal behavior | Suitable when |
|---|---|---|
| `ArrayList` with external lock | Standard iterator; callers guard the entire traversal with the same lock | Tight control over read and write timing is needed |
| `Collections.synchronizedList(...)` | Individual operations synchronized; traversal still requires `synchronized(list)` | A synchronized wrapper is desired for lists with moderate read/write rates |
| `CopyOnWriteArrayList` | Iterator traverses a snapshot at iterator creation time; iterator does not support `remove()` | Many reads, few writes, and copying cost on writes is acceptable |
| `ConcurrentHashMap` | Weakly consistent iterator, never throws `ConcurrentModificationException`; may reflect some concurrent updates | Concurrent map traversal when an exact point-in-time snapshot is not needed |

These contracts are not interchangeable. `CopyOnWriteArrayList`'s snapshot iterator continues seeing the reference array captured when the iterator was created; it does not reflect subsequent additions or removals. `ConcurrentHashMap`'s weakly consistent iterator does not guarantee a point-in-time snapshot of the whole map. Choose according to consistency requirements, not merely by whether the collection throws CME.

## When Can Retry Be Acceptable?

Retry is not always wrong. It is appropriate when the system clearly defines how inputs are reconstructed and controls side effects. For example, a task can read a versioned snapshot, compute a pure result, and write the result only if the version is still current. If the version has changed, the task discards the stale result and restarts from a new snapshot. The version check and write operation must be performed atomically using a lock or an appropriate compare-and-set mechanism.

For external actions such as sending notifications or calling payment APIs, add an idempotency key or progress tracking so re-running does not duplicate effects. Retries should have bounds, backoff intervals, and a policy for exhausted attempts. CME should not be the sole trigger for a retry protocol if the system has not defined snapshots and completion state.

If the goal is merely to read recent elements without requiring an exact snapshot, a concurrent collection with a weakly consistent iterator may fit better. If business logic requires processing an exact dataset at a specific version, create a snapshot or hold a lock; do not infer consistency from the absence of an exception.

## Iterator Design Review Criteria

When evaluating code that traverses a shared collection, check the following points:

1. **Mutation rights:** How many places are allowed to add, remove, or modify elements during traversal? Do those places use the same lock or synchronization protocol?
2. **Data contract:** Do readers need a snapshot, a weakly consistent view, or data locked stably throughout traversal?
3. **Removal operations:** If removing only the current element, does the code use `Iterator.remove()` or an appropriate removal API?
4. **CME handling:** Is CME caught to continue using an old iterator or retry infinitely? If retrying, where are the snapshot and safe-reexecution conditions defined?
5. **Side effects:** If a pass re-runs, could it send duplicate notifications, write duplicate data, or perform irreversible actions?
6. **Synchronization scope:** Is a lock held too long across I/O or external calls? Can a snapshot be captured under the lock and processed outside it?
7. **Testing:** Are same-thread structural modifications, cross-thread modifications under the synchronization policy, and final outcomes tested?
8. **Contract documentation:** Does the code clearly state snapshot, weak consistency, fail-fast, and thread-safety limits so callers do not extrapolate from API names?

A good review examines both the iterator and the data lifecycle around the iterator. The question is not merely "does CME occur?" but "if the collection changes at this exact moment, which set of elements must the task read, and is the produced result still valid?"

## Conclusion

Fail-fast helps detect certain improper structural modifications during traversal; it does not lock the collection, does not guarantee cross-thread visibility, and does not create a snapshot. Catching CME and re-running a loop can duplicate side effects, miss consistency, or never terminate. Choose an explicit policy: use an iterator with a shared lock when stability during traversal is required, capture a snapshot when processing outside a lock, or use a concurrent collection when a weakly consistent contract fits. Design retries only with versioned inputs, replay-safe effects, and concrete retry limits.
