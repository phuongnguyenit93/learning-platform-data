# Constructor, Method, and Parameter Dependency Injection

Dependency Injection (DI) is a way of supplying dependencies to a component from the outside instead of letting the component look up or create every object it needs on its own. How dependencies are supplied affects contract clarity, testability, object lifecycle, and state safety.

Three common forms are injection via constructor, injection via setter or configuration method, and passing dependencies via operation parameters. Each form fits a different kind of need. Choosing the right form expresses required dependencies, optional dependencies, and data needed only for a single execution; choosing poorly can produce incomplete objects, allow dependencies to change unexpectedly, or make method signatures awkward to use.

In loosely coupled design, DI is typically paired with abstractions so that business policies depend on stable contracts. DI determines **how an implementation is supplied**; Dependency Inversion determines **which abstractions modules should depend on**. Merely passing a concrete class from outside is not enough to invert dependency direction.

After this lesson, learners will be able to explain and implement DI via constructor, method, and parameter; distinguish required dependencies from optional or per-operation ones; choose the appropriate injection form; and test components without initializing real infrastructure.

## 1. Why inject dependencies?

Suppose an order creation use case needs to save an order and send a notification. If the service creates concrete implementation classes itself:

```java
class PlaceOrderService {
    private final SqlOrderRepository orders = new SqlOrderRepository();
    private final SmtpEmailSender emailSender = new SmtpEmailSender();

    void place(Order order) {
        orders.save(order);
        emailSender.sendOrderConfirmation(order);
    }
}
```

`PlaceOrderService` decides on its own to use a SQL repository and SMTP. To test ordering rules, a developer must initialize or replace those dependencies by modifying the service. If the database or email service changes, the service's source code may also have to change.

The contracts can be separated and implementations supplied from the outside:

```java
interface OrderRepository {
    void save(Order order);
}

interface OrderNotifier {
    void sendConfirmation(Order order);
}

class PlaceOrderService {
    private final OrderRepository orders;
    private final OrderNotifier notifier;

    PlaceOrderService(OrderRepository orders, OrderNotifier notifier) {
        this.orders = orders;
        this.notifier = notifier;
    }

    void place(Order order) {
        orders.save(order);
        notifier.sendConfirmation(order);
    }
}
```

The service only knows the contracts it needs. The composition root or DI container selects `SqlOrderRepository`, `SmtpOrderNotifier`, or another implementation and provides them when constructing the service. In tests, fakes or mocks can be passed in without a real database or SMTP server.

## 2. Constructor Injection

Constructor injection supplies dependencies through constructor parameters. This is usually the default choice for required dependencies—those without which the component cannot fulfill its responsibility properly.

```java
interface PaymentPort {
    PaymentResult charge(PaymentRequest request);
}

class CheckoutService {
    private final PaymentPort payments;

    CheckoutService(PaymentPort payments) {
        this.payments = payments;
    }

    PaymentResult checkout(PaymentRequest request) {
        return payments.charge(request);
    }
}
```

`CheckoutService` cannot be validly constructed without a `PaymentPort`. The `final` field prevents the dependency from being changed after the object is created. Once the constructor finishes, the object already has all required dependencies to operate.

### 2.1. Advantages

- **Makes dependencies explicit:** a reader looking at the constructor knows what the object needs.
- **Guarantees a valid initial state:** there is no window in which the object exists while missing a required dependency.
- **Supports immutability:** dependencies can be stored in `final` fields and cannot be replaced arbitrarily.
- **Easy to test:** tests can pass fakes or mocks directly.
- **Surfaces excessive dependencies:** a constructor with too many parameters signals that the class may be taking on multiple responsibilities or needs to group a meaningful set of dependencies.

### 2.2. When is it appropriate?

Use constructor injection for repositories, gateways, clocks, policies, or ports that every main operation of the object needs. If a dependency is missing, object creation should fail early with a clear error rather than letting an error surface later when a method is called.

### 2.3. Limitations to watch for

If a class has very many required dependencies, its constructor will become long. Do not solve this by moving everything to setters just to shorten the constructor. Revisit the class's responsibilities, split use cases, or group dependencies that genuinely form a meaningful abstraction.

Constructor injection also does not create loose coupling on its own if the parameter is a concrete implementation class. For example, `CheckoutService(SqlPaymentClient client)` still ties the service to `SqlPaymentClient` even though the object is passed from outside. The contract should be `PaymentPort` if that is the right abstraction for the business domain.

## 3. Setter/Method Injection

