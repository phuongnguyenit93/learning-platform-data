# Integration Testing with Real Databases and Brokers in Microservices

Microservices typically store state in databases and exchange events through message brokers. Unit tests can confirm a function processes mocked data correctly, yet fail to prove SQL runs on the real database engine, transactions commit as expected, messages traverse exchanges/topics, or consumers process asynchronous events after the service returns an HTTP response.

**Integration testing with real databases and brokers** runs the application—or part of it—against test infrastructure using **the same engines, protocols, and critical behaviors** as production. For example: PostgreSQL in a real container, real RabbitMQ, or a real Kafka broker; the application connects with real drivers/clients and executes migrations, queries, publishing, consuming, acknowledgements, and retries per chosen configuration.

The goal is to catch bugs at the **boundary between code and infrastructure** before deployment: SQL dialects, schema migrations, transaction boundaries, locking, serialization, routing, consumer concurrency, duplicate delivery, and error handling. The goal is not to prove every property of the entire production environment using a single test container.

## 1. Distinguishing Unit, Integration, and End-to-End Tests

| Test Level | Components Executed | What Must Be Proven | Limitations |
| --- | --- | --- | --- |
| Unit test | A single class/function and mocked dependencies | Business logic, algorithms, validation | Does not verify real drivers, SQL, brokers, or config |
| Database integration test | Real repository, transactions, migrations, and DB engine | SQL, mappings, constraints, isolation, migrations | Does not verify message brokers or full distributed flows |
| Broker integration test | Real producer/consumer, serializers, and broker | Publish, routing, delivery, acknowledgement, retries | Does not independently verify all downstreams or external providers |
| DB + broker integration test | Real service, database, and broker in an isolated environment | Interaction among persistence, event emission, and async handling | Not equivalent to multi-region production or the entire system |
| Contract test | API/event contracts between producer and consumer | Schemas and version compatibility | Does not guarantee all components operate together |
| End-to-end test | Multiple services and real user paths | End-to-end cross-system behavior | Expensive, hard to isolate faults, potentially unstable |

A healthy system usually has many fast unit tests, enough integration tests to cover risky boundaries, contract tests when teams release independently, and a small set of end-to-end tests for critical journeys.

**What does "real" mean here?** PostgreSQL running in Testcontainers is still real PostgreSQL, handling SQL, indexes, constraints, transactions, and locks according to that engine. A RabbitMQ container is still a real AMQP broker. However, a single container does not fully replicate a managed database with replicas, failover, network policies, or a multi-node broker cluster. Those traits require additional infrastructure tests or appropriate staging environments.

## 2. Why Can H2 or Mock Brokers Miss Bugs?

Suppose Order Service writes an order to PostgreSQL and emits OrderCreated to RabbitMQ:

~~~text
HTTP POST /orders
       |
       v
  Order Service
       |
       +---- BEGIN TRANSACTION
       |       INSERT orders
       |       INSERT outbox_events
       |     COMMIT
       |
       +---- Outbox publisher ----> RabbitMQ exchange
                                        |
                                        v
                                  Notification consumer
                                        |
                                        v
                                  INSERT notification_jobs
~~~

A unit test mocking the repository might assume INSERT succeeds; in production, it may fail due to unique constraints, JSONB, UUID types, foreign keys, or locks. A mock publisher might return success; in reality, RabbitMQ may lack the exchange, have a wrong binding key, lack publish permissions, or the consumer may fail to deserialize the payload.

Issues commonly missed by fake infrastructure:

- **SQL dialect:** PostgreSQL has JSONB, UUID types, upsert syntax, indexes, and isolation differing from H2.
- **Schema:** column names, NOT NULL, UNIQUE, foreign keys, migrations, and default values only become clear on the real engine.
- **Transactions:** rollback/commit, visibility, lock contention, and deadlocks depend on the DB engine, driver, and config.
- **Connection pools:** wrong URLs, credentials, timeouts, or pool sizes go unseen when merely mocking repositories.
- **Message routing:** exchanges/topics, routing keys, queue bindings, partitions, and subscription groups are real broker mechanics.
- **Serialization:** producer and consumer may disagree on JSON schemas, enums, timestamps, content types, headers, or versions.
- **Delivery:** messages can be redelivered; acknowledgements and retries can create duplicate records if consumers are not idempotent.
- **Async timing:** consumers may run after the original request returns; asserting immediately often produces flaky tests.

Therefore, each high-risk integration point needs at least one test traversing the real driver, protocol, and corresponding infrastructure.

## 3. Defining Test Objectives Before Starting Containers

