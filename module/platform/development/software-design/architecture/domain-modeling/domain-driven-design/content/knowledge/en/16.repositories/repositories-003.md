# Designing Lookup Contracts by Identity and Business Criteria

In Domain-Driven Design (DDD), a Repository provides a way to work with aggregates as if they were retrieved from an in-memory collection. Callers care about the aggregate needed for business operations and the meaning of the search, without needing to know whether data resides in PostgreSQL, MongoDB, or another storage system.

Two common lookup needs are lookup by **identity** and lookup by **business criteria**. Lookup by identity answers the question "is this the specific aggregate I need?". Lookup by criteria answers the question "which aggregates satisfy this business condition?". Both needs can appear in the same Repository, but the contract must clearly express uniqueness, result cardinality, condition semantics, and how absence is handled.

A good contract enables the application service to express use cases in domain language, protects aggregate boundaries, and prevents infrastructure query details from leaking out. For complex read queries, pagination, or data aggregation, a separate query service/read model is usually more appropriate than a Repository dedicated to loading and saving aggregates.

## After This Lesson

You will be able to:

- Distinguish aggregate lookup by identity from lookup by business criteria.
- Design method names and parameter types in the language of the bounded context.
- Choose return types suited to result cardinality and uniqueness.
- Express search criteria using value objects or meaningful query types.
- Distinguish an aggregate Repository from a query service serving screens and reports.
- Avoid leaking SQL, ORM, framework, or database structure details into the contract.
- Handle not-found cases, duplicate data, pagination, consistency, and concurrent updates.

## 1. A Repository Is a Contract for Working with Aggregates

A Repository is an abstraction that allows loading and saving aggregate roots. It is typically designed like a collection of aggregates that the application can find, add, or update through meaningful operations.

For example:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

The application service can load `Order` by `OrderId`, invoke domain behavior such as `confirm()`, and then save the aggregate. The Repository adapter is responsible for converting between the domain model and the persistence mechanism.

A Repository in DDD is not simply a CRUD class generated per table. It focuses on the aggregate root and how the application needs to access the aggregate to perform business logic. If `OrderLine` is a child entity inside the `Order` aggregate, callers generally do not need an independent `OrderLineRepository` to edit order lines; changes should go through `Order` to protect invariants.

### Which Layer Does the Repository Contract Belong To?

In classic DDD organization, the Repository interface usually lives in the domain layer because it expresses how the domain model accesses a collection of aggregates. In a ports-and-adapters architecture, a port serving only use case orchestration may also be declared in the application layer. Place the interface on the side that owns the meaning of the contract: `OrderRepository` may belong to domain; `OrderQueries` serving screens typically belongs to application. Adapters implementing both reside in infrastructure. Regardless of placement, the contract should not depend on ORM or persistence data types.

### Repositories Are Not General-Purpose Query Engines

A screen may need to filter thousands of orders across many fields, sort by revenue, join customer data, and paginate. That is a read requirement better suited to a query service or read model.

Aggregate repositories usually focus on loading the root to execute behavior and protect consistency. Do not turn them into a home for every reporting query just because the data ultimately sits in the same database.

## 2. Lookup by Identity: Retrieving One Specific Aggregate

Identity answers the question "which aggregate is this?". Within a bounded context, each aggregate root has a stable identifier distinguishing it from other aggregates.

For example:

```java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "value");
    }
}

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
}
```

`OrderId` clearly expresses the identifier type the Repository requires. It prevents accidentally passing a `CustomerId`, `PaymentId`, or an untyped UUID.

### Identity Is Not an Ordinary Search Criterion

Once a caller has an `OrderId`, it wants that exact aggregate. The Repository should not silently apply extra filters such as "only find non-canceled orders" unless the method name and use case explicitly state that meaning.

For example, `findById(orderId)` retrieves the order by identity. Whether the caller has permission to access that order is a separate policy; the application needs to check whether the actor is authorized to view or act on the order. Do not make `findById`'s semantics vary by user without expressing that in the contract.

### Identity and Natural Keys

