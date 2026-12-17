# Structuring Test Cases with Arrange–Act–Assert (AAA)

In Test-Driven Development (TDD), each test describes a behavior that the software needs to provide. How a test is structured affects how easily readers understand requirements, diagnose failures, and change code safely. A common, easy-to-apply structure with JUnit 5 is **Arrange–Act–Assert (AAA)**.

AAA divides a test case into three sections with clear purposes: preparing the initial conditions, performing the action under test, and verifying the observed outcome. This structure fits the Red–Green–Refactor rhythm: a new test expresses the behavior in the Red step, minimal code satisfies the test in the Green step, and developers can improve test and code organization in the Refactor step.

## 1. The Three Parts of AAA

~~~text
+-----------------------------------+
| Arrange                           |
| Data, state, objects,             |
| and dependencies                  |
+-----------------+-----------------+
                  |
                  v
+-----------------------------------+
| Act                               |
| Invoke the behavior under test    |
+-----------------+-----------------+
                  |
                  v
+-----------------------------------+
| Assert                            |
| Compare the actual result         |
| with the expected result          |
+-----------------------------------+
~~~

- **Arrange:** create input data, initial state, the object under test, and the required dependencies.
- **Act:** invoke the public behavior that the test is verifying. Usually, this is a single main business action.
- **Assert:** compare the actual result with the expected result, checking post-action state or significant contract effects.

Simple example: prepare an original price of 1,000 and a 10% discount, call the discounted-price calculation function, and verify that the result is 900. Readers can follow the test in the exact sequence of the behavior.

## 2. Arrange: Preparing Exactly the Required Conditions

Arrange sets up the context so the behavior can be tested. This section typically includes:

- Test inputs, such as strings, monetary amounts, orders, or lists of items.
- Initial state, such as an active account or an order awaiting payment.
- The System Under Test (SUT).
- Replaced or configured dependencies, such as a fake repository, a payment gateway stub, or a fixed clock.

### Prepare Only What the Test Needs

The larger the fixture, the harder it is for readers to know which condition affects the outcome. Create the minimal amount of data needed to represent the scenario. If a test checks a discount calculation, usually only the original price and discount percentage are needed; there is no need to create a customer, warehouse, and payment gateway.

Example:

~~~java
@Test
void appliesTenPercentDiscount() {
    // Arrange
    PriceCalculator calculator = new PriceCalculator();
    int originalPrice = 1000;
    int discountPercent = 10;

    // Act
    int finalPrice = calculator.applyDiscount(originalPrice, discountPercent);

    // Assert
    assertEquals(900, finalPrice);
}
~~~

The important data is placed right inside the test, so readers know why the expected result is 900.

### Use a Factory or Builder When Fixtures Repeat

If many tests need the same valid object with many attributes, you can use a factory or test data builder. Helper names should describe the scenario, for example `OrderSamples.validOrder()` or `OrderSamples.expiredOrder()`.

Avoid generic helpers like `createData(true, false, 3)`. Boolean flags do not convey the meaning of the data and make Arrange hard to read. If an attribute is the focus of the test, keep that value directly in the test method rather than hiding it inside a helper.

### Prepare Dependencies Intentionally

When a test checks a service that depends on a repository or an external service, Arrange needs to configure the dependency's response. For example, a payment gateway stub can return an approved result to test the success branch. Each test should have an independent configuration so results are not affected by a previous test.

Do not replace every dependency with a mock out of habit. Use a fake when you need a simple working implementation, a stub when you only need a predefined result, and a mock when you need to verify an interaction that is part of the contract.

### Choosing Where to Place Setup

- Put data directly in the test when it is short and clarifies the scenario.
- Use JUnit `@BeforeEach` for objects or base fixtures shared by multiple tests in the class.
- Use a factory/builder for repeated data that carries business meaning.
- Use `@BeforeAll` only for shared resources that truly need class scope and can be shared safely.

If `@BeforeEach` creates too much state, each test becomes harder to understand in terms of its specific conditions. Keep shared setup minimal and add scenario-specific data in each test.

## 3. Act: Executing the Behavior Under Test

Act is the section that invokes the behavior being tested. There should be one main business action so that when a test fails, readers know which operation caused the problem.

Example:

~~~java
int finalPrice = calculator.applyDiscount(originalPrice, discountPercent);
~~~

Do not put multiple independent scenarios into the same Act section:

~~~java
service.createOrder(order);
service.pay(order.id());
service.cancel(order.id());
service.refund(order.id());
~~~