Avoid spinning up the entire microservices system just to test one repository. Pick the smallest boundary that still crosses the real components needing proof.

Example for Order Service:

| What to Verify | Must-Run Real Infrastructure | Replaceable with Test Doubles |
| --- | --- | --- |
| Migrations create tables and indexes properly | PostgreSQL | External email gateway |
| Transaction rollback on failed order save | PostgreSQL | Payment system outside test scope |
| Publish event with right routing key/schema | Real RabbitMQ + producer | External email-receiving service |
| Consumer handles message and stores projection | Real RabbitMQ + PostgreSQL + consumer | Third-party API called by consumer |
| Idempotency when same event delivered twice | RabbitMQ + PostgreSQL | Controllable clock or randomness source |
| Recovery after broker restart | Real broker with controlled failure scenario | Unrelated services |

**Do not mock the exact thing under test.** If the goal is verifying PostgreSQL interaction, use real PostgreSQL and the real repository/JDBC. If the goal is RabbitMQ message handling, use real publisher/listener/broker. You may mock an external SMS or payment provider if it sits outside the target boundary.

## 4. Test Environments: Isolated and Reproducible Containers

**Testcontainers** is a popular choice for Java integration tests. The library starts Docker containers from tests, provides real host/port/credentials, and stops containers per the appropriate lifecycle.

An ideal environment has these properties:

1. **Reproducible:** explicit image versions, migrations matching application version, no reliance on manually installed laptop databases.
2. **Isolated:** each test or suite owns appropriate data, queues, topics, consumer groups; never shares production state.
3. **Self-starting:** tests wait for readiness without requiring runners to open terminals and launch systems beforehand.
4. **Clear permissions:** test-dedicated credentials, no production secrets, no access to production brokers.
5. **CI-friendly:** runners have container execution capability, image pulling, disk space, and reasonable runtimes.
6. **Order-independent:** running tests individually or reordering them does not alter outcomes.
7. **Investigatable:** on failure, captures exceptions, selective container logs, migration status, and non-sensitive connection info.

Never assume manually pre-started Docker containers on a developer machine as a prerequisite for the entire suite; that makes CI and other machines hard to reproduce.

### 4.1. Illustrative Gradle Dependencies

A Spring Boot project using Gradle Groovy can declare these test dependencies. Testcontainers and image versions must be pinned or managed via a BOM compatible with your project's Spring Boot/Java version; examples do not dictate versions for your repository.

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
    testImplementation 'org.testcontainers:rabbitmq'
    testImplementation 'org.awaitility:awaitility'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

If the project does not use JPA, replace the starter with JDBC or R2DBC matching the real technology. If using Kafka, swap the RabbitMQ module for the corresponding Kafka module; do not pull both brokers into a test when the system uses only one.

Besides dependencies, test runtime needs Docker or a compatible container runtime. In CI, use image caches or controlled registry mirrors to avoid random failures from public internet download speeds.

## 5. Configuring Spring Boot to Connect to Real PostgreSQL and RabbitMQ

The snippet below illustrates a Spring Boot test using **PostgreSQLContainer** and **RabbitMQContainer**. Container class names and image names may vary across Testcontainers major versions; align examples with your project's pinned libraries.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest
class InfrastructureIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer("rabbitmq:4-management");

    @DynamicPropertySource
    static void databaseAndBroker(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);

        props.add("spring.rabbitmq.host", rabbit::getHost);
        props.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        props.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        props.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void migrationCreatedOrdersTable() {
        Integer count = jdbc.queryForObject(
            "select count(*) from orders",
            Integer.class
        );
        assertThat(count).isNotNull();
    }
}
~~~

**Technical meaning:**

- Testcontainers supplies a real database engine and broker; Spring Boot boots the real application context and beans.
- DynamicPropertySource injects runtime-assigned endpoints/credentials into the right Spring Boot properties; never hardcode host ports 5432/5672.
- The snippet assumes the application has migrations creating the orders table. Without migrations, this test must fail; do not silently enable Hibernate ddl-auto=create to mask migration bugs under test.
- Both containers are shared across the test class. Test methods still need a data-isolation strategy because class-level containers do not auto-reset state between methods.
- PostgreSQL and RabbitMQ image tags are illustrative; pin per update policies and target production versions. Especially across major-version upgrades, verify compatible container/module APIs.

### 5.1. Migration Configuration

With Flyway or Liquibase, let integration tests run **the application's actual migration suite** against a clean database. Once the app starts, tests verify tables, constraints, indexes, and necessary seed data.

Example test configuration:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
~~~

