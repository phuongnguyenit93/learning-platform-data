# Defining Traversal Behavior from Domain Collection Requirements

When designing a custom collection, the first question is not whether to use `ArrayList`, `LinkedList`, or a tree. First, you need to determine **which elements users expect to see, in what order, and at what point in time**. Those domain requirements determine the iterator contract. Only after the contract is clear do you choose the storage structure and the appropriate `Iterator<E>` implementation.

In the Iterator pattern, the aggregate hides its internal data and provides the starting point for a traversal. In Java, a domain collection typically implements `Iterable<E>` to supply an `Iterator<E>`. The goal is to let clients traverse data through a stable contract while the collection retains control over ordering, element scope, and data mutation policies.

## Objectives

After this lesson, you can:

- Translate business requirements into testable traversal rules.
- Define element scope, ordering, data snapshot timing, and modification permissions of an iterator.
- Choose among delegating iterators, custom iterators, snapshot iterators, and specialized traversal types.
- Design a domain collection with `Iterable<E>` without exposing its storage structure.
- Write tests for ordering, boundary elements, independent iterators, and collection modification during traversal.

## Starting from Business Questions

A requirement such as "allow traversing the approval queue" is not specific enough to implement. You need to clarify what *traverse* means. Do users want to view pending requests in order of receipt? Should an already-open view automatically show newly arriving requests? Does viewing remove requests from the queue? Can clients remove elements through the iterator?

Turn the requirement into concrete decisions:

| Aspect | Question to answer | Example decision |
|---|---|---|
| Element scope | Which elements belong to the traversal? | Only requests currently pending processing |
| Ordering | In what order do elements appear? | FIFO: earlier-arriving requests are traversed first |
| Data timing | Data at what point in time does the traversal observe? | Capture the list when `iterator()` is called |
| Modification during traversal | Does adding or removing elements from the collection affect an active traversal? | The current traversal preserves its snapshot |
| Modification permissions | Can clients remove or add elements through the iterator? | Read-only iterator; mutations go through domain methods |
| Multiple traversals | Do two clients share the current position? | Each `iterator()` call creates an independent state |
| Termination | When elements are exhausted, how do subsequent operations behave? | `hasNext()` returns `false`; `next()` throws `NoSuchElementException` |

These decisions are part of the API. If left undocumented, two clients may interpret the same collection differently: one client treats traversal as viewing a list, while another inadvertently mutates domain data.

## Distinguishing Traversal from Domain Operations

Not every collection should allow clients to mutate data through an iterator. For an approval queue, taking the next request is a meaningful domain action: the request leaves the queue and moves to the processing step. That action should be represented by `dequeue()` or `claimNext()`, rather than hidden inside `Iterator.remove()`.

Similarly, traversing to display a list or generate a report generally must not mutate the collection. Separating read operations from state-transition operations helps the API express accurate domain semantics and makes tests more deterministic.

Some examples of phrasing:

- "View all pending requests in order of receipt" → read-only FIFO iterator.
- "Claim the next request for processing" → domain method that retrieves and removes the head of the queue.
- "View history by occurrence time" → chronological iterator with a secondary tie-breaking rule for simultaneous events.
- "Traverse child nodes depth-first" → specialized iterator in preorder or postorder.
- "Traverse active items" → a view or traversal method whose name states the filter explicitly, avoiding silently skipping elements in the default iterator.

## Choosing Ordering and Element Scope

Traversal order must originate from domain rules rather than accidentally depending on the storage structure. `HashSet` does not guarantee a stable iteration order. If insertion order is required, you can use `LinkedHashSet` or an equivalent structure. If chronological order is required, you need to define how two elements with the same timestamp are handled, such as using a sequence number or identifier as a secondary key.

