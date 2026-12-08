# Splitting Unit, Component, Integration, and End-to-End Tests in Microservices

## 1. Problem to Solve

A microservices system is not just isolated Java methods. A user request may traverse an API Gateway, multiple services, databases, message brokers, caches, and partner APIs. A pricing calculation function may be right in a unit test while the endpoint returns incorrect JSON; the endpoint may pass with mocks while failing on PostgreSQL; all services may run fine individually yet users still cannot complete checkout because contracts or permissions between them are incompatible.

If you cram all verification into a huge end-to-end (E2E) suite, the pipeline easily becomes slow, flaky, and very hard to pinpoint which service caused a failure. If you only write unit tests, network boundaries, framework configuration, schemas, transactions, and the deployment process go unverified.

This lesson builds a **strategy for dividing testing responsibilities by scope and risk**:

- **Unit test:** proves small, isolated rules and behaviors, running very fast.
- **Component test:** proves a complete service at its own ingress/egress boundaries, usually replacing dependencies outside the service with stubs/fakes.
- **Integration test:** proves real interaction at one or a few technical boundaries such as PostgreSQL, Kafka, an HTTP client, authentication, or schema migration.
- **End-to-end test:** proves a critical business flow running across multiple components in a deployed environment.

There is no single absolute naming convention across every organization: some places call HTTP controller checks integration tests, while others call them component tests. In this article, **the scope and which dependencies are real vs. simulated** form the meaningful definition. Test class names should simply reflect the agreed convention clearly.

After this lesson, you will be able to place a defect at the appropriate test level, determine which tests must run on a pull request vs. before release, and design a high-confidence test portfolio without repeating the same scenario at every layer.

## 2. Map of Testing Levels

Example of an order placement flow:

```text
                       Client
                          |
                          v
                     API Gateway
                          |
                          v
                     Order Service
                     /      |      \
              PostgreSQL  Kafka  Payment Service
                                    |
                              Payment Provider
```

Each level observes a different part:

```text
UNIT
  OrderPricingPolicy.calculateTotal(...)
  [no HTTP, no DB, no broker]

COMPONENT
  HTTP request → Order Service → HTTP response
  [real service; payment/DB/broker can use controlled fakes]

INTEGRATION
  Order Repository ↔ real PostgreSQL
  Event Publisher ↔ real Kafka
  HTTP Adapter ↔ API mock server verifying protocol/contract

END-TO-END
  Client → Gateway → Orders → Payments → DB/broker → business outcome
  [critical deployed services; external parts simulated if needed]
```

The pyramid shape usually illustrates **many small tests at the base, few cross-system tests at the top**, though a fixed ratio is not mandatory. A practical strategy must be based on service structure, environment setup cost, and risk. A simple CRUD service needs more persistence/HTTP checks than a calculation library; a payment flow needs extra checks for idempotency and handling unknown outcomes.

## 3. Comparing Scope, Speed, and Defect Types

| Level | Observed Boundary | Commonly Used Dependencies | Best at Catching | Limitations |
| --- | --- | --- | --- | --- |
| **Unit** | Function, class, or domain rule | Real values; mocks/fakes at ports | Calculation logic, business branches, edge cases | Does not prove wiring, SQL, HTTP, or deployment |
| **Component** | A single service as a whole | Real application, external dependencies faked/stubbed by design | Routing, serialization, validation, security filters, in-service config | Stubs can diverge from real systems |
| **Integration** | A real connection boundary | DB, broker, containers, API sandbox, protocol test server | SQL, transactions, migrations, network serialization, client config | Slower and more complex than unit; does not prove the entire journey |
| **E2E** | Flow across deployed services | Multiple real running services and infrastructure | Deployment compatibility, permissions, config, orchestration, user behavior | Slow/flaky, hard to isolate faults, consumes data and environments |

A single test can span multiple perspectives. For example, a `@SpringBootTest` connecting to a PostgreSQL Testcontainer tests both component wiring and DB integration. To communicate clearly, write **"Order API component test with fake DB"** or **"Order repository integration test with real PostgreSQL"** instead of just writing "integration test" generically.

