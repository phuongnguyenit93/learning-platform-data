# Checklist for Contracts, Structure, Extensibility, and Testing Before Completion

An iterator can work on a simple example yet still fail when the list is empty, during consecutive removals, when the collection changes, or when multiple iterators coexist. Before finalizing an implementation of the **Iterator** design pattern, evaluate the API contract, data structure, extensibility, complexity, and test quality together.

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR** module, the goal is to let client code traverse elements sequentially without knowing how they are stored internally. The checklist below helps authors and reviewers verify that this abstraction truly hides implementation details while keeping behavior predictable when the collection changes.

After this lesson, you can:

- Check an implementation against the `Iterable`, `Iterator`, and `ListIterator` contracts.
- Verify storage structure invariants and cursor state after each operation.
- Evaluate whether an API is extensible enough without leaking internal details.
- Identify risks when a collection changes during traversal or is accessed by multiple threads.
- Build a test matrix covering normal, boundary, error, and performance cases.
- Make a well-founded review decision before marking the work complete.

## 1. Reviewing Layer by Layer of Responsibility

Do not run a single example and conclude the iterator is complete. Review in order from external contract to internal state, then evaluate extensibility and performance.

| Review layer | Key question | Required evidence |
|---|---|---|
| API contract | Does each method exhibit its documented behavior and exceptions? | Tests for valid, invalid, and boundary calls |
| Data structure | Does every operation preserve links, size, and cursor position? | Invariants verified after add/remove operations |
| Abstraction separation | Does client code depend on internal nodes, arrays, or indices? | Examples using `Iterable` and `Iterator` through interface types |
| Extensibility | Does the API allow adding implementations without breaking callers? | Clear contract, proper generics, and no leaked internal state |
| Concurrency and mutation | Is behavior defined when modifying the collection during traversal? | Fail-fast tests or documented consistency policy |
| Performance | Are traversal, lookup, and removal costs suitable for expected usage? | Big-O analysis and benchmarks when needed |
| Testing | Are edge cases and operation sequences covered? | Test matrix, model-based testing, and reproducible results |

A good review must cite evidence for each layer. If a decision depends on a specific implementation, state that implementation explicitly rather than generalizing it into a rule for every `Iterator`.

## 2. Iterator and Iterable Contract Checklist

`Iterable<E>` allows an object to supply an `Iterator<E>`. `Iterator<E>` defines how to check for and retrieve the next element. The following points must be verified:

| Component | Behavior to confirm | Common mistake |
|---|---|---|
| `iterator()` | Creates an iterator at the starting position per the collection contract | Sharing one mutable iterator across all traversals |
| `hasNext()` | Answers whether elements remain without consuming an element | Incrementing the cursor inside `hasNext()` |
| `next()` | Returns the exact next element and advances state by one step | Skipping an element or unintentionally returning the same element |
| `next()` when exhausted | Throws `NoSuchElementException` | Returning `null`, confusing null elements with data exhaustion |
| `remove()` | If supported, removes the element most recently returned by `next()` | Removing the wrong element or allowing repeated removal |
| `remove()` when invalid | Throws `IllegalStateException` per contract when no valid element exists or already removed | Allowing calls before `next()` or twice in a row |
| Unsupported operation | Throws `UnsupportedOperationException` when the API does not support mutation | Advertising removal capability that the implementation cannot perform |

Some iterators are read-only. Under Java's contract, `remove()` is an optional operation; implementations that do not support it may throw `UnsupportedOperationException`. API documentation must state this clearly so callers do not rely on an unpromised behavior.

Review questions should include:

- Does calling `hasNext()` multiple times before `next()` yield the same result without changing state?
- Does each `next()` call return exactly one element in traversal order?
- When elements run out, does `next()` throw `NoSuchElementException`?
- If `remove()` is supported, does it remove only the just-returned element and allow removal only once per `next()` call?
- Does each `iterator()` call create independent traversal state as designed?
- Does a `for-each` loop work through `Iterable` without accessing internal structures?

Basic verification example for a collection supporting removal:

