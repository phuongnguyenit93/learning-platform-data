# Distinguishing Unit, Integration, Contract, and End-to-End Testing

In a software system, a defect can reside in a business rule, in how components coordinate, in the interface between two services, or across an entire user journey. Consequently, a single type of test can rarely detect every issue at the right speed and level of reliability.

Four common types of tests are **unit tests**, **integration tests**, **contract tests**, and **end-to-end (E2E) tests**. They differ primarily in the scope being verified, the boundaries under test, and the degree of reliance on a real environment.

This lesson helps you choose the right type of test, interpret failure results, and combine them in Test-Driven Development (TDD) following the Red–Green–Refactor cycle.

## 1. Four Test Types Answer Four Different Questions

Imagine a retail application with an order placement flow. A user submits a request through a web UI or API; the order service calculates prices, saves the order to a database, and calls a payment service.

| Test type | Core question | Typical scope verified | Typical dependencies |
|---|---|---|---|
| Unit | Does this small rule or component behave correctly? | A function, class, or logic unit with clear boundaries | Dependencies are typically replaced with fakes, stubs, or mocks |
| Integration | Do components work together properly when connected? | Repository with a database, adapter with a library, or multiple components within a service | Uses one or more real dependencies in a test environment |
| Contract | Do both sides understand and adhere to the same communication agreement? | API, event, schema, or protocol between consumer and provider | Based on a documented contract; provider can run independently during verification |
| End-to-End | Does a complete business flow work from entry point to final outcome? | User journey across multiple layers or services | Uses a production-like system with multiple real components |

These names describe the **goal and boundary of the test**, not the number of lines of code or classes executed. A test might make an HTTP call yet focus on verifying an API contract. Another test might exercise several classes in the same process while focusing on verifying database integration.

### Order Flow Diagram

```text
User
   |
   v
Web UI / API
   |
   v
Order Service -------> Payment Service
   |
   v
OrderRepository
   |
   v
Database
```

- Unit tests focus on pricing rules or decisions about whether an order is allowed.
- Integration tests verify that the repository writes and reads data properly with the database.
- Contract tests verify that the order service and payment service agree on requests, responses, and field semantics.
- End-to-end tests verify that a user can complete an order and receive the appropriate outcome.

## 2. Unit Testing: Verifying Logic in a Small Scope

Unit testing verifies the behavior of a piece of logic that can be tested independently. A unit can be a function, a class, or a small group of closely collaborating objects. The goal is fast feedback and pinpointing fairly accurately which rule is broken.

For example, a store applies quantity-based discounts:

- 0 to 4 items: no discount.
- 5 to 9 items: 5% discount.
- 10 or more items: 10% discount.
- Negative quantity is invalid input.

This logic fits unit testing well because it needs no database, network, or payment service to determine the result.

### Writing Tests First with Red–Green–Refactor

With TDD, start with an example describing the desired behavior. For instance, write a test for 5 items expecting a 5% discount. On the first run, the test fails because the class or method does not exist yet. That is the **Red** step.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "4, 0",
        "5, 5",
        "9, 5",
        "10, 10",
        "15, 10"
    })
    void returnsDiscountRateForItemCount(int itemCount, int expectedPercent) {
        assertEquals(expectedPercent, policy.ratePercentFor(itemCount));
    }
}
```

Then write the minimal code so the tests turn passing (**Green**):

```java
public final class DiscountPolicy {
    public int ratePercentFor(int itemCount) {
        if (itemCount < 0) {
            throw new IllegalArgumentException("itemCount must not be negative");
        }
        if (itemCount >= 10) {
            return 10;
        }
        if (itemCount >= 5) {
            return 5;
        }
        return 0;
    }
}
```

Next, add a test for invalid input and verify the exception:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountPolicyInvalidInputTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void rejectsNegativeItemCount() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.ratePercentFor(-1)
        );
    }
}
```

Once the tests are green, you can improve variable names, extract constants, or simplify structure without changing behavior (**Refactor**). Rerun the tests after each change to catch regressions.

