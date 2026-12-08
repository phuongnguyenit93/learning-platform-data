# Turning Business Examples into Executable Acceptance Criteria

In Domain-Driven Design (DDD), a domain model is shaped through continuous collaboration between domain experts and the development team. Statements like "a valid order can be confirmed" or "loyal customers receive discounts" are usually starting points, not rules clear enough for implementation. To turn that understanding into reliable software, the team needs to clarify concrete examples, determine preconditions and expected outcomes, and then convert them into acceptance criteria that can be verified automatically.

Acceptance criteria describe the behavior a feature must exhibit to be considered as meeting business needs. When criteria are written as clear, executable examples, they become a living specification: experts can read them to confirm meaning, developers can use them to guide design, and the test suite can run them to detect regressions or discrepancies.

This lesson explains how to discover examples with experts, organize rules using Example Mapping and decision tables, express them using Given–When–Then, and then implement them as domain tests and executable acceptance tests. The running example is confirming an order in the Sales Context. The policies in the example are assumed for illustration; when applying this to a real domain, the team must verify them with an authorized business stakeholder.

## 1. What Are Acceptance Criteria?

### 1.1. Describing Observable Outcomes

Acceptance criteria describe what a user or related system can observe when an action occurs.

A vague example:

> A buyer can confirm a valid order.

This sentence does not explain:
- What data does a valid order need to have?
- How is an order with no order lines handled?
- Is the order value calculated from current prices or locked-in prices?
- Is confirming an already confirmed order allowed?
- If confirmation fails, does the state change?

A clearer criterion:

> Given a Draft order with a buyer and at least one valid order line, when the buyer confirms the order, the system transitions the order to Confirmed, preserves the locked-in price snapshots, and records a SalesOrderConfirmed event.

This criterion identifies the precondition, action, and outcome. It can be translated into an automated test.

### 1.2. Distinguishing Requirements, Rules, and Acceptance Criteria

| Concept | Role | Example |
|---|---|---|
| Requirement | The need or goal to be achieved | A buyer needs to confirm an order |
| Business rule | A rule deciding what is allowed or must happen | Only Draft orders can be confirmed |
| Acceptance criterion | A specific condition proving a feature satisfies a rule | When confirming a Draft order with at least one valid line, the status transitions to Confirmed |
| Acceptance test | A test executing one or more criteria | A test invokes the use case and verifies the status and recorded event |

A requirement can have multiple business rules. Each rule may need multiple examples and acceptance criteria. An acceptance test can verify a single criterion or a group of related criteria.

### 1.3. Good Criteria Must Be Clear and Verifiable

A useful acceptance criterion typically has these characteristics:

- Has specific input preconditions.
- States the triggering action or event.
- States the observable outcome.
- Avoids vague terms like "reasonable", "fast", or "complete" unless defined.
- Can clearly distinguish passing and failing cases.
- Uses terms agreed upon in the domain language.
- Does not prescribe implementation details unless that is a business requirement.

Acceptance criteria should not require the system to call a specific private method, use a specific framework, or create an exact number of internal objects. Those are design decisions, unless they represent a meaningful operational commitment.

## 2. Discovering Examples with Domain Experts

### 2.1. Start with a Concrete Scenario

Instead of asking "how does the order confirmation process work?", ask for a realistic example:

- How is a normal order confirmed?
- What data already exists before confirmation?
- Who has permission to perform it?
- What does the system change after confirmation?
- Are there cases that look normal but must be handled differently?

Concrete examples bring hidden assumptions to light. An expert might say that an order without lines cannot be confirmed, or that a confirmed order's prices cannot be edited. These details might not surface in an initial high-level description.

### 2.2. Ask About Exception Cases

After the happy path, look for edge cases:

- What if the order has no lines?
- What if a line has quantity equal to 0?
- What if the buyer has not been assigned yet?
- What if a line's price has a different currency from the order total?
- What if two confirmation requests arrive almost simultaneously?
- What if the user resends the request because they did not receive a response?

Not every exception needs to be solved immediately, but unanswered questions must be recorded. Do not turn the development team's guesses into official policy.

### 2.3. Distinguish Examples from Rules

An example shows what happens in one situation. A rule explains why that outcome is right and which cases it applies to.

For example:
- Example: an order with two lines and a total of 250,000 VND is confirmed.
- The rule might be: a Draft order with at least one valid line is confirmed, and the total is calculated from quantity multiplied by the locked-in unit price.

