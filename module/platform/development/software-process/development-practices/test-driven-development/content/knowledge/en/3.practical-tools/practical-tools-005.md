# Setting Up Test Data and Cleaning Up Resources Across the Test Lifecycle

A reliable test needs to start from a known state and finish without leaving unintended side effects. Sample data, database connections, temporary files, mock servers, and other dependencies all have their own lifecycles. If initialization is inconsistent or cleanup is incomplete, tests can become order-dependent, fail sporadically, or interfere with subsequent tests.

In Test-Driven Development (TDD), fast and repeatable feedback is central to the Red–Green–Refactor cycle. Clear data setup ensures tests express the exact behavior to develop; proper lifecycle resource management keeps tests stable across repeated executions. With JUnit 5, developers can combine fixtures, lifecycle callbacks, temporary directories, database transactions, and test doubles to control these aspects.

## 1. Distinguishing Test Data, Fixtures, and Resources

Three concepts often appear together yet serve different roles:

- **Test data:** input values and state needed to verify a behavior, such as an order awaiting payment or an account with zero balance.
- **Fixture:** the set of data and objects prepared so a test can run. A fixture can include data, fake repositories, the service under test, and configured dependencies.
- **Resource:** something that must be opened, allocated, or closed after use, such as a database connection, file, temporary directory, socket, test server, or container.

For example, when testing an invoicing service, test data might be a valid order; the fixture comprises the order, repository, and invoice service; the resource might be the database connection used to persist invoices.

Good setup should satisfy the following principles:

1. **Repeatable:** identical data and conditions must produce predictable results.
2. **Isolated:** one test does not mutate state that another test depends on.
3. **Minimal:** create only the data and resources needed for the behavior under test.
4. **Understandable:** a reader looking at the test can see the initial state and why that state matters.
5. **Responsible cleanup:** every created resource has a clear owner and release mechanism.

## 2. Understanding the Lifecycle of a JUnit 5 Test

JUnit Jupiter provides callbacks to run setup and cleanup code at defined points. The typical lifecycle of a test class can be visualized as follows:

```text
Test class initialization
        |
     @BeforeAll       Once per class
        |
  +-----+-----------------------+
  |                             |
@BeforeEach                  @BeforeEach
  |                             |
Run test A                   Run test B
  |                             |
@AfterEach                   @AfterEach
  |                             |
  +-----------------------------+
        |
      @AfterAll         Once per class
        |
       End
```

| Callback | Scope | Suitable Work |
|---|---|---|
| `@BeforeAll` | Once before tests in the class | Starting expensive shared resources |
| `@BeforeEach` | Before each test | Creating fresh data and objects for the current test |
| `@AfterEach` | After each test | Deleting test-owned data and closing per-test resources |
| `@AfterAll` | Once after tests in the class | Closing shared resources created in `@BeforeAll` |

In JUnit Jupiter, `@BeforeAll` and `@AfterAll` typically need to be `static` methods. If using `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, they can be declared as instance methods. By default, JUnit creates a new test instance for each test method (`PER_METHOD`); this helps prevent state stored in instance fields from being shared across tests.

Place setup at the appropriate scope. Data that changes per test should be created in `@BeforeEach`; only truly shared resources that are safe to share should be initialized in `@BeforeAll`. Putting too much state into `@BeforeAll` easily causes tests to depend on one another.

## 3. Creating Clear and Reusable Test Data

A test should make clear what defines the scenario being verified. You can create data inline in the test, or use a factory/builder when multiple tests need the same valid structure.

For example, a small factory supplying default orders:

```java
final class OrderSamples {
    private OrderSamples() {}

    static Order validOrder() {
        return new Order("order-100", "customer-100", 120_000);
    }

    static Order orderWithAmount(String orderId, int amount) {
        return new Order(orderId, "customer-100", amount);
    }
}
```

A test can use the factory for the common case and vary only the relevant property:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsAnOrderWithZeroAmount() {
    Order order = OrderSamples.orderWithAmount("order-zero", 0);

    assertThrows(IllegalArgumentException.class,
        () -> orderService.submit(order));
}
```

Class names and constructors in the example are illustrative; substitute your project's domain model. What matters is that default data is valid, while the test varies only the attributes needed to express the scenario.

### Choosing a Factory or Builder

- Use a **factory** when the object structure is simple and only a few familiar variants are needed, e.g., `validOrder()` or `expiredSubscription()`.
- Use a **test data builder** when an object has many optional attributes and each test needs to customize specific ones, e.g., `anOrder().withStatus(PAID).withAmount(500).build()`.
- Use a **scenario-named fixture** when the state involves multiple related objects, e.g., a paid order paired with a matching transaction.

Avoid creating a giant Object Mother or builder full of hidden rules. When a factory automatically constructs many secondary objects, readers struggle to tell which data the test actually relies on. Keep default data small, name it after business meaning, and allow explicit overrides.