| Domain requirement | Appropriate traversal behavior | Implementation options to consider |
|---|---|---|
| By order of receipt | FIFO, preserving insertion order | `ArrayDeque`, `LinkedHashMap`, or a controlled list |
| By priority | Higher priority first; explicit tie-breaking rule | Heap or a copy sorted with a comparator |
| By time | Ascending or descending by timestamp | Sorted list or sorted snapshot |
| Order does not matter | Each element once, order not promised | `HashSet` or another suitable structure |
| Tree traversal by specific rule | Preorder, inorder, postorder, or breadth-first | Iterator holding a stack or queue of nodes to visit |
| Only a subset of elements | Filtered scope with a clear name | Dedicated method returning `Iterable<E>`/`Iterator<E>` or view |

If ordering is part of the contract, write it as a testable statement, for example: "requests are returned in ascending order of receipt timestamp; if timestamps match, by ascending request ID." Such a statement prevents results from varying across runs due to unguaranteed storage structure ordering.

## Choosing Snapshot, Live, or Fail-Fast

Another key decision is when the iterator's element set is determined.

| Policy | What does the traversal observe? | Suitable when | Cost or limitations |
|---|---|---|---|
| Snapshot | Elements are copied at the time `iterator()` is called | Reports, list views, or traversals requiring stability | Costs O(n) time and memory to create a copy |
| Live | Reads collection state directly as it advances | Large data sources or APIs with explicit live-update rules | Must precisely define the impact of changes during traversal |
| Fail-fast | Iterator detects certain structural changes outside the iterator and may throw `ConcurrentModificationException` | Wanting to catch programming bugs when clients mutate the collection improperly | Best-effort mechanism; not a synchronization lock or thread-safety guarantee |
| Weakly consistent / concurrent | Iterator can observe concurrent state per the specialized collection's contract | Systems needing reads while multiple threads update | Results depend on the specific contract; should not assume a strict snapshot |

No single policy fits every domain. For example, an audit history traversal usually needs a stable order and event set. A very large data stream may require lazy reading to avoid copying everything. A collection used in a single thread may accept the fail-fast iterator of a standard collection.

A snapshot of a reference list is typically a **shallow copy**: adding or removing elements from the original collection does not alter the snapshot list, but the element objects remain the same references. If a client mutates an object's state, the snapshot iterator can still observe that change. If the domain requires an immutable snapshot of object contents as well, use immutable value objects or perform a deep copy according to domain rules.

## Example: Approval Request Queue

Suppose an application has an approval request queue. Discussions with the business domain yield the following rules:

1. Only pending requests are stored in the queue.
2. Each request has a unique `id`; `null` or duplicate IDs are not accepted.
3. Ordering is FIFO by insertion time.
4. Traversal is read-only. Taking a request for processing must call `dequeue()`.
5. The iterator captures the list at creation time. Requests added or removed afterward do not alter an active traversal.
6. Each call to `iterator()` creates an independent cursor.

These rules suggest a `LinkedHashMap` to preserve insertion order and enforce unique identifiers. `iterator()` creates a snapshot of the values and iterates over that copy. The implementation below uses Java 17:

```java
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Optional;

record ApprovalRequest(String id, String title) {
    ApprovalRequest {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title must not be blank");
        }
    }
}

final class ApprovalQueue implements Iterable<ApprovalRequest> {
    private final Map<String, ApprovalRequest> pending = new LinkedHashMap<>();

    public void enqueue(ApprovalRequest request) {
        Objects.requireNonNull(request, "request");
        if (pending.containsKey(request.id())) {
            throw new IllegalArgumentException("id already in queue: " + request.id());
        }
        pending.put(request.id(), request);
    }

    public Optional<ApprovalRequest> dequeue() {
        Iterator<Map.Entry<String, ApprovalRequest>> entries =
                pending.entrySet().iterator();
        if (!entries.hasNext()) {
            return Optional.empty();
        }

        ApprovalRequest first = entries.next().getValue();
        entries.remove();
        return Optional.of(first);
    }

    public int size() {
        return pending.size();
    }

    @Override
    public Iterator<ApprovalRequest> iterator() {
        List<ApprovalRequest> snapshot = List.copyOf(pending.values());
        return new Iterator<>() {
            private int cursor;

            @Override
            public boolean hasNext() {
                return cursor < snapshot.size();
            }

            @Override
            public ApprovalRequest next() {
                if (!hasNext()) {
                    throw new NoSuchElementException("No more requests in traversal");
                }
                return snapshot.get(cursor++);
            }
        };
    }
}
```

