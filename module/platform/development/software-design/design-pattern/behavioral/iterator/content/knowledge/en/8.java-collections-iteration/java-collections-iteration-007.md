# PriorityQueue: Distinguishing Iterator Order from Poll Retrieval Order

## Lesson Objectives

In the Java Collections Framework, **PriorityQueue<E>** organizes elements by priority. However, the order in which its iterator traverses elements is not the priority order that the queue guarantees when retrieving elements. This is a common source of confusion when using for-each or **Iterator<E>** on a priority queue.

The Iterator pattern allows client code to traverse elements sequentially without knowing the internal storage structure. With **PriorityQueue**, the iterator provides a way to walk the existing elements, whereas **poll()** retrieves and removes the element at the head of the queue according to priority order.

After this lesson, you will be able to:

- Explain why **PriorityQueue**'s **iterator()** does not traverse in priority order.
- Distinguish the behavior of **iterator()**, for-each, **peek()**, and **poll()**.
- Use a copy of a priority queue to retrieve elements in order while preserving the source.
- Apply a comparator and understand how it determines the head element.
- Avoid modifying the queue structure externally while an iterator is active.
- Write tests that do not depend on iterator orders not guaranteed by the API.

Examples use Java 11 or later. Test examples use JUnit 5.

## 1. PriorityQueue Stores Elements in a Heap

**PriorityQueue<E>** is a priority queue built on top of a heap structure. Under natural ordering, the smallest element sits at the head of the queue. If a comparator is supplied, the element at the head is the one ordered first by the comparator.

Example:

~~~java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(5);
queue.offer(1);
queue.offer(4);
queue.offer(2);
queue.offer(3);
~~~

After these insertions, the queue guarantees that the head element is **1**. The min-heap structure can be visualized as follows:

~~~text
        1
      /   \
     2     4
    / \
   5   3
~~~

The internal array representing the tree in level order could be:

~~~text
[1, 2, 4, 5, 3]
~~~

A heap only guarantees the parent-to-child relationship. It does not sort the entire array in ascending order. In the example, **3** appears after **5** in the array representation even though **3** is smaller than **5**.

This explains why scanning the heap's slots does not automatically yield a sorted sequence. PriorityQueue maintains the structure needed to find the highest-priority element efficiently, not to keep all elements in a fully sorted state.

## 2. Iterator and For-Each Do Not Guarantee Priority Order

By **PriorityQueue**'s contract, its iterator is not guaranteed to traverse elements in any particular order. The observed order may depend on the heap implementation and is not part of the API contract that a program should rely on.

Example:

~~~java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.addAll(List.of(5, 1, 4, 2, 3));

for (Integer value : queue) {
    System.out.println(value);
}
~~~

The for-each loop uses **iterator()** under the hood. Therefore, it also does not guarantee printing **1, 2, 3, 4, 5**.

An array-backed heap implementation might traverse in array slot order, such as **1, 2, 4, 5, 3** for the structure illustrated earlier. However, a program must not assume that result holds across all implementations or Java versions.

Key points to remember:

- **iterator()** provides sequential access to the current elements.
- Iterator does not promise to return elements in priority order.
- For-each uses the iterator and thus shares the same ordering limitation.
- Calling **toArray()** also does not produce an array sorted by priority.

If the business requirement is "process the highest-priority element first", use a queue retrieval operation such as **poll()**.

## 3. poll() Is the Operation That Retrieves in Priority Order

**poll()** returns the element at the head of the queue and removes it. Calling **poll()** repeatedly retrieves elements one by one in the order specified by the comparator.

With natural ordering of integers:

~~~java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.addAll(List.of(5, 1, 4, 2, 3));

while (!queue.isEmpty()) {
    System.out.println(queue.poll());
}
~~~

Output:

~~~text
1
2
3
4
5
~~~

After each removal, the heap adjusts its structure to bring the next highest-priority element to the head. Therefore, it is the sequence of **poll()** calls that reflects priority order.

Comparison of operations:

| Operation | Result | Removes element? | Guarantees priority order? |
|---|---|---:|---:|
| **iterator()** / for-each | Traverses existing elements | No | No |
| **toArray()** | Copies elements into an array | No | No |
| **peek()** | Returns current head element | No | Yes, for the head element only |
| **poll()** | Returns and removes head element | Yes | Yes, across repeated calls |

