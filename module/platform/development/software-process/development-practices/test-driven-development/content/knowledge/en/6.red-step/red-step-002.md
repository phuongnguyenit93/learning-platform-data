# Create Test Names That Express Conditions and Expected Outcomes

In Test-Driven Development (TDD), a test both verifies behavior and documents what the team expects from the software. The test name is the first thing readers see when looking at source code, test run reports, or failure messages. If the name is just `test1`, `checkOrder`, or `testCalculate`, the reader must open the test body to know which condition is being tested and what outcome must occur.

Name tests so that readers can recognize **the behavior under test, the triggering condition, and the expected outcome**. A clear name turns the test list into living documentation of requirements, speeds up failure diagnosis, and supports the Red–Green–Refactor cycle. This lesson belongs to the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, in the **Red Step** chapter, where learners write failing tests before implementing production code, then use JUnit, test doubles, and boundary testing to get fast feedback.

## 1. What Should a Test Name Convey?

A good test name usually clarifies three components:

| Component | Question | Example |
|---|---|---|
| Behavior or outcome | What must the software do? | `returnsBaseFee` – returns base fee |
| Condition or context | Under what situation? | `whenWeightIsAtMost1000Grams` – when weight is at most 1,000 grams |
| Expected outcome | What is the specific state or result? | `doesNotCreateOrder` – does not create order |

You can use the naming pattern `expectedOutcome_whenCondition`, or `action_condition_expectedOutcome` if the project needs to distinguish the action clearly. There is no single pattern suitable for every team; what matters is choosing a consistent convention and making names read naturally.

Examples:

- `returnsBaseFee_whenWeightIsAtMost1000Grams()`
- `addsExpressSurcharge_whenExpressDeliveryIsSelected()`
- `throwsIllegalArgumentException_whenWeightIsZero()`
- `doesNotCreateOrder_whenInventoryIsInsufficient()`
- `marksOrderAsPaid_whenPaymentIsApproved()`
- `keepsOrderPending_whenPaymentIsDeclined()`

When reading these names, developers can understand the test's goal without opening the method body. Names also distinguish cases that share the same condition but have different outcomes.

## 2. Derive Names from Requirements and Acceptance Criteria

Do not invent a test name first and then look for a behavior to match it. Start from a confirmed rule, identify the condition and outcome, and then name the test.

For example, an acceptance criterion states: "When the shipping weight does not exceed 1,000 grams and the customer chooses standard delivery, the system charges a base fee of 20,000 VND." We can break it down into:

- Behavior: calculate and return the base fee.
- Condition: weight does not exceed 1,000 grams, standard delivery.
- Outcome: 20,000 VND.

An appropriate name is `returnsBaseFee_whenWeightIsAtMost1000Grams()`. If you want to emphasize the standard delivery choice, you can use `returnsStandardDeliveryFee_whenWeightIsAtMost1000Grams()`. Exact monetary values are usually placed in parameterized test data or assertions; it is not necessary to put every number into the method name if doing so makes the name long and hard to maintain.

For a rejection rule, state both the violating condition and the rejection outcome. For example, "quantity must be greater than zero" can become `throwsIllegalArgumentException_whenQuantityIsZero()` and `throwsIllegalArgumentException_whenQuantityIsNegative()`. If both cases share the same contract and differ only in data, they can be grouped into a parameterized test with a name describing the general rule.

When a requirement is still ambiguous, the test name should not assert an unconfirmed interpretation. Clarify questions with an authorized stakeholder before turning assumptions into test-protected behavior. If you need to record an example awaiting confirmation, note its draft status in an issue tracker rather than putting it into the official test suite.

## 3. Choose Verbs That Describe Observable Outcomes

The verb is an important part of a test name. Prefer verbs that express what the caller or an external system can observe:

| Behavior category | Suggested verbs | Example test names |
|---|---|---|
| Return value | `returns`, `calculates`, `provides` | `returnsZero_whenCartIsEmpty()` |
| Acceptance or rejection | `accepts`, `rejects`, `allows`, `denies` | `rejectsOrder_whenCartIsEmpty()` |
| State | `marks`, `keeps`, `transitions`, `updates` | `marksOrderAsPaid_whenPaymentIsApproved()` |
| Exception | `throws`, `raises` | `throwsValidationException_whenEmailIsMalformed()` |
| Boundary interaction | `sends`, `publishes`, `requests`, `doesNotCall` | `doesNotRequestPayment_whenOrderIsInvalid()` |
| Persisted data | `persists`, `stores`, `removes` | `removesExpiredToken_whenCleanupRuns()` |

