# Turning Requirements into Observable and Verifiable Behaviors

In Test-Driven Development (TDD), the first test begins with a clearly understood requirement. Requirements often appear as user stories, business rules, acceptance criteria, or process descriptions. While these descriptions are useful for communication, they are usually not precise enough to write a test with an unambiguous outcome. We need to turn them into **observable and verifiable behaviors**: determining who performs what action, under what conditions, what result the system must produce, and which cases must be handled differently.

Behavior analysis bridges the gap between business needs and test examples. If this step is skipped, the team can easily end up writing tests based on guesswork, testing implementation details, or missing edge cases. When behaviors are described using concrete examples, tests can serve as living specifications: readers understand the rules, developers can implement them incrementally, and the whole team can detect when a change breaks the contract.

## Learning Objectives

After this lesson, you will be able to:

- Analyze requirements to identify actors, conditions, business rules, and expected outcomes.
- Turn general descriptions into small behaviors observable across system boundaries.
- Clarify preconditions, main flows, alternative flows, and error outcomes.
- Use examples, decision tables, equivalence partitioning, and boundary value analysis to select test scenarios.
- Write acceptance criteria in the Given–When–Then structure and translate them into JUnit tests.
- Maintain traceability between requirements, behaviors, tests, and code changes within the Red–Green–Refactor cycle.

## 1. Why Analyze Requirements Before Writing Tests?

A requirement like “A customer can cancel an order before it is delivered” sounds clear, yet still leaves many open questions:

- Does “customer” mean only the order owner or any logged-in user?
- Can orders in `PENDING`, `CONFIRMED`, or `PACKING` status be cancelled?
- When cancellation succeeds, does the system only update the status or must it also issue a refund and send a notification?
- If the order transitions to `SHIPPED` while the customer submits the cancellation request, what outcome is acceptable?
- If a cancellation request is sent twice, does the second call return the current status or report an error?

If each person picks their own answer, code and tests will reflect different assumptions. The tests might pass while still failing to meet the real need. Behavior analysis helps uncover these gaps before they turn into debates during code review or defects after release.

A requirement can be considered clear enough to test when the team has identified:

1. **Actor:** who or which component initiates the action?
2. **Trigger:** what operation, event, or condition starts the behavior?
3. **Context:** what relevant data and state exist at that moment?
4. **Rule:** which conditions determine how the system processes the request?
5. **Observable outcome:** what does the caller or an external system observe?
6. **Exceptions:** when conditions are not satisfied, how must the system respond?

Not every requirement needs a lengthy description. The goal is to clarify details that could alter the outcome or how the behavior is tested.

## 2. Finding Behaviors in a Requirement

Read the requirement and highlight the parts that carry behavioral meaning. A useful technique is to break sentences down into actor, action, conditions, and outcomes.

Example initial requirement:

> The order owner can cancel an order when it has not been delivered yet. Upon successful cancellation, the order transitions to the cancelled status.

This can be decomposed as follows:

| Component | Details to determine |
|---|---|
| Actor | Customer who owns the order |
| Action | Submit a cancellation request |
| Authorization condition | The requester must be the order owner |
| State condition | The order is not yet in delivered or cancelled status |
| Success outcome | Order status becomes `CANCELLED` |
| Failure outcome | The system rejects the request and preserves the current status |

This breakdown shows that “not been delivered yet” may still be imprecise: can an order that is being packed or in transit be cancelled? We also need to determine how to respond when the requester does not own the order. Such questions should be confirmed with the product owner or someone who understands the business rules; developers should not turn assumptions into contracts on their own.

### Distinguishing Actions from Outcomes

Verbs in a requirement often point to actions: create, update, cancel, confirm, pay, search. Nouns and states often point to the data to observe: order, balance, access permissions, payment status. However, a user's UI interaction is not always the system outcome.

For example, “the user clicks the Cancel button” only describes a UI interaction. The business behavior to verify might be “an order in a cancellable status transitions to `CANCELLED` when the request is valid”. A unit test for this rule does not need to check the button's color or its position on the screen. Separate UI tests can verify that the button is displayed and clickable under the appropriate conditions.

### Defining the Observation Boundary