The snippet above performs several different behaviors. If the final assertion fails, it is hard to tell which step went wrong. Split them into separate tests such as creating an order, paying an order, canceling an order, and refunding.

One action may call multiple internal methods if together they form a single meaningful public operation. What matters is testing one behavior at the right boundary, not counting lines in Act.

### Storing the Result from Act

For methods that return a value, assign the result to a clearly named variable and then check it in Assert:

~~~java
OrderResult result = orderService.submit(order);
assertEquals(OrderStatus.SUBMITTED, result.status());
~~~

This separates the action from the assertion. For actions that do not return a value, such as updating state or emitting an event, Assert can query public state or verify the effect via a test double.

## 4. Assert: Verifying Meaningful Outcomes

Assert compares what happened against what was required. Assertions should be specific enough to catch incorrect results and stable enough not to be tied to unrelated implementation details.

JUnit 5 provides several commonly used assertions:

| Purpose | Assertion | Meaning |
|---|---|---|
| Value comparison | assertEquals(expected, actual) | Result equals the expected value |
| Condition check | assertTrue(condition) / assertFalse(condition) | Condition is true or false |
| Null check | assertNull(actual) / assertNotNull(actual) | Result has or does not have a value |
| Exception check | assertThrows(Type.class, executable) | Action throws the expected exception type |
| Multiple properties check | assertAll(...) | Runs multiple independent assertions on the same result |
| Collection comparison | assertIterableEquals(expected, actual) | Matching contents and element order |

Example of testing invalid input:

~~~java
@Test
void rejectsNegativePrice() {
    // Arrange
    PriceCalculator calculator = new PriceCalculator();
    int invalidPrice = -1;

    // Act + Assert
    assertThrows(IllegalArgumentException.class,
        () -> calculator.applyDiscount(invalidPrice, 10));
}
~~~

In an exception test, the action is placed inside `assertThrows` because executing the action itself is what needs to be verified. This still follows AAA: arrange the data, execute within the assertion, and verify the exception type.

### Assert Outcomes Instead of Internal Details

If the requirement is that the discounted price equals 900, assert the value 900. Do not assert how many times a private method was called or what value an internal variable holds, unless that interaction is part of the observable contract.

Assertions that are too weak also reduce the value of a test. Checking only that a result is not null can miss an object containing invalid state. Verify the attributes that users or callers actually rely on.

### Verifying Multiple Attributes of the Same Result

When an action returns an object with multiple related attributes, `assertAll` reports all discrepancies in a single run:

~~~java
assertAll(
    () -> assertEquals(OrderStatus.SUBMITTED, result.status()),
    () -> assertEquals(120000, result.total()),
    () -> assertEquals("customer-10", result.customerId())
);
~~~

These assertions together describe the outcome of a single order submission. If each assertion requires a different action or initial state, split them into separate tests.

## 5. A Complete JUnit 5 Test Class Following AAA

The example below groups pricing behaviors in one class. Each test has clear Arrange, Act, and Assert sections:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void appliesTenPercentDiscount() {
        // Arrange
        int originalPrice = 1000;
        int discountPercent = 10;

        // Act
        int finalPrice = calculator.applyDiscount(originalPrice, discountPercent);

        // Assert
        assertEquals(900, finalPrice);
    }

    @Test
    void keepsPriceWhenDiscountIsZero() {
        // Arrange
        int originalPrice = 1000;
        int discountPercent = 0;

        // Act
        int finalPrice = calculator.applyDiscount(originalPrice, discountPercent);

        // Assert
        assertEquals(1000, finalPrice);
    }

    @Test
    void rejectsDiscountAboveOneHundredPercent() {
        // Arrange
        int originalPrice = 1000;
        int invalidDiscount = 101;

        // Act + Assert
        assertThrows(IllegalArgumentException.class,
            () -> calculator.applyDiscount(originalPrice, invalidDiscount));
    }
}
~~~

`PriceCalculator` is an illustrative component. The example shows each test having a single objective and its own data; the exception case uses `assertThrows` to combine execution with error verification.

## 6. AAA with Parameterized Tests