With a binary heap, **peek()** typically has **O(1)** complexity because it only reads the root element. **offer()** and **poll()** typically have **O(log n)** complexity because they may need to adjust a path in the heap. Iterating through the entire queue takes **O(n)**, though traversal order is not guaranteed.

## 4. Retrieving in Priority Order While Preserving the Queue

If you call **poll()** directly on the original queue, elements are removed. When you need to display or process elements in priority order while retaining the source data, create a copy and poll from the copy.

~~~java
PriorityQueue<Integer> source = new PriorityQueue<>();
source.addAll(List.of(5, 1, 4, 2, 3));

PriorityQueue<Integer> copy = new PriorityQueue<>(source);

while (!copy.isEmpty()) {
    System.out.println(copy.poll());
}

System.out.println("Remaining elements in source: " + source.size());
~~~

Output from polling the copy:

~~~text
1
2
3
4
5
Remaining elements in source: 5
~~~

The constructor accepting a **PriorityQueue** copies the elements and preserves the source queue's comparator. Consequently, the copy follows the same priority rules.

You can encapsulate this operation into a helper method:

~~~java
static <E> List<E> pollInPriorityOrder(
        PriorityQueue<E> source) {

    PriorityQueue<E> copy = new PriorityQueue<>(source);
    List<E> result = new ArrayList<>(copy.size());

    while (!copy.isEmpty()) {
        result.add(copy.poll());
    }

    return result;
}
~~~

Usage:

~~~java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.addAll(List.of(5, 1, 4, 2, 3));

List<Integer> ordered = pollInPriorityOrder(queue);

System.out.println(ordered); // [1, 2, 3, 4, 5]
System.out.println(queue.size()); // 5
~~~

The method above assumes the source is a copyable **PriorityQueue** whose comparator remains valid while creating the copy. For a general collection that is not a PriorityQueue, you must specify the comparator and target queue construction explicitly.

Creating a copy requires **O(n)** extra memory. Polling all n elements from the copy takes approximately **O(n log n)** time. This is an appropriate choice when priority order is needed while keeping the original queue intact.

## 5. Comparator Determines poll() Order

By default, PriorityQueue uses the natural ordering of its elements. For integers, smaller values are retrieved first:

~~~java
PriorityQueue<Integer> ascending = new PriorityQueue<>();
ascending.addAll(List.of(8, 2, 6));

System.out.println(ascending.poll()); // 2
~~~

If you want larger values retrieved first, pass a reverse comparator:

~~~java
PriorityQueue<Integer> descending =
        new PriorityQueue<>(Comparator.reverseOrder());

descending.addAll(List.of(8, 2, 6));

while (!descending.isEmpty()) {
    System.out.println(descending.poll());
}
~~~

Output:

~~~text
8
6
2
~~~

What "high priority" means depends on how the comparator is designed. With **Comparator.reverseOrder()**, larger numbers are ordered first; with natural ordering, smaller numbers are ordered first. Never assume by default that the largest value is always the highest-priority element.

### Example with Prioritized Tasks

A job-processing application might adopt the convention that a smaller number represents higher priority:

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;

public class TaskQueueExample {
    static final class Task {
        private final String name;
        private final int priority;

        Task(String name, int priority) {
            this.name = name;
            this.priority = priority;
        }

        int getPriority() {
            return priority;
        }

        @Override
        public String toString() {
            return name + " (priority " + priority + ")";
        }
    }

    public static void main(String[] args) {
        PriorityQueue<Task> tasks = new PriorityQueue<>(
                Comparator.comparingInt(Task::getPriority)
        );

        tasks.offer(new Task("Send report", 3));
        tasks.offer(new Task("Handle incident", 1));
        tasks.offer(new Task("Create backup", 2));

        while (!tasks.isEmpty()) {
            System.out.println(tasks.poll());
        }
    }
}
~~~

Output according to the comparator:

~~~text
Handle incident (priority 1)
Create backup (priority 2)
Send report (priority 3)
~~~

If you traverse **tasks** with for-each, task order is not guaranteed to follow the **priority** field. When tasks need to be executed in priority order, retrieve each element using **poll()**.

