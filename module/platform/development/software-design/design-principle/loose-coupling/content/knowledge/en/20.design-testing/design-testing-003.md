# Replacing Dependencies with Semantically Representative Fakes or Stubs

A loosely coupled component collaborates with other components through explicit contracts. When testing, we usually do not want to call a real database, payment provider, message broker, or API for every case. A dependency can be replaced with a test object, but a substitute is only useful when it simulates the semantics that callers rely on.

A **stub** provides predefined answers for calls the test cares about. A **fake** is a simplified implementation that can perform part of the real behavior, such as a repository storing data in memory. Both are test doubles: objects used in place of a real dependency within a test scope. They make tests fast, deterministic, and independent of infrastructure, but they should not arbitrarily fabricate internal details of the dependency.

The core point of this lesson is semantic representativeness. A fake or stub must preserve important contract rules such as data handling, outputs, errors, state, consistency, and idempotency within the test's scope. An overly simplistic fake can make tests pass even though the real implementation would fail; a stub returning arbitrary data can cause a test to verify a scenario that cannot happen in the real system.

After this lesson, you can:

- Distinguish fake, stub, mock, spy, and dummy in testing.
- Choose a fake or stub based on the behavior to verify.
- Design test doubles based on the dependency's contract.
- Deterministically simulate results, errors, state, and boundary data.
- Use contract tests to verify that both fakes and real implementations obey the contract.
- Spot low-fidelity fakes, overly detailed mocks, and tests that create a false sense of security.

## 1. Why Replace Dependencies in Tests?

Suppose `OrderService` needs `OrderRepository` to save orders and `PaymentGateway` to collect payment. Unit tests for order-placement rules do not necessarily need to open a database or call a real payment provider. If tests depend on those systems, tests may:

- Run slowly due to network, transactions, containers, or infrastructure startup.
- Be unstable when external services fail or environment data changes.
- Produce real side effects such as transactions, emails, or messages.
- Struggle to reproduce rare cases like timeouts, authentication failures, or duplicate data.
- Make it hard to tell whether a failure comes from the logic under test or from the environment.

Dependency injection creates an explicit substitution point. Production provides the real adapter; unit tests provide a fake or stub satisfying the same abstraction.

```java
interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}

final class OrderService {
    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    void place(Order order) {
        orders.save(order);
    }
}
```

A test can pass an in-memory implementation into the constructor. `OrderService` does not need to know whether the test uses a database or memory; it only needs the `OrderRepository` contract.

## 2. Distinguishing Types of Test Doubles

The terms are often used closely together, yet they describe distinct roles:

| Type | Role | Example |
|---|---|---|
| Dummy | Object passed in to fill a parameter, but not used by the test | `UnusedAuditContext` in a test unrelated to auditing |
| Stub | Returns preconfigured results for specific calls | `findById(id)` always returns a sample order |
| Fake | Simplified implementation with realistic behavior in a limited scope | In-memory repository storing and finding orders in a map |
| Mock | Records and verifies expected interactions | Verifying the gateway receives exactly one charge command with a specific amount |
| Spy | Wraps or observes an object to record calls while still having behavior | Recording the number of `publish()` calls on a fake adapter |

A mocking library can create stubs, mocks, or spies; the tool does not dictate the role. The role is determined by how the test uses the object. For example, a mock configured only to return data may be acting as a stub; when the test sets expectations on call count and order, it is being used as a mock.

This lesson focuses on fakes and stubs because they often allow replacing dependencies while still testing the behavior of the component under test. Mocks/spies can be helpful when interaction is part of the contract, but should not be used to lock down every internal call.

## 3. What Does Semantic Representativeness Mean?

A semantically representative fake or stub does not need to replicate the entire real implementation. It needs to simulate the rules that matter to callers and tests.

For example, `OrderRepository` has the contract:

- `save(order)` stores the order by ID.
- Saving an order with the same ID updates the current version according to defined rules.
- `findById(id)` returns the latest order or `Optional.empty()` if none exists.
- Callers cannot mutate the repository's internal data through a returned reference.

An in-memory fake should preserve those rules. It does not need SQL, transaction logs, or indexes like a production database, yet it must not return stale records when the contract specifies reading the latest version.

For `PaymentGateway`, a stub can simulate `Accepted`, `Declined`, or `Unavailable`. It does not need to execute real transactions, but the results and error types must match the states published by the contract.

Ask three questions before writing a test double:

1. Which dependency commitments is the caller relying on?
2. Which inputs, results, errors, or state does the test need to control?
3. If the fake/stub differs from the real implementation in some detail, could that detail cause a false pass or false failure?

