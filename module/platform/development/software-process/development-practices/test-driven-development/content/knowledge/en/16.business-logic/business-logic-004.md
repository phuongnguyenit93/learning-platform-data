# Testing State Transitions and Forbidden Operations in Each State

Many business objects do not merely store data; they also have a lifecycle with states and permitted operations at each stage. An order may move from draft to submitted, paid, and then shipped. A support ticket may be open, in progress, waiting on customer, or closed. A refund request may be created, approved, executed, or rejected. An operation valid in one state may be forbidden in another.

In Test-Driven Development (TDD), both valid state transitions and commands that must be rejected need to be described clearly. Tests should verify not only the new state after a successful operation, but also that the state remains unchanged when an operation is disallowed. For operations with side effects—such as sending a payment, publishing an event, or updating inventory—tests also need to protect the condition that those side effects do not occur when a transition is rejected.

This lesson shows how to model lifecycles with a state transition table, write JUnit tests for both allowed and forbidden paths, construct test states via public behavior, and identify issues around events, idempotency, and concurrent updates.

## 1. What Are States and State Transitions?

**State** describes the current stage of an object in its business lifecycle. For example, an order may be in state `DRAFT`, `SUBMITTED`, `PAID`, `SHIPPED`, or `CANCELLED`.

**Command** is a request to change state or instruct an object to perform an action. For example: `submit()`, `pay()`, `ship()`, and `cancel()`.

**State transition** is the change from a current state to a next state after a command is accepted. A state transition typically consists of:

- Current state.
- Requested command.
- Guard condition that must be satisfied.
- Next state.
- Side effects or emitted events, if any.

A command can be valid in one state yet invalid in another. For instance, `pay()` is only allowed when an order has been submitted. If the order is still a draft or has already been cancelled, a payment request must be rejected.

It is important to distinguish **state** from **attribute data**. For example, `paymentAmount` is data; `PAID` is a state indicating that the payment process has been confirmed according to the contract. Do not create a new state for every attribute value. States should represent meaningful stages that result in different sets of permitted operations.

## 2. Define the Rules Before Writing Tests

Before creating test classes, clarify:

1. What states can the object be in?
2. Which commands can be called in each state?
3. What conditions must hold to accept a command?
4. When a command is rejected, what result does the system return or what exception does it throw?
5. Must state and data remain unchanged when a command is rejected?
6. What events or side effects does a successful command produce?
7. Are any commands allowed to be repeated idempotently?

Do not infer rules solely from state names. For example, "submitted" might be cancellable in some products but not in others. Rules must come from agreed-upon business requirements.

A state transition table clarifies choices before implementation. It is also a source for building the test list, especially as the number of states and commands grows.

## 3. Example: Order Lifecycle

Suppose a sales system has the following states and rules:

- `DRAFT`: newly created order, not yet submitted.
- `SUBMITTED`: order has been submitted for processing.
- `PAID`: payment has been confirmed.
- `SHIPPED`: order has been handed over to the carrier.
- `CANCELLED`: order has been cancelled.

In this example, the business team agrees on:

- A draft order can be submitted or cancelled.
- A submitted order can be paid or cancelled.
- A paid order can be shipped.
- Shipped and cancelled orders are terminal states.
- Commands outside the rules above must be rejected.

This is a sample policy for illustration. A real system might allow cancellation after payment, refunds after delivery, or include a `REFUND_PENDING` state. When rules differ, the table and tests must be adjusted to match the actual contract.

### State Transition Table

| Current state | Command | State after command | Outcome |
|---|---|---|---|
| `DRAFT` | `submit` | `SUBMITTED` | Allowed |
| `DRAFT` | `cancel` | `CANCELLED` | Allowed |
| `SUBMITTED` | `pay` | `PAID` | Allowed |
| `SUBMITTED` | `cancel` | `CANCELLED` | Allowed |
| `PAID` | `ship` | `SHIPPED` | Allowed |
| `SHIPPED` | Any state-changing command | Unchanged | Rejected |
| `CANCELLED` | Any state-changing command | Unchanged | Rejected |