Method injection provides dependencies after the object has been created, via a setter or configuration method. A common form is setter injection:

```java
interface AuditLogger {
    void record(String action, String actorId);
}

class ReportService {
    private AuditLogger auditLogger;

    public void setAuditLogger(AuditLogger auditLogger) {
        this.auditLogger = auditLogger;
    }

    void exportReport(String actorId) {
        // Export report...
        if (auditLogger != null) {
            auditLogger.record("REPORT_EXPORTED", actorId);
        }
    }
}
```

Here, `AuditLogger` is an optional dependency: reports can still be exported when no audit logger is configured. If auditing is a mandatory business or compliance requirement, this design is inappropriate because the service could operate in a state missing auditing.

### 3.1. Advantages

- Allows configuring dependencies after object creation.
- Fits optional dependencies or configuration that can change within a well-defined lifecycle.
- Can be useful when an existing framework or API requires objects to be instantiated first and configured afterward.

### 3.2. Risks

- **Incomplete objects:** between when the constructor finishes and the setter is called, the object may be missing dependencies.
- **Post-initialization mutation:** a dependency may be replaced while the object is in use, causing unpredictable behavior.
- **Repeated null checks:** every operation must handle the case where the dependency has not been set.
- **Hard-to-test initialization order:** tests may forget to call the setter and accidentally verify a state that does not represent production.

If using setter injection, determine clearly whether the dependency is truly optional. For a required dependency that must be set after creation, consider a factory or builder that only returns the object after full configuration.

### 3.3. Methods configuring multiple dependencies

A configuration method can accept a group of related settings:

```java
record ReportOptions(boolean includeDetails, String locale) {}

class ReportFormatter {
    private ReportOptions options;

    void configure(ReportOptions options) {
        this.options = options;
    }
}
```

`ReportOptions` here is configuration data, not necessarily a service dependency. Distinguishing configuration data from behavioral dependencies makes signatures clearer. If configuration is required, ensure `configure` is called before the formatter is used or move configuration into constructor parameters.

## 4. Parameter Injection

Parameter injection provides the needed object directly at the method call site. A dependency needed only for a specific operation can be passed via a parameter instead of stored as an object field.

For example, a report generation service only needs `Clock` to determine the timestamp for a single report generation:

```java
import java.time.Clock;
import java.time.Instant;

class ReportService {
    Report create(ReportRequest request, Clock clock) {
        Instant generatedAt = Instant.now(clock);
        // Create report with the provided timestamp.
        return new Report(request.id(), generatedAt);
    }
}
```

In this example, `Clock` is passed into the operation. Tests can provide `Clock.fixed(...)` for reproducible time results. If `Clock` is needed by every operation of `ReportService`, constructor injection may express that better. If only one operation needs it, parameter injection avoids storing a field unused by other methods.

### 4.1. Using it for per-execution data and context

Method parameters are especially suitable for data that varies per call:

- `RequestContext` containing the request ID, verified actor, or tenant.
- `CancellationToken` or deadline for a task.
- `Locale` or format needed for a single data export.
- `Clock` or an alternative time source for testing.
- A policy selected per operation if that choice truly belongs to the caller.

```java
record RequestContext(String requestId, String actorId, String tenantId) {}

class OrderApplicationService {
    OrderResult place(
        RequestContext context,
        PlaceOrderCommand command
    ) {
        // Use the context of the current call.
        return createOrder(context.tenantId(), command);
    }

    private OrderResult createOrder(
        String tenantId,
        PlaceOrderCommand command
    ) {
        // Process order...
        return new OrderResult("created");
    }
}
```

Passing context explicitly avoids storing `currentUser`, `currentTenant`, or `currentRequest` in a mutable singleton. However, the context must be authenticated at a trust boundary; passing a `tenantId` does not by itself prove the caller is authorized to access that tenant.

### 4.2. Do not turn parameters into a service locator

Avoid passing a general container such as `ApplicationContext`, `ServiceProvider`, or `Map<String, Object>` into every method and letting the method look up dependencies itself:

```java
void checkout(ServiceProvider services) {
    PaymentPort payments = services.get(PaymentPort.class);
    OrderRepository orders = services.get(OrderRepository.class);
    // ...
}
```

This hides real dependencies from the signature and makes the method depend on a generic lookup mechanism. Consumers do not know upfront what the operation needs; missing-dependency errors only appear at runtime. Pass the exact dependencies or use constructor injection for object-lifecycle dependencies.

## 5. Comparing the three forms

