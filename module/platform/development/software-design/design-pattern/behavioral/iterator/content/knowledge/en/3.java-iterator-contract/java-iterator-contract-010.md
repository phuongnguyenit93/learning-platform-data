# Exceptions in `forEachRemaining()` Actions and State Guarantee Limits

In Java, **Iterator<E>** provides two common ways to iterate sequentially: the client drives each step manually with **hasNext()** and **next()**, or hands the remaining elements to an action using **forEachRemaining()**. The second approach is more concise when processing the entire remainder, yet it also changes where control flow lives and how errors surface.

When using **forEachRemaining()**, three things must be clearly understood: exceptions from the action are relayed to the caller, side effects that already occurred are not automatically rolled back, and the general contract does not give a strong enough guarantee to recover the iterator's position after the action throws an error. This lesson analyzes that contract, how collections may react when modified during traversal, and how to test without depending on implementation details.

## 1. forEachRemaining() Processes the Remainder of the Traversal

The **forEachRemaining(Consumer<? super E> action)** method has existed since Java 8. It invokes the supplied action for each remaining element of the iterator until all elements are processed or the action throws an exception.

Which elements count as remaining depends on the iterator's current position at the time of the call. If the client called **next()** beforehand, the element just retrieved is not processed again:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
Iterator<String> iterator = names.iterator();

System.out.println(iterator.next()); // An
iterator.forEachRemaining(System.out::println);
// Binh
// Chi
~~~

If the iterator's traversal order is defined, actions execute in that order. **forEachRemaining()** is a sequential traversal operation; it does not turn the iterator into a parallel pipeline.

### Basic Execution Flow

The default implementation of **Iterator** behaves equivalently to the following loop:

~~~java
while (iterator.hasNext()) {
    action.accept(iterator.next());
}
~~~

In each iteration:

1. **hasNext()** checks whether an element remains.
2. **next()** retrieves the next element and updates the traversal state.
3. **action.accept(element)** processes that element.
4. The loop continues until elements are exhausted or a call throws an exception.

Some iterators may override **forEachRemaining()** to iterate directly over an array, buffer, or internal structure to reduce method-call overhead. Thus, the loop above describes the default implementation, not a promise that every iterator uses this exact internal instruction sequence.

~~~mermaid
flowchart TD
    A["Current iterator position"] --> B{"hasNext()?"}
    B -->|Yes| C["next(): retrieve element"]
    C --> D["action.accept(element)"]
    D -->|Completed| B
    D -->|Throws exception| E["Relay exception to caller"]
    B -->|No| F["Finish normally"]
~~~

## 2. Exceptions from the Action Are Relayed to the Caller

The **action** parameter has type **Consumer<? super E>**. The **accept()** method of **Consumer** declares no checked exceptions, so typical actions throw a **RuntimeException** when an error occurs.

If **action.accept(element)** throws an exception, **forEachRemaining()** relays that exception to the caller. Traversal stops at the first error; subsequent elements are not passed to the action during that call.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<Integer> values = new ArrayList<>(Arrays.asList(10, 20, 30, 40));
Iterator<Integer> iterator = values.iterator();

try {
    iterator.forEachRemaining(value -> {
        System.out.println("Processing " + value);
        if (value == 30) {
            throw new IllegalStateException("Cannot process 30");
        }
    });
} catch (IllegalStateException exception) {
    System.out.println("Stopped because: " + exception.getMessage());
}
~~~

In the example above, the action ran for the values before the failure point and for the failing value itself. Subsequent values are not processed after the exception escapes the call. The caller can catch the exception to log it, translate it into a higher-level error, or stop the workflow.

There is no automatic retry mechanism for the action. If retries are needed, the caller must explicitly design which elements may be retried, which operations are idempotent, and how completed results are recorded.

### 2.1. Exception Sources to Distinguish

| Source | Behavior to understand |
|---|---|
| **action** is null | The contract requires throwing **NullPointerException**. |
| **action.accept(element)** throws an exception | The exception is relayed to the caller; processing stops there. |
| **hasNext()** or **next()** throws an exception | The exception from the iterator propagates out; **forEachRemaining()** does not fix the data source. |
| Iterator detects structural modification | May throw **ConcurrentModificationException** if the implementation uses a fail-fast mechanism. |

Checking for a null action should occur even when the iterator is empty. The method's contract mandates **NullPointerException** for a null action; callers should not rely on whether the iterator has elements to determine whether this error appears.

### 2.2. Exceptions Do Not Mean Rollback

Suppose the action sends a request to a service, writes a line to a file, or updates an external object. If that action performs part of its work and then throws an exception, **forEachRemaining()** cannot automatically undo external effects.

Example:

~~~java
iterator.forEachRemaining(order -> {
    auditLog.write("Start " + order.getId());
    paymentService.charge(order);
});
~~~

If **charge()** fails after the audit log was written, the log line remains. If the payment service recorded the transaction but the client lost the connection before receiving the response, the caller must also handle the ambiguous outcome. This is a matter of idempotency, transactions, and business workflow design; the iterator does not provide transactions for the action.

Therefore:

- Do not assume prior actions will be run in reverse to undo changes.
- Do not assume the failing action produced no side effects.
- If processing requires atomicity, use transactions or compensation mechanisms at the business layer.
- If retries exist, design actions to be idempotent or persist completion state per element.

## 3. Iterator State After an Exception Is Not a Guaranteed Recovery Point

This is the most error-prone point when callers want to resume traversal after **forEachRemaining()** fails.

The default implementation calls **next()** before calling the action. Therefore, in the default implementation itself, the iterator has already advanced past the element passed to the action before the action runs. If the action throws an exception, the loop ends and the iterator has already executed that **next()** call.

However, an iterator class may override **forEachRemaining()** for optimization. It might keep a temporary cursor in a local variable, process multiple elements, and only update internal state after the loop completes. If the action throws an exception midway, that final cursor update might not have occurred yet. Another implementation might update state after every element.

The general contract of **Iterator.forEachRemaining()** specifies that the exception is relayed to the caller, but provides no universal recovery rule for the iterator's position after an exception. Consequently, portable code must not assume that:

- The iterator has definitely advanced past the element that caused the action to fail.
- The iterator definitely still stands before the element that caused the action to fail.
- Calling **next()** after an error will always return the next unprocessed element.
- Calling **forEachRemaining()** again will resume right at the boundary of completed work.
- Calling **remove()** after an error can accurately remove the failing element.

### 3.1. Why Not Infer Cursor Position from the Default Implementation?

The default implementation's pseudocode helps explain the call order of **next()** and **accept()**, but an implementation is allowed to provide an optimized traversal conforming to the contract. Callers should rely only on the public guarantees of the interface and the concrete class's documentation.

For instance, the following snippet might give the impression that the program will continue at the element after value 30:

~~~java
try {
    iterator.forEachRemaining(this::process);
} catch (RuntimeException exception) {
    // Can log or propagate the error up the call stack.
}

// Do not assume which element next() will return here.
~~~

If you need to know exactly which elements completed, record progress inside the action itself or an external coordinator. If you need to decide whether to resume or start a new traversal, design the data-source API to support checkpoints, snapshots, or explicit key-based queries. Do not use an unspecified internal iterator position as a durable checkpoint.

### 3.2. An Action Can Run Partially Before Failing

An action can mutate state and only fail afterward:

~~~java
import java.util.function.Consumer;

Consumer<Task> action = task -> {
    task.markStarted();
    validate(task);       // May throw an exception
    task.markCompleted();
};
~~~

If **validate()** throws an exception, **markStarted()** may have already taken effect while **markCompleted()** never ran. The business state of **Task** is then partial. Callers need to define an error state, compensating step, or appropriate recovery workflow. Do not conflate this business state with the iterator's cursor: they are two separate kinds of state.

## 4. Do Not Arbitrarily Modify the Collection Inside the Action

The **forEachRemaining()** contract specifies undefined behavior if the specified action modifies the collection in any way, unless the class overriding the method specifies its own concurrent modification policy. Modification includes adding or deleting elements directly from the collection while traversal is running.

Example to avoid:

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "", "Binh"));
Iterator<String> iterator = names.iterator();

iterator.forEachRemaining(name -> {
    if (name.isEmpty()) {
        names.remove(name); // Modifies collection inside action
    }
});
~~~

With fail-fast iterators like **ArrayList**'s iterator, structurally modifying the collection outside the iterator can lead to **ConcurrentModificationException**. However, fail-fast is a best-effort bug-detection mechanism, not a synchronization mechanism and not a guarantee that every improper modification will be detected.

### 4.1. Use an Iterator Loop When Controlled Removal Is Needed

If the goal is to both traverse and remove elements, use **next()** and **remove()** explicitly when the implementation supports them:

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "", "Binh"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isEmpty()) {
        iterator.remove();
    }
}
~~~

The iterator manages the deletion and updates traversal state according to its contract. **remove()** is only valid after a successful **next()** call and can only be called once for the just-returned element. If the iterator does not support removal, the method throws **UnsupportedOperationException**.

If you only need to filter a collection, consider **Collection.removeIf(predicate)** when the collection supports that operation. Read the contracts of the collection and predicate; do not mutate the collection nested inside the predicate.

### 4.2. Concurrent Traversal Requires the Collection's Contract

**forEachRemaining()** cannot be used to make a collection or iterator thread-safe. Sharing a stateful iterator across multiple threads can leave element consumption uncoordinated. Even giving each thread its own iterator is not enough if threads mutate the collection concurrently without proper synchronization.

Concurrent collections may provide weakly consistent or snapshot iterators, depending on the class. For instance, **CopyOnWriteArrayList**'s iterator traverses a snapshot taken when the iterator was created; subsequent changes do not appear in this traversal's snapshot. That behavior comes from the specific collection's contract, not from **forEachRemaining()**.

When an action may run for a long time or call external services, be especially careful with concurrent data changes. Choose an explicit policy such as locking, snapshots, concurrent collections, or key-based pagination. Do not rely on whether the iterator throws **ConcurrentModificationException** to protect consistency.

## 5. Choosing forEachRemaining() or an Explicit Loop?

