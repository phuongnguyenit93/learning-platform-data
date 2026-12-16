# Lock Hold Duration and the Risk of Calling External Code Under a Lock

`Iterator` lets code traverse elements sequentially without knowing whether a collection stores data in an array, linked list, or another structure. However, an iterator does not automatically make a collection safe when accessed by multiple threads concurrently. When a collection is shared across threads, the class managing the data must protect the relevant reads and writes with an appropriate synchronization mechanism.

A common design mistake is holding a lock throughout a loop and then invoking callbacks, listeners, or methods supplied by another component. Doing so ties lock hold duration to external code. A slow callback can block every thread needing the collection; a callback that calls back into the system can even cause deadlock or mutate the collection right in the middle of iterator traversal.

The goal of this lesson is to identify which state needs locking, shorten critical sections running under a lock, and choose an iterator contract matching data-consistency needs.

## 1. What Does a Lock Protect?

A lock protects shared state and the invariants tied to that state. For example, a class managing a job list may need to ensure that adding or removing elements does not occur concurrently with copying the list. If all operations accessing the internal structure follow the same lock, the class can produce a consistent copy at a point in time.

Code inside a lock should include only the short operations necessary to read or update the protected state. Copying a list may require a lock so the source structure cannot change during the copy. Sending emails, logging to a remote system, invoking listeners, or executing business rules passed in by the caller typically does not need to sit inside the lock region.

For instance, `Collections.synchronizedList` synchronizes individual operations on the wrapped list. When traversing the list via an iterator, Java documentation requires callers to synchronize on the returned list itself to prevent concurrent structural modifications during traversal:

```java
List<String> names = Collections.synchronizedList(new ArrayList<>());

synchronized (names) {
    Iterator<String> iterator = names.iterator();
    while (iterator.hasNext()) {
        iterator.next();
    }
}
```

The snippet above protects the list structure throughout the entire traversal and performs only brief internal operations. Adding logging, I/O, network calls, or arbitrary callbacks inside the loop could keep the lock held for a long time. Also ensure every thread accessing the structure uses the same lock object; directly accessing the backing list or using a different lock breaks this guarantee.

## 2. What Counts as Calling External Code?

Calling external code means invoking a method whose behavior, runtime, or locks it might acquire are not fully controlled by the class holding the lock. Common examples include:

- Invoking a `Consumer`, `Predicate`, `Function`, `Comparator`, or listener passed in by the caller.
- Calling methods on domain objects whose lifecycle or implementation the current class does not own.
- Performing I/O, network access, waiting on another task, or logging through an external service.
- Calling `equals`, `hashCode`, or `toString` on an object type that could be overridden by external code, if that operation runs inside the lock region.

Not every method call under a lock is dangerous. A simple field read or short internal operation with a clear contract may be needed to uphold invariants. The key question is whether that call can be slow, wait on resources, call back into the current class, acquire additional locks, or alter the state currently being traversed.

## 3. Why Can Callbacks Inside a Loop Cause Problems?

Suppose a job manager exposes a method to notify the caller about each element:

```java
void visitAll(Consumer<Job> callback) {
    synchronized (lock) {
        for (Job job : jobs) {
            callback.accept(job);
        }
    }
}
```

`callback.accept(job)` runs while `lock` is still held. The class cannot know whether the callback will merely update a variable or write a file, call a remote service, wait on a future, or call `visitAll` again. Thus, lock hold duration is no longer controlled by the list manager.

The main consequences include:

1. **Increased lock contention:** other threads wanting to add, remove, or traverse data must wait for the callback to finish. When callbacks are slow, the wait queue grows and throughput of the entire component drops.
2. **Lock-ordering deadlock:** thread A holds the list's `lock` and the callback acquires `serviceLock`. Meanwhile, thread B holds `serviceLock` and calls a method needing the list's `lock`. Each thread waits on a lock held by the other, so neither can proceed.
3. **Reentrancy mutating the structure:** the callback can call back into the API to add or remove elements. Java's `synchronized` lock is reentrant, so the same thread can re-acquire the same lock. That avoids self-deadlock on the same monitor, yet does not keep the iterator valid after structural modification.
4. **Errors or prolonged waits holding the lock:** if the callback throws an error, the thread may exit the method after other threads have already been forced to wait. With `synchronized`, the monitor is released upon exiting the block, including via exception; with `ReentrantLock`, `unlock()` must be placed in `finally`. Even though the lock is eventually released, prior wait time can still be substantial.

Fail-fast iterators of collections such as `ArrayList` may throw `ConcurrentModificationException` when detecting structural modifications not made through that iterator. This is only a best-effort bug-detection mechanism, not a synchronization mechanism and not a guarantee that every concurrent access will be caught. Do not rely on this exception to protect data.

## 4. Copy Quickly Under the Lock, Process Outside the Lock

For operations that only need to traverse elements present at the start, a common design is creating a snapshot inside a brief locked section and invoking callbacks after releasing the lock:

```java
void visitAll(Consumer<Job> callback) {
    List<Job> snapshot;
    synchronized (lock) {
        snapshot = new ArrayList<>(jobs);
    }

    for (Job job : snapshot) {
        callback.accept(job);
    }
}
```

In this example, the lock is held only while copying the `jobs` structure. The callback executes after the `synchronized` block, so it can do slow work or call back into the manager without holding the list lock. Other threads can also keep updating the list while the callback processes the snapshot.

