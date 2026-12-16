# Separating Dependency Construction from Dependency Use

A class may need a repository, a payment gateway, or a notification sender to complete its work. Two responsibilities are often mixed together: **constructing collaborator objects** and **using collaborator objects**. When a business class both instantiates an infrastructure service and calls it, that class must know both how to create it and how to use it. When the way it is constructed changes, business code may have to change even though its responsibility has not changed.

**Dependency construction** is the work of choosing an implementation, instantiating objects, providing configuration, and wiring the required objects together. **Dependency use** is calling the capability that a collaborator provides in order to fulfill the responsibility of the executing component.

Dependency Injection (DI) helps separate these two responsibilities: the consuming component declares what it needs, and an external component supplies a suitable object. This organization supports loose coupling because the business class does not need to know instantiation, configuration, or implementation-selection details.

## 1. Distinguishing the two activities

Consider an order placement use case that needs to save an order and send a notification. It needs to know how to request saving the order and sending the notification, but it does not necessarily need to know:

- Which concrete repository class is used.
- Where the database connection configuration comes from.
- Which email provider is selected.
- Which credentials or timeouts the SDK is initialized with.
- How the lifecycle of the connection pool or client is managed.

Those are decisions belonging to dependency construction and assembly. The use case only needs to use the capabilities provided.

| Activity | Main question | Example |
|---|---|---|
| Dependency construction | Which object is created, with what configuration, and when? | Instantiating `PostgresOrderRepository` with a database connection |
| Implementation selection | Which concrete component fulfills the contract? | Choosing an SMTP sender or a cloud email sender |
| Assembly | How are objects connected together? | Passing the repository and sender into `OrderService` |
| Dependency use | Which capability does the component call to do its job? | Calling `orders.save(order)` or `notifier.sendConfirmation(...)` |
| Lifecycle management | Who owns, reuses, and releases resources? | Closing the database pool when the application stops |

A component may both construct some small values that belong to its own responsibility and use provided services. What needs to be separated is constructing collaborating services whose configuration, lifecycle, or implementation may change from the logic that uses them.

## 2. When a class both constructs and uses a dependency

The example below shows an order service that creates its own repository and email sender:

~~~ts
class OrderService {
  private readonly orders = new PostgresOrderRepository(
    new PostgresClient(process.env.DATABASE_URL!)
  );

  private readonly email = new SmtpEmailSender(
    process.env.SMTP_HOST!,
    process.env.SMTP_USER!,
    process.env.SMTP_PASSWORD!
  );

  async place(order: Order): Promise<void> {
    await this.orders.save(order);
    await this.email.sendOrderConfirmation(order);
  }
}
~~~

The `place` method clearly expresses the business work: saving the order and sending confirmation. However, the class also decides many dependency construction details on its own:

- Choosing PostgreSQL and SMTP.
- Reading environment configuration.
- Creating the client and sender.
- Deciding when to create the objects.
- Implicitly owning the lifecycle of those objects.

If the application switches to another database or sends email through a different service, `OrderService` must change. Testing is also harder because instantiating the class may require real configuration or create unwanted connections.

This is coupling between order policy and infrastructure initialization mechanism. The issue is not that the `new` keyword appears; the issue is that the business class must know the concrete types, configuration, and lifecycle of its collaborating services.

## 3. Separating construction from use with Dependency Injection

`OrderService` can receive its dependencies through its constructor:

~~~ts
interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface OrderNotifier {
  sendOrderConfirmation(order: Order): Promise<void>;
}

class OrderService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly notifier: OrderNotifier
  ) {}

  async place(order: Order): Promise<void> {
    await this.orders.save(order);
    await this.notifier.sendOrderConfirmation(order);
  }
}
~~~

`OrderService` declares the two capabilities it needs: saving an order and sending a confirmation. It only uses these contracts. It does not need to know whether the implementation is PostgreSQL or another storage service, SMTP or another email provider.

An external component creates the implementations and passes them in:

~~~ts
const database = new PostgresClient(config.database);
const orders = new PostgresOrderRepository(database);
const notifier = new SmtpEmailSender(config.smtp);

const orderService = new OrderService(orders, notifier);
~~~

This initialization code usually lives in the **composition root**—the application assembly point, such as bootstrap or dependency injection configuration. It is allowed to know concrete classes and environment configuration. `OrderService` does not need to know where those objects are created.

The construction flow and usage flow can be pictured as follows:

~~~text
COMPOSITION ROOT
  |
  | creates and configures
  +--> PostgresClient
  |       |
  |       +--> PostgresOrderRepository
  |
  +--> SmtpEmailSender
  |
  | passes implementations via constructor
  v
OrderService
  |
  | uses contracts
  +--> OrderRepository.save(...)
  |
  +--> OrderNotifier.sendOrderConfirmation(...)
~~~

At runtime, `OrderService` still calls the repository and notifier. DI does not eliminate dependency use; it changes where the decision of which dependency is supplied is made and who is responsible for instantiation.

## 4. Three roles in a DI structure

To see the boundary clearly, three roles can be distinguished:

**Consumer** is the component that needs a capability to complete its responsibility. It declares the dependency and calls the provided operations. For example, `OrderService` uses `OrderRepository`.

**Provider or implementation** is the object that implements the contract the consumer needs. For example, `PostgresOrderRepository` implements `OrderRepository`.

**Composition root** is the place that selects implementations, creates objects, and wires them together. For example, bootstrap creates `PostgresOrderRepository` and passes it into `OrderService`.

A module can take on multiple roles across different boundaries. For example, an email adapter provides the `OrderNotifier` contract to `OrderService` while using an SMTP client supplied by the composition root.

What matters is that the construction role and the usage role are placed where they belong. The consumer knows what capability it needs; the composition root knows which implementation is chosen; the implementation knows how to perform that capability.

## 5. Not every object creation needs DI

DI does not mean forbidding every component from creating objects. A business class may need to create a value object, a calculation result, or a temporary data structure that belongs to its responsibility.

For example:

~~~ts
class Money {
  constructor(
    readonly amountMinor: number,
    readonly currency: string
  ) {}
}

class PricingService {
  calculate(items: Item[]): Money {
    const total = items.reduce(
      (sum, item) => sum + item.priceMinor * item.quantity,
      0
    );

    return new Money(total, "VND");
  }
}
~~~

`PricingService` creates `Money` because that is the resulting value of a calculation it owns. `Money` is not an infrastructure service that needs to be selected or configured externally.

Conversely, if `PricingService` creates an HTTP client, selects an exchange rate service, or instantiates a database repository on its own, it is taking on decisions about a collaborator that may have an independent lifecycle, configuration, or implementation.

A practical rule of thumb:

- Creating values, internal objects, or structures that belong directly to a class's responsibility is usually reasonable.
- Creating collaborating services, infrastructure resources, or objects whose implementations need to be replaceable should usually be placed outside.
- If unsure, examine whether creating the object forces the class to know technology details, configuration, lifecycle, or implementation choices.

Do not introduce DI everywhere just to avoid the `new` keyword. Creating a small, pure object owned by the class does not by itself create significant architectural coupling.

## 6. Factory: separating construction while keeping clear ownership

Sometimes an object needs to be created on demand at runtime based on data only available after the application begins processing. In that case, a factory can be used.

For example, the system creates a report exporter according to the format chosen by the user:

~~~ts
interface ReportExporter {
  export(report: Report): Promise<Uint8Array>;
}

interface ReportExporterFactory {
  create(format: ReportFormat): ReportExporter;
}

class ReportService {
  constructor(private readonly exporters: ReportExporterFactory) {}

  export(report: Report, format: ReportFormat) {
    const exporter = this.exporters.create(format);
    return exporter.export(report);
  }
}
~~~

The factory takes responsibility for selecting and creating the implementation. `ReportService` still coordinates the report export operation. The factory can be supplied through the constructor, while the concrete exporters are configured at the composition root.

~~~ts
class DefaultReportExporterFactory implements ReportExporterFactory {
  constructor(
    private readonly pdf: ReportExporter,
    private readonly csv: ReportExporter
  ) {}

  create(format: ReportFormat): ReportExporter {
    switch (format) {
      case "pdf":
        return this.pdf;
      case "csv":
        return this.csv;
    }
  }
}
~~~

A factory fits when dependency creation is a meaningful part of the business flow or requires selecting an implementation based on data. However, do not turn a factory into a general-purpose service locator that any class can call to obtain any service. A factory should have a narrow scope, a clear contract, and create only the types of objects belonging to its responsibility.

A factory also does not automatically guarantee DIP. If a factory returns concrete infrastructure types or the consumer must know the provider's internal configuration, coupling still exists.

## 7. Distinguishing DI from Service Locator

Both DI and Service Locator can let a class obtain a dependency without calling `new` directly on the implementation. However, how dependencies are expressed differs.