### Data Must Be Deterministic and Independent

Avoid unseeded random data, real system time, or values pulled from external environments unless those are what is under test. Such values can make the same test produce different outcomes on each run.

If you need to test time-dependent logic, pass a `Clock` into the component under test and use a fixed clock in tests:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-01-15T10:00:00Z"),
    ZoneOffset.UTC
);

SubscriptionService service = new SubscriptionService(repository, fixedClock);
```

When testing multiple records in the same data store, generate distinct identifiers per test or per run. Fixed identifiers can still work in unit tests with a fresh store per test; shared databases require unique identifiers or isolated data partitions to prevent collisions.

## 4. Preparing and Cleaning Up Fixtures with `@BeforeEach` and `@AfterEach`

For unit tests, creating fresh mutable objects for each test is usually the simplest isolation approach. The following example uses an in-memory repository:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderServiceTest {
    private InMemoryOrderRepository repository;
    private OrderService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryOrderRepository();
        service = new OrderService(repository);
    }

    @Test
    void storesSubmittedOrder() {
        Order order = OrderSamples.validOrder();

        service.submit(order);

        assertEquals(order, repository.findById(order.id()).orElseThrow());
    }
}
```

A new repository is created before each test, so in-memory state is never shared. If a fixture lives entirely in memory and owns no external resources, letting it go out of scope can be sufficient; do not add cleanup just to call an empty method. Use `@AfterEach` when the test needs to close connections, stop servers, or delete data written to an external system.

Keep `setUp()` short and readable. If this method builds too much data or performs many business actions, extract data creation into clearly named factories or prepare it directly in the tests that need it. Overly large setups make tests depend on many hidden preconditions.

## 5. Managing Files and Temporary Directories with `@TempDir`

When testing file reading, writing, or exporting, avoid writing into the project directory or a shared fixed path. JUnit 5 provides the `@TempDir` annotation to provision a temporary directory for a test and manage its cleanup across its lifecycle.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReportWriterTest {
    @TempDir
    Path tempDir;

    @Test
    void writesReportIntoTemporaryDirectory() throws Exception {
        Path report = tempDir.resolve("report.txt");

        new ReportWriter().write(report, "TDD report");

        assertEquals("TDD report", Files.readString(report));
    }
}
```

Each test gets its own temporary workspace scoped to `@TempDir`; JUnit handles deleting the directory after use. There is no need to manually delete individual files in this example. If you need to retain the directory when a test fails for investigation, configure `@TempDir`'s cleanup mode according to your JUnit version and project policy.

Never share an absolute filename like `C:/temp/report.txt` across multiple tests. Per-test paths keep parallel execution safe and prevent older tests from accidentally reading data written by another test.

## 6. Using Transactions to Isolate Database Data

Tests against a real or test database require a clear isolation strategy. A common approach is to open a transaction before each test and roll it back after the test finishes:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

import java.sql.Connection;
import java.sql.SQLException;

class JdbcOrderRepositoryTest {
    private Connection connection;
    private JdbcOrderRepository repository;

    @BeforeEach
    void beginTransaction() throws SQLException {
        connection = dataSource.getConnection();
        connection.setAutoCommit(false);
        repository = new JdbcOrderRepository(connection);
    }

    @AfterEach
    void rollbackAndClose() throws SQLException {
        if (connection == null) {
            return;
        }

        try (Connection current = connection) {
            current.rollback();
        }
    }
}
```

This is a skeleton example; `dataSource` is configured for the test environment and the repository must use the exact connection passed in. If production code opens a separate connection or commits its own transaction, a rollback in the test may fail to undo that data. Verify actual transaction boundaries before relying on this strategy.

Rollback works well when testing data operations within a single transaction. If you need to verify commit behavior, database-level constraints, or interactions across multiple connections, use a dedicated test schema or database, or create data with unique identifiers and delete only the data owned by the test. When deleting manually, delete in foreign-key dependency order: child tables first, parent tables afterward.

Never run `TRUNCATE`, full-table `DELETE`, or reset a shared database unless the test owns the entire dataset. A broad cleanup operation can corrupt data belonging to other users, other processes, or concurrently running tests.

## 7. Closing External Dependencies and Test Doubles at the Right Time