Crucially, avoid letting the ORM auto-generate schemas that make tests "green" while migrations forgot a column or defined wrong constraints. For projects using Liquibase, configure equivalently for that engine; do not run both tools simultaneously unless explicitly designed.

### 5.2. Testing SQL and Constraints

A repository test should verify things mocks cannot reproduce:

- Insert/read/update with UUID, numeric, timestamp, JSONB types, and proper nullability.
- Unique constraints blocking two entities with duplicate business keys.
- Foreign keys and cascades/deletes per data contract.
- Transaction rollbacks: mid-group errors leave no partial orders behind.
- Locking rules when two transactions concurrently update inventory or order status.
- Exact mappings from enums/strings, timezones, and decimal numbers.

Database-layer constraint check example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void duplicateBusinessReferenceIsRejected() {
    String ref = "test-" + UUID.randomUUID();

    jdbc.update(
        "insert into orders (id, business_ref, status) values (?, ?, ?)",
        UUID.randomUUID(), ref, "NEW"
    );

    assertThatThrownBy(() -> jdbc.update(
        "insert into orders (id, business_ref, status) values (?, ?, ?)",
        UUID.randomUUID(), ref, "NEW"
    )).isInstanceOf(DataIntegrityViolationException.class);
}
~~~

This snippet assumes the orders table has id, business_ref, status columns and a UNIQUE constraint on business_ref. In real projects, use valid schemas and data from migrations. The focus is not column names, but **real PostgreSQL constraints rejecting duplicate data**.

## 6. Testing Real Brokers: Publish, Routing, Consume, and Ack

A broker test must verify the path through mechanisms implemented by the broker, not just check that a publish method was called.

### With RabbitMQ

- **Exchanges** receive published messages; exchange type and routing key determine forwarding.
- **Queues and bindings** determine which consumers can receive messages.
- **Message serialization** governs JSON/headers/content types consumers can read.
- **Acknowledgements** report messages processed per policy.
- **Retries, dead-letter exchanges/queues, TTL** depend on producer, consumer, and broker settings.
- **Publisher confirms/returns** can help confirm broker receipt/routing status within scope, yet do not prove consumers completed side effects.

### With Kafka

- **Topics/partitions** define storage and ordering within a partition.
- **Producer acknowledgements** reflect confirmation guarantees per acks, replica, and broker settings.
- **Consumer group/offset commits** determine read position and replayability.
- **Serializers/Schema Registry** affect schema compatibility and decodability.
- **Retries/DLQ** may be managed by applications/frameworks and must be tested in a real environment.

The two brokers have different semantics. RabbitMQ acks and Kafka offset commits are not identical mechanisms; never design generic tests assuming complete equivalence.

## 7. Testing Asynchronous Behavior Without Fixed Sleeps

Consumers run on different threads or processes. Publishing a message and asserting immediately often fails because the consumer has not finished processing yet. A sound waiting approach is to **poll until the final state appears or a deadline expires**, for example using Awaitility.

Suppose the system has a real listener receiving OrderCreated from RabbitMQ and writing a row to notification_jobs. With both real broker and database running, you can test end-to-end at consumer scope by publishing to the real exchange:

~~~java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.jdbc.core.JdbcTemplate;

class OrderCreatedConsumerIntegrationTest {
    @Autowired
    RabbitTemplate rabbit;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void consumesOrderCreatedAndPersistsNotificationJob() {
        UUID eventId = UUID.randomUUID();
        String payload = """
            {"eventId":"%s","orderId":"order-demo","type":"OrderCreated"}
            """.formatted(eventId);

        rabbit.convertAndSend(
            "orders.events",
            "order.created",
            payload
        );

        await()
            .atMost(Duration.ofSeconds(15))
            .pollInterval(Duration.ofMillis(100))
            .untilAsserted(() -> {
                Integer count = jdbc.queryForObject(
                    "select count(*) from notification_jobs where event_id = ?",
                    Integer.class,
                    eventId
                );
                assertThat(count).isEqualTo(1);
            });
    }
}
~~~

This illustrates **the test body**: the test class must inherit or reuse the container/Spring context configuration shown in section 5. The application must also have matching exchanges, bindings, listeners, message schemas, and the notification_jobs table; names here are illustrative placeholders for your module's real names.

Why is Awaitility better than Thread.sleep(5000)?

- If processing finishes in 100 ms, the test can complete early.
- If the system truly fails, it waits until an explicit deadline then raises an assertion failure.
- Poll interval and timeout are declared centrally and easy to tune.
- Does not rely on fixed timing assumptions across developer machines or slow CI runners.

