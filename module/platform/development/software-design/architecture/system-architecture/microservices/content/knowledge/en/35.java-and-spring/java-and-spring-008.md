# Integration Testing with JUnit and Testcontainers

In a Java/Spring application, unit tests can prove a pricing function computes correctly given inputs, yet cannot guarantee the real application writes properly to PostgreSQL, executes migrations, serializes messages, calls HTTP dependencies, or starts with production-like configuration. Failures often surface only where components meet: SQL differences between H2 and PostgreSQL, transactions failing to commit as expected, renamed JSON fields, brokers rejecting publish permissions, migrations failing on updated schemas, or Spring wiring the wrong implementation.

**Integration tests** verify interactions across components through their real boundaries. **JUnit 5** provides test structure, lifecycle hooks, assertions, parameterized tests, and an extension model. **Testcontainers** spins up real dependencies in ephemeral containers so tests exercise databases, message brokers, caches, or supporting services close to real production environments. Combined with Spring Boot, teams can verify repositories, transactions, HTTP endpoints, messaging adapters, migrations, and application configs without relying on a flaky shared environment.

This lesson uses an e-commerce example with Order Service, PostgreSQL, and a message broker. Code snippets are illustrative samples to adapt for your project's Java, Spring Boot, JUnit, Testcontainers, and library versions. The goal is designing repeatable, data-isolated tests that verify true system contracts.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish unit tests, integration tests, component tests, contract tests, and end-to-end tests.
- Explain the roles of JUnit Jupiter and Testcontainers in a Java test suite.
- Start a PostgreSQL container in JUnit 5 and wire it to Spring Boot via DynamicPropertySource.
- Use SpringBootTest to verify wiring, repositories, transactions, and service behavior with real dependencies.
- Verify Flyway/Liquibase migrations on empty databases and databases seeded with older schema versions.
- Test HTTP APIs with MockMvc or WebTestClient when exercising the Spring MVC/WebFlux stack.
- Test message producers/consumers with broker containers, verifying serialization, delivery, and idempotency.
- Manage container lifecycles, test data, parallel execution, timeouts, and cleanup.
- Run Testcontainers in CI with Docker, image pinning, caching, and diagnostics.
- Recognize common pitfalls such as order-dependent tests, hardcoded ports, substituting H2 for production DBs, sleeping on async operations, and overly broad tests.

## 2. Testing Tiers in a Spring Application

Not every test needs containers. Choosing the right tier keeps suites fast while catching high-value bugs.

| Test Type | Scope | Dependencies | Example |
|---|---|---|---|
| Unit test | One class/function and internal logic | Fakes/mocks or none | Calculating order totals |
| Slice test | A Spring slice | Partial ApplicationContext | @WebMvcTest, @DataJpaTest |
| Integration test | Component interactions | Real DB/broker or compatible dependency | Repository + PostgreSQL |
| Component test | One service bounded as a unit | Real or intentionally stubbed dependencies | Order API + DB + broker |
| Contract test | Producer/consumer compatibility | Contract artifacts/provider verification | Event schemas, API responses |
| End-to-end test | Multi-service user journeys | Large integrated environment | Checkout through Order and Payment |

A unit test for OrderCalculator should run fast without Docker. An integration test for OrderRepository should use a database from the same family as production to catch SQL dialect, index, constraint, and transaction differences. An end-to-end test should not substitute for hundreds of focused tests because E2E tests are slow and hard to diagnose.

### 2.1. The Testing Pyramid

~~~text
             E2E / journey
         fewer, targeted critical paths
        -------------------------
          Contract / component
        -------------------------
        Integration with dependencies
        -------------------------
             Unit tests
          many, fast execution
~~~

This shape guides relative scope and count rather than rigid ratios. Systems heavy on asynchronous workflows may require proportionally more integration/contract tests than simple CRUD applications.

### 2.2. When Is Testcontainers Needed?

Use Testcontainers when tests require real or high-fidelity production dependency behavior:

- PostgreSQL/MySQL for SQL, migrations, locking, and transactions.
- Kafka/RabbitMQ for broker protocols, topics/queues, and serialization.
- Redis for cache semantics, TTLs, or scripts.
- LocalStack or compatible containers for certain cloud integrations.
- Elasticsearch/OpenSearch for query/index mappings.
- WireMock containers or controlled mock servers for HTTP providers.

Containers are unnecessary for pure calculations, simple mappings, or isolated validation. Testcontainers does not automatically make a test right; it merely provides higher-fidelity dependencies.

## 3. JUnit 5: Test Organization Foundation

JUnit 5's API and engine are commonly referred to as JUnit Jupiter. Core annotations:

| Annotation | Meaning |
|---|---|
| @Test | A single test case |
| @BeforeEach | Runs before each test |
| @AfterEach | Runs after each test |
| @BeforeAll | Runs once before the entire test class |
| @AfterAll | Runs once after the entire test class |
| @Nested | Groups tests by context |
| @ParameterizedTest | Runs one test across multiple datasets |
| @MethodSource | Supplies test data from a method |
| @ValueSource | Simple literal test data |
| @DisplayName | Human-readable test name |
| @Tag | Categorizes tests |
| @Disabled | Temporarily skips a test with clear justification |
| @ExtendWith | Registers extensions |

Example:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderTotalTest {

    private OrderTotalCalculator calculator;

    @BeforeEach
    void setUp() {
        calculator = new OrderTotalCalculator();
    }

    @Test
    @DisplayName("Calculates total including item prices and shipping fee")
    void calculatesTotal() {
        long total = calculator.calculate(200_000, 20_000);

        assertEquals(220_000, total);
    }
}
~~~

This is a unit test. Neither a Spring context nor Docker is needed because it tests pure arithmetic.

### 3.1. Assertions Should Verify Meaningful Behavior

Common JUnit assertions:

~~~java
assertEquals(expected, actual);
assertTrue(condition);
assertFalse(condition);
assertNull(value);
assertNotNull(value);
assertNotEquals(unexpected, actual);
assertThrows(IllegalArgumentException.class, () -> service.execute());
assertAll(
    () -> assertEquals("O-100", order.id()),
    () -> assertEquals("CREATED", order.status())
);
~~~

For exceptions, verify both type and key details if part of the contract:

~~~java
IllegalArgumentException error = assertThrows(
    IllegalArgumentException.class,
    () -> calculator.calculate(-1, 10)
);
assertEquals("amount must be non-negative", error.getMessage());
~~~

Avoid asserting volatile internal messages unless they are an explicit API contract. Prioritize business outcomes, statuses, persisted records, and protected side effects.

### 3.2. Parameterized Tests

