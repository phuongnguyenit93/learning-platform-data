# Testing Cross-Service Flows Without Depending on Shared Environments

> **Context:** Software Design Architecture → System Architecture → Microservices → Testing Strategy. This article presents how to test business flows spanning multiple microservices by controlling each test's boundaries, data, and dependencies, achieving repeatable results on developer machines and in CI without waiting for a shared staging/integration environment to always be available.

## 1. Why Do Shared Environments Become a Bottleneck?

An order placement operation may traverse API Gateway → Order Service → Inventory Service → Payment Service → message broker → Notification Service. Each service has its own database, deployed version, configuration, and development cadence. If every test case calls into shared staging, a test failure can originate from any link in the chain, even when the newly changed code is completely correct.

Common problems:

- **Waiting on deployment schedules:** the Order team must wait for Inventory, Payment, or infrastructure to deploy a new version before testing.
- **Drifting data state:** test A deducts stock, test B creates an order with a colliding ID, a background job already processed messages from a prior run.
- **CI collisions:** two pull requests share the same account, tenant, queue, topic, or database and corrupt each other's fixtures.
- **Flaky tests:** on the same commit, sometimes passing and sometimes failing due to networking, VPN, quotas, feature flags, caches, or another service restarting.
- **Inability to inject intentional faults:** you cannot force staging Payment to return 503, time out after committing a transaction, or send duplicate webhooks without disrupting others.
- **Slow feedback:** having to build/deploy multiple services, wait for pods to become ready, and clean data before each test cycle.
- **Hard to assign ownership:** an HTTP 500 in E2E could be a logic bug in Order, a schema issue in Inventory, config secrets, RBAC, or the broker.

**Goal:** shift most business and contract testing into self-controlled scopes (unit, component, integration, contract), keeping only a few workflow/deployed smoke tests to catch real interaction and infrastructure risks. This speeds up feedback while preserving confidence in distributed correctness.

## 2. What Is Independent Testing?

An independent test does not rely on pre-existing state in a shared environment. It satisfies:

1. A clear **system under test (SUT)**: one service, a group of services, or a workflow.
2. Every dependency is either a real component started by the test or a test double with explicitly defined behavior.
3. Artifact versions, schema migrations, contracts, and fixtures can be pinned for reproducibility.
4. Test data is self-created and cleaned up within owned scope; no reliance on pre-existing staging users/orders.
5. Time, timeouts, retries, random IDs, feature flags, and simulated faults are controlled.
6. Can run in parallel without mutating another test case's state.
7. On failure, output contains enough detail to distinguish business logic, contract, serialization, transaction, messaging, and infrastructure bugs.

**Independence does not mean mocking everything.** Real PostgreSQL, Kafka, or Redis can run in ephemeral containers owned by the test. Conversely, calling a real Payment Provider just to test Order's 409 handling policy is usually unnecessary; a stub with deterministic responses is faster and less noisy.

## 3. Choosing Test Levels by the Risk to Catch

| Level | What Runs for Real | Commonly Substituted Dependencies | Objective |
| --- | --- | --- | --- |
| Unit | One class/function and business rules | Fake or mock repositories/clients | Validation, calculations, state transitions |
| Component | One microservice with real HTTP/API and wiring | External HTTP/gRPC downstreams | Request → processing → persist state → outbound behavior |
| Integration | Service + real database/broker/cache | Services outside SUT | SQL, migrations, transactions, serializers, offset/ack |
| Consumer contract | Client code with contract mock | Real provider | Consumer sends requests and handles responses per contract |
| Provider verification | Real provider implementation and test state | Provider's external dependencies | Provider satisfies published contracts |
| Workflow/slice | A small group of real services and ephemeral dependencies | Out-of-scope providers | Are multi-service interactions and states right? |
| Deployed smoke/E2E | Real artifacts and deployment platform | Few or none, per goal | DNS, ingress, TLS, IAM, service discovery, config |

Do not require every test case to be E2E. A unit test catches a tax calculation bug faster and more accurately than booting the whole system. A real PostgreSQL integration test is more trustworthy than a mock repository when checking locking and migrations. A consumer contract catches Inventory API drift before Order and Inventory ever meet in staging.