**Test placement principle:** push verification down to the lowest level that can still prove the risk under test. Escalate the scope when behavior resides at a boundary that lower levels cannot observe.

## 4. Unit Tests: Isolating Rules and Decisions

Unit tests should test **input → rule → output/state** of a unit of logic. They do not need to start a Spring Context, DB container, or broker. A domain rule can take pure inputs and return a deterministic result.

Example of a discount rule:

```java
import java.math.BigDecimal;

public final class DiscountPolicy {
    public BigDecimal apply(BigDecimal subtotal, boolean vip) {
        if (subtotal == null || subtotal.signum() < 0) {
            throw new IllegalArgumentException("subtotal must be nonnegative");
        }
        BigDecimal ratio = vip
                ? new BigDecimal("0.90")
                : BigDecimal.ONE;
        return subtotal.multiply(ratio);
    }
}
```

Unit test with JUnit Jupiter:

```java
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import static org.junit.jupiter.api.Assertions.*;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void appliesTenPercentDiscountForVip() {
        assertEquals(
                new BigDecimal("900.00"),
                policy.apply(new BigDecimal("1000.00"), true));
    }

    @Test
    void doesNotDiscountRegularCustomer() {
        assertEquals(
                new BigDecimal("1000.00"),
                policy.apply(new BigDecimal("1000.00"), false));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.apply(new BigDecimal("-1"), true));
    }
}
```

These tests do not need Mockito because the logic is pure. Mocks are only useful when a dependency cannot or should not execute for real at the unit level, such as an exchange-rate gateway, a clock, or a notification client.

For example, payment business logic that decides to call a repository and publisher can use mocks of those **ports**. However, a test that only has `verify(mock).save(...)` without checking a meaningful outcome often couples too tightly to implementation details; a valid refactor can break it even when behavior has not changed.

### What should be tested in unit tests

- Discount rules, order states, quantity limits, conflict detection.
- Business validation independent of the HTTP framework.
- Data mappings requiring precision: currency, timezone, rounding, nullability.
- Domain/use-case idempotency handling if state selection logic is involved.
- Retry/backoff/deadline policies as decision functions with a controlled fake clock.
- Edge cases and invariants, not just the happy path.

### What should not be expected from unit tests

- `@Transactional` commits/rolls back properly on the database.
- Real Spring Security filters authenticate requests properly.
- The JSON serializer produces a contract-compatible body.
- Kafka partitioning/consumer groups and retry/redelivery work properly.
- DNS, TLS, network timeouts, and deployment configuration are correct.

Those risks belong to component, integration, or E2E tests.

## 5. Component Tests: Treating a Microservice as the Unit Under Test

A **component** here is a service with real entrypoints (HTTP, message handler, scheduler) and real application/domain processing paths. Systems outside the service boundary can be replaced with fakes/stubs so scenarios run independently, fast, and reproducibly.

```text
               HTTP request
                    |
                    v
        +-------------------------+
        |     ORDER SERVICE       |
        | Routing / validation    |
        | Auth filter / use case  |
        | Domain / error mapping  |
        +-----------+-------------+
                    |
             Port / adapter
                    |
               Fake backend
```

Component tests help answer:
- Are HTTP status codes, headers, JSON, schemas, and error mappings correct?
- Does the controller invoke the use case with validated data?
- Do the service's Spring beans/wiring and configuration allow the application to start?
- Are unauthorized requests rejected before reaching the domain?
- Does an incoming event trigger the expected handler, state transition, and output?
- Are all necessary dependencies cleanly faked/stubbed so tests remain independent?

### Implementation approaches in Spring Boot

**Slice tests** like `@WebMvcTest` focus on MVC, serializers, validation, and related filters. When mocking the controller's collaborators, this is a thin HTTP boundary check; it does not prove the service's full business flow.

**Full context component tests** like `@SpringBootTest` with `@AutoConfigureMockMvc` or WebTestClient create a broader application context. External adapters can be replaced at ports with controlled fakes. If using an HTTP mock server, verify the outgoing requests the adapter sends as well, not just stubbed responses.

