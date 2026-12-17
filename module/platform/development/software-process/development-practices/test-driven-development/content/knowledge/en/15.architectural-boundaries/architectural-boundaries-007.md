# Avoiding Over-Engineering Interfaces or Indirection Just for Testing

Test-Driven Development (TDD) requires testable code, yet that does not mean every class needs its own interface, every call must go through a factory, or every dependency must be mocked. Adding abstractions solely so a test can swap an object with a mock can make a design overly layered, hard to trace, and harder to understand than the business requirements warrant.

An abstraction has value when it represents a meaningful boundary or concept: an external system, a capability needing multiple implementations, an independently changing policy, or a contract shared by multiple callers. When a class has a single stable implementation, no side effects, and is easy to instantiate, testing that class directly is usually simpler.

The goal is to design behavior so it is testable through its public interface while keeping structure proportional. Testability is a signal that helps uncover unclear boundaries, not a reason to automatically generate an interface for every class.

## 1. Why Shouldn't You Create an Interface for Every Class?

Consider a pure calculation for order subtotals:

```java
final class OrderPricing {
    BigDecimal subtotal(List<OrderLine> lines) {
        return lines.stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

`OrderPricing` does not access the network, database, system clock, or global state. Given the same inputs, the method returns the same result. We can instantiate the real object in unit tests and assert the outcome directly.

If, merely to mock this calculation, we also create:

```java
interface OrderPricingPort {
    BigDecimal subtotal(List<OrderLine> lines);
}

final class DefaultOrderPricing implements OrderPricingPort {
    // Same calculation, no second implementation.
}
```

then tests must understand an extra interface, an implementation class, and injection plumbing even though no real substitution boundary exists. A mock `OrderPricingPort` can also make caller tests verify only canned mock values while the real pricing rule never executes.

Interfaces are not bad. The problem is an abstraction that adds no needed meaning or capability. Every layer of indirection has a cost: extra names to learn, extra jumps when reading code, extra configuration, and extra places where wiring can break.

## 2. Testing Concrete Classes Directly When Simple and Stable

For pure logic or small collaborators, prefer instantiating the real implementation. For example:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderPricingTest {

    private final OrderPricing pricing = new OrderPricing();

    @Test
    void calculatesSubtotalFromAllLines() {
        List<OrderLine> lines = List.of(
            new OrderLine("BOOK", 2, new BigDecimal("100.00")),
            new OrderLine("PEN", 3, new BigDecimal("10.00"))
        );

        BigDecimal subtotal = pricing.subtotal(lines);

        assertEquals(0, new BigDecimal("230.00").compareTo(subtotal));
    }
}
```

This test executes the real calculation and verifies the business result. There is no need to mock `OrderPricing`, no need for `IOrderPricing`, and no need for a factory to construct a single implementation.

When a concrete class is easy to instantiate, has no side effects, and has a clear contract, using it directly in tests generally makes tests more valuable. Tests exercise the collaborator's real code and can catch defects inside the collaborator itself.

## 3. Distinguishing Dependencies That Need Substitution from Logic That Can Run Real

Not all dependencies are alike. Consider the traits of each collaborator:

| Dependency Type | Typically Appropriate Testing Approach | Needs a Separate Interface? |
|---|---|---|
| Pure, stable calculation function | Use real implementation | Usually no |
| Value object or data type | Instantiate real object | No |
| Small, I/O-free helper | Use real implementation | Usually no |
| Database, file system, or network service | Fake, stub, or adapter test | Usually represents a meaningful substitution boundary |
| System clock | Use built-in `Clock` or pass timestamp in | No need to invent a custom clock interface if `Clock` suffices |
| ID or random number source | Pass a controllable source | Create a custom abstraction only if the source's contract carries meaning or needs multiple implementations |
| Business policy with multiple real variants | Use interface/strategy or data types representing the policy | Possibly needed |

A helpful question is: "Without tests, would this abstraction still help model a real boundary or axis of change?" If the answer is no, consider using the concrete class first. If the dependency interacts with external systems or has multiple real implementations chosen in practice, an abstraction usually has clear justification.

## 4. When an Interface Represents a Real Boundary

A payment gateway is a sound example for an interface. A use case should not depend on a specific HTTP library or vendor SDK. It needs a business contract such as "charge payment" and receive a well-defined outcome.

```java
interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

record PaymentRequest(String customerId, long amountVnd, String requestKey) {}

sealed interface PaymentResult {
    record Approved(String transactionId) implements PaymentResult {}
    record Declined(String reasonCode) implements PaymentResult {}
}
```

