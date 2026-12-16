# Evaluating the Setup Required to Test a Responsibility

A good test needs to prepare sufficient data and collaborators to exercise the behavior under test. However, if testing a small rule requires starting multiple services, building a large object graph, loading complex configuration, or setting up global state, that can be a sign of unclear design boundaries.

**Test setup** is all the work required before executing the action under test: creating objects, preparing data, configuring collaborators, starting infrastructure, setting time or state, and wiring components together. Setup size is not an absolute measure of quality. An integration test needing a real database can be completely reasonable. What needs to be evaluated is whether the setup is proportional to the responsibility being tested.

In a loosely coupled design, a responsibility can be tested through a small contract with the dependencies it needs. If a test for a business rule must know many implementation details, that often indicates dependencies leaking across boundaries, mixed responsibilities, or hard-to-control state. Evaluating setup helps identify these issues before they make changes costly.

After this lesson, learners can determine the setup needed for a responsibility, distinguish business setup from infrastructure setup, recognize signs of tight coupling through tests, reduce incidental setup with dependency injection and test doubles, and choose the right test type for each boundary.

## 1. What Does a Test Need to Prepare?

A test typically has three parts:

1. **Arrange:** create the object under test, input data, and collaborators in the desired state.
2. **Act:** invoke the behavior or use case to verify.
3. **Assert:** verify the outcome or meaningful interactions according to the contract.

For example, to test the rule that an order is approved when the customer has remaining credit limit, the test may need:

- An order with a defined total amount.
- A policy stating that the customer has sufficient credit limit.
- A repository recording that the order is approved.
- A fixed clock if the rule depends on date or time.

The test does not necessarily need to start a web server, a production-like database, a message broker, a payment sandbox, or the entire application. Those components are only needed when the test target includes the infrastructure boundary itself or how components integrate.

### 1.1. Types of Setup

| Setup type | Example | When appropriate |
|---|---|---|
| Business data | Order, Customer, Money, order status | Almost every behavioral test needs representative data |
| Collaborators | Fake repository, stub policy, mock gateway | When the responsibility calls across another contract |
| Time/randomness | Fixed clock, seeded random generator | When behavior depends on point in time or randomness |
| Configuration | Retry limit, locale, feature policy | When configuration directly affects the behavior under test |
| Infrastructure | Database, HTTP server, broker, file system | When testing adapters, persistence, protocols, or real integration |
| Application runtime | Dependency injection container, web context | When testing wiring, framework lifecycle, or application integration |
| Global state | Static registry, environment variable, mutable singleton | Usually a sign to review; use only when the system truly has a global contract |

Not every multi-line setup is bad. A builder creating domain data can make a test easier to read. Conversely, a single call to `startFullApplicationContext()` may hide starting dozens of unrelated components.

## 2. Setup Should Reflect the Responsibility Under Test

Before writing a test, state the responsibility as an observable sentence. For example:

- "Order approval rejects orders exceeding the credit limit."
- "Repository maps a database record to a Customer."
- "HTTP adapter translates vendor timeouts into a PaymentUnavailable error."
- "Controller translates a valid request into a call to the application service."

Then prepare only the factors that directly affect that behavior.

For example, when testing the order approval rule, the test needs the credit limit policy and order data. When testing the repository, the test needs a database or a database test container to verify queries and mapping. When testing the controller, the test can use a fake application service to focus on HTTP mapping.

A useful principle: **every test should have a valid reason for each dependency and each setup step**. If you cannot explain why a dependency needs to be present, check whether the test is covering too many responsibilities or the component has too many dependencies.

## 3. Example: A Business Responsibility with Excessive Setup

Suppose the order approval rule is placed in a service, but the service creates its own repository, payment client, reads system time, and accesses static configuration:

```java
final class OrderApprovalService {
    boolean approve(OrderId orderId) {
        var repository = new JdbcOrderRepository(AppConfig.dataSource());
        var paymentClient = new VendorPaymentClient(AppConfig.apiKey());
        var order = repository.findById(orderId).orElse(null);

        if (order == null || order.total().isNegative()) {
            return false;
        }
        if (LocalDate.now().isAfter(order.validUntil())) {
            return false;
        }

        return paymentClient.canCharge(order.customerId(), order.total());
    }
}
```

