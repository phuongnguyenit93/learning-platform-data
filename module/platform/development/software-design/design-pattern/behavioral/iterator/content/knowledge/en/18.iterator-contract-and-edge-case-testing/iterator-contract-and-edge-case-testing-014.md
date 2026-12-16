# Comparing a Custom Iterator Against a Reference Result Model

When implementing a custom `Iterator`, bugs rarely occur in a single element retrieval; instead, they arise in the state between calls: advancing the cursor too early, skipping an element after removal, returning an element twice, or mishandling exhaustion. A loop that works over a few sample elements is not enough to prove the iterator obeys the contract.

A systematic way to verify is comparing the custom iterator's output against a simple reference model. The reference model expresses the expected result using a familiar structure, such as `List` and Java's standard iterator. Both are initialized from the same input, receive the same sequence of operations, and their observed outcomes are compared. This approach catches discrepancies in order, occurrence counts, removal state, and edge cases.

This lesson falls within the Iterator pattern: client code traverses sequentially without needing to know internal storage structure. Examples focus on Java `Iterator` and `Iterable`, while also showing how to extend testing to `ListIterator`, collection modifications, and concurrent traversal contracts.

## 1. Define the Contract Before Creating a Reference Model

A reference model is useful only when we know precisely that two implementations must do the same thing. Before writing tests, document the iterator's contract.

For `Iterator<E>`, core behaviors include:

- `hasNext()` indicates whether a next element exists. Calling this method multiple times must not advance traversal position.
- `next()` returns the next element and advances traversal state. When no elements remain, it throws `NoSuchElementException`.
- `remove()` is an optional operation. If supported, it removes the element returned by the most recent `next()` call. Calling before `next()` or calling a second time without a new `next()` must be rejected with `IllegalStateException`. Iterators that do not support removal may throw `UnsupportedOperationException`.

The collection contract must also be specified: Is traversal order stable, are duplicate elements allowed, is `null` accepted, can iterators be created multiple times, and how are collection modifications handled during traversal? You cannot pick an accurate reference model without knowing these details.

The example in this lesson builds an ordered `IntSequence` that allows adding integers and supports removing elements through its iterator. Each iterator maintains its own position. External structural modifications while an iterator is active will be detected via a best-effort fail-fast mechanism. This is the contract chosen for the example, not a mandatory rule for every iterator.

## 2. What Is a Reference Model?

A reference model is a simple, easy-to-understand implementation representing expected outcomes. When testing a custom iterator, you can create two objects from the same input data:

- The actual object using the custom collection or iterator under test.
- The reference object using a simple structure, such as `ArrayList`, with the JDK's standard iterator.

Then apply the same operations to both. For example, if a test traverses and removes all even numbers, both the custom iterator and the reference iterator read each element and remove matching elements together. Finally, compare the remaining lists and the observed element sequences.

| Component | Role |
|---|---|
| Common input | Ensures both sides start from identical data |
| Custom implementation | Subject under test |
| Reference model | Simple representation to compute expected outcomes |
| Operation sequence | Steps for traversing, checking, removing, or mutating data |
| Observed results | Return values, order, exceptions, and final state |
| Comparison | Detects discrepancies between actual and reference |

The reference model should not copy the custom iterator's algorithm verbatim. If both share the same cursor variable and the same cursor-update logic, a bug in that update logic could appear on both sides. Pick a simpler representation based on a widely used mechanism, or compute expected results directly from input data.

For example, for read-only operations, the expected list can be constructed directly from the input. For removal operations, `ArrayList` and the standard iterator form a convenient model because they already define `Iterator.remove()` behavior clearly.

## 3. Implementing a Testable Iterator

