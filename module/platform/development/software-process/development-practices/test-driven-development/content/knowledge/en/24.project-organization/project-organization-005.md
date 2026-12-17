# Isolating Data and Resources Before Running Tests in Parallel

Running tests in parallel shortens feedback times as a test suite grows. However, if multiple tests read or mutate shared data, files, network ports, static variables, or shared services at the same time, results can depend on execution order. One test may delete data another test just created, two tests may contend for the same resource, or leftover state from an earlier run may cause random failures.

To run safely in parallel, each test needs clear ownership over the data and resources it modifies. Prefer creating dedicated resources per test or per worker, using unique namespaced identifiers, and cleaning up after use. Use synchronization locks only when a resource truly cannot be separated. In TDD, designing tests to be independent from the start allows the suite to scale in parallel without relying on execution order.

## 1. Why Parallel Tests Cause Contention

When tests run sequentially, certain isolation flaws can remain hidden: test A creates data, test B accidentally reuses that data, and test C cleans it up. Under parallel execution, operation ordering shifts and implicit assumptions break down.

Common sources of contention:

- **Shared database data:** two tests insert records with the same key, one test deletes another test's data, or queries return rows outside the scenario under test.
- **Shared tables, schemas, or collections:** one test truncates or resets an entire table while another test is reading or writing.
- **Fixed files and directories:** multiple tests write to `test-output.json`, extract archives into the same directory, or delete each other's files.
- **Fixed network ports:** two tests start servers on the same port, causing bind failures or one test calling the wrong server.
- **Global JVM state:** `static` variables, mutable singletons, system properties, default locales, or default timezones altered between tests.
- **External resources:** shared queues, buckets, test accounts, distributed locks, or API sandboxes.
- **Executors and background threads:** a test finishes while a worker keeps running, continuing to mutate data as the next test starts.
- **Caches and seed data:** a shared cache retains stale results or gets cleared while another test is using it.

An independent test must set up its own required state, mutate only data it owns, verify its own results, and finish without affecting other tests. Checking that a test passes when run alone is not enough; verify it remains stable under concurrent execution and varying orders.

## 2. Design Principles for Isolation

Apply these principles before enabling parallel execution:

1. **A test owns its data.** Each test creates its own fixtures with unique IDs or namespaces.
2. **Do not rely on state created by other tests.** Tests must establish their own preconditions and avoid reading arbitrary data in a shared environment.
3. **Narrow the cleanup scope.** Delete only the specific records, directories, queues, or resources created by the test; avoid `DELETE ALL` or global resets while other tests are running.
4. **Give resources explicit lifecycles.** Create before use, and close or release after the test via `try-with-resources`, `@AfterEach`, or equivalent lifecycle hooks.
5. **Prefer dynamic allocation.** Use temporary directories, OS-assigned ports, and dedicated containers or schemas instead of hardcoded names.
6. **Pass configuration explicitly.** Clocks, locales, timezones, endpoints, and feature flags should be injected into objects instead of mutating JVM-wide defaults.
7. **Avoid sharing mutable state.** Use fresh objects per test; if sharing is genuinely required, define explicit synchronization and access contracts.
8. **Clean up even when tests fail.** Cleanup must run in `finally` or an appropriate lifecycle hook, even when assertions throw errors.

Dedicated namespaces are generally better than global locks because they allow tests to genuinely run concurrently. Locking should only be chosen when a resource cannot be instantiated separately or an external system allows only one active session at a time.

## 3. Isolating Database Data

The database is the most common source of contention in integration tests. Several strategies exist, ranging from strong isolation to controlled sharing:

| Strategy | How it works | Suitable when | Notes |
|---|---|---|---|
| Dedicated database/container per test or worker | Each test or worker uses an independent instance | High isolation needed, or testing migrations and specific transactions | Consumes more resources and startup time |
| Dedicated schema per test/worker | Uses the same DBMS but separates schema namespaces | DBMS supports schemas and the adapter can configure the schema | Requires setting connection/search path properly; drop schema after test |
| Dedicated database per worker | Each worker has its own database; tests inside a worker manage their own data | Balancing speed and isolation | Tests within the same worker still need to avoid key/data collisions |
| Dedicated ID namespace | Shared schema, but every record carries a unique test-run ID or prefix | Tests only operate on data via partitionable keys | Queries and cleanup must always filter strictly by namespace |
| Transaction rollback | Each test runs inside a transaction rolled back at the end | Synchronous logic runs on the same connection/transaction | Cannot isolate operations using separate connections or independent commits |

