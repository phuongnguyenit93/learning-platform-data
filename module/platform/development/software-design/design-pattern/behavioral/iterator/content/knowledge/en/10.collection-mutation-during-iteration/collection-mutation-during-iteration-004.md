# Limitations of Modifying a Collection Inside a for-each Loop

The **for-each** loop provides concise collection traversal, but the Client does not see the Iterator that Java uses underneath. Consequently, while the loop is running, adding or removing elements directly through the collection can make the traversal inconsistent or cause a fail-fast Iterator to throw **ConcurrentModificationException**.

To modify a collection during traversal, first determine whether the change alters the structure or merely updates an element's value. For removals or additions, use a modification protocol supported by the collection, such as **Iterator.remove()**, **ListIterator.add()**, or defer changes until after the loop. For operations that only replace values, choose the appropriate API and understand which elements of the traversal will observe the new value.

## for-each on a Collection Uses a Hidden Iterator

When the data source implements **Iterable<E>**, Java translates a for-each loop into obtaining an Iterator, checking hasNext(), and calling next(). For example:

~~~java
for (String name : names) {
    System.out.println(name);
}
~~~

Semantically, this code is equivalent to:

~~~java
for (Iterator<String> iterator = names.iterator();
        iterator.hasNext(); ) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

The Iterator is created automatically and its control variable does not appear in the source code. The Client can read and process each element, but cannot call **iterator.remove()** on that hidden Iterator. This is an important limitation when the loop needs to remove the current element.

Note: for-each over an **array** is implemented using array indices, not an Iterator. This lesson focuses on collections implementing Iterable such as List, Set, and Map views.

## Distinguishing Structural Modifications from Value Updates

Not every change has the same effect on an Iterator:

| Type of change | Example | Typical impact |
| --- | --- | --- |
| Structural modification | Adding an element, removing an element, clearing the collection | Changes the element count or how elements are organized; a fail-fast Iterator may detect it and throw ConcurrentModificationException. |
| Replacing a value at an existing position | Calling **List.set(index, value)** on an ArrayList | Does not change size or structure; ArrayList's set operation does not increment modCount. |
| Mutating internal state of an object | Calling **person.setActive(false)** on an object inside a List | Does not change the List's structure; subsequent reads may observe the updated object state. |
| Reassigning the loop variable | Writing **name = name.trim()** in the for-each body | Only reassigns the local loop variable; does not replace the element in the collection. |

The notion of "structural modification" depends on the collection's contract. For example, ArrayList treats adding, removing, or changing size as a structural modification; calling set to replace an element at an existing index is not a structural modification. Do not generalize internal details of one class to all collections.

Updating fields inside an object does not alter the collection's structure, though it can still affect business logic. If multiple threads read and write that object simultaneously, an appropriate synchronization mechanism is needed.

## Why Can Direct Removal Inside for-each Cause Errors?

The following example is problematic:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "", "Binh", "", "Chi"));

for (String name : names) {
    if (name.isBlank()) {
        names.remove(name);
    }
}
~~~

The for-each loop is using ArrayList's Iterator. The **names.remove(name)** call alters the List's structure outside the Iterator. The Iterator tracks information about the structural version at creation time; when it detects that the version has changed, it may throw ConcurrentModificationException on a subsequent traversal operation.

Do not rely on the code throwing an exception in every case. The fail-fast mechanism of collections like ArrayList is only **best-effort**. Depending on the position of the removed element and remaining steps, a traversal might finish without another next() call to detect the modification. Not seeing an exception does not make this way of modifying a collection valid or reliable.

Fail-fast is intended to catch common usage mistakes during development. **ConcurrentModificationException is not a thread-synchronization mechanism and does not guarantee safety under concurrent multi-threaded access.**

## Approach 1: Use an Explicit Iterator to Remove the Current Element

If you want to remove the element just read, obtain the Iterator directly and call remove() on that Iterator itself:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "", "Binh", "", "Chi"));

Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isBlank()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Binh, Chi]
~~~

