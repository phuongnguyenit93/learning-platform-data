# Separating Pure Computation from Side-Effecting Operations

In Test-Driven Development (TDD), separating pure computation from operations with side effects makes tests fast, stable, and easy to understand. Pure computation takes input data, applies rules, and returns a result without reading or writing external state. Side-effecting operations are actions that interact with the outside world, such as querying a database, making network calls, writing files, sending notifications, reading the system clock, or generating random numbers.

When these two kinds of responsibilities are mixed in the same method, a test for a small rule may have to start a database, configure network services, or control time. When you separate them, you can test logic directly with data and use test doubles to control external boundaries. This structure is often called **Functional Core, Imperative Shell**: a core that processes pure rules, and a shell that coordinates side effects.

The goal is not to eliminate all side effects from an application. Real software needs to read and write data, communicate with users, and talk to other systems. The goal is to gather those effects at clear boundaries so business rules can be tested independently.

## 1. Distinguishing Pure Computation and Side Effects

A pure function has two main characteristics:

- Given the same inputs, the function always returns the same result.
- Calling the function does not modify external state and produces no observable effects outside its return value.

For example, calculating the subtotal from a list of order lines is a pure calculation if the input data is not mutated:

```java
import java.math.BigDecimal;
import java.util.List;

record OrderLine(String sku, int quantity, BigDecimal unitPrice) {}

final class OrderPricing {
    BigDecimal subtotal(List<OrderLine> lines) {
        return lines.stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

With the same list of order lines, `subtotal` returns the same total. The method does not access a repository, read a clock, or mutate the list. You can call it repeatedly in tests without cleaning up state.

By contrast, the following actions have side effects or depend on external state:

| Action | Why is it impure? | How to control in tests |
|---|---|---|
| Reading an order from the database | Result depends on stored data and environment state. | Fake repository or integration test with a test database. |
| Writing an order | Modifies persisted state. | Fake to inspect state, or mock if contract interaction must be verified. |
| Calling a payment gateway | Network communication and may create real transactions. | Stub/mock payment gateway in unit tests; separate contract/integration tests. |
| Reading `Instant.now()` | Result changes depending on execution time. | Pass the timestamp into the function or inject `Clock`. |
| Generating a UUID or random number | Result changes across invocations. | Generate the ID outside the calculation and pass it in. |
| Writing logs or sending emails | Produces output outside the function call. | Verify at the boundary when that action is part of the requirement. |

A method can perform both calculations and side effects. That is not necessarily wrong in every situation, but it makes logic harder to test in isolation. When the calculation involves multiple rules or needs reuse, consider extracting it.

## 2. The Functional Core, Imperative Shell Model

The processing flow can be visualized in two parts:

```mermaid
flowchart LR
    A[Imperative Shell: receive request] --> B[Read data and time]
    B --> C[Functional Core: pure calculation]
    C --> D[Imperative Shell: call external services]
    D --> E[Persist result and emit notifications]
    E --> F[Return result to caller]
```

The **Functional Core** holds rules expressible in terms of inputs and outputs: pricing, applying discounts, determining eligibility, state transitions under rules, or allocation planning. It does not need to know whether data came from PostgreSQL, a REST API, or a file.

The **Imperative Shell** receives requests, fetches data, supplies timestamps or IDs, calls the pure core, performs side effects, and returns results to the caller. This part typically orchestrates a use case and can be tested using fakes, stubs, or mocks at its boundaries.

You do not need to create a separate module or framework for each part. Sometimes a single orchestrating service class and a pure calculation class are enough. Boundaries should reflect real responsibilities and make tests simpler.

## 3. Example: Separating Quote Calculation from the Checkout Flow

Suppose the system needs to generate an order quote. Current rules are:

- Subtotal equals the sum of quantity times unit price for each line.
- If the subtotal reaches 500,000 VND, the customer gets a 10% discount.
- Shipping fee is 30,000 VND below the free-shipping threshold; from 500,000 VND upward, shipping is free.

First, represent the calculation result with an immutable type:

```java
import java.math.BigDecimal;

