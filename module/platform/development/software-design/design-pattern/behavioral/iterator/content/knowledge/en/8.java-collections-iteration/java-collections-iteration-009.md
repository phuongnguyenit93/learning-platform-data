# Choosing Iterator When You Need Early Exit, Cursor Retention, or Controlled Removal

In the Java Collections Framework, Clients have several ways to traverse a collection: the for-each loop, the **Iterable.forEach()** method, an explicit **Iterator**, or **Iterator.forEachRemaining()**. When you simply need to apply an action to every element, a callback or for-each is usually enough. When an algorithm needs to stop immediately at a given element, resume from the exact traversal position, or remove the current element according to the collection's contract, an explicit Iterator is the right choice.

Iterator decouples the state of a traversal from the storage structure. The Client holds the Iterator object and controls checking, fetching elements, and removing elements within what is supported. This approach applies across many collection types such as List, Set, and Map views, though traversal order and modification policies depend on each specific collection.

## Basic Iterator Protocol

The **Iterator<E>** interface provides three commonly used operations:

- **hasNext()** reports whether another element exists. This operation does not consume elements and does not advance the cursor.
- **next()** returns the next element and advances the traversal state. If no elements remain, the call must throw **NoSuchElementException**.
- **remove()** is an optional operation that removes the last element returned by the most recent next call. It may be called at most once per successful next call. If the Iterator does not support removal, calling it throws **UnsupportedOperationException**; if the current state does not permit removal, calling it throws **IllegalStateException**.

An explicit traversal typically looks like this:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    process(name);
}
~~~

Each call to **iterator()** on an Iterable typically creates a fresh traversal with its own state. Two Iterators from the same collection can be at different positions. When passing an Iterator to another method, the Client also passes along the current state of that traversal.

## Stopping Early When a Result Is Found

A for-each loop allows using break and return for early exit. An explicit Iterator supports this as well while giving the Client direct control over the cursor:

~~~java
static boolean containsCode(
        Iterable<String> codes, String expected) {
    Iterator<String> iterator = codes.iterator();

    while (iterator.hasNext()) {
        String code = iterator.next();
        if (code.equals(expected)) {
            return true;
        }
    }

    return false;
}
~~~

The method above stops traversing the remaining elements as soon as a match is found. This is useful when the data source is large, processing each element is expensive, or the collection is traversed in a meaningful order. If you only need to check a condition over an Iterable, a for-each loop can express the same algorithm more concisely; Iterator becomes necessary when the Client also needs to retain or pass along the cursor state.

Do not call **next()** without checking **hasNext()** when the algorithm needs to consume whatever data is available. If the data is exhausted, next throws NoSuchElementException. That exception is a contract-defined end-of-iteration signal and should not be used as normal loop control flow.

## Retaining the Cursor and Resuming Traversal

An Iterator is a stateful object. After each successful next call, the cursor advances to the next element. Thus, the Client can read one element, handle it separately, and then continue traversing the rest:

~~~java
Iterator<String> iterator = names.iterator();

if (iterator.hasNext()) {
    String first = iterator.next();
    handleHeader(first);
}

while (iterator.hasNext()) {
    handleDetail(iterator.next());
}
~~~

If a method receives an Iterator, it resumes from the current position rather than starting a fresh traversal:

~~~java
static void processRemaining(Iterator<String> iterator) {
    while (iterator.hasNext()) {
        process(iterator.next());
    }
}
~~~

This is especially useful when multiple components coordinate over the same stream of elements. However, passing an Iterator also means the receiver can consume state that the caller intended to use next. Define traversal ownership clearly: specify which side is allowed to call next, remove, or consume the remainder.

If the Client only wants to apply an action to all remaining elements, it can use **Iterator.forEachRemaining(Consumer)**:

~~~java
Iterator<String> iterator = names.iterator();
if (iterator.hasNext()) {
    handleHeader(iterator.next());
}
iterator.forEachRemaining(this::handleDetail);
~~~

This method starts from the current cursor and consumes the remaining elements. The callback does not receive the Iterator, so you cannot use break or call remove directly on that Iterator from inside the callback. When step-by-step control is needed, stick with the while loop.

## Controlled Removal During Traversal

