# Developing Domain Values and State Machines by Example Sequences

When modeling business logic, some rules reside inside the data values themselves and other rules depend on the current state of an object. For example, a monetary amount must carry a currency unit and appropriate precision; an order can only be shipped after it has been paid. If you only test individual methods in isolation, you can miss bugs when multiple actions happen in sequence.

This practice belongs to module `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. The module guides practicing Test-Driven Development following the Red–Green–Refactor cycle, using JUnit, test doubles, boundary case testing, and dependency handling to create fast feedback and safe code changes. In the **Practice** chapter, we will develop an immutable `Money` domain value and an order state machine using small examples, then test both valid event sequences and rejected event sequences.

## 1. Practice Objectives

After this lesson, learners can:

- Translate business rules into examples of inputs, actions, and expected results.
- Design an immutable value object, validate its correctness, and define value-based equality.
- Protect currency unit and precision rules when performing arithmetic operations.
- Model an order lifecycle using valid states and state transitions.
- Test sequences of events instead of only calling individual methods in isolation.
- Use JUnit 5 to develop each behavior through Red–Green–Refactor.

## 2. Problem Statement and Domain Contract

We build two components:

- `Money`: a value object representing a non-negative amount of money along with a currency. Two values are considered equal if they have the same amount after normalizing to the currency's precision and the same currency.
- `Order`: an entity holding the order lifecycle state and the total amount to be paid. The actions `place`, `markPaid`, `ship`, `deliver`, and `cancel` are only permitted in specified states.

`Money` rules in this exercise:

1. The amount must not be negative.
2. Currency must be a Java-recognized ISO 4217 currency code, such as `USD`, `EUR`, or `VND`.
3. The number of decimal digits is normalized according to `Currency.getDefaultFractionDigits()`. If the fractional part cannot be represented accurately at that precision, creating the value must fail; do not silently round.
4. Addition or subtraction can only be performed between two values with the same currency.
5. Subtraction resulting in a negative number must be rejected because `Money` in this exercise only represents non-negative amounts.
6. The value is immutable: once created, amount and currency do not change.

Order lifecycle rules:

| Current State | Event | Next State | Condition |
|---|---|---|---|
| `DRAFT` | `place` | `PLACED` | No additional condition |
| `DRAFT` | `cancel` | `CANCELLED` | Cancelled before placing |
| `PLACED` | `markPaid(amount)` | `PAID` | Received amount equals order total and has the same currency |
| `PLACED` | `cancel` | `CANCELLED` | Cancelled before payment |
| `PAID` | `ship` | `SHIPPED` | Order has been paid |
| `SHIPPED` | `deliver` | `DELIVERED` | Order has been handed to shipping |

Actions not present in the table are invalid and must throw `IllegalStateException`. If the payment amount differs from the order total or has the wrong currency, `markPaid` throws `IllegalArgumentException` and the order remains in `PLACED`. `DELIVERED` and `CANCELLED` are terminal states in this simplified model.

This exercise does not model refunds, failed deliveries, partial deliveries, multiple payments, multiple currencies within a single order, or persistent event history. Those rules require separate models and examples when requested.

## 3. Java and JUnit 5 Setup

Examples use Java 17, Maven, and JUnit 5. Directory structure:

```text
domain-tdd/
├── pom.xml
└── src/
    ├── main/java/com/example/orders/
    │   ├── Money.java
    │   ├── Order.java
    │   └── OrderStatus.java
    └── test/java/com/example/orders/
        ├── MoneyTest.java
        └── OrderTest.java
```

Required configuration in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <junit.version>5.10.2</junit.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.11.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
        </plugin>
    </plugins>
</build>
```

Versions are pinned to illustrate a reproducible configuration. If a project already has dependency management, use versions compatible with the current configuration. Run tests with `mvn test` from the root directory.

## 4. First Red–Green: Two Monetary Amounts of the Same Value Must Be Equal

Start with the core behavior of the value object. `12.5 USD` and `12.50 USD` are the same monetary value because USD has two decimal places. First test:

```java
package com.example.orders;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MoneyTest {
    @Test
    void considersAmountsEqual_whenCurrencyAndValueAreEqual() {
        Money first = Money.of("12.5", "USD");
        Money second = Money.of("12.50", "USD");

        assertEquals(first, second);
        assertEquals(first.hashCode(), second.hashCode());
    }
}
```

Expected is determined from the domain rule: both representations have the same numeric value and the same currency. Run `mvn test`. At first there may be a compilation error because `Money` does not exist yet; create the class skeleton and factory so the test compiles, then run again to observe an assertion failure if equality is not yet implemented.

In the Green step, implement `Money` as a Java record. A record provides equality and hash code based on its components; the constructor normalizes the amount to the currency's scale so equivalent representations become the same representation.

```java
package com.example.orders;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        int scale = currency.getDefaultFractionDigits();
        if (scale < 0) {
            throw new IllegalArgumentException("Unsupported currency precision");
        }

        try {
            amount = amount.setScale(scale, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException exception) {
            throw new IllegalArgumentException(
                    "Amount exceeds the precision allowed by its currency", exception);
        }

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Money amount must not be negative");
        }
    }

    public static Money of(String amount, String currencyCode) {
        return new Money(
                new BigDecimal(amount),
                Currency.getInstance(currencyCode));
    }
}
```

`RoundingMode.UNNECESSARY` requires scale conversion to be exact. For USD, `12.5` is normalized to `12.50`; `12.345` is rejected because rounding would be required to represent it with two decimal places. For VND, the currency typically has a scale of 0. This keeps precision rules explicit instead of silently altering user-supplied values.

Run the test again and confirm it is green. This is the first TDD cycle: the test expresses value-based equality, the implementation normalizes representation, and the test verifies the behavior.

## 5. Expand the Value Object with Arithmetic Examples

Once equality is protected, add addition. Two monetary amounts can only be added when their currencies match. Add tests to `MoneyTest`:

```java
@Test
void addsAmounts_whenCurrenciesMatch() {
    Money first = Money.of("10.25", "USD");
    Money second = Money.of("2.50", "USD");

    assertEquals(Money.of("12.75", "USD"), first.add(second));
}

@Test
void rejectsAddition_whenCurrenciesDiffer() {
    Money dollars = Money.of("10.00", "USD");
    Money euros = Money.of("2.00", "EUR");

    assertThrows(IllegalArgumentException.class, () -> dollars.add(euros));
}
```

The first test confirms addition produces the correct new value. The second test confirms you cannot add USD to EUR simply because both have numeric amounts. Add the `assertThrows` import at the top of the file if not already present.

Tests for negative values and precision also use `assertThrows`; keep this static import once at the top of `MoneyTest.java`:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
```

Implement the two methods:

```java
public Money add(Money other) {
    requireSameCurrency(other);
    return new Money(amount.add(other.amount), currency);
}

public Money subtract(Money other) {
    requireSameCurrency(other);
    return new Money(amount.subtract(other.amount), currency);
}

private void requireSameCurrency(Money other) {
    Objects.requireNonNull(other, "other");
    if (!currency.equals(other.currency)) {
        throw new IllegalArgumentException("Currencies must match");
    }
}
```

The `Money` constructor already ensures the amount is non-negative. Therefore, if subtraction produces a negative result, the constructor rejects that result. A more specific error message can be produced by checking before subtraction; what matters is that the contract is clear and tests protect it.

Add tests for boundary cases:

```java
@Test
void rejectsNegativeAmount() {
    assertThrows(IllegalArgumentException.class,
            () -> Money.of("-0.01", "USD"));
}

@Test
void rejectsPrecisionBeyondCurrencyScale() {
    assertThrows(IllegalArgumentException.class,
            () -> Money.of("1.234", "USD"));
}