```java
List<Integer> values = new ArrayList<>(List.of(10, 20));
Iterator<Integer> iterator = values.iterator();

assertTrue(iterator.hasNext());
assertTrue(iterator.hasNext()); // Does not consume element.
assertEquals(10, iterator.next());
iterator.remove();              // Removes the just-returned element.
assertThrows(IllegalStateException.class, iterator::remove);
assertEquals(20, iterator.next());
assertThrows(NoSuchElementException.class, iterator::next);
assertEquals(List.of(20), values);
```

For read-only iterators, replace the `remove()` check with an `UnsupportedOperationException` test on a collection whose contract does not support removal.

## 3. Data Structure Invariants Checklist

An iterator is often just the visible layer of a collection. If the underlying structure is broken, the iterator cannot fix that bug. Define invariants specific to the implementation and check them after every structure-mutating operation.

### Singly Linked List

- The list is empty if and only if `head == null`, `tail == null`, and `size == 0`.
- If the list is non-empty, both `head` and `tail` exist.
- `tail.next == null`.
- The number of nodes reachable from `head` equals `size`; there are no cycles.
- Removing the head updates `head`; removing the tail updates `tail`; removing the sole node sets both to `null`.
- The iterator maintains the next node and preceding node needed for removal.

### Doubly Linked List

- `head.prev == null` and `tail.next == null` when the list is non-empty.
- For each adjacent pair of nodes `a` and `b`, `a.next == b` and `b.prev == a` must both hold.
- Both forward and backward node counts equal `size`.
- Removing or inserting a node must update links in both directions.
- `ListIterator` must keep the right position between two elements when changing direction or mutating the list.

### Array or ArrayList

- `size` stays within `0` to array capacity.
- Only the active element region counts as collection data; spare capacity is not logical size.
- Removing an element must shift trailing elements by exactly one slot and update `size`.
- The iterator must not skip or repeat elements after removal during traversal.
- Capacity expansion must not alter the observable element order.

### Iterator State

Sketch or record state before and after each key operation. For a singly linked list iterator, you may need `nextNode`, `nextPrev`, `lastReturned`, and `lastReturnedPrev`. For an array iterator, there is usually a next-element index and last-returned element state. Field layout may vary, but it must answer:

1. Which element is next?
2. Which element was just returned and is still eligible for removal?
3. If the just-returned element is removed, does the next traversal position change?
4. If the collection becomes empty or loses its last element, do head/tail states remain consistent?

Do not check only the final values of the list. A wrong `tail` may not break the current traversal pass yet will cause the next addition to link the wrong node. A wrong `size` counter may expose bugs only when `isEmpty()` is called or when resizing the array.

## 4. API Quality and Extensibility Checklist

The purpose of Iterator is to decouple client code from storage representation. An API passes review when implementations can be swapped without forcing all call sites to be rewritten.

### Keeping the Abstraction Stable

- Callers accept `Iterable<E>`, `Iterator<E>`, or `ListIterator<E>` when only the corresponding contract is needed.
- Never return `Node`, internal arrays, or references that allow direct mutation of the storage structure.
- Never require callers to know internal indices or links if the operation only needs sequential traversal.
- Use generics to preserve element types; avoid raw types and unnecessary casts.
- Each iterator manages its own traversal state; do not store a shared traversal cursor inside the collection.

### Choosing the Right API Level

| Caller need | Appropriate abstraction | Review consideration |
|---|---|---|
| Sequential traversal only | `Iterable<E>` / `Iterator<E>` | Simple API, usable with for-each |
| Bidirectional traversal or insertion/replacement at traversal position | `ListIterator<E>` | Verify cursor, `add`, `set`, `remove` contracts |
| Read data without modifying collection | Read-only iterator | Explicitly document `remove()` is unsupported |
| Traverse snapshots or concurrently mutating data | Collection with suitable snapshot/weakly consistent policy | Clearly specify data visible during traversal |

Do not implement `ListIterator` if the application only needs forward traversal. Each extra method introduces additional state and rules to maintain. Conversely, if an API exposes `ListIterator`, thoroughly test direction reversals, cursor indices, and mutating operation sequences.

