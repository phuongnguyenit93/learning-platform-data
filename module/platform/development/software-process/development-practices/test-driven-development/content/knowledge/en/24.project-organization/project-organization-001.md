# Organizing Test Suites by Component, Behavior, and Boundary

As a project developed with Test-Driven Development (TDD) grows, the number of tests grows along with it. If all tests reside in a few large classes, or are named after implementation details, the team will find it hard to locate the right test, understand what is covered, and determine which group to run when code changes. A well-structured test suite helps readers find the behavior they need to verify, understand which component is responsible, and recognize which boundary is being tested.

There are three useful perspectives when organizing a test suite:

- **By component:** tests are placed near the component or package they verify.
- **By behavior:** tests are grouped by use case, business rule, or scenario that users and the system care about.
- **By boundary:** tests are separated by where components communicate, such as HTTP, databases, message queues, or external services.

These three perspectives complement one another. Directory structure can reflect components or features, test names express behavior, and dedicated packages or tags help identify which boundary a test verifies. You do not need to pick a single approach for the entire project; choose a structure that makes tests easy to find, easy to read, runnable at the right scope, and minimally coupled to internal details.

## 1. Organizing by Component

Organizing by component places tests alongside or mirroring the package structure of production code. This approach works well when a project has modules or packages with clear responsibilities, such as `orders`, `payments`, `inventory`, and `customers`.

A simple Java structure might look like this:

```text
src/
  main/
    java/com/example/shop/
      orders/
        PlaceOrderService.java
        OrderRepository.java
      payments/
        PaymentGateway.java
      inventory/
        InventoryService.java
  test/
    java/com/example/shop/
      orders/
        PlaceOrderServiceTest.java
        OrderPricingTest.java
      payments/
        PaymentAdapterTest.java
      inventory/
        InventoryServiceTest.java
```

A developer opening `PlaceOrderService.java` can quickly find `PlaceOrderServiceTest.java`. When a component changes, the team can also easily identify the closest test area to review.

**Advantages:**

- Easy to navigate because the test structure mirrors production packages.
- Helps clarify ownership by module or responsible team.
- Convenient for running tests for a single package or component.
- Makes untested areas obvious when reviewing a new component.

**Limitations:**

- Easy to slip into organizing tests around class and method names rather than business behavior.
- A single use case may span multiple components; splitting tests across multiple locations makes it hard to see the full flow.
- When refactoring or renaming classes, test paths may change even though behavior has not changed.

To mitigate these drawbacks, test names should describe behavior instead of repeating method names. `rejectsOrderWhenInventoryIsInsufficient` makes what must hold true much clearer than `testPlaceOrder2` or `callsReserveMethod`.

## 2. Organizing by Behavior

Organizing by behavior starts from what the system must do. Tests are grouped by use cases, rules, or product capabilities such as placing an order, canceling an order, issuing refunds, calculating shipping fees, and managing inventory.

For example, a group of tests for order placement behavior might include:

- Successfully placing an order when items are in stock and payment is approved.
- Rejecting an order when inventory is insufficient.
- Releasing reserved inventory when payment is declined.
- Not creating a paid order when the payment gateway fails.
- Not charging twice when a request is retried with the same idempotency key.

These tests describe the business contract from the user's perspective. Readers do not need to know how many internal service classes exist to understand what the system needs to do.

A feature-based structure might look like:

```text
src/test/java/com/example/shop/
  order_placement/
    PlaceOrderSuccessTest.java
    PlaceOrderFailureTest.java
    PlaceOrderRetryTest.java
  order_cancellation/
    CancelOrderTest.java
    CancelPaidOrderTest.java
  shipping/
    ShippingEligibilityTest.java
    ShippingFeeCalculationTest.java
```

Directory names can follow team conventions; in Java, packages typically use lowercase without hyphens. Whether grouping by feature or by package, keep naming consistent and avoid creating too many directories that hold only a single simple test.

**Advantages:**

- Tests reflect requirements and business language.
- Easy to trace acceptance criteria to test cases.
- Supports discussions with product owners, analysts, and QA.
- Often more resilient when internal class structure changes.

**Limitations:**

- A behavior may involve multiple components, making it hard to decide where to place a test.
- If tests grouped by use case are too broad, they can turn into slow integration tests.
- Tests verifying the same component may end up scattered across multiple feature groups.

