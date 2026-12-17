# Clarifying Preconditions, Actions, and Postconditions

In Test-Driven Development (TDD), a good test begins with a clear description of the required behavior. Before writing assertions, developers need to understand what initial state is allowed, what operation will occur, and what must hold true after the operation. Those three parts are **precondition**, **action**, and **postcondition**.

Analyzing these three parts helps turn business requirements into testable contracts. It also clarifies success cases, rejected cases, side effects, and invariants that must always be preserved. This forms the foundation for writing meaningful JUnit tests, checking edge cases, and refactoring designs safely within the Red–Green–Refactor cycle.

## 1. The Three Components of a Behavior

### Precondition

A precondition describes what must be true **before the action starts** for the action to execute under its defined contract. Preconditions can involve inputs, current state, access permissions, or resource existence.

Examples:

- The shopping cart must belong to the logged-in user.
- The requested quantity must be a positive integer.
- The inventory must be in a state that permits reservation requests.
- The account must be authenticated before performing an ownership-sensitive operation.

Preconditions typically express the caller's responsibility. If the contract requires a condition and the caller fails to meet it, the system needs a defined handling mechanism, such as rejecting the request or raising an input error.

You must distinguish an operation's precondition from a business rule that the system itself must check. For example, “quantity must be greater than 0” may be a valid input condition. However, “inventory must have enough stock” is usually a business outcome to evaluate when the operation runs: if stock is insufficient, the system must reject safely. Do not treat “always has enough stock” as a precondition and skip testing out-of-stock scenarios if that situation can arise in normal usage.

### Action

The action is the operation or event that changes state or produces an observable outcome. Actions should be described at the business or public contract level rather than listing internal implementation steps.

Examples:

- The user submits a request to reserve a product quantity.
- The service confirms a payment.
- The system transitions an order from `PENDING` to `CONFIRMED`.
- The scheduler records a new job.

An action typically has inputs and an outcome. The outcome can be success, business-rule rejection, or technical error. Distinguishing these outcomes helps tests accurately describe the responses callers are allowed to rely on.

### Postcondition

A postcondition describes what must be true **after the action completes**. Postconditions can specify:

- The return value or success/failure status.
- The new state of an object or data.
- Records created, updated, or deleted.
- Events emitted or notifications recorded.
- What must remain unchanged when the action is rejected.

For example, if a reservation request succeeds, available stock decreases by the exact reserved quantity and a reservation record is saved. If the request is rejected due to insufficient stock, available stock must remain unchanged and no partial reservation may be created.

Postconditions must be described in terms of observable outcomes. A statement like “the system processes correctly” is not specific enough to write a test. Specify which values change, which values stay the same, and what result is returned.

## 2. Behavioral Contracts and Invariants

An operation's contract can be expressed using the notation:

\[
\{P\}\ A\ \{Q\}
\]

Where:

- \(P\) is the precondition.
- \(A\) is the action.
- \(Q\) is the postcondition.

This notation is commonly called a Hoare triple. It helps ask systematic questions: if the initial state satisfies \(P\), after executing \(A\), does the system guarantee \(Q\)?

For example, for the stock reservation operation:

\[
\{\text{available} \geq q \land q > 0\}
\ \text{reserve}(q)\
\{\text{available}' = \text{available} - q\}
\]

The prime symbol on `available` denotes its value after the action. This formula describes only the success branch; rejection branches require their own contract specifying the outcome and preserved state.

Alongside preconditions and postconditions, identify **invariants**. An invariant is a condition that must hold true before and after every valid operation, or in every state accepted by the system. Examples:

- Available stock is never negative.
- The quantity in any reservation is always greater than 0.
- Each order ID belongs to only one order.
- The sum of line item totals equals the total calculated by the agreed rules.

Invariants help detect bugs not only in an isolated result but also in the overall system state. An operation might return the right value yet break an invariant elsewhere; therefore, tests should verify important observable invariants.

## 3. Analyzing an Example: Reserving Inventory Stock

Suppose the system has an item with 8 available units. A user requests to reserve a product quantity to create an order.

We define the public behavior of `reserve(quantity)` as follows:

- Requested quantity must be a positive integer.
- If inventory has enough stock, the operation succeeds, reduces available quantity, and records the reservation.
- If inventory does not have enough stock, the operation is rejected, available quantity stays unchanged, and no reservation is recorded.
- If requested quantity equals the exact available quantity, the operation still succeeds and remaining stock becomes 0.

In this simple example, the `Stock` object stores the available quantity and a list of reservations. This is an in-memory model to illustrate the contract; a real system might persist data through a repository and database.

### Identifying Preconditions, Action, and Postconditions

| Component | Description in example |
|---|---|
| Initial state | 8 available units; quantity is non-negative |
| Input condition | Requested quantity is greater than 0 |
| Action | Call `reserve(quantity)` |
| Success postcondition | Returns success; available stock decreases by exact requested quantity; reservation is recorded |
| Insufficient stock postcondition | Returns rejected; available stock stays unchanged; no new reservation |
| Invariants | Available stock is non-negative; each reservation's quantity is positive |

In this design, “inventory has enough stock” is the condition for the success branch to occur, not an assumption callers are allowed to enforce on every call. Out-of-stock is a business scenario that must be handled and tested. Conversely, a quantity of 0 or a negative number is invalid input; this example specifies that the operation throws `IllegalArgumentException` and does not mutate state.

### Building a Scenario Table Before Writing Tests

| Initial state | Input | Expected outcome | State after action |
|---|---:|---|---|
| 8 units available | 3 | Success | 5 left; reservation of 3 recorded |
| 8 units available | 8 | Success | 0 left; reservation of 8 recorded |
| 8 units available | 9 | Rejected | Still 8 left; no reservation recorded |
| 8 units available | 0 | Invalid input | Still 8 left; no reservation recorded |
| 8 units available | -2 | Invalid input | Still 8 left; no reservation recorded |

The scenario table highlights points easily missed: whether a value equal to remaining stock is valid, whether insufficient stock causes partial changes, and whether invalid input triggers side effects.

## 4. Translating Contracts into JUnit Tests

A common way to structure tests is **Arrange–Act–Assert**:

1. **Arrange:** prepare initial state and dependencies.
2. **Act:** perform the action under test.
3. **Assert:** verify outcomes and post-action state.

This structure maps naturally to behavioral analysis: Arrange establishes preconditions, Act executes the action, and Assert checks postconditions and invariants.

For example, create `StockTest.java` in the test directory. The tests below can be written before implementing the `Stock` class:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class StockTest {

    @Test
    void reserveReducesAvailableAndRecordsReservation() {
        // Arrange: precondition
        Stock stock = new Stock(8);

        // Act: action
        boolean accepted = stock.reserve(3);

        // Assert: postconditions
        assertAll(
            () -> assertTrue(accepted),
            () -> assertEquals(5, stock.available()),
            () -> assertEquals(List.of(3), stock.reservations())
        );
    }

    @Test
    void rejectsWhenQuantityExceedsAvailableWithoutChangingState() {
        Stock stock = new Stock(8);

        boolean accepted = stock.reserve(9);

        assertAll(
            () -> assertFalse(accepted),
            () -> assertEquals(8, stock.available()),
            () -> assertTrue(stock.reservations().isEmpty())
        );
    }

    @Test
    void allowsReservingAllRemainingUnits() {
        Stock stock = new Stock(8);

        boolean accepted = stock.reserve(8);

        assertAll(
            () -> assertTrue(accepted),
            () -> assertEquals(0, stock.available()),
            () -> assertEquals(List.of(8), stock.reservations())
        );
    }

    @Test
    void rejectsNonPositiveQuantityWithoutChangingState() {
        Stock stock = new Stock(8);

        assertThrows(
            IllegalArgumentException.class,
            () -> stock.reserve(0)
        );

        assertAll(
            () -> assertEquals(8, stock.available()),
            () -> assertTrue(stock.reservations().isEmpty())
        );
    }
}
~~~

The first test checks both the return value and two state postconditions. The second test verifies that a rejected action neither decreases quantity nor creates a record. The third test checks the boundary when requesting the exact available quantity. The last test verifies that invalid input is rejected before causing any side effects.

You can add a separate test for negative quantities. If both zero and negative numbers follow the same rule, JUnit can use a parameterized test to run the same contract against multiple inputs. When starting out, writing two separate tests also helps readers see each case clearly.

## 5. Minimal Implementation via Red–Green–Refactor

After writing the tests, run them to observe the Red state. If the `Stock` class does not exist yet, the tests may not compile. Once a skeleton exists so the tests compile, assertions must fail because the behavior is not yet implemented properly. Distinguishing compile errors due to missing classes from assertion failures due to wrong behavior helps prevent mistaking environment errors for Red evidence.

A simple implementation sufficient to satisfy the example contract:

~~~java
package com.example;

import java.util.ArrayList;
import java.util.List;

public final class Stock {

    private int available;
    private final List<Integer> reservations = new ArrayList<>();

    public Stock(int initialAvailable) {
        if (initialAvailable < 0) {
            throw new IllegalArgumentException(
                "Initial available quantity cannot be negative"
            );
        }
        this.available = initialAvailable;
    }

    public boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Reservation quantity must be positive"
            );
        }

        if (quantity > available) {
            return false;
        }

        available -= quantity;
        reservations.add(quantity);
        return true;
    }

    public int available() {
        return available;
    }

    public List<Integer> reservations() {
        return List.copyOf(reservations);
    }
}
~~~

