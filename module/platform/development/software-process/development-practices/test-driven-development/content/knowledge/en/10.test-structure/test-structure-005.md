# Naming and Grouping Tests by Behavior Instead of Internal Method Names

A TDD test suite is valuable when readers can understand what the system needs to do and why a case is being tested. Test names and test groupings should express observable behavior, business rules, and the context of the scenario. If test names merely repeat method names or describe implementation steps, the test suite becomes hard to read and is forced to change whenever code structure changes.

For example, `calculateTotal_shouldCallSumItems` describes the current implementation or function name. The name `total_is_zero_when_cart_is_empty` states the outcome a cart user expects. If the `calculateTotal` method is later renamed, split into another class, or moved to a different object, the behavior-oriented test remains accurate.

This lesson focuses on naming tests, organizing test classes, grouping scenarios with JUnit, and keeping the test suite as living documentation of behavior.

## 1. Which Questions Should a Test Name Answer?

A good test name helps readers quickly answer three questions:

1. **What context is being tested?** For example: an empty cart, an order reaching the free-shipping threshold, an unverified account.
2. **What behavior or outcome is expected?** For example: total is zero, shipping fee is zero, request is rejected.
3. **What condition causes that outcome?** For example: no items present, subtotal meets a threshold, user lacks permission.

Not every name needs to contain all three parts in a fixed template. Write enough information to distinguish the scenario from other tests while keeping the name concise and clear.

Several naming patterns can be used consistently across a project:

| Naming Pattern | Example | When Appropriate |
|---|---|---|
| [outcome] when [condition] | `total_is_zero_when_cart_is_empty` | When emphasizing outcome and context |
| [behavior] given [context] | `applies_discount_given_eligible_order` | When context determines the rule |
| `should_[outcome]_when_[condition]` | `should_reject_when_stock_is_insufficient` | When the team follows the `should` convention |
| Natural business phrasing | `customer_cannot_checkout_with_empty_cart` | When the name reads like a requirement sentence |

Choose one shared convention for the project. Do not force every name into a rigid formula if it makes the sentence awkward. In Java, test method names typically use lowercase with underscores or camelCase; the `@DisplayName` annotation can provide a human-friendly sentence in JUnit reports.

## 2. Distinguishing Behavior-Oriented Names from Implementation-Oriented Names

Compare the following pairs of names:

| Implementation-Coupled Name | Behavior-Oriented Name |
|---|---|
| `testCalculateTotal` | `total_is_zero_when_cart_is_empty` |
| `calculateTotal_callsSumItems` | `total_equals_sum_of_item_amounts` |
| `testSetStatus` | `order_is_confirmed_after_payment_is_accepted` |
| `validateQuantity_throwsException` | `rejects_reservation_when_quantity_is_not_positive` |
| `testGetShippingFee` | `shipping_is_free_when_order_reaches_threshold` |
| `saveOrder_callsRepositorySave` | `confirmed_order_can_be_retrieved` |

The names on the left often contain function names, class names, or internal calls. They can become misleading when code is refactored even though behavior is unchanged. The names on the right express the outcome or rule that the system must uphold.

This does not mean mentioning a method or component in a test name is forbidden. When a public API is the subject under test, you can use the API name for orientation. Still, the name should clarify what is guaranteed. For instance, `reserve_returns_rejected_when_stock_is_insufficient` states both the public operation and the business outcome; `reserve_callsInventoryRepository` only states an interaction detail.

Avoid numbering names like `test1`, `test2`, `caseA`, or generic names like `worksCorrectly`. When a test fails, such names give no clue which behavior is affected.

## 3. Using Given–When–Then to Find Clear Names

Given–When–Then thinking helps turn a requirement into a test name:

- **Given:** initial context or state.
- **When:** action or event.
- **Then:** observable outcome.

Example requirement: "When the cart is empty, the total must be 0."

- Given: the cart has no items.
- When: the caller requests the total.
- Then: the system returns 0.

You can name it `total_is_zero_when_cart_is_empty`. This name states the outcome and condition, while the test body shows the setup and action.

