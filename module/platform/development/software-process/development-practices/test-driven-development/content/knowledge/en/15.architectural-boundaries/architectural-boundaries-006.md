# Verifying Component Wiring Beyond the Unit Test Suite

In Test-Driven Development (TDD), unit tests help evolve small rules quickly, yet a system only works correctly when individual components are wired together properly. A service might calculate accurately when given a fake repository, while the real repository writes to the wrong column; an HTTP client might handle mock responses properly, yet send the wrong path to the service; a message producer might construct the right event object, yet the serializer or broker drops data.

Therefore, after unit tests protect internal behavior, the team must verify **integration boundaries**: where components communicate with databases, APIs, message brokers, file systems, libraries, or other components. These tests reveal whether independently tested parts actually understand one another when running together.

Integration tests do not replace unit tests. They supply evidence where mocks and fakes cannot prove correctness. In TDD, the team can develop rules with fast tests, then add boundary tests to verify real adapters, configuration, protocols, and wiring.

## Learning Objectives

After this lesson, you will be able to:

- Explain why unit tests are insufficient to prove that components integrate properly.
- Distinguish unit tests, integration tests, contract tests, and end-to-end tests.
- Choose boundaries to verify based on data flow and actual dependencies.
- Design integration tests for repositories, HTTP clients, and message brokers.
- Control data, resources, and environments so integration tests are repeatable.
- Use test doubles at the right scope and know when real infrastructure components are needed.
- Combine boundary testing with the Red–Green–Refactor cycle and the CI pipeline.

## 1. Why Must Wiring Be Verified?

A unit test typically replaces collaborators with stubs, fakes, or mocks. This isolates the rule under test, yet the test only confirms that the component uses collaborators according to the assumed fake contract. It does not prove that two real implementations are compatible.

For example, `OrderService` calls `OrderRepository.save(order)`. A unit test can use a mock to verify the method is invoked with the right order. However, a mock does not verify:

- Whether SQL statements use the right table and column names.
- Whether Java data types map properly to database column types.
- Whether transactions commit or roll back properly.
- Whether migrations create the structure the repository expects.
- Whether connection configuration in the deployment environment is valid.

Similarly, mocking `PaymentGateway` may return `APPROVED`, yet fails to prove that the HTTP adapter sends the right payload, authenticates properly, handles timeouts, or decodes real responses.

### Bugs That Commonly Appear Only at Boundaries

| Boundary | Integration Bug Examples | Why Unit Tests Might Miss Them |
|---|---|---|
| Application – Database | Wrong column name, missing migration index, incorrect transaction | Fake repositories do not execute real SQL |
| Application – HTTP API | Wrong URL, header, JSON field, or status code | Mock gateways do not perform HTTP |
| Producer – Message Broker – Consumer | Wrong topic name, incompatible schema, wrong ack or retry | Mock publishers do not exercise brokers or serializers |
| Application – File System | Wrong encoding, permissions, or path handling | Fake file systems may not reflect real OS behavior |
| Internal Modules | Module calls wrong API or violates dependency direction | Testing modules in isolation does not prove how they are wired |
| Configuration – Runtime Components | Missing environment variable, wrong profile, or missing bean | Unit tests usually instantiate objects directly |

Testing at boundaries catches these defects early, before they appear in production.

## 2. Choosing the Right Type of Test

Naming and scope may vary across teams, yet you must understand what a test proves. A practical classification:

| Test Type | Scope | What Runs for Real? | Question Answered |
|---|---|---|---|
| Unit test | A function, object, or small rule | Component under test; collaborators usually replaced | Does this logic handle the examples properly? |
| Integration test | Two or more components at a boundary | At least one relevant adapter or infrastructure component runs for real | Do the components communicate and map data properly? |
| Component test | A relatively complete application component with controlled dependencies | Component and some adapters; external systems may be simulated | Does this component behave properly through its public interface? |
| Contract test | Contract between consumer and provider | Consumer or provider verified against a published contract | Do both sides agree on requests, responses, and schemas? |
| End-to-end test | Flow across the system from start to finish | Multiple real components wired together | Can the user complete the business flow? |