If you only record the 250,000 VND example without extracting the rule, the development team can easily hard-code a specific case. Conversely, if you only record a general rule without examples, stakeholders may interpret its application differently.

### 2.4. Use Counterexamples to Test Understanding

A counterexample is a situation showing that the current assumption might be wrong.

If the team assumes "a confirmed order does not change", ask:
- Is changing the shipping address allowed?
- Is adding a note allowed?
- Is changing the recipient while keeping the commercial commitment unchanged allowed?
- Is there a separate order amendment process?

The answers may show a need to distinguish immutable transaction data from updatable operational information. Counterexamples prevent the model from being oversimplified.

## 3. Facilitating Clarification Sessions with Example Mapping

### 3.1. What Is Example Mapping?

Example Mapping is a collaborative technique for exploring requirements using four groups of information:

- **Story**: the story or feature under discussion.
- **Rules**: the rules governing the feature.
- **Examples**: concrete examples illustrating each rule.
- **Questions**: unanswered questions.

This structure keeps discussions focused on behavior and ambiguities rather than starting with class or database design.

### 3.2. Example Mapping Sample for Order Confirmation

~~~text
STORY
Buyer confirms a Sales Order

RULE 1
Only Draft orders can be confirmed
  EXAMPLE: Draft order with valid lines -> Confirmed
  EXAMPLE: Already Confirmed order -> cannot confirm again

RULE 2
Order must have at least one valid line
  EXAMPLE: Empty order -> rejected
  EXAMPLE: Line with quantity = 0 -> rejected

RULE 3
Total amount uses locked-in quantity and unit price
  EXAMPLE: 2 x 100,000 + 1 x 50,000 -> 250,000

QUESTIONS
If the buyer is blocked, can the order be confirmed?
Do we need to check inventory immediately in Sales Context?
If two confirmation commands arrive concurrently, what result should be returned?
~~~

The questions at the end should not be filled in with assumptions. An authorized stakeholder needs to answer them before turning them into official rules.

### 3.3. When Should a Story Be Split?

If a story has too many rules or too many questions, it may be describing multiple distinct behaviors.

For example, "confirm order and deliver" might include:
- Confirming the sales commitment.
- Requesting stock reservation.
- Allocating warehouse inventory.
- Creating a shipment batch.
- Tracking delivery.

These behaviors may belong to multiple Bounded Contexts and have different lifecycles. Split them into stories with observable outcomes and clear business owners.

### 3.4. Record Unresolved Questions

Each question should have an owner and a due date for an answer. Do not turn an open question into an implicit condition in code.

If a question does not affect the part currently being implemented, it can be deferred out of the current scope. If it determines core behavior, it needs to be clarified before finalizing acceptance criteria.

## 4. Turning Rules into a Decision Table

### 4.1. List Conditions and Outcomes

A decision table makes combinations of conditions and corresponding actions visible. For the order confirmation example, assume the policy is:

- Only Draft orders can be confirmed.
- The order must have a buyer.
- The order must have at least one line.
- Each line must have a positive quantity and a non-negative unit price.
- All monetary amounts must share the same currency.

| Status | Has buyer | Has lines | Line data valid | Outcome |
|---|---|---|---|---|
| Draft | Yes | Yes | Yes | Confirm |
| Draft | No | Yes | Yes | Reject: missing buyer |
| Draft | Yes | No | — | Reject: empty order |
| Draft | Yes | Yes | No | Reject: invalid order line |
| Confirmed | Yes | Yes | Yes | Reject: status not allowed |

A dash indicates the condition no longer matters because a preceding condition already determined the outcome. Error precedence must be agreed upon if the API only returns the first error.

### 4.2. Check Table Completeness

For each condition, ask:
- Can this condition be true or false in practice?
- Are any combinations uncovered?
- Can two rules fail at the same time?
- If they fail together, which outcome takes precedence?
- Are there any permitted exception cases?

It is not always necessary to generate every combination if the count is too large. Risk analysis, decision tables, or pairwise testing can be used to select an appropriate set of cases.

### 4.3. Distinguish Business Rules from Technical Validation

A malformed ID string may be a validation error at the API boundary. A Draft order without lines is a violation of a business condition upon confirmation.

The two types of errors can be presented differently:
- Protocol error or invalid input data.
- Business rejection because the state or condition does not allow the action.

