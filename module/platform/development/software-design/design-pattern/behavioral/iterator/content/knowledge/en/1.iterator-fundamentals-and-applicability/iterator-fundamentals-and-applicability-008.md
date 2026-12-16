# Recognizing When a Direct Loop Already Meets the Need

## Lesson Objectives

The Iterator pattern helps client code traverse elements one by one without needing to know whether data is stored in an array, linked list, tree, or another structure. However, not every traversal snippet needs a custom iterator designed by us.

After this lesson, you will be able to:

- Recognize when a simple loop already expresses the requirement cleanly.
- Distinguish index-based traversal from traversal through Java's **Iterable**/**Iterator** interfaces.
- Choose a traversal approach suited to the data type, complexity, and required operations.
- Recognize risks when a collection changes during traversal and identify edge cases to test.

The examples use Java 11+ APIs, including `List.of()` and `String.isBlank()`. When placing a code snippet into a complete class, add the necessary imports from `java.util`.

## 1. Start from Requirements, Not from the Design Pattern Name

A direct loop is often appropriate when the algorithm already knows the data structure and how to access elements. For example, with an array, the index is a natural part of the data:

~~~java
int[] scores = {8, 9, 7, 10};

int total = 0;
for (int i = 0; i < scores.length; i++) {
    total += scores[i];
}

System.out.println(total);
~~~

This snippet is short, readable, and expresses intent clearly: stepping through each position of the array to sum scores. Adding an iterator class just to hide the loop above would increase the number of components to understand and maintain without bringing commensurate benefit.

Distinguish three common styles:

- **Index-based loop** accesses elements by position, such as **array[i]** or **list.get(i)**.
- **For-each loop over an array** still traverses the array using index mechanics managed by Java.
- **For-each loop over an Iterable object** uses the iterator provided by **iterator()**. The loop syntax remains simple, while element retrieval is delegated to the traversal interface.

Example with a list:

~~~java
List<String> names = List.of("An", "Binh", "Chi");

for (String name : names) {
    System.out.println(name);
}
~~~

With **List**, `for-each` syntax is backed by **Iterator**. The code author does not have to manage indices or manually call **hasNext()** and **next()**. This shows that we can use familiar loop syntax while still benefiting from an existing traversal interface.

## 2. When Is a Direct Loop Sufficient?

A simple loop is usually a sensible choice when the following conditions hold:

1. **The data structure is clear and stable within the algorithm's scope.** For instance, the input is an array or a data region with well-defined indices.
2. **Position is part of the requirement.** The algorithm needs to compare the current element with the preceding element, update by index, process pairs of positions, or access a subrange.
3. **There is only one simple traversal order.** There is no need to provide multiple traversal strategies, multiple independent cursors, or a special traversal order.
4. **The loop lives close to where the data is used.** Readers can understand the termination condition, access order, and effect of each step without tracing across multiple classes.
5. **Access cost is appropriate.** The way elements are accessed does not unexpectedly slow down the algorithm.

For example, when an algorithm needs to compare adjacent elements of an array, the index is essential information:

~~~java
int[] values = {4, 7, 2, 9};

for (int i = 1; i < values.length; i++) {
    if (values[i] < values[i - 1]) {
        System.out.println("Decreasing pair at index " + i);
    }
}
~~~

Using a pure iterator in this example would not eliminate the need to know the previous and current positions. We would still have to track the index or previous element manually. An index-based loop therefore expresses it more directly.

Another case is processing a fixed-size array:

~~~java
double[] temperatures = {28.5, 29.0, 27.8};
double highest = temperatures[0];

for (int i = 1; i < temperatures.length; i++) {
    if (temperatures[i] > highest) {
        highest = temperatures[i];
    }
}
~~~

Here, the array is a concrete data type, the algorithm needs to find the maximum value, and the loop already expresses the full process. There is no practical reason to build a custom iterator type.

The example assumes the array has at least one element. If the input can be empty, check the length before reading `temperatures[0]`.

### Be Careful with Index-Based Loops on List

Do not infer that every **List** accesses elements by index at the same cost. **ArrayList** supports efficient index access; **LinkedList** must traverse nodes to reach the target position. Consequently, the following code can be expensive when **names** is a large **LinkedList**:

~~~java
for (int i = 0; i < names.size(); i++) {
    process(names.get(i));
}
~~~