For the requirement "When an order reaches 500,000 VND, the customer gets free shipping", the name `shipping_is_free_when_order_reaches_threshold` clearly states the rule. If you need to highlight the boundary value, the name can be `shipping_is_free_when_order_equals_free_shipping_threshold`.

Given–When–Then is a way of structuring thought and expressing behavior. It is not mandatory to have three variables or three separate blocks in every test. What matters is that readers see the initial state, the action, and the expected outcome.

## 4. JUnit Example: Behavior-Based Naming for a Shopping Cart

Suppose a `Cart` class allows adding items and calculating the total. Behaviors to protect:

- A new cart has a total of 0.
- Adding one item makes the total equal unit price times quantity.
- Adding multiple items makes the total equal the sum of the line items.

You can group tests with `@Nested` and use `@DisplayName` so reports display business language:

~~~java
package com.example;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

@DisplayName("Shopping Cart")
class CartBehaviorTest {

    @Nested
    @DisplayName("When the cart is empty")
    class EmptyCart {

        @Test
        @DisplayName("total equals 0")
        void totalIsZeroWhenCartIsEmpty() {
            Cart cart = new Cart();

            assertEquals(
                new BigDecimal("0"),
                cart.total()
            );
        }
    }

    @Nested
    @DisplayName("When the cart has items")
    class CartWithItems {

        @Test
        @DisplayName("total equals unit price times quantity")
        void totalEqualsUnitPriceTimesQuantity() {
            Cart cart = new Cart();
            cart.addItem(new BigDecimal("120000"), 2);

            assertEquals(
                new BigDecimal("240000"),
                cart.total()
            );
        }

        @Test
        @DisplayName("total equals the sum of item amounts")
        void totalEqualsSumOfItemAmounts() {
            Cart cart = new Cart();
            cart.addItem(new BigDecimal("120000"), 2);
            cart.addItem(new BigDecimal("80000"), 1);

            assertEquals(
                new BigDecimal("320000"),
                cart.total()
            );
        }
    }
}
~~~

The structure above groups by business context: an empty cart and a cart with items. The test class is named `CartBehaviorTest`, not `CalculateTotalMethodTest`; the test method names describe outcomes. If the implementation changes from incremental addition to computing from a list of line items, these names remain valid.

In a real project, ensure `Cart` has a consistent `BigDecimal` scale contract. `BigDecimal.equals` compares both value and scale, so `new BigDecimal("0")` differs from `new BigDecimal("0.00")` under `equals`. If the contract cares only about numeric value, use `compareTo` or specialized assertions to avoid tests depending on decimal representation.

## 5. Grouping Tests by Context and Behavior

Good grouping helps readers find the answer to a business question. Several grouping approaches are often useful:

### By Feature or Business Capability

For example, an e-commerce system might have groups:

- `CartBehaviorTest`: adding items, total calculation, empty cart.
- `CheckoutBehaviorTest`: order confirmation, payment decline, cart validation.
- `ShippingPolicyTest`: shipping fee by threshold and region.
- `InventoryReservationTest`: reserving stock, insufficient stock, releasing reservations.

This grouping reflects product capabilities and tells readers where to find tests.

### By State or Context

Inside a test class, `@Nested` can divide scenarios:

- When the cart is empty.
- When the cart has items.
- When the order is eligible for a discount.
- When inventory is insufficient.
- When the user is unauthenticated.

Grouping by context is particularly useful when a behavior has multiple branches and differing setup data.

### By Testing Boundary

For projects with multiple test layers, you can distinguish by class name or package:

- `OrderPricingTest` for unit rules.
- `OrderRepositoryIntegrationTest` for database behavior.
- `OrderApiContractTest` for API contracts.

The name here clarifies the layer or boundary being verified. Individual test descriptions still need to state the behavior, such as `confirmed_order_is_available_after_transaction_commits`.

## 6. When Should @Nested Be Used?

`@Nested` in JUnit Jupiter lets you group related tests in an inner class. Use it when grouping reduces context repetition and makes the structure easier to read.

For example, a reservation service might group as follows:

~~~java
@DisplayName("Inventory Reservation")
class InventoryReservationTest {