Separating them clearly helps the caller know whether to fix the request, display a business reason, or retry.

## 5. Writing Criteria with Given–When–Then

### 5.1. Basic Structure

Given–When–Then consists of:

- **Given**: initial context and preconditions.
- **When**: the triggered action or event.
- **Then**: observable expected outcomes.

Example:

~~~text
Given a Sales Order in Draft status
And the order has a buyer and at least one valid line
When the buyer confirms the order
Then the order status becomes Confirmed
And the total amount equals the sum of the line totals
~~~

This structure allows both experts and developers to read the same scenario.

### 5.2. A Scenario Should Focus on One Behavior

Avoid writing a single scenario that confirms an order, processes payment, allocates inventory, and sends an email. If there are multiple independent outcomes, split them into separate scenarios or features.

One scenario can verify multiple outcomes belonging to the same behavior, such as the status being updated and an event being recorded when confirming an order.

### 5.3. Given Should Describe Business State

Given should express context in the domain language, for example:
- A Draft order with a buyer.
- An active contract.
- An account with sufficient available balance.

Avoid describing technical data setup details like "insert a row into the orders table" in the business specification. Those details belong in test fixtures or test setup.

### 5.4. When Should Describe One Clear Action

When usually has one main action:
- The buyer confirms the order.
- A staff member approves the refund.
- The system records delivery.
- The customer submits a cancellation request.

If a scenario has multiple independent When clauses, consider splitting it or describing a multi-step process with clear intermediate states.

### 5.5. Then Must Verify Outcomes, Not Repeat the Action

Then should not state "the order is confirmed successfully" if that merely repeats When. State the proving evidence:
- Status is Confirmed.
- Total amount is calculated correctly.
- An event with the order ID and appropriate timestamp is recorded.
- An invalid operation is rejected and the state remains unchanged.

## 6. From Acceptance Criteria to Executable Specifications

### 6.1. What Is a Living Specification?

An executable specification is a set of examples or criteria that can run automatically to verify the system. When code changes, the test suite reruns and reports whether the behavior still matches the agreed-upon examples.

A living specification needs to:
- Be written in language experts understand.
- Have clear input data and outcomes.
- Run in the test pipeline.
- Have someone responsible for updating it when policy changes.
- Not depend excessively on internal details.

### 6.2. BDD Is About Collaboration, Not Just Gherkin Syntax

Behavior-Driven Development (BDD) focuses on discovering behavior through examples and shared language. Gherkin, Cucumber, or SpecFlow are merely tools that can assist automation.

Simply writing Feature files without collaborating with experts does not automatically create BDD. The value lies in stakeholders agreeing on the meaning of each example before coding.

### 6.3. Not Every Acceptance Criterion Needs Cucumber

Criteria can be executed using:
- Unit tests for Value Objects and Aggregates.
- Application service tests.
- Integration tests across database and message broker.
- API acceptance tests.
- Cucumber or BDD frameworks.

Choose the tool based on the behavioral boundary being verified. A pure Money rule does not need to run over HTTP just to carry an acceptance test label.

## 7. Building the Domain Model for the Example

The policies below are assumed for this lesson:
- A new Sales Order starts in Draft status.
- Only a Draft order with a Buyer and at least one valid line can be confirmed.
- Each line has a positive quantity and a non-negative unit price.
- The total amount is calculated from quantity multiplied by the locked-in unit price.
- Successful confirmation transitions the order to Confirmed and records a Domain Event.
- An already Confirmed order cannot be confirmed again.

### 7.1. Identity and Money Types

~~~java
public record SalesOrderId(UUID value) {
    public SalesOrderId {
        Objects.requireNonNull(value);
    }
}

public record BuyerId(String value) {
    public BuyerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Buyer id is required"
            );
        }
    }
}

public record Money(
    BigDecimal amount,
    Currency currency
) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Money cannot be negative"
            );
        }
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(
            amount.add(other.amount),
            currency
        );
    }

    public Money multiply(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        return new Money(
            amount.multiply(BigDecimal.valueOf(quantity)),
            currency
        );
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Currencies must match"
            );
        }
    }
}
~~~

Money protects currency rules. In a real system, scale, rounding mode, precision, and tax/discount rules must be confirmed with the business.

### 7.2. Order Line Holding a Unit Price Snapshot