A **test oracle** is a clear pass/fail condition. In a component test, you can verify Order sent the right request to an Inventory stub; to prove real Inventory actually deducted stock, you need a workflow test running real Inventory or tests owned by Inventory.

## 4. Sample Problem: Creating an Order and Paying

~~~text
Client
  |
  v
API Gateway
  |
  v
Order Service ----------> Inventory Service
  |                              |
  +--------------------------> Payment Service
  |                              |
  |                        External Payment Provider
  |
  +--> Order DB
          |
          +--> Outbox --> Kafka/RabbitMQ --> Notification Service
~~~

A business scenario:

- **Given:** SKU-001 has 5 items, Payment accepts authorization, no command has used idempotency key K-001.
- **When:** client sends POST /orders with SKU-001, quantity 2, key K-001.
- **Then:** API returns response per contract; Order reaches valid status; reservation and payment have no duplicate side effects; events are recorded/published per design guarantees.

Three suitable levels:

**Order Component Test:** run real Order + ephemeral PostgreSQL; Inventory/Payment return responses from WireMock. Verify requests, DB, outbox, and Order error handling.

**Workflow Slice Test:** run real Order + Inventory, each with its own DB, ephemeral broker; Payment Provider is stubbed. Verify reservation and Order status consistency.

**Deployed Smoke Test:** run real images on Kubernetes/managed platform; verify ingress, identity, routing, certificates, config, and one primary flow. Do not use smoke tests for hundreds of data variants already covered by component/contract tests.

## 5. Self-Controlled Component Test Architecture

~~~text
              Test Runner (JUnit/pytest)
                        |
                        | HTTP
                        v
                 Real Order Service
                  /           \
                 v             v
           PostgreSQL      Outbound HTTP Client
           test container      /           \
             + migration      v             v
             + outbox       Inventory     Payment
                            WireMock      WireMock
                               \             /
                              Contract fixtures
~~~

Recommended lifecycle:

1. Generate a run ID, choose image/container versions and suite timeout.
2. Start database, broker if needed, and stubs on dynamic ports.
3. Run migrations and load runtime config before the service accepts traffic.
4. Seed minimal data, register stubs for the test case.
5. Start or build SUT context, wait for readiness.
6. Send request or publish message to start workflow.
7. Assert API response, durable state, outbox/messages, and required interactions.
8. If async processing exists, wait for final state via condition polling with a deadline.
9. On failure, save reports, structured logs, and redacted request journals.
10. Stop consumers/processes, clean up resources owned by the test run.

When tests own all resources, multiple PRs can run concurrently without deleting each other's data. If a suite reuses a broker/container to save startup time, tests inside must still isolate topics/schemas/IDs.

## 6. Designing Test Seams Without Altering Business Paths

URLs, connection strings, and feature flags should be injected via configuration. For example:

~~~text
Production:
  INVENTORY_URL=https://inventory.internal
  PAYMENT_URL=https://payment.internal
  DB_URL=jdbc:postgresql://orders-db/orders

Component test:
  INVENTORY_URL=http://127.0.0.1:<inventory-port>
  PAYMENT_URL=http://127.0.0.1:<payment-port>
  DB_URL=jdbc:postgresql://<container-host>:<mapped-port>/orders_test
~~~

Services can use interfaces and adapters:

~~~java
public interface InventoryClient {
    Reservation reserve(String sku, int quantity, String idempotencyKey);
}

public final class PlaceOrderService {
    private final InventoryClient inventory;
    private final OrderRepository orders;

    public PlaceOrderService(
        InventoryClient inventory, OrderRepository orders
    ) {
        this.inventory = inventory;
        this.orders = orders;
    }

    public Order place(PlaceOrder command) {
        Reservation result = inventory.reserve(
            command.sku(), command.quantity(), command.idempotencyKey()
        );
        if (!result.accepted()) {
            throw new OutOfStockException(command.sku());
        }
        return orders.create(command);
    }
}
~~~