A key reason to use an explicit Iterator is to remove the current element without mutating the collection directly. For example, removing blank names from a List:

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

When **iterator.remove()** is called, the Iterator is responsible for updating the collection structure and traversal state. With ArrayList, subsequent elements are shifted and the cursor is adjusted so the next call to next does not skip an element. The Client does not need to know these details.

Do not remove directly via the collection while using a fail-fast Iterator:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isBlank()) {
        names.remove(name); // Can trigger ConcurrentModificationException
    }
}
~~~

Modifying the structure outside the Iterator can cause the Iterator to detect the modification and throw **ConcurrentModificationException** on a subsequent traversal operation. With ArrayList, this behavior is commonly called fail-fast. Use iterator.remove() if the Iterator supports it, or use **Collection.removeIf(Predicate)** when the intent is simply to delete all elements matching a predicate:

~~~java
names.removeIf(String::isBlank);
~~~

removeIf is well suited for concise filtering on a Collection. An explicit Iterator fits when removal is interleaved with other processing, when early exit is needed, or when the Client must retain the cursor to continue a more complex algorithm.

## Iterator vs. Other Traversal Approaches

| Traversal approach | Early-exit control | Cursor access | Removing current element |
| --- | --- | --- | --- |
| For-each loop | Supports break, continue, return | Does not hold Iterator directly | Cannot call iterator.remove() directly |
| Iterable.forEach(action) | No break/continue; return only exits current callback | No | No Iterator inside callback |
| Explicit Iterator | Can terminate loop at any step | Yes, via Iterator state | Yes, if Iterator supports remove |
| Iterator.forEachRemaining(action) | Callback cannot control internal loop | Iterator is consumed from current position | Not directly via callback |
| Collection.removeIf(predicate) | Not a search/early-exit API | No | Collection performs removal per Predicate |

Choose the traversal approach based on the actual operation. For-each is readable for ordinary loops. forEach suits uniform actions applied to every item. Explicit Iterator is for algorithms requiring state and control. removeIf is for filtering and removing by a condition.

## Using Iterator with Different Collection Types

The Java Collections Framework offers many collection types, not all of which share the same ordering or modification policies:

| Collection | Key traversal characteristics to remember |
| --- | --- |
| **ArrayList** | Traverses in index order. Iterator supports remove; structural modification outside Iterator may be detected as fail-fast. |
| **LinkedList** | Traverses in linked order. Iterator supports remove; ListIterator also enables bidirectional traversal and updates per ListIterator contract. |
| **HashSet** | Iterator traverses elements with no guaranteed order. Do not rely on observed order across traversals. |
| **TreeSet** | Iterator traverses in the Set's sorted order. Order comes from comparator or natural ordering of elements. |
| **Map.entrySet()** | Iterator traverses Map Entries. Removing an Entry via Iterator can remove the corresponding mapping if supported by the Iterator. |

Example of traversing a Map and removing mappings with invalid values:

~~~java
Map<String, Integer> scores = new HashMap<>();
scores.put("An", 8);
scores.put("Binh", -1);
scores.put("Chi", 9);

Iterator<Map.Entry<String, Integer>> iterator =
    scores.entrySet().iterator();

while (iterator.hasNext()) {
    Map.Entry<String, Integer> entry = iterator.next();
    if (entry.getValue() < 0) {
        iterator.remove();
    }
}
~~~

Map does not implement Iterable directly. The Client obtains a view such as **keySet()**, **values()**, or **entrySet()**, and requests an Iterator from that view. The views reflect mappings in the Map and support the operations advertised by the Map.

## ListIterator When Bidirectional Movement Is Needed

If the Client needs to move forward and backward in a List, **ListIterator<E>** provides an extended protocol:

- **hasNext()** and **next()** to move forward.
- **hasPrevious()** and **previous()** to move backward.
- **nextIndex()** and **previousIndex()** to inspect relative positions.
- **remove()**, **set(E)**, and **add(E)** to update the List per the ListIterator contract.

Example:

~~~java
List<String> steps = new ArrayList<>(
    Arrays.asList("Plan", "Build", "Review"));

ListIterator<String> cursor = steps.listIterator();
while (cursor.hasNext()) {
    String step = cursor.next();
    if (step.equals("Build")) {
        cursor.set("Implement");
        cursor.add("Test");
    }
}
~~~