**Do not extend timeouts indefinitely just to make tests "green."** Timeouts must be grounded in system behavior and CI characteristics. On deadline expiry, container logs, queue status, consumers, and database state must provide enough diagnostic detail.

## 8. Why Must State Be Tested After Commit?

A very common bug: a service writes to the database inside a transaction then publishes an event **before transaction commit**. The consumer receives the event immediately, queries the DB, and does not yet see the data; or the DB rolls back after the broker received the event, creating an event describing a non-existent order.

~~~text
Unsafe scenario:

BEGIN
  INSERT orders
  PUBLISH OrderCreated  ---> consumer may run immediately
ROLLBACK / COMMIT failure
  => broker has event, DB has not saved order
~~~

Reversing the order to "commit DB first, then publish" does not automatically achieve atomicity either:

~~~text
COMMIT orders succeeds
Process crashes before publish
  => DB has order, broker lacks event
~~~

That is the **dual-write problem**: databases and brokers are two independent systems, and a typical database transaction does not span the broker.

### Transactional Outbox

A common solution writes business data and an outbox event **in the same database transaction**, then a separate publisher reads the outbox and sends to the broker.

~~~text
BEGIN
  INSERT orders
  INSERT outbox_events(event_id, type, payload, status=PENDING)
COMMIT
          |
          v
Outbox publisher reads unsent events
          |
          v
Publish to RabbitMQ/Kafka
          |
          v
Record publish status per policy
          |
          v
Consumer processes event, enforcing idempotency
~~~

Integration tests should check:

1. Successful transaction: both orders and outbox_events exist.
2. Failed transaction: neither record commits in isolation.
3. Publisher reads outbox and sends real messages to the broker.
4. Publisher or process fails after broker receipt yet before marking sent: event can be resent.
5. Consumer receives duplicate messages yet creates the business side effect only once.

Outbox **does not automatically deliver system-wide exactly-once delivery**. It prevents losing emission intent after commit, yet duplicates can still occur. Consumer idempotency is a mandatory part of the design.

## 9. At-Least-Once Delivery, Idempotency, and Duplicate Events

In most real messaging systems, consumers must tolerate **at-least-once** delivery or replays due to retries/rebalances/restarts. A message that finished processing before ack/offset commit failed can be redelivered.

An idempotent design commonly uses a durable event_id or idempotency key:

~~~sql
create table processed_events (
    consumer_name varchar(100) not null,
    event_id uuid not null,
    processed_at timestamptz not null default now(),
    primary key (consumer_name, event_id)
);
~~~

Within the same database transaction applying side effects, the consumer attempts to insert into processed_events; if the primary/unique key already exists, skip duplicate processing per defined policy. However, **bind duplicate detection and side effects in the same transaction** whenever possible. Running a SELECT "not present" followed by an INSERT in two separate steps without a constraint still leaves a race condition.

Example scenario to test:

~~~text
Given OrderCreated(eventId=E1) published twice.
When consumer receives both, even concurrently.
Then notification_jobs has only one business record for E1.
And no duplicate email/charge side effect occurs.
~~~

If the side effect hits an external API like SMS or payment, a database transaction cannot automatically roll back an already-sent email. Use an idempotency key with the third party if supported, or a dedicated state machine and reconciliation mechanism. Never assert "sent once" merely by counting rows in processed_events if the external API was actually called twice.

## 10. Transaction Boundaries and the `@Transactional` Test Trap

Spring tests can run methods inside a test transaction and roll back after completion. This is helpful for synchronous repository tests, yet easily causes confusion in asynchronous flows.

For example, a test annotated with `@Transactional` inserts an order without committing, then publishes a message. The consumer on another connection cannot see the uncommitted order. The test fails not because the broker is broken, but because **the test's transaction hid the data needing observation**.

Principles:

- Use `@Transactional` rollback for synchronous repository checks when suitable.
- For publish/consume tests across separate threads or processes, **prefer creating committed data** before emitting events.
- When controlling transactions in tests, use TransactionTemplate, TestTransaction, or call real endpoints/services guaranteeing commit depending on architecture.
- For error and rollback tests, verify database state **after** the transaction ends.
- Do not assert inside the same persistence context and conclude the real database committed; re-read on an independent transaction/connection to prove visibility.

A test checking "once an order is committed, the consumer can read it" differs in purpose from "repository save calls the entity manager properly." Choose transaction boundaries accordingly.

## 11. Testing Migrations and Schema Compatibility

Microservices can deploy independently. When a new version changes database or message structures, integration tests must cover both current schemas and transition paths.

### 11.1. Clean-Database Migrations

Start with a fresh PostgreSQL container and run all module migrations from the first version. Verify:

- No SQL syntax errors on the target engine.
- Tables/indexes/constraints exist exactly as the application requires.
- Hibernate/JDBC mappings match the post-migration schema.
- Required seed/reference data exists without duplicate insertions.
- Data migrations are idempotent or have explicit conditions.

If production has long-lived databases across multiple prior versions, clean-database tests **are not enough**. Test upgrade paths from supported schema/snapshot versions containing existing data, respecting test data security policies.

### 11.2. Event Schema Changes

A new producer may add optional fields; older consumers must ignore unknown fields if the contract allows. Conversely, renaming required fields or changing enums can crash consumers.

Test representative payloads:

- New producer → current consumer.
- Old producer → new consumer during rollout windows.
- Optional field missing, new field present.
- Required field missing/wrong type.
- Events replayed hours/days later from DLQs or broker logs.

Contract tests verify schema compatibility, while broker integration tests confirm serializers, content types, headers, routing, and consumer configs all work together for real.

## 12. Isolating Data, Queues, and Consumers Between Tests

Testcontainers creates real environments, yet **does not automatically isolate every test method**. If multiple tests share a database or queue, they can interfere with one another.

Options:

### 12.1. Database

- Use separate databases/schemas/containers per test class when strong isolation is needed.
- Use `@Transactional` rollback for appropriate synchronous repository tests.
- Clean up data via controlled SQL between tests; respect foreign-key order and running background workers.
- Generate unique IDs/business keys with UUIDs, avoiding hardcoding the same order ID across tests.
- For async tests, wait for consumers to finish before cleaning up; premature cleanup lets consumers write data afterward.
- Never reuse production or shared staging databases for destructive cleanup tests.

### 12.2. RabbitMQ

- Create dedicated queues/exchanges/routing keys per test group or use valid test namespaces.
- If tests share a queue, consumers can "steal" another test's messages; avoid contention.
- Clean queues only after ensuring no active consumers remain; note purging can delete messages belonging to parallel tests.
- Test retry/DLQ policies using dedicated observation queues; do not assume failed messages go straight back to the original queue.
- Broker side effects may not roll back when a test transaction ends.

### 12.3. Kafka

- Use dedicated test topics and consumer groups when appropriate.
- Read from the right offset and ensure consumers are ready; subscribing after publishing depends on auto-offset-reset and group state.
- Use consistent event keys when testing per-partition ordering.
- When running tests in parallel, avoid sharing groups/topics/offsets that cause tests to compete unexpectedly for messages.
- Cleaning up topics and consumer group state must weigh broker API costs and limits.

**Test isolation is part of correctness.** A test passing alone yet failing when running the whole suite usually signals shared state, race conditions, or ordering dependencies.

## 13. Testing Consumer Failures and Retry Policies

Do not test only happy paths. A real consumer can face invalid data, unavailable DBs, transient errors, permanent errors, or slow processing.

| Fault | Behavior to Define | What to Assert |
| --- | --- | --- |
| Bad JSON payload or unsupported schema | Reject or move to DLQ per policy | No silent event loss, no infinite retry |
| Transient DB timeout | Bounded retry/backoff | No duplicate side effects |
| Already-processed event | Idempotent skip or safe ack | No new business records added |
| Consumer crashes before ack | Broker may redeliver | Final outcome remains right |
| Publish to wrong exchange/topic | Report error or unroutable per broker config | Operational signal emitted, no false success |
| Rapid queue growth | Backpressure and concurrency limits | Does not exhaust all threads/connections |
| Unrecoverable business error | Do not retry forever | Move to DLQ or error state |
| Old event after schema upgrade | Compatible or controlled rejection | No crash loop or data loss |

An integration test asserting only "publish succeeded" does not prove the message was processed successfully. Include at least one test verifying the consumer's **final state** via committed data or observable outputs.

### 13.1. Dead-Letter Queues

If the system defines a DLQ, intentionally send a failing message, await its appearance in the DLQ, and verify appropriate reason metadata. Do not let tests wait through production-length retry cycles; use shortened test retry policies while keeping identical handling flow and semantic boundaries.

One poison message must not block all subsequent valid messages indefinitely, unless that is a deliberate policy for ordering and safety.

### 13.2. Broker Unavailable and Network Failures

Test how a service behaves when the broker is unavailable by stopping connectivity or injecting controlled network faults. Check:

- Are producer timeouts/confirm failures propagated to the right state?
- Does the outbox retain unsent events to retry after broker recovery?
- Do retries use backoff and bounds without growing requests unboundedly?
- Once the broker returns, are events published/consumed and final outcomes right?
- Does telemetry show publish failures, outbox backlogs, or consumer lag?