Some business concepts have natural codes such as order number, contract number, or registration code. They can be used to look up aggregates if uniqueness rules are clear:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    Optional<Order> findByOrderNumber(OrderNumber orderNumber);
}
```

`OrderNumber` may be a user-visible code used for lookup. It does not necessarily replace the internal `OrderId`. If an order number can change, collide across branches, or be unique only within a scope, the type and contract must express that scope—for instance, `OrderNumber` paired with `SalesChannelId`.

Do not use email addresses, phone numbers, or people's names as identity if business rules allow them to change, be shared, or be reassigned. A natural key is suitable only when its uniqueness rule and lifecycle are well defined.

### Identity Lookup Contract Characteristics

An identity-based lookup method typically has these characteristics:

- Accepts an explicit ID type rather than an arbitrary string when a value object can be used.
- Returns at most one aggregate.
- Expresses the non-existence case clearly.
- Does not expose storage layout or database ID types.
- Does not itself execute business behavior such as confirming, canceling, or paying.

## 3. Lookup by Business Criteria: Finding Aggregates Matching a Meaningful Condition

Callers do not always know the ID. Sometimes a use case needs to find aggregates matching a condition expressed in business terms.

For example:

- Find a customer's currently active contract at a specific point in time.
- Find subscriptions eligible for renewal.
- Find expired stock reservations to release.
- Find orders awaiting payment by a customer-provided order number.
- Find the pricing policy applicable to a customer group and sale date.

Methods should express the meaning of the condition rather than column names or SQL structure:

```java
public interface SubscriptionRepository {
    Optional<Subscription> findCurrentFor(
        CustomerId customerId,
        ProductId productId,
        Instant at
    );
}
```

The name `findCurrentFor` clearly states the business intent: finding the current subscription for a customer and product at a given point in time. Callers do not need to know whether the adapter filters by `valid_from`, `valid_to`, or `status_code`.

### Business Criteria Need Precise Definitions

Phrases like "recent orders", "active customers", or "valid contracts" can be interpreted differently across teams. Before putting them into a method name or criteria type, verify:

- Which start and end dates define "current"?
- Is the end boundary inclusive?
- Does "active" depend on the most recent transaction or account status?
- Does "eligible for renewal" require full payment or no open disputes?
- If multiple matching results exist, does the business allow multiples or require uniqueness?

A Repository contract is only as good as the stability of its terminology within the bounded context.

## 4. Choosing Return Types Based on Cardinality and Uniqueness

The return type must express the cardinality (number of results) expected by the business. Do not use `List` for every case or take the first element to hide duplicate data.

| Expected Result Count | Typical Return Type | Meaning |
| --- | --- | --- |
| Zero or exactly one | `Optional<T>` | Absence is a possible outcome; if present, there is only one. |
| Exactly one by contract | `T` or a required result | Caller expects existence; conventions for missing data must be explicit. |
| Zero or many | `List<T>` | There may be no elements or multiple results. |
| Many results, large dataset | `Page<T>`, `Slice<T>`, or custom cursor type | Has pagination, limits, or continuation reading. |
| Only need to check existence | `boolean` | No need to load the aggregate if only checking existence. |

### Using Optional for Zero-or-One Results

```java
Optional<Order> findByOrderNumber(OrderNumber number);
```

`Optional.empty()` indicates not found. The application service decides whether that constitutes a use case error:

```java
Order order = orders.findByOrderNumber(number)
    .orElseThrow(() -> new OrderNotFoundException(number));
```

The Repository does not necessarily have to throw `OrderNotFoundException` in every case. The same "absent" result might be normal for a pre-check use case, yet an error for a use case acting on an existing order.

### When the Contract Requires Exactly One Result

If a customer can have only one current subscription for a product at a time, `findCurrentFor(...)` can return `Optional<Subscription>`. If absent, a new one can be created; if more than one exists, the data violates the uniqueness invariant.

The adapter should not call `findFirst()` or `LIMIT 1` and pretend the result is unique. If duplicate data is impossible according to business rules, it must be detected and reported as a data integrity error. The database should have an appropriate unique constraint to protect against concurrent updates.

### When Multiple Results Exist

If business rules allow multiple results, return `List<T>` or an appropriate paginated type. If callers rely on ordering, the contract must define that order. Do not rely on the database's default order.

## 5. Expressing Search Criteria with Meaningful Types

When a query has multiple conditions, passing many individual parameters can make signatures long and error-prone in parameter ordering:

```java
findOrders(customerId, from, to, statuses, channel, page, size, sort);
```

A criteria type can group related conditions:

```java
public record SubscriptionLookup(
    CustomerId customerId,
    ProductId productId,
    Instant effectiveAt
) {
    public SubscriptionLookup {
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(productId, "productId");
        Objects.requireNonNull(effectiveAt, "effectiveAt");
    }
}

