# Distinguishing Traversal Order of HashSet, LinkedHashSet, and TreeSet

The Java Collections Framework provides multiple implementations of the `Set<E>` collection. `HashSet`, `LinkedHashSet`, and `TreeSet` all eliminate duplicate elements according to each structure's contract and can all be traversed using `Iterator<E>`. However, the order in which elements are returned differs:

- `HashSet` guarantees no traversal order.
- `LinkedHashSet` traverses in element insertion order.
- `TreeSet` traverses in sorted order determined by natural ordering or a `Comparator`.

Choosing the right Set type gives programs predictable output as required, avoids relying on the accidental order of a single run, and keeps tests focused on the collection's actual contract.

## 1. Iterator and Traversal Order

`Set<E>` extends `Collection<E>`, so you can obtain an iterator via `iterator()` and traverse sequentially:

~~~java
Set<String> values = ...;
Iterator<String> iterator = values.iterator();

while (iterator.hasNext()) {
    String value = iterator.next();
    System.out.println(value);
}
~~~

Iterator provides element access without coupling client code to the storage structure. However, Iterator does not establish a universal traversal order across all collections. The order is determined by the contract of the concrete collection type.

A for-each loop also uses an iterator under the hood:

~~~java
for (String value : values) {
    System.out.println(value);
}
~~~

Therefore, the ordering rules of `HashSet`, `LinkedHashSet`, and `TreeSet` apply equally to for-each loops and explicit `Iterator` loops.

## 2. HashSet: Traversal Order Is Not Guaranteed

`HashSet<E>` stores elements based on hash codes and a hash table structure. When adding an element, the collection uses `hashCode()` to determine the storage bucket and `equals()` to identify duplicates.

A key characteristic is that `HashSet` **makes no guarantee about traversal order**. The observed order can depend on hash codes, table size, bucket distribution, table resizing, and implementation details. A program must not rely on that order, even if a particular run seems to return the same order consistently.

~~~java
import java.util.HashSet;
import java.util.Iterator;
import java.util.Set;

public class HashSetIteration {
    public static void main(String[] args) {
        Set<String> languages = new HashSet<>();

        languages.add("Java");
        languages.add("Python");
        languages.add("Kotlin");
        languages.add("Go");

        Iterator<String> iterator = languages.iterator();

        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }
    }
}
~~~

The code above visits all elements, but no specific output order is guaranteed. If the application needs sorted output for display, sort the result separately or use `TreeSet`. If insertion order must be preserved, use `LinkedHashSet`.

Do not write tests like the following:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;

assertEquals(
    Arrays.asList("Java", "Python", "Kotlin", "Go"),
    new ArrayList<>(new HashSet<>(Arrays.asList("Java", "Python", "Kotlin", "Go")))
);
~~~

This test depends on an order that `HashSet` does not promise. Instead, compare the contents as a set or check size and membership:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

Set<String> expected = new HashSet<>(Arrays.asList("Java", "Python", "Kotlin", "Go"));
Set<String> actual = new HashSet<>(Arrays.asList("Java", "Python", "Kotlin", "Go"));

assertEquals(expected, actual);
assertTrue(actual.contains("Java"));
~~~

This check verifies data and uniqueness without imposing an order.

## 3. LinkedHashSet: Preserving Insertion Order

`LinkedHashSet<E>` combines a hash table with links that maintain element order. Its iterator traverses elements in the order in which they were first added to the Set.

~~~java
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.Set;

public class LinkedHashSetIteration {
    public static void main(String[] args) {
        Set<String> steps = new LinkedHashSet<>();

        steps.add("Analysis");
        steps.add("Design");
        steps.add("Implementation");
        steps.add("Testing");
        steps.add("Design"); // Element already exists

        Iterator<String> iterator = steps.iterator();

        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }
    }
}
~~~

Output in order:

~~~text
Analysis
Design
Implementation
Testing
~~~

The second `"Design"` addition does not create a new element and does not move that element to the end. The Set retains its original insertion position.

If you remove an element and then re-add it, the new addition counts as a fresh insertion and the element appears at the end of the order:

~~~java
import java.util.Arrays;

Set<String> steps = new LinkedHashSet<>(
    Arrays.asList("Analysis", "Design", "Implementation")
);

steps.remove("Design");
steps.add("Design");

System.out.println(steps);
// [Analysis, Implementation, Design]
~~~

Use `LinkedHashSet` when insertion order is meaningful, such as deduplicating names while preserving the order of first appearance in input data.

## 4. TreeSet: Iterating in Sorted Order

`TreeSet<E>` implements `NavigableSet<E>` and stores elements in a balanced search tree structure. Its default iterator traverses in ascending order according to natural ordering or a provided comparator.