record Quote(
    BigDecimal subtotal,
    BigDecimal discount,
    BigDecimal shippingFee,
    BigDecimal total
) {}
```

The pure computation takes the list of order lines and returns a quote:

```java
import java.math.BigDecimal;
import java.util.List;

final class QuoteCalculator {
    private static final BigDecimal DISCOUNT_THRESHOLD =
        new BigDecimal("500000");
    private static final BigDecimal DISCOUNT_RATE =
        new BigDecimal("0.10");
    private static final BigDecimal STANDARD_SHIPPING =
        new BigDecimal("30000");

    Quote calculate(List<OrderLine> lines) {
        BigDecimal subtotal = lines.stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        BigDecimal discount = subtotal.compareTo(DISCOUNT_THRESHOLD) >= 0
            ? subtotal.multiply(DISCOUNT_RATE)
            : BigDecimal.ZERO;

        BigDecimal shippingFee = subtotal.compareTo(DISCOUNT_THRESHOLD) >= 0
            ? BigDecimal.ZERO
            : STANDARD_SHIPPING;

        BigDecimal total = subtotal.subtract(discount).add(shippingFee);

        return new Quote(subtotal, discount, shippingFee, total);
    }
}
```

This example uses `BigDecimal` to represent money and compares values with `compareTo`. Rounding rules are omitted because the current business assumption does not require rounding the discount portion; in a real product, scale and rounding mode must be explicitly specified. Validating quantities, negative prices, or empty lists should also be defined in the input contract before adding them.

To stay focused on pricing rules, the snippet assumes `lines` is non-empty, quantities are positive, and unit prices are non-negative; the request-receiving layer is responsible for validating these conditions before calling the calculator. If the product allows empty carts or has separate shipping policies, describe those rules with tests before changing the calculation.

The pure core can be tested without mocks:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class QuoteCalculatorTest {

    private final QuoteCalculator calculator = new QuoteCalculator();

    @Test
    void calculatesDiscountAndFreeShippingAtThreshold() {
        List<OrderLine> lines = List.of(
            new OrderLine("BOOK", 2, new BigDecimal("250000"))
        );

        Quote quote = calculator.calculate(lines);

        assertEquals(new BigDecimal("500000"), quote.subtotal());
        assertEquals(new BigDecimal("50000.00"), quote.discount());
        assertEquals(BigDecimal.ZERO, quote.shippingFee());
        assertEquals(new BigDecimal("450000.00"), quote.total());
    }

    @Test
    void chargesShippingAndDoesNotDiscountBelowThreshold() {
        List<OrderLine> lines = List.of(
            new OrderLine("BOOK", 1, new BigDecimal("499999"))
        );

        Quote quote = calculator.calculate(lines);

        assertEquals(BigDecimal.ZERO, quote.discount());
        assertEquals(new BigDecimal("30000"), quote.shippingFee());
        assertEquals(new BigDecimal("529999"), quote.total());
    }
}
```

These tests run directly against in-memory data. They do not require a database, payment gateway, system clock, or mocks. If rules change, tests clearly show input values and expected results.

## 4. Moving Side Effects to the Orchestrating Layer

Once `QuoteCalculator` exists, the orchestrating class can fetch the cart, compute the quote, collect payment, and persist the order:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

interface CartRepository {
    Cart findById(String cartId);
}

interface PaymentGateway {
    PaymentReceipt charge(String customerId, long amountVnd, String requestKey);
}

interface OrderRepository {
    void save(PersistedOrder order);
}

record Cart(String id, String customerId, java.util.List<OrderLine> lines) {}
record PaymentReceipt(String reference) {}
record PersistedOrder(
    String id,
    String customerId,
    Quote quote,
    String paymentReference,
    Instant createdAt
) {}
record CheckoutResult(String orderId, String paymentReference, Quote quote) {}
```

The orchestrating class receives dependencies through its constructor:

```java
final class CheckoutService {
    private final CartRepository carts;
    private final PaymentGateway payments;
    private final OrderRepository orders;
    private final QuoteCalculator calculator;
    private final Clock clock;

    CheckoutService(
            CartRepository carts,
            PaymentGateway payments,
            OrderRepository orders,
            QuoteCalculator calculator,
            Clock clock) {
        this.carts = carts;
        this.payments = payments;
        this.orders = orders;
        this.calculator = calculator;
        this.clock = clock;
    }

