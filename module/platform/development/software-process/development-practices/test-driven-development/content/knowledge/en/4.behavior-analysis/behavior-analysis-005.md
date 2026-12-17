# Identifying Invariants and State Transitions

Before writing tests in Test-Driven Development (TDD), you need to understand which rules the object under test must always obey and how its behavior changes when receiving a request. An **invariant** describes what must always hold true across all valid states. A **state transition** describes how an object moves from its current state to the next state when a valid command is executed.

Analyzing both elements turns business requirements into observable test cases. Instead of merely checking that a method returns some value, the team can verify that data remains valid, commands are accepted only under appropriate conditions, and the system never enters a forbidden state. This provides the foundation for practicing Red–Green–Refactor, using JUnit, testing edge cases, and controlling dependencies purposefully.

## 1. Why Analyze Behavior Before Writing Tests?

Requirements are often stated in prose such as “only paid orders may be shipped” or “account balance must never be negative”. Writing tests immediately without clarifying what these mean can cause developers to miss edge cases, allow an operation at the wrong time, or test implementation details instead of business rules.

Behavior analysis answers three questions:

1. **What must always be true?** These are the invariants of the business domain.
2. **What states can the object be in?** This is the set of valid states and what each state means.
3. **What conditions permit moving from one state to another?** These are the commands, guard conditions, and transition outcomes.

For example, for an order, “total amount is non-negative” is an invariant; `DRAFT`, `CONFIRMED`, `PAID`, and `SHIPPED` are states; and the `pay` command is accepted only when the order is confirmed and the payment amount equals the order total. Once these rules are clear, tests can be written before deciding class structure or storage mechanisms.

## 2. What Is an Invariant?

An **invariant** is a condition that must hold true for every valid state within the scope where the rule applies. Invariants can concern an individual object or relationships among multiple objects.

Examples:

- Every order line must have a quantity greater than 0.
- Unit price must not be negative.
- Order total equals the sum of its order line subtotals.
- An active account must not have a negative balance if the business forbids overdrafts.
- An order in `SHIPPED` status must have been paid successfully beforehand.
- A reservation cannot simultaneously be considered both `CONFIRMED` and `CANCELLED` if the model allows only one current state.

Invariants define the boundary between valid and invalid data. When an operation succeeds, invariants must continue to hold afterward. When an operation is rejected, the previous valid state must typically be preserved, unless the business explicitly specifies that rejection itself records a change, such as incrementing a failed login attempt counter.

### How Do Invariants Differ from Input Validation?

Input validation typically checks a value at a specific entry point—for example, user-entered quantity must be greater than 0. Invariants express general rules the system must maintain throughout an object's lifecycle. Input validation can be one way to protect an invariant, yet not every validation check is an invariant.

For instance, “the promo code must exist when a user enters it” is a condition on applying a code. “Total amount after discount must not be negative” may be an invariant of the order after all pricing policies are applied.

Some rules apply only within a certain state scope. For example, “a paid order must have a recorded payment matching the total” applies to `PAID` and subsequent states. Explicitly state the scope in the description rather than claiming a scoped condition holds for all states.

### Categorizing Rules to Avoid Gaps

| Rule category | Question to ask | Example |
|---|---|---|
| Data invariant | Which values or relationships must always be valid? | Line item quantity > 0; total amount non-negative. |
| State-based invariant | Which state requires accompanying data or conditions? | `SHIPPED` can only occur after successful payment. |
| Precondition | What must hold true before accepting a command? | Only confirm a `DRAFT` order with at least one line item. |
| Postcondition | What must hold true after a command succeeds? | After `pay`, status is `PAID` and payment equals total. |
| Rejection rule | When is a command invalid and what must be preserved? | Do not ship an unpaid order; status remains `CONFIRMED`. |

Preconditions and postconditions describe a specific operation. Invariants describe what must be maintained across all valid operations within their scope. A precondition can help guard an invariant, while a postcondition can verify that the operation preserved the invariant.

## 3. States and State Transitions

**State** describes the current condition of an object at a point in time. States must be clear enough to determine which behaviors are permitted next. A **state transition** is a change of state caused by a command or event.

A state transition can be described with the structure:

`Current State + Command + Guard Condition -> New State + Outcome`

Where:

- **Current state:** The object's condition before the operation.
- **Command:** The change request sent by a user or another component.
- **Guard condition:** The rule that must be satisfied for the command to be accepted.
- **New state:** The condition after the operation succeeds.
- **Outcome:** Return data or business event recorded.

For example, the `ship` command is accepted only when the order is in `PAID` status. If the current state is `CONFIRMED`, the command is rejected and the order remains in `CONFIRMED`.

### State Transition Table

A state transition table lists the commands executable in each state. This table helps spot undescribed branches and plan test coverage.

| Current state | Command | Condition | State after success |
|---|---|---|---|
| `DRAFT` | `confirm` | Has at least one valid line item | `CONFIRMED` |
| `DRAFT` | `cancel` | Order is not yet confirmed | `CANCELLED` |
| `CONFIRMED` | `pay` | Payment amount equals order total | `PAID` |
| `CONFIRMED` | `cancel` | Not yet paid | `CANCELLED` |
| `PAID` | `ship` | Payment has been recorded | `SHIPPED` |
| `SHIPPED` | — | No transitions in the example model | `SHIPPED` |
| `CANCELLED` | — | Terminal state; order cannot be processed further | `CANCELLED` |

Commands absent from the table are invalid in this model. For instance, you cannot pay a `DRAFT` order, ship an unpaid `CONFIRMED` order, or cancel a `PAID` order. A real-world system might include refunds, partial shipments, or reopening orders; in that case, add corresponding states and rules per confirmed business requirements.

### State Diagram of the Example Order

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED: confirm / has line items
    DRAFT --> CANCELLED: cancel
    CONFIRMED --> PAID: pay / equals total
    CONFIRMED --> CANCELLED: cancel / unpaid
    PAID --> SHIPPED: ship
```

The diagram shows the permitted transition paths. Paths absent from the diagram represent cases where rejection must be tested. For systems with many states or complex conditions, split diagrams by business area to keep them readable.

## 4. Analysis Example: An Order's Lifecycle

Suppose a sales system has the following requirements:

1. A new order is created in `DRAFT` status.
2. Each line item has a non-negative unit price and a quantity greater than 0.
3. Only orders with at least one line item can be confirmed.
4. Only confirmed orders can be paid; payment must equal the total amount.
5. Only paid orders can be shipped.
6. An order can only be cancelled before payment.

From these requirements, we derive the invariants:

| ID | Invariant | Scope |
|---|---|---|
| I1 | Unit price of each line item is non-negative. | All orders |
| I2 | Quantity of each line item is greater than 0. | All line items |
| I3 | Total equals the sum of `unitPrice × quantity` across line items and is non-negative. | All orders with valid data |
| I4 | If status is `PAID` or `SHIPPED`, recorded payment must equal total. | Paid states |
| I5 | `SHIPPED` status can only follow `PAID`. | All orders |
| I6 | `CANCELLED` status cannot return to confirmation, payment, or shipping flows. | Cancelled orders |

Next, identify the commands and conditions:

- `confirm`: current status must be `DRAFT`, line item list is non-empty.
- `pay(amount)`: current status must be `CONFIRMED`, `amount` must equal order total.
- `ship`: current status must be `PAID`.
- `cancel`: current status must be `DRAFT` or `CONFIRMED`.

This analysis also exposes questions to confirm with the business owner: can a zero-total order be paid with amount 0? Can a cancelled order be recreated from old data? In this example article, we assume paying the exact total is valid even when total is 0, and cancelled is a terminal state. If real policy differs, update the model before writing tests.

## 5. Translating Rules into Tests with JUnit Jupiter

In TDD, each rule should be turned into an observable test example. Start with one small behavior, run the test to see Red, implement just enough for Green, and then Refactor. With a state model, each case typically has three parts:

- **Given:** Create the object in its initial state and prepare data.
- **When:** Send the command under test.
- **Then:** Verify status, data, and outcome after the command.

Given–When–Then is a scenario-phrasing style; it aligns cleanly with Arrange–Act–Assert in test code structure.

### Minimal Java Model

The example below uses `long` integers to represent the smallest currency unit, avoiding floating-point precision errors in monetary calculations. The snippet uses `record`, requiring Java 16 or higher; if a project uses an older version, replace `OrderLine` with a regular class with equivalent constructor and getters. Classes are kept minimal to focus on invariants and state transitions.

```java
import java.util.List;

