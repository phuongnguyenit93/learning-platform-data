# Turning a Paginated Data Source into an Element Traversal Protocol

Paginated APIs typically return a batch of records along with a token or link to fetch the next page. The client must loop through pages, check the token, and iterate over the elements within each page. This workflow can be encapsulated into an `Iterable<T>`: each call to `iterator()` creates a new traversal, while `hasNext()` loads the next page only when the elements of the current page have been consumed.

This design bridges a page-based data source with the `Iterator` protocol that client code understands. The client traverses element by element using `for-each`, without needing to know the page size, how requests are constructed, or the pagination structure. To implement this properly, you must define how the last page is represented, handle empty pages, retain tokens, bound page size, handle network errors, and account for data changes between requests.

## 1. Paginated Data Model

A paginated response typically contains two components:

- `items`: the list of elements on the current page.
- `nextPageToken`: information used to request the next page; a `null` value indicates there are no more pages.

Example of an API returning order data:

```json
{
  "items": [
    { "id": "O-101", "total": 120000 },
    { "id": "O-102", "total": 85000 }
  ],
  "nextPageToken": "cursor-2"
}
```

The next page is fetched by sending `cursor-2`. The token can be an opaque string, a next URL, a page number, or a last-key pair. The client should treat the token as API-issued data and pass it along intact, without parsing or incrementing the token unless the API contract requires it.

A Java interface can model the page source as follows:

```java
import java.io.IOException;

public interface PageSource<T> {
    Page<T> fetch(String pageToken, int pageSize) throws IOException;
}
```

`Page<T>` in this interface is the response type defined alongside the adapter; the full implementation below nests `Page` inside `PagedIterable`.

The first request passes `pageToken = null`. Each response provides the token for the next request. When the final response has no next token, the iterator finishes after returning all elements of that page.

## 2. Turning Pagination into an Iterable

`Iterable<T>` provides the `iterator()` method. We can create `PagedIterable<T>` accepting a `PageSource<T>` and a page size. The internal iterator holds the token, the current list of elements, the position within the page, and whether the next element has already been prefetched.

An important requirement is lazy loading: creating `PagedIterable` or the iterator should not immediately call the API. The first request occurs only when the client calls `hasNext()` or `next()` and needs an element. Subsequent pages are loaded only when the elements of the current page have been consumed.

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;

public final class PagedIterable<T> implements Iterable<T> {
    public interface PageSource<T> {
        Page<T> fetch(String pageToken, int pageSize) throws IOException;
    }

    public static final class Page<T> {
        private final List<T> items;
        private final String nextPageToken;

        public Page(List<T> items, String nextPageToken) {
            Objects.requireNonNull(items, "items");
            this.items = Collections.unmodifiableList(new ArrayList<>(items));
            this.nextPageToken = nextPageToken;
        }

        public List<T> getItems() {
            return items;
        }

        public String getNextPageToken() {
            return nextPageToken;
        }
    }

    private final PageSource<T> source;
    private final int pageSize;

    public PagedIterable(PageSource<T> source, int pageSize) {
        this.source = Objects.requireNonNull(source, "source");
        if (pageSize <= 0) {
            throw new IllegalArgumentException("pageSize must be positive");
        }
        this.pageSize = pageSize;
    }

    @Override
    public Iterator<T> iterator() {
        return new PagedIterator();
    }

    private final class PagedIterator implements Iterator<T> {
        private final Set<String> seenTokens = new HashSet<>();
        private String requestToken;
        private List<T> currentItems = Collections.emptyList();
        private int itemIndex;
        private boolean endReached;
        private boolean prepared;
        private T nextItem;