Unit tests inject a fake InventoryClient; component tests use the real HTTP client pointing to a stub; workflow tests point to the real Inventory Service. Business logic never changes. **Avoid branches like `if (env == test)` returning fake success or disabling authorization/transactions**, because the tested path would differ from production.

## 7. Stubs, Mocks, Fakes, and Real Services

| Tool / Approach | Well Suited For | Watch Out For |
| --- | --- | --- |
| HTTP stub | Success, out-of-stock, timeout, 503 responses | Stubs can drift from real provider |
| Mock | Verifying a mandatory interaction | Tests overly tied to implementation details |
| Stateful fake | Unit tests of simple state sequences | Fakes becoming inaccurate clones of production |
| Contract mock | Consumer tests using versioned artifacts | Covers only described interactions |
| Provider verification | Verifying real implementation against contracts | Does not test production networking/IAM |
| Real DB/broker container | SQL, migrations, transactions, offset/ack | Startup overhead, requires isolation |
| Real service in slice | True inter-service integration | Heavier suite, harder to pinpoint faults |

Stubs should be strict: requests with wrong endpoints/methods/headers/bodies must fail loudly, not return 200 by default for any URL. Include responses for error codes and latencies per contract. Do not re-implement all reservation/payment logic inside a stub; if you need to prove that logic, run the service that owns it.

## 8. Consumer-Driven Contract Testing

HTTP integrations between two teams often change independently. Consumer-driven contracts (CDC) decouple compatibility verification from staging deploy schedules:

~~~text
Order consumer
    |
    +-- describes requests/responses Order uses
    +-- runs consumer tests against contract mock server
    +-- publishes versioned contract artifact
                               |
                               v
Inventory provider
    |
    +-- runs real implementation in test context
    +-- seeds corresponding provider state
    +-- verifies interactions from active contracts
    +-- publishes verification result
                               |
                               v
Compatibility gate prior to deploy
~~~

You can use Pact, Spring Cloud Contract, or an equivalent solution. Core condition: **both sides share a single contract artifact**; do not just write two independent sets of mocks.

An illustrative interaction:

~~~http
POST /reservations HTTP/1.1
Content-Type: application/json

{"sku":"SKU-001","quantity":2,"idempotencyKey":"K-001"}
~~~

In-stock response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"reservationId":"res-001","accepted":true}
~~~

Out-of-stock response:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{"code":"OUT_OF_STOCK","available":0}
~~~

Contracts must clearly state methods/paths, required headers, schemas, data types, nullable/optional fields, response codes, error mappings, and provider states. If the API has versioning or idempotency semantics, include them in the contract when relevant.

### Rolling deployments and compatibility matrices

| Consumer | Provider | Condition |
| --- | --- | --- |
| Order v1 | Inventory v1 | Running baseline |
| Order v1 | Inventory v2 | New provider still serves old consumer |
| Order v2 | Inventory v1 | New consumer deploys only if old provider satisfies |
| Order v2 | Inventory v2 | Target post-rollout state |

Only combinations that can actually coexist need gating. Adding optional fields is usually easier to keep compatible than renaming required fields or changing enums without a transition window. **Passing contracts do not prove SLOs, throughput, TLS, or deployed access permissions**; those belong to other suites.

## 9. Spring Boot + Testcontainers + WireMock Example

