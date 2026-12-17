# Breaking Large Behaviors into Independently Verifiable Steps

A product requirement often describes a broad outcome, such as "a customer can place an order," "a user can register," or "the system processes payment." If you try to write one test covering the entire behavior from the start, the test usually ends up with heavy setup, many dependencies, and many possible reasons to fail. When the test is red, the developer struggles to tell which rule is wrong; when the test is green, it is also hard to know exactly which behaviors are protected.

In Test-Driven Development (TDD), decompose the requirement into a list of small behaviors that can be observed and verified separately. Each item in the list describes a single rule or scenario with a clear expected outcome. You pick one item, write a failing test, implement the minimal code for the test to pass, and improve the design before moving to the next item. This approach keeps feedback fast and enables safe code changes following the Red–Green–Refactor cycle.

This lesson belongs to the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, in the **Test List** chapter. The objective is to learn how to break a large behavior into small steps, prioritize them sensibly, and use JUnit along with test doubles to verify each rule independently.

## 1. What Is a Test List?

A test list is a collection of behaviors, examples, and conditions to check in order to verify a requirement. The list helps the team turn a broad description into items that can be executed step by step in TDD. It can start as a few bullet points and be updated as the team learns more about the domain.

An item in the list should answer three questions:

1. **What condition is present?** What are the relevant initial state, data, role, or configuration?
2. **What action or event occurs?** Which feature does the user invoke, or which event does the system receive?
3. **What is the observable outcome?** Which return value, state, message, or interaction must occur?

For example, "test payment" is too broad an item. It can be split into "when the payment gateway confirms success, the order transitions to paid" and "when the payment gateway declines, the order is not marked as paid." Each item has different conditions and outcomes, so tests can be written and diagnosed independently.

A test list does not have to be a list of test method names. It describes behaviors that need protection, independent of whether the team later chooses a unit test, integration test, or acceptance test to verify each behavior. One item may lead to one test, a group of parameterized tests, or several tests at different levels.

## 2. Finding Boundaries to Split a Large Behavior

Read the requirement and look for points where the outcome can change. The following points are often useful boundaries:

### Steps in the Business Flow

Split the flow according to outcomes meaningful to the user or system. For example, an ordering workflow might include validating the cart, calculating the total, checking inventory, creating the order, requesting payment, and updating payment status. Each step can have its own input and output contract.

### Conditional Branches

Each branch with a different rule can become a separate item: eligible customers receive the promotion; ineligible customers do not. For a threshold condition, check values immediately below, exactly at, and immediately above the threshold if all three can produce different outcomes.

### State Before and After an Action

An action can change state. List valid states and permitted transitions. For example, an order can move from `PENDING_PAYMENT` to `PAID` when payment succeeds; a failed payment event must not move the order to `PAID`.

### Input Data and Edge Cases

Look for empty, missing, invalid, duplicate data, extreme values, and meaningful combinations. You do not need to create every possible combination. Split into a separate item only when the case represents a rule or risk that needs checking.

### Dependencies and Failure Outcomes

If the behavior calls a database, payment gateway, mail service, or system clock, identify the responses that can affect the outcome. For example: the dependency returns success, rejection, timeout, or invalid data. These scenarios can be separate items in the test list.

## 3. Criteria for an Independently Verifiable Step

A step is small enough when the author can clearly explain the condition, action, and outcome without needing to understand the whole large flow. Use these criteria to check if an item is clear enough:

- **Has one primary behavioral goal:** the item name states a specific rule, such as "reject an expired promo code."
- **Has defined inputs and state:** the test knows which data to prepare, the initial state, and which dependencies to control.
- **Has an observable outcome:** the test can verify a return value, state, or interaction belonging to the component's contract.
- **Can run repeatably:** the same data and conditions produce the same result; time, randomness, and external services are controlled when needed.
- **Failures are diagnosable:** when the test is red, the developer can identify which rule or boundary is broken.
- **Does not force implementing the entire feature:** minimal code can be written to complete this item and then extended.