### Elements with Equal Priority

PriorityQueue does not guarantee stable ordering among elements that the comparator considers equal. If two tasks share the same priority, do not assume the task added earlier will always be retrieved first.

If business logic requires FIFO ordering among equal-priority elements, add a secondary tie-breaker such as an increasing sequence number:

~~~java
final class ScheduledTask {
    final String name;
    final int priority;
    final long sequence;

    ScheduledTask(String name, int priority, long sequence) {
        this.name = name;
        this.priority = priority;
        this.sequence = sequence;
    }
}

Comparator<ScheduledTask> order =
        Comparator.comparingInt((ScheduledTask task) -> task.priority)
                  .thenComparingLong(task -> task.sequence);

PriorityQueue<ScheduledTask> tasks = new PriorityQueue<>(order);
~~~

The comparator compares priority first, then compares sequence numbers to break ties among equal-priority tasks. That makes FIFO part of an explicitly designed rule rather than an implicit assumption about PriorityQueue.

## 6. Do Not Call poll() on the Same Queue Inside For-Each

A for-each loop over PriorityQueue uses the queue's iterator. Calling **poll()** on the same queue inside the loop body mutates the source structure while the iterator is active.

~~~java
for (Integer value : queue) {
    queue.poll(); // Do not modify the queue this way while an iterator is traversing.
}
~~~

PriorityQueue has a fail-fast iterator. Modifying the structure outside the iterator can cause the next check to throw **ConcurrentModificationException**. Fail-fast is a best-effort detection mechanism, not a synchronization lock, and is not guaranteed to detect every modification.

If the goal is to retrieve all elements in priority order, use a direct consumption loop:

~~~java
while (!queue.isEmpty()) {
    Integer value = queue.poll();
    System.out.println(value);
}
~~~

If you need to keep the original queue, make a copy first and consume the copy as shown in section 4.

If you only want to read every element without needing priority order, use for-each or an iterator and do not modify the queue structure during traversal.

## 7. Distinguishing poll() and next() When the Queue Is Empty

The two methods have different contracts:

- **Iterator.next()** throws **NoSuchElementException** if the iterator has no more elements.
- **PriorityQueue.poll()** returns **null** if the queue is empty.
- **PriorityQueue** does not allow storing **null** elements, so a null return from poll() can be used to detect an empty queue.

Example:

~~~java
PriorityQueue<String> queue = new PriorityQueue<>();

String nextPriority = queue.poll();

if (nextPriority == null) {
    System.out.println("Queue is empty");
}

Iterator<String> iterator = queue.iterator();

if (!iterator.hasNext()) {
    // Calling iterator.next() here will throw NoSuchElementException.
}
~~~

Do not apply **poll()**'s rules to **Iterator.next()**. An iterator obeys the contract of the Iterator interface.

## 8. Testing the Contract Without Locking Down Iterator Order

When writing tests for PriorityQueue, verify priority order via **poll()** calls. Do not write tests requiring the iterator to return a sorted sequence, because the API makes no such guarantee.

JUnit 5 test example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.PriorityQueue;
import org.junit.jupiter.api.Test;

class PriorityQueueIterationTest {

    @Test
    void iteratorVisitsElementsWithoutRemovingThem() {
        PriorityQueue<Integer> queue = new PriorityQueue<>();
        queue.addAll(List.of(5, 1, 4, 2, 3));

        List<Integer> visited = new ArrayList<>();
        for (Integer value : queue) {
            visited.add(value);
        }

        assertEquals(5, visited.size());
        assertTrue(visited.containsAll(List.of(1, 2, 3, 4, 5)));
        assertEquals(5, queue.size());
    }

    @Test
    void repeatedPollReturnsNaturalPriorityOrder() {
        PriorityQueue<Integer> queue = new PriorityQueue<>();
        queue.addAll(List.of(5, 1, 4, 2, 3));

        List<Integer> result = new ArrayList<>();
        while (!queue.isEmpty()) {
            result.add(queue.poll());
        }

        assertEquals(List.of(1, 2, 3, 4, 5), result);
        assertTrue(queue.isEmpty());
    }

