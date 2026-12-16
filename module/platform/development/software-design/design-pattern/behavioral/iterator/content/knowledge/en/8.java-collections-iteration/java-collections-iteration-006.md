# Iterating over Queue and Deque According to the Concrete Implementation's Contract

## Objectives

After this lesson, you will be able to:

- Explain why traversal order cannot be inferred solely from the `Queue<E>` type.
- Iterate over a FIFO queue and distinguish reading with an iterator from removing elements from the queue.
- Use `Deque<E>` to traverse from head to tail or from tail to head.
- Explain why `PriorityQueue`'s iterator does not return elements in priority order.
- Choose how to handle modifications during traversal, including fail-fast and weakly consistent policies.
- Write tests based on the contract of each concrete implementation.

## Queue Describes a Queue, While Order Depends on Implementation Policy

`Queue<E>` extends `Collection<E>` and describes a collection designed to hold elements prior to processing. Queue provides familiar operations:

| Operation | Return value or action | When the queue is empty or cannot accept additions |
|---|---|---|
| `add(e)` | Inserts an element. | May throw `IllegalStateException` if capacity restrictions prevent insertion. |
| `offer(e)` | Inserts an element and returns `true` if successful. | Returns `false` if insertion fails. |
| `remove()` | Retrieves and removes the head of the queue. | Throws `NoSuchElementException`. |
| `poll()` | Retrieves and removes the head of the queue. | Returns `null`. |
| `element()` | Views the head of the queue without removing it. | Throws `NoSuchElementException`. |
| `peek()` | Views the head of the queue without removing it. | Returns `null`. |

The key point is that `Queue<E>` does not force every implementation to use FIFO. Queues commonly use FIFO, yet they can also order elements by priority or apply another policy. Therefore, when iterating over a queue, check the concrete implementation's documentation to know its iterator order.

For a FIFO queue, the head is the element that will be removed by `remove()` or `poll()`. New elements are typically added at the tail. Implementations such as `ArrayDeque` and `LinkedList` traverse from the head to the tail of the queue.

### Traversing a FIFO Queue with Enhanced For

~~~java
import java.util.ArrayDeque;
import java.util.Queue;

Queue<String> jobs = new ArrayDeque<>();
jobs.offer("Build");
jobs.offer("Test");
jobs.offer("Deploy");

for (String job : jobs) {
    System.out.println(job);
}
~~~

With `ArrayDeque`, traversal outputs from head to tail:

~~~text
Build
Test
Deploy
~~~

The loop only reads the elements. After the loop finishes, the queue still holds all three jobs:

~~~java
System.out.println(jobs.size()); // 3
System.out.println(jobs.peek()); // Build
~~~

This is an essential distinction: a queue's iterator does not automatically dequeue elements. `next()` returns the next element in the traversal; it is not equivalent to `poll()`.

If you want to consume a queue in FIFO order, call a removal operation:

~~~java
while (!jobs.isEmpty()) {
    String job = jobs.remove();
    process(job);
}
~~~

For a non-shared queue, the pattern above illustrates polling elements until empty. In an environment with multiple producers or consumers, checking `isEmpty()` and then calling `remove()` is not an atomic operation; another thread could modify the queue between the two statements. In that case, use `poll()`, `take()`, or a synchronization mechanism matching the queue type and the application's waiting policy.

## Queue Iterator Order Depends on the Implementation

Do not write code that assumes every queue iterates from the first-added element to the last-added element. Distinguish the removal policy from the order provided by the iterator.

| Implementation | Removal policy | Iterator behavior |
|---|---|---|
| `ArrayDeque` used as Queue | FIFO by head and tail. | Traverses from head to tail. |
| `LinkedList` used as Queue | FIFO by head and tail. | Traverses from head to tail. |
| `PriorityQueue` | Retrieves the smallest element per natural ordering or comparator. | Not guaranteed to iterate in priority order. |
| `ConcurrentLinkedQueue` | Non-blocking FIFO with concurrent updates. | Weakly consistent; not a fixed snapshot. |
| `PriorityBlockingQueue` | Retrieves the highest-priority element per comparator or natural ordering. | Weakly consistent and does not guarantee priority order during iteration. |

### PriorityQueue: poll Is Ordered, Iterator Is Not