"One behavior" does not mean only one assertion. A test can verify multiple aspects of the same outcome, such as an order created with the right total and initial state. However, if a test simultaneously verifies discount rules, email sending, inventory deduction, and refund handling, it is bundling multiple behaviors that can fail independently. Split by contract and verification goal, not mechanically by line count.

## 4. Example: Decomposing an Ordering Requirement

Suppose the product requirement confirms that customers can place an order from a cart, and the system checks inventory, creates the order, and sends a payment request. To illustrate, assume the business contract specifies:

- An empty cart cannot create an order.
- Each line item must have a positive quantity.
- Only items with sufficient inventory can be ordered.
- An order is created in the `PENDING_PAYMENT` state before a payment result arrives.
- When payment is confirmed successful, the order transitions to `PAID`.
- When payment is declined, the order remains unpaid and records the failure result.

These are hypothetical rules for the example. In a real project, the test list must take rules from confirmed requirements and record open questions if any exist.

A single test named `placesOrderSuccessfully` might try to check all of the above steps. Instead, list behaviors by the following groups:

| Group | Test Item | Outcome to Verify |
|---|---|---|
| Cart | Reject an empty cart | No order created; return appropriate error |
| Cart | Reject zero or negative quantity | Do not create order with invalid line item |
| Inventory | Accept item with sufficient quantity | Can proceed with order creation |
| Inventory | Reject when requested quantity exceeds inventory | Do not create order with insufficient stock |
| Order creation | Create order with valid line items | Order has ID, line items, and correct total |
| State | New order is in pending-payment state | Order carries `PENDING_PAYMENT` status |
| Payment | Payment gateway confirms success | Order transitions to `PAID` |
| Payment | Payment gateway declines | Order is not marked `PAID` and records appropriate result |

The list above turns a broad requirement into verifiable outcomes. The team can start with the smallest rule, such as rejecting an empty cart, then expand step by step. When order creation tests need inventory or the payment gateway, test doubles can be used to control responses from those dependencies.

### Ordering Execution

The order in the test list can be based on value and risk:

1. Start with a core rule that is easy to verify and has few dependencies, such as rejecting an empty cart.
2. Add data validation and line-item boundary conditions.
3. Verify critical business decisions such as inventory and totals.
4. Confirm order creation and initial state.
5. Add outcomes from dependencies such as payment success, rejection, timeout, or invalid response when they are within scope.

This is a suggested order, not a mandatory sequence. If the highest risk lies in payment correctness or inventory synchronization, move those behaviors up early once dependency contracts are clarified. Do not let an unanswered dependency step block other independent steps.

## 5. Creating a Test List from a Business Story

You can follow this process:

1. **Restate the goal:** summarize what outcome the user wants to achieve and the business reason.
2. **Identify boundaries:** find responsible components, inputs, states, and affecting dependencies.
3. **List the main path:** record the steps that must occur in the success case.
4. **List branches and exceptions:** add rejection conditions, dependency failures, boundary data, and invalid states.
5. **Write observable outcomes:** replace vague phrases like "handle properly" with specific states, values, or interactions.
6. **Check open questions:** mark unconfirmed items and find the authoritative person or source to answer them.
7. **Prioritize:** sort by value, risk, dependencies, and ability to produce early feedback.
8. **Update continuously:** after each test or as domain understanding grows, add, edit, or merge items as appropriate and note the reason for changes.

A test list is not a frozen contract. It is a working tool helping the team see the understood scope and missing parts. When an item is implemented and has a stable test, mark it done; if a new case is discovered, add a new item rather than quietly inflating an old test until it becomes overly complex.

## 6. From Test List to JUnit Tests

