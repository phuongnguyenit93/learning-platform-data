# Evaluating Reduced Coupling and New Costs of Each Design Pattern

Design patterns are often introduced as ways to reduce coupling between components. However, a design pattern rarely eliminates dependencies completely. Instead, it usually **shifts a dependency onto another contract, intermediary object, configuration mechanism, or coordination workflow**. As a result, one kind of change becomes less disruptive, while the system gains new structure and costs that must be managed.

For instance, Adapter prevents business code from depending directly on a vendor SDK, yet adds a translation layer that must be tested. Observer eliminates direct calls from publisher to each subscriber, yet makes execution flow more distributed and harder to trace. Strategy allows swapping algorithms without modifying the caller, yet requires managing strategy selection and lifecycle.

In a software design module on loose coupling, the goal is reducing ripple effects when implementation details change while keeping collaboration contracts clear. Evaluating a pattern therefore requires examining both **the coupling reduced** and **the new costs introduced**. After this lesson, you can compare patterns supporting loose coupling, recognize trade-offs, choose patterns based on real sources of change, and avoid adding abstractions that fail to pay off.

## 1. How Do Design Patterns Transform Dependencies?

One component can depend on another in multiple ways:

- **Compile-time coupling:** source code knows specific class names, interfaces, data types, or packages.
- **Data coupling:** both sides depend on entity structures, schemas, or message formats.
- **Runtime coupling:** a component knows how to invoke, order calls, state, or protocol of another component.
- **Temporal and ordering coupling:** the caller must know when the other component is ready, whether events arrive before or after, or wait for a response.
- **Deployment coupling:** multiple components must share versions, configurations, or release together.
- **Ownership/responsibility coupling:** multiple places co-own a rule or state so changes require multi-party coordination.

A pattern may reduce one type of coupling while increasing another. For example, Observer reduces direct source-code coupling between publisher and subscribers, while increasing coupling to event schemas, processing order, and delivery reliability. Facade reduces the number of subsystems a client must know, yet can concentrate many responsibilities into a single orchestration class.

Therefore, never judge a pattern solely by the number of interfaces or classes. Ask: which changes will propagate less, who must know the new contract, and where do operations or testing become harder?

## 2. Adapter: Separating Consumers from Provider APIs

Adapter translates an interface the system needs into the interface provided by an external library or service. It is useful when business code is coupled to a provider's data types, exceptions, or conventions.

### Before Using Adapter

```java
class CheckoutService {
    private final VendorPayClient client;

    CheckoutService(VendorPayClient client) {
        this.client = client;
    }

    PaymentResult checkout(String orderId, long amount) {
        VendorPayResponse response = client.charge(
            new VendorPayRequest(orderId, amount, "VND")
        );
        if (response.code().equals("00")) {
            return PaymentResult.approved(response.reference());
        }
        return PaymentResult.rejected(response.message());
    }
}
```

`CheckoutService` knows `VendorPayClient`, its requests, responses, and proprietary status codes. Switching providers can force edits to checkout logic.

### After Placing an Adapter at the Boundary

```java
interface PaymentPort {
    PaymentResult charge(PaymentRequest request);
}

record PaymentRequest(String orderId, long amountInVnd) {}

class VendorPayAdapter implements PaymentPort {
    private final VendorPayClient client;

    VendorPayAdapter(VendorPayClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        VendorPayResponse response = client.charge(
            new VendorPayRequest(
                request.orderId(), request.amountInVnd(), "VND"
            )
        );
        return response.code().equals("00")
            ? PaymentResult.approved(response.reference())
            : PaymentResult.rejected(response.message());
    }
}

class CheckoutService {
    private final PaymentPort payments;

    CheckoutService(PaymentPort payments) {
        this.payments = payments;
    }

    PaymentResult checkout(String orderId, long amount) {
        return payments.charge(new PaymentRequest(orderId, amount));
    }
}
```

### Trade-off Evaluation

| Dimension | Impact |
|---|---|
| Coupling reduced | Checkout no longer depends on the provider's SDK, request/response types, and proprietary status codes. |
| New costs | Adds an interface, an adapter, and data/error translation steps. |
| Testing cost | Requires testing adapter mappings and the `PaymentPort` contract. |
| Design risk | Adapter can turn into an unnecessary pass-through wrapper or strip important error details. |