First, create a small collection for illustration. The class stores integers in insertion order. The iterator stores the index of the next element, the index of the element just returned, and the collection's structural modification count.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class IntSequence implements Iterable<Integer> {
    private final List<Integer> values = new ArrayList<>();
    private int modCount;

    public void add(int value) {
        values.add(value);
        modCount++;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int cursor;
            private int lastReturned = -1;
            private int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                return cursor < values.size();
            }

            @Override
            public Integer next() {
                checkForComodification();

                if (!hasNext()) {
                    throw new NoSuchElementException();
                }

                lastReturned = cursor;
                return values.get(cursor++);
            }

            @Override
            public void remove() {
                checkForComodification();

                if (lastReturned < 0) {
                    throw new IllegalStateException();
                }

                values.remove(lastReturned);
                cursor = lastReturned;
                lastReturned = -1;

                modCount++;
                expectedModCount = modCount;
            }
        };
    }
}
```

The iterator's three state variables serve distinct roles:

- `cursor` is the position of the element to be returned next.
- `lastReturned` records the position returned by the most recent `next()` call. A value of `-1` means there is currently no valid element to remove.
- `expectedModCount` records the structural version observed by the iterator. If the collection changes externally, this value no longer matches `modCount`.

An important detail lies in `remove()`. When removing at `lastReturned`, subsequent elements shift left by one position. Therefore the iterator must set `cursor = lastReturned` so the next `next()` call reads the element that just shifted into that position. Forgetting to update the cursor can cause the iterator to skip the next element.

After the iterator removes an element itself, it increments `modCount` and re-synchronizes `expectedModCount`. As a result, a valid removal by the iterator itself does not cause it to treat itself as externally modified.

This example demonstrates an iterator supporting `remove()`. It does not make `IntSequence` safe when accessed concurrently by multiple threads. The fail-fast mechanism is only meant as a best-effort detection of unexpected structural modifications; do not use it in place of locks or a concurrent collection. `hasNext()` in the example does not check `modCount`, similar to how some JDK iterators are implemented; modification detection is not an absolute guarantee on every call.

## 4. Creating Actual and Independent Reference Data

In tests, do not derive expected results by invoking the very iterator under test. Doing so makes the check merely confirm the iterator agrees with itself.

You can use two helper methods: one creating the custom collection from an input list, and one collecting elements of any `Iterable` into a list.

```java
import java.util.ArrayList;
import java.util.List;

final class IntSequenceTestSupport {
    private IntSequenceTestSupport() {}

    static IntSequence sequenceOf(List<Integer> input) {
        IntSequence sequence = new IntSequence();

        for (int value : input) {
            sequence.add(value);
        }

        return sequence;
    }

    static List<Integer> collect(Iterable<Integer> source) {
        List<Integer> result = new ArrayList<>();

        for (int value : source) {
            result.add(value);
        }

        return result;
    }
}
```

Each call to `sequenceOf(input)` creates an isolated instance. The reference list must also be a separate copy so removals on one side do not affect the other.

Place `IntSequenceTestSupport` in the same package as `IntSequence`. The test classes below are separate test examples sharing this fixture; each class can reside in its own corresponding test file.

Examples use `List.of()`, available since Java 9. With older JDKs, replace it with `Arrays.asList()` or create an `ArrayList` and add elements.

With input `[5, -1, 5, 0]`, the reference model is an `ArrayList` containing those exact four values in that order. The custom iterator's output must equal the reference list. The duplicate element `5` must appear twice; this test catches both bugs that lose duplicates and bugs that alter order.

## 5. Comparing Results of a Single Traversal

The first test compares the entire sequence of elements returned by the custom iterator against the reference list. Test data should include negative numbers, zero, repeated values, and boundary elements at the start/end.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceTest {
    @Test
    void customIteratorMatchesReferenceSequence() {
        List<Integer> input = List.of(5, -1, 5, 0);

        IntSequence actual = IntSequenceTestSupport.sequenceOf(input);
        List<Integer> reference = new ArrayList<>(input);

        assertEquals(reference, IntSequenceTestSupport.collect(actual));
    }
}
```

List comparison verifies element count, values, and order simultaneously. If you compare only the sum of elements, two wrong outputs could still share the same sum. For instance, `[1, 2, 3]` and `[3, 2, 1]` have equal sums yet different traversal orders; `[1, 1, 4]` and `[1, 2, 3]` also share the same sum yet have different contents.

When order is not part of the contract, compare by an appropriate property such as the set of values or the occurrence count of each value. Do not sort results before comparing if order is actually part of the API.

## 6. Checking Empty State, Last Element, and Repeated Calls

Edge cases often expose cursor bugs. A proper iterator needs to handle an empty collection, a single-element collection, and the state immediately after reading the last element.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceBoundaryTest {
    @Test
    void emptySequenceHasNoNextElement() {
        Iterator<Integer> it = IntSequenceTestSupport.sequenceOf(List.of()).iterator();

        assertFalse(it.hasNext());
        assertThrows(NoSuchElementException.class, it::next);
    }

    @Test
    void repeatedHasNextDoesNotConsumeElement() {
        Iterator<Integer> it = IntSequenceTestSupport.sequenceOf(List.of(42)).iterator();

        assertTrue(it.hasNext());
        assertTrue(it.hasNext());
        assertEquals(42, it.next());
        assertFalse(it.hasNext());
        assertThrows(NoSuchElementException.class, it::next);
    }
}
```

Testing calling `hasNext()` twice before `next()` confirms the check method does not consume elements. Testing calling `next()` after data exhaustion confirms the right exception per contract.

Data can be scaled across many sizes. A test loop from length `0` to `100` with data containing negative numbers and duplicate values exercises more cursor states than a single fixed example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceGeneratedInputTest {
    @Test
    void matchesReferenceForManyInputLengths() {
        for (int length = 0; length <= 100; length++) {
            List<Integer> input = new ArrayList<>();

            for (int i = 0; i < length; i++) {
                input.add((i * 37 % 23) - 11);
            }

            IntSequence actual = IntSequenceTestSupport.sequenceOf(input);
            assertEquals(input, IntSequenceTestSupport.collect(actual), "length=" + length);
        }
    }
}
```