For types with natural ordering, elements must implement `Comparable`. For example, with strings, natural ordering is lexicographical order according to `String`'s comparison rules:

~~~java
import java.util.Iterator;
import java.util.Set;
import java.util.TreeSet;

public class TreeSetIteration {
    public static void main(String[] args) {
        Set<String> names = new TreeSet<>();

        names.add("Minh");
        names.add("An");
        names.add("Dũng");
        names.add("Bình");

        Iterator<String> iterator = names.iterator();

        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }
    }
}
~~~

Output:

~~~text
An
Bình
Dũng
Minh
~~~

If you want a different order, pass a `Comparator` to the constructor:

~~~java
Set<String> names = new TreeSet<>(
    java.util.Comparator.reverseOrder()
);

names.add("Minh");
names.add("An");
names.add("Dũng");
names.add("Bình");

System.out.println(names);
// [Minh, Dũng, Bình, An]
~~~

With `TreeSet`, the comparator ordering also decides whether two elements are considered the same element. If the comparator returns 0 for two values, the Set treats them as equivalent in order and keeps only one value, even if `equals()` would return false. Therefore, the comparator should be consistent with `equals()` if you want full compliance with the general expectations of the `Set` interface.

Example of case-insensitive comparison:

~~~java
Set<String> tags = new TreeSet<>(
    String.CASE_INSENSITIVE_ORDER
);

tags.add("Java");
tags.add("JAVA");

System.out.println(tags.size()); // 1
System.out.println(tags);        // Only keeps one of the two spellings
~~~

`TreeSet` also provides `descendingIterator()` to traverse in reverse order:

~~~java
import java.util.Arrays;
import java.util.Iterator;
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<Integer> scores = new TreeSet<>(
    Arrays.asList(70, 90, 80, 100)
);

Iterator<Integer> descending = scores.descendingIterator();

while (descending.hasNext()) {
    System.out.println(descending.next());
}
// 100, 90, 80, 70
~~~

Use `TreeSet` when the application needs elements continuously sorted, needs range queries, or needs operations such as `first()`, `last()`, `higher()`, and `lower()`.

## 5. Comparing the Three Set Types

| Characteristic | HashSet | LinkedHashSet | TreeSet |
|---|---|---|---|
| Typical structure | Hash table | Hash table and ordering links | Balanced search tree |
| Traversal order | Not guaranteed | Insertion order | Natural order or Comparator |
| Duplicate elements | Does not retain duplicates per equals/hashCode | Does not retain duplicates per equals/hashCode | Does not retain two elements comparing equal (0) |
| Lookup by value | Average O(1) | Average O(1) | O(log n) |
| Add/remove | Average O(1) | Average O(1) | O(log n) |
| Full traversal | O(size + capacity) per hash table structure | O(n) | O(n) |
| Contractually stable order? | No | Yes, by insertion order | Yes, by sorted order |

These complexities are typical bounds, not absolute timing guarantees for every input. For `HashSet`, traversal cost depends on both the number of elements and table capacity. For `LinkedHashSet`, the ordering links enable traversal proportional to the current number of elements. For `TreeSet`, search, insertion, and removal maintain order via a balanced tree.

## 6. Null Elements and Comparison Requirements

The Set types also differ in how they handle `null`:

- `HashSet` permits one `null` element.
- `LinkedHashSet` also permits one `null` element; it appears at the position where it was added.
- `TreeSet` using natural ordering generally rejects `null`, because natural comparison cannot be invoked on it. A comparator designed to handle `null` can permit it.

For example, a comparator can place `null` last:

~~~java
Set<String> values = new TreeSet<>(
    java.util.Comparator.nullsLast(
        java.util.Comparator.naturalOrder()
    )
);

values.add("An");
values.add(null);
values.add("Bình");

System.out.println(values); // [An, Bình, null]
~~~

When using `TreeSet`, all elements must be mutually comparable under the same rule. If an element does not implement `Comparable` and no suitable comparator is provided, adding it can throw `ClassCastException`. The comparator must also be consistent, transitive, and must not change its comparison outcome while elements reside in the Set.

## 7. Removing Elements During Traversal

All three standard Set types provide iterators that support `remove()`. To conditionally remove elements during traversal, use the iterator instead of calling `remove()` directly on the Set:

~~~java
import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.Set;

Set<Integer> numbers = new LinkedHashSet<>(
    Arrays.asList(1, 2, 3, 4, 5, 6)
);

Iterator<Integer> iterator = numbers.iterator();

while (iterator.hasNext()) {
    int number = iterator.next();

    if (number % 2 == 0) {
        iterator.remove();
    }
}

System.out.println(numbers); // [1, 3, 5]
~~~

Calling `numbers.remove(number)` directly inside a for-each loop can cause the active iterator to detect structural modification and throw `ConcurrentModificationException` on the next operation.