With Spring Boot 3, JUnit 5, PostgreSQL Testcontainers, and WireMock, you can boot the real service alongside an ephemeral PostgreSQL instance and inject stub URLs into HTTP clients. Endpoint and property names below are illustrative and must match the actual application.

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.*;
import static org.assertj.core.api.Assertions.assertThat;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.*;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class PlaceOrderComponentIT {
    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine");

    static final WireMockServer inventory =
        new WireMockServer(wireMockConfig().dynamicPort());

    static final WireMockServer payment =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        inventory.start();
        payment.start();
    }

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
        registry.add("clients.inventory.url", inventory::baseUrl);
        registry.add("clients.payment.url", payment::baseUrl);
    }

    @Autowired TestRestTemplate http;

    @BeforeEach
    void registerStubs() {
        inventory.resetAll();
        payment.resetAll();

        inventory.stubFor(post(urlEqualTo("/reservations"))
            .willReturn(okJson(
                "{\"reservationId\":\"res-001\",\"accepted\":true}"
            )));
        payment.stubFor(post(urlEqualTo("/authorizations"))
            .willReturn(okJson(
                "{\"authorizationId\":\"auth-001\",\"status\":\"APPROVED\"}"
            )));
    }

    @Test
    void createsOrderWhenDependenciesAccept() {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);

        String body = """
            {"commandId":"cmd-001","sku":"SKU-001","quantity":1}
            """;
        ResponseEntity<String> response = http.postForEntity(
            "/orders",
            new HttpEntity<>(body, headers),
            String.class
        );

        assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();
        inventory.verify(1, postRequestedFor(urlEqualTo("/reservations")));
        payment.verify(1, postRequestedFor(urlEqualTo("/authorizations")));

        // In a real project: assert Order state in DB,
        // outbox records, and idempotency when re-sending the command.
    }

    @AfterAll
    static void stopStubs() {
        inventory.stop();
        payment.stop();
    }
}
~~~

The example assumes Order Service genuinely exposes POST /orders and uses the injected properties. Synchronize dependency versions, DB migrations, test state resets, client configurations, and lifecycles. Because HTTP tests execute on another server thread, `@Transactional` on the test method **does not automatically roll back that request's transaction**.

If running multiple test classes in parallel, do not share one WireMockServer and call resetAll across classes; test cases would wipe each other's stub mappings. Create separate servers, isolated fixtures, or configure non-parallel execution for un-isolated parts.

### Simulating 503 and timeouts

A separate test can swap Payment's response to:

~~~java
payment.stubFor(post(urlEqualTo("/authorizations"))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"code\":\"TEMPORARY_UNAVAILABLE\"}")));
~~~

Expectations depend on business rules: Order must hold a safe status, never mark paid without confirmation, perform bounded retries, and trigger reconciliation/compensation if required by design. You can simulate slow responses or drop connections to test client timeouts. What matters is **asserting outcomes**, not just counting mock method invocations.

## 10. Why Use Real Databases in Integration Tests?

H2 and mock repositories do not faithfully reproduce PostgreSQL/MySQL regarding SQL dialects, locking, isolation levels, constraints, transactions, and migrations. If the application runs production on PostgreSQL, a PostgreSQL container of the same major version running real migrations catches integration bugs mocks miss.

Test DB requirements:

- Migrations auto-run and finish before SUT accepts traffic.
- Dedicated schema/DB or explicit per-test-case cleanup strategy.
- Small, deterministic seed data.
- Assertions verifying durable state when required.
- Resource limits/timeouts to prevent hung containers.
- Never use shared production/staging credentials.

When tests send HTTP over RANDOM_PORT, application transactions do not sit inside a test transaction; clean up or recreate the database so subsequent tests are unaffected. For async consumers, wait until processing completes before truncating or destroying state.

## 11. Message Brokers and Testing Asynchronous Flows

When Order creates an outbox event and the publisher sends to Kafka/RabbitMQ, mocking send() only verifies the call, not serialization, partition keys, topics, acks, offsets, consumer deserialization, or redelivery.

~~~text
Real Order Service
      |
      v
Order DB + Outbox (ephemeral PostgreSQL)
      |
      v
Real Publisher
      |
      v
Kafka/RabbitMQ container
      |
      v
Real Consumer / Test Consumer
      |
      v
Assert event + business side effect
~~~

With Kafka, each run uses its own topic or named namespace and dedicated consumer group ID. Ensure the consumer is subscribed/assigned before emitting records if the test expects receiving from that point; control offsets. With RabbitMQ, isolate queues/exchanges/vhosts or use separate broker containers; prevent unacked/redelivered messages from old tests from polluting runs.

An event contract might look like:

~~~json
{
  "eventId": "evt-001",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "occurredAt": "2026-11-12T02:00:00Z",
  "aggregateId": "ord-001",
  "correlationId": "flow-001",
  "data": {
    "orderId": "ord-001",
    "amount": 125000,
    "currency": "VND"
  }
}
~~~

