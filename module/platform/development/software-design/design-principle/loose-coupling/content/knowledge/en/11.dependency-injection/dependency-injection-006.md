# Designing Required and Optional Dependencies Explicitly

A component often needs multiple collaborators to complete its work: a repository to persist data, a gateway to call a payment service, a logger to record activity, a metrics client for measurement, or a plugin providing extra capability. Not every collaborator carries the same level of criticality. Some dependencies are indispensable for business logic to execute correctly; others only support operations or a feature enabled by configuration.

Without clearly distinguishing these two kinds, an application may start up with missing configuration and only fail when a user performs an important operation. Conversely, if every optional capability is treated as required, the system becomes hard to configure, hard to test, and hard to run in minimal environments.

Designing required and optional dependencies explicitly expresses a component's operating preconditions directly at its contract and wiring point. This lesson focuses on classifying, declaring, initializing, handling missing dependencies, and testing the corresponding cases in loosely coupled design, Dependency Inversion, and dependency injection.

## 1. Distinguishing required and optional dependencies

### 1.1. Required dependencies

A dependency is **required** when a component cannot fulfill its responsibility properly without it.

For example, in an order placement use case:

- `OrderRepository` to save and read orders.
- `Inventory` to reserve stock and protect inventory rules.
- `PaymentGateway` if the ordering workflow requires online payment before confirmation.

If any of these collaborators is missing, the use case cannot complete its business task properly. Therefore, these dependencies should be declared explicitly in the constructor or factory and must be supplied when creating the component.

~~~ts
type Order = {
  id: string;
  customerId: string;
  status: "Pending" | "Confirmed";
  totalMinorUnits: number;
  currency: string;
  reservationId?: string;
};

type PlaceOrderInput = {
  orderId: string;
  customerId: string;
  sku: string;
  quantity: number;
  totalMinorUnits: number;
  currency: string;
};

interface OrderRepository {
  findById(orderId: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
  confirm(orderId: string, transactionId: string): Promise<void>;
}

interface Inventory {
  reserve(input: {
    orderId: string;
    sku: string;
    quantity: number;
  }): Promise<{ reservationId: string }>;
}

class PlaceOrder {
  constructor(
    private readonly orders: OrderRepository,
    private readonly inventory: Inventory,
  ) {}

  async execute(input: PlaceOrderInput): Promise<void> {
    const reservation = await this.inventory.reserve({
      orderId: input.orderId,
      sku: input.sku,
      quantity: input.quantity,
    });

    await this.orders.save({
      id: input.orderId,
      customerId: input.customerId,
      status: "Pending",
      totalMinorUnits: input.totalMinorUnits,
      currency: input.currency,
      reservationId: reservation.reservationId,
    });
  }
}
~~~

When creating `PlaceOrder`, the wiring site must provide both dependencies. If an adapter is missing, the error should appear at startup or during object graph construction rather than waiting until a user places an order.

### 1.2. Optional dependencies

A dependency is **optional** when the component can still perform its primary responsibility correctly if that dependency is not provided, or when the corresponding capability is intentionally toggled on or off.

Examples:

- A `Logger` adding operational information without determining business outcomes.
- A metrics client recording performance measurements.
- A secondary notification channel such as SMS that can be enabled separately.
- A PDF report export plugin that may not be installed in a CSV-only deployment.
- A product recommendation engine that may be disabled in a testing environment.

It is crucial to determine **which behavior is allowed to be absent**. If notifications are a mandatory commitment to customers, `NotificationGateway` cannot be treated as optional just because it is an external service. If an SMS channel is an add-on feature, the SMS channel itself can be optional while the primary notification flow remains required.

### 1.3. Classify by responsibility, not by technology

A database is usually infrastructure, yet the repository storing order data can be a required dependency. An external service may be optional in one environment, yet required when the feature using it is enabled.

| Question | Required indicator | Optional indicator |
|---|---|---|
| Without the dependency, can the main business flow complete accurately? | No | Yes |
| Can it be replaced with do-nothing behavior while upholding commitments? | No | Yes, if that behavior is allowed to be skipped |
| Is the capability enabled per configuration or deployment package? | Usually no | Usually yes |
| When missing, what should the application do? | Halt initialization or report a clear error | Use an alternative, disable the capability, or skip intentionally |
| Can errors be ignored without affecting data or user commitments? | No | Only if the contract permits |

Do not classify a dependency as optional just because it occasionally fails or is hard to reach. Runtime availability and design-time necessity are two different concerns.

## 2. Declaring required dependencies explicitly

### 2.1. Constructor injection for required collaborators

Constructor injection exposes every required collaborator right at object creation. A valid instance is only created once required dependencies are present.

~~~ts
interface PaymentGateway {
  authorize(input: {
    orderId: string;
    amountMinorUnits: number;
    currency: string;
  }): Promise<PaymentResult>;
}

type PaymentResult =
  | { kind: "Authorized"; transactionId: string }
  | { kind: "Declined"; reason: string };

class ConfirmPaidOrder {
  constructor(
    private readonly orders: OrderRepository,
    private readonly payment: PaymentGateway,
  ) {}