### Extending Implementations Without Breaking Contracts

- New collection implementations can be added while code calling through interfaces continues working.
- Documentation states traversal order clearly: insertion order, natural order, key order, or another order.
- Documentation clearly states null allowance, mutability, and exceptions that may be raised.
- Document complexity of key operations, especially `next()` and `remove()`.
- Avoid committing to internal details like array allocation strategy or node layout unless required by the API.
- If contract changes are needed, assess impact on callers and tests before release.

## 5. Collection Mutation and Concurrent Traversal Checklist

Java collections may define fail-fast, snapshot, or weakly consistent iterators depending on implementation. Never assume all iterators behave identically when the collection changes.

For fail-fast iterators such as those of `ArrayList` and `LinkedList`:

- Perform structural modifications through the iterator itself when supported.
- Mutating structure directly on the collection during traversal can cause a subsequent iterator operation to throw `ConcurrentModificationException`.
- `set()` replacing a value at a position in a `List` is typically not a structural modification; `add()` and `remove()` changing size typically are structural modifications.
- The fail-fast mechanism is best-effort only, not a guarantee to detect every modification.
- `ConcurrentModificationException` is not a lock and does not make a collection thread-safe.

During review, ask:

1. Does any code call `collection.add()` or `collection.remove()` while an iterator is active?
2. If multiple threads are involved, where are collection ownership and synchronization specified?
3. Does the application need to see fresh data within the same pass, or does it need a stable snapshot?
4. Can `removeIf`, a dedicated iterator, or a more suitable collection express the intent?
5. Do tests distinguish modifications made via the iterator from external modifications?

Do not force tests to always expect `ConcurrentModificationException` in every concurrent modification scenario. It is a best-effort bug-detection mechanism; tests should verify the documented contract of the specific implementation.

## 6. Complexity and Performance Checklist

Performance evaluation must separate the cost of finding a position from the cost of operating at that position.

| Operation | Array / `ArrayList` | Linked list |
|---|---|---|
| Full traversal | `O(n)` | `O(n)` |
| Get element by index | `O(1)` for array and `ArrayList` | `O(n)` for `LinkedList` |
| Remove identified tail element | `O(1)` for `ArrayList` | `O(1)` if `tail` is tracked or doubly linked list is used |
| Remove at current iterator position | Potentially `O(n)` due to shifting trailing elements | Potentially `O(1)` when iterator retains necessary links |
| Traverse and remove many elements | Repeated removal can become `O(n²)` | Potentially `O(n)` if each node unlink is `O(1)` |

When reviewing a performance claim, check its preconditions. Unlinking a linked-list node is `O(1)` only once the node is located and sufficient link references are available to reconnect neighbors. Finding a node by value or index can still cost `O(n)`. For `ArrayList`, removing at the end requires no shifting; removing in the middle may require shifting a slice of elements.

Additional points to check:

- Does the iterator allocate objects or copy collections unnecessarily?
- Do `hasNext()` and `next()` maintain expected constant-time cost?
- Does each removal repeat a search from the beginning of the list?
- Are redundant references retained that unnecessarily increase memory usage?
- Is the dataset large and representative enough for benchmarks to be meaningful?

Do not draw conclusions from a single `System.nanoTime()` measurement. For serious Java performance comparisons, use JMH, run adequate warm-up and multiple iterations, use equivalent datasets, and separate collection setup time from traversal/removal time. Big-O explains growth trends in `n`; benchmarks reveal constants, cache effects, and allocation overhead in real environments.

## 7. Pre-Completion Test Matrix

The matrix below serves as a starting point for an iterator implementation. Adjust according to the capabilities the API actually advertises.

