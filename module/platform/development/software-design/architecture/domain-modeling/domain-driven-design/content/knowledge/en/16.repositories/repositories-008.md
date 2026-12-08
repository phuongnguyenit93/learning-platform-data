# Implementing In-Memory Repositories for Testing and Their Limitations

In Domain-Driven Design (DDD), a Repository provides access to Aggregates as a collection of business objects. The application needs to load an Aggregate by identifier or save its changes, without needing to know whether data lives in PostgreSQL, MySQL, MongoDB, or another storage system. This abstraction also enables using a lightweight implementation during testing.

An **InMemory Repository** is an implementation storing Aggregates in memory, typically using a `Map` or collection. It implements the same interface as the real repository without connecting to a database. As a result, Application Service tests can run fast, focus on use case flow, and avoid booting infrastructure.

However, replacing a database with memory only changes how data is stored. It does not reproduce the full behavior of a database management system. An InMemory Repository does not verify SQL, ORM mappings, transactions, constraints, concurrent locking, or production database differences. To achieve reliable tests, you must understand what can be verified with an in-memory fake and what still requires testing with a real persistence adapter.

## 1. Repositories in DDD Are Aggregate Access Boundaries

Repositories are usually defined for Aggregate Roots. They allow the Application to load or save an Aggregate without depending on concrete storage details.

For example, Ordering needs to load and save `Order`:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

This interface expresses the needs of the Ordering model. It uses `Order` and `OrderId` without exposing SQL tables, JPA entities, ORM sessions, or database connections.

An Application Service uses that contract:

```java
public class PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderUseCase(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public void handle(PlaceOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        order.place();
        orders.save(order);
    }
}
```

The use case cares only about finding `Order`, invoking domain behavior, and saving the result. The concrete implementation is supplied at the composition root or via dependency injection.

### 1.1. A Repository Is Not a Generic Mirror of the Database

A DDD repository does not need to expose every CRUD capability of a database. It should express operations meaningful to the Aggregate and use cases.

For example, the following methods may fit if business rules truly need them:

- `findById(OrderId id)` to load an `Order`.
- `save(Order order)` to save Aggregate state.
- `findOpenOrdersFor(CustomerId customerId)` if this query belongs to the repository per module design.

Methods such as `executeSql`, `getConnection`, `saveAnyEntity`, or `findAllTables` leak persistence details and strip the abstraction of domain language.

Not every read query must go through a Repository. For search screens, reports, or aggregated lists, a Query Service or Read Model may be more appropriate. This article focuses on repositories that load/save Aggregates and in-memory implementations for testing.

### 1.2. Why Support Multiple Implementations?

| Implementation | Purpose | Where Used |
|---|---|---|
| JPA / JDBC Repository | Read and write data via a database | Production runtime and integration tests |
| InMemory Repository | Store Aggregates in an in-memory collection | Unit tests or application tests |
| Remote / API Adapter | Access data via another service if architecture requires | Corresponding integration environment |

Swappability is the result of designing a stable contract. If the application depends directly on `JpaRepository`, it cannot switch to an InMemory Repository without changing calling code.

## 2. What Is an InMemory Repository?

An InMemory Repository is a class implementing the repository abstraction using data structures residing in RAM. For instance, a `Map<OrderId, Order>` can store Aggregates by identifier.

Common characteristics:

- Requires no database server or network connection.
- Creates test data directly inside tests.
- Looks up by ID quickly and simply.
- Can be instantiated fresh per test for data isolation.
- Makes state easy to inspect after a use case runs.
- Does not fully simulate transactions, constraints, query planners, or real database concurrency.

An InMemory Repository is typically a **Fake** among test doubles: it has a working implementation at a simplified level rather than returning fixed canned outputs.

### 2.1. Distinguishing Fake, Stub, and Mock

Test doubles can stand in for dependencies in a test, yet serve different purposes.