A component test can simultaneously act as an integration test if it verifies wiring between the component and an adapter. What matters is stating the scope and real/fake dependencies clearly so readers know what evidence the result provides.

### Wider Tests Are Not Always Better

End-to-end tests provide evidence of real-world flows, yet are expensive to set up, give slow feedback, and have many possible failure points. Integration tests focused on a single boundary are usually faster and easier to diagnose. Unit tests continue providing the fastest feedback for small rules.

A balanced test suite has many unit tests, sufficient integration tests for risky boundaries, and a few end-to-end tests for critical user flows. Do not force every team into a fixed numeric ratio; base it on system architecture and risk.

## 3. Mapping Boundaries That Need Verification

Before writing tests, draw the data flow of a behavior. Mark where data crosses a protocol or a component that can be deployed separately.

Example ordering flow:

```mermaid
flowchart LR
    Client[Client / HTTP request]
    Controller[Checkout controller]
    Service[Checkout service]
    Repository[Order repository]
    Database[(Database)]
    Gateway[Payment adapter]
    Provider[Payment provider]
    Broker[Message broker]
    Consumer[Notification consumer]
    Client --> Controller --> Service
    Service --> Repository --> Database
    Service --> Gateway --> Provider
    Service --> Broker --> Consumer
```

Each arrow is a point where a contract may require verification. You do not have to test everything in a single test. You can split it into:

- Repository tests against a test database to verify SQL and mappings.
- Payment adapter tests against a mock HTTP server or sandbox to verify protocol handling.
- Publisher/consumer tests against a test broker to verify schemas and delivery.
- Checkout component tests to verify coordination between services and adapters.
- A few end-to-end tests to verify the user flow through configured components.

### Prioritizing by Risk

Prioritize boundaries exhibiting one or more of these characteristics:

- Data is transformed between two models or two formats.
- Protocols, schemas, or API versions are managed by another party.
- Transactions, consistency, or operation ordering matter.
- Retries, timeouts, authentication, or network error handling are involved.
- Configuration differs between development, CI, and production environments.
- A defect could cause data loss, incorrect charges, or hard-to-reverse effects.

The more critical the boundary, the closer test evidence should be to real deployment.

## 4. Integration Testing Repositories with Databases

Repositories translate between application models and persistence structures. Unit tests with fakes verify how services call repositories, while integration tests must verify that real repositories work against real databases and schemas.

### Example Repository Contract

Suppose the application has the contract:

```java
import java.util.Optional;

public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String orderId);
}
```

A JDBC repository may persist the order ID, status, and total amount. An integration test must confirm that written data can be read back accurately.

### Using a Test Database Matching Production

If production uses PostgreSQL, repository tests should run against PostgreSQL or a sufficiently compatible environment. Substituting H2 may be faster, yet SQL syntax, data types, constraints, collations, and transaction semantics can differ. A green test on H2 does not prove SQL will work on PostgreSQL.

Testcontainers is a popular option for launching databases in containers for tests. The example below illustrates a JUnit 5 setup with PostgreSQL; the project needs Testcontainers JUnit Jupiter, the PostgreSQL module, and the corresponding JDBC driver.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.Connection;
import java.sql.Statement;
import java.util.Optional;

import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.postgresql.ds.PGSimpleDataSource;