When multiple datasets verify the same rule, `@ParameterizedTest` helps keep the Arrange–Act–Assert structure consistent without duplicating near-identical methods.

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorParameterizedTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @ParameterizedTest
    @CsvSource({
        "1000, 0, 1000",
        "1000, 10, 900",
        "1000, 100, 0"
    })
    void calculatesFinalPrice(int originalPrice, int percent, int expectedPrice) {
        // Arrange: the parameters provide the data for the current case.

        // Act
        int actualPrice = calculator.applyDiscount(originalPrice, percent);

        // Assert
        assertEquals(expectedPrice, actualPrice);
    }
}
~~~

Each row of data creates a test execution with the same structure. Use parameterized tests only when the cases share the same behavior to verify. If a case needs to check an exception or a different side effect, a separate test is usually easier to read.

## 7. Grouping Contexts with @Nested While Keeping AAA in Each Test

JUnit 5's `@Nested` helps group tests by context, such as valid input and invalid input. Each method inside still follows AAA:

~~~java
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorContextTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @Nested
    class WithValidInput {
        @Test
        void calculatesDiscountedPrice() {
            // Arrange
            int price = 1000;
            int percent = 10;

            // Act
            int result = calculator.applyDiscount(price, percent);

            // Assert
            assertEquals(900, result);
        }
    }

    @Nested
    class WithInvalidInput {
        @Test
        void rejectsNegativePrice() {
            // Arrange
            int price = -1;

            // Act + Assert
            assertThrows(IllegalArgumentException.class,
                () -> calculator.applyDiscount(price, 10));
        }
    }
}
~~~

Nested class names provide shared context, while specific data remains inside each test. There is no need to create multiple levels of nesting if they do not clarify conditions.

## 8. Common AAA Structuring Mistakes

| Issue | Why It Causes Difficulty | How to Improve |
|---|---|---|
| Arrange creates too much data | Hard to know which data affects the result | Create only the minimal fixture |
| Setup hidden in generic helpers | Test conditions are no longer visible | Use scenario-named factories or move data into the test |
| Act has multiple independent actions | Hard to pinpoint the failing step | Split by the behavior under test |
| Assert only checks overly generic results | Can miss incorrect state | Verify values and effects belonging to the contract |
| Assertions check internal details | Tests break easily during refactoring | Verify observable behavior |
| One test contains multiple scenarios | Failure in one part masks another | Split tests or use parameterized tests when sharing one rule |
| Shared mutable state across tests | Results depend on execution order | Each test prepares its own data and cleans up its resources |

### Do Not Force Every Test into Three Formal Separate Blocks

AAA is a way of organizing thought, not a requirement to have three equal-length code regions or three comments in every method. Short tests can be written directly:

~~~java
@Test
void returnsZeroForFullDiscount() {
    assertEquals(0, calculator.applyDiscount(1000, 100));
}
~~~

Here, Arrange is the input values, Act is the method call inside the assertion, and Assert is the comparison. If splitting variables or adding comments does not make the test clearer, keeping the concise form is fine.

## 9. Maintaining AAA in the Red–Green–Refactor Cycle

AAA gives each TDD cycle a stable structure:

1. **Red:** write a test with Arrange expressing the condition, Act calling the desired API, and Assert verifying the behavior not yet satisfied. Run the test to confirm it fails for the right reason.
2. **Green:** implement the minimal amount of code for the assertion to pass. Run the new test and related tests.
3. **Refactor:** improve production code or test structure. Preserve the meaning of Arrange, Act, and Assert; rerun the tests to confirm behavior is preserved.

If a test becomes hard to write because Arrange is too complex, that may signal that the fixture or API is hard to use. If Act has to call multiple unrelated operations, the component may have too many responsibilities. If Assert must inspect many internal details, reconsider the behavioral boundary being verified.

## 10. Checklist Before Finishing a Test Case

| Question | Sign of Readiness |
|---|---|
| Does Arrange clearly express the initial condition? | Minimal and meaningful data |
| Are dependencies prepared reliably? | Stubs, fakes, or mocks used for the right purpose |
| Does Act focus on one behavior? | One main, easily recognizable business operation |
| Does Assert verify the right contract? | Specific expected values, independent of internal details |
| Does the test name state the scenario clearly? | Readers understand the condition and expected result |
| Can the test run independently? | Does not require another test to create data first |
| Can the test be read quickly? | No hidden setup or unrelated actions |

A well-structured AAA test lets readers move from initial conditions to action and then to result without tracing through many layers of code. Use Arrange to clarify context, Act to identify behavior, and Assert to record a verifiable contract. When this structure is maintained across Red–Green–Refactor cycles, the test suite becomes living documentation of software behavior and provides reliable feedback for every change.