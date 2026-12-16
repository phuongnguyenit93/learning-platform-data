# Testing Structural Modifications According to the Published Fail-Fast Policy

Iterator provides a sequential traversal mechanism without forcing client code to know how the collection stores elements. For an API to be used safely and predictably, the iterator's contract must describe what happens when the collection changes during traversal. Some collections choose a fail-fast policy: the iterator attempts to detect structural modifications not performed through that iterator itself and reports `ConcurrentModificationException` when continuing traversal.

Testing this policy must adhere to the behavior the API has published. Not every iterator in Java is fail-fast; `Iterator` does not impose that policy on all collections. Even for fail-fast collections like `ArrayList`, Java documentation describes detection as best-effort. Therefore, tests should create reproducible structural-modification scenarios, verify public behavior at the specified traversal operation, and avoid turning implementation details into broader guarantees.

## 1. Identifying Which Changes Count as Structural Modifications

Before writing tests, determine how the collection and API under test define a structural modification. For `ArrayList`, operations that change the number of elements such as `add`, `remove`, and `clear` are structural modifications. Replacing a value at an index with `set` does not change the list size and is not considered a structural modification in how `ArrayList` implements its fail-fast policy.

A modification performed through the iterator itself is permitted under the iterator contract. For example, after calling `next()`, `Iterator.remove()` can remove the element just returned and the iterator must continue operating according to its rules. `ListIterator` also provides `add()` and `set()`; `add()` and `remove()` update structure through the iterator, while `set()` replaces the current element. These valid operations must not invalidate the iterator itself.

You should not apply `ArrayList`'s definition to every collection. A custom collection may define structural modification differently; a concurrent collection may provide weakly consistent or snapshot iterators rather than fail-fast ones. Read the contract of the specific type and clearly document which kinds of changes the API treats as structural.

| Operation | Interpretation when testing `ArrayList` |
|---|---|
| Calling `list.add(value)` after creating the iterator | Structural modification outside the iterator; the next traversal may detect it and throw `ConcurrentModificationException` |
| Calling `list.remove(index)` or `list.clear()` after creating the iterator | Structural modification outside the iterator |
| Calling `iterator.remove()` after a valid `next()` | Modification performed through the iterator; the iterator remains usable |
| Calling `list.set(index, value)` | Replaces value without changing structure; should not expect fail-fast solely from this operation |
| Creating a new iterator after the collection has changed | The new iterator starts with the collection's current state |

## 2. Testing a Modification Outside the Iterator

A basic fail-fast test should execute steps on the same thread: create the collection, obtain the iterator, begin traversing, modify structure directly on the collection, and then invoke the next traversal operation. This ordering makes clear that the iterator existed before the modification and that the modification did not go through that iterator.

The example below uses JUnit 5 to test `ArrayList`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;

import org.junit.jupiter.api.Test;

