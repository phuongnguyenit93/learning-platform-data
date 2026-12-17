# How Test Timing Differs from Test Level

In software development, **test timing** (when tests are written) and **test level** are two distinct dimensions of classification. One concept tells us when a test is created relative to implementing the code; the other tells us which part of the system the test covers. Distinguishing these two axes helps teams choose an appropriate approach, apply Test-Driven Development (TDD) intentionally, and organize maintainable test suites.

## 1. Two Different Questions

- **Test timing:** Is the test written before, during, or after writing the implementation code?
- **Test level:** Is the test verifying a small unit, collaboration between components, the entire system, or fulfillment of business requirements?

These two questions are independent. A unit test can be written before code in TDD or added after a feature is already working. Similarly, integration tests or acceptance tests can also be designed before implementation. You cannot deduce when a test was written solely from the name of its level.

In addition, distinguish **when a test is written** from **when it is executed**. A test written before code can run continuously during development, on pull request creation, or in a CI pipeline. Which pipeline stage runs a test does not by itself tell you whether it was written before or after the code.

## 2. Classification by Test Timing

### 2.1. Writing Tests Before Code (Test-First)

The team defines the expected behavior, writes a test expressing that behavior, and runs the test to confirm it fails because the feature has not yet been implemented. Then the team writes the minimal code needed for the test to pass and improves the design while keeping the test suite passing.

This is the characteristic cadence of TDD:

1. **Red:** Write a small test for a needed behavior and observe the test fail.
2. **Green:** Write the minimal amount of code for the test to turn passing.
3. **Refactor:** Improve code structure, remove duplication, and clarify names; rerun tests to ensure behavior remains correct.

For example, before implementing a rule rejecting orders without items, a developer writes a test confirming `OrderService` throws an error when given an empty order. The test initially fails because the behavior does not exist. After adding the check, the test passes. Next, the developer can rename methods or extract validation rules without changing the expected outcome.

TDD gives early feedback on behavior and helps design code around how it will be used. However, a test is only valuable when it accurately describes the requirement. A test written beforehand that asserts the wrong business rule can still lead to an incorrect implementation.

### 2.2. Writing Tests Alongside Implementation

In an iterative workflow, developers implement a small slice of functionality and then add or adjust tests within the same cycle of work. Code and tests evolve closely together, though not every change necessarily begins with a failing test.

This approach can fit when exploring an unfamiliar API, dealing with legacy code, or quickly prototyping an implementation direction. Teams should still capture critical behavior in automated tests before completing the change. If practicing strict TDD, each small cycle must start intentionally with a failing test.

### 2.3. Writing Tests After Code (Test-After)

The team implements the feature first and then writes tests to confirm its behavior. This often occurs when adding regression tests for legacy systems, verifying a bug fix, or increasing coverage on untested code.

For instance, a system may already calculate shipping fees without automated tests. The team can record current results for valid cases, add tests for minimum fees and orders exceeding the free-shipping threshold, and only then refactor the fee calculation. For legacy code, tests describing existing behavior also help detect unintended changes.

Writing tests afterward is still useful, though it carries a risk: the author can easily echo assumptions already present in the code rather than verifying requirements independently. Therefore, cross-check expected results against acceptance criteria, business documentation, or confirmed examples.

## 3. Classification by Test Level

Test level describes the scope being verified and the boundary between the test target and surrounding components. A common breakdown includes the following levels. Specific names and boundaries can vary slightly across organizations, so teams should agree on conventions within their project.

| Level | Scope and goal | Example |
|---|---|---|
| **Unit testing** | Tests a function, method, or small unit of code under controlled conditions. Usually isolates dependencies for fast feedback. | Testing that `PriceCalculator` computes totals and applies discounts properly. |
| **Integration testing** | Tests collaboration between two or more components or between the application and a dependent system. | Testing that `OrderRepository` writes and reads orders from a test database. |
| **System testing** | Tests the integrated application as a complete system in an environment close to production deployment. | Sending an API request, authenticating, creating an order, and checking the response and persisted state. |
| **Acceptance testing** | Verifies the system meets the criteria and business workflows expected by users or stakeholders. | Confirming an eligible customer receives free shipping upon completing an order. |

Some methodologies also distinguish component testing or contract testing. Component testing can be seen as testing part of a system within a chosen boundary; contract testing focuses on verifying that communicating parties adhere to agreements on data and behavior. Follow your project's definitions when categorizing these cases.

