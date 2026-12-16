# Demonstrating Swapping a Storage or Provider Adapter While Keeping Business Logic Intact

## Objectives

A system may need to swap its database, persistence library, or external provider as cost, scalability, reliability, or operational requirements change. If business logic calls provider APIs directly, infrastructure changes easily bleed into use cases and the domain. A deployment decision then becomes a business-logic change across multiple layers.

Loosely coupled design places a stable contract between business logic and integration. The application defines capabilities needed by use cases through ports; adapters implement ports using specific technologies; the composition root chooses adapters and wires them up. When switching from JPA to JDBC, or swapping a payment gateway for another provider, business logic continues operating against the same contract.

This does not mean all providers are equivalent or that migration takes zero effort. Adapters must map differences in data, errors, transactions, consistency, security, and semantics. When two providers behave differently, those differences must be handled at the integration boundary with explicit decisions about permitted business behavior.

This lesson demonstrates how to design ports, swap storage or provider adapters, select implementations at the composition root, test multiple adapters against the same contract, and migrate data safely.

After this lesson, you can:

- Separate business logic from storage or provider details.
- Design small ports owned by the application.
- Separate domain models from provider entities or SDKs.
- Swap adapters without modifying business rules.
- Translate provider semantics and errors into stable contracts.
- Select implementations at the composition root using validated configuration.
- Use contract tests and integration tests to verify each adapter.
- Plan migration, cutover, and rollback when replacing storage systems or providers.

## 1. Identify What Needs to Stay Stable

Suppose an order-placing use case needs to:

1. Read order details.
2. Calculate and enforce business rules.
3. Request payment authorization.
4. Persist order state.
5. Return the result to the caller.

Rules such as requiring at least one order line, positive quantities, or confirming orders only from valid states belong to the domain/application. Persisting orders via JPA, JDBC, or a document database is an implementation detail. Calling a payment gateway via SDK A or HTTP API B is also an integration detail.

~~~mermaid
flowchart TD
    U[Use case: place order] --> D[Domain rules]
    U --> P1[OrderRepository port]
    U --> P2[PaymentPort]
    P1 --> A1[JPA adapter]
    P1 --> A2[JDBC adapter]
    P2 --> A3[Provider A adapter]
    P2 --> A4[Provider B adapter]
    C[Composition root] -. selects and wires .-> A1
    C -. selects and wires .-> A3
~~~

Ports describe what the application needs. Adapters translate between ports and external technologies. The composition root creates implementations and passes them into use cases.

When swapping providers, changes should stay concentrated in adapters, configuration, and corresponding integration tests. If business conditions, pricing calculations, or state-transition rules must change simply because a new SDK uses different data types, the integration boundary is leaking provider details.

## 2. Defining Ports from Business Needs

A port should describe the capability a use case needs using application/domain data types. It should not copy the API of a database or external SDK.

Order persistence port example:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

Payment port:

~~~java
public interface PaymentPort {
    PaymentResult authorize(
        PaymentRequest request,
        IdempotencyKey idempotencyKey
    );
}
~~~

Types like Order, OrderId, PaymentRequest, and PaymentResult belong to the application's language. They should not be JPA entities, JDBC ResultSets, or SDK-specific request/response objects.

Ports must be small enough for the use case. If the application only needs to find orders by ID and save changes, do not expose the entire Spring Data repository API such as query builders, entity managers, or specification frameworks.

### 2.1. Do Not Design Ports Merely to Wrap an API

An interface with a different name that keeps every provider method intact does not form a useful boundary. A port should express required capabilities and semantics:

- Use business-oriented names.
- Accept application-owned data types.
- Return outcomes or errors with stable meanings.
- Expose only operations consumers need.
- Do not leak transaction handles, sessions, SDK objects, or unnecessary HTTP responses.

If the application must call a method that exists solely for a specific provider, check whether that is a real business need or a detail the adapter should handle.

## 3. Keeping Use Cases Independent of Adapters

The use case accepts ports via its constructor. It does not know which implementation is active:

~~~java
public final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public PlaceOrderService(
        OrderRepository orders,
        PaymentPort payments
    ) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
    }

    public PlaceOrderResult execute(PlaceOrderCommand command) {
        Order order = Order.create(command.customerId(), command.lines());

        PaymentResult payment = payments.authorize(
            PaymentRequest.from(order),
            command.idempotencyKey()
        );

        if (!payment.authorized()) {
            return PlaceOrderResult.paymentRejected(payment.reason());
        }

        order.markPaid(payment.authorizationId());
        orders.save(order);

        return PlaceOrderResult.placed(order.id());
    }
}
~~~