A single rule with many inputs fits parameterized tests:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {

    @ParameterizedTest
    @CsvSource({
        "100000, 10, 90000",
        "200000, 15, 170000",
        "50000, 0, 50000"
    })
    void calculatesDiscount(
            long price,
            int percent,
            long expected) {
        assertEquals(
            expected,
            DiscountCalculator.apply(price, percent)
        );
    }
}
~~~

Test cases should cover boundaries, happy paths, and error cases. For currency, use domain-appropriate types and rounding; long here merely illustrates whole minor units.

## 4. How Does Testcontainers Work?

Testcontainers uses a Docker-compatible runtime to launch test dependencies. A typical execution flow:

~~~text
JUnit starts test suite
        |
        v
Testcontainers launches container
        |
        v
Waits for dependency readiness
        |
        v
Test retrieves dynamic host/port/credentials
        |
        v
Application connects to dependency
        |
        v
JUnit runs assertions
        |
        v
Container stops and cleans up per lifecycle
~~~

A container can be PostgreSQL, a broker, or another service. Tests must never hardcode host ports because Testcontainers maps random ports to avoid conflicts.

### 4.1. Key Concepts

- **Image:** container software version launched, e.g., PostgreSQL 16.
- **Container:** running instance created from an image.
- **Mapped port:** host port mapped to the container's internal port.
- **Wait strategy:** condition determining when the service is ready.
- **Reusable/static container:** container outliving one test method or class depending on configuration.
- **Lifecycle:** who starts, stops, and cleans up containers.
- **Network:** how containers communicate when testing multiple dependencies.

Testcontainers requires Docker or a properly configured compatible runtime. If the Docker daemon is unavailable, tests fail before entering test bodies; surface this environment failure clearly.

## 5. Adding Dependencies for JUnit and Testcontainers

Illustrative Gradle Groovy DSL configuration:

~~~groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'

    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'

    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

Spring Boot dependency management can supply compatible versions for certain dependencies. If the project does not use Spring Boot's BOM/Dependency Management, align Testcontainers module versions consistently, ideally via the Testcontainers BOM.

With Maven, add equivalent test-scope dependencies and configure Surefire/Failsafe for JUnit Platform. Never mix random versions of Testcontainers core, the JUnit module, and database modules.

### 5.1. Checking the Dependency Tree

If tests cannot find `@Testcontainers` or `PostgreSQLContainer`, verify the test classpath. With Gradle:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
~~~

Or inspect a specific dependency:

~~~bash
./gradlew dependencyInsight --dependency testcontainers --configuration testRuntimeClasspath
~~~

Exact commands depend on project configuration names. Avoid adding multiple versions of the same library just to silence IDE errors.

## 6. PostgreSQL Integration Testing with JUnit 5

The first example uses a PostgreSQL container and raw JDBC to prove real database connectivity. Keeping Spring out first clarifies container lifecycle before introducing ApplicationContext.

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
class PostgreSqlIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders")
            .withUsername("test")
            .withPassword("test");

    @Test
    void insertsAndReadsAnOrder() throws Exception {
        try (Connection connection = DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword())) {

            try (var statement = connection.createStatement()) {
                statement.execute("""
                    CREATE TABLE orders (
                        id VARCHAR(40) PRIMARY KEY,
                        status VARCHAR(30) NOT NULL
                    )
                    """);
            }

            try (PreparedStatement insert = connection.prepareStatement(
                    "INSERT INTO orders(id, status) VALUES (?, ?)")) {
                insert.setString(1, "O-100");
                insert.setString(2, "CREATED");
                assertEquals(1, insert.executeUpdate());
            }

            try (PreparedStatement query = connection.prepareStatement(
                    "SELECT status FROM orders WHERE id = ?")) {
                query.setString(1, "O-100");
                try (ResultSet result = query.executeQuery()) {
                    result.next();
                    assertEquals("CREATED", result.getString("status"));
                }
            }
        }
    }
}
~~~

Because the container is static, the JUnit Testcontainers extension shares it across the class lifecycle. Test methods share that database instance, so manage test data to stay order-independent. With an instance field, the extension starts/stops per test method, trading speed for stronger isolation.

### 6.1. Why Never Hardcode localhost:5432?

Testcontainers maps ports dynamically. Retrieve JDBC URL, username, and password from the container:

~~~java
postgres.getJdbcUrl();
postgres.getUsername();
postgres.getPassword();
~~~

Never hardcode host ports because a developer might already run PostgreSQL on 5432, CI might run parallel jobs, and Docker Desktop may assign arbitrary ports.

## 7. Connecting Spring Boot to a PostgreSQL Container

In Spring applications, you normally want to test Spring wiring, repositories, migrations, and transactions together. JUnit 5 manages the container while Spring receives connection details via DynamicPropertySource.

Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
@Testcontainers
class OrderDatabaseIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Test
    void applicationCanUseTheRealDatabase() {
        Integer result = jdbcTemplate.queryForObject(
            "SELECT 1",
            Integer.class
        );

        assertEquals(1, result);
    }
}
~~~

Spring Boot creates the DataSource from these dynamic properties. The test verifies the ApplicationContext connects to a real database rather than mocking a repository.

### 7.1. @ServiceConnection

In Spring Boot versions supporting service connections (Spring Boot 3.1+), `@ServiceConnection` cuts boilerplate property wiring for supported containers:

~~~java
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;

@Container
@ServiceConnection
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
~~~

Add the matching Spring Boot Testcontainers dependency in test scope. This works neatly when auto-configuration recognizes the container type; DynamicPropertySource remains useful for custom containers or properties not auto-wired by service connections. Pick one clear mechanism rather than letting both overwrite the same properties unnecessarily.

## 8. Testing Repositories Against a Real Database

Suppose OrderRepository uses Spring Data JPA. An integration test verifies inserts, queries, unique constraints, and mappings:

~~~java
@SpringBootTest
@Testcontainers
class OrderRepositoryIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderRepository repository;

    @Test
    void savesAndLoadsOrder() {
        Order order = new Order("O-200", OrderStatus.CREATED);

        repository.saveAndFlush(order);

        Order loaded = repository.findById("O-200").orElseThrow();

        assertEquals(OrderStatus.CREATED, loaded.getStatus());
    }
}
~~~

Order and OrderRepository are illustrative models/repositories. In real projects, use test factories or builders to construct valid entities; avoid omitting required fields and thinking the repository works only because the test never touched an invariant.

### 8.1. Verifying Unique Constraints

For example, two orders must not share the same external reference:

~~~java
@Test
void rejectsDuplicateExternalReference() {
    repository.saveAndFlush(order("O-1", "EXT-77"));

    assertThrows(
        DataIntegrityViolationException.class,
        () -> repository.saveAndFlush(order("O-2", "EXT-77"))
    );
}
~~~

