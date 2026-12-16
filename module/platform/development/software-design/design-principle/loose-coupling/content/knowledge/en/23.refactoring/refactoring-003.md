# Separating Object Creation from Usage Logic

## Lesson Objectives

A class that performs business logic while also instantiating its own concrete dependencies is hard to change and hard to test. When usage logic calls `new` for a repository, HTTP client, clock, or strategy implementation, it decides how the object graph is built. Any change to the implementation, configuration, or lifecycle may force the business logic to change along with it.

Separating object creation from usage means moving instantiation decisions, implementation selection, and lifecycle management to a component responsible for assembly. The consumer receives dependencies via constructor, method, or factory contract and focuses on use case behavior.

In Loose Coupling design, this boundary allows swapping implementations with minimal impact on usage logic while making dependencies visible and testable. After this lesson, you will be able to:

- Recognize concrete instantiation mixed into business logic.
- Refactor from self-instantiating dependencies to constructor injection.
- Identify the composition root and the place responsible for assembling the object graph.
- Distinguish Dependency Injection, Inversion of Control, and Factory.
- Choose a factory when creation depends on runtime data or selection rules.
- Manage configuration, scope, and lifecycle without creating global state or a service locator.
- Refactor incrementally and test consumers using fake dependencies.

## 1. Distinguish object creation from object usage

Object creation answers: *which implementation is created, with what arguments, where does configuration come from, and who manages its lifecycle?* Object usage answers: *which behavior does the use case need to call to finish its work?*

Both responsibilities may live in the same application, but they do not need to live in the same class.

### 1.1. Example mixing instantiation with business logic

```java
public final class InvoiceService {
    public Invoice create(Order order) {
        InvoiceRepository repository = new JdbcInvoiceRepository(
            DriverManager.getConnection(
                "jdbc:postgresql://localhost:5432/shop",
                "app",
                "secret"
            )
        );

        TaxCalculator taxCalculator = new DefaultTaxCalculator();
        Invoice invoice = Invoice.from(order, taxCalculator.calculate(order));
        repository.save(invoice);
        return invoice;
    }
}
```

`InvoiceService` is doing several jobs:

- deciding to use JDBC and PostgreSQL;
- knowing the URL, username, and password;
- creating the repository itself;
- selecting the tax calculator itself;
- executing the invoice creation business logic;
- indirectly deciding how connections are managed.

If switching to JPA, changing the database, updating the tax policy, or needing tests without a database connection, this class must change even though invoice creation logic remains unchanged.

### 1.2. Consumers should only know the contracts they need

```java
public interface InvoiceRepository {
    void save(Invoice invoice);
}

public interface TaxCalculator {
    TaxAmount calculate(Order order);
}

public final class InvoiceService {
    private final InvoiceRepository invoices;
    private final TaxCalculator taxes;

    public InvoiceService(InvoiceRepository invoices, TaxCalculator taxes) {
        this.invoices = invoices;
        this.taxes = taxes;
    }

    public Invoice create(Order order) {
        TaxAmount tax = taxes.calculate(order);
        Invoice invoice = Invoice.from(order, tax);
        invoices.save(invoice);
        return invoice;
    }
}
```

`InvoiceService` does not instantiate the repository or tax calculator. It only uses the provided contracts. Choosing JDBC, JPA, a specific database, or a tax policy lives where the application is assembled.

### 1.3. Dependency flow before and after

```mermaid
flowchart TD
    subgraph Before[Before separation]
        U1[InvoiceService] --> N[new JdbcInvoiceRepository]
        U1 --> N2[new DefaultTaxCalculator]
        N --> DB[(Database)]
    end
```

After separation:

```mermaid
flowchart TD
    C[Composition Root] -->|construct and inject| S[InvoiceService]
    C --> R[JdbcInvoiceRepository]
    C --> T[DefaultTaxCalculator]
    S -->|depends on| RP[InvoiceRepository port]
    S -->|depends on| TP[TaxCalculator port]
    R -.implements.-> RP
    T -.implements.-> TP
    R --> DB[(Database)]
```

