# Comparing Collections When Order Does or Does Not Matter

When writing tests, you must decide beforehand what makes two results equal. For a collection of elements, sometimes order is part of the outcome; sometimes only having the same elements matters regardless of order; and sometimes order does not matter while the number of occurrences of each element still must match. Choosing the wrong comparison can make a test fail even when behavior is right, or pass even when the result is wrong.

In JUnit Jupiter, `assertEquals` and `assertIterableEquals` are generally suitable when order is meaningful. When order does not matter, choose a comparison matching the data semantics: a duplicate-free collection (set) or a collection that may contain repeated elements (multiset). This lesson shows how to distinguish those cases, write assertions in JUnit, and avoid overly loose checks.

The examples use `List.of` (Java 9 and later) and some `var` syntax (Java 10 and later). For older Java projects, replace `List.of` with compatible list creation such as `Arrays.asList` and use explicit variable types.

## 1. Identify Semantics Before Choosing an Assertion

A `Collection` in Java does not itself tell the test author whether order matters. That depends on the contract of the behavior under test.

For example:

- Search results sorted by relevance score: order matters.
- User roles returned as a list where the contract only requires the right roles: order may not matter.
- Invoice line items: order may not matter, yet two lines with the same SKU can still be two distinct lines.
- Processing step lists or event histories: order is usually part of the meaning.

Before writing an assertion, answer:

1. Is the result an ordered sequence?
2. Are duplicate elements valid?
3. If duplicates are possible, do occurrence counts matter?
4. Are two elements considered equal by `equals`, by a business key, or by another criterion?

Three common semantics are distinguished as follows:

| Semantics | Order | Duplicate elements | Example |
|---|---|---|---|
| Sequence | Meaningful | May exist | Workflow steps, sorted results. |
| Set | Not meaningful | Counts ignored; each element appears once | Permission set, enabled feature flag set. |
| Multiset / Bag | Not meaningful | Meaningful | Item lists, query results that may repeat. |

Do not choose an assertion solely from the declared type `List`, `Set`, or `Collection`. Base it on the method contract and business meaning.

## 2. When Order Is Meaningful: Positional Comparison

If results must appear in an exact order, the test must verify both elements and their positions. For instance, a method returning the next three workflow steps must preserve the exact processing sequence.

### Using `assertEquals` with List

`List.equals` compares two lists sequentially: they must have the same size and elements at each position must be equal. Therefore, JUnit `assertEquals` fits when both expected and actual are `List`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class WorkflowTest {
    @Test
    void returnsStepsInExecutionOrder() {
        var expected = List.of("validate", "reserve", "charge", "dispatch");
        var actual = workflow.nextSteps();

        assertEquals(expected, actual);
    }
}
```

If actual returns `validate`, `charge`, `reserve`, `dispatch`, the test fails even though all four elements are present. That is the right outcome when order reflects the business flow.

### Using `assertIterableEquals`

`assertIterableEquals(expected, actual)` compares the elements of two `Iterable` instances in iteration order. It is useful when the two results are not the same collection type—for example, expected is a `List` while actual is a lazily generated `Iterable`:

```java
import static org.junit.jupiter.api.Assertions.assertIterableEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class RecentEventsTest {
    @Test
    void returnsEventsFromOldestToNewest() {
        var expected = List.of("created", "paid", "shipped");
        Iterable<String> actual = eventLog.eventsFor("ORDER-42");

        assertIterableEquals(expected, actual);
    }
}
```

`assertIterableEquals` is still order-sensitive. It is not an order-ignoring comparison merely because the parameter type is `Iterable`.

### Arrays Are Also Ordered

For arrays, use `assertArrayEquals(expected, actual)`. This assertion compares elements positionally:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;

import org.junit.jupiter.api.Test;

class PriorityTest {
    @Test
    void returnsPrioritiesInDescendingOrder() {
        int[] expected = {100, 80, 50};
        int[] actual = priorityService.topPriorities();

        assertArrayEquals(expected, actual);
    }
}
```