The application might have `StripePaymentGateway`, `BankPaymentGateway`, or a test fake. Implementations differ because they connect to different providers, while callers use the same contract. This abstraction has meaning independent of testing.

Use-case unit tests can pass a stub or fake:

```java
final class StubPaymentGateway implements PaymentGateway {
    private final PaymentResult result;

    StubPaymentGateway(PaymentResult result) {
        this.result = result;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        return result;
    }
}
```

Tests check how the use case handles approved or declined payments. Separate integration/contract tests verify that the real adapter sends requests and interprets responses according to the vendor's contract.

In this case, the interface isolates side effects, protects the boundary between domain and infrastructure, and allows swapping implementations. Test doubles are just one benefit of that design.

## 5. Do Not Confuse Dependency Inversion with an Interface for Every Class

The Dependency Inversion Principle encourages high-level policies not to depend directly on low-level details; both should depend on appropriate abstractions. This principle does not require creating an interface for every class or every method.

Place abstractions at boundaries where dependencies actually need inversion. For example, an order placement use case depends on `OrderRepository` to save orders and `PaymentGateway` to charge payments. The `OrderPricing` calculation can remain a concrete class because it is stable domain logic and brings in no infrastructure details.

```java
interface OrderRepository {
    void save(Order order);
}

final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentGateway payments;
    private final OrderPricing pricing;

    PlaceOrderService(
            OrderRepository orders,
            PaymentGateway payments,
            OrderPricing pricing) {
        this.orders = orders;
        this.payments = payments;
        this.pricing = pricing;
    }

    // Use case invokes real pricing logic and uses external ports via contracts.
}
```

Having `PlaceOrderService` take `OrderPricing` directly does not hurt testability. You can test `OrderPricing` with its own unit tests and test the use case with a fake repository and stub payment gateway. Add an abstraction around pricing only if real variations or a genuine substitution boundary emerge.

## 6. To Control a Small Function, Consider Passing a Function Instead of Creating a Large Interface

Sometimes a test needs to control a simple decision such as fetching an exchange rate, generating an ID, or picking a policy. When the contract is just one small function, Java provides built-in functional interfaces such as `Function`, `Supplier`, `Predicate`, or `Clock`.

For example, a use case needs to generate a reference code:

```java
import java.util.function.Supplier;

final class ReferenceService {
    private final Supplier<String> referenceGenerator;

    ReferenceService(Supplier<String> referenceGenerator) {
        this.referenceGenerator = referenceGenerator;
    }

    String createReference() {
        return referenceGenerator.get();
    }
}
```

A test can pass a deterministic source:

```java
@Test
void usesGeneratedReference() {
    ReferenceService service = new ReferenceService(() -> "REF-001");

    assertEquals("REF-001", service.createReference());
}
```

This works well when only a single function is needed with no extra semantics. If the ID source requires input parameters, configuration, multiple methods, or carries its own domain contract, a named interface like `OrderIdGenerator` may communicate better than `Supplier<String>`. Pick whichever expresses intent clearest to readers, not merely fewer lines of code.

## 7. Use `Clock` Instead of Inventing a Time Interface

Java already includes `java.time.Clock`, supporting time injection and fixing timestamps in tests. There is no need to invent `TimeProvider`, `SystemTime`, and `FakeTimeProvider` just to replace `Instant.now()` when `Clock` already fits the need.

```java
import java.time.Clock;
import java.time.Instant;

final class CouponService {
    private final Clock clock;

    CouponService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

Test:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

@Test
void marksCouponExpiredAtExpirationInstant() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-08-01T00:00:00Z"),
        ZoneOffset.UTC
    );
    CouponService service = new CouponService(clock);

    boolean expired = service.isExpired(
        Instant.parse("2026-08-01T00:00:00Z")
    );

    assertTrue(expired);
}
```

The point in time is fixed, making the test repeatable. If logic only needs to compare two `Instant` values, an even simpler approach is passing `now` into a pure function without injecting `Clock` into the class at all. Pick the smallest fitting boundary.

## 8. Do Not Mock Value Objects or Simple Data

Mocks are appropriate for replacing collaborators with behavior or interactions that need control. They are usually inappropriate for value objects such as `Money`, `Address`, `OrderLine`, or `DateRange`.

Instead of:

```java
Money amount = mock(Money.class);
when(amount.amount()).thenReturn(new BigDecimal("100.00"));
```

construct a real value:

```java
Money amount = new Money(new BigDecimal("100.00"), Currency.getInstance("USD"));
```

Real objects preserve `equals` semantics, invariants, and the representation production uses. Mocking value objects can cause tests to accept states that can never exist in the real application.

Likewise, do not create an interface for a record just to substitute it in tests. If you need a different value, instantiate another record with the corresponding data.

