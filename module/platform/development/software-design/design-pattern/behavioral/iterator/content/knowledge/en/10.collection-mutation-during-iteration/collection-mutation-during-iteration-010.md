# Distinguishing Single-Thread Mutation Bugs from Multi-Thread Contention

When a collection changes while being traversed, Java may throw **ConcurrentModificationException**. The exception's name can easily lead learners to assume multiple threads are always involved, which is false: a program running on a single thread can still invalidate its own iterator if it modifies the collection's structure directly inside a loop.

This bug differs from data contention across multiple threads. **ConcurrentModificationException** is a best-effort fail-fast mechanism of certain iterators to detect unexpected modifications. It is not a lock, does not protect data, and does not prove a second thread exists. Conversely, when multiple threads access an unsynchronized collection, the program can suffer a race condition without ever receiving this exception.

This lesson distinguishes the two scenarios, explains the limits of fail-fast, and guides selecting appropriate traversal, synchronization, or concurrent collections.

## 1. Two scenarios with different root causes

### 1.1. Modifying a collection on the same thread

A **for-each** loop over an **ArrayList** uses an iterator. If the loop body calls **list.remove()** directly to delete an element, the collection's structure is modified outside the iterator. The iterator still holds the old structural version; on the next check, it may detect the mismatch and throw **ConcurrentModificationException**.

~~~java
List<String> names = new ArrayList<>(
        Arrays.asList("An", "Binh", "Chi"));

for (String name : names) {
    if ("An".equals(name)) {
        names.remove(name); // Structural modification outside the iterator
    }
}
~~~

This is an example of one thread modifying the collection it is currently traversing. There is no second thread, yet the **ArrayList** iterator can detect the change and throw the exception when the loop requests the next element.

### 1.2. Concurrent access by multiple threads

Suppose one thread traverses an **ArrayList** while another thread adds or removes elements. Without synchronization, reads and writes can interleave unpredictably:

~~~java
List<String> names = new ArrayList<>();

// Thread A
for (String name : names) {
    process(name);
}

// Thread B
names.add("Lan");
~~~

This is unprotected concurrent access. Thread A may see the collection state change between iterator calls; thread B may also write while thread A reads. Outcomes can include **ConcurrentModificationException**, inconsistent observed data, lost updates, or other unpredictable behavior.

There is no guarantee that a race condition will always produce **ConcurrentModificationException**. The exception may or may not appear depending on implementation, timing, and how operations interleave.

### 1.3. Quick comparison

| Aspect | Single-thread modification | Multi-thread contention |
|---|---|---|
| Thread count | One thread suffices to trigger the bug | At least two threads access shared state |
| Root cause | Modifying collection structure outside the active iterator | Unsynchronized read/write or write/write access |
| Example | Calling **list.remove()** inside a **for-each** loop | One thread traverses while another calls **add()** |
| Role of ConcurrentModificationException | May detect mutation outside the iterator | May appear, but is unreliable for detecting races |
| Remedy | Mutate through the iterator, **removeIf()**, or build a result collection | Use a shared lock or a concurrent collection with matching semantics |

## 2. What is ConcurrentModificationException?

Some collections like **ArrayList** use a fail-fast mechanism. The collection tracks structural changes via an internal counter. When an iterator is created, it records the current structural version. If an operation alters the structure outside the iterator, the recorded value may no longer match the collection.

For **ArrayList** iterators, structural modifications generally include adding or removing elements. Replacing a value at a position via **set()** does not change size or structure in this sense. However, that does not make concurrent access safe.

Conceptual model:

~~~mermaid
flowchart TD
    A["Create iterator"] --> B["Record structural version"]
    B --> C["Read element"]
    C --> D{"Version still matches?"}
    D -->|Yes| E["Continue traversal"]
    E --> C
    D -->|No| F["May throw ConcurrentModificationException"]
~~~

This is a conceptual description. How checks work and when detection occurs depend on the implementation; do not treat the diagram as a guarantee that every change is detected immediately.

### 2.1. Fail-fast is only best-effort

Java documentation emphasizes that fail-fast behavior cannot be guaranteed absolutely. A collection cannot always know for certain about every invalid modification, especially when multiple threads access it without synchronization.

Therefore:

- Do not use **ConcurrentModificationException** as a locking or synchronization mechanism.
- Do not catch this exception to decide that the data is still safe to keep using.
- Do not write tests requiring every structural modification to always throw the exception.
- Do not infer thread count from the exception's name or occurrence.

Fail-fast helps catch certain programming errors early. Responsibility for protecting shared state still belongs to the application's synchronization design.

### 2.2. Element updates vs. structural modifications

With **ArrayList**, distinguish replacing a value from changing size:

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

names.set(1, "Bao"); // Value replacement, size unchanged

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

The **set()** call is not a structural modification, so it normally does not invalidate a fail-fast **ArrayList** iterator. The iterator can read the new value upon reaching that position. However, if another thread calls **set()** concurrently while this thread reads, synchronization is still required to guarantee visibility and data consistency.

## 3. Safe single-thread collection mutation