`PriorityQueue<E>` orders element retrieval according to natural ordering or a supplied `Comparator`. Each call to `peek()` or `poll()` operates on the element at the head of the heap according to priority order.

However, `PriorityQueue`'s iterator is not guaranteed to return elements in priority order. A heap structure only guarantees the relationship between a parent node and its children; it is not a fully sorted array.

~~~java
import java.util.PriorityQueue;
import java.util.Queue;

PriorityQueue<Integer> priorities = new PriorityQueue<>();
priorities.offer(30);
priorities.offer(10);
priorities.offer(20);

// The iterator does not promise to return 10, 20, 30 in order.
for (Integer priority : priorities) {
    System.out.println(priority);
}

~~~

The for-each traversal may yield an order different from `10, 20, 30`. The exact iterator order is not a contract that client code is allowed to rely on.

If you need to observe elements in priority order while keeping the original queue intact, copy the queue and poll elements from the copy:

~~~java
PriorityQueue<Integer> copy = new PriorityQueue<>(priorities);

while (!copy.isEmpty()) {
    System.out.println(copy.poll());
}

System.out.println(priorities.size()); // 3: original queue remains intact
~~~

The copy constructor accepting a `PriorityQueue` preserves the source queue's comparator. Calling `poll()` on the copy produces the retrieval order according to the priority policy without draining the original queue.

If you only need a sorted list, you can extract an array from the queue and sort that copy using the appropriate comparator. Do not treat `PriorityQueue`'s iterator output as a sorted list.

## Deque Supports Traversal from Both Ends

`Deque<E>` (double-ended queue) extends `Queue<E>` and allows adding, inspecting, or removing elements at both the head and the tail.

Corresponding methods:

| At head | At tail | Meaning |
|---|---|---|
| `addFirst(e)` | `addLast(e)` | Insert an element. |
| `offerFirst(e)` | `offerLast(e)` | Insert an element and receive success/failure status. |
| `removeFirst()` | `removeLast()` | Retrieve and remove; throws if empty. |
| `pollFirst()` | `pollLast()` | Retrieve and remove; returns `null` if empty. |
| `getFirst()` | `getLast()` | Inspect without removing; throws if empty. |
| `peekFirst()` | `peekLast()` | Inspect without removing; returns `null` if empty. |

Deque defines two traversal directions:

- `iterator()` traverses in order from head (first) to tail (last).
- `descendingIterator()` traverses in reverse order, from tail to head.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;

Deque<String> route = new ArrayDeque<>();
route.addLast("North");
route.addLast("Center");
route.addLast("South");

for (String stop : route) {
    System.out.println(stop);
}

// Traverse backward from tail to head.
Iterator<String> reverse = route.descendingIterator();

while (reverse.hasNext()) {
    System.out.println(reverse.next());
}
~~~

Output of forward traversal:

~~~text
North
Center
South
~~~

Output of reverse traversal:

~~~text
South
Center
North
~~~

Both iterators are read-only in this example. After both traversals, `route` still contains all three stops and `peekFirst()` still returns `"North"`.

### Using Deque as a FIFO Queue or LIFO Stack

Deque can provide multiple access policies without changing the underlying storage structure.

Using Deque as a FIFO queue:

~~~java
Deque<String> queue = new ArrayDeque<>();

queue.offerLast("A");
queue.offerLast("B");
queue.offerLast("C");

String first = queue.pollFirst(); // A
~~~

Using Deque as a LIFO stack:

~~~java
Deque<String> stack = new ArrayDeque<>();

stack.push("A"); // Adds at the head
stack.push("B");
stack.push("C");

String top = stack.pop(); // C
~~~

When using Deque as a stack, `push(e)` is equivalent to adding at the head and `pop()` is equivalent to removing from the head. Because the forward iterator goes from head to tail, it traverses from the top of the stack down to the elements underneath. `descendingIterator()` traverses in the opposite direction.

Choose the traversal direction that matches the client code's intent. Do not assume the forward iterator always corresponds to element removal order across all Deque usage patterns.

## Iterating and Polling Are Two Different Operations

An iterator maintains the state of a traversal pass. Calling `next()` returns the next element in that traversal. It does not inherently remove the element from the collection.

By contrast, `poll()`, `remove()`, `pollFirst()`, or `pollLast()` are operations that mutate the queue/deque by retrieving and removing an element from the head or tail.