Example component test direction for an API:

```text
Given:
  Payment Port returns APPROVED for operationId=op-42

When:
  POST /checkout with valid items and appropriate credentials

Then:
  HTTP 201
  JSON has orderId, status=CONFIRMED
  response does not leak payment credential data
  application creates the operation and emits the event exactly once
```

Then test variants:
- Body missing field → `400` or contract-defined error.
- User missing scope → `403`, no order created.
- Payment Port returns declined → appropriate business status, no paid order created.
- Payment timeout → unknown-state response/command handled per contract.
- Same idempotency key repeated → does not duplicate side effects.

Good component tests can run in parallel and do not need to wait for other services to be deployed. However, fakes only prove **the service's assumptions**; if a fake fabricates a convenient format while the real provider uses a different format, supplementary contract or integration tests are needed.

## 6. Integration Tests: Verifying Real Technical Boundaries

Integration tests focus on **two or a few real components interacting correctly**, especially where assumptions cannot be guaranteed by mocks alone.

### 6.1 Real Database with Testcontainers

A repository may pass when calling mocks yet fail SQL on PostgreSQL: data types, unique indexes, optimistic locking, timestamps, transaction isolation, migrations, or constraints can all be the cause.

Use an isolated PostgreSQL container per test suite or test class, creating the schema via migrations just like in the application. Example JUnit/Testcontainers skeleton:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DataJpaTest
class OrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dbProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderRepository repository;

    @Test
    void enforcesUniqueBusinessId() {
        // Prepare two records with the same businessId; verify
        // PostgreSQL's real unique constraint blocks the second record.
        // Need flush/commit to trigger the database error at assertion time.
    }
}
```

This is an **illustrative skeleton**; the assertions and entities depend on the actual repository. Running it requires Testcontainers/JUnit/PostgreSQL dependencies and a corresponding Docker runtime; `@DataJpaTest` does not automatically guarantee all production migrations have run. Configure migrations to match production and note that test transaction rollbacks can hide errors that only surface at commit time.

Cases to test against a real DB:
- Migrations from previous schema versions and the deployed schema.
- Unique constraints, foreign keys, tenant partitioning, optimistic locking.
- Transaction commit/rollback, outbox writes alongside business writes, deadlock policies.
- Queries with deterministic ordering, pagination, indexes/collation, Unicode data.
- JSONB, timestamp/timezone, and DBMS-specific types.

### 6.2 Broker and Event Integration

With Kafka/RabbitMQ, a fake publisher does not prove:
- Serializer/deserializer read the same schema.
- Topic/queue, partition key, routing, and consumer group are right.
- Ack, redelivery, retry, dead-letter, idempotent consumer.
- Outbox relay publishes and does not lose events on failure.
- Actual ordering within a partition or per key.

Integration tests using a real broker (usually in a container) should check both messages on the broker and consumer state. Asynchronous outcomes need to wait for a **deterministic condition** with a maximum deadline, never using `Thread.sleep(5000)` as a guarantee.

### 6.3 HTTP Client and External Services

A real stub HTTP server such as WireMock/MockWebServer can be used to inspect requests sent by the adapter:
- Method, path, query, headers, body, media type, and timeout.
- Mapping `200`, `400`, `429`, `503`, error payloads.
- Authentication headers in the right place, no credentials leaked into logs.
- Bounded retries, backoff, jitter, and idempotency keys.
- TLS verification when the TLS connection needs separate testing.

A mock server proves the client speaks **the protocol described by the test**. It does not verify that the real provider implements the contract correctly. For partners, supplement with contract verification, a sandbox, or controlled permitted connectivity checks.

## 7. End-to-End Tests: Journeys Across Deployed Services

E2E tests verify a business flow from an entrypoint closest to the user to an observable outcome, traversing multiple services and infrastructure. For example:

```text
Test client
   |
   v
Gateway → Checkout → Orders → Inventory → Payment
                       |          |          |
                       DB        broker      DB
   |
   v