Ask who needs to know the result and where they can observe it. A behavior can be observed through:

- A return value or response sent back to the caller.
- A new state readable via an API or valid query.
- An event or message sent to another component.
- Meaningful side effects such as persisting data, creating a transaction, or sending a notification.
- A specified error when conditions are invalid.

Choose evidence tied directly to the contract. For example, to verify successful order cancellation, you can check the order status after the operation. There is no need to verify the name of an internal helper method being called or how many times a private function runs.

## 3. Clarifying Conditions and Business Rules

Words such as “valid”, “fast”, “recent”, “eligible”, “not delivered”, or “on time” often hide multiple interpretations. Convert them into evaluable conditions.

| Vague phrasing | Questions to clarify | Verifiable rule form |
|---|---|---|
| Large orders get free shipping | Larger than what? Is the exact threshold included? | Total amount of 500,000 VND or more gets free shipping |
| User enters a valid password | What length, characters, and policies apply? | Password has at least 12 characters and satisfies agreed rules |
| Order is cancelled before delivery | Which statuses count as before delivery? | Only `PENDING` and `CONFIRMED` are allowed to cancel |
| Responds within a short time | What is the maximum time and measurement point? | API responds within 2 seconds under specified load conditions |
| Recently active user | How is the window measured and from what reference point? | User has activity within the last 30 days in UTC |

The values in the last column are only examples of how to clarify rules. The team must confirm them against actual requirements before treating them as official rules.

For each rule, explicitly specify:

- Input conditions and units of measurement.
- Comparison operators: greater than, greater than or equal to, before, after, equal to.
- Reference timestamps and time zones if relevant.
- Default values or how missing data is handled.
- Priority order if multiple rules apply simultaneously.
- Response when the rule is not satisfied.

### Using Questions to Uncover Gaps

When reading a requirement, ask questions across the following categories:

1. **Who?** Who has permission to perform this? Are there roles or ownership rules involved?
2. **When?** What event starts it? Which states allow or prevent the action?
3. **With what data?** What are the required fields, valid values, limits, and formats?
4. **What happens?** What return value, state, event, or effect must occur?
5. **What if it fails?** Does the system return an error, reject, retry, or preserve state?
6. **What if repeated?** Does resending the same request produce additional side effects?
7. **What if concurrent?** What rule governs two competing operations?

You do not need to answer every question for every requirement. Focus on answers that change the behavior or risk profile of the feature.

## 4. Breaking Requirements into Small Behaviors

A single user story often contains multiple behaviors. If you lump them all into one large test, it becomes hard to tell which rule was violated when it fails. Split them by independent business outcome or by conditions that lead to different outcomes.

For the order cancellation example, once the policy is confirmed as follows:

- Only the order owner can request cancellation.
- Orders in `PENDING` or `CONFIRMED` status can be cancelled.
- Orders in `SHIPPED`, `DELIVERED`, or `CANCELLED` status cannot be cancelled again.
- When the request is valid, status changes to `CANCELLED`.
- When the request is invalid, status remains unchanged.

We can split it into the following behaviors:

| Behavior | Condition | Observable outcome |
|---|---|---|
| Owner cancels pending order | Requester is owner, status `PENDING` | Status becomes `CANCELLED` |
| Owner cancels confirmed order | Requester is owner, status `CONFIRMED` | Status becomes `CANCELLED` |
| Another user requests cancellation | Requester is not owner | Request is rejected, status remains unchanged |
| Cancel shipped order | Status `SHIPPED` | Request is rejected, status remains unchanged |
| Cancel delivered order | Status `DELIVERED` | Request is rejected, status remains unchanged |
| Cancel already cancelled order | Status `CANCELLED` | Request is rejected or returns an idempotent result per chosen policy |

The last behavior reveals a decision point: is a repeated operation an error or an idempotent success? If the system chooses idempotency, a subsequent call produces no additional side effects and may return `CANCELLED` status. If it chooses rejection, the response type must be defined. Whichever approach is chosen, document it clearly before creating tests.

A small behavior does not mean a test may only have a single assertion. A test can verify multiple related outcomes of the same rule, as long as its purpose and failure condition remain clear.