The composition root knows concrete implementations and wires them into the consumer. The consumer knows the contract and the behavior to execute.

## 2. Why self-instantiating dependencies increase coupling

The `new` operator is not inherently bad. Creating value objects, collections, or simple internal objects usually belongs naturally to a class. Problems arise when business logic instantiates dependencies that are replaceable, configurable, or have independent lifecycles.

### 2.1. Implementation coupling

If a service directly calls `new JdbcInvoiceRepository(...)`, the service depends on the JDBC class. It becomes hard to swap for another adapter without editing source code.

### 2.2. Configuration coupling

If URLs, credentials, timeouts, or feature flags reside inside usage logic, each environment may require code edits or conditional branches. Deployment configuration becomes mixed with business rules.

### 2.3. Lifecycle coupling

If a consumer creates its own connection pool, executor, or HTTP client, it must also decide when to open, close, share, and release resources. Multiple consumers may accidentally create multiple pools or close a shared resource prematurely.

### 2.4. Testability coupling

A class that instantiates its own HTTP client or database repository is often difficult to supply with fakes in tests. Tests easily end up needing real infrastructure or static mocking to bypass hardcoded instantiation.

### 2.5. Runtime selection coupling

When a service contains `if (provider == "A") new ProviderA()` and `else new ProviderB()`, business logic knows about deployment choices. Adding providers or changing selection rules can cause the service to bloat.

## 3. Constructor injection: providing dependencies from outside

Constructor injection is a simple way for a consumer to declare mandatory dependencies. An object can only be created once required dependencies are provided.

```java
public final class TransferService {
    private final AccountRepository accounts;
    private final TransferGateway gateway;
    private final Clock clock;

    public TransferService(
            AccountRepository accounts,
            TransferGateway gateway,
            Clock clock) {
        this.accounts = accounts;
        this.gateway = gateway;
        this.clock = clock;
    }

    public TransferResult transfer(TransferCommand command) {
        Account source = accounts.getRequired(command.sourceAccount());
        TransferResult result = gateway.transfer(command);
        accounts.recordTransfer(source, result, clock.instant());
        return result;
    }
}
```

Dependencies are `final`, supplied at object creation, and need no setters to complete state. `Clock` is also a useful dependency because it enables testing time without relying on scattered `Instant.now()` calls.

### 3.1. Benefits of constructor injection

- Mandatory dependencies appear directly in the constructor signature.
- An object cannot be validly created if a dependency is missing.
- Implementations can be swapped with fakes in unit tests.
- Reading the object graph and spotting how many collaborators a class depends on is easy.
- Supports immutability after initialization.
- Consumers do not need to query a container or global registry themselves.

### 3.2. When to use method injection?

Method parameters fit when a behavior only needs a strategy or collaborator for a single invocation:

```java
public final class ReportExporter {
    public <T> byte[] export(
            T model,
            Function<T, String> formatter,
            DocumentRenderer renderer) {
        return renderer.render(formatter.apply(model));
    }
}
```

`formatter` is an input for that export call, not necessarily a dependency living throughout `ReportExporter`'s lifetime.

### 3.3. Setter injection has a narrow scope

Setter injection can fit optional dependencies or configuration changed after object creation, but makes valid state harder to guarantee. For mandatory dependencies, constructor injection is usually clearer.

Do not use setters just to avoid a long constructor. If a constructor has too many dependencies, review the class's responsibilities or group collaborators under a cohesive abstraction.

## 4. Composition root: where the object graph is assembled

The composition root is the point in an application responsible for instantiating objects and wiring dependencies between them. It typically lives at the entry point, configuration module, or bootstrap layer.

Manual assembly example:

```java
public final class Application {
    public static void main(String[] args) {
        DataSource dataSource = DataSources.fromEnvironment();
        InvoiceRepository invoices = new JdbcInvoiceRepository(dataSource);
        TaxCalculator taxes = new RegionalTaxCalculator();
        InvoiceService invoiceService = new InvoiceService(invoices, taxes);

        HttpServer server = new HttpServer(new InvoiceController(invoiceService));
        server.start();
    }
}
```

