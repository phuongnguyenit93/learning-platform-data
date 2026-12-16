# Combining Unit and Integration Tests to Avoid a False Sense of Decoupling

A module can pass hundreds of unit tests and still fail when wired into the rest of the application. Unit tests typically replace databases, HTTP clients, message brokers, or other services with fakes and mocks. While this keeps rule verification fast and independent, it does not prove that real adapters, dependency injection configuration, transactions, serialization, and inter-component protocols work properly.

That is a **false sense of decoupling**: tests show a component runs standalone with simulated collaborators, yet the real system may still wire contracts wrongly or fail to collaborate as intended. A fake may return data of the right shape with different database semantics; a mock may accept a request that the real HTTP adapter serializes wrongly; a unit test may instantiate a service via constructor while Spring fails to create a bean or picks the wrong implementation.

Loosely coupled design requires both capabilities: testing logic across clear boundaries and verifying that real implementations uphold contracts when connected. Unit tests and integration tests answer different questions. Combining them intentionally exposes hidden dependencies, keeps collaboration contracts trustworthy, and avoids relying entirely on slow, hard-to-diagnose end-to-end tests.

## 1. Why Can Unit Tests Create a False Sense of Independence?

Consider an order-placement use case depending on a repository and a payment port:

~~~java
final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    PlaceOrderService(
            OrderRepository orders,
            PaymentPort payments) {
        this.orders = orders;
        this.payments = payments;
    }

    PlaceOrderResult place(PlaceOrderCommand command) {
        Order order = Order.create(command);
        orders.save(order);

        PaymentResult payment =
                payments.charge(order.toChargeRequest());

        if (payment instanceof PaymentResult.Approved approved) {
            order.markPaid(approved.reference());
            orders.save(order);
            return PlaceOrderResult.accepted(order.id());
        }

        return PlaceOrderResult.paymentNotCompleted(order.id());
    }
}
~~~

Unit tests can supply fakes:

~~~java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();

    @Override
    public void save(Order order) {
        data.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }
}

final class ApprovedPaymentFake implements PaymentPort {
    @Override
    public PaymentResult charge(ChargeRequest request) {
        return new PaymentResult.Approved(
                new PaymentReference("PAY-100"));
    }
}
~~~

This test verifies that the use case creates the order and handles an approved payment outcome. Yet it does not prove:

- The SQL repository maps `Order` properly to the schema.
- Transactions span operations requiring atomicity.
- The payment adapter sends the right amount, currency, and idempotency key.
- Provider responses map to the right `PaymentResult`.
- Spring selects the right `PaymentPort` bean.
- Transaction or security proxies are applied when invoking via beans.
- On an HTTP timeout after the provider already processed payment, the application distinguishes an unknown outcome.

Unit tests remain highly valuable. Their limitation lies in the scope of questions they answer. Concluding that full integration works solely from unit test results extrapolates beyond the evidence.

## 2. Each Test Layer Answers a Different Question

Define the objective of each test type clearly:

| Test type | Question to answer | Typical dependencies |
|---|---|---|
| Unit test | Are the component's rules right for known inputs and outcomes? | Real values, fakes, or mocks at boundaries |
| Adapter integration test | Does the adapter communicate properly with the wrapped technology or system? | Database, mock HTTP server, filesystem, or test broker |
| Contract test | Do provider and consumer share the same understanding of published contracts? | Schemas, fixtures, provider/consumer verification |
| Application integration test | Are beans, adapters, transactions, and configuration wired properly? | Spring context and selected real infrastructure |
| End-to-end test | Does a critical flow work across key boundaries in a production-like environment? | Multiple real components deployed together |

There is no fixed ratio among test types for every system. Most business rules should be tested at the unit level for speed and fault localization. Technology and configuration boundaries need integration tests. End-to-end tests should focus on high-value flows where multiple components must be verified working together.

## 3. Keep Unit Tests Focused on Component Behavior

Good unit tests verify outcomes observable through the component's public API. They do not need to know every internal call or exact line execution order.

For example, use-case tests can verify:

- The order is created with valid data.
- Payment is requested with the right amount and currency.
- An approved outcome transitions the order to paid status.
- A declined outcome does not mark the order as paid.
- An unknown outcome creates a reconciliation-needed state instead of assuming failure.
- Storage failures are handled per use-case policy.

Fakes should simulate the semantics consumers need. A `PaymentPort` fake can record received requests and return configured outcomes:

~~~java
final class RecordingPaymentFake implements PaymentPort {
    private PaymentResult nextResult;
    private ChargeRequest lastRequest;

