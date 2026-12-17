# Verifying Adapters Against a Real Database in an Isolated Environment

In Test-Driven Development (TDD), unit tests with a fake repository quickly verify business rules and orchestration flows. However, a fake cannot prove that SQL statements are valid, data types map accurately, database constraints are enforced, or transactions behave as expected. To verify those behaviors, you need to run the storage adapter (database adapter) against a real database in an isolated test environment.

For the **Practicing Test-Driven Development Through the Red–Green–Refactor Cycle** module, verifying adapters against a real database catches integration bugs early, keeps feedback reliable, and makes changing persistence code safe. This lesson focuses on preparing a dedicated database for tests, testing a JDBC adapter with JUnit 5 and Testcontainers, managing schemas, data, transactions, and integrating tests into CI.

## Why Test Against a Real Database?

A fake repository can store objects in a `Map` and return the exact same data. Yet that behavior is not fully equivalent to a database. A real adapter is also affected by SQL dialect, data types, collation, constraints, transactions, isolation levels, drivers, and connection pool configuration.

Some bugs only surface when using an actual database:

- SQL statements have syntax errors or use syntax supported only by a specific DBMS.
- Column names, data types, or mappings between `ResultSet` and domain objects do not match the schema.
- Unique constraints, foreign keys, `NOT NULL`, or `CHECK` constraints are missing or do not behave as assumed.
- Queries have nondeterministic ordering or pagination.
- Transactions fail to roll back when a step fails, or uncommitted data is visible differently than expected.
- Concurrent transaction behavior differs from an in-memory simulation.
- Migrations fail to execute on the database version the application actually runs.

Therefore, the two types of tests answer two different questions:

| Test type | Core question | Dependency |
| --- | --- | --- |
| Unit test with fake/stub | Does application logic respond properly to repository data and outcomes? | In-memory test doubles |
| Integration test with real database | Does the adapter communicate properly with the database, schema, and transactions? | Test database and real driver |

There is no need to switch every unit test to a real database. Keep unit tests small and fast for business logic; create a focused integration test suite targeting adapter contracts and critical persistence properties.

## Principles of Test Environment Isolation

The database used for integration tests must have a controlled lifecycle and controlled data. One test must not depend on data created by another test, nor must it affect development or production data.

Fundamental principles:

1. **Use a dedicated database:** create a dedicated instance/container or database/schema for tests. Never point integration tests at production or a team-shared database.
2. **Initialize the schema repeatably:** create the schema from migrations or scripts managed in the repository. Do not rely on manual schema edits on a local machine.
3. **Create deterministic data:** each test prepares the data it needs and does not rely on execution order.
4. **Clean up state after tests:** delete created data or use a fresh database/schema per test group.
5. **Use the right DBMS and key version:** if the application runs PostgreSQL, testing against PostgreSQL catches differences that H2 or another database could hide.
6. **Protect connection secrets:** test credentials are for test environments only; never commit real credentials.

An isolated environment can be an ephemeral container, a dedicated local database, or an ephemeral database service in CI. Testcontainers is a popular choice because JUnit can start a database container before tests and stop it once the suite finishes. This approach requires Docker or a compatible container runtime on the machine running the tests.

## Setting Up Testcontainers and JUnit 5

The example below uses Java, JUnit 5, the PostgreSQL JDBC driver, Flyway, and Testcontainers. Declare dependencies using versions compatible with your project; Testcontainers versions can be managed via a BOM.

Gradle example:

```groovy
dependencies {
    testImplementation platform("org.junit:junit-bom:<junit-version>")
    testImplementation "org.junit.jupiter:junit-jupiter"

    testImplementation platform("org.testcontainers:testcontainers-bom:<testcontainers-version>")
    testImplementation "org.testcontainers:junit-jupiter"
    testImplementation "org.testcontainers:postgresql"

    testImplementation "org.flywaydb:flyway-core:<flyway-version>"
    testImplementation "org.postgresql:postgresql:<postgresql-driver-version>"
}

tasks.test {
    useJUnitPlatform()
}
```

Version placeholders must be replaced with versions supported by your project. With newer Flyway versions, you may also need the corresponding database module, such as `flyway-database-postgresql`; follow the project's existing Flyway configuration.

A test class can declare a PostgreSQL container as follows:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import org.postgresql.ds.PGSimpleDataSource;

