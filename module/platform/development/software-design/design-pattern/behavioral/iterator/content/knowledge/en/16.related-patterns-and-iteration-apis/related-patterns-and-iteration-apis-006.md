# Iterator and Stream: Cursor Control vs. Processing Pipeline

Both Iterator and Stream let a program work with elements in sequence, but they place control in two different places. With Iterator, calling code actively asks for the next element and decides when to stop. With Stream, code describes a pipeline of operations to apply; the library coordinates pulling elements from the source and passing them through those operations.

Distinguishing these two approaches helps you pick the right API: use Iterator when you need step-by-step traversal control or want to update elements during traversal; use Stream when you want to clearly express filtering, transformation, aggregation, or searching over data.

## Objectives

After this lesson, the learner can:

- Explain the difference between external iteration with Iterator and internal iteration with Stream.
- Describe the lifecycle of a Stream pipeline, including the data source, intermediate operations, and terminal operation.
- Choose Iterator, ListIterator, or Stream based on requirements for control, transformation, and aggregation.
- Identify risks when modifying a collection during traversal, using parallel Streams, or reusing a Stream.
- Bridge the two APIs when converting from Iterable to Stream or from Stream to Iterator.

## 1. Two traversal control models

### Iterator: calling code controls the cursor

An Iterator is an object representing the current position in a traversal. Calling code requests the next element via next(), checks whether elements remain via hasNext(), and decides what to do and whether to continue or stop.

This is external iteration: the loop resides in application code, and application code controls the traversal pace.

~~~java
List<String> names = Arrays.asList("An", "Bình", "Chi");
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

Iterator does not expose whether the collection stores elements in an array, linked list, or another structure. Callers interact only with the traversal contract. Cursor state belongs to the iterator, so two iterators obtained from the same collection can traverse independently.

A basic Iterator only moves forward. With ListIterator, callers can also move backward, inspect relative indices, and perform certain updates at the traversal position. Those update operations exist only on ListIterator and depend on the list's contract.

### Stream: calling code describes a processing pipeline

A Stream is a flow of elements passed through a pipeline. Callers declare intermediate operations such as filter(), map(), or sorted(), then end the pipeline with a terminal operation such as collect(), count(), reduce(), or findFirst().

This is internal iteration: the library coordinates pulling elements and invoking operations. Application code focuses on describing the desired result.

~~~java
List<String> names = Arrays.asList("An", "Bình", "Chi");

List<String> result = names.stream()
        .filter(name -> name.length() >= 3)
        .map(String::toUpperCase)
        .collect(Collectors.toList());

System.out.println(result);
~~~

The pipeline above expresses two steps: keep only names at least three characters long, then convert them to uppercase. Code does not call next() per element itself. Stream orchestrates traversal when a terminal operation is invoked.

A Stream is not a new collection and usually does not store intermediate results up front. It describes how elements are drawn from a source and processed. To retain results for reuse, collect them into a collection or suitable structure.

## 2. Lifecycle of a Stream pipeline

A pipeline typically has three parts:

1. **Data source:** a collection, array, source created via the Stream API, or a sequentially readable source.
2. **Intermediate operations:** filter(), map(), distinct(), limit(), and similar operations. They build a chained pipeline and are typically executed lazily.
3. **Terminal operation:** forEach(), collect(), count(), reduce(), findFirst(), or iterator(). This triggers pipeline traversal and consumes the Stream.

~~~java
List<Integer> numbers = Arrays.asList(2, 5, 8, 11, 14);

long count = numbers.stream()             // Source
        .filter(number -> number % 2 == 0) // Intermediate
        .map(number -> number * 10)        // Intermediate
        .count();                          // Terminal

System.out.println(count); // 3
~~~

Intermediate operations typically do not traverse data when called. In the example, filter() and map() describe the work; count() triggers the pipeline. At execution time, Stream can fuse steps to process each element through multiple operations in sequence instead of creating temporary collections after each step.

A Stream can be consumed only once. After a terminal operation, no further operations may be invoked on the same Stream. To run the same logic again over a collection, create a new Stream from the source:

~~~java
List<String> names = Arrays.asList("An", "Bình", "Chi");

