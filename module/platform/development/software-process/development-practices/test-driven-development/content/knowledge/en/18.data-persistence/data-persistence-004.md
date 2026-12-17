# Using Testcontainers When a Reproducible Database Environment Is Needed

Database integration tests require an environment close enough to production to catch bugs involving SQL, data types, transactions, constraints, migrations, and DBMS-specific behavior. Relying on a pre-installed database on a developer's machine or a shared service in CI can make results depend on local configuration, leftover data, and software versions. Testcontainers runs real services in dedicated containers for tests, configures connections automatically, and tears down the environment when finished.

In Test-Driven Development (TDD), Testcontainers supports verifying behavior at the storage boundary. Unit tests can continue using fake repositories for fast feedback; when you need to prove an adapter truly interacts correctly with PostgreSQL, MySQL, or another infrastructure service, integration tests can launch the corresponding container. A fresh environment can be created per test run, helping the team reproduce bugs and reducing dependence on individual machines.

This lesson belongs to the **Data Persistence** chapter of the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module. The focus is knowing when Testcontainers is needed, configuring it with JUnit 5, preparing data and migrations, isolating state across tests, and understanding the limits of containers in guaranteeing reproducibility.

## What Problem Does Testcontainers Solve?

Testcontainers is a library that lets tests control services running inside containers, typically via Docker. For database testing, instead of requiring developers to install matching PostgreSQL versions and create schemas manually, tests can launch a database image, retrieve dynamic connection details, and run migrations and assertions.

A test container can provide:

- A real database process with engine and behavior close to the deployment environment.
- A network port and connection details assigned when the container starts.
- A dedicated database or schema to control test data.
- Startup and shutdown lifecycles integrated with JUnit.
- The ability to use the same image and configuration on developer machines and in CI.

Testcontainers is not an in-memory simulated database. It runs a real service inside a container. Therefore, tests can detect differences that fakes or in-memory databases cannot expose, such as dialect-specific SQL, data types, unique constraints, isolation levels, or migration behavior.

## When Should You Use Testcontainers?

Consider Testcontainers when the test objective depends on the real behavior of an infrastructure service:

- Verifying that a repository or adapter executes SQL on the exact target DBMS.
- Verifying that migrations create and update schemas in the right order.
- Testing constraints, indexes, data types, collations, or database-specific features.
- Testing transactions, rollbacks, locking, or isolation levels when those properties matter.
- Verifying mapping between domain types and storage types.
- Integration testing against a message broker, cache, search engine, or other service with a suitable container.
- Reproducing bugs that occur only with a specific engine or service version.

You do not need to launch a database container for every test. For pure calculations, domain rules, or service logic independent of SQL, unit tests are usually faster and simpler. If you only need to check how a service handles repository outputs, use a stub or fake. Testcontainers fits when the question to answer is: "Do the adapter and real database work together properly?".

| Test type | How data/dependencies are handled | Purpose |
|---|---|---|
| Unit test | Real domain objects, stubs, or fakes | Verify small pieces of logic quickly and independently |
| Repository contract test | Same contract suite run across adapters | Verify shared behavior across implementations |
| Database integration test | Real database in Testcontainers | Verify SQL, mappings, constraints, and transactions |
| End-to-end test | Multiple services in an integrated environment | Verify business flows across multiple boundaries |

Testcontainers does not replace unit tests. It complements them by adding a test layer at the infrastructure boundary, where a fake cannot prove that SQL queries or connection settings work properly.

## Prerequisites for Running

Testcontainers requires a Docker-compatible runtime to create and manage containers. Depending on OS and CI setup, the runtime can be Docker Desktop, Docker Engine, or a compatible environment configured for Testcontainers.

Before introducing these tests to a project, verify:

- The container runtime is running and test runners have permission to access it.
- CI agents can pull required images or already have them cached.
- Networking and DNS allow containers to start and the application to reach mapped ports.
- Disk space and memory are sufficient for images, volumes, and database processes.
- Tests can run in the team's environment without production accounts or production data.

If the runtime is unavailable, tests may fail before running any assertions. That is a test environment error, not proof that persistence logic is broken. Clearly distinguish container startup failures, connection errors, and assertion failures in CI reports.

## Adding Dependencies for JUnit 5 and PostgreSQL

The example below uses the Gradle Kotlin DSL. Manage Testcontainers versions via a BOM and keep Testcontainers module versions aligned across the project:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")

    testImplementation(platform("org.testcontainers:testcontainers-bom:${testcontainersVersion}"))
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    testRuntimeOnly("org.postgresql:postgresql")
}

