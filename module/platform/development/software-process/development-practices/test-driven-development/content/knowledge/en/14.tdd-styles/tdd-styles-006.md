# Outer Acceptance Test Loop and Inner TDD Loop

In Test-Driven Development (TDD), a feature can be developed using two nested feedback loops. The **outer loop** starts with an acceptance test describing the outcome a user or stakeholder needs to see. The **inner loop** consists of short Red–Green–Refactor cycles to build each rule and component needed for that outcome.

The outer loop keeps the team aligned with the product goal: a user flow is considered complete only when it satisfies the acceptance criterion. The inner loop supports building logic with fast feedback: each small test specifies a concrete behavior, just enough code is written to turn it green, and structure is then improved. The two loops complement each other; acceptance tests tell you whether the feature slice works from the caller's perspective, while unit tests help locate and fix bugs at small scale.

For example, the requirement "when a customer places an order successfully, they receive a confirmed order with an accurate total" can be checked with an acceptance test at the API or UI. To satisfy that requirement, the team may need small TDD loops for pricing, discounts, shipping fees, inventory checks, and payment orchestration. Once components are integrated, the acceptance test runs again to confirm the full behavior.

## 1. Two TDD loops answer two different questions

The outer loop answers: **can the user complete the intended task and receive the right outcome?** Tests are usually written in business terms, based on a scenario or acceptance criterion. They cross the boundary that a real caller uses, such as a web interface, API, or integration flow.

The inner loop answers: **which small rules must be implemented to produce that outcome?** Tests typically focus on a single class or component, run fast, and isolate dependencies. They help verify edge cases, input errors, calculations, and state transitions without running the entire application.

| Characteristic | Outer loop: acceptance test | Inner loop: small TDD |
|---|---|---|
| Perspective | User, customer, or use case caller | A specific rule or component |
| Goal | Confirm the slice's acceptance criterion | Build and verify small behavior |
| Language | Business examples, Given–When–Then, or API actions | Inputs, outputs, state, and component errors |
| Scope | A flow potentially spanning multiple components | One class, function, or small collaborator |
| Speed | Usually slower due to starting more components | Usually very fast, runnable continuously |
| Dependencies | May use integration infrastructure and controlled test services | Usually replaces external dependencies with stubs or fakes |
| On failure | Indicates the business criterion fails somewhere in the flow | Pinpoints which rule or component is incorrect |

Acceptance tests do not have to be browser tests. An HTTP API test can verify a use case's acceptance criteria. Depending on architecture, tests can run at the UI, API, or application layer, as long as they go through the interface callers actually use and verify meaningful outcomes.

## 2. The outer and inner loop model

The process begins with an acceptance criterion. When the outer test fails because the feature is missing, the team selects a small piece to implement and uses inner TDD to build that behavior. After a small piece turns green, the team integrates it and re-runs the acceptance test. If the acceptance test is still red, continue with the next missing piece.

```mermaid
flowchart TD
    A[Select acceptance criterion] --> B[Write acceptance test]
    B --> C[Run outer loop: RED]
    C --> D[Choose small behavior to build]
    D --> E[Write unit test: RED]
    E --> F[GREEN: minimal code]
    F --> G[REFACTOR: improve structure]
    G --> H[Run unit and related tests]
    H --> I[Integrate completed piece]
    I --> J[Re-run acceptance test]
    J --> K{Criterion satisfied?}
    K -->|No| D
    K -->|Yes| L[Run regression and finish slice]
```

The outer loop typically stays active across many inner loops. An acceptance test may remain red while several unit tests are already green. That is normal: the team is completing parts of the flow incrementally. Mark the acceptance criterion complete only when the outer test is green and observed outcomes match the requirement.

You do not need a unit test for every single line of code. Choose meaningful behaviors and rules, especially parts that can fail independently or have notable edge cases.

## 3. Starting with an observable acceptance criterion

A good acceptance criterion describes condition, action, and outcome. Example for checkout:

**Criterion:** Given a valid cart whose post-discount total is 450,000 VND, sufficient stock, and an approved payment, the system creates a confirmed order, records the payment, and returns a receipt containing the order ID and total.

Before writing the test, clarify assumptions that could change outcomes:

- In what unit is the total calculated, and does it include shipping fees?
- When is an order considered confirmed?
- If payment is declined, is the order saved?
- If a request is retried due to timeout, does the system create a second order or transaction?
- Does the test use a simulated payment service or a controlled sandbox environment?

Do not guess missing business rules. Confirm them with the requirement owner and encode decisions into test examples. If a criterion merely says "order placed successfully," it is not specific enough to distinguish multiple possible outcomes.

## 4. API-boundary acceptance test example

Suppose the application exposes `POST /api/checkouts`. An acceptance test can send an HTTP request and check the status and returned payload. Example using Rest Assured syntax:

```java
import org.junit.jupiter.api.Test;

import static io.restassured.RestAssured.given;
import static org.hamcrest.Matchers.equalTo;

class CheckoutAcceptanceTest {

    @Test
    void confirmsOrderWhenStockAndPaymentAreAvailable() {
        given()
            .contentType("application/json")
            .body("""
                {
                  "cartId": "cart-17",
                  "paymentToken": "token-approved",
                  "requestKey": "checkout-2026-001"
                }
                """)
        .when()
            .post("/api/checkouts")
        .then()
            .statusCode(201)
            .body("status", equalTo("CONFIRMED"))
            .body("totalVnd", equalTo(450000))
            .body("orderId", equalTo("order-91"));
    }
}
```

This is an illustrative example assuming the test environment has already initialized cart `cart-17`, sufficient stock, and a test payment gateway returning approval for the configured token. In a real project, use fixtures or setup APIs per system conventions; do not rely on leftover data from a previous run.

The test does not check which private methods were called, nor does it require the system to use a specific `DiscountCalculator` class. It verifies the result the caller receives over the API. If the API changes internally while returning the exact status, state, and total, the acceptance test should stay green.

An acceptance test can additionally verify by querying a read-order API or inspecting state through a test admin interface. Check underlying storage directly only when that is the right way to confirm the criterion; if a test depends on internal schemas or tables, it can become sensitive to persistence refactoring.

## 5. Using the inner TDD loop for pricing rules

Suppose the acceptance test is red because the total is not yet calculated correctly. One small part of the use case is cart pricing. We can start with a unit test for the discount rule:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {

    @Test
    void appliesTenPercentDiscountAtOrAboveThreshold() {
        DiscountPolicy policy = new DiscountPolicy();

        BigDecimal discount = policy.discountFor(
            new BigDecimal("500000")
        );

        assertEquals(0,
            new BigDecimal("50000.00").compareTo(discount));
    }
}
```

At the Red step, the test may not compile yet if `DiscountPolicy` does not exist. Create minimal declarations so the test can run, then confirm failure because the discount result is incorrect. Do not treat import errors or build configuration errors as Red behavioral evidence.

A minimal Green implementation following the confirmed rule:

```java
import java.math.BigDecimal;

final class DiscountPolicy {
    private static final BigDecimal THRESHOLD = new BigDecimal("500000");
    private static final BigDecimal RATE = new BigDecimal("0.10");

