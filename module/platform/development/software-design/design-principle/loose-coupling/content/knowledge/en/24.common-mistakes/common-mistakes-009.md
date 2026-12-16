# Assuming Dependency Injection Automatically Guarantees Loose Coupling

Dependency Injection (DI) is a technique for supplying a component's dependencies from outside rather than letting the component instantiate or locate them itself. DI clarifies object construction, supports swapping implementations, and makes testing easier. However, **being injected does not mean being loosely coupled**. A class can still depend tightly on a concrete implementation, an API leaking infrastructure details, shared mutable state, or a fragile interaction sequence even when every dependency arrives through its constructor.

DI answers "who provides the objects a component needs?" Loosely coupled design must also answer "what does the component need to know about those objects?", "who owns the contract?", "which assumptions must hold true?", and "do implementation changes ripple to the consumer?" Simply turning `new ConcreteClass()` into `constructor(ConcreteClass dependency)` externalizes instantiation while leaving type and semantic coupling intact.

In loosely coupled component design, DI is a tool supporting Dependency Inversion, encapsulation, and boundary testing. This lesson distinguishes those concepts, identifies cases where DI creates an illusion of flexibility while still exposing implementations, and shows how to design stable contracts so implementation changes minimize ripple effects.

## 1. What Does DI Do and Not Do?

A class has a dependency when it needs another component to carry out its responsibility. DI supplies dependencies externally via constructors, methods, or parameters. This frees consumers from constructing collaborators themselves and lets the composition root pick implementations.

DI can improve:

- **Swappability at construction:** the composition root can select different implementations per environment.
- **Testability:** tests can pass fakes or stubs in place of real dependencies.
- **Transparency:** constructors reveal mandatory collaborators needed for the object to work.
- **Lifecycle management:** containers or composition roots can control scopes and cleanup.

On its own, DI does not guarantee:

- Consumers depend only on small, stable contracts.
- Contracts avoid leaking infrastructure data types, exceptions, or annotations.
- Dependency direction follows the Dependency Inversion Principle (DIP).
- Modules can compile, deploy, or change independently.
- State is isolated, thread-safe, or clearly owned.
- Interactions avoid implicit ordering, timing, or hidden side effects.
- Tests verify public behavior rather than internal implementation structure.

Thus, DI is merely a wiring mechanism for object graphs. Coupling quality depends on abstractions, contracts, ownership, data flow, and assumptions shared across wired objects.

## 2. Constructor Injection of a Concrete Class Still Creates Coupling

The following example uses constructor injection, yet `OrderService` still depends directly on `JdbcOrderRepository`:

```java
public final class OrderService {
    private final JdbcOrderRepository orders;

    public OrderService(JdbcOrderRepository orders) {
        this.orders = orders;
    }

    public void save(Order order) {
        orders.insert(order);
    }
}
```

A DI container can assemble this object graph:

```java
@Bean
OrderService orderService(JdbcOrderRepository repository) {
    return new OrderService(repository);
}
```

Repository instantiation has moved outside, yet the consumer still knows the concrete JDBC type and its `insert` method. Switching from JDBC to a remote service or document database requires changing constructor signatures, tests, and possibly `OrderService` logic.

DI has separated **construction** from **use**, without separating the consumer from the **implementation contract**. To reduce coupling, identify what the consumer truly needs and place an appropriate contract at a boundary owned by the consumer.

## 3. Use Ports Aligned with Consumer Needs

If an application service only needs to store and retrieve orders, define a contract expressing that behavior:

