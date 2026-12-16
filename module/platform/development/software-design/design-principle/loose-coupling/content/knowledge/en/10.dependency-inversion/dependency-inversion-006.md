# Swapping Implementations via Composition at Startup

Dependency Inversion keeps business logic dependent on stable contracts defined by the application. Yet at runtime, the application still needs concrete objects to perform real work: which database a repository connects to, which provider a payment gateway uses, or whether notifications go through email or another service.

**Composition** is the process of instantiating objects and wiring them into a working dependency graph. The **Composition Root** is the centralized place where that wiring occurs, typically at application startup. Here, environment configuration determines which implementation is supplied for each abstraction.

By placing implementation selection at startup, the core only needs to know the contracts it uses. Database adapters, payment gateways, or notification senders can be swapped for other implementations without modifying business rules. This is an essential completing step for Dependency Inversion and Dependency Injection.

## 1. Why Do We Need a Centralized Assembly Point?

Suppose an order placement use case needs to persist orders and collect payment. The application's contracts might be:

```java
interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}

interface PaymentPort {
    ChargeResult charge(ChargeRequest request);
}
```

The use case receives these contracts via its constructor:

```java
class PlaceOrderService {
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

        ChargeResult result = payments.charge(
                new ChargeRequest(
                        order.id(),
                        order.total(),
                        command.idempotencyKey()));

        return order.applyPaymentResult(result);
    }
}
```

`PlaceOrderService` does not instantiate `PostgresOrderRepository` or `AcmePaymentAdapter` itself. Nor does it read environment variables to choose a provider. Its dependencies are supplied from the outside.

The application still needs to instantiate concrete objects. If every use case chooses implementations itself or initializes SDKs directly, configuration decisions scatter across the entire system. When switching providers, the development team must hunt down and edit many locations.

The Composition Root solves this by centralizing instantiation decisions in one place:

```mermaid
flowchart TD
    START[Application entry point] --> ROOT[Composition Root]
    ROOT --> CFG[Load and validate configuration]
    ROOT --> REPO[Create OrderRepository implementation]
    ROOT --> PAY[Choose PaymentPort implementation]
    REPO --> USECASE[PlaceOrderService]
    PAY --> USECASE
    USECASE --> HTTP[HTTP Controller / Server]
```

The graph shows concrete implementations being instantiated and passed into the use case at the assembly point. When the use case runs, it calls only the abstractions it received.

## 2. Distinguishing Dependency Inversion, Dependency Injection, and Composition

These three concepts are related yet serve distinct roles:

| Concept | Question Answered | Role |
|---|---|---|
| Dependency Inversion Principle (DIP) | Which direction should source code dependencies point? | Business policy depends on abstractions; implementation details fulfill those abstractions |
| Dependency Injection (DI) | How are dependencies provided to a component? | Passing implementations from outside, typically via constructors |
| Composition / Composition Root | Which objects are created and where are they wired? | Assembling the object graph and selecting concrete implementations |

For example, `PlaceOrderService` receiving `PaymentPort` via its constructor is Dependency Injection. Defining `PaymentPort` so the use case does not depend on an SDK applies DIP. Startup code instantiating `AcmePaymentAdapter` and passing it into `PlaceOrderService` is composition at the Composition Root.

It is possible to use DI without organizing a clean Composition Root, such as calling a service locator in many places or instantiating dependencies inside individual modules. Conversely, a small application can compose objects manually without a DI framework. What matters is keeping concrete instantiation decisions at the startup boundary so they do not bleed back into the core.

## 3. Selecting Implementations at Startup

Suppose the application has two implementations of `PaymentPort`:

- `AcmePaymentAdapter`: calls the real payment provider.
- `SandboxPaymentAdapter`: connects to a sandbox environment for integration testing.

Configuration can express the choice:

```java
enum PaymentProvider {
    ACME,
    SANDBOX
}

record ApplicationConfig(
        PaymentProvider paymentProvider,
        String paymentEndpoint,
        String paymentApiKey,
        String databaseUrl) {
}
```