State/command pairs not appearing in the allowed rows must be explicitly identified as forbidden. Writing this out clearly prevents overlooking cases like paying a draft order or re-submitting an already submitted order.

### Lifecycle Diagram

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit
    DRAFT --> CANCELLED: cancel
    SUBMITTED --> PAID: pay
    SUBMITTED --> CANCELLED: cancel
    PAID --> SHIPPED: ship
    SHIPPED --> [*]
    CANCELLED --> [*]
~~~

The diagram shows two terminal states with no outgoing transitions. If the business allows reopening an order or issuing a refund, explicit states and transitions must be added rather than silently permitting undefined commands.

## 4. Turning the Business Table into a Test List

A test list must cover both allowed and forbidden transitions.

| Group | Initial state | Command | What to verify |
|---|---|---|---|
| Success | `DRAFT` | `submit` | State becomes `SUBMITTED` |
| Success | `DRAFT` | `cancel` | State becomes `CANCELLED` |
| Success | `SUBMITTED` | `pay` | State becomes `PAID` |
| Success | `SUBMITTED` | `cancel` | State becomes `CANCELLED` |
| Success | `PAID` | `ship` | State becomes `SHIPPED` |
| Forbidden | `DRAFT` | `pay`, `ship` | Rejected, remains `DRAFT` |
| Forbidden | `SUBMITTED` | `submit`, `ship` | Rejected, remains `SUBMITTED` |
| Forbidden | `PAID` | `submit`, `pay`, `cancel` | Rejected, remains `PAID` |
| Forbidden | `SHIPPED` | `submit`, `pay`, `ship`, `cancel` | Rejected, remains `SHIPPED` |
| Forbidden | `CANCELLED` | `submit`, `pay`, `ship`, `cancel` | Rejected, remains `CANCELLED` |

The table highlights an important point: tests for forbidden commands must check **both the rejection outcome and that the state remains unchanged**. Verifying only that an exception was thrown is insufficient if the code already mutated the state before detecting the invalid command.

If an operation has side effects, add corresponding postconditions. For example, if `pay()` is rejected, no request may be sent to the payment gateway; if `ship()` is rejected, no shipping event may be emitted.

## 5. Deciding How to Represent Invalid Commands

There are two common ways to represent a forbidden command:

- **Throw a domain exception:** suitable when the command violates the object's preconditions and the caller must handle it as a state error.
- **Return a business result:** suitable when rejection is an expected outcome in the usage flow, such as returning `REJECTED` along with a reason code.

There is no single choice for every system. What matters is picking a consistent contract and testing that exact contract. Do not have `pay()` silently ignore an invalid command while `ship()` throws an exception unless there is a clear business reason.

The examples below choose the `InvalidOrderTransitionException` exception to represent a command not allowed in the current state. An application-layer API can catch domain exceptions and map them to appropriate HTTP responses.

## 6. Writing Tests for Valid State Transitions

Start with allowed transitions. Each test sets up the initial state, executes the command, and verifies the new state.

Example with JUnit Jupiter:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderTransitionTest {

    @Test
    void draftOrderCanBeSubmitted() {
        Order order = new Order();

        order.submit();

        assertEquals(OrderStatus.SUBMITTED, order.status());
    }

    @Test
    void submittedOrderCanBePaid() {
        Order order = new Order();
        order.submit();

        order.pay();

        assertEquals(OrderStatus.PAID, order.status());
    }

    @Test
    void paidOrderCanBeShipped() {
        Order order = new Order();
        order.submit();
        order.pay();

        order.ship();

        assertEquals(OrderStatus.SHIPPED, order.status());
    }

    @Test
    void draftOrderCanBeCancelled() {
        Order order = new Order();

        order.cancel();

        assertEquals(OrderStatus.CANCELLED, order.status());
    }

    @Test
    void submittedOrderCanBeCancelled() {
        Order order = new Order();
        order.submit();

        order.cancel();

        assertEquals(OrderStatus.CANCELLED, order.status());
    }
}
~~~

