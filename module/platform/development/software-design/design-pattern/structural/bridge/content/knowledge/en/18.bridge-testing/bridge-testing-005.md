# Integration Testing Against a Real Backend at the Implementation Boundary

In the **Bridge** design pattern, the abstraction side holds a reference to an implementation contract, while concrete implementors handle concrete execution mechanisms such as data storage, HTTP calls, file writing, or document rendering. Testing the abstraction with a fake implementor verifies business rules and delegation. However, a fake cannot tell whether a SQL query executes on PostgreSQL, whether a payload is accepted by the backend, or how a real backend error propagates across the implementation boundary.

**Integration testing at the implementation boundary** puts a concrete implementor to work with the real backend it was designed to use. The goal is to verify the implementor's contract via observable outcomes in the backend, while ensuring the abstraction remains unaware of those infrastructure details. This lesson uses a `Report`–`ReportSink` Bridge and PostgreSQL running in a test container to illustrate.

## 1. Identify the Exact Boundary Under Test

Suppose the application creates two report types:

- `UrgentReport`: produces urgent reports with high priority.
- `RoutineReport`: produces routine reports with low priority.

The application can store reports in PostgreSQL, write them to files, or send them to another service. The two Bridge dimensions of variation are **report type** and **report output/storage mechanism**. `Report` constructs the business content and calls `ReportSink`; `JdbcReportSink` translates the request into SQL and communicates with PostgreSQL.

```mermaid
flowchart LR
    C[Client] --> R[Report abstraction]
    R --> UR[UrgentReport]
    R --> RR[RoutineReport]
    R -. calls contract .-> S[ReportSink]
    S --> J[JdbcReportSink]
    S --> F[FileReportSink]
    J --> DB[(Real PostgreSQL)]
    F --> FS[(Filesystem)]
```

The primary test boundary in this lesson is the path `JdbcReportSink → JDBC driver → PostgreSQL`. An integration test can start from `ReportSink` to isolate implementation responsibilities, or run from `UrgentReport` through `ReportSink` to the database to verify Bridge wiring. Both must query results back from real PostgreSQL to prove the data was processed accurately.

## 2. Distinguishing Unit Tests, Contract Tests, and Integration Tests

These test types complement one another, each catching a different category of defects.

| Test Type | Real Subjects | Substitutes | What Can Be Verified |
|---|---|---|---|
| Abstraction unit test | `UrgentReport`, `RoutineReport` | Fake `ReportSink` | Content generation rules, priority level, delegation count. |
| Implementation contract test | Each `ReportSink` | May use test backends depending on type | Implementor obeys the same `publish` semantics. |
| Integration test with real backend | `JdbcReportSink`, JDBC driver, PostgreSQL | Mock only components outside the scope under test | SQL, actually persisted data, constraints, result and error mapping. |
| End-to-end test | API/UI, abstraction, implementation, and backend | Little or no substitution along the main path | User workflow across multiple components. |

For instance, `verify(mockConnection).prepareStatement(...)` only proves the code called a JDBC mock as expected. It does **not** prove the SQL is valid, connection permissions are right, the transaction committed, or the row exists in the database.

An HTTP mock server can genuinely test serialization, headers, and how the client handles responses over the network, but it cannot verify that the real provider applies the same authentication, rate-limit, or consistency policies as the mock. Always state clearly which kind of backend a test actually used.

## 3. Designing a PostgreSQL-Neutral Bridge Contract

To test the boundary cleanly, first keep the abstraction and implementor contract independent of JDBC.

```java
import java.util.Objects;

record ReportDocument(String title, String body, int priority) {
    ReportDocument {
        Objects.requireNonNull(title);
        Objects.requireNonNull(body);
    }
}

record PublishReceipt(String reference) {
    PublishReceipt {
        Objects.requireNonNull(reference);
    }
}

interface ReportSink {
    PublishReceipt publish(ReportDocument document);
}

abstract class Report {
    private final ReportSink sink;

    protected Report(ReportSink sink) {
        this.sink = Objects.requireNonNull(sink);
    }

    public final PublishReceipt publish(String details) {
        return sink.publish(buildDocument(details));
    }

    protected abstract ReportDocument buildDocument(String details);
}

final class UrgentReport extends Report {
    UrgentReport(ReportSink sink) {
        super(sink);
    }

    @Override
    protected ReportDocument buildDocument(String details) {
        return new ReportDocument("Urgent Alert", details, 10);
    }
}

final class RoutineReport extends Report {
    RoutineReport(ReportSink sink) {
        super(sink);
    }

    @Override
    protected ReportDocument buildDocument(String details) {
        return new ReportDocument("Routine Bulletin", details, 2);
    }
}
```