~~~java
public record SalesOrderLine(
    ProductId productId,
    int quantity,
    Money unitPrice
) {
    public SalesOrderLine {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(unitPrice);

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }

    public Money lineTotal() {
        return unitPrice.multiply(quantity);
    }
}
~~~

The unit price is locked in when the line is added or when the order is created according to the chosen policy. A price change in the Product Catalog should not automatically alter the total of a confirmed order.

### 7.3. Confirmation Result and Domain Event

~~~java
public enum SalesOrderStatus {
    DRAFT,
    CONFIRMED
}

public record SalesOrderConfirmed(
    SalesOrderId salesOrderId,
    Money total,
    Instant occurredAt
) {
}
~~~

The event represents a business occurrence. In a real system, eventId, schemaVersion, and metadata needed for outbox or integration events can be added.

### 7.4. Aggregate Root Protecting Rules

~~~java
public final class SalesOrder {

    private final SalesOrderId id;
    private BuyerId buyerId;
    private final List<SalesOrderLine> lines =
        new ArrayList<>();
    private SalesOrderStatus status =
        SalesOrderStatus.DRAFT;
    private final List<SalesOrderConfirmed> events =
        new ArrayList<>();

    public SalesOrder(SalesOrderId id, BuyerId buyerId) {
        this.id = Objects.requireNonNull(id);
        this.buyerId = buyerId;
    }

    public void addLine(SalesOrderLine line) {
        ensureDraft();
        lines.add(Objects.requireNonNull(line));
    }

    public void confirm(Instant now) {
        ensureDraft();

        if (buyerId == null) {
            throw new IllegalStateException(
                "A buyer is required"
            );
        }

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An order must contain at least one line"
            );
        }

        Money total = total();

        status = SalesOrderStatus.CONFIRMED;
        events.add(new SalesOrderConfirmed(id, total, now));
    }

    public Money total() {
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An empty order has no total"
            );
        }

        Money result = lines.get(0).lineTotal();

        for (int i = 1; i < lines.size(); i++) {
            result = result.add(lines.get(i).lineTotal());
        }

        return result;
    }

    private void ensureDraft() {
        if (status != SalesOrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be changed"
            );
        }
    }

    public SalesOrderStatus status() {
        return status;
    }

    public List<SalesOrderConfirmed> domainEvents() {
        return List.copyOf(events);
    }

    public SalesOrderId id() {
        return id;
    }
}
~~~

This code snippet is an illustrative model; constructors, event management, and types like ProductId need to be completed per project standards. Writing events to an outbox should be performed in the same transaction that saves the Aggregate so messages are not published when changes have not committed.

## 8. Writing Domain Tests for Each Rule

### 8.1. Test Confirming a Valid Order

~~~java
@Test
void confirmsDraftOrderWithValidLines() {
    SalesOrder order = newDraftOrderWithBuyer();

    order.addLine(line("PRODUCT-1", 2, "100000"));
    order.addLine(line("PRODUCT-2", 1, "50000"));

    order.confirm(Instant.parse("2026-11-18T03:00:00Z"));

    assertEquals(
        SalesOrderStatus.CONFIRMED,
        order.status()
    );

    assertEquals(
        new BigDecimal("250000"),
        order.total().amount()
    );

    assertEquals(1, order.domainEvents().size());
}
~~~

The test verifies the main behavior and observable outcomes. Factories `newDraftOrderWithBuyer` and `line` are assumed to be test fixtures; currency is kept consistent in the example.

### 8.2. Test Rejecting an Empty Order

~~~java
@Test
void rejectsConfirmationWhenOrderHasNoLines() {
    SalesOrder order = newDraftOrderWithBuyer();

    assertThrows(
        IllegalStateException.class,
        () -> order.confirm(Instant.parse("2026-11-18T03:00:00Z"))
    );

    assertEquals(SalesOrderStatus.DRAFT, order.status());
    assertTrue(order.domainEvents().isEmpty());
}
~~~

The test does not merely check the exception. It also verifies that the status did not change and no event was recorded when the action failed.

### 8.3. Test Disallowing a Second Confirmation

~~~java
@Test
void rejectsConfirmationOfAlreadyConfirmedOrder() {
    SalesOrder order = newDraftOrderWithBuyer();
    order.addLine(line("PRODUCT-1", 1, "100000"));
    order.confirm(NOW);

    assertThrows(
        IllegalStateException.class,
        () -> order.confirm(NOW.plusSeconds(1))
    );

    assertEquals(SalesOrderStatus.CONFIRMED, order.status());
    assertEquals(1, order.domainEvents().size());
}
~~~