Isolate failure tests so they do not disrupt other tests sharing a container; stopping a shared broker during parallel runs causes nondeterministic results.

## 14. Testing Consistency and Latency in Microservices

Most broker-based communication is **eventual consistency**: one service commits data, and another updates its read model or state afterward. Tests must define exact completion milestones instead of baseless synchronous assertions.

Example:

~~~text
POST /orders -> 201 Created
  Order DB has order in CREATED status
  Outbox has OrderCreated
  Publisher sends to broker
  Inventory consumer updates reservation
  Notification consumer creates notification job
  Query API eventually sees READY status
~~~

A test should define the **final condition** and **deadline**:

- Upon order creation success, the orders record must commit immediately per contract.
- The outbox event must exist in the same transaction.
- Within an appropriate window, expected consumers produce results without duplication.
- If the final state is not reached before timeout, the test fails with sufficient diagnostics.
- Do not treat eventual consistency as an excuse to allow indefinite ambiguous states.

If the system uses sagas or multi-step workflows, tests must cover state transitions and compensations. For instance, payment failure after reserving stock must yield consistent state reversal; do not test merely that a message was published.

## 15. Concurrency, Locks, and Race Conditions on Real Databases

Microservices process many requests in parallel. Sequential fake repositories rarely expose race conditions that real PostgreSQL reveals.

A concurrent ordering test can launch two tasks competing for one unit of stock:

~~~text
Stock(item A) = 1

Request 1: reserve(A, quantity=1) ----+
                                      +---- run concurrently
Request 2: reserve(A, quantity=1) ----+

Expectations:
- Only one reservation succeeds.
- Stock never goes negative.
- The other request receives a valid out-of-stock or conflict result.
~~~

To prove this, tests must generate **real concurrency**, such as two tasks synchronized at a barrier to start nearly simultaneously, each using its own transaction/connection. Assert outcomes after commit and check DB constraints. Calling two methods sequentially on one thread does not constitute a concurrency test.

Application techniques include:

- Conditional updates: UPDATE stock SET quantity = quantity - 1 WHERE item_id = ? AND quantity >= 1.
- Optimistic locking with version columns and bounded retries.
- Pessimistic locking when serialized operations are required.
- Unique constraints protecting business keys.
- Transaction isolation aligned with business invariants.

Tests should verify **invariants**, not depend heavily on scheduling order. For instance, "exactly one transaction succeeds and final stock equals 0" is far sturdier than "request #1 must win."

## 16. Testing Brokers Does Not Always Require the Entire System

To keep integration tests fast and stable, split the suite:

**Repository integration tests:** run real PostgreSQL, testing migrations, mappings, transactions, constraints, and SQL dialect. Do not start unrelated Rabbit listeners.

**Messaging integration tests:** run real brokers, producers/consumers, and real serializers; use test handlers or real DB depending on the side effects being proven.

**DB + broker workflow tests:** run both real PostgreSQL and broker, checking outbox, consumer idempotency, and final outcomes.

**Contract tests:** verify event/API schemas and versions without running the whole topology every time.

**End-to-end smoke tests:** deploy critical services in staging or an ephemeral environment and verify user business flows.

Prefer tests with **signals that distinguish where a defect resides**. If a test starts 15 services, pinpointing failures is hard; smaller tests isolate bugs directly to database or broker boundaries.

## 17. Organizing Fixtures and Test Data

Test data should be clear, minimal, and generated under consistent conventions:

- Each test creates only needed entities; use builders or fixture factories for business state.
- Generate unique IDs, especially when running multiple classes in parallel.
- Use non-sensitive data; never copy production databases containing PII into CI.
- Schema migrations run prior to fixtures.
- Use controllable Clocks for time-dependent logic (TTL, expiration, retries).
- Avoid relying on runner time zones; use UTC or explicit formats.
- For events, include event_id, event_type, version, occurred_at, correlation_id when part of the contract.
- Separate valid payload tests from intentionally invalid payload tests; explain why expected outcomes differ.
- When testing consumer retries, keep retry counts/deadlines small enough for fast tests while still reflecting policy.

Avoid seeding excessive rows, especially when not testing large-query logic. Large datasets for performance tests belong in a separate suite with explicit goals and limits.

### Distinguishing fixtures from production-like data

Small fixtures confirm behavioral correctness. Production-sized and distributed data helps uncover index issues, query plans, or broker load; that is a **performance/capacity test**, distinct from regular integration tests. Do not demand seeding millions of records in every integration test to consider it "real."

## 18. Suggested Test Suite Structure in a Java Repository

