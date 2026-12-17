# Cleaning Up Data and Separating Fast Tests from Integration Tests

In the **Data Persistence** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, tests involving data persistence must manage the lifecycle of the data and resources they create. A test case must start from a known state, execute the action, assert the result, and clean up the data it owns. If leftover data remains, subsequent test cases may receive unexpected inputs and produce flaky results.

Not every test needs to boot a database or call external services. Organizing two feedback loops lets the team get fast feedback during development while still verifying that real components wire together properly:

- **Fast test loop:** verifies rules and behaviors in memory, with minimal dependencies, small datasets, and deterministic results.
- **Integration test loop:** verifies real components working together, such as repositories with a test database, transactions, migrations, or adapters.

The two loops complement each other. The fast loop catches bugs early and pinpoints causes; the integration loop verifies risks that fakes or mocks cannot prove.

## Data Lifecycle in a Test Case

A test case involving data persistence typically goes through four steps:

1. **Arrange:** create the required initial data and state.
2. **Act:** invoke the behavior under test.
3. **Assert:** verify outcomes, state, and meaningful side effects.
4. **Cleanup:** roll back or delete resources created by the test case.

For example, when testing order persistence, the test case creates an order with a unique identifier, saves it via the repository, reads it back, and verifies important fields. Afterward, test data must be rolled back or deleted so other test cases cannot see it.

Fixtures should be small and reflect the exact conditions of the behavior under test. If a test only needs an order with two lines, do not create customers, payments, shipping, and event history unless they matter to the contract.

Test data needs clear ownership. A test case should clean up only data it created itself. Avoid broad deletion commands like wiping entire tables or cleaning a shared database, as that can erase data belonging to other tests or other users of the environment.

## Separating the Fast Test Loop from the Integration Loop

The fast loop focuses on business logic and how a component uses its dependencies' contracts. The integration loop focuses on whether real dependency implementations wire up properly and uphold expected behavior.

| Characteristic | Fast test loop | Integration test loop |
|---|---|---|
| Goal | Verify local rules and behaviors | Verify real components connect properly |
| Dependencies | Real in-memory objects, fakes, or stubs | Test database, filesystem, broker, or adapter |
| Data | Small, created fresh per test case | Test data with isolated namespace or transaction |
| Speed | Fast, run continuously | Slower due to initialization and I/O |
| Typical bugs caught | Rules, edge cases, state transitions | SQL, mappings, transactions, schemas, configuration, and protocols |
| Cleanup approach | Discard instances or reset fixtures | Rollback, delete by identifier, isolated schema, or destroy environment |
| When run | Continuously during development | Before integration, in CI, or on an appropriate schedule |

Do not treat a fast loop substituting a fake for a database as proof that real SQL works. Conversely, do not spin up a database for every test case just to check a pure calculation.

A sensible strategy keeps most examples in the fast loop and adds an appropriate number of integration tests at risky boundaries.

## Fast Loop: Testing Logic Without a Real Database

Suppose an order ingestion service must reject duplicate order IDs and save valid new orders. The duplicate rule can be tested using an in-memory repository.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

interface OrderRepository {
    Optional<Order> findById(String id);
    void save(Order order);
}

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }
}
~~~

The service uses the repository contract:

~~~java
final class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    void create(Order order) {
        if (repository.findById(order.id()).isPresent()) {
            throw new DuplicateOrderException(order.id());
        }

        repository.save(order);
    }
}
~~~

A fast test creates a fresh repository for each test case:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderServiceTest {
    private InMemoryOrderRepository repository;
    private OrderService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryOrderRepository();
        service = new OrderService(repository);
    }

    @Test
    void storesNewOrder() {
        Order order = Order.sample("ORDER-101");

        service.create(order);

        assertTrue(repository.findById("ORDER-101").isPresent());
    }

    @Test
    void rejectsDuplicateOrderId() {
        Order order = Order.sample("ORDER-101");
        service.create(order);

        assertThrows(
            DuplicateOrderException.class,
            () -> service.create(order)
        );
    }
}
~~~

Each test case gets its own repository, so data does not persist across test cases. No teardown is needed to clear the Map; once the test instance and its references are released, the in-memory fixture ends its lifecycle.

