# Adding Integration Tests to Verify a Real Adapter

Unit tests can confirm a service invokes the right port and reacts properly to a test double. However, tests using a fake repository or mocking JDBC do not prove that SQL statements, column mappings, drivers, and the real database work together. To verify that boundary, we need **integration tests** that run the real adapter against real infrastructure in a controlled test environment.

This practice belongs to module `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. The module guides practicing Test-Driven Development following the Red–Green–Refactor cycle, using JUnit, test doubles, boundary case testing, and dependency handling to create fast feedback and safe code changes. In the **Practice** chapter, we will verify a real `JdbcOrderRepository` using JUnit 5 and PostgreSQL running in Testcontainers.

## 1. Practice Objectives

After this lesson, learners can:

- Distinguish unit tests using test doubles from integration tests verifying real adapters.
- Define the contract of a repository port and the behaviors needing verification at the adapter.
- Launch a test PostgreSQL instance with Testcontainers and configure real JDBC.
- Verify saving, querying, data mapping, and database constraints.
- Use the Red–Green–Refactor cycle to develop an adapter behavior by behavior.
- Keep tests independent, data repeatable, and the test environment cleaned up.

## 2. Why Verify the Real Adapter?

In the Ports and Adapters architecture, the business layer calls a port describing the capability needed; an adapter implements the port to communicate with a specific technology. For example, `OrderRepository` is the port used by the application, while `JdbcOrderRepository` is the adapter using JDBC and PostgreSQL.

Service unit tests can replace `OrderRepository` with a fake to test business logic. That approach is fast and useful, but it does not verify details owned by the adapter:

- Do SQL statements have the right table names, column names, and parameter order?
- Can the JDBC driver connect to the database?
- Does `PreparedStatement` pass the right types and values?
- Does `ResultSet` map data accurately back into domain objects?
- Are primary keys and constraints enforced by the database?
- Does the adapter handle missing records and SQL errors properly?

Integration tests run the real adapter with a real database in a test environment to answer these questions. Tests can still use ephemeral infrastructure, such as a PostgreSQL container, without replacing the adapter or driver with mocks.

| Test Type | Real Objects | Replaceable Objects | What Is Verified |
|---|---|---|---|
| Service unit test | Service logic | Repository port via fake/mock | Business rules and service coordination |
| Adapter integration test | JDBC adapter, driver, and PostgreSQL | Do not mock the adapter or database | SQL, mapping, connectivity, and constraints |
| End-to-end test | Multiple application components | Replace only defined out-of-scope services | Business flow across the system |

There is no need to turn every unit test into an integration test. Keep pure-logic tests fast, and add a focused set of integration tests at high-risk technical boundaries.

## 3. Problem Statement and Contract to Verify

We build a repository persisting order information with these fields:

| Field | Data Type | Rule |
|---|---|---|
| `order_id` | `VARCHAR(64)` | Primary key, must not duplicate |
| `customer_id` | `VARCHAR(64)` | Required value |
| `total_vnd` | `BIGINT` | VND amount, non-negative |
| `status` | `VARCHAR(20)` | Order status |

The port provides two behaviors:

1. `save(order)`: saves an order. If the ID already exists or data violates a constraint, the operation fails.
2. `findById(id)`: returns an `Optional` containing the order if found, or `Optional.empty()` if absent.

Tests need to prove three main scenarios: saving then reading back matching data, querying a non-existent ID returns empty, and the database rejects a negative total. The example uses VND so monetary amounts are represented as integer dong without needing decimal scale rules in this lesson.

## 4. Project and Testcontainers Setup

Examples use Java 17, Maven, JUnit 5, PostgreSQL JDBC, and Testcontainers. Testcontainers requires Docker or a compatible running container environment. Directory structure:

```text
order-persistence/
├── pom.xml
└── src/
    ├── main/java/com/example/orders/
    │   ├── OrderSnapshot.java
    │   ├── OrderRepository.java
    │   ├── JdbcOrderRepository.java
    │   └── OrderPersistenceException.java
    └── test/java/com/example/orders/
        └── JdbcOrderRepositoryIT.java