@Test
void rejectsSubtractionThatWouldCreateNegativeMoney() {
    Money smaller = Money.of("3.00", "USD");
    Money larger = Money.of("5.00", "USD");

    assertThrows(IllegalArgumentException.class, () -> smaller.subtract(larger));
}
```

These tests clearly express the value domain of `Money`. Do not add rules for automatic remainder rounding or currency conversion; if business logic requires currency conversion, that is a separate service with defined exchange rates, effective timestamps, and rounding rules.

## 6. Refactor the Value Object and Understand Value-Based Equality

After tests are green, review `Money`:

- `Money` is immutable because the record as well as `BigDecimal` and `Currency` are immutable objects.
- Equality and hash code are based on the normalized amount together with the currency.
- The `of` factory accepts a string to avoid introducing `double` binary precision error into `BigDecimal`.
- Addition/subtraction create new values without mutating the original objects.
- Currency mismatch is detected immediately at the operation.

A test can be added to confirm two different currencies are unequal:

```java
@Test
void considersDifferentCurrenciesUnequal_evenWhenAmountsMatch() {
    assertNotEquals(Money.of("10.00", "USD"), Money.of("10.00", "EUR"));
}
```

Do not use `double` as a component of a monetary value object. `BigDecimal.equals` considers scale, but the constructor already normalizes scale by currency so values with the same meaning are represented consistently. If another design does not normalize scale, you must decide whether equality follows `compareTo` or representation and test `hashCode` accordingly.

The test comparing two different currencies requires adding the following static import to `MoneyTest.java`:

```java
import static org.junit.jupiter.api.Assertions.assertNotEquals;
```

The complete `Money.java` after finishing the TDD cycles can be assembled as follows:

```java
package com.example.orders;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        int scale = currency.getDefaultFractionDigits();
        if (scale < 0) {
            throw new IllegalArgumentException("Unsupported currency precision");
        }

        try {
            amount = amount.setScale(scale, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException exception) {
            throw new IllegalArgumentException(
                    "Amount exceeds the precision allowed by its currency", exception);
        }

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Money amount must not be negative");
        }
    }

    public static Money of(String amount, String currencyCode) {
        return new Money(new BigDecimal(amount), Currency.getInstance(currencyCode));
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money subtract(Money other) {
        requireSameCurrency(other);
        return new Money(amount.subtract(other.amount), currency);
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currencies must match");
        }
    }
}
```

## 7. Red: Describe the Initial State of an Order

Move to the `Order` entity. Unlike a value object, an entity has identity and state that changes over time. A new order must start in `DRAFT`.

Create enum `OrderStatus.java`:

```java
package com.example.orders;

public enum OrderStatus {
    DRAFT,
    PLACED,
    PAID,
    SHIPPED,
    DELIVERED,
    CANCELLED
}
```

First test for the initial state:

```java
package com.example.orders;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderTest {
    @Test
    void startsInDraftState() {
        Order order = new Order(Money.of("25.00", "USD"));

        assertEquals(OrderStatus.DRAFT, order.status());
    }
}
```

Run the test to see missing `Order` or an incorrect state. Create a constructor accepting the total amount and initial state `DRAFT`. No database, clock, or test double is needed because the current behavior is pure domain logic.

## 8. Add the First State Transition: DRAFT to PLACED

The next test describes a valid order placement event:

```java
@Test
void movesToPlaced_whenDraftOrderIsPlaced() {
    Order order = new Order(Money.of("25.00", "USD"));

    order.place();

    assertEquals(OrderStatus.PLACED, order.status());
}
```

Minimal implementation:

```java
public void place() {
    requireStatus(OrderStatus.DRAFT, "place");
    status = OrderStatus.PLACED;
}
```

The `requireStatus` method will be added when there are tests for invalid state transitions. In the first cycle, you can write the condition directly; then refactor shared validation logic.

## 9. Build a Valid Event Sequence

A state machine is better understood through a complete sequence of events. For an order that is placed, paid in full, handed to shipping, and confirmed delivered, the state must progress in the exact order:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PLACED: place
    DRAFT --> CANCELLED: cancel
    PLACED --> PAID: markPaid(total)
    PLACED --> CANCELLED: cancel
    PAID --> SHIPPED: ship
    SHIPPED --> DELIVERED: deliver
    DELIVERED --> [*]
    CANCELLED --> [*]
```

Write the event sequence test before completing the entire implementation:

```java
@Test
void completesOrderThroughValidEventSequence() {
    Money total = Money.of("125.00", "USD");
    Order order = new Order(total);

    order.place();
    assertEquals(OrderStatus.PLACED, order.status());

    order.markPaid(Money.of("125.00", "USD"));
    assertEquals(OrderStatus.PAID, order.status());

    order.ship();
    assertEquals(OrderStatus.SHIPPED, order.status());

    order.deliver();
    assertEquals(OrderStatus.DELIVERED, order.status());
}
```

This test verifies both the order and the state after each event. If you only check the final state, an implementation could jump straight from `DRAFT` to `DELIVERED` and the test would still pass. Assertions at intermediate points clarify the required transition sequence.

## 10. Check Payment Conditions

An order only transitions from `PLACED` to `PAID` when the payment amount equals the order total. Write a test for exact payment:

```java
@Test
void becomesPaid_whenExactOrderTotalIsReceived() {
    Money total = Money.of("125.00", "USD");
    Order order = new Order(total);
    order.place();

    order.markPaid(Money.of("125.00", "USD"));

    assertEquals(OrderStatus.PAID, order.status());
}
```

Add tests for insufficient amount or different currency:

```java
@Test
void rejectsPaymentWithDifferentAmount_andKeepsOrderPlaced() {
    Order order = new Order(Money.of("125.00", "USD"));
    order.place();

    assertThrows(IllegalArgumentException.class,
            () -> order.markPaid(Money.of("124.99", "USD")));

    assertEquals(OrderStatus.PLACED, order.status());
}

@Test
void rejectsPaymentInDifferentCurrency_andKeepsOrderPlaced() {
    Order order = new Order(Money.of("125.00", "USD"));
    order.place();

    assertThrows(IllegalArgumentException.class,
            () -> order.markPaid(Money.of("125.00", "EUR")));

    assertEquals(OrderStatus.PLACED, order.status());
}
```

The tests confirm an important property of a state machine: if an event is rejected, the state must not partially change. Checking the state after an exception helps detect implementations that update to `PAID` before validating the amount.

## 11. Reject Out-of-Order Events

An order cannot be handed to shipping before payment. Write a test for the invalid sequence:

```java
@Test
void rejectsShippingBeforePayment_andKeepsOrderPlaced() {
    Order order = new Order(Money.of("125.00", "USD"));
    order.place();

    assertThrows(IllegalStateException.class, order::ship);

    assertEquals(OrderStatus.PLACED, order.status());
}
```

Another test checks that payment cannot occur before placing:

```java
@Test
void rejectsPaymentBeforeOrderIsPlaced() {
    Order order = new Order(Money.of("125.00", "USD"));

    assertThrows(IllegalStateException.class,
            () -> order.markPaid(Money.of("125.00", "USD")));

    assertEquals(OrderStatus.DRAFT, order.status());
}
```

The `ship` and `deliver` actions need to check state before updating. A public `setStatus` setter should not be exposed because it allows callers to bypass state transition rules. The entity should provide domain action methods named after events and protect its own invariants.

## 12. Cancellation and Terminal States

According to the exercise contract, an order can be cancelled while still in `DRAFT` or `PLACED`. After payment, cancellation is no longer valid in this model; refund workflows are out of scope.

Test for cancelling before placing:

```java
@Test
void canCancelDraftOrder() {
    Order order = new Order(Money.of("25.00", "USD"));

    order.cancel();

    assertEquals(OrderStatus.CANCELLED, order.status());
}
```

Test for cancelling after placing but before payment:

```java
@Test
void canCancelPlacedOrderBeforePayment() {
    Order order = new Order(Money.of("25.00", "USD"));
    order.place();

    order.cancel();

    assertEquals(OrderStatus.CANCELLED, order.status());
}
```

Test confirming a paid order cannot be cancelled with this operation:

```java
@Test
void rejectsCancellationAfterPayment() {
    Order order = new Order(Money.of("25.00", "USD"));
    order.place();
    order.markPaid(Money.of("25.00", "USD"));

    assertThrows(IllegalStateException.class, order::cancel);

    assertEquals(OrderStatus.PAID, order.status());
}
```

`CANCELLED` and `DELIVERED` are terminal states. Further events after entering these two states are rejected. Separate tests can be added for calling `cancel` a second time or `ship` after cancellation to ensure there are no transitions outside the table.

