# Choosing Default Traversal Order and Clearly Documenting Guaranteed Order

## Learning Objectives

After this lesson, you can:

- Choose a default traversal order that matches the semantics of a custom collection.
- Distinguish insertion order, sorted order, priority order, and unguaranteed order.
- Design the `iterator()` contract so users know exactly what is promised.
- Provide alternative traversal orders without making the default order ambiguous.
- Handle elements with equal keys, data modifications, and the cost of producing traversal order.

## Why Is Traversal Order Part of Collection Design?

A custom collection does more than decide where elements are stored. It also defines how users observe those elements. When a client writes:

```java
for (Task task : taskBoard) {
    process(task);
}
```

the order of `process` calls can affect the outcome. For example, a work queue may need processing in arrival order; a list of tutorial steps must preserve editorial sequence; a product catalog may need ordering by code; a set of unique users may have no domain ordering at all.

In Java, `Iterable<E>` only provides an iterator entry point. It does not impose a universal traversal order across all implementations. The specific order is part of the contract of a particular collection or data type. Therefore, the designer must decide and document:

- Which element is traversed first and what rule determines each element's position.
- Whether the order is guaranteed across multiple calls to `iterator()`.
- Which rule applies to elements with equal sort keys.
- Whether the order changes when elements are added, removed, or accessed.
- Whether the iterator reflects live data, a snapshot, or another update policy.

If documentation is unclear, clients may rely on an accidental order observed in one run. Later, changing the storage structure or implementation version can change the order and break caller behavior.

## Common Ordering Types

| Ordering type | Rule | Common collection/API | When to choose |
|---|---|---|---|
| Insertion order | Elements are traversed in the order they were added. | `ArrayList`, `LinkedHashSet`, `LinkedHashMap` in insertion-order mode. | Addition sequence is meaningful or users expect data in input order. |
| Sorted order | Elements are traversed by natural ordering or a `Comparator`. | `TreeSet`, `TreeMap`. | The domain has a natural sort key such as date, name, or ID. |
| Priority order | Higher-priority elements are retrieved first according to a comparator. | `PriorityQueue` via head-removal operations. | Need to pick the next element by priority rather than addition time. |
| Unguaranteed order | The collection makes no promise about the relative position of elements. | `HashSet`, `HashMap`. | Ordering carries no domain meaning and clients must not depend on it. |
| Access order | Accessing an element can change its position in traversal order. | `LinkedHashMap` configured for access-order. | Structures such as LRU caches that need to track most recent access. |

Do not choose an order simply because the current storage structure happens to produce it. Start by asking: what sequence do users of this collection need to understand and rely on?

## Choosing Default Order Based on Data Semantics

### When Insertion Order Is the Domain Order

If the collection represents a to-do list, a sequence of workflow steps, or an operation history, insertion order is usually the easiest choice to understand. In that case, `iterator()` should return elements in the exact order they were added. If insertion at a specific index is supported, the contract must also state how that index affects ordering.

`ArrayList` and `LinkedHashSet` both traverse in insertion order. `LinkedHashMap` also preserves entry insertion order by default. These properties are guarantees of the specific types, not automatic attributes of every `Collection`, `Set`, or `Map`.

### When Data Has a Natural Order

If users always expect data to be traversed by ascending date, identifier, or a domain key, the collection may choose sorted order as its default. `TreeSet` and `TreeMap` traverse by natural ordering or a comparator provided at construction time.

Sorted order must define ascending/descending direction, comparison rules, and how two elements with the same key are handled. With `TreeSet`, the comparator also determines whether two elements are considered duplicates in the structure: if `compare(a, b) == 0`, the tree treats them as occupying the same position in its order. If you need to keep two distinct elements that share the same sort key, you must add a tie-breaking criterion or choose a different collection.

### When Order Is Not Part of Data Semantics

A set of unique members may only need to prevent duplicates without imposing any order. In that case, `HashSet` may be appropriate. The contract must state explicitly that the iterator does not guarantee order; clients must sort a copy if they want to display by name or ID.

Do not describe `HashSet` as "usually in insertion order" merely because some runs happen to look that way. Hashing, table capacity, hash distribution, and implementation changes can alter the observed order.

### When You Need the Next Element by Priority

A priority queue has a rule for picking the next element according to a comparator. However, Java's `PriorityQueue` does not guarantee that its iterator traverses in priority order. Its iterator only steps through the existing elements; the traversal order is not defined as the order in which `poll()` retrieves elements.

If you need to process elements by priority, use `poll()` on the queue when consuming elements is the intended domain operation. If you only need to inspect all elements in order without mutating the original queue, copy and sort the copy, or copy into another `PriorityQueue` and drain elements from the copy.

## Decision Workflow for Default Order