```java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

The application service depends on the port:

```java
public final class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public void save(Order order) {
        orders.save(order);
    }
}
```

The infrastructure adapter implements the port:

```java
public final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    public JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public void save(Order order) {
        // Map Order to JDBC statements and persist data.
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        // Read JDBC rows and map back into Order.
        return Optional.empty();
    }
}
```

Now the application knows only `OrderRepository`, `Order`, and `OrderId`. JDBC, SQL, `DataSource`, and row mapping stay inside the adapter. When swapping implementations, the consumer remains untouched as long as the new adapter honors the same contract.

A port should not simply rename a concrete class into an interface while keeping its entire infrastructure API intact. Contracts must be shaped around the consumer's business needs.

## 4. An Interface Is Not Automatically a Good Abstraction

An interface can still expose implementation details:

```java
public interface OrderRepository {
    JdbcTemplate jdbcTemplate();
    EntityManager entityManager();
    List<OrderEntity> findEntities(String sql);
}
```

The interface name sounds generic, yet consumers still have to know Spring JDBC, JPA entities, and SQL. Another implementation cannot fulfill the contract without faking legacy technology concepts.

A better contract might look like:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Contracts should use domain/application types, declare result semantics, and keep mapping inside adapters. An interface is helpful only when it represents a meaningful boundary letting consumers collaborate without knowing unnecessary details.

## 5. Distinguishing DI from the Dependency Inversion Principle

These concepts are related, not synonymous:

| Concept | Core Question | What It Provides |
|---|---|---|
| Dependency Injection | Who supplies dependencies to an object? | Mechanism for passing collaborators from outside |
| Dependency Inversion Principle | Which module depends on which, and where do abstractions live? | Rules governing dependency direction |
| Loose coupling | How much must a consumer know and assume about a collaborator? | Goal of limiting ripple effects |
| Encapsulation | Which details stay hidden inside a component? | Limits surface knowledge and access |

You can inject a concrete implementation without inverting dependencies. You can create an interface and place it inside the infrastructure module, leaving business modules still depending on implementation modules. You can even apply DIP while producing a bloated, awkward abstraction full of hidden assumptions.

DI supports DIP when the composition root wires implementations at the edge while policy modules depend on stable abstractions they own. The goal is not creating interfaces for every class, but placing the right contracts at boundaries that can evolve independently.

## 6. Place Abstractions on the Policy Side That Needs Them

Suppose the application needs to send notifications after order confirmation. If the interface is defined inside the email infrastructure module and the application imports it, dependency direction still flows from policy to implementation detail.

A cleaner module layout might be:

```text
orders-domain
  Order
  OrderConfirmed

orders-application
  ConfirmOrderService
  NotificationPort

orders-adapters
  SmtpNotificationAdapter
  PushNotificationAdapter

orders-bootstrap
  ApplicationConfiguration
```

`NotificationPort` belongs in the application layer because it expresses a use-case need. Email or push adapters depend on the port to implement it. Bootstrap knows both sides in order to wire them.

```java
// orders-application
public interface NotificationPort {
    void sendOrderConfirmed(OrderConfirmation confirmation);
}

// orders-application
public final class ConfirmOrderService {
    private final NotificationPort notifications;

    public ConfirmOrderService(NotificationPort notifications) {
        this.notifications = notifications;
    }
}

// orders-adapters
public final class SmtpNotificationAdapter implements NotificationPort {
    private final SmtpClient smtp;

    public SmtpNotificationAdapter(SmtpClient smtp) {
        this.smtp = smtp;
    }

    @Override
    public void sendOrderConfirmed(OrderConfirmation confirmation) {
        // Convert confirmation into an email and send via SMTP.
    }
}
```

The application does not know SMTP, template engines, or email SDKs. Adapters can change those details freely as long as they fulfill the `NotificationPort` contract.

## 7. The Composition Root Is Where Implementations Are Chosen

The DI container or composition root should centralize assembling and wiring the object graph. Plain Java example:

```java
DataSource dataSource = createDataSource(configuration);
OrderRepository orders = new JdbcOrderRepository(dataSource);
PaymentPort payments = new VendorPaymentAdapter(createPaymentClient(configuration));

PlaceOrderService placeOrder = new PlaceOrderService(orders, payments);
```

`PlaceOrderService` accepts only ports. The composition root knows concrete implementations because it is responsible for picking adapters and scopes. It is the natural home for loading configuration, constructing clients, choosing implementations by environment, and managing shutdown.

If a service calls `ApplicationContext.getBean(...)`, `Injector.getInstance(...)`, or a global registry to fetch dependencies itself, it is using a Service Locator. Dependencies become hidden inside method bodies, and constructor signatures stop revealing what the object needs.

## 8. Service Locator Is Not Explicit DI

Example:

```java
public final class PlaceOrderService {
    public void place(Order order) {
        OrderRepository orders = ServiceRegistry.get(OrderRepository.class);
        PaymentPort payments = ServiceRegistry.get(PaymentPort.class);
        // Execute use case...
    }
}
```

The service can grab any object from the registry. Readers must hunt down registration sites, keys, scopes, and runtime config to discover actual dependencies. Tests must also mutate global registries or establish special contexts.

Constructor injection expresses dependencies clearly:

```java
public final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public PlaceOrderService(OrderRepository orders, PaymentPort payments) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
    }
}
```

Still, constructor injection only makes declared dependencies explicit. If `PaymentPort` internally calls a global registry, reads static config, or leaks an SDK through DTOs, coupling persists at other boundaries.

## 9. Contracts Can Leak Details Through Data Types

An interface may omit vendor names from method names yet still leak vendor types:

```java
public interface PaymentPort {
    VendorPaymentResponse charge(VendorPaymentRequest request);
}
```

Consumers are forced to depend on the vendor SDK to build requests and read responses. Whenever the vendor changes packages, enums, or response layouts, every consumer is impacted.

Define data types in the application's own language:

```java
public record ChargeCommand(
    OrderId orderId,
    Money amount,
    String idempotencyKey
) {}