The key point is that **the level is determined by the scope and boundary actually exercised**, not by class names, directories, tools, or annotations. A Java class can be checked by a unit test when dependencies are replaced with test doubles; it can also be checked in an integration test when running with a real database and real components.

### Where Do Levels Typically Differ?

- **Target under test:** From a single unit of code to an end-to-end business flow across the system.
- **Dependencies:** Unit tests typically substitute dependencies with fakes, stubs, or mocks; integration tests need to verify real interactions between relevant components.
- **Speed and fault scope:** Unit tests usually run quickly and help localize defects; system and acceptance tests cover broader ground but typically take longer and make pinpointing root causes harder.
- **Who validates results:** Technical tests are typically maintained by the development team; acceptance criteria should be confirmed with people who understand the business requirements.

These differences should not be treated as absolute rules. A unit test can be slow if poorly designed; an integration test can be very fast if its scope is small. The goal is choosing a scope matched to the risk while keeping feedback fast enough.

## 4. Combining the Two Axes: Timing and Test Level

Every level can be tested using test-first, concurrent, or test-after approaches. The following table illustrates several combinations:

| When written | Level | Example |
|---|---|---|
| Before code | Unit | Writing a test for a pricing rule before implementing the pricing function. |
| Before code | Integration | Writing a test for saving orders through a repository and database before completing the storage adapter. |
| Before code | System or acceptance | Automating a key business flow from acceptance criteria before fully implementing that flow. |
| Alongside code | Unit or integration | Adding tests after each small slice of functionality during iterative development. |
| After code | Unit | Adding a regression test for a calculation bug in a legacy function. |
| After code | Integration or system | Adding tests to catch defects when existing components exchange data or process a full flow. |

Thus, saying "this is an integration test" only tells you the scope under test. Saying "the test was written before implementation" tells you the order of work. One team might write integration tests before code to validate boundary design and uncover unclear contracts early; another might add the same type of test after the system is already running reliably.

## 5. How Does TDD Relate to Test Levels?

TDD is a development approach built on the cycle of failing test, just-enough implementation, and refactoring. TDD is most commonly practiced at the unit level because small tests provide rapid feedback, make failure causes easy to identify, and support continuous design improvements. However, **TDD is not synonymous with unit testing**.

Test-first thinking can be applied at broader levels:

- **Inside-out TDD:** Start with unit tests for core rules, then add integration tests to verify how components collaborate.
- **Outside-in TDD:** Start with a test at a system boundary or a business example, then progressively implement inner components to make that test pass.
- **Acceptance Test-Driven Development (ATDD):** Work with stakeholders to clarify acceptance criteria and examples prior to implementation. Those examples can be automated at the acceptance level or another appropriate level.

It is not necessary to run a full-system test after every small edit. During the TDD cycle, run the closest tests for fast feedback; run broader related tests after integrating changes and in the CI pipeline. The test suite should be organized so the team knows which tests run fast on developer machines and which require supporting environments or services.

### Example with JUnit 5

