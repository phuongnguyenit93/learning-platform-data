# Testing Repositories and Mappings Against an Appropriate Real Database

In Domain-Driven Design (DDD), a Repository forms the boundary between the domain model and how Aggregates are persisted. The domain works with Entities, Value Objects, and business behaviors; the persistence adapter translates them into rows, columns, relations, and query statements. This boundary is only trustworthy when the implementation actually saves and reconstitutes the model accurately.

Unit tests with fake or mock Repositories are useful for testing how an Application Service orchestrates use cases. However, they do not prove SQL is valid, ORM mappings are accurate, foreign keys are enforced, transactions roll back as expected, or Aggregates reconstitute completely. Those behaviors depend on the real database, SQL dialect, ORM, and transaction configuration.

Therefore, a DDD system needs to test Repositories and mappings against a real database matching the deployment environment. A real database here is typically an ephemeral instance running in a container with the same engine and a version close to production—such as PostgreSQL for production PostgreSQL. Tests run migrations, persist Aggregates, flush, clear the persistence context, reload, and verify domain state and behaviors.

This article explains the scope to test, how to select a test database, how to structure Integration Tests with Spring Data JPA and Testcontainers, and how to test Entity/Value Object/Aggregate mappings, transactions, constraints, concurrency, queries, and migrations. The goal is to verify Repository contracts under realistic conditions without turning tests into copies of the implementation.

## 1. Why Test Repositories with a Real Database?

A Repository is not merely an interface with `find` and `save` methods. Its implementation must resolve many details that can fail when running against a database:

- Mapping the Aggregate Root and child Entities.
- Converting Value Objects into columns or embedded structures.
- Generating and restoring identities.
- Persisting one-to-many, many-to-one, and collection ordering.
- Applying cascade and orphan removal within the right scope.
- Enforcing unique constraints, foreign keys, not-null, and precision.
- Handling transactions, flush, rollback, and optimistic locking.
- Translating domain queries into SQL compatible with the database dialect.
- Reconstituting the Aggregate in a valid state after reading.

A mock Repository executes zero database operations. If a test merely stubs a mock to return a pre-built `Order`, it cannot catch a mapping missing `OrderLine`, an enum saved with the wrong type, broken SQL, or a migration missing a column.

### 1.1. Distinguishing Test Types

| Test Type | What Needs Verification | Database |
|---|---|---|
| Aggregate Unit Test | Invariants and domain behavior | Not needed |
| Application Test | Use case orchestrating ports properly | Usually fakes/mocks |
| Repository Integration Test | Accurate save, load, query, and mapping | Appropriate real database |
| Transaction Integration Test | Commit, rollback, isolation, and concurrency | Real database |
| Migration Test | New schema created and upgraded accurately | Real database |
| API Test | HTTP contract and DTOs | Database or test slice depending on scope |

Do not use Integration Tests to replace Unit Tests. Unit Tests remain fast and focused on domain rules. Integration Tests add evidence that the persistence adapter preserves the model when interacting with the database.

### 1.2. Testing the Repository Contract

A Repository contract can express rules every implementation must obey:

- Saving an Aggregate and finding it by ID returns a business-equivalent Aggregate.
- Child Entity IDs and identities are preserved.
- Value Objects are reconstituted accurately.
- Queries by criteria return the right result set.
- Missing Aggregates are represented by an empty `Optional` or the defined contract.
- Aggregate changes are persisted transactionally.
- Consistency and concurrency rules are protected.

If the application has multiple adapters, such as JPA and a document store, the same contract test suite can run against each adapter. Database-specific details still require dedicated tests.

### 1.3. Repository Testing Is Not Line-by-Line SQL Testing

The primary goal is verifying observable behavior across the contract. Usually there is no need to assert the exact number of SQL statements an ORM emits or whether a statement uses a specific alias. Such assertions easily break upon upgrading ORM versions without any change in behavior.

However, when a query has performance requirements or risks N+1 queries, query count checks, query plan checks, or appropriate metrics can be added. Choose the verification level based on actual risk.

## 2. Choosing a Test Database Matching Production

An Integration Test is only valuable for characteristics the test environment actually simulates. Different database engines handle data types, locks, transactions, collations, and SQL differently.

### 2.1. Why H2 Does Not Fully Replace PostgreSQL or MySQL

H2 is convenient for fast tests and simple checks. Yet it is not PostgreSQL or MySQL. Differences can arise in:

