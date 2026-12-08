# Only Renaming Classes to Follow DDD While Keeping All Rules Outside the Model

A common mistake when applying Domain-Driven Design (DDD) is renaming existing classes to architecturally sound names such as `OrderDomainService`, `CustomerAggregate`, `OrderRepository`, or `PaymentEntity`, while the way the system executes business logic remains unchanged. Controllers still check state, services still read and write individual fields, helpers still calculate amounts, and entities remain mere data bags with getters and setters.

New names do not create a domain model by themselves. DDD requires the development team to translate business understanding into a shared language and code structures capable of protecting those rules. A class only truly becomes an Aggregate when it owns an identity, a consistency boundary, and behavior that protects the appropriate invariants. A Domain Service must contain domain rules that do not naturally belong to an Entity or Value Object. An Application Service orchestrates use cases; repositories save and load aggregates; infrastructure handles technical communication.

This lesson explains how to recognize the "rename-only" mistake, why it often produces an Anemic Domain Model, how to redistribute rules to the right places, and how to refactor incrementally while preserving running behavior. The running example uses the order confirmation flow.

## After This Lesson

You will be able to:

- Distinguish renaming classes from making real changes in the domain model.
- Recognize an Anemic Domain Model and procedural business logic.
- Spot a fake Domain Service that is merely a renamed application service or utility.
- Determine whether a rule belongs in a Value Object, Entity/Aggregate, Domain Service, or Application Service.
- Place invariants inside the right boundaries without cramming all logic into an Aggregate.
- Separate persistence orchestration, transactions, and side effects from domain behavior.
- Use Ubiquitous Language and bounded contexts to choose names, responsibilities, and scope.
- Write tests that prove behavior has moved into the model.
- Refactor step by step, keeping compatibility seams and removing legacy logic paths.

## 1. Renaming Is Not Modeling

Suppose a system has an `OrderService` class. The team decides to rename it to `OrderDomainService` because they are adopting DDD. Yet after the rename:

- The class still loads data via a repository.
- It still checks every state with scattered `if` statements.
- It still calls setters to mutate individual fields.
- It still calculates totals, discounts, and taxes itself.
- It still calls an HTTP client or sends emails.
- The `Order` entity still holds only data.

The class name changed, but rule ownership and how state changes remain identical. This is a vocabulary change, not a model change.

| Surface Change | Real Model Change |
| --- | --- |
| `OrderService` renamed to `OrderDomainService` | Determine which rules belong to Order, which are domain policies, and which merely orchestrate the use case. |
| `OrderRow` renamed to `OrderAggregate` | The Aggregate protects invariants and only allows state changes through valid behavior. |
| `OrderDao` renamed to `OrderRepository` | The Repository loads/saves aggregates by identity rather than just providing CRUD for every table. |
| Moving classes into a `domain` package | Domain code is genuinely independent of frameworks, databases, HTTP, and messaging. |
| Changing `status = "CONFIRMED"` to `order.setStatus(CONFIRMED)` | Calling `order.confirm(...)`, which checks conditions and performs the state transition. |

### Diagnostic Questions

Do not ask only "does this class have a DDD name yet?". Ask:

1. Which business rules are owned by this class?
2. Who can change the object's state?
3. Is there any code path that bypasses that rule?
4. If an invariant is violated, can the object be created or saved in an invalid state?
5. Does the class depend on a database, framework, or external system for technical reasons?
6. Do the name and behavior match how domain experts talk about this concept?

If you cannot answer those questions, renaming alone is not enough to conclude the design follows DDD.

## 2. Anemic Domain Model: Entities Reduced to Data

An Anemic Domain Model is a model in which Entities and Value Objects mainly hold data, while business rules reside in external procedural services. Classes may carry very nice domain names, yet domain behavior is not co-located with the state and invariants it owns.

For example:

~~~java
public class Order {
    private OrderId id;
    private OrderStatus status;
    private List<OrderLine> lines;
    private Instant confirmedAt;

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public List<OrderLine> getLines() {
        return lines;
    }

    public void setConfirmedAt(Instant confirmedAt) {
        this.confirmedAt = confirmedAt;
    }
}
~~~