The snapshot here is a **shallow copy**: the new list has its own structure, while elements remain references to the same `Job` objects. If a callback mutates a `Job`, other threads can observe that change. To obtain a snapshot consistent even down to element state, use immutable objects, controlled deep copying, or separate synchronization for per-element state.

A class can build this snapshot policy into its `Iterable` contract:

```java
final class JobRegistry implements Iterable<Job> {
    private final Object lock = new Object();
    private final List<Job> jobs = new ArrayList<>();

    public void add(Job job) {
        synchronized (lock) {
            jobs.add(job);
        }
    }

    @Override
    public Iterator<Job> iterator() {
        List<Job> snapshot;
        synchronized (lock) {
            snapshot = new ArrayList<>(jobs);
        }
        return Collections.unmodifiableList(snapshot).iterator();
    }
}
```

The returned iterator traverses the snapshot and forbids `remove()` from deleting elements from the snapshot list. Changes occurring after the iterator is created do not appear in that traversal. This contract should be clearly stated in the API documentation so callers do not mistake it for a live iterator over the underlying collection.

## 5. When Update Decisions Depend on Each Element

Sometimes a program must invoke an external rule to decide which elements should be removed or updated. Avoid calling that rule while holding the lock:

```java
// Avoid this design: predicate can be arbitrary code.
synchronized (lock) {
    Iterator<Job> iterator = jobs.iterator();
    while (iterator.hasNext()) {
        if (policy.shouldRemove(iterator.next())) {
            iterator.remove();
        }
    }
}
```

You can split this into two phases. The first phase takes a snapshot under the lock; the second phase invokes `policy.shouldRemove` over the snapshot after releasing the lock. If elements need modification, the class re-acquires the lock and applies changes after verifying the element still exists and the update condition still holds. An immutable identifier or version number helps identify the exact element and detect data changed since the snapshot was taken.

Re-verification is critical: while the policy ran, another thread may have deleted the element, replaced it, or changed state such that the earlier decision is no longer valid. Never blindly apply results computed from a snapshot onto the current state. The final check-and-update step should use short, predictable internal operations under the lock.

If an API offers `removeIf`, `forEach`, `replaceAll`, or another callback-accepting method, examine exactly where the callback runs. If the method is invoked inside a locked region or a synchronized wrapper that holds the lock for the whole operation, the predicate or consumer can likewise execute while the lock is held. A convenience method name does not automatically guarantee the callback is safe to run under a lock.

## 6. Choosing an Iterator Contract Based on Consistency Needs

No single iterator type fits every collection. The API should clarify how callers observe data when the collection changes:

| Traversal approach | Behavior when collection changes | Cost and caveats |
|---|---|---|
| Fail-fast iterator on standard collection | May detect some structural changes and throw `ConcurrentModificationException`; does not guarantee thread safety | No snapshot created; requires external synchronization if shared across threads |
| Iterator over a snapshot | Traverses data copied when the snapshot was created | Time and memory cost to copy; subsequent changes do not appear in the traversal |
| `CopyOnWriteArrayList` iterator | Traverses a snapshot of the array at iterator creation time | Fits read-heavy, write-rare workloads; writes copy the array and can be expensive |
| Concurrent collection iterator such as `ConcurrentHashMap` | Usually weakly consistent: may reflect some concurrent updates, not an atomic snapshot of the entire collection | Allows concurrent access per the collection's own contract; do not assume a single global state is seen |

If implementing a custom `Iterator`, decide explicitly whether it is snapshot-based, fail-fast, or reflects live changing data. Locking only individual `hasNext()` and `next()` calls can protect single reads, yet does not by itself produce a consistent full traversal: the collection can still change between calls. If full-traversal consistency is required, consider a snapshot or a scoped traversal API with explicit lifetime bounds. Avoid returning an iterator that implicitly requires the caller to hold a separate lock from creation through completion if the API has no safe way to guarantee the lock is always released.

`ListIterator` follows these same principles. `remove()`, `set()`, and `add()` can update the collection through the iterator per its contract, yet those operations must still be properly protected when the collection is shared. Do not invoke listeners or callbacks between updates while holding the lock. If change notifications are needed, record the events or notification payload under the lock and dispatch notifications after releasing the lock.

## 7. Reviewing Lock Regions in Traversal Code

When reviewing an iterator loop or a callback-accepting API, check these questions:

- Which specific structure or invariant does the lock protect? Do all read and write paths use the same lock?
- Can the locked region be restricted to creating a snapshot, reading internal fields, or updating structure?
- Are there callbacks, listeners, I/O, remote logging, future waits, or uncontrolled method calls inside the lock?
- Could a callback call back into the API, acquire another lock, or modify the collection being traversed?
- Does the iterator have a clear contract regarding snapshot, fail-fast, or weakly consistent behavior? Are callers mistakenly relying on `ConcurrentModificationException` as a thread-safety mechanism?
- If processing outside the lock and then updating, does the class re-verify the element and condition remain valid before writing?
- Is a snapshot sufficient, or does each element's internal state also require immutability or separate synchronization?

Short lock hold durations reduce contention and make concurrent behavior more predictable. With a sound iterator design, locks protect the necessary operations on the data structure; business processing and caller-supplied code run outside the lock. A clearly documented traversal contract helps API consumers understand what data may change and what consistency cost they are accepting.