    @Nested
    @DisplayName("When stock is sufficient")
    class WhenStockIsAvailable {
        // Tests for successful reservation.
    }

    @Nested
    @DisplayName("When stock is insufficient")
    class WhenStockIsInsufficient {
        // Tests for rejection and preserving inventory.
    }

    @Nested
    @DisplayName("When requested quantity is invalid")
    class WhenQuantityIsInvalid {
        // Tests for zero or negative input.
    }
}
~~~

Do not create a nested class for every production method. If each `@Nested` class contains only one test and the group name merely repeats the function name, the structure becomes verbose without helping navigation.

A good group typically has several tests sharing a context or answering the same question. The group name describes the business condition; each test name describes a distinct outcome under that condition.

## 7. Using Parameterized Tests for Multiple Examples of the Same Rule

When multiple inputs test the same rule and share the same interpretation, JUnit parameterized tests avoid code duplication while keeping each example clear.

For example, shipping fee is 0 when the order subtotal is 500,000 VND or more:

~~~java
package com.example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingPolicyBehaviorTest {

    @ParameterizedTest(
        name = "order of {0} VND has shipping fee {1} VND"
    )
    @CsvSource({
        "499999, 30000",
        "500000, 0",
        "700000, 0"
    })
    void shippingFeeFollowsOrderThreshold(
        long subtotal,
        long expectedFee
    ) {
        ShippingPolicy policy = new ShippingPolicy();

        assertEquals(expectedFee, policy.shippingFee(subtotal));
    }
}
~~~

The method name expresses the general rule `shippingFeeFollowsOrderThreshold`. Each run's display name shows the specific data and result. Readers can see three values testing below the threshold, at the threshold, and above the threshold.

Parameterized tests fit when examples share the same contract. If invalid input cases need to assert an exception while valid cases assert a numeric result, split them into differently named tests to express the two distinct behaviors.

## 8. Structuring Test Classes Around Behavioral Domains

Do not create one test class per internal method. For instance, if `Cart` has methods `addItem`, `removeItem`, `total`, and `clear`, a mechanical structure might be:

~~~text
CartAddItemTest
CartRemoveItemTest
CartTotalTest
CartClearTest
~~~

This structure can be helpful when each capability is large enough, but splitting solely by method name forces readers to know the implementation to find a test.

A behavior-oriented structure might look like:

~~~text
cart/
  CartBehaviorTest
  CartRemovalBehaviorTest
  CartLifecycleTest
~~~

Or a single `CartBehaviorTest` class with `@Nested` groups if the number of tests is still small. Let the size and relatedness of behaviors guide how files are split. Do not cram hundreds of tests into one class just to keep a single name.

A test class should typically have one clear topic, such as an aggregate, a use case, or an API contract. If tests start covering multiple unrelated capabilities, split by topic to reduce cognitive load.

## 9. Keeping the Test Body Readable

A good name cannot make up for a hard-to-understand test body. Each test should make clear:

- The initial state and key data.
- The main action being executed.
- The result or state to verify.

You can structure it with Arrange–Act–Assert:

~~~java
@Test
void orderIsConfirmedWhenPaymentIsAccepted() {
    // Arrange
    Order order = Order.pending();
    PaymentResult payment = PaymentResult.accepted();

    // Act
    order.confirm(payment);

    // Assert
    assertEquals(OrderStatus.CONFIRMED, order.status());
}
~~~

The `Arrange`, `Act`, and `Assert` comments can be helpful when tests are long or involve a lot of data. For simple tests, comments are unnecessary if the structure is already obvious.

Avoid overly generic helpers like `setupEverything()` or `doAction()`, because readers have to open multiple code layers to see what the test is doing. Helpers should have business-meaningful names, such as `anOrderEligibleForFreeShipping()` or `aCartWithTwoItems()`, and should not obscure key data.

If a test has multiple independent actions, consider splitting it into multiple tests. Multiple assertions remain appropriate when they jointly verify one contract, such as a successful inventory reservation returning accepted, reducing available stock, and creating the corresponding reservation record.

## 10. Behavior-Oriented Naming Across Different Testing Layers

Test names should reflect what the user or caller can observe, regardless of the test layer.