tasks.test {
    useJUnitPlatform()
}
```

`testcontainersVersion` is a project-managed version property; select a supported version and lock it consistently in dependency management. If the project uses Maven, declare the BOM in `dependencyManagement` and add the `junit-jupiter` and `postgresql` modules with test scope. The JDBC driver must be compatible with the PostgreSQL and Java versions used by the project.

Artifact names and packages may change between major version lines. Check the official documentation for the version locked in your project before copying configuration.

## Starting PostgreSQL with JUnit 5

Testcontainers provides annotations integrated with JUnit Jupiter. `@Testcontainers` enables lifecycle management; `@Container` marks fields holding containers. A `static` field starts once for the test class and stops after the class completes; a non-static field is normally created per test method.

Example:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class PostgreSqlContainerTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_test")
            .withUsername("test_user")
            .withPassword("test_password");

    @Test
    void startsDatabaseAndProvidesConnectionDetails() {
        assertTrue(postgres.isRunning());
        assertTrue(postgres.getJdbcUrl().startsWith("jdbc:postgresql:"));
    }
}
```

The container starts before tests in the class execute. Testcontainers maps the container port to an available port on the host machine, so do not assume the database listens on `localhost:5432`. Always use `getJdbcUrl()`, `getUsername()`, and `getPassword()` supplied by the container.

The `postgres:16-alpine` tag in the example illustrates selecting a version. For more stable CI results, the team should pin a specific verified image tag, consider digests when strict image content control is needed, and update images proactively via maintenance processes. Avoid floating tags like `latest` in critical tests because image contents can change over time.

## Connecting the Application to Dynamic Container Details

When testing a repository with JDBC, you can create a `DataSource` from the container's connection details. An example using `DriverManager` for illustration:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

Connection openConnection() throws SQLException {
    return DriverManager.getConnection(
        postgres.getJdbcUrl(),
        postgres.getUsername(),
        postgres.getPassword()
    );
}
```

In a real application, create a `DataSource` via framework configuration and pass it into the repository via dependency injection. Tests should configure URL, username, and password from the running container instead of hardcoding ports or connection strings in development configuration files.

With Spring Boot, you can register dynamic datasource properties using `@DynamicPropertySource`. In Spring Boot versions that support service connections, `@ServiceConnection` along with Testcontainers integration dependencies can wire the container into application configuration automatically. Choose one mechanism appropriate for your Spring Boot version; do not configure multiple mechanisms for the same properties simultaneously where they override each other.

Conceptual example with `@DynamicPropertySource`:

```java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

This snippet belongs inside a Spring integration test class with a static container field. Properties are registered only after the container is declared; ensure container lifecycle matches `ApplicationContext` lifecycle.

## Testing a Repository Against a Real Database

A useful integration test should go through the application's adapter or repository rather than merely asserting that the container is running. For example, a repository saving and reading back an order:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

final class JdbcOrderRepository {
    private final javax.sql.DataSource dataSource;

