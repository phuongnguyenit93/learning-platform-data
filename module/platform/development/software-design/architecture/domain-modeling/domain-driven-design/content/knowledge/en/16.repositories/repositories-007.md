# Pagination, Missing Data, and Error Policies

In Domain-Driven Design (DDD), a **Repository** provides a way to access aggregates using the language of the business domain. Repositories let the application work with entities or aggregates without needing to know whether data is stored in SQL, a document database, or another persistence mechanism.

When a system needs pagination, handling missing data, or error handling, the repository contract must clearly express the meaning of each outcome. A lookup that finds no aggregate differs from a list query returning zero items. A business rule error differs from a database connection failure. Mixing these cases together makes it hard for callers to decide whether to show "not found", return an empty list, retry, or report a system error.

This lesson presents how to design repository contracts for queries and aggregate loading, how to choose between offset pagination and keyset pagination, how to represent absent data, and how to classify errors across domain, application, and infrastructure layers.

## 1. Repositories in DDD and Their Responsibilities

A Repository creates an aggregate access interface resembling an in-memory collection of objects. The application can request loading an aggregate by identifier, saving changes, or finding aggregates matching a business condition. Outer adapters execute those operations using a database or concrete storage technology.

A simple contract:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

This interface states that the application can look up an order by `OrderId` and save an `Order` aggregate. It does not reveal SQL, tables, ORMs, or database types.

### 1.1. Repositories Are Not a Home for Every Query

A Repository in the DDD sense usually focuses on aggregate roots. Its goal is to load and save aggregates to execute business behaviors while preserving aggregate invariants.

Do not turn a repository into a general-purpose query class for every screen, report, and statistic. Complex read queries may require projections, multi-table joins, or aggregated data that do not map cleanly to aggregates. They can be served by dedicated query services or read adapters.

For example:

- `OrderRepository.findById(orderId)` loads an aggregate to cancel or confirm an order.
- `OrderQueryService.searchOrders(criteria, page)` returns display rows for an admin screen.
- `SalesReportQuery` returns aggregated monthly revenue data.

These three needs can share the same database while maintaining distinct contracts and goals. Do not force reporting queries to load thousands of aggregates just to grab a few display columns.

### 1.2. Repository Interfaces Should Belong Inside

Application or domain defines the abstraction suited to its needs. Infrastructure implements the abstraction using JPA, JDBC, MongoDB, or another technology.

```text
Application / Domain
        |
        v
  OrderRepository (port)
        ^
        |
JpaOrderRepositoryAdapter
        |
        v
     Database
```

Do not let inner interfaces return `JpaRepository`, `EntityManager`, `Page<OrderJpaEntity>`, `ResultSet`, or driver-specific types. Those types make the application depend on storage technology.

## 2. Distinguishing Single-Aggregate Lookups from Collection Queries

A repository contract should make clear whether the caller is requesting one specific aggregate or a set of results.

| Need | Appropriate Return | Meaning When No Data Exists |
|---|---|---|
| Look up an order by ID, possibly absent | `Optional<Order>` | `Optional.empty()` |
| Load a required order for a use case | Repository can return `Optional`; application decides the error | Application returns appropriate not-found outcome |
| Find orders matching criteria | `List<OrderSummary>` or page result type | Empty list |
| Find the first order matching possibly absent criteria | `Optional<Order>` or matching projection | `Optional.empty()` |
| Count orders matching criteria | `long` or appropriate count type | `0` |

Do not use `null` to represent missing data. `Optional` makes the possibility of absence explicit in Java signatures.

### 2.1. `findById` and `getRequired` Have Different Meanings

`findById` expresses that the aggregate may not exist:

```java
Optional<Order> findById(OrderId id);
```

Callers must handle both cases. For a use case requiring the order, the application can turn absence into a business or application error:

```java
Order order = orderRepository.findById(id)
    .orElseThrow(() -> new OrderNotFoundException(id));
```

A `getRequiredById` helper can live in the application service or an abstraction with clear semantics. However, consider who owns the error type. A Repository usually reports only whether data exists; the application knows whether a missing aggregate causes the use case to fail.

