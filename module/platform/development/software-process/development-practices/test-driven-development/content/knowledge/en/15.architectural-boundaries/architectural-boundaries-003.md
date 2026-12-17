# Testing Business Rules Without Booting the Entire System

In Test-Driven Development (TDD), tests must provide feedback fast enough for developers to repeat the Red–Green–Refactor cycle frequently. If a simple business rule requires starting the entire application, connecting to a database, a message broker, and multiple external services before a test can run, feedback slows down and failures become hard to isolate.

Good architectural boundaries separate business rules from frameworks and infrastructure. When business logic can be invoked directly through constructors or public methods, JUnit tests can instantiate the required objects, pass deterministic data, and verify results without booting the entire system. External dependencies are expressed through interfaces or ports; tests use stubs or fakes at those boundaries. Integration tests are still necessary to verify that real adapters work properly, but not every rule needs to run through the entire application.

## 1. Why Shouldn't Every Test Boot the Entire System?

An application typically consists of many components: domain models, application services, controllers, repositories, data connections, queues, HTTP clients, and framework configuration. When testing a rule such as "orders qualify for free shipping above a certain subtotal," booting all of those components does not test the rule any better.

Booting the entire system for a pure business rule typically incurs these costs:

- **Execution time:** Creating an application context, connecting infrastructure, and initializing beans makes each test cycle slower.
- **Hard-to-identify causes:** Tests can fail due to configuration, database, or network issues rather than the rule under test.
- **Hard-to-isolate data:** Tests must prepare and clean up external data, easily introducing run-order dependencies.
- **Unfocused feedback:** A small change may require running many unrelated components.
- **Hard to reproduce:** Local and CI environments can differ in services, permissions, or configuration.

That does not mean avoiding all integration tests. Choose the right scope for the question being answered: business rules are tested directly; persistence, ORM mappings, and service connections are tested at their respective boundaries.

## 2. Separating Business Rules from Frameworks and Infrastructure

A testable architecture typically keeps core rules on the inside and places technical details on the outside. You can picture the layers as follows:

```text
+------------------------------------------------------+
| Adapters / Infrastructure                            |
| HTTP controllers, ORM repositories, message brokers, |
| API clients, framework configuration                 |
+----------------------------+-------------------------+
                             |
                             v
+------------------------------------------------------+
| Application / Use cases                              |
| Orchestrate flow: fetch data, invoke rules, save     |
| Depend on ports/interfaces                           |
+----------------------------+-------------------------+
                             |
                             v
+------------------------------------------------------+
| Domain / Business rules                              |
| Entities, value objects, policies, invariants        |
| No need to boot frameworks or connect infrastructure |
+------------------------------------------------------+
```

Dependencies should point toward stable business concepts. The domain does not need to know what Spring, Hibernate, HTTP, or a message broker is. The application orchestrates use cases and invokes needed interfaces. Adapters implement those interfaces using specific technologies.

For example, shipping fee calculation rules should not live inside a controller or a framework configuration class. You can place the rule in a plain Java `ShippingFeePolicy`. The controller receives requests and forwards data into the use case; real repositories or clients are wired in at the composition root when the application starts.

## 3. Identifying the Kind of Rule Under Test

Before choosing how to run a test, classify the behavior:

| Behavior Type | Example | Appropriate Test Scope |
|---|---|---|
| Pure, input-deterministic rules | Shipping fee calculation, threshold checks, state transitions | Direct unit tests of domain objects or policies |
| Rules with data dependencies | Whether a customer has sufficient credit limit | Unit tests with repository ports replaced by fakes/stubs |
| Use case orchestration | Reading order, calculating fee, charging payment, saving result | Unit tests of application service with fake ports |
| Infrastructure interaction | SQL, ORM mapping, transactions, HTTP serialization | Integration tests for adapters or boundaries |
| Cross-system user flow | Ordering from HTTP request through confirmation | Selective end-to-end tests |

A rule may be tested at multiple levels if each level verifies something different. Unit tests verify the logic; integration tests verify that adapters transform data and call real systems according to the contract. There is no need to repeat every data combination at every level.

## 4. Example: Testing a Shipping Fee Policy Directly

Suppose the business rules are as follows:

- Orders with negative values are invalid.
- Members receive free shipping.
- Orders of 500,000 VND or more receive free shipping.
- All remaining orders incur a 20,000 VND standard fee or a 40,000 VND express fee.