The `Order` class cannot protect the confirmation rule on its own. Any caller with a reference can set the status to CONFIRMED, even when the order is empty or already cancelled.

The rules are pushed outside:

~~~java
public class OrderDomainService {
    private final OrderRepository orders;
    private final Clock clock;

    public void confirm(OrderId id) {
        Order order = orders.findById(id).orElseThrow();

        if (order.getStatus() != OrderStatus.ACCEPTED) {
            throw new IllegalStateException("Cannot confirm");
        }
        if (order.getLines().isEmpty()) {
            throw new IllegalStateException("Order is empty");
        }

        order.setStatus(OrderStatus.CONFIRMED);
        order.setConfirmedAt(clock.instant());
        orders.save(order);
    }
}
~~~

Renaming the service to `OrderDomainService` does not solve the problem. This class still orchestrates the repository and updates state on behalf of the aggregate. It is performing an application service's responsibility, while the domain object stays anemic.

### Why Does an Anemic Model Cause Difficulty?

- Rules become scattered when multiple services operate on the same Entity.
- Each caller can check conditions in a different way.
- Setters permit invalid states.
- It is hard to know which states of an object are valid.
- Tests must set up multiple services and mock dependencies just to verify a simple rule.
- Business changes may require edits in many places.
- Code fails to express the language used by domain experts.

Not every application with services is an Anemic Domain Model. Application Services are necessary components. The problem arises when external services decide and enforce rules that belong to domain objects.

## 3. Fake Domain Service: Renaming an Application Service or Utility

A Domain Service is the place for a meaningful business rule in the domain that does not naturally belong to a specific Entity or Value Object. It is usually stateless and named after a business action or policy.

A class does not become a Domain Service just because its name contains the word Domain.

Consider the class below:

~~~java
@Service
public class OrderDomainService {
    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final PaymentGateway paymentGateway;
    private final EmailClient emailClient;

    @Transactional
    public void placeOrder(PlaceOrder command) {
        Customer customer = customers.findById(command.customerId())
            .orElseThrow();
        Order order = new Order(command.orderId(), customer.id());
        order.addLines(command.lines());
        orders.save(order);
        paymentGateway.authorize(order.total());
        emailClient.sendOrderReceived(customer.email(), order.id());
    }
}
~~~

This class orchestrates a use case, manages a transaction, accesses repositories, and calls external systems. Those are responsibilities of an Application Service/Command Handler. Placing it in a domain package or adding the DomainService suffix does not change its nature.

### What Does a Real Domain Service Look Like?

For example, a pricing policy may depend on customer, product, and date, without belonging exclusively to a single OrderLine:

~~~java
public final class OrderPricingPolicy {
    public Money calculateUnitPrice(
        Product product,
        CustomerPricingProfile customer,
        PricingDate date
    ) {
        Money basePrice = product.listPrice();
        DiscountRate rate = customer.discountFor(product.category(), date);
        return basePrice.apply(rate);
    }
}
~~~

This is a conceptual example: the policy coordinates multiple domain facts and returns a domain result. It does not load data, open transactions, send emails, or write to a database. An Application Service can load the required objects or data and then invoke the policy.

A Domain Service may need an abstraction to access domain information in some designs, but it should not turn into a dumping ground for every repository, transaction, and technical integration. Consider whether the rule can accept input values already loaded by the application layer.

## 4. Assigning Responsibilities According to Proper DDD Concepts

A good model does not mean moving all code into Entities. Each kind of object has its own responsibility.

| Component | Owns Responsibility | Should Not Become |
| --- | --- | --- |
| Value Object | Validity, operations, and intrinsic rules of a value | A DTO by another name with no semantics |
| Entity | Behavior tied to the entity's identity and lifecycle | A row with public setters for every field |
| Aggregate Root | Invariants that must remain consistent within the aggregate boundary and the entry point for changes | A huge object graph cramming everything into one transaction |
| Domain Service | Domain rules that do not naturally belong to a single Entity/Value Object | A renamed Application Service or catch-all utility |
| Application Service | Use case orchestration, transactions, authorization, and ports | The place holding every business decision |
| Repository | Loading/saving aggregates by identity | Arbitrary CRUD DAO for every table in the domain model |
| Infrastructure Adapter | Database, HTTP, broker, email, and framework concerns | The place deciding domain rules |

