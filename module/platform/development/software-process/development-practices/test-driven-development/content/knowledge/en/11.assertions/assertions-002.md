# Checking Values, State, and Side Effects Across Public Boundaries

In Test-Driven Development (TDD), a test is valuable when it verifies something a user or caller can observe and rely upon. An assertion is a check that turns an expected outcome into an executable condition. When testing a business operation, you often need to verify three groups of outcomes: **return values**, **created or mutated state**, and **side effects at external boundaries**.

For example, when placing an order succeeds, checking only the returned total may not be enough. The system must also persist the order in the right status and publish an order confirmation event. Conversely, if payment is declined, the order must not be saved as confirmed and no `OrderPlaced` event may be published. These can be checked through the business API and the ports the system uses, without reading private fields or calling internal helpers.

## Assertions and Public Boundaries

An assertion compares an actual result against an expected criterion or verifies that a condition must hold. In JUnit 5, common assertions include `assertEquals`, `assertTrue`, `assertFalse`, `assertNull`, `assertNotNull`, `assertThrows`, `assertIterableEquals`, and `assertAll`.

Public boundary does not mean every Java method with the `public` modifier. It is the contract a component provides to its consumers: a use case, business API, domain method, data access port, payment gateway port, event, or endpoint. A package-private method can be an appropriate API within a module; a `public` method created solely so tests can call an internal helper can still be poor design.

When writing an assertion, ask: "Is another component entitled to rely on this outcome or interaction?" If yes, it is likely behavior worth testing. If only internal code knows about a temporary variable, helper call order, or private map structure, that is usually not something to lock down in business tests.

## Three Outcome Groups to Assert

| Group | Question | Example |
|---|---|---|
| Value | What result does the API return? | Shipping fee is `0` when the order reaches the free-shipping threshold. |
| State | After the operation, what is the observable data or state? | The order is saved with status `CONFIRMED`. |
| Side effect | What request did the system send or what event did it publish across boundaries? | Sends a payment authorization request and publishes `OrderPlaced` after saving successfully. |

A test may need all three groups. However, you do not always need assertions for every group in every test. Choose conditions that express the contract of the scenario under test. If a return value already conveys the state the caller needs to know, there is no need to repeat the same information through an internal getter.

## Running Example: Placing an Order and Authorizing Payment

Suppose the business operation has the following contract:

- An order placement request must have an order ID, customer ID, and at least one valid order line.
- The order total equals the sum of `unitPrice × quantity` across all order lines.
- The system sends a payment authorization request with the exact order ID and total amount.
- Only when payment is approved does the system save the order in status `CONFIRMED` and publish an `OrderPlaced` event.
- If payment is declined, the operation raises a business error; the order is not saved as confirmed and no event is published.
- Invalid input is rejected before calling the payment gateway.

This is an illustrative contract. A real system might require a `PENDING` state, an outbox transaction, or an asynchronous payment flow. In that case, expectations must reflect the agreed-upon contract.

### Data Types and Dependency Ports

The example uses Java 17 and JUnit 5. The following types define the API and boundaries the service uses:

```java
import java.util.List;
import java.util.Optional;

enum OrderStatus {
    CONFIRMED
}

record OrderLine(String sku, int quantity, int unitPrice) {
    int lineTotal() {
        return quantity * unitPrice;
    }
}

record PlaceOrderCommand(
        String orderId,
        String customerId,
        List<OrderLine> lines
) {}

record PaymentRequest(String orderId, int amount) {}

record PaymentResult(boolean approved, String authorizationCode) {}

record Order(
        String id,
        String customerId,
        int total,
        OrderStatus status
) {}

record OrderPlaced(String orderId, int total) {}

interface PaymentGateway {
    PaymentResult authorize(PaymentRequest request);
}

interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String id);
}

interface EventPublisher {
    void publish(OrderPlaced event);
}
```

The interfaces are ports at the boundary between business logic and infrastructure. `OrderService` does not need to know which HTTP call or SDK executes payment, whether data is stored in SQL or another store, or which message broker delivers events. What matters to the service is the contract of the ports.

### Business Service