When exceptions come from the database, ensure the test flushes at the right time. JPA can defer SQL until flush/commit, so calling save without flush may prevent the error from firing inside the assertion block.

## 9. Why Matching the Production Database Engine Matters

H2 or in-memory databases work nicely for fast tests, yet are not always compatible with PostgreSQL/MySQL:

- SQL dialects and functions differ.
- Data types, JSON, UUIDs, timestamps, and collations differ.
- Locking/isolation semantics differ.
- Unique constraints and null handling vary by engine.
- Indexes, query planners, and extensions differ.
- Migrations may succeed in H2 yet fail on the production engine.
- Transaction/sequence behaviors can differ.

If production runs PostgreSQL, use a PostgreSQL container for critical repository and migration tests. You do not have to discard every in-memory test—simply **never rely on H2 to prove production database behavior**.

## 10. Testing Flyway Migrations

Migrations are part of the application. A repository test passing on a hand-crafted schema can still hide a broken production migration.

A basic strategy:

1. Start an empty database.
2. Let the application/Flyway run all migrations.
3. Verify tables, indexes, constraints, and required seed data.
4. Exercise repository/service behavior.
5. Test upgrading from an earlier version when major upgrade paths exist.

Example test checking schema post-migration:

~~~java
@SpringBootTest
@Testcontainers
class DatabaseMigrationIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Test
    void flywayCreatesExpectedSchema() {
        Integer count = jdbcTemplate.queryForObject(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name = 'orders'
            """,
            Integer.class
        );

        assertEquals(1, count);
    }
}
~~~

This assumes Spring Boot auto-configures Flyway and migrations reside in the expected folder. For Liquibase or other migration tools, adapt checks accordingly.

### 10.1. Testing Upgrades from Older Schemas

A migration may pass on an empty database yet fail on tables holding millions of rows or legacy constraints. For critical migrations, seed fixtures at schema version N, populate representative data, run migrations, and verify:

- Existing data is preserved or transformed properly.
- Default values do not corrupt business meaning.
- Unique/index constraints do not fail unexpectedly.
- Migration duration fits deployment windows.
- Old and new app versions can coexist during expand-contract.
- Rollback/forward-fix strategies are defined.

Not every migration requires a full production-sized dataset in CI. Use representative test datasets, and run dedicated performance/locking migration rehearsals at near-production scale.

## 11. Transactions and @Transactional in Integration Tests

Spring Test can roll back a test method's transaction when annotated transactional. This aids cleanup, yet understand its limits:

- Transactions on the test thread roll back when the test ends.
- HTTP requests executing on separate server threads normally lie outside the test client's transaction.
- Async workers or message consumers run in their own transactions.
- External side effects like emails/payments never roll back with the DB.
- Tests committing explicitly or calling different propagation behaviors may not roll back as expected.

Example:

~~~java
@SpringBootTest
@Transactional
class OrderServiceIntegrationTest {
    // DB work inside the test transaction rolls back after each test.
}
~~~

Never rely on `@Transactional` to clean up state if the test involves HTTP servers, brokers, or background threads. Clean up each dependency explicitly and verify no stray data lingers.

### 11.1. When Testing Transaction Commits

Certain behaviors fire only after commit, such as outbox publishers or event listeners. Use non-transactional tests or explicit commits by design, followed by controlled cleanup. Tests should verify production behavior rather than forcing everything into a synthetic test transaction.

## 12. Isolating Data Between Tests

Tests may run in varying orders or in parallel. When sharing one database/container, isolate data cleanly.

Common approaches:

- Generate unique IDs per test.
- Delete data by test key afterward.
- Use separate schemas/databases per test suite or worker.
- Use transaction rollbacks when all work stays on the test transaction thread.
- Scope containers per class or suite where appropriate.
- Use controlled migration/reset strategies.

Unique ID example:

~~~java
String orderId = "it-" + UUID.randomUUID();
~~~

Never use fixed IDs when parallel tests share a database. If deterministic IDs help debugging, namespace them by test class/worker.

### 12.1. Avoid Overly Broad Cleanup

Truncating entire tables in `@AfterEach` can wipe data belonging to concurrently running tests. Only run truncate/cascade against a database/schema exclusively owned by that test. Never treat a shared development database as a Testcontainers substitute for integration suites.

## 13. Lifecycle: Static Container vs. Instance Container?

The JUnit Testcontainers extension supports two common patterns:

~~~java
@Testcontainers
class ExampleTest {

    @Container
    static final PostgreSQLContainer<?> shared =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    PostgreSQLContainer<?> perTest =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

- **Static field:** starts once for the test class and stops afterward; test methods share the container instance.
- **Instance field:** scoped per test method, offering stronger isolation at higher startup cost.

Choose based on startup cost, isolation needs, and statefulness. For heavy databases, a static container per class with isolated per-test data is typical. For tests heavily mutating broker state or configs, per-test containers may be safer.

### 13.1. Do Not Let Container Lifecycles Clash with Spring Context Caching

Spring Test caches ApplicationContexts across test classes sharing identical configurations. If one class stops its container while a cached context still holds a DataSource pointing to it, the next test class hits connection refused.

Ways to mitigate:

- Standardize one container/lifecycle structure across classes sharing a context.
- Use a shared base class or unified test configuration where truly appropriate.
- Avoid spinning distinct static containers across classes that share a cached Spring context with mismatched dynamic properties.
- Use `@DirtiesContext` sparingly only when cache invalidation is truly needed; overusing it slows suites dramatically.
- Consider centrally managed suite-level containers or service connections for large test suites.

Define clearly who owns container and context lifecycles. Tests passing individually yet failing when run as a whole suite usually stem from this mismatch.

## 14. Testcontainers with Message Brokers

A service might write Order to PostgreSQL and publish OrderCreated to Kafka. Mocking producers proves only that code calls a method; integration tests with a broker container verify connectivity, serialization, topics, and consumer behavior under realistic conditions.

Conceptual example with a Kafka container:

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class KafkaContainerIntegrationTest {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );

    @Test
    void brokerIsReachable() {
        String bootstrapServers = kafka.getBootstrapServers();

        assertNotNull(bootstrapServers);
        assertFalse(bootstrapServers.isBlank());
    }
}
~~~

Kafka module APIs and packages vary by Testcontainers version. Older projects may use different modules/constructors; follow documentation for your pinned version. This snippet merely demonstrates retrieving bootstrap servers from the container.

### 14.1. Configuring Spring Kafka

Pass bootstrap servers dynamically via DynamicPropertySource:

~~~java
@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.kafka.bootstrap-servers",
        kafka::getBootstrapServers
    );
}
~~~

Then wire producer/consumer beans per application configuration. Ensure topics exist, serializers/deserializers match, and listeners have time to process before asserting.

### 14.2. Testing Publish and Consume

A valuable test checks:

1. Producer emits events with proper keys and schemas.
2. Broker accepts records.
3. Consumer reads payloads.
4. Business handlers produce expected state.
5. Duplicate events trigger no second side effect.
6. Malformed schemas/poison messages follow policy.
7. Retries/DLQs have dedicated tests.

Never use fixed sleeps waiting on consumers. Use Awaitility or bounded polling with explicit conditions; otherwise tests turn slow and flaky.

Simple polling example:

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        assertEquals(
            OrderStatus.CREATED,
            orderRepository.findById(orderId).orElseThrow().getStatus()
        );
    });
~~~

Requires the Awaitility dependency and matching imports. Set reasonable short timeouts and informative failure messages for debugging.

## 15. Testcontainers with RabbitMQ, Redis, and Other Dependencies

Testcontainers offers many integrations. Conceptual examples:

~~~java
// Redis: org.testcontainers:redis
GenericContainer<?> redis =
    new GenericContainer<>("redis:7-alpine")
        .withExposedPorts(6379);

// RabbitMQ: corresponding RabbitMQ module
// Can use a dedicated container module or GenericContainer.
~~~

Retrieve host/port from the container:

~~~java
String host = redis.getHost();
Integer port = redis.getMappedPort(6379);
~~~

Never assume services listen on host localhost:6379. Inside a Docker network, containers address each other via aliases and internal ports; host-side JVM tests use host and mapped ports.

### 15.1. Choosing Images Intentionally

- Pin major/minor tags or digests for reproducibility.
- Pick maintained images from trusted sources.
- Account for developer/CI CPU architectures.
- Never use `latest` tags in critical suites because image contents drift without source changes.
- Upgrade images deliberately and re-run migration/compatibility tests.

A pinned tag is not strictly immutable if a registry overwrites tags; digests offer stronger pinning when immutability is required.

## 16. Testing HTTP APIs with Spring MVC

Two common choices:

- **MockMvc:** exercises the Spring MVC stack inside the test context without opening a real server port.
- **RANDOM_PORT/WebTestClient/HTTP client:** starts a real server on a random port and sends real HTTP requests.

MockMvc suits verifying controllers, filters, validation, serialization, and service wiring. RANDOM_PORT suits verifying network boundaries, server configs, or behavior tied to real servlet containers.

MockMvc example with SpringBootTest:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderApiIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void createsOrder() throws Exception {
        mockMvc.perform(
                post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                        {
                          "customerId": "C-10",
                          "currency": "VND"
                        }
                        """)
            )
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("CREATED"));
    }
}
~~~

