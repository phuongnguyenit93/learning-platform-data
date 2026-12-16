# Adding an Interface for Every Class Without a Clear Isolation Goal

An interface is an important tool for defining collaboration contracts and separating consumers from implementations. However, creating an interface for every class out of habit can make a codebase more complex without reducing actual coupling. An interface that has only a single implementation, sits right next to its class, and forwards every method verbatim sometimes just adds another layer to read, name, configure, and test.

In loose-coupling design, the goal is not to maximize the number of interfaces. The goal is to identify where a stable contract is needed to protect consumers from details likely to change, create a testing seam, or allow multiple implementations to be substituted for one another. Without a concrete isolation goal, a new abstraction can become ceremonial indirection: the semantic dependency remains the same, yet readers must navigate more files to understand the processing flow.

This lesson helps you recognize interface proliferation and choose the right places for abstractions. We will examine volatility, ownership, consumers, substitutability, testability, and operational cost, and then compare a Java example with a ceremonial interface against a design with a meaningful port. A single interface with one implementation can still be valuable if it protects an important boundary; conversely, having multiple implementations does not automatically prove an abstraction is placed correctly.

After this lesson, you will be able to:

- Identify interfaces that merely duplicate a class signature without establishing a meaningful boundary.
- Distinguish useful abstractions from unnecessary indirection.
- Evaluate interfaces based on consumers, reasons to change, volatility, and contract ownership.
- Choose constructor injection, ports, strategies, adapters, or direct classes based on actual needs.
- Refactor redundant interfaces while preserving necessary testability and substitutability.
- Establish criteria for determining when a new abstraction delivers meaningful value.

## 1. What Problem Do Interfaces Solve?

An interface describes a set of behaviors that a consumer can rely on without knowing which class executes them. It is useful when a boundary needs to remain stable while the implementation can change independently.

For example, a use case needs to send notifications without knowing whether they are sent via email, SMS, or another provider:

```java
public interface NotificationGateway {
    void send(Notification notification);
}
```

Adapters can implement the contract:

```java
final class EmailNotificationAdapter implements NotificationGateway {
    @Override
    public void send(Notification notification) {
        // Translate Notification into an email provider request.
    }
}

final class SmsNotificationAdapter implements NotificationGateway {
    @Override
    public void send(Notification notification) {
        // Translate Notification into an SMS provider request.
    }
}
```

The use case depends on the `NotificationGateway` capability; provider details remain inside the adapters. This is a targeted seam: you can swap providers or use a fake in tests without modifying business logic.

An interface can be valuable even when there is currently only one implementation. What matters is having a real boundary to protect—such as an application port separated from an infrastructure adapter, a library's public API, or a contract that needs independent testing. The number of implementations is not the sole criterion.

## 2. What Is Interface Proliferation?

Interface proliferation occurs when a project creates too many interfaces without a corresponding need for isolation. A common pattern:

```java
public interface CustomerNameFormatter {
    String format(Customer customer);
}

public class CustomerNameFormatterImpl implements CustomerNameFormatter {
    @Override
    public String format(Customer customer) {
        return customer.firstName() + " " + customer.lastName();
    }
}
```

If there is only one implementation, no independent consumer needing this contract, and no need for substitution or isolated testing, the interface may simply repeat the class signature.

Some warning signs:

- Every class has a matching interface with an `Impl` suffix even though no clear boundary exists.
- The interface and implementation always change together in the same PR.
- The interface has only a single consumer sitting right next to the implementation, with no need for substitution.
- There is no semantic difference between the contract and the concrete class.
- Every time you read a call, you must open an interface file before reaching the implementation.
- Dependency injection configuration exists solely to map one interface to one class with no ownership or testing benefit.
- Unit tests mock the interface for every internal method without verifying a meaningful contract.

These signs are prompts for review, not rigid rules. An interface with one implementation can still protect an important boundary; conversely, multiple implementations can share an interface that is too broad or has the wrong semantics.