        private void prepareNext() {
            if (prepared) {
                return;
            }

            while (true) {
                if (itemIndex < currentItems.size()) {
                    nextItem = currentItems.get(itemIndex++);
                    prepared = true;
                    return;
                }

                if (endReached) {
                    return;
                }

                Page<T> page;
                try {
                    page = source.fetch(requestToken, pageSize);
                } catch (IOException exception) {
                    throw new UncheckedIOException(exception);
                }

                if (page == null) {
                    throw new IllegalStateException("PageSource returned null");
                }

                currentItems = page.getItems();
                itemIndex = 0;

                String nextToken = page.getNextPageToken();
                if (nextToken == null) {
                    endReached = true;
                } else {
                    if (!seenTokens.add(nextToken)) {
                        throw new IllegalStateException(
                            "Pagination token repeated: " + nextToken
                        );
                    }
                    requestToken = nextToken;
                }
                // Empty page but token remains: continue loading the next page.
            }
        }

        @Override
        public boolean hasNext() {
            prepareNext();
            return prepared;
        }

        @Override
        public T next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            T result = nextItem;
            nextItem = null;
            prepared = false;
            return result;
        }
    }
}
```

This is an illustrative implementation for an API using `String` tokens. If the API returns a next URL or another cursor type, replace the token type with the corresponding data type. `Page` copies the list so the page structure cannot be altered if external code modifies the original list; this is a shallow copy, so the element objects themselves may still be mutable.

## 3. Role of State in PagedIterator

| Field | Role |
| --- | --- |
| `requestToken` | Token to send in the request to load the next page; initially `null` |
| `currentItems` | Elements of the most recently loaded page |
| `itemIndex` | Position of the next element in the current page |
| `endReached` | Whether a response without a next token has been received |
| `prepared` | Whether an element has already been staged for `hasNext()` |
| `nextItem` | Element staged for `next()` to return |
| `seenTokens` | Detects repeated tokens to avoid pagination loops caused by a buggy API |

`prepared` is a separate flag because a valid element may be `null`. Do not use `nextItem == null` to signify that no element is staged; if the API allows null, those two states cannot be distinguished. In the implementation above, `Page` also stores the list using an `ArrayList`, so it can contain null elements.

`prepareNext()` performs three actions in order:

1. If an element is already prepared, do nothing. Thus calling `hasNext()` multiple times neither loads pages nor consumes extra elements.
2. If the current page still has elements, place the next element into the buffer and return.
3. If the current page is exhausted, load the next page until an element is found or the last page is reached.

The `while` loop in `prepareNext()` handles empty pages that still have a next token. An API may return an empty page due to server-side filtering, partitioning, or data changes; the iterator must still continue if the response indicates more pages remain. If the final response is empty and the next token is `null`, the iterator terminates normally.

Each `PagedIterator` holds its own token and cursor, so two calls to `iterator()` can start two independent data fetches if `PageSource` supports re-invoking from the initial token. This may generate extra requests and re-read the same data. If the source is actually a single-use cursor or subscription, explicitly document that `PagedIterable` cannot be re-iterated. Do not share a single `PagedIterator` across multiple threads without a locking mechanism protecting all cursor and request state.

## 4. Usage in Application Code

Suppose the API client has a method `fetchOrders(token, pageSize)` returning `Page<Order>`. It can be wrapped into an `Iterable<Order>`:

```java
PagedIterable.PageSource<Order> source =
    (token, pageSize) -> orderApi.fetchOrders(token, pageSize);

Iterable<Order> orders = new PagedIterable<>(source, 100);

for (Order order : orders) {
    invoiceService.process(order);
}
```

Client code sees only `Iterable<Order>`. It does not need to know which page is being read, which token is being sent, or when the API returns the last page. If the source later changes from a REST API to a cursor-based database query, the abstraction can remain unchanged as long as the adapter still provides elements one by one according to the contract.

An explicit iterator can be used if stopping after a number of elements is needed:

```java
import java.util.Iterator;

Iterator<Order> iterator = orders.iterator();
int processed = 0;

while (iterator.hasNext() && processed < 500) {
    invoiceService.process(iterator.next());
    processed++;
}
```

In this example, at most 500 orders are processed. If you need to resume from the stopped position in another request, you must save the page token along with the position within the page; a standard `Iterator` does not provide a standard API to export and restore cursor state.

## 5. Lazy Loading and Number of API Calls

With a page size of 3 and 7 elements in the dataset, the expected page loading sequence is as follows:

```text
Create PagedIterable
    |
    v