  async execute(orderId: string): Promise<void> {
    const order = await this.orders.findById(orderId);

    if (!order) {
      throw new Error("Order not found");
    }

    const result = await this.payment.authorize({
      orderId: order.id,
      amountMinorUnits: order.totalMinorUnits,
      currency: order.currency,
    });

    if (result.kind !== "Authorized") {
      throw new Error("Payment was not authorized");
    }

    await this.orders.confirm(orderId, result.transactionId);
  }
}
~~~

Interface types express the contracts the use case needs. The constructor has no default values for these dependencies, so the assembly point must supply them.

### 2.2. Validating configuration at the composition root

The dependency injection container or composition root should validate configuration and bindings before accepting requests. For example:

~~~ts
function createApplication(config: AppConfig) {
  const database = createDatabase(config.database);

  const orders = new SqlOrderRepository(database);
  const inventory = new SqlInventoryAdapter(database);

  if (!config.payment.enabled) {
    throw new Error(
      "Payment is required by this application configuration",
    );
  }

  const payment = new HttpPaymentGateway(
    createPaymentHttpClient(config.payment),
  );

  const placeOrder = new PlaceOrder(orders, inventory);
  const confirmPaidOrder = new ConfirmPaidOrder(orders, payment);

  return {
    placeOrder,
    confirmPaidOrder,
  };
}
~~~

This example assumes the application configuration requires payment. If the application has a non-payment mode, model that mode as its own business flow or a port with appropriate semantics, instead of passing `null` for `PaymentGateway` and hoping every client handles it.

### 2.3. Fail fast when required dependencies are missing

Fail fast means detecting invalid configuration or object graphs as early as possible.

Cases that should be caught at startup:

- A required port has no implementation.
- A required connection string or endpoint is missing.
- An adapter fails to initialize due to bad configuration.
- A required feature is enabled while credentials do not exist.
- Two bindings conflict or have incompatible scopes.

Error messages should clearly indicate which dependency or configuration is missing, without printing passwords, tokens, or secrets. Stopping early prevents a state where the application starts successfully yet cannot serve core business flows.

### 2.4. Avoid instantiating dependencies inside business components

A design that reduces replaceability is letting the use case create implementations itself:

~~~ts
class PlaceOrder {
  private readonly orders = new SqlOrderRepository(
    createDatabaseClient(),
  );
}
~~~

This class both executes business logic and decides storage technology and connection lifecycle. It is hard to test in isolation and hard to swap implementations.

Accept abstractions through the constructor; let the composition root instantiate concrete adapters. That clarifies both necessity and wiring responsibility.

## 3. Designing optional dependencies intentionally

There is no single representation for every optional dependency. Choose based on the meaning of absence and the behavior the system must exhibit.

### 3.1. Use Null Object for capabilities that can be safely skipped

A Null Object is a valid implementation that performs no-op behavior, used when the contract allows skipping that capability.

`Logger` is a fitting example:

~~~ts
interface Logger {
  info(message: string, fields?: Record<string, unknown>): void;
  error(message: string, fields?: Record<string, unknown>): void;
}

class NoopLogger implements Logger {
  info(_message: string, _fields?: Record<string, unknown>): void {}