## 3. Indirection Is Not Equivalent to Loose Coupling

Indirection means adding an intermediate layer between caller and implementation. It can enable swapping implementations, but the number of intermediate layers itself does not measure coupling.

```mermaid
flowchart LR
    Caller[Caller] --> Interface[Interface]
    Interface --> Impl[Implementation]
```

If an interface simply mirrors all methods of an implementation and the caller still depends on the concrete class's specific data types, semantics, or lifecycle, the coupling remains. Readers simply have to traverse an extra file.

An abstraction is useful when it does at least one explainable job:

- Shield consumers from knowing a concrete implementation or vendor type.
- Define a capability in the language of the consumer or domain.
- Narrow the public surface and hide frequently changing details.
- Allow multiple implementations that are genuinely substitutable under the same contract.
- Create a seam to test consumer behavior independently of infrastructure.
- Establish contract ownership on the appropriate side.

If you cannot state any benefit, consider using the class directly until a real need emerges.

## 4. Example: A Ceremonial Interface for a Simple Class

Suppose a class converts an order status into a display label:

```java
public interface OrderLabelFormatter {
    String format(OrderStatus status);
}

public final class DefaultOrderLabelFormatter implements OrderLabelFormatter {
    @Override
    public String format(OrderStatus status) {
        return switch (status) {
            case DRAFT -> "Draft";
            case CONFIRMED -> "Confirmed";
            case CANCELLED -> "Cancelled";
        };
    }
}
```

If the application only has one formatting rule, the formatter is not a boundary between business logic and infrastructure, there is no plugin or locale strategy, and no independent consumer requires this contract, you can use the class directly:

```java
public final class OrderLabelFormatter {
    public String format(OrderStatus status) {
        return switch (status) {
            case DRAFT -> "Draft";
            case CONFIRMED -> "Confirmed";
            case CANCELLED -> "Cancelled";
        };
    }
}
```

Callers can still inject the class via constructor. Dependency injection does not require an interface:

```java
final class OrderViewService {
    private final OrderLabelFormatter formatter;

    OrderViewService(OrderLabelFormatter formatter) {
        this.formatter = formatter;
    }
}
```

If locale-based or channel-based formatting is needed later, you can introduce an abstraction once the contract and variants are clear. There is no need to create an interface upfront just to anticipate every hypothetical possibility.

## 5. When Does a Single-Implementation Interface Still Have Value?

Counting implementations is an overly simplistic evaluation method. An interface with a single implementation can still be justified if it sits at a boundary with an independent reason to change.

For example, an application owns a port:

```java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

Currently there is only `JpaOrderRepository`, yet the interface protects the application from the ORM and database. Unit tests can use a fake repository; the adapter can be replaced with another implementation; the contract belongs to the use-case side that needs order persistence and retrieval.

Another example is the public API of a library consumed by multiple applications. Even with one implementation, an interface can provide a stable contract across multiple versions and consumers.

Therefore, ask "Who does this interface protect, and from what?" rather than only "How many implementations exist?" If the answer is "the application does not need to know JPA," "consumers do not need to know the vendor SDK," or "plugins conform to this capability," the abstraction has a clear purpose.

## 6. Evaluating by Consumer and Ownership

Abstractions should be designed from the consumer's perspective. An interface is useful when it describes the exact capability the consumer needs, not when it merely mirrors the provider class.

Identify:

- Who calls this interface?
- What task does the consumer need to accomplish?
- Does the consumer need all methods of the implementation or only a small subset?
- Who owns the semantics and has the authority to evolve the contract?
- Can the implementation change independently of the consumer?
- Does the consumer need to run without the framework or real infrastructure?

For example, `VendorCustomerClient` exposes methods such as `fetchRawCustomer`, `refreshToken`, `getVendorStatus`, and `downloadAuditPayload`. The use case only needs to retrieve customer profiles. If the application depends directly on an interface mirroring the SDK, the abstraction has not reduced coupling. A smaller port might look like:

```java
public interface CustomerDirectory {
    Optional<CustomerProfile> findProfile(CustomerId id);
}
```

The vendor adapter translates data and errors into the application's contract. The consumer has no need to know about tokens, raw payloads, or internal vendor statuses.

## 7. Interfaces Should Express Capabilities, Not Class Names

A useful interface expresses what the caller wants to do. Names like `IOrderService`, `OrderServiceInterface`, or `OrderServiceContract` often just repeat the implementation name without stating a capability.

More meaningful names might be:

- `OrderRepository`: capability to store and query orders.
- `PaymentAuthorizer`: capability to authorize a payment.
- `ShippingQuoteProvider`: capability to obtain a shipping quote.
- `Clock`: capability to provide the current time.
- `NotificationGateway`: capability to send notifications.

There is no need to force every interface to follow a single suffix. Names should reflect the role in the consumer's language. A well-named interface helps readers understand why the boundary exists without opening the implementation.

## 8. Overly Broad Abstractions Still Create Coupling

Creating an interface does not guarantee a small or stable contract. For example:

```java
public interface CustomerService {
    Customer loadEntity(String id);
    void saveEntity(Customer customer);
    void sendWelcomeEmail(Customer customer);
    void exportRawVendorData(String id);
    void rebuildSearchIndex(String id);
    void refreshVendorToken();
}
```

This interface bundles multiple capabilities and reasons to change. A consumer that only needs to read a profile still sees email, search, vendor token, and export APIs. Adding a method or changing semantics can affect many consumers.

Split by the callers' actual needs:

```java
public interface CustomerReader {
    Optional<CustomerProfile> findProfile(CustomerId id);
}

public interface CustomerWriter {
    void updateContactDetails(CustomerId id, ContactDetails details);
}

public interface WelcomeNotifier {
    void sendWelcome(CustomerId id);
}
```

Do not mechanically split every single method into its own interface. Split only when consumer groups, ownership, or reasons to change differ. If methods are always used and changed together, a cohesive contract may be more appropriate.

## 9. Where Do Ceremonial Interfaces Increase Cost?

Every abstraction carries a lifecycle cost:

- A new file or type needs naming, documentation, and an owner.
- Readers must trace through the interface to reach the implementation.
- Dependency injection requires mappings or qualifiers when multiple candidates exist.
- Refactoring may require updating both the interface and class even when semantics have not changed.
- Tests may mock an extra abstraction that lacks an independent contract.
- The package API grows larger and can introduce additional dependency points.
- Newcomers must learn extra structure without receiving corresponding value.

This cost is minor when the interface protects an important boundary. But when applied to hundreds of purely internal classes, the cumulative cost of navigation, wiring, and maintenance becomes significant.

A ceremonial interface can also create the illusion that implementations are swappable when, in reality, consumers still depend on implementation-specific semantics, concrete return types, or method call ordering.

## 10. Evaluating Volatility Before Creating an Abstraction

Volatility is the likelihood that a detail will change over time. An abstraction is usually worth considering when it hides a part that has high volatility relative to its consumers.

For example:

| Detail | Likelihood of Change | When an Abstraction May Be Useful |
|---|---|---|
| Stable internal business rule | Low | Consumer shares the same owner and changes together; direct class may suffice |
| Payment provider SDK | Higher | Multiple providers or SDKs may change; adapter/port helps isolate |
| System clock | May need control in tests | Time-dependent logic needs a `Clock` or time source |
| Internal DTO used within one class | Low | No independent consumer; an interface is usually unnecessary |
| Library public API | Needs stability across releases | Interface/contract can protect consumers |
| Strategy selection policy | Extensible by business rules | Strategy interface can model real variants |

Not everything that might change needs an interface. If changes are rare, narrow in scope, and cheap to edit, an abstraction may not pay off. If changes happen frequently, affect many consumers, or require independent rollouts, a seam can yield substantial benefits.

## 11. Do Not Confuse Dependency Injection with Mandatory Interfaces

Dependency Injection is a way to provide dependencies from outside an object. An interface is a way to define a contract; the two concepts are related, not identical.

You can inject concrete classes:

```java
final class InvoiceNumberGenerator {
    String nextNumber() {
        // Internal invoice number generation rule.
        return "INV-" + UUID.randomUUID();
    }
}