- UUID, JSON/JSONB, array, enum, or timestamp types.
- DDL syntax and migration behavior.
- Unique constraints with NULL values.
- Collation, string comparison, and case sensitivity.
- Locking, isolation levels, and deadlocks.
- Generated columns, sequences, and identities.
- SQL functions, operators, and native queries.
- Precision, rounding, and timezone rules.

A test passing on H2 might stay green while migrations or queries fail on production PostgreSQL. H2 can still be useful for very fast tests if the system uses standard SQL features, but it should not serve as the sole proof for persistence adapters.

### 2.2. Use the Same Engine and a Close Version to Production

If production runs PostgreSQL 16, tests should use PostgreSQL with the same major version or an organization-supported version. If production uses MySQL, SQL Server, or Oracle, use the matching engine when testing engine-specific behavior.

Testcontainers helps launch ephemeral databases in containers:

- Each test suite or test class gets an isolated database.
- Tests run against the real schema and dialect.
- Migrations can run just as in deployment environments.
- No shared pre-installed database is needed on developer machines.
- CI can reproduce the environment if runners support containers.

Examples in this article use PostgreSQL. Swap the image and configuration to match your project's actual database.

### 2.3. When Database Containers Are Not Enough

Containers simulate the engine, yet do not automatically replicate every production trait like replication topologies, network latency, connection pools, IAM permissions, or massive data volumes.

Testing can be layered:

- Frequent Integration Tests with database containers.
- Performance Tests with production-like data and configuration.
- Smoke Tests on staging environments after deployment.
- Operational verification for backups, replication, and failover when those traits matter.

There is no need to spin up a full production topology for every Repository test. Pick the environment tier matching the question being answered.

## 3. Designing Tests at the Right Repository Boundary

Repositories should be tested through the contract used by the Application Layer. Tests invoke the real Repository, letting the ORM and database perform persistence and loading.

Suppose the `Order` Aggregate has:

- `OrderId` as the Root's identity.
- `CustomerId` referencing the customer.
- One or more `OrderLines`.
- `ShippingAddress` as a Value Object.
- `Money` as a Value Object containing amount and currency.
- `OrderStatus` as business status.
- Each `OrderLine` having its own identity within the `Order` scope.

The Repository contract might look like:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    void save(Order order);

    Optional<Order> findByOrderNumber(OrderNumber number);
}
~~~

Tests do not need to know whether the implementation uses `JpaRepository`, `EntityManager`, JDBC, or MyBatis. They only know the contract and verify data afterward.

### 3.1. Test Saving and Reloading an Aggregate

This is the foundational Repository test:

1. Create a valid Aggregate via a domain factory or test fixture.
2. Invoke the real Repository to save it.
3. Flush changes to the database.
4. Clear the persistence context so it does not return the same ORM-managed object.
5. Reload the Aggregate by ID.
6. Compare identity, Value Objects, child Entities, and business status.

Crucially, include the flush and clear steps. If a test only reads back the object still sitting in the persistence context, it may receive the exact instance it saved without executing a SQL SELECT. Then the test fails to prove read mapping works.

~~~java
@Test
void savesAndRehydratesAnOrderAggregate() {
    Order order = TestOrders.draftWithTwoLines();

    orders.save(order);
    entityManager.flush();

    OrderId id = order.id();

    entityManager.clear();

    Order reloaded = orders.findById(id).orElseThrow();

    assertEquals(id, reloaded.id());
    assertEquals(order.orderNumber(), reloaded.orderNumber());
    assertEquals(order.status(), reloaded.status());
    assertEquals(order.shippingAddress(), reloaded.shippingAddress());
    assertEquals(order.total(), reloaded.total());
    assertEquals(2, reloaded.lines().size());
}
~~~

This test is only meaningful when `Order` is created from a valid fixture and the Repository actually uses the test database. With JPA, `EntityManager.clear` forces the subsequent read to hit the database rather than the current persistence context.

### 3.2. Compare Semantically, Without Implementation Coupling

Do not assert that `EntityManager` returns the same object reference or that collections have the exact same concrete class. After reloading, the Aggregate may be a new object instance and collections may be different implementations.

Compare business attributes:

- Do both Orders have the same identity?
- Do both Money objects have the same amount and currency?
- Does the address preserve all components?
- Do OrderLines have the right identity, ProductId, Quantity, and unit price?
- Is the status preserved properly?
- Do subsequent behaviors still uphold invariants?

Domain equality or assertions on each Value Object can be used. Avoid comparing JSON strings of the entire object, which pulls tests into serialization details.

