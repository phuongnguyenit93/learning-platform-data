# Representing Contracts with Interfaces or Properly Scoped Concrete Types

In Java, a component can collaborate with another component through an interface or through a concrete class type. An interface describes the operations that a consumer is allowed to rely on; a concrete class provides the implementation. Both can form a contract, provided that the scope of use, responsibilities, and behavior are clearly defined.

A common misconception is that every service class must have its own interface. If there is an `OrderService`, an `OrderServiceImpl` must be created; if there is a repository, an interface must be created even when there is only one implementation and no real substitution boundary. This practice can add many types, files, and forwarding layers without significantly reducing coupling.

Conversely, using concrete types everywhere can cause business modules to depend directly on frameworks, SDKs, or implementations that are likely to change. When a provider needs to be replaced, tests need to be isolated, or an API needs to be published for another module, that dependency can spread widely.

Loosely coupled design requires choosing types based on **contract and scope of change**: use an interface when a stable behavioral boundary or multiple substitutable implementations are needed; use a concrete type when it is a stable component within the same ownership boundary without a need for independent substitution. In Spring, dependency injection helps supply the appropriate implementation, but it does not decide on its own which abstraction is reasonable.

## 1. Interfaces and Concrete Types Represent Different Kinds of Information

An interface describes a capability that a consumer needs. It answers the question: "What can this component do, and what commitments can the caller rely on?"

~~~java
public interface PaymentPort {
    PaymentResult charge(ChargeRequest request);
}
~~~

A concrete class implements that capability:

~~~java
final class AcmePaymentAdapter implements PaymentPort {
    private final AcmeClient client;

    AcmePaymentAdapter(AcmeClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(ChargeRequest request) {
        // Convert internal request to Acme's format.
        // Call the external API and map the response to PaymentResult.
        return client.charge(toAcmeRequest(request))
                .toPaymentResult();
    }
}
~~~

The consumer only needs to know `PaymentPort`:

~~~java
final class PlaceOrderService {
    private final PaymentPort payments;

    PlaceOrderService(PaymentPort payments) {
        this.payments = payments;
    }

    PlaceOrderResult place(PlaceOrderCommand command) {
        PaymentResult payment = payments.charge(
                new ChargeRequest(
                        command.orderId(),
                        command.total(),
                        command.idempotencyKey()));

        return PlaceOrderResult.from(payment);
    }
}
~~~

`PlaceOrderService` does not need to know the payment provider, SDK, endpoint, or authentication mechanism. The implementation can change as long as it still satisfies the `PaymentPort` contract.

A concrete type can be appropriate when it is a stable component within the same module:

~~~java
final class OrderNumberFormatter {
    String format(OrderId id) {
        return "ORD-" + id.value();
    }
}
~~~

If this format is an internal rule with only one way of doing it and does not need to change independently, creating `OrderNumberFormatter` is sufficient. It is not necessary to create an extra `OrderNumberFormatterPort` just to pass a simple dependency.

## 2. A Contract Is Behavior, Not Just a List of Methods

An interface with a `charge()` method does not fully describe a contract. The caller also needs to know:

- Which inputs are valid, and in what units are they interpreted?
- How are succeeded, declined, and unknown outcomes distinguished?
- Which errors are returned, and which errors are thrown?
- Can the operation be retried safely?
- Are there any time limits or consistency guarantees?
- Which state changes or side effects is the implementation allowed to produce?

For example, a payment contract can define outcomes explicitly:

~~~java
public sealed interface PaymentResult {
    record Approved(PaymentReference reference)
            implements PaymentResult {}

    record Declined(DeclineReason reason)
            implements PaymentResult {}

