# Distinguishing Business Specifications from Database Query Criteria

## Why Distinguish the Two Types of Specifications?

In a business system, development teams often encounter questions that look similar:

- Is the customer eligible for free shipping?
- Find all orders placed by customer A last month.
- Is this order allowed to be cancelled in its current state?
- List paid orders that have not shipped yet, sorted by order date.

All of these can be expressed as true/false conditions or data filters. However, their purposes differ. The first and third questions involve **business rules**: they decide what is permitted or which conditions are considered satisfied. The second and fourth questions primarily serve **data querying**: they determine which records to retrieve, sort, and display.

In Domain-Driven Design (DDD), a **Specification** can encapsulate a meaningful business condition that can be evaluated and combined with other conditions. By contrast, database query criteria describe how to fetch a dataset for a screen, report, or read use case.

Both concepts may reference conditions like status, dates, or customer ID, yet they do not share the same responsibility. Mixing them can couple business rules to SQL/ORM, or turn data querying into an unnecessarily complex domain model.

After this lesson, learners will be able to:

- Distinguish a Domain Specification from Query Criteria and database query specifications.
- Identify which conditions express business policies and which merely serve data retrieval.
- Encapsulate business rules using Specifications when doing so clarifies the model.
- Design query criteria for filtering, sorting, pagination, and projections.
- Understand why Spring Data JPA's `Specification` is not automatically synonymous with DDD's Specification Pattern.
- Combine candidate querying with final rule verification inside the domain model.

## Two Different Questions: "Is It Valid?" vs. "Which Ones to Find?"

### Business Specifications Answer a Question of Meaning

A business specification describes a meaningful condition within the domain. It helps answer questions like:

- Is the customer eligible to join the promotional campaign?
- Can the order be cancelled under current policy?
- Does a transaction meet settlement conditions?
- Can the product be sold through this channel?

The result of the check can influence business decisions. The condition must be expressed in the language of domain experts and verified with concrete examples.

For example, "order qualifies for free shipping" may depend on order subtotal, delivery region, product category, and active campaigns. This is a policy. If the policy changes, business outcomes change even if database tables and UI screens remain unchanged.

### Query Criteria Answer a Question About a Dataset

Query Criteria describe the data a read use case wants to retrieve. They typically contain:

- Filters by customer, status, date range, or reference code.
- Search keywords.
- Sorting fields and ascending/descending direction.
- Current page, page size, or cursor.
- Fields to return (projection) for a screen or report.

For example, "find orders with status `PAID`, created last month, sorted newest first, return 20 rows" is a read requirement. It does not decide whether an order can be cancelled or whether a customer qualifies for a discount.

### Quick Comparison Table

| Criterion | Domain Specification | Query Criteria |
|---|---|---|
| Primary question | Is the business condition satisfied? | Which records should be retrieved or displayed? |
| Purpose | Support decisions or enforce policy | Fetch a dataset for a read use case |
| Language | Domain terminology and rules | Filter fields, date ranges, sort, page, projection |
| Ownership | Domain model or appropriate domain policy | Application/query layer and persistence adapter |
| Execution | Typically evaluated on domain objects or facts | Typically translated into SQL, Criteria API, search queries |
| Output | Satisfied/not satisfied, sometimes with reasons | List, page of data, count, or projection |
| When it changes | When business policy or rules change | When search needs, UI screens, or performance change |
| Example | `OrderCanBeCancelled` | `OrderSearchCriteria` |

A query criterion can contain conditions that resemble business rules, yet its goal remains retrieving data. Conversely, a business specification may be optimized to run against a database, yet that does not alter who owns its semantics.

## Domain Specifications in DDD

### Specifications Encapsulate a Named Condition

The Specification Pattern represents a condition as an object capable of testing a candidate. A simple interface can look like this:

```java
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);
}
```

Example: a policy determining whether an order qualifies for free shipping:

```java
import java.util.Objects;

public final class FreeShippingSpecification
        implements Specification<Order> {

    private final Money minimumOrderTotal;

    public FreeShippingSpecification(Money minimumOrderTotal) {
        this.minimumOrderTotal =
                Objects.requireNonNull(minimumOrderTotal);
    }

    @Override
    public boolean isSatisfiedBy(Order order) {
        Objects.requireNonNull(order, "order");

        return order.shippingAddress().isDomestic()
                && order.total().compareTo(minimumOrderTotal) >= 0
                && !order.containsRestrictedShippingItem();
    }
}
```