For example, "view order details" can return not found if the ID does not exist. A synchronization job might treat a missing aggregate as normal and skip it. A workflow requiring the order can convert it into `OrderNotFoundException`.

### 2.2. An Empty List Is Not a Not-Found Error

A valid list query may match zero items:

```java
List<OrderSummary> search(OrderCriteria criteria);
```

If no orders match, return `List.of()` rather than `null` or throwing `OrderNotFoundException`. An empty list is a normal outcome of a collection query.

This distinction matters greatly for APIs:

- `GET /orders/ORD-100` may return `404 Not Found` if the order does not exist or the caller is not permitted to know it exists.
- `GET /orders?status=OPEN` typically returns `200 OK` with an empty list if there are no open orders.

Do not return 404 merely because a list page has zero items. The list resource exists; the result set for the filter simply happens to be empty.

## 3. What Problems Does Pagination Solve?

When record counts grow large, loading everything into memory and returning it in one response consumes memory, bandwidth, query time, and rendering time. Pagination splits results into smaller chunks for callers to fetch incrementally.

Common goals include:

- Limiting the number of items loaded and transferred at once.
- Keeping response times more stable as data grows.
- Letting users browse page by page or scroll continuously.
- Avoiding unnecessary loading of large aggregates or entities.
- Controlling database and API load.

Pagination requires deterministic ordering. Without `ORDER BY`, databases do not guarantee row order. When records share identical sort values, add a unique tie-breaker key to establish a stable total order.

## 4. Offset Pagination

Offset pagination uses the number of rows to skip and the number of rows to fetch. It is common for UIs with previous/next buttons and direct jumps to specific pages.

Example SQL:

```sql
SELECT id, order_number, status, created_at
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, id DESC
LIMIT :page_size OFFSET :offset;
```

With zero-based indexing, if `page=3` and `pageSize=20`, the offset is:

\[
offset = page \times pageSize = 3 \times 20 = 60
\]

The database skips the first 60 rows in sorted order and returns up to the next 20 rows.

### 4.1. Advantages and Limitations

**Advantages:**

- Easy to understand and implement.
- Supports jumping directly to any arbitrary page.
- Fits lists showing page numbers and total item counts.
- Broadly supported across databases and persistence libraries.

**Limitations:**

- Large offsets may force the database to scan and discard many rows before returning results.
- When rows are inserted or deleted between reads, items can shift across pages.
- Total row counts (`COUNT(*)`) can be expensive on large datasets.
- Deeper pages can grow progressively slower depending on the database, indexes, and query plan.

### 4.2. Data Changing Between Pages

Suppose page 1 returns orders A, B, C and page 2 is expected to return D, E, F. After the user loads page 1, a new record X is inserted at the top of the list. When requesting page 2 with `OFFSET 3`, the result may include C again because positions shifted.

Conversely, if a record before the offset is deleted, a later record may be skipped. This is inherent to positional pagination over a mutating dataset.

If consistent traversal across pages is required, define snapshot requirements or a query point-in-time. Keeping a snapshot transaction open while a user browses pages is rarely practical. For many use cases, keyset pagination or a snapshot/version token is a better choice.

### 4.3. Designing Page Requests

The application can define framework-independent types:

```java
public record PageRequest(int page, int size, OrderSort sort) {
    public PageRequest {
        if (page < 0) {
            throw new IllegalArgumentException("Page must not be negative");
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException("Page size must be between 1 and 100");
        }
    }
}
```

Bounding `size` prevents callers from requesting an overly large page. The maximum should be chosen based on performance and product needs rather than defaulting blindly to 100 everywhere.

Do not pass Spring Data's `Pageable` or `Sort` directly into domain/application if you want framework independence. Adapters can convert internal `PageRequest` objects into `Pageable` when executing queries.

### 4.4. Page Results

You can define an application-owned result type:

```java
public record PageResult<T>(
    List<T> items,
    int page,
    int size,
    long totalElements,
    int totalPages
) {}
```