The bootstrap point knows concrete implementations. Business classes do not need to know where they are instantiated.

### 4.1. The composition root is not a place for all business logic

The composition root should focus on:

- creating objects and configuration;
- selecting implementations per deployment;
- wiring interfaces to implementations;
- managing lifecycles of application-level resources;
- starting and stopping the application.

It should not decide rules like whether refunds are allowed, how taxes are calculated, or the next order status. That is business logic.

### 4.2. An application can have multiple composition boundaries

A process may have a main bootstrap and separate composition boundaries per module, plugin, or worker. What matters is that each boundary has a clear responsibility and does not turn every class into a place that looks up dependencies on its own.

## 5. Dependency Injection and Inversion of Control

These two concepts are related but not synonymous.

- **Dependency Injection (DI):** dependencies are supplied to a consumer from outside, typically via constructor, setter, or method parameter.
- **Inversion of Control (IoC):** control over coordinating part of the flow or lifecycle is transferred from application code to an external mechanism/framework.

DI is one concrete way to apply IoC. Frameworks like Spring can instantiate beans, inject dependencies, and manage lifecycles. However, manual DI can be used without an IoC container.

### 5.1. Manual DI

```java
InvoiceRepository repository = new InMemoryInvoiceRepository();
TaxCalculator calculator = new FlatTaxCalculator();
InvoiceService service = new InvoiceService(repository, calculator);
```

Dependencies are passed from outside. No framework is needed to invoke constructors.

### 5.2. DI via a container

With Spring, the container reads bean configuration, creates implementations, and injects them into consumer constructors. Assembly still happens at the composition boundary; the framework merely performs the mechanical wiring.

Do not confuse using `@Autowired` with automatically having a loosely coupled design. If a constructor accepts a concrete class or an overly broad interface, coupling remains. Abstraction quality and ownership matter more than annotations.

## 6. Spring configuration: separating bean creation from usage logic

Spring supports declaring beans via component scanning or `@Configuration`/`@Bean`. Either way, services should receive contracts via constructors.

### 6.1. Component scanning

```java
public interface InvoiceRepository {
    void save(Invoice invoice);
}

@Repository
public class JpaInvoiceRepository implements InvoiceRepository {
    @Override
    public void save(Invoice invoice) {
        // Persist invoice.
    }
}

@Service
public class InvoiceService {
    private final InvoiceRepository invoices;

    public InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }
}
```

Spring finds a bean implementing `InvoiceRepository` and injects it into `InvoiceService`. The service does not call `new JpaInvoiceRepository()`.

### 6.2. Explicit declaration with `@Bean`

When you need control over object creation or integration with third-party libraries lacking Spring annotations:

```java
@Configuration
public class InvoiceConfiguration {
    @Bean
    InvoiceRepository invoiceRepository(DataSource dataSource) {
        return new JdbcInvoiceRepository(dataSource);
    }

    @Bean
    TaxCalculator taxCalculator(TaxRateProvider rates) {
        return new RegionalTaxCalculator(rates);
    }
}
```

Spring injects `DataSource` and `TaxRateProvider` into configuration methods, then manages the returned beans according to their scope. This keeps instantiation logic at the configuration boundary.

### 6.3. When there are multiple implementations

If multiple beans implement the same contract, use `@Qualifier`, `@Primary`, or a named resolver to make selection explicit:

```java
@Configuration
public class PaymentConfiguration {
    @Bean
    @Qualifier("primaryGateway")
    PaymentGateway primaryGateway(PrimaryClient client) {
        return new PrimaryPaymentAdapter(client);
    }

    @Bean
    @Qualifier("sandboxGateway")
    PaymentGateway sandboxGateway(SandboxClient client) {
        return new SandboxPaymentAdapter(client);
    }
}

@Service
public class CheckoutService {
    private final PaymentGateway gateway;

    public CheckoutService(
            @Qualifier("primaryGateway") PaymentGateway gateway) {
        this.gateway = gateway;
    }
}
```