GET /orders/{id} → CONFIRMED status after processing steps
```

A meaningful E2E test must verify **business outcomes**, not merely that all services return health `200`. For example:
1. Create isolated product data and test account.
2. Authenticate test user, submit checkout request with a distinct operation ID.
3. Wait for the async flow to reach a terminal state within a controlled deadline.
4. Read back order and payment status via public API or business interface.
5. Verify inventory, order status, and total amount are consistent.
6. Clean up data safely, avoiding ordering dependencies across tests.

There should be **fewer E2E tests than unit/component/integration tests**, focusing on:
- Core flows such as order creation, payment, refund, or critical business processes.
- Paths traversing authentication, Gateway, routing, TLS, config, and migrations.
- A few very important cross-service failure paths.
- Post-deployment compatibility and behaviors that only a deployed environment reveals.

If the external party is a real payment provider, E2E can use a sandbox or fake at the boundary outside system scope. Clearly document the simulated boundary; call a flow using a fake provider an "internal E2E" rather than claiming it proves production connectivity with the provider.

Do not use an E2E test to try hundreds of validation and calculation variants. Those branches are faster, more stable, and easier to diagnose in unit or component tests.

## 8. Contract Tests: Independent Protection Between Two Services

Independently deployed microservices easily suffer **contract drift**: a producer changes a field, enum, data type, or error handling while the consumer has not yet updated.

**Contract testing** is an orthogonal dimension complementing the four levels above:
- The consumer describes the requirements it actually uses.
- The provider verifies it can satisfy that contract.
- Contracts can cover HTTP request/response, event schemas, and versioning conventions.
- Check compatibility before deploying two incompatible service versions together.

Example:

```json
{
  "orderId": "order-42",
  "status": "CONFIRMED",
  "totalAmount": "250000.00",
  "currency": "VND"
}
```

If the consumer only needs `orderId` and `status`, it should not require every unused field to be present and match hardcoded values in every test. But if the producer changes `status` into an object, the consumer contract must catch the breaking change.

**Contract tests do not replace E2E:** a provider may satisfy the schema yet the order flow still fails due to DNS, auth, config versions, or orchestration. **E2E does not replace contracts either:** if every minor change had to run through E2E to catch incompatibilities, feedback to teams would be slow.

For event-driven systems, check schema evolution: new optional fields, deleted/renamed fields, defaults, unknown enums, old consumers reading new events, and new consumers reading old events.

## 9. Dividing Responsibilities by Risk

| Risk / Behavior | Primary Test Level | Supplementary Level When Needed |
| --- | --- | --- |
| Pricing, rounding, business rules | Unit | Component checks HTTP mapping |
| Request validation and returned errors | Component | E2E for a few critical scenarios |
| Resource access permissions by user/tenant | Unit policy + Component security | Integration DB/RLS, E2E auth path |
| HTTP serialization and API compatibility | Component + Contract | Integration HTTP adapter |
| Entity mapping, SQL, transactions, migrations | Integration with real DB | E2E critical business path |
| Kafka publish/consume, redelivery, outbox | Integration with real broker | E2E async workflow |
| Timeout/retry/circuit breaker policies | Unit decisions + Component failure behavior | Integration with mock server/controlled chaos |
| Idempotency by operation ID | Unit + Integration constraint/transaction | E2E repeating same request in critical flow |
| Service discovery, Gateway route, TLS, IAM | Deployment E2E/smoke | Integration config/handshake |
| Data consistency across services | Integration of individual steps | E2E final business outcome |
| Load, latency, saturation, and capacity | Separate performance/load tests | Post-deploy E2E smoke |
| Secret/certificate rotation | Integration with real credentials in controlled env | Deployment/canary E2E |

This table is a starting point, not a rigid run schedule. When a production bug occurs, add a regression test at **the lowest level that actually detects the bug** plus a higher-level check if the defect also involves an uncovered deployment boundary.

## 10. Designing a Test Portfolio for a Checkout Feature

Suppose the feature: a user submits a checkout request; the system creates an order, reserves inventory, requests payment, and finally confirms.

**Unit — fast and numerous cases:**
- Price 100,000 VND, discount applied per rules.
- Disallow checking out an empty cart.
- Transitions `NEW → RESERVED → CONFIRMED` valid; cannot do `CANCELLED → CONFIRMED` depending on contract.
- An already processed operation ID does not create a second command.
- Retry deadline prevents retrying once time has expired.

**Component — testing Order/Checkout Service:**
- `POST /checkout` with valid body returns contract-compliant result.
- Token with insufficient permissions is blocked.
- JSON contains no sensitive fields; validation returns standard errors.
- Payment port returning unknown status is represented as `PENDING_RECONCILIATION` or the corresponding status.
- Fake broker port receives an event with the correct order ID and correlation ID.

**Integration — one real boundary at a time:**
- Save order and outbox in the same PostgreSQL transaction.
- Unique key/idempotency constraint prevents duplicate order creation on two racing requests.
- Outbox relay sends real events to Kafka; consumer processes them.
- Payment HTTP adapter handles timeout, 429, 503 via test server within retry budget.
- New migration still reads data created under the previous schema version.

**E2E — few scenarios, high value:**
- Authorized user checks out and sees confirmed order.
- Resending the same idempotency key after a timeout does not duplicate order/payment.
- Tenant A user cannot view Tenant B's order through the Gateway.
- Post-deployment smoke test proves data flows cleanly through API, DB, and broker.

The key point is **do not copy every test case verbatim into all four levels**. Each level takes the piece of evidence it is best suited to provide.

## 11. How Should Mocks, Stubs, Fakes, and Containers Be Used?

| Tool | Meaning | Where Commonly Useful |
| --- | --- | --- |
| Mock | Test double tracking interactions/expectations | Unit tests for ports/collaborators |
| Stub | Dependency returning preconfigured results | Component or HTTP client tests |
| Fake | Simple working implementation, e.g., in-memory repository | Component tests of a single service's workflow |
| Emulator | Simulates an external system at the protocol level | Limited integration; requires understanding fidelity |
| Testcontainer | Runs real software in an ephemeral container | Integration with DB, broker, cache |
| Sandbox service | Provider-supplied environment for integration | External contract verification |
| Real deployed environment | Multiple real services operating together | E2E, smoke, resilience |

You can use a fake repository to speed up component tests, but fakes usually lack unique constraints, isolation, collation, or transactions like a real DB. Thus, integration tests are still needed for persistence risks.

Conversely, using real PostgreSQL for every test of a pricing calculation function adds little extra evidence while slowing down the pipeline.

A verification principle: **for any dependency that is faked, the test cannot assert the real behavior of that dependency**. This is why test names and scopes must be chosen explicitly.

## 12. Testing Asynchronous Systems Without Fixed Sleeps

An event-driven journey can take time due to queues, consumer groups, backoff, or eventual consistency. Checking immediately after publishing may read stale state even when the system is correct; `Thread.sleep(3000)` may pass on a laptop and fail on CI.

Good approach:

1. Generate a unique `operationId` per test.
2. Publish the command/event to a real test broker or call the corresponding endpoint.
3. Poll the final state against a specific condition within a bounded deadline.
4. On timeout, output useful diagnostics: trace ID, topic, partition, consumer offset, current state, timeout.
5. Clean up test resources to avoid affecting other tests.

```text
Given: order-42 is PENDING
When:  OrderConfirmed event is published
Then:  wait until order-42 == CONFIRMED
       with a defined maximum deadline