@Testcontainers
class JdbcOrderRepositoryIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private OrderRepository repository;

    @BeforeEach
    void setUp() throws Exception {
        PGSimpleDataSource dataSource = new PGSimpleDataSource();
        dataSource.setURL(postgres.getJdbcUrl());
        dataSource.setUser(postgres.getUsername());
        dataSource.setPassword(postgres.getPassword());

        createSchema(dataSource);
        repository = new JdbcOrderRepository(dataSource);
    }

    private void createSchema(DataSource dataSource) throws Exception {
        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {
            statement.execute("""
                    CREATE TABLE IF NOT EXISTS orders (
                        order_id VARCHAR(64) PRIMARY KEY,
                        status VARCHAR(20) NOT NULL,
                        total_in_cents BIGINT NOT NULL
                    )
                    """);
            statement.execute("TRUNCATE TABLE orders");
        }
    }

    @Test
    void savesOrderAndReadsBackTheSameBusinessData() {
        Order order = new Order("ORD-21", OrderStatus.PAID, 12500);

        repository.save(order);

        Optional<Order> loaded = repository.findById("ORD-21");
        assertTrue(loaded.isPresent());
        assertEquals(order, loaded.orElseThrow());
    }
}
```

`Order`, `OrderStatus`, and `JdbcOrderRepository` are the example's domain/adapter types. The test illustrates key points: a real database is started, the datasource obtains connection details from the container, the schema is prepared, and the test writes and reads back data through the repository.

In real projects, run the exact migrations or schema setup used in deployment rather than hand-writing a separate schema inside tests. That helps tests catch drift between migrations and repositories. You can use the project's migration tool to apply schema versions to the database container before each suite.

### Data and Test Isolation

Repository tests must avoid depending on data created by other tests. Several approaches:

- Use a dedicated database/container per suite or a dedicated schema for tests.
- Clean up data before each test using transactions or appropriate truncate statements.
- Generate unique identifiers if tests run in parallel on the same database.
- Use transaction rollback when adapters and frameworks allow test-controlled transactions.
- Do not rely on query result ordering unless SQL includes `ORDER BY`.

Tests must verify meaningful behavior: reading/writing accurate data, constraint enforcement, transactions, and accurate mappings. Avoid checking implementation details like how many times `prepareStatement` was called unless that is part of the repository contract.

### Repository Scenarios Worth Testing

| Scenario | Evidence Needed |
|---|---|
| Save and read back | Business values read back equal the saved data |
| Duplicate identifier | Constraint or upsert behavior matches contract |
| Missing required field | Database or repository rejects per rules |
| Failed transaction | No partial data remains if contract requires atomicity |
| Enum/date/money mapping | Values read back do not suffer type or timezone corruption |
| New migration | Repository works against schema produced by current migrations |

## 5. Integration Testing HTTP Clients and APIs

An HTTP adapter is responsible for converting application calls into requests and converting responses into results the application understands. Unit tests may mock HTTP clients, yet boundary tests must verify URLs, methods, headers, payloads, status codes, and response handling.

### Points to Verify

- Method and path match the provider API.
- Authentication headers, content type, and correlation IDs are sent per contract.
- JSON requests have accurate field names, data types, and values.
- Success responses map accurately to application models.
- Error codes map to appropriate results or exceptions.
- Timeouts, connection refusals, and malformed responses are handled per policy.
- Sensitive information is not logged or returned inadvertently to callers.

### Using a Mock HTTP Server to Test Adapters

A local mock server can accept real requests from the HTTP client and return predefined responses. Tests then run the real adapter over HTTP without depending on external vendors.

The example below is a conceptual test using a local test server. You can use `MockWebServer`, WireMock, or a framework-provided HTTP server; specific setup APIs depend on the library.

```java
@Test
void sendsChargeRequestAndMapsApprovedResponse() throws Exception {
    // testServer provides a local URL and is configured to return APPROVED JSON.
    testServer.enqueueJson(200, """
            {"status":"APPROVED","transactionId":"TX-91"}
            """);

    PaymentHttpAdapter adapter = new PaymentHttpAdapter(
            HttpClient.newHttpClient(), testServer.baseUrl());

    PaymentResult result = adapter.charge("ORD-21", 12500);

    assertEquals(PaymentStatus.APPROVED, result.status());
    RecordedRequest request = testServer.takeRequest();
    assertEquals("POST", request.method());
    assertEquals("/charges", request.path());
    assertEquals("ORD-21", request.bodyJson().get("orderId"));
    assertEquals(12500, request.bodyJson().get("amountInCents"));
}
```

`testServer` and `RecordedRequest` represent the API of the chosen mock server library in the project. The idea is that the HTTP client and adapter run for real, while provider responses are controlled. When implementing real tests, use the library's concrete API and shut down the server after the test.

This test proves the adapter sends requests per contract and maps responses. It does not prove the real provider is up or production credentials are valid. To verify those, you need contract tests with the provider or sandbox tests in an appropriate pipeline.

### Testing Error Responses

Add examples for responses the application must handle differently: `400` invalid data, `401` authentication failure, `409` conflict, or `500` server error. There is no need to test every possible HTTP code; prioritize responses specified in the contract that have distinct handling.

If the adapter performs retries, test retry conditions, retry limits, and which error codes permit retries. Never retry all errors unconditionally, especially for requests that can create transactions or non-idempotent side effects.

## 6. Contract Testing Between Consumer and Provider

When two components are developed or deployed independently, integration testing in a shared environment can be hard to organize. **Contract testing** verifies that consumer and provider agree on the communication interface.

For example, the checkout service is a consumer calling the Payment API. The consumer needs to:

- Send `POST /charges` with `orderId` and `amountInCents`.
- Receive `APPROVED` or `DECLINED` status.
- Receive a transaction ID upon success.

The provider needs to satisfy requests and responses per contract. Contract tests can be generated from the interactions the consumer actually uses, and then verify that the provider satisfies them.

### Consumer-Driven Contracts

In the consumer-driven model, the consumer describes the requests/responses it depends on. The contract is shared with the provider; the provider runs verification to prove its implementation remains compatible.

```mermaid
flowchart LR
    Consumer[Consumer test]
    Contract[Contract artifact]
    Provider[Provider verification]
    Consumer -->|records expected interactions| Contract
    Contract -->|verifies| Provider
    Provider -->|compatibility result| Consumer