Requires MockMvc, request builder, MediaType, and jsonPath imports. This illustrates controller + Spring context; to test against a real DB, configure a Testcontainers database as shown earlier.

### 16.1. Testing a Real HTTP Server

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpIntegrationTest {

    @LocalServerPort
    int port;

    @Test
    void healthEndpointResponds() {
        // Send HTTP request to localhost using the dynamically assigned port.
    }
}
~~~

Never hardcode 8080 because parallel tests or developer processes may already bind it. For HTTP integration tests, assert response bodies, headers, statuses, and business side effects where relevant.

## 17. Testing Database + Broker Within One Service

Workflows frequently involve a transactional outbox:

~~~text
HTTP POST /orders
       |
       v
OrderService
       |
       v
DB transaction:
  - insert order
  - insert outbox event
       |
       v
Commit
       |
       v
Outbox publisher -> Kafka
       |
       v
Consumer -> downstream state
~~~

A component test can launch PostgreSQL and Kafka containers together to verify wiring and contracts. Keep test objectives crisp:

- After creating an order, the Order row commits.
- The outbox row writes in the same transaction.
- The publisher emits the event with a stable eventId.
- The consumer processes the event and creates expected downstream state.
- If the publisher resends, the consumer produces no duplicate side effects.

Every repository test does not need both PostgreSQL and Kafka. Keeping focused DB tests, broker tests, and select component flows speeds up diagnosis.

### 17.1. Testing Outbox Atomicity

Tests can simulate transaction rollbacks:

- Fail before commit and assert neither Order nor Outbox exists.
- Succeed on commit and assert both exist.
- Crash the publisher after publishing yet before marking sent; the event can be resent.
- Consumer deduplicates by eventId without doubling business effects.

This is core distributed-systems behavior; merely asserting a publisher mock was invoked once is insufficient.

## 18. Testing Asynchronous Data Properly

A consumer may process an event after the test method finishes sending. Wait on the final condition:

~~~java
await()
    .alias("Order should become confirmed")
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Order order = repository.findById(orderId).orElseThrow();
        assertEquals(OrderStatus.CONFIRMED, order.getStatus());
    });
~~~

Avoid:

~~~java
Thread.sleep(5000);
~~~

Fixed sleeps fail twice: when consumers are fast, tests waste time; when consumers run slower, tests still flake. Bounded polling expresses the target condition and diagnoses unmet assertions.

### 18.1. Timeouts Must Reflect Contracts

CI runs slower than local machines. Timeouts should accommodate CI without masking deadlocks. For every async test:

- Choose a reasoned timeout.
- Poll meaningful state.
- On failure, print correlation IDs, topic/partition/offset, or current state.
- Never retry failing tests indefinitely just to get green builds.
- Clean up test messages/state.

## 19. Testing Contracts and Schema Evolution

Testcontainers runs real brokers, yet does not replace contract testing. Producers/consumers must verify:

- Schema compatibility.
- Required/optional fields.
- Semantic meaning.
- Event identities and aggregate versions.
- Ordering assumptions.
- Retries, duplicates, and replays.
- Backward/forward compatibility per policy.

A producer can emit valid JSON that consumers misinterpret semantically—for example changing an amount field from "whole units" to "minor subunits" while keeping name and type unchanged. Schema contract tests alone miss semantic shifts; domain tests and reviews are needed.

### 19.1. Verifying Compatibility Across Versions

Tests can deserialize archived old-version event fixtures with new consumers, or check that new producers stay compatible with old consumers per contract. Maintain versioned fixtures with clear provenance instead of pasting arbitrary JSON snippets.

## 20. Testing Transactions, Locking, and Concurrency

Database containers let you test engine-accurate concurrency behaviors:

- Unique constraints when two requests write the same business key.
- Optimistic locking and version columns.
- Pessimistic locks/row contention.
- Isolation levels and lost updates.
- Atomic conditional updates.
- Transaction rollbacks.
- Deadlock handling/retry policies.

Concurrency tests must deliberately synchronize workers using isolated data and timeouts. Never rely on `Thread.sleep` hoping to "trigger a race condition." Use `CountDownLatch`, `CyclicBarrier`, or `ExecutorService` to overlap two transactions cleanly.