An adaptable project layout:

~~~text
src/test/java/com/example/orders/
  unit/
    OrderPolicyTest.java
  integration/
    repository/
      OrderRepositoryIT.java
      InventoryLockingIT.java
    messaging/
      OrderCreatedConsumerIT.java
      OutboxPublisherIT.java
    workflow/
      CreateOrderWorkflowIT.java
  contract/
    OrderCreatedContractTest.java

src/test/resources/
  application-test.yml
  fixtures/
    order-created-v1.json
    order-created-v2.json
~~~

Suffixing class names with IT is not mandatory; what matters is that **Gradle/JUnit configuration genuinely discovers and executes the tests**. Some builds separate test and integrationTest tasks to optimize feedback. When using separate tasks, verify CI executes them in the right pipeline; silently skipped tests are riskier than slow tests.

Use test profiles to disable unrelated background jobs, block outbound calls to external systems, and run only required consumers. However, never disable the very listeners, transaction managers, serializers, or retry policies under test.

## 19. Execution Strategy on Developer Machines and CI

A possible workflow:

~~~text
Pull Request
  |-- compile + unit tests
  |-- integration tests with real DB
  |-- integration tests with real broker
  |-- selected DB + broker workflow tests
  |-- contract tests
  |
Merge / release candidate
  |-- extended integration / failure scenarios
  |-- staged end-to-end smoke tests
  |-- scheduled performance / resilience suites
~~~

Choosing which steps run per PR depends on duration, change frequency, and risk. High-risk checks like preventing negative inventory deductions or payment idempotency merit frequent execution despite costing more than unit tests.

### 19.1. CI Runners

Verify:

1. Runners can execute containers with proper permissions and configuration.
2. Images pull from permitted registries, are pinned, and are scanned per policy.
3. CPU, RAM, disk, and ports suffice for databases, brokers, application contexts, and collectors as needed.
4. Tests do not depend on fixed ports or leftover containers from previous jobs.
5. Data sources, credentials, queues/topics are test-dedicated; never connect to production.
6. Overall timeouts, timeout diagnostics, and retention of necessary log artifacts are configured.
7. Parallel runs do not let multiple tests stop the same broker or share keys/queues.
8. If using container caching/reuse for speed, implement reset mechanisms preserving independence.

In strictly secured CI environments, not all runners permit Docker-in-Docker or mounting the Docker socket. Use runners with native container runtimes, suitable CI services, or pre-provisioned ephemeral environments, provided tests still talk to real, isolated infrastructure.

### 19.2. Startup Cost and Optimization

Starting DBs and brokers is the expensive part. You can share containers across multiple test classes **when guaranteed no state leaks**, group tests sharing a Spring context, optimize migrations, pick slim images, and isolate failure tests into a separate suite. Never turn on cross-run container reuse arbitrarily if it makes tests depend on stale data.

You do not need to rebuild all infrastructure for every tiny assertion; nor use one long-lived shared system that turns tests into "whoever runs first wins."

## 20. Failure Analysis: Did the Test Fail Because of the Application or the Environment?

An integration test can fail due to application logic or unready test infrastructure. Distinguish via evidence:

| Symptom | Hypothesis to Check | Useful Evidence |
| --- | --- | --- |
| Cannot connect to PostgreSQL | Container not ready, network, URL, credentials | Container health/logs, JDBC exception, configured URL |
| Migration failed | SQL syntax, migration ordering, missing extension | Flyway/Liquibase logs, schema version |
| Producer succeeded yet no consumer effect | Wrong binding/group, serializer, listener unstarted, uncommitted event | Broker topology, headers, consumer logs, DB state |
| Flaky async timeout | Race, shared state, scheduling, too short, retry | Timeline, queue lag, concurrent tests, latency |
| Double side effect | At-least-once delivery, missing idempotency or race | Duplicate event IDs, unique constraints, transaction logs |
| Fails only when running full suite | Data leak, shared container/queue, order dependency | Test order, IDs, cleanup, parallel policy |
| Crash after DB commit | Non-atomic publish, missing outbox | Orders/outbox rows, publisher checkpoint |
| Fails only on CI | Different resources, images, runtimes, or timing | Runner metrics, container logs, startup/migration times |

Instead of bumping Thread.sleep from 1 second to 30 seconds without understanding why, measure readiness, event flow, queues, transaction visibility, and consumer state. Proper fixes usually mean waiting on meaningful conditions, isolating data, adding transaction boundaries, or fixing config.

## 21. Common Mistakes