  error(_message: string, _fields?: Record<string, unknown>): void {}
}

const noopLogger = new NoopLogger();

class ImportCatalog {
  constructor(
    private readonly catalog: CatalogRepository,
    private readonly logger: Logger = noopLogger,
  ) {}

  async execute(fileName: string): Promise<void> {
    this.logger.info("Catalog import started", { fileName });

    const result = await this.catalog.importFile(fileName);

    this.logger.info("Catalog import completed", {
      imported: result.imported,
    });
  }
}
~~~

When no logger is passed, the use case still runs. No null checks are needed before each log call.

Null Object is only appropriate when doing nothing is a valid choice. Never use `NoopPaymentGateway`, `NoopOrderRepository`, or `NoopAuthorization` to hide a missing required business dependency. An empty implementation in those cases can cause the system to report success while failing to perform essential work.

### 3.2. Use Optional types or unions when presence affects the flow

If behavior changes depending on whether a capability is present, represent that choice explicitly.

For example, PDF report export may not be installed in every edition:

~~~ts
interface PdfExporter {
  export(report: Report): Promise<Uint8Array>;
}

type PdfExportCapability =
  | { kind: "available"; exporter: PdfExporter }
  | { kind: "unavailable"; reason: string };

class ReportService {
  constructor(
    private readonly pdf: PdfExportCapability,
  ) {}

  async exportPdf(report: Report): Promise<Uint8Array> {
    if (this.pdf.kind === "unavailable") {
      throw new Error(
        "PDF export is unavailable: " + this.pdf.reason,
      );
    }

    return this.pdf.exporter.export(report);
  }
}
~~~

Union types force clients to handle both cases. The absent-capability state is not masked by an `undefined` value that is hard to distinguish from misconfiguration.

If the application should not expose the PDF export operation when the capability is absent, the route or use case can be omitted from registration in the composition root. The decision should align with external contracts.

### 3.3. Use explicit configuration to enable or disable features

An optional feature usually has two parts:

- Configuration indicating whether the feature is enabled in this deployment.
- An adapter implementing the capability when enabled.

Example:

~~~ts
type SmsConfig =
  | { enabled: false }
  | {
      enabled: true;
      endpoint: string;
      credentialRef: string;
    };

function createSmsSender(config: SmsConfig): SmsSender | null {
  if (!config.enabled) {
    return null;
  }

  if (!config.endpoint || !config.credentialRef) {
    throw new Error(
      "SMS is enabled but its endpoint or credential reference is missing",
    );
  }

  return new HttpSmsSender(
    config.endpoint,
    resolveSecret(config.credentialRef),
  );
}
~~~

Here, disabling SMS is a valid configuration state. Enabling SMS while missing an endpoint or secret reference is invalid configuration and must be caught at startup.

If a client unconditionally attempts SMS while the feature is off, define the policy clearly: the client may skip sending SMS, use an alternative channel, or return an "unavailable" error. Do not let `null` propagate implicitly across many layers.

### 3.4. Use providers or factories when dependencies require deferred initialization

An optional dependency may be resource-intensive or needed only in certain cases. When so, you can inject a provider or factory instead of initializing immediately.

~~~ts
interface PdfExporterProvider {
  get(): PdfExporter | null;
}

class LazyPdfExporterProvider implements PdfExporterProvider {
  private instance: PdfExporter | null | undefined;

  constructor(
    private readonly config: PdfConfig,
    private readonly create: (config: PdfConfig) => PdfExporter,
  ) {}