Test schemas, field types, keys/headers, version compatibility, and how consumers handle missing/unknown fields. If using Avro/Protobuf/schema registry, test with the matching compatibility config. Old events remaining in the broker may be processed by newer consumers after rollout.

## 12. Outbox, Replay, and Idempotency

A reliable event-driven workflow should verify:

1. Writing Order and outbox in the same transaction when using transactional outbox.
2. Publisher only marks sent after receiving broker confirmation.
3. If the publisher crashes after sending yet before updating outbox status, the message may be re-emitted.
4. Consumer only acks/commits after critical side effects complete per contract.
5. When the same eventId is delivered twice, no duplicate business effect occurs if policy requires idempotency.
6. Poison messages have a retry budget, delayed retry, or DLQ—never looping infinitely.
7. Out-of-order events do not revert an aggregate to an older state when version/sequence guards exist.

Never claim exactly-once delivery merely because retries or transactions exist. With at-least-once messaging, tests can prove **effectively-once business effects** via deduplication/idempotency while the broker still delivers multiple times.

## 13. Data, Time, and Determinism

### Scoped seeding and cleanup

| Resource | Isolation | Notes |
| --- | --- | --- |
| DB | Separate container/schema/database | Never truncate someone else's data |
| Kafka | Topic + consumer group per run ID | Avoid offsets/messages from prior runs |
| RabbitMQ | Dedicated queue/exchange/vhost | Requeues/acks must be controlled |
| Redis | Key namespace/prefix or dedicated instance | Never FLUSHALL on shared Redis |
| Object storage | Dedicated bucket/prefix | Cleanup strictly within owned scope |
| HTTP stubs | Dedicated server/mappings/journal | Do not reset across test cases |
| Feature flags | Dedicated snapshot/fake config | Avoid unexpectedly changing staging flags |
| Test accounts | Dedicated tenant and quota | Never share one test user across all CI |

Each test builds fixtures from minimal data without needing prior tests to run first. You can combine runId + scenarioId + entityId and log them on failure. If randomness is needed, use a controlled seed and record it in reports.

### Eventual consistency

Do not use fixed sleeps just to wait for messages. Wait for a bounded condition:

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        var actual = orderClient.getStatus(orderId);
        assertThat(actual).isEqualTo("PAID");
    });
~~~

Example using Awaitility; timeouts must fit the test budget. An async test should verify the **final state** and log the last observed state on deadline expiry, rather than checking immediately after receiving HTTP 202 Accepted and failing randomly.

### Clocks and schedulers

For stock hold expirations, token expiry, retry schedules, or end-of-day logic, inject a fixed Clock/virtual scheduler instead of relying on wall-clock time:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2026-11-12T02:00:00Z"),
    ZoneOffset.UTC
);
OrderExpiryPolicy policy = new OrderExpiryPolicy(fixed);
~~~

Distinguish container startup deadlines, HTTP timeouts, and eventual consistency wait windows. Do not crank all timeouts up indefinitely when a suite flakes.

## 14. Failure Matrix for a Cross-Service Flow

| Scenario | Expectation to Verify |
| --- | --- |
| Inventory has sufficient stock | Valid reservation created, proceed to Payment |
| Inventory 409 out of stock | Do not call Payment, return right business error |
| Inventory timeout | Bounded timeout/retry, no hung threads |
| Inventory sustained 503 | Fail fast or move to pending per policy |
| Payment declined | Order not marked PAID; compensate if required |
| Payment accepted yet client times out | Idempotency + reconciliation, no double charge |
| Broker temporarily unavailable | Outbox retains events; retries succeed later |
| Duplicate event delivery | Consumer does not duplicate business effects |
| Consumer crashes before commit | Safe replay |
| Event schema/version mismatch | Contract tests detect incompatibility |
| Poison message | Bounded retries and appropriate DLQ |
| Out-of-order events | Do not overwrite newer state with older state |
| Missing or invalid API auth | Accurate 401/403, no authorization bypass |
| Very slow dependency | Deadlines, bulkheads, load shedding operate |