Here `ReportDocument` is neutral business data. `PublishReceipt.reference()` is simply a result reference string; the contract does not require every backend to return a PostgreSQL primary key. When using PostgreSQL, the implementation may return the ID converted to a string. An implementation storing objects in another service may return that service's object identifier.

To demonstrate constraint errors caught by the backend, the record in this example checks only for null. In a real application, business rules such as the priority domain should be validated in the appropriate layer before calling the backend; database constraints remain an additional safeguard.

## 4. The JDBC Concrete Implementor and Infrastructure Errors

`JdbcReportSink` uses a connection factory for straightforward lifecycle control. This factory belongs to the implementation side and does not appear in `Report`'s API.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;

@FunctionalInterface
interface SqlConnectionProvider {
    Connection open() throws SQLException;
}

final class ReportPublicationException extends RuntimeException {
    ReportPublicationException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class JdbcReportSink implements ReportSink {
    private final SqlConnectionProvider connections;

    JdbcReportSink(SqlConnectionProvider connections) {
        this.connections = Objects.requireNonNull(connections);
    }

    @Override
    public PublishReceipt publish(ReportDocument document) {
        Objects.requireNonNull(document);

        String sql = """
            INSERT INTO reports (title, body, priority)
            VALUES (?, ?, ?)
            RETURNING id
            """;

        try (Connection connection = connections.open();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, document.title());
            statement.setString(2, document.body());
            statement.setInt(3, document.priority());

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    throw new SQLException("Backend did not return a report ID");
                }
                return new PublishReceipt(Long.toString(result.getLong("id")));
            }
        } catch (SQLException exception) {
            throw new ReportPublicationException(
                "Could not save report to backend", exception
            );
        }
    }
}
```

`JdbcReportSink` handles the SQL statement, parameter binding, ID retrieval, closing `Connection`, `PreparedStatement`, and `ResultSet`, and translating `SQLException` into an application-contract exception. `UrgentReport` does not import JDBC, know table names, or handle SQLSTATEs. The `INSERT ... RETURNING` statement is PostgreSQL syntax, so testing against real PostgreSQL catches assumptions left unchecked by mocks.

## 5. Real Backend for Testing: Isolated PostgreSQL

For databases, the practical approach is starting a real PostgreSQL instance that is **isolated from production data**. Testcontainers can provide a PostgreSQL container for JUnit. The test connects via JDBC, initializes the test schema, calls the implementation, and reads the record back with an independent query.

Minimal schema for illustration:

```sql
CREATE TABLE reports (
    id BIGSERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    priority INTEGER NOT NULL CHECK (priority BETWEEN 1 AND 10)
);
```

Key points about a "real backend":

- PostgreSQL inside the container executes genuine SQL, constraints, transactions, and driver connections.
- Testcontainers orchestrates the environment; it does not replace PostgreSQL with a fake.
- Each test run should have its own isolated environment and data; never use production credentials or data.
- In a real project, the schema should be created by **actual production migrations** (such as Flyway or Liquibase). Creating the table directly inside the test below is only to keep the example self-contained.

The example requires Java 17+, JUnit Jupiter 5, the PostgreSQL JDBC driver, Testcontainers PostgreSQL/JUnit Jupiter, and a container runtime. This is illustrative lesson code; no Java files or dependency configs are created in this Markdown authoring task.

## 6. Integration Tests Executing SQL and Verifying Persisted Data

The test below uses `@Container` to run PostgreSQL. Before each test, it prepares isolated state. The test invokes `UrgentReport` through `JdbcReportSink`, then opens another connection to verify the row actually exists.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class JdbcReportSinkIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> DB =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("bridge_test");

    private SqlConnectionProvider connections;

    @BeforeEach
    void prepareDatabase() throws SQLException {
        connections = () -> DriverManager.getConnection(
            DB.getJdbcUrl(), DB.getUsername(), DB.getPassword()
        );

        try (Connection connection = connections.open();
             Statement statement = connection.createStatement()) {
            statement.executeUpdate("""
                CREATE TABLE IF NOT EXISTS reports (
                    id BIGSERIAL PRIMARY KEY,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    priority INTEGER NOT NULL
                        CHECK (priority BETWEEN 1 AND 10)
                )
                """);
            statement.executeUpdate("TRUNCATE TABLE reports RESTART IDENTITY");
        }
    }

    @Test
    void urgentReportIsPersistedThroughRealPostgres() throws SQLException {
        ReportSink sink = new JdbcReportSink(connections);
        Report report = new UrgentReport(sink);

        PublishReceipt receipt = report.publish("Payment service disrupted");
        long storedId = Long.parseLong(receipt.reference());

        try (Connection connection = connections.open();
             PreparedStatement query = connection.prepareStatement(
                 "SELECT title, body, priority FROM reports WHERE id = ?"
             )) {
            query.setLong(1, storedId);

            try (ResultSet rows = query.executeQuery()) {
                assertTrue(rows.next(), "Record must exist in PostgreSQL");
                assertEquals("Urgent Alert", rows.getString("title"));
                assertEquals("Payment service disrupted",
                             rows.getString("body"));
                assertEquals(10, rows.getInt("priority"));
                assertFalse(rows.next(), "ID must identify a single row");
            }
        }
    }

    @Test
    void databaseConstraintFailureIsTranslated() throws SQLException {
        ReportSink sink = new JdbcReportSink(connections);

        ReportPublicationException error = assertThrows(
            ReportPublicationException.class,
            () -> sink.publish(new ReportDocument("Error", "Invalid priority", 99))
        );

        assertInstanceOf(SQLException.class, error.getCause());
        SQLException sqlError = (SQLException) error.getCause();
        assertEquals("23514", sqlError.getSQLState());

        try (Connection connection = connections.open();
             Statement query = connection.createStatement();
             ResultSet rows = query.executeQuery(
                 "SELECT COUNT(*) FROM reports"
             )) {
            assertTrue(rows.next());
            assertEquals(0, rows.getLong(1));
        }
    }
}
```

