# Selecting a Few End-to-End Flows to Verify Whole-System Coordination

In the **External Communication** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, end-to-end (E2E) testing verifies that a business journey traverses the necessary components of the system and produces an outcome observable by users or other systems. An E2E flow can travel from an API or UI, through application and domain layers, to databases, message queues, and integration gateways.

E2E tests catch coordination issues that unit tests or narrow integration tests may miss: misconfiguration, mismatched data mappings, wrong execution ordering, inconsistent transactions, or unemitted messages. However, each E2E flow is expensive to set up, execute, and diagnose when it fails. Therefore, a sound strategy selects a small number of high-value flows while testing rule combinations and edge cases in faster layers.

## What Does E2E Verify?

An end-to-end test starts at the boundary actually used by callers and finishes when an observable business result appears. For example, in a purchasing feature:

1. A customer submits an order request via the API.
2. The application validates the request and computes pricing.
3. The system checks and reserves inventory.
4. The payment service receives the charge request.
5. The order is persisted with the appropriate status.
6. The system emits a confirmation notification or order event.
7. The user or downstream system can observe the outcome.

An E2E test does not necessarily have to hit every real production service. In a test environment, you can use a payment gateway sandbox, a mock email server, or a test broker to avoid real charges and notifications. What must be verified is that the chosen scope exercises the real application components and that boundaries are configured as expected.

Describe each flow's scope explicitly. For example, "place an order successfully via API, persist to the test database, and send a request to the payment sandbox" is a verifiable description. It states which parts run for real and which are test doubles or sandboxes.

## Why Select Only a Few Flows?

A system can have hundreds of combinations of inputs, roles, states, and external service responses. Testing every combination with E2E makes the suite huge, slow, and hard to maintain. Many cases simply retest the same rule already verified better by unit or integration tests.

A small E2E suite can verify the highest-risk cross-cutting paths:

- The most critical success flow proving core components coordinate properly.
- One or a few critical failure flows proving the system preserves state consistency and executes compensation.
- An authorization or sensitive-data flow if that represents a primary product risk.

The goal is not a fixed count of E2E tests. The goal is reliable evidence for high-value journeys while verifying most variations in faster-feedback layers.

## Criteria for Selecting High-Value Flows

Evaluate each candidate using these questions:

| Criterion | Question to Answer |
|---|---|
| Business value | If this flow breaks, how severely are users or business operations affected? |
| System breadth | Does the flow cross multiple critical components or boundaries? |
| Integration risk | Is failure likely due to configuration, schemas, protocols, transactions, or execution order? |
| Usage frequency | Is this a journey users perform frequently? |
| Representativeness | Does the flow exercise core components without duplicating too many other tests? |
| Observability | Can the outcome be verified via response, persisted state, or events? |
| Stability | Can data and dependencies be controlled so the test runs repeatably? |
| Investigation cost | When it fails, do logs and correlation IDs help locate the root cause? |

Prioritize a flow when it is both important to users, crosses error-prone boundaries, and has clear observable outcomes. Do not pick a flow merely because it has many steps or looks complex; every step should contribute concrete evidence.

## Example: Choosing Two Flows for a Purchasing Workflow

Suppose an e-commerce application has these components: ordering API, order service, inventory, payment gateway, database, and order confirmation events.

An initial E2E suite might select two flows:

| Flow | Outcome to Verify | Risks Covered |
|---|---|---|
| Successful payment | Order is confirmed as paid, inventory is updated, and confirmation event is emitted | Coordination across API, business logic, inventory, payment, persistence, and messaging |
| Declined payment | Order is not marked paid, previously reserved inventory is released, and no success confirmation event is emitted | Error handling, rollback or compensation, and state consistency |

These two flows test two meaningfully different outcomes. Variations such as discount codes, tax brackets, max quantities, address formats, or individual calculation edge cases should be tested in their respective unit or integration layers. There is no need to multiply all those combinations into E2E tests.

If authorization is an especially high risk, a third flow can be added: an unauthorized user cannot place an order on behalf of another account and the other account's data is not exposed. Add a flow when it protects a major risk, not merely to increase test counts.

## Writing the Flow Contract Before Implementation

A good E2E flow has clear preconditions, actions, and expected outcomes. It can be expressed in business language before writing code:

~~~text
Feature: Place Order