The Composition Root reads configuration, validates it, and constructs the matching implementation:

```java
class ApplicationBootstrap {
    static Application start(ApplicationConfig config) {
        validate(config);

        OrderRepository orders =
                new PostgresOrderRepository(config.databaseUrl());

        PaymentPort payments = switch (config.paymentProvider()) {
            case ACME -> new AcmePaymentAdapter(
                    new AcmePaymentClient(
                            config.paymentEndpoint(),
                            config.paymentApiKey()));

            case SANDBOX -> new SandboxPaymentAdapter(
                    config.paymentEndpoint());
        };

        PlaceOrderService placeOrder =
                new PlaceOrderService(orders, payments);

        OrderController controller =
                new OrderController(placeOrder);

        return new Application(controller);
    }

    private static void validate(ApplicationConfig config) {
        if (config.paymentProvider() == null) {
            throw new IllegalStateException(
                    "Payment provider must be configured");
        }

        if (config.databaseUrl() == null
                || config.databaseUrl().isBlank()) {
            throw new IllegalStateException(
                    "Database URL is required");
        }
    }
}
```

This example uses Java for illustration. The adapter and client classes are the application's concrete implementations. Secrets such as API keys should be fetched from a secret manager or secure environment mechanism; never put them in source code or logs.

Notice that the `switch` branch sits inside the Composition Root. `PlaceOrderService` does not need to know how many providers exist or how they are selected. When adding a new adapter, changes occur primarily in configuration and the assembly point.

If configuration is missing or invalid, the application should fail at startup rather than silently falling back to an unintended implementation. A default configuration should only be used when it is explicitly defined and safe for the corresponding environment.

## 4. Building the Dependency Graph Bottom-Up

When wiring manually, construct lower-level objects first and pass them into objects that depend on them:

1. Create configuration and infrastructure resources.
2. Create concrete adapters such as repositories, payment gateways, or message publishers.
3. Create use cases by injecting the corresponding ports.
4. Create inbound adapters such as controllers or message consumers.
5. Start the server, scheduler, or consumer.

Example:

```java
DataSource dataSource = createDataSource(config);
OrderRepository orders = new PostgresOrderRepository(dataSource);

PaymentClient paymentClient = createPaymentClient(config);
PaymentPort payments = new AcmePaymentAdapter(paymentClient);

PlaceOrderService placeOrder =
        new PlaceOrderService(orders, payments);

OrderController controller =
        new OrderController(placeOrder);

HttpServer server = new HttpServer(controller);
server.start();
```

This style makes clear who creates every object and which dependencies go where. It also helps expose circular dependencies: if two components must instantiate each other, responsibility boundaries or contracts may be poorly drawn.

In larger applications, the Composition Root can invoke per-module wiring functions such as `configurePersistence()`, `configurePayments()`, and `configureWeb()`. Helper functions can encapsulate module setup details while the main entry point still controls how modules connect together.

## 5. Swapping Implementations by Environment

An application typically runs in several environments with different needs:

| Environment | Repository | Payment Adapter | Purpose |
|---|---|---|---|
| Unit test | In-memory fake | Fake payment | Verify business rules |
| Local development | Local database | Sandbox or fake | Development and debugging |
| Integration test | Test database | Sandbox | Verify inter-component communication |
| Production | Production database | Real provider | Process live transactions |

The exact same use case can run in all environments. The difference lies in the Composition Root creating and injecting the appropriate implementation.

Avoid scattering environment flags throughout business logic like this:

```java
if (environment.isProduction()) {
    payment = new AcmePaymentAdapter(...);
} else {
    payment = new FakePaymentAdapter();
}
```

when such selection logic appears across multiple use cases or layers. Implementation selection should be centralized in startup configuration. Business code should not branch on deployment environments.

For tests, you can build a dedicated assembly helper:

```java
static TestApplication createTestApplication() {
    InMemoryOrderRepository orders =
            new InMemoryOrderRepository();

    FakePaymentPort payments = new FakePaymentPort();

    PlaceOrderService placeOrder =
            new PlaceOrderService(orders, payments);

    return new TestApplication(placeOrder, orders, payments);
}
```

This helper builds an object graph specifically for tests. It does not require modifying business code to switch to fakes.

## 6. Composition Root and DI Containers

DI frameworks such as Spring, Guice, or similar containers can automatically instantiate and wire object graphs based on configuration. When using one, the Composition Root is typically expressed through framework configuration modules, providers, or bootstrap classes.

Conceptual example using Spring-style configuration:

```java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentPort paymentPort(
            ApplicationConfig config,
            AcmePaymentClient client) {

        return switch (config.paymentProvider()) {
            case ACME -> new AcmePaymentAdapter(client);
            case SANDBOX -> new SandboxPaymentAdapter(
                    config.paymentEndpoint());
        };
    }
}
```

The use case still accepts the port via its constructor:

```java
@Service
class PlaceOrderService {
    private final PaymentPort payments;

    PlaceOrderService(PaymentPort payments) {
        this.payments = payments;
    }
}
```

The framework handles bean instantiation and lifecycle management. Yet the framework does not decide which abstractions are meaningful or which implementations suit business needs. Developers still must design ports, configure selection, and define each dependency's scope.

Avoid having modules look up beans via a service locator on demand. That hides dependencies from constructors and makes the dependency graph hard to understand. Constructor injection makes collaboration requirements visibly explicit.

## 7. Managing Lifecycles and Resources at Startup

The Composition Root does more than select implementation classes. It is also the right place to establish lifecycles for objects and resources.

For example:

- Connection pools typically live for the lifetime of the application.
- HTTP clients can be reused across multiple requests if thread-safe.
- A use case is usually stateless per request.
- Transactions or request contexts exist only within an operation's scope.
- Message consumers and schedulers must start and shut down alongside the application lifecycle.

If an object holds resources such as sockets, threads, or connections, clearly specify who creates them, who closes them, and when. When the application shuts down, the Composition Root or managing runtime must close resources in the proper order.

Do not create a new network client per call when the library is designed to reuse connection pools. Likewise, do not share a mutable object across requests if it is not thread-safe. Lifecycles and thread safety are part of composition decisions.

## 8. Keep Implementation Decisions Out of Business Logic

The Composition Root's job is wiring; it must not become a home for business rules. For instance, it can select `AcmePaymentAdapter` from configuration, but it must not decide which customers receive discounts or which orders may ship.

Conversely, the core should not make technical implementation decisions:

- Do not open database connections itself.
- Do not read API keys or endpoints itself.
- Do not pick SDKs based on environment names.
- Do not instantiate concrete adapters itself.
- Do not call a global service locator to fetch dependencies.

Some choices are business rules belonging to the core; others are deployment configurations belonging to composition. Distinguish between them. For example, picking a shipping method based on address and order weight is business logic; selecting which adapter dispatches the shipping request is a wiring decision.

If the application genuinely needs to pick a strategy based on per-request data, define an abstraction or registry with a clear contract. That is distinct from choosing implementations per environment and should never be solved by letting use cases instantiate adapters directly.

## 9. Testing Composition

Most business rules should be tested directly through use cases with fake dependencies. The Composition Root needs just enough testing to ensure configuration yields a valid object graph.

Useful checks include:

- Production configuration selects the production adapter.
- Sandbox configuration selects the sandbox adapter.
- Missing required configuration makes the application fail with a clear error.
- Dependencies are instantiated and injected completely.
- Resources are closed upon application shutdown.
- A smoke test boots the application in a test environment to catch wiring errors.

An adapter-selection test can verify the type or behavior of the configured port:

```java
@Test
void sandboxConfigurationUsesSandboxPaymentAdapter() {
    ApplicationConfig config = testConfig(
            PaymentProvider.SANDBOX);

    Application application =
            ApplicationBootstrap.start(config);

    assertInstanceOf(
            SandboxPaymentAdapter.class,
            application.paymentPort());
}
```

