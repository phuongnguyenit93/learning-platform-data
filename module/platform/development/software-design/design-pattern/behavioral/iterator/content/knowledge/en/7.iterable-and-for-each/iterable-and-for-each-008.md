# Iterable.forEach() and Choosing Between Callbacks and Cursor Control

In Java, **Iterable<T>.forEach()** allows processing each element of a data source using a callback of type **Consumer<? super T>**. This syntax is concise when the Client wants to perform the same action on every element. However, the callback only receives the element value; it does not directly provide control over the Iterator cursor. When you need to stop early, skip an element via loop control flow, remove elements through the Iterator, or coordinate multiple traversal steps, the Client should choose a for-each loop or an explicit Iterator.

Choosing a traversal approach should start from the Client's need: processing all elements, or precisely controlling the traversal process? All three approaches build on the Iterable/Iterator protocol, yet offer different levels of control.

## How Does Iterable.forEach() Work?

Since Java 8, the **Iterable<T>** interface has had a default method:

~~~java
default void forEach(Consumer<? super T> action)
~~~

Consumer is a functional interface with an **accept(T value)** method that returns no result. The Client passes a lambda or method reference to describe the action to perform for each element:

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");

names.forEach(name -> System.out.println(name));
names.forEach(System.out::println);
~~~

The two forms above have the same meaning. A lambda is useful when a multi-statement processing block is needed; a method reference is suitable when simply invoking an existing method.

Iterable's default implementation can be understood as equivalent to:

~~~java
default void forEach(Consumer<? super T> action) {
    Objects.requireNonNull(action);
    for (T element : this) {
        action.accept(element);
    }
}
~~~

The for-each loop in the default implementation obtains an Iterator from the Iterable and invokes the callback for each element. Thus, the Client only needs to know that the data source is traversable and what action to apply; it does not need to manage a cursor itself.

A class implementing Iterable may override this default method. Therefore, when you need the exact behavior of a specific collection, check the contract documented by that class. Under the general contract, unless otherwise specified by the implementing class, actions are performed in the Iterable's traversal order if that order is defined.

## Consumer Callbacks and Passing Actions

The parameter type **Consumer<? super T>** allows the callback to accept T or a supertype of T. This helps reuse actions written for a more general type. Example:

~~~java
static void printAll(Iterable<String> source) {
    source.forEach(System.out::println);
}

static void reportAll(Iterable<String> source) {
    source.forEach(value -> {
        System.out.println("Processing: " + value);
        saveAuditRecord(value);
    });
}
~~~

Here, **printAll** passes only a method reference. **reportAll** passes a multi-statement lambda. Neither method has to manually call **iterator()**, **hasNext()**, or **next()**.

The callback receives neither the element index nor the Iterator object. If the position is needed, the Client must maintain an external counter or choose another API that provides that information. You should not assume the Consumer knows the current position in the collection.

## forEach Does Not Provide break and continue

With a regular loop, the Client can use **break** to end the traversal and **continue** to move to the next element:

~~~java
for (String name : names) {
    if (name.isBlank()) {
        continue;
    }
    if (name.equals("Binh")) {
        break;
    }
    process(name);
}
~~~

Inside a lambda passed to **forEach()**, break and continue statements cannot control the loop inside the forEach method. A **return** statement in the lambda only finishes the current callback invocation; the forEach method still continues with the next element:

~~~java
names.forEach(name -> {
    if (name.isBlank()) {
        return; // Only skips the rest of the callback for this name.
    }
    process(name);
});
~~~

The snippet above skips the remaining processing for blank elements, but does not stop the entire traversal. If the Client needs to stop upon meeting a condition, use a for-each loop or an explicit Iterator:

~~~java
for (String name : names) {
    if (name.equals("Binh")) {
        break;
    }
    process(name);
}
~~~

You could throw an exception to exit a callback, but using exceptions for normal control flow makes code hard to read and maintain. Choose a loop with break when early stopping is a natural part of the algorithm.

## When Direct Iterator Control Is Needed

If the Client needs to inspect and control traversal state, obtain an Iterator:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (shouldProcess(name)) {
        process(name);
    }
}
~~~

An explicit Iterator is appropriate when the Client needs to:

- Stop immediately upon finding an element matching a condition.
- Remove the just-returned element via **iterator.remove()**, if the Iterator supports removal.
- Consume the remainder of an already-started traversal from the current position.
- Combine multiple operations that depend on the current cursor position.

Example of removing blank elements during traversal:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isBlank()) {
        iterator.remove();
    }
}
~~~

The **remove()** method is an optional operation. If the Iterator does not support removal, calling it throws **UnsupportedOperationException**. For Iterators that support it, remove may only be called after a successful next and only once per returned element; calling it in an invalid state throws **IllegalStateException**. This is why an explicit Iterator is required when removal is tied to traversal state.

If you only want to remove elements satisfying a condition from a Collection, **removeIf(Predicate)** usually expresses the intent more clearly. However, modification behavior still depends on the collection's contract and the predicate should not arbitrarily mutate the structure being traversed.

## Distinguishing Iterable.forEach() and Iterator.forEachRemaining()

These two methods have similar names but apply to different objects and traversal states:

| Method | Called On | Where Does It Start? | When Is It Appropriate? |
| --- | --- | --- | --- |
| **Iterable.forEach(action)** | An Iterable source | Default implementation requests an Iterator from the source and traverses that pass. | Processing all elements of a source with a callback. |
| **Iterator.forEachRemaining(action)** | A specific Iterator | Continues from the current cursor until elements are exhausted. | Already traversed partway with an Iterator and want to process the remainder with a callback. |

