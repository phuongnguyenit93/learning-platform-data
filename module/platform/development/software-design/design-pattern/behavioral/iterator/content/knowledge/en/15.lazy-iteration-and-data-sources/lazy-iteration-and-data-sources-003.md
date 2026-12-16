# Distinguishing Empty Pages, Last Pages, and Load Failures

*Chapter: Lazy Iteration and Real-World Data Sources*

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR** module, the Iterator pattern helps client code traverse data sequentially without needing to know whether the data is stored in memory or loaded incrementally from an external source. When integrating paginated APIs, databases, or remote services, the iterator often has to load one page at a time as the client needs the next element.

A common design mistake is treating an empty page, the last page, and a load failure as the same "no more data" state. These three situations have different meanings:

- **Empty page:** a load request succeeds, but the current page contains no elements. The source may still provide a subsequent page.
- **Last page:** the source confirms there are no further pages. The last page may contain elements or may also be empty.
- **Load failure:** a valid page could not be received due to a timeout, connection loss, authentication error, rate limiting, or server error. This is not a signal that the data has ended.

A paginated iterator needs to represent data state and loading state separately. If `items.isEmpty()` is used as the termination condition, an empty page in the middle of the stream can cause the program to skip subsequent pages. If a load failure is treated as the last page, the application may silently return incomplete results.

## 1. Three Situations with Different Semantics

Consider a data source returning pages consisting of a list of elements and a next cursor:

```text
Page 1: items = [A, B], nextCursor = "p2"
Page 2: items = [],    nextCursor = "p3"
Page 3: items = [C],   nextCursor = "p4"
Page 4: items = [D],   nextCursor = none
```

Page 2 is empty, but it is not the last page because `nextCursor` still exists. The iterator must continue loading page 3. Page 4 is the last page because the source does not provide a next cursor; the iterator must still return element `D` before reporting exhaustion.

A source can also return an empty first page with no next cursor. In that case, the result set is truly empty. Or it may return an empty last page after several earlier pages, for example due to how the API determines page boundaries. Both are normal terminations, but neither can be inferred solely from `items.isEmpty()`.

A load failure is completely different:

```text
Request next page
        |
        +-- Success, has items --------> process elements
        |
        +-- Success, items empty ------> check next cursor
        |
        +-- Success, no cursor --------> mark exhausted after reading the page
        |
        +-- Failure -------------------> report error; do not treat as end of data
```

## 2. Do Not Use an Empty List to Represent Every State

A data source API should return enough information for the client to distinguish page contents from continuation state. For example, a `Page<T>` type can contain:

- `items`: the elements of the current page.
- `nextCursor`: an opaque token used to request the next page; having no token means the source confirms it has reached the end.

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public record Page<T>(List<T> items, Optional<String> nextCursor) {
    public Page {
        Objects.requireNonNull(items, "items");
        Objects.requireNonNull(nextCursor, "nextCursor");
        items = List.copyOf(items);
    }
}
```

The example uses Java 17 for `record`; `List.copyOf` requires Java 10 or later. `List.copyOf` creates an unmodifiable list and does not accept `null` elements. If the source contract allows `null`, choose another copying approach and document it clearly.

In a project, place `Page<T>` and `PageSource<T>` in separate files (or use nested types if appropriate). The code snippets below are parts of the same example; they share these two types.

With this model:

| `items` | `nextCursor` | Interpretation |
|---|---|---|
| Has elements | Has cursor | Page has data and more pages follow |
| Empty | Has cursor | Intermediate empty page; continue loading |
| Has elements | No cursor | Last page with data; return all elements then finish |
| Empty | No cursor | Source confirms no more data; normal termination |
| No valid `Page` due to error | Not applicable | Load failed; report error, do not mark finished |

`nextCursor` is pagination control information, not the element count. Some APIs use `nextLink`, `hasMore`, `pageNumber`, or `continuationToken`; the principle remains the same: use the control field specified by the API contract to determine whether a next page exists.

## 3. An Empty Page May Still Have Data Behind It

Intermediate empty pages can appear in many situations:

- The API filters data after determining the page range, so a slice of data has no elements matching the filter while the cursor still advances to the next slice.
- A distributed service reads partition by partition; the current partition has no matching records, but other partitions still have data.
- Access permissions or query conditions cause the current page to return no records while the continuation token remains valid.
- The source uses a time-based or key-range cursor, and the current range has no records.

For example, the API returns:

```json
{
  "items": [],
  "nextCursor": "cursor-02"
}
```

This response is a successful load. The iterator must update the cursor to `cursor-02` and continue fetching the next page. If it stops just because the `items` list is empty, the program will skip data present on later pages.

Conversely, if the API returns:

```json
{
  "items": [],
  "nextCursor": null
}
```

and the API contract defines `null` as no further pages, this is a normal termination. Always rely on the actual API contract; do not assume `null`, an empty string, or a missing field have the same meaning unless the source documentation specifies so.

## 4. The Last Page Can Still Contain Elements

A last page is often a page that has data but no next cursor. The iterator must return all elements of this page before `hasNext()` returns `false`.

Example:

```text
Current page: [D, E]
nextCursor: none
```

The iterator's state should be "last page loaded, unread elements remain". Only after returning both `D` and `E` does the iterator enter the exhausted state.

This is why two flags should be kept distinct:

- Whether the current page still has elements to read.
- Whether the source still has a next page.

If a single `done` variable is used and `done = true` is set immediately upon receiving a page without a cursor, causing `hasNext()` to return `false` right away, the elements of the last page will be lost.

## 5. A Load Failure Is Not a Normal Termination

A load failure means the iterator does not yet know whether the next page has data. Examples:

- Timeout or lost connection.
- HTTP 429 due to rate limit exceeded.
- HTTP 5xx due to temporary server unavailability.
- Expired token or invalid credentials.
- Malformed response or missing required fields.
- Decoding error or database access error.

Do not handle these errors by returning an empty list or setting a `finished = true` flag. Doing so leads the client to believe that all data was read completely even though loading did not finish.

Use distinct result types or exceptions, for example:

| Load Result | Meaning | Iterator Action |
|---|---|---|
| Valid `Page` with elements | Load succeeded | Emit elements into the traversal |
| Valid empty `Page`, cursor remains | Load succeeded, pages remain | Continue loading the next page |
| Valid `Page` with no remaining cursor | Source exhausted | Read the rest of the current page then finish |
| Transient error | Could not retrieve page yet | Keep cursor unchanged, report error or retry per policy |
| Unrecoverable error | Cannot continue with current request | Throw clear error, do not pretend to finish |
| Invalid response | Source violated contract | Report data/protocol error |

`NoSuchElementException` should only indicate that the iterator has normally run out of data when the client calls `next()`. A network error or parse error is not a `NoSuchElementException`.

## 6. Designing PageSource and PagedIterator

A paginated source can be modeled by an interface returning `Page<T>` and taking the current cursor:

```java
import java.io.IOException;
import java.util.Optional;

@FunctionalInterface
public interface PageSource<T> {
    Page<T> fetch(Optional<String> cursor) throws IOException;
}
```

`Optional.empty()` on the first call represents requesting the first page. After receiving a page with `nextCursor`, the iterator passes that cursor to the next call. If the source uses a page number or next URL, the parameter type can be replaced with a custom cursor type.

A minimal paged iterator can be implemented as follows:

```java
import java.io.UncheckedIOException;
import java.util.Collections;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Optional;

public final class PagedIterator<T> implements Iterator<T> {
    private final PageSource<T> source;

    private Optional<String> cursor = Optional.empty();
    private Iterator<T> currentItems = Collections.emptyIterator();
    private boolean finished;
    private boolean prepared;
    private T nextItem;