Adapter fits when external APIs may change, multiple providers exist, or external types should not enter business logic. Wrapping a stable function with no real boundary of change may simply add indirection.

## 3. Facade: Reducing the Subsystems a Client Must Know

Facade offers a simple entry point to a complex group of capabilities. Clients call a high-level contract instead of orchestrating multiple subsystems themselves.

For example, a booking flow needs to look up the customer, reserve a room, charge payment, and send confirmation. If a controller calls every service directly, it must know the order and coordination mechanics:

```java
class BookingController {
    private final CustomerService customers;
    private final RoomInventory inventory;
    private final PaymentService payments;
    private final EmailService email;

    void book(BookingRequest request) {
        // Controller directly knows the order and coordinates multiple subsystems.
        Customer customer = customers.get(request.customerId());
        Reservation reservation = inventory.reserve(request.roomId());
        payments.charge(customer, reservation.price());
        email.sendConfirmation(customer, reservation);
    }
}
```

A `BookingFacade` can provide a use-case-level operation:

```java
class BookingFacade {
    private final CustomerService customers;
    private final RoomInventory inventory;
    private final PaymentService payments;
    private final EmailService email;

    BookingFacade(
        CustomerService customers,
        RoomInventory inventory,
        PaymentService payments,
        EmailService email
    ) {
        this.customers = customers;
        this.inventory = inventory;
        this.payments = payments;
        this.email = email;
    }

    BookingResult book(BookingRequest request) {
        Customer customer = customers.get(request.customerId());
        Reservation reservation = inventory.reserve(request.roomId());
        payments.charge(customer, reservation.price());
        email.sendConfirmation(customer, reservation);
        return new BookingResult(reservation.id());
    }
}
```

### Trade-off Evaluation

- **Reduced:** clients do not need to know the subsystems, call order, or coordination details.
- **Increased:** the facade must understand the workflow, hold multiple dependencies, and can become a focal point of change.
- **Risk:** the facade bloats into a "god object", bundling unrelated use cases or hiding mid-workflow orchestration failures.
- **Mitigation:** scope the facade to one use case or capability boundary; push data-ownership rules to corresponding domain/services; test the coordination flow and mid-way failure cases.

Facade fits when multiple clients duplicate the same coordination sequence. If there is only one client and a very simple sequence, a facade may add little value.

## 4. Strategy: Separating Interchangeable Algorithms

Strategy encapsulates algorithms or policies sharing the same purpose behind a common interface. Consuming components depend on the strategy contract instead of conditional branches full of algorithmic detail.

For example, shipping fee calculation varies by shipping method:

```java
interface ShippingCostPolicy {
    Money calculate(Shipment shipment);
}

class StandardShipping implements ShippingCostPolicy {
    public Money calculate(Shipment shipment) {
        return shipment.distance().multiply(1000);
    }
}

class ExpressShipping implements ShippingCostPolicy {
    public Money calculate(Shipment shipment) {
        return shipment.distance().multiply(2500);
    }
}

class ShippingService {
    private final ShippingCostPolicy policy;

    ShippingService(ShippingCostPolicy policy) {
        this.policy = policy;
    }

    Money quote(Shipment shipment) {
        return policy.calculate(shipment);
    }
}
```

### Trade-off Evaluation

| Reduced | New Costs |
|---|---|
| Reduces coupling to concrete algorithms and avoids editing a large class per new policy. | Adds an interface, implementations, and a place to pick the strategy. |
| Allows testing each algorithm independently. | Must ensure strategies uphold the same contract and consistent edge behavior. |
| Policies can be swapped via DI or configuration. | Selection configuration can get complex as strategies grow or selection conditions scatter. |

Strategy fits when real variants exist, algorithms change independently, or policies need to swap via configuration. If there is only one stable algorithm with no likely variation, adding an interface and trivial classes can be overengineering.

## 5. Observer / Publish-Subscribe: Reducing Direct Call Coupling

Observer lets a publisher notify subscribers of events without directly calling each concrete subscriber. In distributed systems, publish-subscribe is often implemented via a message broker or event bus.

For example, once an order is confirmed, multiple components must react: sending email, updating analytics, and awarding loyalty points. If `OrderService` calls all those services directly, it knows every consumer's details:

```java
class OrderService {
    private final EmailService email;
    private final LoyaltyService loyalty;
    private final AnalyticsService analytics;

    void confirm(Order order) {
        // Save and confirm order...
        email.sendOrderConfirmed(order);
        loyalty.addPoints(order.customerId(), order.total());
        analytics.recordOrder(order);
    }
}
```

With events, the publisher announces what happened:

```java
record OrderConfirmed(
    String orderId,
    String customerId,
    long totalInVnd
) {}

class OrderService {
    private final OrderRepository orders;
    private final EventPublisher events;

    void confirm(Order order) {
        orders.save(order.confirm());
        events.publish(new OrderConfirmed(
            order.id(), order.customerId(), order.totalInVnd()
        ));
    }
}
```

Subscribers listen for `OrderConfirmed` and handle their own work.

### Trade-off Evaluation

- **Reduced:** publisher does not need to know subscriber count, types, or concrete classes; new consumers can be added without modifying the publisher.
- **Increased:** coupling to event schemas, brokers, subscription mechanisms, retry policies, and message operations.
- **Risk:** asynchronous processing leads to delayed outcomes, out-of-order delivery, duplicates, or partial failures; business flows become harder to trace.
- **Mitigation:** design events with business meaning, build idempotent consumers, propagate correlation IDs, handle dead letters, and clearly define delivery guarantees.

Observer fits when multiple parties react independently to an event and the publisher does not need to wait for all consumers to complete. If a use case requires synchronous results to decide success or failure, calling directly via a clear contract can be more suitable.

## 6. Decorator: Extending Behavior Without Modifying Core Classes

Decorator wraps an object sharing the same interface to add behavior before or after forwarding calls. It allows combining capabilities like logging, caching, retries, or timing without cramming all of them into the core implementation.

For example, adding logging around a price lookup port:

```java
interface PriceCatalog {
    Money priceOf(String sku);
}

class DatabasePriceCatalog implements PriceCatalog {
    public Money priceOf(String sku) {
        // Read price from data store.
        return loadPrice(sku);
    }

    private Money loadPrice(String sku) {
        return Money.zero();
    }
}

class LoggingPriceCatalog implements PriceCatalog {
    private final PriceCatalog next;

    LoggingPriceCatalog(PriceCatalog next) {
        this.next = next;
    }

    public Money priceOf(String sku) {
        long started = System.nanoTime();
        try {
            return next.priceOf(sku);
        } finally {
            logDuration(sku, System.nanoTime() - started);
        }
    }

    private void logDuration(String sku, long elapsedNanos) {
        // Record metric/log...
    }
}
```

### Trade-off Evaluation

- **Reduced:** avoids editing core classes for each auxiliary behavior; features can be composed independently.
- **Increased:** adds wrapper classes and indirection; wrapping order can change behavior.
- **Risk:** deeply nested decorators make stack traces and configuration harder to read; misordered retries/caching can yield wrong results.
- **Mitigation:** use clear naming, limit wrapper depth, test execution order, and specify which decorator owns errors or resources.

Decorator fits when auxiliary behaviors need to be combined by configuration or applied across multiple implementations. If there is only one simple behavior, a dedicated method may be clearer.

## 7. Repository: Separating Business Logic from Storage Mechanics

Repository provides a domain-language data-access contract so business logic does not depend directly on ORMs or SQL statements.

```java
interface CustomerRepository {
    Optional<Customer> findById(CustomerId id);
    void save(Customer customer);
}

class CustomerApplicationService {
    private final CustomerRepository customers;

    CustomerApplicationService(CustomerRepository customers) {
        this.customers = customers;
    }

    Customer load(CustomerId id) {
        return customers.findById(id)
            .orElseThrow(CustomerNotFoundException::new);
    }
}
```

### Trade-off Evaluation

- **Reduced:** business logic does not depend on ORMs, SQL, entity mappings, or connection details.
- **Increased:** requires interfaces, implementations, mappings, and abstractions that can struggle to express complex queries.
- **Risk:** generic `save/findAll` repositories may fail to reflect business language; a repository shared across multiple aggregates can blur ownership.
- **Mitigation:** design methods around use-case/aggregate needs, avoid returning ORM entities across boundaries, and test persistence adapters separately.

Repository is helpful when persistence is a detail that needs isolation. Do not create fake repositories for every collection in the application when the abstraction does not hide a changeable storage decision.