Data is generated via a fixed formula so the test is repeatable. The formula produces both negative numbers and repeated values, avoiding testing only a simple ascending sequence. When a test fails, the length message helps isolate the failing input.

## 7. Comparing Removal Operations Against the Standard Iterator

Read-only checks are not enough if the iterator supports `remove()`. Compare the same sequence of operations on the custom iterator and `ArrayList`'s iterator.

The next example traverses the list and removes even numbers. After each read, the test compares the values returned by both iterators. If the value is even, both sides remove the element just read. Finally, the remaining lists must match.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceRemovalTest {
    @Test
    void removalMatchesArrayListIteratorModel() {
        List<Integer> input = List.of(1, 2, 3, 4, 5, 6);

        IntSequence actual = IntSequenceTestSupport.sequenceOf(input);
        List<Integer> reference = new ArrayList<>(input);

        Iterator<Integer> actualIt = actual.iterator();
        Iterator<Integer> referenceIt = reference.iterator();

        while (actualIt.hasNext() && referenceIt.hasNext()) {
            Integer actualValue = actualIt.next();
            Integer referenceValue = referenceIt.next();

            assertEquals(referenceValue, actualValue);

            if (actualValue % 2 == 0) {
                actualIt.remove();
                referenceIt.remove();
            }
        }

        assertFalse(actualIt.hasNext());
        assertFalse(referenceIt.hasNext());
        assertEquals(reference, IntSequenceTestSupport.collect(actual));
    }
}
```

This check is more informative than comparing only the final list. Comparing each value during traversal catches the iterator returning the wrong element at the exact point divergence occurs. Comparing final state confirms removal updated the collection properly.

Invalid `remove()` states must also be tested:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceRemoveStateTest {
    @Test
    void removeRequiresOneUnremovedNextCall() {
        Iterator<Integer> it = IntSequenceTestSupport
            .sequenceOf(List.of(10, 20, 30)).iterator();

        assertThrows(IllegalStateException.class, it::remove);

        assertEquals(10, it.next());
        it.remove();

        assertThrows(IllegalStateException.class, it::remove);
        assertEquals(20, it.next());
    }
}
```

After removing the first element, element `20` must be the next one. This directly tests resetting `cursor` in the sample implementation. If the cursor retained its old value after removal, the iterator could skip over `20`.

With data containing consecutive elements matching the removal condition, such as `[2, 4, 6, 7]`, ensure the iterator does not skip elements shifted into the just-removed slot. Reference-model comparison tests can vary input to cover this scenario.

## 8. Checking Multiple Iterators and Collection Modifications

If an `Iterable` implementation promises support for multiple traversals, each `iterator()` call must maintain independent state. Advancing one iterator must not advance another.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceIndependentIteratorTest {
    @Test
    void iteratorsHaveIndependentPositions() {
        IntSequence sequence = IntSequenceTestSupport.sequenceOf(List.of(1, 2, 3));

        Iterator<Integer> first = sequence.iterator();
        Iterator<Integer> second = sequence.iterator();

        assertEquals(1, first.next());
        assertEquals(1, second.next());
        assertEquals(2, first.next());
        assertEquals(2, second.next());
    }
}
```

Modifying the collection externally while an iterator is active must be tested per the chosen contract. With `IntSequence`, adding an element modifies structure and the subsequent `next()` call must detect the version mismatch:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceModificationTest {
    @Test
    void detectsExternalStructuralModification() {
        IntSequence sequence = IntSequenceTestSupport.sequenceOf(List.of(1, 2));
        Iterator<Integer> it = sequence.iterator();

        assertEquals(1, it.next());
        sequence.add(3);

        assertThrows(
            ConcurrentModificationException.class,
            it::next
        );
    }
}
```

Fail-fast is a best-effort bug-detection mechanism. Java does not guarantee every concurrent modification will always result in `ConcurrentModificationException`. Therefore, this test verifies the sample implementation's behavior in a reproducible sequential modification scenario, and does not prove the iterator is thread-safe.

If the API chooses a snapshot iterator, the reference model must hold a snapshot at iterator creation time. If the API chooses a weakly consistent iterator, tests must rely on published guarantees, such as not throwing exceptions due to concurrent modification and potentially observing partial updates. Do not impose `ArrayList`'s fail-fast model onto collections with different contracts.