Create Iterator ------------------------ (no API calls yet)
    |
    v
hasNext() -> fetch page 1: [A, B, C]
    |
    +--> next() returns A
    +--> next() returns B
    +--> next() returns C
    |
    v
hasNext() -> fetch page 2: [D, E, F]
    |
    +--> next() returns D, E, F
    |
    v
hasNext() -> fetch page 3: [G], nextToken = null
    |
    +--> next() returns G
    |
    v
hasNext() -> false
```

The iterator does not prefetch all pages. Memory holds the current page's list and one staged element, rather than holding the entire result set. With page size `p`, the element data held by the iterator is typically `O(p)`, in addition to the memory used to track seen tokens.

Lazy loading has an important consequence: API errors can occur when the client calls `hasNext()` or `next()`, not when creating `PagedIterable`. Therefore, consuming code must handle errors at the site that actually triggers the requests.

## 6. Empty Pages, Last Pages, and Repeated Tokens

Do not infer the last page solely from `items.isEmpty()`. Some APIs return empty pages that still carry a next token; some APIs return a last page containing elements. The termination signal should rely on the response contract, such as `nextPageToken == null`.

| Response | How the iterator handles it |
| --- | --- |
| Has elements, has next token | Return all elements, then load the next page |
| Has elements, next token is null | Return all elements, then terminate |
| Empty page, has next token | Skip empty page and load the next page |
| Empty page, next token is null | Terminate |
| Next token repeats | Report protocol error to avoid infinite reloading |

Repeated tokens can cause the iterator to reload the same page forever. The illustrative implementation keeps `seenTokens` to detect tokens that were used previously. This approach requires `O(q)` memory where `q` is the number of pages traversed. If the source has an extremely large number of pages, you can use another cycle-detection policy or a page count limit, but you should not ignore the possibility of repeated tokens without safeguards.

Checking for repeated tokens does not prevent a server from returning endless empty pages with continuously new tokens. In production environments, there should also be a limit on consecutive empty pages, a deadline, or a total request quota so a faulty response does not make `hasNext()` run forever.

In practice, some APIs use `nextPageUrl` or a `hasMore` field instead of a token. Normalize the response in the adapter so the iterator has a single termination rule while preserving the server-issued cursor intact.

## 7. Network Error Handling and Retries

`Iterator` does not declare checked exceptions for `hasNext()` or `next()`. If `PageSource.fetch()` throws an `IOException`, the adapter can wrap it in an `UncheckedIOException` as in the example. The application can catch this error in the consuming loop and decide whether to stop, log, or retry.

Retries must pay attention to request idempotency and token semantics:

- If a page request fails before receiving a response, you can retry with the same token if the API permits.
- Only update `requestToken` after receiving a valid response.
- Do not increment a page number or synthesize a new token when a request fails.
- If a server token has an expiration time, retrying after a long delay may no longer be valid; you must restart the traversal or use an API-supported checkpoint.
- If element processing fails after `next()` has returned, the iterator does not automatically replay that element. Business-level retry mechanisms must be designed separately.

Do not retry infinitely inside `hasNext()`: the client could hang without knowing the source is failing. Enforce attempt limits, backoff, and deadlines at the API calling layer. If retries fail, throw an exception so the client knows traversal cannot continue.

## 8. Data Changing Between Pages

Pagination does not automatically guarantee a consistent snapshot. If data changes while the client is loading multiple pages, duplicate or skipped records can occur. For example, an API sorts by creation time descending and uses offsets. After loading the first page, a new record is inserted at the top of the list; subsequent positions shift. The request for page two may return an already-seen record or skip an unread record.

Risk mitigation strategies:

- Use keyset pagination with a stable, unique sort key, such as `(createdAt, id)` instead of `createdAt` alone.
- Use a snapshot/version token or transaction snapshot if the backend supports it.
- Keep a watermark for the start time and only read data within that boundary.
- If business rules allow, deduplicate by ID during processing; note that this consumes memory and does not recover skipped records.
- Clearly define the semantics: whether traversal reflects data at start time, data at each request, or the latest observable data.

A paged iterator only converts pages into elements. It does not create transactional consistency for the source API on its own.

## 9. Page Size, Limits, and Performance

Page size affects the number of network calls, memory usage, and latency:

| Page size | Advantages | Trade-offs |
| --- | --- | --- |
| Small | Less data per response, lower temporary memory | More requests and network overhead |
| Large | Fewer requests, better connection utilization | Higher memory usage, slower responses, and may exceed server limits |
| Moderate | Balances requests and memory | Needs measurement against actual payloads and SLAs |

Page size must be positive and must not exceed server limits. The API may return fewer elements than requested due to internal limits, filtering, or partitioning. Do not assume a page always contains exactly `pageSize` elements.

If the client only needs at most `n` elements, it can break the loop after `n` elements or use `Stream.limit(n)` on a stream created from the `Iterable`. When stopping early, the current page may not be exhausted and subsequent pages are not loaded. However, if the source needs to close or cancel requests, basic `Iterable`/`Iterator` lacks a standard `close()`; provide a dedicated lifecycle management API when needed.

## 10. Converting Iterable to Stream

A sequential stream can be created from `PagedIterable`:

```java
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.stream.Stream;
import java.util.stream.StreamSupport;