### Using Unique IDs and Scoped Cleanup

A simple approach is generating a namespace per test:

```java
import java.util.UUID;

final class TestIds {
    static String newNamespace() {
        return "it-" + UUID.randomUUID();
    }
}
```

The test creates data with its own namespace, then queries and cleans up strictly that data:

```java
class OrderRepositoryIT {
    @Test
    void storesAndFindsOrderWithinItsOwnNamespace() {
        String namespace = TestIds.newNamespace();
        try {
            Order order = new Order(namespace + "-order-1", "BOOK-1", 2);

            repository.save(namespace, order);

            assertEquals(order, repository.find(namespace, order.id()).orElseThrow());
        } finally {
            repository.deleteNamespace(namespace);
        }
    }
}
```

This example assumes the repository supports namespaces at the data or tenant level. If the application has no namespace column, you can use separate schemas/databases or a unique-ID convention respected by every test query. Never merely add an ID prefix while still issuing full-table queries or full-table cleanups.

### Transaction Rollback Is Not Always Enough

Rollbacks keep tests fast when every operation occurs inside the same transaction. However, rollback fails to isolate cases where:

- The application opens another connection or starts a separate transaction.
- Asynchronous workers process tasks on their own connections.
- Code uses `REQUIRES_NEW`, commits explicitly, or writes through another service.
- Tests verify behavior related to isolation levels or transaction contention.
- Data is created outside the test's transaction.

For these cases, use dedicated namespaces, schemas, or databases, and clean up after all background tasks have finished. Do not assume `@Transactional` on a test rolls back every side effect of the application.

## 4. Isolating Schemas and Containers in Integration Tests

When using Testcontainers, sharing one DBMS container across a test suite can be faster than starting a container per test, yet data and schemas must still be isolated. You can use one container per test class or worker, then create a dedicated schema per test.

Example illustrating unique schema name creation:

```java
String schema = "test_" + UUID.randomUUID().toString().replace("-", "");

try (Connection connection = dataSource.getConnection();
     Statement statement = connection.createStatement()) {
    statement.execute("CREATE SCHEMA " + schema);
}
```

The schema name in this example is generated from a hex UUID so it contains no arbitrary SQL characters. In real code, SQL identifiers generally cannot be bound with `?` like values; generate identifiers from a trusted source, validate naming rules, and quote according to the SQL dialect. Never concatenate user input into SQL.

After creating the schema, each test connection must be configured to use that exact schema, for example via PostgreSQL's `search_path` or the DBMS equivalent. The adapter must run migrations on that schema. Once the test completes and all connections are closed, drop the dedicated schema during cleanup.

When tests run concurrently inside the same container, avoid executing `DROP SCHEMA` or resetting a shared database. Cleanup must remain strictly inside the schema owned by the test. For tests verifying destructive migrations or global schema changes, consider a dedicated database/container and do not run them concurrently with other tests sharing that instance.

## 5. Isolating Files and Directories

Do not write test files to a fixed path like `build/test-output/result.json` if multiple tests may write at the same time. JUnit 5 provides `@TempDir` to allocate a separate temporary directory per test or test class.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportWriterTest {
    @Test
    void writesReportIntoItsTemporaryDirectory(@TempDir Path tempDir)
            throws Exception {
        Path output = tempDir.resolve("report.json");
        ReportWriter writer = new ReportWriter();

        writer.write(output, "{\"status\":\"ready\"}");

        assertTrue(Files.exists(output));
        assertTrue(Files.readString(output).contains("ready"));
    }
}
```

JUnit manages the temporary directory and cleans it up according to the corresponding lifecycle. Each test receives its own directory and cannot overwrite another test's files. If tests need to share read-only fixture files, place them in `src/test/resources`; never modify shared resources in place.

When a test creates multiple files or subdirectories, place all of them under `@TempDir`. Avoid using `user.dir`, the home directory, or a fixed temporary folder to store mutable data. If a test must verify moving files across filesystems, create both source and destination in isolated environments and verify they reside on appropriate filesystems.

## 6. Isolating Network Ports and Test Servers

Two tests binding to `8080` will collide. A safer approach is asking the operating system to allocate an available port by binding to port `0`, then reading the actual port from the started server.

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;

HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
server.start();
int port = server.getAddress().getPort();

try {
    // Call server via http://127.0.0.1:<port>
} finally {
    server.stop(0);
}
```

Do not look for a free port by opening a socket to check and closing it before the server binds. Another process can claim the port in between those two operations (a TOCTOU race). Let the server itself bind to port `0` and retrieve the assigned port.

