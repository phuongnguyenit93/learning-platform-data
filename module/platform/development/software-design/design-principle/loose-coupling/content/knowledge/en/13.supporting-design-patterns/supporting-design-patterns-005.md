# Factory for Isolating Object Creation and Selection Decisions

In an application, business components often need to work with collaborating objects such as repositories, gateways, parsers, notification senders, or fee calculation strategies. If a client instantiates these objects directly by calling concrete constructors, it must know which classes are used, what configuration they need, and how to initialize them. When technologies or selection policies change, many clients may have to change as well.

A **Factory** concentrates object creation or implementation selection decisions in a single place with clear responsibility. The client asks for a capability through a contract; the factory chooses and creates the right implementation and returns it behind that abstraction. Consequently, the client does not need to know constructor details, libraries, configuration, or selection rules.

In loosely coupled design, Factory supports Dependency Inversion and Dependency Injection by separating where an object is used from where it is created. This lesson covers choosing factory types, distinguishing object creation from implementation selection, placing factories at the right boundaries, managing lifecycles, and testing creation and selection decisions.

## 1. Why Isolate Object Creation Decisions?

### 1.1. Client Instantiating Concrete Implementations Directly

Suppose a notification use case selects and instantiates a provider itself:

~~~ts
class SendOrderNotification {
  async execute(order: Order): Promise<void> {
    const sender =
      order.customer.country === "VN"
        ? new ZaloNotificationSender()
        : new EmailNotificationSender();

    await sender.send(order);
  }
}
~~~

This class is doing multiple jobs:

- Deciding the notification channel based on customer data.
- Knowing the concrete implementations.
- Instantiating objects and managing their implicit configuration.
- Performing the notification business logic.

If SMS is added, an SDK changes, or selection policy changes by order type, `SendOrderNotification` must change. Other clients may duplicate the same creation and selection logic, leading to inconsistent rules.

### 1.2. Separating the Client from Creation and Selection

First, define the contract the client needs:

~~~ts
interface NotificationSender {
  send(order: Order): Promise<void>;
}
~~~

Then move implementation selection into a factory:

~~~ts
interface NotificationSenderFactory {
  forOrder(order: Order): NotificationSender;
}

class SendOrderNotification {
  constructor(
    private readonly senders: NotificationSenderFactory,
  ) {}

  async execute(order: Order): Promise<void> {
    const sender = this.senders.forOrder(order);
    await sender.send(order);
  }
}
~~~

The client only knows the factory and the `NotificationSender` contract. It does not know the concrete classes or how they are constructed.

The factory can be updated to use configuration, a registry, or different implementations without modifying the client, provided the contract holds.

### 1.3. When Does a Factory Create a Valuable Boundary?

A factory is helpful when:

- Object creation requires substantial configuration or multiple steps.
- Multiple implementations satisfy the same abstraction.
- Selecting an implementation depends on data, tenant, environment, or policy.
- Multiple clients duplicate the same initialization logic.
- Implementation constructors depend on libraries or infrastructure resources.
- Implementations need to be swapped in tests or across environments.

If an object is simple, stable, and created in only one place, calling its constructor directly can be clearer. There is no need to create a factory for every class.

## 2. Distinguishing Object Creation from Implementation Selection

These two decisions are related but not identical.

### 2.1. Object Creation Decisions

A factory can know how to build one specific implementation:

- Passing configuration into the constructor.
- Creating required dependencies.
- Reading schemas or parsing initial data.
- Opening or acquiring a managed resource.
- Returning an object that satisfies an interface.

For example, `SqlOrderRepository` needs a database client and a mapper. A factory can construct it from a connection configuration:

~~~ts
function createOrderRepository(
  database: DatabaseClient,
): OrderRepository {
  return new SqlOrderRepository(database);
}
~~~

This factory does not choose between business policies. It merely encapsulates repository construction.

### 2.2. Implementation Selection Decisions

Another factory can select an implementation based on criteria:

- Payment method type.
- Country or operating region.
- Partner protocol version.
- File type to be parsed.
- Enabled capability in configuration.
- Authenticated tenant or policy.