Do not assert:
       "wait 3 seconds and it will surely succeed"
```

Also test:
- Duplicate events and idempotent handling.
- Consumer restart mid-processing.
- Schema-invalid messages routed to dead-letter or error-handling flow.
- Out-of-order events if the domain must support them.
- Broker unavailable, bounded retries, and no lost business state.
- Do not expect global ordering if the broker only guarantees ordering per partition/key.

## 13. Test Data, Environments, and Independence

A good test must be repeatable, parallelizable, and yield consistent results in CI. To achieve this:

- Create data with unique names/IDs, associable via `testRunId` or a prefix.
- Do not depend on "pre-existing" staging records or test suite execution order.
- Reset database/containers or manage transaction/cleanup scopes properly.
- Do not share mutable global fakes across parallel tests.
- Keep clocks and random seeds controllable when testing expirations, retries, or time windows.
- Use least-privilege test credentials; never copy production secrets into CI.
- Do not send real emails/payments/notifications from E2E without a safe sandbox environment.
- In multi-tenant systems, also test valid users attempting cross-tenant access.
- With a DB, only roll back test transactions when you understand that certain errors only surface on a real commit.

**E2E data cleanup** can be complex when multiple services maintain eventually consistent copies. Prefer isolated test namespaces/tenants, TTL-expiring data, and idempotent cleanup over arbitrarily deleting user data.

A test that always passes in isolation but fails when running the full suite signals shared state, implicit ordering, a race condition, or an environment dependency that needs investigation.

## 14. Testing Network Faults and Resilience

Microservices must cope with timeouts, partial failures, unknown outcomes, and retry storms. These behaviors need testing at the appropriate level:

**Unit:**
- `shouldRetry(error, attempt, deadlineRemaining)` returns the right decision.
- Backoff/jitter stay within bounds; cancellation is respected.
- State machine does not record payment failed when the actual outcome is unknown.

**Component:**
- Downstream stub returns `503`; service returns the right status/fallback.
- Circuit breaker opens after a simulated failure sequence; subsequent requests fail fast.
- Cancelled requests do not trigger extra work per the designed policy.

**Integration:**
- Real HTTP client handles connection reset, timeouts, `Retry-After`.
- Connection pool recovers after database restart within allowed limits.
- Kafka consumer redelivery does not create duplicate business operations.

**E2E or bounded chaos testing:**
- One downstream is disabled in a controlled environment; the user journey degrades per contract.
- After recovery, the service resumes handling traffic without causing a reconnect storm.
- Alerting and dashboards record the actual impact.

Fault injection must use authorized environments with bounded resources; never introduce connection-breaking experiments into production without a safe process. Do not make heavy network-fault scenarios a default gate on every pull request.

## 15. Organizing the CI/CD Pipeline and Execution Timing

An illustrative pipeline:

```text
Pull request
  |
  +--> Compile / static analysis
  +--> Unit tests
  +--> Component tests (fast)
  +--> Contract compatibility
  +--> Targeted integration tests
  |
  v