    CheckoutResult checkout(String cartId, String requestKey) {
        Cart cart = carts.findById(cartId);
        Quote quote = calculator.calculate(cart.lines());

        PaymentReceipt payment = payments.charge(
            cart.customerId(),
            quote.total().longValueExact(),
            requestKey
        );

        String orderId = UUID.randomUUID().toString();
        PersistedOrder order = new PersistedOrder(
            orderId,
            cart.customerId(),
            quote,
            payment.reference(),
            Instant.now(clock)
        );
        orders.save(order);

        return new CheckoutResult(orderId, payment.reference(), quote);
    }
}
```

This code illustrates orchestration, not a complete production-ready payment workflow. The example assumes the total converts cleanly to an exact whole number of VND and omits concerns like idempotency, distributed transactions, refunds when saving fails, cart validation, and error handling. A real system needs to define those behaviors explicitly. The main point here is that quote calculation does not access repositories, payments, an ID generator, or a clock on its own.

`Clock` is injected so the orchestrator can produce deterministic timestamps in tests. Reading `Instant.now(clock)` is still a time dependency, but this dependency is pushed to the boundary and made controllable. Random IDs are also generated in the orchestrator; if exact IDs need testing, an `OrderIdGenerator` can be injected instead of calling UUID directly.

## 5. Testing the Orchestrating Layer with Test Doubles

Because the orchestrator has side effects, it cannot be verified purely with pure function calls. You need to confirm it fetches the right data, calls external ports with the necessary information, and persists the proper result. Fakes and stubs make this possible without calling real systems.

The example below uses a fake repository, a payment gateway stub, and a fixed clock:

```java
import org.junit.jupiter.api.Test;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CheckoutServiceTest {

    @Test
    void calculatesChargesAndPersistsOrder() {
        Cart cart = new Cart(
            "cart-17",
            "customer-8",
            java.util.List.of(
                new OrderLine("BOOK", 1, new java.math.BigDecimal("100000"))
            )
        );
        CartRepository cartRepository = id -> cart;
        PaymentGateway paymentGateway = (customerId, amount, key) -> {
            assertEquals("customer-8", customerId);
            assertEquals(130_000L, amount);
            assertEquals("request-42", key);
            return new PaymentReceipt("payment-91");
        };
        Map<String, PersistedOrder> savedOrders = new HashMap<>();
        OrderRepository orderRepository = order -> savedOrders.put(order.id(), order);
        Clock fixedClock = Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC
        );

        CheckoutService service = new CheckoutService(
            cartRepository,
            paymentGateway,
            orderRepository,
            new QuoteCalculator(),
            fixedClock
        );

        CheckoutResult result = service.checkout("cart-17", "request-42");

        assertEquals("payment-91", result.paymentReference());
        assertEquals(1, savedOrders.size());
        PersistedOrder saved = savedOrders.values().iterator().next();
        assertEquals("customer-8", saved.customerId());
        assertEquals(Instant.parse("2026-01-15T10:00:00Z"), saved.createdAt());
        assertEquals(new java.math.BigDecimal("130000"), saved.quote().total());
    }
}
```

This test verifies orchestration results and key interactions at the boundaries. The fake repository allows observing persisted data; the payment stub confirms the outgoing charge details; `Clock.fixed` keeps time from changing across test runs. Helpers computing subtotals, discounts, and shipping fees remain tested separately in `QuoteCalculatorTest`.

In real code, Mockito can be used to verify interactions—such as `PaymentGateway` being called exactly once—when that belongs to the contract. There is no need to mock `QuoteCalculator` merely because it is a dependency; if it is small, stable pure logic, using the real object keeps the test closer to the actual flow.

## 6. TDD for Pure Computation

Pure computation is usually where TDD delivers the fastest feedback. You can develop each rule with direct data:

1. Pick a rule, such as calculating line-item subtotals.
2. Write a test with one or a few order lines and a concrete outcome.
3. Run the test to confirm the assertion fails specifically because the calculation is not implemented yet.
4. Write the minimal pure function to make the test green.
5. Add tests for boundary cases such as quantities, discount thresholds, or empty lists when those cases belong to the contract.
6. Refactor names and structure while tests remain green.

Because there is no I/O, tests can run thousands of times across many datasets without special environments. Parameterized tests can verify a rule over multiple inputs:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ParameterizedTest
@CsvSource({
    "100000, 30000",
    "499999, 30000",
    "500000, 0",
    "750000, 0"
})
void appliesShippingRuleAtAndAroundThreshold(
        String subtotalText, String expectedFeeText) {
    BigDecimal subtotal = new BigDecimal(subtotalText);
    BigDecimal expectedFee = new BigDecimal(expectedFeeText);

    BigDecimal actualFee = ShippingRules.shippingFee(subtotal);

    assertEquals(0, expectedFee.compareTo(actualFee));
}
```