final class IssueInvoice {
    private final InvoiceNumberGenerator numbers;

    IssueInvoice(InvoiceNumberGenerator numbers) {
        this.numbers = numbers;
    }
}
```

If the generator is a stable implementation, has no need for independent substitution, and requires no alternative semantics, constructor injection of the concrete class remains clear and easy to test. Tests can use the real generator if it is pure and deterministic, or inject a `Clock`/ID source if ID generation needs control.

When real variation is needed, you can extract an interface then. Do not create interfaces just because a DI framework can bind interfaces to implementations; Spring, Guice, and other containers can inject concrete classes directly.

## 12. Do Not Use Interfaces Just to Mock Every Dependency

A common argument is "we need an interface to mock in unit tests." Yet mockability is not the sole architectural goal. Many plain Java classes can be instantiated directly, or tests can verify behavior through a small collaborator without adding an interface to every class.

Examine whether the dependency is truly a boundary:

- If it accesses a database, network, filesystem, or external time, a port can help isolate it.
- If it is a value object or pure helper, a direct class is usually sufficient.
- If it holds business rules belonging to the same use case and changing together, mocking it may cause tests to skip the logic that actually needs verification.
- If you need to simulate a value, a simple fixture or fake can be used instead of creating a generic interface.

Tests should verify meaningful contracts and outcomes. If you mock a class just to assert that each internal method was called in a specific order, the test may be tightly coupled to the implementation.

## 13. Example: A Pure Class Can Be Tested Directly

Suppose `ShippingCostCalculator` is a pure class making no network or database calls:

```java
public final class ShippingCostCalculator {
    public Money calculate(Weight weight, Distance distance) {
        return weight.multiply(100).add(distance.multiply(20));
    }
}
```

There is no need to create a `ShippingCostCalculator` interface just for testing. You can test the rule directly:

```java
@Test
void calculatesShippingCostFromWeightAndDistance() {
    ShippingCostCalculator calculator = new ShippingCostCalculator();

    Money cost = calculator.calculate(Weight.kg(2), Distance.km(5));

    assertEquals(Money.of(300), cost);
}
```

If two pricing policies by service tier are introduced later, you can create an abstraction such as `ShippingPricingPolicy` with a contract expressing the difference. The new interface then models a business variation rather than merely copying the existing class name.

## 14. Example: An Interface with a Clear Isolation Goal

Conversely, `PaymentGateway` is a reasonable boundary because the application must be decoupled from the provider and must test payment failures without triggering real transactions.

```java
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

The application service depends on the port:

```java
final class PayForOrder {
    private final PaymentGateway payments;

    PayForOrder(PaymentGateway payments) {
        this.payments = payments;
    }

    PaymentResult execute(Order order) {
        return payments.charge(PaymentRequest.from(order));
    }
}
```

The adapter implements the contract using the provider's SDK. Unit tests use a fake or stub to simulate accepted, declined, timeout, and unknown outcomes. The interface has a clear purpose: the application does not know the SDK, tests do not call external systems, and implementations can be swapped via configuration.

## 15. Interfaces and Strategy: Real Variants Are Required

The Strategy pattern uses an interface to represent a family of interchangeable algorithms or policies:

```java
public interface DiscountPolicy {
    Money discountFor(Cart cart);
}
```

Implementations might be `SeasonalDiscountPolicy`, `LoyaltyDiscountPolicy`, or `NoDiscountPolicy`. The consumer selects a policy based on configuration or business context.

Strategy is valuable when:

- The algorithms are variants of the same capability.
- The consumer has a reason to choose or swap policies.
- Implementations conform to the same contract and semantics.
- New strategies can be added without modifying the main orchestration logic.

If there is only one fixed formula and no need for independent variation, a strategy interface may be premature. When real variation emerges, refactoring from a direct class to Strategy remains straightforward if boundaries are kept clean.

## 16. Interfaces Do Not Automatically Guarantee Substitutability

Two implementations that both `implement` an interface are not guaranteed to be safely substitutable. They must adhere to the same contract regarding preconditions, postconditions, invariants, and errors.

For example:

```java
public interface CustomerRepository {
    Optional<Customer> findById(CustomerId id);
}
```

One implementation returns `Optional.empty()` when not found; another throws an exception. One returns an immutable snapshot; another returns a mutable entity managed by a persistence context. If these differences are left unspecified, the consumer still must know which concrete implementation is running.

When creating an interface, define its semantics and contract tests. Without shared guarantees, an interface may simply group classes with identical signatures but incompatible behaviors.

## 17. Cost of Layered Interfaces and Abstractions

Some codebases introduce multiple layers:

```text
OrderService
  -> OrderServiceInterface
      -> OrderServiceImpl
          -> OrderRepositoryInterface
              -> OrderRepositoryImpl
```

Layered structures are not inherently wrong. Each layer, however, needs a distinct role: application contract, use-case implementation, persistence port, and adapter can represent different boundaries. If `OrderServiceInterface` merely repeats every method of `OrderServiceImpl` and has no independent consumer, it may add no value.

Evaluate each abstraction:

- Does anyone outside the implementation use the contract?
- Is the contract more stable than the implementation?
- Does it hide a framework, vendor, or storage detail?
- Does it provide needed testability or substitutability?
- Can a layer be removed without losing an important boundary?

Do not collapse all abstractions just to reduce file counts. Ports and adapters can be necessary even when method names look similar because they belong to different sides and perform semantic translation.

## 18. Evaluating with Realistic Changes

A good way to tell whether an interface is helpful is to simulate a likely change:

- Swap the database implementation while keeping the use case unchanged.
- Add a payment provider.
- Change ID generation or the time source in tests.
- Switch from one email provider to another.
- Change an algorithm that has multiple policies.

Observe which packages must be edited. If only the adapter changes and consumers continue working through the contract, the interface is protecting the boundary. If the interface, implementation, and every consumer always change together, the abstraction may not be separating reasons to change.

Do not create two fake implementations just to prove an interface can have multiple implementations. Use meaningful changes or real tests to evaluate the benefit.

## 19. How to Decide Whether to Create an Interface

Before creating an interface, answer these questions:

1. **Consumer:** Who needs to use this capability?
2. **Boundary:** Which details must the consumer be isolated from?
3. **Volatility:** Does the implementation or provider have an independent reason to change?
4. **Ownership:** Who should own the contract and have the authority to evolve it?
5. **Substitution:** Are there multiple valid implementations or test doubles that can be substituted?
6. **Semantics:** Can shared behavior, errors, and invariants be clearly defined?
7. **Cost:** Do the benefits outweigh the added type, wiring, and indirection costs?

If the answers are not clear yet, you can keep the direct class and observe real needs. When a genuine seam appears, introduce the interface then with a clearer understanding of consumers and the contract.

## 20. Practical Decision Matrix

| Situation | Typically Appropriate Choice | Rationale |
|---|---|---|
| Pure, stable class with one internal consumer | Direct class | No boundary needs protection |
| Database or HTTP adapter | Consumer-side port/interface | Isolates infrastructure and creates a test seam |
| Multiple algorithms for the same capability | Strategy interface | Consumer can select interchangeable policies |
| Library public contract | Interface or appropriate API contract | Multiple consumers require stability across versions |
| Small helper grouping a few calculations | Direct class or function | An interface usually adds only indirection |
| Time source requiring control in tests | `Clock` or time abstraction | Concrete need for deterministic testing |
| One class with multiple reasons to change | Split responsibilities first, then define ports if needed | A single interface does not fix an SRP violation |
| Multiple implementations with differing semantics | Split contracts or clarify semantics | Identical signatures alone do not make implementations safely substitutable |