You can use the following sequence of questions when designing a custom collection:

```mermaid
flowchart TD
    A[Collection needs to provide an iterator] --> B{Does order have domain meaning?}
    B -->|Yes| C{Which rule reflects the domain?}
    C --> D[Choose insertion, sorted, or priority order]
    B -->|No| E{Do clients need a stable, predictable order?}
    E -->|Yes| F[Choose insertion order or a default key]
    E -->|No| G[Explicitly document that order is not guaranteed]
    D --> H[Define tie-breaking and behavior when data changes]
    F --> H
    G --> I[Clients create their own ordering when needed]
    H --> J[Test the iterator contract]
    I --> J
```

A good default order typically has three traits: it aligns with the collection's semantics, is predictable to clients, and avoids unexpected overhead on every traversal. If there is no natural order, insertion order is a practical choice for many list-like collections. For set-like data types, an unguaranteed order is also valid provided it is clearly documented and users are warned not to depend on it.

## Writing an Explicit Traversal Order Contract

Stating "the iterator traverses all elements" is not enough. API documentation should state points that can affect clients:

| Contract item | Example phrasing |
|---|---|
| Default order | "Traverses elements in the order they were added to the collection." |
| Sorted order | "Traverses by `createdAt` ascending; on ties, by `id` ascending." |
| Stability | "Elements with equal primary keys preserve their original insertion order." |
| Unguaranteed order | "The iterator promises no ordering; order may change across collection modifications or implementations." |
| Snapshot timing | "The iterator traverses a snapshot created at the time `iterator()` is called." |
| Modification during traversal | "Structural modification outside the iterator may trigger fail-fast behavior; do not use this mechanism for thread synchronization." |
| Complexity | "Creating the iterator costs O(1); traversing all n elements costs O(n)." |

For sorted order, specify whether the comparator is case-sensitive, whether it accounts for locale, whether `null` values are allowed, and how equal keys are ordered. If ordering depends on configuration or locale, expose that configuration explicitly in the API rather than implicitly reading environment settings.

### Tie-Breaking When Multiple Elements Share the Same Key

Suppose a task list is sorted by priority level. If two tasks have the same level, there are at least three options:

1. Preserve insertion order among elements with the same priority.
2. Sort further by identifier for a deterministic result.
3. Allow the order among equal-priority elements to be unguaranteed.

Any of these choices can be valid, as long as it is documented. Using a stable sort on a list already in insertion order preserves the initial relative order of elements that compare equal. If you want results independent of input order, add a deterministic tie-breaking criterion such as a unique ID.

## Example: Custom Collection with a Default Order and an Alternative Order

Suppose `TaskBoard` manages tasks. Insertion order is the default because users often want to review tasks in the sequence they were entered. When prioritization is needed, clients can request another view ordered by ascending priority, where smaller numbers indicate higher priority. If two tasks share the same priority, ascending task ID breaks the tie.

The example below uses `record`, which requires Java 16 or higher; `List.copyOf` requires Java 10 or higher.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class TaskBoard implements Iterable<TaskBoard.Task> {
    public record Task(String id, String title, int priority) {
        public Task {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(title, "title");
        }
    }

    private final List<Task> tasks = new ArrayList<>();
    private final Set<String> ids = new HashSet<>();

    public void add(Task task) {
        Objects.requireNonNull(task, "task");
        if (!ids.add(task.id())) {
            throw new IllegalArgumentException("Duplicate task id: " + task.id());
        }
        tasks.add(task);
    }

    // Default order: insertion order.
    @Override
    public Iterator<Task> iterator() {
        return tasks.iterator();
    }

    // Alternative order: ascending priority, then ascending task id.
    public Iterable<Task> byPriority() {
        List<Task> ordered = new ArrayList<>(tasks);
        ordered.sort(
            Comparator.comparingInt(Task::priority)
                      .thenComparing(Task::id)
        );
        return List.copyOf(ordered);
    }
}
```

Clients can choose the order appropriate for their purpose:

```java
TaskBoard board = new TaskBoard();
board.add(new TaskBoard.Task("T-30", "Write documentation", 2));
board.add(new TaskBoard.Task("T-10", "Fix login bug", 1));
board.add(new TaskBoard.Task("T-20", "Update UI", 2));

// iterator() always traverses in insertion order.
for (TaskBoard.Task task : board) {
    System.out.println(task.id());
}
// T-30, T-10, T-20