This example assumes a pure function `ShippingRules.shippingFee` that takes a subtotal and returns a shipping fee. The test checks values below, at, and above the threshold. If business rules vary by region or customer tier, pass those values as explicit inputs rather than letting the function read global configuration.

## 7. Separating Time, Random Numbers, and IDs from Rules

Time and randomness often produce flaky, unrepeatable tests when read directly inside business logic.

For instance, a function checking whether a coupon is active can take the current instant as an input:

```java
import java.time.Instant;

record Coupon(Instant startsAt, Instant expiresAt) {}

final class CouponRules {
    boolean isActive(Coupon coupon, Instant now) {
        return !now.isBefore(coupon.startsAt())
            && now.isBefore(coupon.expiresAt());
    }
}
```

The function does not call `Instant.now()`. The rule is determined by `coupon` and `now`, so tests can check right before the start time, exactly at the start time, immediately before expiration, and exactly at expiration. If the contract uses a time interval inclusive of the expiration instant, the condition should be updated according to the business decision.

```java
import org.junit.jupiter.api.Test;

import java.time.Instant;

import static org.junit.jupiter.api.Assertions.assertFalse;

@Test
void couponIsInactiveAtExpirationInstant() {
    Instant expiresAt = Instant.parse("2026-06-30T23:59:59Z");
    Coupon coupon = new Coupon(
        Instant.parse("2026-06-01T00:00:00Z"),
        expiresAt
    );

    assertFalse(new CouponRules().isActive(coupon, expiresAt));
}
```

Similarly, generate UUIDs, random numbers, or transaction codes outside the calculation and pass them in when needed. If a rule genuinely depends on random generation, pass a `RandomGenerator` or a replaceable value source so tests get deterministic results.

## 8. Keeping Input Data Immutable

Pure functions should avoid mutating input data. If a method mutates a passed-in list or object, the result of a later call may depend on an earlier call.

Example to avoid:

```java
BigDecimal subtotal(List<OrderLine> lines) {
    lines.sort(Comparator.comparing(OrderLine::sku));
    // Calculate total after mutating the caller's list.
    return ...;
}
```

Sorting in place alters the order of the caller's list. If ordering is unnecessary for the calculation, iterate without mutating the data. If sorting is needed for calculation, create a copy or use an appropriately ordered stream. Use records, immutable collections, or defensive copies when you need to guarantee data cannot be altered unexpectedly.

Verify both the outcome and that inputs were not modified when immutability matters:

```java
List<OrderLine> lines = new ArrayList<>(List.of(lineB, lineA));
List<OrderLine> originalOrder = List.copyOf(lines);

calculator.subtotal(lines);

assertEquals(originalOrder, lines);
```

Not every function needs to copy every collection. Choose a level of immutability matching the contract and data cost; what matters is avoiding hidden side effects that make behavior unpredictable for callers.

## 9. Handling Errors at Side-Effect Boundaries

Separating pure computation from I/O clarifies error classification:

- Rule or domain data errors are identified in the pure core, such as invalid quantities or inapplicable discounts.
- Infrastructure errors arise in the shell, such as timeouts, connection drops, payment declines, or write failures.
- The orchestrator decides how to map infrastructure errors into outcomes the caller can handle.

Do not catch every exception in the shell and return `null` or a fake success result. Preserve enough information to decide on retries, error reporting, or compensation. For example, if payment succeeded but saving the order failed, the system must have a clear policy—such as retrying persistence, refunding, or recording the transaction for reconciliation.