### Intrinsic Rules of a Value Object

For example, `Money` can validate currency when adding:

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new CurrencyMismatchException(currency, other.currency);
        }
        return new Money(amount.add(other.amount), currency);
    }
}
~~~

There is no need for a `MoneyDomainService` just to add two `Money` instances. The rule belongs to the `Money` concept itself.

### State-Dependent Behavior Belongs to Entity/Aggregate

Order decides whether it can be confirmed. Callers should not read the status themselves and then assign a new status directly.

### Rules Combining Multiple Objects Can Belong to a Domain Service

A shipping fee policy based on zone, weight, and delivery method may not belong exclusively to Order or Address. A Domain Service/policy can be the right home if it is genuinely a business rule.

### Use Case Orchestration Belongs to the Application Service

The Application Service loads the aggregate, checks permissions, invokes behavior, saves changes, and records to the outbox. It does not need to know the details of every invariant already protected by the aggregate.

## 5. Before-and-After Example: Order Confirmation

### Before: Business Logic Lives Outside the Model

~~~java
@Service
public class OrderDomainService {
    private final OrderRepository orders;
    private final Clock clock;

    @Transactional
    public void confirm(OrderId id) {
        Order order = orders.findById(id).orElseThrow();

        if (order.getStatus() == OrderStatus.CANCELLED) {
            throw new IllegalStateException("Cancelled order");
        }
        if (order.getStatus() != OrderStatus.ACCEPTED) {
            throw new IllegalStateException("Unexpected status");
        }
        if (order.getLines().isEmpty()) {
            throw new IllegalStateException("Empty order");
        }

        order.setStatus(OrderStatus.CONFIRMED);
        order.setConfirmedAt(clock.instant());
        orders.save(order);
    }
}
~~~

Issues:

- The name `OrderDomainService` misleads about its responsibility.
- The service must know internal status details and Order structure.
- Any caller can bypass the service and call setters.
- Rules can be duplicated across APIs, batch jobs, or message consumers.
- The object does not protect its own invariants.

### After: The Aggregate Owns Behavior

~~~java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;
    private Instant confirmedAt;
    private final List<DomainEvent> events = new ArrayList<>();

    public void confirm(Instant now) {
        if (status != OrderStatus.ACCEPTED) {
            throw new OrderCannotBeConfirmedException(id, status);
        }
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeConfirmedException(id);
        }

        status = OrderStatus.CONFIRMED;
        confirmedAt = Objects.requireNonNull(now);
        events.add(new OrderConfirmed(id, now));
    }

    public OrderStatus status() {
        return status;
    }

    public List<DomainEvent> pullEvents() {
        List<DomainEvent> pending = List.copyOf(events);
        events.clear();
        return pending;
    }
}
~~~

This example omits constructors and collection policies for brevity. In production code, do not expose mutable collections externally; methods for adding/removing lines must also protect their corresponding invariants. Reconstructing an aggregate from persistence requires a controlled reconstitution path.

### Application Service Orchestrates the Use Case

~~~java
@Service
public class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final OrderAccessPolicy accessPolicy;
    private final IntegrationEventOutbox outbox;
    private final Clock clock;

    @Transactional
    public void handle(ConfirmOrder command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        accessPolicy.ensureCanConfirm(command.actorId(), order);
        order.confirm(clock.instant());
        orders.save(order);
        outbox.append(IntegrationEvents.from(order.pullEvents()));
    }
}
~~~

The Application Service is responsible for orchestration and transactions. The Aggregate protects state-transition rules. The outbox records integration messages in the same transaction for the publisher to process after commit. The authorization policy checks whether the actor has permission on the resource; that is not an intrinsic invariant of Order.

### Flow After Refactoring

~~~mermaid
flowchart TD
    A[HTTP / Message / Scheduler Adapter]
    B[ConfirmOrderHandler]
    C[OrderRepository]
    D[Order Aggregate]
    E[Order.confirm]
    F[Save Order]
    G[Append Outbox]
    H[(Database Transaction)]
    I[Outbox Publisher]
    J[External Consumers]
    A --> B
    B --> C --> D --> E
    E --> F --> H
    B --> G --> H
    H --> I --> J