public interface SubscriptionRepository {
    Optional<Subscription> findCurrentFor(SubscriptionLookup lookup);
}
```

`SubscriptionLookup` bundles values forming a named business question. It can validate required data and clarify the meaning of the timestamp.

### Distinguishing Domain Criteria from UI Filters

Not every set of search conditions is a domain concept. An admin screen may allow filtering by numerous optional columns, sorting by any field, and paginating. This is usually an application query model rather than an aggregate Repository contract.

For example:

```java
public record OrderSearch(
    CustomerId customerId,
    Set<OrderStatus> statuses,
    Instant createdFromInclusive,
    Instant createdToExclusive,
    int page,
    int pageSize
) {
    public OrderSearch {
        statuses = statuses == null ? Set.of() : Set.copyOf(statuses);
        if (page < 0 || pageSize < 1 || pageSize > 200) {
            throw new IllegalArgumentException("Invalid page request");
        }
        if (createdFromInclusive != null && createdToExclusive != null
                && !createdFromInclusive.isBefore(createdToExclusive)) {
            throw new IllegalArgumentException("Invalid creation-time range");
        }
    }
}
```

This type fits `OrderQueries.search(...)` returning `Page<OrderSummary>`. `page`, `pageSize`, and sorting are query requirements of the caller; they typically do not belong to `Order`'s domain model.

## 6. Designing Method Names in Business Language

Method names should describe what the caller is asking for, not the physical structure of the database.

| Overly Technical or Vague Name | Clearer Meaningful Name |
| --- | --- |
| `findByStatusAndDate(...)` | `findOrdersAwaitingPaymentBefore(...)` |
| `getByCustomerAndProduct(...)` | `findCurrentFor(customerId, productId, at)` |
| `findActive(...)` | `findActiveSubscriptionsAt(customerId, at)` if "active" is clearly defined |
| `findByCode(...)` | `findByOrderNumber(orderNumber)` |
| `findByFlag(true)` | `findEligibleForRenewalAt(at)` |

Do not turn method names into long sentences. If conditions are complex, use a clearly named criteria type and brief documentation describing its semantics.

### Avoid Ambiguous Names

Names like `findLatest`, `findValid`, `findActive`, or `findEligible` raise questions: latest by which timestamp, valid under which policy, active by which status, and eligible under which rules? If left undefined, such names easily cause misunderstandings.

### Do Not Let Method Names Reflect Column Names

A method like `findByStatusCodeAndValidToGreaterThan(...)` leaks persistence structure. When the schema changes, callers may have to change even when business meaning stays the same. Use domain names like `findCurrentFor(...)` and let the adapter map them to columns.

## 7. Time Criteria, Statuses, and Normalization

Searching by business criteria often involves subtle boundary details prone to bugs. The contract should define them clearly instead of letting each adapter guess.

### Time Intervals

Choose explicit time interval conventions. For example, `[fromInclusive, toExclusive)` includes the start timestamp and excludes the end timestamp. This convention allows stitching two consecutive intervals together without boundary overlap.

```java
public record TimeWindow(Instant fromInclusive, Instant toExclusive) {
    public TimeWindow {
        Objects.requireNonNull(fromInclusive, "fromInclusive");
        Objects.requireNonNull(toExclusive, "toExclusive");
        if (!fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("Invalid time window");
        }
    }
}
```

If the business operates on local calendar dates, specify the timezone or corresponding `BusinessDate`. Do not arbitrarily convert local dates to UTC and alter the meaning of "within the day".

### Statuses and Lifecycles

A criterion like "incomplete orders" may span multiple statuses. Teams should define status sets according to lifecycle rather than querying `status != COMPLETED` if statuses such as `CANCELLED`, `REJECTED`, or `EXPIRED` are not considered in-progress.

If a status group has a stable meaning, a value object or named specification such as `OrderAwaitingFulfillment` can be used. If it is merely a UI filter choice, it can remain in the query model.

### Normalizing Search Keys

If order numbers are case-insensitive, normalize consistently when constructing `OrderNumber` and when querying. If codes have leading zeros, do not parse them as integers and drop the zeros. When searching by name, agree on accent sensitivity, case sensitivity, and whitespace handling.

These rules should be decided within the bounded context and reflected in data types or contracts, not scattered across SQL queries.

## 8. Specification: Expressing Reusable Domain Criteria

When a business condition is used in multiple places, the Specification Pattern can be considered. A Specification describes a named condition that can be evaluated against a domain object or translated by an adapter into an appropriate query.

Conceptual example:

```java
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);
}