## 8. Dependency Injection: Separating Assembly from Usage

Dependency Injection supplies dependencies from outside, typically via constructors, instead of letting classes instantiate implementations themselves. It shifts object selection and wiring to the composition root.

```java
class InvoiceService {
    private final InvoiceRepository invoices;
    private final TaxPolicy taxPolicy;

    InvoiceService(InvoiceRepository invoices, TaxPolicy taxPolicy) {
        this.invoices = invoices;
        this.taxPolicy = taxPolicy;
    }
}
```

### Trade-off Evaluation

- **Reduced:** services do not instantiate implementations themselves; fakes, adapters, or environment-specific implementations can be swapped.
- **Increased:** requires a composition root, container configuration, scopes, and wiring; misconfigurations may only surface at startup.
- **Risk:** overusing service locators or injecting generic containers hides dependencies; injecting concrete classes via constructors still preserves implementation coupling.
- **Mitigation:** inject meaningful abstractions, keep required dependencies in constructors, test wiring, and prevent business logic from querying containers directly.

DI is a mechanism for supplying dependencies; it does not automatically guarantee Dependency Inversion. Abstractions still need to be designed properly around consumer needs.

## 9. Comparing Patterns by Coupling Reduced and New Costs

The table below summarizes primary goals and typical costs. Actual impact depends on implementation style and system scale.

| Pattern | Coupling Reduced | New Costs / Complexity | When Worth Using |
|---|---|---|---|
| Adapter | Client from external vendor APIs and proprietary types | Mapping, error translation, adapter tests | Vendor/legacy boundaries or likelihood of swapping implementations |
| Facade | Client from multiple subsystems and coordination order | Coordination hub, risk of facade bloat | Multiple clients duplicating the same multi-step use case |
| Strategy | Client from concrete algorithms and conditional branches | Multiple strategies, selection, and configuration | Genuine algorithm variants or independent change rates |
| Observer / Pub-Sub | Publisher from concrete subscribers | Event schemas, ordering, retries, eventual consistency, tracing | Multiple consumers reacting independently to an event |
| Decorator | Core classes from cross-cutting behaviors | Wrapper classes, ordering, indirection, debugging | Composable logging/caching/retries or auxiliary features |
| Repository | Business logic from ORM, SQL, and storage | Interfaces, mappings, query abstractions | Persistence is a detail requiring isolation |
| Dependency Injection | Consumer from instantiating implementations | Composition root, wiring, scopes, configuration | Swapping implementations, isolated testing, or lifecycle management |

Do not treat this table as a checklist requiring every pattern. Each pattern solves a specific problem; combining several can solve real issues yet can also introduce excessive indirection when unwarranted.

## 10. Where Can a Design Pattern Shift Dependencies?

Whenever a pattern is introduced, identify where the new dependencies land:

| Question | Example |
|---|---|
| Who owns the abstraction? | The business module defines `PaymentPort` around its needs. |
| Who translates data? | `VendorPayAdapter` maps provider requests/responses. |
| Who selects implementations? | The composition root or DI config chooses the adapter. |
| Who bears operational responsibility? | Publisher/subscribers must define retries, metrics, and dead-letter policies. |
| Who maintains the contract? | Consumers and providers need contract tests, versioning, and deprecation workflows. |
| Who coordinates the workflow? | A facade/application service can centralize logic if scope is left unbounded. |

A good pattern clarifies ownership and direction of change. A poor pattern merely moves code from one class to another while leaving multiple components coupled to the same underlying detail.

## 11. Evaluating Costs Before Choosing a Pattern

Each option can be evaluated across these dimensions:

1. **Scope of change isolated:** when an implementation changes, how many consumers must change?
2. **New contracts introduced:** how many interfaces, event schemas, DTOs, or protocols must be maintained?
3. **Runtime overhead:** does it add network calls, message brokers, serialization, caching, or indirection?
4. **Testing cost:** which unit tests, contract tests, integration tests, or operational tests are needed?
5. **Observability:** are traces, logs, and metrics sufficient to follow flow through intermediary layers?
6. **Operational cost:** who handles retries, timeouts, versioning, dead letters, or misconfiguration?
7. **Reversibility:** if the pattern stops fitting, can it be removed without modifying too many consumers?