Example:

~~~java
Deque<String> deque = new ArrayDeque<>();
deque.addLast("A");
deque.addLast("B");

Iterator<String> iterator = deque.iterator();

System.out.println(iterator.next()); // A
System.out.println(deque.size());    // 2

System.out.println(deque.pollFirst()); // A
System.out.println(deque.size());     // 1
~~~

After `iterator.next()`, the deque still has two elements. Only when `pollFirst()` is called is `A` removed.

Do not mix an active iterator with direct removal operations on the same collection unless the iterator supports that modification policy. For fail-fast collections, structural modification outside the iterator can cause the next call to throw `ConcurrentModificationException`.

### Removing Elements via Iterator

`Iterator.remove()` removes the last element returned by `next()` if the iterator supports this operation. This is not necessarily the element at the head of the queue.

~~~java
Deque<String> deque = new ArrayDeque<>();
deque.addLast("A");
deque.addLast("B");
deque.addLast("C");

Iterator<String> iterator = deque.iterator();

System.out.println(iterator.next()); // A
System.out.println(iterator.next()); // B
iterator.remove();                   // Removes B via the iterator
~~~

After this operation, the deque contains A and C. If the iterator does not support removal, calling `remove()` may throw `UnsupportedOperationException`. Do not call `remove()` before a successful `next()` or call it repeatedly without an intervening `next()`; those cases result in `IllegalStateException` when the iterator supports removal under the standard contract.

## Modifying the Collection During Traversal

Queue and Deque implementations have different policies when the collection is modified while an iterator is active.

### Fail-fast

The iterators of `ArrayDeque`, `LinkedList`, and `PriorityQueue` use a fail-fast mechanism. If the structure is modified outside operations supported by the iterator, the iterator may throw `ConcurrentModificationException`.

~~~java
Deque<String> deque = new ArrayDeque<>();
deque.addLast("A");
deque.addLast("B");

Iterator<String> iterator = deque.iterator();
deque.addLast("C"); // Structural modification outside the iterator

iterator.next(); // May throw ConcurrentModificationException
~~~

Fail-fast is best-effort. You must not rely on this exception to synchronize threads or guarantee that every concurrent modification will be detected.

### Weakly consistent

Several concurrent queues, such as `ConcurrentLinkedQueue`, `ConcurrentLinkedDeque`, and `PriorityBlockingQueue`, provide weakly consistent iterators.

That means:

- The iterator does not throw `ConcurrentModificationException` merely because the collection is modified concurrently.
- The iterator may reflect some updates that occur after the iterator was created.
- The iterator is not guaranteed to be a point-in-time snapshot.
- You should not assume every element added concurrently will definitely appear in an ongoing traversal.

Weakly consistent behavior suits observing a concurrently updated collection when the application does not require a consistent snapshot. If you need to process each element and guarantee consumption from the queue, use retrieval operations such as `poll()` or `take()` rather than relying on an iterator.

For `BlockingQueue`, an iterator does not wait for data. `take()` is the method that blocks until an element is available; `poll(timeout, unit)` can wait up to the specified timeout. Enhanced for and `iterator()` do not automatically wait for new elements to arrive.

## Null and the Empty-Queue Signal

Many Queue implementations forbid `null` elements because `poll()` and `peek()` use `null` to signal an empty queue. `ArrayDeque`, `PriorityQueue`, and common concurrent queues reject `null`.

`LinkedList` permits storing `null`, even though it also implements `Queue` and `Deque`. This easily causes ambiguity:

~~~java
Queue<String> queue = new java.util.LinkedList<>();
queue.offer(null);

String value = queue.poll(); // null: the null element just dequeued
String empty = queue.poll(); // null: the queue is empty
~~~

The two `null` results have different meanings yet identical return values. Therefore, even if an implementation permits null, do not insert null into a queue when you rely on `poll()` or `peek()` to detect empty state.

If you need to check whether a queue has elements, use `isEmpty()` or adopt a data convention that forbids null. In concurrent environments, avoid relying on an `isEmpty()` followed by `remove()` sequence because the state can change between the two calls.

## Testing According to Each Implementation's Contract