public final class EligibleForRenewal
        implements Specification<Subscription> {
    private final Instant renewalDate;

    public EligibleForRenewal(Instant renewalDate) {
        this.renewalDate = Objects.requireNonNull(renewalDate);
    }

    @Override
    public boolean isSatisfiedBy(Subscription subscription) {
        return subscription.canRenewAt(renewalDate);
    }
}
```

This is a specification evaluable on an already-loaded object. If the Repository needs to execute the condition in the database to avoid loading too many aggregates, the adapter can map the specification to an equivalent query. That mapping must preserve the exact same semantics as `isSatisfiedBy`.

An interface having only `isSatisfiedBy(T)` does not provide enough information to automatically translate arbitrary conditions into SQL. An adapter can optimize only if it recognizes specific specification types or has an expression/AST representation it understands. Without such a mechanism, objects must be loaded and evaluated in memory, which can be expensive. For practical database queries, domain-named methods or structured query criteria are often simpler and safer.

Do not place `JpaSpecification`, `Predicate<OrderEntity>`, `CriteriaBuilder`, SQL expressions, or an ORM query DSL into the domain contract. Those are infrastructure details. If a specification is merely a dynamic screen filter, it generally belongs in the application/query layer.

### Do Not Overuse Generic Specifications

An interface `findAll(Specification<T> specification)` looks flexible but can strip the contract of business expression. If callers can arbitrarily combine any fields, the Repository becomes a query engine and it becomes hard to see which criteria carry domain meaning.

Prefer methods with clear domain names. Use specifications when a condition is genuinely a reusable concept with a stable definition.

## 9. Separating Aggregate Repositories and Query Services

A system often needs both loading aggregates for modification and querying data for display. These two goals may require different contracts.

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    Optional<Order> findByOrderNumber(OrderNumber number);
    void save(Order order);
}

public interface OrderQueries {
    Page<OrderSummary> search(OrderSearch criteria);
    Optional<OrderDetailsView> findDetails(OrderId id);
}
```

`OrderRepository` returns aggregates for executing domain behavior. `OrderQueries` returns projections for reading, potentially combining multiple tables or bounded contexts with pagination and sorting.

### Why Can a Query Service Be Better?

- Avoids loading an entire aggregate just to display a few fields.
- Enables optimizing SQL for screens, reports, and full-text search.
- Can return DTOs/read models instead of domain entities.
- Keeps the aggregate Repository from accumulating dozens of query methods unrelated to business mutations.
- Allows lightweight CQRS without requiring separate databases or Event Sourcing.

If a query needs data from multiple bounded contexts, the read model can be updated from integration events or authorized data sources. A Repository of one context should not directly query internal tables of another context and call that a domain query.

### Pagination and Sorting

For large datasets, limit the number of returned items. `Page` includes total element counts but may require an extra count query; `Slice` only checks whether a next page exists; cursor/keyset pagination can be more stable and efficient on rapidly changing datasets.

Sort order must be explicitly defined. If multiple records share the same `createdAt`, add a stable secondary tie-breaker key such as ID to avoid duplicate or skipped items across pages. These details typically belong to the query contract, not aggregate invariants.

If you want the query port to stay independent of Spring Data, define application-owned types such as `PageResult<T>` or `SliceResult<T>` instead of returning framework `Page`/`Pageable` types directly. The adapter converts technical pagination types into application-owned result types.

## 10. Do Not Leak Persistence Details into the Contract

Repository contracts should use types and concepts of the bounded context. Avoid types that only make sense to a specific technology:

```java
// Do not put these details into the domain contract
Page<OrderEntity> findAll(Pageable pageable);
List<OrderEntity> findByCriteria(CriteriaBuilder builder);
Stream<OrderEntity> executeNativeQuery(String sql);
```

These types make the application or domain depend on ORM, persistence entities, and SQL structure. If technologies change, many upper layers may have to change along with them.

Transform them into contracts matching responsibilities:

```java
public interface OrderQueries {
    Page<OrderSummary> search(OrderSearch criteria);
}
```

The adapter can use Spring Data `Pageable`, JPA Criteria, or internal SQL, then convert results into `Page<OrderSummary>` or an application-defined pagination type. Callers see only their own stable contract.

### Avoid Returning Persistence Entities

Do not return `OrderJpaEntity` from a domain Repository. Persistence entities may carry lazy proxies, annotations, bidirectional relationships, and ORM state. Return properly reconstituted domain aggregates or appropriate projections.