Conceptual example:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

// Each worker:
// 1. Opens its own transaction
// 2. Reads the same state
// 3. ready.countDown()
// 4. start.await()
// 5. Performs update
// 6. Records outcome
~~~

Afterward, assert final invariants—for instance, successful reservations never exceed available tokens. Never assert only that one thread threw an exception; the surviving transaction could still have corrupted data.

### 20.1. Real-Engine Fidelity

A concurrency test on H2 may fail to reproduce PostgreSQL locking or isolation semantics. Run tests guarding financial, inventory, or data integrity invariants on the production database engine family.

## 21. Testing Migrations and Rollback Compatibility

During rolling updates, migrations run while old and new app versions coexist. Tests should simulate:

1. Database at schema version N.
2. Seed production-like data.
3. Run migration to N+1.
4. Run new code.
5. Where needed, verify old code still reads cleanly within the compatibility window.
6. Verify backfills and invariants.
7. Clarify whether rollback merely reverts the app or requires forward-fixes/data repair.

Never assume every DDL rolls back effortlessly or destructive migrations are reversible. For major changes, apply expand-contract: add new structures, shift traffic, backfill/verify, and remove old structures after the deprecation window.

## 22. Appropriate Security Integration Testing

Integration tests can also verify:

- Spring Security filter chain enforcement.
- Endpoints require authentication.
- Roles/scopes map properly.
- Service-to-service identities are checked.
- Database roles hold least-privilege permissions.
- TLS/certificate configs where test environments support them.
- Secrets inject via properties/references and never appear in logs.

Never commit real secrets into test sources, fixtures, or CI logs. Use container-only credentials, test env vars, or controlled secret stores. Simple Testcontainers DB usernames/passwords belong strictly to isolated tests.

## 23. Organizing Test Suites by Tags and Execution Groups

Not every integration test needs to run on every rapid feedback loop. Use JUnit tags:

~~~java
@Tag("integration")
class OrderRepositoryIT {
}
~~~

Or:

~~~java
@Tag("component")
class CheckoutComponentIT {
}
~~~

Illustrative CI strategy:

| Group | When Run | Goal |
|---|---|---|
| Unit | Every commit/PR | Fast feedback |
| Slice | Every PR | Verify Spring layers |
| Integration | PR and main branch | Real DB/broker behavior |
| Contract | Producer/consumer PRs | Compatibility |
| Component | Key PRs or nightly | One service and dependencies |
| E2E | Nightly/release/canary | Critical user journeys |
| Migration/performance | By change and separate schedule | Data/capacity risks |

Group names and execution commands depend on build config. Use JUnit tags, Gradle tasks, or Maven profiles while ensuring critical tests are never accidentally dropped from default pipelines.

## 24. CI with Docker and Testcontainers

CI runners need a Docker-compatible environment. A typical pipeline:

~~~text
Checkout source
      |
      v
Resolve dependencies
      |
      v
Compile + unit tests
      |
      v
Start Testcontainers dependencies
      |
      v
Run integration tests
      |
      v
Collect test reports/container logs
      |
      v
Build artifact + publish only if checks pass
~~~

### 24.1. Prerequisites

- Properly configured Docker daemon or Testcontainers Cloud/remote runtime.
- Image registry access permissions.
- Network/DNS able to pull images and test connections.
- Sufficient CPU/RAM for databases/brokers.
- Runner-appropriate timeouts.
- Artifact archiving for test reports and logs on failure.
- Pinned image versions.
- Clean teardown so containers/test data never leak past lifecycle.

### 24.2. Never Skip Tests Silently When Docker Is Missing

You may allow `disabledWithoutDocker` locally for specific developer ergonomics, yet in mandatory CI integration gates, Docker unavailability must fail the pipeline clearly. If tests silently skip without Docker, pipelines go green without verifying real dependencies.

Distinguish **local developer convenience** from **CI acceptance policy**.

### 24.3. Build Caches and Image Pulls

Pulling images takes time. Runners can cache image layers per policy, yet avoid stale unverified image caches or unsafe mutable state across jobs. Tests must run against intended image digests/versions.

## 25. Parallel Execution and Resources

JUnit can run tests in parallel, provided containers and database state are built for it.

Risks:

- Two tests colliding on the same ID.
- Two classes migrating one database concurrently.
- One test truncating tables while another runs.
- Shared broker topics delivering another test's messages.
- Stopping a container while another Spring context still uses it.
- Too many simultaneous containers exhausting CI RAM/CPU.
- Hardcoded port collisions.

Mitigations:

- Namespace data by test/worker.
- Separate topics/schemas or unique keys.
- Avoid global cleanups on shared databases.
- Bound parallelism to available resources.
- Keep container lifecycles consistent.
- Isolate tests needing strict separation into separate tasks/processes.
- Collect logs and thread dumps on hangs.

Parallel execution helps only when tests are isolated and runners have headroom. Adding threads slows suites once Docker or the database saturates.

## 26. Testcontainers and Spring Context Caching

A frequent mistake is creating a fresh container per test class while Spring reuses a cached context configured against the first, now-stopped container. The first test passes; subsequent tests fail with connection refused.

Standardize on one strategy:

- One shared static container per context/configuration.
- A unified base class/test configuration managing lifecycle across classes sharing dependencies.
- Suite-level containers for faster startup when cleanup is rock-solid.
- Distinct contexts when endpoints/credentials/containers genuinely differ.
- Avoid plastering `@DirtiesContext` everywhere just to mask lifecycle issues.

Never build ad-hoc static singleton containers in utilities without understanding JUnit/Spring lifecycles. Mismanaged singletons outlive suites, leak resources, and introduce test-order dependencies.

## 27. Waiting for Readiness Properly

A running container process does not mean the database/broker accepts connections yet. Testcontainers modules supply sensible wait strategies, while custom containers may need:

- Readiness log messages.
- HTTP health endpoints.
- Open TCP ports.
- Container healthchecks.
- Custom wait strategies with timeouts.

Conceptual example:

~~~java
container.waitingFor(
    Wait.forHttp("/health")
        .forStatusCode(200)
        .withStartupTimeout(Duration.ofSeconds(60))
);
~~~

Target endpoints that reflect genuine readiness for tests. An open TCP port before schema migrations finish still produces flaky tests.

## 28. Test Data Builders and Fixtures

Clean fixtures keep tests focused on behavior:

~~~java
final class OrderTestData {

    static Order validOrder(String id) {
        return new Order(
            id,
            "CUSTOMER-1",
            OrderStatus.CREATED
        );
    }
}
~~~