You do not need to implement every scenario as E2E. Component stubs test HTTP errors; broker integration tests test replay/ack; workflow slices verify sagas/compensation with real services; deployed smoke tests verify real networking/identity.

### Idempotency under uncertain outcomes

A crucial test case is when the provider **processed the payment** yet the response timed out. Blindly retrying with a new key can create a second transaction. Tests should simulate a lost response, resend with the same idempotency key, query status/reconciliation, and assert a single business effect. An HTTP timeout does not prove the provider never processed the transaction.

## 15. Ephemeral Environments for Groups of Real Services

**Testcontainers/Docker Compose** suits a single service or small slice on laptops/CI. Pros: launches DB/broker/stub containers, injects ports, and provisions dedicated resources; no cluster needed for a component test.

~~~yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: orders_test
      POSTGRES_USER: test
      POSTGRES_PASSWORD: test-password-only
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U test -d orders_test"]
      interval: 2s
      retries: 20

  inventory-stub:
    image: wiremock/wiremock:3
    ports:
      - "8080"

  order-service:
    image: example/order-service:test
    environment:
      JDBC_URL: jdbc:postgresql://postgres:5432/orders_test
      INVENTORY_URL: http://inventory-stub:8080
    depends_on:
      postgres:
        condition: service_healthy
~~~

This manifest is illustrative; images, config variables, and fixtures must match your project. Never publish fixed host ports in CI if multiple jobs run in parallel. `depends_on` manages declared startup ordering/health conditions, not automatically guaranteeing the real Order API is ready.

**Ephemeral Kubernetes namespaces per PR** suit verifying ingress, mTLS/service mesh, identity, network policies, or chart/deployment behaviors. Create a namespace per run ID, deploy target services, inject stubs and temporary data, run test Jobs, archive reports, and delete the namespace with TTL/cleanup.

**Note:** a dedicated namespace is not independent if all namespaces still call a shared database, Redis, Kafka topic, secret, or provider sandbox. Isolation must cover the entire dependency graph, not just the namespace name.

## 16. Organizing CI/CD

A suggested pipeline:

~~~text
PR
 |
 +--> Compile, lint, static checks
 +--> Unit tests
 +--> Component tests (PostgreSQL + strict stubs)
 +--> Consumer/provider contract checks
 +--> Targeted workflow slice tests
 |
 v
Merge gate
 |
 v
Build/publish immutable artifact digest
 |
 v
Deploy environment
 |
 +--> Deployed smoke: ingress + auth + config + critical flow
 +--> Health/SLO rollout checks
 |
 v
Promote / rollback per policy
~~~

Independent suites can run in parallel. Contract verification must cover consumer/provider versions that can coexist, not solely the latest build. If a failure stems from a changed schema field, report the exact interaction and provider version; never emit a generic "staging failed."

Pin image digests/versions, config revisions, and test fixture revisions for reproducibility. Cache image layers for speed, but never cache **dirty data state** across runs. Enforce deadlines, quotas, and cleanup/finalizers even if CI is cancelled.

## 17. Security of Test Dependencies

Never use production credentials or real customer data in local/CI integration tests. Generate synthetic data and use dedicated least-privilege, short-lived secrets.

Separate two check types:

- **Application security:** missing/invalid tokens, insufficient scopes, tenant isolation, service-to-service auth, logs free of leaked secrets. Local issuers or test identities may be used, provided authorization paths execute for real.
- **Deployment security:** real RBAC/IAM, workload identity, TLS/mTLS, network policies, ingress, and secret mounts. Check in ephemeral namespaces or deployed smoke tests.

Never enable a global "test mode" bypassing auth and conclude the flow is protected. If a logic test uses a fake identity for speed, run separate security tests exercising real authentication mechanisms.

## 18. Flaky Tests: Diagnosing by Root Cause