    void returnNext(PaymentResult result) {
        this.nextResult = result;
    }

    @Override
    public PaymentResult charge(ChargeRequest request) {
        this.lastRequest = request;
        return nextResult;
    }

    ChargeRequest lastRequest() {
        return lastRequest;
    }
}
~~~

Tests can verify requests and outcomes without depending on HTTP or a vendor. This fake represents only the contract needed by the use case; it does not replace testing `AcmePaymentAdapter`.

Avoid mocking every internal class and asserting every call. Tests tightly coupled to implementation structure frequently break on refactoring even when behavior stays unchanged. Use real collaborators for pure logic and replace only boundaries with side effects, resources, or hard-to-control variation.

## 4. Testing Adapters with Real Dependencies or Controlled Environments

Adapters translate between internal contracts and external technologies. This is where integration tests are essential, because translation can be wrong even while use-case unit tests pass.

For example, `SqlOrderRepository` implements `OrderRepository`. Tests should execute queries against a production-compatible database to verify:

- Entities are saved and reloaded accurately.
- IDs, enums, money, and timestamps map properly.
- Relationships and constraints are enforced.
- Transactions roll back on failure.
- Queries do not accidentally omit critical predicates.
- Migrations create the schema the adapter expects.

Testcontainers can run real database engines inside the test suite. When production runs PostgreSQL, testing with a PostgreSQL container provides stronger evidence than H2 if the application relies on PostgreSQL-specific data types, indexes, SQL, or transaction semantics.

Illustrative test skeleton:

~~~java
@Testcontainers
@DataJpaTest
class SqlOrderRepositoryIT {
    @Container
    static PostgreSQLContainer<?> database =
            new PostgreSQLContainer<>("postgres:16");

    @Autowired
    TestEntityManager entityManager;

    @Autowired
    OrderJpaRepository jpaRepository;

    @Test
    void persistsAndReloadsOrder() {
        OrderEntity entity = sampleOrderEntity();
        entityManager.persistAndFlush(entity);
        entityManager.clear();

        OrderEntity loaded =
                jpaRepository.findById(entity.getId()).orElseThrow();

        assertEquals(entity.getStatus(), loaded.getStatus());
        assertEquals(entity.getTotal(), loaded.getTotal());
    }
}
~~~

This snippet is an illustrative skeleton; container configuration, datasource, and repositories must match the Spring Boot version, JUnit setup, and project structure in use. What matters is exercising the real adapter and a database with production-like semantics.

## 5. Testing HTTP Adapters Without Calling Production Services

An HTTP adapter typically handles:

- Building URLs and HTTP methods.
- Mapping internal requests to JSON or headers.
- Attaching authentication and idempotency keys.
- Handling status codes.
- Parsing responses.
- Translating network errors and timeouts into internal errors.

Use-case unit tests do not verify these details. Local mock HTTP servers such as WireMock or MockWebServer can verify outgoing requests and return controlled responses.

Conceptual testing example:

~~~java
@Test
void sendsAmountCurrencyAndIdempotencyKey() {
    mockServer.enqueue(
            new MockResponse()
                    .setResponseCode(200)
                    .setBody("""
                        {
                          "status": "approved",
                          "payment_reference": "PAY-100"
                        }
                        """));

    PaymentPort adapter = createAdapter(mockServer.url("/"));

    PaymentResult result = adapter.charge(
            new ChargeRequest(
                    new OrderId("ORD-10"),
                    new Money(125000, Currency.getInstance("VND")),
                    "order-ORD-10"));

    RecordedRequest request = mockServer.takeRequest();

    assertEquals("POST", request.getMethod());
    assertEquals(
            "order-ORD-10",
            request.getHeader("Idempotency-Key"));
    assertTrue(request.getBody().readUtf8().contains("125000"));
    assertInstanceOf(PaymentResult.Approved.class, result);
}
~~~

Tests must also cover error responses, JSON missing fields, unknown statuses, timeouts, and connection failures. In particular, timeouts do not imply the provider never processed the transaction; the adapter must preserve `OutcomeUnknown` semantics when outcomes cannot be determined.

A mock server tests the adapter's HTTP communication. It does not prove the real external provider is up or matches its API docs. For critical integrations, add scheduled or pre-release sandbox tests rather than making the unit suite depend on production networks.

## 6. Testing Contracts Between Consumers and Providers

A Java interface or message schema is a starting point, yet type signatures do not capture full behavior. Providers and consumers must also agree on:

- Required and optional fields.
- Units, timezones, and formats.
- Enum values and unknown-value handling.
- Possible errors and retry semantics.
- Idempotency and message ordering.
- Compatibility rules when adding or removing fields.