**"Using H2 means we tested PostgreSQL."** H2 tests some JDBC/JPA integration yet differs in SQL dialect, types, indexes, locks, and transactions. For PostgreSQL-dependent behavior, use real PostgreSQL.

**"Mocking RabbitTemplate means we tested messaging."** Mocks only verify code invoked a method. They do not test exchanges, routing, content types, queue bindings, or real consumers.

**"Tests pass because Thread.sleep is long enough."** Sleeps do not prove final conditions, slow tests down, and still flake under varying CI load. Poll observable state with a timeout.

**"Test `@Transactional` rolls back everything, including the broker."** Database transactions do not automatically roll back published messages and usually do not share contexts with consumers on other threads.

**"Consumers receive once, so we have exactly-once."** Brokers can redeliver on crashes/ack failures. Test duplicates and protect side-effect idempotency.

**"Producer publish returning success means the order finished processing."** Publish/confirm, consumer ack, and business completion are three separate milestones.

**"Having an outbox means duplicate messages never occur."** Publishers can resend after crashes. Outboxes solve DB–publish desynchronization by design, not eliminating all duplicates.

**"Shared containers keep every test independent."** Rows, queues, topics, offsets, or consumer groups can persist across tests; design isolation and cleanup.

**"Container tests equal a production cluster."** Single-node containers do not replicate replicas/failovers, network security, managed-service limits, or real load capacity.

**"Happy paths are enough."** The most critical bugs live in rollbacks, duplicate events, poison messages, unavailable brokers, migrations, and concurrency.

## 22. Checklist for Designing a Valuable Integration Test

Before adding a test, answer:

1. **Contract:** what specific behavior needs proof? Repository, event, transaction, or workflow?
2. **Real boundaries:** which DB engine, broker, serializer, migration, and listener must be real?
3. **Preconditions:** are containers and application ready, schemas migrated, bindings/topics created?
4. **Fixtures:** minimal data, unique IDs, test credentials, and deterministic time?
5. **Trigger:** calling real service/API or publishing messages through a real client?
6. **Observing outcomes:** re-reading committed database state, broker state, or controlled side effects?
7. **Async:** are final conditions and deadlines explicit, using polling instead of sleeps?
8. **Failures:** are rollbacks, retries, duplicates, malformed payloads, and unavailabilities covered?
9. **Isolation:** is the test independent when run with the suite or in parallel?
10. **Diagnostics:** on failure, are logs/schemas/queues/traces sufficient to find root cause?
11. **CI:** are tests genuinely discovered and executed in the pipeline, not silently skipped?
12. **Safety:** no touching production or exposing credentials/sensitive data?

## 23. Practical Exercise: Order Service with PostgreSQL and RabbitMQ

You have Order Service writing to orders and outbox_events tables; a publisher reading outbox and sending OrderCreated; Notification Service receiving the event and writing notification_jobs. System requirements: a valid order is always saved before emitting an event, events are not lost if the publisher crashes, and the same event never creates two notifications.

Write integration tests for these scenarios:

**A. Saving order and outbox in the same transaction**

- Create an order with valid data; after commit, assert one order and one matching outbox event exist.
- Trigger a constraint failure when writing the order; assert no orphan outbox event remains.
- Verify the schema comes from real migrations in a PostgreSQL container.

**B. Publishing and consuming via a real broker**

- Let the outbox publisher send OrderCreated to a real exchange.
- Use Awaitility to check notification_jobs has the matching record.
- Verify event_id and schema/version are understood properly by the consumer.

**C. Duplicate delivery and faults**

- Publish the same event_id twice; assert only one business side effect.
- Simulate a transient DB failure inside the consumer; verify retry/backoff creates no duplicates.
- Stop the publisher after broker receipt yet before marking sent, restart, and verify idempotency.
- Send an invalid payload and confirm handling per DLQ policy.

**D. Isolation and CI**

- Generate dedicated event_id/order_id per test with no ordering dependencies.
- Run the entire suite multiple times and in parallel within supported scope.
- Verify Docker runtime, migrations, broker topology, and test tasks are always available in CI.

**Acceptance criteria:** Tests run against real PostgreSQL and RabbitMQ; observe **committed business state**, not just method invocations; accurately reflect success, failure, retry, and duplicate cases; failures are diagnosable from database/broker/logs. No need to start all unrelated microservices.

---

**Key takeaway:** Integration testing with real databases and brokers confirms that application promises hold true outside unit tests: real schemas accept data, real transactions preserve invariants, real brokers route and deliver messages, real consumers process asynchronously, and the system withstands redelivery. Choosing the right boundaries, inspecting post-commit outcomes, and designing isolation are the foundation of valuable, trustworthy tests.