The snippet illustrates a simplified flow; real systems must define transaction boundaries between saving the order and calling the payment provider, handle timeouts with unknown outcomes, and enforce idempotency. The key point here is that the use case calls only the PaymentPort and OrderRepository contracts. It does not need to know which payment gateway is used or which technology persists data.

When swapping adapters, the constructor and use case logic remain intact as long as contracts do not change. If a contract needs modification because business requirements genuinely changed, that is an intentional change requiring separate review.

## 4. Swapping Storage Adapters: JPA to JDBC

Suppose the application initially uses JPA. The persistence adapter maps between domain objects and JPA entities:

~~~java
@Entity
@Table(name = "orders")
class OrderJpaEntity {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    private BigDecimal total;

    protected OrderJpaEntity() {}

    static OrderJpaEntity fromDomain(Order order) {
        OrderJpaEntity entity = new OrderJpaEntity();
        entity.id = order.id().value();
        entity.status = order.status();
        entity.total = order.total().amount();
        return entity;
    }

    Order toDomain() {
        return Order.restore(
            new OrderId(id),
            status,
            Money.vnd(total)
        );
    }
}
~~~

The adapter implements the port:

~~~java
@Repository
final class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository data;

    JpaOrderRepositoryAdapter(SpringDataOrderRepository data) {
        this.data = data;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return data.findById(id.value())
            .map(OrderJpaEntity::toDomain);
    }

    @Override
    public void save(Order order) {
        data.save(OrderJpaEntity.fromDomain(order));
    }
}
~~~

When switching to JDBC, create another adapter while preserving the same port:

~~~java
@Repository
final class JdbcOrderRepositoryAdapter implements OrderRepository {
    private final JdbcTemplate jdbc;

    JdbcOrderRepositoryAdapter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jdbc.query(
            "select id, status, total from orders where id = ?",
            this::mapOrder,
            id.value()
        ).stream().findFirst();
    }

    @Override
    public void save(Order order) {
        jdbc.update(
            "update orders set status = ?, total = ? where id = ?",
            order.status().name(),
            order.total().amount(),
            order.id().value()
        );
    }

    private Order mapOrder(ResultSet rs, int row) throws SQLException {
        return Order.restore(
            new OrderId(rs.getObject("id", UUID.class)),
            OrderStatus.valueOf(rs.getString("status")),
            Money.vnd(rs.getBigDecimal("total"))
        );
    }
}
~~~

PlaceOrderService does not need to know JPA or JDBC. The change stays inside the persistence adapter and wiring configuration.

This example assumes both adapters share the same relational schema. If switching to a document database, mapping, queries, transactions, and consistency can differ much more. In that case, carefully check the semantics promised by the port rather than simply creating a class that implements the interface.

## 5. Swapping External Providers via Adapters

Suppose the application uses Provider A for payments. A's SDK has its own request and response types. Do not bring those types into the application layer.

Adapter A converts application types to the SDK:

~~~java
final class ProviderAPaymentAdapter implements PaymentPort {
    private final ProviderAClient client;

    ProviderAPaymentAdapter(ProviderAClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(
        PaymentRequest request,
        IdempotencyKey key
    ) {
        ProviderAResponse response = client.authorize(
            ProviderARequest.from(request),
            key.value()
        );

        return PaymentResult.fromProviderA(response);
    }
}
~~~

When switching to Provider B, the new adapter maps the same contract:

~~~java
final class ProviderBPaymentAdapter implements PaymentPort {
    private final ProviderBClient client;

    ProviderBPaymentAdapter(ProviderBClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(
        PaymentRequest request,
        IdempotencyKey key
    ) {
        ProviderBResult response = client.createAuthorization(
            ProviderBPayload.from(request),
            key.value()
        );

        return PaymentResult.fromProviderB(response);
    }
}
~~~

The application still receives a PaymentResult with stable semantics, such as authorized, declined, or pending. Adapters convert provider-specific statuses and errors into states the use case understands.

Do not merely rename enums to look alike when two providers have different semantics. For example, one provider returns authorized once funds are held, while another returns accepted when it has only queued the request asynchronously. Those two outcomes are not equivalent. The contract must distinguish pending from authorized so business logic does not mark payment completed too early.

## 6. The Composition Root Selects the Implementation

Adapter selection belongs to the composition root, typically Spring configuration or bootstrap code. Application services do not read configuration or look up providers themselves.

Example configuration by storage type:

~~~yaml
orders:
  storage: jpa
~~~

A Spring configuration can choose the adapter:

~~~java
@Configuration
class OrderStorageConfiguration {

