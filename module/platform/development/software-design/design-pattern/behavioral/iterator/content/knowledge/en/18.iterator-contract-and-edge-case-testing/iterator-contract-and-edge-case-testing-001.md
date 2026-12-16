# Building a Test Matrix for Read-Only and Mutable Iterators

An iterator may allow reading only or also allow removing elements during traversal. Both types must follow the fundamental Iterator contract: `hasNext()` indicates whether more elements remain, and `next()` returns the next element and throws `NoSuchElementException` when exhausted. The main difference lies in the modification operations that the iterator supports and the valid states for performing them.

When designing a collection following the Iterator pattern, you should not test only a loop running over a few elements. You need to build a matrix covering the empty state, the last element, `null` values if permitted, duplicate elements, multiple iterators, the `remove()` operation, and structural changes outside the iterator. The matrix helps turn the contract into test cases with clear expected outcomes.

## Identifying the Two Contracts to Test

A **read-only iterator** allows calling `hasNext()` and `next()` to observe data. If the API declares that `remove()` is not supported, calling `remove()` must throw `UnsupportedOperationException` and leave the collection unchanged. A read-only view such as `Collections.unmodifiableList(...)` provides an iterator with this behavior.

A **mutable iterator** supports `remove()` according to the Iterator contract. Only after a successful `next()` call does the iterator have permission to remove the element just returned. After removal, this permission is consumed; calling `remove()` again without a new `next()` must throw `IllegalStateException`. The iterator must also continue from the next element without skipping or repeating elements.

Mutability is part of the collection contract. You should not assume every `Iterator` supports `remove()`: it is an optional operation. Similarly, if the API provides `ListIterator`, you need to create separate tests for `add()`, `set()`, `previous()`, and cursor indices.

## Basic Test Matrix

The table below assumes the read-only iterator has declared `remove()` as an unsupported operation, while the mutable iterator is one that supports `remove()` like `ArrayList`:

| Case | Read-only iterator | Mutable iterator |
|---|---|---|
| Empty collection | `hasNext()` is `false`; `next()` throws `NoSuchElementException` | Same result |
| Single-element collection | Returns the element once then is exhausted | Returns the element once then is exhausted |
| Calling `hasNext()` multiple times | Does not advance the cursor | Does not advance the cursor |
| Duplicate elements | Returns each occurrence in traversal order | Same result |
| `null` value, if the collection allows it | Returns `null` as a normal element | Same result |
| `remove()` before `next()` | Throws `UnsupportedOperationException` per read-only contract | Throws `IllegalStateException` |
| `remove()` after `next()` | Throws `UnsupportedOperationException`; data unchanged | Removes the element just returned |
| Calling `remove()` twice in a row | Still unsupported; throws `UnsupportedOperationException` | Second call throws `IllegalStateException` |
| `remove()` then `next()` | Not applicable because `remove()` is unsupported | Continues with the next element without skipping |
| Two iterators on the same collection | Each iterator has its own traversal state | Each iterator has its own state; modifying via one iterator may cause the other to fail-fast |
| Collection structurally modified from outside | A read-only view does not automatically create a snapshot; the backing iterator may fail-fast | A fail-fast iterator may throw `ConcurrentModificationException` |

The matrix needs to reflect the actual policy of the collection under test. If a read-only collection is an immutable snapshot, the result when the source changes will differ from a read-only view that reflects a backing collection. If a mutable iterator only supports a subset of operations, clearly document which operations are supported and test according to that contract.

## Setting Up Test Data

You can use `ArrayList` as a mutable collection and `Collections.unmodifiableList()` as a read-only view. This view prevents modifications through the view itself, while still remaining backed by the source list:

~~~java
List<String> source = new ArrayList<>(
    Arrays.asList("A", "B", "C")
);

List<String> readOnlyView =
    Collections.unmodifiableList(source);

Iterator<String> readOnlyIterator = readOnlyView.iterator();
Iterator<String> mutableIterator = source.iterator();
~~~

The two iterators in the example above share the same backing list. In each independent test, create fresh data so that removals in one test do not affect another test. If you want to test multiple iterators concurrently, sharing the same collection is intentional and should be clearly described in the test name.

An unmodifiable view is not synonymous with a snapshot. If other code modifies `source`, `readOnlyView` reflects that change. An iterator created before the structural change may still detect the modification according to the policy of the backing iterator, such as `ArrayList`.

## Testing the Empty and Exhausted States

An empty collection must produce a valid iterator. `hasNext()` returns `false` from the start; `next()` throws `NoSuchElementException`. Do not return `null` to indicate exhaustion because `null` can be a valid element value.

~~~java
List<String> empty = new ArrayList<>();
Iterator<String> iterator = empty.iterator();

assertFalse(iterator.hasNext());
assertThrows(NoSuchElementException.class, iterator::next);
~~~

For a single-element collection, the first `next()` must return that element. Only the subsequent call throws `NoSuchElementException`:

~~~java
List<String> one = new ArrayList<>(Arrays.asList("only"));
Iterator<String> iterator = one.iterator();

assertTrue(iterator.hasNext());
assertEquals("only", iterator.next());
assertFalse(iterator.hasNext());
assertThrows(NoSuchElementException.class, iterator::next);
~~~

These tests should run on both read-only and mutable iterators. Whether the iterator supports `remove()` does not change the exhaustion contract.

## Testing That `hasNext()` Does Not Advance the Cursor

`hasNext()` only answers whether elements remain. Calling the method multiple times must not consume an element:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B")
);
Iterator<String> iterator = values.iterator();

assertTrue(iterator.hasNext());
assertTrue(iterator.hasNext());
assertTrue(iterator.hasNext());
assertEquals("A", iterator.next());
~~~

If `hasNext()` accidentally increments the cursor, calling `next()` will skip the first element or return the wrong element. Include this case in the matrix for both types of iterators.

## Testing `remove()` on a Read-Only Iterator

For an iterator declared as read-only, tests must verify that `remove()` is rejected and the collection remains unchanged. You should call `next()` first to position at the current element, then attempt `remove()`:

~~~java
List<String> source = new ArrayList<>(
    Arrays.asList("A", "B", "C")
);
List<String> readOnly =
    Collections.unmodifiableList(source);
Iterator<String> iterator = readOnly.iterator();

assertEquals("A", iterator.next());
assertThrows(
    UnsupportedOperationException.class,
    iterator::remove
);
assertEquals(Arrays.asList("A", "B", "C"), source);
~~~

`UnsupportedOperationException` expresses that the operation is not part of the supported contract. For custom read-only iterators, ensure `remove()` does not accidentally modify data before throwing the exception.

Some read-only implementations throw `UnsupportedOperationException` immediately when `remove()` is called, regardless of whether `next()` has been called. Do not rely on the internal check order if the API only guarantees that `remove()` is unsupported.

## Testing `remove()` on a Mutable Iterator

A mutable iterator must remove the element most recently returned by `next()`. After removal, the iterator continues at the next element:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B", "C")
);
Iterator<String> iterator = values.iterator();

assertEquals("A", iterator.next());
iterator.remove();

assertEquals(Arrays.asList("B", "C"), values);
assertEquals("B", iterator.next());
~~~

In addition to the collection result, check the iterator state:

- `remove()` before `next()` throws `IllegalStateException`.
- `remove()` after a successful `next()` removes the exact element just returned.
- A second `remove()` without a new `next()` throws `IllegalStateException`.
- After `remove()`, `next()` continues with the next element.
- If the subsequent `next()` returns a new element, `remove()` can remove that element.

Do not check only the collection size. A cursor-shifting bug can preserve the right size while causing the iterator to skip an element or return an old element again. Explicitly assert the order of remaining elements and the return value of the next `next()` call.

## Distinguishing Duplicate Values and `null`

An iterator traverses each occurrence; it does not deduplicate elements on its own. If a list contains `[A, A, B]`, the first two `next()` calls must both return `A`. When a mutable iterator calls `remove()` after the first `next()`, it removes only the single `A` just returned; the remaining `A` must still be visited.

If the collection permits `null`, the iterator must return `null` as normal data:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", null, "B")
);
Iterator<String> iterator = values.iterator();

assertEquals("A", iterator.next());
assertTrue(iterator.hasNext());
assertNull(iterator.next());
assertEquals("B", iterator.next());
assertFalse(iterator.hasNext());
~~~

Do not use a `null` return value to decide whether the iterator is exhausted. Rely on `hasNext()` and the `next()` contract.

## Testing Multiple Iterators and External Modification

Each call to `iterator()` normally creates an independent traversal state. Two iterators can start from the beginning of the collection and advance separately:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B")
);
Iterator<String> first = values.iterator();
Iterator<String> second = values.iterator();

assertEquals("A", first.next());
assertEquals("A", second.next());
assertEquals("B", first.next());
assertEquals("B", second.next());
~~~

If one mutable iterator removes an element, the other iterator may become stale. With `ArrayList`, a structural modification outside the iterator may cause the old iterator to throw `ConcurrentModificationException` on the next version-checked operation:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B")
);
Iterator<String> iterator = values.iterator();

values.add("C"); // Modify collection outside the iterator

assertThrows(
    ConcurrentModificationException.class,
    iterator::next
);
~~~

This test is for fail-fast implementations like `ArrayList`, not a general requirement that every `Iterator` in Java must throw `ConcurrentModificationException`. Fail-fast is documented as best-effort; do not use this exception as a synchronization mechanism across threads.

## JUnit 5 Test Suite for the Matrix

