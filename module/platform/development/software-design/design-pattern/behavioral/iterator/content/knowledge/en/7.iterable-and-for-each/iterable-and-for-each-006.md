# Nested Traversal Without Cursors Interfering with Each Other

## Lesson Objectives

When using a for-each loop on an **Iterable<T>** object, Java obtains an **Iterator<T>** to perform the traversal. If you nest two loops over the same collection, each loop needs its own traversal state. If both loops share a single iterator or if iterators modify a cursor stored in the collection, the inner loop can cause the outer loop to skip elements or terminate prematurely.

The Iterator pattern lets client code sequentially traverse elements without knowing the internal storage structure. To support nested traversal, a repeatable collection needs to create a new iterator for each traversal; each iterator holds its own cursor, while the collection manages the shared data.

After this lesson, you will be able to:

- Explain how for-each obtains an iterator from an Iterable.
- Distinguish collection state from the state of each iterator.
- Write nested loops on the same Iterable without cursors interfering with each other.
- Identify bugs caused by reusing a single iterator or placing a shared cursor in the collection.
- Test multiple interleaved iterators and edge cases.
- Understand limitations when a collection is modified while multiple traversals are active.

Examples use Java 11 or later. Tests use JUnit 5.

## 1. Iterable and Iterator Have Different Responsibilities

**Iterable<T>** represents a source that can provide an iterator. This interface has the **iterator()** method to obtain a traversal.

**Iterator<T>** represents a specific traversal. It holds state such as the current position, next node, or buffered element. This state belongs to the iterator object and should not be shared across all traversals of the collection.

This can be visualized as:

~~~text
Iterable / collection
    |
    +-- iterator() --> Iterator A: cursor A
    |
    +-- iterator() --> Iterator B: cursor B
    |
    +-- iterator() --> Iterator C: cursor C

Source data is shared.
Advancement state of each traversal is independent.
~~~

With a repeatable data structure, each call to **iterator()** should create a new iterator starting at the first position according to the collection's contract. Thus, two iterators can traverse the same data source at different times and speeds.

Example with a built-in list:

~~~java
List<String> names = List.of("An", "Bình", "Chi");

Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

System.out.println(first.next());  // An
System.out.println(second.next()); // An
System.out.println(first.next());  // Bình
System.out.println(second.next()); // Bình
~~~

Both iterators start at the first element. Calling **next()** on the first iterator does not alter the position of the second iterator.

Distinguish this from a single-use source. The Iterable interface does not automatically turn a single-use source into a repeatable source. If a class represents a stream of data consumed only once, it must clearly document that limitation; you should not assume every **iterator()** call can restart from the beginning.

## 2. How Does For-each Work?

With an object implementing **Iterable<T>**, the for-each loop uses an iterator under the hood.

Example:

~~~java
for (String name : names) {
    System.out.println(name);
}
~~~

It can be understood as mechanically equivalent to:

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

Java calls **iterator()** once at the start of that for-each loop. The created iterator holds state until the loop ends.

With arrays, for-each is implemented using array indices without calling **iterator()**. Therefore, when explaining iterator behavior in this lesson, focus on **Iterable** objects, such as **List** or a custom collection implementing that interface.

## 3. Why Do Nested Loops Need Two Iterators?

Consider the requirement to generate all ordered pairs from a set of three numbers:

~~~java
List<Integer> numbers = List.of(1, 2, 3);

for (Integer left : numbers) {
    for (Integer right : numbers) {
        System.out.println("(" + left + ", " + right + ")");
    }
}
~~~

The outer loop iterates through **1**, **2**, **3** in turn. For each outer loop value, the inner loop must restart from **1** and traverse all of **1**, **2**, **3**.

The output has nine pairs:

~~~text
(1, 1)  (1, 2)  (1, 3)
(2, 1)  (2, 2)  (2, 3)
(3, 1)  (3, 2)  (3, 3)
~~~

Execution mechanism:

1. The outer loop calls **numbers.iterator()** and holds iterator A.
2. When the outer loop receives its first element, the inner loop calls **numbers.iterator()** and receives iterator B.
3. Iterator B traverses the entire source and finishes.
4. The outer loop continues with iterator A.
5. On the next outer iteration, the inner loop calls **iterator()** again and receives a new iterator C.

Thus, the inner loop has its own cursor on each run. Reaching the end of the source does not alter the outer loop's cursor.

With n elements, the example produces n² pairs. The time complexity is **O(n²)** if traversing each element costs O(1). If the data structure has a different cost for retrieving elements or creating iterators, include the corresponding cost.

## 4. Implementing a Custom Iterable with Per-Iterator Cursors

To see the mechanism clearly, let us build an integer sequence backed by an array. The sequence class holds the data; each iterator object has its own index.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntSequence implements Iterable<Integer> {
    private final int[] values;

    public IntSequence(int... values) {
        this.values = values.clone();
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Cursor();
    }

    private final class Cursor implements Iterator<Integer> {
        private int index;

        @Override
        public boolean hasNext() {
            return index < values.length;
        }

        @Override
        public Integer next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }

            return values[index++];
        }
    }
}
~~~

The key point is that **index** is declared inside the **Cursor** class. Each call to **iterator()**, the expression **new Cursor()** creates a new object, so each traversal starts with **index = 0**.

Using the same IntSequence object in two loops:

~~~java
IntSequence sequence = new IntSequence(1, 2, 3);

for (Integer left : sequence) {
    for (Integer right : sequence) {
        System.out.println("(" + left + ", " + right + ")");
    }
}
~~~

The loop produces all nine pairs just like the List example. The **IntSequence** class does not need to know how many loops are active; it simply provides a new iterator when requested.

### Where Should State Be Placed?

| Component | State It Should Own |
|---|---|
| IntSequence | Data array and source metadata |
| Cursor A | Index of traversal A |
| Cursor B | Index of traversal B |
| Outer loop | Current element value returned by iterator A |
| Inner loop | Current element value returned by iterator B |

Do not place the traversal **index** inside **IntSequence** if you want to support multiple independent traversals. If the index belongs to the collection, iterator A and iterator B will both read and mutate the same variable, corrupting the order and number of traversed elements.

## 5. Error When Sharing a Single Iterator

Another mistake is creating an iterator once and using it for both the outer and inner loops:

~~~java
Iterator<Integer> cursor = sequence.iterator();

while (cursor.hasNext()) {
    Integer left = cursor.next();

    while (cursor.hasNext()) {
        Integer right = cursor.next();
        System.out.println("(" + left + ", " + right + ")");
    }
}
~~~

The inner and outer loops both call **next()** on a single **cursor** object. The inner loop consumes the remaining elements. When returning to the outer loop, the iterator is already exhausted, so the outer loop cannot continue.

The issue is not the while or for-each syntax. The issue is that two independent tasks are sharing the same traversal state.

The fix is to create the iterator within the scope of each inner traversal:

~~~java
Iterator<Integer> outer = sequence.iterator();

while (outer.hasNext()) {
    Integer left = outer.next();

    Iterator<Integer> inner = sequence.iterator();

    while (inner.hasNext()) {
        Integer right = inner.next();
        System.out.println("(" + left + ", " + right + ")");
    }
}
~~~

Each loop has its own iterator object. After the inner loop finishes, the outer loop's iterator preserves its position.

If using for-each, Java handles creating an iterator for each loop, keeping the code concise and readable.

## 6. Error When the Cursor Is Placed in the Collection

Even if the **iterator()** method creates a new iterator object, placing the cursor inside the collection still causes iterators to interfere with each other.

Incorrect example:

~~~java
public final class BrokenSequence implements Iterable<Integer> {
    private final int[] values;
    private int sharedIndex;

    public BrokenSequence(int... values) {
        this.values = values.clone();
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            @Override
            public boolean hasNext() {
                return sharedIndex < values.length;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }

                return values[sharedIndex++];
            }
        };
    }
}
~~~