```java
final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment was declined for order " + orderId);
    }
}

final class OrderService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository repository;
    private final EventPublisher eventPublisher;

    OrderService(
            PaymentGateway paymentGateway,
            OrderRepository repository,
            EventPublisher eventPublisher
    ) {
        this.paymentGateway = paymentGateway;
        this.repository = repository;
        this.eventPublisher = eventPublisher;
    }

    Order placeOrder(PlaceOrderCommand command) {
        validate(command);

        int total = command.lines().stream()
                .mapToInt(OrderLine::lineTotal)
                .sum();

        PaymentResult payment = paymentGateway.authorize(
                new PaymentRequest(command.orderId(), total)
        );

        if (!payment.approved()) {
            throw new PaymentDeclinedException(command.orderId());
        }

        Order order = new Order(
                command.orderId(),
                command.customerId(),
                total,
                OrderStatus.CONFIRMED
        );

        repository.save(order);
        eventPublisher.publish(new OrderPlaced(order.id(), order.total()));
        return order;
    }

    private void validate(PlaceOrderCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.lines() == null
                || command.lines().isEmpty()) {
            throw new IllegalArgumentException("Invalid order command");
        }

        boolean invalidLine = command.lines().stream().anyMatch(line ->
                line == null
                        || line.sku() == null
                        || line.sku().isBlank()
                        || line.quantity() <= 0
                        || line.unitPrice() < 0
        );

        if (invalidLine) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}
```

In this example, `placeOrder` is the business API. The `validate` method is an internal detail and is kept private. Tests will observe the return value, repository, and event publisher through their contracts.

## Using Fakes and Recording Doubles to Observe State and Side Effects

A fake is a simplified working implementation for tests, while a recording test double captures received requests or events so assertions can inspect them. They keep tests fast and repeatable without connecting to a real database, payment gateway, or message broker.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

class InMemoryOrderRepository implements OrderRepository {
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

final class RecordingPaymentGateway implements PaymentGateway {
    private final List<PaymentRequest> requests = new ArrayList<>();
    private final PaymentResult result;

    RecordingPaymentGateway(PaymentResult result) {
        this.result = result;
    }

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        requests.add(request);
        return result;
    }

    List<PaymentRequest> requests() {
        return List.copyOf(requests);
    }
}

final class RecordingEventPublisher implements EventPublisher {
    private final List<OrderPlaced> events = new ArrayList<>();

    @Override
    public void publish(OrderPlaced event) {
        events.add(event);
    }

    List<OrderPlaced> events() {
        return List.copyOf(events);
    }
}
```

`InMemoryOrderRepository.findById` is how state is observed through the repository API. Tests do not read the `orders` map directly. `RecordingPaymentGateway.requests()` and `RecordingEventPublisher.events()` expose a record of boundary interactions. They are observation surfaces designed for test doubles, not getters added to production classes solely for testing.

### Checking Value, State, and Side Effects on Success

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class OrderServiceTest {
    @Test
    void confirmsOrderAndPublishesEventAfterApprovedPayment() {
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        RecordingPaymentGateway paymentGateway = new RecordingPaymentGateway(
                new PaymentResult(true, "AUTH-123")
        );
        RecordingEventPublisher eventPublisher = new RecordingEventPublisher();
        OrderService service = new OrderService(
                paymentGateway,
                repository,
                eventPublisher
        );

        PlaceOrderCommand command = new PlaceOrderCommand(
                "O-100",
                "C-10",
                List.of(new OrderLine("SKU-1", 2, 100_000))
        );

        Order actual = service.placeOrder(command);
        Order expected = new Order(
                "O-100",
                "C-10",
                200_000,
                OrderStatus.CONFIRMED
        );

        assertEquals(expected, actual);
        assertEquals(Optional.of(expected), repository.findById("O-100"));
        assertEquals(
                List.of(new PaymentRequest("O-100", 200_000)),
                paymentGateway.requests()
        );
        assertEquals(
                List.of(new OrderPlaced("O-100", 200_000)),
                eventPublisher.events()
        );
    }
}
```

This test verifies four meaningful facts:

1. The API returns the order with the right ID, customer, total, and status.
2. The repository can retrieve the saved order.
3. The payment gateway receives the exact order ID and amount.
4. The `OrderPlaced` event is published with the right payload.

This is a service-level unit test with dependencies replaced by test doubles. It proves the service coordinates properly according to the simulated contracts. It does not yet prove that the database adapter writes data properly or that the message broker delivers events successfully; those behaviors require separate integration tests.

## Checking State When the Business Operation Fails