The fast loop verifies OrderService logic against the repository contract. It does not yet verify SQL queries, unique constraints, or real database transactions. Those risks belong in the integration loop.

## Cleaning Up Data in Integration Tests

Integration tests typically write data into a real system or test environment. Several cleanup approaches exist; the choice depends on the database, transactions, and how the application opens connections.

### Approach 1: Roll Back Transaction After Each Test Case

If the repository and code under test share the same connection/transaction, you can begin a transaction before the test and roll it back afterward. Written data is never committed.

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class JdbcOrderRepositoryTest {
    private final DataSource dataSource = TestDatabase.dataSource();

    private Connection connection;
    private JdbcOrderRepository repository;

    @BeforeEach
    void beginTransaction() throws SQLException {
        connection = dataSource.getConnection();
        connection.setAutoCommit(false);
        repository = new JdbcOrderRepository(connection);
    }

    @AfterEach
    void rollbackTransaction() throws SQLException {
        if (connection != null) {
            try {
                connection.rollback();
            } finally {
                connection.close();
            }
        }
    }

    // Tests use the repository built from this same connection.
}
~~~

This approach is fast and cleans up cleanly when all operations stay in the same transaction. However, watch its limitations:

- If production code opens another connection from a connection pool, rolling back the test connection does not undo operations on the other connection.
- If the application commits the transaction internally, the test cannot roll back committed work.
- Sending messages, calling APIs, or writing files outside the database do not automatically roll back with the transaction.
- Some databases handle DDL or sequences under their own rules; rollback does not necessarily restore every auxiliary state.
- Transactions can affect concurrency tests if locks are held too long.

Therefore, rollback is reliable only when transaction boundaries are controlled and the test genuinely covers the same connection or transaction used by production code.

### Approach 2: Delete by Identifier Created by the Test Case

If the application manages its own connections or needs to verify commits, generate a unique identifier per test case and delete that exact record in teardown.

~~~java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OrderRepositoryIntegrationTest {
    private final OrderRepository repository =
        TestDatabase.orderRepository();

    private String testOrderId;

    @BeforeEach
    void setUp() {
        testOrderId = "test-" + UUID.randomUUID();
    }

    @AfterEach
    void cleanUp() {
        repository.deleteById(testOrderId);
    }

    @Test
    void savesAndReadsOrder() {
        Order order = Order.sample(testOrderId);

        repository.save(order);

        assertEquals(
            order,
            repository.findById(testOrderId).orElseThrow()
        );
    }
}
~~~

Unique identifiers prevent collisions across parallel test cases. Cleanup deletes only the current test case's order.

If data has parent-child relationships, determine deletion order according to foreign keys or use verified cascades. Do not assume deleting a parent record always removes all child data unless the schema explicitly defines that behavior.

### Approach 3: Dedicated Database or Schema Per Test Group

For systems with complex data writes, you can create a dedicated database or schema per worker, process, or test group. When the group finishes, destroy the entire namespace.

This increases isolation and fits parallel test execution, though initialization cost is higher. You can keep one database container for a test class and use separate schemas or per-test identifiers, provided test cases do not share mutable data inadvertently.

Even when using Testcontainers or a dedicated container per suite, you still need per-test record or schema cleanup. A separate container does not automatically guarantee each test starts with clean data if the container is reused.

## Choosing Cleanup Strategy by Resource Type

Not every resource can be rolled back. Choose cleanup according to actual side effects:

| Resource | Common isolation and cleanup approach |
|---|---|
| In-memory objects | Create fresh instances per test case |
| Database records | Roll back transaction or delete by ID |
| Test tables/schemas | Create separate schema or perform controlled reset |
| Files and directories | Dedicated temporary directory per test case |
| Message queues | Dedicated queue/topic or correlation ID; drain only the case's messages |
| Caches | Namespaced keys; delete only matching keys |
| Object storage | Unique prefix per test run; delete prefix upon completion |
| Containers or processes | Stop and release in teardown |
| Mock servers | Start with isolated port and data; shut down after case or class |
| Async tasks | Wait for completion via bounded signal with timeout, then clean up related messages or state |

Cleanup should be symmetric: whichever test creates a resource is responsible for releasing it. If a resource is shared across multiple test cases, define clear ownership and lifecycle rules.

## Using @TempDir for File Data