  get(): PdfExporter | null {
    if (this.instance !== undefined) {
      return this.instance;
    }

    if (!this.config.enabled) {
      this.instance = null;
      return null;
    }

    this.instance = this.create(this.config);
    return this.instance;
  }
}
~~~

A factory fits when adapter creation has significant cost or needs to be deferred until use. However, configuration errors can surface late if only checked inside `get()`. If the feature is enabled and required for the environment, validate configuration at startup even if opening connections is deferred.

Do not use a provider solely to conceal a required dependency or sneak a service locator into the domain. Clients should still depend on a meaningful abstraction and call the provider only when optional behavior is genuinely needed.

## 4. Distinguishing initialization-time optionality from runtime failure

This is a critical distinction:

- **Optional by design:** the application can be validly configured without supplying that capability.
- **Unavailable at runtime:** the capability is configured and wired, yet the service is currently timing out, disconnected, or rejecting requests.

For example, `PaymentGateway` is required for the payment workflow. The provider being temporarily unreachable does not make `PaymentGateway` an optional dependency. The system must handle errors per the contract: bounded retries, recording pending state, querying outcomes, or failing the business flow.

Similarly, a logger may be optional at startup and default to `NoopLogger` if absent. But if a logger is configured and encounters an error, its error-logging policy is a separate operational concern.

| Situation | Classification | Appropriate response |
|---|---|---|
| PDF exporter not installed and PDF feature disabled | Valid optionality | Do not register capability or clearly report feature unavailable |
| PDF enabled but missing credentials | Invalid configuration | Fail fast at startup |
| `PaymentGateway` wired but provider times out | Runtime failure of required dependency | Retry/reconcile or handle business error per policy |
| Logger not configured | Optional dependency | Use `NullLogger` if contract permits |
| Database loses connection while saving order | Runtime failure of required dependency | Do not pretend save succeeded; return classified error |

Do not handle connection failures by skipping a required operation. Operating in a degraded mode must be defined at the business and configuration level, rather than inferred from an exception.

## 5. Designing contracts to express optionality

### 5.1. Do not use optional parameters for everything

A constructor with many optional parameters often makes an object's meaning hard to understand:

~~~ts
class OrderProcessor {
  constructor(
    private readonly orders: OrderRepository,
    private readonly inventory?: Inventory,
    private readonly payment?: PaymentGateway,
    private readonly notifications?: NotificationGateway,
    private readonly logger?: Logger,
    private readonly metrics?: Metrics,
  ) {}
}
~~~

When a parameter is absent, clients do not know which behavior is skipped. Null-check branches can spread everywhere. More importantly, `inventory` and `payment` might be mandatory business prerequisites yet declared optional.

Instead, separate required dependencies from optional capabilities:

~~~ts
type OrderProcessorOptions = {
  logger?: Logger;
  metrics?: Metrics;
  notifications?: NotificationGateway;
};

class OrderProcessor {
  constructor(
    private readonly orders: OrderRepository,
    private readonly inventory: Inventory,
    private readonly payment: PaymentGateway,
    options: OrderProcessorOptions = {},
  ) {
    this.logger = options.logger ?? noopLogger;
    this.metrics = options.metrics ?? noopMetrics;
    this.notifications = options.notifications;
  }