To test a rule like "an expired order is rejected," the test may have to:

1. Initialize application configuration and API key.
2. Create a test database and schema.
3. Write the customer and order into the database.
4. Start or simulate the payment provider.
5. Control the system date/time so the order is considered expired.
6. Call the service, then clean up data and close connections.

This setup shows that the service owns too many decisions: data access, client instantiation, time retrieval, and business decision-making. A test for one rule is forced to exercise unrelated implementation details as well.

## 4. Separating Dependencies So Setup Contains Only What Is Needed

Dependencies can be passed through the constructor and appropriate contracts defined:

```java
record OrderId(String value) {}
record CustomerId(String value) {}

record Money(long amountInVnd) {
    static Money of(long amountInVnd) {
        return new Money(amountInVnd);
    }

    boolean isNegative() {
        return amountInVnd < 0;
    }
}

record Order(
    OrderId id,
    CustomerId customerId,
    String sku,
    int quantity,
    Money total,
    LocalDate validUntil,
    String paymentReference
) {}

interface OrderRepository {
    Optional<Order> findById(OrderId id);
}

interface PaymentEligibility {
    boolean canCharge(CustomerId customerId, Money amount);
}

interface BusinessDateProvider {
    LocalDate today();
}

final class OrderApprovalService {
    private final OrderRepository orders;
    private final PaymentEligibility paymentEligibility;
    private final BusinessDateProvider clock;

    OrderApprovalService(
        OrderRepository orders,
        PaymentEligibility paymentEligibility,
        BusinessDateProvider clock
    ) {
        this.orders = Objects.requireNonNull(orders);
        this.paymentEligibility = Objects.requireNonNull(paymentEligibility);
        this.clock = Objects.requireNonNull(clock);
    }

    boolean approve(OrderId orderId) {
        Order order = orders.findById(orderId).orElse(null);
        if (order == null || order.total().isNegative()) {
            return false;
        }
        if (clock.today().isAfter(order.validUntil())) {
            return false;
        }
        return paymentEligibility.canCharge(
            order.customerId(), order.total()
        );
    }
}
```

Now the test can construct the service using small in-memory implementations. It does not need to know about JDBC, vendor SDKs, API keys, or database schemas.

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> orders = new HashMap<>();

    void add(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(orders.get(id));
    }
}

final class FixedClock implements BusinessDateProvider {
    private final LocalDate today;

    FixedClock(LocalDate today) {
        this.today = today;
    }

    @Override
    public LocalDate today() {
        return today;
    }
}