| Situation | Appropriate choice |
|---|---|
| Processing all remaining elements with the same action, no cursor intervention needed | Use **forEachRemaining()**. |
| Wanting to stop based on a client-decided condition | Use a **while (hasNext())** loop and **break**. |
| Needing to delete the current element during traversal | Use **next()** and **remove()** explicitly if supported. |
| Needing per-element progress tracking | Use an explicit loop and store progress in a component with a clear contract. |
| Action may throw exceptions and exact retry is needed | Design a separate retry/checkpoint mechanism; do not infer position from the iterator after an error. |
| Source has a snapshot or weakly consistent policy | Rely on the specific implementation's documentation. |

An explicit loop lets the caller decide when to retrieve elements, record results, and handle errors per element. **forEachRemaining()** fits when processing the remainder is a seamless operation and the caller does not need step-by-step control.

If the action may throw an error but the caller wants to continue with subsequent elements, the error can be caught inside the action. This changes the semantics: the exception no longer escapes **forEachRemaining()**, so the method keeps traversing:

~~~java
List<RuntimeException> failures = new ArrayList<>();

iterator.forEachRemaining(value -> {
    try {
        process(value);
    } catch (RuntimeException exception) {
        failures.add(exception);
    }
});

if (!failures.isEmpty()) {
    reportFailures(failures);
}
~~~

Only use this approach if business rules allow skipping a failing element and continuing. If an error makes subsequent elements unsafe to process, let the exception escape and stop traversal. Also consider memory if the number of errors could be large; you can record them in batches or use a bounded error aggregator.

## 6. Testing Exceptions and State Limits

Testing **forEachRemaining()** should verify guarantees belonging to the public contract. In particular, do not write assertions about iterator position after an exception unless the specific class publishes that guarantee.

### 6.1. Testing Remainder and Order

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ForEachRemainingTest {
    @Test
    void processesOnlyRemainingElementsInIterationOrder() {
        List<Integer> values = Arrays.asList(1, 2, 3, 4);
        Iterator<Integer> iterator = values.iterator();
        List<Integer> processed = new ArrayList<>();

        assertEquals(Integer.valueOf(1), iterator.next());
        iterator.forEachRemaining(processed::add);

        assertEquals(Arrays.asList(2, 3, 4), processed);
        assertFalse(iterator.hasNext());
    }
}
~~~

### 6.2. Testing That Exceptions Propagate and Stop Further Actions

Place this test method in the same **ForEachRemainingTest** class from the previous section; it uses the imports already declared there.

~~~java
@Test
void relaysActionExceptionAndStopsFurtherActions() {
    Iterator<Integer> iterator = Arrays.asList(1, 2, 3, 4).iterator();
    List<Integer> processed = new ArrayList<>();

    IllegalStateException thrown = assertThrows(
            IllegalStateException.class,
            () -> iterator.forEachRemaining(value -> {
                processed.add(value);
                if (value == 2) {
                    throw new IllegalStateException("stop at two");
                }
            }));

    assertEquals("stop at two", thrown.getMessage());
    assertEquals(Arrays.asList(1, 2), processed);
    // Do not assert which element next() returns after an error:
    // the general contract does not guarantee that recovery position.
}
~~~

### 6.3. Testing a Null Action

Place this method in the same **ForEachRemainingTest** class. Uses **Collections.emptyList()** for Java 8 compatibility.

~~~java
@Test
void rejectsNullActionEvenWhenIteratorIsEmpty() {
    Iterator<Integer> iterator = java.util.Collections.<Integer>emptyList().iterator();

    assertThrows(NullPointerException.class,
            () -> iterator.forEachRemaining(null));
}
~~~

### 6.4. What Not to Hardcode in Tests

- Do not assume every implementation updates its cursor at the exact same moment when an action throws an error.
- Do not require **ConcurrentModificationException** to appear in every collection modification scenario.
- Do not use an **ArrayList** test to deduce the behavior of all custom iterators or concurrent collections.
- Do not assume side effects of the action are rolled back on exception.
- Do not assert order if the iterator does not publish an iteration order.

If a product depends on the post-error behavior of a specific iterator, check the official documentation of that class and write separate tests for the chosen implementation. Such a test verifies a specific implementation commitment, not a universal rule for all **Iterator<E>**.

## 7. Practical Guidelines

When using **forEachRemaining()**, determine upfront:

1. Which exceptions can the action throw and where will the caller handle them?
2. Which side effects might have already occurred before the error was thrown?
3. Do business rules permit skipping a failing element and continuing?
4. Does the action modify the collection or call code that might modify the collection?
5. If resuming after an error is needed, where is progress stored and what recovery contract exists?
6. Does the collection in use have a fail-fast, snapshot, or weakly consistent policy?

**forEachRemaining()** helps cleanly process the remainder of a traversal. It guarantees the action is called for elements per the traversal contract until completion or an exception occurs; exceptions from the action are relayed to the caller. It does not provide rollback for side effects, transactions for the collection, or a universal checkpoint for restoring the cursor after an error. Keeping clear boundaries between the iterator contract, collection policy, and business state will make error handling predictable and testable.