## 9. When Testing Requires Too Many Mocks, Re-examine Class Responsibilities

A class needing eight mocks to test a single method is likely orchestrating too many responsibilities or depending too deeply on other components. Creating eight more interfaces does not fix the root cause; it merely makes dependencies technically swappable.

Ask yourself:

- Is the class calculating, querying, persisting, sending notifications, and deciding policies all in one method?
- Can pure rules be extracted into a small collaborator and used for real in tests?
- Do those dependencies belong to distinct boundaries, or are they just internal helpers?
- Are callers forced to know too much about the order of calling components?
- Can we assert public outcomes instead of verifying every mock call?
- Are tests asserting implementation structure rather than behavior?

If a class has multiple reasons to change, consider splitting responsibilities along business concepts. If tests require deep mocking of nested objects, the class's API may be forcing callers to know too many details. Focus on improving the model and boundaries before adding abstractions.

## 10. Example: Reducing Unnecessary Interfaces in an Order Service

Suppose an initial design has an interface for every component:

```java
interface OrderPricing { BigDecimal subtotal(List<OrderLine> lines); }
interface OrderValidator { void validate(Order order); }
interface OrderMapper { OrderDto toDto(Order order); }
interface OrderIdFormatter { String format(String rawId); }
interface OrderRepository { void save(Order order); }
interface PaymentGateway { PaymentResult charge(PaymentRequest request); }
```

These interfaces do not carry equal weight. Repository and payment gateway are infrastructure boundaries. Pricing, validator, mapper, and formatter may just be internal logic with a single stable implementation.

A cleaner design could be:

```java
final class OrderPricing {
    BigDecimal subtotal(List<OrderLine> lines) {
        // Pure calculation.
        return lines.stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}

final class OrderValidator {
    void validate(Order order) {
        if (order.lines().isEmpty()) {
            throw new IllegalArgumentException("order must contain lines");
        }
    }
}

interface OrderRepository {
    void save(Order order);
}

interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

`OrderPricing` and `OrderValidator` can be instantiated directly in tests or injected as concrete classes if lifecycle configuration is needed. Repository and gateway keep abstractions because they hide infrastructure details and have real alternative implementations.

There is no need to keep the exact interface count from this example for every project. If a mapper is shared across multiple modules or has multiple output formats, an abstraction may be justified. Decisions should rest on the component's role and likelihood of change.

## 11. Verifying Behavior Through Public APIs Instead of Mocking Private Collaborators

Tests should verify what callers observe. If a public method uses three private helpers, there is no need to create an interface for each helper to test them separately. Write tests through the public method and assert outcomes, state, or side effects covered by the contract.

Example:

```java
@Test
void calculatesTotalAfterDiscount() {
    OrderService service = new OrderService(
        new OrderPricing(),
        new DiscountPolicy()
    );
    Order order = anOrderWithSubtotal("500000");

    BigDecimal total = service.totalAfterDiscount(order);

    assertEquals(0,
        new BigDecimal("450000.00").compareTo(total));
}
```

`OrderPricing` and `DiscountPolicy` are real logic that can also be unit-tested individually. `OrderService` tests verify the public behavior combining them. If a policy later develops multiple implementations or requires per-tenant configuration, an abstraction can be introduced when the real need arises.

## 12. When Should You Add an Abstraction Later?

Do not introduce abstractions prematurely for a hypothetical future. Yet do not shy away from abstractions when requirements already reveal a real boundary.

Signals worth considering:

- Two or more real implementations exist, selected by environment or configuration.
- A component depends on an external SDK or protocol that needs isolation.
- Multiple callers need the same stable contract.
- A business policy has independent variants that need substitution.
- High-level policies must be prevented from pulling in infrastructure details.
- Changing one implementation should not force callers to change.

When an abstraction is added, write tests for the contract and for each important implementation. When multiple implementations conform to one interface, shared contract tests help catch behavioral discrepancies.

You do not need two implementations at the moment an abstraction is created. A port for an external system still makes sense because it isolates the boundary and enables test doubles. Conversely, an interface for an internal helper does not automatically become useful just because Mockito can mock it.

## 13. Avoiding Indirection Added Only for Test Control

Certain structures tend to be added solely so tests can control internals:

- A factory returning a single implementation with no meaningful object creation rules.
- A single-implementation interface solely to mock a pure calculation.
- A wrapper forwarding a single call without adding policy, validation, or translation.
- A service locator so tests can swap global implementations.
- Setters used only to replace dependencies after an object is constructed.
- Internal hooks or callbacks existing solely so tests can intercept a private step.

These approaches can make object lifecycles and control flow harder to understand. Prefer constructor injection for dependencies that genuinely need substitution; use real objects for pure logic; use fixtures and test data builders for data; use test doubles at boundaries with side effects.

If a factory contains configuration-based selection logic or enforces invariants during object creation, it can be a useful abstraction. If it simply calls `new DefaultThing()` and returns it, consider whether the factory adds any value beyond an extra forwarding layer.

## 14. Do Not Use Coverage to Justify Interface Proliferation

The goal of testing is not making every class mockable or hitting a coverage percentage at any cost. Coverage shows which lines executed, not whether the design needs an interface or whether tests verify the right behavior.

A concrete class can be tested directly with good coverage. An interface can have many mock-based tests while the real implementation never runs. Therefore, when evaluating test quality, check:

- Are test assertions specific enough?
- Do tests run real implementations where needed?
- Are important bugs and boundary values caught?
- Are tests stable and easy to diagnose?
- Can the structure be refactored without breaking lots of meaningless tests?

If a test merely configures a mock and asserts that the mock returned the configured data, it can raise caller coverage without verifying the real collaborator. Place test doubles at proper boundaries and test implementations separately.

## 15. Decision Process for Whether an Interface Is Needed

When a test is hard to write due to dependencies, follow this sequence:

1. **Identify the behavior to test:** Is the test asserting a return value, state, error, or external interaction?
2. **Classify the dependency:** Pure logic, value object, internal helper, time, random source, or external system?
3. **Try using the real implementation:** If the object is easy to construct and has no side effects, write the test directly first.
4. **Isolate side effects:** Use an existing interface, `Clock`, functional interface, fake, or stub as appropriate.
5. **Check the boundary:** Does the abstraction express a contract callers need, or merely let you mock a method?
6. **Review responsibilities:** If too many mocks are needed, check whether the class is doing too much or depending too deeply.
7. **Add abstractions only with justification:** State clearly the substitution need, policy, or boundary it represents.
8. **Test both sides:** Test the caller through the contract and test real implementations at the appropriate layer.

```mermaid
flowchart TD
    A[Test difficult due to dependency] --> B[Classify dependency]
    B --> C{Pure logic or value object?}
    C -->|Yes| D[Use real implementation]
    C -->|No| E{Side effect or external boundary?}
    E -->|Yes| F[Use meaningful port or abstraction]
    E -->|No| G{Only need to control a small function?}
    G -->|Yes| H[Consider Clock, Function, or Supplier]
    G -->|No| I[Review responsibilities and design]
    D --> J[Write test via public contract]
    F --> J
    H --> J
    I --> J
    J --> K[Run tests and evaluate maintainability]
