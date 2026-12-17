# Use Given–When–Then to Express Scenarios When Appropriate

Given–When–Then (GWT) is a way of expressing a test scenario in three parts: initial context, the action that occurs, and the observable outcome. This structure helps product people, developers, and testers read the same example in business language. It is especially useful when describing user flows, business rules, or acceptance criteria.

In Test-Driven Development (TDD), GWT can help clarify examples before turning them into automated tests. A clear scenario can be implemented with JUnit, with Gherkin and Cucumber, or with another testing tool. Not every test needs to be written in GWT: for small unit tests, the Arrange–Act–Assert structure is often more concise. Choose the expression style that fits the audience and the testing goal.

This lesson belongs to the **Test Structure** section of the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module. The focus is on using GWT to express behavior clearly, keeping each scenario focused, and connecting business examples to the Red–Green–Refactor loop.

## The Three Parts of Given–When–Then

A GWT scenario has three main components:

- **Given:** sets up the context, data, or initial state required for the scenario to occur. This part answers the question "which conditions are true before the action?".
- **When:** describes the action or event being tested. This part answers "what does the user or system do?".
- **Then:** describes the observable outcome after the action. This part answers "what must happen?".

For example, suppose a confirmed business rule states that orders with an eligible subtotal of 500,000 VND or more receive free shipping:

```gherkin
Feature: Calculate shipping fee

  Scenario: Free shipping when the order reaches the threshold
    Given the eligible item subtotal is 500000 VND
    When the system calculates the shipping fee
    Then the shipping fee is 0 VND
```

Read the scenario using three questions: what state is the order in, what action is performed, and what result is expected. This example can be understood by business stakeholders without knowing which Java classes, databases, or internal services the system uses.

In Gherkin, syntax keywords are usually written in English (`Given`, `When`, `Then`, `And`, `But`), even though step text can be written in Vietnamese. Gherkin also supports multiple keyword languages via language configuration; use a consistent convention across the project. This lesson uses Given–When–Then to explain the meaning, while the code examples use standard Gherkin keywords.

## Writing a Clear Given Section

The Given section describes the conditions that must exist before the action is executed. It may include input data, the state of an object, user permissions, or an outcome established by a prior step.

Example:

```gherkin
Given the customer is logged in
And the cart has an eligible subtotal of 500000 VND
And the delivery address is within a supported area
```

These conditions provide context for the fee calculation action. Include in Given only the facts relevant to the outcome of the scenario. Adding too many details such as database table names, SQL statements, or internal object initialization makes it harder for business readers to understand and ties the scenario to the implementation.

Given should establish the initial state, not perform the main action under test. For example, "Given the system has submitted payment" may be inappropriate if the behavior being tested is submitting payment itself. Put submitting payment in When and describe the preceding conditions in Given.

If multiple scenarios within the same Feature share a common context, Gherkin provides `Background` to avoid repeating identical Given steps. Use Background only for conditions that are genuinely shared and necessary to understand the scenarios below. An overly long Background makes each Scenario harder to read on its own and can obscure important facts.

## Keeping the When Section Focused on the Action

The When section describes the primary event or action that triggers the rule. Typically, a Scenario should have one focal action. If a scenario has multiple independent actions, consider splitting it into multiple Scenarios or describing a true multi-step business flow where steps are connected.

Example:

```gherkin
When the customer requests a shipping fee calculation
```

This action expresses what the user or system does. Writing "When `calculateFee()` calls the repository and loops over the product list" describes implementation details. That style makes the Scenario fragile when code is refactored even though external behavior has not changed.

A clear When usually has a concrete verb and object: submitting an order request, confirming payment, canceling an order, or calculating a shipping fee. Avoid vague phrases like "When the system processes" if it does not indicate which action is being tested.

## Expressing Outcomes in the Then Section

Then describes the observable result after the action. The outcome can be information displayed to the user, updated state, a return value, or a required interaction with an external system.

Example:

```gherkin
Then the displayed shipping fee is 0 VND
And the total amount due excludes the shipping fee
```

Outcomes should be expressed at the level of the feature's contract. Checking private method names, internal variables, or the call count of a function with no business meaning couples the Scenario to code structure. For behaviors with side effects, it is valid to assert outcomes such as an order being saved, a notification being sent, or a payment request being created—as long as that is part of the contract to protect.