### 3.3. Verify Behavior After Rehydration

A reloaded Aggregate does not only need accurate fields. It needs to behave like a valid Aggregate.

For example, after loading an Order in Draft status, invoking the placement behavior must enforce rules properly:

~~~java
@Test
void rehydratedOrderCanExecuteDomainBehavior() {
    Order order = TestOrders.draftWithOneLine();

    orders.save(order);
    entityManager.flush();
    OrderId id = order.id();
    entityManager.clear();

    Order reloaded = orders.findById(id).orElseThrow();

    reloaded.place();

    assertEquals(OrderStatus.PLACED, reloaded.status());
}
~~~

This test catches rehydration bugs such as missing collections, wrong enums, or Value Objects constructed with incomplete data that break domain behaviors.

### 3.4. Test Not-Found Cases and Business Key Queries

Besides ID lookups, Repositories often have queries by order number or business criteria. Check:

- Non-existent IDs return an empty `Optional`.
- Business keys find the right Aggregate.
- Business keys have unique constraints if the domain requires uniqueness.
- Results do not depend on unspecified default ordering.
- Queries have pagination and stable sorting.

If a query can return multiple results, verify the result set and order per contract, not just record counts.

## 4. Testing Aggregate and Child Entity Mappings

Mapping translates object structures into storage structures. A flawed mapping can drop data, duplicate records, or reconstitute wrong relationships.

### 4.1. Aggregate Root Identity

An Aggregate Root typically has a stable ID. Tests need to verify:

- Domain-generated IDs persist accurately.
- Database-generated IDs are returned to the Aggregate per contract.
- Subsequent saves update the existing record properly.
- The Repository does not accidentally insert a new record when updating an existing Aggregate.

If using application-generated UUIDs, verify the value does not change across a round-trip. If using database sequences, verify the ID is populated after persist and used properly in relationships.

### 4.2. Child Entity Identity

`OrderLine` may have its own identity within the Aggregate. After saving and reloading, that identity must be preserved. If mapping relies solely on List index as identity, reordering or deleting elements can introduce subtle bugs.

Tests should:

- Save an Aggregate with multiple lines.
- Record each line's ID.
- Reload the Aggregate.
- Verify each line has the right ID and data.
- Remove a line through Root behavior and save again.
- Reload and verify only the requested line was removed.

### 4.3. Bidirectional Relationships and the Owning Side

JPA can map bidirectional relationships between `Order` and `OrderLine`. One side is the owning side controlling the foreign key written. If the domain updates only the collection on `Order` without synchronizing the owning side, the database may fail to store the relationship as intended.

Tests should create the Aggregate via domain behavior, save, reload, and inspect the relationship from the Root. If the implementation has internal helpers to sync both sides, Repository tests catch omissions when a helper is forgotten.

Do not let tests call JPA Entity setters directly to patch relationships before saving, as that bypasses real domain and mapper paths.

### 4.4. Cascade and Orphan Removal

Cascading dictates whether operations on the Root propagate to child Entities. Orphan removal deletes child records when removed from the relationship.

Tests need to verify the exact intended semantics:

- Does saving a new Order save its OrderLines?
- Does removing a line via Root behavior delete the right child record?
- Is deleting an Order permitted to delete child lines?
- Can a child Entity ever be shared across two Aggregates?
- Does replacing a collection accidentally delete and recreate every line?

Do not enable cascade remove merely for convenience. Aggregate boundaries and child Entity lifecycle ownership must govern deletion behavior.

### 4.5. Collection Ordering

If line item order has business or display significance, the database must persist order information or queries need explicit `ORDER BY`. One-to-many relationships do not guarantee order automatically.

Tests should create data in varying orders, reload, and verify order per contract. Do not rely on accidental order returned by the database.

## 5. Testing Value Object Mappings

Value Objects lack separate identities and are compared by value. Their mappings must preserve full meaning.

### 5.1. Money and Precision

Money typically consists of amount and currency. Storing only amount while omitting currency allows the same number to be misinterpreted.

Tests need to check:

- Amount round-trips without losing precision outside chosen rules.
- Currency saves and loads accurately.
- `DECIMAL` scale matches business rules.
- Rounding occurs at the right layer.
- Money comparisons do not accidentally ignore currency.

For instance, 125.50 USD and 125.50 VND are not the same business value. Mapping tests should verify both components.

### 5.2. Address and Composite Value Objects

