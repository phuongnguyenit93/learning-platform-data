# Separating Independent Scenarios for Easy Failure Diagnosis

A test should help readers quickly understand which behavior is being tested and what went wrong when the test fails. If a test method sequentially creates an account, logs in, adds items, places an order, and pays, a bug in the last step can turn the entire test red. Readers must trace through multiple actions to find the root cause, while the report only states that one large scenario failed.

Separate scenarios that can fail independently into distinct tests. Each test prepares its own conditions, executes the relevant action, and asserts the expected outcome. When a test fails, the test name and assertion pinpoint the behavior to inspect. If multiple datasets differ only in values while testing the same rule, parameterized tests can keep the structure concise while still distinguishing each case in the report.

This lesson belongs to the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, chapter **Test Structure**. The module practices TDD following the Red–Green–Refactor cycle, using JUnit, test doubles, boundary testing, and dependency handling to receive fast feedback and change code safely.

## 1. Why Separate Independent Scenarios?

A large test can run through many business steps, but when it fails, diagnostic information is often insufficiently specific. For instance, a test `customerCanCompletePurchase()` might perform registration, authentication, adding items to the cart, applying a coupon, creating an order, and paying. If the test fails, the cause could lie in any step or in the interaction between them.

When split into smaller tests, the report can clearly indicate:

- `rejectsRegistration_whenEmailIsMalformed()` – the email validation rule failed.
- `rejectsOrder_whenInventoryIsInsufficient()` – the behavior rejecting orders on insufficient stock is incorrect.
- `appliesDiscount_whenCouponIsValid()` – coupon application has an issue.
- `marksOrderAsPaid_whenPaymentIsApproved()` – status update after successful payment is wrong.

Separating tests by independent behavior provides the following benefits:

- **Fault localization:** the test name points out the failing rule or condition.
- **Reduced investigation effort:** developers do not have to read an entire long scenario to locate the failing action.
- **Reduced inter-test dependencies:** one test does not need to run before another to create data or state.
- **Easy to rerun:** you can rerun only the failing test while investigating and fixing the bug.
- **Supports TDD:** each Red–Green–Refactor cycle focuses on one small, verifiable behavior.
- **Maintainability:** changing one rule is less likely to affect tests verifying other rules.

Separating tests does not mean every assertion must live in its own method. One test can verify multiple aspects of the same business outcome. What should be separated are scenarios with independent goals, conditions, or outcomes.

## 2. Identifying Scenarios to Split

Consider splitting a test when a single method tests different behaviors or has multiple independent reasons to fail. Common signs include:

### Actions Testing Different Rules

If a test checks both account registration and sending a confirmation email, the two behaviors can be tested separately. Registration might succeed while email sending fails; or registration might be rejected before any email is sent. Separating them pinpoints exactly which contract has an issue.

### Different Outcome Branches

If the same operation can succeed, be rejected, or encounter a dependency error, each outcome can be a separate scenario. For instance, approved payment and declined payment produce different order states and should therefore have separate tests.

### Independent Input Conditions

An empty cart, an invalid quantity, and insufficient inventory are three conditions that can cause an order request to be rejected. Each condition may require its own error message or error code, so each should have a separate test.

### Different Initial States

A cancel command may be valid when an order is pending but invalid when the order has already been shipped. Two initial states lead to two different outcomes; they should be expressed clearly in separate tests.

### Dependencies Returning Different Responses

If a payment service can return approved, declined, or timeout, each response may require different handling. Use a stub or fake to configure each response, then verify the corresponding outcome in a separate test.

### A Test Requiring Too Many Unrelated Setup Steps

If testing a simple rule requires creating a user, warehouse, delivery schedule, payment gateway, and sending notifications, check whether the test is verifying too many responsibilities at once or whether the SUT has dependencies that should be isolated.

Do not split mechanically by line count or number of method calls. Two assertions may jointly confirm one single outcome; conversely, a single assertion can hide a test checking multiple behaviors through a composite state. Base the split on goals and reasons for failure.

## 3. Example: A Large Test That Is Hard to Diagnose

Suppose an ordering test performs multiple behaviors in the same method:

```java
@Test
void customerCanCompletePurchase() {
    Customer customer = customerService.register("lan@example.com");
    assertTrue(authenticationService.login(customer, "secret"));

    Cart cart = new Cart();
    cart.add("BOOK-01", 2);
    Order order = orderService.placeOrder(customer, cart);
    assertEquals(OrderStatus.PENDING_PAYMENT, order.status());

    PaymentResult payment = paymentService.pay(order);
    assertTrue(payment.approved());
    assertEquals(OrderStatus.PAID, order.status());
}
```

