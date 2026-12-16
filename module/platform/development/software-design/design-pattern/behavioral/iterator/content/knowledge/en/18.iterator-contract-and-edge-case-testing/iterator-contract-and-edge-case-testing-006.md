# Testing `remove()` Before `next()`, Twice in a Row, and After a New `next()`

An iterator does not only define how to retrieve the next element, it also specifies the exact timing when removing the just-visited element is permitted. For an iterator that supports `remove()`, this operation is valid only after `next()` has returned an element and may be performed only once for that element. Calling `remove()` too early or calling it again without retrieving a new element must produce `IllegalStateException`.

Testing these state transitions catches common bugs in custom iterators: removing the wrong element, allowing the same element to be removed multiple times, or forgetting to re-enable removal permission after the subsequent `next()` call. This lesson falls within applying the Iterator pattern: client code works with the traversal contract without needing to know the internal storage structure, while the implementer must maintain the cursor state properly.

## Objectives

After this lesson, learners can:

- State the validity conditions of `Iterator.remove()` according to the Java contract.
- Distinguish `IllegalStateException` from `UnsupportedOperationException` when testing `remove()`.
- Write tests for `remove()` before `next()`, `remove()` twice in a row, and `remove()` after a new `next()`.
- Verify the effect of `hasNext()` and the case of removing the last element.
- Use the same contract test suite to evaluate custom iterators.

## 1. State Contract of `remove()`

According to the `java.util.Iterator` contract, `remove()` removes the last element returned by `next()`. Each successful `next()` call permits at most one corresponding `remove()` call. If `next()` has not been called yet, or `remove()` has already been called after the most recent `next()`, `remove()` must throw `IllegalStateException`.

There are two independent conditions to check:

1. The iterator must support the removal operation. This is an optional operation; an iterator that does not support it may throw `UnsupportedOperationException`.
2. If the iterator supports removal, the current state must permit removing the just-returned element. Otherwise, the call throws `IllegalStateException`.

Therefore, when testing `IllegalStateException`, use an iterator known to support `remove()`, such as the iterator of `ArrayList`. If you use an iterator from an unmodifiable collection, `UnsupportedOperationException` may be thrown before the test verifies the state condition.

### Minimal State Machine

| Scenario | Is `remove()` valid? | Expected outcome for a removal-supporting iterator |
|---|---|---|
| Newly created iterator, `next()` not called yet | No | `IllegalStateException` |
| `next()` returns element `A` | Yes | Removes `A` |
| Already removed `A`, no subsequent `next()` yet | No | `IllegalStateException` |
| Next `next()` returns element `B` | Yes | Removes `B` |
| Called `hasNext()` after `next()`, no new `next()` yet | Still yes | Removes the element most recently returned by `next()` |
| `next()` returns the last element, `hasNext()` is `false` | Yes | Can still remove the last element |

The state can be described with a conceptual flag `canRemove`:

- When the iterator is created, `canRemove` is `false`.
- After each successful `next()` return, `canRemove` becomes `true`.
- After a successful `remove()`, `canRemove` returns to `false`.
- `hasNext()` only checks whether elements remain; it does not change removal permission.

This describes observable behavior. In an implementation, variable names and state storage structures may differ, as long as all operations obey the contract.

## 2. Preparing the JUnit 5 Test Suite

The examples below use `ArrayList` as the source because `ArrayList`'s iterator supports `remove()`. Each test creates its own collection and iterator so one case's state does not affect another.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;
~~~

The tests focus on public outcomes: the exception thrown, which elements remain in the collection, and whether the iterator allows removing the subsequent element after a new `next()` call. There is no need to access internal fields such as `cursor` or `lastReturned`.

## 3. Testing `remove()` Before `next()`

Right after creating an iterator, no element has been returned by `next()`. Hence, there is no valid element to `remove()`.

~~~java
class IteratorRemoveContractTest {

    @Test
    void removeBeforeNextThrowsIllegalStateException() {
        List<String> values =
                new ArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Arrays.asList("A", "B"), values);

        // Traversal still starts from the first element.
        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals(Arrays.asList("B"), values);
    }
}
~~~

This test case verifies three points:

- `remove()` before `next()` throws `IllegalStateException`.
- No element is removed from the collection by the invalid call.
- For `ArrayList`, the iterator can still proceed from the first element and remove it after `next()` returns successfully.