JUnit 5 provides **@TempDir** to create temporary directories for tests. The directory is managed along the test lifecycle and suits verifying file reads/writes without leaving artifacts in the project directory.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CsvImportFileTest {
    @TempDir
    Path tempDir;

    @Test
    void readsRowsFromTemporaryFile() throws Exception {
        Path input = tempDir.resolve("orders.csv");
        Files.writeString(
            input,
            "ORDER-101,15000\nORDER-102,25000\n"
        );

        CsvOrderReader reader = new CsvOrderReader();

        assertEquals(2, reader.read(input).size());
    }
}
~~~

Each test receives its own temporary directory as managed by JUnit. Do not use a fixed path inside a shared working directory across tests, as parallel test cases can overwrite or delete each other's files.

If tests must verify file permissions, file locking, or OS-specific filesystem behavior, that is an integration risk and should run in a controlled environment.

## Cleanup Must Not Hide Test Failures

Teardown must release resources even if assertions or actions fail. However, cleanup must not swallow errors or mask the original failure cause.

JUnit runs **@AfterEach** methods after every test, even when the test throws an error. For resources implementing **AutoCloseable**, prefer try-with-resources to close immediately within the usage scope.

~~~java
@Test
void readsOrderWithinTransaction() throws Exception {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            JdbcOrderRepository repository =
                new JdbcOrderRepository(connection);

            repository.save(Order.sample("ORDER-TEMP"));

            assertTrue(
                repository.findById("ORDER-TEMP").isPresent()
            );
        } finally {
            connection.rollback();
        }
    }
}
~~~

If cleanup fails, let the failure appear in the report while preserving the primary cause. Never write:

~~~java
try {
    repository.deleteById(testId);
} catch (Exception ignored) {
    // Do nothing.
}
~~~

This approach can leave leftover data while the test suite still reports green. If cleanup is part of the isolation guarantee, cleanup failures must be detected and addressed.

For shared resources, teardown must not wipe the entire environment. For instance, do not run a statement deleting the entire orders table on a database shared by multiple workers. Delete by the test run's ID or namespace.

## Classifying Tests with JUnit 5 Tags

JUnit 5 supports tags to separate the fast test loop from the integration loop. For example:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("fast")
class OrderServiceTest {
    @Test
    void rejectsDuplicateOrderId() {
        // Fast test with an in-memory repository.
    }
}
~~~

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class JdbcOrderRepositoryIntegrationTest {
    @Test
    void persistsOrderInDatabase() {
        // Test against a real test database.
    }
}
~~~

Tags are only classification metadata. Build tools must be configured to include or exclude matching tags. A simple Gradle Groovy configuration can exclude integration tests from the fast task and register a dedicated task:

~~~groovy
tasks.test {
    useJUnitPlatform {
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    description = 'Runs tests that use integration infrastructure.'
    group = 'verification'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration'
    }

    shouldRunAfter tasks.test
}
~~~

Once configured, the team can run:

~~~bash
./gradlew test
./gradlew integrationTest
~~~

The second command is available only when the **integrationTest** task is declared in the build. With Maven or other tools, configure tag inclusion/exclusion according to the corresponding plugin mechanism.

Do not attach the **fast** tag and assume every test is fast. A test tagged fast that still makes network calls or hits a real database defeats the layering purpose. Inspect actual dependencies and execution time, not just labels.

## Organizing Two Feedback Loops in the Development Workflow

A practical workflow runs the fast loop frequently and the integration loop at appropriate milestones:

| Moment | Test loop | Goal |
|---|---|---|
| After every small change | Unit/fast | Immediate feedback during Red–Green–Refactor |
| Before commit | Fast suite | Catch local bugs at low cost |
| In pull request CI | Fast suite and integration suite | Verify logic and component wiring |
| Before release | All required tests | Verify system in production-like config |
| On schedule | Extended integration or environment tests | Detect time-, data-, and infrastructure-dependent issues |

The fast loop should run first because it is inexpensive and pinpoints defects closest to recent edits. If the fast loop fails, fix it before running costly integration tests.

The integration loop still needs to run in CI at team-defined checkpoints. Never defer all integration tests until right before release, as migration, transaction, or configuration defects may be caught too late.

## Applying Red–Green–Refactor with Persistence