```

Contract tests are especially useful when:

- Consumer and provider are managed by different teams.
- APIs are versioned and can change independently.
- Some environments cannot connect to the real provider on every build.
- Field renames, data type changes, or error code changes must be detected early.

### Contract Tests Do Not Replace All Integration Tests

Contract tests verify interfaces and the interactions described in the contract. They do not prove that databases, queues, network policies, or all external services work properly in production. Adapter tests, integration tests, and runtime monitoring remain necessary at risky boundaries.

Contracts should reflect what consumers actually use. If a contract records too many unimportant details, harmless provider changes can break tests. If a contract is too loose, it misses incompatibilities that cause bugs. Choose fields, states, and rules meaningful to the consumer.

## 7. Testing Message Brokers and Asynchronous Processing

Message brokers create a different boundary from synchronous HTTP calls. A producer sends a message, the broker stores or distributes it, and a consumer receives and processes it. A unit test with a mock publisher only proves the producer called the publish method; it does not verify serializers, topics, routing keys, brokers, or that consumers truly understand the message.

### Points to Verify

- Topic, queue, or routing key names are correct.
- Payloads serialize to the right schema and appropriate version.
- Headers such as message ID, correlation ID, and timestamp are propagated properly.
- Consumers can deserialize and process the message.
- Ack/nack, retries, and dead-letter handling follow policy.
- Duplicate messages do not cause unintended repeated business effects when idempotency is required.
- Transient errors and unrecoverable errors are classified properly.

### Testing with a Test Broker

For critical boundaries, run a broker matching production inside a container or dedicated integration environment. Tests publish a message through the real producer, let the broker receive it, and verify the consumer receives and processes it.

Avoid using `Thread.sleep(5000)` hoping the consumer has finished processing. Wait on a meaningful condition with a clear timeout, such as a status record appearing, a latch counting down, or a message arriving. When a timeout occurs, fail with context such as message ID and topic for easier diagnostics.

### Testing Idempotency

Brokers can deliver messages more than once depending on delivery semantics and network errors. If the contract requires idempotent consumer handling, send the same message ID twice and verify that the business effect happens only once. This is behavioral testing at the consumer/database boundary that cannot be proven with a mock publisher alone.

## 8. Verifying Architectural Boundaries Between Modules

Beyond runtime communication, teams also need to protect dependency rules at compile time. For example, the domain module should not depend on infrastructure packages; the application module may invoke domain contracts but should not instantiate database adapters directly.

These rules can be checked using architecture analysis tools such as ArchUnit. These are not runtime integration tests, yet they serve as complementary boundary checks preventing architectural drift as the codebase grows.

Illustrative example:

```java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