This example assumes `Order` exposes the domain information and `Money.compareTo()` only compares values with matching currencies. Conditions such as shipping region, minimum monetary threshold, and restricted item types must come from actual business policy. This Specification does not need to know whether data came from PostgreSQL, an API, or memory.

The name `FreeShippingSpecification` makes the condition discussable and testable. The application service can use it when deciding whether to apply the benefit; an aggregate or domain policy can invoke it when the rule must be enforced.

### When Should You Create a Dedicated Specification?

A simple condition used only once can live directly inside an entity or aggregate behavior. There is no need to create a class for every `if` statement.

A dedicated Specification is useful when:

- The condition has a business name and needs to be discussed as a concept.
- The condition is reused across multiple use cases or decisions.
- The condition can be combined with other conditions.
- The rule is complex enough to require independent testing and evolution.
- You want to separate policy from an entity without pushing policy into persistence.

Do not create a Specification solely to wrap a trivial expression such as `status == ACTIVE` if the new class adds no clarity to the model. Too many tiny or redundant classes force readers through extra layers just to understand a simple condition.

### Combining Specifications

Specifications can often be combined using AND, OR, and NOT. For instance, a customer receives an offer if they are an active member, meet minimum lifetime spend, and are not on an exclusion list.

```java
import java.util.Objects;

public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        Objects.requireNonNull(other, "other");
        return candidate -> this.isSatisfiedBy(candidate)
                && other.isSatisfiedBy(candidate);
    }

    default Specification<T> or(Specification<T> other) {
        Objects.requireNonNull(other, "other");
        return candidate -> this.isSatisfiedBy(candidate)
                || other.isSatisfiedBy(candidate);
    }

    default Specification<T> not() {
        return candidate -> !this.isSatisfiedBy(candidate);
    }
}
```

This is an extended version of the `Specification<T>` interface from the earlier example; in a real project, declare a single interface containing all required methods.

Composition example:

```java
Specification<Customer> activeMember = new ActiveMemberSpecification();
Specification<Customer> highValue = new MinimumLifetimeSpendSpecification(minimumSpend);
Specification<Customer> eligible = activeMember.and(highValue);

boolean canReceiveOffer = eligible.isSatisfiedBy(customer);
```

Composition is meaningful only when the specifications express the same kind of condition and share consistent input assumptions. Do not combine a query filter like "created in the last 30 days" into a membership policy if that timeframe only serves a search screen.

### Specifications Do Not Replace the Aggregate Root

A Specification answers a question about a condition. It does not grant authority to mutate state. For example, `OrderCanBeCancelled` can check whether the order's state permits cancellation. The behavior `order.cancel(reason)` must still enforce invariants when executing the state transition.

If you only check a Specification in the application layer and let another path update state arbitrarily, the rule can still be bypassed or hit race conditions. Condition checking and state mutation must reside inside the boundary responsible for protecting invariants. A Specification can be called inside that behavior if it makes the rule clearer.

### Specifications Can Return Reasons

A simple boolean interface suits standalone checks. Yet when users need to know why they are ineligible, returning `false` alone may not suffice.

An evaluation result can be used:

```java
import java.util.List;

public record SpecificationResult(
        boolean satisfied,
        List<String> reasons
) {
    public SpecificationResult {
        reasons = List.copyOf(reasons);
    }
}
```

In the domain model, reasons should use stable codes or types rather than locale-dependent display strings—for example, `INSUFFICIENT_ORDER_TOTAL`, `OUTSIDE_SERVICE_AREA`, or `RESTRICTED_ITEM`. The application layer can map those codes to user-appropriate messages.

Not every Specification needs to collect every failure. When a fast decision is sufficient, a boolean works fine. When multiple conditions need simultaneous explanation, design an intentional evaluation result and define reason ordering or priority.

## Query Criteria and Database Querying

### Query Criteria Describe Read Needs

A query criterion is typically a DTO or value object describing filters and retrieval options. It does not necessarily belong to the domain model because it usually serves a specific screen or report.