Suppose the first rule in the ordering example is that an empty cart cannot create an order. We can turn that item into a simple test. The example below uses illustrative class names; actual constructors and APIs depend on the application design.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderServiceTest {
    private final OrderService orderService = new OrderService();

    @Test
    void rejectsAnEmptyCart() {
        Cart emptyCart = new Cart();

        OrderResult result = orderService.placeOrder(emptyCart);

        assertTrue(result.isRejected());
        assertEquals("CART_EMPTY", result.errorCode());
    }
}
```

This test focuses on one behavior: an empty cart is rejected. It does not need to check the payment gateway or mail service because those components are unrelated to the outcome being verified. If the system's API uses exceptions instead of `OrderResult`, assertions should match the actual contract.

Next, add the item checking invalid quantities. Since this is the same validation rule, parameterized JUnit tests can verify multiple values:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class CartLineTest {
    @ParameterizedTest
    @ValueSource(ints = {0, -1, -5})
    void rejectsNonPositiveQuantity(int quantity) {
        assertThrows(
            IllegalArgumentException.class,
            () -> new CartLine("SKU-001", quantity)
        );
    }
}
```

Here, three data sets test the same rule: quantity must be positive. If a value has different business behavior, such as quantity exceeding the maximum limit, create a separate item and describe its separate outcome instead of lumping everything into one parameterized test just because they share the same data type.

### Testing Behavior with Dependencies

When testing order creation, `OrderService` may need `InventoryGateway` to query remaining quantities. Using a stub helps the test focus on the SUT's response:

```java
@Test
void rejectsOrderWhenRequestedQuantityExceedsStock() {
    InventoryGateway inventory = sku -> 2;
    OrderService service = new OrderService(inventory);
    Cart cart = cartWithItem("SKU-001", 3);

    OrderResult result = service.placeOrder(cart);

    assertTrue(result.isRejected());
    assertEquals("INSUFFICIENT_STOCK", result.errorCode());
}
```

The stub in the example always returns stock of two so the test can verify a request for three items. By controlling the response, the test can verify rejection behavior without connecting to a real database or inventory service. In real code, use proper interfaces and fixtures; this short example only illustrates the dependency boundary.

There is no need to mock every internal method. Only replace dependencies at boundaries when doing so helps control data, errors, or external interactions. Tests should prioritize asserting observable business outcomes so internal refactoring does not break tests when the contract remains unchanged.

## 7. Keeping Each Step Small Yet Meaningful

Decomposing too little produces large, slow, hard-to-diagnose tests. Decomposing too much creates fragmented tests that repeat the same rule or couple tightly to implementation structure. Balance this by considering:

- **Split when rules differ:** if input or expected outcome changes based on a business condition, consider a separate item.
- **Merge when only data varies for the same rule:** if multiple values test the same behavior, use a parameterized test instead of copying near-identical tests.
- **Keep meaningful error outcomes separate:** declined payment, timeout, and malformed response may require different behavior; do not merge them if handling differs.
- **Do not split by internal methods:** a small method does not automatically correspond to a business behavior. Tests should protect the observable contract.
- **Keep execution time appropriate:** unit tests should be fast; integration checks can run in a separate layer if they need infrastructure or longer execution time.

A failing test should point clearly enough to what needs fixing. If a test has too many setup steps or many assertions for unrelated rules, review the boundaries. If a test only verifies that a getter returns the exact field just assigned without protecting any rule, it may not provide much value.

## 8. Prioritizing and Managing Test List Status

Items do not have to be implemented in the order they were discovered. You can use the following criteria to prioritize:

| Criterion | Question to Help Order |
|---|---|
| Business value | Is this behavior important to the user's main flow? |
| Risk | If wrong, what is the consequence to data, money, security, or user experience? |
| Dependencies | Can it be verified immediately with deterministic data or must it wait for an external system? |
| Learning potential | Does this test help clarify an important contract or technical risk? |
| Feedback cost | Can it be written and run quickly to confirm a small part of the requirement? |

Each item's status can be recorded as **Not Started**, **In Progress**, **Passing**, **Awaiting Confirmation**, or **Superseded**. Awaiting status should state the question and who needs to respond. Passing status should link to the corresponding test or run evidence. If a rule changes, re-evaluate related items and dependent tests.