Suppose the requirement is to reject orders with no items. You can start with the following unit test. The example assumes `OrderService` accepts an `Inventory` dependency and `Order` can be constructed from a list of items; class details are simplified to focus on how the test is classified.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("unit")
class OrderServiceTest {
    @Test
    void rejectsOrderWithoutItems() {
        var inventory = new FakeInventory();
        var service = new OrderService(inventory);
        var emptyOrder = new Order(List.of());

        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(emptyOrder)
        );
    }
}
```

This is a **unit** test because the target is `OrderService`'s rule and the inventory dependency is replaced by a fake. It is **test-first** if the test was written and observed failing before the rule was implemented. The `@Tag("unit")` annotation is merely a label for teams to filter tests by convention; JUnit does not determine test level from that annotation.

After the unit rule works, the team can write an integration test confirming that a valid order is saved and read back from a test database. If that test is written before completing the storage wiring, it is a test-first integration test. If added afterward to protect an already working flow, it is still an integration test, but written test-after.

### Choosing Test Doubles by Testing Goal

At the unit level, **test doubles** help control dependencies and create situations difficult to reproduce with real systems:

- **Stub** provides predefined return data.
- **Fake** is a simple working implementation, such as an in-memory repository.
- **Mock** records interactions to verify a call or call sequence when that is part of the contract under test.

When testing integration, use real components at the boundaries you need to verify, such as a test database to verify mappings and queries. You can substitute an external service outside the test's scope, though the test then will not prove that integration with the real service works properly. If communication between two systems is the primary risk, add contract tests or tests in an appropriate integration environment.

A test double does not change the test level just because it is a mock or a fake. Look at the overall scope being executed and what interactions are actually verified. Overusing mocks can couple tests to implementation details and cause them to fail on refactoring even when external behavior stays correct.

## 6. Testing Boundary Cases Across Multiple Levels

A boundary case is data or state lying at the edge of a rule, such as an empty list, a value equal to a threshold, a value just below or above a threshold, missing data, expiration times, or network errors. This is a strategy for selecting data and scenarios, not a separate test level.

For example, with a free-shipping rule for orders of 500,000 VND or more:

- **Unit:** Check 499,999, 500,000, and 500,001 VND in the shipping fee calculation function.
- **Integration:** Check that monetary values are saved and read back without inaccuracies from type conversions or data mapping.
- **System:** Check that the order creation flow sends the right total and shipping fee via the API.
- **Acceptance:** Confirm that customers see the free-shipping notice when an order meets the policy threshold.

These cases can be written before code in TDD or added after a bug is discovered. Pick the level based on where the risk originates: calculation rules belong in unit tests, data conversion belongs in integration tests, end-to-end flows belong in system tests, and policy meaning to users belongs in acceptance tests.

## 7. Deciding When to Write Tests and at Which Level

When receiving a requirement or bug, walk through these questions:

1. **What is the expected behavior?** Write out inputs, conditions, and outcomes clearly; confirm boundary cases with someone who understands the domain when needed.
2. **At which boundary does the risk reside?** If it is a pure rule, prioritize unit tests. If it is interaction between components, integration tests are needed. If it is an end-to-end flow or user criterion, consider system or acceptance tests.
3. **Can the test be written first?** For new behavior with clear enough requirements, start test-first to establish the Red–Green–Refactor loop. For unprotected legacy code, you can write test-after to capture verified behavior and improve incrementally.
4. **Which dependencies should be substituted?** Use stubs, fakes, or mocks to isolate units; use real services in a test environment when the goal is verifying integration.
5. **Is feedback fast and reliable enough?** Run small tests frequently, keep broader tests in integration and CI workflows, and address root causes when tests become flaky.

A balanced strategy typically features many fast unit tests, a focused set of integration tests covering risky boundaries, and just enough system/acceptance tests to protect critical flows. This is a guideline for structuring a test suite, not a rigid ratio applied to every project.

## 8. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Unit tests are always written before code." | Unit test only describes scope. It can be written before or after code. |
| "TDD just means writing lots of unit tests." | TDD is the Red–Green–Refactor cycle; test-first thinking can be applied at many levels. |
| "Integration tests must be written after integration is finished." | Integration tests can be written beforehand to guide design and surface unclear contracts early. |
| "JUnit determines which level a test belongs to." | JUnit provides execution and organization mechanisms; the test's scope and dependencies determine its level. |
| "Tests running in CI are tests written at the CI stage." | The pipeline indicates execution timing. Authoring timing is defined by the relationship between test creation and code implementation. |
| "Boundary testing is a separate test level." | Boundary cases are test scenarios and can appear at any level. |

## 9. Check Your Understanding

**Scenario 1:** A developer writes a JUnit test for a discount calculation method, uses a fake for the data repository, runs the test to see it fail, and only then implements the method. Which level and timing is this?

**Answer:** Unit test, written before code (test-first). JUnit is the tool; the fake isolates the dependency; the fail-then-implement cycle matches TDD.

**Scenario 2:** A test creates an order via an API, writes to a real database in a test environment, and reads the order back. The test was added after the feature was completed. How is it classified?

**Answer:** This is an integration test or system test depending on the boundaries and scope defined by the project; it was written after code (test-after). If the test only verifies coordination between the API and database, it is usually classified as integration. If it verifies a complete application flow, it may be classified as a system test.

**Scenario 3:** The team agrees on the criterion "customers get free shipping when an order reaches the threshold," automates that criterion before implementing the ordering flow, and also writes unit tests for the fee calculation function. Are all of these at the same level?

**Answer:** No. The business criterion test may be at the acceptance level; the fee calculation function test is at the unit level. Both can be written before code. One requirement can be protected by multiple tests at different levels.

## Conclusion

Use **test timing** to describe how testing relates to implementation: test-first, concurrent, or test-after. Use **test level** to describe the scope verified: unit, integration, system, or acceptance. When combining both axes properly, teams can apply Red–Green–Refactor at the right scope, use JUnit and test doubles intentionally, check boundary cases where risks arise, and maintain fast feedback when changing code.