// byPriority() traverses by ascending priority, then id.
for (TaskBoard.Task task : board.byPriority()) {
    System.out.println(task.id());
}
// T-10, T-20, T-30
```

`iterator()` returns the internal list's iterator, so the default order is insertion order. The `ArrayList` iterator has best-effort fail-fast behavior if the list structure is modified outside the iterator; this is not a thread-synchronization mechanism. `byPriority()` creates a copy, sorts the copy, and returns an unmodifiable snapshot list. Adding tasks after calling `byPriority()` does not alter the returned view; calling the method again produces a new view.

This example keeps `Task` immutable so the fields used in the comparator do not change while the collection is being traversed. If elements have mutable sort keys, you must define whether mutations change the order and avoid letting the comparator observe mid-flight state changes.

## Providing Multiple Orders Without Making the Default Iterator Ambiguous

A collection can support multiple traversal modes. The clearest approach is to reserve `iterator()` for a single default order and give explicit names to alternative views or iterator factory methods:

```java
for (Task task : board) {                 // insertion order
    process(task);
}

for (Task task : board.byPriority()) {    // priority, then id
    process(task);
}

for (Task task : board.byDueDate()) {     // due date
    process(task);
}
```

Some API options:

- `byPriority()` returning `Iterable<Task>` or a sorted snapshot collection.
- `sorted(Comparator<? super Task>)` allowing clients to pass a comparison rule.
- `iterator(Order order)` can fit when the number of orders is small, defined by an enum, and has stable domain meaning.
- `stream()` is useful when clients need filtering, mapping, or aggregation; however, streams do not replace documentation of source order and encounter order characteristics.

Avoid adding hard-to-distinguish overloads or letting `iterator()` change order based on invisible global configuration. If order is parameterized, pass it explicitly at the call site so code readers know why elements appear in that sequence.

### Stream Ordering and Processing Operations

A stream from a source with an encounter order can preserve that order across order-preserving intermediate operations. For example, a stream from a `List` has an encounter order matching list position. `sorted(comparator)` establishes an explicit sorted order. Conversely, a stream from a source without an encounter order such as `HashSet` does not synthesize a domain order. `forEach` on a parallel stream also does not guarantee that the action is invoked in encounter order; when ordered execution is required, consider `forEachOrdered` and understand its serialization cost.

```java
board.stream()
     .sorted(Comparator.comparingInt(TaskBoard.Task::priority)
                       .thenComparing(TaskBoard.Task::id))
     .forEachOrdered(task -> process(task));
```

`forEachOrdered` guarantees consumption in the pipeline's encounter order, but it does not turn a source lacking encounter order into a domain-meaningful order. To achieve deterministic ordering, establish it at the source or via `sorted` with an appropriate comparator.

## Standard Collections to Understand Accurately

| Type | Iterator order guarantee | Design notes |
|---|---|---|
| `ArrayList` | By index from start to end. | Suitable for positional or insertion order. |
| `LinkedHashSet` | Insertion order. | No duplicates; removing and re-adding can place the element at the end. |
| `TreeSet` | By comparator or natural ordering. | The comparator defines both ordering and element equivalence in the set. |
| `HashSet` | No order guaranteed. | Do not treat observed order as a contract. |
| `LinkedHashMap` | Insertion order by default, or access order if configured for access-order. | Reading an entry can change order in access-order mode. |
| `TreeMap` | By key order. | The orders of `keySet()`, `values()`, and `entrySet()` views follow key order accordingly. |
| `HashMap` | No order guaranteed. | Do not assume key or entry order is stable across runs. |
| `PriorityQueue` | Iterator does not guarantee priority order. | Use `peek()`/`poll()` for the head element; copy if ordered traversal is needed without modifying the original queue. |

Example of retrieving `PriorityQueue` elements in priority order without emptying the original queue:

```java
Comparator<Job> order = Comparator.comparingInt(Job::priority)
                                  .thenComparing(Job::id);
PriorityQueue<Job> jobs = new PriorityQueue<>(order);

// Add jobs to jobs...