When using a framework like Spring Boot, configure the test server with a random port and read the port from the started context. Each test class or worker can have its own server. Ensure the context/server is closed after the test; understand framework context caching so two tests do not mutate singleton state inside a shared context.

## 7. Isolating In-JVM State

`static` variables, mutable singletons, global caches, and JVM defaults can be shared across tests even when every test creates new instances.

Risky example:

```java
final class FeatureFlags {
    static boolean newCheckoutEnabled;
}
```

If one test sets `newCheckoutEnabled = true` without restoring it, another test may run under unexpected configuration. Under parallel execution, two tests can also read and write this variable simultaneously.

Prefer:

- Passing configuration via constructors or an immutable configuration object.
- Creating dedicated caches or registries for tests instead of using production singletons.
- Using explicit `Clock`, `ZoneId`, and `Locale` instances rather than changing JVM-wide defaults.
- Re-initializing state for each test via factories or private fixtures.
- If a system property or default locale must be changed, saving the previous value and restoring it in `finally`, while locking tests that share that state or running that test in an isolated process.

Restoring inside `@AfterEach` does not by itself make global-state mutation safe during parallel execution. Another test may observe the intermediate value while it is temporarily altered. The best approach remains not mutating global state in unit tests.

## 8. Isolating Queues, Buckets, and External Services

External systems also need dedicated namespaces:

- **Message brokers:** use separate topics, queues, or consumer groups per test/worker; attach correlation IDs for tracing; purge only queues owned by the test.
- **Object storage:** use separate buckets if feasible, or a unique prefix per test run; clean up strictly under that prefix.
- **Email/SMS sandboxes:** use distinct recipient addresses or identifiers; verify messages by correlation ID instead of scanning a shared inbox unfiltered.
- **Caches:** use distinct key prefixes; avoid flushing an entire shared cache.
- **Sandbox accounts:** provision separate accounts/tenants per test or allocate from a locked pool; do not let multiple tests mutate the same account.
- **Mock services:** start separate instances or use request IDs to segregate data; reset state only when no other test uses the instance.

If a provider does not support namespaces, consider a dedicated sandbox instance per worker or use synchronization locks around the shared resource. Document concurrency limits explicitly and ensure locks cannot be bypassed by other processes.

## 9. Managing Executors, Threads, and Background Resources

Asynchronous tests can finish their assertions while leaving background workers still running. Those workers may write to the database, send messages, or update caches after the test ends. The subsequent test then observes unexpectedly mutated state.

Instead:

1. Create a dedicated executor per test or test class if possible.
2. Submit work and retain the `Future` to await completion or observe exceptions.
3. Use bounded timeouts so tests do not hang indefinitely.
4. In `finally` or a lifecycle hook, cancel running tasks and shut down the executor.
5. Wait for the executor to terminate before cleaning up data that workers might still be accessing.
6. Verify workers do not swallow exceptions; failures must propagate back to the test.

Example:

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
try {
    Future<Result> future = executor.submit(service::process);
    Result result = future.get(3, TimeUnit.SECONDS);
    assertEquals(ResultStatus.DONE, result.status());
} finally {
    executor.shutdownNow();
    if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
        throw new AssertionError("Test executor did not terminate");
    }
}
```

In production code, the service does not necessarily have to own the test's executor. You can inject an executor into the service so the test provides one with a clear lifecycle. Never clean up test databases or directories before tasks that might use them have stopped.

## 10. When to Use Locks Instead of Dedicated Resources

Sometimes an independent copy of a resource cannot be created—for example, a test that must mutate a JVM-wide system property or a sandbox with only one admin account. In such cases, locks serialize the contending tests.

JUnit 5 provides `@ResourceLock` to mark tests using a shared resource:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class DefaultLocaleTest {
    @Test
    @ResourceLock(value = "JVM_DEFAULT_LOCALE", mode = ResourceAccessMode.READ_WRITE)
    void temporarilyUsesVietnameseLocale() {
        Locale previous = Locale.getDefault();
        try {
            Locale.setDefault(Locale.forLanguageTag("vi-VN"));
            // Test code that genuinely depends on the default locale.
        } finally {
            Locale.setDefault(previous);
        }
    }
}
```

`@ResourceLock` coordinates JUnit tests declaring the same resource key within the same test execution. It cannot lock an external process outside JUnit or an external service. Every test that can mutate that resource must use the same lock key convention; otherwise, race conditions remain.

Lock only the conflicting tests, not the entire suite to work around one poorly designed test. Broad locking forfeits the benefits of parallelism and can mask resource ownership problems.

