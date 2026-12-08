# Testing Services Independently with Controlled Dependencies in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Testing Strategy.
>
> **Core idea:** Testing a microservice must be independent enough to run repeatably with reliable results, while still honoring the contracts through which that service communicates with the outside world. Control dependencies using test doubles, service virtualization, infrastructure containers, and contract tests at the appropriate levels; at the same time, verify the real boundaries where integration bugs actually occur.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define the **System Under Test (SUT)** of a microservice and identify the dependencies that need to be controlled in each test type.
2. Distinguish **mock, stub, fake, spy, service virtualization, test containers**, and real dependencies; explain the trade-offs of each choice.
3. Organize unit tests, component/service tests, integration tests, contract tests, and end-to-end tests into a strategy balancing speed and confidence.
4. Independently test a service with a REST API, database, message broker, and outbound HTTP/gRPC calls without relying on random state in a shared environment.
5. Produce reproducible test data, clocks, IDs, configurations, and failure scenarios.
6. Test rare but critical conditions such as timeouts, 429, 503, retries, idempotency, duplicate messages, transaction rollbacks, and contract compatibility.
7. Design a CI pipeline with clear failure signals, reasonable resource usage, and diagnostic evidence when a test fails.

The service names and Java/Spring Boot snippets below are illustrative examples. Spring Boot, JUnit, Mockito, WireMock, Testcontainers, Spring Cloud Contract, or Pact versions must be matched against your project's actual dependencies during implementation.

## 2. Why Does Independent Testing Matter?

Suppose Order Service receives an order placement request. Within one request, it may:

1. Authenticate the user and authorize order creation.
2. Call Inventory Service to reserve stock.
3. Write data to the Order Database.
4. Publish an OrderCreated message.
5. Call Payment Service or wait for an asynchronous payment step.

Simple diagram:

~~~text
                     ┌──────────────────┐
Client ── HTTP ──────►│  Order Service   │
                     └───┬────┬────┬────┘
                         │    │    │
           HTTP/gRPC ────┘    │    └──── Event Broker
                              │
                            Database
                         Inventory / Payment
~~~

If Order unit tests call Inventory directly in a shared environment, results can change whenever:

- Inventory deploys a new version.
- Someone else's inventory data changes.
- Internal networking or DNS fluctuates.
- Another worker consumes messages.
- Quotas or API keys expire.
- Parallel test runs collide on data.
- Wall-clock time, schedulers, or retries make results order-dependent.

When that happens, a test failure does not clearly indicate whether Order has a bug or a dependency is unavailable. The more microservices you have, the more every test depending on live systems causes **flakiness**, long run times, and difficulty distinguishing regressions.

**Goal of independent testing:** run the SUT with **controlled inputs and dependency behaviors**, measure expected outcomes, and produce the same conclusion across repeated runs.

**This does not mean every test should fake everything.** If you only mock the database, HTTP, and message broker, you can miss bad queries, broken migrations, incompatible serialization, and security misconfigurations. A good strategy clearly specifies **what to isolate** and **which boundaries must run with real components**.

## 3. Defining the SUT Scope Correctly

The SUT is the component directly evaluated by a test. Its scope can be small or large:

| Test Type | SUT | Usually Controlled Dependencies | What It Can Prove |
| --- | --- | --- | --- |
| Unit | Function, class, or domain service | Repository, HTTP client, clock, ID generator | Business logic within a single unit |
| Component/service | A microservice running in the test process | Fake HTTP downstreams, dedicated test broker/DB | Wiring, serialization, filters, transactions, and service API behavior |
| Integration | A boundary with DB, broker, cache, IdP, or provider | Real component via container/test endpoint | Connectivity, schema, protocol, migrations, retry delivery |
| Consumer contract | Client expectations toward a dependency | Contract mock server or corresponding fixture | Consumer declares the requests/responses it actually needs |
| Provider contract | API provided by a service | Provider running with controlled state | Provider satisfies agreed-upon interactions |
| End-to-end | Business flow across multiple services | Few or no mocks on critical boundaries | A real journey can complete across services |

**Independence is not an all-or-nothing label.** A service test can still run a real PostgreSQL container while simulating Payment with WireMock. It is independent of **a live Payment service in a shared environment**, while still testing the service's real SQL and transactions.

### 3.1. Classifying dependencies by boundary

For Order Service:

- **In-process:** domain rules, validators, mappers, clock, ID generator, repository ports, event publisher interfaces.
- **Out-of-process:** DB, Redis, RabbitMQ/Kafka, Inventory API, Payment API, OAuth/JWKS endpoint.
- **Platform:** DNS, TLS, proxy, filesystem, time zone, env variables, feature flags, container runtime.
- **People/process:** shared test data, permissions, shared staging, third-party quotas.

Each boundary requires an answer: **is this test verifying the boundary's contract, or does it only need to fake its behavior to focus on Order logic?**

If testing a total-price calculation algorithm, no real DB is needed. If testing transaction rollback, using a mock Repository proves nothing about a real database.

## 4. Distinguishing Mocks, Stubs, Fakes, Spies, and Real Dependencies

Terminology is often mixed up; understand them by role:

### 4.1. Stub — provides preconfigured results

A stub responds according to configured inputs to test a business branch.

For example: Inventory always returns available=5 for SKU A; Payment always returns approved status. The test verifies Order reacts properly, without caring how many times the stub was called unless interaction counts are a business requirement.

**Good when:** you want to control 200/404/503 responses, bodies, latency, or exceptions.

### 4.2. Mock — verifies interactions against expectations

A mock records or verifies which arguments a collaborator was called with, how many times, and in what order if ordering truly matters.

For example: a transaction rejected before reserving stock must **not call** Payment. A Mockito mock is suitable to assert no side effects occurred.

**Risk:** verifying every tiny method call couples tests to implementation details. Valid refactoring that preserves user behavior still breaks the test.

### 4.3. Fake — simple implementation with working behavior

A fake has a lightweight implementation, such as an in-memory Map repository, a fixed clock, or a fake gateway with a backing table and call counter.

Fakes make tests readable and can exercise many business scenarios without configuring hundreds of mock calls. However, a fake DB usually does not accurately simulate transaction isolation, locks, constraints, query dialects, or migrations.

### 4.4. Spy — observes a real working object

A spy typically retains most real logic while recording invocations or overriding select behaviors. Use it to verify important interaction points when truly necessary.

**Risk:** spying on a large class with state/side effects makes tests hard to understand and can accidentally call real dependencies. Prefer testing via public behavior when feasible.

### 4.5. Service virtualization — protocol-level dependencies

WireMock, MockWebServer, a gRPC test server, or a local HTTP stub can run **a simulated server over a real network stack**. The SUT genuinely makes HTTP requests, serializes JSON, sends headers, and handles statuses.