## 4. Stub: Controlling Dependency Responses

A stub is suitable when a test needs to control return values or errors to drive a component into a specific branch. For example, testing `OrderService` when the customer does not exist:

```java
final class CustomerRepositoryStub implements CustomerRepository {
    private final Map<CustomerId, Customer> customers;

    CustomerRepositoryStub(Map<CustomerId, Customer> customers) {
        this.customers = Map.copyOf(customers);
    }

    @Override
    public Optional<Customer> findById(CustomerId id) {
        return Optional.ofNullable(customers.get(id));
    }
}
```

The test creates the stub with appropriate data:

```java
@Test
void rejectsOrderWhenCustomerDoesNotExist() {
    CustomerRepository customers = new CustomerRepositoryStub(Map.of());
    OrderService service = new OrderService(customers, new InMemoryOrderRepository());

    assertThrows(
        CustomerNotFoundException.class,
        () -> service.place(orderFor(new CustomerId("cus-404")))
    );
}
```

A stub helps the test focus on the branch under test. It does not necessarily need to support writes or multiple states. If a test only needs a fixed response, a small stub is often easier to read than a general-purpose fake.

### Stub Simulating Controlled Errors

A stub can return an error or throw an exception to test how the caller reacts:

```java
final class FailingPaymentGateway implements PaymentGateway {
    private final RuntimeException failure;

    FailingPaymentGateway(RuntimeException failure) {
        this.failure = failure;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        throw failure;
    }
}
```

The test can verify that the service does not mark an order as paid when the gateway reports unavailability. If the contract distinguishes business errors from infrastructure errors, the stub must produce the right error type rather than always throwing a generic `RuntimeException`.

## 5. Fake: Simple Implementation with Realistic Behavior

A fake is suitable when a test needs multiple interactions with the same dependency, and maintaining a simple implementation is clearer than configuring many individual stubs.

Example in-memory repository:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();

    @Override
    public void save(Order order) {
        data.put(order.id(), order.copy());
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id)).map(Order::copy);
    }
}
```

This fake can store multiple orders, look them up by ID, and return copies so callers cannot directly mutate internal state. It fits business tests that need to save and read back, though it does not simulate transactions, concurrent locking, SQL constraints, or database durability.

Fakes must be kept simple. If a fake turns into a mini database with a complex query engine, transaction manager, and concurrency model, maintenance cost may outweigh benefits. When real database characteristics need testing, use integration tests with an appropriate database.

## 6. Choosing Stub or Fake Based on Test Goal

| Testing need | Often suitable choice | Reason |
|---|---|---|
| Need a specific result for one call | Stub | Short setup, scenario is easy to see |
| Need to simulate multiple stateful save/read calls | Fake | Behaves like a lightweight implementation |
| Need to trigger a rare error or timeout | Configurable stub/fake | Test actively triggers the failure mode |
| Need to verify repository contract across operations | Fake running contract tests | Same rules checked across implementations |
| Need to verify real SQL, transactions, or indexes | Integration test with database | Fakes cannot prove infrastructure behavior |
| Need to verify a specific side effect was emitted | Spy/mock or event-recording fake | Interaction is the outcome under test |

There is no rule that fakes are always better than stubs. Choose the smallest object that clearly expresses the scenario and preserves the semantics the test cares about.

## 7. Keeping Test Doubles Aligned with the Dependency Contract

Fakes and real implementations can gradually drift apart as contracts evolve. For example, the real repository starts enforcing a rule against overwriting confirmed orders, while the fake still allows `save()` to replace any state. Unit tests keep passing while production may reject the operation.

Define a shared contract and run the same test suite across implementations:

```java
abstract class OrderRepositoryContractTest {
    protected abstract OrderRepository createRepository();

    @Test
    void savedOrderCanBeReadBack() {
        OrderRepository repository = createRepository();
        Order order = sampleOrder();

        repository.save(order);

        assertEquals(order, repository.findById(order.id()).orElseThrow());
    }