A common solution is to keep unit tests near component packages while naming them after behavior, and to group higher-level tests that span multiple components by feature or use case.

## 3. Organizing by Boundary

A boundary is where data or calls cross from one part of the system to another. Common boundaries include:

- HTTP controllers receiving requests and returning responses.
- Repositories translating domain objects into database queries.
- Adapters calling payment APIs or third-party services.
- Producers and consumers exchanging messages through a broker.
- The application communicating with the filesystem, cache, email, or identity systems.

Tests at boundaries typically need to verify data mapping, error handling, protocols, and contracts. They can be organized separately to distinguish them from unit tests of pure logic.

Example structure:

```text
src/test/java/com/example/shop/
  unit/
    orders/
    pricing/
  boundary/
    http/
      PlaceOrderControllerTest.java
    persistence/
      SqlOrderRepositoryIT.java
    messaging/
      OrderEventConsumerIT.java
    external/
      PaymentGatewayContractTest.java
  acceptance/
    PlaceOrderAcceptanceTest.java
```

The `IT` suffix is commonly used for integration tests by project convention; it is not a mandatory Java rule. You can use separate packages, separate source sets, or JUnit tags to select test groups.

**Advantages:**

- Makes it clear which tests require infrastructure or external systems.
- Supports running fast unit tests frequently and running integration tests at the appropriate stage in CI.
- Helps pinpoint data mapping, configuration, or protocol errors in the right place.
- Makes it easy to identify tests that need dedicated environments such as a database container or broker.

**Limitations:**

- A single test may exercise multiple boundaries and be hard to classify based on directories alone.
- If boundaries are split too rigidly, tests may duplicate setup or assertions.
- Simply naming something "integration" does not state which contract the test is verifying.

State the boundary and target clearly in the test name or description. `SqlOrderRepositoryIT_persistsOrderAndReadsItBack` communicates far more clearly than a generic name like `DatabaseTest`.

## 4. Combining the Three Perspectives

A practical structure usually combines all three:

| Perspective | Used to answer | Appropriate place to express |
|---|---|---|
| Component | Which area of code does this test belong to? | Package or directory near the component |
| Behavior | What must the system do under which condition? | Class name, method name, test description, and use-case grouping |
| Boundary | Which connection or translation does the test verify? | Package/tag/source set for unit, integration, contract, and acceptance |

For example, `orders/PlaceOrderServiceTest` belongs to the `orders` component, its test names describe order-placement behavior, and because it uses fakes for outbound ports it should be classified as a unit test. A `persistence/SqlOrderRepositoryIT` test belongs to the persistence boundary, verifies the repository contract against a real database, and is tagged as integration.

Do not force a test to appear in multiple directories or duplicate tests to satisfy all three classifications. Choose one primary location, then use names, tags, or metadata to add searchable information.

## 5. Classifying by Test Level

Beyond location, a test suite should distinguish test levels because each level has different speed, scope, and dependencies.

| Level | Typical scope | Dependencies | Goal |
|---|---|---|---|
| Unit test | A function, class, or small group of objects | Real in-memory objects; fake/stub/mock when needed | Fast feedback on logic and rules |
| Component test | A component together with its close collaborators | May use adapters or local infrastructure | Verify the behavior of a component as a unit |
| Integration test | Two or more components or real wired adapters | Database, broker, filesystem, or test service | Verify components collaborate properly |
| Contract test | One side of an interaction against an agreed contract | Simulated provider/consumer or test harness | Detect contract drift between two systems |
| Acceptance/E2E test | Business flow from UI or API to final outcome | Near-complete application environment | Confirm user behavior or acceptance criteria |

This is a classification by scope, not a quality ranking. Unit tests are not inherently superior to integration tests; each type answers a different question. The suite needs enough coverage across levels to match the risk, without pushing every simple rule up to E2E where tests become slow and hard to diagnose.

## 6. Example Package Organization and Test Naming in Java/JUnit 5

Suppose an e-commerce application has use cases for placing orders, calculating prices, and persistence. A simple structure:

```text
src/test/java/com/example/shop/
  orders/
    PlaceOrderServiceTest.java
    OrderCancellationTest.java
    OrderIdempotencyTest.java
  pricing/
    ShippingPolicyTest.java
    DiscountPolicyTest.java
  adapters/
    http/
      PlaceOrderControllerTest.java
    persistence/
      SqlOrderRepositoryIT.java
    payment/
      PaymentGatewayContractTest.java
  acceptance/
    CustomerPlacesOrderTest.java
```

Method names should describe the condition and expected outcome. A readable convention is `doesExpectedBehavior_whenCondition` or `expectedOutcome_whenCondition`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class PlaceOrderServiceTest {
    @Test
    void returnsOutOfStock_whenInventoryCannotReserveItems() {
        // Arrange: fake inventory reports insufficient stock.
        // Act: invoke the place-order use case.
        // Assert: result is OUT_OF_STOCK and no payment is charged.
    }

    @Test
    void marksOrderPaid_whenPaymentIsApproved() {
        // Arrange: inventory reserves items successfully, payment stub returns APPROVED.
        // Act: invoke the place-order use case.
        // Assert: order has status PAID.
    }
}
```

The method bodies above are skeletons illustrating naming and the Arrange–Act–Assert structure; in real tests, replace the comments with concrete fixtures, invocations, and assertions. You do not need to cram every data detail into the method name; the name should simply be enough for a reader scanning the test list to understand the scenario.

## 7. Using JUnit Tags to Classify Tests

JUnit 5 lets you attach `@Tag` to classify tests by level, duration, or environment requirements. For example:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    @Test
    @Tag("unit")
    void grantsFreeShippingAtMemberThreshold() {
        // Test policy logic without external infrastructure.
    }
}

class SqlOrderRepositoryIT {
    @Test
    @Tag("integration")
    @Tag("database")
    void persistsOrderAndReadsItBack() {
        // Test adapter against a test DBMS.
    }
}
```

Tags can be used to select tests in the IDE or build tool. Agree on a small, clearly defined set of tags, for example:

- `unit`: fast tests that require no external infrastructure.
- `integration`: tests verifying real connections between components or adapters.
- `contract`: tests verifying provider/consumer contracts.
- `acceptance`: tests verifying user-level acceptance criteria.
- `slow`: tests with long execution times or special resource needs.

Do not attach too many overlapping tags with the same meaning. A test can carry multiple tags if they represent independent dimensions, such as `integration` and `database`.

## 8. Separating Fixtures and Test Data Appropriately

A fixture is the data and objects prepared to run a test. How fixtures are organized directly affects suite readability and independence.

- Keep fixtures used by only one test class close to that class, typically as private factory methods or a small builder.
- Share a factory when multiple tests genuinely share a data-creation rule and the factory has a clear name.
- Place large, static, or multi-variant data in test resources when embedding it in code hurts readability.
- Create fresh state for each test if objects are mutable; avoid mutable static collections.
- Use valid default values, while keeping the condition that determines the outcome visible right inside the test.
- Avoid a giant `TestUtils` class filled with unrelated helpers.

For example, a simple builder can help construct a valid order:

```java
final class OrderBuilder {
    private String id = "order-1";
    private String sku = "BOOK-1";
    private int quantity = 1;
    private long totalInCents = 2_500;

    OrderBuilder withQuantity(int quantity) {
        this.quantity = quantity;
        return this;
    }

    OrderBuilder withTotal(long totalInCents) {
        this.totalInCents = totalInCents;
        return this;
    }

    Order build() {
        return new Order(id, sku, quantity, totalInCents);
    }
}
```

A test can write `new OrderBuilder().withQuantity(2).build()`. A builder should keep only minimal defaults and necessary methods; if it turns into a complex framework, preparing test data becomes harder to understand than a simple constructor or factory.

## 9. Organizing Tests for Architectural Boundaries

In an architecture with ports and adapters, classify tests by the adapter's role:

| Boundary | What to verify | Common testing approach |
|---|---|---|
| Inbound port / use case | Application rules and outcomes | Unit/component tests with fakes for outbound ports |
| HTTP adapter | Request mapping, validation, status codes, and responses | Web slice test or adapter test with a fake use case |
| Repository adapter | Entity mapping, SQL, constraints, transactions | Integration test with an appropriate DBMS |
| Payment adapter | Request/response mapping, timeouts, and provider errors | Contract test or test with an HTTP stub; provider sandbox testing when needed |
| Message consumer | Deserialization, message handling, ack/retry/dead-letter | Component/integration test with an appropriate broker or harness |

