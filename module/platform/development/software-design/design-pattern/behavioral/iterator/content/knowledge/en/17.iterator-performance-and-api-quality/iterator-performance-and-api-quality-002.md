# Evaluating Total Cost When `hasNext()` Performs Filtering or Prefetching

When implementing a custom `Iterator`, we usually expect `hasNext()` to merely check whether more elements remain, while `next()` does the work of retrieving the element. That expectation holds for many simple iterators, but no longer holds when an iterator must filter data or prefetch the next element. A single call to `hasNext()` may then have to read multiple source elements, run an expensive predicate, or wait for data from an external source.

To evaluate the API accurately, we must account for the cost of the entire traversal pass and observe latency per operation. This lesson focuses on `Iterator` in Java, how a filtering iterator maintains lookahead state, and the implications for `Iterable`, `ListIterator`, collection mutation, and testing.

## 1. Identifying the Work the Iterator Must Perform

Suppose a source iterator has `N` elements. A wrapping iterator only returns elements matching a condition, so the output contains `M` elements, where `0 <= M <= N`.

To find a matching element, the iterator may have to:

1. Call `hasNext()` on the source iterator to see whether data remains.
2. Call `next()` on the source to fetch a candidate.
3. Run the predicate to decide whether to keep or discard the candidate.
4. Repeat until a matching candidate is found or the source is exhausted.

If the predicate has average cost `C_p` and fetching a candidate from the source costs `C_s`, then traversing the entire source has an approximate cost of:

\[
T_{traverse} = O\bigl(N(C_s + C_p)\bigr)
\]

When `C_s` and `C_p` are constant, total time is `O(N)` even though the iterator only returns `M` elements. You cannot conclude the traversal is `O(M)` merely because the caller receives `M` results. If only one in a thousand candidates is kept, the iterator still has to inspect nearly the entire source.

Cost also depends on where the work happens. If the iterator filters inside `hasNext()`, that call may have to scan through many rejected candidates. `next()` afterward typically only returns the element already found and buffered. Work is shifted from `next()` to `hasNext()`, rather than eliminated.

## 2. Preserving `hasNext()` Semantics with Lookahead

Under standard Java `Iterator` usage, `hasNext()` indicates whether there is an element for `next()` to return. Callers may invoke `hasNext()` multiple times before calling `next()`. Repeated checks must not drop or skip the next element from the caller's perspective.

A filtering iterator typically must advance the source iterator past non-matching elements. Once a matching element is found, it must buffer that element so `next()` can return it later. This is the lookahead technique, or single-element prefetching.

Minimal state usually consists of:

- `nextReady`: whether the next element has been found and buffered.
- `nextItem`: the buffered element. Do not use `null` as a sentinel for "no element" because `null` can still be a valid value.
- `finished`: whether the source has been exhausted and no more results can exist.

The following example illustrates a filtering iterator with a single-element buffer:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

public final class FilteringIterator<T> implements Iterator<T> {
    private final Iterator<? extends T> source;
    private final Predicate<? super T> predicate;

    private boolean nextReady;
    private boolean finished;
    private T nextItem;

    public FilteringIterator(
            Iterator<? extends T> source,
            Predicate<? super T> predicate) {
        this.source = Objects.requireNonNull(source, "source");
        this.predicate = Objects.requireNonNull(predicate, "predicate");
    }

    private void prepareNext() {
        if (nextReady || finished) {
            return;
        }

        while (source.hasNext()) {
            T candidate = source.next();
            if (predicate.test(candidate)) {
                nextItem = candidate;
                nextReady = true;
                return;
            }
        }

        finished = true;
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return nextReady;
    }