| Kind | Behavior | Example |
|---|---|---|
| Fake | Working implementation, simpler than production | `InMemoryOrderRepository` storing `Order` in a `Map` |
| Stub | Returns pre-configured data to test a scenario | Repository always returning one specific `Order` |
| Mock | Records or verifies expected interactions | Verifying `save(order)` was called once |

An InMemory Repository is a Fake because it genuinely stores and retrieves data within its scope. A Stub might return an existing `Order` without simulating saves. A Mock can verify that an Application Service called the right dependency, though it often couples tests to interaction details.

Choose test doubles by testing goal:

- Testing `Order` invariants: no repository needed.
- Testing a use case mutating and saving `Order`: a Fake usually fits well.
- Testing handling when `Order` is missing: either a Stub or a Fake works.
- Testing a critical interaction with an external port: a Mock can help.
- Testing SQL and mapping: a real persistence adapter is required.

### 2.2. An InMemory Repository Is Not an In-Memory Database

These two concepts are easily confused:

- **InMemory Repository** is a repository implementation storing objects in program collections.
- **In-memory database** is a database management system running in memory that still executes SQL, constraints, transactions, and engine behaviors.

A `HashMap` does not execute SQL. H2 running in memory is still a database with a SQL parser, schema, transactions, and a JDBC driver. Even so, H2 can still differ from PostgreSQL or MySQL in data types, syntax, locking, and specific behaviors.

Thus, testing with an InMemory Repository and testing with an in-memory database are two distinct test levels.

## 3. Implementing a Basic InMemory Repository in Java

Suppose the domain has `OrderId` as a Value Object and `Order` as an Aggregate Root. We need a simple implementation of the `OrderRepository` interface.

### 3.1. Defining the Identifier and Repository Contract

```java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

The contract must be clear:

- `findById` returns `Optional.empty()` when no `Order` exists.
- `save` inserts a new `Order` or saves new state of an existing `Order`, per module-agreed semantics.
- The `Order`'s identifier does not change during saving.
- The Repository does not itself enforce order placement, cancellation, or confirmation rules; those behaviors belong to the Aggregate.

If `save` in a system updates only existing records, or the interface separates `add` and `update`, the InMemory implementation must follow that exact contract. Method names alone are not enough to infer semantics.

### 3.2. Implementing with a Map

A minimal version:

```java
public final class InMemoryOrderRepository
        implements OrderRepository {

    private final Map<OrderId, Order> store = new HashMap<>();

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(store.get(id));
    }

    @Override
    public void save(Order order) {
        store.put(order.id(), order);
    }
}
```

This implementation illustrates the core idea well: identifier as key, Aggregate as value. However, it has an important limitation: the `Map` holds the exact same object reference passed in.

If a test calls `save(order)` and later mutates `order` without calling `save` again, a subsequent `findById` will still see the mutation because the repository and test share the same object in memory. Real databases do not automatically reflect mutations made to a Java object detached from a persistence context. An overly naive fake can therefore hide bugs that ORM tests would catch.

### 3.3. Avoiding Shared Mutable References

If you want the fake to mirror save/load semantics more closely, copy on save and on read. The example below assumes the Aggregate has a `copy()` method performing a deep copy of mutable members while preserving identity:

```java
public final class InMemoryOrderRepository
        implements OrderRepository {

    private final Map<OrderId, Order> store = new HashMap<>();

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(store.get(id))
            .map(Order::copy);
    }

    @Override
    public void save(Order order) {
        store.put(order.id(), order.copy());
    }
}
```

This prevents external mutations after saving from silently altering stored fake data; each read also returns a separate instance. It aligns much closer to reloading an Aggregate from persistence.

However, `copy()` must deep-copy mutable members. Copying only the collection while sharing mutable child objects leaves aliasing bugs behind. Immutable Value Objects can be shared safely.

Another option is storing an intermediate snapshot and reconstituting the Aggregate on read. For complex Aggregates, snapshots provide explicit control over persisted data. Mappers must reconstitute the Aggregate in a valid state; avoid calling creation constructors if they trigger behaviors or events meant only for brand-new Aggregates.

### 3.4. Snapshot Example for a Fake

```java
public record StoredOrder(
    OrderId id,
    OrderStatus status,
    List<StoredOrderLine> lines
) {}