If only one thread is involved and the goal is filtering or deleting elements during traversal, use operations provided by the iterator or collection.

### 3.1. Using Iterator.remove()

**Iterator.remove()** deletes the element just returned by **next()** and lets the iterator update its own state:

~~~java
List<String> names = new ArrayList<>(
        Arrays.asList("An", "", "Binh", ""));

Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isEmpty()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Binh]
~~~

If bidirectional traversal is needed, **ListIterator.remove()** can also remove the element just returned by **next()** or **previous()** when supported by the implementation.

State rules still apply: there must be a successful movement before calling **remove()**, and removal cannot be called twice in a row without moving again. If the iterator does not support removal, the operation throws **UnsupportedOperationException**.

### 3.2. Using Collection.removeIf()

If the goal is deleting all elements matching a condition, **removeIf(predicate)** often expresses intent more clearly:

~~~java
List<String> names = new ArrayList<>(
        Arrays.asList("An", "", "Binh", ""));

names.removeIf(String::isEmpty);

System.out.println(names); // [An, Binh]
~~~

**removeIf()** has been available since Java 8. The collection implementation manages removal according to its contract. Collections that do not support removal may throw **UnsupportedOperationException**.

The predicate should not structurally modify the same collection being processed by **removeIf()**. Let the predicate solely decide whether an element should be removed.

### 3.3. Building a new result collection

When preserving the source or when it is unknown whether the source supports removal, build a new result collection:

~~~java
static List<String> nonEmptyNames(Iterable<String> source) {
    List<String> result = new ArrayList<>();

    for (String name : source) {
        if (name != null && !name.isEmpty()) {
            result.add(name);
        }
    }

    return result;
}
~~~

This requires only that the source supports iteration. It does not mutate the original collection, making it suitable for read-only lists or APIs taking a general **Iterable**. In return, the result requires O(n) additional memory when retaining n elements.

## 4. Protecting collections under multiple threads

Modifying a collection from another thread during traversal cannot be solved by **Iterator.remove()** alone. A synchronization policy followed by all participating threads is required.

### 4.1. Using synchronizedList and locking for the entire traversal

**Collections.synchronizedList(list)** wraps a list with synchronized operations. However, the returned iterator does not automatically synchronize the entire traversal process. Java documentation requires locking on the wrapper itself for the duration of the traversal:

~~~java
List<String> names = Collections.synchronizedList(
        new ArrayList<>(Arrays.asList("An", "Binh", "Chi")));

synchronized (names) {
    Iterator<String> iterator = names.iterator();
    while (iterator.hasNext()) {
        process(iterator.next());
    }
}
~~~

Other threads calling methods on the wrapper must acquire the same lock. While the traversing thread holds the lock, operations through the wrapper must wait until the synchronized block finishes.

If performing multiple operations that must be consistent—such as check-then-add—place the entire sequence inside the same lock region. Synchronizing individual calls does not automatically make a multi-step sequence atomic.

Do not lock on the backing list instead of the wrapper if other threads synchronize on the wrapper. All parties must use the exact same lock object.

### 4.2. Using concurrent collections

Java provides collections designed for concurrent access. Their iterators have different contracts; choose based on the consistency level the application needs.

| Collection | Iterator behavior | When suitable |
|---|---|---|
| **ConcurrentHashMap** and its views | Weakly consistent; does not throw **ConcurrentModificationException** solely because the map changes | Traversing a map while other threads update it, accepting visibility of partial updates |
| **ConcurrentLinkedQueue** | Weakly consistent | Multi-producer/consumer queue needing safe traversal while active |
| **CopyOnWriteArrayList** | Snapshot at iterator creation time | Very read-heavy, rare writes; needing stable traversal |
| **Collections.synchronizedList()** | Standard iterator; caller must lock externally during traversal | Wanting a List whose operations are serialized through a shared lock |

**Weakly consistent** means the iterator may reflect some changes that occur after iterator creation, without promising to see all changes or see them at a single snapshot instant. It does not throw **ConcurrentModificationException** merely because the collection changes during traversal.

A **snapshot iterator** like that of **CopyOnWriteArrayList** reads the array version captured when the iterator was created. Subsequent changes do not appear in the active traversal. Every write must copy the underlying array, so this fits read-heavy, write-rare workloads.

### 4.3. Concurrent collections do not turn arbitrary operation sequences into transactions

A concurrent collection protects the operations promised by its API. It does not automatically make a multi-step business workflow atomic.

For example, checking size and then adding an element:

~~~java
if (queue.size() < limit) {
    queue.add(task);
}
~~~

Two threads can both see the size below the limit and both proceed to add. If the requirement is never to exceed the limit, an appropriate atomic coordination mechanism—such as a semaphore, lock, or specialized data structure—is needed. You cannot deduce that the entire sequence above is safe simply because individual operations on a concurrent collection are thread-safe.

## 5. Do not share a stateful iterator across threads

An iterator holds state such as a cursor or reference to the next element. Standard **Iterator** and **ListIterator** are not designed for multiple threads to concurrently call **next()**, **previous()**, or **remove()** on the same object without synchronization.

~~~java
Iterator<String> iterator = names.iterator();