    @Override
    public T next() {
        prepareNext();
        if (!nextReady) {
            throw new NoSuchElementException();
        }

        T result = nextItem;
        nextItem = null;
        nextReady = false;
        return result;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "Removing through a filtering iterator is not supported");
    }
}
```

`prepareNext()` is the single place that searches for candidates. If an element is already buffered or the source is already known to be exhausted, the method returns immediately. Thus, calling `hasNext()` repeatedly after receiving `true` neither re-runs the predicate nor advances the source again. When `next()` retrieves the buffered element, the buffer is cleared so the next preparation pass can continue.

Having `next()` call `prepareNext()` itself is also important: callers are allowed to call `next()` without calling `hasNext()` first. When no results remain, `next()` must throw `NoSuchElementException` per the `Iterator` contract.

In this example, `remove()` is intentionally unsupported. The source iterator may already have advanced past several rejected elements as well as the prefetched element. Simply forwarding `source.remove()` could remove the newly prefetched source element instead of the element the wrapper iterator most recently returned. To support removal, you must explicitly design and track the exact last-returned element and the relationship between the wrapper and source iterators.

## 3. Computing Cost Per Operation and Over the Full Traversal

With a single-element buffer, cost can be analyzed as follows:

| Scenario | Possible work performed | Typical cost |
|---|---|---|
| `hasNext()` when buffer already holds an element | Read status flag | `O(1)` |
| `hasNext()` when no element is buffered | Read and test candidates until a match is found | `O(k × (C_s + C_p))` for `k` inspected candidates |
| `next()` when buffer is ready | Retrieve element and clear buffer state | `O(1)` |
| `next()` when not yet prepared | Perform the same search work as `hasNext()` | Up to `O(N)` in the worst case |
| `hasNext()` after source exhaustion is confirmed | Read `finished` flag | `O(1)` |

Across the entire traversal, each source candidate is fetched and tested at most once. Consequently, if source and predicate costs are constant, total time is `O(N)` and auxiliary memory is `O(1)` because only one element is buffered. If the predicate takes `C_p` time, a more detailed cost expression is:

\[
T_{traverse} = O(N \cdot C_s + N \cdot C_p + M)
\]

The `M` term represents returning the matching results; when returning a result is constant time, this term does not change the complexity order. If `M = 0`, the final search may still have to inspect all `N` candidates before concluding that no results remain.

The number of method calls also affects latency. Calling `hasNext()` many extra times when the buffer is ready costs only `O(1)` per call. Conversely, if an implementation does not buffer the discovered candidate, repeated calls might re-run the predicate, advance the source further, or lose candidates. Such an implementation both risks violating the contract and can blow up total work with the number of checks `H`.

With multiple chained filter layers, each candidate may pass through several predicates. If there are `K` filter layers and every candidate passes through all layers, total predicate evaluations can reach `N × K`. If an earlier layer rejects a candidate early, downstream layers do not process that candidate. When analyzing a pipeline, count the candidates actually reaching each layer rather than only the initial inputs and final outputs.

## 4. What Does Prefetching Help With and What Does It Trade Off?

Single-element prefetching offers three main benefits:

- Keeps repeated `hasNext()` calls idempotent and prevents losing results.
- Lets `next()` return quickly once the next element has already been found.
- Bounds auxiliary memory to one element, suitable for sequential filtering iterators.

In return, search work happens earlier. The first `hasNext()` call after each `next()` may have to scan across a long stretch with no matches. If the source reads from a file, database, network, or paginated API, that call may even block waiting for data. The caller sees a seemingly simple check call while paying the latency of the underlying read and filtering operations.

Not all prefetching strategies are the same:

| Strategy | Auxiliary memory | Latency impact | Suitable when |
|---|---|---|---|
| No prefetching; source directly knows if an element remains | `O(1)` | `hasNext()` is usually fast | Simple source iterator, no filtering needed |
| Single-element prefetching | `O(1)` | `hasNext()` may scan to the next match | Sequential filtering needing exactly one lookahead result |
| Batch prefetching of `B` elements | `O(B)` | Can reduce remote source calls, though batch-load calls can be slow | Paginated sources or high round-trip cost |

Batch prefetching can reduce network round-trips, but you must weigh unused fetched data, memory usage, and wait time before returning the first result. Do not increase batch size based solely on peak throughput; measure both latency and memory footprint in realistic scenarios.

A good API should clearly document if `hasNext()` may perform expensive filtering, read the source, or block. If callers need explicit control over when I/O occurs, a batch-reading API, `poll()`, or asynchronous operations may express the behavior better than a `hasNext()` that looks like a pure state check.

## 5. Implications for API Quality and Iterator State

**Idempotence of `hasNext()`.** When `hasNext()` returns `true`, calling it again before `next()` must continue pointing to the same next element. Once data exhaustion is confirmed, subsequent calls should return `false` quickly without scanning the source again. The `nextReady` and `finished` flags in the example ensure both cases.

**Predicates and exceptions.** Predicates should avoid observable side effects because filtering occurs in `hasNext()`, or in `next()` if the caller invokes it directly. If a predicate throws an exception, the candidate was already pulled from the source iterator before the predicate ran, so the wrapper iterator cannot automatically restore that candidate. The API should document this behavior if predicates can fail. With side-effecting predicates, probing via `hasNext()` can also trigger unexpected side effects.

**`Iterable` and multiple traversals.** `Iterable.iterator()` creates an iterator for one traversal pass. If an `Iterable` is backed by a single shared iterator that gets consumed, a subsequent traversal may start at the wrong position or find no data left. Specify clearly whether each call to `iterator()` creates a new iterator or returns shared traversal state. For filtering, buffer state must belong to each iterator instance, never placed in the predicate or a shared object where two traversals could interfere with each other.

**`ListIterator` and bidirectional operations.** `ListIterator` also supports `previous()`, `set()`, `add()`, and `remove()`. Lookahead complicates forwarding these operations because the source iterator's physical position may sit ahead of the logical position observed by the wrapper's caller. Do not wrap a `ListIterator` with a filter and mechanically forward mutation calls. You must clearly define indices, the last-returned element, and backward traversal behavior; if those rules cannot be guaranteed, restrict the API to a read-only `Iterator`.

**Collection mutation and concurrent traversal.** Iterators of many Java collections are fail-fast when detecting structural changes made outside the iterator. Detection timing depends on the source iterator implementation; `ConcurrentModificationException` is not a synchronization mechanism and does not guarantee thread safety. A lookahead buffer can also hold a reference to an element fetched before the collection changed. Therefore, do not share a stateful filtering iterator across threads without an explicit synchronization design. If concurrent traversal is needed, choose a collection and iterator with appropriate concurrency semantics and document the consistency guarantees the API provides.

## 6. Testing Cost and Edge Cases

Testing only the final output is insufficient. An iterator can return the right list while invoking the predicate multiple times, over-reading the source, or exhibiting unexpected latency. Use a source iterator and predicate instrumented with counters to observe invocation counts.

| Case | What to verify |
|---|---|
| Empty source | `hasNext()` returns `false`; `next()` throws `NoSuchElementException` |
| No matching candidates | Source is scanned completely only once; subsequent `hasNext()` calls return `false` quickly |
| All candidates match | Each candidate is returned once and in order |
| Sparse matches | A single lookup may inspect multiple candidates; no matches are missed |
| Consecutive `hasNext()` calls | When a result is already buffered, source and predicate counters do not increment |
| Calling `next()` without `hasNext()` | Still returns the next matching result properly |
| Calling `next()` after exhaustion | Throws `NoSuchElementException` |
| Valid element with value `null` | Status flags distinguish valid `null` from an empty buffer |
| Predicate throws exception | Exception propagates and loss of the fetched candidate is understood |
| Collection modified during traversal | Behavior matches source iterator semantics; do not rely on fail-fast for synchronization |

For example, if the source contains `[2, 3, 4, 5]` in order and the predicate keeps only odd numbers, the first `hasNext()` call must test `2` then `3`, buffer `3`, and return `true`. A second `hasNext()` call before `next()` still returns `true`, while the predicate evaluation count remains two. `next()` returns `3`. The next preparation pass tests `4`, then `5`, and buffers `5`.

When measuring performance, measure at least two aspects separately:

- **Full-traversal throughput:** time to exhaust the iterator with selectivity rates and predicate costs representative of real data.
- **Per-operation latency:** time of the first `hasNext()`, buffered `hasNext()` calls, searches yielding no match, and remote data fetches.

In Java, JMH can be used for microbenchmarking with warm-up and multiple runs. Avoid measuring only a `next()` call after `hasNext()` has already been called, as that approach can miss most of the filtering cost. Measure the full traversal from start to finish and record source and predicate call counts to explain the results.

## 7. Practical Design Rules

When `hasNext()` must filter or prefetch, apply the following rules:

1. Buffer the discovered candidate so repeated `hasNext()` calls do not re-read or re-test it.
2. Use explicit status flags to distinguish a populated buffer, an exhausted source, and a valid `null` value.
3. Ensure `next()` prepares data itself if the caller omits `hasNext()`, and throws `NoSuchElementException` when exhausted.
4. Analyze total cost in terms of inspected source candidates, predicate cost, source calls, and probe count—not just the number of returned results.
5. Document clearly if `hasNext()` may scan multiple elements, run predicates, perform I/O, or block.
6. Use batch prefetching only when the benefit of fewer source accesses outweighs memory cost, wasted data, and batch-load latency.
7. Specify explicitly whether `remove()` and `ListIterator` operations are supported; do not forward mutations if lookahead misaligns the target element.
8. Test call counts, element ordering, empty sources, no-match cases, failing predicates, collection mutations, and post-exhaustion behavior.

A filtering iterator can maintain `O(1)` memory cost and `O(N)` total time when each candidate is inspected only once. Still, an individual `hasNext()` call can take time proportional to the number of skipped candidates. Properly evaluating both full-traversal cost and per-operation latency makes API behavior predictable and well suited to real data sources.