For example, a `PaymentGatewayFactory` chooses a payment gateway by method:

~~~ts
type PaymentMethod = "card" | "bank-transfer";

type PaymentRequest = {
  orderId: string;
  amountMinorUnits: number;
  currency: string;
  idempotencyKey: string;
};

type PaymentResult =
  | { kind: "Authorized"; transactionId: string }
  | { kind: "Declined"; reason: string };

interface PaymentGateway {
  charge(input: PaymentRequest): Promise<PaymentResult>;
}

interface PaymentGatewayFactory {
  forMethod(method: PaymentMethod): PaymentGateway;
}
~~~

The client does not need to know which SDK implements the card gateway or the bank-transfer gateway.

### 2.3. A Factory Can Do Both

In practice, factories often both select and create implementations. However, keep their responsibilities cohesive. If a factory reads config, checks permissions, calculates pricing, calls APIs, writes to the database, and orchestrates workflows, it has grown into an oversized service.

Keep concerns separate:

- Business policy decides which capability is needed.
- The factory chooses and creates an implementation providing that capability.
- Adapters handle communication with specific technologies.
- Use cases orchestrate business behavior.

## 3. Common Forms of Factory

### 3.1. Simple Factory

A Simple Factory is an object or function that centralizes selection and creation logic. It is straightforward and usually sufficient when the number of object types is small.

~~~ts
type ExportFormat = "csv" | "json";

interface ReportExporter {
  export(report: Report): Promise<Uint8Array>;
}

class CsvReportExporter implements ReportExporter {
  async export(report: Report): Promise<Uint8Array> {
    return encodeCsv(report);
  }
}

class JsonReportExporter implements ReportExporter {
  async export(report: Report): Promise<Uint8Array> {
    return encodeJson(report);
  }
}

class ReportExporterFactory {
  create(format: ExportFormat): ReportExporter {
    switch (format) {
      case "csv":
        return new CsvReportExporter();
      case "json":
        return new JsonReportExporter();
    }
  }
}
~~~

The client only requests the target export format:

~~~ts
class ExportReport {
  constructor(
    private readonly exporters: ReportExporterFactory,
  ) {}

  async execute(
    report: Report,
    format: ExportFormat,
  ): Promise<Uint8Array> {
    return this.exporters.create(format).export(report);
  }
}
~~~

Simple Factory is easy to understand and test. When adding a new format, the factory needs updating. If the list of implementations changes often or is supplied by plugins, a registry or capability-registration mechanism can be used.

### 3.2. Factory Method

Factory Method defines a product-creation method in a creator abstraction; subclasses decide which concrete product to create.

~~~ts
interface DocumentParser {
  parse(content: Uint8Array): ParsedDocument;
}

abstract class DocumentImportJob {
  async execute(content: Uint8Array): Promise<ParsedDocument> {
    const parser = this.createParser();
    return parser.parse(content);
  }

  protected abstract createParser(): DocumentParser;
}

class CsvImportJob extends DocumentImportJob {
  protected createParser(): DocumentParser {
    return new CsvDocumentParser();
  }
}

class JsonImportJob extends DocumentImportJob {
  protected createParser(): DocumentParser {
    return new JsonDocumentParser();
  }
}
~~~

The creator controls the document import workflow while subclasses decide the specific parser. Factory Method fits when product creation is a natural extension point within a workflow sharing a common structure.

Do not create many subclasses just to swap a simple configuration parameter. If the difference is only a data choice, Simple Factory or configuration in the composition root can be easier to understand.

### 3.3. Abstract Factory

Abstract Factory creates families of related objects, ensuring selected products are compatible with each other.

For example, a UI system has themed components:

~~~ts
interface Button {
  render(): string;
}

interface Dialog {
  render(): string;
}

interface UiFactory {
  createButton(): Button;
  createDialog(): Dialog;
}

class LightUiFactory implements UiFactory {
  createButton(): Button {
    return new LightButton();
  }

  createDialog(): Dialog {
    return new LightDialog();
  }
}