The Iterator is responsible for updating the collection and cursor state. With ArrayList, when an element is removed, subsequent elements shift left; the Iterator adjusts the next position so as not to skip the shifted element.

**remove() is an optional operation** of Iterator. If the Iterator does not support removal, the call throws UnsupportedOperationException. If the Iterator supports removal, the Client must call next() successfully first and may remove only once for the element just returned. Calling remove() before next() or calling it twice in a row without a new next() throws IllegalStateException.

## Approach 2: Use ListIterator When Adding or Replacing During Traversal

The **Iterator<E>** interface only defines the optional remove() operation. If the Client needs to insert an element at the cursor position or replace the just-retrieved element, ListIterator additionally provides **add(E)** and **set(E)**:

~~~java
List<String> steps = new ArrayList<>(
    Arrays.asList("Plan", "Build", "Review"));

ListIterator<String> iterator = steps.listIterator();
while (iterator.hasNext()) {
    String step = iterator.next();
    if (step.equals("Build")) {
        iterator.set("Implement");
        iterator.add("Test");
    }
}

System.out.println(steps); // [Plan, Implement, Test, Review]
~~~

ListIterator manages changes through the traversal itself. add() inserts the element at the cursor position; after adding, the cursor sits after the new element. set() replaces the element most recently returned by next() or previous(). These operations can only be used if the specific ListIterator supports modification.

ListIterator exists only on List. For Set or other collections that do not provide ListIterator, use the corresponding API or record changes to apply after the traversal.

## Approach 3: Use removeIf() When Only Conditional Removal Is Needed

If the requirement is simply to remove every element matching a condition, **Collection.removeIf(Predicate)** is usually clearer and more concise than writing a loop manually:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "", "Binh", "", "Chi"));

boolean changed = names.removeIf(String::isBlank);

System.out.println(changed); // true
System.out.println(names);   // [An, Binh, Chi]
~~~

removeIf accepts a Predicate and the collection performs the removal. The boolean result indicates whether the collection was modified. This is a good choice when early termination is not needed, complex interleaved processing is unnecessary, and preserving a cursor after deletion is not required.

The Predicate should only decide whether an element should be removed. Do not call add or remove operations on the same collection from inside the predicate; doing so causes nested modification and makes the result dependent on how the collection implements removeIf().

## Approach 4: Defer Modifications Until After the Loop

When elements need to be added, or when modifications are more complex than an Iterator supports, record changes in an auxiliary collection and apply them after the traversal ends:

~~~java
List<String> tasks = new ArrayList<>(
    Arrays.asList("Plan", "Build", "Review"));
List<String> additions = new ArrayList<>();

for (String task : tasks) {
    if (task.equals("Build")) {
        additions.add("Test");
    }
}

tasks.addAll(additions);
System.out.println(tasks); // [Plan, Build, Review, Test]
~~~

Similarly, you can collect keys or identifiers to remove and call removeIf() after the loop:

~~~java
Set<String> idsToRemove = new HashSet<>();

for (Order order : orders) {
    if (order.isCancelled()) {
        idsToRemove.add(order.id());
    }
}

orders.removeIf(order -> idsToRemove.contains(order.id()));
~~~

This approach separates business decisions from structural modification operations. It is also useful when each element must be evaluated against multiple conditions or changes must be applied in a specific order.

## Reassigning the for-each Variable Does Not Replace the Element

The variable declared in for-each is a local variable that receives the value of the current element. Reassigning that variable does not update the collection:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList(" an ", " binh "));

for (String name : names) {
    name = name.trim();
}

System.out.println(names); // [ an ,  binh ]
~~~

After the loop, the List still contains the original strings. To replace elements in a List, use ListIterator.set(), use indices with List if the algorithm suits it, or create a new collection containing the transformed values:

~~~java
List<String> normalized = new ArrayList<>();
for (String name : names) {
    normalized.add(name.trim());
}
~~~

If the element is a mutable object, calling a setter on the object itself changes the state of the object referenced by the List. That differs from reassigning the loop variable and differs from modifying the List's structure.