This is an example of a state transition. An invalid action must not produce additional events or alter the already confirmed state.

### 8.4. Testing Value Objects and Order Lines

Independent tests should verify:
- Zero or negative quantity is rejected.
- Negative Money is rejected.
- Adding two Money values with different currencies is rejected.
- Line total equals unit price multiplied by quantity.
- Monetary values preserve precision and rounding according to policy.

These tests help locate bugs close to where rules are defined and execute very quickly.

## 9. Writing Acceptance Criteria for Use Cases

### 9.1. Criterion AC-01: Successful Confirmation

**Given**
- A Sales Order in Draft status.
- The order has a Buyer.
- The order has two valid lines: 2 units of product A at 100,000 VND and 1 unit of product B at 50,000 VND.

**When**
- The buyer confirms the order.

**Then**
- The order transitions to Confirmed.
- The total amount is 250,000 VND.
- A SalesOrderConfirmed event is recorded for the corresponding SalesOrderId.

### 9.2. Criterion AC-02: Rejecting an Order Without Lines

**Given**
- A Sales Order in Draft status.
- The order has a Buyer but no order lines.

**When**
- The buyer confirms the order.

**Then**
- The action is rejected because the order requires at least one line.
- The status remains Draft.
- No SalesOrderConfirmed event is recorded.

### 9.3. Criterion AC-03: Rejecting Re-confirmation

**Given**
- A Sales Order already in Confirmed status.

**When**
- The buyer resends the confirm command.

**Then**
- The system rejects it because the current status does not allow confirmation.
- No additional confirmation event is created.
- Order data remains unchanged.

### 9.4. Criterion AC-04: Invalid Input Data

**Given**
- A request to create an order line with quantity equal to 0.

**When**
- The system receives the request.

**Then**
- The request is rejected with an appropriate validation error.
- The line is not added to the order.

This criterion can be checked at the domain boundary or API depending on how the system divides responsibilities. The crucial part is not letting an invalid line enter the Aggregate.

## 10. Writing Gherkin for Experts and Developers to Read Together

### 10.1. Feature for Confirming an Order

A Feature file can describe the examples:

~~~gherkin
Feature: Confirm Sales Order

  Rule: Only Draft orders with valid data can be confirmed

    Scenario: Confirm order with two valid lines
      Given a Draft Sales Order for buyer "BUYER-1"
      And the order has line "PRODUCT-A" with quantity 2 and unit price 100000 VND
      And the order has line "PRODUCT-B" with quantity 1 and unit price 50000 VND
      When buyer "BUYER-1" confirms the order
      Then the order status is "CONFIRMED"
      And the order total is 250000 VND
      And there is one "SalesOrderConfirmed" event

    Scenario: Do not confirm order with no lines
      Given a Draft Sales Order for buyer "BUYER-1"
      When buyer "BUYER-1" confirms the order
      Then the request is rejected with reason "ORDER_HAS_NO_LINES"
      And the order status remains "DRAFT"
      And there is no "SalesOrderConfirmed" event

    Scenario: Do not re-confirm an already confirmed order
      Given a Sales Order already in "CONFIRMED" status
      When buyer "BUYER-1" confirms the order
      Then the request is rejected with reason "ORDER_NOT_DRAFT"
      And there is only one "SalesOrderConfirmed" event
~~~

Status names and reason codes are part of the example contract. A real project should use terms experts understand while maintaining a clear mapping to technical error codes.

### 10.2. Scenario Outline for Multiple Data Cases

When the same rule needs to be checked with multiple datasets, use Scenario Outline:

~~~gherkin
Scenario Outline: Reject order line with invalid quantity
  Given a Draft Sales Order for buyer "BUYER-1"
  When adding line "PRODUCT-A" with quantity <quantity>
  Then the order line is rejected

  Examples:
    | quantity |
    | 0        |
    | -1       |
~~~

Do not use Scenario Outline solely to shorten a file. If each example has a different meaning or outcome, separate scenarios are usually easier to read.

### 10.3. Linking Rules to Decision Sources

Each Feature or Scenario can reference a requirement ID or ticket. However, do not turn Gherkin files into a mirror of the issue tracker. Keep the content focused on behavior and link to decision sources in metadata or related documentation.

