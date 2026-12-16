# Placing Object Wiring at the Composition Root

Dependency Injection (DI) allows a component to receive the objects it needs from outside. However, for DI to create clear boundaries, the system also needs a single place responsible for choosing implementations, creating objects, and connecting them into a complete collaboration graph. That place is called the **composition root**.

The composition root is the application initialization point—or execution-scope entry point—where concrete implementations are wired to the contracts used by business logic. It knows both abstractions and implementation details, so it can decide which repository to use, which adapter, which configuration, and what object lifetimes to apply. Business classes only declare their needs via constructors or parameters; they do not search for implementations themselves and do not assemble the entire dependency graph on their own.

Placing wiring at the composition root centralizes implementation decisions, clarifies object lifecycles, makes swapping implementations easier, and keeps business logic independent of frameworks or runtime environments.

## 1. Why is a centralized wiring location needed?

An application may consist of components such as:

- `CheckoutService` coordinating payment business logic.
- `OrderRepository` reading and saving orders.
- `PaymentPort` representing the ability to request payments.
- `ProviderPaymentAdapter` calling the provider's API.
- `Clock` providing the current time.
- `NotificationSender` sending notifications.

These components form a dependency graph. If every class creates its own dependencies via `new`, configuration lookups, or global lookups, instantiation decisions become scattered:

~~~java
public final class CheckoutService {
    private final OrderRepository orders =
            new JpaOrderRepository();
    private final PaymentPort payments =
            new ProviderPaymentAdapter(
                    new ProviderClient("https://payments.example")
            );

    public Receipt checkout(OrderId orderId) {
        // ...
    }
}
~~~

This code makes `CheckoutService` aware of concrete implementations, how to create the client, and the endpoint. To use a fake repository in tests or switch providers, the business class must be modified. If multiple classes create dependencies in the same way, configuration is duplicated and implementation versions can drift out of sync.

With constructor injection, the class only states what it needs:

~~~java
public final class CheckoutService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public CheckoutService(
            OrderRepository orders,
            PaymentPort payments
    ) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
    }
}
~~~

The composition root decides which implementations to pass in:

~~~java
OrderRepository orders = new JpaOrderRepository(dataSource);
PaymentPort payments = new ProviderPaymentAdapter(providerClient);
CheckoutService checkout = new CheckoutService(orders, payments);
~~~

`CheckoutService` no longer needs to know whether the repository is stored via JPA or which provider handles payments. Those decisions reside where the application is initialized.

## 2. What is the composition root and where does it live?

The composition root is the point closest to the application's entry point that has enough information to assemble the components. Depending on the type of application, it may be:

- The `main` function or bootstrap class of a CLI application.
- The startup configuration of a web application.
- The startup module of a worker or consumer.
- The initialization point of a background process.
- A factory at the boundary of a plugin or module with an independent lifecycle.
- The DI container configuration invoked from the entry point.

An application can have one primary composition root for the entire process, along with small factories to create dependency graphs for specific scopes such as requests, jobs, or work sessions. What matters is that selecting concrete implementations remains at an initialization boundary with clear ownership.

The composition root typically performs four tasks:

1. Reading and validating environment configuration.
2. Creating root dependencies such as connection pools, HTTP clients, loggers, or clocks.
3. Creating adapters and application services, wiring them through constructors or a container.
4. Starting the server, worker, or processing loop.

~~~mermaid
flowchart TB
    E[Application Entry Point] --> C[Composition Root]
    C --> CFG[Validated Configuration]
    C --> INFRA[Infrastructure Adapters]
    C --> APP[Application Services]
    C --> HOST[HTTP Server / Worker Host]
    APP --> PORTS[Ports and Interfaces]
    INFRA -. "implements" .-> PORTS
    HOST --> APP
~~~

The composition root is the place allowed to know both abstractions and implementations. Business classes inside should depend only on the contracts they need.

## 3. Building the object graph from the outside in

When assembling, start from the outermost object and follow constructors to find the dependencies that need to be created. For example:

~~~java
public final class CheckoutService {
    private final OrderRepository orders;
    private final PaymentPort payments;
    private final Clock clock;

    public CheckoutService(
            OrderRepository orders,
            PaymentPort payments,
            Clock clock
    ) {
        this.orders = orders;
        this.payments = payments;
        this.clock = clock;
    }
}

public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;

    public ProviderPaymentAdapter(ProviderClient client) {
        this.client = client;
    }
}
~~~

The graph to be constructed can be represented as:

~~~text
CheckoutService
  ├── OrderRepository
  │     └── DataSource
  ├── PaymentPort
  │     └── ProviderPaymentAdapter
  │            └── ProviderClient
  └── Clock
~~~

The composition root creates nodes from the lowest-level dependencies up to high-level services:

~~~java
public final class Application {
    public static void main(String[] args) {
        AppConfig config = AppConfig.loadAndValidate();

        DataSource dataSource = createDataSource(config.database());
        ProviderClient providerClient =
                new ProviderClient(config.payment().endpoint(),
                                   config.payment().apiKey());

        OrderRepository orders =
                new JpaOrderRepository(dataSource);
        PaymentPort payments =
                new ProviderPaymentAdapter(providerClient);

        CheckoutService checkout =
                new CheckoutService(orders, payments, Clock.systemUTC());

        HttpServer server = createHttpServer(checkout, config.http());
        server.start();
    }
}
~~~

This is a structural example; helper functions creating the server and `DataSource` are omitted. In a real application, closing the server, connection pools, and clients on process shutdown must be managed. The composition root or application host is the right place to own the lifecycle of process-level resources.

## 4. Keep concrete implementations only at the wiring boundary

A useful rule is: business classes declare the contracts they need; the composition root chooses the classes implementing those contracts.

For example, `CheckoutService` needs payment capability:

~~~java
public interface PaymentPort {
    PaymentOutcome collect(
            OrderId orderId,
            Money amount,
            PaymentRequestId requestId
    );
}
~~~

Implementations can vary:

~~~java
public final class ProviderAPaymentAdapter implements PaymentPort {
    // Integration with provider A
}

public final class ProviderBPaymentAdapter implements PaymentPort {
    // Integration with provider B
}

public final class FakePaymentAdapter implements PaymentPort {
    // Used in testing
}
~~~

The composition root can select an adapter based on configuration:

~~~java
PaymentPort paymentPort = switch (config.payment().provider()) {
    case "provider-a" -> new ProviderAPaymentAdapter(providerAClient);
    case "provider-b" -> new ProviderBPaymentAdapter(providerBClient);
    default -> throw new IllegalStateException(
            "Unsupported payment provider"
    );
};
~~~

The business class does not need `if/else` statements to select a provider. That decision belongs to deployment configuration. If a new provider is needed, the team adds an adapter and updates the composition root; the contract and usage logic can stay unchanged if payment semantics are compatible.

Services should not check environment variables and instantiate adapters themselves. Doing so turns the service into both the place executing business logic and the place deciding infrastructure configuration.

## 5. Composition root and Dependency Inversion

The Dependency Inversion Principle (DIP) requires that high-level policies not depend directly on low-level details; both should depend on appropriate abstractions. The composition root is where those sides are connected.

~~~mermaid
flowchart TB
    subgraph CORE["High-level policy"]
        S[CheckoutService]
        P[PaymentPort]
        S --> P
    end
    subgraph DETAIL["Infrastructure detail"]
        A[ProviderPaymentAdapter]
        SDK[Provider SDK]
        A --> SDK
        A -. "implements" .-> P
    end
    ROOT[Composition Root] --> S
    ROOT --> A
~~~

Source code dependency direction goes from the adapter to the contract it implements; the high-level service also references that contract. The composition root knows both sides in order to build the object graph. Thus, DIP does not mean the application cannot instantiate concrete objects; it means creating and choosing details are placed at the appropriate boundary.

A good indicator is being able to replace `ProviderPaymentAdapter` with `FakePaymentAdapter` in tests or with another adapter in a deployment environment without modifying `CheckoutService`.

## 6. Manual wiring vs. using a DI container

There are two common ways to implement a composition root.

### Manual wiring

For small applications or moderate dependency graphs, objects can be created directly in startup code:

~~~java
DataSource dataSource = createDataSource(config);
OrderRepository repository = new JpaOrderRepository(dataSource);
PaymentPort payment = new ProviderPaymentAdapter(providerClient);
CheckoutService checkout =
        new CheckoutService(repository, payment, clock);
~~~

Advantages:

- Object creation flow is clearly visible.
- No extra framework needed.
- Easy to locate where implementations and configurations are chosen.
- Suitable when the number of modules and object lifecycles are still simple.

When the graph grows large, manual wiring can become long and repetitive. At that point, a DI container helps manage creating, sharing, and disposing objects.

### Using a DI container

A container reads registrations or annotations to construct the dependency graph and supply objects to consumers. Spring example:

~~~java
@Configuration
public class PaymentConfiguration {
    @Bean
    PaymentPort paymentPort(
            ProviderClient client,
            AppConfig config
    ) {
        return switch (config.payment().provider()) {
            case "provider-a" -> new ProviderAPaymentAdapter(client);
            case "provider-b" -> new ProviderBPaymentAdapter(client);
            default -> throw new IllegalStateException(
                    "Unsupported payment provider"
            );
        };
    }
}
~~~

And the service receives dependencies through its constructor:

~~~java
@Service
public class CheckoutService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public CheckoutService(
            OrderRepository orders,
            PaymentPort payments
    ) {
        this.orders = orders;
        this.payments = payments;
    }
}
~~~

In Spring, `@Configuration` classes and bean registrations are part of the framework-managed composition root. The constructor still declares the service's dependencies. Using a container does not remove the requirement to design clear contracts.

The container should be treated as a tool to execute composition, not a place any class can query arbitrarily. If a service takes `ApplicationContext` or `BeanFactory` and looks up beans by name itself, it is using Service Locator and hiding its true dependencies.

## 7. Avoiding Service Locator and scattered instantiation

Service Locator provides a global registry or container so an object can look up dependencies on its own when needed:

~~~java
public final class CheckoutService {
    public Receipt checkout(OrderId id) {
        PaymentPort payment =
                ServiceRegistry.resolve(PaymentPort.class);
        // ...
    }
}
~~~

The constructor does not show `PaymentPort` as a dependency. Reading the class signature does not tell a reviewer what it needs; tests must also configure a global registry. Dependencies could appear in any execution branch.

Constructor injection makes dependencies visible:

~~~java
public final class CheckoutService {
    private final PaymentPort payment;

    public CheckoutService(PaymentPort payment) {
        this.payment = payment;
    }
}
~~~

Similarly, avoid creating infrastructure dependencies inside multiple services:

~~~java
// Avoid: each service creates its own HTTP client and configuration
ProviderClient client = new ProviderClient(readApiKeyFromEnvironment());
~~~

Create the client at the composition root, validate configuration once, and pass the client to the adapters. That way, timeouts, connection pools, authentication, and retry policies can be managed consistently.

Not every `new` call is wrong. A small, immutable value object belonging to the class's responsibility can be created directly. What belongs in the composition root are dependencies that have lifecycles, configuration, replaceability, or connections to infrastructure.

## 8. Managing object lifetimes

Wiring the right implementation is not enough; the composition root must determine how long each object lives. Common lifetimes include:

| Lifetime | Meaning | Example |
| --- | --- | --- |
| Singleton / application | One instance within the process or container scope | Immutable configuration, connection pool, stateless adapter |
| Scoped / request | One instance within a request or transaction scope | Request context, unit of work |
| Transient | New instance created each time requested | Builder or lightweight short-lived object |
| Job / message scope | One instance per task or message | Message processing context, job transaction |

Do not pick a lifetime simply because the framework provides it out of the box. Consider mutable state, thread safety, resources, and creation cost.

For example:

- A `DataSource` or HTTP connection pool is usually shared at application scope because it manages the pool of connections itself.
- An `EntityManager` or unit of work is usually tied to a transaction or request depending on the framework; do not share a single mutable instance across concurrent requests.
- `CheckoutService` can be a singleton if it is stateless and all its dependencies are safe for concurrent use.
- `RequestContext` should be created per request so user data does not leak between requests.

### Avoiding captive dependencies

A captive dependency occurs when a long-lived object holds a reference to a shorter-lived dependency. For example, a singleton service holds a request-scoped context in a field; a subsequent request could mistakenly use the stale context or an expired object.

When a singleton needs to perform per-request operations, pass the request context via method parameters, use an intentional factory/provider, or let the container manage scopes properly. Do not store request data in a singleton's field.

## 9. Reading and validating configuration at the composition root

The composition root is the right place to turn raw environment configuration into validated configuration objects. For example, payment endpoint, timeout, provider name, and credentials can be read from the environment or secret store during startup.

~~~java
public record PaymentConfig(
        String provider,
        URI endpoint,
        Duration timeout,
        Secret apiKey
) {
    public PaymentConfig {
        Objects.requireNonNull(provider);
        Objects.requireNonNull(endpoint);
        Objects.requireNonNull(timeout);
        Objects.requireNonNull(apiKey);

        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException(
                    "Payment timeout must be positive"
            );
        }
    }
}
~~~

When configuration is missing or invalid, the application should fail fast with a clear operational message. Do not let each service read environment variables itself and discover errors only when handling a request.

The composition root must also avoid logging secrets or exposing them in exceptions. It can construct a configured client and pass only that client to the adapter that needs it.

## 10. Composition roots across multiple applications and modules

A system may have multiple entry points: a web API, background workers, scheduled jobs, and command-line tools. Each process has its own composition root, while reusing shared configuration modules.

~~~mermaid
flowchart TB
    subgraph WEB["Web Process"]
        W[Web Composition Root]
        WS[Checkout Use Case]
        W --> WS
    end
    subgraph WORKER["Worker Process"]
        R[Worker Composition Root]
        RS[Payment Reconciliation Job]
        R --> RS
    end
    subgraph SHARED["Shared Contracts"]
        P[PaymentPort]
        O[OrderRepository]
    end
    WS --> P
    WS --> O
    RS --> P
    RS --> O