record OrderLine(long unitPrice, int quantity) {
    OrderLine {
        if (unitPrice < 0) {
            throw new IllegalArgumentException("Unit price cannot be negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }

    long subtotal() {
        return Math.multiplyExact(unitPrice, quantity);
    }
}

enum OrderStatus {
    DRAFT, CONFIRMED, PAID, SHIPPED, CANCELLED
}

final class Order {
    private final List<OrderLine> lines;
    private OrderStatus status = OrderStatus.DRAFT;
    private Long paidAmount;

    Order(List<OrderLine> lines) {
        this.lines = List.copyOf(lines);
    }

    OrderStatus status() {
        return status;
    }

    Long paidAmount() {
        return paidAmount;
    }

    long total() {
        long result = 0L;
        for (OrderLine line : lines) {
            result = Math.addExact(result, line.subtotal());
        }
        return result;
    }

    void confirm() {
        requireStatus(OrderStatus.DRAFT);
        if (lines.isEmpty()) {
            throw new IllegalStateException("An empty order cannot be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    void pay(long amount) {
        requireStatus(OrderStatus.CONFIRMED);
        if (amount != total()) {
            throw new IllegalArgumentException("Payment must equal order total");
        }
        paidAmount = amount;
        status = OrderStatus.PAID;
    }

    void ship() {
        requireStatus(OrderStatus.PAID);
        status = OrderStatus.SHIPPED;
    }

    void cancel() {
        if (status != OrderStatus.DRAFT && status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("Order cannot be cancelled in this state");
        }
        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new IllegalStateException(
                "Expected " + expected + " but was " + status
            );
        }
    }
}
```

`OrderLine` enforces unit price and quantity invariants immediately upon line creation. `Order` keeps its line list immutable with `List.copyOf`, calculates the total from line items, and controls state transitions through business methods. `paidAmount` is assigned only upon valid payment; therefore `PAID` and `SHIPPED` states always have a corresponding payment.

In a real system, you might add order ID, customer, shipping address, payment transactions, and persistence. Those details do not change the analysis approach: establish domain business rules first, then decide which dependencies require separate testing.

### Testing Data Invariants

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class OrderLineTest {
    @Test
    void rejectsNegativeUnitPrice() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine(-1L, 1)
        );
    }

    @Test
    void rejectsZeroQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine(10_000L, 0)
        );
    }

    @Test
    void calculatesSubtotalFromPriceAndQuantity() {
        var line = new OrderLine(12_500L, 3);

        assertEquals(37_500L, line.subtotal());
    }
}
```

These tests verify rules at data creation boundaries and subtotal calculation. You can add cases for zero price, negative quantity, and multiplication overflow. `Math.multiplyExact` throws `ArithmeticException` on overflow; if business rules require different handling, define that contract clearly and write corresponding tests.

### Testing Valid State Transitions

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTransitionTest {
    @Test
    void movesFromDraftToConfirmedPaidAndShipped() {
        var order = new Order(List.of(new OrderLine(10_000L, 2)));

        assertEquals(OrderStatus.DRAFT, order.status());

        order.confirm();
        assertEquals(OrderStatus.CONFIRMED, order.status());

        order.pay(20_000L);
        assertEquals(OrderStatus.PAID, order.status());
        assertEquals(20_000L, order.paidAmount());

        order.ship();
        assertEquals(OrderStatus.SHIPPED, order.status());
    }
}
```

This test case describes a complete valid path. If the test fails, assertions indicate which state or payment amount mismatches the agreed model. In practice, also keep small tests for individual transitions to isolate root causes faster.

### Testing Rejected Commands and Preserved State

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class InvalidOrderTransitionTest {
    @Test
    void cannotConfirmAnEmptyOrder() {
        var order = new Order(List.of());

        assertThrows(IllegalStateException.class, order::confirm);
        assertEquals(OrderStatus.DRAFT, order.status());
    }

    @Test
    void cannotPayBeforeConfirmation() {
        var order = new Order(List.of(new OrderLine(10_000L, 1)));

        assertThrows(IllegalStateException.class, () -> order.pay(10_000L));
        assertEquals(OrderStatus.DRAFT, order.status());
        assertNull(order.paidAmount());
    }

    @Test
    void rejectsPaymentThatDoesNotEqualTheTotal() {
        var order = new Order(List.of(new OrderLine(10_000L, 2)));
        order.confirm();

        assertThrows(IllegalArgumentException.class, () -> order.pay(19_999L));
        assertEquals(OrderStatus.CONFIRMED, order.status());
        assertNull(order.paidAmount());
    }

    @Test
    void cannotShipBeforePayment() {
        var order = new Order(List.of(new OrderLine(10_000L, 1)));
        order.confirm();

        assertThrows(IllegalStateException.class, order::ship);
        assertEquals(OrderStatus.CONFIRMED, order.status());
    }

    @Test
    void cannotCancelAfterPayment() {
        var order = new Order(List.of(new OrderLine(10_000L, 1)));
        order.confirm();
        order.pay(10_000L);

        assertThrows(IllegalStateException.class, order::cancel);
        assertEquals(OrderStatus.PAID, order.status());
    }
}
```

These cases test invalid paths. Beyond confirming exceptions, they confirm that state and data remain unchanged when a command fails. That protects invariants against rejected operations.

## 6. Building a Test Matrix from Invariants and State Transitions

As the number of states and commands grows, writing a few ad-hoc examples easily leaves gaps. Build a matrix to track which rules are already protected.

| Rule | Passing test case | Failure or boundary test case |
|---|---|---|
| I1: non-negative unit price | Create line with price 0 and positive price | Create line with negative price |
| I2: quantity greater than 0 | Create line with quantity 1 and > 1 | Quantity 0 or negative |
| I3: accurate total | Single line item and multiple line items | Numeric overflow; empty list per confirmation policy |
| `DRAFT -> CONFIRMED` | Confirm order with line items | Confirm empty order; confirm a second time |
| `CONFIRMED -> PAID` | Pay exact total | Pay wrong amount; pay before confirmation |
| `PAID -> SHIPPED` | Ship after payment | Ship while `DRAFT` or `CONFIRMED` |
| `DRAFT/CONFIRMED -> CANCELLED` | Cancel before payment | Cancel after payment or after shipping |
| Terminal states | Delivered order retains `SHIPPED` status | Attempt to pay, ship, or cancel a terminated order again |

A good matrix ensures:

1. Every key invariant has at least one verification test and related boundary cases.
2. Every permitted state transition has a success test.
3. Every guard condition has a test for the unsatisfied case.
4. Every terminal state has tests verifying illegal commands cannot execute.
5. After a rejected command, tests verify state and data remain consistent with policy.

You do not have to test every state × command combination if many combinations make no sense. Prioritize valid paths, business-forbidden paths, and high-risk points. When multiple conditions combine, parameterized tests or command-sequence generation can expand coverage.

## 7. Using Parameterized Tests and Behavior Sequence Tests

For rules with many boundary values, JUnit Jupiter's `@ParameterizedTest` verifies the same behavior across multiple inputs. Example testing valid and invalid quantities:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class OrderLineQuantityTest {
    @ParameterizedTest
    @ValueSource(ints = {0, -1, -5})
    void rejectsNonPositiveQuantity(int quantity) {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine(1_000L, quantity)
        );
    }
}
```

A single test case checks one transition. A **behavior sequence test** runs multiple consecutive commands to confirm invariants still hold across the entire sequence. For instance: create order, confirm, pay, then ship; or create order, cancel, then attempt to pay. Such sequences are helpful when bugs emerge only after multiple operations.

When a system has many command combinations, model-based testing or property-based testing can be used. The idea is to define a simplified state model as a reference, generate command sequences, execute them on both the model and the real object, and compare outcomes. This scales well when manual matrices no longer suffice; there is no need to introduce data-generation tools into a small problem if explicit cases already cover the risks.

## 8. Handling Dependencies When Testing State Transitions

Not all state transitions only mutate in-memory data. For example, payment may call a payment gateway, shipping may invoke a carrier service, and some rules depend on expiration timestamps. When testing, determine which dependencies fall inside the verification scope.

- Use a **stub** to return predetermined outcomes, such as a payment gateway reporting transaction success or decline.
- Use a **fake** for a simple repository if the goal is testing state rules without a real database.
- Use a **mock** when verifying a business-meaningful interaction, such as not sending a shipping request when payment fails.
- Use a **fake clock** when rules depend on deadlines—for example, unpaid orders expiring after a time window—so tests never wait on real time.

If the goal is verifying integration with a real database, payment gateway, or shipping service, write integration tests in an appropriate test environment. A test mocking the payment gateway only verifies how the object reacts to simulated responses; it does not prove network communication with the real gateway works.

## 9. Common Analysis Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling every condition an invariant | Unclear rule scope, hard to know when to check | Distinguish invariants, preconditions, postconditions, and operation-specific rules. |
| Listing only happy-path states | Missing forbidden commands and illegal paths | Build a state transition table including guards and rejection cases. |
| Checking only final status | Fails to catch data corrupted mid-operation | Verify both related data and status after operations; assert unchanged state on rejection. |
| Modeling state with multiple independent booleans | Allows contradictory combinations, e.g., both `paid=true` and `cancelled=true` | Use an enum or explicit state model when states are mutually exclusive. |
| Putting implementation details in rule names | Tests break easily during refactoring | Phrase rules in terms of observable behavior and outcomes. |
| Assuming unconfirmed policies | Tests protect behavior inconsistent with the business | Document assumptions and confirm with requirement owners before locking behavior in tests. |
| Mocking every dependency | Tests couple tightly to internal calls and verify little real behavior | Replace dependencies only when boundary control is needed; use integration tests for real connections. |

A sign of a good model is that a reader can explain the current state, which commands are allowed, and why another command is rejected without reading implementation code.

## 10. Workflow for Applying to TDD

When receiving a new requirement, follow this sequence:

1. **Gather business examples:** Record one success case, one failure case, and boundary values. Clarify ambiguous terms and assumptions.
2. **List data and states:** Identify key attributes, valid states, and terminal states.
3. **Write invariants:** State them as verifiable sentences with clear scope.
4. **Build the state transition table:** For each command, specify current state, guard conditions, new state, and rejection outcome.
5. **Pick the first small test case:** Start with a high-value invariant or transition, write the test, and observe Red.
6. **Implement just enough:** Write code to reach Green, then add remaining cases from the matrix.
7. **Refactor and rerun:** Improve design while ensuring defined invariants and state transitions remain intact.

Do not design a complex state machine before having evidence the business domain needs it. For an object with just a few states, an enum and business methods may be clear enough. When states, conditions, or workflows grow, state tables and diagrams expose complexity before it spreads into code.

## 11. Practice Exercise

Model a bank account with the following rules:

- A new account starts in `OPEN` status with a non-negative initial balance.
- Only `OPEN` accounts may deposit or withdraw funds.
- Deposit and withdrawal amounts must be greater than 0.
- You cannot withdraw more than the current balance.
- `FROZEN` accounts cannot deposit or withdraw funds.
- `CLOSED` accounts cannot return to `OPEN`.

Complete these steps:

1. Write the invariants for account balance and transaction amounts.
2. Identify the `OPEN`, `FROZEN`, and `CLOSED` states and build a table of commands permitted in each state.
3. Write tests for successful deposit, successful withdrawal, over-balance withdrawal, transactions on a frozen account, and transactions on a closed account.
4. For every rejected command, verify that balance and status remain unchanged.
5. Write a sequence test: deposit funds, freeze the account, try to withdraw, then reopen the account if business rules allow it. If the prompt does not define reopening, record it as a question requiring confirmation rather than inventing a transition.

Once completed, explain which invariants must hold after every successful operation and which state transitions are forbidden. You can use JUnit Jupiter to write individual tests and `@ParameterizedTest` to check multiple transaction amounts.

## Conclusion

Invariants define what must always hold within the business domain; state transitions define which commands may alter the current condition and under what rules. Clarifying both before writing code lets the team create behavior-focused TDD tests, protect valid data, test both success and rejection paths, and preserve fast feedback as the design evolves.