@Testcontainers
class JdbcOrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_test")
                    .withUsername("test_user")
                    .withPassword("test_password");

    private JdbcOrderRepository repository;
    private PGSimpleDataSource dataSource;

    @BeforeEach
    void setUp() {
        dataSource = new PGSimpleDataSource();
        dataSource.setURL(POSTGRES.getJdbcUrl());
        dataSource.setUser(POSTGRES.getUsername());
        dataSource.setPassword(POSTGRES.getPassword());

        // Run migrations and prepare test state here.
        repository = new JdbcOrderRepository(dataSource);
    }
}
```

With a `static @Container`, Testcontainers starts one container shared across tests in the class and stops it after the class finishes. The database is still a real database with a real PostgreSQL server and real JDBC driver; only the environment lifecycle is automated. If you want strict per-test isolation, you can create a separate container or database/schema for each test, though execution time will increase noticeably.

The `@Testcontainers` and `@Container` annotations are provided by Testcontainers' JUnit Jupiter module. Do not use `@Testcontainers(disabledWithoutDocker = true)` to silently skip mandatory CI tests when the pipeline must verify the adapter. If a developer environment lacks Docker, provide an explicit alternative test profile or require a container runtime for the integration test group.

## Managing the Schema with Migrations

Integration tests should build the schema using the exact same migrations that the application uses in deployment. This lets tests catch broken migrations, ordering mistakes, or schema drift across environments.

Example migration `V1__create_orders.sql`:

```sql
CREATE TABLE orders (
    id            VARCHAR(64) PRIMARY KEY,
    customer_id   VARCHAR(64) NOT NULL,
    amount_cents  BIGINT NOT NULL CHECK (amount_cents > 0)
);
```

Migrations are stored in `src/main/resources/db/migration` if that is the project's Flyway location. In the test, run migrations once the container is ready:

```java
import org.flywaydb.core.Flyway;

private void migrateSchema() {
    Flyway.configure()
            .dataSource(dataSource)
            .locations("classpath:db/migration")
            .load()
            .migrate();
}
```

Invoke `migrateSchema()` during setup before the test uses the repository. Flyway records applied migration versions, confirming the test database was built from a managed schema. If a test needs a special test-only schema, place test migrations separately and document clearly why they differ from the application schema.

Avoid hand-crafting a stripped-down schema just to make tests pass if the real adapter depends on constraints, indexes, triggers, or data types missing from the simplified schema. When the test schema diverges from production, real deployment bugs can go undetected.

## Example JDBC Adapter to Verify

Suppose the application's domain model is:

```java
record Order(String id, String customerId, long amountCents) {
    Order {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (amountCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        id = id.strip();
        customerId = customerId.strip();
    }
}
```

Repository contract:

```java
import java.util.Optional;

interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String id);
}
```

An adapter using JDBC and translating SQL errors into a persistence exception:

```java
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

final class OrderPersistenceException extends RuntimeException {
    OrderPersistenceException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public void save(Order order) {
        String sql = "INSERT INTO orders (id, customer_id, amount_cents) VALUES (?, ?, ?)";
        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, order.id());
            statement.setString(2, order.customerId());
            statement.setLong(3, order.amountCents());
            statement.executeUpdate();
        } catch (SQLException exception) {
            throw new OrderPersistenceException("Could not save order", exception);
        }
    }

    @Override
    public Optional<Order> findById(String id) {
        String sql = "SELECT id, customer_id, amount_cents FROM orders WHERE id = ?";
        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            try (var result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty();
                }
                var order = new Order(
                        result.getString("id"),
                        result.getString("customer_id"),
                        result.getLong("amount_cents"));
                return Optional.of(order);
            }
        } catch (SQLException exception) {
            throw new OrderPersistenceException("Could not find order", exception);
        }
    }
}
```

This adapter opens and closes a connection per operation. This is minimal for illustrating mapping; a real application would typically use a transaction manager or connection pool. Because `save` and `findById` hit a real database, integration tests can catch wrong column names, invalid SQL, parameter binding mistakes, or `BIGINT` reading errors.

## Verifying Saving and Reading Back Data

The most basic test saves a domain object, queries it back, and compares fields:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class JdbcOrderRepositoryIT {
    // Declare PostgreSQL container, DataSource, and repository as shown above.

    @Test
    void savesOrderAndReadsItBack() {
        var order = new Order("ORD-100", "CUS-21", 125_000);

        repository.save(order);

        var loaded = repository.findById("ORD-100");
        assertTrue(loaded.isPresent());
        assertEquals(order, loaded.orElseThrow());
    }
}
```