Unlike a Mockito mock on a client interface: virtualization catches many bugs in URLs, methods, headers, bodies, timeouts, and status mapping.

### 4.6. Real dependencies in the test environment

A PostgreSQL Testcontainer, Kafka/RabbitMQ container, or dedicated Redis instance can verify real integration behavior. They consume more resources than stubs, but are valuable when SQL, transactions, protocols, broker ack/retry, or configuration are primary risks.

| Control Technique | Relative Speed | Boundary Fidelity | Main Risk |
| --- | --- | --- | --- |
| In-memory fake class | Very fast | Low at infrastructure, high for well-written fake logic | Fake diverges from production |
| Mockito stub/mock | Very fast | Low at network/serialization | Over-coupled to implementation |
| HTTP/gRPC stub server | Fast to moderate | Good at protocol and client mapping | Fixtures drift from real provider |
| DB/broker test container | Moderate to slower | High for matching technology/version | Test config differs from prod, Docker/CI resources |
| Shared integration environment | Usually slow/unstable | Can be high but hard to control | Data drift, deploys, and cross-interference |
| Production-like end-to-end | Most expensive | High for cross-service flows | Hard to isolate root cause, low coverage of rare cases |

**Selection rule:** pick the fastest test capable of catching the target defect class. Never use small unit tests to claim things only a real database or broker can demonstrate.

## 5. Designing Testable Code Architecture

A service can use **ports and adapters**:

~~~text
           Inbound HTTP Adapter
                    │
                    ▼
          OrderApplicationService
             ┌──────┼──────┐
             ▼      ▼      ▼
       Inventory  Repository  EventPublisher
         Port       Port         Port
             │      │            │
             ▼      ▼            ▼
        HTTP Client  JDBC/JPA   Broker Adapter
~~~

The application service only knows the port contracts, not the Inventory host, DB connection string, or broker URL. In unit tests, substitute ports with fakes; in integration tests, use real adapters with appropriate containers/simulators.

**Benefit:** business logic does not depend on wall-clock time, networking, or transport libraries. **Limitation:** having interfaces alone does not guarantee adapters work; adapters and contracts must be tested too.

Minimal Java definitions example:

~~~java
public interface InventoryGateway {
    Reservation reserve(String sku, int quantity, String requestId);
}

public interface OrderRepository {
    void save(Order order);
    java.util.Optional<Order> findById(String id);
}

public interface OrderEventPublisher {
    void orderCreated(OrderCreated event);
}

public interface OrderIdGenerator {
    String nextId();
}
~~~

Ports should be named after business needs. Do not create interfaces merely to mock every static/helper function; testability is a byproduct of meaningful boundary design.

## 6. Unit Tests: Keeping All Randomness Under Control

Example business rule: an order is only created if quantity is positive and Inventory confirms the reservation. On failure, neither save nor publish an event.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class PlaceOrderService {
    private final InventoryGateway inventory;
    private final OrderRepository orders;
    private final OrderEventPublisher events;
    private final OrderIdGenerator ids;
    private final Clock clock;

    public PlaceOrderService(
            InventoryGateway inventory,
            OrderRepository orders,
            OrderEventPublisher events,
            OrderIdGenerator ids,
            Clock clock) {
        this.inventory = Objects.requireNonNull(inventory);
        this.orders = Objects.requireNonNull(orders);
        this.events = Objects.requireNonNull(events);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    public String place(String sku, int quantity, String requestId) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        Reservation reservation =
                inventory.reserve(sku, quantity, requestId);
        if (!reservation.accepted()) {
            throw new IllegalStateException("Out of stock");
        }

        String orderId = ids.nextId();
        Order order = new Order(orderId, sku, quantity, Instant.now(clock));
        orders.save(order);
        events.orderCreated(new OrderCreated(orderId, requestId));
        return orderId;
    }
}
~~~

This is illustrative code where Order, Reservation, and OrderCreated are project-defined records/domain types. A complete flow must handle transactions/outbox/idempotency at the appropriate layers; this snippet only illustrates testing business flow with explicit dependencies.

### 6.1. JUnit 5 + Mockito Example

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PlaceOrderServiceTest {
    @Test
    void whenInventoryDenies_thenDoNotSaveOrPublish() {
        InventoryGateway inventory = mock(InventoryGateway.class);
        OrderRepository orders = mock(OrderRepository.class);
        OrderEventPublisher events = mock(OrderEventPublisher.class);

        when(inventory.reserve("sku-1", 2, "req-1"))
                .thenReturn(new Reservation(false));

        PlaceOrderService sut = new PlaceOrderService(
                inventory, orders, events,
                () -> "order-fixed",
                Clock.fixed(
                        Instant.parse("2026-01-01T00:00:00Z"),
                        ZoneOffset.UTC));

        assertThrows(IllegalStateException.class,
                () -> sut.place("sku-1", 2, "req-1"));

        verify(inventory).reserve("sku-1", 2, "req-1");
        verifyNoInteractions(orders, events);
    }
}
~~~

**What is proven:** Order neither writes data nor emits events when Inventory denies. **What is not yet proven:** whether the Inventory HTTP client parses JSON responses properly or the database rolls back on error; those require tests at other layers.

### 6.2. What behaviors should be asserted?

Prefer:

- Return values and final domain state.
- Exceptions or result types representing the contract.
- A business-meaningful event or side effect.
- Absence of side effects when guard conditions fail.
- Call counts when invocation count relates to idempotency, cost, or duplication.

Avoid verifying details such as getter calls, mapper calls, logger calls, or private method order. Those can change during refactoring while business outcomes remain right.

## 7. Controlling Clock, IDs, Randomness, and Configuration

Tests often flake due to dependencies not in HTTP or the database, but in **time and sources of randomness**.

### 7.1. Fixed Clock

Avoid calling Instant.now() directly across the domain if logic involves timeouts, token expiry, or deadlines. Inject java.time.Clock or a TimeSource interface:

~~~java
Clock testClock = Clock.fixed(
    Instant.parse("2026-02-03T10:15:30Z"),
    ZoneOffset.UTC);
~~~

Tests can assert exact createdAt/expiresAt without sleeping. To simulate advancing time, use a mutable test clock or controlled virtual scheduler.

### 7.2. Injected ID Generator

Replace UUID.randomUUID() inside the domain with OrderIdGenerator. Tests return order-123, making events and repository records easy to assert.

Do not force production to use fixed IDs; only swap the ID source in tests.

### 7.3. Avoiding Uncontrolled Randomness

Property-based testing can still use randomness, but the seed must be logged on failure. Fuzzers should save failing inputs as regression test cases and avoid run-order dependencies.

### 7.4. Feature Flags and Config

Each test should explicitly set feature flags and settings affecting behavior. Do not let tests automatically read staging/prod profiles. When testing toggling a flag on/off, assert both branches independently and clean up state afterward.

