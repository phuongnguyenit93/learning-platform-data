# Avoiding Global Containers or Contexts in Business Logic

Dependency Injection (DI) helps a component receive required dependencies from the outside. In framework-based applications, a DI container or application context can create objects, manage lifecycles, and wire implementations. These tools are useful at application initialization, yet if business logic accesses a container or global context directly to fetch services, dependencies become hidden and collaboration boundaries become hard to control.

For example, a use case calls `ApplicationContextProvider.getBean(PaymentPort.class)` inside a processing method. Looking at the constructor, a reader cannot tell that the use case needs payment processing. At runtime, its behavior also depends on a container configured elsewhere. Unit tests must stand up or mock the global context, and multiple tests can interfere with each other if they mutate shared state.

Loosely coupled design should make dependencies explicit at component boundaries. Let the container create and inject dependencies at the Composition Root; business logic receives the exact abstractions it needs via constructor or an explicit contract. That makes components easier to understand, test, and replace.

## 1. Distinguishing a DI container from self-lookup of dependencies

A DI container is a tool that manages creating and wiring objects. For example, the container may know that `PaymentPort` is implemented by `AcmePaymentAdapter`, and that `PaymentClient` must be created before creating that adapter.

This is a clean configuration at the initialization point:

```java
@Configuration
class ApplicationConfiguration {
    @Bean
    PaymentPort paymentPort(PaymentClient client) {
        return new AcmePaymentAdapter(client);
    }

    @Bean
    PlaceOrderService placeOrderService(
            OrderRepository orders,
            PaymentPort payments) {
        return new PlaceOrderService(orders, payments);
    }
}
```

The container resolves dependencies and passes them into object constructors. `PlaceOrderService` itself does not need to know the container exists.

Another approach lets business classes query the container themselves:

```java
class PlaceOrderService {
    PlaceOrderResult place(PlaceOrderCommand command) {
        PaymentPort payments =
                ApplicationContextProvider.getBean(PaymentPort.class);

        // Process order and payment
        // ...
    }
}
```

This is **Service Locator**: the component actively requests a dependency from a registry or container when needed. When the registry is accessed through a static variable or global context, it becomes a global service locator.

The core difference:

| Organization | Who chooses and supplies the dependency? | Are dependencies visible? |
|---|---|---|
| Constructor Injection | Initialization point or DI container | Yes, through constructor parameters |
| Setter/Method Injection | Wiring component calls setter or configuration method | Yes, though potentially incomplete before configuration |
| Service Locator | Component queries registry itself at runtime | Usually hidden inside method bodies |
| Global Context | Any component can access a shared context | Hard to know who needs what and when |

A DI container can still be used widely. What to avoid is making business code depend directly on the container as a global service warehouse.

## 2. Why do global containers or contexts increase coupling?

A global context typically provides access to many objects, settings, or resources through one shared point. This looks convenient because any class can grab a dependency without changing its constructor. However, that convenience creates hard-to-see dependencies.

### Hidden dependencies

A class may have only an empty constructor while internally needing a repository, clock, gateway, and publisher. A reader cannot determine full collaboration requirements by inspecting the constructor signature.

### Hard to test independently

Tests must boot a real context, configure beans, override beans, or set static state before calling methods. Tests may become order-dependent or leak state into one another.

### Hard to swap implementations

If a use case calls the container directly and asks for a concrete class, swapping implementations or running fakes in tests requires altering global lookup behavior. Abstractions may exist yet stop helping because business logic still knows the object lookup mechanism.

### Unclear lifecycles

A context may contain singletons, request-scoped beans, prototypes, or closeable resources. If a component pulls objects from the context itself, it can mistakenly retain a short-lived dependency inside a longer-lived object.

### Hard to trace in concurrent environments

Static state can be shared across multiple requests, threads, or tests. If the context allows changing configuration or registry entries while the application runs, behavior can depend on access timing.

### Violating architectural boundaries

Business code starts knowing the framework, annotations, container APIs, or bean lookup mechanics. When changing frameworks or running the use case in another process, business logic also has to change.