Resources such as mock servers, sockets, HTTP clients, or containers must be closed immediately after their usage scope ends. For objects implementing `AutoCloseable`, prefer `try-with-resources` because Java automatically calls `close()` even when an exception occurs in the block:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void sendsRequestToTemporaryPaymentServer() throws Exception {
    try (FakePaymentServer server = FakePaymentServer.start()) {
        PaymentClient client = new PaymentClient(server.baseUrl());

        server.respondWithApprovedPayment();
        assertTrue(client.charge("order-200", 500));
    }
}
```

`FakePaymentServer` is a hypothetical class in the example. In a project, replace it with an HTTP mock server or a fixture provided by your testing library. The key point is that the `try` scope clearly communicates who owns the server and when it must stop.

If a resource must be shared across the entire class due to high startup cost, initialize it in `@BeforeAll` and close it in `@AfterAll`. Do this only when the resource's state can be safely shared; per-test data still needs resetting or partitioning. With Testcontainers or similar resource-management libraries, follow the lifecycle annotations and extensions provided by the library rather than manually closing containers in multiple places.

For logical dependencies, you can create a fresh stub or fake for each test. For example, a fake payment gateway returning predetermined outcomes helps test success and failure branches without sending real transactions. Creating test doubles per test avoids leftover call histories or configurations from prior tests. Use mocks to verify interactions only when the call itself is a critical part of the contract, such as ensuring no charge request is sent when order data is invalid.

## 8. Safe Cleanup When a Test Fails

A test can fail at an assertion, during initialization, or while calling a dependency. Cleanup must be designed to still release resources in all of these situations.

- Use `try-with-resources` for short-lived `AutoCloseable` resources.
- Use `@AfterEach` for per-test resources and `@AfterAll` for class-wide resources.
- Check initialization state before closing or deleting; setup might not have completed.
- Write cleanup operations to be safely callable when a resource is already closed or data is already deleted (idempotent) if the API allows.
- Release in reverse order of allocation: close the client before the server, delete dependent records before root records.
- Delete only resources owned by the test; do not hide cleanup failures by catching and ignoring exceptions.

For example, if a test creates a directory, opens a file, and then starts a process reading that file, the logical closing order is to stop the process, close the file, and then delete the directory. When using `@TempDir` or `try-with-resources`, let the framework and language manage those steps rather than writing additional manual mechanisms.

If cleanup fails, preserve the error details for the team to investigate. A cleanup error should never silently turn into a passing test result. When both the test and cleanup fail, the test runner must surface enough information to identify both the original assertion failure and the resource-release failure.

## 9. Preparing for Parallel Test Execution

When a test suite grows large, CI may run multiple tests concurrently. Assumptions that are safe during sequential execution can cause failures in parallel execution. Audit potential sources of shared state:

- Avoid mutable `static` variables for storing per-test data.
- Use distinct identifiers, schemas, directories, or namespaces for each test.
- Do not share fixed network ports if multiple tests may start servers simultaneously; prefer automatic port allocation.
- Do not rely on execution order or data created by other tests.
- Do not share a single account or database record if tests may update and delete it concurrently.
- Ensure fakes, stubs, and mocks are not mutated concurrently by multiple tests.

If a resource truly must be shared, clearly define synchronization mechanisms and reset rules. However, partitioning resources per test usually reduces coupling and makes failures easier to diagnose.

## 10. Organizing Data Setup Within the Red–Green–Refactor Cycle

Fixture preparation should evolve alongside the tests rather than building a massive dataset up front:

1. **Red:** write a test expressing the behavior and create the minimal data needed to reproduce the scenario. Run the test to confirm it fails for the expected reason.
2. **Green:** implement just enough code for the test to pass. Keep fixtures simple and add data only when a new rule demands it.
3. **Refactor:** once tests are green, refine factories, builders, or resource management if they are duplicated or obscure the test's intent. Re-run tests to confirm behavior is preserved.
4. **Repeat:** add boundary cases and failure cases with their own data; check that every test can run independently and cleans up what it creates.

When investigating a regression bug, retain the minimal data needed to reproduce the bug in an automated test. That data becomes a repeatable example for the future. Never leave a bug reproducible only on a personal database or an unmanaged local file.

## 11. Practice Workflow and Checklist

Before finishing a test that sets up data or resources, check the following questions:

| Question | Sign of Readiness |
|---|---|
| Is the initial state clear? | The test explicitly states the required data and conditions |
| Is the data minimal and valid? | Only fields needed for the scenario under test are present |
| Is the test independent? | It can run alone and repeatedly without other tests |
| Does every resource have an owner? | Creation site, usage scope, and close/delete site are clear |
| Is cleanup safe when the test fails? | Appropriate `finally`, `try-with-resources`, or lifecycle callbacks exist |
| Is shared data protected? | Does not delete or modify state outside the test's scope |
| Will parallel runs cause conflicts? | Uses dedicated namespaces, identifiers, and resources |

A concise workflow for each test is: identify the behavior, prepare minimal fixtures, allocate resources in the right scope, execute and assert outcomes, and release everything the test created. With JUnit 5, start with `@BeforeEach`/`@AfterEach` for per-test fixtures, use `@TempDir` for files, roll back transactions when suitable, and use `try-with-resources` for closeable objects. Only promote resources to class scope when justified by cost and when shared state is under control.

Consistent data setup and dependable cleanup keep the test suite fast, repeatable, and resilient to environmental noise. Consequently, tests written in TDD continue protecting behavior as the team fixes bugs, refactors, and extends the software.