    @Test
    void missingOrderReturnsEmpty() {
        OrderRepository repository = createRepository();

        assertTrue(repository.findById(new OrderId("missing")).isEmpty());
    }
}
```

You can create concrete test classes for `InMemoryOrderRepository` and the real database adapter. The same contract tests help detect when either the fake or the real implementation no longer upholds the shared contract.

Not every characteristic applies to every implementation. For instance, an in-memory fake cannot test durability across process restarts. Split the contract into shared behavior and separate integration tests for characteristics specific to infrastructure implementations.

## 8. Choosing Representative Data, Not Merely Convenient Data

Test doubles must supply data rich enough to exercise the component's decisions. If every test uses a simple order with one line item, tests may miss bugs involving multiple lines, currencies, statuses, or optional data.

A representative dataset should include:

- Normal cases and common values.
- Valid boundaries: minimum quantity, zero total if permitted, empty collections.
- Missing-data cases: ID not found, no results.
- Data with multiple elements or where ordering matters.
- Absent optional values and differences between null/empty if the contract distinguishes them.
- Invalid data and corresponding domain errors.
- Before/after operation states to verify transitions.

Do not generate uncontrolled random data for unit tests. Data should be readable, with descriptive names or factories so readers understand why the test enters that branch.

## 9. Simulating Time and State Deterministically

A fake may need to hold state to simulate a repository, queue, or workflow. Tests should be able to set initial state and observe state after operations.

For example, a fake inventory holding stock quantities:

```java
final class InMemoryInventory implements InventoryGateway {
    private final Map<ProductId, Integer> stock = new HashMap<>();

    void setStock(ProductId product, int quantity) {
        stock.put(product, quantity);
    }

    @Override
    public ReservationResult reserve(ProductId product, int quantity) {
        int available = stock.getOrDefault(product, 0);
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be greater than 0");
        }
        if (available < quantity) {
            return ReservationResult.insufficientStock();
        }
        stock.put(product, available - quantity);
        return ReservationResult.reserved();
    }
}
```

This fake can represent basic rules: do not reserve more than available stock, and requested quantity must be positive. However, if production inventory supports concurrent reservations across multiple instances, a single-threaded fake does not simulate race conditions. Integration or concurrency tests against the real implementation are needed to verify that guarantee.

For time-dependent logic, inject `Clock` instead of calling `Instant.now()` directly in business code. Tests can use `Clock.fixed(...)` for deterministic results. Similarly, inject a scheduler or time abstraction if retry/backoff behavior needs testing.

## 10. Do Not Let Fakes Hide Contract Violations

An overly permissive fake can make tests pass while production rejects the data or has different semantics.

For example, a fake payment gateway that always returns `Accepted` regardless of the request:

```java
final class AlwaysAcceptingPaymentGateway implements PaymentGateway {
    public PaymentResult charge(PaymentRequest request) {
        return PaymentResult.accepted("test-reference");
    }
}
```

This fake is useful when a test only needs a successful payment and validation is tested elsewhere. But it is unsuitable for testing:

- Invalid amounts.
- Unsupported currencies.
- Declined transactions.
- Idempotency when resending requests.
- Timeouts after the provider may have already received the transaction.

If this fake is used for every test, important branches go untested. Maintain dedicated stubs/fakes for failure modes and contract tests for input/output rules.

Fakes must also not silently fix inputs to make tests pass, invent default data absent from the contract, or skip invariants enforced by the real implementation.

## 11. Avoiding Overly Detailed Implementation Mocks

A test might mock every internal call in exact order:

```java
when(repository.findDraft(id)).thenReturn(draft);
when(pricing.calculate(draft)).thenReturn(total);
when(repository.save(any())).thenReturn(saved);
verify(repository).findDraft(id);
verify(pricing).calculate(draft);
verify(repository).save(any());
```

Some interactions need testing, but if a test verifies every call in a rigid sequence, an internal refactoring can fail the test even though outcomes and contracts did not change. The test locks down the implementation instead of protecting behavior.

Prefer verifying observable outcomes and invariants:

- The order is saved with the right status.
- The total is calculated according to policy.
- The gateway is called only when business conditions are valid.
- No side effects occur when validation fails.

Only verify interactions when the interaction itself is a requirement—for example, not calling the payment gateway when an order is invalid, or publishing a required event after a transaction succeeds. Avoid verifying call counts on internal helper methods outside the contract.

## 12. Stubs and Fakes for Errors, Timeouts, and Retries

To test resilience, test doubles must simulate scenarios that can occur under the contract:

- Transient failure followed by success.
- Repeated failures until retry budget is exhausted.
- Timeouts and undetermined outcomes.
- Business errors that must not be retried.
- Slow responses that remain within the deadline.
- Late responses arriving after the caller has timed out.

You can build a fake with a sequence of responses:

```java
final class SequencedPaymentGateway implements PaymentGateway {
    private final Queue<Function<PaymentRequest, PaymentResult>> outcomes;
    private int calls;

    SequencedPaymentGateway(
        Queue<Function<PaymentRequest, PaymentResult>> outcomes
    ) {
        this.outcomes = new ArrayDeque<>(outcomes);
    }