final class AlwaysEligible implements PaymentEligibility {
    @Override
    public boolean canCharge(CustomerId customerId, Money amount) {
        return true;
    }
}
```

A test for the responsibility of rejecting an expired order only needs order data, a fixed clock, a fake repository, and a policy that does not block the branch under test. It does not need to call the real payment service.

```java
@Test
void rejectsOrderAfterValidityDate() {
    Order order = anOrder()
        .validUntil(LocalDate.of(2026, 5, 10))
        .build();

    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    repository.add(order);

    OrderApprovalService service = new OrderApprovalService(
        repository,
        new AlwaysEligible(),
        new FixedClock(LocalDate.of(2026, 5, 11))
    );

    assertFalse(service.approve(order.id()));
}
```

This test illustrates the setup needed for a specific rule. `anOrder()` is a test data builder that can supply required fields with valid defaults; only the field related to expiration behavior is changed.

## 5. Evaluate Setup with Questions, Not Just Line Counts

Counting Arrange lines can help spot long tests, but it is not enough to judge quality. Evaluate setup across multiple dimensions:

| Dimension | Question | Sign to review |
|---|---|---|
| Scope | How many components must be created? | Testing one rule yet starting nearly the whole application |
| Infrastructure | Are a real database, network, or broker needed? | Unit test depends on external environment |
| Data | How much unrelated data must be created? | Large fixtures because models or APIs demand fields unneeded for the behavior |
| Configuration | Must many environment variables or properties be set? | Component reads global configuration instead of receiving explicit dependencies |
| Time | Must the test wait in real time or alter the system clock? | Slow, unstable, and hard-to-reproduce tests |
| State | Must static/singleton state or test execution order be reset? | Tests depend on one another |
| Cleanup | Must many resources be closed or data deleted? | Test setup owns too much infrastructure |
| Diagnosis | When the test fails, can you tell which responsibility broke? | Multiple layers run together, making the root cause hard to find |

Heavy setup can be reasonable for end-to-end tests or migration tests. Minimal setup can also be a sign that the test is not checking enough conditions. The goal is minimal setup that still accurately represents the contract under test.

## 6. Distinguish Essential Setup from Incidental Setup

**Essential setup** prepares input conditions and collaborators directly relevant to the responsibility. **Incidental setup** exists because of how the component is constructed or because implementation details leak, even though the test's behavior does not depend on it.

For example:

- You need an `Order` with a total and an expiration date to test the approval decision.
- You do not need to create a database schema if you are testing a date-comparison rule.
- You need a fixed clock if the rule depends on the current date.
- You do not need to modify the operating system clock of the test runner machine.
- You need a simulated payment result if you are testing the payment-result handling branch.
- You do not need payment provider credentials if the test is not testing the payment adapter.

Eliminate incidental setup by moving hard-to-control decisions out of the component, passing dependencies explicitly, or placing the test at the right boundary.

## 7. When to Use a Fake, Stub, Mock, or Real Implementation?

Test doubles help replace collaborators, but you should not use one type for every situation.

| Test double | Purpose | Example |
|---|---|---|
| Dummy | Passed in but never used in the test | A context unrelated to the branch under test |
| Stub | Returns predefined results | A policy that always allows or always denies |
| Fake | Has simple working behavior in memory | A repository using a `Map` instead of a database |
| Mock | Records interactions to verify calls | Verifying the gateway receives the expected payment request |
| Spy | Wraps a real object and observes part of the interaction | Tracking a call while still using real behavior |

Real implementations should be used when the goal is to test the implementation itself or real integration. For example, a repository needs a test database to verify SQL, transactions, and mapping; an HTTP adapter needs a test server or appropriate sandbox to verify the protocol. You should not replace all real infrastructure with mocks and conclude that integration works properly.

## 8. Choose the Right Test Type for the Responsibility

A system typically needs multiple test types with different levels of setup:

| Test type | Target | Typical setup |
|---|---|---|
| Unit test | A function/class or a small responsibility | Domain data, fake/stub, fixed clock |
| Component test | A component with its nearby collaborators | Some adapters or local infrastructure |
| Integration test | Contract between real components | Database, broker, HTTP test server, filesystem |
| Contract test | Provider and consumer adhere to the same API/schema | Test harness for each implementation/consumer |
| End-to-end test | A business flow across the integrated system | Application environment and realistic data |

Not every test must have small setup. A unit test of a rule usually should not need to start infrastructure. An integration test of a repository needs a database. End-to-end tests need many components, but should be limited in number to keep execution fast and reliable.

If a test is called a unit test but has to start the entire Spring context, database, and broker, examine whether the test is testing a unit or is actually an integration test. Naming and categorizing tests properly helps the team understand cost and run the appropriate tests in the pipeline.

## 9. Excessive Setup May Indicate Mixed Responsibilities

A class with many dependencies can force tests to construct a large object graph. This sometimes indicates that the class has multiple reasons to change or is coordinating capabilities that do not share the same responsibility.

For example, `CustomerService` validates profiles, calculates points, sends emails, saves data, reads configuration files, and writes audit logs. A test for the point calculation rule might be forced to supply all collaborators even though most are irrelevant.

You can split it into:

- `CustomerEligibilityPolicy` containing the eligibility rules.
- `CustomerRepository` responsible for saving and reading customers.
- `NotificationPort` for sending notifications.
- `AuditPort` for recording actions.
- An application service coordinating the use case that needs those capabilities.

Do not split a class solely to make tests shorter. Split when parts have different responsibilities, reasons to change, or collaboration contracts. Test setup is a signal to investigate cohesion and coupling, not the sole architectural goal.

## 10. Use Test Data Builders and Controlled Fixtures

When a domain object has many required fields, repeating long constructors in every test makes Arrange hard to read. A test data builder can create a valid default object and let tests override only the relevant data.

```java
final class OrderBuilder {
    private String id = "order-100";
    private CustomerId customerId = new CustomerId("customer-42");
    private String sku = "SKU-01";
    private int quantity = 1;
    private Money total = Money.of(100_000);
    private LocalDate validUntil = LocalDate.of(2026, 12, 31);
    private String paymentReference = "test-payment-001";