The tests use sequences of public commands to establish the required state. For example, to test transitioning from `PAID` to `SHIPPED`, the test calls `submit()` then `pay()` before calling `ship()`. This verifies that the object can actually reach the starting state under the contract.

Do not use reflection or directly mutate the `status` field in tests just to force an object into a desired state. Doing so bypasses the transitions and invariants the tests are supposed to protect. If complex states need to be constructed, use fixtures or helpers that invoke public behavior sequences.

## 7. Testing Forbidden Commands and Verifying State Remains Unchanged

A test for an invalid command must check at minimum:

1. The command is rejected in the defined manner.
2. The current state remains unchanged.

Example:

~~~java
@Test
void cannotPayDraftOrder() {
    Order order = new Order();

    assertThrows(
        InvalidOrderTransitionException.class,
        order::pay
    );

    assertEquals(OrderStatus.DRAFT, order.status());
}
~~~

This test protects both the rule "cannot pay a draft order" and the postcondition "the order remains in draft state". If the implementation changes processing order and updates `status` before checking the guard, the second assertion will catch the bug.

For an object with multiple attributes, check related data as well. For instance, a forbidden command must not record `paidAt`, increment payment attempts, or generate a tracking number. Which attributes must remain unchanged depends on the object's contract.

## 8. Using Parameterized Tests to Check Many Forbidden State/Command Pairs

When many cases share the same outcome—throwing an exception and preserving state—you can use a parameterized test to avoid code duplication.

First, create a helper that constructs an order in a valid state via sequences of public commands:

~~~java
private static Order orderIn(OrderStatus target) {
    Order order = new Order();

    switch (target) {
        case DRAFT -> {
        }
        case SUBMITTED -> order.submit();
        case PAID -> {
            order.submit();
            order.pay();
        }
        case SHIPPED -> {
            order.submit();
            order.pay();
            order.ship();
        }
        case CANCELLED -> order.cancel();
    }

    return order;
}
~~~

Then declare the forbidden cases:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import java.util.function.Consumer;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

static Stream<Arguments> forbiddenTransitions() {
    return Stream.of(
        Arguments.of("pay from DRAFT", orderIn(OrderStatus.DRAFT),
            (Consumer<Order>) Order::pay, OrderStatus.DRAFT),
        Arguments.of("ship from DRAFT", orderIn(OrderStatus.DRAFT),
            (Consumer<Order>) Order::ship, OrderStatus.DRAFT),

        Arguments.of("submit from SUBMITTED", orderIn(OrderStatus.SUBMITTED),
            (Consumer<Order>) Order::submit, OrderStatus.SUBMITTED),
        Arguments.of("ship from SUBMITTED", orderIn(OrderStatus.SUBMITTED),
            (Consumer<Order>) Order::ship, OrderStatus.SUBMITTED),

        Arguments.of("submit from PAID", orderIn(OrderStatus.PAID),
            (Consumer<Order>) Order::submit, OrderStatus.PAID),
        Arguments.of("pay from PAID", orderIn(OrderStatus.PAID),
            (Consumer<Order>) Order::pay, OrderStatus.PAID),
        Arguments.of("cancel from PAID", orderIn(OrderStatus.PAID),
            (Consumer<Order>) Order::cancel, OrderStatus.PAID),

        Arguments.of("submit from SHIPPED", orderIn(OrderStatus.SHIPPED),
            (Consumer<Order>) Order::submit, OrderStatus.SHIPPED),
        Arguments.of("pay from SHIPPED", orderIn(OrderStatus.SHIPPED),
            (Consumer<Order>) Order::pay, OrderStatus.SHIPPED),
        Arguments.of("ship from SHIPPED", orderIn(OrderStatus.SHIPPED),
            (Consumer<Order>) Order::ship, OrderStatus.SHIPPED),
        Arguments.of("cancel from SHIPPED", orderIn(OrderStatus.SHIPPED),
            (Consumer<Order>) Order::cancel, OrderStatus.SHIPPED),

        Arguments.of("submit from CANCELLED", orderIn(OrderStatus.CANCELLED),
            (Consumer<Order>) Order::submit, OrderStatus.CANCELLED),
        Arguments.of("pay from CANCELLED", orderIn(OrderStatus.CANCELLED),
            (Consumer<Order>) Order::pay, OrderStatus.CANCELLED),
        Arguments.of("ship from CANCELLED", orderIn(OrderStatus.CANCELLED),
            (Consumer<Order>) Order::ship, OrderStatus.CANCELLED),
        Arguments.of("cancel from CANCELLED", orderIn(OrderStatus.CANCELLED),
            (Consumer<Order>) Order::cancel, OrderStatus.CANCELLED)
    );
}