The first test proves both the path `UrgentReport → ReportSink → JdbcReportSink → PostgreSQL` and the actually persisted data. The second test confirms PostgreSQL enforced the constraint, JDBC returned an error with SQLSTATE `23514` (`CHECK` violation), and the concrete implementor translated the technical error into `ReportPublicationException` while preserving the original cause. A fake `ReportSink` would not catch these issues on its own.

`TRUNCATE` isolates data between the two tests in the example. When parallel execution is enabled, tests sharing the same table should not share a `TRUNCATE` strategy; give each group its own container/schema or isolate data with unique namespaces and keys.

## 7. Separating Abstraction Tests from Backend Tests

You do not need to run real PostgreSQL to test every business branch. A fake implementor can capture the `ReportDocument` produced by the abstraction:

```java
final class CapturingReportSink implements ReportSink {
    private ReportDocument received;
    private int calls;

    @Override
    public PublishReceipt publish(ReportDocument document) {
        received = document;
        calls++;
        return new PublishReceipt("fake-reference");
    }

    ReportDocument received() {
        return received;
    }

    int calls() {
        return calls;
    }
}

// Inside a JUnit unit test:
CapturingReportSink fake = new CapturingReportSink();
Report report = new RoutineReport(fake);

PublishReceipt receipt = report.publish("Normal operations");

assertEquals("fake-reference", receipt.reference());
assertEquals(1, fake.calls());
assertEquals("Routine Bulletin", fake.received().title());
assertEquals(2, fake.received().priority());
```

This unit test runs fast and pinpoints defects in `RoutineReport`. The PostgreSQL integration test pinpoints defects in `JdbcReportSink` or backend communication. When both test layers exist, faults are easily localized without spinning up the whole application.

## 8. What to Check at the Implementation Boundary

An effective integration test checks **observable outcomes**, not just internal method call counts.

| Check Area | How to Verify Against Real Backend | Defects Caught |
|---|---|---|
| Connection and auth | Open a real connection using test configuration | Wrong hostname, port, credentials, TLS, or permissions. |
| Schema and SQL | Execute queries and read records back | Wrong column names, data types, SQL syntax, missing migrations. |
| Data mapping | Compare persisted title, body, and priority | Swapped parameters, lost Unicode characters, truncation, wrong units. |
| Transactions | Inspect data before/after failure cases | Partial writes, missing rollback or commit. |
| Constraints | Intentionally send out-of-bounds values | DB errors swallowed or improperly translated. |
| Resource lifecycle | Repeat operations; measure open and closed connections | Leaked connections, statements, or streams. |
| Backend failures | Stop the backend or drop connections cleanly | Broken timeouts, retries, or error mapping. |
| Version compatibility | Run against supported backend versions | Version-dependent SQL or behavior. |