```java
import java.time.Instant;
import java.util.Set;
import java.util.UUID;

public record OrderSearchCriteria(
        UUID customerId,
        Set<String> statuses,
        Instant createdFrom,
        Instant createdTo,
        String keyword,
        int page,
        int size,
        String sortBy,
        boolean descending
) {
    public OrderSearchCriteria {
        statuses = statuses == null ? Set.of() : Set.copyOf(statuses);
        if (page < 0) {
            throw new IllegalArgumentException("page must be non-negative");
        }
        if (size < 1 || size > 200) {
            throw new IllegalArgumentException("size must be between 1 and 200");
        }
        if (createdFrom != null && createdTo != null
                && createdFrom.isAfter(createdTo)) {
            throw new IllegalArgumentException("Invalid creation time range");
        }
    }
}
```

This criteria object describes conditions for reading orders. `statuses`, date range, keyword, pagination, and sorting do not establish whether an order is valid. They merely constrain the returned result set. In production, `sortBy` should be mapped against an allowlist of fields rather than concatenating user strings into SQL.

A query port can return projections instead of full aggregates:

```java
public interface OrderQueries {
    Page<OrderSummary> search(OrderSearchCriteria criteria);
}
```

`OrderSummary` may hold only order ID, customer name, status, total amount, and order timestamp. Listing orders does not require loading entire aggregates with nested relationships.

### Persistence Adapters Translate Criteria to SQL

An infrastructure adapter translates criteria into a database-specific query. Illustrative SQL example:

```sql
SELECT id, customer_id, status, total_amount, currency, created_at
FROM orders
WHERE (:customer_id IS NULL OR customer_id = :customer_id)
  AND (:created_from IS NULL OR created_at >= :created_from)
  AND (:created_to IS NULL OR created_at < :created_to)
  AND (COALESCE(:status_count, 0) = 0 OR status IN (:statuses))
ORDER BY created_at DESC
LIMIT :limit OFFSET :offset;
```

This is illustrative parameterized SQL; list binding syntax and null parameter handling differ across drivers and ORMs. In production systems, build queries dynamically or use a query builder to avoid unnecessary conditional branches and help the query planner use indexes effectively. Always use bind parameters for user inputs; never concatenate user strings directly into SQL.

A query adapter can optimize via indexes, partitioning, full-text search, projections, or read replicas. Those choices do not alter business semantics because they belong to how read requirements are fulfilled.

### Query Criteria Can Contain Business-Like Conditions

For example, an admin screen wants to list orders "eligible for refund." If that eligibility is a business policy governing refunds, do not merely write a SQL filter and treat every returned row as authorized for refund. The query can find **candidates** based on stored columns, while the use case re-verifies the policy via the domain model before performing the action.

Conversely, if a screen only needs to filter orders by `status = COMPLETED` for display, that is query criteria. There is no need to create `CompletedOrderSpecification` in the domain just to replace a simple read filter.

## Do Not Confuse DDD's Specification Pattern with Spring Data JPA Specification

The name `Specification` appears across libraries. A frequent source of confusion is Spring Data JPA's `org.springframework.data.jpa.domain.Specification<T>`.

A Spring Data JPA Specification describes a predicate over the persistence model and usually translates into Criteria API/SQL conditions. It is a querying tool. Having the name `Specification` does not automatically make it a Domain Specification.

| Aspect | Domain Specification | Spring Data JPA Specification |
|---|---|---|
| Input | Domain objects or domain facts | JPA `Root`, `CriteriaQuery`, `CriteriaBuilder` |
| Meaning | Business policy / condition | Predicate for querying persistence entities |
| ORM dependency | Should have none | Depends on JPA |
| Testable without DB | Usually yes | Usually requires JPA context or adapter tests |
| Example | `CustomerEligibleForOffer` | `OrderEntity` with `status = PAID` |

Spring Data JPA example:

```java
import org.springframework.data.jpa.domain.Specification;

public final class OrderEntitySpecifications {
    private OrderEntitySpecifications() {}

    public static Specification<OrderEntity> hasStatus(OrderStatus status) {
        return (root, query, cb) -> cb.equal(root.get("status"), status);
    }
}
```

This is a query specification for `OrderEntity`. It helps build composable queries without loading all entities into memory. It should not become the place deciding policies such as "can this order be cancelled?" if that policy must be protected by the domain model.

If a project uses Spring Data JPA, both types can coexist:

- Domain Specifications in `domain` to express business rules.
- JPA Specifications in `infrastructure` to translate query criteria into SQL.

Use clear package and class names such as `domain.specification` and `persistence.query` to avoid confusion. Never bring JPA `Specification` types into aggregates or domain services.

## A Single Requirement May Involve Both Kinds of Specifications