Exact numerical scoring is unnecessary. Capture qualitative benefits and costs, then weigh them against change frequency, criticality, and component blast radius.

## 12. Examples of Choosing Patterns by Scenario

### Scenario A: Payment Provider May Change

`CheckoutService` imports vendor SDK and response types. Adapter is a strong fit because it isolates external types and translates outcomes into a business contract. Accepted costs include adapter mapping, contract tests, and provider configuration management.

### Scenario B: Three Ways to Calculate Shipping Fees

One class contains several `if/else` branches by shipping type. Strategy fits if each calculation has distinct rules and can change independently. The cost is extra implementations and a policy-selection mechanism; if there are only two tiny, stable branches, a simple function can be easier to maintain.

### Scenario C: Multiple Departments Need to Know When an Order Is Confirmed

Email, analytics, and loyalty points need to react independently. Event/Observer reduces direct call coupling. The cost is asynchronous handling, event versioning, retries, and idempotency. If the workflow must confirm all outcomes synchronously before returning, events may not fit as the sole mechanism.

### Scenario D: Multiple Clients Repeat the Same Workflow

Controllers all call customer lookup, resource reservation, and payment confirmation in the same sequence. Facade or an application service can consolidate coordination into one use case. The cost is maintaining the coordination point and ensuring it does not absorb every rule of the subsystems.

## 13. Signs of Overusing Design Patterns

- Creating an interface when there is only one stable implementation and no independent testing/substitution need.
- An adapter that merely forwards calls without isolating external types or rules.
- A facade that becomes the home for all business logic and application dependencies.
- Using Observer for operations requiring synchronous results, delaying errors and complicating caller feedback.
- Using Strategy merely to vary a single constant while pulling in extra classes and configuration.
- Deeply nested Decorators making behavior order hard to predict.
- Generic Repositories leaking technical queries or forcing unrelated aggregates into an ill-fitting abstraction.
- Passing a DI container throughout the application and using it as a service locator.

Design patterns are tools for expressing collaboration structures. If a pattern increases concept count without reducing the dependency causing pain, consider a simpler solution.

## 14. Pattern Selection and Evaluation Process

When facing a tight-coupling issue, proceed in order:

1. **Describe the painful change.** For example: changing vendors forces multiple services to edit, or adding a subscriber requires editing the publisher.
2. **Identify the coupling type.** Compile-time, data, runtime, temporal, deployment, or ownership?
3. **Define the desired boundary.** Which component should know which contract, and who owns that contract?
4. **Pick the fitting pattern.** Adapter for incompatible interfaces; Strategy for interchangeable algorithms; Observer for notifying multiple consumers; Facade for coordinating subsystems; Decorator for auxiliary behavior; Repository for persistence; DI for wiring dependencies.
5. **List new costs.** Mapping, abstractions, event delivery, configuration, lifecycles, debugging, or operations.
6. **Define tests.** Test consumers against abstractions, providers/adapters against contracts, and integration tests for runtime behavior.
7. **Measure post-change impact.** Check how many consumers must change, wiring complexity, latency, and observability.
8. **Simplify if benefits fall short.** Remove intermediary layers that do not establish meaningful boundaries.

## 15. Self-Review Checklist

- Which type of coupling does the current problem exhibit?
- Which specific dependency does the chosen pattern reduce, and for which consumers?
- Which component owns the new contract, and who must maintain it?
- Does the pattern add classes, configuration, network hops, or operational cost?
- Is there a risk of oversized facades, redundant abstractions, or hard-to-trace event flows?
- Are implementation data types and errors kept behind adapters?
- Are appropriate contract tests, integration tests, and runtime observability in place?
- Would a simpler solution achieve the same goal?
- When implementations change, does the actual edit scope shrink as expected?

## Conclusion

Every design pattern reduces one form of coupling by creating or clarifying a boundary, while introducing new costs such as abstractions, mappings, configuration, indirection, asynchronous coordination, or operational complexity. Adapter isolates external APIs; Facade consolidates coordination; Strategy separates algorithms; Observer reduces direct calls; Decorator adds behavior; Repository isolates persistence; Dependency Injection separates assembly from usage. Choose patterns based on the change to isolate, identify where dependencies shift, and weigh testing, runtime, and maintenance costs. A good design curbs ripple effects while remaining simple enough for the team to understand and operate.