    int calls() {
        return calls;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        calls++;
        Function<PaymentRequest, PaymentResult> outcome = outcomes.remove();
        return outcome.apply(request);
    }
}
```

A test can configure the first call to return a transient error and the second to return accepted, then verify the call count, idempotency key, and final state. For real HTTP client timeouts, this fake is not enough; a stub server or integration test is needed to verify socket timeouts and cancellation.

## 13. Keeping Fidelity in the Right Scope

Fidelity is the degree to which a test double reflects the real dependency. A fake does not need to be identical to a database or payment provider, but it needs to match the rules affecting the test's conclusions.

| Dependency characteristic | Can fake/stub simulate it? | When real implementation is needed |
|---|---|---|
| Data mapping and business results | Yes | Contract/integration tests verifying the adapter |
| Returning errors by defined type | Yes | Checking actual status/exception mapping |
| Saving/reading simple state | Yes, with an in-memory fake | Transactions, indexes, durability, and query semantics |
| Caller timeout logic | Can use fake clock/future | Actual socket, DNS, TLS, and client timeouts |
| Single-process concurrency | Can partially simulate | Real infrastructure locks, isolation, and race conditions |
| Exactly-once side effects | Should not assume fakes prove this | Integration testing with real idempotency/storage |
| Service retry policy | Yes | Testing adapter/network retries if SDK has its own retry |

Use test doubles to verify caller logic, then use integration/contract tests to verify boundaries with real implementations. Do not use a simple fake as proof of every production system property.

## 14. A Shared Contract Test Suite for Fakes and Real Adapters

When multiple implementations exist for the same port, create a contract test suite that runs against each implementation. For example, `CustomerRepository` has an in-memory fake and a database adapter.

Contract tests can verify:

- Saving then reading returns the same business data.
- A nonexistent ID returns absence per the contract.
- Uniqueness or conflict rules are properly represented.
- Returned data does not let callers accidentally mutate internal state.
- Ordering or consistency is maintained if promised by the contract.

Do not put database-only characteristics into the shared contract, such as specific transaction isolation levels or durability across restarts. Those characteristics need dedicated tests for the database adapter.

One way to organize tests:

```java
abstract class CustomerRepositoryContractTest {
    protected abstract CustomerRepository createRepository();

    @Test
    void savesAndFindsCustomerById() {
        CustomerRepository repository = createRepository();
        Customer customer = customer("cus-18");

        repository.save(customer);

        assertEquals(customer, repository.findById(customer.id()).orElseThrow());
    }