## 5. Turning Behaviors into Concrete Examples

Examples are how you check whether a description is clear enough. For each behavior, record three parts:

- **Context:** data and state before the operation.
- **Event:** the action being performed.
- **Outcome:** what is observed after the operation.

The Given–When–Then structure expresses these three parts:

- **Given** — A precondition state or setup.
- **When** — When an action or event occurs.
- **Then** — Then the system produces an observable outcome.

Example for order cancellation behavior:

```gherkin
Scenario: Owner cancels a pending order
  Given order ORD-101 belongs to customer CUS-7
    And the order is in PENDING status
  When customer CUS-7 sends a cancellation request for ORD-101
  Then the cancellation request is accepted
    And the order status is CANCELLED
```

Example for rejection:

```gherkin
Scenario: Non-owner requests order cancellation
  Given order ORD-101 belongs to customer CUS-7
    And the order is in CONFIRMED status
  When customer CUS-9 sends a cancellation request for ORD-101
  Then the request is rejected
    And the order status remains CONFIRMED
```

A scenario should describe a single easy-to-understand outcome. Avoid combining multiple unrelated actions into one scenario or writing `Then` steps like “the system calls the `cancelInternal()` method”. That method name is an implementation detail; state and response are the behaviors to verify.

### Writing Good Acceptance Criteria

Acceptance criteria should be specific, observable, and unambiguously pass/fail. Compare these two styles:

| Not verifiable enough | Verifiable |
|---|---|
| System handles order cancellation properly | When the owner cancels a `PENDING` order, the response succeeds and the status becomes `CANCELLED` |
| Do not allow cancelling delivered orders | When the order is in `DELIVERED` status, the cancellation request is rejected and the status does not change |
| Show appropriate error | When the requester is not the owner, the API returns the defined error code and does not expose order data |

Criteria do not necessarily need to specify HTTP codes or JSON structures if those are not business-level decisions yet. However, when testing an API, the communication contract must clearly define those values at the appropriate layer.

## 6. Selecting Scenarios Using Equivalence Partitioning and Boundary Values

You cannot test every possible input. Group inputs that are processed under the same rule into **equivalence partitions**, then select a few representatives. Add values right next to boundaries because defects frequently appear there.

For order cancellation, the partitions might be:

- Requester is the owner and status allows cancellation.
- Requester is the owner but status does not allow cancellation.
- Requester is not the owner.
- Order does not exist or identifier data is invalid.

For numeric rules, such as a maximum order limit of 10 items, the critical points are 9, 10, and 11. For deadlines, examine moments just before the deadline, right at the deadline, and just after the deadline. Do not only test a single value in the middle of the valid range.

| Technique | Question | Example |
|---|---|---|
| Equivalence partitioning | Which inputs follow the same processing rule? | Order owner vs. non-owner |
| Boundary values | What happens near the limits? | 9, 10, and 11 items when the limit is 10 |
| Decision table | What outcomes result from combining multiple conditions? | Role, ownership, and order status |
| State transitions | Which operations are allowed from each state? | `PENDING` to `CANCELLED`; `SHIPPED` cannot be cancelled |

### Decision Tables

Decision tables are useful when a behavior depends on multiple conditions. With the confirmed cancellation policy, it can be represented simply:

| Is owner? | Cancellable status? | Outcome |
|---|---|---|
| Yes | Yes | Accept cancellation |
| Yes | No | Reject cancellation |
| No | Yes | Reject cancellation |
| No | No | Reject cancellation |

The table makes it clear that both conditions must be true to accept. If other conditions exist, such as a cancellation window, payment status, or order type, add columns and inspect meaningful combinations. Combinations with identical outcomes can be collapsed when rules permit, while keeping cases that carry distinct risks.

### State Transition Tables

For objects with a lifecycle, list the initial state, event, and resulting state:

| Initial state | Cancellation request event | Resulting state | Outcome |
|---|---|---|---|
| `PENDING` | Owner requests | `CANCELLED` | Accepted |
| `CONFIRMED` | Owner requests | `CANCELLED` | Accepted |
| `SHIPPED` | Owner requests | `SHIPPED` | Rejected |
| `DELIVERED` | Owner requests | `DELIVERED` | Rejected |
| `CANCELLED` | Owner requests | `CANCELLED` | Per repeat-call policy |