Stream<Order> orderStream = StreamSupport.stream(
    Spliterators.spliteratorUnknownSize(
        orders.iterator(),
        Spliterator.ORDERED
    ),
    false
);

orderStream.limit(500).forEach(invoiceService::process);
```

`spliteratorUnknownSize` is suitable when the total number of elements is unknown beforehand. The `ORDERED` characteristic should only be declared if the API guarantees ordering across pages and within each page. Do not declare `SIZED` if the exact total record count is unknown. To maintain a stable order, the backend needs an explicit sort rule and a unique tie-breaker.

The stream in the example is lazy: the first page request only occurs when the terminal operation begins consuming. `limit(500)` stops after emitting at most 500 elements. Note that `StreamSupport.stream(...)` does not automatically close the iterator or the paginated source when the stream is closed. If the source holds resources, attach `onClose(...)` to invoke the source's close operation, or manage the source with an `AutoCloseable` abstraction outside the stream lifecycle.

Example when the source adapter has a `close()` method:

```java
try (Stream<Order> orderStream = StreamSupport.stream(
        Spliterators.spliteratorUnknownSize(
            orders.iterator(),
            Spliterator.ORDERED
        ),
        false
    ).onClose(() -> {
        try {
            pagedOrderSource.close();
        } catch (Exception exception) {
            throw new IllegalStateException("Cannot close page source", exception);
        }
    })) {
    orderStream.limit(500).forEach(invoiceService::process);
}
```

`pagedOrderSource` needs to implement `AutoCloseable` or provide a `close()` method that can throw an exception like `AutoCloseable.close()`. The `onClose` handler converts checked closing errors into unchecked ones to match `Runnable`. If each `fetch()` opens and closes the response within the request scope, it may not be necessary to hold resources across the iterator's lifetime.

Do not arbitrarily enable parallel streams for a paged iterator. `spliteratorUnknownSize` can batch elements to distribute to workers, but data must still be read sequentially through the iterator; batching does not run page requests in parallel. It can also read ahead and buffer batches in memory. If parallel page loading is needed, the API and adapter must support partitioning or independent tokens, and clearly define how ordering is merged and errors are handled.

## 11. Testing PagedIterable

Tests should verify lazy loading, multiple pages, empty pages, the last page, repeated tokens, and `next()` behavior after exhaustion. Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class PagedIterableTest {
    @Test
    void doesNotFetchUntilIterationBegins() {
        AtomicInteger calls = new AtomicInteger();
        PagedIterable.PageSource<String> source = (token, size) -> {
            calls.incrementAndGet();
            return new PagedIterable.Page<>(Arrays.asList("A"), null);
        };

        PagedIterable<String> values = new PagedIterable<>(source, 2);
        assertEquals(0, calls.get());

        Iterator<String> iterator = values.iterator();
        assertEquals(0, calls.get());
        assertTrue(iterator.hasNext());
        assertEquals(1, calls.get());
    }

    @Test
    void traversesSeveralPagesInOrder() {
        PagedIterable.PageSource<String> source = (token, size) -> {
            if (token == null) {
                return new PagedIterable.Page<>(Arrays.asList("A", "B"), "p2");
            }
            if (token.equals("p2")) {
                return new PagedIterable.Page<>(Arrays.asList("C"), null);
            }
            throw new AssertionError("Unexpected token: " + token);
        };

        PagedIterable<String> values = new PagedIterable<>(source, 2);
        List<String> actual = new ArrayList<>();
        for (String value : values) {
            actual.add(value);
        }

        assertEquals(Arrays.asList("A", "B", "C"), actual);
    }

    @Test
    void skipsEmptyPageWhenAnotherTokenExists() {
        PagedIterable.PageSource<String> source = (token, size) -> {
            if (token == null) {
                return new PagedIterable.Page<>(Collections.emptyList(), "p2");
            }
            return new PagedIterable.Page<>(Arrays.asList("X"), null);
        };

        PagedIterable<String> values = new PagedIterable<>(source, 2);
        assertEquals(Arrays.asList("X"), toList(values));
    }

    @Test
    void detectsRepeatedPageToken() {
        PagedIterable.PageSource<String> source = (token, size) ->
            new PagedIterable.Page<>(Collections.emptyList(), "same-token");

        PagedIterable<String> values = new PagedIterable<>(source, 2);
        assertThrows(IllegalStateException.class,
            () -> values.iterator().hasNext());
    }

    @Test
    void nextAfterLastPageThrowsNoSuchElementException() {
        PagedIterable.PageSource<String> source = (token, size) ->
            new PagedIterable.Page<>(Arrays.asList("only"), null);
        Iterator<String> iterator = new PagedIterable<>(source, 2).iterator();

        assertEquals("only", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    private static <T> List<T> toList(Iterable<T> source) {
        List<T> result = new ArrayList<>();
        for (T item : source) {
            result.add(item);
        }
        return result;
    }
}
```