Then should focus on verification rather than creating additional actions that mutate the system. If a subsequent action must be executed, consider whether it belongs in When or should be a separate Scenario.

## Using And and But to Connect Steps of the Same Type

Gherkin provides `And` and `But` to connect steps that play the same role as the preceding keyword. They help avoid repeating Given, When, or Then when there are multiple related conditions or outcomes.

```gherkin
Scenario: Reject order placement when the address is unsupported
  Given the customer is logged in
  And the cart has at least one item
  And the delivery address is outside the service area
  When the customer submits the order request
  Then the system rejects order creation
  And displays a message that the area is not supported
  But does not charge the customer
```

Do not overuse `And` to cram unrelated conditions into one Scenario. If there are multiple independent outcomes or multiple behavior branches, split them into small scenarios so that the Scenario name and failure cause stay easy to understand.

## Naming Scenarios After Business Outcomes

A Scenario name should tell readers what situation is being tested before they read the steps. Prefer describing the condition and outcome, and avoid generic names like "Check fee", "Case 1", or "Success test".

| Unclear Name | Clearer Name |
|---|---|
| Calculate shipping fee | Free shipping when the order reaches the threshold |
| Check login | Deny access when credentials are invalid |
| Cancel order | Restore inventory status when canceling an unshipped order |
| Payment | Do not create a new transaction when a payment request is resent with the same identifier |

Good names state the special condition or the outcome to verify. When a Scenario fails in an automated report, that name helps the team quickly locate the relevant rule.

## Using Scenario Outline for Multiple Examples of the Same Rule

When multiple datasets test the same behavior and share the same Given–When–Then structure, you can use `Scenario Outline` combined with `Examples`. Each row in the Examples table creates an execution with the corresponding values.

For example, a free-shipping policy applies from 500,000 VND upward:

```gherkin
Feature: Calculate shipping fee

  Scenario Outline: Apply fee according to the free-shipping threshold
    Given the eligible item subtotal is <subtotal> VND
    When the system calculates the shipping fee
    Then the shipping fee is <fee> VND

    Examples:
      | subtotal | fee   |
      | 499999   | 30000 |
      | 500000   | 0     |
      | 500001   | 0     |
```

These examples represent values just below, exactly at, and just above the threshold. They help catch `>` versus `>=` bugs. The table should contain only examples whose expected outcomes have been agreed upon; do not fill in results based on unconfirmed assumptions.

`Scenario Outline` is useful when rows of data truly exemplify the same rule. If each row leads to a different behavior or requires completely different context and outcomes, write separate Scenarios to keep the meaning clear.

## From GWT to Automated Tests

GWT is a way to structure scenarios. It does not require a project to use Cucumber. You can translate the same idea into a JUnit test using Arrange–Act–Assert:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    @Test
    void waivesFeeAtMinimumEligibleSubtotal() {
        // Given: the order reaches the exact free-shipping threshold.
        ShippingFeePolicy policy = new ShippingFeePolicy();
        long subtotal = 500_000L;

        // When: the system calculates the shipping fee.
        long fee = policy.feeFor(subtotal);

        // Then: the shipping fee is 0.
        assertEquals(0L, fee);
    }
}
```

Here, Given corresponds to Arrange, When corresponds to Act, and Then corresponds to Assert. This structure works very well for unit tests because it is concise, close to the code, and requires no extra BDD framework.

If the project uses Cucumber, each Gherkin step can be bound to a step definition. Illustrative example:

```java
import io.cucumber.java.en.Given;
import io.cucumber.java.en.When;
import io.cucumber.java.en.Then;
import static org.junit.jupiter.api.Assertions.assertEquals;

public class ShippingFeeSteps {
    private ShippingFeePolicy policy;
    private long subtotal;
    private long fee;

    @Given("the eligible item subtotal is {long} VND")
    public void eligibleSubtotalIs(long amount) {
        policy = new ShippingFeePolicy();
        subtotal = amount;
    }

    @When("the system calculates the shipping fee")
    public void systemCalculatesShippingFee() {
        fee = policy.feeFor(subtotal);
    }

