# What is a test double and when to use it

A unit test often needs to verify a component while that component depends on a database, payment gateway, mail service, system clock, or another service. If every test run calls real systems, tests can be slow, hard to repeat, and fail for reasons outside the behavior under test. A test double helps control these dependencies in the test environment.

A test double is an object used in place of a real dependency to produce deterministic responses, record interactions, or provide a simplified working implementation. As a result, the test can focus on the behavior of the component under test (System Under Test – SUT). However, test doubles must be used purposefully: replacing too many components can cause tests to only confirm assumptions made by the test author.

This lesson belongs to the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, chapter **Test Doubles**. The module guides practicing Test-Driven Development following the Red–Green–Refactor cycle, using JUnit, test doubles, edge case testing, and handling dependencies to achieve fast feedback and safe code changes.

## 1. What is a test double?

In a test, the SUT is the component whose behavior we want to verify. The objects that the SUT collaborates with are called dependencies (collaborators). A test double stands in for one or more dependencies so the test can control conditions and observe outcomes.

For example, `CheckoutService` might call `PaymentGateway` to collect payment and `OrderRepository` to save the order. When verifying the rule “if the payment gateway declines, the order must not be marked as paid”, we do not necessarily need to call a real payment gateway. A test double can return a declined result on demand so the test can check the order status.

Test doubles are usually created via a simple class written by the team, a mocking library, or a fake available in test support. They can replace dependencies at boundaries such as:

- External systems: payment gateways, partner APIs, SMS or email services.
- Infrastructure: databases, message queues, file systems.
- Non-deterministic sources: clocks, random number generators, UUIDs, or environment data.
- Slow or hard-to-set-up components: a computation-heavy service or an adapter requiring extensive configuration.

The goal is to create controllable test conditions, not to simulate the entire real system. A good test double has a small scope, accurately reflects the contract the SUT needs, and makes the test's intent readable.

## 2. Why use test doubles?

Test doubles are useful when real dependencies make tests hard to run fast, hard to repeat, or hard to set up the scenario under test.

### Controlling dependency responses

We can instruct a payment gateway to return approved, declined, or timeout without creating a real transaction. This helps test every execution branch, including rare errors.

### Increasing feedback speed

A unit test using in-memory objects usually runs faster than a test that has to start a database, make network calls, or wait for external services. Fast feedback keeps the Red–Green–Refactor loop short and encourages running tests frequently.

### Making tests stable and repeatable

Results no longer depend on the network, shared data, or the state of external systems. For time, randomness, and environment configuration, we can supply fixed values.

### Verifying boundary interactions

Some behaviors are expressed through interactions, such as requiring a payment request to be sent with the exact amount, or not sent at all when the cart is invalid. A test double can record and allow verifying that interaction.

### Isolating the SUT's responsibility

When a test replaces external dependencies, test failures are usually easier to trace back to the SUT's logic. If a test calls many real systems at once, a network error can obscure the behavior being verified.

Test doubles do not replace all testing against real systems. They verify how the SUT reacts to a simulated contract. Integration tests are still needed to verify adapters, configuration, data mapping, and communication between real components.

## 3. Five common types of test doubles

The terms below are commonly used in Gerard Meszaros's classification of test doubles. In practice, the boundaries between them sometimes shift depending on the library or how a team uses them; pay attention to the object's purpose in the test.

| Type | Role | Usage example |
|---|---|---|
| Dummy | An object passed in but not used by the test in that scenario | A context unrelated to the behavior under test |
| Stub | Returns predefined data or responses | A payment gateway that always returns `approved` |
| Fake | A simplified but working implementation | An in-memory order repository |
| Spy | Records calls or passed data for later inspection | A recorder of sent notifications |
| Mock | Configured with interaction expectations and verifies those expectations | Verifying the payment gateway was called once with the right amount |

### Dummy – an unused object

A dummy only exists to satisfy a method or constructor signature. The test does not care about its behavior, and the execution path under test does not call it.