Builders/factories should construct domain-valid objects, allow overriding relevant fields, and avoid hiding critical logic. Avoid giant ObjectMothers full of hundreds of flags obscuring actual test data.

For databases, fixtures must satisfy real constraints and avoid ID collisions under parallel runs. Use synthetic test data—never copy production customer records into local containers.

## 29. Verifying Both Data and Side Effects

An integration test should do more than check a method's return value. Depending on the use case, verify:

- Correct database rows/relationships.
- Transaction commits/rollbacks.
- Persisted events/outbox rows.
- Cache invalidations or updates.
- Audit records.
- HTTP statuses/bodies/headers.
- Duplicate requests cause no double effects.
- Error paths leave no half-baked state.

Example create-order assertions:

~~~text
Send POST /orders
    |
    +--> HTTP 201 + orderId
    +--> Order row exists
    +--> Outbox OrderCreated exists
    +--> Total and currency match
    +--> No unintended payment charges
~~~

Not every test checks every item. Assert the outcomes that directly prove the test case's contract.

## 30. Testing Idempotency and Retries

In distributed systems, requests resend after timeouts. Integration tests should prove identical idempotency keys never create duplicate order/payment effects:

~~~java
@Test
void repeatedRequestWithSameIdempotencyKeyDoesNotDuplicateOrder() {
    String key = "it-" + UUID.randomUUID();

    Order first = orderService.create(command(), key);
    Order second = orderService.create(command(), key);

    assertEquals(first.getId(), second.getId());
    assertEquals(1, orderRepository.countByIdempotencyKey(key));
}
~~~

Adapt to your real API. Also test reusing the same key with a different payload; systems should return conflict or follow defined rules rather than silently returning stale mismatched results.

For payment providers, test against sandboxes/fake providers per their contracts; a PostgreSQL container cannot prove a live provider handles idempotency properly. On timeout with unknown outcomes, test status lookups/reconciliation rather than retrying capture with a fresh key.

## 31. Testing Consumer Duplicates and Out-of-Order Events

Consumers need tests for:

- Delivering an event twice produces one business effect.
- Older event versions follow compatibility policies.
- Out-of-order events do not regress state.
- Missing sequences/gaps are detected.
- Poison messages never wedge partitions forever.
- Retries/DLQs have observability and replay procedures.

Example version check logic:

~~~java
if (event.version() <= aggregate.getVersion()) {
    return; // duplicate or stale event per policy
}
if (event.version() != aggregate.getVersion() + 1) {
    throw new MissingSequenceException();
}
aggregate.apply(event);
~~~

This models aggregates with contiguous sequences. Do not enforce contiguous checks blindly on all event types; match domain semantics. Integration tests must assert final DB state, inbox/dedup rows, and offset/ACK behavior.

## 32. Testing External HTTP Dependencies

Not every external dependency can or should run inside a container. For payment/email/third-party APIs, use WireMock or mock servers to drive responses:

- 2xx success.
- 4xx non-retryable.
- 5xx bounded retries.
- Timeout after the provider already processed.
- Connection resets.
- Malformed responses.
- Rate limit/429 with Retry-After.
- TLS/authentication failures.

The goal is simulating failure modes intentionally. Keep in mind mock server tests do not prove real production provider compatibility; pair with contract/sandbox tests or scheduled checks where appropriate.

### 32.1. Do Not Mock Everything

When testing Kafka serialization, use real Kafka via Testcontainers. When testing only that Checkout passes the right idempotency key to the Payment client, an HTTP mock server is faster and fits nicely. Pick fidelity to match the boundary under test.

## 33. Testcontainers with Multiple Containers and Docker Networks

Component tests may require PostgreSQL and Kafka together. The test JVM connects to both via mapped ports. When one container must call another, create a Docker network and assign aliases:

~~~java
Network network = Network.newNetwork();

GenericContainer<?> serviceA =
    new GenericContainer<>("example/service-a:1.0")
        .withNetwork(network)
        .withNetworkAliases("service-a");

GenericContainer<?> serviceB =
    new GenericContainer<>("example/service-b:1.0")
        .withNetwork(network)
        .withNetworkAliases("service-b");
~~~

Manage Network and container lifecycles cleanly via try-with-resources or container rules. Never hardcode container IPs because Docker networks assign dynamic addresses across runs.

## 34. Testcontainers Reuse and Suite Performance

Spinning containers per test method gets slow quickly. Strategies:

- Static container per class.
- Shared suite-level containers with explicit lifecycle management.
- Runner image caching.
- Omitting containers in tests that do not need them.
- Parallelizing independent tests within resource limits.
- Fast yet safe database/schema resets.
- Splitting heavy migration/performance tests from per-commit loops onto scheduled/release pipelines.

Testcontainers offers reusable containers under certain configurations requiring explicit opt-in and caveats. Reuse can retain dirty state across runs, breaking isolation if resets miss something. Keep reuse disabled by default in CI; favor reproducible lifecycles.

## 35. Debugging Failing Integration Tests

When tests fail, collect:

- Full JUnit test reports and stack traces.
- Container startup logs and exit codes.
- Image names/versions/digests.
- Hosts and mapped ports (redact secrets).
- Resolved Spring property sources safely.
- Database logs, migration history, and failing queries.
- Broker topics/partitions/consumer groups/lag if relevant.
- Thread dumps on hangs or timeouts.
- CI runner resource pressure and Docker daemon status.

Common errors:

| Error | Possible Cause | Investigation Direction |
|---|---|---|
| Could not find a valid Docker environment | Docker daemon/runtime unavailable | Check Docker Desktop/CI socket |
| Connection refused | Container not ready or stopped early | Wait strategy, Spring context cache |
| Port already allocated | Hardcoded port or misconfigured mapping | Use mapped ports |
| Migration failed | Engine SQL/schema/extension differences | Inspect Flyway/Liquibase logs |
| Passes alone, fails in suite | Shared state/lifecycle/order dependency | Repeat runs, parallel runs, check cleanup |
| Consumer timeout | Topic/ACL/serialization/async wait | Inspect broker and consumer logs |
| Random constraint violation | Colliding test data or parallel runs | Unique IDs, schema isolation |
| Context loads with wrong URL | Property precedence/cache | Dynamic properties/service connections |
| CI unusually slow | Image pulls/resource contention | Image cache, parallelism, runner sizing |

Never mask flaky tests by cranking up timeouts or adding blanket auto-retries. Find the root nondeterminism first.

## 36. Test Reports and Diagnostics on CI Failures

Gradle generates JUnit XML and HTML reports under build/test-results and build/reports. CI should archive these reports alongside container logs on failure.

Target a single test:

~~~bash
./gradlew test --tests '*OrderDatabaseIntegrationTest'
~~~

Or filter by tags/tasks per build setup. Avoid running the entire suite for every tiny edit, yet run all repository-required checks before merging.