Consider the use case: "staff searches for cancellable orders and cancels one according to policy."

### Query Side: Finding Candidates

The screen filters orders by customer, status, and order date. `OrderSearchCriteria` is translated into SQL to fetch a page of `OrderSummary`. It may filter only `PLACED` orders to narrow down candidates.

### Domain Side: Deciding Whether Cancellation Is Allowed

When staff selects an order, the application service loads the `Order` aggregate by ID. The behavior `order.cancel(reason, actor)` checks current state, timing, permissions, or applicable policies and executes the transition if valid. If helpful, `OrderCanBeCancelledSpecification` encapsulates the named condition and is invoked inside that behavior.

An order in `PLACED` status might still be non-cancellable if a processing cutoff has passed, an irrevocable shipment request exists, or the order type follows a separate policy. Thus, the query filter `status = PLACED` only finds candidates; it does not replace the business decision.

```mermaid
sequenceDiagram
    actor Staff as Staff
    participant UI as Admin Screen
    participant Query as OrderQueries
    participant DB as Database
    participant App as CancelOrderHandler
    participant Repo as OrderRepository
    Staff->>UI: Search orders for review
    UI->>Query: search(OrderSearchCriteria)
    Query->>DB: SELECT with filter/sort/page
    DB-->>Query: OrderSummary page
    Query-->>UI: Candidate list
    Staff->>UI: Select order and request cancellation
    UI->>App: CancelOrder(orderId, reason)
    App->>Repo: get(orderId)
    Repo-->>App: Order aggregate
    App->>App: order.cancel(reason, actor)
    App-->>UI: Business outcome
```

The diagram separates searching from the cancellation decision. If state changes between search time and cancellation time, the aggregate must re-check conditions against the latest state; optimistic locking may be needed to handle concurrent updates.

## When Can a Domain Specification Be Translated into a Query?

Some specifications have simple, purely data-based expressions that can run both on in-memory objects and in the database. For example, "orders with total >= 1,000,000" can be written in either Java or SQL.

However, translating a Domain Specification into a query is safe only when both execution modes share identical semantics. Consider:

- `NULL` in SQL uses three-valued logic (`TRUE`, `FALSE`, `UNKNOWN`), unlike Java booleans.
- String comparisons can differ due to collation, case sensitivity, accents, and normalization.
- Timezones and timestamp precision can cause differences at time boundaries.
- Currencies, scale, and rounding can make monetary comparisons diverge.
- Many-to-many relationships and joins can duplicate rows or skew pagination.
- Data can change between query time and action execution time.

If the same rule must run across multiple data sources, consider representing the rule as an expression tree or intermediate model translatable to different backends. This architectural choice carries complexity cost; adopt it only when genuinely needed and backed by tests proving equivalence across execution modes.

For critical decisions, a query can narrow candidates while the aggregate still enforces invariants at write time. Never rely on a stale query result to authorize state transitions.

## Where Each Type Belongs in Architecture

A common separation of responsibilities:

| Component | Responsibility | Example |
|---|---|---|
| Entity/Aggregate | Protect invariants and object behavior | `order.cancel()` |
| Domain Specification/Policy | Express named, reusable business conditions | `FreeShippingSpecification` |
| Application Service | Orchestrate use cases and load required data | `CancelOrderHandler` |
| Query Criteria | Describe filters and retrieval options | `OrderSearchCriteria` |
| Query Service/Port | Provide read data or projections | `OrderQueries.search()` |
| Persistence Adapter | Translate criteria into SQL/Criteria API/search query | `JpaOrderQueries` |

Not every project needs all of these classes. For small use cases, a query handler can construct criteria and call a read repository directly. For simple rules, the aggregate can check directly without a separate Specification. Structure should match actual complexity.

## Testing Business Specifications and Query Criteria

### Testing Domain Specifications

Domain Specifications should be tested with domain objects or domain facts, without a database when rules do not depend on external sources.

```java
class FreeShippingSpecificationTest {
    @Test
    void satisfiesWhenDomesticAndAboveMinimum() {
        Order order = anOrder()
                .withDomesticAddress()
                .withTotal(money("1_500_000", "VND"))
                .build();

        Specification<Order> specification =
                new FreeShippingSpecification(money("1_000_000", "VND"));

        assertTrue(specification.isSatisfiedBy(order));
    }

    @Test
    void rejectsWhenBelowMinimum() {
        Order order = anOrder()
                .withDomesticAddress()
                .withTotal(money("500_000", "VND"))
                .build();

        Specification<Order> specification =
                new FreeShippingSpecification(money("1_000_000", "VND"));

        assertFalse(specification.isSatisfiedBy(order));
    }
}
```