public record StoredOrderLine(
    ProductId productId,
    int quantity,
    Money unitPrice
) {}
```

The repository converts between the Aggregate and the snapshot:

```java
public final class InMemoryOrderRepository
        implements OrderRepository {

    private final Map<OrderId, StoredOrder> store = new HashMap<>();

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(store.get(id))
            .map(OrderMapper::toDomain);
    }

    @Override
    public void save(Order order) {
        store.put(order.id(), OrderMapper.toStored(order));
    }
}
```

Here the snapshot is the fake's internal representation. If the production repository also uses a separate persistence model, its corresponding mapper must be tested via integration tests with the real adapter.

## 4. Using InMemory Repositories in Application Service Tests

The most common goal is verifying that a use case coordinates Aggregates and repositories properly.

### 4.1. Preparing Initial Data

Use a factory or test data builder to construct a valid `Order`:

```java
Order order = Order.draft(
    new OrderId(UUID.randomUUID()),
    List.of(
        OrderLine.of(
            new ProductId("SKU-100"),
            2,
            Money.of("120000", "VND")
        )
    )
);
```

Test fixtures should be created via meaningful factories or builders rather than directly setting private fields. This ensures fixtures respect invariants just like the application.

### 4.2. Verifying That the Use Case Persists State After Processing

```java
class PlaceOrderUseCaseTest {

    private InMemoryOrderRepository orders;
    private PlaceOrderUseCase useCase;

    @BeforeEach
    void setUp() {
        orders = new InMemoryOrderRepository();
        useCase = new PlaceOrderUseCase(orders);
    }

    @Test
    void placesAndPersistsOrder() {
        OrderId id = new OrderId(UUID.randomUUID());
        Order order = TestOrders.draftWithOneLine(id);
        orders.save(order);

        useCase.handle(new PlaceOrderCommand(id));

        Order saved = orders.findById(id).orElseThrow();

        assertEquals(OrderStatus.PLACED, saved.status());
    }
}
```

This test verifies the Application flow: the use case looks up `Order`, invokes placement behavior, and saves the Aggregate. It needs no database to verify that orchestration responsibility.

If the repository returned the same mutable reference, the test could still pass even if the use case forgot to call `save`. That is why copying/snapshotting or adding save-verification tests matters. Fakes should avoid masking important contract bugs.

### 4.3. Verifying the Missing-Aggregate Case

```java
@Test
void failsWhenOrderDoesNotExist() {
    OrderId missingId = new OrderId(UUID.randomUUID());

    assertThrows(
        OrderNotFoundException.class,
        () -> useCase.handle(new PlaceOrderCommand(missingId))
    );
}
```

This case tests how the use case reacts to `Optional.empty()`. Mocking the whole repository is unnecessary when the fake already supports ID lookup.

### 4.4. Verifying Invariants Directly on the Aggregate

A domain test should test `Order` without going through a repository:

```java
@Test
void cannotPlaceAnEmptyOrder() {
    Order order = Order.draft(
        new OrderId(UUID.randomUUID()),
        List.of()
    );

    assertThrows(
        InvalidOrderException.class,
        order::place
    );
}
```

This test verifies rules belonging to `Order`. Using an InMemory Repository here adds no value when the goal is solely testing invariants.

## 5. Keeping Contracts Consistent Between Fake and Real Repositories

An InMemory Repository is only valuable when it honors the contract the application relies upon. If the fake and production adapter have differing semantics, tests can pass while the real application fails.

### 5.1. Specify Semantics for Every Method

For each repository method, define:

- When data is absent, does it return `Optional.empty()`, null, or throw an exception?
- Is `save` insert, update, or upsert?
- When an ID collides, is the behavior overwrite or error?
- Is result ordering guaranteed?
- Which index base does pagination use and what limits apply?
- Is saving an Aggregate in an invalid state allowed?
- Is deletion physical, soft delete, or marking inactive?
- Which error types are persistence failures translated to at the boundary?

The fake should not invent convenient shortcuts when the production contract specifies otherwise.

### 5.2. Checking Uniqueness Rules

If the repository contract requires a unique order number, the fake may need duplicate detection. Still, identify whether uniqueness belongs to domain or persistence:

- If order numbers must be unique by business rule, the domain can model the identifier and the application can check it.
- If the database has a unique index protecting uniqueness under concurrent load, a `Map`-based fake alone does not test race conditions.
- If two concurrent requests create the same code, the real database needs constraints or synchronization so only one succeeds.

A check inside a `Map` can simulate duplicate rejection sequentially, but cannot prove safe uniqueness across concurrent transactions.

### 5.3. Checking Query Semantics

If a repository provides queries by status or timestamp, the fake must apply the same predicates and ordering required by the contract.

For example, the contract might require recent orders sorted by `createdAt` descending. `HashMap.values()` guarantees no order. If the fake returns nondeterministic ordering, tests can become flaky or miss sorting bugs.

Sort explicitly inside the fake when ordering is part of the contract:

```java
return store.values().stream()
    .filter(order -> order.customerId().equals(customerId))
    .sorted(Comparator.comparing(Order::createdAt).reversed())
    .limit(limit)
    .map(Order::copy)
    .toList();