| Cause | Symptom | Solution |
| --- | --- | --- |
| Shared state | Passes alone, fails in parallel | Dedicated DB/topic/tenant |
| Timing/async | Passes locally, fails on slow CI | Await condition + readiness + deadline |
| Test order dependency | Fails when run order changes | Dedicated fixture per test |
| Cross-test stub reset | Mappings disappear unexpectedly | Dedicated stub scope or non-parallel |
| Contract drift | Stubs pass, real provider fails | CDC + provider verification |
| Clock/timezone | Fails at month-end, DST | Inject Clock, use UTC |
| Floating image tags | Same code, dependency changed | Pin image/version |
| Cleanup race | Consumer writes after DB wiped | Wait for completion, stop consumers before cleanup |
| Resource pressure | Multiple containers cause timeouts | CPU/RAM quotas and concurrency budgets |
| Overstrict mocks | Valid refactoring still fails | Assert contracts and outcomes |
| Retry masking | CI rerun turns green without understanding failure | Save first-failure reports, track flake rate |

Never fix flaky tests with long sleeps or infinite timeouts. Find the exact resource, timing, or test ownership interference.

## 19. When Are Deployed Environment Tests Still Needed?

Component/contract tests may miss:

- Misconfigured ingress routing, DNS, service discovery, or service mesh mTLS.
- Wrong Kubernetes service accounts/RBAC/secret injection.
- ConfigMaps/environment/feature flags differing from test harnesses.
- Quotas on managed DBs/brokers or external provider sandboxes.
- Rolling deployments running two incompatible service versions concurrently.
- Network policies/firewalls, truststores, and certificate expiry.
- Runtime scaling/cold-start/connection budgets under real load.

Thus, keep a few deployed smoke/E2E tests checking these risks post-release alongside metrics/SLOs and rollback capability. **Never force every PR through a shared staging environment for every business variant.**

## 20. Reference Test Matrix

| ID | Test Type | Dependencies | Oracle |
| --- | --- | --- | --- |
| U01 | Unit | Fake Inventory | Out-of-stock creates no Order |
| U02 | Unit | Fake clock/retry | Retries stay within budget |
| C01 | Component | Postgres + WireMock | Creates Order, saves state, sends right outbound calls |
| C02 | Component | Postgres + WireMock | Safely handles Payment 503 |
| C03 | Component | Postgres + WireMock | Duplicate idempotency key does not double charge |
| I01 | Integration | Postgres + Kafka | Outbox emits records and updates status |
| I02 | Integration | Broker + consumer + DB | Replay does not duplicate business effects |
| CT01 | Contract | Order/Inventory | Request/response compatible |
| CT02 | Contract | Producer/consumer events | Schema versions compatible |
| W01 | Workflow slice | Real Order + Inventory | Reservation and Order state consistent |
| W02 | Workflow slice | Real broker + services | Crash/retry/ack/compensation work properly |
| E01 | Deployed smoke | Real deployed artifacts | Ingress, TLS, auth, config, and happy path |

The matrix ensures each risk is verified at **the lowest level still able to catch the bug**, supplemented by real integration tests where needed.

## 21. Roadmap to Eliminate Shared Staging Dependency

1. **Inventory:** list tests hitting shared endpoints, runtimes, flake rates, owners, and what is actually verified.
2. **Externalize config:** replace hardcoded URLs with injected properties; support dynamic ports and test environments.
3. **Migrate to unit/component:** run real Order logic, DB containers, per-case HTTP stubs; self-seed/clean data.
4. **Add contracts:** consumers publish interactions, providers verify active versions; gate deploys on compatibility.
5. **Add async integration:** real brokers, event schemas, ack/commit, replay, DLQ, and idempotency.
6. **Build workflow slices:** run only the real services required to check critical cross-boundary transactions.
7. **Trim E2E:** keep smoke/performance/security/deployment checks without duplicating every component scenario.
8. **Standardize CI:** pinned artifacts, run IDs, quotas, fixtures, failure logs, cleanup/TTL, and local run instructions.