If you only need to process each element sequentially and do not need the position, prefer `for-each`:

~~~java
for (String name : names) {
    process(name);
}
~~~

This works across **Iterable** implementations and avoids forcing calling code to rely on random access. If the algorithm genuinely needs index-based access, state the data structure requirement explicitly; you can use an array, **ArrayList**, or check the **RandomAccess** marker when designing general-purpose APIs.

## 3. Signs That an Iterator Should Be Used

Iterator becomes useful when traversal needs to be decoupled from storage structure or when the traversal process itself has its own rules.

**Need to support multiple data structures.** A component might traverse a tree depth-first, a linked list, or a lazily generated result set. If callers only need one unified interface, **Iterable**/**Iterator** helps hide storage details.

**Traversal order is not simply incrementing an index.** Depth-first tree traversal, inorder node traversal, or stepping through elements filtered by a rule may require dedicated traversal state.

**Multiple places need the same traversal rule.** If several classes would otherwise duplicate logic to find the next element, encapsulating that logic in an iterator avoids duplication and keeps behavior consistent.

**Need multiple independent traversal cursors.** Each call to **iterator()** can create an iterator with separate state. Two iterators can advance across the same data source at different positions, depending on the source's contract and implementation.

**Need to manipulate the collection through the iterator.** **Iterator.remove()** can remove the element just returned if the implementation supports it. **ListIterator** also allows moving forward, moving backward, replacing, or inserting elements in a list.

Example of removing elements matching a condition during traversal:

~~~java
List<String> mutableNames = new ArrayList<>(List.of("An", "", "Chi"));
Iterator<String> iterator = mutableNames.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.isBlank()) {
        iterator.remove();
    }
}
~~~

**next()** returns the current element and moves the iterator forward. Afterward, **remove()** removes the element just returned. This follows the iterator protocol; do not arbitrarily call **mutableNames.remove(name)** inside a `for-each` loop because that modifies the collection from outside the active iterator.

There is no need to write a new iterator if Java collections already provide a traversal meeting the requirement. Try built-in `for-each`, **Iterator**, or **ListIterator** first; build a custom iterator only when you need to provide a traversal rule that existing APIs do not already offer.

## 4. Quick Comparison of Options

| Need | Typically Suitable Traversal | Reason |
|---|---|---|
| Traverse all elements of an array | for-each or index-based for | Arrays have a clear structure and size |
| Algorithm needs element position | index-based for | Index is part of the logic |
| Only process each element in a Collection | for-each | Caller does not need to manage iterator state |
| Traverse a List without needing positional access | for-each or Iterator | Avoids assuming every List has fast index access |
| Remove elements during traversal | Iterator.remove() if supported, or dedicated API like removeIf | Operation is coordinated with the traversal mechanism |
| Bidirectional traversal in a list | ListIterator | Provides previous(), next(), and update operations |
| Provide custom traversal order for a data structure | Custom iterator | Traversal state and rules are encapsulated |

This table is a starting guide, not an absolute rule. The data type's contract, performance requirements, and collection mutability still govern the final choice.

## 5. Modifying a Collection During Traversal

A loop may work when the collection is unchanged, yet become wrong when elements are added or removed mid-traversal.

For instance, removing elements from a list in ascending index order can shift remaining elements and cause an element to be skipped:

~~~java
List<Integer> numbers = new ArrayList<>(List.of(1, 2, 3, 4));

for (int i = 0; i < numbers.size(); i++) {
    if (numbers.get(i) % 2 == 0) {
        numbers.remove(i);
    }
}
~~~

After removing the element at index **i**, the next element shifts into index **i**. The loop increments **i**, so it can skip the newly shifted element. If the goal is filtering a list, a clearer expression is usually:

~~~java
numbers.removeIf(number -> number % 2 == 0);
~~~

If manual control over traversal and removal is required, use **Iterator.remove()** as in the previous example. Note that **remove()** is an optional operation: some iterators do not support it and may throw **UnsupportedOperationException**. According to the iterator contract, **remove()** may only be called after a valid **next()** call and cannot be called repeatedly for the same element.

Many iterators of standard Java collections are **fail-fast**: if the collection is structurally modified outside the iterator during traversal, the iterator may throw **ConcurrentModificationException**. This mechanism helps detect certain usage bugs; it is not a synchronization lock and does not guarantee detecting all modifications. Do not rely on this exception to coordinate multiple threads.

For concurrent access, consult the contract of the specific collection. Concurrent collections may offer snapshot-based traversal, weakly consistent traversal, or other semantics. When using standard collections from multiple threads, design synchronization or create a data snapshot appropriate to requirements. Switching from an index loop to an iterator does not by itself make data safe under concurrent access.

## 6. Testing Both the Happy Path and Edge Cases

Whether choosing a loop or an iterator, verify the algorithm's behavior rather than merely checking that the loop terminates.

For a sequential processing function, test at least:

- **Empty collection:** accesses no elements; result must conform to the function's specification.
- **Single element:** processes the sole element properly without assuming a subsequent element exists.
- **Multiple elements:** preserves required order, neither skipping nor duplicating processing.
- **Duplicate or null elements:** specify clearly whether data permits them and handle consistently.
- **Exhausted iterator:** **hasNext()** returns **false**; calling **next()** once exhausted must throw **NoSuchElementException**.
- **Collection modification:** test removal via the iterator, external modification, and behavior defined by the collection.
- **Multiple traversals:** verify whether each **iterator()** call has independent state as required by the API.

Example checking an exhausted iterator:

~~~java
Iterator<String> iterator = List.of("A").iterator();

if (iterator.hasNext()) {
    System.out.println(iterator.next());
}

if (!iterator.hasNext()) {
    System.out.println("Traversal complete");
}

// Calling next() here will throw NoSuchElementException.
~~~

When implementing **Iterator** yourself, specifically test that **hasNext()** does not lose elements, **next()** updates state exactly once, and **next()** throws **NoSuchElementException** when no elements remain. If **remove()** is supported, test both out-of-order calls and cases where the data source disallows removal.

## 7. Process for Choosing a Traversal Approach

Before creating a new iterator, ask yourself:

1. Does the algorithm need specific indices or positions? If yes, an index-based loop may be the clearest choice.
2. Is the data an array or a structure supporting efficient index access? If unsure, avoid looping through a **List** with **get(i)** just because the interface has that method.
3. Does the code simply need to process each element sequentially? Try `for-each` over **Iterable**.
4. Do elements need to be removed or updated during traversal? Choose an iterator or dedicated API with a suitable contract.
5. Do you need to hide storage structure, support multiple traversal orders, or reuse traversal rules? In that case, a custom iterator may be worthwhile.

For example, summing all numbers in an array is a problem suited to a simple loop. Traversing the nodes of a tree in inorder is a problem with its own state and rules, better suited to an iterator. Both cases involve sequential traversal, yet the level of abstraction required differs.

## 8. Common Selection Mistakes

- **Creating an iterator class for a one-off loop:** adds code and concepts without improving the ability to swap data structures.
- **Using indices on every List:** can cause severe performance degradation with structures that do not support random access.
- **Confusing for-each syntax with a non-iterator loop:** for **Iterable**, Java still uses an iterator underneath.
- **Modifying a collection directly inside for-each:** can cause **ConcurrentModificationException** or incorrect behavior; use an iterator or dedicated API instead.
- **Treating fail-fast as a synchronization mechanism:** **ConcurrentModificationException** does not protect data across threads.
- **Choosing an iterator merely because you are studying the Iterator pattern:** a design pattern is only useful when it solves a real need.

## Self-Assessment

1. When summing elements of a numeric array, why is a simple loop usually sufficient?
2. Why might a **for (i = 0; i < list.size(); i++)** loop be unsuitable for a variable of type **List**?
3. What mechanism does `for-each` over a Java **Iterable** object use?
4. Why should you not call **list.remove(...)** directly while traversing **list** with `for-each`?
5. Does **ConcurrentModificationException** prove that a program is protected against concurrent access?

**Answer hints:** An index-based loop is appropriate when position is part of the algorithm and index access has suitable cost. A **List** could be a **LinkedList**, where **get(i)** is not an efficient random-access operation. `for-each` over **Iterable** uses **Iterator**. Modifying a collection outside the iterator can cause a fail-fast iterator to detect structural modification; if removal during traversal is needed, use **Iterator.remove()** when supported or an API such as **removeIf**. **ConcurrentModificationException** is only a best-effort bug-detection mechanism, not a synchronization guarantee.