We can express the input and policy in plain Java:

```java
enum DeliveryMethod {
    STANDARD,
    EXPRESS
}

record ShippingRequest(
    long subtotal,
    boolean member,
    DeliveryMethod method
) {}

final class ShippingFeePolicy {
    long calculate(ShippingRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("request is required");
        }
        if (request.subtotal() < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        if (request.method() == null) {
            throw new IllegalArgumentException("delivery method is required");
        }

        if (request.member() || request.subtotal() >= 500_000) {
            return 0;
        }

        return switch (request.method()) {
            case STANDARD -> 20_000;
            case EXPRESS -> 40_000;
        };
    }
}
```

The policy only receives data and returns a result. It requires no repository, database, application context, or network client. Therefore, tests can instantiate the policy directly:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        var request = new ShippingRequest(200_000, false, DeliveryMethod.STANDARD);

        assertEquals(20_000, policy.calculate(request));
    }

    @Test
    void chargesExpressFeeBelowFreeShippingThreshold() {
        var request = new ShippingRequest(200_000, false, DeliveryMethod.EXPRESS);

        assertEquals(40_000, policy.calculate(request));
    }

    @Test
    void waivesFeeAtTheThreshold() {
        var request = new ShippingRequest(500_000, false, DeliveryMethod.EXPRESS);

        assertEquals(0, policy.calculate(request));
    }

    @Test
    void waivesFeeForMember() {
        var request = new ShippingRequest(100_000, true, DeliveryMethod.STANDARD);

        assertEquals(0, policy.calculate(request));
    }

    @Test
    void rejectsNegativeSubtotal() {
        var request = new ShippingRequest(-1, false, DeliveryMethod.STANDARD);

        assertThrows(IllegalArgumentException.class, () -> policy.calculate(request));
    }
}
```

These tests run directly against the policy and cover normal paths, both free-shipping cases, and invalid data. You can add tests for values just below, right at, and just above the threshold to verify the 500,000 VND boundary.

The key point is that the tests do not need to instantiate controllers, boot Spring, or configure a database. If the policy changes, JUnit runs only what is needed and provides fast feedback.

## 5. Using Ports to Isolate Use Cases with Dependencies

Not every business rule is completely pure. A use case may need to load a cart, call a payment gateway, and save an order. Instead of letting the service construct HTTP clients or access the database directly, define ports describing the use case's needs.

Example contracts:

```java
import java.util.Optional;

record Cart(
    String id,
    long subtotal,
    boolean member,
    DeliveryMethod deliveryMethod
) {}

record ConfirmedOrder(String cartId, long shippingFee, long total) {}

record CheckoutResult(boolean paid, long total) {}

interface CartRepository {
    Optional<Cart> findById(String cartId);
}

interface PaymentPort {
    boolean charge(String cartId, long amount);
}

interface OrderRepository {
    void save(ConfirmedOrder order);
}
```

The use case coordinates the ports and policy:

```java
final class CheckoutService {
    private final CartRepository carts;
    private final ShippingFeePolicy shippingPolicy;
    private final PaymentPort payments;
    private final OrderRepository orders;

    CheckoutService(
            CartRepository carts,
            ShippingFeePolicy shippingPolicy,
            PaymentPort payments,
            OrderRepository orders) {
        this.carts = carts;
        this.shippingPolicy = shippingPolicy;
        this.payments = payments;
        this.orders = orders;
    }