public record ChargeResult(
    ChargeStatus status,
    PaymentReference reference
) {}

public interface PaymentPort {
    ChargeResult charge(ChargeCommand command);
}
```

The adapter converts `ChargeCommand` into a vendor request and maps the vendor response back into `ChargeResult`. Consumers stay insulated from SDK structures.

Similarly, keep `JdbcEntity`, `EntityManager`, `HttpServletRequest`, `ResponseEntity`, `VendorException`, and transport types out of domain/application contracts unless intentionally part of a public boundary API.

## 10. Overly Broad Interfaces Increase Hidden Assumptions

A DI container can inject a huge interface, yet consumers remain tied to capabilities they never use:

```java
public interface CustomerPlatform {
    Customer find(String id);
    void save(Customer customer);
    void delete(String id);
    void exportCsv(Path path);
    void synchronizeWithCrm();
    void rebuildSearchIndex();
    void purgeCache();
}
```

A use case that only looks up customers ends up depending on a contract bundling exports, CRM sync, search indexing, and cache purging. Changing an unrelated method can force all consumers to recompile or retest.

Split interfaces by consumer role:

```java
public interface CustomerReader {
    Optional<Customer> findById(CustomerId id);
}

public interface CustomerWriter {
    void save(Customer customer);
}
```

The Interface Segregation Principle ensures each consumer depends only on operations it needs. Avoid mechanically splitting into single-method interfaces when methods do not represent distinct roles or contracts; group around actual consumer needs.

## 11. Specious Abstractions Still Create Coupling

An interface like `Repository<T, ID>` works well for standard persistence operations, yet if every use case must pass table names, SQL clauses, or column names, the abstraction hides syntax without hiding schema.

Example:

```java
public interface GenericRepository {
    List<Map<String, Object>> query(String table, String whereClause);
}
```

Consumers still have to know tables, columns, data types, and query syntax. A better abstraction expresses meaningful behavior:

```java
public interface OverdueInvoiceReader {
    List<InvoiceSummary> findOverdueInvoices(LocalDate asOfDate);
}
```

This contract states what the use case needs, letting adapters use SQL, APIs, or caches without forcing consumers to know how queries execute.

## 12. Injection Does Not Solve Shared Mutable State

A mutable singleton injected across requests remains shared mutable state:

```java
public final class CurrentUserContext {
    private String userId;

    public void setUserId(String userId) {
        this.userId = userId;
    }

    public String getUserId() {
        return userId;
    }
}
```

If the DI container creates a single instance and injects it across services and requests, one request can overwrite another request's user ID. Injection makes object delivery explicit; it does not make shared state safe.

If context belongs to a request, use framework-supported request scoping or pass context explicitly into the use case. If an application-scoped object must hold shared state, define write ownership, synchronization, consistency guarantees, and cleanup.

## 13. Container Scopes Can Create Lifecycle Coupling

Scopes such as singleton, request, session, and prototype govern how instances are shared. Picking the wrong scope can retain dependencies too long, leak state, or access closed resources.

| Scope | Typical Good Fit | Risk When Misused |
|---|---|---|
| Singleton / application | Stateless services, immutable config, thread-safe clients | Mutable state shared across requests |
| Request | Context and data scoped to one request | Retained past request lifetime if captured by a singleton |
| Session | Session state with explicit owner and expiration | Long-lived state, hard to evict, cross-user leakage |
| Prototype / transient | Short-lived objects with per-operation state | Resources left unclosed if created arbitrarily |

A singleton may depend on a request-scoped object; containers typically use proxies or providers to resolve the right instance per request. Capturing a startup-created request-scoped instance directly in a singleton breaks scoping.

For resources such as HTTP clients, executors, or connection pools, clarify who creates and who closes them. Never let individual consumers close a shared dependency. Lifecycle ownership usually sits in the composition root or container shutdown callbacks.

## 14. DI Does Not Eliminate Temporal Coupling

Two components can be injected via clean interfaces yet still require rigid call ordering:

```java
public final class CheckoutService {
    private final InventoryPort inventory;
    private final PaymentPort payment;

    public CheckoutService(InventoryPort inventory, PaymentPort payment) {
        this.inventory = inventory;
        this.payment = payment;
    }