This test may verify a user journey at an acceptance level, but it mixes multiple contracts: registration, login, cart creation, order placement, and payment. If the last assertion fails, readers must determine whether the order status failed to update, payment was not approved, or an earlier step produced invalid state.

For unit tests, divide the behaviors into focused tests:

```java
@Test
void registersCustomer_whenEmailIsValid() {
    Customer customer = customerService.register("lan@example.com");

    assertEquals("lan@example.com", customer.email());
    assertEquals(CustomerStatus.ACTIVE, customer.status());
}

@Test
void rejectsLogin_whenPasswordIsIncorrect() {
    Customer customer = customerWithPassword("secret");

    boolean loggedIn = authenticationService.login(customer, "wrong");

    assertFalse(loggedIn);
}

@Test
void createsPendingOrder_whenCartContainsAvailableItems() {
    Order order = orderService.placeOrder(customer(), cartWithItem("BOOK-01", 2));

    assertEquals(OrderStatus.PENDING_PAYMENT, order.status());
}

@Test
void marksOrderAsPaid_whenPaymentIsApproved() {
    Order order = pendingOrder();

    paymentService.applyResult(order, PaymentResult.approved());

    assertEquals(OrderStatus.PAID, order.status());
}
```

The snippets above illustrate how to split objectives. Class names, data factories, and APIs depend on the application design. If you need to verify the full user journey, you can still keep an acceptance test or integration test at the appropriate layer; small tests do not replace all end-to-end testing. They complement it with fine-grained diagnostic capability at the unit layer.

## 4. Each Test Should Have Its Own Conditions and Be Order-Independent

An independent test prepares its own required state and does not rely on results created by another test. For example, a payment test should not require an order-creation test to run first so that an order exists in a shared database.

Key principles:

- **Create separate fixtures:** each test creates or receives an initial state suited to its goal.
- **Do not share mutable state:** avoid sharing mutable objects, static variables, or global data across tests.
- **Do not rely on execution order:** a test must pass whether run alone, with its class, or in the full suite.
- **Clean up resources:** close files, connections, test servers, or restore data if a test uses long-lived resources.
- **Control time and randomness:** use a fixed clock, deterministic seed, or replaceable dependencies when these factors affect outcomes.
- **Isolate external dependencies:** use test doubles for services outside the scope of a unit test.

In JUnit 5, `@BeforeEach` runs before every test method and can create fresh fixtures. Example:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderServiceTest {
    private OrderService orderService;
    private InventoryGateway inventory;

    @BeforeEach
    void setUp() {
        inventory = new InMemoryInventoryGateway();
        orderService = new OrderService(inventory);
    }

    @Test
    void rejectsOrder_whenInventoryIsInsufficient() {
        inventory.setAvailable("BOOK-01", 1);

        OrderResult result = orderService.placeOrder(cartWithItem("BOOK-01", 2));

        assertEquals("INSUFFICIENT_STOCK", result.errorCode());
    }

    @Test
    void acceptsOrder_whenInventoryIsSufficient() {
        inventory.setAvailable("BOOK-01", 3);

        OrderResult result = orderService.placeOrder(cartWithItem("BOOK-01", 2));

        assertTrue(result.accepted());
    }
}
```

In the example, `setUp()` creates fresh objects before each test. Each test configures its own stock level, so the rejection test does not alter the conditions for the acceptance test. `InMemoryInventoryGateway` is an in-memory fake; if you only need to return a fixed value, a simple stub may also suffice.

`@BeforeEach` should contain only genuinely necessary common preparation. Do not put too many business actions into it, because readers need to see the key conditions of each test clearly. Data that differs across scenarios should be placed directly in the test body or passed through clearly named helpers.

## 5. Splitting Tests by Rule, Not by Individual Assertion

A test can have multiple assertions if they jointly verify one outcome. For example, when an order is rejected due to insufficient inventory, you may need to verify both the error code and that no payment request was created:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class OrderServiceTest {
    @Test
    void rejectsOrderWithoutRequestingPayment_whenInventoryIsInsufficient() {
        InventoryGateway inventory = sku -> 1;
        PaymentGateway payment = new RecordingPaymentGateway();
        OrderService service = new OrderService(inventory, payment);

        OrderResult result = service.placeOrder(cartWithItem("BOOK-01", 2));

        assertEquals("INSUFFICIENT_STOCK", result.errorCode());
        assertFalse(payment.wasRequested());
    }
}
```