With constructor DI, collaboration needs are explicit in the signature:

~~~ts
class InvoiceService {
  constructor(
    private readonly invoices: InvoiceRepository,
    private readonly clock: Clock
  ) {}
}
~~~

A reader can see that `InvoiceService` needs a repository and a clock right away when looking at the constructor.

With Service Locator, the class requests dependencies from a registry itself:

~~~ts
class InvoiceService {
  async createInvoice(): Promise<void> {
    const invoices = serviceLocator.get<InvoiceRepository>("invoices");
    const clock = serviceLocator.get<Clock>("clock");

    // Execute business logic.
  }
}
~~~

Service Locator can centralize object registration and resolution, but it hides dependencies inside the method body. The consumer must know the global locator or registration key names. Missing configuration may only be detected at runtime.

| Criterion | Dependency Injection | Service Locator |
|---|---|---|
| Where dependencies are requested | Constructor, setter, or parameters | Consumer calls the locator |
| Dependency visibility | Usually clear in the signature | Hidden in the implementation body |
| Testing | Easy to pass fakes directly | Requires configuring or replacing the registry |
| Dependency on resolution mechanism | Consumer does not need to know the container | Consumer knows the locator or registry API |
| Best suited for | Explicit declaration of collaboration needs | Some plugin systems or environments needing controlled dynamic lookup |

Service Locator is not always wrong, but if every business class uses a global locator, it can recreate the coupling that DI aims to reduce. Prefer explicit dependency declaration whenever possible.

## 8. Object lifecycle: should whoever creates it also release it?

Constructing a dependency is not just calling a constructor. Some objects own resources that require lifecycle management:

- Database connection pools.
- HTTP clients with sockets or connection pools.
- Message broker connections.
- File handles or streams.
- Workers, schedulers, or background consumers.

The composition root or a DI container is usually the right place to manage shared application-scoped objects. It creates them at startup and closes them when the application shuts down.

For example:

~~~ts
class Application {
  constructor(
    private readonly database: PostgresClient,
    private readonly orders: OrderService
  ) {}

  async start(): Promise<void> {
    await this.database.connect();
  }

  async stop(): Promise<void> {
    await this.database.close();
  }
}
~~~

In a real application, `Application` or bootstrap manages the lifecycle of the database client. `OrderService` only uses the repository; it does not close the connection pool itself after each order placement.

Lifecycle scopes should be clearly defined:

| Scope | Meaning | Suitable example |
|---|---|---|
| Singleton/application | One instance used throughout the application lifecycle | Connection pool, immutable configuration |
| Request or operation | Instance exists for a single request or unit of work | Request context, transaction |
| Transient | New instance created when needed | Small converter, object holding no resources |
| Factory-managed | Factory creates and may manage the object's lifecycle | Per-task exporter or handler |

Do not default every dependency to singleton. Sharing a mutable object with per-request state across multiple requests can cause data leaks or race conditions. Conversely, creating a new connection pool for every operation can waste resources. Lifecycle must match the object's state, concurrency safety, and initialization cost.

## 9. Constructor injection, setter injection, and method injection

DI can be implemented in several ways. Choose the form that accurately reflects the nature and lifecycle of the dependency.

### Constructor injection

Dependencies are passed when the object is created:

~~~ts
class OrderService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly notifier: OrderNotifier
  ) {}
}
~~~

Suitable for dependencies required for the object to function. After initialization, the object always has the collaborators it needs. This is usually the easiest option to read and test.

### Setter injection

Dependencies are supplied through a configuration method after the object is created:

~~~ts
class ReportService {
  private logger?: Logger;

  setLogger(logger: Logger): void {
    this.logger = logger;
  }
}
~~~

Suitable for optional dependencies or configuration that may change within a controlled lifecycle. Avoid letting the object enter a state where it is used before being configured. If `logger` is required, constructor injection is clearer.

### Method injection

A dependency is passed only for a specific operation:

~~~ts
class ExportService {
  export(report: Report, formatter: ReportFormatter): Uint8Array {
    return formatter.format(report);
  }
}
~~~

Suitable when the dependency is only needed for one call or varies per task. It also makes clear which collaborator the method requires.

Do not choose setters merely to keep the constructor short, or pass too many dependencies into every method and make signatures hard to use. Consider whether a dependency is required for the whole object or only for a single operation.

## 10. Testing when construction is separated from use

When the consumer does not construct dependencies itself, usage logic can be tested with fake implementations without initializing real infrastructure.

For example:

~~~ts
const saved: Order[] = [];
const sent: Order[] = [];

const fakeRepository: OrderRepository = {
  async save(order) {
    saved.push(order);
  }
};

const fakeNotifier: OrderNotifier = {
  async sendOrderConfirmation(order) {
    sent.push(order);
  }
};

const service = new OrderService(fakeRepository, fakeNotifier);
await service.place(sampleOrder);

expect(saved).toHaveLength(1);
expect(sent).toHaveLength(1);
~~~

This test verifies that `OrderService` uses the contracts according to the expected flow. It does not prove that `PostgresOrderRepository` writes data correctly or that `SmtpEmailSender` sends real emails. Those parts need separate tests:

- **Consumer unit tests:** use fakes or stubs to test business logic.
- **Factory or composition logic unit tests:** verify implementation selection based on configuration or format.
- **Contract tests:** verify that implementations comply with the same contract.
- **Integration tests:** test adapters against a database, SMTP, or external services.
- **Lifecycle tests:** verify that resources are initialized and released within the proper scope.

A good sign is being able to instantiate `OrderService` in tests without environment variables, credentials, or real connections. If tests still have to boot the entire system just to test a single business rule, dependency construction and use may still be mixed.

## 11. Common mistakes

| Mistake | Consequence | How to address |
|---|---|---|
| Consumer instantiates concrete services itself | Policy depends on implementation and configuration | Pass collaborators via constructor or an appropriate factory |
| Banning every `new` call | Creates unnecessary abstractions for value objects and internal data | Only separate construction of meaningful collaborating services |
| Putting all creation into one giant factory | The factory becomes a place holding many policies and dependencies | Split factories by scope and responsibility |
| Using Service Locator everywhere | Dependencies are hidden and consumers depend on a global registry | Declare dependencies explicitly |
| Creating a new instance for every call | Wastes resources or creates unnecessary connections | Choose an appropriate lifecycle |
| Sharing a mutable singleton across requests | State can leak or conflict | Use the proper scope and manage state |
| Constructor has too many dependencies | May indicate the class takes on too many responsibilities | Review cohesion and split use cases |
| Composition root contains business logic | Wiring gets mixed with business decisions | Keep the composition root focused on creation and wiring |

## 12. Process for separating construction from use

When a class currently creates many collaborating services itself, you can follow these steps:

1. **Identify usage responsibilities:** note which capabilities the class needs to complete its work.
2. **Classify created objects:** distinguish internal value objects, collaborators, adapters, and lifecycle-managed resources.
3. **Define required contracts:** use interfaces or types shaped by consumer needs, without copying the implementation's API.
4. **Move dependencies outward:** receive dependencies via constructor, method, or an injected factory.
5. **Create an assembly point:** choose implementations and configuration in bootstrap or the composition root.
6. **Specify lifecycles:** determine whether instances are shared, created per request, or created per call; define who releases resources.
7. **Test the consumer independently:** pass fakes to verify behavior without infrastructure.
8. **Test implementations and wiring:** verify that adapters, factories, configuration, and lifecycles work properly.

You do not need to refactor the entire application at once. Start with a class that both creates infrastructure dependencies and contains business logic, especially when swapping implementations or testing is costly.

## 13. Checklist for separating construction and use

When reviewing a class or use case, ask:

- [ ] What business work is the class performing?
- [ ] Which dependencies are collaborators that need to be provided?
- [ ] Does the class choose implementations or read infrastructure configuration itself?
- [ ] Does creating the object fall within the class's natural responsibility?
- [ ] Can a fake or another implementation be supplied without editing the consumer?
- [ ] Does the composition root centralize implementation selection and assembly?
- [ ] Are resource lifecycles and release ownership clear?
- [ ] Are mutable dependencies shared in the right scope and concurrency-safe?
- [ ] Does a factory have a clear scope or is it turning into a general-purpose service locator?
- [ ] Can consumer unit tests run without real infrastructure?

## Conclusion

Dependency construction is choosing, instantiating, configuring, and wiring collaborating objects; dependency use is calling the capabilities they provide to fulfill a responsibility. DI separates these two activities by having the consumer declare its needs and receive implementations from outside. The composition root or an appropriate factory is responsible for creation and assembly; the consumer focuses on business behavior. There is no need to ban all object creation: value objects and internal structures can still be created where they are used. Separate collaborators that have independent implementations, configuration, or lifecycles, manage scopes clearly, and test consumers with replaceable dependencies to reduce coupling without adding unnecessary layers of abstraction.
