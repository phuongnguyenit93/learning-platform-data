# Benefits, Costs, Conditions for Adoption, and Learning Roadmap

Test-Driven Development (TDD) is a software development approach in which developers write tests before writing the code that implements the behavior. For the **Practicing Test-Driven Development with the Red–Green–Refactor Cycle** module, the goal is using automated tests to describe behavior, receive fast feedback, and improve design step by step. JUnit, test doubles, boundary case testing, and dependency handling are the skills supporting that process.

TDD delivers its clearest value when software has behavior that must be maintained and changed over time. However, TDD also requires time to design and maintain tests. Therefore, adoption decisions should be based on the risk of the behavior, test suite feedback speed, ability to control dependencies, and team experience.

## How Does TDD Operate?

A TDD cycle consists of three short iterative steps:

1. **Red – write a failing test.** Pick a small behavior, express the expected outcome with a test, and run the test to confirm it fails because the behavior has not been implemented yet. A compilation error or configuration error does not prove the requirement has been tested.
2. **Green – write minimal code to make the test pass.** Add only the handling required for the currently failing example. Avoid building capabilities ahead of time that have not been requested or driven by a test.
3. **Refactor – improve structure.** Once tests are green, refine names, extract functions, reduce duplication, or clarify responsibility boundaries. Re-run tests after each change to ensure behavior remains correct.

This cycle is repeated for each small rule. A good test describes what users or other components can observe, rather than depending on internal function names or the current implementation.

For example, a store charges a 30,000 VND shipping fee for orders under 500,000 VND and waives the fee when the order reaches the threshold. First, a test can express the free-shipping rule:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ShippingFeeTest {
    @Test
    void waivesFeeWhenSubtotalReachesFreeShippingThreshold() {
        assertEquals(0, ShippingFee.calculate(500_000));
    }
}
```

If `ShippingFee.calculate` does not exist yet, the team creates the minimal structure to compile and runs the test. Once the test fails as expected, the smallest implementation can be:

```java
final class ShippingFee {
    static int calculate(int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        return subtotal >= 500_000 ? 0 : 30_000;
    }
}
```

Next, add tests for an order just below the threshold and an invalid value:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class ShippingFeeTest {
    @Test
    void chargesFeeBelowFreeShippingThreshold() {
        assertEquals(30_000, ShippingFee.calculate(499_999));
    }

    @Test
    void waivesFeeAtFreeShippingThreshold() {
        assertEquals(0, ShippingFee.calculate(500_000));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFee.calculate(-1));
    }
}
```

The example illustrates the test states after development; in TDD practice, add each case following the Red–Green–Refactor loop and re-run the test suite after each step. The two values `499_999` and `500_000` sit closely on either side of the threshold, helping catch accidental use of `>` instead of `>=`.

## Benefits of TDD

### Clarifying Requirements Before Implementation

Writing tests forces the team to convert broad descriptions into examples with observable inputs and outputs. Questions like “is the exact threshold free or must it exceed the threshold?” and “how are negative inputs handled?” are caught early. Tests become executable examples of a component's contract.

### Fast Regression Detection

Once a behavior is captured in a test, later changes can re-run those examples. If editing fee calculation breaks the free-shipping rule, the test suite reports the failure right during development or in CI. Early feedback typically makes isolating root causes easier than discovering bugs in integration environments or after release.

### Supporting Design Improvement

A hard-to-test component often shows signs of too many dependencies, unclear responsibilities, or complex environment initialization. When writing tests first, developers are motivated to create small APIs, separate business rules from I/O, and pass dependencies via constructors or parameters. Testable designs are usually also easier to substitute, read, and maintain.

### Building a Foundation for Safe Refactoring

When the test suite describes important behaviors, the team can change internal structure while still verifying external results. This is useful when splitting classes, swapping algorithms, removing duplicated code, or upgrading libraries. Tests do not eliminate all risk, but provide quick evidence that described cases still work.

### Improving Team Communication