| Test Layer | Unclear Name | Behavior-Oriented Name |
|---|---|---|
| Unit | `testCalculateDiscount` | `discount_is_applied_when_order_is_eligible` |
| Unit | `testReserve` | `reservation_is_rejected_when_stock_is_insufficient` |
| Integration | `testSaveOrder` | `confirmed_order_is_retrievable_after_commit` |
| API | `testPostCheckout` | `checkout_returns_conflict_when_inventory_is_unavailable` |
| Contract | `testEventPayload` | `order_confirmed_event_contains_order_identifier` |

For integration tests, names may mention transactions or APIs if that is the boundary being verified. Even so, tie them to meaningful outcomes. `transaction_rolls_back_when_order_persistence_fails` is clearer than `testRollback`.

## 11. Naming and Grouping Patterns to Avoid

**Names that merely repeat the method name.** `testGetTotal` does not state what value the total should have in which context. State both the outcome and the condition.

**Names describing implementation details.** `callsRepositorySaveOnce` can fail after a refactoring even though the caller still receives the right result. Only verify interactions when the call count is part of the contract.

**Generic names.** `works`, `validCase`, `testSuccess` do not help readers understand which rule the test protects.

**Grouping tests by internal class structure.** `CartHelperTest` or `CartPrivateMethodTest` typically couples tests to implementation details. Prefer naming by business capability or contract.

**An overly large test class.** When one class contains cart, checkout, shipping, and inventory tests, the groups are no longer directly related. Split by feature or use case.

**One test class per method.** Splitting files just because production gained a new method makes the test structure chase the implementation. Group by behavior and relatedness.

**Using execution order to build context.** Tests must be independent. Do not name tests `test1CreatesCart`, `test2AddsItem` and rely on order to share state. Each test must prepare its own data.

**Helpers hiding Given–When–Then.** If readers cannot recognize the data, action, and outcome, make the test more explicit or rename the helper.

## 12. Process for Naming and Grouping Tests in TDD

When adding a new test, you can follow this sequence:

1. Read the requirement and write the behavior as a simple sentence.
2. Identify the context, action, and observable outcome.
3. Choose a name expressing the outcome and condition, avoiding starting from internal method names.
4. Find an existing class or group with the same business topic to place the test.
5. Use `@Nested` when multiple scenarios share a context and grouping improves readability.
6. Use parameterized tests when multiple datasets verify the same rule.
7. Write the body following Arrange–Act–Assert and keep important data visible.
8. Run the test to confirm it is discovered and can fail for the right reason.
9. When refactoring production code, check that test names and groups still match the behavior they describe.

~~~mermaid
flowchart TD
    A["Requirement or business rule"] --> B["Write sentence describing behavior"]
    B --> C["Identify context and outcome"]
    C --> D["Name test after behavior"]
    D --> E["Choose appropriate class and group"]
    E --> F["Write Arrange - Act - Assert"]
    F --> G["Run and verify test"]
    G --> H{"Are name and group still accurate after refactoring?"}
    H -- "Yes" --> I["Keep test as living documentation"]
    H -- "No" --> D
~~~

## 13. Checklist for Reviewing Test Names and Structure

Before finishing a test, check:

- [ ] The test name states the expected outcome or behavior.
- [ ] Important conditions or context can be recognized from the name or group.
- [ ] The name does not merely repeat a production method name.
- [ ] The name does not depend on private classes, algorithms, or internal data structures.
- [ ] The test class has a clear business topic.
- [ ] `@Nested` groups add useful context rather than just lengthening the structure.
- [ ] Parameterized tests group only examples of the same rule.
- [ ] The test body clearly reflects Arrange–Act–Assert.
- [ ] Helpers have business names and do not obscure important data.
- [ ] The test is independent and does not rely on execution order.
- [ ] JUnit reports display understandable names when a test fails.

A clearly named and logically grouped test suite helps developers understand the system through executable examples. When tests describe behavior rather than mirroring internal structure, teams can rename, move, or restructure code with fewer unnecessary edits. That keeps the test suite serving both as a TDD feedback tool and as reliable documentation of what the system commits to doing.