Notable points in this design:

- `LinkedHashMap` preserves insertion order, while the `id` key enforces uniqueness. FIFO ordering is a business decision enforced by this structural choice.
- `enqueue()` and `dequeue()` are dedicated domain operations. Clients do not need to know that the collection uses a map.
- `iterator()` creates `List.copyOf(...)` at call time. The snapshot list cannot be modified through the iterator; `Iterator`'s default `remove()` throws `UnsupportedOperationException`.
- Each iterator has its own `cursor` variable. Two traversals do not advance each other's position.
- `next()` throws `NoSuchElementException` when elements are exhausted, fulfilling the `Iterator` contract.

The snapshot in this example fixes the set of request references at the time `iterator()` is called. `ApprovalRequest` is an immutable record, so a shallow copy suffices here. If elements contain mutable objects, you need to evaluate whether a shallow snapshot meets reporting requirements.

Usage example:

```java
ApprovalQueue queue = new ApprovalQueue();
queue.enqueue(new ApprovalRequest("REQ-101", "Budget approval"));
queue.enqueue(new ApprovalRequest("REQ-102", "Contract approval"));

// Create snapshot before the queue changes.
Iterator<ApprovalRequest> review = queue.iterator();

queue.enqueue(new ApprovalRequest("REQ-103", "Plan approval"));
ApprovalRequest claimed = queue.dequeue().orElseThrow();
System.out.println("Claimed for processing: " + claimed.id()); // REQ-101

// Old snapshot still contains REQ-101 and REQ-102.
while (review.hasNext()) {
    System.out.println(review.next().id());
}

// New iterator reflects the current queue: REQ-102, REQ-103.
for (ApprovalRequest request : queue) {
    System.out.println(request.id());
}
```

This example clarifies the difference between "viewing the list at a point in time" and "taking the next element for processing." The first view does not consume data; `dequeue()` is what mutates the queue.

## When Do You Need Custom Iterators or Dedicated Views?

Not every requirement fits the default `iterator()`. If a collection supports multiple traversal modes with distinct business meanings, name each one so clients choose intentionally.

For example, a `ProjectTasks` type could provide:

```java
import java.time.Instant;
import java.util.Iterator;

interface ProjectTasks extends Iterable<Task> {
    Iterator<Task> priorityOrderIterator();
    Iterator<Task> overdueIterator(Instant at);
}
```

This is a signature sketch to illustrate the API; each method must return an iterator with a separately documented and tested contract. Another option is returning `Iterable<Task>` to support multiple traversals, or providing a stream if pipeline processing is needed. Avoid silently changing the meaning of `iterator()` based on external state such as the system clock or hidden filters.

Choose `ListIterator<E>` when the requirement genuinely calls for moving forward, moving backward, or replacing/inserting elements at the current position of a list. For a FIFO queue, a unidirectional read-only iterator usually expresses the intent better. Exposing a richer API than necessary increases the number of states clients must understand and test.

## Handling Collection Changes and Multiple Threads

Define clearly who may modify the collection during traversal:

- If a single thread owns the collection and clients must not mutate via the iterator, use a snapshot or a fail-fast iterator depending on the requirements.
- If updates through the iterator are allowed, define what domain meaning `remove`, `set`, or `add` carries and how cursor state changes.
- If multiple threads read and write concurrently, a fail-fast iterator is not a synchronization mechanism. You need appropriate locking, concurrent data structures, or snapshots created under synchronization.
- If a weakly consistent iterator is needed, use a concurrent collection with a clear contract and describe how added/removed elements may appear during traversal.