## 11. Configuring Parallel Execution in JUnit 5

JUnit Jupiter lets you enable parallel execution in `src/test/resources/junit-platform.properties`:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
```

This is a basic configuration to allow tests to run concurrently. Before enabling it across the whole suite, audit tests for global state, shared resources, and extension lifecycles. You can start with one already-isolated package or group, then expand gradually.

Additional JUnit options allow capping parallelism or choosing fixed/dynamic strategies. Choose concurrency levels based on CPU, RAM, database connection limits, and external service limits. Too many concurrent tests can overload the environment, making tests slow or time out even when the code is correct.

Do not use parallel execution to mask order-dependent tests. Before turning it on, the suite must be capable of running each test independently, in random order, and alongside other tests.

## 12. Verifying That Tests Are Truly Independent

Practical ways to evaluate isolation:

- Run individual tests multiple times to check repeatability.
- Run the entire suite in random order if the build tool supports it.
- Run tests in parallel at varying concurrency levels.
- Re-run test groups that share a database, filesystem, or singleton.
- Check whether tests create their data before using it and clean up strictly their own data.
- Watch for test timeouts, port bind failures, unique constraint violations, and assertions relying on unexpected data.
- Run tests in a fresh process to detect JVM state leaked between test classes.

When a test fails only when run alongside another test, look for the shared resource both read/write. Do not default to raising timeouts or adding retries; those measures make bugs harder to reproduce.

## 13. Process for Resolving Race Conditions or Flaky Contention

1. **Record the test pair and run conditions.** Save test names, seeds, ordering, worker count, and logs.
2. **List shared resources.** Include databases/schemas, files, ports, singletons, caches, queues, executors, and sandbox accounts.
3. **Determine ownership.** Which test creates, reads, updates, and deletes the resource? Does any cleanup delete beyond the test's own scope?
4. **Create a controlled reproduction.** Run the two suspected tests concurrently or use latches/barriers to force the contention point.
5. **Isolate resources.** Use unique ID namespaces, schemas, directories, ports, or separate instances where possible.
6. **Add locks only when necessary.** If a resource cannot be split, apply consistent locking and document the limitation.
7. **Clean up and wait for completion.** Ensure workers, connections, and child processes stop before cleanup.
8. **Re-run in both parallel and sequential modes.** Confirm the test is stable in both modes.

## 14. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Correction |
|---|---|---|
| Using hardcoded IDs across all tests | Key collisions and reading wrong data | Generate unique IDs/namespaces per test |
| Truncating whole tables in `@BeforeEach` | Deletes data currently used by another test | Clean up by namespace or use dedicated databases |
| Writing files to fixed paths | Tests overwrite or delete each other's files | Use `@TempDir` and read-only fixtures |
| Binding to fixed ports | Address-already-in-use errors | Bind to port `0` or use framework dynamic ports |
| Calling `Locale.setDefault` during parallel runs | Other tests observe the temporary locale | Pass `Locale` explicitly; if unavoidable, use a shared resource lock |
| Using one sandbox account for the entire suite | Tests mutate each other's state | Use dedicated accounts/tenants or lock the resource |
| Relying on rollback for all operations | Separate workers/connections still commit data | Use namespaces or dedicated DBs/schemas and wait for workers |
| Failing to shut down executors | Stale tasks continue mutating state | Retain `Future`, shut down, and await termination |
| Locking the entire test suite | Loses benefits of parallelism | Isolate first; lock narrowly when separation is impossible |

## 15. Pre-Parallelism Checklist

- Does each test create its own data and preconditions?
- Are IDs, emails, order keys, or namespaces unique within the run scope?
- Does cleanup delete only resources owned by the test?
- Are databases/schemas isolated per test or per worker when needed?
- Do tests rely on rollback while the application uses separate connections or transactions?
- Are mutable files and directories placed under `@TempDir` or dedicated paths?
- Do servers use dynamically allocated ports and shut down after the test?
- Are static state, system properties, locales, and timezones left unmutated?
- Do queues, caches, buckets, and sandbox accounts have clear namespaces or locks?
- Are executors and workers awaited, shut down, and released?
- Do tests requiring serialization share a consistent resource lock key?
- Does the suite run stably under shuffled order and concurrent execution?

Isolating data and resources is the foundational requirement for reliable parallel test execution. When every test owns its state, cleanup is properly scoped, and shared resources are explicitly managed, the team can increase concurrency to shorten feedback without turning test outcomes into a scheduling race.