If total element counts are needed, the adapter can run an additional `COUNT` query. On large datasets, exact counts can be costly; verify whether the UI truly needs total pages or only whether more data exists.

Do not let `PageResult` carry JPA entities. For search screens, `T` should usually be a projection or read DTO such as `OrderSummary` containing only display fields.

## 5. Keyset Pagination (Seek Pagination)

Keyset pagination fetches the next page based on the values of the last item on the previous page rather than skipping a row count. It suits large lists, sequential traversal, or feeds with frequent updates.

Suppose results are ordered by `created_at DESC, id DESC`. The next page uses the `(created_at, id)` pair of the last item as a cursor:

```sql
SELECT id, order_number, status, created_at
FROM orders
WHERE customer_id = :customer_id
  AND (
      created_at < :last_created_at
      OR (created_at = :last_created_at AND id < :last_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
```

The application fetches `pageSize + 1` rows to check whether a next item exists. If an extra row is returned, discard the extra row and return `hasNext=true` alongside a new cursor derived from the last item actually returned.

### 5.1. Why Is a Unique Tie-Breaker Key Needed?

Sorting only by `created_at` allows multiple orders to share the exact same creation timestamp. A cursor containing only the timestamp cannot pinpoint the exact continuation point, leading to skipped or duplicated rows.

Adding a unique `id` to `ORDER BY` establishes a total ordering. Seek conditions must mirror the exact order and sort direction of every field.

### 5.2. Advantages and Limitations

**Advantages:**

- More efficient on deep pages when backed by an appropriate index.
- Avoids scanning and discarding all preceding rows.
- Less susceptible to item shifting caused by new inserts at the head of the list.
- Well suited for infinite scroll, event feeds, and transaction histories.

**Limitations:**

- Does not naturally support jumping to an arbitrary page number.
- Requires a deterministic sort order and a cursor carrying all sort values.
- Queries become more complex with multiple sort fields, nullable columns, or mixed sort directions.
- If a sort field can change during traversal, items can move across cursor boundaries.

Keyset pagination mitigates offset pitfalls without automatically creating an absolute consistent snapshot. If an already-read record updates its `created_at` or sort key and changes position, results can still differ between calls. Usually prefer immutable sort keys such as creation timestamp plus ID, or use snapshots/versions when business rules demand it.

### 5.3. Cursors Should Be Query Contract Details

An API can accept `cursor` and `limit`, returning `nextCursor`. The cursor can encode needed sort and filter values. Treat cursors as opaque tokens to clients: clients send them back verbatim without editing internal values.

A cursor may contain:

- Values of the last row's sort columns.
- Cursor format version.
- Bound filter or tenant scope.
- Snapshot timestamp if supported by the system.
- A signature or MAC to detect token tampering.

Do not place secrets inside a cursor if the token is merely Base64-encoded; Base64 is not encryption. If a cursor holds sensitive data, encrypt it or use a random token pointing to server-side stored state.

### 5.4. When to Choose Offset vs. Keyset?

| Need | Recommendation |
|---|---|
| Admin screen needing to jump to page 12 | Offset pagination |
| Small list displaying total page count | Offset pagination |
| Large transaction history with continuous scrolling | Keyset pagination |
| Feed receiving continuous new inserts | Keyset pagination with stable sort keys |
| Fixed snapshot traversal across requests | Snapshot/version token or appropriate snapshot strategy |
| Aggregated reporting queries | Query/reporting model, possibly without aggregate repositories |

No single option fits every endpoint. Decide based on user browsing patterns, data volume, mutation frequency, and database capabilities.

## 6. Pagination Contracts in the Application

Application contracts should express business or application query needs without exposing ORM-specific APIs.

Example query service:

```java
public record OrderSearchCriteria(
    CustomerId customerId,
    OrderStatus status,
    Instant createdFrom,
    Instant createdTo
) {}

public interface SearchOrdersQuery {
    PageResult<OrderSummary> execute(
        OrderSearchCriteria criteria,
        PageRequest pageRequest
    );
}
```