Both assertions check the contract for rejecting an order on insufficient stock: the result is rejected and no payment request is emitted. They directly relate to the same behavior.

Conversely, do not add assertions to this test for customer email formatting, loyalty point calculation, or confirmation email content. Those rules can fail independently and should have their own tests.

There is no rigid rule on the maximum number of assertions. Ask yourself: if one assertion fails while another could still pass, are they describing different contracts? If yes, consider splitting. If the assertions are necessary facets to verify the same outcome, they can be kept in one test.

## 6. When Scenarios Differ Only in Data: Use Parameterized Tests

Separating independent scenarios does not mean copying and pasting nearly identical methods. If the same rule is checked with multiple inputs, JUnit 5 provides `@ParameterizedTest` with data sources such as `@ValueSource`, `@CsvSource`, or `@MethodSource`.

For example, quantity must be greater than zero. The values 0, -1, and -5 all test the same rejection rule:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class CartItemTest {
    @ParameterizedTest(name = "rejects quantity {0}")
    @ValueSource(ints = {0, -1, -5})
    void rejectsNonPositiveQuantity(int quantity) {
        assertThrows(IllegalArgumentException.class,
                () -> new CartItem("BOOK-01", quantity));
    }
}
```

The JUnit report displays each run with its corresponding value. If only one value fails, developers know the exact problematic input. The test method stays focused on a single rule.

For varying inputs and expected outputs, `@CsvSource` can describe each pair:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest(name = "weight={0}g, expectedFee={1} VND")
    @CsvSource({
        "1, 20000",
        "1000, 20000",
        "1001, 35000",
        "5000, 35000",
        "5001, 50000"
    })
    void calculatesStandardFeeForWeightBoundary(int weightGrams, int expectedFee) {
        assertEquals(expectedFee,
                calculator.calculate(weightGrams, DeliverySpeed.STANDARD));
    }
}
```

These datasets all check the weight-based fee calculation rule. The display name shows which data row failed, keeping the report diagnostic.

Split into separate tests when a condition leads to a different behavior—for instance, invalid input must throw an exception while valid values return a fee. Do not combine branches with different outcomes just because they accept the same data type.

## 7. Using Test Doubles to Isolate Each Scenario

When the SUT depends on external services, test doubles help create specific conditions without calling real systems. Common types include:

- **Stub:** returns predefined responses. For example, inventory always returns 1 to verify that an order requesting 2 items is rejected.
- **Fake:** has a simple working implementation, such as an in-memory repository to store and query orders.
- **Mock:** records or verifies meaningful interactions at boundaries, such as verifying the payment gateway is not called when the cart is invalid.
- **Spy:** wraps or records a subset of calls to observe behavior; used when verifying interactions without replacing the entire object.

Each test should configure the responses needed for its scenario. Example:

| Scenario | Test Double Response | Outcome to Verify |
|---|---|---|
| Sufficient inventory | Returns quantity greater than or equal to requested | Order is accepted |
| Insufficient inventory | Returns quantity less than requested | Order is rejected |
| Payment gateway approves | Returns approved result | Order transitions to `PAID` |
| Payment gateway declines | Returns declined result | Order does not transition to `PAID` |
| Payment gateway times out | Throws timeout error or returns timeout result per contract | System handles according to confirmed timeout policy |

Do not reuse the same mutable mock across multiple tests. Each test should have its own test double or reinitialize it so results do not depend on execution order. Also avoid verifying every internal call; check only interactions that belong to the SUT's contract.

## 8. Choosing the Boundary Between Unit Tests and Integration Tests

Unit tests focus on a single unit of behavior and typically replace external dependencies with test doubles. Integration tests verify multiple real components collaborating together, such as a repository connecting to a database or an ordering service calling an adapter configured in a test environment.

A good test suite usually has both layers:

- Small unit tests verify business rules, error branches, and boundary cases. They run fast and pinpoint which behavior failed.
- Integration tests verify contracts between real components, catching data mapping, configuration, or communication bugs that unit tests with stubs cannot detect.
- A smaller number of acceptance tests verify critical flows from the user's perspective, usually fewer in number and more expensive to run.