Avoid vague verbs that do not specify the outcome, such as `handles`, `processes`, `works`, `checks`, or `tests`. For instance, `handlesPaymentFailure()` does not tell what state the system keeps the order in, whether it records an error, or whether it sends a refund request. It can be replaced with `keepsOrderPending_whenPaymentIsDeclined()` if that is the confirmed rule.

There is no need to put every implementation detail into the name. `callsRepositorySaveMethod_whenButtonHandlerRuns()` usually describes how the code is currently written rather than product behavior. If what needs protecting is that the order is saved successfully, use a name like `persistsOrder_whenOrderIsValid()`. Specific interaction details should only appear when they are part of the boundary contract, such as a payment request being sent exactly once.

## 4. Naming Conventions in JUnit 5

JUnit Jupiter recognizes tests through annotations such as `@Test`, `@ParameterizedTest`, or other test annotations. Therefore, method names do not have to start with the word `test`. Even so, the team should adopt a stable naming structure so reports are easy to read and search.

### Test Class Names

Class names are usually based on the class or component under test and end with `Test`, for example:

- `ShippingFeeCalculatorTest` tests `ShippingFeeCalculator`.
- `OrderServiceTest` tests the behavior of `OrderService`.
- `PasswordPolicyTest` tests the rules of `PasswordPolicy`.

For integration tests, the project may use the `IT` suffix according to build tool conventions, such as `OrderRepositoryIT`. Align naming rules with Maven Surefire/Failsafe or Gradle configuration so tests are discovered properly.

### Test Method Names

Java typically uses `lowerCamelCase` for methods. Some teams use an underscore to separate the behavior part and the condition, such as `returnsBaseFee_whenWeightIsValid()`. Both styles are acceptable; do not mix multiple styles within the same class or project without a clear reason.

Example using the convention of placing the condition after an underscore:

```java
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @Test
    @DisplayName("Returns base fee when weight is at most 1,000 grams")
    void returnsBaseFee_whenWeightIsAtMost1000Grams() {
        int actualFee = calculator.calculate(1000, false);

        assertEquals(20_000, actualFee);
    }
}
```

In the example, the method name is convenient for searching in source code; `@DisplayName` provides a friendly descriptive sentence in JUnit reports. Both names must express the same behavior. If the condition or outcome changes, update both the method name and the display name.

### Using `@DisplayName` and `@DisplayNameGeneration`

`@DisplayName` allows writing readable names with accents or characters that Java method names cannot use. The annotation can be placed on a class or a method:

```java
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

@DisplayName("Shipping fee calculation rules")
class ShippingFeeCalculatorTest {
    @Test
    @DisplayName("Rejects zero weight")
    void throwsIllegalArgumentException_whenWeightIsZero() {
        // Arrange, Act, Assert
    }
}
```

If the team chooses method names with underscores, `@DisplayNameGeneration(DisplayNameGenerator.ReplaceUnderscores.class)` can convert underscores into spaces for display. Example:

```java
import org.junit.jupiter.api.DisplayNameGeneration;
import org.junit.jupiter.api.DisplayNameGenerator;
import org.junit.jupiter.api.Test;

@DisplayNameGeneration(DisplayNameGenerator.ReplaceUnderscores.class)
class PasswordPolicyTest {
    @Test
    void rejects_password_shorter_than_minimum_length() {
        // Arrange, Act, Assert
    }
}
```

Simply choose one presentation style that fits. Avoid repeating an overly long description across the class name, method name, `@DisplayName`, and comments. Reports should be readable while avoiding duplicate information.

## 5. Naming Parameterized Tests