```

Main configuration in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <junit.version>5.10.2</junit.version>
    <testcontainers.version>1.20.4</testcontainers.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>42.7.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${testcontainers.version}</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <version>${testcontainers.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.11.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>3.2.5</version>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

The versions above are pinned examples for a reproducible setup. Existing projects should use versions compatible with their JDK, Maven, and dependency management. The PostgreSQL JDBC driver is placed in test scope in the example because the adapter is only used inside this practice; in a real application, the driver belongs to the deployment module's runtime.

The test class has the `IT` suffix so Maven Failsafe recognizes it as an integration test. Run with:

```bash
mvn verify
```

`mvn test` runs regular unit tests via Surefire. `mvn verify` runs Failsafe's integration-test and verify phases as well. If Docker is unavailable, Testcontainers cannot start PostgreSQL and integration tests will fail with an environment error; skipped or unstarted tests must never be interpreted as proving the adapter is verified.

## 5. Red: Describe Save and Read-Back Behavior

First, create the shared data type for the repository contract. `OrderSnapshot.java`:

```java
package com.example.orders;

public record OrderSnapshot(
        String id,
        String customerId,
        long totalVnd,
        String status) {
}
```

The record holds the order data the adapter needs to persist. This example omits domain validation inside the record so the integration test can pass a negative value and prove the database constraint is enforced. In a real application, aggregates or value objects should still enforce non-negativity rules before data reaches the persistence layer.

Create the `OrderRepository.java` port:

```java
package com.example.orders;

import java.util.Optional;

public interface OrderRepository {
    void save(OrderSnapshot order);
    Optional<OrderSnapshot> findById(String id);
}
```

Write the first integration test for round-trip behavior. Create `JdbcOrderRepositoryIT.java`:

```java
package com.example.orders;

import java.util.Optional;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class JdbcOrderRepositoryIT {
    private OrderRepository repository;

    @Test
    void savesOrderAndReadsBackTheSameData() {
        OrderSnapshot expected = new OrderSnapshot(
                "order-1001", "customer-42", 250_000L, "PLACED");

        repository.save(expected);

        assertEquals(Optional.of(expected), repository.findById("order-1001"));
    }
}
```

The snippet above describes the behavior before the adapter exists. For the test to compile, create `JdbcOrderRepository` with a constructor taking `DataSource` and stubbed methods. When running the integration test against an empty table, the test must fail because the data is not persisted or the adapter does not yet execute queries. Compilation errors from missing imports or Maven configuration are not a Red signal yet; fix those so the test executes and fails due to behavior.

## 6. Starting Real PostgreSQL and Creating a Fresh Schema Per Test

Add Testcontainers configuration and fixtures to `JdbcOrderRepositoryIT`. The container starts once for the test class; the table is recreated before each test so data does not leak across cases.

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Optional;

import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeEach;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import org.postgresql.ds.PGSimpleDataSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
class JdbcOrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private OrderRepository repository;

    @BeforeEach
    void setUp() throws SQLException {
        PGSimpleDataSource dataSource = new PGSimpleDataSource();
        dataSource.setUrl(POSTGRES.getJdbcUrl());
        dataSource.setUser(POSTGRES.getUsername());
        dataSource.setPassword(POSTGRES.getPassword());

        createSchema(dataSource);
        repository = new JdbcOrderRepository(dataSource);
    }

    private void createSchema(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {
            statement.execute("DROP TABLE IF EXISTS orders");
            statement.execute("""
                    CREATE TABLE orders (
                        order_id VARCHAR(64) PRIMARY KEY,
                        customer_id VARCHAR(64) NOT NULL,
                        total_vnd BIGINT NOT NULL CHECK (total_vnd >= 0),
                        status VARCHAR(20) NOT NULL
                    )
                    """);
        }
    }
}
```

`PostgreSQLContainer` starts a real PostgreSQL server in a container and provides a dynamic JDBC URL, username, and password. `PGSimpleDataSource` uses the real PostgreSQL driver to establish connections. Do not hard-code ports or connection credentials because Testcontainers may map different ports across runs.

The DDL in the example creates a simple table so the lesson is self-contained. In a real project, run Flyway or Liquibase migrations just like the application environment instead of duplicating the schema in tests. Doing so ensures integration tests verify the exact schema the application will deploy.

## 7. Green: Implement the Real JDBC Adapter

Create `OrderPersistenceException.java` to translate SQL errors into an exception at the persistence boundary:

```java
package com.example.orders;

public final class OrderPersistenceException extends RuntimeException {
    public OrderPersistenceException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Create `JdbcOrderRepository.java`. The adapter uses real `DataSource`, `PreparedStatement`, and `ResultSet`:

```java
package com.example.orders;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

import javax.sql.DataSource;