Do not try to turn every user flow into one large unit test. Also do not replace all integration tests with mocks, because mocks only verify how the SUT interacts with a fake object as configured by the test—they do not prove that two real components are compatible.

## 9. Organizing Test Classes and Helpers

Test class names should reflect the component or behavior group they test, such as `OrderServiceTest`, `CartItemTest`, or `PaymentResultHandlerTest`. When a class grows too large with tests covering different responsibilities, split it into smaller classes by behavior group:

- `OrderCreationTest` verifies order creation conditions and outcomes.
- `OrderCancellationTest` verifies state-based order cancellation rules.
- `OrderPaymentTest` verifies updating an order based on payment results.

Test helpers are useful when they reduce duplication while keeping conditions clear. For example, `cartWithItem("BOOK-01", 2)` clearly states the data being created. A helper like `prepareEverything()` does not state the setup and can hide important conditions.

Keep helpers at an appropriate scope and avoid building a complex test framework for a few simple tests. If a helper has many boolean parameters or optional branches, consider using a builder or scenario-named factories:

```java
Order pendingOrder = anOrder()
        .withStatus(OrderStatus.PENDING_PAYMENT)
        .withTotal(100_000)
        .build();
```

This builder is an illustrative example. Use it only when an object has many fields and repeated fixture creation genuinely becomes hard to read. For a simple object, a constructor or short factory is usually easier to understand.

## 10. Using Test Reports to Pinpoint Where to Investigate

When tests are appropriately separated, failure reports tell you which behavior has not been met. When investigating, read in order:

1. **Test name and data:** identify which scenario failed and what the specific inputs were.
2. **Failed assertion:** check where expected and actual values differ.
3. **Stack trace:** locate the directly relevant line in the test or production code.
4. **Prepared conditions:** check whether the fixture and test double responses match the scenario.
5. **Related tests:** rerun the single test, then run the related group or suite as needed to check for regressions.

If a test fails due to environment, shared data, or random timeouts, it may be a flaky test. Do not simply rerun until green. Find and eliminate sources of nondeterminism such as the real clock, test ordering, unstable external services, or leftover state.

With Maven, you can run a specific test class using `mvn -Dtest=OrderServiceTest test`. With Gradle, you can use `./gradlew test --tests "com.example.OrderServiceTest"`. These commands are helpful when investigating an individual test, though before concluding a change is safe, you still need to run related tests or the test suite appropriate for the scope of the change.

## 11. Common Mistakes When Structuring Test Scenarios

| Mistake | Consequence | How to Improve |
|---|---|---|
| One test covers the entire journey | Hard to identify the failing step | Split by behavior and keep acceptance tests at the right layer |
| Test uses data created by another test | Order dependency; running alone may fail | Create separate fixtures inside each test |
| Sharing mocks or mutable objects | Stale state affects subsequent tests | Reinitialize in `@BeforeEach` or inside the test |
| Splitting every assertion into a separate test | Repeated fixtures and fragmented meaning | Keep assertions for one outcome in one test |
| Combining branches with different outcomes in one test | Name and report unclear on which branch failed | Split tests by outcome or use parameterized data appropriately |
| Using mocks instead of all integration tests | Cannot verify contracts between real components | Add integration tests for important boundaries |
| Helpers hiding conditions | Readers struggle to see what the test verifies | Use helper names describing data and state |
| Ignoring flaky tests | Unreliable CI results | Isolate time, randomness, network, and shared state |

## 12. Checklist for Easy-to-Diagnose Tests

- [ ] Each test has one main behavioral goal and a name clearly describing condition and outcome.
- [ ] Branches or scenarios that can fail independently are separated.
- [ ] Assertions in one test jointly verify a single outcome or related contract.
- [ ] Multiple datasets sharing one rule are grouped with parameterized tests where appropriate.
- [ ] Each test prepares its own state and does not depend on execution order.
- [ ] Fixtures and test doubles are created fresh or reset in a controlled manner.
- [ ] External dependencies are isolated in unit tests and tested for real at the appropriate integration layer.
- [ ] Helpers clarify data and do not hide important conditions.
- [ ] Failure reports identify the test, data, and assertion to investigate.
- [ ] Both new and related tests are run after changes.

Separating independent scenarios ensures one bug yields one clear signal. When each test has its own conditions, action, and outcome, JUnit can report the exact failing case; test doubles control dependency responses; and teams can fix one behavior at a time through Red–Green–Refactor cycles while keeping the test suite readable, independent, and reliable.