    @Bean
    @ConditionalOnProperty(
        name = "orders.storage",
        havingValue = "jpa"
    )
    OrderRepository jpaOrderRepository(
        SpringDataOrderRepository data
    ) {
        return new JpaOrderRepositoryAdapter(data);
    }

    @Bean
    @ConditionalOnProperty(
        name = "orders.storage",
        havingValue = "jdbc"
    )
    OrderRepository jdbcOrderRepository(JdbcTemplate jdbc) {
        return new JdbcOrderRepositoryAdapter(jdbc);
    }
}
~~~

Explicitly define the default and behavior when configuration is invalid. If no implementation is created, the application should fail fast at startup with an understandable message instead of booting and failing on the first use case call.

Configuration enums or typed properties can restrict valid values. Do not let business services call ApplicationContext.getBean or use string keys to locate implementations.

With Spring, ensure each profile creates exactly one bean for the corresponding port, or provide an explicit selection mechanism when multiple adapters are registered simultaneously.

## 7. Keeping Semantics Stable When Adapters Change

Adapters do not merely convert data types. They must preserve the semantics expected by the application.

For storage, clarify:

- Where are IDs generated, and are they stable?
- Is save an insert, update, or upsert?
- Does findById return committed data?
- Is query ordering guaranteed?
- Does pagination use the same sorting rules?
- Are transactions and isolation levels equivalent?
- Is there optimistic locking or version checking?
- How are null, precision, and timezones represented?
- How is a duplicate-key error mapped?

For external providers, clarify:

- Does a timeout mean the request was not processed or the outcome is unknown?
- Can retries create duplicate transactions?
- How long are idempotency keys retained?
- Do statuses share identical meanings across providers?
- How are rate limits and quotas handled?
- Can webhooks arrive before synchronous responses?
- Do providers support cancel, refund, or reconciliation identically?

If an adapter cannot fulfill part of the contract, never pretend it succeeded. You may need to adjust the port to represent real limitations, or conclude that the new provider does not suit the use case.

## 8. Handling Data Differences via Adapter Mapping

The domain model should not be distorted to fit a provider's schema. Adapters are responsible for conversion.

For example, provider A uses status SUCCESS, provider B uses SETTLED, while the application uses PaymentStatus.CAPTURED. Each adapter maps its statuses:

~~~java
PaymentStatus mapProviderAStatus(String value) {
    return switch (value) {
        case "SUCCESS" -> PaymentStatus.CAPTURED;
        case "PENDING" -> PaymentStatus.PENDING;
        case "DECLINED" -> PaymentStatus.DECLINED;
        default -> PaymentStatus.UNKNOWN;
    };
}
~~~

If UNKNOWN cannot be handled safely, the adapter must return an explicit integration error or an undetermined status. Never map unrecognized values to CAPTURED merely to avoid errors.

For storage, adapters can map legacy columns, different field names, or historical data into the domain model. Yet mappings must preserve invariants. If legacy data cannot be represented by the current domain model, migration or a policy for handling invalid data is needed.

## 9. Transactions and Consistency Are Part of the Contract

Swapping a storage adapter can alter transaction behavior. For example, a JPA adapter joins Spring-managed transactions, whereas a new adapter writing to two data stores or calling remote storage cannot participate in the same ACID transaction.

The application should not assume every adapter offers identical guarantees unless the port defines them.

Determine:

- Which operations must be atomic?
- Is read-your-writes required?
- Is eventual consistency acceptable?
- When save fails, what error category does the use case receive?
- Is optimistic concurrency or a version token required?
- Is an outbox needed to publish events after commit?

If a use case needs to save an order and publish an OrderPlaced event, do not assume a database transaction automatically spans the broker. The outbox pattern can record data and event entries in the same transaction, then a publisher sends the event afterward.

If the payment provider is a remote system, a database transaction cannot roll back captured funds. A saga/compensation workflow or an appropriate pending state is needed. Swapping providers must not lose these business guarantees.

## 10. Testing the Same Contract Across Multiple Adapters

When multiple adapters implement the same port, run a shared contract test suite to verify identical semantics at the level expected by the application.

Example test suite for OrderRepository:

~~~java
abstract class OrderRepositoryContract {

    protected abstract OrderRepository repository();