Merge / pre-release
  |
  +--> Full integration suite (DB/broker)
  +--> Security checks & migrations
  +--> Build artifact / deployment verification
  |
  v
Staging / preview
  |
  +--> Small E2E critical journeys
  +--> Smoke + async workflows
  |
  v
Production deployment
  |
  +--> Safe smoke/health/canary
  +--> Monitor SLO and rollback signals
```

Execution cadence depends on CI capacity and risk. If the integration suite takes only a few minutes and catches severe SQL bugs, run it on PRs instead of waiting for merge. If E2E requires a multi-service environment and is very slow, run only the critical-path suite per release, with the full suite on a schedule or before major changes.

Categorize tests by tags/naming so the pipeline can select them:
- Unit: `*Test` or tag `unit`.
- Integration: `*IT` or tag `integration`.
- E2E: tag `e2e`, run against a prepared environment.

Names are only conventions; actual Gradle/JUnit configuration must be set up so the suites are discovered and executed. Never treat the mere existence of an `*IT.java` file as proof that CI ran it.

### Recommended gates

Each gate confirms an actionable condition:
- Unit/Component failure → fix behavior inside the service.
- Contract failure → risk of provider/consumer incompatibility.
- Integration failure → DB/schema/protocol/adapter may be incompatible.
- E2E failure → deployment journey not yet proven safe; triage using traces and service logs.

Avoid turning flaky E2E tests into "always retry tests 5 times and count as pass." Retrying a failing test can aid diagnostics, but flakiness must be measured and fixed; passing on retry does not eliminate race condition risk.

## 16. Cost, Feedback Speed, and Confidence

A test portfolio has three cost sources:

1. **Execution time:** unit runs in milliseconds to seconds; component is faster than multi-service tests; E2E depends on deployment, infrastructure, and async processing.
2. **Maintenance cost:** E2E depends on multiple teams/schemas/data, making it sensitive to unrelated changes.
3. **Diagnostic cost:** unit usually pinpoints the broken rule; E2E only reports a failed journey, requiring traces/logs to narrow down.

Do not chase a "70% unit, 20% integration, 10% E2E" ratio as a mandatory quota. Test counts can be gamed by splitting assertions; what matters is **risk coverage** and the ability to catch valuable bugs.

Useful test operations metrics:
- Median/p95 CI duration, time to first failure signal.
- Flaky test rate and test retry count.
- Defects escaping to staging/production by boundary type.
- Failures due to environment vs. application.
- Tests that exist in the repo but are not executed in the appropriate pipeline.
- Mean time to isolate an E2E test failure.

**Code line coverage** is a supplementary metric, not proof that behavior is verified. A test that hits every branch with wrong assertions or no outcome checks can produce high coverage with low value.

## 17. Testing Specifics for Independently Deployed Microservices

When services deploy independently, the critical question is: **does a consumer version work with multiple simultaneously live provider versions?**

For example, a new Orders version expects `paymentStatus`, while an older Payments version only returns `status`. Even if Orders unit tests pass, an E2E run against the two latest versions still does not prove a rolling deployment is safe, because production may contain old/new combinations for a period of time.

Build a compatibility strategy:
- Evolve API/event schemas backward/forward compatibly when the design allows.
- Consumer-driven contract tests verify each consumer's current needs.
- Providers verify contracts of currently supported consumer versions.
- Test expand/contract schema migrations during rolling deployments.
- Maintain a smoke suite covering version combinations that can coexist.
- Retire old field support once evidence shows consumers have migrated.

For distributed data, E2E does not prove "the entire system is always instantaneously consistent." Define permitted states, expected eventual consistency windows, and completion/compensation conditions.

## 18. Dividing Test Ownership Across Teams

| Team / Role | Primary Responsibility |
| --- | --- |
| Service-owning team | Service unit, component, integration tests; provided/consumed contracts; fixing test failures |
| Database/schema-owning team | Migration compatibility, permissions, and data risks; supporting repository tests |
| Platform/Infrastructure | Test harnesses, ephemeral environments, networking, secrets, observability |
| Business-journey-owning team | Defining E2E critical journeys and business outcomes to verify |
| CI/Release owner | Ensuring test suites run, clear gate signals, canary deployments |
| Security team or security owner | Authn/authz testing policies, tenant isolation, credentials, and threat scenarios |

Ownership varies by organization, but every test must have someone accountable when it fails. Avoid a shared "E2E team" absorbing failures from every service with no clear triage/assignment path.

When a production bug is found, record:
- Is the root cause in a rule, serialization, schema, async behavior, or deployment?
- What is the lowest test level that can reproduce the bug?
- What contract or E2E check is still needed to prevent combined failures?
- Who owns the verification and long-term alerting?

## 19. Anti-patterns

**Using only unit tests and declaring the service ready:** misses HTTP, migrations, real DB, broker, and deployment configuration checks.

**Using E2E for every logic branch:** slow, flaky, hard-to-manage data; when it fails, you do not know where to put a breakpoint.

**Mocking everything in integration tests:** does not prove integration; name it component/unit properly or add real dependencies.

**Requiring real services in every component test:** turns component tests into E2E, preventing teams from running independently.

**Testing SQL on H2 and claiming PostgreSQL compatibility:** dialect, constraint, and transaction differences can let bugs slip through. Use the right DBMS for the risk being proven.

**Using `Thread.sleep` for async synchronization:** makes tests dependent on machine speed and CI load; wait on a condition with a deadline.

**Skipping authentication/tenant checks:** happy paths can pass while another user reads data via IDOR.

**Sharing staging data:** tests interfere with one another, cleanup can affect business state, results are irreproducible.

**Quarantining flaky tests indefinitely:** turns a race signal into an unowned zone; require a clear owner and remediation timeline.

**Only testing each service on its latest version:** misses compatibility during rolling deployments when old and new versions coexist.

## 20. Example Matrix for Order Service

Suppose the service has `POST /orders`, `GET /orders/{id}` endpoints and an `OrderPlaced` event:

| Scenario | Unit | Component | Integration | E2E |
| --- | :---: | :---: | :---: | :---: |
| Calculate total and discounts | ✓ |  |  |  |
| Reject negative item quantity, HTTP 400 | ✓ | ✓ |  |  |
| User lacks permission to create order |  | ✓ |  | One representative scenario |
| Order query must filter by tenant | ✓ policy | ✓ | ✓ DB constraint/query | One representative scenario |
| Unique order operation ID | ✓ rule |  | ✓ concurrent transaction | One required flow |
| Serialize `OrderPlaced` to right schema |  | ✓ | ✓ broker |  |
| Retry when Kafka temporarily unavailable | ✓ policy | ✓ | ✓ adapter |  |
| Gateway routing after deploy |  |  |  | ✓ |
| Checkout confirms order across services |  |  |  | ✓ |
| Migration from previous schema |  |  | ✓ | Post-deploy smoke |

A ✓ does not require copying the exact same assertion. For instance, unit tests check tenant rules, integration tests verify the real query returns no other tenant's data, and a representative E2E verifies full identity propagation.

## 21. Practice Exercises

**Exercise 1 — Right level placement.** Given the bugs "VIP discount rounds off by 1 VND," "JSON missing currency," "unique index not working on PostgreSQL," and "Gateway misrouting after deploy," choose the lowest test level that detects each bug and explain why.

**Exercise 2 — Design a component test.** Write an HTTP scenario for `POST /orders` when Payment Port times out on the first call. Specify what is real processing in the service, what is stubbed, and what business outcome to assert.

**Exercise 3 — Build a DB integration test.** Using Testcontainers PostgreSQL and real migrations, verify two concurrent transactions cannot create two orders with the same idempotency key. Note the timing of commit/flush.

**Exercise 4 — Async test.** A consumer updates order status after a Kafka event. Design waiting up to 10 seconds via polling, verify duplicate delivery does not update twice, and clean up test data.

**Exercise 5 — Contract compatibility.** Orders consumes JSON from Payments. Define a contract for used fields, then test the producer adding an optional field, removing a required field, and changing an enum. Show when provider verification must fail.

**Exercise 6 — Slim down the pipeline.** The current E2E suite has 300 tests, takes 40 minutes, and is frequently flaky. Select scenarios to push down to unit/component/integration, retain critical journeys, and propose gates for pull request, staging, and release.

## 22. Key Takeaways

- **Unit proves small logic; component proves a single service; integration proves real boundaries; E2E proves cross-system journeys.**
- A test can only confirm the behavior of the **real** components within its observed scope.
- **Contract testing** protects independent deployment and version compatibility; it complements the other levels.
- Place tests at **the lowest level that still provides sufficient evidence**, escalating scope only for network, infrastructure, coordination, or deployment risks.
- For DBs and brokers, use real implementations when proving constraints, transactions, schemas, and redelivery.
- For async flows, wait on **final conditions** within a deadline rather than sleeping for a fixed interval.
- E2E tests should be few but representative of **critical business journeys**, with isolated data and sufficient traces for diagnosis.
- The goal is **fast feedback, real defect detection, and reasonable maintenance cost**, not a cosmetic test ratio.

### References

- JUnit Jupiter User Guide: https://docs.junit.org/current/user-guide/
- Spring Boot Testing Documentation: https://docs.spring.io/spring-boot/reference/testing/index.html
- Testcontainers for Java: https://java.testcontainers.org/
- Consumer-Driven Contracts (Pact): https://docs.pact.io/
- Google SRE — Testing for Reliability: https://sre.google/sre-book/testing-reliability/

The Spring Boot/JUnit documentation and examples in this lesson illustrate general approaches; when applying them, match your module's actual framework version, dependencies, Gradle configuration, and contracts.