## 11. Connecting Gherkin to Test Code

### 11.1. Step Definitions Translate Business Language into Test Operations

A step definition can invoke a test fixture or an application boundary:

~~~java
@Given("a Draft Sales Order for buyer {string}")
public void createDraftOrder(String buyerCode) {
    testContext.order = testContext.orderFixture
        .draftFor(new BuyerId(buyerCode));
}

@When("buyer {string} confirms the order")
public void confirmOrder(String buyerCode) {
    testContext.result = testContext.confirmOrderUseCase
        .execute(testContext.order.id(), new BuyerId(buyerCode));
}

@Then("the order status is {string}")
public void assertOrderStatus(String expectedStatus) {
    SalesOrder reloaded =
        testContext.orderRepository.get(testContext.order.id());

    assertEquals(
        SalesOrderStatus.valueOf(expectedStatus),
        reloaded.status()
    );
}
~~~

This is an illustrative skeleton. Step definitions require a test context, fixtures, and result mapping suited to the chosen framework. Do not let each step create its own database connection or contain full business logic.

### 11.2. Step Definitions Should Be Thin

Step definitions should:
- Convert data from Gherkin into domain types.
- Invoke the use case or API.
- Store the result for the Then step to verify.
- Not re-implement the rules the system is supposed to test.

If a step definition computes the total itself or checks the status using the same algorithm as production, the test may end up verifying the test logic rather than the application logic.

### 11.3. Choosing the Execution Boundary

An acceptance test can run:
- Over HTTP API to verify the full request/response boundary.
- Through the application use case to verify orchestration and persistence.
- Through a message consumer to verify an integration flow.
- Through the UI when interface behavior is part of the criterion.

Not every scenario needs to run through a browser. Choose the lowest boundary that still proves the behavior required by the criterion.

## 12. Verifying Events and Side Effects

### 12.1. Distinguish Recorded Events from Delivered Events

When an Aggregate confirms an order, it may record a Domain Event in memory. The Application layer saves the Aggregate and the event/outbox in the same transaction. A separate publisher delivers the message afterward.

Therefore, criteria need to state clearly what is guaranteed:
- The Domain Event is created in the model.
- The Outbox record is saved in the same transaction.
- The message is received by the broker.
- The consumer completes processing.

These are distinct milestones. Do not write Then "the event has been processed" if the acceptance test only verifies that an outbox row exists.

### 12.2. Testing Transactional Outbox

For the requirement that an event is published only after the order is saved successfully, an integration test can verify:
- When confirmation succeeds, the Order and Outbox record commit together.
- When the transaction rolls back, no Outbox record exists.
- The publisher can redeliver a message without causing the consumer to apply the behavior twice.

There is no need to spin up the entire production system if a test database and test broker are sufficient to verify the boundary of interest.

### 12.3. Command Idempotency

If a client resends a command due to a timeout, the system needs dedicated rules for idempotency. The fact that an order is already Confirmed does not necessarily mean a retry must produce an error; the API might return the previously confirmed result if it has the same idempotency key and the same request.

Criteria need to distinguish:
- Same command and same idempotency key.
- Same command but different key.
- Same key but different payload.
- A new command on an already confirmed order.

These are different situations and should not be lumped into a single "confirm twice" scenario.

## 13. Boundary and Edge Case Testing

### 13.1. Checking Threshold Values

For quantity, check:
- Value less than 1.
- Exactly 1.
- Value greater than 1.

For Money, check:
- Negative values.
- Equal to 0 if allowed.
- Positive values.
- Mismatched currency.
- Precision and rounding according to policy.

### 13.2. Checking Pre- and Post-Action State

A state transition should cover:
- Allowed source states.
- Valid action.
- Target state.
- Disallowed source states.
- Outcome when the action fails.

For example, Draft -> Confirmed is a valid transition. Confirmed -> Confirmed via a re-confirm command may be rejected or return an idempotent result depending on the contract. This decision must be confirmed by domain experts and the product owner.

### 13.3. Checking Missing Data and Scope Violations

A validly formatted ID that does not belong to the current tenant does not mean the caller has access permission. Security acceptance tests need to check access permissions and tenant scope if they are criteria of the feature.

Similarly, a BuyerId existing in the Customer Context does not automatically mean the Buyer is permitted to place orders in the Sales Context. This rule needs to be clarified and tested across the appropriate integration boundary.