## 13. Finalizing the Order Implementation

After tests have driven each behavior, the implementation can be assembled as follows. `Order.java`:

```java
package com.example.orders;

import java.util.Objects;

public final class Order {
    private final Money total;
    private OrderStatus status;

    public Order(Money total) {
        this.total = Objects.requireNonNull(total, "total");
        this.status = OrderStatus.DRAFT;
    }

    public Money total() {
        return total;
    }

    public OrderStatus status() {
        return status;
    }

    public void place() {
        requireStatus(OrderStatus.DRAFT, "place");
        status = OrderStatus.PLACED;
    }

    public void markPaid(Money paidAmount) {
        requireStatus(OrderStatus.PLACED, "markPaid");
        Objects.requireNonNull(paidAmount, "paidAmount");
        if (!total.equals(paidAmount)) {
            throw new IllegalArgumentException(
                    "Paid amount must equal the order total");
        }
        status = OrderStatus.PAID;
    }

    public void ship() {
        requireStatus(OrderStatus.PAID, "ship");
        status = OrderStatus.SHIPPED;
    }

    public void deliver() {
        requireStatus(OrderStatus.SHIPPED, "deliver");
        status = OrderStatus.DELIVERED;
    }

    public void cancel() {
        if (status != OrderStatus.DRAFT && status != OrderStatus.PLACED) {
            throw new IllegalStateException(
                    "Cannot cancel an order in state " + status);
        }
        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(OrderStatus expected, String action) {
        if (status != expected) {
            throw new IllegalStateException(
                    "Cannot " + action + " an order in state " + status);
        }
    }
}
```

`OrderStatus.java` was defined in the previous section. `Money.java` is the value object developed in the early TDD cycles. All state changes are performed after checking preconditions, so an invalid event never leaves the entity in an inconsistent state.

## 14. Testing Event Sequences with Example Tables

When a state machine has many states, draw up an event sequence table before adding tests. The table helps reveal both valid paths and events that must be rejected.

| Event Sequence | Expected Result | Reason |
|---|---|---|
| Create order | `DRAFT` | Initial state |
| `place` | `PLACED` | Only draft orders can be placed |
| `place → markPaid(total)` | `PAID` | Placed and paid in full |
| `place → markPaid(total) → ship` | `SHIPPED` | Only paid orders can be shipped |
| `place → markPaid(total) → ship → deliver` | `DELIVERED` | Complete valid sequence |
| `cancel` when draft | `CANCELLED` | Cancellable before placing |
| `place → cancel` | `CANCELLED` | Cancellable before payment |
| `ship` when draft | Exception, remains `DRAFT` | Out-of-order event |
| `place → ship` | Exception, remains `PLACED` | Not paid yet |
| `place → markPaid(wrong amount)` | Exception, remains `PLACED` | Violates payment condition |
| `place → markPaid(total) → cancel` | Exception, remains `PAID` | Cancellation after payment is outside contract |

A parameterized test can be used if multiple sequences share the same structure, but do not cram every event into a single sequence. Separate tests with clear names are usually easier to diagnose when a state transition fails.

## 15. Organizing Tests to Reflect the Domain Model

Separating tests by concept helps readers locate behaviors:

- `MoneyTest`: equality, hash code, precision, currency, addition, subtraction, and value domain.
- `OrderTest`: initial state, valid transitions, rejected transitions, and payment conditions.
- If a policy later decides cancellation or shipping eligibility, create dedicated tests for that policy instead of making `OrderTest` contain all system rules.

Tests should create their own fixtures. Small factories like `anOrderWithTotal(...)` can be used if creating orders is repeated often, but helpers should not call `place()` or `markPaid()` without making the starting state visible. Important state needs to be immediately visible inside the test.

With JUnit 5, `@BeforeEach` can create a shared fixture per test, but avoid putting long business sequences in `setUp`. Readers need to know what state the test starts in and which events are executed inside the test method itself.

## 16. Common Mistakes When Developing Value Objects and State Machines