## 9. Extending Comparison for `ListIterator`

`ListIterator` adds bidirectional traversal and `add()`, `set()` operations. When implementing this interface yourself, test both forward and backward directions, as well as cursor position semantics.

Behaviors to compare include:

- `next()` returns the element at the current position and advances the cursor.
- `previous()` moves the cursor back and returns the element at the new position.
- `nextIndex()` and `previousIndex()` reflect position per contract.
- `set(E)` replaces the element most recently returned by `next()` or `previous()`, if supported.
- `add(E)` inserts an element at the cursor position and revokes permission to call `set()` or `remove()` for the prior element per contract.

One approach is creating a custom list and a reference `ArrayList` with identical data, then executing the same sequence of `next()`, `previous()`, `add()`, and `set()` calls on both sides. After each step, compare return values and indices; at the end, compare the entire lists.

Do not compare only the final state. Two iterators could produce the same final list while returning the wrong element at an intermediate step. Recording an operation trace and comparing after every step pinpoints bugs more accurately.

## 10. Building Model-Based and Generated-Input Tests

When iterator logic has many states, a test can be described as a sequence of operations. Each operation is applied to both the custom subject and the reference model. After each step, compare observable outputs or states.

For example, an operation set might include:

| Operation | Custom iterator side | Reference side |
|---|---|---|
| Create iterator | Call `sequence.iterator()` | Call `reference.iterator()` |
| Check remaining | Call `hasNext()` | Call `hasNext()` |
| Read element | Call `next()` | Call `next()` |
| Remove just-read element | Call `remove()` | Call `remove()` |
| Add element before creating new iterator | Call `sequence.add(value)` | Call `reference.add(value)` |
| Finish traversal | Collect remaining results | Read reference list state |

With generated-input testing, start with a valid operation set and a fixed seed. When a discrepancy is found, save the input and operation sequence to turn it into a regression test. If using a property-based testing library, configure it so failures are reproducible and shrinkable to a minimal operation sequence.

A practical approach is combining three testing layers:

1. **Fixed examples:** cover clear cases like empty, single-element, duplicates, removing start/end, and out-of-order calls.
2. **Model comparison:** run identical operations on the custom iterator and reference iterator, comparing each outcome.
3. **Generated inputs:** produce many controlled inputs and operation sequences to uncover hard-to-predict state combinations.

Generated data does not replace fixed cases. Important edge cases should have named tests of their own so that when reading reports, maintainers know which contract is being verified.

## 11. Limitations of a Reference Model

A reference model can also be wrong or mismatched for the contract under test. Before trusting the results, ask yourself:

- Does the model implement the same ordering, duplicate-element, and removal semantics?
- Does the model share the same algorithm or state with the custom implementation?
- Does the comparison observe intermediate outcomes, exceptions, and final state?
- Does the model match the collection modification and concurrent access policy?
- Do inputs cover meaningful boundary values and sizes?

Not every iterator can be compared directly against `ArrayList`. An iterator reading from a file, network stream, or database query may allow only a single pass. A snapshot iterator has different semantics from a fail-fast iterator. In such cases, build a reference model suited to the data source and published contract.

Furthermore, differential testing confirms behavior over the inputs that were executed. It neither proves all possible inputs are right nor measures performance. Use unit tests and generated-input tests to increase coverage; use separate benchmarks when evaluating speed.

## 12. Project Adoption Workflow

When adding a custom iterator to a Java project, you can follow this sequence:

1. **Write the contract:** define order, repeatability, `remove()` support, exhaustion behavior, and policy when the collection changes.
2. **Choose a reference model:** use `List`/standard iterator or another simple model with matching semantics.
3. **Create shared inputs:** build two separate objects from identical data to avoid sharing state.
4. **Compare read passes:** check every element and its order, not just sums or sizes.
5. **Compare mutation operations:** apply identical removal or update operations and verify final state.
6. **Check edge cases:** empty, single-element, duplicates, repeated `hasNext()`, `next()` after exhaustion, and calling `remove()` at invalid times.
7. **Check source modifications:** confirm behavior matches the chosen fail-fast, snapshot, or weakly consistent contract.
8. **Save failures as regressions:** when a discrepancy appears, preserve the failing input and operation sequence as a fixed test.

A reliable iterator does more than return the right elements in a simple example. It upholds its contract across the entire call sequence, even when the caller checks multiple times, removes elements, creates a second iterator, or encounters an empty collection. Comparing against a reference result model turns those requirements into repeatable checks, giving learners confidence that their `Iterator` implementation works properly across diverse usage states.