Although each call to **iterator()** creates a new anonymous iterator object, all of them access the **sharedIndex** field of the same BrokenSequence object.

Example:

~~~java
BrokenSequence sequence = new BrokenSequence(1, 2, 3);

Iterator<Integer> first = sequence.iterator();
Iterator<Integer> second = sequence.iterator();

System.out.println(first.next());  // 1
System.out.println(second.next()); // 2, not 1
~~~

The second iterator starts at position 2 because the first iterator incremented **sharedIndex**. This is a sign that traversal state is placed in the wrong location.

Fix the design by moving the index into each iterator:

~~~java
@Override
public Iterator<Integer> iterator() {
    return new Iterator<Integer>() {
        private int index;

        @Override
        public boolean hasNext() {
            return index < values.length;
        }

        @Override
        public Integer next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }

            return values[index++];
        }
    };
}
~~~

Here, the **index** field belongs to the newly created anonymous iterator object, so each traversal has its own state.

## 7. Nested Traversal with Explicit Iterators

For-each is usually the most readable choice. However, when you need exact control over when an iterator is created, you can write it explicitly:

~~~java
Iterator<Integer> outer = sequence.iterator();

while (outer.hasNext()) {
    Integer left = outer.next();

    Iterator<Integer> inner = sequence.iterator();
    while (inner.hasNext()) {
        Integer right = inner.next();

        System.out.println("(" + left + ", " + right + ")");
    }
}
~~~

This style makes it clear that the inner iterator is recreated for each element of the outer loop.

Do not create the inner iterator in a single variable outside the outer loop and reuse it:

~~~java
Iterator<Integer> outer = sequence.iterator();
Iterator<Integer> inner = sequence.iterator();

while (outer.hasNext()) {
    Integer left = outer.next();

    while (inner.hasNext()) {
        System.out.println("(" + left + ", " + inner.next() + ")");
    }
}
~~~

In the snippet above, the inner iterator only traverses once. From the second outer iteration onward, it is already exhausted. If the requirement is to pair each outer element with all inner elements, a new inner iterator must be created on every outer iteration.

## 8. Nested Traversal and Collection Modification

Two iterators with independent state do not mean the source data is duplicated. Both usually reference the same collection.

If the collection is structurally modified while both iterators are active, behavior depends on the collection and iterator contract. With typical fail-fast iterators, external structural modification may cause one or both iterators to throw **ConcurrentModificationException** on the next check.

Example situation to avoid:

~~~java
List<Integer> numbers = new ArrayList<>(List.of(1, 2, 3));

for (Integer left : numbers) {
    for (Integer right : numbers) {
        if (right == 2) {
            numbers.add(4);
        }
    }
}
~~~

The inner loop modifies the list structure while the iterators are traversing. The iterators may detect the modification and throw **ConcurrentModificationException**. You should not rely on when the exception occurs to drive program logic.

If data must be modified during nested traversal, choose a clear policy:

- Create a copy or snapshot to traverse over stable data.
- Collect the changes to be made and apply them after the traversals finish.
- Use a specialized collection API if it supports the desired operation.
- If using a concurrent collection, read its iterator contract. Cursor independence does not automatically make data safe for multi-threaded access.

Note that **ConcurrentModificationException** relates to structural modification of the source, whereas nested loops sharing a single iterator is a traversal state sharing bug. These are two distinct problems.

## 9. Testing Multiple Independent Iterators