Do not convert results to a `Set` or sort them before comparing when order itself is what needs testing.

## 3. When Order Does Not Matter and Elements Do Not Repeat: Set Comparison

If the contract only requires each element to be present or absent, compare using set semantics. For example, a user has permissions `READ`, `WRITE`, and `EXPORT`; the returned order does not change which permissions are granted.

JUnit does not have a dedicated built-in assertion named "equals ignoring order" for arbitrary collections. For set semantics, you can convert both sides to a `Set` and use `assertEquals`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

class UserPermissionsTest {
    @Test
    void returnsTheGrantedPermissionsRegardlessOfOrder() {
        Set<String> expected = Set.of("READ", "WRITE", "EXPORT");
        List<String> actual = permissionService.permissionsFor("user-17");

        assertEquals(expected, new HashSet<>(actual));
    }
}
```

`Set.equals` is order-independent. `HashSet` also removes duplicates. That is right if the contract says each permission only needs to be present or absent, and occurrence count carries no meaning.

### Be Careful When Using Set to Check a List

Converting a `List` to a `Set` discards occurrence-count information. For example:

```java
var expected = List.of("READ", "WRITE");
var actual = List.of("READ", "READ", "WRITE");
```

Both sides produce the same set `{READ, WRITE}`. If the actual result is not allowed to contain duplicate permissions, a Set comparison can hide the bug. In that case, you need to check both uniqueness or use a multiset comparison so occurrence counts are preserved.

If the output is required to be a `Set` by contract, compare two Sets directly. If the output is a List yet you want to verify a unique set of values, consider adding a separate assertion verifying no duplicates so the test expresses the full requirement.

For instance, if the API still returns a `List` yet the contract requires each permission to appear only once, you can verify both uniqueness and membership:

```java
Set<String> actualUnique = new HashSet<>(actual);
assertEquals(actual.size(), actualUnique.size());
assertEquals(expected, actualUnique);
```

The first assertion catches duplicates; the second verifies the set of permissions.

## 4. When Order Does Not Matter but Occurrence Counts Matter: Multiset Comparison

Many results are unordered collections that allow the same value to appear multiple times. For example, an invoice may have two line items with the same SKU but different prices or attributes; query results may also contain records sharing the same display key value.

With these semantics, `Set` comparison is wrong because it drops multiplicity. Both elements and their frequencies must be compared.

### Using AssertJ `containsExactlyInAnyOrder`

If the project already uses AssertJ, `containsExactlyInAnyOrder` is a readable option. It ignores order while still requiring the exact elements and exact occurrence counts:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class InvoiceLinesTest {
    @Test
    void returnsAllInvoiceLinesRegardlessOfOrder() {
        List<String> expected = List.of("SKU-A", "SKU-A", "SKU-B");
        List<String> actual = invoice.lines().stream()
            .map(InvoiceLine::sku)
            .collect(Collectors.toList());

        assertThat(actual).containsExactlyInAnyOrderElementsOf(expected);
    }
}
```

The AssertJ API can be used in two forms: `containsExactlyInAnyOrder(...)` with elements passed directly, or `containsExactlyInAnyOrderElementsOf(expected)` with an existing iterable. Both check element count and multiplicity without requiring order.

JUnit Jupiter and AssertJ are two separate libraries. `@Test` comes from Jupiter; `assertThat` comes from AssertJ. The project needs the AssertJ dependency in test scope to use this example.

### Using Hamcrest `containsInAnyOrder`

If the project uses Hamcrest, the `containsInAnyOrder` matcher likewise checks elements regardless of order while accounting for multiplicity:

```java
import static org.hamcrest.MatcherAssert.assertThat;
import static org.hamcrest.Matchers.containsInAnyOrder;

import java.util.List;
import org.junit.jupiter.api.Test;

class SearchTagsTest {
    @Test
    void returnsTheExpectedTagsRegardlessOfOrder() {
        List<String> expected = List.of("java", "testing", "java");
        List<String> actual = search.tagsFor("TDD");

        assertThat(actual, containsInAnyOrder("java", "testing", "java"));
    }
}
```