    record OutcomeUnknown()
            implements PaymentResult {}
}
~~~

And the request explicitly expresses units, identifiers, and an idempotency key:

~~~java
public record ChargeRequest(
        OrderId orderId,
        Money amount,
        String idempotencyKey) {
}
~~~

The contract can specify that the same idempotency key with the same request payload must not create an additional charge. A timeout must not default to declined because the provider may have processed the transaction while the response was lost. These commitments matter more than merely having an interface.

A small yet vague interface can still create tight coupling. Conversely, a concrete type with a stable, clear, and well-encapsulated API can still serve as an appropriate contract within an internal scope.

## 3. When Should You Create an Interface?

An interface is usually valuable when one or more of the following conditions appear.

### Multiple Valid Implementations Exist

For example, an application may store files via the local filesystem in development and object storage in production:

~~~java
public interface DocumentStorage {
    void save(DocumentId id, byte[] content);
    Optional<byte[]> load(DocumentId id);
}
~~~

The implementations might be:

- `LocalDocumentStorage` for local development.
- `S3DocumentStorage` for production environments.
- `InMemoryDocumentStorage` for tests.

Consumers depend on `DocumentStorage` and do not have to change when the chosen implementation changes.

### There Is a Boundary Between Modules or Systems

A business module needs to persist orders without knowing database details. The `OrderRepository` interface can be a contract owned by the module; a SQL adapter implements it at the infrastructure layer.

### External Dependencies Need Isolation

SDKs, partner APIs, message brokers, filesystems, and the system clock are details that can change or need to be simulated in tests. A port keeps those details at the boundary.

### Multiple Callers Need a Small, Stable Contract

An interface can shield consumers from an implementation adding or changing internal methods. Consumers only see the published operations.

### Independent Testing at the Boundary Is Needed

If a use case needs to fake an external service to verify business rules, a narrow interface makes it easy to provide a fake without starting real infrastructure.

However, "being mockable" is not the sole reason to create an interface. If a concrete class is stable, cheap, and easy to instantiate in tests, it can be tested directly instead of creating an abstraction solely to replace it with a mock.

## 4. When Is a Concrete Type the Right Choice?

Use a concrete type when the component and its usages belong to the same ownership scope, its behavior is stable, and multiple independent implementations are not needed.

Common cases:

- Value objects such as `Money`, `OrderId`, or `EmailAddress`.
- Immutable DTOs or commands such as `CreateOrderCommand`.
- Internal transformation functions with one clear implementation.
- Small, stable domain policies that do not represent an integration port.
- Utility components that hold no external resources or side effects.
- A package-private class used inside a module that is not an extension API.

For example:

~~~java
public record Money(
        long minorUnits,
        Currency currency) {

    public Money {
        Objects.requireNonNull(currency);

        if (minorUnits < 0) {
            throw new IllegalArgumentException(
                    "Amount cannot be negative");
        }
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException(
                    "Currency mismatch");
        }

        return new Money(
                minorUnits + other.minorUnits(),
                currency);
    }
}
~~~

`Money` represents a domain value and its rules. A `Money` interface adds no clear benefit because callers need the concrete value and semantics of money.

Another example is an internal policy:

~~~java
final class OrderExpiryPolicy {
    private final Duration maximumAge;

    OrderExpiryPolicy(Duration maximumAge) {
        this.maximumAge = maximumAge;
    }

    boolean isExpired(Instant createdAt, Instant now) {
        return !createdAt.plus(maximumAge).isAfter(now);
    }
}
~~~

If the application does not have policy variants that need to vary independently, this concrete class can be injected via constructor. If later there are different expiry policies by order type or tenant, an interface or registry can then be considered based on actual need.

## 5. Place Interfaces on the Side That Owns the Need

When a use case needs a capability from infrastructure, the contract should reflect the use case's need rather than copying the implementation's API.

For example, the order module needs to save and read orders:

~~~java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
~~~

A SQL adapter implements the contract:

~~~java
@Repository
final class SqlOrderRepository implements OrderRepository {
    private final JdbcTemplate jdbc;

    SqlOrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void save(Order order) {
        // Convert Order into SQL statements.
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        // Read SQL data and reconstruct Order.
        return Optional.empty();
    }
}
~~~

