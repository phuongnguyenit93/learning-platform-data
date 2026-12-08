# Distinguishing Domain Services from Application Services and Infrastructure Services

In DDD, the word “service” appears in many places across an architecture. A class might be named `PricingService`, `PlaceOrderService`, or `PaymentGatewayAdapter`, yet the `Service` suffix does not indicate its true responsibility. What matters is what kind of problem the class solves: a business rule, an application use case, or a technical operation with an external system.

The three roles to distinguish are:

- **Domain Service:** represents a meaningful business rule or behavior in the model that does not naturally belong to a specific Entity or Value Object.
- **Application Service:** orchestrates a use case, invoking domain objects and integration ports in the proper sequence.
- **Infrastructure Service:** provides or implements technical capabilities such as persistence, messaging, calling external APIs, reading the system clock, or sending emails.

When responsibilities are placed correctly, the domain model focuses on business logic, the application layer coordinates work, and the infrastructure layer handles technical details. Mixing the three roles scatters rules, bloats service classes, and causes technology changes to trigger business changes.

Terminology note: Domain Service and Application Service are standard responsibility classifications in DDD. “Infrastructure Service” here describes the role of an infrastructure-layer component; it is not a tactical design pattern strictly symmetrical with the other two service types.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish Domain Services, Application Services, and Infrastructure Services based on responsibility.
- Identify which rules belong to an Entity/Value Object and which suit a Domain Service.
- Explain the orchestration role of an Application Service in a use case.
- Recognize technical operations that belong to an Infrastructure Service or adapter.
- Understand dependency direction across domain, application, and infrastructure.
- Design Java/Spring examples with clear responsibility boundaries.
- Avoid mistakes such as putting business rules in controllers, turning a Domain Service into an orchestrator, or letting Infrastructure decide domain policies.

## 1. Why Distinguish Service Types?

A sales system may need to calculate an order's price, accept an order placement request, persist the order to a database, and send a payment request to a provider. These tasks appear together in a single business journey, yet their natures differ.

- “Which membership tier receives which discount rate?” is a question about business policy.
- “When a customer places an order, in what order should we load the cart, calculate the price, create the order, save it, and emit an event?” is a question about use case orchestration.
- “How do we persist data using JPA or send an HTTPS request to a payment gateway?” is a technical question.

Do not place everything into a single `OrderService` simply because they all relate to orders. Class names may look similar across projects, but responsibility and architectural placement must be determined by the substance of the work.

### Look at the Decision the Class Is Making

A helpful way to classify is to ask:

1. Is the class deciding what is true or permitted according to the business? This is usually a domain model responsibility.
2. Is the class deciding which steps make up a use case, which objects to call, and how it finishes? This is usually an application layer responsibility.
3. Is the class deciding how to connect, store data, translate protocols, or use a library? This is usually an infrastructure layer responsibility.

A single use case may require all three roles. They collaborate with each other, but should not take over one another's responsibilities.

## 2. Domain Service: Behavior or Policy Belonging to the Domain

A Domain Service represents a meaningful business behavior that does not naturally belong to a specific Entity or Value Object. It is typically used when a rule:

- Involves multiple domain concepts.
- Has no single object suited to own the behavior.
- Needs a clear name in the Ubiquitous Language.
- Should not be placed into an application service simply because the first use case needs it.

For example, a pricing policy might consider membership tier, total cart value, promotional campaigns, and the effective date. If this rule is a Pricing capability in the sales domain and does not belong solely to an `Order` or `Product`, a `PricingService` may be appropriate.

A Domain Service focuses on business meaning. It should not know which controller called it, which endpoint is running, which database table is used, or which payment provider is integrated.

### Do Not Create a Domain Service When Behavior Belongs to an Entity or Value Object

Before creating a service, ask whether the behavior belongs to an existing domain object.

Examples:

- `order.confirm()` usually belongs to `Order` because `Order` holds state and protects confirmation conditions.
- `money.add(other)` belongs to `Money` because addition is a natural behavior of a monetary value.
- A pricing policy combining multiple factors may belong to a Pricing Domain Service.
- A workflow that loads `Order`, saves `Order`, and publishes a message usually belongs to an Application Service.

Creating an `OrderDomainService` for every operation involving `Order` turns Entities into data bags and strips rules of their natural owner.

### Common Characteristics

A Domain Service typically holds no domain state of its own and can be designed to be stateless. Inputs and outputs should be domain concepts such as Entities, Value Objects, enums, or business result types. It may use other Domain Services or appropriate abstractions, but does not depend on infrastructure implementation details.