~~~

The web process can create an HTTP server and request-scoped dependencies; the worker can create a message consumer and job scopes. Both use shared contracts, though not necessarily the same object instances since they run in separate processes.

In a modular monolith application, the composition root can invoke each module's factory to obtain application services or module APIs. A module's factory can wire its internal details itself, as long as implementations are not exposed outward and application-level wiring remains clear.

For plugins or modules with independent lifecycles, a local composition root can be placed at the plugin loading point. Avoid letting modules look each other up through an uncontracted global registry.

## 11. Testing the composition root and dependency graph

The composition root contains wiring decisions, so there should be checks confirming the application can initialize with valid configuration and the right implementations. You do not need to test every `new` statement; test meaningful risks:

- Valid configuration creates the right adapter.
- Unsupported provider configuration causes the application to fail fast.
- Required dependencies are registered and none are missing.
- The graph has no unintended circular dependencies.
- Dependency lifetimes are compatible.
- A smoke test can initialize the application context or host.

Example of an implementation selection test:

~~~java
@Test
void selectsProviderBAdapterWhenConfigured() {
    AppConfig config = configWithProvider("provider-b");
    PaymentPort payment = PaymentFactory.create(config.payment(), clients);

    assertInstanceOf(ProviderBPaymentAdapter.class, payment);
}
~~~

This is a test for a configuration decision at the factory/composition boundary. Business tests of `CheckoutService` should still pass a fake `PaymentPort` directly without booting a container or connecting to a real provider.

When using a DI container, you can write a context-load test or bean configuration test to catch unregistered dependencies. Do not turn every unit test into a container test: booting a framework is usually slower and ties tests to configuration details.

## 12. Common mistakes

| Mistake | Consequence | How to address |
| --- | --- | --- |
| Every service creates its own repository or client | Implementations and configurations are scattered | Wire dependencies at the composition root |
| Services look up beans from the container themselves | Dependencies are hidden, hard to test | Use constructor injection |
| Putting all business logic into configuration classes | Domain rules depend on the framework | Keep composition focused solely on creating and wiring objects |
| A singleton holds a per-request dependency | State leakage or concurrency bugs | Choose the right scope or pass context as parameters |
| Using a fake implementation in production due to default config | Wrong behavior that can be hard to spot | Validate provider and fail fast when configuration is missing |
| Creating abstractions for every tiny object | Unnecessarily complex composition graph | Abstract where real boundaries of change exist |
| Only testing the container without testing business logic separately | Slow tests and hard to pinpoint failures | Test policies/use cases independently, add smoke tests for wiring |
| Creating multiple overlapping composition roots in the same scope | Unclear where configuration and lifecycles are owned | Define entry points and module factories clearly |

The composition root is not a god object containing business logic. It should only know how to create and wire objects. If business decisions like approving orders, calculating fees, or checking permissions reside there, responsibilities have been misplaced.

## 13. Process for setting up a composition root

When initializing an application or refactoring DI, you can follow this sequence:

1. **Identify the entry point and process scope.** Web server, worker, job, or command-line tool?
2. **List the application services to instantiate.** Start from the use cases the host will invoke.
3. **Read constructors to map the dependency graph.** Identify ports, adapters, repositories, clients, clocks, and required configuration.
4. **Select implementations at the boundary.** Based on environment or validated configuration.
5. **Create dependencies in order.** Create root resources, adapters, then application services and the host.
6. **Define lifetimes.** Singleton, request scope, job scope, or transient; evaluate thread safety and cleanup.
7. **Register and start the host.** Expose only the necessary application services or module APIs outward.
8. **Verify wiring.** Run smoke tests, context-load tests, or key factory tests.
9. **Manage shutdown.** Stop accepting work, drain or cancel tasks per policy, then close connection pools and clients.

Before finishing, ask yourself:

- Can a single clear place be found to see which implementation is selected?
- Do services declare dependencies via constructors rather than looking them up?
- Do public APIs avoid leaking adapter or SDK types?
- Is configuration validated before accepting requests?
- Are dependency lifetimes compatible and safe when running concurrently?
- Are resources closed when the application stops?
- Can business tests substitute implementations with fakes without booting the entire container?

## 14. Conclusion

The composition root is the place that centralizes creating and wiring application objects. It selects implementations, reads configuration, determines lifetimes, and connects adapters to the contracts application services need. Business components only declare dependencies through constructors or parameters, freeing them from knowing how to find or build infrastructure details.

Placing wiring at the initialization boundary applies Dependency Injection and Dependency Inversion consistently, clarifies the dependency graph, and simplifies testing. Keep the composition root focused on wiring, manage scopes deliberately, and keep business logic in the components that own it.
