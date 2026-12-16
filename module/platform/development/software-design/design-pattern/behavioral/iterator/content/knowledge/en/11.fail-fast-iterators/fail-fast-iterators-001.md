# Purpose of ConcurrentModificationException in Fail-Fast Iterators

## Lesson Objectives

Fail-fast iterators help detect early certain bugs that occur when a collection's structure is modified while an iterator is traversing it. In Java, many iterators of common collections may throw **ConcurrentModificationException** if they detect that the collection was modified in an unauthorized way during the current traversal.

The exception name can be misleading: this error does not necessarily originate from multiple threads. Code running on a single thread can still encounter this exception if it modifies the collection directly inside a for-each loop iterating over it.

In the Iterator module, the goal is to allow client code to traverse sequentially without knowing the internal storage structure. Fail-fast is a mechanism that helps detect misuse of an iterator's contract; it does not replace synchronization design and does not make a collection safe for concurrent access.

After this lesson, you will be able to:

- Explain the purpose of ConcurrentModificationException in fail-fast iterators.
- Distinguish between structural modifications to a collection and element value modifications.
- Recognize why modifying a collection from outside the iterator can cause errors.
- Choose an appropriate way to remove or insert elements during traversal.
- Understand the best-effort limitation of fail-fast and why this exception must not be used as a synchronization mechanism.
- Write tests demonstrating how an iterator detects invalid modifications.

The examples use Java 11 or later. The testing section uses JUnit 5.

## 1. What Problem Does Fail-Fast Solve?

An iterator maintains state to know the next element to return. That state might be an index, a node in a linked list, or a position in a data structure.

Suppose an iterator is traversing a list:

~~~text
[A] -> [B] -> [C]
        ^
      iterator
~~~

If another piece of code removes B directly from the list, the underlying structure changes while the iterator still holds state built for the old structure. The iterator could skip elements, access the wrong position, or continue under assumptions that no longer hold.

The fail-fast mechanism attempts to detect this situation. When the iterator recognizes that the collection's structure was modified externally in an unsupported way, it throws **ConcurrentModificationException** to signal that the traversal is no longer reliable.

The primary purpose of the exception is **early detection of programming bugs during development and testing**. It helps the author realize that the collection is being modified improperly while an iterator is still active.

Fail-fast does not mean the iterator repairs data, restores the collection, or restarts the traversal automatically. When the exception occurs, calling code must review how traversal and update operations are coordinated.

## 2. ConcurrentModificationException Does Not Require Multiple Threads

The name ConcurrentModificationException often leads learners to think the exception only occurs when two threads modify a collection simultaneously. In reality, a single thread that both traverses a collection with an iterator and modifies the collection directly outside the iterator can trigger the error.

Example:

~~~java
List<String> names =
        new ArrayList<>(List.of("An", "Bình", "Chi"));

for (String name : names) {
    if (name.equals("An")) {
        names.remove(name);
    }
}
~~~

A for-each loop over an Iterable uses an iterator underneath. As the loop fetches elements, the iterator maintains its own traversal state. The statement **names.remove(name)** modifies the list directly rather than through the active iterator.

With ArrayList, removing an element alters the list structure. On the iterator's next modification check, the implementation can detect the discrepancy and throw ConcurrentModificationException.

Another example is adding an element inside a for-each loop:

~~~java
List<Integer> values =
        new ArrayList<>(List.of(1, 2, 3));

for (Integer value : values) {
    if (value == 2) {
        values.add(4);
    }
}
~~~

This is also a structural modification from outside the iterator. No second thread is needed for the issue to occur.

Therefore, understand the word "concurrent" in the exception name as meaning the collection was modified while the iterator was active, rather than proof that the program definitely has a race condition between multiple threads.

## 3. What Is a Structural Modification?

Fail-fast iterators typically care about **structural modification**: changing a collection's structure in a way that can invalidate traversal state.

For ArrayList, operations that typically cause a structural modification include:

- Adding elements with add or addAll.
- Removing elements with remove, removeAll, or clear.
- Changing the number of elements via another structural update operation.

Conversely, replacing a value at an existing position with **set(index, element)** does not change the ArrayList size and is generally not considered a structural modification for an ArrayList iterator.

Example:

~~~java
List<String> values =
        new ArrayList<>(List.of("A", "B", "C"));

Iterator<String> iterator = values.iterator();

values.set(1, "X"); // Replace value at an existing position

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

With ArrayList, replacing a value using set does not change the element count or element positions. Thus, the iterator does not normally throw ConcurrentModificationException solely because of this value replacement.

However, you should not generalize ArrayList's internal rules to every collection. The meaning of structural modification and how an iterator reacts depend on the specific contract and implementation. Read the documentation of the collection you are using if you need to rely on that behavior.

## 4. Common Detection Mechanism: modCount and expectedModCount

To understand fail-fast, we can look at how some collections like ArrayList implement their iterators.

The collection maintains a structural modification counter, commonly called **modCount**. When an iterator is created, it records the current value in **expectedModCount**.

Example illustrating the idea:

~~~java
final class ExampleIterator<E> implements Iterator<E> {
    private final ExampleList<E> list;
    private int cursor;
    private int expectedModCount;

    ExampleIterator(ExampleList<E> list) {
        this.list = list;
        this.expectedModCount = list.modCount;
    }

    private void checkForComodification() {
        if (expectedModCount != list.modCount) {
            throw new ConcurrentModificationException();
        }
    }

    @Override
    public boolean hasNext() {
        return cursor < list.size;
    }

    @Override
    public E next() {
        checkForComodification();

        if (cursor >= list.size) {
            throw new NoSuchElementException();
        }

        return list.elementAt(cursor++);
    }
}
~~~

This code illustrates the principle; it is not a complete copy of ArrayList in the JDK.

How it works:

1. When the iterator is created, the current modCount value is saved into expectedModCount.
2. The iterator performs traversal operations and compares the two values at checkpoints defined by the implementation.
3. If the collection is structurally modified from outside, modCount changes.
4. Upon detecting that modCount differs from expectedModCount, the iterator throws ConcurrentModificationException.

If the iterator itself performs a supported update operation, such as **Iterator.remove()**, the implementation can update expectedModCount after modifying the collection. Thus, the iterator knows it performed the change itself and continues traversing with adjusted state.

Not every collection uses the exact same field names, algorithm, or check timing as this example. This is a common implementation technique, not a mandatory requirement of the Iterator interface.

## 5. Why Should You Not Rely on When the Exception Appears?

Fail-fast is described in Java documentation as a best-effort detection mechanism. That means the implementation attempts to detect invalid modifications, but does not guarantee every modification will result in an exception.

Do not assume that:

- Every call to hasNext() checks modCount.
- The exception always occurs immediately at the statement modifying the collection.
- Every List implementation checks at the same method.
- If the program does not throw an exception, the traversal is definitely correct.
- ConcurrentModificationException can be used to coordinate execution order between threads.

For instance, an ArrayList implementation might check for modifications in next() and certain other operations, while hasNext() only checks whether elements remain. Consequently, the exact detection point depends on the implementation and program execution path.

The following code should not be regarded as a safe check:

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("An")) {
        names.remove(name);
    }
}
~~~

Whether or not a specific run throws an exception, modifying a collection directly while an iterator is traversing it violates the fail-fast policy of ordinary collections.

**Rule:** modify the collection through the iterator or an API designed for that operation. Do not write logic that depends on whether an exception occurs on a specific line.

## 6. How to Properly Update a Collection During Traversal

If you need to remove elements during traversal, use **Iterator.remove()** when the iterator supports this operation.

~~~java
List<String> names =
        new ArrayList<>(List.of("An", "", "Bình", "", "Chi"));

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.isBlank()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Bình, Chi]
~~~

Here, the iterator controls both fetching elements and removing the most recently returned element. The implementation can update its internal state and expected counter to continue traversal.

If the goal is simply to remove elements matching a condition, **removeIf()** often expresses the intent more clearly:

~~~java
names.removeIf(String::isBlank);
~~~

With **ListIterator**, you can use **add()**, **remove()**, and **set()** according to the state rules defined by the ListIterator contract. These operations coordinate with the active iterator, unlike calling list.add or list.remove directly from outside.

Note that update operations through an iterator can also be optional operations. If a collection does not support removal or insertion, the implementation may throw UnsupportedOperationException.

## 7. Fail-Fast Is Not a Synchronization Mechanism

ConcurrentModificationException does not lock the collection, does not prevent other threads from modifying data, and does not guarantee consistency across threads.

For example, if two threads access an ordinary ArrayList without proper synchronization, having one thread traverse while the other modifies the list can cause a race condition. A fail-fast iterator might detect some cases, but that detection is not a safety guarantee.

If you need to share a collection across multiple threads, choose a solution based on actual requirements:

- **Synchronize access:** use a shared lock to protect both traversal and modification if the application needs mutual exclusion.
- **Snapshot:** traverse over a stable data snapshot if copying cost is acceptable and new changes do not need to be visible during the traversal.
- **Concurrent collections:** choose a data structure with an appropriate iterator contract, such as a weakly consistent or snapshot iterator.

For example, **CopyOnWriteArrayList** provides an iterator that traverses a snapshot created when the iterator was obtained. That iterator does not reflect subsequent changes and does not support remove via the iterator.

**ConcurrentLinkedQueue** provides a weakly consistent iterator: traversal may reflect some changes occurring after the iterator was created, but it is not a fixed snapshot. This contract differs from fail-fast.

Do not choose a concurrent collection just to avoid exceptions. Determine whether your application needs a snapshot, weak consistency, or strict synchronization, then choose the corresponding collection and update policy.

## 8. Distinguishing Iterator Behaviors

| Iterator type | When source changes | What to understand |
|---|---|---|
| Fail-fast | May throw ConcurrentModificationException when an unauthorized modification is detected | Helps detect misuse; does not guarantee detecting every change |
| Snapshot | Continues traversing the data state at snapshot creation time | Does not see changes occurring after the snapshot time |
| Weakly consistent | May partially reflect changes during traversal | Does not guarantee a fixed snapshot or fail-fast |