Contract tests verify these commitments. Consumer-driven contract tests record interactions consumers genuinely rely on; providers run checks to ensure they still satisfy them. For events or schema-defined APIs, verify sample payloads and compatibility rules in CI.

For example, the consumer expects `PaymentPort` to return `OutcomeUnknown` when a timeout leaves status uncertain. If the provider adapter turns timeouts into `Declined`, signatures still compile yet the behavioral contract is broken.

You can define a shared test suite for all implementations of a port:

~~~java
abstract class PaymentPortContract {
    protected abstract PaymentPort createPort();

    @Test
    void approvedPaymentReturnsReference() {
        PaymentResult result = createPort().charge(validRequest());

        assertInstanceOf(PaymentResult.Approved.class, result);
    }

    @Test
    void invalidAmountIsRejectedAccordingToContract() {
        // Verify published validation behavior.
    }
}
~~~

Each implementation runs the contract suite matching its capabilities. Do not force implementations with genuinely different semantics into one shared suite; first verify whether the contract truly mandates identical behavior.

## 7. Testing Dependency Injection and Real Wiring

Unit tests can instantiate objects directly via constructors:

~~~java
PlaceOrderService service =
        new PlaceOrderService(fakeOrders, fakePayments);
~~~

This verifies the service's constructor and logic. It does not verify whether Spring can resolve the right beans.

In Spring applications, integration tests must check critical configurations:

- Is exactly one implementation injected into the consumer?
- Do `@Qualifier` or `@Primary` select the right bean?
- Do bean profiles match the environment?
- Are configuration properties bound and validated?
- Are transaction or security proxies applied on real call paths?
- Are there circular bean dependencies or startup failures?

Use `@SpringBootTest` for selected critical wiring flows. When testing only a single slice, use `@WebMvcTest`, `@DataJpaTest`, or narrow test contexts to reduce startup overhead.

You do not need to load the full application context for every unit test. Verify wiring where configuration can alter behavior or where the application must prove a real bean assembly.

Example verifying a critical bean:

~~~java
@SpringBootTest
class PaymentWiringIT {
    @Autowired
    PlaceOrderService placeOrderService;

    @Autowired
    PaymentPort paymentPort;

    @Test
    void applicationResolvesPaymentPort() {
        assertNotNull(placeOrderService);
        assertNotNull(paymentPort);
    }
}
~~~

This test only proves the context starts and beans exist. To prove the right implementation was selected, check qualifiers, bean types, or appropriate integrated behavior. Do not mistake a not-null assertion for proof that the full payment flow works.

## 8. Testing Transactions and Consistency Boundaries

Transactions are a classic example of the gap between unit and integration tests. Unit tests can verify a service calls repositories in the desired order, yet cannot prove the database rolls back on failure or that transaction boundaries are applied by proxies.

Test these cases:

- When a write fails, do changes in the same transaction roll back?
- When an external call fails, what state is internal data left in?
- Is a database transaction held open while waiting on slow HTTP calls?
- Are outbox records and aggregate updates written in the same transaction?
- Do retries create duplicate records or emit duplicate events?

A database transaction cannot automatically roll back side effects already executed on an HTTP service or message broker. If a use case coordinates multiple systems, design sagas, outboxes, idempotency, or compensating mechanisms and test transition states.

For instance, if an order and an outbox event must be written atomically, integration tests should verify both commit together and roll back together on failure. This commitment cannot be proven by a fake repository in unit tests.

## 9. Testing Message Brokers and Serialization

In asynchronous communication, unit tests can verify an application service builds the right event. Integration tests must verify the adapter serializes the event, routes it to the right topic/queue, and consumers deserialize it properly.

Issues often masked by fakes:

- Wrong topic names or routing keys.
- Serializers failing on certain data types.
- Timestamps or enums serialized differently from the schema.
- Message keys failing to preserve expected partitioning/ordering.
- Consumers failing to handle duplicate messages.
- Misconfigured retry or dead-letter policies.
- Broker acknowledgment settings differing from assumptions.

Schemas and serializers can be tested using payload fixtures without a broker. For broker commitments, use test containers or a dedicated test broker to verify publish/consume and delivery behavior. Do not run full broker integration inside every unit test.

For versioned events, retain fixtures of supported schemas to verify current consumers still read older payloads and new producers do not emit payloads breaking compatibility rules.

## 10. Combining Fakes and Real Implementations by Boundary

An effective strategy does not demand choosing fakes or real implementations for the entire system. Use each where it answers the right question.