Selecting a bean is assembly configuration. Do not let `CheckoutService` read profiles itself or query the container to locate implementations.

## 7. Distinguish DI, Factory, and Provider

DI fits when a consumer needs an already assembled dependency. A Factory fits when object creation requires a runtime decision or arguments unknown to the container beforehand. A Provider fits when a consumer needs to defer obtaining/creating an object or needs a fresh instance on demand.

| Mechanism | Responsibility | Example |
|---|---|---|
| Dependency Injection | Supply dependencies to consumer | Inject `PaymentGateway` via constructor |
| Factory | Encapsulate rules for selecting/creating an object | Choose exporter by file format |
| Provider/Supplier | Supply an object on demand | Obtain a task handler per run |
| DI Container | Create, wire, and manage beans by configuration | Spring ApplicationContext |
| Service Locator | Consumer looks up dependencies itself from registry/container | `context.getBean(...)` inside a service |

A Factory does not replace DI. Factories are usually injected into consumers; the factory in turn receives the dependencies needed to create objects.

## 8. Use a Factory when selection depends on runtime data

Suppose a system exports reports in multiple formats. The format is selected from the request, so the consumer needs a factory:

```java
public interface ReportExporter {
    byte[] export(Report report);
}

public interface ReportExporterFactory {
    ReportExporter forFormat(ReportFormat format);
}
```

The factory can be implemented using a registry:

```java
public final class DefaultReportExporterFactory implements ReportExporterFactory {
    private final Map<ReportFormat, ReportExporter> exporters;

    public DefaultReportExporterFactory(
            Map<ReportFormat, ReportExporter> exporters) {
        this.exporters = Map.copyOf(exporters);
    }

    @Override
    public ReportExporter forFormat(ReportFormat format) {
        ReportExporter exporter = exporters.get(format);
        if (exporter == null) {
            throw new UnsupportedReportFormat(format);
        }
        return exporter;
    }
}
```

The consumer only knows the factory and the `ReportExporter` abstraction:

```java
public final class ReportService {
    private final ReportExporterFactory exporters;

    public ReportService(ReportExporterFactory exporters) {
        this.exporters = exporters;
    }

    public byte[] export(Report report, ReportFormat format) {
        return exporters.forFormat(format).export(report);
    }
}
```

The factory centralizes selection rules in one place. `ReportService` does not need to know `PdfExporter`, `CsvExporter`, or how they are instantiated.

### 8.1. Factories should return abstractions

If a factory returns concrete `PdfExporter` or `CsvExporter`, the consumer remains coupled to implementations. Return a common interface if the choices satisfy a shared contract.

### 8.2. A Factory should not just move `new` into another class

If a factory has only one line `return new ConcreteDependency()` with no variation, lifecycle, or independent reason to exist, creating a factory may only add indirection. Use direct constructor injection when the choice is already decided at the composition root.

## 9. Combining Factory with Spring

Spring can manage exporters as beans and inject them into the factory:

```java
@Component
public class PdfExporter implements ReportExporter {
    @Override
    public byte[] export(Report report) {
        // Render PDF.
        return new byte[0];
    }
}

@Component
public class CsvExporter implements ReportExporter {
    @Override
    public byte[] export(Report report) {
        // Render CSV.
        return new byte[0];
    }
}

@Component
public class SpringReportExporterFactory implements ReportExporterFactory {
    private final Map<String, ReportExporter> exporters;

    public SpringReportExporterFactory(Map<String, ReportExporter> exporters) {
        this.exporters = Map.copyOf(exporters);
    }

    @Override
    public ReportExporter forFormat(ReportFormat format) {
        String beanName = switch (format) {
            case PDF -> "pdfExporter";
            case CSV -> "csvExporter";
        };
        ReportExporter exporter = exporters.get(beanName);
        if (exporter == null) {
            throw new UnsupportedReportFormat(format);
        }
        return exporter;
    }
}
```