Proceeding flow-by-flow avoids rewriting the whole test suite at once. Each migrated test case must have a clear oracle and run independently on PRs.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling shared staging on every PR | Deploy queues and state drift | Self-contained component/contract tests |
| Mocking DB and broker too | Misses transaction/offset bugs | Real containers aligned with risk |
| Stubs without contract verification | Real API diverges from fixtures | CDC + provider verification |
| Sharing test accounts/orders/topics | Collisions in parallel runs | Run-scoped resources/IDs |
| Fixed host ports | Collisions across CI jobs | Dynamic ports/networks |
| Asserting only HTTP 200 | Misses durable state/outbox | Assert business outcomes |
| Sleeping to await async | Slow and flaky | Await condition/deadline |
| `@Transactional` on HTTP tests | Does not roll back server transaction | Dedicated DB/schema/cleanup |
| Skipping retry/replay tests | Duplicate side effects | Test idempotency/ack/commit |
| Ephemeral namespace sharing one DB | Still coupled to other environments | Audit dependency graph |
| Disabling auth to pass tests | Misses access control bugs | App security + deployed tests |
| Using `latest` image tags | Irreproducible tests | Pin digests |
| No cleanup on cancellation | Leaked resources/costs | TTL/finalizers |
| Using E2E for every edge case | Slow feedback, hard triage | Layered testing |

## 23. Implementation Checklist

- [ ] Each test case has a clear SUT and dependency boundary.
- [ ] Critical CI tests do not require special pre-existing state in shared staging.
- [ ] Stateful resources are provisioned/isolated per run or suite.
- [ ] Seed data, random seeds, clocks, and feature flags are reproducible.
- [ ] DB/broker integration uses real engines when semantics matter.
- [ ] HTTP stubs are strict, include error cases, and match contract versions.
- [ ] Consumer/provider contract verification runs in CI.
- [ ] Event schema/backward compatibility has dedicated tests.
- [ ] Timeouts, retries, duplicates, out-of-order, and idempotency tested by risk.
- [ ] Async assertions await state with deadlines rather than fixed sleeps.
- [ ] Parallel runs never share ports, groups, schemas, or cleanup targets.
- [ ] HTTP/DB/message assertions bind to business outcomes, not just mock calls.
- [ ] Test credentials never touch production; data is synthetic.
- [ ] Artifact/version/fixture metadata is recorded to replay failures.
- [ ] Resource cleanup runs even on pipeline cancellation; quotas/TTLs exist.
- [ ] Deployed smoke checks routing, IAM, TLS, config, and primary flows.
- [ ] Teams can run relevant suites locally with one clear command.

## 24. Frequently Asked Questions

**Does avoiding shared staging mean dropping E2E?**

No. You still need to test real platform risks, yet independent business/contract tests catch most bugs earlier. E2E should focus on what component/contract tests cannot verify.

**If we mock Inventory, how do we know Inventory still works?**

Consumer-driven contracts combined with provider verification. Consumer tests prove Order uses described interactions; provider tests run the real Inventory implementation to verify. Workflow slices can check business state across services.

**Should we pick Testcontainers or ephemeral Kubernetes namespaces?**

Testcontainers/Compose fit DB/broker/component tests and small slices, runnable locally. Ephemeral namespaces fit ingress, mTLS, workload identity, and deploying multiple real services. Pick by goal rather than defaulting to the heaviest tool.

**If Kafka events can arrive delayed, how do we test?**

Ensure consumer subscription/readiness, emit events with unique IDs, wait for final state using bounded polling, check schemas/keys/offsets per goal. Never use a fixed Thread.sleep hoping the consumer already ran.

**What if payment times out even though the provider processed it?**

That is an ambiguous outcome. Test retries with the same idempotency key, check provider status or reconciliation, and assert a single business side effect. Testing HTTP timeout alone is not enough.

**Why do component tests pass while production fails?**

Possible causes include DNS, IAM, secrets, TLS, deploy config, resource quotas, or actual running versions. Contract and component tests provide evidence for specific scopes; deployed smoke tests and monitoring cover the rest.

---

**Guiding Principle:** *Cross-service testing is reliable when each test controls its boundaries, data, time, and dependencies; inter-service contracts are verified with explicit versions; ephemeral real infrastructure is used wherever semantics matter; and full deployed environments focus strictly on deployment-specific checks.*