class DarkUiFactory implements UiFactory {
  createButton(): Button {
    return new DarkButton();
  }

  createDialog(): Dialog {
    return new DarkDialog();
  }
}
~~~

The client uses a family of products through the abstraction:

~~~ts
class SettingsScreen {
  constructor(private readonly ui: UiFactory) {}

  render(): string {
    const button = this.ui.createButton();
    const dialog = this.ui.createDialog();

    return button.render() + dialog.render();
  }
}
~~~

`SettingsScreen` does not need to know which theme was chosen. The composition root can select `LightUiFactory` or `DarkUiFactory` based on configuration.

Abstract Factory fits when multiple products must belong to the same variant or technology family. If products have no compatibility constraint and can be chosen independently, a simple factory per capability can be more suitable.

### 3.4. Quick Comparison

| Form | Primary Responsibility | Best Fit |
|---|---|---|
| Simple Factory | Select and create one product by criteria | A small or stable list of implementations |
| Factory Method | Let creator/subclasses decide the product | Workflows sharing common structure but varying product types |
| Abstract Factory | Create a family of related products | Multiple objects that must match the same variant |
| Registry-based Factory | Look up registered implementations | Plugins or implementation lists extended via configuration |

Names and implementations vary across codebases. What matters is that creation/selection responsibility sits at a boundary with a clear owner, and clients only receive the abstraction they need.

## 4. Placing Factories in the Right Architectural Layer

### 4.1. Factories at the Composition Root

If implementation selection depends only on deployment configuration, the composition root is usually the right place to decide.

For example, an application picks a SQL repository in production and an in-memory repository in tests:

~~~ts
function createApplication(config: AppConfig) {
  const database = createDatabaseClient(config.database);

  const orders: OrderRepository =
    config.persistence === "sql"
      ? new SqlOrderRepository(database)
      : new InMemoryOrderRepository();

  return {
    confirmOrder: new ConfirmOrder(orders),
  };
}
~~~

This choice happens once at application startup. The use case does not need its own factory if it always uses the same implementation throughout its lifecycle.

This is also a form of factory function at the composition root. Not every factory requires a separate class or interface.

### 4.2. Factories in the Application Layer

If selection depends on business data at use-case execution time, the application layer may need a factory port.

For example, the system selects a shipping provider by delivery zone and service level. The use case may ask a `ShippingQuoteProviderFactory` to return the provider matching a validated request.

A factory port should describe selection in business terms, rather than letting the use case read environment variables or implementation class names directly.

### 4.3. Factories in Infrastructure

A factory belongs in infrastructure when it builds technology-bound objects:

- Database connections or repository adapters.
- Endpoint-configured HTTP clients.
- Provider SDKs.
- Library-based file parsers.
- Message producers/consumers.

The application side only sees the port. The infrastructure factory returns an adapter implementing that port.

### 4.4. Do Not Let the Domain Depend on Containers or Infrastructure Libraries

A domain object should not query a dependency injection container directly to locate factories or adapters. Doing so hides dependencies and makes the domain aware of application initialization mechanics.

Pass collaborators or factory ports through constructors when the domain or application genuinely needs them. The composition root handles constructing and wiring implementations.

## 5. Factory and Dependency Injection Complement Each Other

### 5.1. Dependency Injection Supplies Objects; Factory Decides What to Produce

Dependency Injection (DI) is a way to provide dependencies to a component from outside. Factory is a way to encapsulate dependency creation or selection decisions.

The two techniques work together:

- The composition root constructs implementations and injects them into the factory.
- The factory receives a registry or set of DI-managed implementations.
- The client receives the factory via constructor and requests products as needed.
- The factory does not reinitialize entire infrastructure stacks if resources are already managed by a container.

For example, a factory receives pre-configured gateways:

~~~ts
class ConfiguredPaymentGatewayFactory
  implements PaymentGatewayFactory {
  constructor(
    private readonly card: PaymentGateway,
    private readonly bankTransfer: PaymentGateway,
  ) {}

  forMethod(method: PaymentMethod): PaymentGateway {
    switch (method) {
      case "card":
        return this.card;
      case "bank-transfer":
        return this.bankTransfer;
    }
  }
}
~~~