```java
record RequestContext(String traceId) {}

@Test
void createsDraft_whenCartIsValid() {
    RequestContext unusedContext = new RequestContext("test-trace");

    Order order = orderService.createDraft(validCart(), unusedContext);

    assertEquals(OrderStatus.DRAFT, order.status());
}
```

In this example, `unusedContext` is only a dummy if `createDraft` does not read or use the context in this execution path. If the SUT checks `traceId` or logs based on it, that object participates in the behavior and is no longer a pure dummy.

A dummy should not contain complex logic or state. If a response is needed, use a stub; if calls need to be recorded, use a spy or mock.

### Stub – providing fixed responses

A stub returns predefined values so the test can check how the SUT handles the result. A stub typically does not verify that a method was called; the focus is on the output or state of the SUT.

```java
interface PaymentGateway {
    PaymentResult charge(long amountInVnd);
}

record PaymentResult(boolean approved) {
    static PaymentResult approvedResult() {
        return new PaymentResult(true);
    }

    static PaymentResult declinedResult() {
        return new PaymentResult(false);
    }
}

@Test
void marksOrderAsPaid_whenPaymentIsApproved() {
    PaymentGateway approvedGateway = amount -> PaymentResult.approvedResult();
    CheckoutService service = new CheckoutService(approvedGateway, new InMemoryOrderRepository());

    Order order = service.checkout(100_000);

    assertEquals(OrderStatus.PAID, order.status());
}
```

The lambda in the example is a stub because it always returns an approved response. The test does not need to connect to a payment provider. Another stub returning `declinedResult()` can be created to test the declined branch.

A stub can also return different data based on parameters. For example, `InventoryGateway` might return stock 10 for SKU A and 0 for SKU B. Keep stub logic simple; if it starts containing many business rules, you may be building another implementation rather than a test double.

### Fake – a simplified working version

A fake has real behavior but is simpler than the production implementation. An in-memory repository is a common example:

```java
interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String id);
}

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}
```

This fake stores orders in a `Map` instead of a database. It allows tests to verify saving and querying without setting up a database. However, it cannot verify SQL, transactions, indexes, mapping, or concurrency behavior of the real database.

A fake is suitable when a test needs a dependency with multiple related behaviors or needs to persist state across multiple calls. Keep the fake small and faithful to the interface contract. If the fake grows complex, has many branches, or begins simulating entire infrastructure, consider using a real test system at the integration test layer.

### Spy – recording calls

A spy records information about interactions so the test can inspect them after the action takes place. You can write a simple spy yourself:

```java
interface NotificationGateway {
    void sendOrderConfirmation(String email, String orderId);
}

final class RecordingNotificationGateway implements NotificationGateway {
    private final List<String> recipients = new ArrayList<>();

    @Override
    public void sendOrderConfirmation(String email, String orderId) {
        recipients.add(email);
    }

    List<String> recipients() {
        return List.copyOf(recipients);
    }
}
```

The test can confirm that the notification was sent to the appropriate address:

```java
@Test
void sendsConfirmationToCustomer_whenOrderIsCreated() {
    RecordingNotificationGateway notifications = new RecordingNotificationGateway();
    OrderService service = new OrderService(repository, notifications);

    service.createOrder(customerWithEmail("lan@example.com"), validCart());

    assertEquals(List.of("lan@example.com"), notifications.recipients());
}
```

A spy is appropriate when the interaction is part of the observable behavior. Do not record every internal call. For example, a test usually does not need to know which helper the SUT calls before another helper if that order is not part of the contract.

### Mock – verifying interaction expectations