long total = names.stream().count();
long longNames = names.stream()
        .filter(name -> name.length() > 2)
        .count();
~~~

Here, each call to stream() creates a new Stream. Calling count() the first time does not make the names collection untraversable; only the Stream created for that call has been consumed.

## 3. Comparing Iterator and Stream

| Aspect | Iterator | Stream |
|---|---|---|
| Traversal style | External; caller requests each element | Internal; library coordinates traversal |
| State | Explicit cursor and traversal state | Pipeline describes operations; no cursor exposed to caller |
| Step-by-step control | Can inspect, process, and decide whether to call next() again | Typically describes operations over the whole pipeline; no direct per-step control |
| Data transformation | Caller writes logic inside the loop | Provides operations such as filter(), map(), flatMap() |
| Collection updates | Iterator.remove() may support removing the last returned element; ListIterator adds update operations | Provides no source-mutation operations through the pipeline; avoid mutating the source while a pipeline is running |
| Execution | Occurs when caller requests next() or forEachRemaining() | Intermediate operations are usually lazy; terminal operation triggers the pipeline |
| Early stopping | Use break or stop calling next() | Use short-circuiting operations such as findFirst(), anyMatch(), or limit() |
| Parallel traversal | Caller must organize work splitting and synchronization manually | Can execute the pipeline in parallel if source and operations are suitable |
| Reuse | Create a new iterator to start a new traversal | A terminated Stream cannot be reused; create a new Stream from the source |

The two APIs address different needs. Iterator fits when an algorithm must react to each element and change decisions based on current state. Stream fits when processing can be expressed as a sequence of data transformations or queries.

## 4. When cursor control is needed: Iterator and ListIterator

### Safe element removal via Iterator

If you need to remove elements during traversal, use the Iterator's own remove() method when that iterator supports it:

~~~java
List<String> names = new ArrayList<>(
        Arrays.asList("An", "  ", "Bình", "", "Chi"));

Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.trim().isEmpty()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Bình, Chi]
~~~

remove() deletes the element returned by the most recent next() call. Each returned element can be removed only once before the next next() call. If the iterator does not support removal, calling remove() throws UnsupportedOperationException. Therefore, do not assume every Iterator allows modification.

Do not replace this with calling names.remove(name) inside an iterator loop. That modifies the collection structure externally to the iterator; for many common collections, the iterator may detect the change and throw ConcurrentModificationException.

### Bidirectional traversal and updates with ListIterator

ListIterator is designed for List. In addition to next() and hasNext(), it has previous() and hasPrevious() for backward traversal. It also provides nextIndex(), previousIndex(), add(), and set().

~~~java
List<String> names = new ArrayList<>(
        Arrays.asList("An", "Bình", "Chi"));

ListIterator<String> cursor = names.listIterator(names.size());
while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
~~~

ListIterator starts at the end of the list in the example, so previous() returns Chi, Bình, and then An. add() inserts at the cursor position; set() replaces the element last returned by next() or previous(). Both set() and remove() require a preceding matching next() or previous() call and cannot be called repeatedly without moving the cursor.

If the requirement is simply reading, filtering, or transforming data, using ListIterator often introduces state the algorithm does not need. Choose the simplest API that satisfies the requirement.

## 5. When expressing processing pipelines: Stream

### Filtering, transforming, and collecting

~~~java
List<String> names = Arrays.asList(
        "An", "Bình", "Chi", "Dũng", "Hà");

List<String> labels = names.stream()
        .filter(name -> name.length() >= 3)
        .map(name -> "Hello " + name)
        .collect(Collectors.toList());
~~~

Each intermediate operation has a clear responsibility: filter() decides whether an element proceeds; map() converts an element to another value. collect() gathers processed values into a collection. This style works well when transformation steps can be decomposed into small, low-side-effect operations.

### Stopping early once a result is found

~~~java
Optional<String> firstLongName = names.stream()
        .filter(name -> name.length() >= 4)
        .findFirst();

firstLongName.ifPresent(System.out::println);
~~~

findFirst() is a short-circuiting operation: once the first element in the encounter order of an ordered source is found, Stream can stop without processing the rest of the source. Operations such as anyMatch(), allMatch(), noneMatch(), and limit() can also bound the amount of work performed.