This table clarifies both valid state transitions and states that must remain unchanged. It also suggests a test suite organized by state transition rather than testing only a single happy path.

## 7. From Examples to JUnit Tests in TDD

Once examples are agreed upon, turn them into runnable tests. We start with a small slice of the policy: the owner can cancel a pending order and the resulting status is `CANCELLED`.

### Red — Write the Test First

Suppose the domain has an `Order` with an order ID, owner, and status. The first test describes the observable behavior through public state:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class OrderCancellationTest {
    @Test
    void ownerCanCancelPendingOrder() {
        Order order = new Order("ORD-101", "CUS-7", OrderStatus.PENDING);

        order.cancel("CUS-7");

        assertEquals(OrderStatus.CANCELLED, order.getStatus());
    }
}
```

Run the test and observe it fail because the behavior is not yet implemented. If the class or method does not exist yet, create a minimal skeleton so the test compiles, then run it again. A meaningful red failure means the test executed and detected that the result does not yet meet the requirement; syntax errors or missing dependencies do not substitute for that signal.

### Green — Implement the Minimal Rule

A simple domain implementation might look like this:

```java
enum OrderStatus {
    PENDING,
    CONFIRMED,
    SHIPPED,
    DELIVERED,
    CANCELLED
}

public class Order {
    private final String id;
    private final String ownerId;
    private OrderStatus status;

    public Order(String id, String ownerId, OrderStatus status) {
        this.id = id;
        this.ownerId = ownerId;
        this.status = status;
    }

    public void cancel(String requesterId) {
        if (!ownerId.equals(requesterId)) {
            throw new IllegalArgumentException("Requester is not the order owner");
        }

        if (status != OrderStatus.PENDING && status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("Order cannot be cancelled in this state");
        }

        status = OrderStatus.CANCELLED;
    }

    public OrderStatus getStatus() {
        return status;
    }
}
```

This code illustrates a specific policy: only the order owner may cancel, and only `PENDING` and `CONFIRMED` statuses are accepted. The exception types in this example are a choice of the illustrative domain contract; a real API might translate them into HTTP responses or dedicated business result types.

### Adding Tests for Important Branches

After the first test is green, add the remaining examples from the decision table:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class OrderCancellationRulesTest {
    @Test
    void rejectsCancellationBySomeoneWhoIsNotTheOwner() {
        Order order = new Order("ORD-101", "CUS-7", OrderStatus.PENDING);

        assertThrows(IllegalArgumentException.class, () -> order.cancel("CUS-9"));
        assertEquals(OrderStatus.PENDING, order.getStatus());
    }

    @Test
    void rejectsCancellationAfterOrderHasShipped() {
        Order order = new Order("ORD-101", "CUS-7", OrderStatus.SHIPPED);

        assertThrows(IllegalStateException.class, () -> order.cancel("CUS-7"));
        assertEquals(OrderStatus.SHIPPED, order.getStatus());
    }

    @Test
    void allowsOwnerToCancelConfirmedOrder() {
        Order order = new Order("ORD-101", "CUS-7", OrderStatus.CONFIRMED);

        order.cancel("CUS-7");

        assertEquals(OrderStatus.CANCELLED, order.getStatus());
    }
}
```

These tests verify both success outcomes and that the status remains unchanged when rejected. They do not inspect private fields or internal method call order. If the team decides that repeated cancellation requests must be idempotent, add a separate example for the second call and adjust the contract before changing the implementation.

### Refactor — Preserve Agreed Behaviors

When all relevant tests are green, you can improve the design: extract the status rule into a domain method, introduce a clearer result type instead of generic exceptions, or move the authorization check out of the entity if architecture demands it. After each change, rerun the tests to confirm that the agreed behaviors still hold.

Do not tie tests to a class name or code structure just because the current example uses `Order`. If the rule is later moved to `OrderCancellationService`, behavior tests should still describe the same contract across the appropriate boundary.

## 8. Testing Behaviors with External Dependencies