### 13.4. Testing Concurrency When There Are Shared Invariants

If two requests confirm the same order simultaneously, or consume a limited resource together, single-threaded unit tests do not prove concurrency safety.

If this is a business risk, acceptance/integration tests need to execute multiple concurrent requests against real persistence and verify the invariant after commit. Do not create complex concurrency tests for a rule that has no shared mutable state.

## 14. Choosing the Right Test Type for Each Criterion

| Test Type | Boundary | What Should Be Verified |
|---|---|---|
| Unit/domain test | Value Object, Entity, Aggregate | Invariants and domain behavior |
| Application service test | Use case | Orchestration, authorization, and outcome |
| Integration test | Database, repository, outbox | Mapping, transaction, persistence |
| Contract test | API or message schema | Producer/consumer compatibility |
| Acceptance test | Selected functional boundary | User/business criteria |
| UI test | User interface | Required interactive behavior |

### 14.1. The Testing Pyramid

~~~text
             /\
            /  \
           / UI \          Few, slow, through the UI
          /------\
         /Acceptance\      Key business flows
        /------------\
       / Integration  \    Adapters, database, messaging
      /----------------\
     / Domain / Unit    \  Many, fast, checking rules
    /____________________\
~~~

Most domain rules should be verified with fast unit/domain tests. Acceptance tests should focus on critical flows and realistic boundaries. If every rule runs through the UI, the test suite will be slow and hard to diagnose.

### 14.2. A Criterion Can Be Verified at Multiple Layers

For example, "an empty order cannot be confirmed" can have:
- A domain test proving the Aggregate rejects it.
- An acceptance test proving the API returns the right response and data remains unchanged.

The two tests serve different purposes. The domain test verifies the rule; the acceptance test verifies the behavior delivered to the caller.

## 15. Maintaining the Quality of Executable Acceptance Criteria

### 15.1. Use Meaningful Data

Prefer readable fixtures:
- Buyers with clear codes.
- Orders with specific lines and prices.
- State explicitly declared in Given.
- Outcomes checked using business terms.

Avoid random fixtures or depending on shared data across tests. Each scenario should set up its own required context.

### 15.2. Do Not Duplicate Production Logic in Tests

If a test computes the total amount using the same code as production, it can repeat the same bug. Use expected results calculated independently from concrete examples.

For example, 2 x 100,000 + 1 x 50,000 = 250,000 is an easy-to-verify oracle. Do not call the `total()` method itself to compute the expected value.

### 15.3. Keep Scenarios Independent and Runnable in Isolation

One scenario should not rely on a previous scenario having created data. Each test must establish its own Given and clean up data according to an isolation strategy.

If using a database, transaction rollback, separate schemas, or namespaced data can be used. With a message broker, use dedicated topics or correlation IDs and wait for specific conditions rather than arbitrary sleeps.

### 15.4. Avoid Tests Dependent on Order or Real Time

Use a fixed Clock if rules depend on time. Do not use `Thread.sleep` to wait for a state that can be checked with polling and a timeout or test framework synchronization mechanisms.

Do not use the current date in examples if it causes outcomes to change over time.

### 15.5. Avoid Long and Abstract Gherkin

A Feature should reflect a business capability. If a scenario has too many technical steps, unrelated objects, or Then clauses hard for experts to understand, split it up.

Shared step phrases should have stable meaning. Do not create a generic step like "the system processes data" that could do anything.

### 15.6. Update Criteria When Rules Change

When experts confirm a new policy:
1. Update the rule and examples.
2. Update the acceptance criteria.
3. Adjust affected tests.
4. Update the model and code.
5. Run the relevant test suite and all necessary checks.

If a test fails because the policy has changed, do not delete the test immediately. Confirm the change with the business owner and update the specification to preserve decision history if needed.

## 16. Common Mistakes

### Writing Criteria with Vague Terms

"Valid order", "fast processing", or "eligible customer" cannot be tested without definitions. Turn them into concrete conditions and measurable outcomes.

### Writing Only the Happy Path

If only successful cases are verified, rules about state, missing data, and boundaries are often missed. Add rejection examples and edge cases.

### Putting Technical Solutions into Business Criteria

"Use Redis cache for 5 minutes" is a technical decision unless the user requested that specific commitment. Acceptance criteria should describe meaningful behavior and quality of service.