The core owns `OrderRepository` because it defines the data and operations needed by the business logic. The adapter depends on this contract and knows how to execute it using JDBC.

If the interface is placed in the infrastructure module and the domain must import back into infrastructure to use it, the dependency direction has been inverted the wrong way. The location of an interface is also an architectural decision: place it on the side that needs stability and holds the authority to define the contract.

Not every interface must live in the domain. A public integration contract can belong to the application layer or module API. What matters is not letting the abstraction be dictated by adapter details.

## 6. Avoid Creating Interfaces Mechanically for Every Class

The following pattern is often generated automatically:

~~~java
public interface CustomerService {
    Customer findById(CustomerId id);
}

public class CustomerServiceImpl implements CustomerService {
    // A single implementation.
}
~~~

If the interface does not establish a module boundary, substitutability, a public contract, or a meaningful testing need, it may merely add a forwarding layer.

Signs of an abstraction that adds no value:

- The interface and implementation have the same name, same methods, and same scope.
- There is no plausible substitutability or reason to change.
- The interface was created solely due to a convention that "every service must have an interface."
- Every consumer still has to know the concrete implementation to use it.
- The interface exposes too many internal methods.
- Implementation changes always force interface changes without independent consumers.

There is no need to ban single-implementation interfaces. Many ports currently have only one adapter yet are still worth having because they protect an important boundary. The question to ask is: who does this abstraction protect from what changing decision?

## 7. Small Interfaces Tailored to Consumer Needs

A large interface can force consumers to depend on many methods they do not use. This is a sign to review the Interface Segregation Principle.

For example, an overly broad interface:

~~~java
public interface CustomerPlatform {
    Customer find(CustomerId id);
    void save(Customer customer);
    void sendMarketingEmail(CustomerId id);
    void exportAllCustomers(ExportFormat format);
    void deletePermanently(CustomerId id);
}
~~~

A use case that only reads customer profiles does not need to depend on the ability to send emails or delete data. Contracts can be split by need:

~~~java
public interface CustomerReader {
    Optional<CustomerProfile> findProfile(CustomerId id);
}

public interface CustomerWriter {
    void save(Customer customer);
}
~~~

Consumers receive only the capability they need:

~~~java
final class CustomerProfileQuery {
    private final CustomerReader customers;

    CustomerProfileQuery(CustomerReader customers) {
        this.customers = customers;
    }
}
~~~

Do not split interfaces to the point where every method has its own interface if there is no real boundary of responsibility or genuinely different consumers. The goal is a contract that is just right, easy to understand, and stable.

## 8. Type Visibility in Java: public, package-private, and module

Beyond choosing an interface or class, you need to decide how widely a type is exposed.

### Package-private

If a class only serves within a package, omit the `public` modifier:

~~~java
interface TaxCalculator {
    TaxAmount calculate(TaxableAmount amount);
}

final class DefaultTaxCalculator implements TaxCalculator {
    // Internal implementation.
}
~~~

Classes in the package can collaborate, while other packages cannot depend directly on these types. This limits the API surface and reduces the number of consumers affected during refactoring.

### Public API

Only make a type public when other modules genuinely need to use it and the development team agrees to maintain that contract. A public API should use meaningful data types and avoid exposing implementation classes, ORM entities, or framework annotations unnecessarily.

### Java module

With the Java Platform Module System, `exports` in `module-info.java` determines which packages other modules can access. There is no need to export every package just because classes inside have the `public` modifier.

~~~java
module com.example.orders {
    exports com.example.orders.api;
}
~~~

Implementation packages can be kept internal. This creates a module-level boundary alongside class/package boundaries.

A smaller scope makes internal changes easier because fewer consumers have permission to depend on those details. Design the API surface intentionally rather than making every type public by default.

## 9. Use Concrete Types for Value Objects, DTOs, and Results

Not all exchanged data needs an interface. Immutable data types should usually be concrete types because callers need a specific structure and semantics.

For example:

~~~java
public record CreateOrderCommand(
        CustomerId customerId,
        List<OrderLine> lines,
        String requestId) {
}