A Domain Service does not necessarily have to be a class with a `Service` suffix. In some models, a function or policy object is clear enough. The goal is to express domain responsibility, not to increase class count.

## 3. Application Service: Orchestrating a Use Case

An Application Service provides the entry point for an application operation, such as `PlaceOrder`, `CancelOrder`, or `ChangeShippingAddress`. It coordinates components to complete the use case:

1. Receives a command or input data from an external adapter.
2. Checks application-level conditions such as access permissions or workflow state.
3. Loads Aggregates via Repositories.
4. Invokes behaviors on Entities, Value Objects, or Domain Services.
5. Persists changes within an appropriate transaction boundary.
6. Requests event emission or performs necessary integration steps.
7. Returns an appropriate result to the calling adapter.

An Application Service knows what the use case needs to coordinate, but should not become the home for all business rules. It can check that the request is authenticated, that the user has permission to invoke the operation, or that the use case is at the appropriate step. Decisions such as whether an order can be confirmed or what discount is valid should be protected in the domain model or a domain policy.

### An Application Service Is Not a Domain Service

Both types of services may be called within the same use case, yet they answer two different questions.

- Domain Service answers: “According to business policy, what is this result?”
- Application Service answers: “To fulfill this request, what steps does the application need to coordinate?”

For example, `PricingService` calculates a quote according to policy. `PlaceOrderService` loads the required data, calls `PricingService`, creates `Order`, saves the Aggregate, and coordinates subsequent steps.

### Application Services Are Usually Stateless

An Application Service typically does not retain long-lived business state across requests. State that needs to be persisted belongs to an Aggregate or a dedicated process model. An Application Service can receive dependencies through its constructor, such as Repositories, Domain Services, a Unit of Work, or integration ports.

It may define a transaction boundary or use a framework annotation to request a transaction. This is an application orchestration detail; transactions should not turn an Application Service into the place where all domain rules are executed.

## 4. Infrastructure Service: Providing Technical Capabilities

An Infrastructure Service provides technical details so the application can interact with the outside world or with a persistence mechanism. Examples:

- A Repository implementation using JPA, JDBC, or a database client.
- An adapter that sends emails or SMS.
- A client calling payment or shipping APIs.
- An adapter publishing messages to a broker.
- A component reading system time or generating random numbers.
- An adapter storing files, encrypting data, or accessing object storage.

An Infrastructure Service answers the question “how do we perform this technical operation?”. It should not decide business policies on its own.

For example, a payment gateway returns the code `DECLINED`. The adapter can translate that technical code into a standard result such as `PaymentRejected` or `PaymentUnavailable`. However, the policy on whether an order may continue when payment is declined, whether it may be retried, or whether reservations must be canceled belongs to the application/domain workflow.

### Infrastructure Typically Implements Ports

The application or domain layer can define interfaces expressing what the system needs, while infrastructure provides concrete implementations.

For example, the application layer needs a `PaymentGateway` to request a payment. Infrastructure can implement that interface using provider A's REST client. When switching providers, the implementation can change while the use case continues calling the same port.

This dependency direction keeps the business model from being locked into a specific framework or provider.

## 5. Comparing the Three Roles

| Criterion | Domain Service | Application Service | Infrastructure Service |
| --- | --- | --- | --- |
| Focus | Business rules or behavior | Use case orchestration | Technical capability |
| Question | What does the business decide? | What steps need to be performed? | Which technology is used to execute it? |
| Input/output | Domain concepts, business outcomes | Commands, IDs, use case results | Technical requests/responses, persistence data |
| Typical dependencies | Entities, Value Objects, policies, and suitable abstractions | Domain model, repositories/ports, transaction abstractions | Frameworks, databases, brokers, HTTP clients, provider SDKs |
| Contains domain rules? | Yes, when rules do not naturally belong to an Entity/Value Object | Should orchestrate and call the owners of the rules | Should not decide domain rules on its own |
| Examples | `PricingService`, `CreditAssessmentService` | `PlaceOrderService`, `CancelOrderService` | `JpaOrderRepository`, `PaymentGatewayAdapter` |
| Testing focus | Rule outcomes with domain data | Use case sequence and coordination | Technical interaction and external contracts |

Do not classify solely by name or annotation. In Spring, `@Service` is a stereotype for registering a bean; it does not turn a class into a Domain Service or an Application Service. The package, dependencies, and actual responsibilities reveal its architectural role.