| Component | Unit tests | Integration tests |
|---|---|---|
| Domain policy | Use directly, no fake needed if pure | Usually unnecessary |
| Application service | Fake repositories and external ports | Verify wiring and a few coordinated flows |
| SQL repository | Can test pure mappers/helpers | Real database or container |
| HTTP adapter | Test pure conversion logic | Mock server for HTTP; sandbox when needed |
| Message adapter | Test pure event mapping | Test broker and serializer |
| Configuration | Test settings validation | Test binding/profiles inside context |
| Transactions | Test business decisions | Database integration tests |
| Controllers | Test simple mapping logic | MVC slice or HTTP integration tests |

For example, `PlaceOrderService` can be unit tested with `InMemoryOrderRepository` and `RecordingPaymentFake`. `SqlOrderRepository` is tested separately against PostgreSQL. `AcmePaymentAdapter` is tested against a mock HTTP server. A small `@SpringBootTest` verifies wiring for the critical flow.

This produces multiple independent pieces of evidence at each boundary rather than trying to test everything through one massive test.

## 11. Fakes Must Preserve Semantics Consumers Rely On

Simple fakes typically omit characteristics of real implementations. This is acceptable when a test only needs a specific outcome, yet dangerous when fakes stand in for complex guarantees.

For example, an in-memory repository may not simulate:

- Unique constraints.
- Isolation levels.
- Locking and concurrent updates.
- Transaction rollbacks.
- Query ordering.
- Database null handling or collation.

A fake payment gateway might always return approved without simulating idempotency, timeouts, or pending statuses.

Identify which semantics consumers genuinely rely on. If a business rule relies on the repository enforcing uniqueness, integration tests must prove that constraint. If an application service must handle retries safely, adapter or contract tests must check idempotency behavior.

Do not turn fakes into replicas of databases or payment providers. Fakes only need to suffice for unit tests; remaining guarantees must be tested at the layer with real implementations.

## 12. Test Data Must Represent the Contract

Overly simplistic test data can hide mapping and semantic bugs. For example, if every test uses amount `100`, default currency, and UTC timestamps, tests may miss:

- Different currencies.
- Large amounts or boundary values.
- Timestamps crossing midnight in the business timezone.
- Nulls or missing fields.
- New or unknown enum values.
- Unicode characters and data requiring escaping.
- Multiple line items or unstable ordering.

Create meaningful fixtures named after the scenario. Avoid a giant object builder with defaults for every field that obscures which data actually matters to the test.

In integration tests, isolate data per test or test class. Use transaction rollback where suitable, dedicated schemas, dedicated database containers, or explicit cleanup. Never let tests depend on data created by an earlier test.

## 13. Keeping Integration Tests Stable and Diagnosable

Integration tests touching infrastructure can be slow and sensitive to the environment. To keep suites reliable:

- Spin up reproducible test infrastructure, preferring containers or isolated test services.
- Never call production APIs or use production credentials.
- Use bounded timeouts and contextual failure messages.
- Fix clocks and seeds when time/randomness affects outcomes.
- Clean up data and resources after tests.
- Avoid sharing mutable state across parallel tests.
- Log sanitized requests/responses (stripped of secrets) when adapter tests fail.
- Retry tests only for clear technical reasons; never use retries to mask flakiness.
- Separate slow suites from unit suites so developers keep fast feedback.
- Run integration suites in CI before merge or release based on risk.

If a test passes only when run standalone, look for shared state, execution order, fixed ports, temp files, or shared resources. Do not solve it by disabling parallelism across the whole system if only one test group has an issue.

## 14. A Testing Flow from Unit to Integration

Suppose the requirement is placing an order, charging payment, and emitting an `OrderPaid` event.

Evidence can be structured as:

~~~mermaid
flowchart TD
    A[PlaceOrderService unit test] --> B[Payment adapter integration test]
    A --> C[Order repository integration test]
    A --> D[OrderPaid event contract test]
    B --> E[Application wiring test]
    C --> E
    D --> E
    E --> F[Selected end-to-end flow]
~~~

- Use-case unit tests verify business rules and handling of payment outcomes.
- Payment adapter integration tests verify HTTP requests, responses, and timeout mapping.
- Repository integration tests verify persistence, constraints, and transactions.
- Event contract tests verify schema, versioning, and semantics.
- Wiring tests verify Spring provides the right adapters and proxies.
- Selected end-to-end tests verify a critical flow running across deployed components.

If unit tests pass while adapter tests fail, the bug likely lies in translation or protocol handling. If adapter tests pass while wiring tests fail, configuration or bean selection is at fault. If boundary tests pass while end-to-end fails, investigate environment config, deployment ordering, or unmodeled interactions.