    CheckoutResult checkout(String cartId) {
        Cart cart = carts.findById(cartId)
                .orElseThrow(() -> new IllegalArgumentException("cart not found"));

        long shippingFee = shippingPolicy.calculate(new ShippingRequest(
                cart.subtotal(), cart.member(), cart.deliveryMethod()));
        long total = Math.addExact(cart.subtotal(), shippingFee);

        if (!payments.charge(cart.id(), total)) {
            return new CheckoutResult(false, total);
        }

        orders.save(new ConfirmedOrder(cart.id(), shippingFee, total));
        return new CheckoutResult(true, total);
    }
}
```

The service receives its dependencies through its constructor. In production, the composition root supplies a database-backed repository and a payment adapter calling the real provider. In unit tests, you can pass lambdas or small fakes to control outcomes.

## 6. Testing Use Cases with Fakes and Stubs Without Booting the Application

Ports can be replaced by test doubles. For small interfaces, a lambda often suffices as a stub; an `AtomicReference` or small fake can record side effects for assertions.

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CheckoutServiceTest {
    @Test
    void chargesAndSavesOrderWithCalculatedShippingFee() {
        // Arrange
        Cart cart = new Cart("CART-1", 200_000, false, DeliveryMethod.STANDARD);
        AtomicReference<Long> chargedAmount = new AtomicReference<>();
        AtomicReference<ConfirmedOrder> savedOrder = new AtomicReference<>();

        CartRepository carts = id -> Optional.of(cart);
        PaymentPort payments = (id, amount) -> {
            chargedAmount.set(amount);
            return true;
        };
        OrderRepository orders = savedOrder::set;

        var service = new CheckoutService(
                carts, new ShippingFeePolicy(), payments, orders);

        // Act
        CheckoutResult result = service.checkout("CART-1");

        // Assert
        assertTrue(result.paid());
        assertEquals(220_000, result.total());
        assertEquals(220_000L, chargedAmount.get());
        assertEquals(20_000L, savedOrder.get().shippingFee());
    }
}
```

This test verifies the use case's orchestration flow using fake ports. There is no database connection or real payment transaction. `CartRepository` returns a deterministic cart; `PaymentPort` records the requested charge amount and returns success; `OrderRepository` records the saved order.

You can write another test when payment is declined to verify that the order is not saved. That test protects use-case behavior without simulating the entire application.

### Choosing the Right Kind of Test Double

- **Stub:** provides predefined responses, such as a repository returning a cart or a payment port returning a decline.
- **Fake:** a simple yet working implementation, such as an in-memory repository for storing and querying objects.
- **Mock/spy:** records or verifies interactions across a port, such as confirming the payment port was called with the right total.

Avoid mocking every internal call. Verifying outcomes through real policies or fake repositories is generally less coupled to implementation details than asserting every private method invocation.

## 7. Composition Root: Where Real Components Are Wired Together

The application still needs to instantiate and wire adapters when running in production. That job belongs to the composition root — the configuration point that creates objects and passes dependencies to one another.

Conceptual example:

```java
CartRepository carts = new SqlCartRepository(dataSource);
PaymentPort payments = new HttpPaymentAdapter(httpClient, paymentConfig);
OrderRepository orders = new SqlOrderRepository(dataSource);

CheckoutService checkoutService = new CheckoutService(
        carts,
        new ShippingFeePolicy(),
        payments,
        orders);
```

This code belongs in application configuration, not in unit tests. In Spring, the framework can act as the composition root via bean configuration and dependency injection. Unit tests do not need to boot the context just to obtain dependencies; tests instantiate the service via its constructor and pass fakes directly.

Separating where dependencies are wired prevents domain and application code from locating or constructing infrastructure themselves. At the same time, it makes explicit what a use case needs in order to work.

## 8. Handling Time, Configuration, and Other Dependencies

Some rules look pure but still read external state such as the system clock, locale, environment variables, or random numbers. If uncontrolled, tests can become flaky.

### Time

Instead of calling `LocalDate.now()` in multiple places, pass a `Clock` into the component under test:

```java
import java.time.Clock;
import java.time.LocalDate;

final class TrialPolicy {
    private final Clock clock;

    TrialPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(LocalDate expiresOn) {
        return LocalDate.now(clock).isAfter(expiresOn);
    }
}
```

Tests can use `Clock.fixed(...)` to verify the exact day before, the expiration day, and the day after expiration. As a result, outcomes do not depend on the actual date when CI runs.

### Configuration

Read environment variables or configuration files in an outer layer and pass parsed values into the use case. Do not let business rules call `System.getenv()` or read config files themselves. Tests pass concrete values via the constructor.

### Random Number Generation

If a rule needs randomness, pass a random source or corresponding interface so tests can supply deterministic values. Do not rely on a test accidentally getting a suitable value.

## 9. Distinguishing Non-Booting Unit Tests from Integration Tests

Unit tests that do not boot the entire system still need to be complemented by integration tests at boundaries with technical risk.