The composition root creates adapters and injects them into the factory:

~~~ts
const cardGateway = new CardPaymentAdapter(cardSdk);
const bankGateway = new BankTransferAdapter(bankClient);

const paymentFactory = new ConfiguredPaymentGatewayFactory(
  cardGateway,
  bankGateway,
);

const checkout = new Checkout(paymentFactory);
~~~

The factory only chooses among already configured implementations. It does not need to know how to build SDKs or read secrets.

### 5.2. Factories Return Abstractions Instead of Concrete Classes

The return type should be the interface or abstraction the client needs:

~~~ts
interface ParserFactory {
  forContentType(contentType: string): DocumentParser;
}
~~~

Avoid returning a union of all concrete classes if the client does not need to distinguish them. If the client has to check instances with `instanceof` or read implementation-specific properties, the abstraction may be insufficient or the factory is returning the wrong level of generalization.

### 5.3. When a Factory Should Create a New Object

A factory may return a new instance per call if the object holds per-operation state or needs a short lifecycle. Not every dependency should be created fresh, however.

For example:

- Pure, stateless parsers can be shared.
- HTTP clients should usually be long-lived to reuse connection pools.
- A `UnitOfWork` or transaction must be scoped to a single operation.
- Request contexts must never be shared across requests.
- A file-processing object may need a fresh instance per file.

The factory must respect lifecycles defined by the composition root or resource manager.

## 6. Safely Selecting Implementations from Data

### 6.1. Use Explicit Criteria, Never Class Names from Input

Suppose an API accepts a payment method. Do not take an arbitrary string from the request and use reflection to instantiate a class with that name. That creates security risks and couples behavior to implementation names.

Use a controlled selection table:

~~~ts
type PaymentMethod = "card" | "bank-transfer";

class PaymentGatewaySelector implements PaymentGatewayFactory {
  constructor(
    private readonly gateways: ReadonlyMap<PaymentMethod, PaymentGateway>,
  ) {}

  forMethod(method: PaymentMethod): PaymentGateway {
    const gateway = this.gateways.get(method);

    if (!gateway) {
      throw new Error("Unsupported payment method");
    }

    return gateway;
  }
}
~~~

External input must be validated before being used as a selection key. Never allow requests to supply arbitrary class names, module paths, or constructors.

### 6.2. Distinguish Configuration-Based vs. Business-Based Selection

- **By deployment configuration:** choosing SQL vs. NoSQL, sandbox vs. production endpoints, or configured provider adapters. Usually decided at startup.
- **By runtime business data:** choosing payment method, export format, or shipping policy based on validated requests. May require a factory in application flow.
- **By capability:** returning an implementation only when a feature is enabled and properly configured.
- **By tenant:** selecting tenant configuration after the tenant has been authenticated and access permissions verified.

Do not turn a factory into an authorization layer. It can accept a validated choice or capability request per contract, while usage permissions are enforced by the appropriate security layer or application policy.

### 6.3. Handling Missing Implementations

When no matching implementation exists, distinguish between:

- Invalid input: reject the request at the API boundary.
- Capability not installed or disabled: return an unavailable outcome per contract.
- Missing required configuration: fail fast at startup.
- Configured provider temporarily unavailable: return a classified runtime error rather than treating it as unsupported.
- Missing binding in factory registry due to deployment error: report a clear configuration error.

Do not silently fall back to a default implementation if doing so alters business meaning, such as routing a payment method through a different gateway the user never agreed to.

## 7. Managing Errors and Lifecycles of Factory-Created Objects

### 7.1. Factories Should Have Explicit Error Contracts

A factory may fail when:

- The requested product type is unsupported.
- Configuration is incomplete.
- No adapter is registered.
- A library or resource cannot be initialized.
- Credentials or certificates are invalid.

Decide which errors are configuration errors that must halt startup and which are selection errors occurring during requests. Error messages should name the relevant capability or configuration key without leaking secrets.

### 7.2. Do Not Hide Initialization Failures