    public PagedIterator(PageSource<T> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    @Override
    public boolean hasNext() {
        return prepareNext();
    }

    @Override
    public T next() {
        if (!prepareNext()) {
            throw new NoSuchElementException("No more elements");
        }

        T result = nextItem;
        nextItem = null;
        prepared = false;
        return result;
    }

    private boolean prepareNext() {
        if (prepared) {
            return true;
        }

        while (!currentItems.hasNext() && !finished) {
            final Page<T> page;
            try {
                page = Objects.requireNonNull(
                    source.fetch(cursor), "PageSource returned null"
                );
            } catch (IOException ex) {
                throw new UncheckedIOException("Unable to load the next page", ex);
            }

            currentItems = page.items().iterator();
            cursor = page.nextCursor();
            finished = cursor.isEmpty();
        }

        if (!currentItems.hasNext()) {
            return false;
        }

        nextItem = currentItems.next();
        prepared = true;
        return true;
    }
}
```

This iterator performs lazy loading: the constructor does not call the data source yet; the first `hasNext()` or `next()` loads a page. If a page is empty but has a next cursor, the `while` loop continues loading until an element is found or the source confirms completion.

When receiving a last page that contains elements, `finished` is set to `true` while `currentItems` still has elements. The iterator returns all of those elements before returning `false`. This guarantees that the last page is not skipped.

If `fetch` throws `IOException`, the iterator wraps the error in an `UncheckedIOException`. Neither `cursor` nor `currentItems` was updated by the failed load, so a subsequent call can retry with the same cursor if the source supports safe re-reading. The iterator does not retry infinitely on its own; retry policy belongs to the caller or the `PageSource` class.

The example above does not support `remove()`, so the default `Iterator` method throws `UnsupportedOperationException`. It also assumes `PageSource` returns a complete page that has been decoded and validated before being handed to the iterator.

## 7. State Transitions of a Paged Iterator

The iterator can be modeled with the following states:

```mermaid
stateDiagram-v2
    [*] --> Unloaded
    Unloaded --> Loading: hasNext() / next()
    Loading --> HasItems: valid page with items
    Loading --> Loading: empty page with remaining cursor
    Loading --> Exhausted: empty page, no remaining cursor
    Loading --> Failed: timeout / source error / invalid data
    HasItems --> HasItems: next() and items remain in page
    HasItems --> Loading: page exhausted, cursor remains
    HasItems --> Exhausted: last page exhausted
    Failed --> Loading: caller retries with same cursor
    Exhausted --> [*]
```

In the implementation, states can be represented by multiple fields such as `currentItems`, `cursor`, `finished`, and `prepared`. The key point is not merging `Failed` into `Exhausted`. After an error, the iterator does not have enough information to assert that the source is exhausted.

## 8. The Cursor Must Only Advance After a Successful Load

A cursor is usually an opaque token generated by the server. The client should not increment, parse, or edit the token unless the API contract allows it. Only update the cursor after receiving and validating a valid page response.

Safety rules:

1. Send the request using the current cursor.
2. If loading fails, keep the cursor unchanged so it can be retried according to policy.
3. If the response succeeds, validate the page structure and element list.
4. Only then accept `items` and `nextCursor` from the page.
5. If there is no next cursor, mark the source as exhausted while still returning all elements of the current page.

If the cursor is updated before the response is validated, a parse error or mid-flight network error can cause the program to skip a page. If the cursor is persisted to resume after an application restart, clearly specify whether the checkpoint is recorded after loading the page or after processing all elements on the page; these two moments have different recovery semantics.

## 9. Distinguishing Transient Errors from Non-Retryable Errors

Not every error should be retried in the same way.

| Error Type | Examples | Typical Handling |
|---|---|---|
| Transient | Timeout, brief connection drop, HTTP 502/503/504 | Bounded retry with exponential backoff and jitter |
| Rate limited | HTTP 429 | Respect `Retry-After` if present; bound attempt count |
| Auth / access | HTTP 401/403 | Refresh credentials if supported; otherwise report error |
| Invalid request | HTTP 400 or bad parameters/cursor | Do not retry verbatim; fix input or report error |
| Expired cursor | Token no longer valid per API | Restart query if business logic allows; avoid silently dropping data |
| Malformed response | Missing `items`, wrong data types | Report protocol/data error; do not treat as empty page |

Exact HTTP codes and retry behavior depend on the API. For example, 404 may mean a resource does not exist, yet in another API it may indicate an expired cursor; follow the source documentation rather than mechanically applying a generic code table.

Retries should have an attempt limit, a maximum wait time, and a cancellation mechanism. Exponential backoff reduces load when a service is experiencing issues; jitter prevents multiple clients from retrying simultaneously at the exact same moment.

## 10. Retries and Request Repeatability

Keeping the cursor unchanged after an error is only safe if the page-loading request can be repeated according to the source contract. Read GET requests with a stable cursor are usually retryable, but some services use single-use tokens or operations with side effects. In those cases, the source layer must manage retries, idempotency keys, or an appropriate recovery mechanism.

Do not retry infinitely inside `hasNext()`. `hasNext()` may perform I/O and block the calling thread; if it retries without bound, the client cannot control timeouts or cancel the operation.

One way to organize this is to let `PageSource` perform bounded retries and only return `Page` after succeeding. When attempts are exhausted, it throws `IOException` or a domain exception. `PagedIterator` converts the error into `UncheckedIOException` to fit the `Iterator` signature, which does not declare checked exceptions.

If the application needs to handle checked errors explicitly, you can provide a dedicated abstraction such as `PageReader<T>` with an `advance() throws IOException` method instead of forcing the entire network-loading workflow into standard `Iterator`.

## 11. Do Not Use NoSuchElementException to Report Load Failures

`Iterator.next()` has a clear meaning: return the next element, or throw `NoSuchElementException` if no elements remain. If loading a page fails, that is a different operational error and should be represented by a data-loading exception.

| Situation | Appropriate Iterator Outcome |
|---|---|
| Next element successfully loaded | Return the element |
| Last page loaded and all elements read | `hasNext()` returns `false`; `next()` throws `NoSuchElementException` |
| Next page is empty but cursor remains | Continue loading until an element is found or source is exhausted |
| Failed to load page due to timeout | Throw load error, e.g., `UncheckedIOException` |
| Invalid response | Throw protocol or data error |

If all exceptions are caught and `false` is returned from `hasNext()`, a `while (iterator.hasNext())` loop will terminate normally even though the data has not been fully loaded. Errors get hidden and the output appears valid while missing elements.

## 12. Lazy Loading and Error Timing

With a lazy-loading iterator, errors may appear later than when the iterator is created:

```java
Iterator<Order> orders = orderSource.iterator(); // does not necessarily make a network call yet

while (orders.hasNext()) { // may load a page and throw an error here
    Order order = orders.next();
    process(order);
}
```

This affects error handling. `try/catch` must wrap both `hasNext()` and `next()`, or the entire loop. Wrapping only the iterator creation call will not catch errors that occur when pages are loaded later.

```java
try {
    Iterator<Order> orders = orderSource.iterator();
    while (orders.hasNext()) {
        process(orders.next());
    }
} catch (UncheckedIOException ex) {
    reportLoadFailure(ex.getCause());
}
```

If `process(order)` can also throw exceptions, distinguish element-processing errors from page-loading errors to decide whether to retry loading or retry processing. Do not blindly retry the entire traversal, because that can reprocess elements that already succeeded earlier.

## 13. Real-World Data Issues in Pagination

### 13.1. Offset Pagination and Changing Data

An API using `offset` and `limit` may return page 1 starting at position 0, page 2 starting at position 20, etc. If data is inserted or deleted between two fetches, offsets can cause duplicate or skipped elements. For instance, a new record inserted at the top of the list after loading the first page shifts the positions of later pages.

Cursor pagination is generally more stable for changing datasets because the cursor represents a continuation position according to the source's rules. Nevertheless, consistency still depends on the API: a cursor may rely on a snapshot, a sort key, or partition state. Do not automatically assume snapshot guarantees just because an API uses cursors.

### 13.2. Stable Sort Ordering

Pagination requires deterministic ordering to prevent elements from drifting between pages. If sorting by a field that can have duplicate values, a unique key is usually needed as a secondary criterion, such as `(createdAt, id)`. If the ordering is unstable, a record can appear on two pages or be skipped.

### 13.3. Consecutive Empty Pages

A source may return multiple consecutive empty pages while still issuing new cursors. The iterator must follow the contract, yet also guard against infinite loops if the server returns non-advancing cursors or a configuration bug causes empty pages to repeat forever. You can enforce a limit on consecutive empty pages, a total time limit, or a repeated-cursor check. That limit must fit the source's characteristics; do not pick an arbitrary number and silently treat the source as exhausted.

## 14. Testing the Three States and Load Failures

Tests should create a fake page source to control the exact sequence of responses. Real network service calls are not needed for basic state rules.

The test snippets are methods inside a JUnit 5 class. Shared imports include `java.io.IOException`, `java.io.UncheckedIOException`, `java.util.ArrayDeque`, `java.util.ArrayList`, `java.util.Iterator`, `java.util.List`, `java.util.NoSuchElementException`, `java.util.Optional`, `java.util.Queue`, `java.util.concurrent.atomic.AtomicInteger`, and assertions from `org.junit.jupiter.api.Assertions`.

### 14.1. Intermediate Empty Page Followed by a Page with Data

```java
@Test
void skipsEmptyIntermediatePageAndContinues() {
    Queue<Page<Integer>> pages = new ArrayDeque<>(List.of(
        new Page<>(List.of(), Optional.of("p2")),
        new Page<>(List.of(10, 20), Optional.empty())
    ));

    PageSource<Integer> source = cursor -> pages.remove();
    Iterator<Integer> iterator = new PagedIterator<>(source);

    assertTrue(iterator.hasNext());
    assertEquals(10, iterator.next());
    assertEquals(20, iterator.next());
    assertFalse(iterator.hasNext());
}
```

The first page is empty but has cursor `p2`, so the iterator continues loading and returns elements from the next page.

### 14.2. Last Page with Data Must Still Be Fully Returned

```java
@Test
void returnsAllItemsFromLastPageBeforeExhaustion() {
    Queue<Page<String>> pages = new ArrayDeque<>(List.of(
        new Page<>(List.of("A", "B"), Optional.empty())
    ));

    Iterator<String> iterator = new PagedIterator<>(cursor -> pages.remove());

    assertEquals("A", iterator.next());
    assertTrue(iterator.hasNext());
    assertEquals("B", iterator.next());
    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
```

This test catches bugs where the finished flag is set too early upon receiving a last page that contains data.

### 14.3. Truly Empty Source

```java
@Test
void emptyTerminalPageMeansNoElements() {
    PageSource<String> source = cursor ->
        new Page<>(List.of(), Optional.empty());

    Iterator<String> iterator = new PagedIterator<>(source);

    assertFalse(iterator.hasNext());
    assertThrows(NoSuchElementException.class, iterator::next);
}
```

### 14.4. Load Failure Is Not Turned into Exhaustion

```java
@Test
void loadFailureIsNotReportedAsEndOfData() {
    PageSource<String> source = cursor -> {
        throw new IOException("temporary network failure");
    };

    Iterator<String> iterator = new PagedIterator<>(source);

    assertThrows(UncheckedIOException.class, iterator::hasNext);
}
```

This test verifies that a load failure is propagated as an error, not turned into `hasNext() == false`.

### 14.5. Retrying with the Same Cursor After a Transient Failure

```java
@Test
void failedFetchCanBeRetriedWithoutAdvancingCursor() {
    AtomicInteger attempts = new AtomicInteger();
    List<Optional<String>> requestedCursors = new ArrayList<>();

    PageSource<Integer> source = cursor -> {
        requestedCursors.add(cursor);
        if (attempts.getAndIncrement() == 0) {
            throw new IOException("temporary failure");
        }
        return new Page<>(List.of(42), Optional.empty());
    };

    Iterator<Integer> iterator = new PagedIterator<>(source);

    assertThrows(UncheckedIOException.class, iterator::hasNext);
    assertTrue(iterator.hasNext());
    assertEquals(42, iterator.next());
    assertEquals(Optional.empty(), requestedCursors.get(0));
    assertEquals(Optional.empty(), requestedCursors.get(1));
}
```

This example simulates a read source that can be invoked again with the same cursor. For APIs with single-use tokens or side effects, retries should be implemented at the source layer instead of assuming re-invocation is always safe.

## 15. Checklist When Designing a Paged Iterator

- Does the response have a separate field indicating whether more pages remain?
- Can an empty page appear before the last page?
- Can the last page contain elements? Does the iterator return all of them before finishing?
- Are load failures represented by an exception or a distinct error type?
- Is the cursor updated only after a valid response?
- Are retries bounded and safe for the type of source request?
- What I/O, blocking, or errors can `hasNext()` perform or throw? Is the client guided on how to handle them?
- Are there timeouts, cancellation, and limits on consecutive empty pages?
- Is data ordering stable across pages?
- Are snapshots/checkpoints taken at load time, consumption time, or after finishing page processing?
- Do tests cover intermediate empty pages, non-empty last pages, empty sets, transient errors, and non-retryable errors?

## Conclusion

An empty page is a successful load result that does not necessarily mean data is exhausted; the last page is determined by the source's cursor contract or termination signal and can still contain elements to return; a load failure means it is unknown what the next page holds and must not be turned into an exhausted state. A paged iterator must track remaining items in the current page, the next cursor, and the completion state separately. Advance the cursor only after receiving a valid page, keep the cursor unchanged on load failure to apply controlled retries, and throw `NoSuchElementException` only when the source has terminated normally. Properly distinguishing these three states ensures lazy traversal neither drops data nor masks operational errors.