  private readonly logger: Logger;
  private readonly metrics: Metrics;
  private readonly notifications?: NotificationGateway;
}
~~~

Here, repository, inventory, and payment are required. Logger and metrics have default no-op implementations. `NotificationGateway` may be absent; wherever it is used, the policy when notifications are disabled must be clear.

### 5.2. Group options into a named object

When there are multiple optional settings, an options object avoids long, hard-to-read constructors. Each property should have a meaningful name, explicit type, and intentional default.

Do not use an untyped configuration bag like `Record<string, unknown>` for everything. Explicit types help the compiler and reviewers catch missing or wrong configuration.

### 5.3. Avoid ambiguous null or undefined values

If `null` carries multiple meanings, use a discriminated union:

~~~ts
type NotificationMode =
  | { kind: "disabled" }
  | { kind: "enabled"; gateway: NotificationGateway };
~~~

This type explicitly expresses whether the feature is disabled or enabled with a gateway. If `undefined` is used, establish a clear convention for whether `undefined` means disabled, unconfigured, or a wiring bug.

For required dependencies, avoid `Optional<T>` or nullable types just to appease the compiler. If its absence is an invalid state, represent it as a non-nullable type and validate at object creation.

## 6. Managing dependency lifetimes and scopes

### 6.1. Dependencies must have appropriate lifetimes

Dependency injection containers commonly support scopes such as:

- **Singleton:** one instance shared for the application lifetime.
- **Scoped:** one instance within the scope of a request, transaction, or unit of work.
- **Transient:** a new instance created each time resolved or needed.

Whether a dependency is required or optional does not dictate its scope. Scope should be based on state, resources, and concurrency needs.

Examples:

| Dependency | Common scope | Reason to consider |
|---|---|---|
| Connection pool | Singleton | Centralized management, connection reuse |
| Repository without per-request state | Singleton or scoped | Depends on how driver and transactions are managed |
| UnitOfWork/transaction | Scoped per use case or transaction | Operations must share the same transaction context |
| Request context | Scoped | Must not be mixed across requests |
| Pure, stateless mapper | Singleton or transient | No data varying per request |
| Client holding mutable internal cache | Based on cache design and concurrency needs | Must avoid unintended state sharing |

Do not inject a scoped dependency into a singleton and hold it beyond its lifetime. That can leak request context or transactions across requests.

### 6.2. Lazy initialization and optional resources

An optional adapter may not need to initialize until the feature is invoked. Lazy initialization saves resources, but must define:

- Is configuration validated at startup or on first access?
- If adapter creation fails, is initialization retried?
- Is single-instance creation guaranteed under concurrent requests?
- Who is responsible for disposing or closing resources?
- If the feature is toggled off while running, how is the current instance handled?

For required dependencies, opening connections can be deferred, yet you must still validate that the required adapter and configuration exist. Lazy connection must not turn a missing binding into a cryptic error at call time.

### 6.3. Do not let optional dependencies alter the lifecycle of core dependencies

An optional logger or metrics client should not prevent a required repository from initializing. If an observability adapter fails to initialize or a logger is missing, use a default implementation or an independent fallback mechanism.

Similarly, an uninstalled reporting plugin should not prevent the rest of the application from starting if that feature is genuinely absent from the deployment package.

## 7. Wiring dependencies at the composition root

### 7.1. Building the object graph from explicit configuration

The composition root decides which implementation is used and which capabilities are enabled:

~~~ts
function createApplication(config: AppConfig) {
  const database = createDatabaseClient(config.database);

  const orders = new SqlOrderRepository(database);
  const inventory = new SqlInventoryAdapter(database);

  const logger = config.observability.enabled
    ? createLogger(config.observability)
    : noopLogger;

  const metrics = config.observability.metricsEnabled
    ? createMetrics(config.observability)
    : noopMetrics;

  const notifications = config.notifications.enabled
    ? createNotificationGateway(config.notifications)
    : undefined;

  if (config.payment.enabled !== true) {
    throw new Error("Payment is required for the checkout application");
  }

  const payment = createPaymentGateway(config.payment);

  const orderProcessor = new OrderProcessor(
    orders,
    inventory,
    payment,
    { logger, metrics, notifications },
  );

  return { orderProcessor };
}
~~~

This example illustrates:

- Required business dependencies are created and supplied explicitly.
- Observability capabilities can be replaced with Null Objects.
- `NotificationGateway` is created only when the feature is enabled.
- Payment is validated because the checkout configuration requires it.

In a real system, configuration can be schema-validated before creating adapters. If notifications are enabled while missing credentials or endpoints, startup must report invalid configuration rather than silently falling back to `undefined`.

### 7.2. Using module registration for optional capabilities

A plugin-based application can register capabilities per deployment package:

~~~ts
interface Exporter {
  export(input: ExportInput): Promise<ExportResult>;
}

type ExporterRegistry = Map<string, Exporter>;

function registerOptionalExporters(
  registry: ExporterRegistry,
  config: ExporterConfig,
): void {
  if (config.csvEnabled) {
    registry.set("csv", new CsvExporter());
  }

  if (config.pdfEnabled) {
    registry.set("pdf", new PdfExporter(config.pdf));
  }
}
~~~

Clients needing to know which capabilities are available can query the registry via a narrow contract. Do not let every domain service access a global container to look up arbitrary services by name; that creates a service locator and hides dependencies.

### 7.3. Validate configuration once, do not scatter checks

Startup should verify configuration preconditions and construct a valid object graph. If every use case checks environment variables itself, the same rule can be duplicated and behavior can diverge across call sites.

A dedicated validation step can be used:

~~~ts
function validateAppConfig(config: AppConfig): void {
  if (config.checkout.enabled && !config.payment.enabled) {
    throw new Error(
      "Checkout cannot be enabled without a payment gateway",
    );
  }

  if (
    config.notifications.enabled &&
    (!config.notifications.endpoint || !config.notifications.credentialRef)
  ) {
    throw new Error(
      "Notifications are enabled but configuration is incomplete",
    );
  }
}
~~~

Messages should only mention missing keys or conditions, without exposing secret values.

## 8. Testing required and optional dependencies

### 8.1. Testing use cases with full required dependencies

Unit tests should provide fakes for every required dependency. Without fakes, the object should not be constructed in an invalid state.

~~~ts
const saved: Order[] = [];

const fakeOrders: OrderRepository = {
  async save(order) {
    saved.push(order);
  },
};

const fakeInventory: Inventory = {
  async reserve() {
    return { reservationId: "reservation-1" };
  },
};

const useCase = new PlaceOrder(
  fakeOrders,
  fakeInventory,
);

await useCase.execute({
  orderId: "order-1",
  sku: "BOOK-01",
  quantity: 1,
});

if (saved.length !== 1) {
  throw new Error("Expected one order to be saved");
}
~~~

This test needs no real database or network. It verifies the use case works through its defined contracts.

### 8.2. Testing when optional dependencies are absent

If `logger` uses a Null Object, verify core behavior still works when no logger is passed. If `notification` gateway can be absent, explicitly test the policy: skip, use an alternative channel, or return a feature-unavailable error.

Do not only test that the program does not crash. Verify business outcomes and user commitments remain valid in capability-absent mode.

### 8.3. Testing enable/disable configuration

Include cases such as:

| Configuration | Expected outcome |
|---|---|
| Optional capability disabled | Application starts; capability is unregistered or uses a Null Object |
| Capability enabled with valid configuration | Adapter is created and used |
| Capability enabled with missing configuration | Startup fails fast with a clear message |
| Required dependency has no binding | Application fails to build |
| Required dependency bound but service disconnects at runtime | Use case receives runtime error per contract |
| Feature not installed in deployment package | Other features continue working if independent of it |

### 8.4. Contract tests and integration tests

Fakes do not prove real adapters satisfy contracts. Add:

- Contract tests for required port implementations.
- Integration tests for repositories and transactions.
- Tests against sandboxes or HTTP test servers for external gateways.
- Configuration and dependency injection container tests to verify bindings.
- Scope tests to ensure request contexts or transactions are not shared improperly.

For a Null Object, verify it produces no side effects and still satisfies the contract within permitted bounds.

## 9. Common design mistakes

### 9.1. Declaring required dependencies as optional

Putting a question mark or allowing `null` on a core dependency only delays failures. Clients have to null-check everywhere and can accidentally skip important operations.

Make it required in the constructor and fail fast at the composition root.

### 9.2. Treating runtime errors as optional dependencies

A required `PaymentGateway` does not become optional when the provider times out. Never convert a timeout into a success result or skip saving data to continue the flow.

Classify runtime errors and handle them according to business rules: retry, reconcile, wait, or fail.

### 9.3. Using Null Object for unskippable behavior

`NoopRepository` or `NoopPayment` can cause the system to report success without saving or collecting payment. Null Object fits only when doing nothing is allowed by the contract.

### 9.4. Optional dependency without an absence policy

If `NotificationGateway` can be absent, specify whether notifications are skipped, sent via email, queued, or marked unavailable. Do not leave each caller making different decisions.

### 9.5. Using service locator instead of dependency injection

Fetching dependencies from a global container prevents the constructor from expressing full operating preconditions. Optional dependencies should also be passed via an explicit contract or options object.

### 9.6. Too many optional parameters and booleans

A constructor with many booleans such as `enablePdf`, `enableSms`, `useCache` can create hard-to-control state combinations. Group settings by capability and use discriminated unions when modes are mutually exclusive.

### 9.7. Lazy initialization without validating configuration

Deferring adapter creation can make sense, but if a feature is enabled with invalid configuration, errors should not be hidden until the first call if they can be caught at startup.

## 10. Process for refactoring existing dependencies

When encountering a constructor with many nullable or optional dependencies, follow these steps:

1. **List dependencies:** note which behavior each dependency serves and which clients use it.
2. **Classify by business logic:** determine whether lacking the dependency causes incorrect results or prevents fulfilling the main responsibility.
3. **Check configuration:** identify which capabilities are enabled per environment, deployment package, or feature flag.
4. **Make core dependencies required:** turn them into non-nullable parameters and required bindings.
5. **Design optional representations:** choose Null Object, capability union, options object, or provider based on semantics.
6. **Define the absence policy:** skip, fallback, omit feature exposure, or report unavailable.
7. **Validate at the composition root:** fail fast when a capability is enabled yet missing configuration or an adapter.
8. **Check scope and lifecycle:** ensure dependencies are created, shared, and closed in the proper lifecycle.
9. **Add tests:** test full dependencies, missing optional dependencies, invalid configurations, and runtime errors.
10. **Remove redundant null checks:** once the new contract guarantees required dependencies are always present.

Refactor one group of clients at a time to avoid changing many contracts simultaneously. If a public API allows skipping a feature, maintain compatibility or version it when needed.

## 11. Design review checklist

- [ ] Is each dependency classified according to business requirements?
- [ ] Are required dependencies declared non-nullable and injected explicitly?
- [ ] Does the application fail fast when required bindings or configurations are missing?
- [ ] Do optional dependencies have a clear rationale and absence policy?
- [ ] Is Null Object used only for behavior that can be safely skipped?
- [ ] Do configuration-enabled capabilities verify adapters, endpoints, and credentials completely?
- [ ] Are runtime failures distinguished from uninstalled or disabled capabilities?
- [ ] Are optional dependencies passed via constructor/options/provider rather than a service locator?
- [ ] Are dependency scopes and lifecycles compatible?
- [ ] Are there tests for full dependencies, missing optional ones, bad configuration, and runtime errors?
- [ ] Do adapters and ports maintain stable semantics when swapping implementations?
- [ ] Is no required business operation replaced with an empty implementation?

**Conclusion:** Required dependencies must be present for a component to perform its responsibility properly and must be injected explicitly and validated early. Optional dependencies should be absent only when the contract permits alternative behavior or a capability is intentionally disabled. Null Object, capability types, options objects, and providers are different ways to express this; choose according to semantics, validate configuration at the composition root, distinguish missing capabilities from runtime failures, and test both states. This keeps the dependency graph clear, reduces ambiguous branches, and limits ripple effects when configurations or implementations change.