A database transaction can protect multiple write operations within the same database. It does not automatically create an atomic transaction across a database and an external payment gateway. For many systems, idempotency, outbox, saga, or reconciliation mechanisms must be designed as required; do not assume that grouping calls inside one method makes them atomic.

## 10. Choosing Test Doubles by Boundary

After separating pure logic and side effects, test doubles are used in the shell instead of scattered across business logic:

| Test double | How it is used at boundaries | Example |
|---|---|---|
| Stub | Provides predefined responses. | Payment gateway returns an approved or declined receipt. |
| Fake | Simulates simple state. | In-memory repository stores created orders. |
| Mock | Verifies contract interactions. | Payment gateway is called exactly once with the right amount. |
| Dummy | Satisfies a parameter irrelevant to the test. | A required collaborator unused in the branch being tested. |

Do not mock pure calculations just to verify they were called. Testing the pure core directly verifies real rules and does not depend on how the orchestrator calls helpers. For the shell, use test doubles to verify call order and counts when those details affect outcomes or external effects.

## 11. Signs That Pure Logic and Side Effects Are Mixed

Consider separating responsibilities when:

- A test for a small calculation needs to start a database or make HTTP calls.
- A business method queries data, evaluates multiple branches, and sends notifications all together.
- Test outcomes vary by time of day or machine state.
- Tests must mock multiple layers of objects just to supply data to one rule.
- Business logic cannot run standalone because it depends directly on a framework or static service locator.
- A calculation bug is hard to reproduce because data and I/O always vary at the same time.

Not every method with I/O needs immediate splitting. A thin adapter that merely forwards data may not hold complex enough logic to split further. Prioritize splitting when rules need independent testing or when side effects make tests unstable.

## 12. Workflow in the Red–Green–Refactor Cycle

When developing a use case that combines calculation and I/O, you can follow this sequence:

1. **Define the rules:** write down clear input data and expected outcomes for the calculation part.
2. **Write tests for the pure core:** use direct data without initializing external systems.
3. **Confirm Red:** run the test and make sure it fails because the rule is not implemented yet.
4. **Implement Green:** write a simple pure function to satisfy the test.
5. **Add boundary cases:** test thresholds, empty data, invalid values, and relevant states according to the contract.
6. **Build the orchestrating shell:** bring in repositories, gateways, clocks, and ID generators across clear boundaries.
7. **Test the shell with test doubles:** verify data is fetched, effects are executed, and results are persisted or returned properly.
8. **Run integration tests:** confirm real adapters connect properly with databases, networks, or message brokers.
9. **Refactor:** clarify names, responsibilities, and boundaries without altering test-protected behavior.

```mermaid
flowchart TD
    A[Business rules] --> B[Tests for pure computation]
    B --> C[Red: confirm wrong result]
    C --> D[Green: implement pure function]
    D --> E[Tests green and add boundary cases]
    E --> F[Shell orchestrating side effects]
    F --> G[Test shell with fakes, stubs, or mocks]
    G --> H[Integration tests for real adapters]
    H --> I[Refactor and re-run tests]
```

## 13. Checklist for Designing Boundaries

Before completing a change, ask yourself:

- [ ] Which business rules can take inputs and return outputs without needing I/O?
- [ ] Does the calculation function produce the same output for the same input?
- [ ] Does the function mutate the caller's collections or objects?
- [ ] Are time, random numbers, and IDs passed in or generated in the shell?
- [ ] Do databases, networks, and notifications sit behind easily replaceable boundaries?
- [ ] Do unit tests for the core run without starting infrastructure?
- [ ] Do shell tests verify external effects that truly belong to the contract?
- [ ] Are cross-system failures, retries, and transactions governed by clear policies?
- [ ] Do integration tests verify that real adapters work properly?

Separating pure computation from side effects gives TDD a short, reliable feedback loop. The pure core can be tested with small, deterministic, rule-focused examples. The orchestrating shell handles communicating with external systems and is tested across controlled boundaries. When both responsibilities are clearly separated, the team can evolve algorithms or infrastructure more independently while preserving committed behavior.