Scenario: Successful payment
  Given product P-100 has 5 units in stock
  And customer C-10 has a cart containing 2 units of P-100
  And the payment sandbox approves the transaction
  When the customer submits an order request
  Then the API returns an order ID
  And the order has status PAID
  And inventory has 3 units remaining
  And an OrderPaid event is recorded
~~~

Failure flow:

~~~text
Scenario: Declined payment
  Given product P-100 has 5 units in stock
  And customer C-10 has a cart containing 2 units of P-100
  And the payment sandbox declines the transaction
  When the customer submits an order request
  Then the order does not have status PAID
  And the reserved inventory is released
  And no OrderPaid event is recorded
~~~

The example assumes the system reserves inventory before charging and releases the reservation if payment is declined. If the product has different rules, state the actual contract. Tests must verify the agreed business decision rather than imposing an arbitrary implementation sequence.

## Working Outside-In Toward Inner Layers

For a cross-system feature, outside-in TDD can be used:

1. Write a test at the API boundary describing a critical user journey.
2. Run the test to confirm the flow is not yet supported or part of the contract is missing.
3. Implement the thinnest vertical slice so requests pass through the necessary components.
4. When internal rules emerge, write unit tests for those specific rules.
5. Use test doubles for external services to control responses and failures.
6. Once the smaller pieces pass, rerun the E2E flow to confirm coordination.
7. Refactor components while keeping the end-to-end contract stable.

Do not replace all unit tests with E2E tests. An API flow can prove a customer can place an order, yet is insufficient to test every edge case of a pricing policy. Place each example at the layer giving the best feedback.

## Example End-to-End API Test with JUnit 5

Assume the test environment has started the real application at a base URL, connected a test database, and configured a payment sandbox. A test client sends HTTP requests, while helpers exist only to seed data and query outcomes through controlled test interfaces.

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class CheckoutE2ETest {
    private final CheckoutTestClient api = TestEnvironment.checkoutClient();
    private final TestData testData = TestEnvironment.testData();
    private final OrderReadModel orders = TestEnvironment.orderReadModel();

    @Test
    void customerCanCompletePurchase() {
        String suffix = TestIds.uniqueSuffix();
        String customerId = "customer-" + suffix;
        String productId = "product-" + suffix;

        testData.createCustomer(customerId);
        testData.createProduct(productId, 5, 15_000);
        testData.configurePaymentApproval();

        CheckoutResponse response = api.checkout(
            customerId,
            productId,
            2,
            "idem-" + suffix
        );

        assertEquals(201, response.statusCode());
        assertNotNull(response.orderId());

        OrderView order = orders.findById(response.orderId());
        assertEquals("PAID", order.status());
        assertEquals(30_000, order.total());
        assertEquals(3, testData.availableStock(productId));

        testData.awaitEvent(
            "OrderPaid",
            response.orderId()
        );
    }
}
~~~

The helper classes here represent the HTTP client, test data, and read model in the integration environment. In a concrete project, implement them with your chosen HTTP client or API testing library. Crucially, the primary action must enter through the application's real entry point rather than calling an internal `CheckoutService` method directly.

Assertions cover several key outcomes:

- The API accepts the request and returns an order ID.
- The order is persisted with paid status.
- Total amount matches the cart.
- Inventory changes per contract.
- The required business event is emitted.

Do not assert on every database column or every internal call. Verify only the states and side effects that callers or connected systems depend on.

## Testing Failure Flows and Consistency

A failing E2E flow must verify that the system does not leave behind half-finished state. For example, when the payment sandbox declines a transaction:

~~~java
@Test
void declinedPaymentDoesNotConfirmOrder() {
    String suffix = TestIds.uniqueSuffix();
    String customerId = "customer-" + suffix;
    String productId = "product-" + suffix;

    testData.createCustomer(customerId);
    testData.createProduct(productId, 5, 15_000);
    testData.configurePaymentDecline();

    CheckoutResponse response = api.checkout(
        customerId,
        productId,
        2,
        "idem-" + suffix
    );

    assertEquals(402, response.statusCode());

    OrderView order = orders.findByCheckoutKey("idem-" + suffix);
    assertEquals("PAYMENT_FAILED", order.status());
    assertEquals(5, testData.availableStock(productId));

    testData.assertNoEvent(
        "OrderPaid",
        order.id()
    );
}
~~~

HTTP status codes and business statuses must follow the product's API contract. The example uses 402 for illustration; systems may pick another code. What matters is verifying that a declined payment does not mark the order as paid, reserved stock is handled properly, and no success event appears.