`OrderSummary` can be a read model holding only ID, order number, status, timestamp, and total. The query service does not need to load full `Order` aggregates when no domain behavior is executed.

For keyset pagination, a dedicated contract can be defined:

```java
public record CursorPageRequest(String cursor, int limit) {}

public record CursorPage<T>(
    List<T> items,
    String nextCursor,
    boolean hasNext
) {}

public interface SearchOrderFeed {
    CursorPage<OrderSummary> execute(
        OrderSearchCriteria criteria,
        CursorPageRequest request
    );
}
```

Do not design an overly generic pagination type when use cases have differing semantics. Offset and cursor have different preconditions and guarantees; making them explicit in the contract prevents caller misunderstandings.

### 6.1. Sorting and Filtering Must Be Controlled

Never concatenate column names or sort directions from query strings directly into SQL. Adapters should map allowed options to predefined query expressions.

For example, clients may request `createdAt` or `orderNumber`; the adapter uses a whitelist:

```java
SortExpression toSortExpression(OrderSort sort) {
    return switch (sort.field()) {
        case CREATED_AT -> SortExpression.createdAt(sort.direction());
        case ORDER_NUMBER -> SortExpression.orderNumber(sort.direction());
    };
}
```

If filters have tenant or customer scopes, the adapter must apply scope conditions server-side based on authenticated identity. Never trust a client-supplied `customerId` without checking access permissions.

## 7. How Do Repositories Return Missing Data?

An aggregate may not exist due to a wrong ID, deletion, not yet being created, or caller lack of permission. The repository contract must represent that possibility clearly.

### 7.1. Use Optional for Lookups That May Have No Result

```java
Optional<Customer> findById(CustomerId id);
```

The adapter returns `Optional.empty()` when no matching aggregate exists. It should not throw `CustomerNotFoundException` for every lookup, because whether absence is an error depends on the use case.

### 7.2. Application Decides Whether Absence Is an Error

Example use case requiring the order:

```java
public final class CancelOrderService {
    private final OrderRepository orders;

    public void cancel(OrderId id) {
        Order order = orders.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));
        order.cancel();
        orders.save(order);
    }
}
```

Example optional lookup:

```java
public Optional<OrderSummary> findLatestOrder(CustomerId customerId) {
    return orderQueries.findLatestFor(customerId);
}
```

The first use case requires the order to execute behavior, so it converts `empty` into a not-found error. The second use case may treat a customer having never placed an order as a normal outcome.

### 7.3. Do Not Use Exceptions for Normal Empty Results

When a list having no results is a normal outcome, return an empty list or empty page. Reserve exceptions for states preventing the use case from proceeding under its contract, such as a missing required aggregate or a violated invariant.

Avoid:

```java
if (orders.isEmpty()) {
    throw new OrderNotFoundException();
}
```

for a query searching multiple orders. An empty list does not mean one specific order is missing.

## 8. Error Policies Across Layers

Not all errors carry the same meaning. Proper classification helps the application and adapters respond appropriately.

| Error Category | Example | Origin/Detection | Typical Handling |
|---|---|---|---|
| Input validation | Negative page, limit out of bounds, malformed cursor | Inbound adapter or application boundary | Return clear input error |
| Missing data | Aggregate by ID does not exist | Repository returns `Optional.empty()`; application interprets | Not found or empty result depending on use case |
| Domain rule violation | Shipped order cannot be canceled | Domain model | Preserve state, return appropriate domain error |
| State conflict | Version changed, unique constraint violated | Persistence adapter/application | Conflict or controlled retry if safe |
| Transient infrastructure error | Timeout, connection reset, database unavailable | Infrastructure | Bounded retry if operation is safe; otherwise service error |
| Programming or configuration bug | Unexpected null, bad mapping, invalid SQL | Any layer | Log/alert, treat as system error; do not hide |

### 8.1. Domain Exceptions

Domain exceptions express an action invalid under domain rules, for example:

```java
public final class OrderCannotBeCancelledException extends RuntimeException {
    public OrderCannotBeCancelledException(OrderId id) {
        super("Order cannot be cancelled: " + id.value());
    }
}
```

Domain exceptions should not depend on `ResponseStatusException`, `HttpStatus`, or a web framework. An HTTP adapter can map the exception to HTTP 409; a message consumer can turn it into a business rejection outcome.

### 8.2. Application Errors

Application can define use case errors such as `OrderNotFoundException` or `CustomerNotAuthorizedException`. These represent use cases unable to complete as requested. Depending on design, they may be application exceptions or result types distinguishing success/failure.

If using `Result`/`Either` instead of exceptions, enumerate failure cases explicitly and avoid creating a generic result holding arbitrary error strings. Choose an approach consistent with the codebase and expected error frequency.

### 8.3. Persistence Exceptions

Databases can raise errors such as:

- Unique constraint violation.
- Foreign key violation.
- Deadlock or lock timeout.
- Optimistic locking failure.
- Connection timeout or transaction rollback.

Adapters can translate well-understood errors into meaningful application/domain errors. For example, a unique constraint violation on order number can become `DuplicateOrderNumberException` if that is an expected business condition.

Do not translate every `DataAccessException` into "invalid input". A database connection failure or invalid SQL is an infrastructure/programming error, not bad user input. Preserve the underlying technical cause in logs and telemetry for investigation.

### 8.4. Do Not Swallow Errors

Dangerous pattern:

```java
try {
    return repository.findById(id).orElse(null);
} catch (Exception ignored) {
    return null;
}
```

This snippet turns database failures, mapping errors, and programming bugs into "not found". Callers cannot tell whether the system lacks data or failed to access data.

Catch only the specific error types the current layer can handle. If unable to handle, propagate to an appropriate boundary after adding context and logging per policy. Never log and return a fake success result.

## 9. Mapping Errors to APIs and UIs

HTTP adapters are responsible for translating application/domain errors into the HTTP protocol. A reference policy:

| Internal Error | Common HTTP Response | Notes |
|---|---|---|
| Aggregate does not exist | `404 Not Found` | May use 404 to avoid disclosing unauthorized resources |
| Malformed input data | `400 Bad Request` or `422 Unprocessable Content` | Choose consistently per API contract |
| Business state conflict | `409 Conflict` | E.g. shipped order cannot be canceled |
| Unauthorized | `403 Forbidden` or `404` per security policy | Do not disclose resource existence if concealment is required |
| Transient dependency failure | `503 Service Unavailable` | May include `Retry-After` if appropriate window is known |
| Unexpected error | `500 Internal Server Error` | Do not send stack traces or internal details to clients |

This is reference guidance, not a rigid mapping for every API. Public contracts must specify error codes, payloads, and retryability clearly.

Example exception handler:

```java
@RestControllerAdvice
public class ApiErrorHandler {
    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ApiError> handleNotFound(OrderNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(new ApiError("ORDER_NOT_FOUND", "Order was not found"));
    }

    @ExceptionHandler(OrderCannotBeCancelledException.class)
    ResponseEntity<ApiError> handleConflict(OrderCannotBeCancelledException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("ORDER_CANNOT_BE_CANCELLED", ex.getMessage()));
    }
}

public record ApiError(String code, String message) {}
```

In production APIs, evaluate whether error messages expose sensitive data. Detailed context can be logged internally while returning only safe codes and messages to clients.

## 10. Edge Cases That Must Be Clearly Defined

### 10.1. Page Beyond the Last Page

If a client requests page 99 when only 3 pages exist, several valid policies exist:

- Return an empty page with metadata `page` 99 and `totalPages` 3.
- Return a page-out-of-range error.
- Clamp to the last page, if product requirements specify it.

No single option fits every product. The API must specify it clearly. For search UIs, returning an empty page is usually simple; for workflows requiring a valid page, returning a validation error may fit. Do not silently fall back to page 1, as clients may misinterpret the data.

### 10.2. Zero or Excessively Large Page Sizes