In the tests above, `Collections.emptyList()` is Java 8 compatible. The token tests assume tokens are stable strings that can be compared using `equals()`.

## 12. Common Pitfalls

- Loading all pages right inside the constructor, losing the benefit of lazy loading.
- Treating an empty page as always being the last page even when the response still has a next token.
- Ignoring the server-returned token and incrementing a page number manually when the API uses an opaque cursor.
- Updating the token before the request succeeds, causing retries to resume from the wrong position.
- Using `null` as the marker for no element prepared when the API allows null elements.
- Failing to handle repeated tokens, leading to infinite requests.
- Assuming every response always has a number of elements equal to the page size.
- Assuming data across pages is a consistent snapshot while the backend still receives updates.
- Retrying infinitely when the API fails or the token has expired.
- Stopping early while forgetting to cancel requests or close resource-holding sources.
- Declaring `Spliterator.SIZED` or `ORDERED` when the API does not guarantee those characteristics.
- Switching to a parallel stream even though the paginated source does not support work splitting.

## Conclusion

A paginated source can be turned into an `Iterable<T>` by holding the page token, the current list of elements, and a cursor inside the iterator. `hasNext()` loads pages on demand, skips empty pages that still have a token, and reports exhaustion when the response has no next token. The adapter must handle repeated tokens, network errors, page size limits, data changing between pages, and resource lifecycles. When the contract is clearly defined, business code can traverse API data element by element using `for-each` without depending on pagination details.