class ArrayListFailFastTest {
    @Test
    void nextThrowsAfterExternalStructuralAddition() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        values.add("C");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }
}
```

Subsequent test snippets are illustrative methods; when adding them to a project, place them inside the test class and reuse the imports at the top of the file.

`next()` is called after the list has changed. This is the traversal-behavior check point used in the example; the test does not require the exception to appear immediately when calling `iterator()` or `hasNext()`. For `ArrayList`, `hasNext()` does not necessarily check for structural modifications. The general `Iterator` contract also does not require every query operation to detect modifications.

You can test external element removal in a similar way:

```java
@Test
void nextThrowsAfterExternalStructuralRemoval() {
    List<String> values = new ArrayList<>(List.of("A", "B", "C"));
    Iterator<String> iterator = values.iterator();

    assertEquals("A", iterator.next());
    values.remove("B");

    assertThrows(ConcurrentModificationException.class, iterator::next);
}
```

Both examples use clear size-changing modifications executed in deterministic order. They test the published fail-fast policy for `ArrayList`; they do not prove that every concurrent modification in every collection is detected.

## 3. Distinguishing Modifications via the Iterator from Direct Modifications

Another important test confirms that the iterator remains usable after its own valid removal operation. If only exception-throwing cases are tested, the test suite could miss a bug where the iterator invalidates itself after `remove()`.

```java
@Test
void iteratorCanContinueAfterItsOwnRemove() {
    List<String> values = new ArrayList<>(List.of("A", "B"));
    Iterator<String> iterator = values.iterator();

    assertEquals("A", iterator.next());
    iterator.remove();

    assertEquals("B", iterator.next());
    assertEquals(List.of("B"), values);
}
```

The removal here is performed through the iterator. The iterator updates the necessary internal state so the subsequent `next()` call continues at the right position. If `iterator.remove()` were replaced with `values.remove("A")`, that would be a direct modification on the collection and the fail-fast policy might trigger.

`ListIterator` must also be tested according to its contract. For example, `add()` inserts an element at the cursor position and adjusts the cursor; the next `next()` call must continue after the newly inserted element:

```java
@Test
void listIteratorCanAddAndContinue() {
    List<String> values = new ArrayList<>(List.of("A", "B"));
    ListIterator<String> iterator = values.listIterator();

    assertEquals("A", iterator.next());
    iterator.add("X");

    assertEquals("B", iterator.next());
    assertEquals(List.of("A", "X", "B"), values);
}
```

For `ListIterator`, add cases for `remove()` after `next()` or `previous()`, and `set()` replacing the current element. These operations have their own state rules: `remove()` and `set()` are valid only when the iterator has returned an eligible element and no operation has invalidated that update permission. Testing `IllegalStateException` for out-of-order calls belongs to the iterator's state contract; do not confuse this error with `ConcurrentModificationException`.

## 4. Testing Non-Structural Changes

A balanced test suite also needs to verify that non-structural operations are not mistaken for structural modifications. With `ArrayList`, `set()` replaces an element at an existing index without changing size. Existing iterators can still continue and read the new value when reaching that element:

```java
@Test
void replacingAnElementDoesNotInvalidateArrayListIterator() {
    List<String> values = new ArrayList<>(List.of("A", "B"));
    Iterator<String> iterator = values.iterator();

    values.set(1, "B*");

    assertEquals("A", iterator.next());
    assertEquals("B*", iterator.next());
}
```

This is `ArrayList`-specific behavior. If another collection's API publishes a different policy, write tests according to that contract. Do not assume that every content change is a structural modification, or that every size-preserving operation leaves iterators unaffected across all designs.

## 5. Testing a New Iterator and Edge Cases

Once a collection has changed, a new iterator must reflect the current state and contract. This differs from continuing to use an old iterator created prior to the modification:

```java
@Test
void newIteratorStartsFromTheUpdatedCollection() {
    List<String> values = new ArrayList<>(List.of("A", "B"));
    values.add("C");

    Iterator<String> newIterator = values.iterator();
    assertEquals("A", newIterator.next());
    assertEquals("B", newIterator.next());
    assertEquals("C", newIterator.next());
}
```

There is no need to retain the old iterator in this test; the case of the old iterator being affected is already covered by dedicated fail-fast tests. Separating test objectives makes failures easier to localize: one test verifies the old iterator is affected per policy, while another verifies a new iterator traverses the current data.

Edge cases should be considered according to the published contract:

- **Empty collection:** a new iterator has `hasNext()` returning `false`; calling `next()` when no elements remain must throw `NoSuchElementException` per the `Iterator` contract.
- **Single element:** traverse the element and then check behavior when calling `next()` again.
- **Modification before the first `next()`:** create an iterator, add or remove an element directly, then call `next()` to test the fail-fast policy.
- **Modification after partial traversal:** start traversing at least one element and then structurally modify; verify the next traversal operation per contract.
- **Modification after the iterator is exhausted:** only test the detection point if the API explicitly publishes that behavior; do not infer a precedence order between `ConcurrentModificationException` and `NoSuchElementException` across all iterator types.
- **Calling `remove()` in an invalid state:** check `IllegalStateException` before `next()` or after already removing the just-returned element.
- **Creating multiple iterators:** verify valid operations on one iterator do not accidentally corrupt another iterator's state, per the collection's policy.

With `ArrayList`, tests can verify the exception at a `next()` call after a structural modification. Do not require `hasNext()` to always throw or require the iterator to detect modifications at the exact instant the collection is modified if the API documentation does not promise that.

## 6. Do Not Turn Implementation Details into the Contract

A common fail-fast implementation uses a structural version counter. The iterator records the version upon creation; the collection increments the version on structural changes; the iterator compares versions before continuing traversal. This is a common implementation technique, yet API tests should not directly access fields like `modCount`, `expectedModCount`, or use reflection to check them.

Instead, test through public behavior:

1. Create the collection and iterator using public APIs.
2. Perform a structural modification through another reference to the collection.
3. Call the subsequent traversal operation that the contract specifies can detect modifications.
4. Verify the exception type and data state per contract.
5. Create a new iterator to verify traversal of the updated state.

If testing a custom iterator, you may use an internal version counter to implement the policy. However, tests should still verify `Iterator`/`ListIterator` operations and observable outcomes. This allows changing internal structures without rewriting the entire test suite.

Additionally, avoid over-specifying internal method call counts, specific counter values, or the exact line where an exception is thrown if the API does not publish those details. Contract tests should focus on the kind of change, the subsequent traversal operation, and outcomes API consumers have the right to rely on.

## 7. Limits of Multi-Threaded Testing

`ConcurrentModificationException` is not a synchronization mechanism and does not prove that a collection is safe for concurrent access by multiple threads. A structural modification from the same thread after creating an iterator can also trigger fail-fast. Conversely, under real contention between threads, a fail-fast iterator only makes a best-effort attempt to detect changes; Java documentation warns against relying on this detection to guarantee program correctness.

Therefore, separate two goals:

- **Testing the fail-fast policy:** use a single thread and deterministic operation order as in the examples above. Results are easily reproducible and directly test the iterator contract.
- **Testing synchronization and thread safety:** verify locks, snapshots, or concurrent collection mechanisms protect data as designed. If thread coordination is needed in tests, use `CountDownLatch`, `CyclicBarrier`, or appropriate synchronization utilities instead of `Thread.sleep()` to establish a controllable schedule.

Do not write multi-threaded tests that launch two threads, sleep for some duration, and assert that the iterator must definitely throw `ConcurrentModificationException`. Thread scheduling depends on the OS and machine load; tests can pass intermittently or flake. With `ArrayList` accessed unsynchronized from multiple threads, the access itself is unsafe. If a collection must be shared, synchronize properly or use a collection with an appropriate concurrency contract.

If a custom API publishes a concurrent-modification detection guarantee stronger than best-effort, tests must rely on that exact guarantee and the designed synchronization mechanism. You can use a latch to force the updating thread to finish before the traversing thread resumes, then verify the promised behavior. Do not generalize such a test into a guarantee for `ArrayList` or all Java iterators.

## 8. Common Mistakes When Writing Fail-Fast Tests

- **Assuming every iterator is fail-fast:** `Iterator` does not require all collections to throw `ConcurrentModificationException`. First determine the policy of the type under test.
- **Modifying via the iterator yet expecting an exception:** `Iterator.remove()` and valid `ListIterator` updates are part of the contract, not equivalent to modifying the collection directly.
- **Checking only `hasNext()`:** not every iterator checks for structural modifications at this call. Pick the operation specified by the contract, typically `next()` in `ArrayList` tests.
- **Treating `set()` as a structural modification of `ArrayList`:** replacing an element does not change list size and should not be tested like `add()` or `remove()`.
- **Relying on exceptions to protect data:** fail-fast is a signal detecting iterator misuse, not a substitute for locks or thread-safe data structures.
- **Inspecting internal fields:** tests depending on `modCount` or private class structure become brittle when implementation changes.
- **Using `sleep()` to synchronize tests:** sleep durations do not create deterministic execution order; use synchronization primitives to establish happens-before relationships when testing concurrency.
- **Combining multiple goals into one test:** separate exception tests, new-iterator tests, valid removal operations, and non-structural changes to know precisely which contract was violated.

## 9. Review Checklist Before Finalizing

Before accepting a test suite for a fail-fast iterator, confirm:

- Is the fail-fast policy clearly documented by the collection or API?
- Do tests distinguish structural modifications from non-structural value updates?
- Are there cases for direct additions and removals after the iterator is created?
- Do tests verify that valid updates via `Iterator` or `ListIterator` do not invalidate the iterator itself?
- Is a new iterator tested after the collection changes?
- Are exceptions checked at the traversal operation specified by the contract, rather than assuming every call must detect changes?
- Do tests avoid depending on internal fields and arbitrary thread scheduling?
- Are thread-safety tests separated from fail-fast tests?

A good test suite clarifies the boundary between modifications allowed through the iterator and external structural modifications. It verifies the published fail-fast behavior accurately while respecting the best-effort limits of standard Java iterators. When the contract is accurately specified and tests focus on observable behavior, consumers can predict how the iterator reacts when the collection changes without relying on implementation details.