    @Test
    void returnsEmptyForUnknownId() {
        CustomerRepository repository = createRepository();

        assertTrue(repository.findById(new CustomerId("unknown")).isEmpty());
    }
}
```

Concrete test classes instantiate either the fake or the real repository in a test container. That prevents the fake from silently drifting away from the contract as the production adapter evolves.

## 15. Organizing Tests by Collaboration Boundary

When testing a use case, decide which dependencies should be replaced and which should run for real:

- **Unit tests:** replace all out-of-scope dependencies with fakes/stubs; focus on use-case logic.
- **Component tests:** run the component with selected adapters or fake servers to verify wiring and mapping.
- **Integration tests:** use real databases/brokers/clients in a controlled environment to verify infrastructure behavior.
- **Contract tests:** run the same checks across implementations to verify the shared contract.

You do not need to use fakes for everything. If an adapter can run quickly with a database test container and transaction behavior is what is under test, using real infrastructure provides stronger evidence. Conversely, there is no need to boot the whole system to test a validation branch in a service.

## 16. Managing State in Fakes

Stateful fakes must be reset or freshly created for each test. Sharing an instance across tests allows data from an earlier test to affect later tests and create order-dependent results.

Good practices:

- Create a new fake in each test or isolated fixture.
- Provide clearly named setup methods like `givenCustomer(...)`, `setStock(...)`.
- Do not let tests directly access the fake's internal map/list.
- Provide small queries to verify state observable through the contract.
- Clear queues, clocks, schedulers, and recorded calls between scenarios.
- Avoid shared mutable static fakes across the entire test suite.

If a fake needs many methods solely for tests to set up state, consider a builder/test fixture or factory to construct initial state. Do not expand production APIs just to serve a fake; test helpers can have their own API.

## 17. Preventing Fakes from Becoming a Second Implementation to Maintain

A complex fake can gradually become its own product: accumulating options, configuration, state, and custom logic. Then the test double risks harboring bugs—matching or differing from production—without corresponding test coverage.

Keep fakes small by:

- Implementing only the operations needed for contract tests and unit tests.
- Not simulating SQL details, network protocols, or thread scheduling unless tests need them.
- Not adding behavior absent from the contract.
- Using dedicated stubs for special scenarios instead of adding dozens of flags to a shared fake.
- Running shared contract tests on both fakes and real adapters.
- Clearly documenting which characteristics the fake does not simulate so others do not over-infer from it.

If many tests need a large fake, split it by port/capability or use a test-support library with clear ownership. Do not let one global fake know every service in the application.

## 18. Combined Example: Testing the Order-Placement Use Case

The use case needs to verify a valid customer, save the order, and collect payment. You can use a customer stub, a fake repository, and a payment gateway stub:

```java
@Test
void savesOrderAfterPaymentIsAccepted() {
    Customer customer = customer("cus-18");
    CustomerRepository customers = new CustomerRepositoryStub(
        Map.of(customer.id(), customer)
    );
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    PaymentGateway payments = new PaymentGatewayStub(
        PaymentResult.accepted("pay-901")
    );

    PlaceOrder useCase = new PlaceOrder(customers, orders, payments);

    OrderReceipt receipt = useCase.execute(validOrderRequest(customer.id()));

    Order saved = orders.findById(receipt.orderId()).orElseThrow();
    assertEquals(OrderStatus.CONFIRMED, saved.status());
    assertEquals("pay-901", saved.paymentReference());
}
```

This test verifies an observable business outcome. The payment stub represents an accepted transaction under the contract; the fake repository stores and reads order state. Other tests should cover declined payments, nonexistent customers, transient failures, and timeouts.

Do not infer that the production database shares the exact semantics merely because the in-memory fake works. The database adapter needs separate contract/integration tests to verify mapping, transactions, and constraints.

## 19. Common Mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Stub returns arbitrary results ignoring the contract | Tests pass with states that cannot happen | Create valid fixtures and simulate proper errors/outcomes |
| Fake skips invariants | Caller logic is tested against behavior different from production | Keep rules callers rely on; run contract tests |
| Mocking every internal call | Tests tightly coupled to implementation | Prefer outcomes and invariants; mock meaningful interactions |
| Using fakes to prove transaction/database behavior | Tests do not verify real infrastructure | Add integration tests |
| Sharing mutable fakes across tests | Tests depend on execution order and stale data | Create fresh instances or reset in a controlled way |
| Overly complex fake | Increases maintenance cost and bugs in test support | Keep fakes minimal; use stubs for special cases |
| Not checking fakes against a shared contract | Fakes silently drift from real implementations | Run the same contract suite across implementations |
| Using overly simple data | Misses boundaries and special states | Choose representative fixtures per the contract |

## 20. Process for Creating Semantically Representative Fakes or Stubs

When writing tests for a component with dependencies, follow these steps:

1. **Read the dependency contract.** List inputs, outputs, errors, side effects, state, and invariants callers rely on.
2. **Define the test goal.** Does the test need a specific response, a stateful implementation, or a recorded interaction?
3. **Choose the minimal test double.** Use a stub for predefined responses; use a fake when multi-step behavior is needed; use mocks/spies only when interaction itself must be verified.
4. **Create representative data.** Include normal cases, boundaries, absence, errors, and meaningful state.
5. **Preserve important semantics.** Do not skip validation, invariants, update rules, or error types callers rely on.
6. **Write tests through abstractions.** The component receives fakes/stubs via constructor or port; tests do not depend on concrete classes outside the contract.
7. **Verify state and side effects.** Check outputs, stored data, meaningful call counts, and absence of wrong side effects.
8. **Run shared contract tests.** Compare fakes with real adapters/implementations within the shared contract scope.
9. **Add integration tests for what fakes do not simulate.** Transactions, concurrency, protocols, durability, and network timeouts need evidence from appropriate infrastructure.
10. **Keep test doubles small and independent.** Reset state, avoid uncontrolled real sleeps/clocks, and document fidelity limits.

## Key Takeaways

Fakes and stubs replace dependencies to test components quickly, deterministically, and without side effects from real infrastructure. Stubs provide predefined responses; fakes are simple working implementations, such as in-memory repositories. They yield trustworthy evidence only when they preserve the semantics callers rely on: data, outputs, errors, state, and invariants. Choose the smallest test double that fits the goal; avoid using mocks to lock down internal details and avoid using fakes to claim properties that only a real database or network can provide. Contract tests keep fakes and adapters aligned on the same contract, while integration tests verify transactions, concurrency, protocols, and durability. A well-crafted representative test double lets you test collaboration boundaries without creating a false sense of security.