public record OrderSummary(
        OrderId id,
        OrderStatus status,
        Money total) {
}
~~~

Commands and query results are data contracts. They can be records, immutable classes, or sealed hierarchies depending on the structure to be represented.

If multiple meaningful result variants are needed, a sealed interface can be appropriate:

~~~java
public sealed interface ReservationResult {
    record Reserved(ReservationId id)
            implements ReservationResult {}

    record InsufficientStock(ProductId productId)
            implements ReservationResult {}

    record TemporarilyUnavailable()
            implements ReservationResult {}
}
~~~

Callers can handle each case explicitly. This is an interface with a controlled set of subtypes, not an open abstraction for arbitrary implementations.

Do not use interfaces for DTOs just to be able to swap data classes. If multiple data implementations genuinely share common behavior, define that contract. If the data is simply a message or value, a concrete type is usually clearer.

## 10. Constructor Injection in Spring

Spring can inject dependencies by the types declared in the constructor. If a use case depends on a port, the constructor expresses the required contract:

~~~java
@Service
public class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public PlaceOrderService(
            OrderRepository orders,
            PaymentPort payments) {
        this.orders = orders;
        this.payments = payments;
    }
}
~~~

A configuration can provide the implementation:

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    PaymentPort paymentPort(AcmeClient client) {
        return new AcmePaymentAdapter(client);
    }
}
~~~

Spring creates the bean and passes the bean implementing `PaymentPort` into the constructor. The use case does not need to import `ApplicationContext`, does not call `getBean()` itself, and does not know the provider's SDK.

Constructor injection helps:

- Make required dependencies explicit.
- Allow dependency fields to be `final`.
- Instantiate objects directly in unit tests without Spring.
- Detect dependency cycles at startup.
- Separate implementation selection from business logic.

If a dependency is genuinely optional or only needed at a specific moment, design an appropriate lifecycle and factory. Do not switch all dependencies to setter injection just to avoid a long constructor.

## 11. How Does Spring Handle Multiple Implementations?

When there is a single bean implementing an interface, Spring can usually inject that bean by the interface type:

~~~java
@Component("sandboxPayment")
final class SandboxPaymentAdapter implements PaymentPort {
    // ...
}
~~~

If multiple beans implement `PaymentPort` at the same time, Spring needs to know which bean to choose.

`@Qualifier` can be used to specify explicitly:

~~~java
@Component("livePayment")
final class LivePaymentAdapter implements PaymentPort {
    // ...
}

@Component("sandboxPayment")
final class SandboxPaymentAdapter implements PaymentPort {
    // ...
}

@Service
final class PlaceOrderService {
    private final PaymentPort payments;

    PlaceOrderService(
            @Qualifier("livePayment") PaymentPort payments) {
        this.payments = payments;
    }
}
~~~

Or use `@Primary` when there is a default implementation that is genuinely appropriate for most consumers:

~~~java
@Primary
@Component
final class DefaultPaymentAdapter implements PaymentPort {
    // ...
}
~~~

Do not use `@Primary` just to hide the fact that the application has multiple options that should be configured explicitly. If the implementation depends on the environment or tenant, that decision belongs in configuration or a factory/policy with a clear contract.

With multiple implementations, consider whether consumers truly need to know about the variants. If only the Composition Root needs to select the implementation, keep the choice there. If business logic needs to select per request, provide a narrow abstraction such as `PaymentProviderSelector` instead of injecting the entire `ApplicationContext`.

## 12. When Should You Inject Concrete Types in Spring?

Spring does not require every dependency to be an interface. Injecting a concrete class is reasonable when that class is a stable collaborator and does not need independent substitution:

~~~java
@Service
final class OrderNumberGenerator {
    String next() {
        // Generate order number according to internal rules.
        return "ORD-" + UUID.randomUUID();
    }
}

@Service
final class CreateOrderService {
    private final OrderNumberGenerator numbers;