For example, after reading the first element with an Iterator, **forEachRemaining()** only processes the remaining elements:

~~~java
Iterator<String> iterator = names.iterator();

if (iterator.hasNext()) {
    System.out.println("First: " + iterator.next());
}

iterator.forEachRemaining(System.out::println);
~~~

In this example, the first element is handled separately; the callback only receives the remaining elements. Calling **names.forEach(...)** instead would perform a traversal of the source per its implementation rather than continuing the existing Iterator's cursor.

## Exceptions and Modifying the Collection in a Callback

If a callback throws an exception, that exception propagates back to the Client and processing stops at the failing invocation. Subsequent elements are not processed in that call. The Consumer type declares no checked exceptions, so a callback cannot directly throw a checked exception without catching or wrapping it.

Example of catching an error right inside the callback:

~~~java
source.forEach(value -> {
    try {
        writeToFile(value);
    } catch (IOException exception) {
        throw new UncheckedIOException(exception);
    }
});
~~~

When **action** is null, Iterable.forEach() must report **NullPointerException**. When an action can fail, decide explicitly whether an error should halt the entire traversal or be recorded so other elements continue to be processed.

You should not arbitrarily add or remove structural elements of the collection directly inside the callback. With fail-fast collections, structural modification outside the Iterator can lead to **ConcurrentModificationException**. Concurrent collections may define a different traversal policy, such as weakly consistent; rely on the specific class's documentation rather than assuming all collections react the same way.

If removing elements during traversal is needed, use Iterator.remove() when supported or use removeIf() for a removal condition. If adding or making structural changes is needed, a safe approach is usually to record the changes and apply them after traversal completes, unless the collection documents another mechanism.

## Choosing a Traversal Approach by Requirement

| Client Need | Recommended Approach | Reason |
| --- | --- | --- |
| Invoke the same action for every element | **Iterable.forEach()** | Concise callback, no need to manage a cursor. |
| Simply print, log, or pass each element to a function | **Iterable.forEach()** with a method reference | Directly expresses the action applied to each value. |
| Skip elements or stop early with break/continue | **for-each loop** | Has familiar Java control flow. |
| Remove the just-traversed element | Explicit **Iterator** | Can call remove() per the Iterator's contract and state. |
| Continue processing from the current cursor | **Iterator.forEachRemaining()** | Does not create a new traversal; uses the remainder of the existing Iterator. |
| Remove by a simple condition on a Collection | **Collection.removeIf()** | Filtering and removal intent is clearly expressed via a Predicate. |

There is no single best style for every case. Use a callback when the algorithm truly is "do this with each element." Use a loop when control flow order, stopping points, or Iterator state are part of the algorithm.

## Combined Example

Suppose a Client receives a task list as an **Iterable<String>**. The Client can use three approaches for three different goals:

~~~java
static void printTasks(Iterable<String> tasks) {
    // Goal: process every element.
    tasks.forEach(System.out::println);
}

static boolean containsTask(
        Iterable<String> tasks, String expected) {
    // Goal: stop as soon as found.
    for (String task : tasks) {
        if (task.equals(expected)) {
            return true;
        }
    }
    return false;
}

static void removeCompletedTasks(List<String> tasks) {
    // Goal: remove elements by condition.
    Iterator<String> iterator = tasks.iterator();
    while (iterator.hasNext()) {
        String task = iterator.next();
        if (task.startsWith("DONE:")) {
            iterator.remove();
        }
    }
}
~~~

All three methods work sequentially with elements, yet have different requirements: printing every element suits a callback; searching requires a stopping point; removal requires manipulation rights on the Iterator. Choosing the right mechanism helps the Client express intent clearly and respect the collection's contract.

## Verifying Behavior and Edge Cases

When writing a Client using Iterable.forEach() or Iterator, verify:

| Case | What to Verify |
| --- | --- |
| Empty Iterable | Callback is never invoked; traversal finishes normally. |
| Single-element Iterable | Callback is invoked exactly once. |
| Ordered Iterable | Callback is invoked in the documented traversal order. |
| Callback calls return | Only the current callback invocation ends; subsequent elements are still processed. |
| Callback throws exception | Exception propagates to Client and processing stops there. |
| Null callback | Iterable.forEach() throws NullPointerException. |
| Partially read Iterator | forEachRemaining() only processes remaining elements. |
| Exhausted Iterator | next() throws NoSuchElementException; hasNext() returns false. |
| Removal via Iterator | Only removes after a successful next() and not twice in a row. |
| Structural modification in callback | Behavior follows the collection's contract; never assume it is always safe. |

An important check is not to confuse **return** inside a lambda with **break** in a loop. If business requirements state "stop when encountering the first element matching a condition," use a loop with an explicit stopping point or an appropriate search operation, rather than trying to turn a callback into a controlled loop.

## Selection Checklist

- Only need to perform an action for each element: use **Iterable.forEach()**.
- Need to write multiple statements per element: pass a block lambda.
- Need a concise method reference: use **System.out::println** or a suitable method.
- Need break or continue: use a for-each loop.
- Need to call remove() or control the cursor: use an explicit Iterator.
- Already have an Iterator mid-traversal and want to process the rest: use **forEachRemaining()**.
- Need conditional removal on a Collection: consider **removeIf()**.
- Need to handle collection modification during traversal: read the specific collection's contract and test that policy.

Iterable.forEach() makes per-element operations concise and readable. Iterator remains the foundational protocol when the Client needs to control traversal progress. Understanding callback limitations helps choose the right tool without losing control over traversal state.