A test does not only verify what happens. It also needs to verify which side effects must not occur. If payment is declined, the system must not save a confirmed order and must not publish an `OrderPlaced` event.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class OrderServiceFailureTest {
    @Test
    void doesNotSaveOrPublishWhenPaymentIsDeclined() {
        InMemoryOrderRepository repository = new InMemoryOrderRepository();
        RecordingPaymentGateway paymentGateway = new RecordingPaymentGateway(
                new PaymentResult(false, null)
        );
        RecordingEventPublisher eventPublisher = new RecordingEventPublisher();
        OrderService service = new OrderService(
                paymentGateway,
                repository,
                eventPublisher
        );

        PlaceOrderCommand command = new PlaceOrderCommand(
                "O-101",
                "C-10",
                List.of(new OrderLine("SKU-1", 1, 200_000))
        );

        assertThrows(
                PaymentDeclinedException.class,
                () -> service.placeOrder(command)
        );

        assertEquals(Optional.empty(), repository.findById("O-101"));
        assertEquals(List.of(), eventPublisher.events());
        assertEquals(
                List.of(new PaymentRequest("O-101", 200_000)),
                paymentGateway.requests()
        );
    }
}
```

`assertThrows` verifies the right business exception type. Subsequent assertions verify that the repository contains no order and the event publisher received no events. The test also verifies that the payment gateway was called once with the required amount. This is how you check both the error outcome and permitted or forbidden side effects.

### Checking Invalid Input Before Calling Dependencies

```java
@Test
void rejectsInvalidLineWithoutCallingPaymentGateway() {
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    RecordingPaymentGateway paymentGateway = new RecordingPaymentGateway(
            new PaymentResult(true, "AUTH-123")
    );
    RecordingEventPublisher eventPublisher = new RecordingEventPublisher();
    OrderService service = new OrderService(
            paymentGateway,
            repository,
            eventPublisher
    );

    PlaceOrderCommand command = new PlaceOrderCommand(
            "O-102",
            "C-10",
            List.of(new OrderLine("SKU-1", 0, 200_000))
    );

    assertThrows(
            IllegalArgumentException.class,
            () -> service.placeOrder(command)
    );

    assertEquals(List.of(), paymentGateway.requests());
    assertEquals(Optional.empty(), repository.findById("O-102"));
    assertEquals(List.of(), eventPublisher.events());
}
```

Here, not calling `PaymentGateway` is part of the contract: invalid data must be blocked before producing a payment side effect. The assertion on the recording gateway checks an interaction at a business boundary, not the call order of private helpers.

## Choosing the Right Assertion

JUnit offers many assertions. Pick the one that makes test intent clear and failure messages helpful.

| Assertion | Purpose | Example |
|---|---|---|
| `assertEquals(expected, actual)` | Compare values or objects. | `assertEquals(200_000, order.total())` |
| `assertTrue(condition)` | Assert a condition must be true. | `assertTrue(order.status() == OrderStatus.CONFIRMED)` |
| `assertFalse(condition)` | Assert a condition must be false. | `assertFalse(repository.findById("O-1").isPresent())` |
| `assertNull(actual)` / `assertNotNull(actual)` | Check nullability when nullability is part of the contract. | `assertNotNull(response)` |
| `assertThrows(Type.class, executable)` | Assert an operation throws the expected exception. | `assertThrows(PaymentDeclinedException.class, action)` |
| `assertIterableEquals(expected, actual)` | Compare iterable contents and order. | Compare an event list in guaranteed order. |
| `assertAll(...)` | Run multiple independent assertions and report all failures. | Check multiple fields of a result. |

With `assertEquals`, the first argument is expected and the second is actual. Writing them in this order keeps tests consistent for readers and JUnit reports. For objects, equality should reflect what needs comparing; Java `record` types provide component-wise equality, while regular classes may need `equals`/`hashCode` or field-by-field checks via their API.

### Using `assertAll` for Multiple Independent Attributes

```java
assertAll(
        () -> assertEquals("O-100", order.id()),
        () -> assertEquals("C-10", order.customerId()),
        () -> assertEquals(200_000, order.total()),
        () -> assertEquals(OrderStatus.CONFIRMED, order.status())
);
```

`assertAll` executes the assertions in the group and aggregates independent failures, allowing the report to show multiple wrong attributes in a single run. Group only checks that do not depend on each other. If the second assertion is meaningful only when the first succeeds, separate them or verify the precondition first.

### Checking Exceptions and Error Details

When the exception type is part of the contract, `assertThrows` is sufficient. If an error code or specific information is also promised to the caller, you can inspect it further:

```java
PaymentDeclinedException error = assertThrows(
        PaymentDeclinedException.class,
        () -> service.placeOrder(command)
);