public final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    public JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    @Override
    public void save(OrderSnapshot order) {
        String sql = """
                INSERT INTO orders (order_id, customer_id, total_vnd, status)
                VALUES (?, ?, ?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, order.id());
            statement.setString(2, order.customerId());
            statement.setLong(3, order.totalVnd());
            statement.setString(4, order.status());
            statement.executeUpdate();
        } catch (SQLException exception) {
            throw new OrderPersistenceException(
                    "Could not save order " + order.id(), exception);
        }
    }

    @Override
    public Optional<OrderSnapshot> findById(String id) {
        String sql = """
                SELECT order_id, customer_id, total_vnd, status
                FROM orders
                WHERE order_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    return Optional.empty();
                }

                OrderSnapshot order = new OrderSnapshot(
                        resultSet.getString("order_id"),
                        resultSet.getString("customer_id"),
                        resultSet.getLong("total_vnd"),
                        resultSet.getString("status"));

                return Optional.of(order);
            }
        } catch (SQLException exception) {
            throw new OrderPersistenceException(
                    "Could not find order " + id, exception);
        }
    }
}
```

The adapter opens a connection per operation and closes the connection, statement, and result set using try-with-resources. `PreparedStatement` binds values as parameters, avoiding concatenating user data directly into SQL. Once the schema and test fixtures are in place, the round-trip test should turn green.

This is a real adapter because the test calls `JdbcOrderRepository`, the PostgreSQL JDBC driver, and a real PostgreSQL server. There are no mocks for `DataSource`, `Connection`, `PreparedStatement`, or the database.

## 8. Testing the Record-Not-Found Case

The repository needs to distinguish "data absent" from query failures. When an ID does not exist, the contract specifies `Optional.empty()`, without throwing an exception.

Add a test to `JdbcOrderRepositoryIT`:

```java
@Test
void returnsEmpty_whenOrderIdDoesNotExist() {
    assertEquals(Optional.empty(), repository.findById("missing-order"));
}
```

The test runs against an empty database freshly created by `@BeforeEach`. If the adapter returns `null`, throws an error, or returns a default object, the test will catch it. This case also confirms the query uses the proper `WHERE order_id = ?` condition.

## 9. Verifying Database Constraints

Unit tests can verify validation inside domain objects, but only database integration tests confirm SQL constraints are actually enforced. The schema has `CHECK (total_vnd >= 0)`. Add import:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
```

Add the following method to `JdbcOrderRepositoryIT`:

```java
@Test
void rejectsNegativeTotal_whenDatabaseConstraintIsViolated() {
    OrderSnapshot invalid = new OrderSnapshot(
            "order-negative", "customer-42", -1L, "PLACED");

    assertThrows(OrderPersistenceException.class, () -> repository.save(invalid));
    assertEquals(Optional.empty(), repository.findById("order-negative"));
}
```

PostgreSQL rejects the insert statement for violating `CHECK`; the adapter translates `SQLException` into `OrderPersistenceException`. The test then confirms no record was persisted. This test does not replace domain validation: checking in the business domain gives early feedback, while database constraints protect data against bugs from other write paths.

Make sure `assertThrows` is imported once at the top of the test file. When assembling the snippets into one complete class, the imports and fixtures from the server-setup section and the test methods in this section must live together inside `JdbcOrderRepositoryIT`.

## 10. Testing Primary Keys and Duplicate Data Errors

`order_id` is the primary key, so two records cannot share the same ID. Integration tests can verify this constraint and how the adapter reports the error:

```java
@Test
void rejectsDuplicateOrderId() {
    OrderSnapshot first = new OrderSnapshot(
            "order-duplicate", "customer-1", 100_000L, "PLACED");
    OrderSnapshot second = new OrderSnapshot(
            "order-duplicate", "customer-2", 200_000L, "PAID");

    repository.save(first);

    assertThrows(OrderPersistenceException.class, () -> repository.save(second));
    assertEquals(Optional.of(first), repository.findById("order-duplicate"));
}
```

The test does not merely check that an exception is thrown; it also confirms the first record remains intact after the duplicate insert attempt. This is an example of data integrity at the persistence boundary.

## 11. Complete Assembled Integration Test

The test snippets above were incremental steps in the TDD cycle. Once completed, `JdbcOrderRepositoryIT.java` can be assembled into a single class as follows:

```java
package com.example.orders;

import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Optional;

import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.postgresql.ds.PGSimpleDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Testcontainers
class JdbcOrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private OrderRepository repository;

    @BeforeEach
    void setUp() throws SQLException {
        PGSimpleDataSource dataSource = new PGSimpleDataSource();
        dataSource.setUrl(POSTGRES.getJdbcUrl());
        dataSource.setUser(POSTGRES.getUsername());
        dataSource.setPassword(POSTGRES.getPassword());

        createSchema(dataSource);
        repository = new JdbcOrderRepository(dataSource);
    }

    private void createSchema(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {
            statement.execute("DROP TABLE IF EXISTS orders");
            statement.execute("""
                    CREATE TABLE orders (
                        order_id VARCHAR(64) PRIMARY KEY,
                        customer_id VARCHAR(64) NOT NULL,
                        total_vnd BIGINT NOT NULL CHECK (total_vnd >= 0),
                        status VARCHAR(20) NOT NULL
                    )
                    """);
        }
    }

    @Test
    void savesOrderAndReadsBackTheSameData() {
        OrderSnapshot expected = new OrderSnapshot(
                "order-1001", "customer-42", 250_000L, "PLACED");

        repository.save(expected);

        assertEquals(Optional.of(expected), repository.findById("order-1001"));
    }

    @Test
    void returnsEmpty_whenOrderIdDoesNotExist() {
        assertEquals(Optional.empty(), repository.findById("missing-order"));
    }

    @Test
    void rejectsNegativeTotal_whenDatabaseConstraintIsViolated() {
        OrderSnapshot invalid = new OrderSnapshot(
                "order-negative", "customer-42", -1L, "PLACED");

        assertThrows(OrderPersistenceException.class, () -> repository.save(invalid));
        assertEquals(Optional.empty(), repository.findById("order-negative"));
    }

    @Test
    void rejectsDuplicateOrderId() {
        OrderSnapshot first = new OrderSnapshot(
                "order-duplicate", "customer-1", 100_000L, "PLACED");
        OrderSnapshot second = new OrderSnapshot(
                "order-duplicate", "customer-2", 200_000L, "PAID");

        repository.save(first);

        assertThrows(OrderPersistenceException.class, () -> repository.save(second));
        assertEquals(Optional.of(first), repository.findById("order-duplicate"));
    }
}
```

Classes `OrderSnapshot`, `OrderRepository`, `JdbcOrderRepository`, and `OrderPersistenceException` are placed in `src/main/java` as in previous sections. Place the test in `src/test/java` and use the matching package so imports stay consistent.

## 12. Independent Data and Test Isolation

Integration tests can become flaky if multiple tests share data or depend on execution order. In the example, `@BeforeEach` drops and recreates the table before each test, so every case starts from an empty state.

For a larger suite, choose one of these approaches:

- Use a separate schema per test or per test class.
- Use transaction rollback after each test if the adapter and framework support explicit transaction boundaries.
- Use data with unique IDs and clean up created records.
- Use a dedicated database container per test class or suite, while isolating schemas.

Do not run tests in parallel that simultaneously execute `DROP TABLE` and `CREATE TABLE` on the same schema. If parallel execution is enabled, assign independent schemas or databases per worker, or disable parallelism for this test group.

Testcontainers typically reuses a container across tests within the same class and tears it down after the class finishes. Database tables still must be reset or isolated; container lifecycle does not automatically give each test an empty database.

## 13. Using Real Migrations Instead of DDL Written in Tests

The `CREATE TABLE` snippet in the example works well for quickly explaining the adapter, but in projects using Flyway or Liquibase, integration tests should run real migrations. The workflow then is:

1. Start the PostgreSQL container.
2. Configure the migration tool with the container's JDBC URL, username, and password.
3. Run all migrations just like the deployment environment.
4. Initialize `JdbcOrderRepository` with the same `DataSource`.
5. Run save, query, and constraint tests.

This tests both the migrations and the adapter. It reduces the risk of tests creating a schema that diverges from production. Do not maintain a separate DDL script in tests if the project already has migrations as the source of truth.

## 14. Integrating with Red–Green–Refactor

Integration tests can be developed using TDD, though they typically run slower than unit tests. Keep the loop focused:

1. **Red:** write a round-trip test for a single record and run it against the PostgreSQL container. The test fails because the adapter does not save yet or maps incorrectly.
2. **Green:** write the minimal `INSERT` and `SELECT` statements to make the test pass.
3. **Refactor:** extract mappings, name SQL clearly, or centralize exception handling; rerun tests after each change.
4. **Next Red:** add tests for missing records, negative constraints, or duplicate IDs.
5. **Green:** add proper handling in the adapter or schema.
6. **Refactor:** verify JDBC resources are closed, queries use parameter binding, and data is not mutated unintentionally.