`ShippingAddress` can be mapped using a JPA `@Embeddable`, a JSON column, or separate columns. Whatever approach is chosen, the Repository must reconstitute identical semantics:

~~~java
@Embeddable
public class ShippingAddressEmbeddable {
    private String recipientName;
    private String street;
    private String district;
    private String city;
    private String postalCode;
}
~~~

If the domain Value Object is an immutable record while the persistence model requires a mutable class for the ORM, a mapper converts between them. Tests need to confirm the domain constructor receives complete data and validates invariants during rehydration.

### 5.3. Attribute Converters

Types like `EmailAddress`, `OrderStatus`, or `Currency` can use an `AttributeConverter` to map to database types. Tests need to check both directions:

- Domain value converts to the right stored value.
- Stored value converts back to the right domain value.
- Invalid database values are handled explicitly.
- Changing enums does not misread legacy data.

Do not test converters solely by calling Java methods if the critical question is whether the ORM actually applies the converter in SQL. Include at least one Integration Test saving and loading an Aggregate using the converter.

### 5.4. Enums and Schema Evolution

Persisting enums by ordinal is risky: reordering enum constants can alter the meaning of existing data. Persisting as strings is more readable and safer when adding values, yet still requires a policy when renaming or removing constants.

Migration and round-trip tests should verify values are persisted per contract. When an enum is renamed, migrations or converters must maintain compatibility with old data.

### 5.5. Time and Timezones

`Instant`, `LocalDate`, `LocalDateTime`, and `OffsetDateTime` carry different semantics. Tests need explicit timezone/offset values and must verify round-trips match the database column type.

If the business stores an absolute point in time, `Instant` is usually appropriate. If storing a local calendar date like a holiday or expected delivery date, `LocalDate` fits better. Avoid converting every time value into a `String` and hoping parsers preserve meaning.

## 6. Verifying Schemas and Constraints on a Real Database

ORMs can generate schemas in tests, yet migrations are part of the application. Integration Tests should verify schemas created by the exact migrations used in deployment environments.

### 6.1. Run Real Migrations

If the project uses Flyway or Liquibase, let tests start an empty database and execute migrations. Do not rely solely on Hibernate auto-created schemas when production uses migrations, as the two mechanisms can produce differing schemas.

A clean-start test catches:

- Migrations missing columns or using wrong types.
- Invalid migration ordering.
- Missing constraints.
- Missing indexes.
- Default values differing from expectations.
- Schemas incompatible with ORM mappings.

### 6.2. Unique Constraints

If `OrderNumber` must be unique, tests should attempt saving two Aggregates with the same `OrderNumber` and verify the database rejects the second record.

Do not rely solely on a Java validator. Database constraints protect invariants against concurrent requests or alternate write paths.

### 6.3. Foreign Keys and Not-Null

Tests should verify the database rejects data violating relationships or required fields when those constraints belong to the schema. A normal Repository should not allow creating an `OrderLine` referencing a non-existent `Order`.

Do not write arbitrary raw SQL to intentionally break every constraint in every test. Focus on constraints forming part of the persistence contract and protecting data integrity.

### 6.4. Precision, Length, and Defaults

`DECIMAL`, `VARCHAR`, timestamp, and default value behaviors can vary across database engines. Testing against the real engine catches:

- Prices rounded or overflowing precision.
- Strings exceeding column length.
- `NULL` values in `NOT NULL` columns.
- Defaults not applied as expected.
- Timestamps losing precision.

If the domain has length or precision limits, validate them in the domain and keep matching constraints in the database to safeguard data.

## 7. Testing Transactions, Flush, and Rollback

A Repository can work when invoked standalone yet fail when combined with transactions. Tests must verify real commit boundaries.

### 7.1. Distinguish Save, Flush, and Commit

With an ORM:

- `save` may register or synchronize object state into the persistence context.
- `flush` instructs the ORM to send changes to the database.
- `commit` ends the transaction and confirms changes per transaction semantics.

Constraints or SQL errors may surface only on flush or commit. Thus, a test that just calls `save` and finishes may not have verified the write operation at all.

### 7.2. Flush to Surface Persistence Errors Early

In Repository Integration Tests, calling `flush` after saving forces the ORM to execute SQL. This helps test unique constraints, foreign keys, and mappings.

~~~java
@Test
void rejectsDuplicateOrderNumber() {
    orders.save(TestOrders.withNumber("ORD-100"));
    entityManager.flush();

    orders.save(TestOrders.withNumber("ORD-100"));

    assertThrows(
        DataIntegrityViolationException.class,
        () -> entityManager.flush()
    );
}
~~~