## 6. End-to-End Example: Placing an Order and Calculating Price

Suppose a store applies a discount policy based on membership tier and order value. When a customer places an order, the application needs to calculate the price, create the order, and save the result. If the customer pays online, the application also needs to call a payment gateway.

Responsibilities can be divided as follows:

| Component | Responsibility |
| --- | --- |
| `PricingService` (Domain) | Calculates the discount according to membership policy and order value |
| `Order` (Domain Entity/Aggregate) | Protects order state and line items |
| `PlaceOrderService` (Application) | Loads data, invokes pricing, creates and saves the order, orchestrates the use case |
| `OrderRepository` (Port) | Declares how the application retrieves/persists `Order` |
| `JpaOrderRepository` (Infrastructure) | Performs persistence using JPA |
| `PaymentGateway` (Port) | Declares the capability to request payment |
| `ExternalPaymentGateway` (Infrastructure) | Calls the provider API and translates responses |

### Domain Service Calculating Price by Policy

The example below uses Value Objects and a policy to express a domain rule. Data types are simplified to focus on responsibility:

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency must match");
        }
        return new Money(amount.add(other.amount), currency);
    }

    public Money subtract(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency must match");
        }
        return new Money(amount.subtract(other.amount), currency);
    }

    public Money multiply(BigDecimal factor) {
        return new Money(amount.multiply(factor), currency);
    }
}

public enum CustomerTier {
    STANDARD, SILVER, GOLD
}

public record PriceQuote(
    Money subtotal,
    Money discount,
    Money total
) {}

public interface DiscountPolicy {
    Money discountFor(CustomerTier tier, Money subtotal);
}

public final class PricingService {
    private final DiscountPolicy discountPolicy;

    public PricingService(DiscountPolicy discountPolicy) {
        this.discountPolicy = discountPolicy;
    }

    public PriceQuote quote(CustomerTier tier, Money subtotal) {
        Money discount = discountPolicy.discountFor(tier, subtotal);
        if (!subtotal.currency().equals(discount.currency())) {
            throw new IllegalArgumentException("Discount currency must match subtotal");
        }
        if (discount.amount().signum() < 0
                || discount.amount().compareTo(subtotal.amount()) > 0) {
            throw new IllegalArgumentException("Invalid discount");
        }
        return new PriceQuote(
            subtotal,
            discount,
            subtotal.subtract(discount)
        );
    }
}
```

`PricingService` performs a calculation with business meaning. It does not load customers from the database, save orders, or call a payment gateway. `DiscountPolicy` is an abstraction for the discount policy; the policy implementation should also be placed appropriately according to how policies are configured or changed.

If a discount rule is simply a natural behavior of a single domain object and does not require coordinating multiple concepts, place it on that object instead of creating a service. The example above assumes pricing policy is an independent capability used across multiple order types or use cases.

### Application Service Orchestrating Order Placement

The Application Service coordinates the steps to complete the use case. Simplified example:

```java
public final class PlaceOrderService {
    private final CartRepository carts;
    private final CustomerRepository customers;
    private final OrderRepository orders;
    private final PricingService pricing;
    private final OrderFactory orderFactory;

    public PlaceOrderService(
        CartRepository carts,
        CustomerRepository customers,
        OrderRepository orders,
        PricingService pricing,
        OrderFactory orderFactory
    ) {
        this.carts = carts;
        this.customers = customers;
        this.orders = orders;
        this.pricing = pricing;
        this.orderFactory = orderFactory;
    }

    public OrderId place(PlaceOrderCommand command) {
        Cart cart = carts.findById(command.cartId())
            .orElseThrow(() -> new IllegalArgumentException("Cart not found"));

        Customer customer = customers.findById(command.customerId())
            .orElseThrow(() -> new IllegalArgumentException("Customer not found"));

        Money subtotal = cart.subtotal();
        PriceQuote quote = pricing.quote(customer.tier(), subtotal);

        Order order = orderFactory.createFrom(cart, customer, quote);
        orders.save(order);

        return order.id();
    }
}
```

`PlaceOrderService` orchestrates the use case: it loads data, calls `PricingService`, asks the factory to create `Order`, and saves the Aggregate. Rules such as whether an order can be confirmed or whether a line item has a valid quantity still need to be protected in the domain model. The example does not show full transaction handling, permission checks, expired cart handling, or inventory processing; those steps must be added according to the actual use case.

### Infrastructure Adapter Calling the Payment Provider

The application layer can define a port:

```java
public interface PaymentGateway {
    PaymentResult authorize(PaymentRequest request);
}
```

Infrastructure implements the port using a specific API:

```java
public final class ExternalPaymentGateway implements PaymentGateway {
    private final ProviderHttpClient client;