The last point checks the consistency of the specific iterator under test. When writing a test suite for a custom iterator, this is a useful check to catch erroneous state updates even when removal was rejected.

## 4. Testing Calling `remove()` Twice in a Row

After `next()` returns `A`, the first `remove()` removes `A`. The second `remove()` has no new `next()` in between and thus must not remove `B`. It must throw `IllegalStateException` and preserve the remaining elements.

~~~java
class IteratorRemoveTwiceTest {

    @Test
    void secondRemoveWithoutAnotherNextThrowsIllegalStateException() {
        List<String> values =
                new ArrayList<>(Arrays.asList("A", "B", "C"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals(Arrays.asList("B", "C"), values);

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Arrays.asList("B", "C"), values);
    }
}
~~~

If a custom iterator forgets to reset state after removal, the second `remove()` might erroneously remove `B`. Checking the collection after the exception catches this bug, instead of merely confirming that an exception occurred.

## 5. Testing `remove()` After a New `next()`

A subsequent successful `next()` opens removal permission for the element just returned. After removing `A`, the iterator continues by returning `B`; calling `remove()` now must remove `B` successfully.

~~~java
class IteratorRemoveAfterNextTest {

    @Test
    void anotherNextAllowsRemovingTheNewlyReturnedElement() {
        List<String> values =
                new ArrayList<>(Arrays.asList("A", "B", "C"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals(Arrays.asList("B", "C"), values);

        assertEquals("B", iterator.next());
        iterator.remove();
        assertEquals(Arrays.asList("C"), values);
    }
}
~~~

This is an important test case to prevent a common faulty fix: after a successful `remove()`, an implementation permanently sets state to non-removable. The state must be re-enabled whenever `next()` returns a new element.

## 6. Checking That `hasNext()` Does Not Revoke Removal Permission

`hasNext()` only answers whether a next element exists. It does not retrieve an element, move the cursor, or change the most recently returned element. Therefore, calling `hasNext()` one or more times after `next()` does not revoke `remove()` permission.

~~~java
class IteratorRemoveAfterHasNextTest {

    @Test
    void hasNextDoesNotInvalidateTheLastReturnedElement() {
        List<String> values =
                new ArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());

        iterator.remove();
        assertEquals(Arrays.asList("B"), values);
    }
}
~~~

This test catches implementations that accidentally modify removal state inside `hasNext()`. Removal state changes only when `next()` successfully returns an element or when `remove()` successfully removes that element.

## 7. Checking Removal of the Last Element

There is no requirement that a next element remain in order to call `remove()`. The condition is that `next()` has returned an element and that element has not yet been removed. Hence, after retrieving the last element, `hasNext()` may return `false`, yet `remove()` is still valid.

~~~java
class IteratorRemoveLastElementTest {