PriorityQueue<Job> copy = new PriorityQueue<>(jobs);
while (!copy.isEmpty()) {
    Job next = copy.remove();
    process(next);
}
```

A comparator with `id` as a secondary criterion makes the order deterministic when two jobs share the same priority, assuming `id` is unique. If the comparator only compares priority, elements that compare equal have no relative order guaranteed by `PriorityQueue`.

## Cost and Impact of Maintaining Order

The default order can affect the data structure, insertion/deletion time, and iterator creation cost. No single option is optimal for every scenario.

| Organization | Typical cost | Impact |
|---|---|---|
| Store in insertion order with `ArrayList` | Appending at end is typically O(1) amortized; traversal is O(n). | Fast, simple traversal; mid-list insert/remove requires shifting elements. |
| Sort a copy on demand | Copying O(n), sorting O(n log n). | Leaves default order unchanged; each view request incurs cost. |
| Maintain an ordered structure like `TreeSet`/`TreeMap` | Insertion, removal, and lookup typically O(log n). | Order is ready at traversal time; incurs update cost and comparator rules. |
| Maintain both insertion list and sorted index | Higher memory usage and multi-structure update cost. | Can serve multiple query patterns quickly; must keep structures logically synchronized. |

If most operations simply traverse in insertion order, do not sort the entire collection on every `iterator()` call. If sorted-order queries are frequent and data is large, consider maintaining a sorted index. The decision should be based on read/write frequency, data size, and latency requirements.

## Collection Modifications and Order Stability

"Stable order" can carry several different meanings; documentation should state precisely which meaning is guaranteed:

- **Stable within one traversal:** an already-created iterator maintains a fixed order while the source is not modified in disallowed ways.
- **Stable across traversals:** two iterators created on the same data state return elements by the same rule.
- **Stable on equal keys:** elements with the same sort key preserve their initial relative order or follow a documented tie-breaker.
- **Stable across runs:** identical input data produces identical order, independent of hash seeds, runtime versions, or internal details.

The insertion order of `ArrayList` or `LinkedHashSet` is stable across traversals when content does not change. The order of `HashSet` is not guaranteed. A sorted view with a deterministic comparator and complete tie-breaking produces a deterministic order for the same dataset. However, if the comparator relies on mutable fields or environment locale/settings, order can vary with that state.

If the collection permits modifications while an iterator is active, document both the modification policy and the ordering. A fail-fast iterator can detect certain external structural changes, but this is best-effort, not a synchronization guarantee. A snapshot preserves contents and order at creation time. A weakly consistent iterator may observe partial updates; it should not be described as a consistent snapshot.

## Testing the Ordering Contract

Tests should verify what the API promises, without locking down details that the API explicitly leaves unguaranteed.

| Case | Expectation to verify |
|---|---|
| Empty collection | Iterator yields no elements; no placeholder values or garbage order. |
| Single element | The single element appears exactly once. |
| Multiple elements added in a known order | Default iterator returns the exact documented order. |
| Two elements with equal sort key | Result follows the documented tie-breaker or stability rule. |
| Creating two iterators on the same data | Both obey the same contract; cursor states are independent. |
| Adding elements after creating a snapshot | Snapshot preserves data as of creation time; a new traversal reflects the new element. |
| Modifying structure while a live iterator is active | Behavior follows the collection's contract; do not test fail-fast as a synchronization guarantee. |
| Collection with no order guarantee | Do not write assertions requiring a specific order for `HashSet`/`HashMap`. |
| Priority queue | Verify `poll()` follows the comparator; do not assume the iterator has the same order. |

JUnit 5 example for `TaskBoard`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class TaskBoardTest {
    @Test
    void defaultIteratorUsesInsertionOrder() {
        TaskBoard board = new TaskBoard();
        board.add(new TaskBoard.Task("T-30", "Write documentation", 2));
        board.add(new TaskBoard.Task("T-10", "Fix bug", 1));
        board.add(new TaskBoard.Task("T-20", "Update UI", 2));

        List<String> ids = new ArrayList<>();
        for (TaskBoard.Task task : board) {
            ids.add(task.id());
        }

        assertEquals(List.of("T-30", "T-10", "T-20"), ids);
    }

    @Test
    void priorityViewUsesDocumentedTieBreak() {
        TaskBoard board = new TaskBoard();
        board.add(new TaskBoard.Task("T-30", "Write documentation", 2));
        board.add(new TaskBoard.Task("T-10", "Fix bug", 1));
        board.add(new TaskBoard.Task("T-20", "Update UI", 2));

        List<String> ids = new ArrayList<>();
        for (TaskBoard.Task task : board.byPriority()) {
            ids.add(task.id());
        }

        assertEquals(List.of("T-10", "T-20", "T-30"), ids);
    }

    @Test
    void priorityViewIsSnapshotOfTheCall() {
        TaskBoard board = new TaskBoard();
        board.add(new TaskBoard.Task("T-10", "Fix bug", 1));

        Iterable<TaskBoard.Task> view = board.byPriority();
        board.add(new TaskBoard.Task("T-20", "Write documentation", 2));

        List<String> ids = new ArrayList<>();
        for (TaskBoard.Task task : view) {
            ids.add(task.id());
        }

        assertEquals(List.of("T-10"), ids);
    }
}
```

These tests verify insertion order, ID tie-breaking, and the snapshot semantics of the sorted view. Do not write tests requiring `HashSet` to always return a specific order, because that is not part of its contract.

## Conclusion

Default traversal order is part of a custom collection's contract. Choose it according to data semantics and client expectations: insertion order, sorted order, priority order, or no guaranteed order. Document the comparator, tie-breaking, stability, snapshot timing, behavior upon collection changes, and complexity. When additional traversal modes are needed, reserve `iterator()` for one clear default rule and provide explicitly named or parameterized APIs for alternative orders.