@ParameterizedTest(name = "{0}")
@MethodSource("forbiddenTransitions")
void rejectsCommandAndKeepsCurrentState(
    String scenario,
    Order order,
    Consumer<Order> command,
    OrderStatus expectedStatus
) {
    assertThrows(
        InvalidOrderTransitionException.class,
        () -> command.accept(order),
        scenario
    );

    assertEquals(expectedStatus, order.status(), scenario);
}
~~~

Each invocation receives its own order created from a valid state. When a case fails, the invocation name identifies the exact command forbidden in which state.

Parameterized tests fit well here because these state/command pairs share the same postcondition. If one forbidden command needs a different outcome—such as returning `REJECTED` instead of throwing an exception—split the group or use a data source that explicitly describes the corresponding outcome type.

## 9. Implementing Guards to Check Before Mutating State

Once tests describe the transitions, you can write a minimal implementation. For example:

~~~java
package com.example;

public final class Order {

    private OrderStatus status = OrderStatus.DRAFT;

    public OrderStatus status() {
        return status;
    }

    public void submit() {
        requireStatus(OrderStatus.DRAFT, "submit");
        status = OrderStatus.SUBMITTED;
    }

    public void pay() {
        requireStatus(OrderStatus.SUBMITTED, "pay");
        status = OrderStatus.PAID;
    }

    public void ship() {
        requireStatus(OrderStatus.PAID, "ship");
        status = OrderStatus.SHIPPED;
    }