    OrderBuilder id(String id) {
        this.id = id;
        return this;
    }

    OrderBuilder quantity(int quantity) {
        this.quantity = quantity;
        return this;
    }

    OrderBuilder validUntil(LocalDate date) {
        this.validUntil = date;
        return this;
    }

    Order build() {
        return new Order(
            new OrderId(id), customerId, sku, quantity, total,
            validUntil, paymentReference
        );
    }
}

final class TestOrders {
    static OrderBuilder anOrder() {
        return new OrderBuilder();
    }
}
```

The test can be written as:

```java
Order expiredOrder = TestOrders.anOrder()
    .validUntil(LocalDate.of(2026, 1, 1))
    .build();
```

A good builder needs valid defaults, method names expressing business meaning, and no hidden side effects. Avoid a giant builder containing every field of every entity or implicitly creating database records, users, tokens, and services. If a fixture is hard to understand, tests can become harder to diagnose instead of easier to read.

## 11. Avoid Setup Through Global State

Static mutable fields, stateful singletons, environment variables, and system properties can make tests depend on execution order.

For example, if a service reads `System.getProperty("app.mode")` directly, tests must modify the global property and remember to restore it afterward. Two tests running in parallel could overwrite each other's values.

Consider passing configuration through constructors or immutable configuration objects:

```java
record ApprovalSettings(int maxItems, boolean allowManualReview) {}

final class ApprovalPolicy {
    private final ApprovalSettings settings;

    ApprovalPolicy(ApprovalSettings settings) {
        this.settings = settings;
    }
}
```

The bootstrap point reads environment/configuration once and creates `ApprovalSettings`; business logic receives explicit values. Tests create their own settings without modifying process-wide state.

If global state is a genuine part of the runtime, tests must isolate and restore it with safe setup/teardown, and avoid running tests that share that state in parallel.

## 12. Make Time and Randomness Controllable

Tests that depend directly on `LocalDate.now()`, `Instant.now()`, or `new Random()` can produce different results depending on when they run. That forces tests to use current time, wait for a specific moment, or generate hard-to-reproduce random data.

You can inject Java's `java.time.Clock`:

```java
import java.time.Clock;

final class ExpirationPolicy {
    private final Clock clock;

    ExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(LocalDate validUntil) {
        return LocalDate.now(clock).isAfter(validUntil);
    }
}
```

Tests use `Clock.fixed(...)` to specify an exact date. Similarly, you can pass a seeded random generator or an ID-generation abstraction so tests are reproducible. Only inject sources of variation that affect behavior; there is no need to create an interface for every utility function.

## 13. Measure Setup and Identify Trends

There is no universal Arrange line-count threshold that fits every project. However, a team can track indicators:

- Number of dependencies that must be created to test a responsibility.
- Number of infrastructure services that must be started.
- Test execution time and flakiness rate.
- Amount of fixture data unrelated to the behavior.
- How often tests must be modified when internal implementation changes.
- Number of cleanup steps and global state resets required.
- Ability to read the test name to understand condition, action, and outcome.

You can compare setup before and after refactoring, but do not turn a ratio such as "Arrange must be shorter than Assert" into a rigid rule. A complex mapping test may need substantial data; a small use-case test may only need a few objects. What matters is that every setup step has a clear reason and appropriate scope.

## 14. Setup Signals Indicating Coupling or Cohesion Should Be Reviewed

| Signal | Possible issue | Investigation direction |
|---|---|---|
| Testing a policy requires a real database | Policy depends on a concrete repository or responsibilities are mixed | Extract the policy and inject a repository abstraction |
| Test must start multiple services | Unit test is exercising too many layers | Split unit, contract, and integration tests |
| Test must create many unrelated dependencies | Class may have too many responsibilities | Review cohesion and separate collaborators |
| Test needs to modify static/global state | Hidden dependency or shared state | Inject configuration, clock, or state provider |
| Tests depend on execution order | Fixtures or singletons are not isolated | Remove shared mutable state and clean up properly |
| Changing implementation breaks business tests | Tests depend on implementation details | Test through public APIs/ports and observable behavior |
| Test has too many interaction mocks | Contract is overly granular or object graph is hard to use | Use fakes at boundaries and verify observable outcomes |
| Builder setup is more complex than test behavior | Domain/test fixtures are hard to construct or model is overly rigid | Design small factories/builders; review model and invariants |

A single signal does not automatically prove a bad design. Verify the test's objective and rule out unrelated causes before changing architecture.

## 15. When Should Large Setup Be Kept?

There are cases where large setup is necessary:

- Testing database migrations must create the corresponding schema and data.
- Testing transactions, locking, or query plans requires a real database or equivalent environment.
- Testing a message broker requires verifying ack, retry, ordering, and dead-letter behavior.
- Testing an HTTP adapter needs a test server to verify serialization, timeouts, and status mapping.
- Testing application wiring requires starting the container to confirm implementations and scopes are assembled correctly.
- End-to-end testing needs multiple services to verify a cross-system workflow.

In these cases, the large setup reflects the boundary being tested itself. Place these tests in the right suite, limit their count, use reproducible fixtures, and clean up resources explicitly. Do not make a test "lighter" by mocking the very part that needs verification.

## 16. Process for Evaluating Setup for a Responsibility

When a test is hard to set up, follow this sequence:

1. **State the responsibility clearly.** Identify the single behavior the test needs to verify.
2. **Identify necessary conditions.** Which data, state, time, and collaborator outcomes affect the behavior?
3. **Classify each dependency.** Domain collaborator, infrastructure, configuration, time, global state, or framework runtime?
4. **Determine the test boundary.** Unit, component, contract, integration, or end-to-end?
5. **Remove unrelated setup.** Use fakes/stubs or in-memory data when infrastructure is not the test target.
6. **Make hidden dependencies explicit.** Pass clock, configuration, or needed collaborators via constructor/parameters.
7. **Review class responsibilities.** If a test needs too many collaborators, check cohesion and whether responsibilities are mixed.
8. **Create readable fixtures.** Use small builders with valid defaults and override only relevant fields.
9. **Keep integration tests at the right layer.** Use real implementations for adapters, persistence, and wiring when needed.
10. **Re-evaluate after refactoring.** Did incidental setup decrease while keeping the right verification scope?

## 17. Self-Assessment Checklist

- Is the behavior under test expressed as one clear responsibility?
- Does each Arrange step have a reason directly tied to the behavior?
- Does the test start infrastructure only because the component instantiates its own dependencies?
- Can dependencies be replaced with fakes or stubs via the constructor?
- Does test data contain many unrelated fields?
- Are time, randomness, and configuration controlled so the test is reproducible?
- Is there any shared mutable state or execution-order dependency?
- Does the test type match the goal: unit, contract, integration, or end-to-end?
- Does the test verify public behavior rather than implementation details?
- If setup is too large, is the cause mixed responsibilities, hidden dependencies, or a misplaced test boundary?
- If keeping large setup, does it accurately verify a necessary integration boundary?
- After changing internal implementation, does the responsibility's test remain stable?

## Conclusion

A test's setup should accurately reflect the conditions required to verify a responsibility. Excessive setup can indicate hidden dependencies, leaked implementation details, hard-to-control state, or a class taking on too many responsibilities; yet large setup remains appropriate when the goal is to test real integration. Define the behavior, classify dependencies, choose the right test boundary, use constructor injection and test doubles for out-of-scope collaborators, and keep integration tests for adapters and infrastructure. When every preparation step has a clear reason, tests are easier to read, run reliably, and help evaluate design through the independence of each responsibility.