// Thread A
if (iterator.hasNext()) {
    process(iterator.next());
}

// Thread B
if (iterator.hasNext()) {
    process(iterator.next());
}
~~~

If the two blocks interleave, one thread can advance the cursor before the other thread calls **next()**. Even if individual calls do not throw exceptions, the coordination between **hasNext()** and **next()** is not protected as an atomic operation.

If work must be distributed across multiple threads, use a work-partitioning mechanism or an appropriate concurrent collection. Do not hand the same iterator to multiple independent tasks expecting each task to receive a distinct element. If sharing an iterator is unavoidable, lock around the entire check-and-fetch sequence, while noting that locking can negate parallelism benefits.

## 6. Choosing a strategy by scenario

| Scenario | Recommended approach |
|---|---|
| Single thread needs to delete elements during traversal | **Iterator.remove()** or **ListIterator.remove()** |
| Single thread needs to filter a collection by condition | **removeIf()** or build a new result collection |
| Single thread updates collection via **set()** without structural change | Understand the collection contract; still avoid unsynchronized concurrent access |
| Multiple threads share a mutable List | Use a shared lock or synchronized wrapper with external locking during traversal |
| Multiple threads read/write with concurrent update semantics | Choose a concurrent collection with an appropriate iterator |
| Read-heavy, write-rare, needing a traversal snapshot | **CopyOnWriteArrayList** |
| Multiple steps must be consistent as a single unit | Application-level lock or transaction; a concurrent collection alone may not suffice |

Before choosing a solution, clarify:

1. How many threads can access the collection?
2. Are there any structural modifications while an iterator is running?
3. Does the traversal need a snapshot, or is seeing partial updates acceptable?
4. Do operations requiring atomicity consist of a single call or multiple steps?
5. Is the iterator shared across threads?

## 7. Testing both failure modes without depending on thread scheduling

### 7.1. Testing structural modification on the same thread

This is a deterministic case with **ArrayList**'s fail-fast iterator:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CollectionMutationTest {
    @Test
    void externalStructuralChangeCanInvalidateArrayListIterator() {
        List<String> names =
                new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
        Iterator<String> iterator = names.iterator();

        assertEquals("An", iterator.next());
        names.remove("Binh"); // Same thread, but mutated outside the iterator

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void iteratorRemoveIsTheSupportedSingleThreadRemovalPath() {
        List<String> names =
                new ArrayList<>(Arrays.asList("An", "", "Binh"));
        Iterator<String> iterator = names.iterator();

        while (iterator.hasNext()) {
            if (iterator.next().isEmpty()) {
                iterator.remove();
            }
        }

        assertEquals(Arrays.asList("An", "Binh"), names);
    }

    @Test
    void removeIfFiltersWithoutExternalStructuralMutation() {
        List<String> names =
                new ArrayList<>(Arrays.asList("An", "", "Binh"));

        names.removeIf(String::isEmpty);

        assertEquals(Arrays.asList("An", "Binh"), names);
    }
}
~~~

The first test demonstrates that **ConcurrentModificationException** can occur on a single thread. It tests **ArrayList**'s fail-fast behavior, not a guarantee that every implementation must throw the same exception.

### 7.2. Testing concurrent collections against their contracts

For concurrent collections, verify specific guarantees such as snapshots or traversal without failing-fast. Example with **CopyOnWriteArrayList**:

~~~java
@Test
void copyOnWriteIteratorKeepsSnapshotCreatedEarlier() {
    CopyOnWriteArrayList<String> names =
            new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
    Iterator<String> iterator = names.iterator();

    names.add("Chi");

    List<String> observed = new ArrayList<>();
    iterator.forEachRemaining(observed::add);

    assertEquals(Arrays.asList("An", "Binh"), observed);
    assertEquals(3, names.size());
}
~~~

Place this test in the same **CollectionMutationTest** class and add an import for **CopyOnWriteArrayList** if sharing the test file above.

Do not write multithreaded tests that simply wait for **ConcurrentModificationException** and treat it as a pass criterion. Thread scheduling is non-deterministic and fail-fast is not a guaranteed race detector. Concurrency tests should synchronize start/finish points with latches or barriers, verify invariants promised by the API, and avoid relying on accidental interleaving orders.

## 8. Practical rules

- **ConcurrentModificationException** can happen on a single thread; the exception name does not prove concurrent access.
- Fail-fast is only best-effort; it does not replace locks and does not protect data.
- When a single thread needs to delete elements during traversal, use iterator operations or **removeIf()**.
- When multiple threads access a mutable collection, establish a synchronization policy or use a concurrent collection.
- Understand the differences among fail-fast, weakly consistent, and snapshot iterators.
- Do not share stateful iterators across threads without synchronizing the entire required sequence.
- A concurrent collection protects operations per its contract, without automatically making multi-step business sequences atomic.

Distinguishing single-thread mutation bugs from multi-thread contention helps you choose the right fix. On a single thread, let the iterator manage the mutations it supports. Across multiple threads, design synchronization and consistency semantics at the collection or application level; never use **ConcurrentModificationException** as a safety barrier.