    @Test
    void canRemoveLastReturnedElementWhenThereIsNoNextElement() {
        List<String> values =
                new ArrayList<>(Arrays.asList("only"));
        Iterator<String> iterator = values.iterator();

        assertEquals("only", iterator.next());
        assertFalse(iterator.hasNext());

        iterator.remove();
        assertTrue(values.isEmpty());
    }
}
~~~

If an implementation ties removal permission to the result of `hasNext()`, it might reject removing the last element. This test case separates the two states: having another element to retrieve next, and having a recently retrieved element eligible for removal.

## 8. Distinguishing `IllegalStateException` and `UnsupportedOperationException`

These two exceptions indicate two different issues:

| Exception | Meaning | How to create a test case |
|---|---|---|
| `IllegalStateException` | The iterator supports `remove()`, but there is no valid element to remove yet or the just-returned element was already removed | Use `ArrayList`'s iterator; call before `next()` or call `remove()` twice in a row |
| `UnsupportedOperationException` | The iterator does not support the removal operation | Use an iterator from an unmodifiable collection and call `remove()` after `next()` |

Example checking an iterator of a read-only list:

~~~java
@Test
void unmodifiableListIteratorDoesNotSupportRemove() {
    List<String> backing =
            new ArrayList<>(Arrays.asList("A", "B"));
    List<String> readOnly = Collections.unmodifiableList(backing);
    Iterator<String> iterator = readOnly.iterator();

    assertEquals("A", iterator.next());
    assertThrows(UnsupportedOperationException.class, iterator::remove);
    assertEquals(Arrays.asList("A", "B"), backing);
}
~~~

Do not write a single test accepting both exceptions for the same iterator and consider it a complete contract check. That approach obscures whether the implementation enforces the state condition properly. Before testing, you must know whether the iterator under test supports `remove()`.

## 9. Applying the Test Suite to Custom Iterators

When implementing a custom `Iterator` for a collection, keep the same scenarios and replace iterator creation with the object under test. For instance, if your collection has an `iterator()` method, the fixture creates that collection, obtains an iterator from it, and retains a reference to the collection to verify the result after `remove()`.

A contract test suite should verify at minimum:

1. `remove()` before `next()` throws `IllegalStateException`.
2. `next()` followed by `remove()` removes the exact element just returned.
3. A second `remove()` without a new `next()` throws `IllegalStateException` and does not remove the subsequent element.
4. A new `next()` permits `remove()` on the newly returned element.
5. `hasNext()` does not alter removal permission.
6. The last element can still be removed after `next()`, even though `hasNext()` returns `false`.
7. If the design does not support removal, `remove()` throws `UnsupportedOperationException` per the chosen contract.

Do not directly inspect internal variable names or storage structures in a contract test suite. An iterator backed by an array, a linked list, or another structure can satisfy the exact same external behavior. If you need to test internal cursor-update algorithms, separate them into unit tests for the implementation; the contract test suite should remain focused on observable behavior.

### Fixture Organization Tip

If multiple iterator classes must satisfy the same contract, you can create a base test class or a method accepting a factory so each class supplies its iterator. Conceptual example:

~~~java
private Iterator<String> createIteratorUnderTest() {
    // Replace with the collection/iterator of the class under test.
    return new ArrayList<>(Arrays.asList("A", "B", "C")).iterator();
}
~~~

In a real project, retain a reference to the source collection if you need to confirm the element was removed from the collection. For read-only iterators or iterators on unmodifiable sources, write a separate test suite for `UnsupportedOperationException` rather than using the successful-removal test cases.

## 10. Common Testing Mistakes

- **Using a source that does not support removal:** the test expects `IllegalStateException` but receives `UnsupportedOperationException`. Choose `ArrayList` for removal-state test cases.
- **Checking only the exception:** an invalid `remove()` may throw the right exception yet corrupt internal state. Check both the collection and subsequent behavior.
- **Calling a new `next()` before the second `remove()`:** this makes the second `remove()` valid, so it no longer tests the double-removal bug.
- **Assuming `hasNext()` consumes an element:** `hasNext()` does not replace `next()` and does not alter removal permission.
- **Assuming no remaining elements means removal is impossible:** `remove()` applies to the element just returned by `next()`, even if it was the last element.
- **Reusing one iterator across multiple test cases:** mutated cursor and collection state can make results depend on execution order. Each case should create a fresh source and iterator.
- **Mixing state exceptions with unsupported exceptions:** `IllegalStateException` and `UnsupportedOperationException` have different causes and require separate test cases.

## 11. Self-Check Exercises

1. Remove the `next()` call in the `removeBeforeNext` test case. Predict the exception and determine whether the collection changes.
2. In the double-`remove()` test case, insert a `next()` call between the two `remove()` calls. Explain why the outcome changes.
3. Call `hasNext()` multiple times after `next()` but before `remove()`. Verify whether removal permission remains valid.
4. Create a list with only one element. Call `next()`, assert `hasNext()` is `false`, and then call `remove()`. Explain why the operation is still valid.
5. Run the state test cases on `ArrayList`'s iterator and the unsupported-removal test case on `Collections.unmodifiableList()`. Explain why you cannot expect both iterators to throw the same exception type in all scenarios.
6. Apply these test cases to your custom iterator. If a case fails, identify which operation updated the cursor state or the removal-eligibility state at the wrong time.

## Conclusion

For iterators that support removal, each successful `next()` return creates exactly one opportunity to call `remove()`. That opportunity ends after a successful `remove()` and is reopened when the subsequent `next()` returns a new element. Testing before `next()`, calling `remove()` twice, calling again after a new `next()`, along with `hasNext()` and last-element cases verifies this contract from the API consumer's perspective. Separating `IllegalStateException` from `UnsupportedOperationException` helps the test suite pinpoint the exact kind of violation.