    @Then("the shipping fee is {long} VND")
    public void shippingFeeIs(long expectedFee) {
        assertEquals(expectedFee, fee);
    }
}
```

Step definitions connect the wording in a Feature to executable code. The project needs Cucumber dependencies and a runner configured compatibly with the JUnit version in use. Keep step definitions short and reusable in business language; avoid turning them into classes containing all production logic.

## GWT in the Red–Green–Refactor Cycle

GWT can support TDD in the following sequence:

1. **Clarify the behavior:** write a short Scenario with Given, When, and Then. Discuss to align on the expected outcome.
2. **Red:** turn the scenario into an automated test and run it. Confirm the test fails because the behavior is not yet implemented.
3. **Green:** write minimal code to make the test pass. Keep the implementation focused on the chosen behavior.
4. **Refactor:** improve code structure while tests are green and rerun the relevant test suite.
5. **Repeat:** pick the next scenario, add examples, or clarify new rules as needed.

For example, once the threshold-exact test is green, the team can add a Scenario for an order just below the threshold. If questions arise about coupon codes, clarify the rule before creating a new Scenario. GWT supports communication about behavior, while the automated test suite provides technical feedback in each TDD cycle.

## When Is GWT Appropriate and When Is It Not?

GWT is especially useful when:

- Acceptance criteria need to be discussed between business stakeholders and the engineering team.
- A feature has user flows or business rules that are easy to express as scenarios.
- Clear examples need to be documented to align on how the system responds.
- Scenarios will be used in acceptance testing or automated with Cucumber.
- Readers need to understand behavior without looking at implementation details.

GWT may be unnecessary when:

- A unit test only verifies a small calculation or a simple condition.
- The Given–When–Then structure makes the test longer without adding clarity.
- The test focuses on an internal technical property with no natural business phrasing.
- The team has no need to maintain Features and step definitions, while plain JUnit is already clear enough.

For example, testing a function that adds two integers may only need a short JUnit test. Writing Gherkin for every small addition adds an extra abstraction layer and maintenance step without commensurate benefit. Conversely, an order workflow involving login conditions, inventory checks, payment, and order confirmation often benefits from being described as GWT Scenarios.

## Common Mistakes When Writing GWT

- **Given contains the action under test:** the context already executes the behavior of When, leaving the Scenario unable to show what triggers the outcome. Move the action into When.
- **Multiple unrelated When steps:** the Scenario becomes a long script with multiple goals. Split into independent Scenarios or keep only actions belonging to the same flow.
- **Then describes implementation details:** checking private method names or SQL statements makes the Scenario fragile during refactoring. Describe observable outcomes.
- **Then lacks a concrete outcome:** a line like "Then the system processes successfully" does not state what must be true. Specify concrete state, values, or responses.
- **Overly long Scenarios:** too many Given and Then steps make it hard for readers to spot the main rule. Split them up and keep only essential facts.
- **Unnecessary Background duplication:** a long Background hides the specific context of each Scenario. Include only truly necessary shared conditions.
- **Using Scenario Outline for different behaviors:** the Examples table contains diverse cases that do not share one rule. Split them into separately named Scenarios.
- **Writing Gherkin and forgetting executability:** Features are not wired to step definitions or are not run in the pipeline. If Gherkin is treated as automated tests, integrate it into the test execution workflow.
- **Using GWT for every test:** simple unit tests become verbose. Choose the structure based on the goal and audience.

## Scenario Review Checklist

Before adding a Scenario to the test suite or acceptance criteria documentation, review:

- [ ] The Scenario name describes the situation or business outcome.
- [ ] Given sets up only the necessary context and data.
- [ ] When clearly states the action or event being tested.
- [ ] Then describes an observable and verifiable outcome.
- [ ] The Scenario focuses on one behavioral objective.
- [ ] Steps do not depend on internal implementation details.
- [ ] Expected outcomes have been confirmed rather than assumed.
- [ ] If using Scenario Outline, all Examples rows test the same rule.
- [ ] If Gherkin is used as automated tests, steps are bound and run in the pipeline.

## Conclusion

Given–When–Then helps express a scenario through context, action, and observable outcome. This structure is valuable when teams need to discuss business rules and acceptance criteria; it can be translated into JUnit tests following Arrange–Act–Assert or automated with Gherkin and Cucumber. Use GWT when it makes behavior easier to understand, keep Scenarios short and focused, and bring each agreed example into the Red–Green–Refactor cycle for fast feedback and behavioral protection.