    BigDecimal discountFor(BigDecimal subtotal) {
        if (subtotal.compareTo(THRESHOLD) < 0) {
            return BigDecimal.ZERO;
        }

        return subtotal.multiply(RATE);
    }
}
```

Once green, add tests for values just below and above the threshold. If needed, refactor constant names or extract rules for readability. The unit test does not need to start an HTTP server, database, or payment gateway because `DiscountPolicy` only calculates.

The outer acceptance test may still be red because other pieces such as shipping fees, inventory, or saving orders are not yet integrated. That is the signal to pick the next small TDD step.

## 6. Using inner loops for each use case behavior

An ordering flow can be split into independently testable behaviors:

| Required behavior | Appropriate inner test | Role of the acceptance test |
|---|---|---|
| Sum line items | Unit test for `OrderPricing` | Confirms the final total received by caller is right. |
| Apply discount | Unit test for `DiscountPolicy` | Confirms displayed price and amount due are right. |
| Calculate shipping fee | Unit test for `ShippingPolicy` | Confirms order total reflects the right fee. |
| Prevent reserving past stock | Unit test for domain rule and integration test for adapter | Confirms caller receives proper rejection when out of stock. |
| Handle declined payment | Unit test for orchestration with stub gateway | Confirms user receives proper status and message. |
| Save confirmed order | Unit test for use case with fake repository and integration test for real repository | Confirms successful flow creates a queryable order. |
| Resend same request key | Unit test for idempotency logic and integration test for storage | Confirms no duplicate transaction or order is created. |

Not every row in the table is needed for a simple acceptance criterion. Pick the behaviors the requirement truly needs and split them in an order that yields integratable results. If a rule carries transaction or concurrency risk, unit tests are not enough; test the adapter in a suitable environment.

## 7. Distinguishing acceptance, integration, and unit tests

All three test types can appear in the two-loop workflow without replacing each other:

- **Unit tests** verify small logic in a controlled environment. They keep the inner Red–Green–Refactor loop fast and easy to diagnose.
- **Integration tests** verify that two or more components work together over real connections, such as a repository with a database or a client with an HTTP stub server.
- **Acceptance tests** verify a business criterion from the user or caller's perspective. They may span many components, yet do not necessarily need every external system in production form.

Acceptance tests are not synonymous with full end-to-end scenarios running all real infrastructure. An API acceptance test can use a simulated payment provider and test database to verify application behavior. Criteria around integrating with real providers need dedicated contract or integration tests.

| Test type | Example in checkout feature | Bugs commonly caught |
|---|---|---|
| Unit | `DiscountPolicy` applies the threshold accurately. | `>=` condition written as `>`. |
| Integration | `JdbcOrderRepository` saves and reads orders back. | Incorrect mapping, transaction, or schema. |
| Contract | Payment client sends request and parses response per contract. | Provider changed schema or status code. |
| Acceptance | Caller submits checkout and receives confirmed order with right total. | Business flow has not wired components together properly. |
| End-to-end | User completes checkout on a production-like environment. | Configuration or cross-system interaction errors. |

Place each test at the lowest level that can reliably prove what needs checking. Use acceptance tests for behaviors valuable to users, not for covering every minor data variation already covered by unit tests.

## 8. Choosing a vertical functional slice

When an acceptance test is red, avoid implementing entire technical layers horizontally before having a complete user flow. For example, do not build all repositories, controllers, services, and adapters for every order operation before wiring anything together. Choose a vertical slice: a small path from request to response.

A first slice might be:

1. Receive checkout request.
2. Load prepared cart.
3. Compute total and fees per current rules.
4. Use test payment gateway to receive approval.
5. Save order and return receipt.

At each step, use small TDD loops to build the needed rules or adapters. Once wired, run the acceptance test. If the outer test turns green, the team has completed a usable behavior; subsequent variants can be added via separate criteria and slices.

Vertical slices shorten user feedback latency and surface cross-layer integration issues early. However, they do not mean skipping architectural design or non-functional requirements; they are simply a way to bring verifiable value into the system early.

## 9. Handling red acceptance tests when all unit tests are green

This is a common situation in the outer loop. Individual rules may be right, while integration or flow wiring is not yet right.

| Symptom | Possible cause | How to investigate |
|---|---|---|
| API returns 404 | Route not registered or test calls wrong path. | Check routes and endpoint contract. |
| API returns 400 | Invalid request or schema mismatch. | Inspect validation response and test payload. |
| API returns 500 | Orchestration, mapping, or dependency error. | Check logs and stack traces; reproduce in integration test. |
| Total wrong despite green pricing unit tests | Use case passes wrong data or skips a policy. | Trace data crossing each boundary without weakening assertions. |
| Order not saved | Repository not injected or transaction failed. | Write/run integration test for adapter and wiring. |
| Test times out | Uncontrolled external dependency or bad async wait. | Use test service, deterministic timeout, and conditional waiting. |
| Test fails only on CI | Environment-dependent config, data, or timing. | Fix fixtures, locale, timezone, and resources. |

Do not alter passing unit tests just to match a broken acceptance result. Find the seam between components and add the smallest integration test that can reproduce the bug. Acceptance tests tell you a flow issue exists; integration tests pinpoint the boundary.

## 10. Handling green unit tests when acceptance tests fail due to environment

Acceptance tests depend on more parts, so product bugs must be separated from environment failures. If the test database is uninitialized, the payment stub is not ready, or fixtures were not loaded, tests can fail red before behavior is even checked.

Check:

- Do tests initialize and clean up data independently?
- Are external gateways pointed to the right test endpoints or sandboxes?
- Are there dependencies on time, timezone, locale, or execution order?
- Are asynchronous states awaited with clear conditions rather than `Thread.sleep`?
- Does failure happen during setup, request, business processing, or final assertion?
- Can it be reproduced with a smaller integration test?

If the failure stems from setup, fix the fixture or environment and re-run. Do not treat a database connection error as evidence that business logic failed. If an acceptance test is designed to verify a real external system, manage credentials, quotas, timeouts, and test data per project policy.

## 11. Keeping acceptance tests few but valuable

Acceptance tests are usually slower than unit tests and have more failure points. Focus on flows delivering clear business value:

- Core happy path.
- Key rejection outcomes that users must handle differently.
- High-risk authorization or sensitive-data boundaries.
- Critical cross-system integration behaviors.
- Severe regressions that previously occurred at the flow level.

Do not repeat every value around a threshold in acceptance tests if unit tests already thoroughly verify the rule. For instance, values 499,999, 500,000, and 500,001 can be checked in fee-policy unit tests; the acceptance test only needs a few representative examples to confirm the use case applies that policy properly.

An acceptance test should verify outcomes from the caller's perspective, without checking individual private calls, helper ordering, or internal schema details. If a test breaks after a behavior-preserving refactor, check whether the test depends on implementation details.

## 12. Avoiding replacing small tests with acceptance tests

Several problems arise when a team writes only acceptance tests:

- Bugs are discovered late, after many components are involved.
- Failure messages struggle to point to which small rule broke.
- Every edge case requires running the entire slow flow.
- Tests require heavy data and configuration just to verify a simple calculation.
- Refactoring one component can break many acceptance tests simultaneously.

Conversely, having only unit tests without acceptance tests may give you individually correct classes without proving users can complete their tasks. Both feedback levels are needed.

For example, a green `DiscountPolicyTest` does not prove checkout actually uses that discount policy. `CheckoutAcceptanceTest` verifying the final total catches a use case that forgot to apply the discount. The two tests verify two different things.

## 13. Working with test doubles across the two loops

The inner loop typically uses stubs, fakes, or mocks to isolate a rule. The outer loop may use an integration environment with controlled test services. Do not apply the exact same substitution strategy to every test.

| Dependency | Inner loop | Outer loop |
|---|---|---|
| Repository | Fake or mock depending on behavior to test | Real test database when criterion must verify persistence |
| Payment gateway | Stub returning approved/declined; mock when verifying transaction is part of contract | Payment simulator or sandbox matching acceptance scope |
| Clock | `Clock.fixed(...)` | Fixed or controlled time in test environment |
| Message broker | Fake publisher or stub consumer | Test broker when message flow is part of criterion |
| HTTP service | Stub response to check client handling | Contract test or provider sandbox when verifying compatibility |

Test doubles must reflect the contract. If a fake repository permits states the real database rejects, an acceptance test can pass falsely when using fakes across the whole flow. Use integration or contract tests to verify properties fakes cannot simulate.

## 14. Example: adding the declined-payment case

After the happy-path acceptance test passes for approved payment, the team can add a second criterion: when the payment gateway declines, the caller receives a payment-failed status and no confirmed order exists.

The new acceptance test describes the caller's outcome:

```java
@Test
void doesNotConfirmOrderWhenPaymentIsDeclined() {
    given()
        .contentType("application/json")
        .body("""
            {
              "cartId": "cart-18",
              "paymentToken": "token-declined",
              "requestKey": "checkout-2026-002"
            }
            """)
    .when()
        .post("/api/checkouts")
    .then()
        .statusCode(402)
        .body("status", equalTo("PAYMENT_DECLINED"));
}
```

The status code here is an example based on a hypothetical API contract; your project should use agreed statuses and schemas. The test fixture must configure the payment test service to return a decline for the chosen token.

Internally, write small tests for how the use case handles the payment result. You can use a stub gateway returning `DECLINED` and a fake repository to confirm no confirmed order is saved. Then wire it into the endpoint and re-run the acceptance test. If the system stores a failed-checkout record for reconciliation, the test should verify that exact contract rather than assuming "no record exists."

## 15. Maintaining feedback speed

Two loops only work if the team can run them frequently. Practices that prevent the outer loop from slowing down the inner loop:

- Run related unit tests after every small change.
- Run acceptance tests selectively for the criterion currently under development.
- Run integration tests for boundaries that just changed.
- Run the full appropriate test suite before finishing a feature slice or creating a build.
- Use isolated data and reset state between acceptance tests.
- Fix time, IDs, and external service responses when they are not what is under test.
- Capture enough logs or traces to quickly pinpoint failing boundaries.
- Do not run full-application acceptance tests for every small edit when a unit test provides equivalent feedback.

CI can split pipelines into stages: unit tests run frequently, integration tests run when adapters or related configs change, and acceptance tests run for critical flows and on integration branches. Exact splits depend on runtime, risk level, and release practices.

## 16. Common mistakes when using two loops

- **Writing overly broad acceptance tests:** one test checks multiple unrelated use cases, making failures hard to diagnose.
- **Waiting for acceptance tests to turn green before writing unit tests:** the team loses fast feedback and tends to make large changes.
- **Writing too many unit tests disconnected from criteria:** tests may check individual classes without delivering user value.
- **Using mocks at every layer:** acceptance tests no longer reflect real flows because every outcome is pre-configured.
- **Letting acceptance tests depend on shared data:** results vary with execution order or previous runs.
- **Weakening assertions to pass tests:** relaxing criteria instead of fixing product behavior.
- **Equating acceptance with full end-to-end:** adding unnecessary cost and flakiness.
- **Skipping outer test re-runs after integration:** green unit tests do not prove the flow is wired properly.
- **Confusing environment errors with behavior bugs:** broken setup is mistaken for faulty product logic.

## 17. Practical workflow for a feature slice

A practical workflow can follow:

1. **Clarify the criterion:** write a business example with observable preconditions and outcomes.
2. **Write the acceptance test:** call the API or UI from the caller's perspective; run it and confirm it is red because the feature is incomplete.
3. **Pick the next small behavior:** identify the rule or boundary blocking the acceptance test from passing.
4. **Write a Red unit test:** describe the small behavior through the component's API.
5. **Implement Green:** write minimal code satisfying the test while keeping existing tests green.
6. **Refactor:** improve names, responsibilities, and dependencies while tests protect behavior.
7. **Repeat the inner loop:** continue with other needed rules or components.
8. **Integrate the slice:** connect adapters and use cases, running appropriate integration tests.
9. **Run the acceptance test:** verify the criterion end-to-end at the chosen boundary.
10. **Diagnose and finalize:** if still red, locate the faulty boundary; if green, run regression and review related criteria.

## 18. Two-loop TDD review checklist

Before marking an acceptance criterion complete, check:

- [ ] Is the criterion written in terms of caller-observable behavior and outcomes?
- [ ] Does the acceptance test cross the real usage boundary of the feature?
- [ ] Did the test fail red because behavior was unimplemented rather than due to broken setup or environment?
- [ ] Do important small rules have dedicated unit tests with fast feedback?
- [ ] Do inner tests focus on behavior rather than private methods or implementation structure?
- [ ] Are external dependencies substituted or controlled at the right layers?
- [ ] Do boundaries needing real databases, brokers, or providers have integration/contract tests?
- [ ] Does the acceptance test verify sufficient business outcomes without duplicating every unit-test edge case?
- [ ] After integration, was the acceptance test re-run and confirmed green?
- [ ] Is test data isolated, stable, and repeatable on CI?

The outer acceptance loop keeps work anchored to the outcomes users need; the inner TDD loop helps build each rule with fast, precise feedback. When teams alternate between the two loops, each feature slice is guided by clear acceptance criteria, implemented in small steps, and re-verified through the actual usage flow. This avoids both pitfalls: individual components passing while the feature fails to work, or a large acceptance test failing with no clue where to start fixing.