A mock allows declaring expected interactions upfront and then verifying that the SUT performed those interactions. Libraries like Mockito help create mocks, define responses, and verify calls.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway paymentGateway;

    @Mock
    OrderRepository orderRepository;

    @Test
    void requestsPaymentWithOrderTotal_whenCheckoutStarts() {
        when(paymentGateway.charge(100_000))
                .thenReturn(PaymentResult.approvedResult());
        CheckoutService service = new CheckoutService(paymentGateway, orderRepository);

        service.checkout(100_000);

        verify(paymentGateway).charge(100_000);
    }
}
```

This example both configures the mock to return a predefined result (stub role) and verifies the `charge` call with the right amount (mock role). This is common usage in Mockito. One object can take on multiple test double roles depending on how it is configured.

Only verify an interaction when it is meaningful to the contract. If what matters is that the order has status `PAID`, prefer state assertions. Do not verify every repository or helper call just to lock down the current implementation; that makes tests brittle during refactoring even when behavior does not change.

## 4. Distinguishing stub, spy, and mock in usage

These three types are often confused because mocking libraries can create all of them. Distinguish them by the question the test wants to answer:

| Question of the test | Suitable type | Focus |
|---|---|---|
| “What result does the dependency return?” | Stub | Controlling inputs to the SUT |
| “With what data was the dependency called?” | Spy | Recording interactions for later assertion |
| “Did the SUT perform the required interaction?” | Mock | Setting and verifying expectations |
| “Do I need a simple version that still stores and queries data?” | Fake | Working behavior with simple state |

A stub does not necessarily know how many times it was called. A mock typically has explicit expectations on call counts or arguments. A spy usually records events that occurred for the test to inspect itself. Frameworks may name them differently, so read the behavioral semantics rather than relying solely on annotation or class names.

## 5. When should you use a test double?

Not every dependency needs to be replaced. Consider using a test double when one or more of the following conditions hold:

### The dependency is outside the test's control

For example, a third-party API may change, be rate-limited, or be unavailable. A stub allows testing response-handling logic without depending on the real service's state.

### Need to test hard-to-reproduce errors

Timeouts, connection drops, payment declines, invalid responses, or write errors can be hard to trigger reliably in a real system. A stub can provide that exact scenario.

### The dependency is slow or resource-intensive

If a unit test must start a container, database, or large service just to verify a small rule, consider replacing the dependency at the boundary. Keep integration tests separate to test the real integration.

### Need to verify external interactions

If the contract requires emitting a message, sending a payment request, or not calling a service when input is invalid, a spy or mock can help verify behavior at the boundary.

### The dependency produces non-deterministic results

A real clock, random numbers, or randomly generated IDs can make tests hard to repeat. Passing `Clock`, `Random`, or an ID generator interface into the SUT helps the test supply fixed values.

Example with Java's clock:

```java
Clock fixedClock = Clock.fixed(
        Instant.parse("2026-01-15T10:00:00Z"),
        ZoneOffset.UTC
);
PasswordResetService service = new PasswordResetService(repository, fixedClock);
```

The test can verify token expiration based on a fixed instant instead of depending on real wall-clock time at runtime. In production, the application passes `Clock.systemUTC()` or a clock matching the system's timezone rules.

## 6. When should you not use a test double?

Misusing test doubles can reduce the value of tests. Consider keeping real dependencies in the following cases:

- **Simple, pure objects:** value objects, small calculations, or in-memory collections are usually easy to use directly and do not need mocking.
- **The behavior itself is what needs testing:** if a test aims to verify SQL, transactions, serialization, or adapter configuration, replacing the real component with a mock removes the very part under test.
- **The mock merely echoes the SUT's data:** if a mock is configured to return a single value and the test only asserts that value, the test may not be checking meaningful logic.
- **Tests become tightly coupled to implementation:** verifying too many internal calls, non-contractual call ordering, or private methods makes refactoring difficult.
- **Overly complex fakes:** a fake simulating many database or external provider rules can have its own bugs and create a false sense of security.

A useful rule of thumb is to use real objects for cheap, deterministic, easy-to-construct dependencies; use fakes when simple stateful behavior is needed; and use stubs or mocks when controlling responses or verifying boundary interactions.

## 7. Supplying dependencies so they can be replaced in tests

To use test doubles, the SUT needs a seam where dependencies can be substituted. Dependency injection (DI) is a way of supplying dependencies from outside rather than having the SUT construct all required objects itself.

For required dependencies, constructor injection usually expresses the contract clearly:

```java
final class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;

    CheckoutService(PaymentGateway paymentGateway,
                    OrderRepository orderRepository) {
        this.paymentGateway = Objects.requireNonNull(paymentGateway);
        this.orderRepository = Objects.requireNonNull(orderRepository);
    }

    Order checkout(long amountInVnd) {
        if (amountInVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        Order order = new Order(amountInVnd);
        PaymentResult result = paymentGateway.charge(amountInVnd);
        if (result.approved()) {
            order.markPaid();
        } else {
            order.markPaymentDeclined();
        }
        orderRepository.save(order);
        return order;
    }
}
```

In production, the constructor receives the real payment adapter and repository. In unit tests, it receives a stub, fake, or mock. Both share the same interface, so the SUT does not need to know whether the provided object is real or double.

Do not create an interface for every class solely to make it mockable. Create abstractions at meaningful boundaries: where implementations may change, where communicating with infrastructure, or where isolation is needed in tests. For a simple value class with no external dependencies, using it directly is usually clearer.

## 8. Complete example: testing payment outcomes with stub and fake

Suppose `CheckoutService` takes `PaymentGateway` and `OrderRepository`. We want to verify that when payment is declined, the order is saved with status `PAYMENT_DECLINED`.

In the test, we can use a stub for the payment gateway and a fake for the repository:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> savedOrders = new ArrayList<>();

    @Override
    public void save(Order order) {
        savedOrders.add(order);
    }

    List<Order> savedOrders() {
        return List.copyOf(savedOrders);
    }
}

class CheckoutServiceTest {
    @Test
    void savesDeclinedOrder_whenPaymentIsRejected() {
        PaymentGateway declinedGateway = amount -> PaymentResult.declinedResult();
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        CheckoutService service = new CheckoutService(declinedGateway, repository);

        Order returnedOrder = service.checkout(100_000);

        assertEquals(OrderStatus.PAYMENT_DECLINED, returnedOrder.status());
        assertEquals(1, repository.savedOrders().size());
        assertEquals(OrderStatus.PAYMENT_DECLINED,
                repository.savedOrders().get(0).status());
    }
}
```