When multiple data sets test the same rule, `@ParameterizedTest` helps avoid duplicating methods. The method name should clearly state the general rule; the annotation's `name` attribute can include input values and expected results in each report line.

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest(name = "[{index}] weight={0}g, express={1} -> fee={2} VND")
    @CsvSource({
        "1, false, 20000",
        "1000, false, 20000",
        "1001, false, 35000",
        "5000, false, 35000",
        "5001, false, 50000",
        "1000, true, 35000"
    })
    void calculatesExpectedFee_whenWeightAndDeliveryOptionAreProvided(
            int weightGrams, boolean express, int expectedFee) {
        assertEquals(expectedFee, calculator.calculate(weightGrams, express));
    }
}
```

The name `calculatesExpectedFee_whenWeightAndDeliveryOptionAreProvided` describes the general rule. The display name of each invocation shows the concrete data, helping immediately identify which data set failed. The `expectedFee` values must come from confirmed requirements or business examples, not recalculated using the production logic itself.

For parameterized exception tests, the display name can show the invalid input:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class CartLineTest {
    @ParameterizedTest(name = "[{index}] rejects quantity={0}")
    @ValueSource(ints = {0, -1, -5})
    void throwsIllegalArgumentException_whenQuantityIsNotPositive(int quantity) {
        assertThrows(
            IllegalArgumentException.class,
            () -> new CartLine("SKU-001", quantity)
        );
    }
}
```

There is no need to create a separate method name for each value when those values test the same rule. However, if a boundary value has different behavior, create a separate test or data group so the name accurately reflects the difference.

## 6. Test Names for Boundary and Error Cases

Boundary cases often need names stating the exact position relative to the threshold. For example, with a 1,000-gram threshold:

- `returnsStandardFee_whenWeightIs999Grams()` – just below the threshold.
- `returnsStandardFee_whenWeightIsExactly1000Grams()` – right at the threshold.
- `returnsExpressTierFee_whenWeightIs1001Grams()` – just above the threshold.

If multiple values belong to the same rule, a parameterized test can be used as in the previous section. If the outcome changes at the threshold, split the data groups so the display name does not confuse readers.

For exceptions, state the error type or rejection contract and the triggering condition:

- `throwsIllegalArgumentException_whenWeightIsNegative()`
- `rejectsRegistration_whenEmailAddressIsMalformed()`
- `returnsValidationError_whenRequiredNameIsMissing()`

Avoid generic names like `throwsException()` or `invalidInputFails()`. Those names do not indicate which exception or which input is being considered invalid.

For dependency errors, state the dependency's response and the behavior the SUT must exhibit:

- `keepsOrderPending_whenPaymentGatewayDeclinesRequest()`
- `retriesPaymentRequest_whenGatewayReturnsTemporaryFailure()` – use only if the retry policy has been confirmed.
- `doesNotCreateDuplicateOrder_whenSameRequestIsReceivedAgain()` – when the contract specifies idempotent handling of duplicate requests.

A test name must not turn a technical assumption into a business rule. For example, do not name a test `retriesThreeTimes_whenPaymentTimesOut()` if the retry count has not been confirmed. Record open questions and clarify them before putting specific counts into tests.

## 7. Use Given–When–Then to Check Test Names

Given–When–Then is a way to express conditions, actions, and outcomes:

- **Given:** initial state and data.
- **When:** action or event.
- **Then:** observable outcome.

A test name can condense these three parts into a short sentence. For example:

| Given | When | Then | Suggested test name |
|---|---|---|---|
| Cart is empty | Customer submits order request | Order is rejected | `rejectsOrder_whenCartIsEmpty()` |
| Order is awaiting payment | Payment gateway confirms success | Order transitions to `PAID` | `marksOrderAsPaid_whenPaymentIsApproved()` |
| Stock quantity is less than requested quantity | Customer places order | Request is rejected | `rejectsOrder_whenInventoryIsInsufficient()` |
| Password is shorter than minimum limit | User registers | Returns validation error | `returnsValidationError_whenPasswordIsTooShort()` |

If the test name cannot indicate the Given or Then, the test may lack a clear condition or outcome. In that case, review the acceptance criteria and clarify the requirement before writing assertions.

## 8. Test Names and the Arrange–Act–Assert Structure

The test name should match the three parts in the test body:

1. **Arrange:** prepare data, initial state, and required test doubles.
2. **Act:** perform one primary action on the SUT.
3. **Assert:** verify the expected outcome.