### Boundary Cases to Consider

Unit tests are most effective when checking transition points between branches rather than testing only a single representative value. In the discount example, 4, 5, 9, and 10 matter because they lie right before or at policy transition boundaries.

Depending on the domain, also consider:

- Minimum values, maximum values, and values just outside the valid domain.
- Empty strings, empty lists, `null` values, or missing fields.
- Zero amounts, negative numbers, decimal precision, and rounding.
- Duplicate data, element ordering, and invalid states.
- Timestamps right at day boundaries, time zones, or deadlines.

You do not need tests for every combination of data. Prioritize boundaries, business rules, and cases with severe consequences if handled incorrectly.

### Test Doubles in Unit Testing

When a unit needs to collaborate with another component, test doubles help control dependencies and produce stable responses. Common forms include:

| Type | Purpose | Example |
|---|---|---|
| Dummy | An object passed in but unused in the test | An empty context to satisfy a constructor parameter |
| Stub | Returns predefined data | A repository that always returns a sample customer |
| Fake | A simple working implementation | A repository storing data in a map instead of a database |
| Mock | Records and allows verification of calls | Verifying a service sends the right request to a payment gateway |
| Spy | Wraps a real object and records part of its interactions | Tracking how many times an adapter was called |

For example, when testing `CheckoutService`, you can use a fake repository and a stub for the payment gateway to control returned data. Use a mock only when the interaction itself is a vital part of the behavior under verification, such as ensuring no charge request is sent when the cart is invalid.

Mocking too many internal details makes tests fragile during refactoring even when external behavior remains correct. Prefer verifying observable outcomes; only verify interactions when the order or act of calling that component truly has business significance.

## 3. Integration Testing: Verifying Component Collaboration

A component can be correct in isolation yet still fail when connected to another component. Causes often lie in configuration, data mapping, transactions, serialization, queries, error handling, or assumptions about the environment.

Integration testing verifies a specific connection boundary. For example:

- A repository saves and queries data through a real database.
- An adapter converts data properly between the application and an external library.
- A consumer sends and receives messages properly via a broker.
- Multiple classes within a service collaborate properly when handling a request.

The following example illustrates testing a repository using JUnit 5 and Spring Data JPA:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

@DataJpaTest
class OrderRepositoryIntegrationTest {
    @Autowired
    private OrderRepository orders;