Not every check needs to live in a single test. Split scenarios by risk area and tie assertions to external system outcomes that clients care about.

### Transaction Errors and Atomicity

The JDBC example above uses a single `INSERT`, so PostgreSQL executes that statement in its own transaction automatically. If an implementation needs to write a report and detail items across multiple SQL statements, test the scenario where the second statement fails. A proper design must roll back the entire batch of changes if the business rule requires atomicity.

If transactions or retries belong to the implementation side, the abstraction should not have to call `commit()` or catch raw SQL exceptions. Integration tests must verify the actual backend state after failure, not merely assert that `rollback()` was called on a mock connection.

### Unicode Data and Large Payloads

Pass accented characters, newlines, emojis, and long content into `ReportDocument`, then read them back from PostgreSQL. This catches encoding bugs, length limits, or string-handling issues that pure unit tests typically miss.

### Network Errors or Unavailable Backend

A test can stop the container or point to an invalid endpoint to confirm connection errors are translated properly. With Testcontainers, keep backend-destructive tests separate from tests relying on a shared container, because stopping a container mid-suite causes cascading failures. Use a dedicated container for disconnect scenarios.

## 9. How Do Criteria Differ for a Real HTTP Backend?

If the Bridge uses `HttpReportSink` to send reports to a real service, integration tests should target a sandbox or test service managed by the provider. In addition to payloads, check:

- URL, HTTP method, Content-Type, authentication, and required headers.
- JSON/XML structure, schema version, and business field mapping.
- Success responses, 4xx/5xx error codes, timeouts, and retry policies.
- Idempotency keys whenever duplicate requests may be retried.
- Whether the data actually appears or is accepted in the target backend according to the API's guarantees.
- Latency and eventual consistency if the backend processes requests asynchronously.

An HTTP mock server is very helpful for testing client-side serialization and error handling. However, merely verifying that the mock received a request cannot prove that the real provider's protocol, auth signatures, permissions, or server-side business processing work. In sandbox environments with side effects, use test accounts and test data, clean up resources after tests, and respect rate limits.

## 10. Wiring Bridge and Combination Testing Strategy

Suppose the application has two refined abstractions and three implementors:

| Abstraction / Implementor | PostgreSQL | Local File | HTTP API |
|---|---|---|---|
| `UrgentReport` | Yes | Yes | Yes |
| `RoutineReport` | Yes | Yes | Yes |

You do not necessarily need six full integration test suites repeating every backend check. You can structure tests as follows:

1. **Unit tests per abstraction:** use a fake `ReportSink` to prove the rules of `UrgentReport` and `RoutineReport`.
2. **Contract/integration tests per concrete implementor:** use the appropriate backend to verify `publish` receives data, returns receipts, and reports errors per contract.
3. **A few representative wiring tests:** run `UrgentReport + JdbcReportSink` and another high-risk pair to verify dependency injection/factory wiring.
4. **Backend-specific exception tests:** PostgreSQL constraints, file write errors, or HTTP 429/503 responses are distinct scenarios; test each on its relevant implementation.

If a combination is forbidden by capability or product policy, tests must confirm that the composition root or factory rejects that combination. Bridge separates the two dimensions of variation, but does not automatically guarantee every pairing is valid.

## 11. Reliability and Speed of the Integration Test Suite

Integration tests using real backends are typically slower than unit tests and depend on the environment. Keep them reliable so failures are genuinely actionable.

### Isolate the Environment

- Use a dedicated database/container for tests; never use production or real customer data.
- Initialize schemas via application migrations when available; keep versions aligned between tests and deployment environments.
- Clean up data and resources after tests. Avoid sharing tables or namespaces when tests run in parallel.
- Do not depend on execution order between tests.

### Keep Tests Deterministic