This layering speeds up root-cause localization while preserving independent testability.

## 15. Avoiding Duplication Between Unit and Integration Tests

You do not need to write the same test matrix at every layer. Choose tests by responsibility:

- Unit tests cover broad business branches, edge cases, and outcomes.
- Adapter integration tests focus on mapping, protocols, and technology semantics.
- Contract tests verify commitments between two sides.
- Wiring tests focus on configuration and implementation selection.
- End-to-end tests verify selected high-value flows.

For example, you do not need to test every `DeclineReason` by booting Spring and a database if that logic is pure use-case behavior. Yet you do need to test that a provider HTTP response carrying a specific decline code maps properly to `PaymentResult.Declined`.

Every test should answer a distinct question. If you cannot explain what bug a test catches that other tests do not, the test may be duplicated or placed at the wrong layer.

## 16. Common Mistakes

- **Unit tests with fakes only:** leaves real adapters, schemas, wiring, and transactions untested.
- **Assuming mocks verify partner APIs:** mocks verify only how tests were configured, not that real requests follow the protocol.
- **Using H2 instead of the production database without evaluating differences:** may miss SQL, type, index, or isolation behavior.
- **Using a single end-to-end integration test for every branch:** slow suites and hard-to-pinpoint failures.
- **Using a fake repository to conclude transactions work:** fakes do not simulate database transactions.
- **Fakes always returning success:** skips errors, timeouts, unknown outcomes, and idempotency.
- **Asserting too many internal calls:** tests break easily on refactoring.
- **Testing only that the Spring context starts:** bean existence does not mean the right implementation was wired.
- **Ignoring schemas and serialization:** internal objects look right while wire payloads are wrong.
- **Using overly simple default data:** hides unit, timezone, null, and ordering bugs.
- **Integration tests sharing data:** results depend on order or fail under parallelism.
- **Retrying to hide flaky tests:** underlying instability persists.
- **Running tests against production services:** risks side effects and external dependency failures.

## 17. Process for Designing a Test Suite for a Boundary

When adding or changing a dependency, follow these steps:

1. **Describe the contract:** define inputs, outcomes, errors, side effects, idempotency, and semantics to uphold.
2. **Write consumer unit tests:** use fakes to test logic against representative outcomes.
3. **Write provider adapter tests:** verify mapping, serialization, protocols, and errors against real technology or test servers.
4. **Add contract tests:** use shared suites or schema fixtures to confirm the provider meets consumer needs.
5. **Test wiring:** verify dependency injection, qualifiers, profiles, transactions, and proxies in the right context.
6. **Test persistence/message semantics:** use test databases or brokers when commitments depend on the technology.
7. **Pick a few end-to-end flows:** verify critical paths in a production-like environment.
8. **Isolate test data:** use dedicated fixtures, containers, schemas, or temporary resources.
9. **Organize suites by speed and risk:** unit tests run frequently; integration and end-to-end run at appropriate CI/release stages.
10. **Trace failures by layer:** use contextual logs and assertions to pinpoint the exact violated boundary.

## 18. Checklist

- [ ] Every unit test verifies a component's behavior through an explicit contract.
- [ ] Fakes and mocks replace only boundaries requiring isolation.
- [ ] Integration tests exist for critical adapters with appropriate databases, HTTP, filesystems, or brokers.
- [ ] Contract tests check semantics that type signatures alone cannot express.
- [ ] Wiring tests cover Spring configuration, qualifiers, profiles, and key proxies.
- [ ] Transactions and rollbacks are tested against real databases where needed.
- [ ] Timeouts, unknown outcomes, retries, and idempotency have appropriate tests.
- [ ] Serialization, schema versions, and unknown values are tested.
- [ ] Tests use data representative of units, timezones, nulls, and boundary values.
- [ ] Test data and resources are isolated with explicit cleanup.
- [ ] Integration tests do not depend on production services.
- [ ] End-to-end tests focus on selected high-value flows.
- [ ] Each layer has its own focus, avoiding repeating the same test matrix.
- [ ] CI runs the right suites by risk before merge or release.

Combining unit and integration testing proves both sides of loose coupling: a component can be tested in isolation through its contract, and real implementations still collaborate properly when wired together. Unit tests quickly verify rules; adapter, contract, and wiring tests verify translation, protocols, configuration, and semantics; end-to-end tests confirm critical flows. When each layer answers its own question, fakes do not create a false sense of security and architectural boundaries are backed by appropriate evidence.