## Nested Loops and Multiple Iterators

When two Iterators traverse the same collection simultaneously, one Iterator modifying the structure can render the other Iterator stale. For example:

~~~java
Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

if (first.hasNext()) {
    first.next();
    first.remove();
}

// second may throw ConcurrentModificationException
// on the next traversal operation if the collection is fail-fast.
~~~

Similarly, modifying a collection in an outer loop while an inner loop is traversing the same collection can cause the remaining traversal to fail. If pairwise comparison is needed, avoid structural modifications in both loops; collect the changes and apply them after all traversals complete.

If two traversals are read-only, each Iterator maintains its own cursor state. However, independent cursor state does not mean the collection can be modified concurrently safely.

## Collections with Special Traversal Policies

Not all collections use fail-fast:

- **ArrayList**, **HashSet**, and many standard collections have fail-fast Iterators. Structural modifications outside the Iterator can be detected and reported via ConcurrentModificationException.
- **CopyOnWriteArrayList** creates an Iterator based on a snapshot at creation time. Later changes to the collection do not appear in the ongoing traversal; the Iterator does not support remove().
- **ConcurrentHashMap** provides a weakly consistent Iterator. Traversal may reflect some concurrent modifications according to the class's contract, but it is not an exact point-in-time snapshot.

Choosing a concurrent collection does not mean every business operation is automatically safe. Read the collection's contract and determine whether the Client requires a snapshot, visibility of new updates, or a fail-fast traversal. Do not use ConcurrentModificationException to coordinate threads.

## Choosing the Appropriate Modification Approach

| Requirement | Recommended approach | Reason |
| --- | --- | --- |
| Remove the just-read element | Iterator.remove() | Removal is tied to the current Iterator state. |
| Add or replace elements at a List's cursor | ListIterator.add() or set() | The collection is updated through the bidirectional traversal protocol. |
| Remove all elements matching a condition | Collection.removeIf() | Directly expresses a filter-and-remove operation. |
| Add elements after inspecting existing ones | Collect into an auxiliary collection and addAll() after the loop | Avoids structural modification during an active traversal. |
| Remove based on multiple conditions or by key | Record identifiers and removeIf() after the loop | Separates identification from structural modification. |
| Only update object state | Call methods on the object if its contract permits | Does not change collection structure, though thread safety must still be considered. |

## Edge Cases to Verify

When writing a loop with modification operations, verify the following cases:

| Case | What to verify |
| --- | --- |
| Empty collection | Loop does not execute; post-loop operations remain valid. |
| No elements match the condition | Collection remains unchanged; no unintended structural modifications. |
| All elements need removal | Collection becomes empty; size and iterator state are correct. |
| Removing first, middle, and last elements | Next element is not skipped and wrong elements are not removed. |
| Removing two consecutive elements | Iterator continues properly after the first removal. |
| Calling Iterator.remove() in an invalid state | Verify IllegalStateException or UnsupportedOperationException per contract. |
| Adding elements after the loop | New elements appear exactly once and in the required position. |
| Modification across multiple Iterators | Verify the collection's fail-fast or concurrency policy. |
| Predicate of removeIf() | Predicate only evaluates elements and does not modify the collection being filtered. |

## Checklist Before Modifying a Collection in for-each

- Determine whether the loop is traversing an Iterable collection or an array.
- Distinguish structural modifications from value replacements or object state updates.
- Do not add or remove directly via the collection inside for-each if the active Iterator may be invalidated.
- Use Iterator.remove() to delete the just-returned element when supported.
- Use ListIterator when add or set is needed at the List's cursor position.
- Use removeIf() for simple filter-and-remove operations.
- Defer changes or record them in an auxiliary collection when additions or complex processing are needed.
- Do not treat fail-fast as a synchronization or multithreaded safety guarantee.

For-each lets the Client focus on the element being processed, while Iterator manages traversal progress. When a collection needs to change, choose the right protocol to keep cursor state and data structure consistent. Doing so prevents traversal errors, avoids skipping elements, and clarifies the modification policy the Client relies on.