Test names and example data help readers understand rules without having to deduce everything from source code. The product owner, developers, and testers can jointly inspect normal cases, boundary cases, and error behaviors before agreeing on an implementation.

## Costs and Limitations to Account For

TDD does not automatically make development faster in every situation. Teams need to invest time in choosing examples, writing assertions, preparing data, maintaining test fixtures, and handling test failures. In early stages, the speed of completing a change may be slower while members are learning how to slice behaviors and design tests.

Common costs include:

- **Test creation and maintenance cost:** every requirement change can entail updating examples and test data. If tests describe internal structural details, a harmless refactoring can break many tests.
- **Test suite execution cost:** unit tests are typically fast, but integration or end-to-end suites may need databases, services, and dedicated environments. If every loop has to wait for a slow suite, fast feedback benefits diminish.
- **Dependency handling cost:** code connecting to networks, clocks, file systems, or external services is hard to test stably if invoked directly. Teams must design boundaries and may need to create fakes, stubs, or mocks.
- **Risk of brittle tests:** mocking too many internal calls or checking non-contract interaction ordering can tightly couple tests to the implementation.
- **False sense of security:** tests only confirm the cases that were written. A green test suite does not prove software is bug-free, nor does it replace security, performance, usability evaluations, or acceptance testing.

Therefore, TDD should not be evaluated solely by code coverage ratio. High coverage can still accompany weak assertions or missing critical cases. Evaluate whether tests catch incorrect changes, run stably, are easy to understand, and give fast enough feedback.

## When Should It Be Applied?

TDD typically fits parts with clear rules that need long-term evolution, such as:

- Business rules like pricing, discounts, taxes, authorization, or order state transitions.
- Algorithms and data processing with multiple branches, conditions, or boundary cases.
- Shared APIs or components with many callers that must keep contracts stable.
- Code being extended frequently, with a history of regressions, or with high impact if mishandled.
- Components able to run in a fast test environment, with external dependencies controlled.

TDD can be hard to apply directly when requirements are still being explored, UIs change constantly, behavior depends on unstable external systems, or visual evaluation is required. For unfamiliar new problems, a short prototype can help explore first; once rules are identified, write tests for the behavior to keep. For UIs, TDD can be used for state rules or data processing combined with UI testing at the appropriate level.

For legacy code without tests, do not try rewriting everything with TDD all at once. Start with characterization tests capturing existing behavior around the area about to be modified. If necessary, create a seam—a controlled dependency separation point—to replace real services in tests. Then apply Red–Green–Refactor for new changes and expand the protected area step by step.

## Conditions for Effective Adoption

### Requirements Can Be Expressed as Examples

Teams need to agree on inputs, expected outputs, and invalid data handling. For rules with many conditions, partition into equivalence classes and pick representative values. Always pay attention to boundary points such as minimum, maximum, equal to threshold, just below or just above threshold, empty lists, and missing values if the data domain allows them.

### Test Suites Provide Fast and Reliable Feedback

Unit tests should run independently, without order dependence, and without needing networks or shared services. Control time, random numbers, and external data by making them replaceable dependencies. Failing tests must indicate a clear cause; flaky tests should be investigated rather than ignored.

### Dependencies Have Clear Boundaries

Pass services such as repositories, HTTP clients, system clocks, or ID generators via constructors or parameters. Business rules can accept small abstractions to test without initializing real infrastructure. There is no need to create interfaces for every class; create boundaries only when they help separate business policies from external details or create useful substitution points.

### Choosing Test Doubles by Purpose

A test double is a replacement object used in tests to isolate the component under test. Common forms include:

| Type | Purpose | Example |
| --- | --- | --- |
| Stub | Returns predefined data to test handling branches | Stub repository returning a specific order |
| Fake | Provides a simple yet working implementation | In-memory repository storing data in memory |
| Mock | Records or verifies expected interactions | Verifying the notification service is called when an order completes |
| Spy | Wraps an object to observe part of real calls | Recording call counts on a real adapter in controlled tests |