Tests should verify what the implementation guarantees. For a FIFO queue, you can test both iterator order and poll order. For `PriorityQueue`, test poll order rather than iterator order. For `Deque`, test both the forward iterator and the descending iterator.

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Deque;
import java.util.Iterator;
import java.util.LinkedList;
import java.util.List;
import java.util.PriorityQueue;
import java.util.Queue;

import org.junit.jupiter.api.Test;

class QueueDequeIterationTest {

    @Test
    void arrayDequeQueueIteratorTraversesHeadToTail() {
        Queue<String> queue = new ArrayDeque<>();
        queue.offer("A");
        queue.offer("B");
        queue.offer("C");

        List<String> visited = new java.util.ArrayList<>();
        for (String item : queue) {
            visited.add(item);
        }

        assertEquals(Arrays.asList("A", "B", "C"), visited);
        assertEquals(3, queue.size());
        assertEquals("A", queue.peek());
    }

    @Test
    void dequeSupportsForwardAndReverseIteration() {
        Deque<String> deque = new ArrayDeque<>();
        deque.addLast("A");
        deque.addLast("B");
        deque.addLast("C");

        List<String> forward = new java.util.ArrayList<>();
        for (String item : deque) {
            forward.add(item);
        }

        List<String> reverse = new java.util.ArrayList<>();
        Iterator<String> iterator = deque.descendingIterator();
        while (iterator.hasNext()) {
            reverse.add(iterator.next());
        }

        assertEquals(Arrays.asList("A", "B", "C"), forward);
        assertEquals(Arrays.asList("C", "B", "A"), reverse);
        assertEquals(3, deque.size());
    }

    @Test
    void priorityQueuePollReturnsPriorityOrder() {
        PriorityQueue<Integer> queue = new PriorityQueue<>();
        queue.offer(30);
        queue.offer(10);
        queue.offer(20);

        PriorityQueue<Integer> copy = new PriorityQueue<>(queue);
        List<Integer> removed = new java.util.ArrayList<>();

        while (!copy.isEmpty()) {
            removed.add(copy.poll());
        }

        assertEquals(Arrays.asList(10, 20, 30), removed);
        assertEquals(3, queue.size());
    }

    @Test
    void iteratorRemoveDeletesTheLastReturnedElement() {
        Deque<String> deque = new ArrayDeque<>();
        deque.addLast("A");
        deque.addLast("B");
        deque.addLast("C");

        Iterator<String> iterator = deque.iterator();
        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("A", "C"),
            new java.util.ArrayList<>(deque));
    }

    @Test
    void linkedListDequeIteratorIsFailFastOnExternalStructuralChange() {
        Deque<String> deque = new LinkedList<>();
        deque.addLast("A");
        deque.addLast("B");

        Iterator<String> iterator = deque.iterator();
        deque.addLast("C");

        assertThrows(
            java.util.ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

These tests verify:

1. `ArrayDeque`'s iterator when used as a FIFO queue traverses from head to tail without consuming elements.
2. `Deque.iterator()` traverses forward, while `descendingIterator()` traverses in reverse.
3. `PriorityQueue.poll()` returns elements in priority order; the test does not assume the iterator is sorted.
4. `Iterator.remove()` removes the last returned element, not necessarily the head of the queue.
5. `LinkedList`'s fail-fast iterator detects external structural changes in the test scenario.

Do not write tests requiring `PriorityQueue`'s iterator to return elements in priority order or a weakly consistent iterator to reflect every concurrent update. Those are not guarantees of those contracts.

## Process for Choosing How to Traverse Queue and Deque

Before iterating over a Queue or Deque, determine:

1. What is the concrete implementation: `ArrayDeque`, `LinkedList`, `PriorityQueue`, or a concurrent queue?
2. Is the retrieval order FIFO, priority-based, or another policy?
3. What iterator order does the implementation's documentation guarantee?
4. Is the goal to inspect elements or dequeue elements for processing?
5. For Deque, do you need to traverse from head to tail or from tail to head?
6. Is the iterator fail-fast, snapshot, or weakly consistent?
7. Will the collection structure be modified during traversal?
8. Does the implementation allow null, and would null create ambiguity with the empty signal?

Queue and Deque provide operations at the head and tail, while iterators obey the contract of each implementation. When client code chooses the right traversal approach, it can observe elements without accidentally draining the queue, process items in true priority order, or select retrieval operations suited to concurrency requirements.