Therefore, a dependency fetched from a global context is still a dependency. Not declaring it in the constructor does not make it disappear; it only makes it harder to detect.

## 3. Constructor Injection clarifies collaboration contracts

A use case should declare the services it needs in its constructor:

```java
class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;
    private final Clock clock;

    PlaceOrderService(
            OrderRepository orders,
            PaymentPort payments,
            Clock clock) {
        this.orders = orders;
        this.payments = payments;
        this.clock = clock;
    }

    PlaceOrderResult place(PlaceOrderCommand command) {
        Order order = Order.create(command, clock.instant());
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

From the constructor, it is clear the service needs a repository, a payment gateway, and a clock. Each dependency is part of the collaboration contract.

Several benefits:

- **Transparency:** readers know what the component needs to operate.
- **Immutability after initialization:** `final` fields are assigned at object creation and cannot be arbitrarily replaced.
- **Easy testing:** tests pass fakes or stubs directly.
- **Easy implementation swapping:** the use case only knows abstractions, while the Composition Root picks concrete adapters.
- **Catching overloaded designs:** a constructor with too many dependencies often signals that the component holds multiple responsibilities or has unclear boundaries.

Do not fix an overly long constructor by passing a general context holding dozens of services. Doing so merely moves the hidden dependency list from a global container into an object with a different name. Consider splitting responsibilities or grouping a set of collaborators that truly share a cohesive business meaning into a small abstraction.

## 4. Comparing hidden dependencies and explicit dependencies

Suppose an invoicing service needs to fetch order data, compute the issue timestamp, and send the invoice.

Using a global context:

```java
class InvoiceService {
    void issue(OrderId orderId) {
        OrderRepository orders =
                AppContext.get(OrderRepository.class);

        InvoiceSender sender =
                AppContext.get(InvoiceSender.class);

        Clock clock = AppContext.get(Clock.class);

        Order order = orders.findById(orderId)
                .orElseThrow(OrderNotFoundException::new);

        Invoice invoice = Invoice.from(order, clock.instant());
        sender.send(invoice);
    }
}
```

This approach does not show dependencies in the class's API. If a test only wants to check invoice generation, it still must configure `AppContext` and register implementations.

Using constructor injection:

```java
class InvoiceService {
    private final OrderRepository orders;
    private final InvoiceSender sender;
    private final Clock clock;

    InvoiceService(
            OrderRepository orders,
            InvoiceSender sender,
            Clock clock) {
        this.orders = orders;
        this.sender = sender;
        this.clock = clock;
    }