Run the tests again. Once all tests turn Green, you can refactor while preserving the contract. For instance, you can extract a `Reservation` object, change the return type from `boolean` to a result with an explicit reason code, or move persistence into a repository. After each change, rerun the tests to verify that public outcomes remain correct.

Do not let tests depend on internal list structures or the call order of private methods. Verify state that callers are permitted to observe, such as available stock and the reservation list through the public interface. That allows changing internal implementations without having to rewrite tests merely because internal structures changed.

## 6. Clarifying Postconditions for Failure Branches

An operation often has multiple outcomes. Describing postconditions only for the success branch leaves gaps in the contract. For each failure or rejection branch, specify:

- What return value or error type is produced.
- Which data is allowed to change.
- Which data must remain unchanged.
- Whether any events, notifications, or side effects are allowed to occur.
- What the caller needs to do next.

For example, when stock is insufficient, the system might return an `INSUFFICIENT_STOCK` result. The postcondition must state clearly that available quantity does not change and no reservation is created. When input data is invalid, the system might return a validation error or throw an exception per the API contract. These two cases differ in meaning and should be described and tested separately.

For multi-step write operations, postconditions must also define atomicity. For example, if the system deducts inventory quantity but fails to create the reservation record, state must not be left half-updated. Use transactions or appropriate consistency mechanisms so that all changes either succeed together or roll back together.

For operations that can be resent due to timeouts or retries, also specify idempotency. Does sending the same request twice create two reservations or only one? If business rules require processing only once, an idempotency key must appear in the contract and be tested.

## 7. Handling Dependencies and Testing Invariants

In real applications, stock reservation may depend on repositories, identity services, clocks, or ordering systems. TDD should keep business logic tests fast and repeatable.

- Use an **in-memory fake repository** to verify service postconditions without needing a real database.
- Use a **stub** to supply fixed responses from external services when testing success or failure branches.
- Use a **mock** when you need to verify an interaction that is part of the contract, such as emitting an event after successful reservation.
- Use **integration tests** to verify transactions, data constraints, and real repository behavior.

For example, a fake repository helps verify that the updated quantity and the reservation record coexist after a successful operation. When the operation fails due to insufficient stock, the fake repository must show that the initial state was preserved. Checking only a `false` return value might miss partial data update bugs.

An invariant such as “available quantity is non-negative” can be tested across multiple scenarios. Beyond isolated tests, create sequences of operations such as reserve 3 units, then reserve 5 units, then try reserving 1 more unit. After each operation, verify that available quantity is non-negative and total reserved quantity does not exceed the initial stock. Sequence-based tests or generated test data can be useful when rules involve many states.

In systems where multiple users reserve stock concurrently, sequential unit tests are not enough to prove overselling cannot happen. You need integration tests or concurrency tests with locking, conditional updates, or real transactions. The contract must hold even when requests contend for the same stock.

## 8. Common Mistakes When Defining Conditions

**Treating every rule as a precondition.** If “enough stock is available” is put into the operation's precondition, the team might skip out-of-stock scenarios even though they are normal business cases. Distinguish conditions the caller must guarantee from conditions the system must check and handle.

**Checking only the return value.** A `false` result does not prove state remained intact. Verify postconditions related to data and side effects.

**Describing only the happy path.** A complete contract defines expected rejections and predictable errors. Check that data remains preserved when an operation fails.

**Skipping edge cases.** Values equal to, just below, or just above thresholds, nulls, zero, and negative numbers frequently expose bugs in comparison or validation logic.

**Putting implementation details in postconditions.** Contracts should state observable outcomes. Do not require a private method to be called an exact number of times unless that is a public guarantee of the system.

**Setting up invalid initial state.** If a test constructs a stock object with a negative quantity without intending to test the constructor, that test violates the object's input conditions. Prepare valid data and create invalid states only when testing the specific rule that rejects that state.

## 9. Analysis Checklist Before Writing Tests

Before implementing a behavior with TDD, answer these questions:

1. What initial state is required to perform the action?
2. Which conditions are the caller's responsibility, and which rules must the system check?
3. What public action will be invoked, and with what inputs?
4. What must the success outcome return and what state must it change?
5. When rejected or failing, what state must remain unchanged?
6. What invariants must hold before and after the action?
7. Which boundary values and invalid inputs need to be tested?
8. Do external dependencies, transactions, or concurrency requirements affect the contract?

Once answers are concrete, the team can convert them into scenario tables and JUnit tests. Each test should represent a meaningful behavior, set up accurate preconditions, execute one clear action, and thoroughly verify postconditions. This approach provides rapid feedback during Red–Green–Refactor while keeping tests aligned with the contract that users and other system components actually rely upon.