## 11. Handling Not Found, Duplicate Data, and Invalid Criteria

These cases must be distinguished:

- **No results:** criteria are valid, but no aggregate matches.
- **Invalid criteria:** parameters violate definitions, such as an inverted date range or null ID.
- **Uniqueness violation:** the contract expects at most one result, yet persistence has multiple records.
- **Infrastructure error:** the database is unavailable or a query times out.
- **Insufficient permissions:** the caller is not authorized to access the aggregate even though it exists.

Do not collapse all of these into `Optional.empty()` or `null`. `Optional.empty()` is typically appropriate for a valid empty result; duplicate data or infrastructure failures should be represented separately so system errors are not masked.

### Who Is Responsible for Reporting Not Found?

The Repository can return `Optional.empty()`. The application service knows what the use case requires:

- For `GetOrderDetails`, a missing order may become `OrderNotFound`.
- For `CreateSubscription`, no current subscription may be the precondition for creating a new one.
- For `CheckExistingRegistration`, no result may simply mean `false`.

Do not force the Repository to decide HTTP semantics or user-facing messages. Controllers can map use case errors to HTTP 404, 409, or appropriate codes.

### existsBy Does Not Replace Uniqueness Constraints

A "check not exists then create" flow can suffer from race conditions: two requests both check and see nothing exists, then both create. `existsBy...` is useful only for early feedback; it does not protect uniqueness under concurrent updates.

If business rules require uniqueness, enforce unique constraints at persistence and handle write conflicts. Where possible, identifiers or reservations should be generated in a concurrency-safe manner.

## 12. Criteria Lookup Across Bounded Contexts

A Repository belongs to one bounded context and should only access models owned by that context. If a use case needs data owned by another context, use integration contracts, APIs, or authorized read models.

For example, `OrderRepository` should not directly join Accounting's internal `BillingAccount` table just to find orders with active billing accounts. Depending on requirements, you can:

- Call `BillingAccountProvider` or an application port to obtain authoritative status.
- Consume integration events to maintain a local projection.
- Build a query service combining published data while accepting the corresponding latency.

If a decision has immediate business consequences, do not rely on a potentially stale projection without a confirmation step with the owning context.

## 13. End-to-End Example: Finding Current Subscriptions and Searching Orders for Display

Suppose a subscription management system exists. A customer may have multiple subscriptions per product, but at most one current subscription per customer/product pair at any given point in time.

### Finding a Subscription for a Business Decision

The renewal use case needs to find the current subscription at processing time:

```java
public interface SubscriptionRepository {
    Optional<Subscription> findCurrentFor(
        CustomerId customerId,
        ProductId productId,
        Instant at
    );
}
```

Contract semantics:

- Returns `Optional.empty()` if there is no current subscription.
- Returns one aggregate if exactly one exists.
- If multiple aggregates satisfy the uniqueness condition, that is a data integrity error to be detected.
- `at` is the business point in time used to evaluate validity, not a timestamp chosen implicitly by the database.

The adapter might query `valid_from <= at` and `valid_to > at`, but column storage does not appear in the contract. If rules include the end date, the expression and parameter names must be adjusted accordingly.

The application service can use the result:

```java
Subscription subscription = subscriptions
    .findCurrentFor(customerId, productId, decisionTime)
    .orElseThrow(() -> new NoCurrentSubscriptionException(customerId, productId));

subscription.requestRenewal(decisionTime);
subscriptions.save(subscription);
```

The `Subscription` aggregate itself checks whether renewal is allowed. The Repository simply locates the right aggregate by criteria.

### Searching Orders for an Admin Screen

An admin screen needs to search orders for a customer, filtering by multiple statuses, date ranges, and pagination. This is a query service:

```java
public interface OrderQueries {
    Page<OrderSummary> search(OrderSearch criteria);
}
```

`OrderSummary` contains only display data. The adapter can optimize queries with indexes, joins, and projections. Results must not be used to modify order status directly; if staff choose to confirm an order, the application must load the aggregate via `OrderRepository` and call `order.confirm()`.

## 14. Testing Repository Contracts

Repository interfaces should be verified through adapter and use case tests.

### Adapter Testing

- Finds the exact aggregate by ID.
- Returns empty when absent.
- Finds by normalized natural key.
- Applies time boundaries and status filters accurately.
- Detects duplicate data when the contract expects uniqueness.
- Reconstitutes aggregates with valid invariants.
- Saves aggregates and reads back changes.
- Does not leak persistence entities or lazy proxies outside the adapter.