This matrix is a guide. Final decisions should rest on architecture, ownership, and how the system actually changes.

## 21. Refactoring from a Ceremonial Interface Back to a Direct Class

If an interface no longer provides value, it can be removed step by step:

1. Identify all consumers and implementations using the interface.
2. Verify whether the interface is a public contract or boundary for another module.
3. Confirm no alternative implementation is in use or committed for support.
4. Update consumer dependencies to the concrete class via constructor.
5. Remove no-longer-needed DI mappings.
6. Update tests from mocking the interface to using the real class or an appropriate test double.
7. Run unit and integration tests and verify the module's public API.
8. Delete the interface once no consumers or compatibility requirements remain.

Do not delete a public interface used by external consumers simply because the repository currently contains only one implementation. In that case, consider versioning, deprecation, and migration.

## 22. Refactoring from a Direct Class to an Interface Once the Seam Is Clear

Conversely, if a class begins to create coupling, you can introduce a port:

1. Identify which details of the concrete dependency the consumer is exposed to.
2. Write a contract expressing the capability the consumer needs rather than copying the implementation's full API.
3. Keep vendor or framework types out of contract signatures if they do not belong to the consumer's language.
4. Have the existing implementation implement the contract and place it in an appropriate adapter.
5. Inject the contract into the consumer via constructor.
6. Create a fake or stub with representative semantics for unit tests.
7. Write contract and integration tests to protect mapping and real behavior.
8. Add architecture rules if needed to prevent consumers from importing the implementation directly.

Refactoring should be backed by concrete change evidence. Do not create interfaces for every class "just in case" a second implementation appears someday.

## 23. Signs of Excessive Abstraction

Reconsider the design if:

- The interface and implementation always change together.
- The interface merely renames the class and copies its entire signature.
- Every interface has exactly one `Impl` with no boundary or independent consumer.
- A single method is wrapped through multiple interfaces without changing semantics.
- Developers must jump through multiple files just to understand a simple calculation.
- DI configuration is more complex than the logic it wires together.
- Interfaces are created solely because an internal guideline mandates "every class must have an interface."
- You cannot describe what volatility the interface shields the consumer from.
- Implementations are not interchangeable because the contract fails to define behavior.

When you spot these signs, do not delete interfaces indiscriminately. Evaluate each boundary and retain abstractions with clear value.

## 24. Signs of Missing Abstraction

Conversely, an interface or port may be needed if:

- Use cases depend directly on an SDK, database driver, or framework adapter.
- Consumers require multiple implementations by environment or policy.
- Tests must call real networks or databases even when testing caller logic.
- Switching providers forces edits across multiple business modules.
- Public APIs expose internal classes or vendor types.
- A consumer needs a small capability, but the implementation exposes an overly broad API.
- A dependency needs to be replaced by a fake or stub with well-defined semantics.

Do not solve this with a single catch-all interface for the entire dependency. Create small abstractions aligned with capabilities and proper ownership.

## 25. End-to-End Example: Invoice Formatting

A module has `InvoicePdfFormatter` solely to render an invoice into PDF. Initially there is one rendering approach and the class calls no external infrastructure. Creating an `InvoicePdfFormatter` interface alongside `DefaultInvoicePdfFormatter` would be premature indirection.

Later, the product requires two engines: one generating PDFs with embedded fonts and another optimizing file size. At that point, a strategy contract makes sense:

```java
public interface InvoiceRenderer {
    RenderedInvoice render(Invoice invoice, RenderOptions options);
}
```

