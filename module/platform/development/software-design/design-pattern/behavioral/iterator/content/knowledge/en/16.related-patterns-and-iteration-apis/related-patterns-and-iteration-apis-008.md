# PrimitiveIterator and the Boxing Cost of Primitive Elements

In the Iterator pattern, consuming code only needs to know how to ask whether elements remain and retrieve the next element. The underlying storage can be an array, a list, a tree, or a computed data source. Java provides `Iterator<E>` for most types, but this generic interface operates on reference types. When traversing primitive numeric data such as `int`, `long`, or `double`, going through wrappers like `Integer`, `Long`, or `Double` can introduce extra boxing and unboxing operations.

`PrimitiveIterator` is an Iterator variant for the three primitive types specially supported by Java Streams: `int`, `long`, and `double`. It preserves Iterator's core idea of encapsulating traversal while providing methods that return primitive values to avoid boxing along the traversal path. This option is useful when datasets are large or loops sit on hot paths, though it only helps if both the data source and the API call path preserve primitive types.

## Why can generic Iterator cause boxing?

Java does not allow primitive types as generic type arguments. Thus, `Iterator<int>` is invalid; the corresponding type is typically `Iterator<Integer>`:

```java
Iterator<Integer> iterator = numbers.iterator();
while (iterator.hasNext()) {
    int value = iterator.next();
    process(value);
}
```

`next()` returns an `Integer`. When assigning the result to an `int` variable, Java performs unboxing to extract the primitive value. Earlier, if an `int` value was inserted into a generic structure such as `List<Integer>`, Java performed boxing to create or obtain an `Integer` wrapper. Because the compiler handles boxing and unboxing automatically, source code may look as if it works purely with `int` even though the API is actually passing wrapper objects.

Two scenarios should be distinguished:

- With `List<Integer>`, elements are already stored as `Integer` references. `Iterator.next()` generally just returns the existing reference; unboxing occurs when the program needs an `int`. The boxing cost typically happened when the primitive values were added to the list.
- With a primitive data source such as `int[]`, converting it to `Stream<Integer>` via `boxed()` wraps each element at that API boundary. Traversing further with `Iterator<Integer>` can then carry boxing and unboxing overhead.

Boxing does not guarantee a brand-new object allocation every time. Java caches wrappers for certain values, and the JIT can optimize away some allocations in suitable contexts. Nevertheless, code must still follow reference-type semantics; do not rely on caching or JVM optimizations when designing high-volume data processing paths.

## PrimitiveIterator in Java

`java.util.PrimitiveIterator<T, T_CONS>` extends `Iterator<T>`. Its specialized sub-interfaces are:

| Interface | Primitive retrieval method | Specialized callback type |
|---|---|---|
| `PrimitiveIterator.OfInt` | `nextInt()` | `IntConsumer` |
| `PrimitiveIterator.OfLong` | `nextLong()` | `LongConsumer` |
| `PrimitiveIterator.OfDouble` | `nextDouble()` | `DoubleConsumer` |

Each sub-interface is still an `Iterator` of the corresponding wrapper: `OfInt` is also an `Iterator<Integer>`, `OfLong` is an `Iterator<Long>`, and `OfDouble` is an `Iterator<Double>`. They add methods returning primitive values. For example, `OfInt.nextInt()` returns `int`; the inherited `next()` method can be used when an `Integer` is needed, but calling it forces the primitive value to be boxed into a wrapper.

Therefore, declaring a variable of type `PrimitiveIterator.OfInt` alone does not guarantee an unboxed traversal path. Call `nextInt()` instead of `next()` if the goal is to keep data as `int`.

### Implementing an iterator for an int array

The example below wraps an `int` array and keeps the current position inside the iterator. Consuming code does not need to know that data is stored in an array or how the index is managed:

```java
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.PrimitiveIterator;

static PrimitiveIterator.OfInt iteratorOf(int[] values) {
    Objects.requireNonNull(values, "values");

    return new PrimitiveIterator.OfInt() {
        private int index;

        @Override
        public boolean hasNext() {
            return index < values.length;
        }

        @Override
        public int nextInt() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            return values[index++];
        }
    };
}
```