There is no need to launch a PostgreSQL container for every test in the project. Domain and service unit tests continue running fast with fakes or mocks. Integration tests should focus on adapters and contracts that truly depend on technology.

## 15. What These Integration Tests Verify and Do Not Verify

| Verified in the Example | Not Verified by These Tests Alone |
|---|---|
| JDBC driver connects to the PostgreSQL container | Production network, TLS, proxy, and secret configurations |
| Insert and select statements work on the created schema | Production migrations if tests do not run real migrations |
| Columns map accurately back to `OrderSnapshot` | Concurrent load, deadlocks, and production-scale performance |
| Duplicate IDs are rejected by the database | Application-wide retry or conflict handling workflows |
| Non-negative total constraint is enforced | Validation across all APIs and other write paths |
| Missing ID returns `Optional.empty()` | Complete end-to-end business flows across multiple services |

Clarifying scope avoids overstating test results. A green adapter integration test is evidence for the tested behaviors in a specific environment; it does not prove the entire production system works.

## 16. Common Mistakes When Testing Real Adapters

| Mistake | Consequence | How to Improve |
|---|---|---|
| Mocking `DataSource` or `Connection` in integration tests | Does not verify real SQL and driver | Use a real `DataSource` pointing to the database container |
| Using H2 when production uses PostgreSQL without noting differences | Dialect, data type, or constraint differences may be missed | Use the same engine as production when compatibility matters |
| Hard-coding database ports | Conflicts across runs and CI | Obtain the dynamic JDBC URL from Testcontainers |
| Not resetting data between tests | Tests depend on order or stale data | Reset schema, use transaction rollback, or isolate schemas |
| Using SQL string concatenation with input data | Risk of SQL injection and escaping bugs | Use `PreparedStatement` with parameter binding |
| Failing to close JDBC resources | Leaks connections, statements, or result sets | Use try-with-resources |
| Checking only returned objects without reading back from the database | May only verify in-memory data | Save and then query via the adapter and compare results |
| Writing custom test schemas diverging from production migrations | Tests pass while deployment fails | Run real migrations in tests |
| Ignoring Docker errors while marking tests as passing | No evidence the adapter ran | Report unrun tests clearly as environment failures |
| Using integration tests for all pure logic | Slow suite and harder diagnosis | Keep unit tests for domain logic, integrate at boundaries |

## 17. Checklist Before Accepting Integration Tests

- [ ] Tests invoke the real adapter through the production interface or API.
- [ ] `DataSource` and JDBC driver are real, not mocked.
- [ ] Database engine is compatible with the target environment being verified.
- [ ] Test container or database is provisioned and cleaned up automatically.
- [ ] Schema is created from real migrations or controlled test DDL.
- [ ] Tests verify both saving and reading back through the adapter.
- [ ] Includes record-not-found case and at least one important constraint.
- [ ] Each test has isolated data and does not depend on execution order.
- [ ] SQL uses `PreparedStatement` and JDBC resources are properly closed.
- [ ] Test failures caused by Docker or database unavailability are reported as environment errors, not passes.
- [ ] The scope of what tests prove is accurately stated; never extrapolated into production guarantees.

## 18. Extension Exercises

Once the repository round-trip is complete, continue with the following behaviors using separate TDD cycles:

1. Add `updateStatus(id, status)` and verify affected row counts when the ID exists or does not exist.
2. Add `findByCustomerId` and assert result ordering according to a clearly stated rule.
3. Add a timestamp `created_at` field and verify how JDBC maps UTC timestamps.
4. Add a transaction saving an order along with an audit record; when the audit fails, verify both operations roll back.
5. Run the same contract test against `JdbcOrderRepository` and a fake repository to compare how both implementations obey the port.

Do not add transactions, sorting orders, or update policies until the contract is defined. Each extended behavior requires its own expected results and failure conditions.

## 19. Conclusion

Integration testing a real adapter provides evidence that unit tests using fakes or mocks cannot supply. With JUnit 5, Testcontainers, and PostgreSQL, we can verify the JDBC adapter, SQL statements, data mapping, and constraints against a real database engine. Keeping unit tests for business logic, adding integration tests at technical boundaries, and developing each behavior via Red–Green–Refactor keeps the test suite both fast to respond and capable of verifying error-prone implementation details.