### Application Testing

- Not found is translated into the appropriate use case outcome.
- When found, the use case invokes the right aggregate behavior.
- Unauthorized callers cannot operate merely by knowing an ID.
- Multi-item lookup results have correct ordering and pagination per the contract.
- Persistence errors or timeouts are distinguished from not found.

### Testing Uniqueness Under Concurrency

For criteria requiring uniqueness, integration tests should confirm that unique constraints genuinely protect data when two create/update operations run concurrently. A unit test for `existsBy...` cannot prove that.

## 15. Common Mistakes

- **A single generic `findByCriteria` method for everything:** obscures what criteria mean and turns the Repository into a query engine.
- **Using untyped strings or UUIDs for all IDs:** makes it easy to mix up identifiers across aggregates.
- **Returning `null`:** forces callers to guess the absent case and invites `NullPointerException`.
- **Returning `List` when only one result is allowed:** hides duplicate data or lets callers arbitrarily pick the first element.
- **Using `findFirst` to hide uniqueness violations:** database order is not guaranteed and data violations go undetected.
- **Naming methods after column names:** leaks schema into the contract and makes persistence hard to evolve.
- **Putting `Pageable`, JPA Specification, or SQL in the domain:** ties the business layer to frameworks.
- **Using aggregate Repositories for all reports:** loads too many objects and bloats the interface.
- **Returning persistence entities:** leaks lazy loading and ORM details outside infrastructure.
- **Using `existsBy` to enforce uniqueness:** introduces race conditions when multiple requests create concurrently.
- **Failing to define time boundaries and timezones:** produces inconsistent results across adapters or environments.
- **Querying another context's data directly:** violates ownership and couples the model to internal structures.
- **Confusing not found with unauthorized:** can leak resource existence or create security vulnerabilities.

## 16. Process for Designing a Lookup Contract

When adding a lookup method, follow these steps:

1. **Identify caller intent:** does it need to load an aggregate for mutation or merely read data?
2. **Classify the question:** finding one specific aggregate by identity, finding by natural key, finding by business criteria, or querying for display?
3. **Confirm semantics:** define terms, scope, timestamps, statuses, and normalization rules.
4. **Determine cardinality:** zero/one, exactly one, many, or existence check only.
5. **Choose parameter types:** ID/value objects, domain parameters, or a named criteria object.
6. **Choose return type:** `Optional`, aggregate, list, page, projection, or boolean as appropriate.
7. **Name in business terms:** do not put column names, table names, or SQL into the contract.
8. **Identify ownership:** which bounded context owns the data and which source is authoritative?
9. **Define error cases:** distinguish not found, invalid criteria, duplicate data, unauthorized access, and infrastructure errors.
10. **Check uniqueness and concurrency:** use constraints or safe write mechanisms if business rules require it.
11. **Separate complex queries:** use query services/read models when projections, joins, pagination, or reporting are needed.
12. **Write contract tests:** verify the adapter preserves semantics and the use case handles outcomes properly.

## Review Checklist

- [ ] Repository is designed around the aggregate root.
- [ ] ID lookups use explicit identifier types.
- [ ] Natural keys have clear uniqueness rules and scopes.
- [ ] Lookup criteria have confirmed business definitions.
- [ ] Return types reflect the true cardinality.
- [ ] `null` or `findFirst` are not used to mask abnormal cases.
- [ ] Method names express domain meaning without leaking column names.
- [ ] Criteria objects are immutable and validate necessary structural invariants.
- [ ] Time boundaries, statuses, timezones, and normalization are clear.
- [ ] Reporting/display queries are separated from aggregate Repositories when appropriate.
- [ ] ORM types, SQL, or persistence entities are excluded from the contract.
- [ ] Data from other bounded contexts is accessed through authorized contracts.
- [ ] Uniqueness rules are enforced at persistence under concurrent updates.
- [ ] Not found, data integrity errors, access permissions, and infrastructure errors are distinguished.
- [ ] Adapters and use cases have appropriate tests.

## Conclusion

A Repository contract should clearly answer two questions: which specific aggregate is needed by identity, or which aggregates satisfy a defined business criterion? Identity lookups typically return zero or one aggregate; criteria lookups must clarify cardinality, point in time, statuses, and uniqueness rules. When the primary need is display, flexible search, or reporting, query services/read models keep Repositories focused on aggregate roots. Naming in domain language, choosing exact return types, and keeping persistence details inside adapters keep contracts stable, testable, and protective of bounded context boundaries.