Iterator can also stop early, though calling code must write the stop condition itself:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.length() >= 4) {
        System.out.println(name);
        break;
    }
}
~~~

Both snippets can achieve the same goal. Stream expresses the search predicate; Iterator makes explicit when calling code pulls each element and exits the loop.

## 6. Modifying collections and concurrent traversal

### Iterators are not automatically thread-safe

Iterators of common collections like ArrayList are not inherently safe when multiple threads read and write concurrently. Many common collection iterators have a fail-fast mechanism: if the collection structure changes outside the iterator during traversal, the next operation may throw ConcurrentModificationException.

Fail-fast is only a best-effort bug-detection mechanism, not a synchronization guarantee and not a way to verify thread safety. Never rely on the exception reliably occurring to protect data. When updates are needed during the same traversal, use an operation supported by the iterator. When multiple threads access the collection, choose a concurrent data structure or synchronize over the appropriate scope of operations.

Some concurrent collections have iterators with different contracts. For instance, ConcurrentHashMap's iterator is typically weakly consistent: it may observe some changes occurring after iterator creation without throwing ConcurrentModificationException. CopyOnWriteArrayList provides traversal based on a snapshot at iterator creation time; subsequent updates do not appear in the current traversal. Read the contract of the specific collection rather than inferring behavior from the name Iterator.

### Stream requires a non-interfering source during processing

Stream operations should be non-interfering with the data source and typically stateless across invocations. Avoid modifying the source collection inside filter(), map(), or another pipeline operation:

~~~java
// Avoid: modifying the source collection itself while Stream is traversing.
List<Integer> numbers = new ArrayList<>(Arrays.asList(1, 2, 3));

numbers.stream().forEach(number -> {
    if (number % 2 == 0) {
        numbers.remove(number);
    }
});
~~~

The snippet above violates non-interference and may cause unexpected behavior or ConcurrentModificationException. If the goal is to filter into a new list, use filter() then collect(). If the goal is in-place removal, use Iterator.remove() or removeIf() when supported by the collection and appropriate for the condition.

~~~java
List<Integer> numbers = new ArrayList<>(Arrays.asList(1, 2, 3, 4));
numbers.removeIf(number -> number % 2 == 0);
~~~

### Being cautious with parallel Streams

A Stream can switch to parallel execution with parallelStream() or parallel(). The library may then split the source into multiple parts and process them across multiple threads. This is useful when the source splits well and each element requires enough computation, though it does not guarantee the program will run faster.

In a parallel pipeline:

- Do not update a shared variable or collection from multiple operations without safe coordination.
- Do not assume execution order matches source element order. When output order must be preserved for the final operation, consider forEachOrdered() or a collector with an appropriate ordering contract.
- Account for the overhead of splitting the source, thread coordination, and merging results. For small workloads, sequential execution is simpler and often more efficient.

~~~java
int totalLength = names.parallelStream()
        .mapToInt(String::length)
        .sum();
~~~

This example uses a built-in reduction instead of accumulating into an external variable. Built-in aggregations like sum(), count(), and reduce() are much easier to compose safely than mutating shared state inside forEach().

## 7. Bridging Iterator and Stream

The two APIs can convert into each other in certain cases.

### From Iterable to Stream

Iterable provides spliterator(), and StreamSupport can create a Stream from that Spliterator:

~~~java
Iterable<String> source = Arrays.asList("An", "Bình", "Chi");

Stream<String> stream =
        StreamSupport.stream(source.spliterator(), false);

List<String> result = stream
        .filter(name -> name.length() >= 3)
        .collect(Collectors.toList());
~~~

The false argument requests a sequential Stream; pass true to request a parallel Stream. Spliterator describes how to traverse and, if possible, how to split the source into parts. This is a key mechanism allowing Stream to process data sources and support parallel execution.

### From Stream to Iterator

When integrating with a library or algorithm that accepts an Iterator, you can obtain iterator() from a Stream:

~~~java
Iterator<String> iterator = names.stream()
        .filter(name -> name.length() >= 3)
        .iterator();

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

Calling iterator() terminates pipeline construction and returns an iterator to consume the elements. The original Stream is considered consumed; do not subsequently call collect(), count(), or another terminal operation on the same Stream.