```java
final class EmbeddedFontRenderer implements InvoiceRenderer {
    @Override
    public RenderedInvoice render(Invoice invoice, RenderOptions options) {
        // Render with embedded fonts.
        return ...;
    }
}

final class CompactPdfRenderer implements InvoiceRenderer {
    @Override
    public RenderedInvoice render(Invoice invoice, RenderOptions options) {
        // Render optimized for file size.
        return ...;
    }
}
```

The consumer chooses a renderer based on defined requirements. The contract should specify page size, fonts, metadata, errors, and output quality. Both implementations must adhere to shared semantics; if engines have distinct capabilities, separate options or capabilities may be needed instead of assuming full equivalence.

This example shows that an abstraction can be added when the need emerges. You neither need to predict every engine from day one nor delay once genuine variants start coupling consumers to a concrete implementation.

## 26. Evaluating Interface Quality with Contract Tests

If an interface exists to allow multiple interchangeable implementations, contract tests should verify the invariants every implementation must uphold:

- Input preconditions.
- Outputs and postconditions.
- Invariants and post-operation state.
- Errors and absence representation.
- Idempotency, ordering, or consistency guarantees if promised.
- Resource or lifecycle rules if callers rely on them.

For instance, both `InvoiceRenderer` implementations must produce output with accurate metadata and invoice totals; they may differ in file size or processing time if those differences are explicitly documented. Contract tests should not force two implementations to share internal details or identical performance if the contract does not promise them.

If you cannot write a meaningful shared contract, the two classes may not belong under the same abstraction. Do not force them into a single interface merely because their method names look similar.

## 27. Trade-off: Early vs. Late Abstraction

| Approach | Benefits | Risks |
|---|---|---|
| Creating interfaces too early | Seam already exists if variants appear | Mispredicting the contract, adding indirection and maintenance cost |
| Waiting until a need arises | Contract grounded in real consumers and real changes | May require refactoring many callers if the dependency has spread widely |
| Creating interfaces at boundaries with clear volatility | Isolates change and enables testability | Requires maintaining the contract and adapter |
| Avoiding interfaces even after dependencies spread | Fewer files and less initial wiring | Consumers couple to implementations; changes ripple widely |

There is no universal rule of "always interface first" or "only create an interface when a second implementation exists." Choose the timing based on cost of change, number of consumers, ownership, and required substitutability.

## 28. Decision and Interface Review Process

Before adding or keeping an interface, walk through these steps:

1. **State the isolation goal.** Which details must be hidden from the consumer?
2. **Identify consumers and owner.** Who uses the contract, and who is responsible for evolving it?
3. **Assess volatility.** Does the implementation, vendor, or policy have an independent reason to change?
4. **Narrow the capability.** Which methods and data types does the consumer genuinely need?
5. **Verify semantics.** Can shared behavior be described so implementations are safely substitutable?
6. **Weigh the cost.** Do the benefits outweigh the extra indirection, wiring, files, and tests?
7. **Choose the right mechanism.** Direct class, port, strategy, adapter, factory, or registry.
8. **Test the boundary.** Use fakes/stubs and contract tests where appropriate.
9. **Protect dependency direction.** Add architecture rules if consumers must not import implementations.
10. **Revisit as context changes.** When consumer count, implementations, or volatility shift, re-evaluate the contract.

## Key Takeaways

Adding an interface to every class does not automatically yield a loosely coupled system. An interface is valuable when it shields a consumer from volatile details, defines a capability owned by the appropriate party, enables contract-compliant substitutable implementations, or creates a meaningful testing seam. For pure, stable classes with no independent boundary, injecting the concrete class directly is usually simpler and clearer. Evaluate by consumer, volatility, semantics, ownership, and cost of change—not merely by counting implementations. Avoid interfaces that mirror an entire class, overly broad abstractions, and mocks that lock down internal details. When isolation is needed, introduce narrow ports, strategies, or adapters, verify them with contract tests, and keep concrete implementations behind the boundary. When an interface no longer protects anything, consider removing it in a controlled manner. Good design places contracts where they matter rather than maximizing contract count.