| Form | When supplied | Best suited for | Main risk |
|---|---|---|---|
| Constructor injection | At object creation | Dependencies required throughout the object's lifecycle | Long constructor if the class has too many responsibilities |
| Setter/method injection | After object creation, via a configuration method | Optional dependencies or configuration under a controlled lifecycle | Object may be in an incomplete state or have its dependency swapped |
| Parameter injection | On each method call | Dependencies/context needed only for a single operation | Method signatures can grow long if too many parameters are passed |

No single form fits all cases. Choose based on the dependency's lifecycle and whether it is required, not merely on syntactic preference or the framework in use.

## 6. Combining forms in the same application

A class can use constructor injection for core dependencies and parameter injection for per-call data:

```java
interface InvoiceRepository {
    void save(Invoice invoice);
}

interface TaxPolicy {
    Money calculateTax(InvoiceDraft draft, TaxRegion region);
}

class InvoiceService {
    private final InvoiceRepository invoices;
    private final TaxPolicy taxPolicy;

    InvoiceService(InvoiceRepository invoices, TaxPolicy taxPolicy) {
        this.invoices = invoices;
        this.taxPolicy = taxPolicy;
    }

    Invoice issue(InvoiceDraft draft, TaxRegion region) {
        Money tax = taxPolicy.calculateTax(draft, region);
        Invoice invoice = Invoice.from(draft, tax);
        invoices.save(invoice);
        return invoice;
    }
}
```

`InvoiceRepository` and `TaxPolicy` are required dependencies of the service, so they are supplied via the constructor. `TaxRegion` varies per specific invoice, so it is passed as a method parameter. There is no need to keep `TaxRegion` in a service field because it is not fixed state of the service.

If a dependency is only needed in a rare execution branch, it can be passed into a specialized method or that branch can be extracted into a separate component. Avoid creating a service with many optional setters just to support unrelated feature branches.

## 7. Dependency lifecycle and usage scope

The injection form should match the lifecycles of both the dependency and the receiving object.

- **Singleton:** usually created once and shared. Dependencies stored in fields should be concurrency-safe; do not store request-specific data in mutable fields.
- **Request-scoped:** exists only within one request. Do not let a singleton directly hold a request-scoped instance after the request ends; use a framework provider/proxy or pass data as parameters.
- **Session-scoped:** lives across multiple requests in the same session. Needs expiration policies and concurrent update handling.
- **Transient/prototype:** created fresh on demand. Clarify who is responsible for releasing resources if the object opens files, sockets, or closeable resources.

Constructor injection ties the dependency to the receiving object's lifecycle. Parameter injection may fit better when the dependency is only valid or needed within a single operation. Setter injection requires clear rules on when configuration happens and when changes are allowed.

## 8. Injecting dependencies via framework and composition root

In applications using a DI container, the framework usually creates and wires implementations based on configuration or annotations. An illustrative example with constructor injection:

```java
@Service
class CheckoutService {
    private final PaymentPort payments;

    CheckoutService(PaymentPort payments) {
        this.payments = payments;
    }
}

@Component
class VendorPaymentAdapter implements PaymentPort {
    // Implementation calling the vendor's SDK.
}
```

The container finds the matching implementation of `PaymentPort` and provides it to `CheckoutService`. If there are multiple implementations, selection must be configured explicitly via qualifiers, profiles, or the composition root. Business logic should not query the container itself.

For smaller applications, dependencies can be wired manually at the composition root:

```java
PaymentPort paymentPort = new VendorPaymentAdapter(vendorClient);
CheckoutService checkout = new CheckoutService(paymentPort);
```

The assembly point knows concrete classes; business logic knows only abstractions. This is the right place for environment configuration and implementation selection.

## 9. Handling optional dependencies

Before using setter injection, verify whether the dependency is genuinely optional.

- If the business operation remains correct when the dependency is absent, a setter or an abstraction with a suitable default implementation may work.
- If the dependency is required to guarantee auditing, authorization, transactions, or correctness, use constructor injection and fail fast if it cannot be supplied.
- If only one method needs the dependency, pass it as a parameter or extract that method into a separate collaborator.

Do not use `null` to represent optionality if it forces every caller to guess behavior. You can use a no-op implementation when the semantics are appropriate and documented, or represent optionality explicitly in the API.

## 10. Avoiding circular dependencies and oversized constructors

If `OrderService` needs `CustomerService` and `CustomerService` also needs `OrderService`, the two objects have a circular dependency. A DI container may fail bean creation or require complex configuration. This is usually a sign that responsibility boundaries are unclear.

Consider:

1. Extracting shared rules into a domain service or policy with a clear responsibility.
2. Using events or callbacks when one side only needs to notify outcomes rather than call back directly.
3. Moving an orchestration use case into a third application service if it genuinely coordinates two capabilities.
4. Reviewing abstractions so each module depends only on the part of the contract it needs.

A constructor with too many dependencies is also a signal to review cohesion. Do not create a `ServiceDependencies` bag containing every service in the application just to reduce the parameter count; that only hides dependencies instead of resolving them.

## 11. Testing the forms of dependency injection

DI makes it possible to swap implementations to test each component at its boundaries.

### 11.1. Testing constructor injection

Instantiate the service with a fake dependency and verify behavior:

```java
class FakePaymentPort implements PaymentPort {
    private PaymentRequest received;

    @Override
    public PaymentResult charge(PaymentRequest request) {
        received = request;
        return PaymentResult.approved("test-payment");
    }

    PaymentRequest receivedRequest() {
        return received;
    }
}
```

Tests can create `CheckoutService` with the fake and verify that the right request was sent. No vendor client needs to be initialized.

### 11.2. Testing setter injection

Test both configured and unconfigured cases if the dependency is truly optional. If a missing required dependency causes an operation to silently skip work, tests should catch that and the design should be revisited.

### 11.3. Testing parameter injection

Pass `Clock.fixed(...)`, a fake context, or a stub policy into the method so results are reproducible. Verify that data from one call is not retained and does not affect subsequent calls.

### 11.4. Testing wiring and adapters

Unit tests with fakes do not verify that the container has configured the right implementation. Some wiring or integration tests are needed to confirm:

- The container supplies the right implementation per profile/qualifier.
- Adapters map requests, responses, and errors according to the contract.
- Dependency scopes and lifecycles match the receiving object.
- There are no circular dependencies or missing required dependencies.

## 12. Common mistakes

| Mistake | Consequence | How to address |
|---|---|---|
| Using setters for required dependencies | Object can be called before being configured | Use constructor injection |
| Passing concrete classes through the constructor | Consumer still depends on implementation | Depend on an appropriate abstraction |
| Passing the entire container into a method | Dependencies are hidden and resolved at runtime | Pass exact parameters or inject via constructor |
| Using parameter injection for dependencies needed by all operations | Repetitive signatures and callers must pass them constantly | Use constructor injection |
| Holding request data in a singleton | Data leaks across concurrent requests | Pass context as parameters or use the right scope |
| Creating many setters to avoid a long constructor | Initialization state is hard to control | Revisit class responsibilities and cohesion |
| Using DI to mask circular dependencies | Wiring becomes complex and hard to understand | Split responsibilities or change collaboration contracts |

## 13. Process for choosing an injection form

When a component needs a dependency, ask in order:

1. **Is the dependency required for the object to operate validly?** If yes, prefer constructor injection.
2. **Is the dependency optional and does the object remain correct when it is missing?** If yes, setter/method injection may fit; document behavior when absent clearly.
3. **Is the dependency needed only for one operation or does it vary per call?** If yes, pass it as a method parameter.
4. **Does the dependency have a shorter lifecycle than the receiving object?** If yes, avoid holding it directly in a long-lived field; use a provider/proxy or pass it explicitly.
5. **Does the consumer depend on a concrete class?** If yes, define an abstraction based on consumer needs and place the implementation on the adapter side.
6. **Can it be tested independently?** If not, revisit boundaries, initialization, and hidden dependencies.

## 14. Self-assessment checklist

- Are required dependencies supplied through the constructor?
- Are setters used only for genuinely optional dependencies or lifecycle-driven configuration?
- Are dependencies needed only for a single execution passed as parameters?
- Do method signatures clearly show the data/context an operation needs?
- Do business components depend on abstractions rather than concrete implementation classes?
- Have you avoided passing the DI container or service locator into business logic?
- Are dependency lifecycles compatible with the receiving object's lifecycle?
- Can tests substitute implementations with fakes without real infrastructure?
- Do wiring tests verify implementation configuration, scopes, and qualifiers?

## Conclusion

Constructor injection fits required dependencies and helps create objects in a valid state. Setter or method injection fits optional dependencies or post-creation configuration, but requires controlling incomplete states and dependency replacement. Parameter injection fits data, context, or collaborators needed only for a single call. Choosing the injection form according to requirement and lifecycle, pairing abstractions per Dependency Inversion, and assembling implementations via Dependency Injection keeps collaboration contracts clear, easy to test, and less dependent on implementation details.