Example execution list for the ordering flow:

| Order | Item | Priority | Illustrative Status |
|---:|---|---|---|
| 1 | Reject empty cart | High | Passing |
| 2 | Reject invalid quantity | High | In Progress |
| 3 | Reject when inventory is insufficient | High | Not Started |
| 4 | Create order with accurate total | High | Not Started |
| 5 | New order in pending-payment state | High | Not Started |
| 6 | Handle successful payment result | High | Awaiting integration contract |
| 7 | Handle declined payment or timeout | High | Awaiting rule confirmation |

Statuses in the table only illustrate how to track progress. Projects should update them based on real progress and link each item to the corresponding issue, test, or document.

## 9. Connecting to the Red–Green–Refactor Cycle

The test list provides input for TDD cycles. For each item:

1. **Choose one behavior:** pick a high-priority item that is clear enough and testable.
2. **Red:** write a test expressing the condition and expected outcome; run the test to confirm it fails because the behavior is not yet supported.
3. **Green:** write the smallest amount of code to make the test pass. Rerun the new test and related tests.
4. **Refactor:** improve production or test code structure while preserving verified behavior. Rerun tests.
5. **Update the list:** mark the item complete, add new cases if discovered, then choose the next item.

If a test is red due to compilation errors, misconfiguration, or bad data setup, that is not good evidence that the behavior to implement is missing. Fix the test issue first, then rerun to observe a meaningful failure. If a new test turns an old test red, that may signal a regression or an old assumption that needs review.

When an item depends on an external service, test doubles can help verify the SUT's logic quickly. Afterward, integration tests confirm the actual contract between components. The two test levels complement each other: unit tests confirm behavior under controlled conditions, while integration tests check real coordination.

## 10. Common Mistakes When Splitting Behaviors

| Mistake | Symptom | How to Improve |
|---|---|---|
| Only one test for the whole feature | Test has many steps and many dependencies | Split by rules and observable outcomes |
| Splitting by line or method | Many tests do not protect business rules | Review the external contract and test goal |
| Skipping error branches | Only happy paths exist | Add invalid data, rejections, and meaningful dependency errors |
| Generating all input combinations | Test list is long, repetitive, and hard to maintain | Use equivalence partitioning, boundary values, and risk to select cases |
| Not recording expected outcomes | Vague test items like "process order" | Describe the state, value, or interaction that must be observed |
| Putting unconfirmed assumptions into tests | Expected outcomes change once business rules are clarified | Record open questions and wait for an authoritative decision |
| Tests depend on real services at every step | TDD loop is slow and unstable | Use test doubles in unit tests; reserve integration tests for boundaries needing confirmation |
| Failing to update the test list | Completed items repeat or new items are missed | Update status after each cycle and note reasons for changes |

## 11. Checklist for Evaluating a Test List

- [ ] The large requirement has been split into behaviors or scenarios with clear goals.
- [ ] Each item describes the initial condition, action, and observable outcome.
- [ ] Important business branches, states, and edge cases have been considered.
- [ ] Each item can be verified without implementing the entire feature.
- [ ] Dependencies needing control are identified; test doubles are used at appropriate boundaries.
- [ ] Unconfirmed questions are marked and linked to the person who needs to answer them.
- [ ] The test list is prioritized by value, risk, and ability to give early feedback.
- [ ] Multiple data sets for the same rule are grouped appropriately, e.g., using parameterized tests.
- [ ] Each completed item has a corresponding test or verification evidence.
- [ ] The list is updated when new rules, new answers, or requirement changes occur.

Breaking large behaviors into independently verifiable steps keeps TDD focused on meaningful rules. With a clear test list, the team can write small tests, receive fast feedback from JUnit, control dependencies with test doubles, and expand coverage according to risk. As a result, each Red–Green–Refactor cycle has a concrete goal and development progress is easier to track.