A page size of 0 makes no sense and can cause abnormal behavior. Excessively large page sizes strain databases and memory. Set explicit minimum/maximum bounds, return input validation errors when invalid, and provide sensible defaults in adapters.

### 10.3. Filters Matching Zero Results

Valid filters matching no data should return empty results. Do not convert them into `NotFoundException` unless the contract looks up one specific required aggregate.

### 10.4. Aggregate Deleted Between Lookup and Mutation

A use case may find an aggregate, only for it to be deleted or altered before update. This is a race condition. Appropriate versioning, transactions, or constraints are needed. Never assume a successful `findById()` guarantees the aggregate still exists at commit time.

### 10.5. Soft Delete and Access Control

If the system uses soft delete, standardize whether repositories exclude deleted records by default. Dedicated methods can query history or restore items. Similarly, tenant scope and permissions must apply consistently at query boundaries; avoid returning "not found" inconsistently in ways that let users infer resources in other tenants.

## 11. Optimizing Pagination and Repository Queries

### 11.1. Indexing for Filters and Sorts

Pagination queries need indexes aligned with filter predicates and sort orders. For example:

```sql
CREATE INDEX ix_orders_customer_created_id
ON orders (customer_id, created_at DESC, id DESC);
```

Specific indexes depend on the database and query plan. Do not create indexes for every filter combination; indexes increase write and storage overhead. Inspect execution plans, data volume, and actual query patterns.

### 11.2. Avoiding N+1 Queries

If a query returns 20 order summary rows and each row separately loads its customer, the system can emit 21 queries. For read models, consider projections, controlled joins, or batch fetching. Do not load full aggregate graphs merely to display a few fields.

### 11.3. Count Queries Can Be Expensive

`Page<T>` usually needs total row counts to compute `totalPages`. On large tables with complex filters, counting can cost as much as or more than fetching data. If the UI only needs to know whether a next page exists, `Slice`/`hasNext` or a keyset cursor can be more efficient. Do not return `totalElements` if the product does not use it.

### 11.4. Do Not Paginate in Memory When the Database Can

Avoid loading hundreds of thousands of aggregates and calling `stream().skip(offset).limit(size)`. Push filters, sorting, and limits down to the database or suitable search engine. In-memory pagination suits only small datasets already in memory or special cases with clear justification.

## 12. Complete Design Example

Suppose an admin screen needs to search orders by status and time range, while an order cancellation use case needs to load an aggregate by ID.

### 12.1. Repository Contract for the Aggregate

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

### 12.2. Separate Query Contract for the Screen

```java
public interface OrderSearchQuery {
    PageResult<OrderSummary> search(
        OrderSearchCriteria criteria,
        PageRequest pageRequest
    );
}
```

### 12.3. Application Service for the Use Case Requiring an Order

```java
public final class CancelOrderService {
    private final OrderRepository orders;

    public CancelOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public void execute(OrderId id) {
        Order order = orders.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));
        order.cancel();
        orders.save(order);
    }
}
```

### 12.4. Query Adapter Executing Pagination

Infrastructure can use Spring Data/JPA to execute the query and map results back to application types:

```java
Page<OrderSummary> result = springDataRepository.search(
    criteria.status(),
    criteria.createdFrom(),
    criteria.createdTo(),
    pageable
);

return new PageResult<>(
    result.getContent(),
    result.getNumber(),
    result.getSize(),
    result.getTotalElements(),
    result.getTotalPages()
);
```

`Page` and `Pageable` appear only in the adapter. The application receives `PageResult` without Spring dependencies. If the query uses a projection, the adapter maps the projection to `OrderSummary` before returning results.

## 13. Testing Contracts and Error Policies

Repository and query adapters should be tested against a suitable database to verify real behavior, especially for sorting, cursors, transactions, and constraints.

Recommended test cases:

- Existing ID lookup returns the right aggregate.
- Missing ID lookup returns `Optional.empty()`.
- List query with zero matches returns an empty collection/page.
- First page, middle page, last page, and out-of-range page obey the chosen policy.
- Sorts with duplicate values have a stable tie-breaker.
- Keyset cursors do not duplicate or skip items on static data.
- Invalid or expired cursors are clearly rejected.
- Tenant filters never return data from other tenants.
- Query projections do not trigger unexpected N+1 queries.
- Database timeouts are not mistakenly converted into not found.
- Optimistic lock conflicts are translated into appropriate conflict outcomes.

Application unit tests can use fake repositories to verify that use cases interpret `Optional.empty()` properly. Adapter integration tests verify how the database runs queries and reports errors. Do not use mocks to prove SQL pagination or isolation works on a real database.

## 14. Common Mistakes

**Returning `null` when not found.** Callers must guess the meaning and easily hit `NullPointerException`. Use `Optional` for a single potentially absent result.

**Throwing not found when a list is empty.** A collection query returning zero items is normal. Return an empty collection or empty page.

**Letting the repository decide all error policies.** Repositories do not know whether a missing aggregate is a use case error. Let the application interpret based on call intent.

**Returning ORM types from adapters.** `Page<Entity>` or `Pageable` couples the application to Spring Data. Use dedicated contract types.

**Paginating without a deterministic order.** Missing `ORDER BY` or lacking a tie-breaker can cause duplicates/omissions even when data does not change.

**Using deep offsets for large feeds.** The database may scan and discard too many rows. Consider keyset pagination.

**Trusting client-supplied cursors.** Cursors can be tampered with to access other scopes or break queries. Validate, sign, or store cursor state appropriately.

**Catching all exceptions and returning an empty list.** Infrastructure errors get disguised as "no data", hiding incidents.

**Returning stack traces to API callers.** Internal details can leak sensitive information. Return stable error codes and log details server-side.

**Loading full aggregates just for display.** Queries/read models should fetch only needed fields to avoid N+1 queries and unnecessary graph loading.

## 15. Design Checklist

Before finalizing a repository or query contract, verify:

- Is the repository managing an aggregate root or being turned into a catch-all query class?
- Do inner interfaces avoid ORM/database/framework types?
- Do single-aggregate lookups that may miss use `Optional` or explicit result types?
- Do list queries with zero matches return empty collections/pages?
- Does the application decide whether a missing aggregate is an error per use case?
- Does pagination enforce page size bounds and deterministic ordering?
- Is offset appropriate for page-jumping needs and data scale?
- Does keyset pagination have cursors with all sort keys and a unique tie-breaker?
- Are filters, sorting, and tenant scope controlled server-side?
- Is a count query genuinely required?
- Are domain, application, and infrastructure errors classified separately?
- Do adapters avoid swallowing errors or turning database failures into not found?
- Does the API map errors consistently without leaking internal details?
- Do integration tests verify pagination and error behavior on the target database?

## 16. Self-Check Questions

1. Why do repositories in DDD generally focus on aggregate roots?
2. Distinguish `Optional.empty()` from `findById` versus an empty search result list.
3. Why is the application layer typically where absence of data is judged a use case failure or not?
4. What are the pros and cons of offset pagination when data mutates between requests?
5. Why does keyset pagination need stable sort keys and a unique tie-breaker?
6. When might `Slice` or a cursor fit better than `Page` requiring total element counts?
7. Why should Spring Data's `Pageable` or `Page<Entity>` not appear in domain/application contracts?
8. Distinguish validation, domain, not-found, optimistic-lock, and infrastructure errors.
9. Why should you not catch every exception and return `Optional.empty()` or an empty list?
10. Which tests must run against a real database to verify pagination and error policies?

## Conclusion

Repositories should provide clear contracts for loading and saving aggregates; read queries serving large lists can use dedicated query services. Use `Optional` for a single potentially absent aggregate and empty collections/pages for collection queries with zero results. Choose offset pagination when jumping between pages is needed and keyset pagination when traversing large datasets sequentially. Application interprets absent data per use case, domain expresses business rules, and adapters translate persistence and protocol errors. When these boundaries are clear, callers can handle not-found, empty results, conflicts, and infrastructure errors consistently.