This is an illustrative approach; qualifiers or a map configured by enum can be used instead of relying on bean names. The factory remains a collaborator with a contract, while Spring simply helps create and inject it.

If the format-to-exporter mapping is configuration data, an explicit registry can be declared at the composition root. Avoid letting services call `applicationContext.getBean()` by string names.

## 10. Objects requiring runtime arguments: factory method

Some objects need data only available when the use case runs, such as creating an `ExportJob` per report. Do not force injecting a single shared instance if each invocation requires separate state.

```java
public interface ExportJobFactory {
    ExportJob create(ReportId reportId, ExportFormat format);
}

public final class DefaultExportJobFactory implements ExportJobFactory {
    private final StorageClient storage;
    private final Clock clock;

    public DefaultExportJobFactory(StorageClient storage, Clock clock) {
        this.storage = storage;
        this.clock = clock;
    }

    @Override
    public ExportJob create(ReportId reportId, ExportFormat format) {
        return new ExportJob(reportId, format, storage, clock.instant());
    }
}
```

The factory receives stable dependencies via its constructor, while variable data is passed to the method. The consumer does not need to know the full constructor of `ExportJob`.

### 10.1. Factories for objects with per-request configuration

If an object requires credentials, tenant, or timeout per request, pass that data explicitly and ensure sensitive data is not accidentally stored inside a singleton object. Do not turn a factory into a dumping ground for all configuration and business rules.

### 10.2. Distinguish Factory and Builder

- A Factory decides the implementation or creates an object per a contract.
- A Builder helps construct a complex object across multiple configuration steps.

A factory may use a builder internally, yet the consumer does not need to know that detail if the creation contract is clear enough.

## 11. Manage scope and lifecycle

Separating object creation also means deciding who owns its lifecycle. Not every dependency should be created once and shared.

### 11.1. Singleton/shared dependencies

Stateless or thread-safe objects such as immutable formatters, repository adapters using a shared connection pool, or services holding no per-request state can usually be shared.

If an object holds mutable per-request state, using a singleton can cause race conditions or data leaks across users.

### 11.2. Request/prototype/task scope

Some objects must live per request, session, job, or execution. Ensure the dependency's scope matches the consumer's scope.

For example, a singleton service should not directly hold a request-scoped object created for the first request. A framework may provide proxies/providers to resolve the right instance per scope, but their usage must be clearly understood.

### 11.3. Closeable resources

Connections, streams, file handles, or executors require an owner responsible for closing them. Do not create them inside a method and forget to release them, or inject a shared resource and let individual consumers close it themselves.

```java
try (InputStream input = storage.open(objectKey)) {
    return parser.parse(input);
}
```

In this example, the method opens the stream for one operation and closes it via try-with-resources. If a resource is shared long-term, the lifecycle manager or container is responsible for shutdown.

### 11.4. Spring prototype scope

Spring singleton beans have their entire lifecycle managed by the container. For prototype beans, the container instantiates and configures the object but does not automatically invoke destroy callbacks when the consumer finishes using it. The consumer or a lifecycle manager must release resources if a prototype holds any.

Do not choose prototype scope just because you want a new object per call if the object is actually stateless and safe to share. Conversely, do not share mutable per-request objects just to reduce allocations.

## 12. Avoid Service Locator and global state

A Service Locator lets a consumer query a registry or container to retrieve dependencies. It hides dependencies from the constructor and makes testing harder.

Example to avoid in business services:

```java
public final class InvoiceService {
    private final ApplicationContext context;

    public InvoiceService(ApplicationContext context) {
        this.context = context;
    }

    public Invoice create(Order order) {
        InvoiceRepository repository = context.getBean(InvoiceRepository.class);
        // Business logic...
        return null;
    }
}
```

Looking at the constructor, we only see `ApplicationContext`; we cannot see that the service needs `InvoiceRepository`. Tests must build a container or mock the service locator, and the class can pull any bean in the application.

Inject dependencies directly instead:

```java
public final class InvoiceService {
    private final InvoiceRepository invoices;

    public InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }
}
```

### 12.1. Global singletons and static factories

A static registry like `Services.get(InvoiceRepository.class)` has similar issues: dependencies are hidden and state depends on global initialization order.

Static factories for value objects or pure objects can still be reasonable:

```java
Money total = Money.of("VND", 1250000);
```

This creates a value object with no infrastructure dependencies. You do not need to eliminate every static factory; avoid using a global registry to look up replaceable collaborators.

## 13. Runtime configuration and implementation selection

An application may run in multiple environments or use multiple providers. Implementation-selection configuration should reside at the composition root, while usage logic receives the already assembled contracts.

### 13.1. Read configuration at the boundary

```java
@ConfigurationProperties(prefix = "payments")
public record PaymentProperties(
    String provider,
    Duration timeout
) {}
```

Configuration binding converts environment values into typed configuration objects. The composition root uses them to build the appropriate adapter.

```java
@Configuration
@EnableConfigurationProperties(PaymentProperties.class)
public class PaymentConfiguration {
    @Bean
    PaymentGateway paymentGateway(
            PaymentProperties properties,
            PrimaryClient primary,
            SandboxClient sandbox) {
        return switch (properties.provider()) {
            case "primary" -> new PrimaryPaymentAdapter(primary, properties.timeout());
            case "sandbox" -> new SandboxPaymentAdapter(sandbox, properties.timeout());
            default -> throw new IllegalArgumentException(
                "Unsupported payment provider: " + properties.provider());
        };
    }
}
```

The consumer receives `PaymentGateway` and does not read `payments.provider`:

```java
@Service
public class CheckoutService {
    private final PaymentGateway payments;

    public CheckoutService(PaymentGateway payments) {
        this.payments = payments;
    }
}
```

Changing providers via configuration requires no changes to `CheckoutService`, provided adapters maintain compatible contracts and semantics.

### 13.2. Keep deployment decisions out of the domain

The domain should not inspect environment variables, bean names, or Spring profiles to select implementations. Those decisions belong to the deployment/composition boundary.

If selection is a per-transaction business decision, model it with a policy/factory having a clear contract. Do not confuse a one-time startup deployment choice with a per-request business decision.

## 14. Testing after separating instantiation

When a consumer no longer instantiates concrete implementations itself, unit tests can supply fakes or stubs via the constructor.

```java
class InvoiceServiceTest {
    @Test
    void createsInvoiceUsingInjectedDependencies() {
        List<Invoice> saved = new ArrayList<>();
        InvoiceRepository repository = saved::add;
        TaxCalculator taxes = order -> TaxAmount.of("VND", 10000);
        InvoiceService service = new InvoiceService(repository, taxes);

        Invoice invoice = service.create(sampleOrder());

        assertEquals(1, saved.size());
        assertEquals(invoice, saved.get(0));
        assertEquals(TaxAmount.of("VND", 10000), invoice.tax());
    }
}
```

The test controls dependencies and needs no real database.

### 14.1. Test factories separately

Factories need to be tested for:

- selecting the right implementation for each input;
- rejecting unsupported formats/providers;
- passing correct configuration and runtime parameters;
- not sharing mutable objects across incompatible scopes;
- not creating unintended new resources on each call.

### 14.2. Integration tests for the composition root

Unit tests prove the consumer uses contracts properly, but they do not prove Spring/Maven/Gradle wiring assembled the right implementations. Integration/context tests should verify:

- required beans are created;
- no ambiguous bean candidates exist;
- qualifiers/profiles select the right adapters;
- configuration binding works;
- lifecycle resources are closed when the context stops.

You do not need to spin up full production infrastructure for every unit test. Test wiring only at the appropriate boundary.

## 15. Refactoring workflow to separate creation from usage

### Step 1: Locate self-instantiated dependencies

Find `new` for repositories, clients, adapters, strategies, or resources inside application services/controllers. Distinguish pure internal objects from replaceable dependencies.