    public void checkout(Order order) {
        inventory.reserve(order);
        payment.charge(order);
        inventory.confirm(order);
    }
}
```

If `payment.charge` fails after `inventory.reserve`, the system must cancel the reservation or manage stateful recovery. If `confirm` may run only after payment is captured, that is an ordering and failure-semantics assumption. DI does not handle distributed transactions, retries, timeouts, or compensation.

Model workflows and state transitions explicitly, specify failure handling per step, and use events, process managers, or sagas when distributed flows demand them. Do not mistake injected ports for temporal independence.

## 15. DI Cannot Fix Data Coupling

If multiple consumers share an entity or DTO exposing an entire internal structure, they remain coupled to each other's schemas:

```java
public final class CustomerEntity {
    public String id;
    public String passwordHash;
    public String internalRiskScore;
    public String billingTableKey;
    public String status;
}
```

Injecting a `CustomerRepository` that returns `CustomerEntity` exposes persistence fields and lets consumers mutate fields outside their responsibility.

Return models or views tailored to consumers:

```java
public record CustomerProfile(
    CustomerId id,
    String displayName,
    CustomerStatus status
) {}

public interface CustomerProfileReader {
    Optional<CustomerProfile> findProfile(CustomerId id);
}
```

The adapter maps persistence entities to `CustomerProfile`. Consumers see only required fields. For writes, use focused commands or semantic methods constraining which fields can change.

## 16. DI Does Not Automatically Protect Module-Level Dependency Direction

An application module may inject a `PaymentPort` interface while still importing the adapters module to reference that interface. The build graph still runs from application to infrastructure.

Undesirable direction:

```text
orders-application ---> payment-adapters
```

Preferred dependency direction:

```text
payment-adapters ---> orders-application (port)
orders-bootstrap ---> orders-application
orders-bootstrap ---> payment-adapters
```

The application owns the port; adapters depend on the application to implement it; bootstrap wires both together. Verify imports, build dependencies, and architecture tests to guard this direction.

## 17. Test Implementation Substitution Instead of Wiring Alone

A test that boots a DI container and checks that beans were injected proves only that wiring works. It does not prove the consumer is independent of implementation details.

Test the use case with a fake port:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> stored = new HashMap<>();

    @Override
    public void save(Order order) {
        stored.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(stored.get(id));
    }
}
```

```java
@Test
void orderServiceWorksWithAnAlternativeRepository() {
    OrderRepository repository = new InMemoryOrderRepository();
    OrderService service = new OrderService(repository);

    Order order = anOrder().build();
    service.save(order);

    assertEquals(Optional.of(order), repository.findById(order.id()));
}
```

This shows the consumer works with an alternative implementation under the same contract. Still, a fake proves compile-time substitutability and partial behavior only. Contract tests are needed to ensure real implementations obey the same semantics—such as returning empty when not found, honoring transaction semantics on save, and mapping fields accurately.

## 18. Testing Contracts and Adapter Boundaries

For every critical port, specify the guarantees consumers rely on:

- Input validation and data units.
- Success, rejection, and not-found outcomes.
- Published exceptions or business errors.
- Timeout, retry, and idempotency guarantees for side effects.
- Transaction and consistency behavior.
- Data ownership and mutability rules.

Run the same contract tests against fake/in-memory implementations and infrastructure adapters whenever feasible. Separate integration tests verify real JDBC, HTTP, or broker behavior. Do not mock every internal method and assume the contract is protected.

## 19. Signs That DI Is Masking Coupling

| Sign | Underlying Issue | Remedy |
|---|---|---|
| Constructor accepts `Jdbc...`, `Http...`, or `Vendor...` classes | Consumer depends on concrete implementations | Define consumer-driven ports |
| Interface returns SDK or ORM types | Implementation details leak through contract | Use domain/application DTOs and map in adapters |
| Interface bundles unrelated operations | Consumer depends on overly broad API | Split by role using Interface Segregation |
| Service queries container/registry for beans | Hidden dependencies; Service Locator | Use constructor injection |
| Interface lives in infrastructure module | Dependency direction still points outward | Place ports on the policy side needing them |
| Singleton holds request/user state | Unsafe shared mutable state | Use request scope or pass context explicitly |
| Multiple ports require rigid call order | Temporal coupling and workflow failure risks | Model state, timeouts, and compensation explicitly |
| All consumers share persistence entities | Data coupling and wide mutation surface | Provide consumer-specific models/commands |
| Tests only boot the container | Only verifies wiring | Test use cases with fakes and contract tests |
| Swapping adapters still forces edits across consumers | Contract fails to isolate details | Hunt down assumptions, schema leakage, and shared state |