### 36.1. Do Not Hide Test Failures

- Never set `ignoreFailures` on acceptance pipelines.
- Never catch `Throwable` and only log without failing the test.
- Never turn missing Docker into skipped tests in mandatory CI.
- Never leave `@Disabled` tests without an issue/owner.
- Never auto-retry all flaky tests just to force a green build.
- Keep diagnostic logs thorough while stripping credentials and sensitive data.

## 37. Source Organization and Naming

Illustrative layout:

~~~text
src/
  main/
    java/...
    resources/
      db/migration/
  test/
    java/...
      unit/
      slice/
      integration/
      component/
    resources/
      application-test.yml
      fixtures/
        events/
        json/
~~~

Projects can separate a custom `integrationTest` source set to run independently from unit tests. If using a custom Gradle source set, configure classpaths, tasks, JUnit Platform, and dependency configurations completely.

Class names can use an `IT` suffix if builds split test tasks. If everything runs in the default test task, naming conventions can be flexible as long as tests are easy to locate, run, and categorize.

## 38. An Integration Testing Strategy for Order Service

Suppose Order Service uses Spring Boot, PostgreSQL, Kafka, and an external Payment API.

| Test Group | Dependencies | What It Verifies |
|---|---|---|
| OrderRepositoryIT | PostgreSQL container | CRUD, queries, constraints, locking |
| OrderMigrationIT | Clean/seeded PostgreSQL container | Flyway migrations, backfills, compatibility |
| OrderApiIT | Spring context + PostgreSQL | Validation, serialization, statuses, persistence |
| OrderOutboxIT | PostgreSQL + Kafka | Outbox commits, publishing, duplicate handling |
| OrderConsumerIT | Kafka + PostgreSQL | Deserialization, idempotency, ordering |
| PaymentAdapterIT | HTTP mock/sandbox | Timeouts, retries, idempotency, error mapping |
| OrderComponentIT | DB + broker + provider stub | End-to-end Order flow within service boundary |
| CheckoutE2E | Multiple services | Critical user journeys |

Not every test needs every dependency combination. Focus on high-risk boundaries and critical invariants.

## 39. Example Spring Boot Test Profile Configuration

An `application-test.yml` file can hold non-sensitive defaults:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
  kafka:
    consumer:
      auto-offset-reset: earliest

logging:
  level:
    org.testcontainers: INFO
~~~

JDBC URLs, usernames/passwords, and broker addresses should be injected dynamically by Testcontainers. Never put production hosts/ports or real secrets in test profiles. If tests disable scheduled jobs or external integrations, configure that explicitly in the test profile and make sure it does not invalidate the behavior under test.

### 39.1. Avoid ddl-auto=create-drop Masking Migrations

If production uses Flyway/Liquibase, integration tests should execute real migrations and validate schemas accordingly. Letting Hibernate auto-generate schemas hides broken migrations, missing indexes, and bad constraints. `create-drop` has narrow specialized uses, yet never proves production migrations work.

## 40. Testing Spring Context and Auto-Configuration

An integration test can verify the bean graph wires up against real dependencies:

~~~java
@SpringBootTest
@Testcontainers
class ApplicationContextIntegrationTest {

    @Autowired
    ApplicationContext context;

    @Test
    void loadsRequiredBeans() {
        assertNotNull(context.getBean(OrderService.class));
        assertNotNull(context.getBean(OrderRepository.class));
    }
}
~~~

Context load tests catch missing beans, broken profiles, and config conflicts. Still, context loading alone is not enough—test real behavior through databases/brokers/APIs.

### 40.1. Overly Broad Context Tests

`@SpringBootTest` can boot many beans and dependencies, slowing runs. Use `@DataJpaTest`, `@WebMvcTest`, or narrower slice configs when targeting a single layer. Use full `SpringBootTest` intentionally when full wiring is under test.

## 41. Testcontainers and Application Versions

Passing on a PostgreSQL 16 image does not guarantee full compatibility with production PostgreSQL 15. Pin images close to production or test a version matrix when supporting multiple versions.

Also track:

- Java runtime/version.
- Spring Boot and Hibernate versions.
- Database engine/extensions.
- Kafka broker and client versions.
- Serializers/schema registries.
- Runner OS/architecture.
- Timezone/locale and clock behavior.

You do not always need to test every permutation. Build a test matrix driven by supported compatibility and change risk.

## 42. Testing Migrations with Historical Data

A migration may run instantly on an empty DB yet fail against legacy data or edge-case values.

Migration test suites should include fixtures for:

- Records with nullable fields.
- Historical duplicates.
- Min/max boundary values.
- Encoding/timezone edge cases where relevant.
- Broken foreign keys/dangling references.
- Large tables requiring batched backfills.
- In-flight or retrying intermediate states.

If a migration needs a long backfill, avoid running full production volumes on every PR. Combine logic tests, representative-data tests, and dedicated performance rehearsals to catch risks before touching production.

## 43. Testing Repeatability and Independence

A healthy test must run reliably:

- In isolation.
- Inside the full suite.
- Repeatedly back-to-back.
- In different execution orders.
- In parallel within supported bounds.
- On developer laptops and in CI.
- Against fresh data, independent of stale state.

Run a test repeatedly to uncover flakiness:

~~~bash
./gradlew test --tests '*OrderConsumerIT'
~~~

Repetitive stress runs belong in CI or dedicated scripts rather than baking retry loops inside tests. On intermittent failures, log seeds, event IDs, container logs, and timestamps to reproduce.

## 44. Common Mistakes When Using Testcontainers

**Using H2 instead of PostgreSQL and trusting production SQL.** Engines differ in semantics. Use production-family containers for critical DB tests.

**Using latest images.** Behavior shifts silently when tags move. Pin versions/digests per policy.

**Hardcoding ports.** Parallel CI or local processes occupy fixed ports. Use mapped ports from containers.

**Using fixed sleeps for async consumers.** Makes tests slow and flaky. Poll conditions with bounded timeouts.

**Sharing a database with fixed IDs.** Tests collide on data. Use unique IDs or isolated schemas.

**Relying on @Transactional expecting all side effects to roll back.** Other threads, brokers, and providers sit outside the test transaction. Clean up and deduplicate explicitly.

**Stopping containers too early while Spring caches contexts.** Subsequent tests fail with connection refused. Align container and context lifecycles.

**Testing only container startup.** An open port does not prove valid behavior. Exercise real clients.

**Skipping migrations.** Auto-generated schemas mask release failures. Run production-like migrations.

**Mocking every dependency.** Misses serialization, SQL, and protocol mismatches. Use Testcontainers at high-risk boundaries.