    public ExternalPaymentGateway(ProviderHttpClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        ProviderResponse response = client.authorize(
            request.reference(),
            request.amount(),
            request.currency()
        );

        return switch (response.status()) {
            case "APPROVED" -> PaymentResult.approved(response.transactionId());
            case "DECLINED" -> PaymentResult.rejected(response.reasonCode());
            default -> PaymentResult.unavailable();
        };
    }
}
```

The adapter knows the provider's protocol, field names, and response codes. It translates those details into result types understood by the application layer. Business decisions following the payment result belong to the use case or an appropriate domain policy.

## 7. Dependency Direction Across Layers

A layered architecture commonly separates responsibilities into Presentation, Application, Domain, and Infrastructure. Specific structures may vary, but the essential principle is that infrastructure details must not dictate the domain model.

```mermaid
flowchart TB
    P["Presentation / API / UI"]
    A["Application Layer<br/>Use case orchestration"]
    D["Domain Layer<br/>Entities, Value Objects, Domain Services"]
    I["Infrastructure Layer<br/>JPA, HTTP, Messaging, Email"]
    P --> A
    A --> D
    A -->|"Uses ports / abstractions"| I
    I -.->|"Implements ports defined inward"| A
```

The diagram emphasizes that the application layer invokes the domain model to execute rules and uses abstractions for persistence or integration. Infrastructure provides implementations for those abstractions. Depending on organization, ports may be declared in the application or domain layer; what matters is that the domain model does not depend on concrete implementations.

Some practical guidelines:

- Domain does not import controllers, Spring Web, JPA `EntityManager`, or vendor SDKs.
- Application does not write raw SQL itself or depend directly on a specific HTTP client.
- Infrastructure may depend on domain/application types to implement adapters.
- Interfaces/ports should express the caller's needs rather than mirroring the provider's API verbatim.
- Mapping between external DTOs and domain types is performed at the appropriate boundary.

## 8. Placing Classes in the Right Role

Several questions help decide where a class belongs:

### Is It a Domain Service?

- Does the class express a policy or behavior recognized by domain experts?
- Does the rule involve multiple Entities/Value Objects or not naturally belong to any single object?
- Can the class operate using domain concepts without knowing HTTP, SQL, frameworks, or providers?
- If the policy changes, would domain experts consider it a domain change?

If the answers are mostly yes, a Domain Service may fit. If the behavior naturally belongs to an Entity or Value Object, place it there.

### Is It an Application Service?

- Does the class represent a use case or application operation?
- Does it load Aggregates, invoke domain behaviors, save results, and coordinate steps?
- Does it define transactions or handle application-level workflow?
- Can it be called from multiple adapters such as REST, a message handler, or a CLI?

If yes, it is usually an Application Service. It should stay thin on business logic: coordinating responsible objects instead of owning domain rules itself.

### Is It an Infrastructure Service?

- Does the class communicate with a database, message broker, filesystem, clock, email, or external API?
- Does it depend on SDKs, frameworks, protocols, or environment configuration?
- Can the implementation be swapped without changing business policies?

If yes, the class usually belongs to infrastructure or an adapter. Name it after the technical capability or system it connects to, while keeping the inner contract stable.

## 9. Easily Confused Cases

### Checking Access Permissions

Verifying login identity and endpoint permissions usually belongs to presentation/application security. However, a rule such as “only the contract owner may modify terms” has business meaning and may need to be protected in the domain model. A use case may perform both application permission checks and business ownership checks.

### Sending Email After Order Confirmation

Deciding that an order is confirmed is business logic, usually expressed through state and a Domain Event. Rendering templates and calling SMTP or an email provider are infrastructure. The application layer or an event handler coordinates sending notifications according to application policy.

### Reading the Current Time

Fetching time from the operating system is an infrastructure detail. However, deciding that “an order placed before the 17:00 business-day cutoff” is a business rule. You can define a `Clock` port to test time and have the domain policy work with a passed-in timestamp. Separate the source of time from the rule using that time.

### Querying Data

Loading an Aggregate via a Repository is an application orchestration step, while JPA/SQL is an infrastructure implementation. If a business calculation or decision needs data from a repository, consider whether it truly belongs in a Domain Service or whether the application service should prepare the data and pass it in. Do not let a Domain Service become an arbitrary query orchestrator.

### Transactions and Retries

Transaction boundaries are usually coordinated by the application layer via abstractions or frameworks. Retrying a provider call is usually an infrastructure technique, though the number of attempts, deadlines, or conditions allowing a retry may be influenced by business policy. Distinguish the retry mechanism from the business decision of whether to continue.

## 10. Common Mistakes

- **Putting everything into one Service:** a large class that calculates prices, persists data, sends emails, and calls APIs obscures responsibilities.
- **Putting domain rules into an Application Service:** rules may be duplicated when new use cases or adapters are added.
- **Turning a Domain Service into an Application Service:** if a class mainly loads repositories, opens transactions, and coordinates multiple steps, it is doing application work.
- **Letting a Domain Service depend on frameworks or providers:** the domain model becomes locked to implementation details.
- **Putting business decisions into Infrastructure:** provider status codes or database structures should not decide domain policies on their own.
- **Creating a Domain Service for every behavior:** Entities and Value Objects become passive data structures.
- **Using `@Service` as a classification criterion:** the Spring annotation only registers a bean; it does not define a DDD role.
- **Using generic names:** `CommonService`, `Manager`, or `Processor` hide intent and responsibility.
- **Letting an Application Service return Entities directly to APIs:** this can leak the internal model; adapters should convert to appropriate response DTOs.
- **Defining ports after the provider's API:** the application becomes coupled to the external system's language and structure.

## 11. Testing by Service Type

The three roles have different testing focuses:

| Type | Appropriate Testing Approach | What to Verify |
| --- | --- | --- |
| Domain Service | Unit tests with Entities/Value Objects and stubbed policies | Business outcomes, boundaries, and invalid cases |
| Application Service | Unit tests with fake or mock Repositories/ports | Correct orchestration order, calling the right domain behaviors, and saving results |
| Infrastructure Service | Integration/contract tests with database, broker, or provider sandbox | Mapping, protocols, timeouts, errors, and integration contracts |

A Domain Service should be testable without starting Spring or a database if the rules do not depend on those components. An Application Service needs tests for the use case flow and behavior when a dependency returns an error. An Infrastructure Adapter needs tests for actual interaction or contracts with the technology used.

Do not mock every domain object in a Domain Service unit test to the point where you only verify method calls. Use meaningful domain data to verify the outcome of the rule.

## 12. Process for Classifying a New Service Class

When creating a service, follow this sequence:

1. Write a one-sentence description of its responsibility in concrete business or technical language.
2. Identify which decision the class owns: a business decision, use case orchestration, or a technical operation.
3. Check whether the behavior can naturally sit on an existing Entity or Value Object.
4. If it is a domain rule not belonging to a specific object, design a Domain Service with domain inputs/outputs.
5. If it is use case orchestration, design an Application Service and keep it focused on workflow sequence.
6. If it is technical communication, place the implementation in Infrastructure and provide an appropriate port for the inside.
7. Check dependencies to ensure the domain does not depend on frameworks or providers.
8. Write tests aligned with the class's role.
9. Review its name, package, and API so others can recognize its responsibility at a glance.

Review checklist:

- [ ] Does the class have one primary responsibility that can be clearly stated?
- [ ] Are business rules placed in the Domain Model or an appropriate Domain Service?
- [ ] Does the Application Service primarily orchestrate the use case?
- [ ] Are technical details placed behind appropriate ports/adapters?
- [ ] Is the Domain independent of specific frameworks, databases, or providers?
- [ ] Does the class name express meaning rather than just implementation?
- [ ] Do tests verify the class's actual responsibility?
- [ ] Can the provider or persistence implementation be changed without altering domain rules?

## Conclusion

Domain Services, Application Services, and Infrastructure Services can all participate in the same use case, yet they address three distinct kinds of responsibilities. A Domain Service expresses a business rule or behavior that does not naturally belong to an Entity or Value Object. An Application Service orchestrates the steps to complete a use case. An Infrastructure Service performs technical capabilities and integrates with external systems.

Start by identifying what decision the class is making. Place rules in the domain model, place use case sequencing in the application layer, and place technology details in the infrastructure layer. When boundaries are clear, business policies are easy to test, use cases are easy to read, and the system can change technology without distorting the domain model.