```

If the contract does not promise ordering, tests should not depend on accidental collection order.

### 5.4. Separating Domain Errors from Persistence Errors

An Aggregate rejecting behavior due to an invalid invariant is a domain error. A database rejecting a write due to connection loss, timeout, or constraint violation is a persistence or infrastructure error.

An InMemory Repository can simulate predefined errors to test how Application Services react. However, do not collapse every error into a generic `IllegalStateException` or assume database exceptions mirror domain errors.

The application handles outcomes per the contract; the real adapter is responsible for translating technical errors at the boundary.

## 6. Contract Tests Across Multiple Implementations

One way to reduce drift is writing a single contract test suite and running it against each repository implementation.

For example, an abstract test class defines mandatory behaviors:

```java
abstract class OrderRepositoryContractTest {

    protected abstract OrderRepository newRepository();

    @Test
    void returnsEmptyWhenOrderIsMissing() {
        OrderRepository repository = newRepository();

        assertTrue(
            repository.findById(
                new OrderId(UUID.randomUUID())
            ).isEmpty()
        );
    }

    @Test
    void savesAndFindsOrderById() {
        OrderRepository repository = newRepository();
        Order order = TestOrders.draftWithOneLine(
            new OrderId(UUID.randomUUID())
        );

        repository.save(order);

        Order loaded = repository.findById(order.id())
            .orElseThrow();

        assertEquals(order.id(), loaded.id());
        assertEquals(order.status(), loaded.status());
    }
}
```

The InMemory implementation can extend the contract test suite:

```java
class InMemoryOrderRepositoryTest
        extends OrderRepositoryContractTest {

    @Override
    protected OrderRepository newRepository() {
        return new InMemoryOrderRepository();
    }
}
```

The production adapter can also run the same contract tests, though it needs database setup and cleanup between tests. With JPA/JDBC, those tests are usually integration tests.

Contract tests help catch basic semantic divergence across implementations. They do not replace dedicated tests for SQL, transactions, mapping, or adapter-specific behavior.

### 6.1. What Should Contract Tests Verify?

Depending on the repository contract, tests can verify:

- Finding existing IDs and missing IDs.
- Saving a new Aggregate and reloading it.
- Updating an existing Aggregate.
- Behavior when IDs or business keys collide.
- Ordering and pagination when promised by the contract.
- Not exposing the same mutable reference across reads.
- Handling deactivated states or records per agreed rules.

Checks for locking, isolation, SQL dialects, schemas, and indexes belong in integration tests of the real adapter.

## 7. Limitations of InMemory Repositories

InMemory Repositories speed up tests, yet their environment differs from real databases.

### 7.1. Does Not Verify SQL and ORM Mappings

A fake executes no SQL and uses no ORM. It cannot catch:

- Broken JPQL or SQL.
- Misspelled column names or wrong relationship mappings.
- Incompatible column types.
- Broken ORM constructors or converters.
- Lazy loading failures outside transactions.
- Native queries failing on a specific database dialect.
- Schema migrations missing columns or indexes.

These issues require testing the adapter against the target database.

### 7.2. Does Not Verify Real Transactions and Rollbacks

A `Map` has no transactions in the database sense. If a use case saves multiple Aggregates and a later operation fails, earlier writes may remain in the `Map`.

A fake can build simple snapshot/rollback logic, yet that tests only the team's fake implementation. It does not prove that the real transaction manager, propagation, isolation, or database rollback works.

To verify atomicity, run integration tests with the real persistence adapter and inspect state after a failure occurs.

### 7.3. Does Not Verify Locking and Concurrency Handling

Real databases can use optimistic locking, pessimistic locking, version columns, or other concurrency mechanisms. A plain `HashMap` does not simulate those guarantees.

Even `ConcurrentHashMap` is not equivalent to database transactions. It provides only thread-safe individual collection operations, not invariant protection across multiple records or multi-step operations.

Scenarios such as two users claiming the last stock item, two transactions updating the same `Order`, or two requests creating the same business key must be tested with a real database and real concurrency.

### 7.4. Does Not Automatically Enforce Constraints and Referential Integrity

Databases can enforce:

- `NOT NULL`.
- `UNIQUE`.
- `FOREIGN KEY`.
- `CHECK` constraints.
- Referential integrity.
- Schema-level cascades.

A fake enforces only what its code explicitly checks. Unless written manually, missing fields or orphaned references can be saved when a real database would reject them.

Do not confuse domain invariants with eliminating database constraints. Some rules belong in the domain; some data constraints need extra protection in the database, especially with concurrent writers.

### 7.5. Differences in Data Types and Comparisons

Databases handle collation, case sensitivity, diacritics, nulls, decimal precision, timestamps, and timezones according to their own rules. Java collections compare using `equals()` or written comparators.

For example, case-insensitive search might work in a database with a particular collation yet fail in a fake using `String.equals`. Conversely, a fake might accept two values that a database unique index treats as duplicates.

Monetary values, decimal precision, timestamps, and normalization rules must be verified on the real adapter.

### 7.6. Does Not Verify Real Pagination and Query Performance

A `Map` filters all data in memory. Databases have indexes, query planners, resource limits, and I/O costs. Fakes do not detect:

- N+1 queries.
- Missing indexes.
- Full table scans.
- Excessively expensive joins.
- Unstable pagination when data changes.
- Queries behaving differently at large scale.

Tests with fakes verify filtering logic at a simple level, not persistence query performance.

### 7.7. Does Not Verify Schema Migrations and Legacy Data

Fakes usually construct data directly from current objects. They do not run across old schemas, migrations, or historical data that may omit fields or hold values no longer valid.

Schema changes must be verified by migration tests or integration tests against real databases. A strategy for handling historical data when domain models evolve is also needed.

### 7.8. Summary of Verification Scope

| Aspect | InMemory Repository | Real Database Repository |
|---|---|---|
| Use case orchestration | Suitable | Suitable |
| Interaction via repository contract | Suitable | Suitable |
| Aggregate invariants | Testable directly without repository | Testable through persistence flow |
| SQL and ORM mapping | Not verified | Yes |
| Transactions and rollbacks | Not fully simulated | Yes |
| Unique/FK/check constraints | Only if fake manually implements | Yes |
| Locking and concurrency | Not equivalent | Yes |
| Collation, decimals, timezones | Not equivalent | Yes |
| Query plans and indexes | Not verified | Yes |
| Schema migrations | Not verified | Yes |
| Use case test speed | Typically fast | Typically slower |

## 8. When Should You Use an InMemory Repository?

An InMemory Repository is suitable when the goal is testing application logic in a simple environment without depending on a persistence engine.

Commonly useful scenarios:

- Verifying Application Services call repositories and domain behaviors properly.
- Testing a use case spanning multiple simulated Aggregates without SQL.
- Building fast test fixtures.
- Running many small tests with isolated data.
- Prototyping or teaching examples.
- Verifying basic repository contracts.

Do not treat it as sole proof that the persistence adapter works. If the application uses a relational database, maintain an integration test suite running against the engine matching production.

### 8.1. Not Every Test Needs a Fake Repository

Some tests can invoke Aggregates directly:

```java
@Test
void orderRejectsInvalidTransition() {
    Order order = TestOrders.placed();

    assertThrows(
        InvalidOrderTransitionException.class,
        order::place
    );
}
```

Some tests need to verify application orchestration, where a fake repository shines. Some tests need to verify SQL or transactions, where a real database is required. Pick the tool matching the question the test must answer.

### 8.2. Avoid Testing the Entire Application Only with InMemory Repositories

If every test uses fakes, integration bugs may surface only upon deployment. For example, code might assume the database returns a deterministic order when the real SQL query lacks `ORDER BY`. Or the fake might permit saving duplicate business keys while the database rejects them.

A balanced test suite typically includes:

- Many unit tests for the domain model.
- Application tests using fakes or stubs at appropriate boundaries.
- Contract tests for repository abstractions.
- Integration tests for persistence adapters with a real database.
- A few end-to-end tests for critical flows.

## 9. Designing InMemory Repositories for Stable Tests

A good fake should be simple yet have clear semantics. There is no need to build a miniature database.

### 9.1. Give Each Test Its Own Repository

Create a fresh instance in `@BeforeEach` or a per-test fixture. Avoid static `Map`s or singletons sharing data across tests.

If leftover data remains from an earlier test, outcomes become order-dependent. Parallel tests may overwrite each other's data. Fixture isolation is a foundational requirement for reliable tests.

### 9.2. Provide Test Helpers Without Expanding Production Contracts

You can add methods like `clear()` or `size()` on the fake class itself to assist tests. Do not add them to the `OrderRepository` interface unless the application has a business need for them.

For example:

```java
public void clear() {
    store.clear();
}