Example:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderServiceTest {
    @Test
    void rejectsOrder_whenInventoryIsInsufficient() {
        // Arrange
        InventoryGateway inventory = sku -> 2;
        OrderService service = new OrderService(inventory);
        Cart cart = cartWithItem("SKU-001", 3);

        // Act
        OrderResult result = service.placeOrder(cart);

        // Assert
        assertTrue(result.isRejected());
        assertEquals("INSUFFICIENT_STOCK", result.errorCode());
    }
}
```

The test name states the rejection outcome and the insufficient inventory condition. The Arrange section creates a stub that always returns two items, while the cart requests three. The Act section invokes the order placement behavior; the Assert section verifies the rejection outcome. If the name says "does not create payment request" while the Assert section only checks the inventory error code, consider adding the corresponding assertion or renaming the test to accurately reflect what it protects.

## 9. Naming Practices That Reduce Test Quality

| Poor name | Problem | Clearer alternative |
|---|---|---|
| `test1()` | Lacks behavior or condition | `rejectsOrder_whenCartIsEmpty()` |
| `testCalculate()` | Only mentions the called function name | `returnsBaseFee_whenWeightIsWithinStandardRange()` |
| `testInvalidInput()` | Unclear which data is invalid and what the outcome is | `throwsIllegalArgumentException_whenWeightIsNegative()` |
| `worksCorrectly()` | "Correctly" is not an observable outcome | `marksOrderAsPaid_whenPaymentIsApproved()` |
| `testRepositorySaveMethodCalled()` | Tied to implementation details | `persistsOrder_whenOrderIsValid()` |
| `shouldHandlePayment()` | Does not state the status after payment | `keepsOrderPending_whenPaymentIsDeclined()` |
| `testBoundary1()` | Does not specify the threshold or which side of the boundary | `appliesHigherFee_whenWeightExceeds5000Grams()` |
| `testOrderWithEmptyCartAndInvalidCouponAndPaymentFailure()` | Bundles multiple independent behaviors | Split into tests for cart, coupon, and payment |

An overly long name may indicate that the test is combining multiple conditions or trying to narrate an entire scenario. Keep the name at the level of the main rule; move concrete data into parameters and the display name of each run. If it still takes a long sentence to describe the test, consider splitting the test by behavior.

## 10. Maintaining Naming Conventions Across the Team

To keep test names consistent across classes and team members, the team should agree on several rules:

- Pick one naming pattern, such as `expectedOutcome_whenCondition`, and use it consistently.
- Use clear verbs describing observable outcomes.
- State key conditions, especially for boundary cases, state transitions, and dependency errors.
- Use class names ending in `Test` for unit tests and a separate convention such as `IT` for integration tests if the build tool is configured accordingly.
- Use `@DisplayName` when reports need human-readable sentences, especially when the team wants to display descriptions in a local language such as Vietnamese.
- For parameterized tests, put input and expected values in the display name template to distinguish each run.
- Update names when behavior or conditions change; never leave an old name describing a rule that has been replaced.
- Do not use test names as a substitute for requirements documentation or business decisions. A name is a brief summary of behavior, while the source and details of decisions must be stored in a traceable place.

During code review, try reading the list of test names on its own. If you can understand the key behaviors, conditions, and protected outcomes, the naming convention is working well. If many names require opening the test body to understand, suggest clarifying the names along with reviewing the test boundaries.

## 11. Checklist Before Completing the Red Step

- [ ] The test name states the behavior or outcome to verify.
- [ ] The name expresses the key condition or triggering context.
- [ ] The name accurately reflects the assertions and actual behavior in the test body.
- [ ] The expected result comes from confirmed requirements or decisions.
- [ ] The name does not rely on implementation details that may change during refactoring.
- [ ] Boundary and error cases clearly state the relevant threshold, data, or error type.
- [ ] Parameterized tests have a clear general name and display names distinguishing each data set.
- [ ] Class and method names follow project conventions and are discovered by JUnit/the build tool.
- [ ] When the test fails, the report helps readers understand which behavior is unmet without guessing.

Clear test names make the intent of the Red step easy to understand before production code is written. When names express conditions and expected outcomes, the team can read reports quickly, recognize failing boundary cases, and maintain the test suite as an executable description of software behavior. This is the foundation for proceeding to the Green and Refactor steps in a controlled manner.