The stub always returns declined; the fake stores orders sent to it. The test asserts both the returned object's status and the saved status. The test does not need to connect to a real payment gateway or database.

If we also need to verify that the SUT does not send a payment when the amount is invalid, a mock or spy can verify `charge` was not called. But first check whether that belongs to `CheckoutService`'s contract. If the important behavior is simply throwing `IllegalArgumentException`, an exception assertion may already suffice; there is no need to verify every side interaction.

## 9. Combining test doubles with edge cases and errors

Test doubles are especially useful for testing branches that rarely occur in normal environments. For example, with a payment gateway:

| Dependency response | SUT behavior to verify |
|---|---|
| Payment approved | Order transitions to `PAID` |
| Payment declined | Order transitions to declined status or keeps status per contract |
| Timeout | Handled according to confirmed timeout policy; do not assume transaction definitely failed |
| Connection error | Returns error or retries according to specified policy |
| Invalid response | Do not mark order as paid without valid confirmation |
| Duplicate response | Do not create duplicate side effects if contract requires idempotency |

Rules such as retry counts, timeouts, intermediate states, or handling uncertain transaction outcomes must come from confirmed requirements. Do not invent retry counts just because a test double can simulate a timeout.

When using a stub for an error case, assert both observable results and important side effects. For example, if payment is declined, the order may be saved in an appropriate status; if timed out, the system may need to save a pending-verification status rather than immediately marking it failed. Expected outcomes must be based on business and integration contracts.

## 10. Ensuring test doubles reflect the real contract

A major risk is that a fake or stub behaves differently from the production implementation. Unit tests using doubles may pass while the real system fails upon integration. To reduce this risk:

- **Base on the same interface:** test doubles and real adapters should follow the same contract regarding parameters, results, errors, and state.
- **Keep doubles simple:** implement only the part of behavior tests need; do not build a complex replica of an external system.
- **Use contract tests where appropriate:** run the same contract test suite against both fakes and real adapters to confirm they satisfy shared rules.
- **Have integration tests:** verify real communication with databases, brokers, or APIs in a controlled test environment.
- **Verify failure assumptions:** timeouts, retries, and idempotency need verification at real boundaries, not solely via stubs.
- **Update when contracts change:** when interfaces or integration rules change, review both doubles and tests using them.

For example, if `InMemoryOrderRepository` stores objects by ID while the real database has unique constraints or transactions, the fake must not give the impression those behaviors were tested. Document the fake's limitations and let integration tests verify the database side.

## 11. Common mistakes when using test doubles

| Mistake | Consequence | Improvement |
|---|---|---|
| Mocking every dependency even when simple | Verbose, hard-to-read tests and higher maintenance cost | Use real objects for value objects and pure logic |
| Verifying every internal call | Tests break on refactoring even when behavior is unchanged | Only verify interactions that belong to the contract |
| Stubs returning unrealistic data | Tests pass under impossible conditions | Cross-check responses against real contracts and data |
| Fakes simulating too much infrastructure | Fakes develop their own bugs and become hard to sync | Keep fakes minimal; add integration tests |
| Sharing stateful doubles across tests | Tests depend on execution order | Create fresh doubles or reset state per test |
| Using mocks to replace integration tests | Misses mapping, configuration, or protocol errors | Test boundaries with real adapters and infrastructure |
| Using spies to observe private details | Tests become coupled to implementation | Observe public results and interactions |
| Encoding unconfirmed error policies in stubs | Tests protect an unverified business assumption | Clarify requirements before locking in expected behavior |

## 12. Workflow for choosing and using test doubles

When writing a new test, you can follow these steps:

1. **Identify the SUT:** which component or behavior is being tested?
2. **List dependencies:** which dependencies affect the outcome or create side effects?
3. **Decide scope:** which dependencies can be used real, and which need replacing to keep tests fast and deterministic?
4. **Choose double type:** dummy, stub, fake, spy, or mock based on testing purpose.
5. **Supply via clear boundaries:** prefer constructor injection for required dependencies.
6. **Write behavioral tests:** set conditions, invoke SUT, and verify meaningful results or interactions.
7. **Run independently:** ensure tests do not rely on state created by other tests.
8. **Add integration checks:** verify real adapters follow the contract simulated by doubles.

In TDD, test doubles can be introduced right at the Red step to describe a specific scenario. In the Green step, write minimal code to make the test pass. In the Refactor step, review dependency boundaries and simplify doubles if they reflect too many internal details.

## 13. Checklist before accepting a test double

- [ ] Clearly identified the SUT and the dependency being replaced.
- [ ] Specific reason for using a double: speed, determinism, error control, or interaction verification.
- [ ] Chosen double type fits the goal: dummy, stub, fake, spy, or mock.
- [ ] Double only simulates the contract slice needed by the test without unnecessary complex business logic.
- [ ] Double's responses and data reflect a valid scenario per requirements.
- [ ] Test verifies observable behavior, not non-contractual implementation details.
- [ ] Double is freshly created or reset so tests are independent and runnable in isolation.
- [ ] Important real-dependency behaviors are still verified via integration or contract tests.
- [ ] Limitations of fakes or stubs are understood and not mistaken for proof that real integration works.
- [ ] When dependency contracts change, related doubles and tests are reviewed and updated.

Test doubles help control dependencies so unit tests are fast, stable, and able to exercise scenarios hard to reproduce with real systems. When choosing the right type of double and using them only at necessary boundaries, tests stay focused on SUT behavior, support the Red–Green–Refactor cycle, and retain confidence through contract and integration checks against real components.