```

## 16. Signs a Design Already Has Too Much Indirection

Consider simplifying when:

- A business call traverses multiple interfaces and forwarding-only classes.
- Most interfaces have a single implementation and represent neither an infrastructure boundary nor a policy.
- Tests must mock an object and then mock the objects it returns.
- Renaming an internal method breaks many tests even though outcomes stay the same.
- Newcomers struggle to find the actual implementation due to unnecessary factories or providers.
- Dependency injection configuration is longer than the business logic it wires.
- A simple calculation requires instantiating an entire object graph just to run a test.

Do not delete an abstraction based solely on implementation count. A single-implementation interface can still be a necessary port for a database or external service. Look at the meaning of the boundary, dependency direction, and how changes occur in practice.

## 17. Checklist for Reviewing Architectural Boundaries in TDD

Before adding an interface or layer of indirection, ask yourself:

- [ ] Does this component represent a meaningful concept or contract?
- [ ] Are there infrastructure dependencies, side effects, or multiple real implementations requiring substitution?
- [ ] Can I simply use the real implementation in tests?
- [ ] Does the new interface help invert dependencies or protect a boundary?
- [ ] Does the new class add behavior, policy, or translation, or merely forward calls?
- [ ] Can `Clock`, `Function`, `Supplier`, or another built-in type replace a custom abstraction?
- [ ] Are multiple mocks signaling that the class carries too many responsibilities?
- [ ] Do tests verify public behavior rather than private methods or internal structure?
- [ ] Does the real implementation have separate tests at the appropriate layer?
- [ ] If the abstraction were removed, would reading, changing, and testing become simpler without losing a necessary boundary?

TDD needs a testable design, not an interface per class. Use real objects for pure logic and value objects; isolate external systems at meaningful boundaries; pass simple dependencies using built-in types when suitable; and re-examine responsibilities when a test needs too many mocks. Abstractions should model how the system changes and communicates, not merely make a test easier to wire up. Following that principle yields code that is both easy to test and free of excess indirection—easy to read and easy to refactor.