ListIterator is appropriate when an algorithm needs to step backward, replace the element just read, or insert at the cursor position. If traversal is strictly one-way, Iterator is a smaller and clearer protocol. You cannot request a ListIterator from an arbitrary Iterable; it is a capability specific to List.

## Collection Modification and Concurrent Traversal

Many standard collections like ArrayList and HashSet use fail-fast Iterators. If the structure is modified outside operations permitted by the Iterator, the Iterator may throw **ConcurrentModificationException**. This is a usage-error detection mechanism, not a thread-synchronization guarantee. Detection is best-effort; a program must not rely on this exception to synchronize or coordinate access across threads.

Several concurrent collections define different traversal behavior:

- **CopyOnWriteArrayList** provides an Iterator based on a snapshot at creation time. The Iterator does not see subsequent structural changes and does not support remove.
- **ConcurrentHashMap** provides a weakly consistent Iterator. The Iterator does not throw ConcurrentModificationException merely because the Map is updated concurrently; it may reflect some changes occurring during or after Iterator creation, but it is not a point-in-time consistent snapshot.

Therefore, when early exit or element removal is needed, check the concrete collection's contract. Not every Iterator supports remove; not every traversal is a snapshot; and fail-fast does not make a collection thread-safe.

## Common Mistakes and How to Handle Them

| Mistake | Why it happens | How to handle |
| --- | --- | --- |
| Calling next() after elements are exhausted | Not checking whether elements remain. | Check hasNext() or handle NoSuchElementException per contract. |
| Calling remove() before next() | No valid element has just been returned. | Only call remove() after a successful next(). |
| Calling remove() twice in a row | The just-returned element was already removed. | Call next() successfully before removing the next element. |
| Removing via the collection inside an Iterator loop | Structural modification outside the Iterator can trigger fail-fast. | Use iterator.remove() if supported, or removeIf(). |
| Assuming HashSet has a fixed order | HashSet makes no traversal-order guarantee. | Use List or TreeSet if the algorithm requires a deterministic order. |
| Treating an Iterator as a snapshot | Standard collection Iterators may observe or detect changes per their policy. | Choose a snapshot collection or copy data if a snapshot is needed. |
| Assuming fail-fast guarantees multithreaded safety | Fail-fast is only best-effort detection. | Use a concurrent structure or proper synchronization. |

## Example of Choosing a Mechanism by Requirement

Suppose an application processes a list of tasks:

~~~java
static void printAll(Iterable<String> tasks) {
    // Only processing every element: forEach or for-each are both suitable.
    tasks.forEach(System.out::println);
}

static boolean hasUrgentTask(Iterable<String> tasks) {
    // Stop immediately when an urgent task is found.
    Iterator<String> iterator = tasks.iterator();
    while (iterator.hasNext()) {
        if (iterator.next().startsWith("URGENT:")) {
            return true;
        }
    }
    return false;
}

static int removeArchived(Collection<String> tasks) {
    // Controlled removal while counting removed elements.
    int removed = 0;
    Iterator<String> iterator = tasks.iterator();
    while (iterator.hasNext()) {
        if (iterator.next().startsWith("ARCHIVED:")) {
            iterator.remove();
            removed++;
        }
    }
    return removed;
}
~~~

In the first method, a callback expresses the action for each element. The second method needs to stop as soon as a match is found, so it holds an Iterator and returns early. The third method needs to remove and count elements, so it uses an explicit Iterator to tie removal to the just-fetched element.

## Pre-Selection Checklist for Iterator

- Does the algorithm need to stop immediately when a specific element is found?
- Does the Client need to resume from the current cursor or pass the traversal to another component?
- Do you need to remove the just-returned element during traversal, and does the specific Iterator support remove?
- Does the collection guarantee a traversal order or not?
- Does the collection use fail-fast, snapshot, or weakly consistent semantics on modification?
- Could simpler alternatives like for-each, forEach, or removeIf fit the actual operation?

An explicit Iterator fits when traversal state is part of the algorithm: the Client needs early exit, cursor retention, or controlled removal. Choosing the protocol based on the collection's contract keeps client code clear and avoids false assumptions about ordering, modifiability, or concurrent access.