assertEquals(
        "Payment was declined for order O-101",
        error.getMessage()
);
```

Do not check the entire message if it is only intended for internal logging and may change. Check the part callers need to handle the error; avoid coupling tests to wording that is not part of the contract.

## Checking Side Effects with Mockito

Recording fakes work well when you want to inspect data sent through a port. Mockito is useful when you need to verify a specific interaction or invocation count. For instance, with a mocked `PaymentGateway`:

```java
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import static org.mockito.ArgumentMatchers.any;

// After calling the service with invalid input:
verify(paymentGateway, never()).authorize(any());
```

Or after placing an order successfully:

```java
verify(paymentGateway).authorize(new PaymentRequest("O-100", 200_000));
verify(eventPublisher).publish(new OrderPlaced("O-100", 200_000));
```

These assertions are appropriate if sending the payment request and publishing the event are part of the contract. Do not verify every call or the order of internal helpers. For example, if `OrderService` calls `calculateTotal()` then `validate()` or vice versa without the caller observing that order, tests should not lock it down.

A useful rule is to prefer checking state/outcomes when they suffice to prove behavior, and verify interactions when the call itself—or absence of a call—is meaningful. If checking both outcomes and interactions, each assertion should add a genuinely valuable perspective.

## Checking Side-Effect Ordering When Order Is Part of the Contract

Not all ordering is an internal detail. In the order placement example, the requirement explicitly states that the order must be saved before publishing the `OrderPlaced` event. If the event were published first and saving subsequently failed, event consumers could believe the order exists when it was never persisted.

You can use a shared recording double to record event ordering across two ports:

```java
List<String> timeline = new ArrayList<>();

OrderRepository repository = new InMemoryOrderRepository() {
    @Override
    public void save(Order order) {
        super.save(order);
        timeline.add("saved");
    }
};

EventPublisher publisher = event -> timeline.add("published");
```

In real code, if you need this technique, `InMemoryOrderRepository` can be designed non-`final`, or you can use a dedicated fake implementing the interface. After calling the order placement API, the assertion can be:

```java
assertEquals(List.of("saved", "published"), timeline);
```

Check ordering only when requirements or integration contracts genuinely depend on it. If the call order of two internal helpers can change without affecting the outcome, checking that order makes tests brittle.

In distributed systems, saving data and publishing events often cannot be guaranteed atomic through two sequential calls alone. A transactional outbox pattern or equivalent mechanism may be necessary. Unit tests verify the service's decision; integration tests must verify that real transactions and the outbox ensure events are neither lost nor published in an inconsistent state.

## State Should Be Observed Through Contracts

State may reside in memory, a database, an aggregate, a session, or an external system. Choose the right boundary to assert:

- For domain aggregates, read state via public methods or properties of the aggregate.
- For persisted data, query via the repository or a supported read API.
- For workflow state, observe business statuses such as `PENDING`, `CONFIRMED`, `CANCELLED`.
- For external state, use the adapter API or integration tests against a test service.

Do not use reflection to read private fields merely because no getter exists. If that state matters to callers, consider exposing it in the return value or a meaningful read API. If the state is merely a temporary detail, it does not need a direct assertion; check the final outcome it produces.

Some behaviors cannot be observed synchronously right after a call. For instance, the system pushes a command to a queue and a worker processes it later. In that case, a test can observe the message sent at the publisher, then use integration or acceptance tests to verify the worker updates state. Do not add arbitrary `sleep` calls to wait; use synchronization mechanisms or condition polling with timeouts supported by your framework.

## Avoiding Weak Assertions and Internal-Detail Assertions

A weak assertion can let tests pass even when behavior is wrong:

```java
assertNotNull(service.placeOrder(command));
```

If the contract requires the right total, status, and side effects, checking only non-null is not enough. Assert the important outcomes:

```java
Order order = service.placeOrder(command);