Do not use a single E2E test to replace all boundary tests. When an E2E test fails, the cause may lie across many layers and be hard to locate. Narrow adapter tests pinpoint the exact issue; E2E tests confirm the overall flow at the user level.

## 10. Keeping the Suite Fast and Easy to Run

A large test suite needs an appropriate execution strategy. It can be divided into groups:

1. **Fast feedback loop:** unit tests and component tests run frequently during development.
2. **Boundary checks:** integration and contract tests run when adapters, schemas, messages, or APIs change; usually run in CI.
3. **User flows:** acceptance/E2E tests run against a dedicated environment at appropriate stages.
4. **Specialized tests:** stress, performance, or tests requiring special infrastructure run on a schedule or in a separate pipeline.

Grouping must not cause important tests to disappear from the pipeline. Define clearly which groups run locally, on pull requests, and before release. If a test is removed from the pipeline because it is slow or flaky, it needs an owner and a plan to resolve it.

Principles for keeping the suite stable:

- Each test prepares its own data and does not depend on execution order.
- Clean up resources such as servers, containers, temporary files, and executors after the test.
- Use explicit time, locale, and configuration instead of machine defaults.
- Never call production services or use production data in automated tests.
- When a test fails, its message should identify the behavior and relevant data.
- Rerun flaky tests to investigate the root cause, rather than just adding retries to mask failures.

## 11. Avoiding Over-Organization

A test suite does not need deep directory hierarchies, base classes, and helpers just to create the appearance of structure. Signs that test design is becoming overcomplicated include:

- Having to open multiple parent classes or helpers to figure out what a test actually verifies.
- A test class with only one method requiring multiple package levels and configurations.
- Duplicating the same test in both component and behavior directories.
- A base test containing numerous customization hooks that make subclasses hard to follow.
- Having so many near-duplicate tag values that nobody knows which tag to apply.
- Tests needing to know private method names or internal call sequences to run properly.

Start with the simplest structure that fits your current scale. Only add packages, tags, or test harnesses when the team hits real friction in searchability, selective execution, or requirement traceability, to solve that specific problem.

## 12. Process for Setting Up a Project Test Suite Structure

1. **Identify the main components.** List modules/packages by business or technical responsibility.
2. **List key use cases and behaviors.** Use requirements and acceptance criteria to determine needed test groups.
3. **Mark boundaries.** Identify where HTTP, persistence, messaging, filesystem, or external services exist.
4. **Choose the test level for each behavior.** Put small logic into unit tests; verify adapters and integration at the appropriate layer.
5. **Choose directory/package structure.** Prefer aligning with production code or feature groups; avoid creating duplicates.
6. **Set naming conventions.** Test names describe conditions and outcomes; class names tie to components or use cases.
7. **Set up tags and execution groups.** Create only the groups needed for feedback loops and CI.
8. **Define fixture usage conventions.** Keep fixtures local first; share only when a real need arises.
9. **Check discoverability.** A new team member should be able to find tests for a behavior and tests for an adapter without knowing the entire architecture.
10. **Adjust as the project evolves.** As modules or use cases grow, refactor the test structure so it continues to reflect current responsibilities.

## 13. Test Suite Structure Review Checklist

- Does each test have a clear primary location by component or feature?
- Do test names express behavior, conditions, and expected outcomes?
- Do unit-level tests avoid unnecessary infrastructure dependencies?
- Are boundary tests identified and executed in the appropriate group?
- Are there contract tests for critical interactions between consumers and providers?
- Do acceptance tests focus on user flows and acceptance criteria?
- Are fixtures concise, easy to understand, and independent across tests?
- Are tags few, meaningful, and applied consistently?
- Can tests run individually and independent of execution order?
- Does the team know which tests run locally, on pull requests, and before release?
- When a test fails, can readers quickly locate the relevant component and behavior?

Good test suite organization helps the team find the right evidence for every change. Component-based structure aids code navigation; behavior-based grouping keeps requirements front and center; boundary-based classification clarifies where integration verification is needed. Combining these perspectives with meaningful test names, concise fixtures, and clear execution groups ensures the test suite continues to support the Red–Green–Refactor feedback loop as the project scales.