This test verifies the write and read paths against PostgreSQL. When mapping is wrong, such as reading the wrong column or writing the wrong type, the test fails immediately at the storage boundary. If the repository supports updates, deletes, or conditional queries, write dedicated tests for each of those contracts.

The `setUp()` snippet in the container declaration section is only a shortened skeleton. In the complete test class, use the implementation below instead of that skeleton method (do not declare two `setUp()` methods with the same name). This version runs migrations and cleans data before each test:

```java
import java.sql.SQLException;

@BeforeEach
void setUp() throws SQLException {
    dataSource = new PGSimpleDataSource();
    dataSource.setURL(POSTGRES.getJdbcUrl());
    dataSource.setUser(POSTGRES.getUsername());
    dataSource.setPassword(POSTGRES.getPassword());

    Flyway.configure()
            .dataSource(dataSource)
            .locations("classpath:db/migration")
            .load()
            .migrate();

    try (var connection = dataSource.getConnection();
         var statement = connection.createStatement()) {
        statement.executeUpdate("DELETE FROM orders");
    }

    repository = new JdbcOrderRepository(dataSource);
}
```

This setup uses `DELETE` to keep table cleanup explicit; for larger tables or tables with relationships, you can use `TRUNCATE ... RESTART IDENTITY CASCADE` matching the database and schema design. Never run broad cleanup indiscriminately if tables hold shared data outside the test's scope.

## Verifying Database Constraints

The domain constructor may reject invalid amounts before the adapter is called. However, the database still needs constraints because data can be written through multiple paths or via adapter bugs. Integration tests should verify that database constraints are actually enforced.

For example, the schema has `CHECK (amount_cents > 0)`. To verify the constraint, the test can execute direct SQL with invalid data, since the domain constructor prevents constructing an invalid object:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.sql.SQLException;
import org.junit.jupiter.api.Test;