assertEquals(200_000, order.total());
assertEquals(OrderStatus.CONFIRMED, order.status());
```

Conversely, overly detailed assertions can lock down the implementation:

```java
assertEquals("validate", invocationLog.get(0));
assertEquals("calculate", invocationLog.get(1));
assertEquals("map", invocationLog.get(2));
```

If this sequence is not part of the contract, restructuring the code will break the test without any business defect. Assert return values, saved state, or side effects that truly matter.

Other common mistakes:

- **Checking only the return value:** overlooking persisted state or required published events.
- **Checking only interactions:** verifying a method was called without verifying correct data or final state.
- **Reading private fields with reflection:** coupling tests to structure and hindering refactoring.
- **Verifying too many calls:** turning tests into a duplicate of the implementation.
- **Mocking every object:** complicating setup and risking inaccurate simulation of dependency behavior. Use real objects for value objects and fakes/stubs for boundaries needing control.
- **Skipping negative-path checks:** business bugs often stem from a side effect still happening when conditions forbid it.
- **Confusing fakes with real integration:** a fake repository does not prove SQL, transactions, or database adapter mappings are right.
- **Asserting unstable internal messages:** assert only error details that callers genuinely need to rely on.

## Splitting Tests by Level

Assertions across public boundaries are used across multiple test levels, though the kind of evidence differs:

| Level | Observed boundary | What is verified |
|---|---|---|
| Unit test | Class/use-case API and test doubles for ports. | Business decisions, values, simulated state, and contract-level interactions. |
| Integration test | Real adapter, test database, message broker, or sandbox service. | Mapping, transactions, serialization, configuration, and actual communication. |
| Contract test | API or messages between consumer and provider. | Structure and semantics of the integration contract. |
| Acceptance/end-to-end | Business flow from the user's perspective. | Outcomes and side effects across multiple components in critical journeys. |

You do not need to cram every check into a single end-to-end test. Use unit tests for fast feedback, integration tests to verify adapters, and contract tests to protect communication. Keep a few high-value end-to-end flows to confirm components collaborate properly in a realistic environment.

## Workflow for Writing Assertions in the TDD Loop

1. **Describe the behavior via the business API.** Clearly state who calls what operation, with what inputs, and what can be observed afterward.
2. **Identify the three outcome groups.** Decide whether return values, state, and side effects need checking.
3. **Establish the oracle.** Derive expectations from requirements, acceptance criteria, or verified examples; do not call the same production logic to compute expectations.
4. **Prepare test doubles at boundaries.** Use stubs to control responses, fakes to simulate simple state, and recording spies to capture meaningful interactions.
5. **Write sufficiently strong assertions.** Check contract attributes and side effects; avoid reading private details.
6. **Run Red.** Confirm the test fails because the behavior is missing or wrong. Compilation, discovery, or setup errors are not valid business Red evidence.
7. **Write minimal code for Green.** Make assertions pass without adding unrequested behavior.
8. **Refactor.** Improve structure and re-run tests; keep expectations and assertion meaning intact.
9. **Expand evidence.** Run integration, contract, or acceptance tests when changes touch corresponding boundaries.

```mermaid
flowchart TD
    A[Choose business behavior] --> B[Identify values, state, side effects]
    B --> C[Write assertions via public API]
    C --> D[Run Red]
    D --> E[Minimal implementation]
    E --> F[Run Green]
    F --> G[Refactor, keeping contract intact]
    G --> H[Re-run and check related boundaries]
    H --> I[Complete evidence]
```

## Assertion Review Checklist

- [ ] Test name describes the business condition and outcome.
- [ ] Expected values have a clear source independent of the logic under test.
- [ ] Assertions check meaningful return values, not merely non-null.
- [ ] State is observed through supported APIs, repositories, or boundaries.
- [ ] Important side effects are verified via outgoing payloads or recorded events.
- [ ] Failure cases verify both the right error and the absence of forbidden side effects.
- [ ] Interactions are verified only when part of the contract; internal helper order is not locked down.
- [ ] Test doubles are used at appropriate boundaries; real adapters have separate integration tests.
- [ ] Assertions are strong enough to catch important bugs without depending on implementation details.
- [ ] Tests remain intact when internal helpers are renamed, split, or merged.

Checking values, state, and side effects across public boundaries ensures tests reflect what the software truly promises. When assertions rely on trustworthy oracles, observe through business APIs, and verify only meaningful interactions, the test suite both catches real defects and enables safe internal restructuring. This is the foundation for the Red–Green–Refactor cycle to deliver fast feedback and preserve behavioral quality over time.