| Question to Answer | Test to Use |
|---|---|
| At what threshold does free shipping apply? | Unit test for `ShippingFeePolicy` |
| Does the use case charge the right amount and save only on success? | Unit test `CheckoutService` with fake ports |
| Does the SQL repository map columns and transactions correctly? | Integration test with a test database |
| Does the HTTP adapter translate requests/responses according to the vendor contract? | Integration or contract test for the adapter |
| Does the controller map invalid requests to the right HTTP status? | Web/controller boundary test |
| Does the ordering flow work from UI to confirmation? | Selective end-to-end test |

There is no need to replace every `@SpringBootTest` with unit tests. If the goal is to verify Spring wiring, transaction configuration, or ORM mappings, a narrowly scoped context-booting test makes sense. What should be avoided is using full-application tests to verify a calculation or rule that can be invoked directly.

## 10. Signs That Architectural Boundaries Are Hindering Testing

If a business rule is difficult to test without booting the entire application, look for causes in the design:

- Domain objects inherit from framework classes or require complex annotations/configuration to instantiate.
- Rules directly call concrete repositories, HTTP clients, or static service locators.
- Constructors instantiate multiple dependencies themselves instead of receiving them from outside.
- Business logic resides in controllers, ORM entity callbacks, or event listeners that are hard to invoke independently.
- Time, environment, or randomness are read directly from global state.
- Tests must boot multiple services just to check a single simple condition.

Not every annotation makes the domain hard to test, but if instantiating an object requires a framework runtime, that is a sign to revisit the boundary. You can move rules into plain Java classes, pass dependencies via constructors, or separate ports from adapters.

## 11. Avoiding Turning Architecture into Unnecessary Abstraction Layers

Separating domain and adapters does not mean every class must have its own interface or every function needs a port. Create abstractions when there is a real dependency boundary, such as a database, external service, clock, or file system; do not create them solely to make tests look easier.

A few guidelines:

- Keep policies pure when inputs and outputs are sufficient to describe the rule.
- Place interfaces where a use case needs a capability, without necessarily mirroring the entire API of an infrastructure library.
- Use small fakes when they accurately express the required contract.
- Do not rewrite an entire database inside a fake; test SQL and transactions with integration tests.
- Do not verify internal details via mocks when public results or state are sufficient.
- Only extract a class when the new name and responsibility clarify the domain model or technical boundary.

The goal is to make rules easy to test, not to maximize the number of interfaces.

## 12. Applying Red–Green–Refactor to Independent Rules

A TDD cycle can proceed as follows:

1. **Red:** Write a test directly for the policy or domain object. Choose inputs and expected outcomes from the business rule; run the test and confirm it fails because the behavior does not yet exist.
2. **Green:** Implement minimal logic in domain/application code to pass the test. Do not boot a framework if the rule does not need one.
3. **Refactor:** Improve naming, extract policies, or clarify ports when structure impedes change. Re-run relevant unit tests.
4. **Expand boundaries:** If the use case invokes dependencies, verify orchestration using fakes/stubs. Then add separate integration tests for adapters or risky configurations.
5. **Run in CI:** Run the fast unit test group first, followed by integration tests and broader tests in the pipeline.

If a new test can only run by booting the entire application, ask yourself whether it is testing business logic or wiring/infrastructure. If it is testing logic, consider redesigning the boundary so it can be called directly. If it is testing wiring, keep the test at the integration level while limiting its count and purpose.

## 13. Design Checklist for Testing Rules Without Booting the Whole System

| Question | Passing Sign |
|---|---|
| Does the rule live in appropriate domain/application code? | Not mixed into controllers or adapters |
| Can the object be instantiated directly? | Constructor needs no framework runtime |
| Are external dependencies expressed through ports? | Use case receives interfaces via constructor |
| Do tests have deterministic data? | Time, randomness, and configuration are controlled |
| Can tests use small fakes/stubs? | No real database or external service needed for unit logic |
| Do assertions check the contract? | Verify required outcomes, state, and side effects |
| Do adapters have tests at the right boundary? | SQL, HTTP, and wiring are verified by suitable integration tests |
| Does CI group tests sensibly? | Fast unit tests and integration tests run at appropriate stages |

When business rules are separated from frameworks and infrastructure dependencies, developers can verify them with small, fast, and deterministic tests. Ports enable testing use-case orchestration with fakes or stubs; integration tests focus on verifying real adapters. This organization supports a fast-feedback Red–Green–Refactor cycle while maintaining evidence that the system still connects properly to external components.