- Do not compare auto-increment IDs against hardcoded constants unless the design guarantees those exact values.
- Avoid `Thread.sleep` to guess when a backend finishes work; prefer bounded polling with explicit timeouts for asynchronous processing.
- Do not depend on system clocks, timezones, or external network results unless those are explicitly under test.
- For dynamically generated data, use unique reference IDs or test keys to query results.

### Running in CI

A common pipeline runs fast unit tests first, then container-based integration tests, and finally end-to-end tests requiring larger environments. CI must provide container runtime capability, drivers, and required configuration. If an external sandbox backend is unavailable, isolate that group into a dedicated job with clear diagnostics so environment flakiness does not obscure logic bugs in unit tests.

## 12. Common Design and Testing Mistakes

- **Calling a mock a real backend:** mock JDBC or a fake `ReportSink` cannot validate SQL or PostgreSQL constraints.
- **Asserting only API call counts:** an implementation may call the backend once yet store corrupted data.
- **Putting backend details into the abstraction:** `UrgentReport` should not touch `Connection`, SQL, or HTTP status codes.
- **Using a test schema different from production:** tests pass green while deployment fails due to migration drift.
- **Testing directly against production:** risks writing unwanted data and makes tests depend on external state.
- **Reusing state across tests:** a test passes only because a row from an earlier test is still present.
- **Swallowing backend errors:** `JdbcReportSink` returns a success receipt even though PostgreSQL rejected the SQL.
- **Testing every combination end-to-end:** costs balloon even though most bugs can be caught by unit and contract tests.
- **Skipping transaction checks after failure:** the backend may commit partial data without tests noticing.
- **Confusing protocol simulators with real services:** an HTTP stub does not validate full provider behavior.

## 13. Workflow for Building Bridge Integration Tests

When adding a new concrete implementor, follow this sequence:

1. Specify the `ReportSink` contract and the semantics of `publish`, receipts, errors, and side effects.
2. Identify the implementation's real backend: PostgreSQL, object storage, HTTP service, or device.
3. Prepare an isolated environment with the same protocol and required schema; never use production.
4. Prepare sample inputs including Unicode, boundary values, and invalid inputs.
5. Call the implementation directly through the implementor interface and assert observable results in the backend.
6. Test constraint failures, transactions, timeouts, disconnects, and exception translation according to real risks.
7. Pair a refined abstraction with the implementation to verify Bridge wiring.
8. Isolate and clean up data, avoiding order dependencies and shared mutable resources.
9. Place integration tests in the appropriate CI stage while keeping abstraction unit tests fast.

## 14. Self-Check

**Scenario A:** A test uses Mockito to mock `Connection` and verifies `JdbcReportSink` called `executeUpdate`. Can you conclude the SQL runs properly on real PostgreSQL?

**Suggested Answer:** No. That is an interaction test against a mock and does not verify SQL, schema, or constraints on a real backend. You need to execute the SQL through the JDBC driver against PostgreSQL and read the data back.

**Scenario B:** `UrgentReport` produces the right title and priority when passed to a fake `ReportSink`, yet the PostgreSQL integration test stores the wrong priority. Where does the bug most likely live?

**Suggested Answer:** Check `JdbcReportSink`, parameter binding order, the schema, and SQL mapping. The abstraction was already unit-tested separately; the integration test points to an issue at the persistence boundary.

**Scenario C:** Testcontainers runs real PostgreSQL, yet the test only asserts `PublishReceipt` is non-null. Is that test sufficient?

**Suggested Answer:** Not yet. Query the actual row and compare key fields, and also test failure cases. A receipt could be returned even if fields were mis-mapped.

**Scenario D:** A test sends HTTP requests to a mock server simulating a provider. Can you call that an integration test with the real provider backend?

**Suggested Answer:** No. It tests HTTP communication with a simulated server. Verifying the provider contract requires the provider's real sandbox or test service.

**Scenario E:** There are three report types and four concrete implementors. Must you run 12 full end-to-end/integration suites?

**Suggested Answer:** Not necessarily. Verify each abstraction's business logic with a fake, verify each implementor against its backend, and pick representative or high-risk pairs. If specific pairing compatibility rules exist, add tests for those rules.

Bridge testing is effective when expectations are placed at the right boundary: abstractions are tested with fakes to prove business rules; concrete implementors are tested with real backends to verify SQL, protocols, data, errors, and resources; a few integration tests across the Bridge confirm objects wire together cleanly. This protects the independence of both variation dimensions while still catching bugs that appear only with real infrastructure.