| Mistake | Consequence | How to Improve |
|---|---|---|
| Using `double` for money | Representation error can affect equality and arithmetic | Use `BigDecimal` or integers of the smallest currency unit |
| Omitting currency from equality | USD and EUR may be treated as equal | Equality must consider both amount and currency |
| Silently rounding when creating Money | Input data is altered unintentionally | Reject precision exceeding rules or define explicit rounding |
| Allowing amount mutation after creation | Value object loses immutability | Use a record or immutable class |
| Exposing a public status setter | Callers can bypass valid transitions | Use domain action methods and check state before changing |
| Testing only the final state | Can miss wrong intermediate transitions | Assert after each event in the sequence |
| Updating state before validation | Exception occurs yet entity already changed state | Check all conditions before assigning the new state |
| Allowing unintended repeated events | An event can execute multiple times violating the contract | Explicitly define idempotency or reject repeated transitions |
| Using order-dependent tests | Individual tests fail or parallel runs become flaky | Create a fresh entity in each test |

## 17. Red–Green–Refactor Workflow for Example Sequences

Apply the following sequence to each rule:

1. **Pick a small example:** for example, two amounts with the same currency must be addable, or an order in `PLACED` must move to `PAID` when receiving the exact amount.
2. **Write independent expected values:** determine results from the domain contract, without calling the implementation to generate expected values.
3. **Red:** write the test and run it to confirm it fails because the behavior is missing or wrong.
4. **Green:** implement the minimal code to make the test pass; avoid adding unrequested states or rules.
5. **Refactor:** standardize names, extract state-checking logic, or simplify fixtures while tests remain green.
6. **Add distinguishing examples:** boundary values, different currencies, out-of-order events, or terminal sequences.
7. **Run regressions:** run all `MoneyTest` and `OrderTest` tests after changes to protect existing behaviors.

For state machines, each new test should answer one question: what state exists, which event is sent, which condition must hold, and what state appears afterward? This structure makes tests read like business examples.

## 18. Extension Exercises

Once the basic model is complete, continue with the following requirements. Each requirement needs examples and expected results before modifying code:

1. Add a `REFUNDED` state and a rule that refunds apply only to `PAID` or `SHIPPED` orders. Clarify whether a delivered order can be refunded.
2. Add a `failDelivery` event to transition `SHIPPED` to `DELIVERY_FAILED`, then decide whether it can be redelivered or cancelled.
3. Add `Money.multiply(quantity)` or `Money.applyRate(rate)` with a confirmed rounding rule.
4. Add comparison between two `Money` instances of the same currency; reject comparisons across different currencies.
5. Write tests for repeated events such as calling `place` twice or `deliver` twice and determine whether the contract is rejection or idempotency.
6. Express event sequences using a data table to run multiple valid and invalid scenarios via `@MethodSource`.

Do not invent business policies on your own for extension cases. For example, refund policies may depend on payment provider, delivery status, or time limits; clear requirements are needed before writing tests.

## 19. Practice Completion Checklist

- [ ] `Money` is an immutable value object and equality considers both amount and currency.
- [ ] Amount is normalized to currency precision and is not silently rounded.
- [ ] Addition/subtraction across different currencies is rejected.
- [ ] Negative values and subtraction producing negative results are rejected per the exercise contract.
- [ ] Orders start in `DRAFT`.
- [ ] The sequence `place → markPaid → ship → deliver` produces the right state after each event.
- [ ] Payment with the wrong amount or wrong currency does not change state.
- [ ] Out-of-order events are rejected and preserve the previous state.
- [ ] Cancellation is permitted only in `DRAFT` or `PLACED`.
- [ ] Tests are independent, have clear expected values, and run with JUnit 5.
- [ ] Refactored after tests were green and reran the regression test suite.

## 20. Conclusion

Developing value objects and state machines through example sequences turns domain rules into verifiable behaviors. `Money` protects the meaning of monetary amounts, currency, and precision; `Order` protects event ordering across the order lifecycle. By starting with small examples, checking intermediate states, and keeping state unchanged after rejected events, TDD helps catch domain bugs early and creates an easy-to-understand model. Repeating Red–Green–Refactor for each rule lets the design evolve from actual requirements rather than speculative structures.