| Group | Case | Expected outcome to verify |
|---|---|---|
| Empty | Create iterator on empty collection | `hasNext()` is `false`; `next()` throws `NoSuchElementException` |
| Single element | Traverse one element completely | Returns the element, then exhausted |
| Ordering | Multiple distinct elements | No duplicates, no omissions, matches promised order |
| Repeated check | Call `hasNext()` multiple times | Does not alter the next element |
| Remove first | Remove first element during traversal | Head/cursor and size remain accurate |
| Remove middle | Remove an element in the middle | Links or elements shift properly |
| Remove last | Remove last element | Tail and exhaustion state remain accurate |
| Consecutive removals | Remove two or more adjacent elements | Next element is not skipped |
| Remove contract | Call before `next()` or twice in a row | `IllegalStateException` when operation is supported |
| Unsupported mutation | Call optional operation on read-only iterator | `UnsupportedOperationException` per contract |
| Direction reversal | `next()` then `previous()` and vice versa | Element and cursor match `ListIterator` rules |
| Indices | Start, middle, end, and after add/remove | `nextIndex()` / `previousIndex()` are accurate |
| Multiple iterators | Create two iterators on the same collection | Independent traversal state per design |
| External modification | Add/remove on collection while iterator is open | Behavior matches published policy |
| Null | Collection permits `null` | Does not confuse null element with exhaustion |
| Large data | Traverse collection with many elements | No stack overflow, no omissions; reasonable performance |

### Testing Multiple Independent Iterators

A common design mistake is placing the traversal index inside the collection instead of inside each iterator. Two loops can then interfere with one another. The following test catches this bug:

```java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
Iterator<String> first = values.iterator();
Iterator<String> second = values.iterator();

assertEquals("A", first.next());
assertEquals("A", second.next());
assertEquals("B", first.next());
assertEquals("B", second.next());
```

Both iterators start at the beginning of the list without sharing a cursor. If a collection has a different special policy, that policy must be documented and tested accordingly.

### Reference-Model Testing

For custom collections, use an `ArrayList` as a reference model. Generate reproducible sequences of add, traverse, and remove operations using a fixed seed; after each operation, compare contents, `size`, and emptiness between the two structures. For linked lists, additionally assert head/tail and link invariants. This catches bugs that surface only after long operation sequences not covered by manual examples.

## 8. Sample Review Checklist for Pull Requests

When reviewing iterator-related changes, record the result per item instead of writing just "checked":

```text
Iterator design review

[ ] hasNext/next/remove contract is implemented accurately.
[ ] next() throws NoSuchElementException when exhausted.
[ ] remove() adheres to published state rules and exceptions.
[ ] head/tail/size/link invariants hold after every operation.
[ ] Each iterator owns its own cursor and does not expose internal structure.
[ ] Collection modification and fail-fast policy is documented.
[ ] next/remove complexity matches the use case.
[ ] Tests cover empty, single-element, start/middle/end, and consecutive removals.
[ ] Tests cover multiple iterators and external modifications if applicable.
[ ] Documentation states traversal order and unsupported operations clearly.

Review outcome: PASS / CHANGES REQUESTED
Evidence: test names, run results, and remaining limitations.
```

An item should be checked off only with concrete evidence. If the API does not support `remove()`, that item can still pass when the limitation is documented and `UnsupportedOperationException` is tested. If fail-fast is not part of the implementation's contract, document the actual policy instead of mechanically forcing `modCount` additions.

## 9. Completion Criteria

Before closing the task, implementers and reviewers should agree on the following conditions:

1. **Clear contract:** Callers know how to traverse, mutability rules, element order, and possible exceptions.
2. **Sound structure:** Collection invariants and iterator state hold across valid operation sequences.
3. **Useful abstraction:** Calling code depends on appropriate interfaces without needing access to storage details.
4. **Controlled extensibility:** The API does not advertise unsupported capabilities and avoids unnecessary state.
5. **Defined mutation behavior:** Behavior when the collection is modified during traversal is documented; fail-fast is not confused with synchronization.
6. **Substantiated performance:** Complexity is analyzed under accurate operational preconditions; benchmarks are used when necessary.
7. **Thorough test coverage:** Normal, boundary, exception, multi-iterator, and invariant cases all have appropriate evidence.

An iterator is complete when its external contract is clear, its internal structure preserves invariants, and critical use cases are tested. This checklist enables systematic reviews, avoids drawing conclusions from a single example, and establishes clear grounds to decide whether an implementation is ready for the next step or still needs revision.