Exact exception types depend on Spring, ORM, and the database. Tests should catch exception types at the abstraction the project commits to, avoiding unnecessary coupling to vendor-specific exceptions.

### 7.3. Rollback When a Use Case Fails

A transaction test should verify that if a use case modifies an Aggregate and fails before commit, the database retains no partial changes.

Note that many test slices like `@DataJpaTest` automatically wrap each test in a transaction and roll back upon completion. This isolates data nicely, yet can mask bugs at actual commit boundaries.

To verify real commit/rollback behavior, use tests with service-managed transactions, `TransactionTemplate`, or tests without an outer test transaction. Each scenario should open a new transaction and read back from a separate transaction afterward.

### 7.4. Do Not Use the Same Persistence Context to Verify Rollback

If an object remains in the persistence context, it may still hold modified in-memory state even though the database rolled back. After rollback, clear or open a fresh `EntityManager` and reload from the database to verify durable state.

### 7.5. Verify Application Service Transaction Boundaries

Repository tests focus on the adapter. An Integration Test at the Application boundary can invoke the real use case with a real transaction manager, then verify:

- The Aggregate and child Entities commit together.
- Errors during persistence roll back all transactional changes.
- Domain Events or Outbox records write in the same transaction if the architecture uses them.
- Success is announced only after commit.

Do not place every external side effect inside the database transaction. Sending emails or calling payment gateways does not automatically roll back when the database rolls back.

## 8. Testing Optimistic Locking and Concurrent Updates

Aggregates are frequently read and updated concurrently by multiple requests or workers. Optimistic locking detects when a transaction writes based on a stale version.

### 8.1. Test Two Transactions Reading the Same Version

A concurrency test requires two independent persistence contexts or transactions:

1. Transaction A loads Order version 4.
2. Transaction B also loads Order version 4.
3. A modifies and commits, advancing to version 5.
4. B modifies the version 4 object and attempts to commit.
5. B must receive a conflict instead of silently overwriting A.

If a test shares a single `EntityManager`, it does not simulate two independent transactions.

### 8.2. Mapping Version

With JPA, the version field can be mapped using `@Version`:

~~~java
@Entity
public class OrderJpaEntity {
    @Id
    private UUID id;

    @Version
    private long version;

    private String status;
}
~~~

Tests need to verify version increments on update and stale-version writes are rejected. The domain does not necessarily depend on JPA annotations; this is a persistence adapter detail.

### 8.3. Do Not Blindly Retry in the Repository

When an optimistic lock conflict occurs, roll back the current transaction, open a fresh transaction, reload the latest Aggregate, and re-evaluate business behavior. The Repository must not automatically merge stale state or overwrite versions.

Tests should verify the adapter reports conflicts per contract. Retry logic, if any, belongs in the Application Layer or an appropriate coordinator.

### 8.4. Avoid Non-Deterministic Concurrency Tests

Using `Thread.sleep` hoping two transactions collide produces flaky tests. Use `CountDownLatch`, `CyclicBarrier`, or explicit synchronization mechanisms to control when both transactions have read data.

Do not spawn hundreds of threads per test. A controlled two-thread scenario suffices to prove optimistic locking works.

## 9. Testing Repository Queries

Repositories do more than save and load by ID. Domain queries need testing against diverse datasets to catch wrong filter criteria and sorting.

### 9.1. Prepare Clearly Differentiated Data

For instance, create Orders with:

- Two different Customers.
- Multiple statuses.
- Distinct creation timestamps.
- Different totals.
- Some orders lacking optional data.
- Similar `OrderNumber` values.

Then test each filter criterion. If every fixture has the same status or same customer, tests can pass even when a `WHERE` clause is missing.

### 9.2. Check Results and Ordering

If the contract specifies newest orders first, the query needs an explicit `ORDER BY`. Tests should create records with different timestamps and assert order.

If multiple records share the same `createdAt`, use a stable tie-breaker like ID. Otherwise, pagination can duplicate or skip items across calls.

### 9.3. Test Pagination

Tests need to verify:

- The first page contains the right elements.
- The next page does not duplicate elements.
- Total count is accurate.
- Sorting is stable.
- Empty results include appropriate metadata.
- Filters are applied before pagination.

Do not check page size alone. A query can return the right count of elements yet the wrong dataset.

### 9.4. Test Queries Needing Joins or Projections