The matcher fails if actual contains only one `java` element or extra elements. As with AssertJ, the appropriate Hamcrest dependency is needed in test scope.

### Using Plain JUnit with a Frequency Map

If you do not want to add an external assertion library, you can count how many times each element appears and compare two maps. This approach clearly expresses multiset semantics:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class CollectionAssertionsTest {
    private static <T> Map<T, Long> frequencies(Iterable<T> values) {
        Map<T, Long> counts = new HashMap<>();
        for (T value : values) {
            counts.merge(value, 1L, Long::sum);
        }
        return counts;
    }

    @Test
    void comparesElementsAndTheirCountsWithoutConsideringOrder() {
        var expected = List.of("SKU-A", "SKU-A", "SKU-B");
        var actual = List.of("SKU-B", "SKU-A", "SKU-A");

        assertEquals(frequencies(expected), frequencies(actual));
    }
}
```

`Map.equals` does not depend on entry order, so two frequency maps are equal when each element has the same occurrence count. This example uses element `equals` and `hashCode` as the identity criterion. Elements should have stable equality while being counted; immutable value objects usually fit well.

## 5. Assertions Easy to Misuse

### `containsAll` Does Not Check Occurrence Counts

`containsAll` only checks whether every required element is present in the collection. It does not ensure actual has no extra elements and does not check multiplicity:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;

var expected = List.of("A", "A", "B");
var actual = List.of("A", "B", "B");

// Both checks are true even though A and B frequencies differ.
assertTrue(actual.containsAll(expected));
assertTrue(expected.containsAll(actual));
```

Even adding `assertEquals(expected.size(), actual.size())`, the example above still passes because both lists have three elements. Use multiset comparison when occurrence counts matter.

### Set Comparison Can Hide Duplicate Elements

Converting actual to a `HashSet` removes duplicates. Do this only when the contract truly has set semantics or when checking separately that no duplicates exist.

### Sorting to Compare Can Alter Data and Semantics

Another option is copying both collections, sorting them, and using `assertEquals`. This preserves occurrence counts, yet requires a comparator with a total order consistent with the problem's equality criteria.

Suppose `expected` and `actual` are two collections with elements of the same type supporting natural ordering:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Comparator;

var expectedSorted = new ArrayList<>(expected);
var actualSorted = new ArrayList<>(actual);

expectedSorted.sort(Comparator.naturalOrder());
actualSorted.sort(Comparator.naturalOrder());

assertEquals(expectedSorted, actualSorted);
```

Use this approach only when elements have an appropriate comparison order. Never sort a collection returned by the system in place, as it may mutate shared state or throw an error on immutable collections. If the comparator treats two elements as equivalent even though `equals` distinguishes them, the post-sort comparison may not reflect the expected contract. For general multisets, a frequency map or dedicated assertion usually expresses intent more clearly.

### `Set` and `Map` Have Their Own `equals` Rules

Per Java contracts, `Set.equals` compares membership without regard to order. `Map.equals` compares key–value mappings, also independent of entry iteration order. Even for `LinkedHashSet` and `LinkedHashMap`, although they maintain iteration order, their inherited `equals` methods still follow Set or Map semantics and do not verify iteration order.

If iteration order of a `LinkedHashSet` or `LinkedHashMap` is part of the contract, convert elements or entries to a List and compare sequentially:

```java
var expectedKeys = List.of("first", "second", "third");
var actualKeys = new ArrayList<>(orderedMap.keySet());

assertEquals(expectedKeys, actualKeys);
```

## 6. Comparing by Business Key or Custom Rules

Sometimes two objects are considered equivalent by a business key rather than every attribute. For example, an API returns `ProductView` objects, yet the test only needs to verify the set of SKU codes.

You can project objects to their keys and compare with the appropriate semantics:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashSet;
import java.util.Set;
import java.util.stream.Collectors;

Set<String> expectedSkus = Set.of("SKU-1", "SKU-2");
Set<String> actualSkus = actualProducts.stream()
    .map(ProductView::sku)
    .collect(Collectors.toCollection(HashSet::new));

assertEquals(expectedSkus, actualSkus);
```