### Writing Gherkin After Coding Just to Formalize

When examples are written only after implementation, they may merely describe how the current code happens to work. Use examples to clarify and verify understanding before implementation.

### Letting Step Definitions Execute Rules Themselves

A test can pass even if production is wrong when the step definition calculates the result separately. Steps should invoke the system and verify the result.

### Running All Tests Through the UI

This makes the suite slow, hard to diagnose, and prone to flakiness. Use domain tests for rules, integration tests for adapters, and acceptance tests for critical flows.

### Testing Implementation Instead of Behavior

Asserting private helper call counts or internal method order makes tests brittle during refactoring. Verify business outcomes and meaningful side effects.

### Not Recording Unresolved Questions

Unconfirmed assumptions can turn into wrong rules. Maintain a Questions list and assign someone responsible for answering them.

### Sharing Data Between Scenarios

Dependent scenarios cause bugs that are hard to reproduce when running individually or in parallel. Create independent data and control side effects.

### Confusing Event Creation with Event Processing

An outbox row does not prove the consumer has processed it. Criteria must specify the exact boundary and state to verify.

## 17. Practical Exercise: Clarifying Order Cancellation Rules

An e-commerce platform allows buyers to request order cancellation. The business team provides initial information:

- Draft orders can be cancelled.
- Confirmed orders can be cancelled if Fulfillment has not started processing.
- If Fulfillment has started picking, a separate cancellation request workflow is needed.
- If goods have been handed over to the carrier, the buyer must use the return process.
- Upon successful cancellation, Sales must emit an event for related contexts to handle.

Perform the following:

1. Organize Example Mapping with Story, Rules, Examples, and Questions.
2. Ask experts for the exact definition of "Fulfillment has started".
3. Clarify the order status if a cancellation request is awaiting response.
4. Write a decision table for Draft, Confirmed, Picking, Dispatched, and Delivered.
5. Write Given–When–Then for successful and rejected cancellations.
6. Identify which Aggregate owns the cancellation decision.
7. Design an integration event or command to coordinate with Fulfillment.
8. Write domain tests for state transitions and acceptance tests through the use case.
9. Check duplicate messages and late responses.
10. Confirm the criteria with experts before treating them as an official specification.

### 17.1. Sample Decision Table

| Sales Status | Fulfillment Status | Outcome to Clarify |
|---|---|---|
| Draft | Not created | Can cancel directly |
| Confirmed | Not started | Can request cancellation |
| Confirmed | Picking | Route to cancellation request process |
| Confirmed | Dispatched | Use return process |
| Confirmed | Delivered | Use return/refund process |

This table is an initial hypothesis. Experts need to confirm which states actually exist and the transition conditions between them. Do not assume all Fulfillment states can be read synchronously from Sales.

## 18. Checklist for Turning Examples into Executable Acceptance Criteria

Before taking a feature into development or acceptance, check:

- Does the Story describe the right need and user?
- Are terms agreed upon with domain experts?
- Are Rules separated from specific Examples?
- Are happy paths, negative paths, and edge cases included?
- Are unresolved Questions clearly recorded?
- Does the decision table cover important conditions?
- Does Given describe specific business context?
- Does When have a clear action or event?
- Does Then describe observable outcomes?
- Does each scenario focus on one main behavior?
- Do the criteria avoid imposing unnecessary internal details?
- Do tests invoke the real system across the appropriate boundary?
- Do step definitions avoid duplicating production logic?
- Are domain invariants checked close to the model?
- Are persistence, outbox, and messaging checked at integration boundaries?
- Is test data independent and are results repeatable?
- Are Clock, timezone, and concurrency controlled when relevant?
- Are created events, delivered events, and consumer-processed events distinguished?
- Do criteria have owners and get updated when rules change?

## Conclusion

Turning business examples into executable acceptance criteria starts with understanding the situation properly, not with writing a test framework. Example Mapping helps the team clarify Story, Rules, Examples, and Questions. Decision tables expose condition combinations. Given–When–Then expresses context, action, and outcome in a shared language.

When criteria are automated at the right boundaries, they become the living specification of the domain model. Domain tests protect invariants, integration tests verify persistence and messaging, and acceptance tests prove the business flows users care about. This approach helps experts, developers, and testers share the same understanding of behavior, catch wrong assumptions early, and keep the DDD model aligned with the organization's rules.