A single sign does not automatically prove a design is flawed. Evaluate responsibilities, ownership, change scope, and abstraction cost before refactoring.

## 20. Process for Evaluating Whether DI Truly Supports Loose Coupling

When reviewing a class or module, step through:

1. **List dependencies.** Record constructor parameters, method parameters, global lookups, and internally instantiated objects.
2. **Classify dependencies.** Domain abstraction, application port, framework, persistence, transport, SDK, or shared state?
3. **Inspect contracts.** Which types, fields, exceptions, call orderings, and semantics must the consumer know?
4. **Check ownership.** Which module owns the abstraction and who has authority to change it?
5. **Check dependency direction.** Do build graphs and imports point toward policy?
6. **Check scopes.** Is the dependency shared per request, job, or application? Are thread safety and cleanup sound?
7. **Inspect workflows.** Are there undocumented assumptions about ordering, timeouts, retries, or compensation?
8. **Try swapping implementations.** Build a fake or second adapter without editing the consumer.
9. **Verify contracts.** Do implementations uphold identical published semantics?
10. **Assess cost.** Does the abstraction reduce knowledge and change propagation enough to justify indirection?

## 21. End-to-End Example: From Ceremonial DI to Clear Boundaries

The initial design injects a concrete client:

```java
public final class RefundService {
    private final VendorRefundClient client;

    public RefundService(VendorRefundClient client) {
        this.client = client;
    }

    public VendorRefundResponse refund(VendorRefundRequest request) {
        return client.refund(request);
    }
}
```

This uses DI, yet the consumer remains tied to the SDK and vendor request/response types. Refactor with a port expressed in application language:

```java
public record RefundCommand(
    OrderId orderId,
    Money amount,
    String idempotencyKey
) {}

public record RefundResult(
    RefundStatus status,
    RefundReference reference
) {}

public interface RefundPort {
    RefundResult refund(RefundCommand command);
}

public final class RefundService {
    private final RefundPort refunds;

    public RefundService(RefundPort refunds) {
        this.refunds = Objects.requireNonNull(refunds);
    }

    public RefundResult refundOrder(OrderId orderId, Money amount, String key) {
        return refunds.refund(new RefundCommand(orderId, amount, key));
    }
}
```

The adapter translates into the vendor SDK:

```java
public final class VendorRefundAdapter implements RefundPort {
    private final VendorRefundClient client;

    public VendorRefundAdapter(VendorRefundClient client) {
        this.client = client;
    }

    @Override
    public RefundResult refund(RefundCommand command) {
        VendorRefundRequest request = mapRequest(command);
        VendorRefundResponse response = client.refund(request);
        return mapResult(response);
    }
}
```

The composition root selects the implementation:

```java
RefundPort refunds = new VendorRefundAdapter(createVendorClient(settings));
RefundService refundService = new RefundService(refunds);
```

After refactoring, the application knows nothing of the SDK, mapping, or transport. The adapter owns vendor contract translation and gets dedicated tests. If the provider changes, edits stay centered in the adapter as long as `RefundPort` semantics stay unchanged.

## 22. Self-Assessment Checklist

- Is the injected dependency an appropriate abstraction rather than a concrete implementation class?
- Does the contract avoid leaking framework, ORM, transport, or vendor SDK types?
- Does the port belong on the consumer/policy side that needs it?
- Is the interface small and focused on one meaningful role?
- Does the consumer avoid Service Locators or global registries?
- Do dependency scopes match request, job, and application lifecycles?
- Does shared mutable state have clear ownership, concurrency policy, and write rules?
- Are temporal coupling, call ordering, and failure semantics explicitly modeled?
- Do consumers avoid depending on persistence entities or internal object graphs?
- Does the build graph preserve dependency direction from adapters into ports?
- Do tests run consumers against alternative implementations?
- Do contract tests verify semantics across every adapter?
- Can implementations be swapped without modifying or simultaneously releasing consumers?
- Does the abstraction deliver practical benefits outweighing its indirection cost?

## Conclusion

Dependency injection guarantees only that dependencies are supplied from outside; it does not automatically make contracts small, stable, or independent of implementations. Constructors can accept concrete JDBC classes, interfaces can leak SDKs, singletons can share mutable state, and ports can remain bound by rigid call ordering or internal schemas. To make DI support loose coupling, design ports around consumer needs, keep data types and semantics at the business level, isolate infrastructure inside adapters, assemble graphs at the composition root, and protect contracts with tests. Measure success by how cleanly implementations can be swapped without modifying consumers and how well implementation assumptions stay contained at proper boundaries.