In practice, it is unnecessary to expose internal concrete adapters on the `Application` object solely for testing. You can verify behavior via a fake client, bean configuration, or a smoke test. Avoid writing excessive tests for trivial wiring details that protect against no real risk.

## 10. When Should Implementations Be Swapped?

Swapping implementations through the Composition Root helps in situations such as:

- Migrating from one database to another.
- Changing payment or email providers.
- Running a sandbox adapter in staging/test environments.
- Using an in-memory repository in unit tests.
- Moving from local logging to a centralized observability platform.
- Replacing a message broker or file storage backend.
- Adding a fallback implementation sharing the same contract.

Replacement is safe only when the new implementation honors the exact same contract. If the new adapter has different semantics—such as different error handling, idempotency, or consistency guarantees—the contract and affected consumers must be reviewed and updated.

Never assume two classes implementing the same interface are completely interchangeable. A contract covers behavior, errors, meaningful performance characteristics, ordering, and observable guarantees.

## 11. Common Mistakes

- **Instantiating adapters inside use cases:** ties the core to concrete classes and makes swapping difficult.
- **Selecting implementations in multiple places:** scattered configuration causes inconsistent behavior across flows.
- **Using a global service locator:** hides dependencies and obscures what a constructor requires.
- **Putting business logic inside the Composition Root:** makes wiring code hard to understand and test.
- **Creating too many interfaces with no need for substitution:** complicates the dependency graph without providing useful boundaries.
- **Using unsafe defaults:** risks accidentally connecting to a sandbox or wrong provider in production.
- **Not validating configuration at startup:** delays failures until the first request hits that dependency.
- **Ignoring resource lifecycles:** leaves connections, threads, or clients unclosed.
- **Assuming all implementations behave identically:** differences in errors, transactions, or consistency can break contracts.
- **Sharing unsafe mutable dependencies:** concurrent requests can corrupt each other's state.

## 12. Process for Designing a Composition Root

When building or refactoring application startup wiring, follow these steps:

1. **List the ports required by the core:** repositories, gateways, publishers, clocks, or other services.
2. **Identify available implementations:** production, sandbox, fakes, or alternative adapters.
3. **Define selection configuration:** use strongly typed configuration, validate required values, and keep secrets out of source code.
4. **Instantiate adapters and resources:** initialize clients, pools, repositories, and infrastructure components.
5. **Wire use cases:** inject ports via constructors or a DI container.
6. **Wire inbound adapters:** controllers, consumers, schedulers, or CLIs receive configured use cases.
7. **Manage lifecycles:** define scopes, startup order, and resource shutdown.
8. **Test wiring:** verify implementation selection and run startup smoke tests in suitable environments.
9. **Monitor post-deployment:** log non-sensitive configuration, initialization state, and connection errors to ease diagnostics.

## 13. Checklist

- [ ] Does the core depend on application-owned abstractions?
- [ ] Are concrete implementations instantiated at startup or in configuration modules?
- [ ] Is the Composition Root the centralized place selecting implementations by environment?
- [ ] Do use cases receive dependencies via constructors or explicit DI?
- [ ] Does business logic avoid creating SDKs, repositories, or adapters itself?
- [ ] Does no service locator obscure important dependencies?
- [ ] Is required configuration validated before serving requests?
- [ ] Are defaults safe from accidentally selecting the wrong implementation in production?
- [ ] Are resource lifecycles and shutdown procedures defined?
- [ ] Do swappable implementations honor the same behavioral contract?
- [ ] Do unit tests use fakes, with smoke tests verifying wiring where needed?

Swapping implementations via composition at startup centralizes technical choices while keeping the core independent. The Composition Root constructs concrete adapters, injects them into use cases through stable contracts, and manages the object graph's lifecycle. Combined with Dependency Inversion and Dependency Injection, this wiring lets an application change infrastructure or deployment environments without forcing business logic to change along with it.