If a Repository uses join fetch, entity graphs, or projections, tests must verify results are accurate and Roots are not duplicated due to one-to-many joins.

One Order with three OrderLines can produce three SQL rows. If the query returns three Orders instead of one unique Aggregate, apply `distinct` or adjust the query strategy.

### 9.5. Check for N+1 Queries Where Risk Exists

If a list query returns many Orders and the mapper accesses lazy relationships, query count can scale with record count. Hibernate statistics or a datasource query counter can measure queries in Integration Tests.

Do not assert an overly brittle exact SQL count if that is not a requirement. Check meaningful bounds—for instance, querying 20 Orders does not trigger 21 separate Customer loads.

## 10. Setting Up Integration Tests with Spring Boot, JPA, and Testcontainers

The following example uses a PostgreSQL container, Spring Data JPA, and JUnit 5. Class names, packages, and dependencies should be adapted to your project.

### 10.1. Test Dependencies

With Maven, projects typically include the corresponding test dependencies:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
</dependency>
~~~

Manage Testcontainers versions uniformly via a BOM or project dependency management. CI runners must support running containers.

### 10.2. Starting the Database Container

~~~java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class JpaOrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void configureDatabase(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired
    OrderRepository orders;

    @Autowired
    EntityManager entityManager;
}
~~~

The `@AutoConfigureTestDatabase` annotation with `Replace.NONE` tells Spring to use the container datasource instead of replacing it with an embedded database. `@DynamicPropertySource` injects container connection properties into the Spring context.

### 10.3. Run Migrations Instead of Generating Schemas Solely from Entities

If production uses Flyway, configure tests so Flyway runs migrations on the database container. Hibernate schema generation must align with project strategy; typically `ddl-auto` can be set to `validate` so the ORM verifies mappings against the migration-created schema.

Example test configuration:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
~~~

Avoid running multiple uncontrolled schema generation mechanisms concurrently. If Hibernate auto-creates tables in tests while production uses Flyway, tests can miss broken migrations.

### 10.4. Testing Save and Reload

~~~java
@Test
void persistsOrderAndRehydratesItsValueObjects() {
    Order order = TestOrders.draftWithTwoLines();

    orders.save(order);
    entityManager.flush();

    OrderId id = order.id();
    entityManager.clear();

    Order loaded = orders.findById(id).orElseThrow();

    assertEquals(order.id(), loaded.id());
    assertEquals(order.orderNumber(), loaded.orderNumber());
    assertEquals(order.status(), loaded.status());
    assertEquals(order.shippingAddress(), loaded.shippingAddress());
    assertEquals(order.total(), loaded.total());
    assertEquals(order.lines().size(), loaded.lines().size());
}
~~~

In real tests, compare each `OrderLine` by ID and verify `Quantity`, `ProductId`, and unit price. Include important boundary values like scaled monetary amounts, addresses with optional components, and enum states.

### 10.5. Isolating Data Between Tests

`@DataJpaTest` typically opens a transaction per test and rolls back when finished. This keeps data from leaking to the next test. However, if a test uses multiple transactions or threads, the test transaction's rollback does not automatically clean up data committed by separate transactions.

Options include:

- Dedicated database/container per suite or class.
- Separate schema per test worker.
- Cleaning data via SQL in dependency order.
- Using transaction rollback when all work runs within the single test transaction.

Choose a clear strategy, especially when tests execute in parallel.

## 11. Organizing Fixtures and Test Data

Good fixtures keep tests focused on the behavior being verified instead of repeating dozens of lines of object construction.

### 11.1. Create Valid Aggregates via Factories or Builders

Prefer domain factories or Test Data Builders that build valid states:

~~~java
Order order = TestOrders.draft()
    .withCustomer(customerId)
    .withLine(productId, Quantity.of(2), Money.usd("19.95"))
    .withShippingAddress(address)
    .build();
~~~

Builders are test utilities and should not expose public setters on Aggregates. They can invoke factories and domain behaviors to establish state.

### 11.2. Do Not Rely on Random IDs or Timestamps When Assertions Need Stability

Use fixed UUIDs in tests when exact comparisons are needed. Use a fake Clock or fixed timestamps for temporal data. When using auto-generated IDs, capture the ID from the Aggregate after creation and reuse it in assertions.

Avoid using current wall-clock time directly across fixtures if tests filter by time ranges. Day boundaries and timezones can produce different results across machines.

### 11.3. Use Distinctly Differentiated Data