### 7.5. Isolating Time Zone/Locale

Use UTC/ISO 8601 for timestamps and inject Clock/ZoneId if logic has timezone-sensitive rules. Never assume CI machines run in the same timezone as a developer's laptop.

## 8. Service-Level Testing: Running the Real Service with Controlled Outbound Dependencies

A service test can boot the real Spring Boot app on a random port, send requests via a test HTTP client, and route all outbound HTTP to stub servers:

~~~text
JUnit Test
   │ Real HTTP
   ▼
Order Service (Spring Boot)
   ├──► Test PostgreSQL / dedicated schema
   ├──► Inventory HTTP Stub (WireMock/MockWebServer)
   └──► Fake event adapter or test broker
~~~

**Keep components belonging to the SUT real:**

- Request routing, JSON serialization, validation, authentication filters when within test scope.
- Service/application layer, bean wiring, and exception mapping.
- Transaction/persistence adapters when testing DB behavior.
- Retry/timeout/Circuit Breaker config when testing resilience.

**Control components outside scope:**

- Inventory/Payment responses and latency.
- Broker behavior, consumer concurrency, and acknowledgements.
- External IdP/JWKS endpoints.
- Time, token expiry, and process environment.

The goal is for the test to run on a laptop and in CI without requiring the entire platform to be pre-deployed.

### 8.1. Example Test Profile Configuration

~~~yaml
# application-test.yml (illustrative)
inventory:
  base-url: http://127.0.0.1:18080
payment:
  base-url: http://127.0.0.1:18081

order:
  notify-enabled: false

management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Fixed ports in the example are purely for readability. In parallel tests, **use dynamic ports** and pass bound URLs via DynamicPropertySource or equivalent configuration to avoid port collisions.

Never put production credentials, real default endpoints, or implicit environment variables that could route requests to the public internet in a test profile.

## 9. Service Virtualization for REST/HTTP Dependencies

### 9.1. Why not just mock the HTTP client?

When mocking a method like InventoryClient.reserve(), unit tests do not check:

- Whether URL, HTTP method, path, or query params are right.
- Whether Authorization, Content-Type, Accept headers are sent properly.
- Whether JSON field names, enums, and date formats match the provider.
- How HTTP 404/409/429/5xx map to results or exceptions.
- Whether connect timeout, response timeout, and redirects work.
- Whether retries repeat requests and cause duplicate side effects.

An HTTP stub server lets requests traverse the real HTTP client, making it ideal for testing adapters and many resilience policies.

### 9.2. Illustrative WireMock Configuration Example

Suppose the Inventory endpoint is:

~~~http
POST /v1/reservations
Content-Type: application/json

{"sku":"sku-1","quantity":2,"requestId":"req-1"}
~~~

Success stub:

~~~java
stubFor(post(urlEqualTo("/v1/reservations"))
        .withHeader("Content-Type", containing("application/json"))
        .withRequestBody(matchingJsonPath("$.sku", equalTo("sku-1")))
        .withRequestBody(matchingJsonPath("$.quantity", equalTo("2")))
        .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"accepted":true,"reservationId":"r-1"}
                    """)));
~~~

The methods above belong to the WireMock DSL given appropriate static imports and server initialization. Exact helper/annotation names may vary by version.

Verify:

- Order sends the right request and requestId.
- Client deserializes accepted/reservationId properly.
- No unnecessary extra calls are made on success.
- If the response body is missing a required field, the adapter handles it per contract.

### 9.3. HTTP Scenarios Requiring Fixtures

| Dependency Stimulus | SUT Expectation |
| --- | --- |
| 200 + valid JSON | Deserialize and continue business flow |
| 200 + JSON missing required field | Handle schema error or reject, do not write bad data |
| 400 due to bad request | Identify integration or input error per contract |
| 404 resource not found | Map to domain result if contract defines it |
| 409 conflict/idempotency | Do not create duplicate transaction |
| 401/403 | Do not retry blindly; detect credential/permission error |
| 429 + Retry-After | Backoff/throttle per policy and deadline |
| 500/502/503/504 | Apply timeout, bounded retry, or fallback |
| Connection refused / DNS failure | Produce clear error; preserve resources and request budget |
| Response delayed past timeout | Cancel/timeout properly; do not hang request |
| Malformed JSON / mid-stream connection reset | Do not treat as successful response |
| Redirect outside valid domain | Do not leak tokens to untrusted hosts |
| Provider adds extra new field | Client remains compatible if contract allows |

**A fixture should express a meaningful behavior**, not just a status code. For example, a 409 due to a duplicate requestId differs from a 409 due to out-of-stock.

### 9.4. Simulating Latency Without Slowing Down Tests

You can configure a short controlled delay on a stub to confirm client timeouts; however, tests with fixed sleeps of tens of seconds are slow and prone to flakiness. For retry/backoff algorithms, prefer controllable clocks/schedulers when supported by libraries; for real HTTP adapters, timing tests need explicitly documented tolerances.

Set **timeouts on the HTTP client** rather than assuming a JUnit timeout means the real request was cancelled. JUnit timeouts primarily guard test execution duration; they do not replace production network timeouts.

## 10. Database Integration: Using Production-Compatible Technology

For queries, migrations, constraints, and transactions, **a mock repository is insufficient evidence**. For instance, production running PostgreSQL while tests run H2 can miss:

- Different SQL dialects or data types.
- Unique constraints, transaction isolation, row locks.
- JSONB, array, timestamp/time zone semantics.
- Native queries and index behavior.
- Flyway/Liquibase migrations failing to run cleanly.
- Differences in deadlocks or optimistic locking.

An isolated PostgreSQL container in tests catches integration bugs before deployment. Scope it properly: not every unit test needs a container.

### 10.1. JUnit/Testcontainers Example with Spring Boot

Illustrating the mechanism, not a version-locked template:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderRepositoryIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders")
                    .withUsername("test")
                    .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void savesOrderAndEnforcesUniqueBusinessKey() {
        // Arrange: create an order with a fixed business key.
        // Act: save two orders sharing the business key.
        // Assert: real DB rejects the constraint violation
        // and post-transaction state matches expectations.
    }
}
~~~

The test above demonstrates container **configuration**, with comments describing what to test; a real test must write assertions matching the project's entities/repositories. Containers require a CI environment with a container runtime or a Testcontainers-supported backend.

### 10.2. Seeding and Cleaning Data

To keep tests independent:

- Seed only the minimal records needed for the scenario.
- Use test-specific primary/business keys.
- Clean up data via rollback, truncate, separate databases/schemas, or appropriate container lifecycles.
- When async workers/transactions run on other threads, do not assume a test's transactional annotation automatically rolls back side effects outside the current thread/transaction.
- Run production migrations before tests so the test schema matches reality.
- Never use a staging database containing real data or uncontrolled shared test data.

**Never mix state between test A and test B.** A test that only passes when run after another test indicates a hidden dependency.

### 10.3. Transactions, Outbox, and Event Publication

For an operation "save Order then publish OrderCreated," test these properties:

1. Writing Order and outbox record occur in the **same transaction** if that is the system contract.
2. When the transaction rolls back, neither an Order nor an outbox event succeeds.
3. The publisher can resend outbox events after a broker failure.
4. A consumer receiving duplicate events does not apply the business effect twice.
5. Marking dispatched/offset/ack complies with retry and delivery policies.

A unit test merely verifying publisher.publish() was called does not prove atomicity between DB commit and event delivery.

## 11. Message Broker and Consumer Tests

Event-driven systems add difficulties: asynchronous processing, retries, at-least-once delivery, ordering, and DLQs.

### 11.1. Unit Testing Handlers Without a Broker

Separate the domain handler:

~~~java
public final class OrderCreatedHandler {
    private final NotificationGateway notifications;
    private final ProcessedEventRepository processed;

    public OrderCreatedHandler(
            NotificationGateway notifications,
            ProcessedEventRepository processed) {
        this.notifications = notifications;
        this.processed = processed;
    }

    public void handle(OrderCreated event) {
        if (processed.exists(event.eventId())) {
            return;
        }

        notifications.sendOrderConfirmation(event.orderId());
        processed.mark(event.eventId());
    }
}
~~~

Unit test with fakes:

- First event → sends one notification and marks as processed.
- Same eventId processed again → does not send a second time.
- Notification fails → verify per design: should it be marked processed, how should it retry?

**Note:** the illustrative implementation does not guarantee atomicity between send and mark; concurrency and crashes between the two steps can produce duplicates. Guaranteeing idempotency in practice requires handling atomicity/dedup/outbox, a provider-side idempotency key, or an appropriate transaction strategy.

### 11.2. Integration Tests with a Real Broker

Kafka/RabbitMQ Testcontainers or a dedicated test broker can verify:

- Producer serializer and consumer deserializer.
- Topic/queue routing, exchange/binding, headers.
- Consumer group, partition key, ordering within guaranteed scopes.
- Ack/nack, retry/backoff, DLQ.
- Duplicate delivery, stale events, and poison messages.
- Schema evolution and backward compatibility.
- Consumer starting with right config and closing consumer/connections cleanly.

### 11.3. Awaitility and Async Assertions

An async test should wait for an **observable condition** with a reasonable timeout, not sleep an arbitrary number of seconds:

~~~java
await()
    .atMost(java.time.Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertEquals(1, notificationRepository.countForOrder("o-1")));
~~~

This is illustrative Awaitility DSL with appropriate imports. When the condition is not satisfied within the deadline, the failure should include enough event ID/queue/dependency context to diagnose.

**Why not use Thread.sleep(5000)?** If the system finishes in 100 ms, the test wastes time; if CI is slow and needs 5.1 seconds, the test fails unnecessarily. Awaiting a condition reduces both problems, though the timeout must still be chosen deliberately.

## 12. Contract Tests: Preventing Consumer Mocks from Drifting from Providers

The biggest risk of simulating dependencies: tests only confirm **the consumer's assumptions**, not whether the real provider supports them.

For example, Consumer Order believes Inventory returns:

~~~json
{
  "reservationId": "r-123",
  "accepted": true,
  "expiresAt": "2026-11-12T10:00:00Z"
}
~~~

But the real provider returns:

~~~json
{
  "id": "r-123",
  "status": "RESERVED",
  "expirationTime": "2026-11-12T10:00:00Z"
}
~~~

Unit tests still pass against a fake using the first format; upon deployment, Order's mapping breaks.

**Consumer-driven contract testing** captures and verifies the interactions consumers actually need.

### 12.1. Contract Workflow

1. **Consumer test** declares the requests, response fields, statuses, and matching rules the consumer depends on.
2. The contract artifact is published with explicit version/consumer identity.
3. **Provider verification** runs the real provider with controlled data state and verifies each interaction.
4. CI/deploy gate confirms the candidate deployment version is compatible with relevant contracts.
5. When changing APIs, tests run before incompatible consumers/providers reach the same environment.

You can use Pact, Spring Cloud Contract, or an equivalent schema + compatibility test suite. The specific tool depends on how contracts are organized and how each service is managed.

### 12.2. Provider State

A contract "GET /inventory/sku-1 returns 200" is only valid when the provider has **state** containing sku-1. Provider tests must seed state through a dedicated mechanism, such as calling a setup hook or creating records in a test DB.

Never run provider verification against a production DB or an environment with nondeterministic data. Contract tests must control state or use explicitly versioned fixtures.

### 12.3. What Do Contracts Verify?

Contract tests catch:

- Wrong URL/method/headers/body.
- Fields or types changed such that consumers cannot parse them.
- Status codes/response shapes required by consumers no longer satisfied.
- Event schemas changed incompatibly.

Contract tests **do not by themselves prove**:

- End-to-end business flows succeed.
- The provider meets latency or load SLOs.
- Database transactions are correct.
- Authn/authz for every identity.
- Network routing, DNS, certificates, and production configuration.

Therefore, integration tests, smoke tests, and select high-value end-to-end tests are still needed.

### 12.4. Backward Compatibility

With REST/JSON, **adding an optional response field** is usually compatible if consumers ignore unknown fields; **renaming or removing a used field** is usually incompatible. However, the outcome depends on parser strictness, validation, and schema versioning.

With message events, consider schema registries, nullable/default fields, enum evolution, active consumer versions, and the ability to replay old events.

## 13. Testing Resilience: Failure Is Part of the Contract

When microservices depend on networks, **timeouts, retries, Circuit Breakers, and Bulkheads** govern user experience during dependency degradation. They must have tests separate from the happy path.

### 13.1. Timeout

Scenario: Inventory has not responded when the response deadline exceeds budget.

Tests must verify:

- The HTTP client has an actual timeout.
- The SUT does not wait indefinitely.
- Order status is not falsely confirmed when reservation success is uncertain.
- Metrics/logs mark the timeout appropriately.
- Resources are released and new requests do not pile up.

A timeout does not prove Inventory failed to perform the side effect. Operations like reserve or payment need idempotency keys and reconciliation.

### 13.2. Bounded Retries

Scenario: Inventory returns 503 once, then 200.

Expectations may include:

- Only retry permitted error types.
- Maximum attempt count matches policy.
- Appropriate backoff, jitter, or test scheduler.
- Do not retry 400/403 when they are non-transient errors.
- Do not retry when the Circuit Breaker is already OPEN.
- End-to-end deadline is not exceeded simply due to multiple retry rounds.

Unit-layer tests can use fakes counting attempts; HTTP stub tests can verify actual HTTP request counts.

### 13.3. Circuit Breaker

Design scenarios:

~~~text
CLOSED → enough failures to OPEN
OPEN   → calls blocked, no outbound HTTP emitted
OPEN   → wait duration elapses
HALF_OPEN → N bounded probe calls
HALF_OPEN → successes meet threshold → CLOSED
HALF_OPEN → failures meet threshold → OPEN
~~~

To prevent test flakiness, use controllable clocks/schedulers when supported by the library. Separate testing **state-selection logic** from integration testing that the HTTP adapter is actually protected.

Avoid asserting a specific enum state on every single request if the library uses sliding windows and sample counts; configure inputs with enough samples per test configuration for deterministic state transitions.

### 13.4. Bulkheads, Rate Limits, and Backpressure

Test when concurrent requests exceed capacity:

- SUT bounds concurrency or queuing per policy.
- Rejected requests receive a clear response.
- Threads/permits are not leaked on exceptions or cancellations.
- No unbounded queues causing memory pressure.
- Other dependencies sharing pools are not inadvertently starved.

Race/concurrency tests should use CountDownLatch, barriers, controlled executors, and sensible timeouts instead of guessing timing with sleeps.

## 14. Idempotency and Duplicate Delivery

In microservices, networks can leave clients unsure whether the server succeeded. Retries are normal; duplicate side effects are severe bugs if an operation requires exactly one effect.

Example request:

~~~http
POST /payments
Idempotency-Key: checkout-123
Content-Type: application/json

{"orderId":"o-123","amount":120000,"currency":"VND"}
~~~

Test cases:

| Scenario | Expectation |
| --- | --- |
| Sent once | Creates one valid payment |
| Resent with same key + same content | Returns same result/same operation, creates no new payment |
| Two concurrent requests with same key | Only one side effect is committed |
| Same key but different payload | Rejected per contract, does not silently create another transaction |
| Process crashes after commit before response | Retry still receives deterministic result |
| DB uniqueness violation | Creates no duplicate; handles race error deliberately |

Concurrency/idempotency tests **require a real DB/transaction or an equivalent-fidelity model** if the system relies on unique constraints, locks, and transaction isolation. Mock repositories cannot prove DB race behavior.

For event consumers, test receiving the same eventId multiple times, out-of-order events, and events processed where ack has not yet been sent. Business outcomes must follow the idempotency contract, not how many times the framework invokes the handler.

## 15. Testing Authentication and Authorization with Controlled Dependencies

A microservice typically verifies JWTs, mTLS workload identities, or calls an IdP/introspection endpoint. Independent tests must still verify the service's real policies.

### 15.1. Baseline Cases

- Missing token → 401 if endpoint requires authn.
- Expired token, wrong issuer, wrong audience, invalid signature → rejected.
- Valid token lacking role/scope → 403.
- Valid token with appropriate scope → operation permitted.
- User A accessing tenant B's resource → rejected per multi-tenant policy.
- Service-to-service caller cannot impersonate a user merely via a self-asserted header.
- Internal endpoints are not unintentionally exposed.
- Logs/metrics do not contain bearer tokens, refresh tokens, or private keys.

### 15.2. JWT Test Keys and JWKS Stubs

Use **test-only signing keys**, optionally standing up a controlled local JWKS endpoint:

- Correct public key → verification succeeds.
- Untrusted Key ID → rejected.
- Rotate keys via test fixtures → verify caching/refresh behavior.
- JWKS endpoint unavailable → handle errors per policy, never bypass verification automatically.

Never use production credentials or call production IdPs in unit/component tests. Tests should not depend on passwords or tokens that can expire unexpectedly.

### 15.3. Testing Real Security Filters

If a test only invokes the application service directly with a mock user, it does not test HTTP filters, JWT decoders, method security, or route authorization. You need web/security integration tests sending requests to the appropriate entry point and asserting status and policy decisions at the boundary.

Disabling security across every test profile can let tests "pass" while failing to catch accidentally exposed endpoints.

## 16. Representative Yet Controlled Test Data

### 16.1. Small, Purposeful Fixtures

Order example:

~~~json
{
  "sku": "sku-test-1",
  "quantity": 2,
  "unitPrice": 100000,
  "currency": "VND",
  "inventoryAvailable": 5,
  "paymentAuthorized": true
}
~~~

One fixture suffices for one test branch. Do not default to large production dumps when a few records can prove the goal.

### 16.2. Builders/Factories

A TestDataBuilder can create a valid default order, overriding only the fields under test:

~~~java
OrderDraft valid = OrderDraftBuilder.valid()
        .sku("sku-test-1")
        .quantity(2)
        .build();

OrderDraft invalid = OrderDraftBuilder.valid()
        .quantity(0)
        .build();
~~~

Builders reduce noise without hiding crucial conditions. A test should keep relevant inputs readable right near its assertions.

### 16.3. Never Reuse Mutable State

Each test creates fresh objects or resets fakes. A singleton fake repository with leftover data from a previous test makes results order-dependent.

Tests running in parallel need:

- Distinct databases/schemas/key prefixes, or proper transaction isolation.
- Dedicated queues/topics/consumer groups or provable cleanup.
- Dedicated ports for stub servers.
- Isolated clocks, configs, feature flags, and registry state.
- No arbitrary writes to shared static mutable state.

### 16.4. Sensitive Data

Do not use real tokens, real passwords, real payment details, or real user emails/identifiers in fixtures. Use sandbox/synthetic accounts and dummy keys; test failure logs must also apply redaction.

## 17. Configuring Isolated Test Environments

A typical component test environment:

~~~text
JUnit/Test Runner
    │
    ├─ Order Service: random web port, test profile
    │     ├─ DB URL → PostgreSQL container
    │     ├─ Inventory URL → WireMock random port
    │     ├─ Payment URL → WireMock random port
    │     ├─ Broker URL → RabbitMQ container, if part of test
    │     └─ Clock/ID/config → test-controlled
    │
    └─ Assertions: HTTP response, DB state, event/outbound calls
~~~

**Infrastructure design recommendations:**

1. Start only the dependencies needed for the scenario.
2. Assign dynamic ports, avoiding ties to specific host environments.
3. Use explicit test config without inheriting secrets from developer machines.
4. Shut down servers/containers and connections cleanly per lifecycle.
5. Capture traces/logs on failure, avoiding printing secrets or sensitive data.
6. Avoid depending on public DNS, API quotas, or shared services.
7. Bound timeouts and retries so failing tests finish within bounded time.
8. If using container caching/reuse, define clear isolation policies and prevent cross-run state leakage.

### 17.1. When to use a mock server?

When verifying HTTP mapping of the Inventory client or fault injection like 503/delays.

### 17.2. When to use a DB container?

When migrations, queries, constraints, transactions, locking, optimistic concurrency, or JSON serialization to the database matter.

### 17.3. When to use a broker container?

When serializers, queue/topic declarations, ack/retry/DLQ, ordering, or consumer configs carry defect risk.

### 17.4. When to use an E2E environment?

When testing real wiring/trust/routing across multiple services, critical business journeys, or shared infrastructure that cannot be faithfully simulated. Do not turn every unit scenario into E2E; cost and noise will soar.

## 18. Designing Tests for Each Type of Change

A code change should trigger the corresponding test types:

| Change | Primary Test | Supplementary Test for High Risk |
| --- | --- | --- |
| Pricing rule | Domain/unit | API test to verify mapping |
| HTTP response mapper | Client adapter with stub | Consumer contract |
| New field in API | Consumer/provider contract | Smoke E2E |
| SQL query or migration | DB integration container | Data migration rehearsal |
| New event schema | Serialization/consumer contract | Broker integration |
| Retry/timeout config | Fault injection in HTTP stub | Controlled load test |
| JWT audience/role policy | Security integration | E2E auth smoke |
| Transaction/outbox | DB integration | Broker delivery/duplicate test |
| Deploy/routing infra | Deployment smoke test | End-to-end path |
| Performance optimization | Unit correctness + benchmark | Load test on realistic environment |

**Each test layer should ask its own question.** If 20 tests all assert "POST /orders returns 201 with sample payload," test count is high while failure-mode coverage may be low.

## 19. Building a Test Matrix by Dependency

For Order Service:

| Dependency | Happy Path | Failure Path | Consistency Path | Test Level |
| --- | --- | --- | --- | --- |
| Inventory HTTP | Reserve success | Timeout, 503, out-of-stock | Retries do not duplicate stock holds | Unit + HTTP stub + contract |
| Payment HTTP | Authorized | 401/403/503, unknown result | Idempotency and reconciliation | Unit + HTTP stub + provider sandbox as needed |
| Order DB | Save/load | Unique violation, transaction error | Rollback and concurrent update | DB container |
| Event broker | Publish/consume | Broker unavailable, nack | Duplicate, replay, DLQ | Broker integration |
| Identity Provider | Valid token | Expired, wrong audience, unavailable JWKS | Key rotation/caching | Security test + local JWKS |
| Cache | Hit/miss | Timeout/unavailable | Stale reads, invalidation | Fake + Redis integration as needed |
| Clock/scheduler | Before deadline | Past deadline | Timely retry/backoff | Fixed/mutable clock |
| Configuration | Flag on/off | Missing required setting | Test/prod mismatch | Context/config test |

The table is a framework for developers to **scope tests**, not a mandate that every row always needs all four test types on every pull request.

### 19.1. Key points in the Order flow

Combine tests for:

- Boundary validation.
- Authorization, tenant isolation.
- Reservation success/fail.
- DB commit/rollback.
- Event publish after durable commit.
- Retry/idempotency.
- Downstream failure and user-facing outcome.
- Observability for both success/failure.

Ensure the same event or request ID can be traced across components during investigation.

## 20. Differences Between Component Tests and End-to-End Tests

**Component tests** verify **a single real service** while external dependencies are controlled. They can:

- Run faster than E2E since the whole system is unnecessary.
- Easily inject rare faults like timeouts/slowness/duplicates.
- Provide clear logs and data to pinpoint root cause.
- Run directly in PR pipelines.

**End-to-end tests** verify real integration paths:

- Gateway routing, authentication, IAM, service discovery.
- TLS, certificates, and network policies.
- Deployed configuration, version compatibility.
- Business flows across real services and data stores.
- Runtime behaviors that stubs cannot fully replicate.

Never pick one and discard the other. Most behavior/failure scenarios belong in small, controlled tests; E2E focuses a modest suite on critical paths that only an integrated system can prove.

## 21. Test Pyramid and Controlling CI Costs

A reasonable distribution often looks like:

~~~text
                     /\
                    /  \
                   / E2E\       A few critical flows
                  /------\
                 /Contract\     Consumer/provider boundaries
                /----------\
               / Component  \  Service + controlled deps
              / Integration  \
             /----------------\
            /  Unit / Domain   \ Many fast, stable tests
           /____________________\
~~~

The pyramid is a prioritization model, **not a strict mandatory count**. A data/streaming-heavy project may need more integration tests; a pure computation domain may have mostly unit tests.

### 21.1. Recommended PR Pipeline

**Fast stage:**

- Compile, static analysis, unit tests.
- Domain/application service tests with fakes/mocks.
- Serialization/schema checks.

**Isolated integration stage:**

- Service HTTP component tests with mock servers.
- PostgreSQL/container repository tests.
- Security filter/JWKS tests.
- Broker/outbox tests.
- Appropriate consumer/provider contract verification.

**Pre-deployment or risk-based stage:**

- Smoke tests in managed environments.
- Select end-to-end user journeys.
- Load/performance or chaos experiments on schedule or when touching related components.

Use build/dependency caching and cautious container reuse to reduce runtime while preserving isolation. Do not drop important tests to cut runtime just because they are slow; first investigate setup, data, caching, and CI resources.

### 21.2. Tying Test Results to Commits/Artifacts

The deployed artifact should be the exact version that ran the corresponding tests. If contract verification ran against provider build A while provider build B is deployed, a "contract passed" report is no longer valid evidence for the running build.

Record:

- Commit SHA/build ID.
- Test suite and profile.
- Dependency container versions.
- Contract artifact versions.
- JUnit XML/test reports.
- Redacted logs/traces on test failure.

## 22. Managing Flakiness: Do Not Mask Bugs with Infinite Retries

A **flaky test** produces different outcomes without changes to inputs or code. Common causes:

- Thread scheduling/races.
- Static mutable state or shared DB data.
- Fixed port collisions.
- Tests depending on wall-clock time, TTL, or time zones.
- Sleeps instead of conditions.
- Unavailable networks/shared dependencies.
- Containers starved of CPU/memory.
- Leftover broker messages from prior tests.
- Asynchronous caches/consumers not reset.
- Test execution order altering state.

**Remediation process:**

1. Save failure logs and seeds/inputs for reproduction.
2. Determine whether the test passes standalone vs. in parallel.
3. Inspect data, clocks, schedulers, resource lifecycles, correlation IDs.
4. Replace sleeps with await conditions or virtual time.
5. Isolate ports/schemas/queues/consumer groups.
6. Verify dependencies and timeouts.
7. Fix the root cause and re-run to confirm.

CI test retries can be a temporary mitigation, but **never treat a passing rerun as fixing flakiness**. Track retry/failure rates and assign an owner to resolve them.

### 22.1. Do Not Abuse "Test Quarantine"

If an important test is skipped indefinitely, a green pipeline creates a false sense of security. Quarantine should require conditions, justification, an owner, and a resolution deadline.

## 23. Ensuring Tests Do Not Affect External Systems

An independent service test must have controlled **network and data boundaries**:

- Never send real emails/SMS.
- Never call a production Payment Provider.
- Never create production orders/resources.
- Never publish messages to shared brokers.
- Never read/write a shared staging database when tests require isolation.
- Never use real keys/secrets.
- Never delete resources outside the test namespace.
- Never rely on a service that happens to be running on a developer's localhost.

Design test profiles to block outbound hosts outside a local/test endpoint allowlist. Where frameworks/CI support it, use network isolation or DNS policies to detect requests escaping stubs. **An unintended HTTP request should fail the test loudly** rather than silently calling production.

However, integration tests intentionally targeting a provider sandbox must document boundaries, test credentials, and resource cleanup policies.

## 24. Observability of Test Runs

When a component test fails, developers need to know **what actually happened**:

- Redacted HTTP request/response, status, route.
- Correlation/request ID.
- Test fixture and stub scenario ID.
- Service logs, exception classes, stack traces when needed.
- DB, outbox, and transaction state.
- Broker topic/queue, message ID, headers, delivery count.
- Retry counts, backoff, timeouts, Circuit Breaker state.
- Container startup errors, health, and resource metrics.

Store traces/logs as build artifacts with appropriate TTLs. Strip tokens, passwords, cookies, API keys, and sensitive payloads. For async failures, reports should identify the awaited event ID, how many messages consumers received, and the assertion timeout.

**Observability is only evidence.** Never make a test pass just because logs contain "success"; assert state/results/side effects matching the contract.

## 25. Practical Example: Designing a Component Test for Ordering

### 25.1. Business Requirements

Endpoint **POST /orders** accepts:

~~~json
{
  "sku": "sku-1",
  "quantity": 2
}
~~~

Contract:

- When quantity > 0 and Inventory reserves stock successfully, return 201 with orderId.
- Persist order in the database.
- Create an OrderCreated outbox event in the same transaction.
- If Inventory reports out of stock, return the appropriate business error and create no order.
- If Inventory times out, return an unconfirmed status per contract; do not assume reservation failed if downstream may have processed it.
- Every reserve command carries a requestId/idempotency key to control duplicates.

### 25.2. Setup

~~~text
Test runner
  ├─ Start PostgreSQL Testcontainer
  ├─ Run migrations
  ├─ Start Inventory stub server at random port
  ├─ Start Order Spring Boot at random port
  └─ Configure:
       inventory.base-url = stub URL
       datasource.url = container URL
       clock = fixed clock
       event delivery = test outbox mode
~~~

### 25.3. Success Test

**Arrange:**

- Inventory stub returns 200 with a valid reservationId.
- Empty DB.
- Fixed requestId.

**Act:** POST /orders.

**Assert:**

1. HTTP 201, valid response schema.
2. One order row committed with exact sku/quantity.
3. One OrderCreated outbox record with matching orderId/requestId.
4. Inventory stub received exactly one reserve call containing requestId.
5. No credentials or sensitive payloads in logs.
6. Test does not depend on external services.

### 25.4. Inventory Out-of-Stock Test

**Arrange:** Stub returns a valid OUT_OF_STOCK result per contract.

**Assert:**

- HTTP status and response match business conventions.
- No new order row.
- No OrderCreated outbox event.
- Payment is not called.
- Metric/outcome classified as business rejection rather than infra error if specified by contract.

### 25.5. Inventory Timeout Test

**Arrange:** Stub delay exceeds HTTP client timeout.

**Assert:**

- Order request finishes within a reasonable deadline.
- No confirmed order written while reservation outcome is unknown.
- Retries do not exceed policy.
- Response indicates an appropriate status, promising neither "out of stock" nor "reserved."
- Observability records timeout/correlation ID.
- If the design includes reconciliation, emit PENDING/UNKNOWN status for follow-up reconciliation.

### 25.6. Concurrent Idempotency Test

**Arrange:** Two requests with the same idempotency key and payload sent near-simultaneously to the real Order service.

**Assert:**

- Not two independent orders when the contract requires one operation.
- Real DB constraints/locking protect against races.
- Outbox events do not create uncontrolled duplicate side effects.
- Clients receive consistent results.
- Transaction behavior is verified via the test DB rather than a single-threaded fake.

### 25.7. Inventory Contract Test

Separate from the component suite:

- Consumer Order publishes contracts for the reserve request and required responses.
- Provider Inventory runs verification against controlled data states.
- Gate deployment when candidate provider versions are incompatible.

When both component tests and provider verification pass, confidence is much higher than stubbing solely against Order-invented fixtures.

## 26. Evaluating Whether a Test Is Valuable

Before adding a new test, answer:

1. **Which failure mode does it catch?** Bad logic, serialization, DB constraint, timeout, or contract mismatch?
2. **What is the SUT?** Function, service instance, adapter, provider, or full system?
3. **Which boundaries must be real?** If testing SQL dialect, use PostgreSQL; if testing a domain rule, do not.
4. **Which dependencies need control?** HTTP stubs, clock, fake repository, local JWKS, broker container?
5. **Where are outcomes observed?** Return value, HTTP response, database, events, outbound requests?
6. **What keeps the test deterministic?** IDs, time, seeds, concurrency, cleanup?
7. **On failure, does it point to a bug in the SUT?** Or merely changing shared staging?
8. **Could it miss a provider mismatch?** If so, add contract verification.
9. **Are run and maintenance costs proportional to risk?** Avoid redundant E2E tests.
10. **Can it run safely in parallel in CI?** Without leaking requests, data, or credentials.

A test is meaningful when it detects a specific class of bugs and provides traceable evidence.

## 27. Common Mistakes

**Mistake 1 — Mocking everything and calling it an integration test.** Fails to check protocols, queries, migrations, or real configuration.

**Mistake 2 — Using shared staging as a dependency for all unit/component tests.** Results depend on deploys, data, quotas, and network.

**Mistake 3 — Letting tests make unintended network requests.** Can accidentally alter other environments; enforce a default-deny/allowlist boundary.

**Mistake 4 — Faking the DB and concluding transactions are right.** A fake Map does not replicate locks, rollbacks, isolation, or constraints.

**Mistake 5 — Testing only 200 responses.** The hardest and costliest bugs usually lie in timeouts, duplicates, retries, partial commits, and provider mismatches.

**Mistake 6 — Verifying every minor call on mocks.** Normal refactoring breaks tests even when contracts hold.

**Mistake 7 — Stubbing bodies from unverified assumptions.** Provider changes schema while consumer tests stay green; contracts are needed.

**Mistake 8 — Using long Thread.sleep to await async work.** Slow, flaky, and does not prove actual conditions.

**Mistake 9 — Not controlling clocks and IDs.** Tests depend on date/time, deadlines, time zones, or random seeds.

**Mistake 10 — Reusing DB data, queues, and static state across tests.** Test order or parallelism alters outcomes.

**Mistake 11 — Disabling security filters across all API tests.** Endpoints can be exposed without the suite noticing.

**Mistake 12 — Asserting only HTTP status without checking DB/event/outbound side effects.** Returning 201 does not prove the transaction was correct.

**Mistake 13 — Missing idempotency/race tests.** Network retries create duplicate transactions.

**Mistake 14 — Treating a timeout as certainty that downstream did nothing.** The outcome may be unknown; reconciliation or idempotency is required.

**Mistake 15 — Using production data or tokens in tests.** Creates security risks, permission violations, and real-environment impact.

**Mistake 16 — Seeing flaky tests and increasing timeouts indefinitely.** Masks state/concurrency/network causes and makes the suite progressively slower.

**Mistake 17 — Too many E2E tests while lacking unit/integration.** Hard to cover failure modes and hard to find root causes.

**Mistake 18 — Running contract verification against the wrong version.** Passing evidence is not tied to the artifact actually deployed.

## 28. Practice Exercises

### Exercise A — Choosing a Test Double

OrderService calculates totals from an item list. It calls PriceCatalogClient to fetch unit prices. You need to test coupon application rules, discount caps, and rounding.

**Question:** Are real PostgreSQL or a real Price Service needed?

**Solution direction:** Unit tests can use a fake/stub PriceCatalogClient returning fixed prices. Add assertions on totals and rounding. Add separate HTTP client adapter/contract tests to verify out-of-process price mapping.

### Exercise B — False Alarms from Shared Dependencies

Order tests occasionally fail with 503 because Inventory staging is being deployed by another team. Order code did not change.

**Question:** What makes PR tests more reliable?

**Solution direction:** Use a local HTTP stub with fixtures for responses/timeouts; keep a separate E2E/smoke suite on the real integrated environment. Contract verification reduces fixture drift from the provider.

### Exercise C — Database Constraints

Two concurrent requests with the same idempotency key create two orders because the application's check-then-insert is not atomic.

**Question:** Which test level catches this?

**Solution direction:** Integration test with a real DB, unique constraints, and concurrent requests. Single-threaded fake repositories struggle to reproduce races; the application must handle duplicate conflicts per contract.

### Exercise D — Duplicate Messages

A consumer handles OrderCreated, sends an email, and acks. The broker redelivers the event because the ack was lost.

**Question:** What to test and how to avoid sending the email twice?

**Solution direction:** Unit test the handler with duplicate events, integration test broker ack/retry, and design idempotency/dedup at the side-effect boundary. A fake counting sends is just a first step; check crashes/concurrency according to risk.

### Exercise E — Contract Mismatch

Order's stub returns field availableQuantity, while production Inventory has renamed it to stockCount.

**Question:** Why did unit/component tests still pass, and what is missing?

**Solution direction:** The Order-maintained stub drifted from the provider. Add consumer/provider contract verification running against the corresponding provider build; when schemas change, gate deployments on breaking changes.

### Exercise F — JWT Security

Unit tests for OrderApplicationService pass with actorId=admin, yet the HTTP endpoint lacks JWT audience validation.

**Question:** What test is missing?

**Solution direction:** Security integration tests traversing HTTP filters with a local signing key/JWKS and a wrong-audience token; it must receive 401/403 per policy instead of reaching business logic.

### Exercise G — Timeouts and Uncertain Transactions

A Payment HTTP request times out after 500 ms; Payment may already have charged the card. Order retries using a new requestId.

**Question:** What is the problem and how do you test it?

**Solution direction:** Risk of duplicate payment. Require a stable idempotency key, status lookup/reconciliation, HTTP stubs/fakes simulating "side effect performed but response lost," and integration tests verifying no second side effect occurs.

## 29. Testing Strategy Implementation Checklist

### Test Structure

- [ ] SUT and clear boundaries defined for each test type.
- [ ] Unit tests focus on domain/application behavior with appropriate fakes/mocks/stubs.
- [ ] Service/component tests run the real service with controllable external dependencies.
- [ ] Integration tests use real DB/broker/cache engines when semantics matter.
- [ ] Contract tests connect consumer expectations with provider verification.
- [ ] E2E tests focus on business flows genuinely requiring multiple services.
- [ ] Test types do not merely repeat the same happy path.

### Reproducibility

- [ ] No reliance on shared staging for tests requiring isolation.
- [ ] Clocks, IDs, random seeds, and configs are controlled.
- [ ] Test data is small, independent, and self-cleaning.
- [ ] Ports/schemas/queues are isolated during parallel runs.
- [ ] Async assertions await conditions rather than arbitrary sleeps.
- [ ] No requests hit production or use real secrets; test fixtures are sanitized.

### Failure Modes

- [ ] HTTP 4xx/5xx, timeouts, malformed responses, and network failures.
- [ ] Retry/backoff, Circuit Breakers, Bulkheads, and degraded outcomes per policy.
- [ ] DB transactions, constraints, rollbacks, races/idempotency.
- [ ] Broker duplicates, retries, ordering, DLQ, and serialization.
- [ ] Security 401/403, issuer/audience/signature, tenant isolation.
- [ ] Contract compatibility with deployed provider versions.

### CI and Evidence

- [ ] PR pipelines run fast tests first, integration/contract as appropriate.
- [ ] Test reports tie to commits/artifacts and dependency versions.
- [ ] Logs/traces aid diagnosis without leaking credentials/PII.
- [ ] Flaky tests have owners, root causes, and remediation plans.
- [ ] Smoke/E2E checks verify real wiring before or after deployment.
- [ ] Pipelines distinguish code failures from infrastructure failures so teams respond appropriately.

## 30. Summary

**Testing services independently with controlled dependencies** keeps microservices isolated enough for fast, reproducible, and diagnosable results, while still verifying the exact places where integration bugs occur.

- **Use fakes/mocks/stubs** to control collaborators at the unit level and verify business rules.
- **Use HTTP/gRPC stub servers** to check serialization, network clients, and dependency failure cases.
- **Use real databases/brokers/containers** to verify transactions, migrations, acks, concurrency, and semantics mocks cannot faithfully replicate.
- **Use consumer/provider contract tests** to prevent consumer fixtures from diverging from real providers.
- **Use selective E2E tests** to confirm routing, trust, deployment, and cross-service business flows.

The core point is not "mock as much as possible," but **choosing boundaries aligned with what you want to prove, controlling inputs/dependencies, and preserving reproducible evidence**. A trustworthy test states precisely *which behaviors were proven*, *what remains unproven*, and *which test layer is suited to verify the rest*.