~~~

## 6. Do Not Move Every Rule Into the Aggregate

Once anemic entities are recognized, an extreme reaction is to push all logic into the Aggregate Root. That easily produces oversized aggregates, dependencies on many services, and long-running transactions.

Distinguish between:

- Invariants that must hold immediately after every transaction within the aggregate boundary.
- Intrinsic rules of a Value Object.
- Domain policies spanning multiple concepts.
- Coordination across multiple aggregates or bounded contexts.
- Access permissions, communication, and technical side effects.

### Example: Calculating Order Pricing

An Order can own adding/removing lines and computing the subtotal from its lines. However, current list prices may be managed by Product Catalog, customer-segment discounts by Pricing Context, and taxes depending on address and laws at order placement time.

Do not let Order make HTTP calls to Catalog, Customer, or Tax services. The Application Service fetches needed data through ports; a pricing policy calculates according to domain rules; Order retains the finalized snapshot/price and protects order invariants.

### Example: Inventory and Orders

Order should not directly modify stock quantities in another aggregate. If reserving stock is a use case belonging to Inventory Context, send a command/reservation request to that context and handle the result under the appropriate consistency workflow. Do not build a giant object graph just to keep everything in a single transaction.

### Signs an Aggregate Is Growing Too Large

- Every command requires loading many unrelated objects.
- A small change causes locks or conflicts across lots of data.
- Multiple teams must edit the same aggregate.
- The aggregate calls multiple external services directly.
- The consistency rule actually only needs eventual consistency between contexts.
- Testing a simple behavior requires constructing a massive object graph.

## 7. Distinguishing Domain Service from Application Service by Responsibility Questions

Both types of services might have a method named `calculate` or `confirm`, yet their purposes differ.

| Question | Domain Service | Application Service |
| --- | --- | --- |
| What does it represent? | A business rule/policy | A system use case |
| Can it be phrased in expert language? | Yes | Yes, but usually as an operational goal |
| Should it depend on HTTP, ORM, broker? | No | Not directly; uses ports/adapters |
| Does it orchestrate repositories and transactions? | Usually no | Yes |
| Can it call Entity/Value Object behavior? | Yes | Yes |
| What is its primary outcome? | A domain result or decision | Use case completed, rejected, or pending |

Examples:

- `OrderPricingPolicy.calculate(...)`: Domain Service if the rule does not naturally belong to a single object.
- `ConfirmOrderHandler.handle(...)`: Application Service orchestrating order confirmation.
- `Order.confirm(...)`: Aggregate domain behavior.
- `OrderRepository.findById(...)`: persistence abstraction.

### Do Not Use a Domain Service as a "Catch-All Bucket"

If a class has dozens of methods for creating, editing, deleting, confirming, cancelling, sending emails, and exporting reports, it is likely bundling multiple unrelated use cases and policies. Split by actual behavior and responsibility, not just by entity name.

## 8. Ubiquitous Language and Bounded Context Determine the Model

DDD does not begin with choosing stereotype annotations. It begins with understanding the business and defining a model that makes sense within a bounded context.

The same word "Customer" can mean different things:

- In Sales Context: buyer, segment, commercial terms.
- In Support Context: support requester, ticket history, priority level.
- In Billing Context: party responsible for payment, tax ID, billing address.

Do not create a single shared `CustomerAggregate` across all contexts just because the class name is the same. Each context owns its own model and invariants, connected through contracts/ACL or a context map.

### Renaming Without Changing Language Is a Warning Sign

If classes still use technical terms like `DataRecord`, `Manager`, or `Processor` while the business has clearer concepts like `RefundRequest`, `CreditLimit`, or `DeliveryWindow`, the model does not yet reflect the Ubiquitous Language.

Conversely, do not rename wholesale using one context's vocabulary across another context. A term only has meaning when placed within the right boundary and agreed upon by team members.

### Responsibility Map Before Restructuring

For each rule, write down clearly:

| Rule | Owning Context | Enforcing Model | Orchestration Boundary |
| --- | --- | --- | --- |
| Order confirms only when ACCEPTED and has lines | Order Management | Order Aggregate | ConfirmOrderHandler |
| Two Money values must share currency when added | Context owning money math | That context's Money Value Object | Caller using addition |
| Price by segment and time | Pricing | Pricing Policy/Domain Service | Quote/PlaceOrder handler |
| Actor is authorized to confirm order | Security/Authorization policy | Access policy | ConfirmOrderHandler |
| Write Integration Event after order commits | Order Management integration | Outbox record | ConfirmOrderHandler transaction |

### Subdomains Determine Modeling Investment

When dividing the system into subdomains, identify which parts are Core Domain, Supporting Subdomain, and Generic Subdomain. For the Core Domain, domain models and behaviors often create competitive advantage and warrant deep investment in language, invariants, and design. Supporting Subdomains need models clear enough to support specialized business processes. Generic Subdomains can use common solutions or off-the-shelf products where appropriate.

This helps avoid another form of "DDD-ifying": building Aggregates, Domain Services, and Value Objects for every module at the same level of complexity. A generic module like sending emails may only need an adapter and contract; core pricing rules require a behavior-rich domain model.

### Context Map Defines Rule Boundaries

If Order Management uses pricing information from Pricing Context, clearly define the upstream/downstream relationship and exchange contract. Order Management can store a snapshot of the price finalized at order placement; Pricing still owns the pricing calculation policy. Do not pull the entire Pricing Aggregate into Order just to avoid crossing a context boundary.

When upstream has a model unsuitable for downstream's language, an ACL can translate the contract. When downstream accepts the upstream model, a Conformist relationship can be chosen if that is a deliberate decision. What matters is that rule ownership is clear; renaming classes inside one context does not transfer business ownership from another context.

## 9. Repositories Are Not an Excuse for Anemic Domain Objects

A Repository is an abstraction for loading and saving aggregates. It should not become a home for business rules.

Avoid:

~~~java
orders.updateStatus(orderId, OrderStatus.CONFIRMED);
~~~

if that operation bypasses aggregate behavior and invariants.

Instead:

~~~java
Order order = orders.findById(orderId).orElseThrow();
order.confirm(clock.instant());
orders.save(order);
~~~

A Repository does not need to expose every column or setter. It provides the aggregate by identity and persists state after behavior has been executed.

### When Do Queries Not Need to Load an Aggregate?

A query displaying an order list can read projections/DTOs directly via a query service. DDD does not mandate that every read operation load an aggregate. What must be protected is that state-changing commands pass through the authoritative boundary and invariants are never bypassed.

### Avoid CRUD Repositories Masquerading as Domain Repositories

An interface named `OrderRepository` that offers `updateField`, `deleteLineRow`, and `setStatus` to arbitrary callers can still break the aggregate boundary. Design repository APIs around the aggregate lifecycle, not around database column lists.

## 10. Refactor Step by Step, Not Everything at Once

To fix the rename-only mistake, there is no need to rewrite the module. Move one valuable rule at a time and protect it with tests.

### Step 1: Inventory Existing Rules

Locate state checks, validations, calculations, field updates, and side effects sitting in controllers, services, mappers, or stored procedures. Speak with domain experts to determine which rules remain valid and which are bugs or historical exceptions.

### Step 2: Pick a Behavior with a Clear Boundary

For example: order confirmation. Identify initial status, line conditions, actor, timestamp, events, and outcomes when invalid.

### Step 3: Write Characterization and Behavior Tests

Capture current behavior before moving code. Then write domain tests expressing the desired rules:

~~~java
@Test
void confirmsAcceptedOrderWithLines() {
    Order order = acceptedOrderWithOneLine();
    Instant now = Instant.parse("2026-01-10T09:00:00Z");

    order.confirm(now);

    assertEquals(OrderStatus.CONFIRMED, order.status());
    assertEquals(now, order.confirmedAt());
    assertTrue(order.pullEvents().stream()
        .anyMatch(OrderConfirmed.class::isInstance));
}

@Test
void rejectsCancelledOrder() {
    Order order = cancelledOrder();

    assertThrows(
        OrderCannotBeConfirmedException.class,
        () -> order.confirm(Instant.now())
    );

    assertEquals(OrderStatus.CANCELLED, order.status());
}
~~~