A fixture with a single Order cannot test filtering by Customer or pagination. Create intentionally varied data—such as two customers, three statuses, and multiple creation dates.

Avoid excessive unrelated data that obscures test readability. Each fixture should clarify the condition under test.

### 11.4. Do Not Use SQL Fixtures to Bypass Repository Write Paths

Direct SQL may be needed for certain cases like seeding legacy data or verifying constraints. Yet main round-trip tests should persist through the real Repository. If all data is inserted via SQL, tests fail to verify the Repository's write mapping.

You can combine both: create Aggregates via the domain and Repository, then use SQL when verifying constraints or inspecting raw stored data.

## 12. Testing Mapping When Domain Model and Persistence Model Are Separate

Some architectures do not use JPA Entities directly as domain Entities. The Persistence Adapter has its own classes and a mapper converts between the two models.

Example:

~~~java
public class OrderJpaEntity {
    private UUID id;
    private String status;
    private List<OrderLineJpaEntity> lines;
}

public final class OrderMapper {
    public Order toDomain(OrderJpaEntity entity) {
        // Reconstitute Aggregate from persistence data.
    }

    public OrderJpaEntity toPersistence(Order order) {
        // Convert Aggregate to persistence model.
    }
}
~~~

In this case, verify both the mapper and the Repository:

- Mapper converts Domain to Persistence Model accurately.
- Mapper reconstitutes Domain from Persistence Model accurately.
- Repository invokes the mapper at the right points.
- Child Entity relationships are fully loaded before constructing the Aggregate.
- Mapper does not bypass invariants or construct invalid domain states.

Dedicated Unit Tests for the mapper can check pure Java transformations. Yet Repository Integration Tests remain necessary to verify real database records map cleanly through the mapper.

### 12.1. Reconstitution Differs from Creating a New Aggregate

Factories creating new Aggregates enforce creation rules and may generate IDs or Domain Events. Reconstitution recreates an existing Aggregate from stored data; it must preserve identity, status, and appropriate history without emitting spurious business events as though newly created.

Exact design depends on the model. Tests should catch bugs where reloading an Order accidentally assigns a new ID, resets status to Draft, or emits `OrderCreated` again.

### 12.2. Do Not Bypass Invariants During Rehydration

Database data may be old or written by a prior application version. Reconstitution needs a clear strategy for data that no longer satisfies current invariants:

- Migrations fix data before new code reads it.
- Mappers convert legacy representations into new Value Objects.
- Unconvertible data throws an explicit error and enters a remediation workflow.
- New invariants include a compatibility phase if historical data has not yet caught up.

Never silently construct an invalid Aggregate or replace bad values with arbitrary defaults.

## 13. Testing Migrations and Schema Compatibility

Migrations evolve database structures over time. A Repository might run fine on a Hibernate-generated schema yet fail on a production schema after multiple upgrades.

### 13.1. Verify Clean Database Creation from Scratch

Create an empty database, execute all migrations, and boot the application. This confirms the migration chain builds a valid fresh schema.

### 13.2. Verify Upgrades from Prior Schemas

If the application already holds production data, test upgrade paths from prior schema versions. A migration may succeed on an empty database yet fail when columns already contain rows or new constraints conflict with existing records.

Use fixtures of a prior schema version, seed representative data, run new migrations, and verify:

- Legacy data is preserved or converted properly.
- Default values are meaningful.
- New constraints do not discard valid data.
- The new Repository reads migrated data cleanly.
- Legacy enum or Value Object values convert accurately.

### 13.3. Testing the Expand-and-Contract Strategy

For systems that cannot tolerate extended downtime, schema changes may require multiple steps:

1. Add new columns or tables in a backward-compatible way.
2. Deploy code capable of reading/writing both old and new representations if needed.
3. Backfill data.
4. Switch queries to the new representation.
5. Once old versions are retired, drop old columns.

Migration tests should mirror this sequence if using rolling deployments or running multiple application versions concurrently.

## 14. Common Mistakes When Testing Repositories

**Only mocking Repositories.** Application tests do not verify SQL, mappings, or constraints. Add Integration Tests for real adapters.

**Using H2 as sole proof for PostgreSQL.** Engine differences can hide bugs. Use the matching database engine in critical tests.

**Not flushing before assertions.** The ORM may not have sent SQL to the database yet. Call `flush` when verifying write statements or constraints.

**Not clearing the persistence context.** Tests may read back the same in-memory object. Clear or use a fresh `EntityManager` to test rehydration.