public int size() {
    return store.size();
}
```

These helpers are test utilities. Never let production code depend on them.

### 9.3. Avoid Implementing Too Many Database Features

Do not build a query language, transaction manager, indexes, or locking engine inside a fake. The more a fake tries to mimic a database, the more complex it gets and the more subtly it can diverge from the real database.

Implement only what the Application contract requires. Important persistence semantics should be tested via corresponding contract tests and integration tests.

### 9.4. Use Test Data Builders to Create Valid Aggregates

Builders reduce boilerplate without allowing invalid states that production could never create.

For example:

```java
public final class TestOrders {
    private TestOrders() {}

    public static Order draftWithOneLine(OrderId id) {
        return Order.draft(
            id,
            List.of(
                OrderLine.of(
                    new ProductId("SKU-100"),
                    1,
                    Money.of("50000", "VND")
                )
            )
        );
    }

    public static Order placed() {
        Order order = draftWithOneLine(
            new OrderId(UUID.randomUUID())
        );
        order.place();
        return order;
    }
}
```

Builders should invoke public factories and domain behaviors. If tests must mutate private fields via reflection to assemble fixtures, that signals a need to revisit Aggregate creation APIs or fixture preparation.

## 10. Process for Introducing InMemory Repositories into a Project

You can apply the following steps:

1. **Identify existing repository contracts.** Locate the domain or application interface and confirm which Aggregate Root it manages.
2. **Document explicit semantics.** Clarify handling for missing IDs, save, update, duplicates, sorting, pagination, and deletion.
3. **Create a minimal fake.** Use a `Map` or collection keyed by Aggregate identity.
4. **Decide object reference handling.** If the Aggregate is mutable, consider deep copies or snapshots to prevent unintended state sharing in tests.
5. **Create isolated fixtures per test.** Never share static data or mutable instances across tests.
6. **Write application tests.** Verify use cases through the repository abstraction and domain behaviors.
7. **Write contract tests.** Run the same basic semantic suite against both fake and real adapters.
8. **Maintain persistence integration tests.** Verify mappings, SQL, constraints, transactions, migrations, and concurrency against the target database.
9. **Do not grow the fake into a miniature database.** Whenever a test needs to verify database capabilities, move that test into integration tests.

This workflow keeps fakes easy to understand and ensures each test category has clear boundaries.

## 11. Common Mistakes

**Assuming passing tests with an InMemory Repository proves the database works.** Fakes run no SQL, test no mappings, and prove no transactions. Run integration tests on real adapters.

**Sharing the same object reference on save and read unknowingly.** Tests can pass even if the application forgets to call `save`. Consider copying or snapshotting when simulating load/save boundaries.

**Letting the fake have different semantics from production.** If the fake returns deterministic ordering while the database does not guarantee ordering, tests set false expectations. Contracts must be defined and verified.

**Writing overly complex fakes.** Trying to emulate transactions, SQL, and locking turns a fake into an inaccurate database. Implement only what the contract needs.

**Using mocks for every repository test.** Mocks verify only interactions; they do not prove data is saved and loaded properly. Fakes are usually better for stateful use case tests.

**Using InMemory Repositories as the sole integration test.** Mapping, constraint, migration, and dialect bugs will be missed. A real database is needed in a separate test layer.

**Sharing global test data.** Static `Map`s and shared fixtures leak state between tests, introduce order dependency, and collide in parallel runs. Create a fresh repository per test.

**Putting test helpers into production interfaces.** `clear()` or `size()` are rarely business capabilities. Keep them in fakes or test fixtures.

**Creating a repository for every child Entity.** Repositories usually manage Aggregate Roots. If `OrderLine` belongs to the `Order` Aggregate, manipulate it through `Order` to protect invariants.

## 12. Checklist for Reviewing InMemory Repositories

Before using a fake in tests, check:

**Repository contract**

- Does the interface belong to the inner core and use domain language?
- Does the contract clearly define `find`, `save`, duplicates, and result ordering?
- Does the repository focus on the Aggregate Root?
- Should specialized read queries be separated into a Query Service?

**In-memory implementation**

- Does the key use the Aggregate's stable identifier?
- Does the fake preserve the same semantics as the production contract?
- Is there risk of sharing mutable references between tests and the repository?
- Are deep copies or snapshots needed?
- Does each test get its own data and repository instance?
- Are static state and test-order dependencies avoided?

**Testing scope**

- Is the test verifying domain behavior, application orchestration, or persistence?
- Does an InMemory Repository fit the question the test asks?
- Do contract tests run across all required implementations?
- Are SQL, mappings, constraints, and transactions tested with integration tests?
- Do concurrency, locks, migrations, and database-specific behaviors have appropriate tests?

**Maintainability**

- Is the fake small enough for readers to understand immediately?
- Is it trying too hard to simulate a database?
- Have test helpers crept into production interfaces?
- When the contract changes, are fake and real repositories updated together?

## 13. Conclusion

An InMemory Repository is a useful Fake for testing Application Services and workflows using Repositories without a database. It implements the same abstraction as the real repository, stores Aggregates in collections, and keeps tests fast and isolated. To avoid misleading outcomes, define clear contracts, watch out for shared mutable objects, and keep fake semantics consistent with production adapters.

Its limitations must also be recognized clearly. An InMemory Repository does not verify SQL, ORM mappings, transactions, constraints, concurrency, collation, migrations, or real query performance. Those behaviors require integration tests against the corresponding database. Use fakes within their proper scope, use contract tests to keep implementations aligned, and use real databases to verify the persistence boundary.