Convert only when an API boundary actually requires it. If the entire logic is already a pipeline, keeping it in Stream is usually easier to read. If the algorithm needs cursor control, keeping it as an Iterator is usually more direct.

## 8. Edge cases to check

| Case | With Iterator | With Stream |
|---|---|---|
| Empty source | hasNext() returns false; calling next() is still an error and throws NoSuchElementException | Operations like count() return 0; findFirst() returns an empty Optional |
| Stopping before end of source | Stop calling next() or break out of the loop | Use findFirst(), anyMatch(), limit(), or an appropriate short-circuiting operation |
| Second consumption | Create a new iterator from the source to traverse again | Create a new Stream; a Stream after a terminal operation cannot be reused |
| Removing during traversal | Use remove() only if the iterator supports it and follow call ordering | Do not mutate the source inside the pipeline; consider filter() for a new result or removeIf() for deletion |
| Source modified elsewhere | Behavior depends on collection contract; fail-fast iterators may throw an exception | Avoid interfering with the source while the pipeline runs; behavior depends on source and modification |
| Large or infinite source | Can pull elements one by one and decide when to stop | Use short-circuiting operations such as limit() or findFirst() to bound processing |

Rules to remember:

- Always check hasNext() before calling next() in a normal loop. If no elements remain, next() throws NoSuchElementException.
- Never call Iterator.remove() before next(), or call remove() twice in a row without an intervening next().
- Never reuse a Stream after a terminal operation, even if that operation only counted or searched.
- Do not assume every source is ordered. findFirst() operates according to encounter order when the source has one; findAny() permits picking any element and can fit parallel processing better.
- For Streams backed by resources such as files, close the resource per the API contract, typically using try-with-resources. For example, Files.lines() returns a Stream bound to a file resource.

## 9. Choosing an API by requirement

| Requirement | Suitable choice | Reason |
|---|---|---|
| Step through elements and decide immediately whether to continue | Iterator | Caller directly controls the cursor and stop condition |
| Remove the current element during traversal | Iterator | remove() has a clear contract for the last returned element, if supported |
| Traverse a List bidirectionally or insert/replace at the cursor | ListIterator | Provides forward, backward, and update operations for List |
| Filter, map, group, or aggregate data | Stream | Pipeline directly expresses the operations |
| Find an element matching a condition and stop early | Stream or Iterator | Stream provides findFirst()/anyMatch(); Iterator allows explicit break |
| Integrate with an API that only accepts Iterator | Iterator | Directly satisfies the input contract |
| Process a splittable source in parallel with suitable aggregations | Stream | Spliterator and Stream API coordinate source splitting |

A practical decision flow:

1. If the algorithm needs to know and control the current position, start with Iterator.
2. If the goal is to express data transformation or querying, start with Stream.
3. If the collection must be modified during traversal, check the update contract of Iterator, ListIterator, or the collection before choosing.
4. If considering parallel execution, first ensure operations do not interfere with the source and do not rely on unsynchronized shared state.

Do not choose Stream merely for shorter code, nor use Iterator for a pipeline of several straightforward transformations. Prefer the API that clarifies intent and upholds the data source's contract.

## 10. Self-check exercises

1. Given a list of integers, use Iterator to print positive numbers and stop immediately upon encountering 0. Explain whether 0 is printed.
2. Rewrite the task of filtering positive numbers and squaring each number using Stream. Identify intermediate operations and the terminal operation.
3. Create a list of strings including empty strings. Remove empty strings with Iterator.remove(), then explain why calling list.remove() directly inside an iterator loop can fail.
4. After calling count() on a Stream, try calling findFirst() on it. Explain why that Stream cannot be reused and how to fix it.
5. Compare ArrayList's Iterator with CopyOnWriteArrayList's iterator when the collection is modified after traversal begins. Look up each collection's contract and state the effect on observable results.

## Conclusion

Iterator represents a cursor-based traversal controlled by calling code. Stream represents a processing pipeline orchestrated by the library. Both APIs can read the same data source, yet they differ in control, mutability, lifecycle, and execution model. Choosing the right model makes algorithms clearer while preventing bugs caused by modifying collections during traversal or misusing Streams.