After calling `iterator.remove()`, the iterator is permitted to continue traversing. The general contract requires that only the element most recently returned by `next()` may be removed; `remove()` cannot be called twice in succession without a new successful `next()` call.

## 8. Fail-Fast Behavior and Collection Modification

The iterators of `HashSet`, `LinkedHashSet`, and `TreeSet` in the Java Collections Framework are fail-fast under unauthorized structural modification. If elements are added to or removed from the Set directly while an iterator is traversing, subsequent traversal operations may throw `ConcurrentModificationException`.

Example:

~~~java
Set<String> values = new HashSet<>(
    Arrays.asList("A", "B", "C")
);

for (String value : values) {
    if (value.equals("B")) {
        values.add("D"); // Direct Set modification during traversal
    }
}
~~~

Fail-fast behavior is only a best-effort bug-detection mechanism. You must not rely on this exception to coordinate threads or guarantee safety when multiple threads modify a collection concurrently. If concurrent access is needed, choose an appropriate concurrent structure, use a snapshot, or synchronize operations under a consistent policy.

Mutating the value of an object already inside a Set also requires care. With `HashSet`, if a field participating in `hashCode()` or `equals()` is modified after adding the element, finding or removing that element may no longer work as expected. With `TreeSet`, modifying a field participating in `compareTo()` or the comparator can corrupt tree ordering. Avoid mutating attributes that determine an element's identity or ordering while it is inside a Set.

## 9. Testing Traversal Order According to the Contract

Tests should verify the exact kind of ordering guaranteed by the collection:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.TreeSet;

import org.junit.jupiter.api.Test;

class SetIterationOrderTest {
    @Test
    void hashSetContainsAllElementsWithoutAssumingOrder() {
        Set<String> values = new HashSet<>(
            Arrays.asList("Java", "Python", "Kotlin")
        );

        assertEquals(3, values.size());
        assertTrue(values.containsAll(
            Arrays.asList("Java", "Python", "Kotlin")
        ));
    }

    @Test
    void linkedHashSetPreservesInsertionOrder() {
        Set<String> values = new LinkedHashSet<>();
        values.add("Java");
        values.add("Python");
        values.add("Kotlin");
        values.add("Python");

        assertEquals(
            Arrays.asList("Java", "Python", "Kotlin"),
            new ArrayList<>(values)
        );
    }

    @Test
    void treeSetUsesNaturalOrder() {
        Set<Integer> values = new TreeSet<>(
            Arrays.asList(40, 10, 30, 20)
        );

        assertEquals(
            Arrays.asList(10, 20, 30, 40),
            new ArrayList<>(values)
        );
    }

    @Test
    void treeSetUsesProvidedComparator() {
        Set<Integer> values = new TreeSet<>(
            java.util.Comparator.reverseOrder()
        );
        values.addAll(Arrays.asList(10, 40, 20, 30));

        assertEquals(
            Arrays.asList(40, 30, 20, 10),
            new ArrayList<>(values)
        );
    }

    @Test
    void iteratorTraversesAndCanRemove() {
        Set<Integer> values = new LinkedHashSet<>(
            Arrays.asList(1, 2, 3, 4)
        );
        Iterator<Integer> iterator = values.iterator();

        while (iterator.hasNext()) {
            if (iterator.next() % 2 == 0) {
                iterator.remove();
            }
        }

        assertEquals(Arrays.asList(1, 3), new ArrayList<>(values));
    }
}
~~~

Do not assert a specific order for `HashSet`, because that order is not part of its contract. For `LinkedHashSet`, assert insertion order. For `TreeSet`, assert sorted order according to the comparator or natural ordering in use.

You should also test duplicate elements, `null` according to the Set type, a comparator returning 0, and removal during traversal. These cases help catch confusion among ordering, uniqueness, and modifiability.

## 10. Choosing a Set for Application Requirements

Start from the significance of ordering:

- Choose `HashSet` when you only need membership checks and deduplication, and do not care about traversal order.
- Choose `LinkedHashSet` when you need deduplication while preserving order of first appearance.
- Choose `TreeSet` when data must always stay sorted or when range queries and neighbor lookups are needed.

If client code only needs to traverse data without modifying it, it can use `Iterable<E>` or `Iterator<E>`. If elements must be removed during traversal, verify that the concrete iterator supports `remove()`. Do not infer removal capability solely from the fact that collections implement `Set<E>`.

The same Iterator protocol allows client code to work across multiple Set structures without depending on storage details. However, traversal order is an important part of each collection type's contract: HashSet promises no order, LinkedHashSet preserves insertion order, and TreeSet traverses in sorted order. Choosing the right collection and testing against its contract leads to clear, reliable, and maintainable program behavior.