    public void cancel() {
        if (status != OrderStatus.DRAFT
                && status != OrderStatus.SUBMITTED) {
            throw invalidTransition("cancel");
        }

        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(OrderStatus expected, String command) {
        if (status != expected) {
            throw invalidTransition(command);
        }
    }

    private InvalidOrderTransitionException invalidTransition(
        String command
    ) {
        return new InvalidOrderTransitionException(
            "Cannot " + command + " order from state " + status
        );
    }
}
~~~

Status enum:

~~~java
package com.example;

public enum OrderStatus {
    DRAFT,
    SUBMITTED,
    PAID,
    SHIPPED,
    CANCELLED
}
~~~

Domain exception:

~~~java
package com.example;

public final class InvalidOrderTransitionException
        extends IllegalStateException {

    public InvalidOrderTransitionException(String message) {
        super(message);
    }
}
~~~

The key point is that every method checks conditions before updating state. When a guard is not satisfied, an exception is thrown and the state is not modified.

In large systems, a transition table can be expressed via configuration or a dedicated state machine. However, for a small, stable lifecycle, methods with explicit guards are often easier to read than a generic framework.

## 10. Checking State-Associated Invariants and Data

State does not only determine which commands are allowed. It can also constrain the object's data.

For example:

- An order in `PAID` state must have payment confirmation details.
- An order in `SHIPPED` state must have a tracking number.
- An order in `CANCELLED` state must have a cancellation reason if required by the business.
- An order in `DRAFT` state must not have a payment timestamp.

These rules are **invariants** or consistency conditions tied to state. State transition tests should check related attributes, not only the `status` enum.

For example, upon successful payment, the postcondition could be:

~~~java
assertAll(
    () -> assertEquals(OrderStatus.PAID, order.status()),
    () -> assertNotNull(order.paidAt()),
    () -> assertEquals(paymentReference, order.paymentReference())
);
~~~

When payment is rejected, the state must remain `SUBMITTED`, `paidAt` remains empty, and no success reference is stored. Clarify exactly which data is allowed to change on the failure branch; some systems may still record failed payment attempts as a separate record.

Do not apply a blanket rule that all data must remain untouched when a command fails. Distinguish primary state data, audit data, and diagnostic information according to the business contract.

## 11. Checking Side Effects When a Command Is Forbidden

A rejected command can cause severe bugs if side effects already happened before the guard was checked. For example, `pay()` calls the payment gateway and only afterward discovers the order is in `DRAFT`. Even though the state did not change, the customer could still be charged.

For commands with external dependencies, verify that the guard executes before side effects. You can use a recording fake or Mockito to verify:

- Do not call the payment gateway when the state does not allow it.
- Do not emit an `OrderPaid` event if payment has not been accepted.
- Do not send a shipping request when the order is unpaid.
- Do not write transition data if the guard fails.

Example with Mockito:

~~~java
@Test
void doesNotCallPaymentGatewayForDraftOrder() {
    Order order = new Order();
    PaymentGateway paymentGateway = mock(PaymentGateway.class);
    OrderApplicationService service =
        new OrderApplicationService(paymentGateway);

    assertThrows(
        InvalidOrderTransitionException.class,
        () -> service.pay(order)
    );

    verifyNoInteractions(paymentGateway);
    assertEquals(OrderStatus.DRAFT, order.status());
}
~~~

This test is only appropriate if `OrderApplicationService` is responsible for calling the payment gateway and checking the aggregate's state. Adjust class names and APIs to match the project's actual design. Do not mock every internal call; verify side effects only when they are part of the contract.

In event-driven systems, events should only be published after a valid transition is persisted. If events must stay consistent with stored data, test transactions/outbox at the integration layer. Unit tests with mocks cannot prove that a real database transaction and broker stay consistent together.

## 12. Distinguishing Forbidden Commands from Repeated Requests (Idempotency)

Calling a command a second time may be rejected or handled idempotently depending on the contract.

For example, after an order is `SUBMITTED`, calling `submit()` again may:

- Be rejected because `submit` is only valid from `DRAFT`; or
- Return the previously submitted result without creating another order or emitting extra events.

Both can be right in different contexts. APIs receiving requests from clients often need to account for retries caused by timeouts. If a client resends the same request, the system can use an idempotency key to recognize it and return the prior result.

Distinguish between:

- **Repeating a command on the same object:** the object is already in the state resulting from the previous execution.
- **Retrying the same request:** the exact same request is resent because the caller does not know whether the previous attempt succeeded.
- **New request:** the user genuinely wants to perform a different operation.

Do not automatically allow all commands to repeat. Document which commands are idempotent, which identifier key is used, and whether external side effects are executed again. Tests must verify both the return value and the number of times external effects occur.

## 13. Testing Transition Sequences and Terminal States

Testing individual transitions helps pinpoint bugs, but you should also test a few representative command sequences covering the full lifecycle:

~~~java
@Test
void orderCanMoveFromDraftToShipped() {
    Order order = new Order();

    order.submit();
    order.pay();
    order.ship();

    assertEquals(OrderStatus.SHIPPED, order.status());
}
~~~

For terminal states, verify that subsequent commands are rejected. You can use a parameterized test as shown earlier to confirm `SHIPPED` and `CANCELLED` have no outgoing transitions.

There is no need to test every permutation of commands if they do not exercise new behavior. Focus on:

- Every allowed transition.
- Every category of forbidden command per state.
- Terminal states.
- Important boundary conditions or guards.
- Sequences that might expose bugs from side effects or accumulated data.

If the number of states is large, partition transitions into groups sharing the same rule, while keeping individual case names specific enough for diagnosis.

## 14. Persisted State and Concurrent Updates

Unit tests on an in-memory object cannot prove that two concurrent processes will not execute an illegal state transition.

For example, two requests both read an order in `SUBMITTED` state. One payment request and one cancellation request could both pass the guard if the system does not protect the update. The final outcome could be inconsistent.

At the persistence layer, consider:

- Transactions to atomically update state and related data.
- Optimistic locking or a version column to detect competing updates.
- Conditional updates, such as transitioning state only if the current value is still `SUBMITTED`.
- Database constraints for invariants that can be expressed there.
- Retry handling when conflicts are detected.

Integration tests should create controlled contention scenarios to verify that only one transition is accepted or that conflicts are handled according to contract. Unit tests are still necessary to verify guard logic; integration tests verify the correctness of actual storage mechanisms and transactions.

Never conclude that a state machine is concurrency-safe just because sequential unit tests pass.

## 15. Common Mistakes When Testing State Transitions

**Testing only the state after valid commands.** Tests fail to catch invalid commands being accepted. List forbidden state/command pairs as well.

**Testing only the exception.** The implementation might mutate data before throwing the error. Verify that state and postconditions remain valid after rejection.

**Setting state directly in tests.** Tests bypass valid transition sequences and may create impossible states. Build states through public behavior or controlled fixtures.

**Allowing commands based on state names without a rule table.** Conditions scattered across multiple methods can conflict. Write a transition table and use it as the source for the test list.

**Testing everything in one long test.** When a test walks through many transitions and side effects, failures are hard to localize. Keep separate tests for each critical transition, then add a few representative sequence tests.

**Mocking every object.** State transitions typically fit real domain objects because state needs to be verified. Mock only external effects or collaborators needing isolation.

**Leaving repeat behavior undefined.** Calling `submit()` again might be a state error or a valid retry depending on the contract. Define it explicitly before writing tests.

**Ignoring concurrent updates.** Sequential unit tests do not prove the database protects transitions when multiple requests arrive simultaneously. Add integration tests for this boundary.

## 16. TDD Workflow for a State Machine

You can follow this sequence:

1. **List meaningful states.** Create a state only when it changes the set of behaviors or rules.
2. **List commands and conditions.** Identify which commands are permitted in each state.
3. **Draw a transition table or diagram.** Mark terminal states and forbidden branches.
4. **Write a test for one valid transition.** Pick the smallest case and observe Red.
5. **Write tests for forbidden commands.** Verify rejection and unchanged state.
6. **Add postconditions and side effects.** Check events, timestamps, or service calls if part of the contract.
7. **Implement minimal guards.** Check state before updating.
8. **Parameterize cases sharing the same rule.** Add labels so you know which state/command pair failed.
9. **Refactor transition tables or logic.** Keep the entire suite passing after every change.
10. **Add integration tests when persistence or contention exists.** Verify transactions and concurrent updates at the appropriate layer.

~~~mermaid
flowchart TD
    A["Identify states and commands"] --> B["Create transition table"]
    B --> C["Write test for valid transition"]
    C --> D["Run test: Red"]
    D --> E["Implement guard and update state"]
    E --> F["Run test: Green"]
    F --> G["Write test for forbidden command"]
    G --> H["Verify rejection and unchanged state"]
    H --> I["Check side effects and invariants"]
    I --> J["Refactor, rerun suite"]
    J --> K["Integration tests for storage/concurrency"]
~~~

## 17. State Transition Testing Review Checklist

Before finishing a TDD cycle, verify:

- [ ] States accurately reflect business stages.
- [ ] The transition table clearly specifies allowed and forbidden commands.
- [ ] Each important transition has a dedicated test or clear parameterized test.
- [ ] Forbidden commands are rejected under a consistent contract.
- [ ] State remains unchanged after a command is rejected.
- [ ] Related data and invariants remain valid after success or failure.
- [ ] Side effects do not happen when guards are not satisfied.
- [ ] States are constructed in tests through public behavior.
- [ ] Terminal states do not accept illegal commands.
- [ ] Retry and idempotency behavior are specified where relevant.
- [ ] Integration tests protect transactions and concurrent updates when needed.
- [ ] Tests have names or labels identifying which state/command failed.

Effective state transition testing starts with a clear contract: which states exist, which commands are allowed, which conditions must hold, and what must remain unchanged on rejection. Turn that contract into a table, use the table as the basis for JUnit tests, and develop guards and implementations via Red–Green–Refactor. By testing valid paths, forbidden commands, invariants, and side effects, the test suite protects the business lifecycle against future code changes.