The following tests group the key cases into one class. Each test creates a fresh collection so test state does not depend on execution order:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IteratorContractMatrixTest {
    private List<String> sample() {
        return new ArrayList<>(Arrays.asList("A", "B", "C"));
    }

    @Test
    void readOnlyIteratorDuyetDuVaKhongChoXoa() {
        List<String> source = sample();
        List<String> view = Collections.unmodifiableList(source);
        Iterator<String> iterator = view.iterator();

        assertEquals("A", iterator.next());
        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
        assertEquals(Arrays.asList("A", "B", "C"), source);
        assertEquals("B", iterator.next());
    }

    @Test
    void mutableIteratorXoaPhanTuVuaTraVeVaTiepTuc() {
        List<String> values = sample();
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("B", "C"), values);
        assertEquals("B", iterator.next());
    }

    @Test
    void mutableRemoveTruocNextNemIllegalStateException() {
        List<String> values = sample();
        Iterator<String> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(3, values.size());
    }

    @Test
    void mutableRemoveHaiLanChoCungMotPhanTuNemIllegalStateException() {
        List<String> values = sample();
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Arrays.asList("B", "C"), values);
    }

    @Test
    void iteratorRongVaHetPhanTuDungHopDong() {
        Iterator<String> empty = new ArrayList<String>().iterator();

        assertFalse(empty.hasNext());
        assertThrows(NoSuchElementException.class, empty::next);

        Iterator<String> one =
            new ArrayList<>(Arrays.asList("only")).iterator();
        assertEquals("only", one.next());
        assertFalse(one.hasNext());
        assertThrows(NoSuchElementException.class, one::next);
    }

    @Test
    void hasNextLapLaiKhongTieuThuPhanTu() {
        Iterator<String> iterator = sample().iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
    }

    @Test
    void iteratorDuyetDuGiaTriTrungVaNull() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "A", null, "B")
        );
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("A", iterator.next());
        assertNull(iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void haiIteratorCoTrangThaiDocLap() {
        List<String> values = sample();
        Iterator<String> first = values.iterator();
        Iterator<String> second = values.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void arrayListIteratorPhatHienThayDoiCauTrucBenNgoai() {
        List<String> values = sample();
        Iterator<String> iterator = values.iterator();

        values.add("D");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

This test class covers read-only iterators, mutable iterators, the empty state, exhaustion, repeated `hasNext()`, duplicate values, `null`, multiple iterators, and external modification. If a custom collection has a different policy than `ArrayList`, adjust the fail-fast cases according to its published contract instead of copying `ArrayList` expectations.

## Extending the Matrix for `ListIterator`

`ListIterator` adds `previous()`, `hasPrevious()`, `nextIndex()`, `previousIndex()`, `add()`, and `set()`. If the collection provides this interface, add the following test groups:

| Group | Cases to check |
|---|---|
| Reverse traversal | Empty list, start position, end position, `previous()` after `next()` |
| Indices | `nextIndex()`/`previousIndex()` at start, middle, end, and after removal |
| `add()` | Inserts at cursor, cursor advances properly, prior `remove()`/`set()` eligibility is invalidated |
| `set()` | Replaces only the element most recently returned by `next()`/`previous()` |
| `remove()` | Removes the element just returned in either direction; cannot remove twice |

Do not merge `ListIterator` tests into basic `Iterator` results if the API only provides `Iterator`. The matrix must match the exact interface the collection commits to supporting.

## Interpreting Test Results

When a test fails, identify the contract category before modifying code:

- Wrong or skipped element: check the cursor, traversal order, and element shifting after `remove()`.
- Wrong exception: check whether the operation is supported, the `lastReturned` state, and the exhaustion condition.
- Collection changes despite a read-only iterator: check whether the view truly blocks mutating operations or is merely another reference to the backing collection.
- Second iterator continues when the contract requires fail-fast: check `modCount`/`expectedModCount` and where the check is performed; remember that fail-fast is best-effort only.
- Test depends on arbitrary order: check whether the implementation guarantees order before writing positional assertions.

A good matrix states preconditions, operations, return values, post-operation collection state, and expected exceptions. As a result, tests do not merely confirm a loop runs—they verify the iterator contract in every state.

## Application Guidelines

- Clearly establish whether an iterator is read-only or supports `remove()`; do not assume all iterators are mutable.
- Test empty, single-element, multi-element, `null`, and duplicate values if the collection permits them.
- For mutable iterators, check `remove()` before `next()`, after `next()`, twice in a row, and the ability to continue traversing.
- For read-only iterators, verify that `remove()` throws `UnsupportedOperationException` and data remains unchanged.
- Test multiple independent iterators and external structural modifications according to the published fail-fast policy.
- If `ListIterator` is provided, add a separate matrix for reverse traversal, indices, `add()`, and `set()`.
- Do not treat fail-fast as a thread-safety guarantee or synchronization mechanism.

Building the matrix before writing tests helps the development team see all states that must be verified for both read-only and mutable iterators. Assertions then stay aligned with the contract, make failures easy to diagnose, and can be reused when changing the collection's internal storage structure.