Consuming it keeps values in `int` throughout the loop:

```java
int[] scores = {12, 18, 25, 31};
PrimitiveIterator.OfInt iterator = iteratorOf(scores);

while (iterator.hasNext()) {
    int score = iterator.nextInt();
    System.out.println(score * 2);
}
```

The iterator stores only a reference to the array and an index, without building a wrapper list of elements. This example does not copy the array: if other code modifies an element before the iterator reaches that position, the iterator will observe the new value. If the application requires traversing a stable snapshot of data, the factory can copy the array before creating the iterator; that decision belongs to the data source's contract.

`nextInt()` must throw `NoSuchElementException` when the iterator is exhausted, matching `Iterator.next()`. `hasNext()` only inspects state and does not consume elements. Not supporting removal is valid; by default `Iterator.remove()` throws `UnsupportedOperationException`. If an iterator supports removal, it must clearly define the effect on the source and traversal state.

## Obtaining primitive iterators from Java Streams

Java provides `IntStream`, `LongStream`, and `DoubleStream` for processing primitive data. Each stream's `iterator()` method returns its corresponding specialized iterator interface:

```java
import java.util.Arrays;
import java.util.PrimitiveIterator;

int[] values = {4, 7, 10};
PrimitiveIterator.OfInt iterator = Arrays.stream(values).iterator();

while (iterator.hasNext()) {
    int value = iterator.nextInt();
    System.out.println(value + 1);
}
```

`Arrays.stream(int[])` creates an `IntStream`, so the resulting iterator is `PrimitiveIterator.OfInt`. This traversal path does not need to convert each element into an `Integer`. Similarly, `Arrays.stream(longArray).iterator()` returns `OfLong`, and a stream from `double[]` returns `OfDouble`.

If the task only needs filtering, transforming, or aggregating data, you can stay inside the primitive pipeline without manually extracting an iterator:

```java
int total = Arrays.stream(values)
        .filter(value -> value > 5)
        .map(value -> value * 2)
        .sum();
```

`IntStream` operations use specialized functional types such as `IntPredicate`, `IntUnaryOperator`, and `IntConsumer`. When converting to a generic API is needed, `boxed()` produces a `Stream<Integer>`:

```java
Iterator<Integer> boxedIterator = Arrays.stream(values)
        .boxed()
        .iterator();
```

This is the boundary shifting from a primitive stream to a wrapper stream. Defer `boxed()` until an API taking `Integer` objects is truly needed, such as integrating with a generic library.

### Note on Iterable and for-each loops

`Iterable<Integer>.iterator()` has return type `Iterator<Integer>`. An implementing method can still return `PrimitiveIterator.OfInt` because `OfInt` is a subtype of `Iterator<Integer>`, but a for-each loop over `Iterable<Integer>` compiles against `Iterator.next()`. Consequently, values still pass through `Integer` and are then unboxed when assigned to an `int` variable:

```java
Iterable<Integer> iterable = () -> iteratorOf(values);

for (int value : iterable) {
    process(value); // next() returns Integer, then unboxes to int
}
```

If an unboxed primitive traversal path is needed, expose `PrimitiveIterator.OfInt` or `IntStream` publicly and call `nextInt()` or specialized operations directly. Returning `Iterable<Integer>` is convenient for compatibility with generic APIs, but it cannot express a for-each loop that fetches elements via `nextInt()`.

## Choosing an API matching the traversal contract

| API | Traversal direction and element type | When to use |
|---|---|---|
| `Iterator<E>` | Sequential, reference-type elements | Generic structures like `List<E>` or APIs needing broad compatibility |
| `ListIterator<E>` | Bidirectional on lists, reference-type elements | Need `previous()`, indices, or updating a list during traversal |
| `PrimitiveIterator.OfInt` / `OfLong` / `OfDouble` | Sequential, directly yields primitive values | Traversing primitive sources without boxing each element |
| `IntStream` / `LongStream` / `DoubleStream` | Primitive-typed processing pipeline | Need filtering, mapping, aggregation, or parallel pipeline processing |
| `Spliterator.OfInt` and variants | Can split a source into parts for traversal | Need a splittable traversal model, typically used with Streams |