    void issue(OrderId orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(OrderNotFoundException::new);

        Invoice invoice = Invoice.from(order, clock.instant());
        sender.send(invoice);
    }
}
```

Both approaches can obtain the same implementations in production. However, the second approach clearly exposes `InvoiceService`'s contract, allowing the object to be constructed in tests or another application without a global context.

## 5. Use the container at the Composition Root, not as a business API

The Composition Root is the proper place to use a framework or DI container. It knows environment configuration, concrete implementations, object lifetimes, and how to build adapters.

For example, in a Spring application, configuration can wire things together:

```java
@Configuration
class BillingConfiguration {
    @Bean
    InvoiceService invoiceService(
            OrderRepository orders,
            InvoiceSender sender,
            Clock clock) {
        return new InvoiceService(orders, sender, clock);
    }

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Business classes do not need to import `ApplicationContext`, `BeanFactory`, or annotations to look up dependencies. The framework invokes configuration, creates beans, and passes dependencies into constructors.

A helpful practical rule is keeping container-querying APIs inside the bootstrap or configuration layer. If a business class has a line like `context.getBean(...)`, `container.resolve(...)`, or `GlobalServices.current()`, treat it as a signal to review.

Sometimes a framework needs a factory or callback to create objects dynamically. When so, inject a narrow abstraction like `PaymentClientFactory` or `ReportGeneratorFactory` instead of the whole container:

```java
interface ReportGeneratorFactory {
    ReportGenerator forFormat(ReportFormat format);
}

class ReportService {
    private final ReportGeneratorFactory generators;

    ReportService(ReportGeneratorFactory generators) {
        this.generators = generators;
    }

    void generate(ReportRequest request) {
        ReportGenerator generator =
                generators.forFormat(request.format());

        generator.generate(request);
    }
}
```

The factory clearly shows which type of object needs to be created and the valid options. It can be backed by a DI container in an outer layer, while business logic only knows the factory by contract. If options are finite and can be injected directly, prefer the simpler approach.

## 6. Global context vs. explicitly passed contextual data

Not every object named `Context` is a problem. Some business logic genuinely needs information tied to a single execution, such as:

- The tenant or organization ID being processed.
- The current user and authenticated permissions.
- The locale or time zone applying to the request.
- A correlation ID linking logs and traces.
- A deadline or tracing information for a workflow.

This data differs from a container holding every service in the application. It is input data for an operation and should be modeled as a narrow, immutable, meaningful type.

Example:

```java
record RequestContext(
        TenantId tenantId,
        UserId actorId,
        Locale locale,
        String correlationId) {
}

record UpdateProfileCommand(
        UserId targetUser,
        String displayName,
        RequestContext context) {
}
```

If multiple operations need the same set of request data, an explicit context can be helpful. However, never place repositories, payment gateways, mail senders, or other services inside `RequestContext`. Doing so turns it into a disguised service locator.

Also be cautious with `ThreadLocal` or contexts stored implicitly per thread. This mechanism can be useful for logging or tracing integration, yet should not be the sole way important business data is passed. Thread pools reuse threads; async tasks may run on different threads; context data can go missing or leak if not cleared promptly.

If the framework provides a request context, adapters at the boundary can read it and turn required information into an explicit command or context before calling the use case.

## 7. Why should global statics and global singletons be evaluated carefully?

A container-managed singleton is not automatically an anti-pattern. Singleton scope can suit a service without per-request state, such as an immutable serializer or a reusable thread-safe client.

The issue lies in **access method** and **state**:

- A singleton injected via constructor remains a visible, replaceable dependency.
- A singleton accessed via a global static allows any class to grab it without declaring the need.
- A shared mutable singleton can create race conditions if multiple requests modify state concurrently.
- A singleton holding a short-lived dependency can cause lifetime bugs or retain references too long.

The table below helps distinguish them:

| Case | Assessment |
|---|---|
| Stateless, thread-safe service created and injected by the container | Usually appropriate |
| Immutable constants or pure functions with no runtime dependencies | Usually appropriate |
| Mutable singleton accessed via static variables from many places | High risk |
| Global context allowing any class to fetch any bean | Creates hidden dependencies |
| Request-scoped dependency held in a singleton via unsafe reference | Can cause lifetime bugs and cross-request data leaks |

There is no need to ban `static` mechanically. Evaluate whether the object has mutable state, runtime dependencies, resources needing management, or needs replacement in tests. If so, consider making it an explicit dependency.

## 8. Testing without a global context

When dependencies are injected directly, tests can construct objects with fake implementations without booting a framework:

```java
class FakeInvoiceSender implements InvoiceSender {
    private Invoice sentInvoice;

    @Override
    public void send(Invoice invoice) {
        this.sentInvoice = invoice;
    }

    Invoice sentInvoice() {
        return sentInvoice;
    }
}

@Test
void issueUsesInjectedSenderAndClock() {
    InMemoryOrderRepository orders =
            new InMemoryOrderRepository();

    FakeInvoiceSender sender = new FakeInvoiceSender();

    Clock fixedClock = Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC);

    orders.save(sampleOrder());

    InvoiceService service =
            new InvoiceService(orders, sender, fixedClock);

    service.issue(sampleOrder().id());

    assertNotNull(sender.sentInvoice());
    assertEquals(
            Instant.parse("2026-01-15T10:00:00Z"),
            sender.sentInvoice().issuedAt());
}
```

The test controls the repository, sender, and time. It does not need to boot a DI container, swap beans in an application context, or reset a static variable after running.

Additional test types can be added:

- **Unit tests:** test business logic using fakes or stubs.
- **Composition tests:** verify configuration creates the right dependency graph for the environment.
- **Integration tests:** verify real adapters communicate properly with databases or external services.
- **Architecture tests:** verify business packages do not depend on framework or container packages if required by the architecture.

An application still needs integration tests for DI configuration. Yet there is no need to turn every unit test into a test booting the entire context.

## 9. When dependencies must be created per invocation

Some dependencies cannot be created once at startup because they need per-request data, such as creating a processor per file format or a dedicated transaction session. That does not mean business logic needs access to a global container.

Inject a narrow factory or provider:

```java
interface ExportSessionFactory {
    ExportSession open(ExportFormat format);
}

class ExportService {
    private final ExportSessionFactory sessions;

    ExportService(ExportSessionFactory sessions) {
        this.sessions = sessions;
    }

    void export(ExportRequest request) {
        try (ExportSession session =
                     sessions.open(request.format())) {
            session.write(request.data());
        }
    }
}
```

The factory clarifies which object is created and who is responsible for closing it. The adapter or factory implementation can use the container to create sessions if needed, while that detail stays outside business logic.

If there is only one fixed implementation, injecting the object directly is usually simpler than a factory. Only use a factory/provider when per-call creation or dynamic selection is genuinely part of the contract.

## 10. Common mistakes

- **Calling `getBean` or `resolve` inside a use case:** dependencies do not appear in the constructor and logic gets tied to the framework.
- **Creating a static `ApplicationContextProvider`:** turns the container into a global service locator.
- **Passing the entire container into a service:** the service can fetch any dependency, leaving its contract unbounded.
- **Creating a generic `ApplicationContext` for requests:** mixes request data with infrastructure services.
- **Using `ThreadLocal` as the sole source of business data:** hard to trace across thread pools and async execution.
- **Using unsafe mutable singletons:** state across requests can interfere with each other.
- **Using a factory only to wrap the container:** the factory still exposes every bean instead of one specific creation capability.
- **Booting the container for every unit test:** slow tests that verify wiring unrelated to the behavior under test.
- **Banning every singleton or static:** eliminates immutable, pure, or thread-safe cases without design benefit.

## 11. Process for removing dependencies on a global context

When encountering a business class accessing a container, follow these steps:

1. **Find the real dependencies:** list the services the method is fetching from the context.
2. **Identify responsibilities:** which business decision or technical operation does each dependency serve?
3. **Design appropriate abstractions:** use ports or interfaces shaped for the component's needs, without copying framework APIs.
4. **Move dependencies to the constructor:** store them in `final` fields if the object lifecycle permits.
5. **Wire at the Composition Root:** let the DI container select implementations and construct the object graph.
6. **If dynamic creation is needed, inject a narrow factory:** expose only the required creation capability.
7. **Pass request data explicitly:** pass tenant, actor, locale, or correlation ID via appropriate commands/contexts.
8. **Write isolated tests:** use fakes to verify behavior without a global context.
9. **Review lifecycles and concurrency:** check scopes, `ThreadLocal`, mutable singletons, and closeable resources.

## 12. Checklist

- [ ] Does the constructor fully expose the dependencies required by business logic?
- [ ] Do use cases avoid calling DI container or application context APIs?
- [ ] Is no global service locator used to look up services from the core?
- [ ] Is the container used only at the Composition Root or a controlled integration layer?
- [ ] Do abstractions reflect application needs rather than mirroring the framework?
- [ ] Does request context contain only required contextual data, not all services?
- [ ] Is critical data not passed solely implicitly via `ThreadLocal` or static state?
- [ ] Are shared singletons immutable or safe under concurrent access?
- [ ] Are factories/providers injected only when dynamic dependency creation is truly needed?
- [ ] Can unit tests run with fakes without booting the whole container?
- [ ] Do composition and integration tests verify configuration and lifecycles at an appropriate scope?

Avoiding global containers or contexts in business logic makes dependencies public, replaceable, and independently testable. A DI container remains a useful tool for creating and connecting objects at initialization; the core only needs to receive the contracts it actually uses. Combining constructor injection, a Composition Root, and explicit data contexts reduces hidden dependencies, keeps collaboration boundaries clear, and limits ripple effects when implementations change.