The builder and `money()` function are illustrative helpers. Tests should cover boundaries like exact minimum threshold, currency mismatches, out-of-region addresses, and restricted items. If the Specification returns reasons, assert reason codes rather than translated message strings.

### Testing Query Criteria and Adapters

Query criteria can be unit tested for validation of page, size, and date ranges. Persistence adapters need integration tests against a real or compatible database engine to verify:

- Results when one or more filters are omitted.
- Handling empty status sets.
- Start/end time boundaries and timezones.
- Deterministic sorting when multiple records share the same timestamp.
- Pagination without unexpected duplicates or skipped rows.
- Projections returning the right fields without loading unnecessary object graphs.

Never test a query solely by mocking a repository and assuming the SQL is correct. Differences around nulls, collations, joins, and pagination typically surface only against a real database.

## Common Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Using query filters to make business decisions | Filtered records are mistakenly treated as valid | Verify rules in the domain model at action time |
| Putting SQL or JPA Criteria inside Domain Specifications | Domain couples to persistence and becomes hard to test | Keep domain rules independent; translate queries in adapters |
| Creating Specifications for every tiny expression | Class explosion and harder-to-follow code | Extract only when named, reused, or notably complex |
| Treating Spring Data JPA Specification as Domain Specification | Mixes query predicates with domain policies | Separate naming and packages clearly |
| Putting pagination and sorting in Domain Specifications | Domain model depends on UI screen needs | Place them in Query Criteria |
| Querying candidates and trusting data stays valid at write time | Risk of race conditions | Load the aggregate and re-check invariants during write behavior |
| Translating rules to SQL without checking semantics | Java and DB can produce different answers | Test equivalence for nulls, timestamps, money, and strings |
| Using aggregate repositories for all reports | Loads excessive entities and associations | Use dedicated query services and projections |
| Letting query criteria enforce access permissions | Risk of leaking data when filters are omitted or tampered | Enforce authorization at the application/security boundary |

## Process for Classifying a New Condition

When receiving a requirement containing a condition, follow these steps:

1. **Rephrase as a question:** Is the condition deciding whether something is permitted/eligible, or simply selecting records to display?
2. **Identify the owner:** Can a domain expert explain and modify this condition, or does it stem from a screen's search requirement?
3. **Identify evaluation timing:** Is it checked when listing items, when the user triggers an action, or inside the state-changing transaction?
4. **Identify required data:** Does it require aggregates, value objects, cross-context facts, or merely columns in a table?
5. **Choose placement:** Domain Specification/Policy for business rules; Query Criteria for read filters; aggregate methods for simple internal invariants.
6. **Protect the write path:** If the condition affects a write decision, ensure it is re-evaluated inside the invariant-protecting boundary with proper concurrency control.
7. **Write tests:** Test domain rules with business examples and query adapters against the database.

## Review Checklist

- [ ] Determined whether the condition is a business rule or a query criterion.
- [ ] Domain Specifications have names expressing meaning in domain language.
- [ ] Domain Specifications do not depend on SQL, ORMs, or repositories without explicit architectural justification.
- [ ] Simple rules are not over-abstracted into unnecessary classes.
- [ ] Query Criteria contain only filters, sorting, pagination, and projections needed for read use cases.
- [ ] Query adapters use bind parameters and validate allowed sort fields.
- [ ] DDD `Specification` is kept distinct from Spring Data JPA `Specification`.
- [ ] Candidate query results are not treated as final proof for write decisions.
- [ ] Aggregates protect invariants at state-transition time.
- [ ] Semantic differences between Java and SQL (nulls, time, strings, money, joins) are accounted for.
- [ ] Domain rules and query adapters each have appropriate tests.

## Conclusion

Business specifications and query criteria may use similar conditional expressions, yet they answer two fundamentally different questions. A Domain Specification expresses a meaningful domain policy or condition; Query Criteria describe which dataset to retrieve, sort, and paginate. Keeping these two responsibilities separate keeps the domain model independent of databases, makes queries easier to optimize, and ensures critical decisions remain protected inside aggregates. Even when a query identifies candidates, let the domain model re-verify the rules when executing the action.