    @Test
    void savesAndFindsOrder() {
        Order order = sampleOrder();

        repository().save(order);

        Order loaded = repository()
            .findById(order.id())
            .orElseThrow();

        assertEquals(order.id(), loaded.id());
        assertEquals(order.status(), loaded.status());
        assertEquals(order.total(), loaded.total());
    }
}
~~~

Both the JPA and JDBC adapters can extend this contract test while running against a dedicated test database:

~~~java
class JpaOrderRepositoryContractTest
    extends OrderRepositoryContract {
    // create JPA adapter backed by test database
}

class JdbcOrderRepositoryContractTest
    extends OrderRepositoryContract {
    // create JDBC adapter backed by test database
}
~~~

The shared contract suite tests port behavior. Dedicated integration tests are still needed to verify mapping, transactions, indexes, locking, and how each adapter works with the concrete database.

For PaymentPort, contracts can verify:

- Successful authorization returns an authorization ID.
- Declines are represented as declined rather than generic exceptions.
- Timeouts with unknown outcomes are distinguished from declines.
- Retries with the same idempotency key do not create duplicate transactions.
- Provider-specific responses map accurately.
- Authentication or rate-limit errors are classified appropriately.

Mocked tests alone cannot be assumed to prove external providers. Sandbox contract/integration tests should be run where appropriate while controlling cost, quotas, and test data.

## 11. Testing Use Cases Independently of Concrete Adapters

Application tests should use fake ports to verify business rules:

~~~java
@Test
void doesNotMarkOrderPaidWhenPaymentIsDeclined() {
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    StubPaymentPort payments = StubPaymentPort.declined();

    PlaceOrderService service =
        new PlaceOrderService(orders, payments);

    PlaceOrderResult result = service.execute(sampleCommand());

    assertTrue(result.paymentRejected());
    assertTrue(orders.findAll().isEmpty());
}
~~~

This test does not need to know whether storage uses JPA or JDBC, or whether the payment provider is A or B. It verifies that the use case obeys the rule: when payment is declined, the order is not marked paid.

Additional testing layers:

- **Domain unit tests:** protect invariants and state transitions.
- **Application unit tests:** use fake ports to verify orchestration.
- **Adapter contract tests:** all implementations satisfy the same port.
- **Adapter integration tests:** confirm real technology mappings and semantics.
- **Composition tests:** the right adapter is chosen per configuration.
- **End-to-end tests:** critical business flows work in a production-like environment.

## 12. Migrating Storage Safely

Swapping adapters does not mean merely flipping a property. When data resides in an old store, a migration plan is needed.

A typical process:

1. **Inventory data and queries:** identify tables, indexes, constraints, sequences, queries, and batch jobs in use.
2. **Define the target model:** verify the domain can represent data in the new store without losing semantics.
3. **Build the new adapter:** implement the same port and run contract tests.
4. **Prepare schemas or collections:** create new structures and verify access permissions.
5. **Backfill data:** migrate historical data and reconcile row counts, checksums, or invariants.
6. **Test reads:** compare query outputs between old and new stores using representative datasets.
7. **Choose a write strategy:** establish the source of truth during the transition phase.
8. **Controlled cutover:** shift traffic or configuration to the new adapter incrementally.
9. **Monitor:** observe errors, latency, data drift, and business metrics.
10. **Roll back or finalize:** preserve safe rollback capability; retire the old store only after evidence confirms readiness.

Do not perform arbitrary dual-writes to two stores. If a write succeeds in store A yet fails in store B, data drifts. When dual-writing is mandatory, implement retries, idempotency, reconciliation, and an explicit source of truth. Outbox or CDC may be used depending on architecture.

## 13. Switching External Providers Safely

For providers such as payments, email, file storage, or identity, evaluate both synchronous and asynchronous behavior.

Before swapping providers:

- Compare API capabilities and semantics.
- Check SLAs, quotas, rate limits, and costs.
- Define authentication and secret management.
- Compare timeouts, retries, and idempotency.
- Check webhooks, events, and message ordering.
- Determine how reconciliation works when outcomes are unknown.
- Check data requirements, storage regions, and compliance.
- Verify sandbox and test account availability.

Traffic can be rolled out in cohorts if business rules allow. However, do not route arbitrarily per request if the same customer/order could be processed by two providers with inconsistent states and data. Define routing keys, the source of truth, and how historical transactions are queried.

For payments, transactions created on an old provider often still need querying, refunding, or reconciling at that exact provider. Switching providers for new transactions does not transfer ownership of historical transactions.

## 14. Keeping Adapters Swappable Without Hiding Differences

A stable port should not force every provider into an impoverished abstraction or false assumptions.

For example, two providers may differ:

- Provider A supports separate authorization and capture.
- Provider B supports immediate charge only.
- Provider A supports partial refunds.
- Provider B supports full refunds only.
- One storage engine supports multi-record transactions.
- Another storage engine guarantees atomicity only per document.

If a use case needs a specific capability that the new provider lacks, there are three options:

1. Reject that provider because it does not meet requirements.
2. Design a strongly typed supplementary capability that use cases depend on only when needed.
3. Intentionally modify business behavior if the organization accepts the new semantics.

Do not hide limitations by having an adapter simulate behavior the provider does not support. For example, do not return capture success if the provider only accepted an asynchronous request.

Small capability interfaces can be used:

~~~java
public interface RefundPort {
    RefundResult refund(
        PaymentReference payment,
        Money amount,
        IdempotencyKey key
    );
}
~~~

If a provider does not support partial refunds, the adapter must return an unsupported outcome per contract or not be registered for use cases requiring that capability.

## 15. Monitoring Adapters After Switching

Once the new adapter enters production, track metrics per use case and provider to spot discrepancies.

Monitor:

- Success/failure rates by adapter.
- Latency percentiles and timeouts.
- Retries and idempotency conflicts.
- Mapping errors or unrecognized provider values.
- Records read/written and reconciliation discrepancies.
- Transaction rollbacks and optimistic lock conflicts.
- Queue backlogs or webhook delays.
- Business outcomes such as successful orders placed or pending payments.

Do not monitor only HTTP 2xx or database connections. An adapter may succeed technically while mapping semantics incorrectly. Include business metrics and correlation IDs in logs to trace a use case across boundaries.

Avoid logging secrets, card details, or sensitive personal data. Store only identifiers and metadata needed for investigation.

## 16. Common Mistakes

**Bringing provider SDKs or entities into domain/application.** Use cases become locked to technology. Use application types and adapter mapping.

**Creating interfaces that copy a provider API verbatim.** Ports fail to insulate change. Design around consumer needs and business semantics.

**Assuming all adapters behave identically.** Transactions, consistency, timeouts, and statuses can differ. Specify guarantees in contracts and test each implementation.

**Changing configuration only without testing the new adapter.** The application may boot yet fail on real operations. Run contract, integration, and composition tests.

**Forcing a capability-lacking provider into an overly broad interface.** The adapter ends up faking support or returning wrong outcomes. Split capabilities or reject that provider.

**Dual-writing without reconciliation.** Data across two stores can diverge. Establish source of truth, idempotency, and recovery.

**Migrating data without checking semantics.** Matching record counts do not prove values are right. Reconcile invariants, units, timezones, and states.

**Swapping providers while abandoning historical transactions.** Webhooks, refunds, or reconciliation may still require the old provider. Maintain handling for legacy data and transactions for the required retention window.

**Using a service locator to select adapters.** Consumers must know keys or containers. Let the composition root select and inject implementations.

**Extracting abstractions prematurely.** Interfaces without realistic variation add mapping and classes. Create ports when they protect meaningful boundaries.

## 17. Process for Reviewing an Adapter/Provider Swap

When replacing storage or providers, reviewers can follow this sequence:

1. **Identify protected use cases:** which business flows must stay unchanged?
2. **Read the port:** does the contract express application needs accurately?
3. **Compare semantics:** do the old and new adapters share the same guarantees?
4. **Check mappings:** are data types, statuses, errors, units, and timezones converted properly?
5. **Check wiring:** does the composition root select the right implementation and fail fast on invalid config?
6. **Run contract tests:** do both adapters satisfy the same published behavior?
7. **Run integration tests:** do transactions, queries, SDKs, webhooks, and lifecycles work?
8. **Check migration:** how is legacy data migrated and reconciled?
9. **Check rollback:** can you revert without data loss or duplicate processing?
10. **Observe after deployment:** do technical and business metrics confirm equivalent behavior?

Quick checklist:

| Criterion | Required evidence |
|---|---|
| Business logic unchanged | Domain/application unit tests remain intact |
| Stable port | Signatures use application types without leaking SDK/ORM |
| New adapter correct | Contract tests pass |
| Integration technology sound | Integration tests against real database/provider |
| Wiring accurate | Composition tests and configuration validation |
| Semantics preserved | Mapping tests for statuses, money, time, and errors |
| Safe migration | Backfill, reconciliation, and cutover plan |
| Feasible rollback | Source-of-truth and post-cutover data plan |
| Production observable | Metrics, alerts, correlation, and runbook |

## Conclusion

Swapping a storage or provider adapter while keeping business logic intact is achievable when the application owns a stable port, the domain does not depend on external technology types, and adapters take responsibility for mapping data, errors, and semantics. The composition root chooses implementations and passes them into use cases. The same contract tests must run across adapters, paired with integration tests to verify guarantees specific to each technology. For changes to storage or providers serving production, migration, consistency, idempotency, cutover, and rollback must be managed. The goal is not to make every provider identical, but to keep business rules stable and make the real differences the system must handle explicit.