If the system uses eventual consistency, not every state updates within the same request. Wait for business conditions with a bounded timeout instead of asserting too early or using a fixed sleep.

## Handling Messages and Asynchronous Tasks

An end-to-end flow may publish events via a message broker, process them in a worker, and then update a read model. In that case, a successful HTTP response does not prove the entire journey has finished.

Assert using a unique correlation ID or business key to identify the exact event for the test case. For example:

1. Submit the order request with a unique idempotency key.
2. Extract the order ID from the response.
3. Wait for the read model or event store to record `OrderPaid` for that order ID.
4. Assert key status and data.
5. On timeout, fail with a message containing the order ID and last observed state.

Do not wait for a fixed duration assuming the worker finished. Use deadline-bounded polling, callbacks, latches, or a test consumer with a timeout. Timeouts must be generous enough for CI environments yet finite.

If you need to verify a real message broker, run a few integration/E2E tests with a test broker. Most message-handling, retry, and state-transition logic should still be verified quickly using unit tests and a fake broker.

## Controlling External Services

Communication with external services is a common source of flakiness. Payment gateways, email, SMS, mapping, or identity systems can be slow, rate-limited, mutate data, or become unavailable.

An E2E environment should decide every boundary explicitly:

| Dependency | Usage in E2E |
|---|---|
| Application and internal modules | Run real application implementation |
| Database | Test database with real schema and migrations |
| Message broker | Test broker when the flow needs delivery verification |
| Payment gateway | Sandbox or mock server with controllable scenarios |
| Email/SMS | Sink or mock server to inspect content and recipients |
| Non-core third-party services | Fake or stub at the adapter boundary |
| Core integrated external service | Real sandbox in a few controlled contract/integration tests |

Never charge real payments or send emails to real users from routine E2E tests. If the goal is confirming the adapter talks to the provider properly, use a sandbox with provider-approved test data.

Distinguish sandbox results from production systems clearly. A passing sandbox test does not prove every production configuration is right, though it provides evidence of protocol and integration within the test environment's scope.

## Keeping Test Data Isolated and Reproducible

E2E tests often create data across multiple components. Use unique identifiers per test run to prevent collisions between parallel cases or CI workers.

Useful practices:

- Generate distinct customer IDs, product IDs, order keys, and correlation IDs per test case.
- Initialize stock counts and payment states explicitly.
- Never rely on leftover data from prior runs.
- Use admin APIs or fixture loaders dedicated to the test environment.
- Clean up data by test namespace or create an isolated database/schema per test run.
- Keep baseline reference data immutable if multiple cases read it concurrently.
- Use idempotency keys to avoid duplicate orders when tests retry requests.
- Include IDs and correlation IDs in failure messages for investigation.

Never share the same mutable customer or product across E2E tests if cases update carts, inventory, or account balances. One case can mutate another case's input and introduce order-dependent failures.

## Do Not Turn E2E into a Duplicate of Every Test

An oversized E2E suite commonly suffers from:

- Slow runs that discourage teams from running them during development.
- Hard-to-pinpoint failures because many components participate.
- Complex data and environments making tests flaky.
- Assertions coupled to UI or database internals causing false failures on refactoring.
- Multiple tests repeating the same rule across slightly different inputs.
- Maintenance costs growing faster than the value of the evidence gained.

Keep combinatorial rule coverage in unit tests, verify adapters and repositories in integration tests, and reserve E2E for a small number of high-value cross-system journeys.

| Test Layer | Primary Question | Example |
|---|---|---|
| Unit | Does this rule hold for inputs and boundaries? | Discount calculation, permission check, state transition |
| Integration | Do two real components communicate properly? | Repository with database, adapter with broker |
| Contract | Do two systems follow the same protocol? | Request/response with payment provider |
| End-to-end | Does a critical business journey complete across the system? | Customer places an order and receives confirmation |

Each E2E test should have a distinct reason to exist: it proves a coordinated outcome that smaller layers cannot prove individually.

## Keeping E2E Stable in CI

An E2E suite requires repeatable environment provisioning and teardown:

- Boot the exact application version and test dependencies.
- Apply migrations to a clean database or dedicated schema.
- Wait for service health checks before running tests.
- Inject sandbox settings and test secrets via CI's secure secret store.
- Run selected E2E flows with isolated data.
- Collect logs, traces, request IDs, and reports upon failure.
- Clean up data or tear down the environment once finished.