@AnalyzeClasses(packages = "com.example.orders")
class OrderArchitectureTest {
    @ArchTest
    static final ArchRule domainMustNotDependOnInfrastructure =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..infrastructure..");
}
```

This rule checks dependencies across compiled packages: domain classes must not reference infrastructure classes. Adjust packages and rules to match actual architecture. Do not add rigid rules if the project does not yet have corresponding boundaries or if a rule does not reflect agreed-upon architectural decisions.

### Distinguishing the Two Kinds of Boundary Verification

| Verification | Timing | What Is Protected |
|---|---|---|
| Integration/contract test | When tests run | Components communicate accurately in data, protocol, and behavior |
| Architecture test | Bytecode or code structure analysis | Dependency direction and layering rules are not violated |

Both are helpful: a module can obey dependency direction yet send the wrong payload; conversely, an integration flow can work while code violates architectural boundaries and becomes hard to maintain.

## 9. Designing Stable and Repeatable Integration Tests

Integration tests are typically slower and more resource-heavy than unit tests. To keep them reliable, control environments and resource lifecycles.

### Data Isolation

- Create data dedicated to each test or suite.
- Use unique identifiers when running in parallel.
- Clean up data after tests or use dedicated databases/schemas.
- Do not rely on pre-existing data on a developer's machine.
- Avoid sharing sandbox accounts or queues if tests might delete each other's data.

### Time and Asynchronous Isolation

- Use a fixed `Clock` for time-dependent logic.
- Wait on conditions rather than sleeping for arbitrary durations.
- Set clear timeouts with helpful failure messages.
- Do not rely on message processing order if the broker does not guarantee ordering.

### Resource Management

- Start containers or servers once per suite scope when appropriate.
- Close connections, streams, servers, and executors after tests.
- Use dedicated temporary directories for file operations.
- Avoid depending on fixed ports that other processes might occupy.
- Ensure cleanup still runs when assertions fail.

### Environment Configuration

Tests should supply their own required configuration and fail fast if mandatory prerequisites are missing. Never pull production secrets or send real transactions from tests. For sandboxes, use securely managed test credentials and disposable data.

## 10. Distinguishing Product Bugs from Test Environment Failures

Integration tests can fail due to code bugs, contract mismatches, missing configuration, or unavailable infrastructure. Read logs stage by stage:

| Symptom | Investigation Direction |
|---|---|
| Container fails to start | Container runtime, image, permissions, or machine resources |
| Database connection refused | URL, port, readiness, credentials, and network |
| Migration fails | Schema, migration ordering, database version, or SQL syntax |
| Request receives `404` | Base URL, path, routing, and API version |
| Request receives `401/403` | Credentials, scopes, headers, or authentication configuration |
| Consumer receives no message | Topic, subscription, routing key, ack, and wait timeout |
| Flaky / intermittent test failures | Shared data, race conditions, timeouts, or leaked state |

Do not blindly increase timeouts or retries to turn tests green. First determine whether the test is waiting on a legitimate condition or masking a connection or synchronization defect. Record full environment details and error messages so others can reproduce failures.

## 11. Integrating Test Layers into the TDD Workflow

A practical workflow can use tests at multiple levels:

1. Write unit tests for small rules and run them quickly in each Red–Green–Refactor cycle.
2. When changes touch adapters or protocols, add integration tests at that boundary.
3. When consumers and providers evolve independently, verify contracts on both consumer and provider sides.
4. When changes affect cross-system flows, run appropriate component or end-to-end tests.
5. When layering rules exist, run architecture tests to protect dependency direction.

Integration tests do not need to run after every edit to a pure expression. However, when changing SQL, mappings, HTTP requests, serializers, or connection configurations, run the corresponding test group early to get feedback at the exact boundary.

### Example Cost-Tiered CI Pipeline

| Stage | Test Group | Goal |
|---|---|---|
| Every small change | Unit tests and architecture tests | Fast feedback, catch logic bugs and dependency violations |
| Pull request | Unit tests, repository/API integration, contract verification | Verify affected boundaries |
| Integration branch or pre-release | Key component and end-to-end tests | Verify coordinated flows in a production-like environment |
| Scheduled or staging environment | Sandbox tests, load tests, and operational checks | Evaluate external dependencies and broader system characteristics |

This is a reference organization. Projects should choose stages based on run time, risk, and infrastructure availability. Tests must run early enough for defects to be caught while changes are still small.

## 12. Example of a TDD Slice Across Multiple Boundaries

Consider the requirement: when a customer checks out a valid cart and payment is approved, the application saves the order in the `PAID` state.

### Step 1: Protect Business Rules with Unit Tests

Verify how the cart calculates totals, how the order transitions state, and how checkout handles payment results. Use real domain objects and fakes/mocks for collaborators that need control.

### Step 2: Verify the Repository with a Real Database

Run migrations, save an order using `JdbcOrderRepository`, read it back, and assert status, total amount, and order lines. If tests fail due to column names or mappings, fix the adapter or migration before continuing.

### Step 3: Verify the Payment Adapter Over HTTP

Use a mock server to record requests, assert payloads, and return an `APPROVED` response. Add `DECLINED`, timeout, or malformed response cases if they belong to the contract.

### Step 4: Verify Component Coordination

Instantiate the real checkout service along with test-appropriate repository and payment adapters. Invoke a checkout request, then verify the result through the public interface and persisted data. Unrelated external dependencies can remain stubbed.

### Step 5: Run Outer Tests

Once individual boundaries are verified, run a few end-to-end tests to verify the user flow. Avoid duplicating every unit test case as an end-to-end test; select high-value representative scenarios.

This workflow keeps feedback fast at the core while adding real evidence where components are wired together.

## 13. Common Mistakes

- **Using only mocks and assuming integration is tested:** mocks do not run real SQL, HTTP, or brokers. Add tests at needed boundaries.
- **Using a different database engine than production without evaluating differences:** tests may pass on one engine and fail on another. Prefer matching database engines for critical repository tests.
- **Pushing everything into end-to-end tests:** tests become slow and hard to diagnose. Split repository, adapter, and component tests by boundary.
- **Using unisolated shared data:** tests depend on run order or fail in parallel. Create isolated data and clean up.
- **Using fixed sleeps for messages or background jobs:** tests flake under machine load. Wait on conditions with timeouts.
- **Checking too many implementation details:** tests break on refactoring even when contracts do not change. Assert data and observable effects.
- **Skipping migrations and real configuration:** repository tests hand-create schemas differing from production and miss bugs. Run official migrations in test environments.
- **Failing to distinguish infrastructure errors from product bugs:** editing code when a container is not ready or dismissing mapping bugs as environment glitches. Investigate stage by stage.
- **Lacking contract tests for independently evolving APIs:** consumers only discover provider incompatibilities during joint deployment. Share and verify contracts.
- **Assuming architecture tests prove runtime behavior:** dependency rules do not verify payloads or transactions. Combine appropriate verification types.

## 14. Boundary Test Design Checklist

Before finishing a change involving integration, verify:

- [ ] Affected boundaries have been identified from data flows and dependencies.
- [ ] Tests use the right scope: unit, integration, component, contract, or end-to-end.
- [ ] Tests run real adapters or components at the boundary requiring verification.
- [ ] Unrelated external dependencies are controlled via suitable fakes/stubs.
- [ ] Schemas, migrations, payloads, headers, and data types are checked where relevant.
- [ ] Data and resources are isolated with clear cleanup.
- [ ] Time, retries, and asynchronous handling have deterministic wait conditions.
- [ ] Tests do not depend on execution order or data from other tests.
- [ ] Environment failures can be distinguished from product bugs via logs and messages.
- [ ] Contract tests are used when consumers and providers evolve independently.
- [ ] Architecture tests protect critical dependency rules if needed by the project.
- [ ] Relevant tests run in appropriate pipelines and results are clearly recorded.

Integration testing verifies that separately developed components can work together across real boundaries. Start from data flows and risk, choose appropriate test types, use real infrastructure where real evidence is required, and keep test execution repeatable. Combining fast unit tests with targeted integration, contract, and architecture tests lets TDD protect both internal rules and how components are wired across the system.