Java does not provide a `PrimitiveListIterator` equivalent for bidirectional lists. `ListIterator<E>` still operates on reference types. If an application needs bidirectional traversal over a primitive array, you can design a custom interface with methods like `hasPrevious()` and `previousInt()`, while clearly specifying behavior when the source changes. Do not pick `PrimitiveIterator` just because its name contains "Primitive"; choose based on traversal direction and the contract callers need.

Nor does a `List<Integer>` source automatically become primitive storage when traversed via `PrimitiveIterator.OfInt`. If you write an adapter over such a list, the adapter must read `Integer` and unbox to `int`; it can avoid boxing on output, but wrappers still exist in the storage structure. To eliminate wrapper storage overhead, change the data representation itself, such as using `int[]` or a specialized primitive structure.

## Evaluating cost and performance

The main benefit of a primitive iterator is keeping values in primitive form across the traversal boundary. This can reduce boxing operations, temporary wrapper objects, heap memory pressure, and garbage collection work. However, an iterator is still an object; callbacks, pipelines, source access, and other operations still carry costs. `PrimitiveIterator` does not promise every program will run faster.

Actual impact depends on data size, how the source is constructed, iteration count, JIT behavior, and the work performed inside the loop. With small datasets or heavy per-element work, boxing differences may be negligible. On a large, tight numeric processing path, keeping data primitive can make a clearer difference.

When confirming a benefit is needed, benchmark two implementations performing the same task over the same data. Use JMH with appropriate warm-up, measurement iterations, and forks; return or consume results so computations are not eliminated. Allocation profilers such as `-prof gc` can be used to observe allocation rates and GC activity. Avoid drawing conclusions from a single timing run with `System.nanoTime()`, as results are easily skewed by JIT, JVM state, and system noise.

## Testing edge cases

When implementing a custom `PrimitiveIterator`, test at least the following cases:

1. **Empty source:** `hasNext()` returns `false` immediately; calling `nextInt()` must throw `NoSuchElementException`.
2. **Single element and multiple elements:** each value is returned exactly once in order; after the last element, `hasNext()` returns `false`.
3. **Repeated `hasNext()` calls:** multiple consecutive checks do not drop or skip elements.
4. **Draining with `forEachRemaining`:** the callback receives the exact remaining values and the iterator is exhausted afterward.
5. **Invalid source:** the factory handles `null` according to its published contract; the example above proactively throws `NullPointerException` via `Objects.requireNonNull`.
6. **Source modifications:** verify whether the iterator observes changes or uses a copy, matching the contract chosen by the implementation.

`PrimitiveIterator.OfInt` has a `forEachRemaining(IntConsumer)` overload. To make clear that the callback accepts `int`, you can write a lambda with an explicit primitive parameter type:

```java
PrimitiveIterator.OfInt iterator = iteratorOf(values);
iterator.forEachRemaining((int value) -> process(value));
```

If the iterator is widened to `Iterator<Integer>` or the `Consumer<Integer>` overload is selected, the call path will operate on wrappers. When verifying performance goals, inspect the iterator type and the method actually invoked rather than looking solely at a local variable type in one snippet.

## Conclusion

`PrimitiveIterator` extends the Iterator pattern for `int`, `long`, and `double` data: callers still traverse sequentially through a stable contract, while implementations keep primitive representation in `nextInt()`, `nextLong()`, or `nextDouble()`. To avoid boxing meaningfully, keep primitive types from source to processing site, avoid calling `next()` or converting early to `Stream<Integer>`, and measure performance on realistic workloads. When a generic API is needed, `Iterator<E>` and `Iterable<E>` remain the right fit; when primitive data is needed, use specialized iterators or streams to clarify both the contract and the cost of the processing path.