These iterator types serve different requirements. Fail-fast fits many ordinary collections in environments where modifying outside the iterator is usually a programming bug. Snapshot and weakly consistent iterators commonly appear in collections designed for specific concurrent access models.

The Iterator interface does not require every implementation to be fail-fast. Therefore, calling code should rely on the contract of the specific collection, not on an assumption that every iterator throws ConcurrentModificationException when the source changes.

## 9. Testing Fail-Fast Behavior with JUnit 5

You can write tests to demonstrate an ArrayList iterator detecting an external structural modification:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class FailFastIteratorTest {

    @Test
    void externalStructuralModificationCanTriggerFailFast() {
        List<String> values =
                new ArrayList<>(List.of("A", "B", "C"));

        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());

        values.add("D");

        assertThrows(
                ConcurrentModificationException.class,
                iterator::next
        );
    }

    @Test
    void iteratorRemoveKeepsTraversalConsistent() {
        List<String> values =
                new ArrayList<>(List.of("A", "", "B"));

        Iterator<String> iterator = values.iterator();

        while (iterator.hasNext()) {
            if (iterator.next().isBlank()) {
                iterator.remove();
            }
        }

        assertEquals(List.of("A", "B"), values);
    }

    @Test
    void replacingExistingArrayListElementIsNotStructural() {
        List<String> values =
                new ArrayList<>(List.of("A", "B", "C"));

        Iterator<String> iterator = values.iterator();

        values.set(1, "X");

        assertEquals("A", iterator.next());
        assertEquals("X", iterator.next());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }
}
~~~

The first test uses a clear structural modification: adding an element after the iterator is created. The next call to next() on the ArrayList iterator detects that the modification counter no longer matches and throws ConcurrentModificationException.

The second test confirms that removing via the iterator keeps traversal working properly. The third test illustrates that replacing an existing value with set() on ArrayList does not change structure and the iterator can read the new value.

These are behavioral tests for ArrayList in the running JDK. Do not use them to assert that every List implementation or every iterator must have the same detection timing.

Do not write tests requiring an external modification to always throw an exception across every implementation. The fail-fast contract only promises best-effort; tests should target the specific collection used by the application.

## 10. Common Misconceptions

- **"ConcurrentModificationException only occurs with multiple threads."** False. A single thread traversing and modifying a collection from outside the iterator can also encounter this exception.
- **"Fail-fast protects a collection from race conditions."** False. It only attempts to detect certain invalid modifications; it does not lock data and does not guarantee thread safety.
- **"Seeing no exception means the code is correct."** False. Detection is best-effort and depends on the implementation and execution path.
- **"Every hasNext() call checks for modifications."** Not true for every implementation. Do not rely on a specific check timing.
- **"You can catch ConcurrentModificationException and continue using the old iterator."** You should not. Once the exception occurs, traversal state may no longer be reliable; redesign the update operation.
- **"Every Iterator is fail-fast."** False. The Iterator interface does not require all implementations to have this mechanism.
- **"Iterator.remove() is also an external modification."** No. It is an update operation supported by the iterator; the implementation can synchronize the iterator state after removal.

## 11. Checklist When Encountering ConcurrentModificationException

1. Which iterator was active when the collection was modified?
2. Was add(), remove(), clear(), or another structural operation called directly on the collection during traversal?
3. Can the removal be moved to **Iterator.remove()**?
4. If filtering the collection, is **removeIf()** more appropriate?
5. If inserting during List traversal, can **ListIterator.add()** be used?
6. Is the collection shared across multiple threads?
7. If concurrent access exists, does the application need synchronization, a snapshot, or a weakly consistent iterator?
8. Does the code rely on the exception occurring at a specific moment?
9. Do tests verify the behavior of the exact implementation used by the application?

## Self-Assessment

1. What is the primary purpose of ConcurrentModificationException in fail-fast iterators?
2. Can a single-threaded program throw ConcurrentModificationException? Why?
3. How does a structural modification differ from replacing an element's value?
4. What are modCount and expectedModCount used to detect?
5. Why is fail-fast only considered best-effort?
6. When needing to remove elements during traversal, which operation should be used?
7. Does ConcurrentModificationException guarantee a collection is safe for concurrent access?
8. How does a snapshot iterator differ from a weakly consistent iterator?
9. Why should you not catch the exception and continue using the old iterator?

**Answer Hints:** ConcurrentModificationException helps detect certain cases where a collection is structurally modified from outside the iterator while traversal is in progress. A single thread can also cause this error by directly calling list.remove or list.add inside a for-each loop. A structural modification changes the structure or size of the collection; replacing a value at an existing position in ArrayList is typically not a structural modification. Some implementations use modCount and expectedModCount to compare the source state with the state when the iterator was created. The fail-fast mechanism is best-effort, does not guarantee detecting every change, and is not synchronization. When removing during traversal, use Iterator.remove() if supported or an API like removeIf(). A snapshot iterator traverses data captured at a point in time; a weakly consistent iterator may partially reflect changes during traversal. After the exception, you should not rely on the old iterator's state.