Example requirement: when creating an order, the system rejects duplicate IDs and saves valid orders.

An appropriate TDD sequence:

1. Write a unit test for OrderService with an in-memory repository, verifying a new order is accepted.
2. Run the test to observe Red because behavior is not implemented.
3. Write minimal logic to reach Green.
4. Add duplicate-ID and invalid-input examples.
5. Refactor the service and keep all unit tests green.
6. Write integration tests for JdbcOrderRepository to verify inserts, queries, and unique constraints in a test database.
7. Run integration tests, ensuring cleanup works and leaks no data.
8. Re-run both loops after changes affecting repositories or transactions.

Unit tests verify orchestration logic and business rules. Integration tests verify SQL, mappings, schemas, and real database behavior. There is no need to repeat every business combination in both loops; place examples in the layer providing the strongest evidence.

## Seed Data and Migrations

Some integration tests require schemas and seed data. Manage them as part of test setup:

- Build schemas from real migrations to verify migrations execute cleanly.
- Keep seed data small, deterministic, and reproducible.
- Distinguish shared immutable reference data from per-test created data.
- Never rely on data lingering from previous runs.
- Check schema version and database configuration in the test environment.
- Clean up test-created data without deleting required reference data.

If seed data is loaded once before an entire suite, test cases should treat it as read-only or clone/namespace records before modifying them. Never let one test case mutate a shared seed record and alter the state seen by another test case.

Migrations must be tested against a database compatible with the deployment environment. In-memory databases can help in the fast loop, yet differences in data types, transactions, constraints, or SQL dialects can cause migrations to fail in production. Therefore, maintain an integration loop using the matching database type or compatible environment.

## Running in Parallel Without Data Collisions

When multiple test cases or workers run concurrently, shared data can cause hard-to-reproduce failures. Isolation measures:

- Use unique IDs for records created by tests.
- Use dedicated schemas, databases, queues, or prefixes per worker.
- Never rely on execution order.
- Never clean up data outside the current test case's namespace.
- Avoid mutable static variables holding shared data.
- Manage network ports and shared resources through dedicated allocation or proper locking.

Sequential execution can mask isolation bugs. If the system needs parallel test execution, run parallel execution in CI or a dedicated suite to expose collisions. When order dependence is discovered, fix the data lifecycle rather than forcing the build into a fixed order.

## Common Cleanup Mistakes

- **Skipping cleanup after tests:** later cases depend on leftover data.
- **Deleting entire shared tables:** breaks parallel test cases or another team member's data.
- **Relying solely on rollback:** ineffective across separate connections, committed operations, or non-transactional side effects.
- **Using hardcoded IDs:** tests collide under parallel runs or re-runs.
- **Shared mutable seed data:** one test mutates state unexpectedly for another.
- **Cleanup swallowing exceptions:** resources leak while the build still reports green.
- **Running only fake repositories:** leaves SQL, migrations, constraints, and real transactions untested.
- **Putting every test into the integration loop:** slow feedback makes TDD difficult to sustain.
- **Dropping integration tests to speed up builds:** persistence-boundary bugs go undetected.
- **Tagging tests without configuring tasks:** the two loops still run together or one loop is skipped in CI.

## Pre-Completion Review Checklist

- Each test case creates required data from a deterministic state.
- Mutable data uses unique IDs or isolated namespaces.
- Each test case cleans up only the data and resources it owns.
- Rollback strategy matches real connection/transaction boundaries.
- Non-database side effects have dedicated isolation and cleanup.
- Temporary directories, containers, connections, and executors are released.
- Cleanup neither swallows errors nor deletes other tests' data.
- The fast loop starts no unnecessary infrastructure.
- The integration loop tests SQL, schema, migration, and transaction risks.
- Tags and build tasks select the intended test groups.
- CI runs both the fast loop and the integration loop at defined milestones.
- Tests can run individually, repeatedly, and in parallel without order dependence.

Proper data cleanup ensures every test starts from a predictable state and finishes without leaving unintended side effects. The fast test loop delivers continuous feedback on business logic; the integration loop verifies that databases, transactions, and real components work together properly. By separating responsibilities clearly, using namespaced data, and matching cleanup to resource boundaries, a team can sustain a brisk Red–Green–Refactor cadence while protecting the reliability of the persistence layer.