The `ApprovalQueue` example above is unsynchronized and only illustrates the design in a sequential access context. Do not infer that copying a snapshot automatically makes snapshot creation safe while another thread is mutating `pending`. If multi-threaded access is required, protect `enqueue`, `dequeue`, `size`, and snapshot creation with the same synchronization policy, or switch to an appropriate concurrent design.

## Testing the Traversal Contract

Tests should align closely with business decisions, not merely verify that a loop runs. For `ApprovalQueue`, key cases include:

| Case | Expected result |
|---|---|
| Empty queue | Iterator has `hasNext() == false`; `next()` throws `NoSuchElementException` |
| Enqueue multiple requests | Traverses in exact FIFO order |
| Two requests with duplicate `id` | `enqueue()` rejects with `IllegalArgumentException` |
| Enqueue `null` | `enqueue()` rejects with `NullPointerException` |
| Create iterator then enqueue request | Old iterator does not see the new request; new iterator does |
| Create iterator then `dequeue()` | Old snapshot still contains the dequeued request; current queue no longer has it |
| Create two iterators | Both start from the first element and have independent cursors |
| Call `remove()` on iterator | Throws `UnsupportedOperationException`; queue cannot be modified via iterator |
| Traverse to end | Does not repeat elements; `next()` after the last element throws `NoSuchElementException` |

A JUnit 5 test can express the snapshot and FIFO rules as follows:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ApprovalQueueTest {
    @Test
    void iteratorKeepsFifoSnapshotWhenQueueChanges() {
        ApprovalQueue queue = new ApprovalQueue();
        queue.enqueue(new ApprovalRequest("A", "Request A"));
        queue.enqueue(new ApprovalRequest("B", "Request B"));

        Iterator<ApprovalRequest> oldView = queue.iterator();
        queue.enqueue(new ApprovalRequest("C", "Request C"));
        assertEquals("A", queue.dequeue().orElseThrow().id());

        assertEquals("A", oldView.next().id());
        assertEquals("B", oldView.next().id());
        assertFalse(oldView.hasNext());

        List<String> currentIds = new java.util.ArrayList<>();
        for (ApprovalRequest request : queue) {
            currentIds.add(request.id());
        }
        assertEquals(List.of("B", "C"), currentIds);
    }

    @Test
    void iteratorDoesNotAllowRemoval() {
        ApprovalQueue queue = new ApprovalQueue();
        queue.enqueue(new ApprovalRequest("A", "Request A"));

        Iterator<ApprovalRequest> iterator = queue.iterator();
        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertEquals(1, queue.size());
    }
}
```

The first test verifies that the old snapshot still contains `A` and `B`, while a new iterator sees `B` and `C`. The second test verifies that traversal cannot mutate the queue. Additional tests should cover an empty queue, duplicate IDs, `null`, two independent iterators, and calling `next()` after exhaustion.

## An Applicable Design Process

When asked to build a domain collection, follow this sequence:

1. **Document domain rules:** which elements are stored, uniqueness constraints, and which states are allowed to appear.
2. **Define the traversal contract:** order, scope, snapshot vs. live, mutability, and end-of-iteration behavior.
3. **Choose the API:** `Iterable<E>` for the default traversal; named iterators or dedicated views for specialized traversals; domain methods for state-changing operations.
4. **Choose the storage structure:** only after the rules above are clear, select the structure that satisfies ordering, cost, and update operations.
5. **Implement and test:** ensure each iterator holds its own state, does not leak internal data, and handles edge cases properly.
6. **Document concurrent changes:** state thread-safety limits and how clients are allowed to update the collection.

## Key Takeaways

The traversal behavior of a custom collection is a design decision driven by the domain. Clearly define which elements are traversed, the order, data visibility timing, and modification permissions before choosing a storage structure. `Iterable<E>` provides a standard entry point for traversal; custom iterators or named views express specialized rules. Separating data viewing from mutating domain operations keeps the API clear, testable, and properly encapsulated.