Tests should construct aggregates via valid factories/test fixtures. Avoid opening setters solely so tests can construct arbitrary states.

### Step 4: Move Rules Into the Domain Object

Create business-named methods, keep state private, and do not expose public setters for fields protected by invariants.

### Step 5: Shrink the Old Service to Orchestration

The service is left with loading the aggregate, authorization, invoking behavior, saving changes, and recording to the outbox. If the old class executes a use case, rename it to Application Service/Command Handler to reflect its true responsibility.

### Step 6: Migrate All Callers

Find APIs, batch jobs, schedulers, consumers, and tests calling old setters or service methods. Migrate each group to the new behavior. Do not leave new callers using the domain method while old callers continue updating fields directly.

### Step 7: Delete the Legacy Logic Path

Once no callers remain, delete old setters/procedural methods and compatibility adapters. Keeping both ways of doing things leaves the rename-only mistake intact.

## 11. Protecting Boundaries with Architecture Tests

Unit tests prove behavior in specific cases. Architecture tests can guard dependency direction and prevent the domain layer from gradually depending on frameworks.

Example rules:

- The domain package does not depend on Spring, JPA, web frameworks, or messaging clients.
- Entities/Aggregates do not call repositories or HTTP clients.
- Controllers do not mutate aggregate state directly through setters.
- The application layer may depend on domain and ports.
- Infrastructure implements ports and depends on frameworks.

You can use ArchUnit or an equivalent tool to check package dependencies:

~~~java
@AnalyzeClasses(packages = "com.example.orders")
class DomainArchitectureTest {
    @ArchTest
    static final ArchRule domainMustNotDependOnSpring =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("org.springframework..");
}
~~~

This is a minimal rule example; projects need additional rules for JPA, web, broker, and other modules according to actual structure. Architecture tests do not prove domain behavior is correct, but they help prevent technical dependencies from leaking into the domain.

### Tests Should Not Force Every Class Into a Stereotype

There is no need to require every domain package to have a DomainService class. A domain model might only need Entities, Value Objects, and policies. Architecture tests should guard dependencies and boundaries, not enforce class counts or suffix names.

## 12. Testing After Moving Rules

After refactoring, verify both the domain and the use cases:

| Test Type | What to Verify |
| --- | --- |
| Value Object tests | Constructors/factories reject invalid data; equality and operations are correct. |
| Entity/Aggregate tests | Valid behaviors work, invalid behaviors are rejected, and invariants hold. |
| Domain Service tests | Domain policies return the right decisions for input combinations. |
| Application tests | Aggregate loading, authorization, transactions, and saving occur in proper order. |
| Repository integration tests | Reconstitution, mapping, and saving aggregates preserve invariants. |
| Architecture tests | Domain does not depend on infrastructure; boundaries are not bypassed. |
| Regression tests | APIs and existing callers preserve agreed contracts. |

### Test Invalid Paths

Do not test only the happy path. Try:

- Confirming a cancelled order.
- Confirming an already confirmed order.
- Confirming an order with no line items.
- Adding Money with different currencies.
- Updating an aggregate from a stale version.
- Unauthorized caller.
- Aggregate saved successfully while outbox fails.

Tests must verify that state is not partially modified when behavior is rejected or a transaction rolls back.

### Do Not Test by Asserting Method Names

Tests like `verify(orderDomainService).confirm(...)` do not prove the rule moved into Order. Verify state, exceptions, events, and invariants. Mocks can be useful for orchestration, but domain behavior should be tested directly on the model.

## 13. Signs the Refactoring Is Truly Complete

A move from procedural/anemic code to a domain model can be considered successful when:

- Important rules have a single clear owner.
- Entities/Aggregates cannot be arbitrarily forced into invalid states by callers via public setters.
- Method names express business actions.
- The domain model does not depend on databases or frameworks.
- Application Services are concise and focused on use case orchestration.
- Domain Services exist only when domain rules genuinely need them.
- Repositories operate at the aggregate level rather than exposing arbitrary CRUD.
- Legacy callers have been migrated or time-boxed behind isolation.
- Tests prove both valid and invalid behaviors.
- The team can explain the model using the same language as domain experts.