    @Test
    void savesAndReloadsOrder() {
        Order order = new Order("order-42", "customer-7", 12500);

        orders.saveAndFlush(order);

        Order loaded = orders.findById("order-42").orElseThrow();
        assertNotNull(loaded);
        assertEquals("customer-7", loaded.getCustomerId());
        assertEquals(12500, loaded.getTotalInCents());
    }
}
```

This is an illustrative example; the constructor and getters must match the project's `Order` model. The key point is that the test goes through the real repository and persistence mechanism rather than replacing the repository with a mock. Thus, the test can catch entity mapping errors, query issues, or data constraint violations.

### Choosing the Integration Environment

An in-memory database can be used for fast tests if its behavior is close enough to the deployed database. If the application depends on SQL syntax, data types, extensions, or specific behavior of a particular database engine, run tests against that exact database type, typically via a dedicated test container.

An integration environment should have independent test data, clear configuration, and a way to clean up state after each test. For tests using transactions, understand which transactions roll back automatically and which operations run outside those transactions. Never let tests depend on execution order or leftover data from a previous run.

### When to Use Test Doubles at the Integration Level

An integration test typically keeps the component at the boundary being tested real. For instance, when testing a repository, use a real database in the test environment. Distant, hard-to-control dependencies such as an external payment gateway may be replaced by a stub or sandbox.

Document explicitly which dependencies are real and which are substituted. A test that merely calls a mock of a repository cannot prove that the repository integrates properly with the database.

## 4. Contract Testing: Verifying the Agreement Between Two Parties

In a system with multiple services, two parties can be deployed independently yet must agree on how they communicate. A **contract** describes what a consumer is allowed to send, what a provider commits to return, and how both sides interpret the data.

For example, the order service calls the payment API with this request:

```json
{
  "orderId": "order-42",
  "amount": 12500,
  "currency": "VND"
}
```

The contract may specify that on a valid request, the provider returns HTTP `201` and JSON containing a string `paymentId` and a `status` from an agreed set of values. The contract should also describe required fields, optional fields, error formats, status code semantics, and rules such as idempotency if the consumer relies on them.

Contract testing answers the question: **are the consumer and provider still compatible with the published agreement?**

### Consumer-Driven Contracts

With the consumer-driven contract approach, the consumer records the interactions it actually needs from the provider. The contract is saved as a verifiable document or artifact. The provider runs a verification suite to prove that its current version still meets those expectations.

General workflow:

1. The consumer defines the requests and responses required for its behavior.
2. The consumer test suite verifies that the client uses that agreement properly.
3. The contract is shared with the provider via an artifact repository or CI workflow.
4. The provider runs verification against its application to check compatibility.
5. The pipeline blocks releases when a change breaks the contract of a supported consumer.

Tools like Pact support generating and verifying consumer-driven contracts. For APIs using shared schemas, OpenAPI or JSON Schema validation can be combined. Regardless of the tool, contracts should reflect the behavior consumers genuinely rely on, avoiding locking down internal details that are not public commitments.

### How Does Contract Testing Differ from Integration Testing?

Integration testing verifies that components work together in a specific configuration. Contract testing verifies that both sides adhere to an agreement at the communication boundary. A contract test can verify the provider independently based on recorded interactions without running the full consumer and provider simultaneously.

For example:

- An integration test calls the payment service in a test environment and verifies that the request-sending and response-receiving flow works.
- A contract test verifies that the payment service still accepts the request fields and returns the response structure the order service has committed to using.

An endpoint returning HTTP 200 does not guarantee contract compliance. Field names, data types, possible values, and response semantics must also be right.

## 5. End-to-End Testing: Verifying Complete Business Flows

End-to-end testing verifies the system from an entry point close to the user or external system through to the final outcome. For an order flow, the test may open the UI, select a product, confirm the order, and check the confirmation page or order status in the system.

An E2E test can traverse UI, APIs, business services, databases, queues, and other services. Because of its broad scope, it can uncover configuration, connectivity, authorization, or coordination errors that smaller-scope tests cannot see.

Example flow to verify:

1. The user logs in with a test account.
2. The user adds an in-stock item to the cart.
3. The user submits an order request.
4. The system creates the order and processes payment in the test environment.
5. The user sees a confirmation with an order ID; the order status matches the payment result.

E2E tests generally take longer, make failure root causes harder to isolate, and are sensitive to data, network, configuration, or timing. Therefore, keep the number of E2E tests focused on critical journeys such as login, checkout, or refunds. Detailed rules and many combinations of boundary cases should be tested at the appropriate unit or integration level.

### Keeping E2E Tests Stable

- Create isolated, repeatable test data; do not depend on data created by someone else.
- Avoid fixed `sleep` delays. Wait for a condition with an explicit timeout.
- Control clocks, random IDs, and external services when they make results unstable.
- Clean up data after tests or use a separate namespace for each run.
- Verify meaningful business outcomes instead of relying on fragile UI layout details.
- When a test fails, capture logs, requests/responses, and screenshots needed to diagnose the cause.

A test that merely starts the application and calls an internal function is not necessarily an E2E test. Identify the flow's start and end points as well as the real boundaries the test crosses.

## 6. Choosing a Test Type for Each Question

When starting to write a test, identify the boundary that needs protection:

| If you need to know… | Prioritize… | Example |
|---|---|---|
| Whether a business rule handles values and boundaries correctly | Unit | Calculating shipping fee by weight |
| Whether application code saves, reads, or transfers data properly across a dependency | Integration | Repository saving an order to PostgreSQL |
| Whether an API change makes an existing consumer incompatible | Contract | Provider renames the `paymentId` field |
| Whether a user can complete a critical task across the entire system | End-to-End | Logging in and placing an order successfully |

Test levels complement one another. Unit tests give fast feedback and good fault localization. Integration tests check important technical boundaries. Contract tests reduce the risk of interface changes between services. E2E tests verify a select set of high-value business flows.

### Allocating Tests by Cost and Risk

A common strategy is having many unit tests, a moderate number of integration and contract tests, and a small set of E2E tests for critical flows. This is a guideline for balancing feedback and cost, not a mandatory ratio for every project.

If a system has many independent services, contract testing may play a larger role. If the primary risk lies in queries and data transactions, invest more in database integration testing. Allocate tests according to where bugs are likely to occur and the consequences if a bug escapes to production.

### Fitting Test Levels into TDD

TDD usually starts where the rule can be described most clearly:

1. Write a failing unit test for a new behavior or boundary case (**Red**).
2. Write the minimal code to make the test pass (**Green**).
3. Refactor and rerun tests to keep behavior stable (**Refactor**).
4. When the behavior depends on a database, message broker, or adapter, add integration tests to verify that boundary.
5. When changing communication between a consumer and provider, update and verify contracts on both sides.
6. Maintain a few E2E tests for critical journeys to verify the system is configured and wired properly.

Not every change needs all four types of tests. A pure calculation function may need only unit tests. A schema or API change may require integration and contract tests. A new business flow may warrant adding a representative E2E test.

## 7. Common Misconceptions

**"A unit test may only call a single function."** There is no universal rule about the number of functions or classes. What matters is that the logic scope has clear boundaries and controlled dependencies.

**"An integration test must always boot the entire system."** No. An integration test may verify just one repository with a database or one adapter with a library. Scope should be sufficient to test the boundary of interest.

**"A contract test only needs to check HTTP 200."** No. A contract also includes structure, data types, required fields, data semantics, and error representations.

**"Having E2E tests means unit tests aren't needed."** E2E tests struggle to pinpoint exactly which rule broke and are uneconomical for covering all boundary cases. Small-scope tests find bugs sooner.

**"Every test double is a mock."** Stubs, fakes, mocks, and spies serve different purposes. Choose the simplest form sufficient to control dependencies in a test.

**"More tests is always better."** Duplicate, hard-to-maintain tests or tests asserting implementation details can slow down changes without adding much confidence. Place tests at risky boundaries and verify meaningful behavior.

## 8. Practical Workflow When Making a Change

Before writing a test, describe the behavior in one observable sentence, for example: "When an order has at least 10 valid items, the system applies a 10% discount." Then follow these steps:

1. Identify the rule and boundary values; choose unit tests for pure logic.
2. List dependencies the logic needs to call. Use fakes or stubs if the goal is isolating the rule.
3. Identify technical boundaries prone to wiring errors; write integration tests for key boundaries.
4. If changing requests, responses, messages, or schemas between independent components, update contract tests.
5. If the change affects a critical user journey, add or update a representative E2E test.
6. Run fast tests first, then run tests related to changed boundaries and the full test suite according to the project pipeline.
7. When a test fails, classify the cause: logic, integration, contract incompatibility, or E2E environment/flow. Fix the cause and rerun relevant tests.

In JUnit, use test names that express condition and expected outcome, use `@ParameterizedTest` for multiple cases sharing a rule, and use `assertThrows` to verify input errors. Keep tests independent, with explicit data and no reliance on execution order.

## 9. Self-Check Before Finishing

- Can I explain whether the test protects a rule, a connection, an agreement, or a complete journey?
- Does the test use real dependencies at the boundary under test?
- Have cases right before, at, and after business boundaries been considered?
- Are test doubles chosen for the right purpose without coupling the test to implementation details?
- Can the test run repeatably with controlled data and environment?
- If the test fails, is there enough information to localize the root cause?

When you clearly distinguish the purpose of each test type, you can place tests close to the risks they guard against, get rapid feedback during the Red–Green–Refactor cycle, and feel more confident changing both code and component interfaces.