A repeatable collection should be tested with two iterators on the same source. Check creating new iterators, interleaved calls, and nested traversal.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IntSequenceTest {

    @Test
    void eachIteratorStartsAtTheBeginning() {
        IntSequence sequence = new IntSequence(10, 20, 30);

        Iterator<Integer> first = sequence.iterator();
        Iterator<Integer> second = sequence.iterator();

        assertNotSame(first, second);
        assertEquals(10, first.next());
        assertEquals(10, second.next());
        assertEquals(20, first.next());
        assertEquals(20, second.next());
    }

    @Test
    void nestedForEachUsesIndependentCursors() {
        IntSequence sequence = new IntSequence(1, 2, 3);

        int pairCount = 0;

        for (Integer left : sequence) {
            for (Integer right : sequence) {
                pairCount++;
            }
        }

        assertEquals(9, pairCount);
    }

    @Test
    void repeatedHasNextDoesNotAdvanceEitherIterator() {
        IntSequence sequence = new IntSequence(4, 5);

        Iterator<Integer> first = sequence.iterator();
        Iterator<Integer> second = sequence.iterator();

        assertTrue(first.hasNext());
        assertTrue(first.hasNext());
        assertTrue(second.hasNext());

        assertEquals(4, first.next());
        assertEquals(4, second.next());
    }

    @Test
    void emptySequenceCreatesIndependentEmptyIterators() {
        IntSequence sequence = new IntSequence();

        Iterator<Integer> first = sequence.iterator();
        Iterator<Integer> second = sequence.iterator();

        assertFalse(first.hasNext());
        assertFalse(second.hasNext());
        assertThrows(NoSuchElementException.class, first::next);
        assertThrows(NoSuchElementException.class, second::next);
    }

    @Test
    void eachInnerTraversalRestartsFromTheBeginning() {
        IntSequence sequence = new IntSequence(7, 8);
        StringBuilder result = new StringBuilder();

        for (Integer outer : sequence) {
            for (Integer inner : sequence) {
                result.append(outer).append(inner).append(" ");
            }
        }

        assertEquals("77 78 87 88 ", result.toString());
    }
}
~~~

The tests confirm:

- Two calls to **iterator()** create two separate iterator objects.
- Each iterator starts from the first element.
- The progress of the first iterator does not change the progress of the second iterator.
- Nested for-each produces the expected number of pairs.
- Calling **hasNext()** repeatedly does not consume elements.
- An empty source still creates independent empty traversals.

In real-world projects, add tests for mutable sources, fail-fast policies, and single-pass iterators if the application supports such sources.

## 10. Checklist When Designing Iterable for Nested Traversal

1. Does **iterator()** create a new iterator for each supported traversal?
2. Does the cursor belong to each iterator rather than to the collection?
3. Can two iterators be called interleaved without affecting each other's positions?
4. Does the inner loop create a new iterator for each outer iteration?
5. Is the same iterator object accidentally used for both loops?
6. Does the data source truly support re-traversal, or is it consumed only once?
7. Is the behavior when the collection is modified during traversal clearly defined?
8. Have empty collections, single elements, multiple elements, and two interleaved iterators been tested?
9. Have cursor-sharing bugs been distinguished from collection structural-modification errors?
10. Is the complexity of nested loops appropriate for the data size?

## Self-Assessment

1. How do **Iterable<T>** and **Iterator<T>** differ in responsibility?
2. Why can two for-each loops over the same Iterable traverse independently?
3. In a nested loop, when is the inner iterator created?
4. Why should a shared cursor not be stored in the collection class?
5. What happens if both the inner and outer loops call next() on the same iterator?
6. Does an Iterable always guarantee that every iterator() call can start from the beginning?
7. Do two iterators with independent cursors make a collection safe for concurrent access?
8. Why can modifying collection structure inside the inner loop affect the outer iterator?

**Suggested Answers:** Iterable provides an iterator, whereas Iterator manages the state of a single traversal. For a repeatable collection, each for-each loop calls iterator() to get its own iterator. The inner loop creates an iterator at the start of each iteration, so it restarts from the beginning if the source supports repeatability. The cursor must belong to each iterator so traversals do not share progress. Sharing one iterator causes the inner loop to consume elements needed by the outer loop. Iterable does not automatically turn a single-use source into a repeatable one; check the specific source's contract. Independent cursors do not imply thread safety. Structural modification may cause a fail-fast iterator to detect the change and throw ConcurrentModificationException.