Do not catch an exception and return a no-op implementation unless no-op behavior is allowed by the contract. For instance, returning a `NoopPaymentGateway` when an SDK fails to initialize could cause checkout to report success without charging.

If a capability is truly optional, model the disabled state explicitly. If a capability is required, the factory must fail when the adapter cannot be constructed.

### 7.3. Resource Lifecycle Management

Objects created by a factory may own resources such as connections, threads, file handles, or HTTP clients. Define:

- Who is responsible for closing or disposing them?
- Are instances shared or created per request?
- Is there a shared connection pool or cache?
- If initialization fails partway through, how are already-opened resources released?
- When the application shuts down, who closes created resources?

If a container already manages a singleton's lifecycle, the factory should return that managed instance instead of creating a new copy on every call.

### 7.4. Do Not Turn a Factory into a Service Locator

A factory that accepts a global container and resolves arbitrary services by string hides the dependency graph. Inject only the specific implementations or registries the factory needs.

A factory should have a narrow scope of responsibility, such as `PaymentGatewayFactory` selecting payment gateways only. It should not become a `GeneralServiceFactory` capable of constructing every object in the system.

## 8. Testing Factories and Clients

### 8.1. Unit Testing Selection Decisions

Verify that each criterion selects the right implementation and unsupported cases are handled cleanly:

~~~ts
const cardGateway: PaymentGateway = {
  async charge() {
    return { kind: "Authorized", transactionId: "card-1" };
  },
};

const bankGateway: PaymentGateway = {
  async charge() {
    return { kind: "Authorized", transactionId: "bank-1" };
  },
};

const factory = new PaymentGatewaySelector(
  new Map([
    ["card", cardGateway],
    ["bank-transfer", bankGateway],
  ]),
);

if (factory.forMethod("card") !== cardGateway) {
  throw new Error("Card gateway was not selected");
}

if (factory.forMethod("bank-transfer") !== bankGateway) {
  throw new Error("Bank gateway was not selected");
}
~~~

Add tests for nonexistent selections, missing configuration, and disabled capabilities.

### 8.2. Testing Clients Independently of Implementations

Clients can be tested using a fake factory:

~~~ts
class Checkout {
  constructor(
    private readonly gateways: PaymentGatewayFactory,
  ) {}

  async execute(input: {
    orderId: string;
    method: PaymentMethod;
  }): Promise<PaymentResult> {
    const gateway = this.gateways.forMethod(input.method);

    return gateway.charge({
      orderId: input.orderId,
      amountMinorUnits: 12500,
      currency: "USD",
      idempotencyKey: "checkout:" + input.orderId,
    });
  }
}

const fakePaymentGateway: PaymentGateway = {
  async charge(input) {
    return {
      kind: "Authorized",
      transactionId: input.orderId + "-transaction",
    };
  },
};

const selected: PaymentMethod[] = [];

const fakeFactory: PaymentGatewayFactory = {
  forMethod(method) {
    selected.push(method);
    return fakePaymentGateway;
  },
};

const checkout = new Checkout(fakeFactory);

await checkout.execute({
  orderId: "order-42",
  method: "card",
});

if (selected[0] !== "card") {
  throw new Error("Checkout selected the wrong payment method");
}
~~~

The test verifies that the client requests the right capability per contract. It does not need to spin up an SDK or network.

### 8.3. Contract Tests for Products

If multiple implementations satisfy the same interface, run shared contract tests against every implementation:

- Same rules for success outcomes.
- Same distinction between business errors and infrastructure errors.
- Same idempotency or retry rules if required by contract.
- Same semantics around timeouts and returned data.

A factory picking the right implementation is not enough to guarantee implementations are interchangeable. They must genuinely obey the same contract.

### 8.4. Composition Root Integration Tests

Test wiring at the application level to verify:

- Required bindings are registered.
- Factories receive the configured implementations.
- Misconfiguration causes startup to fail fast.
- Disabled capabilities are neither registered nor exposed.
- Instance scopes and lifecycles match expectations.
- There are no unintended fallback defaults.