### Step 2: Define the contract the consumer needs

Create a small role-based interface. Include only methods the use case genuinely needs; avoid leaking implementation classes or SDK types into signatures.

### Step 3: Add constructor parameters

Move dependencies into the constructor and store them in `final` fields. Update all call sites constructing the consumer to supply implementations.

### Step 4: Move instantiation to the composition root

Instantiate implementations in the bootstrap, configuration module, or DI container. Keep provider selection, configuration, and lifecycle management there.

### Step 5: Add a factory only when dynamic creation is needed

If implementations are chosen per request or objects require runtime parameters, create a factory/provider contract. Do not add a factory just to wrap a single `new` with no variation.

### Step 6: Define scope and cleanup

Decide whether objects are singleton, request-scoped, or per-operation. Determine who closes resources and what happens when initialization fails.

### Step 7: Replace concrete dependencies with fakes in tests

Write unit tests for consumers using small fakes. Test factories and container wiring separately.

### Step 8: Remove legacy instantiation paths

Once all callers use the new constructor/contract, delete old static factories, service locators, or `new` branches. Avoid maintaining two wiring styles long-term.

### Step 9: Check dependency direction

Ensure consumers depend on abstractions; adapters implement abstractions; the composition root is allowed to know both sides. Keep container or configuration frameworks out of the domain.

## 16. Common mistakes

- **Injecting concrete implementations:** moving `new` outside while the consumer still depends on the concrete class.
- **Creating unnecessary factories:** adding an extra layer that only returns a fixed implementation with no selection or separate lifecycle.
- **Using Service Locator:** injecting `ApplicationContext` and calling `getBean()` inside business logic, hiding dependencies.
- **Using global singletons:** making tests depend on global state and initialization order.
- **Putting environment config in business services:** consumer reads URLs, profiles, or provider names directly.
- **Creating every object via the container:** simple value objects unnecessarily placed into the DI graph.
- **Confusing fresh objects with shared dependencies:** creating new connection pools/clients per request or sharing mutable state unsafely.
- **Mismatched scopes:** a singleton directly holding a request-scoped object, or a prototype holding resources with no cleanup owner.
- **Factory returning concrete types:** consumer remains coupled to implementations despite having a factory.
- **Factory swallowing business logic:** domain rules mixed into instantiation.
- **Constructors with too many parameters:** the class may have too many responsibilities; do not hide the issue with a service locator.
- **Testing only wiring, not behavior:** Spring context boots, yet consumer logic is still broken.
- **Testing only units, not composition:** implementations are not wired properly in the real application.

## 17. Self-assessment checklist

- [ ] Does the consumer instantiate repositories, gateways, clients, or concrete strategies itself?
- [ ] Are mandatory dependencies visible in the constructor?
- [ ] Does the consumer depend on small contracts rather than implementations?
- [ ] Do implementation selection decisions live in the composition root or an appropriate factory?
- [ ] Does the composition root focus on wiring without containing business logic?
- [ ] Are factories used only when runtime selection or dynamic creation is genuinely needed?
- [ ] Does the consumer avoid looking up dependencies via `ApplicationContext`/service locator?
- [ ] Is environment configuration bound at the boundary instead of read inside domain/services?
- [ ] Do dependency scopes and lifecycles match the consumer?
- [ ] Do resources have a clear owner responsible for closing/cleanup?
- [ ] Can unit tests supply fake dependencies without booting the container?
- [ ] Are there integration tests verifying bean wiring and runtime configuration?
- [ ] Have legacy instantiation paths been removed after migration?

## 18. Conclusion

Separating object creation from usage logic helps consumers focus on behavior and depend only on needed contracts. Pass mandatory dependencies via constructors, centralize implementation selection and object graph assembly at the composition root, and use factories when runtime data drives selection or creation. A DI container like Spring can help with wiring and lifecycle, but it does not replace good contract design. Avoid service locators, global state, and unnecessary factories. When creation and usage boundaries are clear, implementations, configuration, and testing approaches can evolve independently while business logic stays stable.