Prefer real objects when they are lightweight, deterministic, and easy to instantiate. Use fakes or stubs to check outcomes and processing branches. Use mocks when an interaction is part of a contract needing verification, such as a payment command needing to be sent exactly once. Avoid mocking every class or verifying internal calls that carry no meaning for callers of the component.

### Appropriate Work Habits and Integration

Teams need to be able to run a single test and all unit tests via command line or IDE, read failure reports, and include stable test suites in CI. In reviews, examine test example quality as well: do names state behaviors, do assertions verify meaningful outcomes, and does data cover boundary cases.

## Learning and Practice Roadmap

The roadmap should progress from small, easily observable loops to components with dependencies, and finally to team workflows. Only move to the next level when the learner can explain why a test failed, why the new code made it pass, and why refactoring preserved behavior.

| Stage | Topics to Learn | Exercises and Mastery Indicators |
| --- | --- | --- |
| 1. Testing foundations | Arrange–Act–Assert structure, assertions, exceptions, and running JUnit 5 | Write tests for pure functions; run a single test and read assertion failures |
| 2. Red–Green–Refactor | Pick small behaviors, observe Red, write minimal code for Green, then refactor | Implement unit converter or fee calculator; describe each cycle by one small change |
| 3. Case analysis | Input partitioning, boundary values, empty data, exceptions, and state | Test values right before, at, and after thresholds; test both valid and invalid outcomes |
| 4. Isolating dependencies | Constructor injection, boundary abstractions, stubs, fakes, mocks, and spies | Test order service with a fake repository and a mock for one meaningful external interaction |
| 5. Multi-level testing | Distinguish unit, integration, and end-to-end; select test levels by risk | Keep unit tests fast; add one integration test for an important data or API connection path |
| 6. Applying to real code | Characterization tests, refactoring hard-to-test code, CI, and test reviews | Protect a behavior in legacy code before editing; run automated test suite in pipeline |

A concrete practice sequence can start with a shipping fee calculator function, then expand into an order creation service with a repository and payment gateway. In the first exercise, focus on rules and boundary values. In the later exercise, use a fake repository to verify business decisions, then use a mock to verify that payment charge requests are forwarded to the right gateway. Finally, add an integration test to check configuration and real connections between components.

In each stage, learners should practice the following steps:

1. Choose a small rule and write a test whose name describes the behavior.
2. Run the test before implementing, confirming it fails for the right reason.
3. Write the smallest amount of code to turn the test green, then re-run all related tests.
4. Refactor while test evidence protects behavior; keep each change small enough to easily pinpoint causes when something breaks.
5. Add boundary and error cases based on the rule's risk, without adding tests merely to increase numbers.
6. Evaluate whether test doubles isolate the right dependencies and whether tests are checking contracts or implementation details.

## How to Start in a Development Team

There is no need to switch an entire project to TDD in one step. Choose a new feature or a business rule with small scope, clear acceptance criteria, and fast testability. Agree together on test naming conventions, Arrange–Act–Assert structure, how to run JUnit, and where to store test fixtures. When pairing, one person can focus on test examples while the other reviews behavior and design.

Put unit tests into the regular feedback loop and CI; keep integration tests at a level sufficient to check critical boundaries. Track runtime, flaky test rate, regression defects caught, and test maintenance effort. Use this data to adjust test suite organization rather than setting a single coverage target.

## Self-Assessing Readiness

Before expanding TDD to part of a system, check the following questions:

- Can the team describe behaviors with concrete inputs and expected outputs?
- Can unit tests run fast and clearly indicate why a test failed?
- Are external dependencies passed across replaceable boundaries?
- Do tests include boundary values and critical error cases?
- Are test doubles used intentionally without tying tests too tightly to internal details?
- Does the team re-run tests after refactoring and in CI?

If many answers are “no,” improve each of the conditions above on a small scope first. TDD works when tests provide fast, reliable feedback and accurately describe the behaviors needing protection. When those conditions are met, Red–Green–Refactor becomes a work rhythm helping the team understand requirements early, catch regressions, and evolve designs with well-founded confidence.