**Spinning containers for every unit test.** Slows suites and complicates debugging. Keep unit tests lightweight and target integration tests by risk.

**Inflating timeouts endlessly to hide flaky tests.** Masks race conditions or stalled dependencies. Investigate readiness, isolation, and async logic.

**Skipping log collection on CI failures.** Makes separating code, Docker, network, and image errors hard. Archive reports and container logs safely.

**Reusing containers with leftover state.** Tests leak dependencies on prior runs. Reset state or use clean lifecycles.

**Skipping duplicate/replay tests.** Production delivers messages twice. Verify idempotency and side effects.

**Using real test credentials.** Risks leaking secrets in logs/artifacts. Use synthetic, least-privilege test credentials.

## 45. Process for Writing a New Integration Test

A pragmatic workflow:

1. Explicitly name the boundary under test: repository, HTTP, broker, or component.
2. Select only required real dependencies; avoid launching unnecessary containers.
3. Choose production-compatible images/versions.
4. Define container lifecycles and wait strategies.
5. Wire Spring using service connections or dynamic properties.
6. Set up isolated test data and cleanup.
7. Trigger behavior through the public boundary under test.
8. Assert both responses and critical side effects.
9. For async flows, poll conditions with bounded timeouts.
10. Collect diagnostics on failure and run both standalone and full-suite.
11. Assign to the right CI task/tag.
12. Document which invariant or regression the test guards.

Never write a sprawling catch-all test just to claim "everything works." Narrowly scoped tests yield far clearer failure diagnostics.

## 46. Complete Example Following the Order Flow

A component integration test can follow this structure:

~~~text
Arrange:
  - PostgreSQL container ready
  - Kafka container ready
  - Spring ApplicationContext configured
  - Generate unique customer/order inputs

Act:
  - Call OrderService.createOrder(command)
  - Outbox publisher emits OrderCreated

Assert:
  - Order row exists with expected status
  - Outbox event has eventId/aggregateId
  - Kafka receives schema-valid event
  - Consumer produces downstream state
  - Resending the same eventId triggers no second side effect

Cleanup:
  - Data stays isolated by namespace
  - Containers stop per lifecycle
  - Test messages do not leak into other tests
~~~

Parts can split across focused tests for sharper diagnostics. Overall component tests only need to prove the critical integration path without duplicating every repository assertion.

## 47. Pre-Merge Checklist

- [ ] Test verifies a clear behavior/contract.
- [ ] Dependencies match the boundary under test.
- [ ] Images/versions are pinned per policy.
- [ ] No hardcoded ports or production credentials.
- [ ] Container readiness is properly verified.
- [ ] Spring properties come dynamically from containers.
- [ ] Real migrations execute when database schemas are involved.
- [ ] Test data is order-independent and isolated from other tests.
- [ ] Transactions/async/external side effects are handled accurately.
- [ ] No fixed `Thread.sleep` waits for consumers.
- [ ] Duplicate/retry/error paths are tested where risky.
- [ ] Tests pass standalone and within the full suite.
- [ ] Parallelism causes no state collisions.
- [ ] CI has a Docker-compatible runtime.
- [ ] CI never silently skips mandatory integration tests.
- [ ] Test reports and container logs are captured on failure.
- [ ] Output contains no secrets or personal data.
- [ ] Tests are not overly broad or launching unnecessary containers.

## 48. Practical Exercises

### Exercise A — Repository with PostgreSQL

Build an OrderRepository using Spring Data JPA. Write integration tests with a PostgreSQL container to save, load, update status, and verify unique constraints. Run migrations instead of creating schemas manually.

### Exercise B — Dynamic Properties

Write a SpringBootTest using a PostgreSQL container. Wire URL, username, and password with DynamicPropertySource. Then migrate to ServiceConnection if your Spring Boot version supports it and compare clarity.

### Exercise C — Migration from an Older Version

Create schema version N, seed legacy data, and run Flyway up to N+1. Verify data, constraints, and new application reads. Simulate duplicate/null edge cases in historical data.

### Exercise D — Kafka Producer/Consumer

Launch a Kafka container, emit an OrderCreated event, and confirm the consumer updates state. Send the same eventId twice and prove the business effect occurs only once.

### Exercise E — Outbox Atomicity

Create a transaction persisting Order and Outbox. Test pre-commit rollback, post-publish publisher crashes, and consumer redeliveries. Verify committed events are never lost and side effects never duplicate.

### Exercise F — HTTP API

Use MockMvc or RANDOM_PORT to call POST /orders. Verify status codes, response schemas, database state, and validation errors. Explain when a real HTTP server is required.

### Exercise G — Async Polling

Write a test waiting for an order to transition from CREATED to CONFIRMED using Awaitility instead of sleep. Configure timeouts, poll intervals, and failure diagnostics pointing to consumer lag or processing errors.

### Exercise H — Concurrency

Have two requests concurrently reserve the last unit of inventory. Use a PostgreSQL container and synchronization primitives to force overlap. Assert zero oversell and valid transaction outcomes.

### Exercise I — Lifecycle and Spring Context

Create two test classes sharing a Spring context yet differing in container lifecycles. Reproduce the connection refused bug, then fix it with a shared lifecycle or separated contexts.

### Exercise J — CI Integration Tests

Configure a pipeline with a Docker-compatible runner, run unit tests before integration tests, and archive JUnit reports plus container logs on failure. Prove CI fails clearly when Docker is unavailable instead of skipping mandatory tests.

### Exercise K — Provider Timeout

Use an HTTP mock container to simulate a provider processing a request while the response times out. Test stable idempotency keys, status lookups, and reconciliation without blindly creating new payment attempts.

### Exercise L — Parallel Execution

Enable parallel execution for a group of integration tests. Use unique IDs/topic names, verify cleanup, and run repeatedly to expose flakiness. Bound concurrency to CI resources.

## 49. Conclusion

JUnit 5 organizes tests and assertions; Testcontainers provides real ephemeral dependencies; Spring Boot wires components under controlled test configurations. Together they catch bugs mocks and in-memory databases hide: cross-engine SQL/migration differences, transaction boundaries, serialization issues, broker protocols, Spring wiring, and retry/duplicate behaviors.

An integration test delivers real value when it checks **a meaningful boundary and observable behavior** with isolated data, explicit lifecycles, and repeatable results across developer laptops and CI. Avoid turning every test into a heavy end-to-end suite. Keep unit tests fast, apply Testcontainers where real dependency fidelity matters, and reserve component/E2E tests for high-risk journeys.

When tests center on contracts and business invariants, teams evolve services confidently: migrations are vetted pre-release, message replays never double side effects, transactions are proven on real databases, and environment issues separate cleanly from application bugs. That is how integration testing becomes a sustainable part of the Spring development lifecycle.