    CreateOrderService(OrderNumberGenerator numbers) {
        this.numbers = numbers;
    }
}
~~~

If `OrderNumberGenerator` is an internal service with one stable implementation, a separate interface may be unnecessary.

Cases where a concrete type should be considered:

- The component belongs to the same module and is not an integration port.
- Behavior is stable, with no plausible implementation variants.
- The class API is small, clear, and controlled via package/module visibility.
- Tests can use the real class without infrastructure dependencies.
- There is no plugin or implementation substitution requirement.

Also note that Spring AOP may use proxies to apply transactions, security, or other interceptors. How proxies are created and which types are injected depend on the proxy configuration. With class-based proxies, certain restrictions on `final` classes or `final` methods can affect proxying; with interface-based proxies, consumers typically work through the interface. Choose types and configuration that match the AOP mechanism actually used in the application.

Do not create an interface solely to work around a proxy limitation without understanding the configuration. Define business boundaries first, then choose the appropriate proxy mechanism and dependency type.

## 13. Interfaces and Testing: Fake When Needed, Do Not Mock Everything

Interfaces enable substituting collaborators at boundaries. For example, a use case needs to verify behavior when a payment is approved:

~~~java
final class FakePaymentPort implements PaymentPort {
    private PaymentResult nextResult;

    void returnNext(PaymentResult result) {
        this.nextResult = result;
    }

    @Override
    public PaymentResult charge(ChargeRequest request) {
        return nextResult;
    }
}
~~~

A test can instantiate the use case directly:

~~~java
@Test
void approvedPaymentCompletesOrder() {
    FakePaymentPort payments = new FakePaymentPort();
    payments.returnNext(
            new PaymentResult.Approved(
                    new PaymentReference("PAY-100")));

    InMemoryOrderRepository orders =
            new InMemoryOrderRepository();

    PlaceOrderService service =
            new PlaceOrderService(orders, payments);

    PlaceOrderResult result = service.place(sampleCommand());

    assertTrue(result.accepted());
}
~~~

This test verifies the use case rules without calling a real provider or starting a Spring context.

However, there is no need to mock every collaborator. A value object, pure formatter, or simple policy can be used directly in tests. Use fakes or mocks when isolating boundaries that involve side effects, time, networking, storage, or hard-to-reproduce behavior.

If a concrete class is very difficult to test because it creates an HTTP client itself, reads static globals, or opens a database internally, the problem lies in hidden dependencies. Pass external dependencies through the constructor and create ports at appropriate boundaries instead of creating an interface for every class in the system.

## 14. Avoid Exposing Frameworks and Implementations Through Contracts

An interface can inadvertently couple callers to a framework if it returns framework types:

~~~java
public interface CustomerLookup {
    ResponseEntity<CustomerEntity> find(String id);
}
~~~

This contract leaks both the HTTP response and the persistence entity. Other use cases or modules must know how to handle web and persistence details.

A clearer internal contract:

~~~java
public interface CustomerReader {
    Optional<CustomerProfile> findProfile(CustomerId id);
}
~~~

The controller converts the result to an HTTP response; the persistence adapter maps database records to `CustomerProfile`. Domain/application layers do not need to know `ResponseEntity`, JPA entities, or table names.

Similarly, avoid declaring interfaces whose methods accept `HttpServletRequest`, `JdbcTemplate`, or SDK DTOs if internal consumers do not need those types. Framework types should live in adapters or integration configuration.

## 15. Evolving Contracts Without Breaking Consumers

An interface used by multiple modules is a public contract. Adding, changing, or removing methods can affect consumers.

Helpful guidelines:

- Keep contracts small, exposing only necessary operations.
- Prefer additive, backward-compatible capabilities when semantics allow.
- Do not add default methods merely to avoid evaluating how existing implementations behave.
- When making incompatible changes, establish versioning or a controlled migration path.
- Do not alter the meaning of parameters or results without updating the contract and tests.
- Test critical implementations using shared contract tests.