The goal is not reducing service line counts or increasing domain class counts. A model may have few classes yet be crystal clear, or many classes when the domain is truly complex. Quality lies in where rules are owned and how well invariants are protected.

## 14. Common Mistakes

- **Only renaming classes:** `OrderService` becomes `OrderDomainService`, yet responsibilities do not change.
- **Renaming entities while keeping public setters:** callers can still bypass domain behavior.
- **Putting all logic into a Domain Service:** creating a new procedural service with a DDD name.
- **Placing transactions and repositories in a Domain Service:** mixing use case orchestration with domain rules.
- **Creating Aggregates merely to wrap tables:** lacking meaningful invariants or behavior.
- **Moving all logic into an Aggregate:** oversized aggregates coupled to many contexts.
- **Creating Domain Services for every calculation:** stripping Value Objects or Entities of natural behavior.
- **Letting Controllers decide state:** the web layer becomes the owner of business logic.
- **Keeping two write paths:** one caller uses the new behavior while another still mutates fields directly.
- **Changing packages while keeping dependencies:** domain still depends on JPA, Spring, or HTTP.
- **Calling repositories from Entities:** the domain model orchestrates persistence itself.
- **Putting authorization into Entity invariants:** mixing actor access permissions with intrinsic aggregate state.
- **Ignoring bounded contexts:** sharing one model across business groups with different languages.
- **Tests checking only method calls:** failing to verify state and invariants.
- **Failing to delete legacy code:** new and old rules coexist, creating two sources of decisions.

## 15. Review Process for a Newly "DDD-ified" Class

When reviewing a pull request that renames classes or moves packages, follow this sequence:

1. **Compare before/after responsibilities:** does the class actually own a new rule?
2. **Locate where business decisions happen:** where do conditions and calculations live after the change?
3. **Check mutations:** are there still setters or repository methods allowing behavior to be bypassed?
4. **Check dependencies:** does domain import Spring/JPA/HTTP/broker?
5. **Check boundaries:** do transactions and orchestration live in the application layer?
6. **Check aggregates:** which invariants are protected inside the aggregate boundary?
7. **Check domain services:** does the rule genuinely not belong naturally to an Entity/Value Object?
8. **Check context:** do names and rules belong to the right bounded context?
9. **Check callers:** do all write paths go through authoritative behavior?
10. **Check tests:** do tests prove state transitions and invalid paths?
11. **Check legacy paths:** is old logic still running in parallel?
12. **Check evolvability:** how many places will future rule changes have to touch?

## Review Checklist

- [ ] Class names accurately reflect actual responsibilities.
- [ ] Renaming is accompanied by shifting rule ownership when needed.
- [ ] Entities/Aggregates own behavior tied to identity and state.
- [ ] Value Objects protect intrinsic rules and value-based equality.
- [ ] Domain Services contain only domain rules that do not naturally belong to Entities/Value Objects.
- [ ] Application Services orchestrate use cases, transactions, and ports.
- [ ] Repositories load/save aggregates instead of exposing arbitrary field updates.
- [ ] Infrastructure does not decide business invariants.
- [ ] There are no public setters for state that needs protection.
- [ ] All write callers go through authoritative behavior.
- [ ] The domain model belongs to the right bounded context and uses Ubiquitous Language.
- [ ] Tests cover success, rejection, and invariants.
- [ ] Architecture tests guard critical dependency directions.
- [ ] Two competing business implementations are no longer active.
- [ ] Legacy compatibility code has clear removal criteria.

## Conclusion

DDD is not about renaming a Service to Domain Service, renaming a DAO to Repository, or moving an Entity to a new package. A model only changes when business rules are placed where ownership belongs and every write path must respect those rules. Value Objects protect value validity; Entities/Aggregates protect behavior and invariants tied to identity; Domain Services hold domain policies that do not naturally belong to a single object; Application Services orchestrate use cases and transactions; Repositories and infrastructure handle persistence and integration. Refactor one rule at a time, test both valid and invalid states, migrate all callers, and remove legacy logic paths. Only then do DDD names reflect a model that can genuinely express and protect the business.