Do not restart all infrastructure for every single assertion. One environment per suite with per-case namespaces works well as long as state stays isolated.

When a test fails, the report should pinpoint which step failed: HTTP response, order status, inventory, event, or external service reply. A generic "expected true" message slows down investigation.

Do not automatically rerun every failed E2E test just to turn builds green. Reruns can help identify flakiness, but record the initial failure and root cause. A test that only passes on retry still signals an environment or concurrency issue needing investigation.

## Diagnosing Failures by Boundary

When an E2E test fails, use collected observations to narrow down the scope:

1. **Request never reaches the application:** check health checks, URLs, ports, auth, and environment config.
2. **API returns auth error:** check tokens, roles, and user test data.
3. **Business logic returns wrong result:** run related unit tests to check the rule.
4. **Database lacks expected state:** check transactions, repositories, migrations, and connections.
5. **Event does not appear:** check outbox, broker, consumer, and correlation ID.
6. **External service responds wrongly:** check sandbox scenario, timeouts, and error mapping.
7. **Fails only when run in parallel:** check shared IDs, namespaces, and cleanup.

An E2E test is an indicator that a journey broke; it does not necessarily pinpoint the exact faulty component. Use logs, traces, and lower-layer tests to locate the defect, then add a small test at the right layer to protect the newly discovered rule.

## Workflow for Selecting and Developing a Small E2E Suite

A team can follow this sequence:

1. **List critical user journeys:** start from product goals rather than an endpoint list.
2. **Assess cross-system risks:** identify flows traversing databases, message brokers, payments, or authorization.
3. **Select representative flows:** prioritize one key success flow and one failure flow involving compensation or data protection.
4. **Write behavioral contracts:** define preconditions, actions, final states, and observable side effects.
5. **Choose environment scope:** decide which components run for real and which external ones use sandboxes or fakes.
6. **Prepare isolated data:** generate unique identifiers and establish clear cleanup.
7. **Automate through real entry points:** send requests or act like a real caller.
8. **Assert a few key outcomes:** responses, persisted state, and required events.
9. **Add fast tests for variations:** push edge cases and rule combinations down to unit/integration tests.
10. **Integrate into CI and monitor stability:** track logs, runtimes, and non-product failure rates.

If an E2E flow becomes hard to follow, structure assertions by stage or add lower-level tests. Avoid splitting one journey into multiple tiny E2E tests if that loses end-to-end meaning; instead, keep one journey test and rely on other tests for internal details.

## Common Mistakes

- **Selecting too many flows:** the E2E suite becomes slow and duplicates unit tests.
- **Testing only happy paths:** misses rejections, timeouts, or rollbacks.
- **Calling internal services directly:** tests bypass the boundary real callers use.
- **Using real production services:** can create unintended live transactions, emails, or data.
- **Using shared mutable fixture data:** cases collide or become order-dependent.
- **Asserting only HTTP 200:** a success response does not prove persisted state and events are right.
- **Waiting for async work via fixed sleeps:** tests become slow and flaky.
- **Asserting deeply into internal schemas:** behavior-preserving refactors break tests.
- **Omitting logs or correlation IDs:** makes cross-service root-cause analysis hard.
- **Retrying to mask failures:** hides signals of environment instability.
- **Skipping cleanup:** leftover data and resources accumulate across runs.

## Pre-Completion Review Checklist

- Does the E2E suite include only a few high-value, high-risk journeys?
- Are key success flows and critical failure branches covered?
- Does each flow have clear preconditions, actions, and final outcomes?
- Does the primary action pass through the application's real entry point?
- Do the database and internal modules run in a representative test configuration?
- Do external services use a sandbox or controlled test doubles?
- Do assertions focus on business outcomes and contractual side effects?
- Does data use unique IDs/namespaces with proper ownership for cleanup?
- Are async tasks awaited by condition with a timeout?
- Do logs, traces, and correlation IDs aid investigation?
- Are variations and edge cases placed in unit or integration tests?
- Do E2E tests run in CI at appropriate stages with monitored stability?

Selecting a few end-to-end flows gives teams evidence that critical components truly coordinate to complete a business journey. Prioritize flows with high user value, significant integration risk, and observable outcomes—typically starting with a core success path alongside an important failure branch. Keep rules and boundary combinations in fast test layers, isolate data and external services, and use E2E as a reliable cross-system confirmation within the TDD cycle.