    JdbcOrderRepository(javax.sql.DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void save(String id, long totalVnd) throws SQLException {
        String sql = """
            INSERT INTO orders (id, total_vnd)
            VALUES (?, ?)
            ON CONFLICT (id)
            DO UPDATE SET total_vnd = EXCLUDED.total_vnd
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            statement.setLong(2, totalVnd);
            statement.executeUpdate();
        }
    }

    Optional<Long> findTotalById(String id) throws SQLException {
        String sql = "SELECT total_vnd FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            try (ResultSet result = statement.executeQuery()) {
                return result.next()
                    ? Optional.of(result.getLong("total_vnd"))
                    : Optional.empty();
            }
        }
    }
}
```

The repository uses PostgreSQL's `ON CONFLICT` syntax, so testing with another database might fail to verify behavior accurately. That is a valid reason to use Testcontainers with the target deployment engine.

Integration tests can prepare the schema and verify behavior:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class JdbcOrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private JdbcOrderRepository repository;

    @BeforeEach
    void setUp() throws Exception {
        var dataSource = TestDataSources.from(postgres);
        repository = new JdbcOrderRepository(dataSource);
        TestSchema.createOrdersTable(dataSource);
        TestSchema.clearOrders(dataSource);
    }

    @Test
    void savesAndReadsAnOrderUsingPostgreSql() throws Exception {
        repository.save("order-1001", 250_000L);

        assertEquals(
            java.util.Optional.of(250_000L),
            repository.findTotalById("order-1001")
        );
    }

    @Test
    void returnsEmptyWhenOrderDoesNotExist() throws Exception {
        assertTrue(repository.findTotalById("missing-order").isEmpty());
    }
}
```

`TestDataSources` and `TestSchema` are illustrative helpers to be implemented in the project. In projects using Flyway or Liquibase, prefer running real migrations to build the schema instead of hand-creating a simplified test-only schema. That way tests verify both repository mappings and whether migrations execute on the chosen database version.

## Using Real Migrations in Tests

The test environment schema should be created using the exact migration mechanism used by the application. This catches:

- Missing or out-of-order migrations.
- Column types incompatible with application mappings.
- Misdeclared constraints, indexes, or foreign keys.
- New migrations failing against the previous version's schema.
- Incorrect default data or data transformations.

A common approach is starting an empty container, running all migrations from scratch, and then executing repository tests. For upgrade tests, create the schema at an older version, load representative data, and run new migrations. Avoid testing migrations only against a shared database in an unclear state.

If every test runs all migrations, execution time can increase. You can run migrations once per container or suite when the schema remains immutable across test cases; business data must still be cleaned or isolated. If a test alters the schema, use a separate container or database so other tests are unaffected.

## Isolating Data Between Tests

A dedicated container does not automatically guarantee each test method starts with clean state. If a static container is shared across a class, data written in an earlier test remains visible to later tests unless the team actively cleans it up.

Common strategies:

| Strategy | Advantage | Caveats |
|---|---|---|
| Delete data before each test | Simple for small schemas | Must respect foreign key deletion order |
| Transaction rollback | Fast cleanup when all operations share one transaction | Unsuitable if the application opens separate connections/transactions or has side effects outside the transaction |
| Separate database/schema per test | Strong isolation | Higher time and resource cost |
| New container per test | Very clean environment | Repeated service startup can slow down the suite |
| Data with unique identifiers | Reduces collisions across tests | Still requires cleanup to avoid unbounded growth in a long-lived shared container |

Choose an isolation approach based on risk and cost. For a repository test class, a static container plus clearing data before each test is often a simple starting point. For transaction or schema tests, a dedicated database or container may be warranted.

Never rely on JUnit execution order. Every test must prepare the state it needs and be runnable in isolation. If parallel execution is enabled, ensure tests do not overwrite the same identifiers or wipe out each other's data.

## Container Lifecycle: Once Per Class or Once Per Test?

Testcontainers JUnit Jupiter supports two common lifecycle scopes:

- `static` field with `@Container`: the container starts once for the test class and stops after the class completes.
- Instance field with `@Container`: the container starts and stops for each test method.

Using a static container is typically faster when many tests can safely share the same engine and schema. However, data must be isolated between tests. Using an instance container provides a fresh environment for each test but can noticeably increase startup time.

You can manage containers manually via the Testcontainers API when lifecycles are more complex than the JUnit extension supports. When managing manually, ensure containers stop inside `finally` or equivalent callbacks, even when tests fail. Avoid leaving orphaned containers consuming developer machine or CI resources.

## Choosing Images and Configuration for Reproducibility

Reproducibility depends on more than "using Docker". Control:

- **Image and version:** pin engine versions; avoid the `latest` tag.
- **Initialization settings:** database name, user, encoding, locale, and required server parameters.
- **Schema:** use versioned migrations or scripts in the repository.
- **Data:** construct synthetic fixtures with clear values and relationships.
- **Time and timezone:** set database timezone when rules depend on time; inject a fixed clock into application logic.
- **Randomness:** use a fixed seed if fixtures generate random data.
- **Networking:** use the dynamic host/port details provided by Testcontainers.
- **Driver version:** pin JDBC versions compatible with both database and application.

If tests depend on extensions, plugins, or custom images, store the Dockerfile or image configuration in the repository and version it. Document environment assumptions in project docs so newcomers can run the same suite.

## Running in CI and Managing Execution Time

CI needs a container runtime and appropriate permissions. A pipeline usually performs these steps:

1. Check out source code and restore dependency caches.
2. Start or verify the container runtime is ready.
3. Run fast unit tests.
4. Run integration tests using Testcontainers.
5. Collect test logs and container logs on failure.
6. Stop and clean up temporary containers, networks, and volumes via Testcontainers/runner mechanisms.

You can separate integration tests into a distinct task or suite so developers can run unit tests frequently without launching a database every time. However, CI should run integration tests before accepting changes affecting persistence.

To reduce execution time:

- Use a static container per class or suite when safely shareable.
- Run migrations once per stable schema.
- Leverage CI image caches without relying on caches to define versions.
- Place only tests requiring a real engine into the integration suite.
- Collect logs on failure rather than enabling verbose logging on every run.
- Avoid starting multiple identical containers when one container can serve properly isolated tests.

Do not skip integration tests merely because they are slower than unit tests. Choose appropriate execution boundaries and preserve fast feedback at the unit test layer.

## Comparing Testcontainers with In-Memory Databases and Fake Repositories

| Option | Runs target database engine? | What it catches | Limitations |
|---|---|---|---|
| Fake repository | No | Service logic and repository contracts at a simulated level | Does not verify SQL or real engine behavior |
| In-memory database | Usually not the production engine | Some SQL statements and basic storage operations | Can differ in dialect, constraints, transactions, and data types |
| Testcontainers | Yes, via the engine's container image | SQL, migrations, mappings, and real engine behavior | Needs container runtime, resources, and fixture management |
| Shared database on host/CI | Possibly | Real engine behavior | State and configuration drift easily; data between runners can collide |

If production deploys PostgreSQL, running H2 in PostgreSQL compatibility mode does not guarantee every PostgreSQL behavior is tested. Testcontainers with real PostgreSQL verifies the real engine. Conversely, if you are only testing fee calculations or state decisions, launching PostgreSQL adds little commensurate value.

## Testcontainers Does Not Make Every Test Fully Deterministic

Containers help control service versions and environment lifecycles, yet sources of flakiness still exist:

- Floating image tags or unexpected image updates.
- Leftover data in a shared container.
- Parallel tests contending over the same resources.
- Timestamps dependent on timezone or machine clock.
- Query result ordering omitted via `ORDER BY`.
- Tests depending on external networks or image registries.
- Database configuration differences between local and CI.
- Insufficient host resources causing slow container startup or timeouts.

Therefore, you still need deterministic synthetic data, explicit timezones, defined query ordering when meaningful, isolated fixtures, and pinned image versions. Testcontainers provides a near-real environment with a controlled lifecycle; it does not automatically fix a test that already relies on nondeterministic state or data.

## Common Mistakes

- **Using Testcontainers for every test:** slows down the suite and adds unnecessary runtime dependencies. Use it only when real service behavior must be verified.
- **Using floating image tags:** results shift when images update. Pin verified tags or digests.
- **Assuming fixed ports:** Testcontainers may map to random ports. Always read JDBC URL and port from the container.
- **Skipping data cleanup:** tests become order-dependent and may fail when run individually. Reset state or use separate namespaces.
- **Mis-scoped transaction rollback:** the application opens another connection so writes fall outside the test transaction. Choose an isolation strategy matching the connection architecture.
- **Skipping real migrations:** test schema drifts from deployment. Use the application's migration tool.
- **Confusing Docker errors with product bugs:** container startup fails yet is reported as an assertion failure. Categorize startup, connection, and behavioral failures.
- **Leaving containers or resources behind after tests:** CI or developer machines accumulate stale resources. Use lifecycle extensions or always clean up in `finally`.
- **Running parallel tests on shared data:** test cases overwrite or delete each other's rows. Use unique IDs, separate schemas, or limit concurrency.
- **Assuming containers guarantee total reproducibility:** data, timezones, driver versions, and host environments can still vary. Pin and control relevant factors.
- **Not testing the production engine:** using a different database than production lets dialect bugs slip through. Choose the matching DBMS image and compatible version.

## Bringing Testcontainers into the TDD Cycle

TDD still starts from small behaviors. With persistence, the workflow can be split into two loops:

1. **Red at the unit level:** write tests for domain rules or services, using fakes/stubs for fast feedback.
2. **Green at the unit level:** implement minimal business logic and keep unit tests green.
3. **Red at the persistence boundary:** write an integration test for the adapter behavior to verify, such as saving and reading back an order on a real database.
4. **Green in the adapter:** implement SQL, mappings, or transactions so the integration test passes.
5. **Refactor:** improve adapters, repositories, and fixtures; re-run both unit and integration tests.
6. **Expand:** add cases for duplicate keys, not-found, constraints, or rollbacks per contract.

There is no need for a container to verify every domain calculation. Let unit tests drive logic quickly, and apply Testcontainers at the boundary where the real engine must be verified. This layering preserves frequent feedback while catching risks that surface only when integrating with a real database.

## Review Checklist

- [ ] The test objective genuinely requires a real database engine or service.
- [ ] Image and service version are explicitly pinned.
- [ ] Containers supply dynamic connection details rather than assuming fixed ports.
- [ ] Testcontainers and driver dependencies are compatible with the project.
- [ ] Schemas are built via versioned migrations or scripts.
- [ ] Data is isolated and cleaned up between test cases.
- [ ] Tests run independently without order dependence.
- [ ] Transaction/rollback strategy matches how the application opens connections.
- [ ] Containers and resources are stopped after testing completes.
- [ ] CI has the container runtime, permissions, and resources needed.
- [ ] Container startup errors are distinguished from product assertion failures.
- [ ] Unit tests still handle database-free logic to preserve fast feedback.

## Conclusion

Testcontainers runs real databases and infrastructure services in dedicated test containers, verifying SQL, migrations, mappings, constraints, and transactions against the right engine. Use it at persistence boundaries requiring real-system confidence; keep unit tests for domain and service logic that does not need infrastructure. Pin image versions, use dynamic connection details, manage container lifecycles, isolate data, and control timezones so tests remain stable locally and in CI. Placed at the right layer of Red–Green–Refactor, Testcontainers adds integration evidence without making every TDD loop heavy.