**Checking only the Root and skipping child Entities.** Aggregates may load missing collections or lose child identities. Verify relationships and behavior across the entire Aggregate.

**Constructing Entities via setters in tests.** Tests bypass domain factories and behaviors. Create valid Aggregates through the domain API.

**Relying on arbitrary database order.** Queries without `ORDER BY` do not guarantee order. Define and verify explicit sorting.

**Using test-managed transactions to conclude commit/rollback.** Outer transactions can mask commit bugs. Add tests with real transaction boundaries.

**Skipping migration tests.** Schemas auto-generated from Entities do not prove production migrations run cleanly. Run real migrations on empty databases and representative legacy data.

**Testing concurrency with one EntityManager.** Fails to simulate two independent transactions. Use separate persistence contexts and explicit concurrent coordination.

**Asserting too deeply on internal SQL.** Tests become brittle when ORM SQL generation changes. Prefer contracts and outcomes; inspect SQL only for specific technical requirements.

**Using test data dependent on wall-clock time or environment.** Tests can flake by timezone and execution order. Fix `Clock`, IDs, and necessary data.

## 15. Process for Building Repository Integration Tests

Follow this process for each critical Aggregate:

1. **Read the Repository contract.** List load, save, and query operations to guarantee.
2. **Identify persistence mappings.** Document Root, child Entities, Value Objects, converters, relationships, and constraints.
3. **Choose an appropriate database.** Use the same engine and major version close to production.
4. **Provision an isolated database.** Use Testcontainers or an equivalent test environment.
5. **Run real migrations.** Do not replace production migrations with a divergent auto-generated schema.
6. **Create Aggregates via domain factories.** Use valid fixtures and intentional data.
7. **Save, flush, and clear.** Force ORM writes and read back from the database.
8. **Verify rehydration.** Check identities, Value Objects, child Entities, and domain behaviors.
9. **Verify query contracts.** Filters, sorting, pagination, empty results, and business keys.
10. **Verify constraints and transactions.** Unique, foreign key, rollback, flush, and commit.
11. **Verify concurrency when needed.** Optimistic locking and concurrent updates.
12. **Verify migrations and recovery.** Fresh schemas, legacy data upgrades, and test repeatability.
13. **Integrate into CI.** Ensure runners can execute containers and run tests regularly.

Not every Repository needs every kind of test. Prioritize based on Aggregate criticality, mapping complexity, and data risk.

## 16. Repository and Mapping Review Checklist

**Database and environment**

- Do tests use the same engine as production?
- Is the database version appropriate?
- Are test databases isolated across suites or workers?
- Do real migrations run?
- Do tests avoid depending on locally pre-installed personal databases?

**Repository contract**

- Does saving and reloading an Aggregate preserve identity?
- Are not-found cases represented properly?
- Do business key queries work accurately?
- Are filters, sorting, and pagination verified?
- Do tests call the real Repository rather than mocks?

**Mapping**

- Are child Entities and their identities preserved?
- Do Value Objects round-trip accurately?
- Do Money, currency, enums, and timestamps preserve semantics?
- Are bidirectional relationships, cascades, and orphan removals right?
- Can rehydrated Aggregates execute domain behaviors?
- Do mappers handle legacy or invalid data explicitly?

**Transactions and data**

- Does flush catch persistence errors?
- Are commit and rollback verified at the right boundaries?
- Is the persistence context cleared before verifying rehydration?
- Are unique, foreign key, not-null, and precision constraints verified?
- Does optimistic locking work across two independent transactions?

**Test stability**

- Do fixtures construct valid Aggregates through the domain API?
- Are IDs and timestamps deterministic?
- Are tests independent of execution order?
- Are overly tight assertions on internal SQL avoided?
- Can CI run database containers?

## 17. Conclusion

Repositories form a vital boundary between Aggregates and databases. Unit Tests prove domain behavior, yet only Integration Tests against an appropriate database verify SQL, mappings, constraints, transactions, and Aggregate reconstitution under realistic conditions.

A foundational test saves an Aggregate with the real Repository, flushes changes, clears the persistence context, reloads it, and verifies identity, Value Objects, child Entities, and business behavior. Additional tests verify queries, pagination, constraints, migrations, rollbacks, and optimistic locking according to system risk.

Use the same database engine as production when verifying engine-dependent traits, execute real migrations, and construct test data through the domain API. When tests are designed around the Repository contract and Aggregate semantics, they uncover persistence bugs mocks cannot see while preserving freedom to evolve implementations as the architecture grows.