This example intentionally checks the unique set of SKUs. If the number of products sharing the same SKU matters, keep the projection as a List and use multiset comparison. If the requirement is to compare name, price, and status as well, do not project only the SKU because the assertion would then miss important attributes.

For custom comparison rules such as case-insensitivity, encode the rule explicitly. For example, if the contract treats `"Admin"` and `"admin"` as the same role, normalize with `toLowerCase(Locale.ROOT)` before counting. Normalize only when business rules specify it; do not strip accents, whitespace, or case sensitivity based on personal assumptions.

When using `Locale.ROOT`, add `import java.util.Locale;` to the test or helper class.

## 7. Assertion Selection Table

| Requirement | Appropriate check | What to watch out for |
|---|---|---|
| Exact elements, exact order | JUnit `assertEquals` with List or `assertIterableEquals` | Iteration order must be part of the contract. |
| Ordered array | JUnit `assertArrayEquals` | Compares positionally. |
| Same members, order ignored, duplicates ignored | Compare `Set` via `assertEquals` | Converting to Set drops duplicates. |
| Same elements and counts, order ignored | AssertJ `containsExactlyInAnyOrderElementsOf`, Hamcrest `containsInAnyOrder`, or frequency map comparison | Preserves multiplicity. |
| Same iteration order for ordered Map/Set | Convert `entrySet()` or `keySet()` to List and compare | `Map.equals` and `Set.equals` ignore iteration order. |
| Same business key | Project objects to keys and compare as set or multiset as appropriate | Ensure no required attributes are omitted. |

## 8. Principles for Writing Clear Assertions

- Name tests to convey the meaning of order, e.g., `returnsEventsChronologically` or `returnsPermissionsRegardlessOfOrder`.
- Derive expected values from requirements or verified reference data, never using actual as expected.
- Check duplicate elements when business logic can validly produce duplicates.
- Avoid broad assertions like `containsAll` when an exact result collection must be verified.
- Do not mutate the actual collection during assertions; if sorting is needed, make a copy first.
- When using external assertion libraries, align on project conventions and avoid mixing styles unnecessarily.
- For large collections, consider the cost of copying, sorting, or counting frequencies; never trade test correctness for negligible speed gains.
- When elements are domain objects, clearly define equality by `equals`, ID, or business key and ensure that criterion is stable.

## 9. Practice Exercise

A service returns line items in an order. The contract specifies that line order does not matter, yet each item must appear the exact number of times; two lines with the same SKU can still be separate lines.

Do the following:

1. Write a JUnit test for expected `[A, A, B]` and actual `[B, A, A]`; the test must pass.
2. Change actual to `[A, B, B]`; the test must fail even though size and SKU set are identical.
3. Try converting both sides to `Set` and explain why this check misses the frequency bug.
4. Rewrite it using AssertJ `containsExactlyInAnyOrderElementsOf` or a plain JUnit frequency-counting helper.
5. Add another scenario: a list of delivery steps must follow exact order. Use `assertEquals` or `assertIterableEquals` and verify that swapping two steps fails the test.

After completing this, clearly state whether each test verifies a sequence, a set, or a multiset. Your answer should explain why occurrence counts do or do not matter in each contract.

## Conclusion

Choose assertions according to the semantics of the result: sequences require ordered comparison, sets require duplicate-free membership comparison, and multisets require comparing occurrence counts while ignoring order. In JUnit Jupiter, `assertEquals` with List and `assertIterableEquals` suit ordered sequences; Set equality fits when duplicates carry no meaning; for multisets, use AssertJ, Hamcrest, or frequency maps. Clarifying equality rules before writing tests helps assertions catch real bugs and protect business contracts.