    @Test
    void pollingCopyPreservesSourceQueue() {
        PriorityQueue<Integer> source = new PriorityQueue<>();
        source.addAll(List.of(5, 1, 4, 2, 3));

        PriorityQueue<Integer> copy = new PriorityQueue<>(source);
        List<Integer> result = new ArrayList<>();

        while (!copy.isEmpty()) {
            result.add(copy.poll());
        }

        assertEquals(List.of(1, 2, 3, 4, 5), result);
        assertEquals(5, source.size());
        assertEquals(Integer.valueOf(1), source.peek());
    }

    @Test
    void comparatorControlsPollOrder() {
        PriorityQueue<Integer> queue =
                new PriorityQueue<>(Comparator.reverseOrder());
        queue.addAll(List.of(2, 8, 6));

        assertEquals(Integer.valueOf(8), queue.poll());
        assertEquals(Integer.valueOf(6), queue.poll());
        assertEquals(Integer.valueOf(2), queue.poll());
    }

    @Test
    void emptyQueueHasDifferentPollAndIteratorContracts() {
        PriorityQueue<Integer> queue = new PriorityQueue<>();
        Iterator<Integer> iterator = queue.iterator();

        assertNull(queue.poll());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
~~~

The first test verifies only that the iterator visited all values and the queue kept its size. It does not compare the **visited** list against a specific sequence order.

The second test verifies priority order via **poll()**. The third test verifies retrieving in priority order from a copy without consuming the source data. The reverse-comparator test demonstrates that the priority rule is determined by the comparator.

Do not write:

~~~java
assertEquals(List.of(1, 2, 3, 4, 5), visited);
~~~

because this assertion relies on an iterator order that PriorityQueue does not promise. Such a test could fail across JDK versions even while the program conforms to the API contract.

## 9. Choosing the Operation by Goal

| Goal | What to use |
|---|---|
| Only inspect all elements, order not needed | for-each or iterator |
| Inspect current highest-priority element, keep queue intact | peek() |
| Retrieve and remove highest-priority element | poll() |
| Process all elements in priority order | Loop poll() until the queue is empty |
| Retrieve in priority order while preserving original queue | Copy PriorityQueue and call poll() on the copy |
| Need FIFO order among equal-priority elements | Comparator with a secondary sequence-number criterion |
| Test priority order | Assert the sequence from poll(), do not enforce iterator order |

## 10. Checklist When Working with PriorityQueue

1. Are you confusing iterator order with priority order?
2. Is the goal to read every element or to retrieve the highest-priority element?
3. If priority order is needed, are you using **poll()** rather than relying on for-each?
4. If the source data must be preserved, have you made a copy before polling?
5. Does the comparator accurately express the business priority rule?
6. Are you falsely assuming equal-priority elements always follow FIFO?
7. Are you modifying the queue structure outside the iterator during traversal?
8. Do your tests avoid asserting an unguaranteed iterator order?
9. Have you distinguished **poll()** returning null on an empty queue from **next()** throwing NoSuchElementException?

## Self-Assessment

1. Why is PriorityQueue's iterator not guaranteed to return elements in priority order?
2. What mechanism does for-each on PriorityQueue use?
3. Which method returns and removes the highest-priority element?
4. If you want to retrieve elements in priority order while keeping the original queue intact, what should you do?
5. How does a reverse comparator affect poll() order?
6. Does PriorityQueue guarantee FIFO for two elements that the comparator considers equal?
7. Why should you avoid calling poll() on the source queue inside a for-each loop iterating over that queue?
8. When the queue is empty, how do poll() and Iterator.next() behave differently?

**Answer hints:** PriorityQueue's iterator only allows traversing existing elements and makes no ordering guarantee. For-each uses the iterator and therefore also does not guarantee priority order. **poll()** returns and removes the head element according to the comparator. To preserve the original queue, create a copy using the PriorityQueue copy constructor and call poll() on the copy. A reverse comparator causes larger elements to be retrieved first in the integer example. PriorityQueue does not guarantee FIFO when the comparator considers two elements equal; if needed, add a secondary ordering criterion. Calling poll() inside for-each modifies the structure while the iterator is traversing and can cause ConcurrentModificationException. When empty, poll() returns null while Iterator.next() throws NoSuchElementException.