## 9. Common Design Mistakes

### 9.1. Creating a Factory for Every Constructor

A factory that merely calls `new` on a simple class without any creation decision or useful boundary adds class count without reducing coupling. Call the constructor directly when creation is simple and stable.

### 9.2. Factory Knowing Too Much Business Logic

If a factory calculates prices, checks permissions, changes order state, and calls providers, it has absorbed the responsibilities of a use case. Let policies or application services decide requirements; the factory only selects and constructs products.

### 9.3. Returning Concrete Implementations

If a factory returns `StripePaymentGateway` and the client calls methods specific to that class, the client remains coupled to the provider. Return `PaymentGateway` if that is the contract the client needs.

### 9.4. Falling Back to a Default When No Implementation Is Found

Silent fallbacks can violate business rules or security policies. Fall back only when the contract explicitly defines fallback behavior and users/business owners accept it.

### 9.5. Using Reflection or Arbitrary Input to Instantiate Classes

Instantiating classes by name from requests or unchecked configuration widens the attack surface and makes deployments unpredictable. Use allowlisted registries and validate inputs.

### 9.6. Conflating Factory with a DI Container

A container manages application-level dependency wiring. A factory usually represents a meaningful creation/selection decision within a specific scope. Do not build a generic factory merely to wrap the container, forcing all clients to depend on global resolution mechanics.

### 9.7. Returning New Instances When a Shared Resource Is Needed

Creating a new HTTP client or connection pool on every request can exhaust resources. Define lifecycles and let the container or resource manager manage shared instances when appropriate.

## 10. Refactoring Creation and Selection Decisions

When clients instantiate implementations directly or duplicate selection branches, follow these steps:

1. **Find instantiation sites:** Locate concrete constructors, factory functions, service locators, and selection branches.
2. **Identify clients and needs:** Document which capabilities clients require and expected outcomes.
3. **Define the abstraction:** Create an interface or port describing the behavior clients need.
4. **Choose factory scope:** Startup wiring, application factory, or infrastructure factory depending on timing and selection data.
5. **Separate policies:** Move business decisions out of creation code if they warrant dedicated policies.
6. **Register valid implementations:** Use configuration or controlled registries; never take arbitrary class names from input.
7. **Return the abstraction:** Clients must not receive or inspect concrete implementations.
8. **Specify errors and lifecycles:** Define unsupported, misconfiguration, runtime failure, and disposal behavior.
9. **Write tests:** Test selection, error cases, clients, product contracts, and wiring.
10. **Remove duplicate creation logic:** Switch clients to the factory and delete old instantiation branches once behavior is verified.

There is no need to convert every `new` statement into a factory. Only introduce a boundary when it centralizes a changeable decision or keeps multiple clients independent of concrete implementations.

## 11. Factory Review Checklist

- [ ] Does the factory resolve a genuine creation or selection decision?
- [ ] Do clients depend only on the abstraction they need?
- [ ] Does the factory return an interface rather than exposing concrete implementations?
- [ ] Are selection criteria clear, valid, and testable?
- [ ] Are external inputs validated before being used to select implementations?
- [ ] Are unsupported, disabled, and misconfigured cases distinguished?
- [ ] Does the factory avoid containing business rules or authorization checks?
- [ ] Do the composition root and DI manage underlying dependencies appropriately?
- [ ] Are instance and resource lifecycles clearly defined?
- [ ] Are there no silent fallbacks that alter business meaning?
- [ ] Are there unit tests for selection, contract tests for products, and integration tests for wiring?
- [ ] Is the factory small and cohesive rather than a service locator or generic factory?

**Conclusion:** A Factory isolates object creation and selection decisions from clients. Define abstractions around usage needs, place creation/selection logic at the right boundary, use Simple Factory, Factory Method, Abstract Factory, or a registry where appropriate, and let the composition root manage wiring and lifecycles. A factory must return a stable contract, explicitly handle unsupported or misconfigured cases, and be tested independently. When applied in the right measure, clients no longer need to know which implementation was created or why it was chosen, so initialization changes are less likely to ripple into business logic.