A requirement may produce multiple effects: saving an order, issuing a refund, sending an email, or publishing an event. Analyze which effects are part of the contract and test at the appropriate scope.

For example, if the policy states “cancelling a paid order must create a refund request”, the observable behavior is not just the order status. You may need to verify that the refund gateway receives the correct transaction ID and amount. In unit tests for an orchestration service, use a stub to simulate payment gateway responses and a mock to verify the refund request if dispatching that request is a key part of the contract.

For each dependency, ask:

- Does the return value from the dependency affect the behavior being tested?
- Which interactions carry business meaning and need to be verified?
- Can a fake or stub be used to create repeatable conditions?
- Which integration tests are needed to verify the contract with the real system?

Do not mock every internal call. Only verify interactions when a consumer or external system cares about that side effect. Otherwise, prefer asserting on observable outcomes so tests remain less coupled to code organization.

## 9. Maintaining Traceability Between Requirements and Tests

As the number of behaviors grows, the team needs to know which tests protect which rules. A small traceability table can help:

| Requirement ID | Behavior | Test example |
|---|---|---|
| ORD-CAN-01 | Owner cancels pending order | `ownerCanCancelPendingOrder` |
| ORD-CAN-02 | Owner cancels confirmed order | `allowsOwnerToCancelConfirmedOrder` |
| ORD-CAN-03 | Non-owner cannot cancel | `rejectsCancellationBySomeoneWhoIsNotTheOwner` |
| ORD-CAN-04 | Shipped order cannot be cancelled | `rejectsCancellationAfterOrderHasShipped` |

Test names should state conditions and outcomes so readers can understand their intent directly in a JUnit report. If a requirement changes, a traceability table helps locate which examples need review. It does not replace reading the tests, but it reduces the risk of overlooking a rule when updating a feature.

When a test fails, its name, input data, and assertions should answer: which behavior is no longer true? If a test is merely named `testCancel2` or bundles unrelated scenarios together, diagnosis becomes much harder.

## 10. Common Mistakes When Turning Requirements into Tests

- **Guessing instead of confirming:** picking a policy for an ambiguous term and treating it as a requirement. Record the question and confirm it with someone who holds business authority.
- **Testing UI instead of rules:** verifying that a button was clicked without checking the business outcome. Choose the boundary suited to the behavior.
- **Testing only the happy path:** skipping authorization, invalid states, boundary data, and repeated operations. Use decision tables and state transitions to uncover branches.
- **Bundling too many behaviors:** one test checking permissions, status, refunds, and email all at once. Split by meaningful outcome so failures are easy to pinpoint.
- **Expectations coupled to implementation:** computing the expected value using the same algorithm as production code. Derive expected values from rules or independent examples.
- **Asserting internal details:** checking private methods, helper call counts, or collection structures outside the contract. Assert on external outcomes.
- **Ignoring time and concurrency:** relying on system time or assuming two operations cannot happen simultaneously. Define reference timestamps, ordering, and conflict rules when they matter.
- **Leaving acceptance criteria undecidable:** using words like “fast”, “pretty”, or “user-friendly” without measurements or examples. Define observable criteria at the appropriate layer.

## 11. Checklist Before Writing the First Test

Before starting the Red–Green–Refactor cycle, confirm:

- [ ] The actor and triggering action have been identified.
- [ ] Input data and initial state are clear.
- [ ] Ambiguous terms and key business rules have been clarified.
- [ ] Success outcomes can be observed across a specific boundary.
- [ ] Behavior for invalid authorization, data, or state has been described.
- [ ] Boundary values, partitions, and state transitions worth testing have been selected.
- [ ] Effects on external dependencies and how to test them have been defined.
- [ ] Each example has clear context, action, and expected outcome.
- [ ] Test names describe behavior rather than implementation details.
- [ ] Test expectations derive from agreed requirements.

Once these are clear, write the first test and run it to get the Red signal. Let the example guide the minimal code needed, then refactor while preserving the confirmed behaviors. Thorough requirement analysis makes tests meaningful to both business stakeholders and developers, while enabling TDD to provide fast, reliable feedback throughout software evolution.