@Test
void databaseRejectsNonPositiveAmount() throws SQLException {
    try (var connection = dataSource.getConnection();
         var statement = connection.prepareStatement(
                 "INSERT INTO orders (id, customer_id, amount_cents) VALUES (?, ?, ?)")) {
        statement.setString(1, "ORD-BAD");
        statement.setString(2, "CUS-21");
        statement.setLong(3, 0);

        assertThrows(SQLException.class, statement::executeUpdate);
    }
}
```

In PostgreSQL, constraint violations carry corresponding SQL states. If you need to distinguish a `CHECK` violation from other SQL errors, inspect the SQL state or constraint name in a manner appropriate to the driver and adapter contract. Avoid treating every error as "success" because a connection error could also cause the statement to fail.

Similarly, you can verify:

- Primary keys or unique constraints reject duplicate order IDs.
- Foreign keys reject references to nonexistent customers.
- `NOT NULL` rejects omitted required fields.
- Column types or length limits reject values outside the storage domain.

Prioritize testing constraints that matter for data integrity. You do not need to duplicate every domain check at the SQL layer if they are not designed as database constraints.

## Verifying Transactions and Rollback

Transactions ensure multiple database operations commit or roll back within a defined boundary. If a use case creates an order and its line items in the same transaction, a failure in a later step must leave no partial data behind.

An important note: the `JdbcOrderRepository` example above acquires a connection inside each method. If `saveOrder` and `saveLines` each acquire a separate connection, they do not automatically share the same transaction. To test real transactions, the application needs an explicit mechanism to share a transaction/connection, such as a transaction manager, unit of work, or passing a transaction-scoped connection.

With Spring, an integration test can run the use case inside a transaction and verify rollback per the transaction manager configuration. However, `@Transactional` on a test only rolls back operations participating in the Spring-managed transaction; it does not automatically roll back independent JDBC connections opened directly inside an adapter.

When testing rollback, verify both conditions:

1. Operations participate in the same transaction and no data is committed when a step fails.
2. A subsequent independent connection or transaction cannot see the rolled-back data.

Do not use `Thread.sleep()` to wait for a transaction to finish. Wait for synchronous operations to complete or use explicit synchronization/timeout mechanisms in asynchronous tests. For concurrency, write dedicated tests at the appropriate layer using independent transactions to simulate concurrent operations.

## Managing Test Data and Avoiding Order Dependence

A database container may be shared across multiple tests in the same class, so data must be cleaned up between tests. Several strategies exist:

| Strategy | Approach | When suitable and caveats |
| --- | --- | --- |
| Clean data before/after each test | `DELETE`, `TRUNCATE`, or delete by test key | Simple for small schemas; must handle foreign key order and avoid running in parallel on the same data |
| Transaction rollback | Run each test in a transaction and roll back | Fast, but effective only when all operations share the same managed transaction/connection |
| Separate database/schema per test | Create a new namespace and run migrations | Strong isolation; schema/container creation takes time and requires search path configuration |
| Dedicated container per class or suite | Each class/suite uses an ephemeral database | Isolated from shared environments; requires state cleanup between tests |

With parallel tests, `DELETE FROM orders` in `@BeforeEach` can wipe out data another test is using. You can disable parallelism for tests sharing a container, use separate schemas/databases per worker, or design data with unique keys and per-test cleanup. The strategy must be chosen explicitly rather than relying on execution order.

Several habits keep test data stable:

- Use unique identifiers per test, such as `ORD-100` or UUIDs generated inside the test.
- Do not rely on auto-increment IDs starting from a fixed number if the database preserves sequences across cleanups.
- Do not assume result ordering if a query lacks `ORDER BY`.
- Do not use current wall-clock time if the test checks time ranges; inject a `Clock` or fixed timestamp.
- Clean up dependent records or use a fresh schema when foreign keys complicate cleanup.
- Ensure cleanup runs even when a test fails, via lifecycle hooks or transaction management.

## Testing Migrations and the Real Schema

Migrations are part of the application and must be verified too. Common issues include duplicate migration names, missing migrations in build artifacts, wrong dependency ordering, incompatible changes, or migrations that only work on one database version.

Integration tests should initialize an empty database, run all migrations from scratch, and verify the adapter works against the resulting schema. If the project supports upgrading from older versions, add upgrade migration tests: create the schema at an older version, seed representative data, run new migrations, and inspect the migrated data.

Do not manually alter the container schema after migrations have run. If a test needs extra data, insert fixtures; if structural changes are needed, update migrations or explicitly managed test migrations.

## Verifying Queries, Pagination, and Data Types

Beyond saving/reading a single record, test the behaviors the adapter promises:

- Do lookups by key or attribute return the expected record?
- Does not-found return `Optional.empty()` or the contracted result?
- Is pagination stable when multiple records share the same sort value?
- Does `ORDER BY` define deterministic ordering?
- Are timestamps, timezones, decimals, and large types mapped accurately?
- Do queries handle `NULL` values in optional columns properly?
- Do filter conditions respect case sensitivity or required collation?

For example, if the repository API promises orders sorted by newest creation time, the query must have a deterministic order, usually adding a unique key as a secondary tie-breaker:

```sql
SELECT id, customer_id, amount_cents
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT ? OFFSET ?;
```

If you only use `ORDER BY created_at DESC` and several rows share the same timestamp, their relative order can shift. Integration tests against a real database verify that queries and pagination work properly on rows with identical sort values.

## Integrating Tests into CI

CI runners must be capable of running Docker or an equivalent test database service. A pipeline typically splits tests into two groups:

- Unit tests run on every change, require no external services, and provide fast feedback.
- Integration tests start a database container, run migrations, verify adapters, and stop the container.

You can name tests by convention such as `*Test` for unit tests and `*IT` for integration tests, then configure Gradle/JUnit to run the appropriate group. If the project wants all integration tests to run with the `test` task, ensure execution time and Docker requirements fit the pipeline. Crucially, do not accidentally exclude the integration test group from CI.

When CI fails, logs should distinguish container startup errors, migration errors, connection errors, and assertion failures. Never print passwords or URLs containing secrets into logs. If a container fails to start, check Docker daemon accessibility, container permissions, image registry access, and runner resources.

Never use a production database or real customer data for integration tests. Test data should be synthetic, reproducible, and destroyed along with the ephemeral environment.

## Red–Green–Refactor Workflow for Database Adapters

TDD applies directly to adapters one persistence behavior at a time:

1. **Red – describe the contract:** write an integration test for the desired behavior, such as saving an order and reading it back. Run the test and confirm it fails because the adapter is not implemented or behaves incorrectly.
2. **Green – minimal implementation:** write the SQL and mapping needed to pass the test. Re-run the test against the real database.
3. **Refactor – improve structure:** extract mappings, reduce SQL duplication, clarify error handling, or refine transaction boundaries. Re-run the relevant integration tests.
4. **Add constraints:** write tests for duplicate IDs, invalid values, missing references, or other edge cases.
5. **Verify migrations:** start an empty database from scratch using current migrations to confirm the schema matches the adapter.
6. **Integrate into CI:** ensure this test group runs in the pipeline with an isolated database environment.

In the Red step, the failure must come from the behavior under test. If the container fails to start, the driver cannot connect, or migration configuration is broken, that is a test environment/setup failure—not proof that the SQL adapter violates its contract. Distinguish these two failure modes so you do not edit production code when the fault lies in the test harness.

## Common Mistakes When Testing Against a Real Database

### Using a Different Database Than Production

H2 or SQLite may fit some tests, but they do not guarantee identical behavior to PostgreSQL, MySQL, or SQL Server. If the adapter relies on engine-specific syntax, constraints, or data types, use the exact DBMS in integration tests.

### Sharing a Database Across Multiple Tests

Tests can fail flakily due to stale data, key collisions, or another test's cleanup. Use isolated containers/schemas and deterministic data.

### Testing Only the Happy Path

Successful save and read does not cover constraints, missing data, empty queries, rollbacks, or boundary mappings. Add high-risk cases according to the adapter contract.

### Rollback Not Actually Covering Adapter Operations

A test annotated with `@Transactional` while the adapter opens its own fresh connections can commit independently. Verify all operations participate in the same transaction manager or use a properly designed unit of work.

### Hand-Creating a Schema Different from Migrations

Tests may pass against a hand-crafted schema while deployment fails when real migrations execute. Use the actual migrations or managed schema upgrade tests.

### Using Oversized Fixture Data

Large fixtures make tests slow and hard to understand. Create only the data needed for the behavior under test; use clear builders or helpers when data structures are complex.

### Skipping Cleanup When a Test Fails

Leftover data causes subsequent runs to yield different results. Use lifecycle hooks, properly scoped transaction rollbacks, or automatically destroyed ephemeral environments.

## Practice Roadmap

| Stage | Activity | Done criteria |
| --- | --- | --- |
| 1. Understand the adapter contract | List save, read, update, delete, and error behaviors | Domain rules are distinguished from database properties |
| 2. Create an isolated database | Start PostgreSQL with Testcontainers | Tests do not need a shared or production database |
| 3. Manage the schema | Run migrations from an empty database | Test schema is created from the same migrations as the app |
| 4. Verify mappings | Save and reload domain objects via the JDBC adapter | SQL, parameter binding, and field mappings work accurately |
| 5. Verify constraints | Test duplicate keys, `NOT NULL`, foreign keys, and `CHECK` | Database enforces required constraints |
| 6. Verify transactions | Induce an error mid-transaction and assert rollback | No partial data remains after a failed transaction |
| 7. Verify CI | Run the integration suite on a Docker-enabled pipeline | Tests are stable, diagnostic logs are clear, and no real data is used |

## Integration Test Review Checklist for Database Adapters

- Tests connect to the exact DBMS and version that must be supported.
- The database is created separately and destroyed or cleaned in a controlled manner.
- The schema is initialized using migrations managed in the repository.
- Tests prepare their own data and do not depend on execution order.
- Save/read round-trips and important mappings are verified.
- Critical constraints and error cases are verified on a real database.
- Transaction tests use the real transaction boundary without assuming automatic rollback.
- Parallel tests do not share data subject to cross-test cleanup.
- CI runs the integration test suite and clearly separates environment errors from assertion failures.
- No production credentials or real personal data are used.

Verifying database adapters against a real database in an isolated environment provides evidence that unit tests with fakes cannot supply. When the database is provisioned separately, the schema comes from real migrations, test data is deterministic, and each test has independent state, a team can detect SQL, mapping, constraint, and transaction defects early. Combining this integration test layer with fast unit tests allows TDD to protect both business rules and the application's storage boundary.