For example, if `PaymentPort` changes its return type from boolean to `PaymentResult`, this change helps distinguish declined payments from unknown outcomes, but requires updating all implementations and consumers. A transitional adapter can be provided for a period if the API is already used by multiple modules.

Do not keep an overly broad interface just to avoid modifying consumers. An outdated contract may need to be narrowed or replaced if it is binding modules to operations that are no longer appropriate.

## 16. Common Mistakes

- **Creating an interface for every class:** increases the number of types without establishing meaningful boundaries.
- **Using concrete classes for every dependency:** the core can end up depending on SDKs, databases, or frequently changing implementations.
- **Placing interfaces next to adapters out of convenience:** dependency direction may force the core to import the infrastructure layer.
- **Interfaces mirroring an entire SDK:** the abstraction becomes dictated by the provider's API.
- **Overly broad interfaces:** consumers depend on methods they do not use.
- **Using interfaces solely for mocking:** tests can become brittle and fail to verify real behavior.
- **Making every type public:** a wide API surface makes internal changes harder.
- **Letting framework DTOs or entities cross boundaries:** callers depend on storage schemas and technologies.
- **Using `@Primary` to hide ambiguity:** implementation selection is no longer explicit.
- **Injecting `ApplicationContext` to look up beans manually:** dependencies are hidden and logic becomes tied to Spring.
- **Assuming an interface guarantees substitutability:** two implementations can still differ in semantics, errors, or consistency commitments.
- **Ignoring Spring proxies:** `final` types, scopes, or AOP mechanisms may be incompatible with how proxies are configured.

## 17. Workflow for Choosing and Designing Contract Types

When designing a new dependency or refactoring a module, follow these steps:

1. **Identify consumers:** which components need this capability, and within what scope?
2. **Identify changeable decisions:** can the implementation vary by provider, environment, test, or module?
3. **Describe required behavior:** specify inputs, results, errors, side effects, idempotency, and semantics.
4. **Choose the abstraction:** use an interface for substitutable boundaries or public contracts; use a concrete type for stable, internal collaborators.
5. **Scope types appropriately:** package-private for package internals; public/exported only when external consumers need them.
6. **Keep interfaces small:** include only operations consumers need, without mirroring implementation APIs.
7. **Keep data types clear:** use records/value objects for data; sealed interfaces when there is a finite set of outcomes.
8. **Inject dependencies via constructor:** let the Composition Root or Spring choose the implementation.
9. **Test at boundaries:** use fakes for external ports, real classes for stable logic, and contract tests for multiple implementations.
10. **Review substitutability:** verify that implementations adhere to the same semantics, errors, and observable commitments.

## 18. Checklist

- [ ] Every interface has a clear rationale: boundary, variation, substitution, or inter-module contract.
- [ ] Concrete types are used when components are stable and within an appropriate ownership scope.
- [ ] Interfaces describe consumer needs rather than copying implementation APIs.
- [ ] Contracts define required behavior, outcomes, errors, and side effects.
- [ ] Interfaces are not overly broad and do not force consumers to depend on unused methods.
- [ ] Public data types do not unnecessarily leak entities, SDKs, or frameworks.
- [ ] `public`, package-private, and module export visibility are chosen deliberately.
- [ ] Spring injects dependencies via constructors and bean selection is explicit when multiple implementations exist.
- [ ] Business logic does not access the container directly or act as a service locator.
- [ ] Tests use fakes at boundaries and real implementations for stable collaborators.
- [ ] Implementations have contract tests when substitutability must be guaranteed.
- [ ] Contract changes have a compatibility path and appropriate consumer tests.

Representing contracts with interfaces or properly scoped concrete types helps control where components are allowed to depend on one another. Interfaces are valuable at boundaries with variation, integration, or independent consumers; concrete types fit values and stable collaborators within an ownership boundary. When contracts express actual needs, live in the right modules, and are wired at the Composition Root, Java and Spring can support swapping implementations without turning the entire codebase into an unnecessary web of interfaces.
