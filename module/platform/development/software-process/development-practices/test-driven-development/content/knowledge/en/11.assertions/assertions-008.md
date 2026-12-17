# Detecting Weak Assertions, Overly Broad Conditions, and Always-Green Tests

In the **Assertions** chapter of module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, assertions are what confirm whether actual results satisfy the described behavior. A test can be discovered and execute successfully yet still offer very little protection if its assertion checks an overly easy condition. Worse, a test can stay always green because it never actually executes the behavior under test, swallows errors, or never reaches the assertion.

In Test-Driven Development (TDD), a good test must accomplish two things: pass when the system meets the contract and fail when important behavior is broken. Therefore, evaluate assertions based on what they prove, not merely on whether JUnit displays green.

## Assertions Must Verify the Observable Contract

A good assertion originates from business requirements. It specifies the expected outcome precisely enough to distinguish valid behavior from plausible bugs.

Suppose the agreed rule is: orders of 100,000 VND or more receive a 10% discount; orders below that receive no discount. For a 100,000 VND order, the expected discount is 10,000 VND.

A test verifying the exact outcome:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {
    @Test
    void calculatesTenPercentDiscountAtThreshold() {
        DiscountCalculator calculator = new DiscountCalculator();

        int discount = calculator.discountFor(100_000);

        assertEquals(10_000, discount);
    }
}
~~~

The assertion compares the expected value with the actual value. If the method returns 0, 1,000, or 100,000, the test fails. It directly verifies the discount rate rule.

A weaker assertion would be:

~~~java
assertTrue(discount > 0);
~~~

This test still passes if the method returns only 1 VND. It proves a positive discount exists, yet does not prove the discount equals 10% of the order value. When requirements define a specific value, verify that exact value.

## Recognizing Weak Assertions

Weak assertions check a condition that holds across many situations, even when important behavior is broken. The patterns below often create the illusion of test coverage without adequately protecting the contract.

### Checking Only Non-Null

Example:

~~~java
Order order = orderService.createOrder(request);

assertNotNull(order);
~~~

The test proves only that the method returned a non-null reference. It still passes if the order ID is wrong, the total is wrong, the status is wrong, or line items are missing.

If the contract requires the created order to have specific attributes, assert those attributes:

~~~java
assertNotNull(order);
assertEquals("ORDER-100", order.id());
assertEquals(OrderStatus.CREATED, order.status());
assertEquals(2, order.lines().size());
assertEquals(150_000, order.total());
~~~

You do not need to check every internal field. Select attributes representing behavior callers rely upon. If identifiers are auto-generated with no fixed value in requirements, you can verify format or uniqueness per the contract rather than guessing a concrete value.

### Checking Overly Broad Conditions

Example:

~~~java
assertTrue(result.contains("paid"));
~~~

This condition also evaluates to true for the string `"unpaid"` because it contains `"paid"`. The assertion checked an overly broad text fragment rather than verifying the real status.

If the result has an enum status, assert that value:

~~~java
assertEquals(PaymentStatus.PAID, result.status());
~~~

If the contract mandates an exact message, compare the full message. If it only requires the message to contain a stable fragment, check that fragment while picking a specific enough substring that it will not falsely match invalid cases.

### Checking Only Part of a List

Example:

~~~java
assertTrue(actualItems.contains(expectedItem));
~~~

This assertion still passes if the list contains extra forbidden elements, contains duplicates, or has the wrong order. If the contract requires the entire list to be right, compare the whole list:

~~~java
assertEquals(expectedItems, actualItems);
~~~

Or use an assertion tailored to the data type and ordering rules. For unordered collections, compare with set semantics; for ordered lists, verify both contents and order.

### Using Too Wide a Tolerance Range

For floating-point numbers, JUnit supports delta:

~~~java
assertEquals(expected, actual, delta);
~~~

Delta must reflect the specified precision. If the expected discount is 10,000 and delta is set to 10,000, a result of 0 would still be accepted. Too wide a margin renders the assertion meaningless.

For money, prefer exact types such as `BigDecimal` or integer minor units following system rules. If floats must be used, pick delta from real measurement requirements and be able to explain why that tolerance fits.

## Overly Broad Conditions in Tests

Overly broad conditions do not live solely inside assertions. They can also hide in control branches, filters, matchers, or exception choices. Whenever a test verifies only a general condition, specific defects can slip through.

### Using Existence Checks Instead of Exact Checks

Example:

~~~java
assertTrue(results.size() > 0);
~~~

This condition permits returning one result, ten results, or hundreds of results. If the requirement is to return exactly two matching products, assert both count and contents:

~~~java
assertEquals(2, results.size());
assertEquals(
    List.of("Notebook", "Pen"),
    results.stream().map(Product::name).toList()
);
~~~

If order is not part of the contract, normalize or compare as sets, yet still assert the exact allowed elements.

### Placing Assertions Inside Branches That Might Not Execute

Example:

~~~java
@Test
void returnsExpectedStatus() {
    Response response = client.call();

    if (response != null) {
        assertEquals(200, response.statusCode());
    }
}
~~~

If `response` is `null`, the test finishes without running the assertion. This is a test that can pass even when an important condition went unchecked.

Assert preconditions explicitly before checking outcomes:

~~~java
@Test
void returnsExpectedStatus() {
    Response response = client.call();

    assertNotNull(response);
    assertEquals(200, response.statusCode());
}
~~~

If `null` is a valid outcome under the contract, write a separate test describing that case. Never use conditional branches to accidentally skip assertions.

### Using Overly Broad Matchers

With matcher libraries, checks like "contains this string" or "greater than 0" fit if that is indeed the contract. Yet if requirements specify an exact state or value, broad matchers let wrong results slip through.

Read the matcher as a plain sentence: "What alone does this test require to be true?" If the answer is broader than the business requirement, tighten the condition.

## Checking Exceptions with the Right Type and Cause

An exception-verifying test can also be weak. Example:

~~~java
assertThrows(RuntimeException.class, () -> service.reserve(10));
~~~

`RuntimeException` is a broad superclass. The test still passes if the method throws a `NullPointerException` from a programming bug instead of the business exception reporting insufficient stock.

If the contract states insufficient stock must throw `InsufficientStockException`, assert the right type:

~~~java
InsufficientStockException error = assertThrows(
    InsufficientStockException.class,
    () -> service.reserve(10)
);

assertEquals("Not enough stock", error.getMessage());
~~~

Check the message only if its wording is part of a stable contract. If messages may change by language or design, assert an error code or structured data instead.

Also check state after the failed operation. Throwing the right exception does not yet prove the object was not partially mutated:

~~~java
int availableBefore = stock.available();

assertThrows(
    InsufficientStockException.class,
    () -> stock.reserve(10)
);

assertEquals(availableBefore, stock.available());
~~~

This example confirms that the rejected operation left the remaining quantity unchanged.

## Signs of Always-Green Tests

An always-green test is a test that cannot detect bugs in the behavior it supposedly protects. It may stay green because its assertion is too weak, never runs, gets skipped, or does not invoke the real code under test.

### No Meaningful Assertion

Example:

~~~java
@Test
void calculatesDiscount() {
    DiscountCalculator calculator = new DiscountCalculator();

    calculator.discountFor(100_000);
}
~~~

The method is called, yet no outcome is asserted. The test catches only runtime crashes like unexpected exceptions. It does not verify the right discount amount.

Capture the result and compare it against expectations:

~~~java
@Test
void calculatesDiscount() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertEquals(10_000, calculator.discountFor(100_000));
}
~~~

### Swallowing Exceptions

A dangerous anti-pattern is catching all exceptions and ignoring them:

~~~java
@Test
void createsOrder() {
    try {
        orderService.createOrder(request);
    } catch (Exception ignored) {
        // Error not checked.
    }
}
~~~

If the method fails, the test still finishes normally and reports green. Let unexpected exceptions propagate so JUnit marks the test failed. If an exception is the expected outcome, use `assertThrows` with the right exception type.

### Calling Assertions Under Unreachable Conditions

Example:

~~~java
@Test
void checksOrderTotal() {
    Order order = orderService.createOrder(request);

    if (order.total() < 0) {
        assertEquals(150_000, order.total());
    }
}
~~~

If normal totals are non-negative, the assertion branch never runs. The test fails to verify the order total per requirements. Check the value directly:

~~~java
assertEquals(150_000, order.total());
~~~

### Disabling or Misusing Assumptions

JUnit provides mechanisms such as `@Disabled` and `Assumptions`. They are useful when a test genuinely does not apply in a particular environment or requires a precondition. However, disabled tests do not run; tests aborted by an assumption also do not verify behavior.

Example:

~~~java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

@Disabled("Temporarily disabled")
@Test
void verifiesPayment() {
    // Test has not been executed.
}
~~~

Do not treat a skipped case as proof of passing behavior. Monitor counts of passed, failed, skipped, and aborted tests in reports. If a test stays skipped routinely, identify the environmental condition and how to restore execution.

Assumptions should be reserved for true environmental preconditions outside test scope, such as running an integration test only when a test endpoint is available. Never use assumptions to bypass inputs that currently make production code fail.

### Not Calling the Actual Object Under Test

A test might instantiate a mock or fake and assert only the very data it just configured, instead of invoking production code. The assertion passes while real behavior remains unexecuted.

Trace the data flow: are inputs passed into the production object? Is the target method invoked? Does the asserted outcome come from that object or merely from pre-populated fixtures?

## Checking Mock Interactions Specifically

Mocks are useful when interacting with a dependency is part of the contract. Yet overly broad interaction verification can let defects slip through.

Example:

~~~java
verify(paymentGateway).charge(any());
~~~

The test verifies only that a `charge` call happened with any argument. It still passes if the amount, order ID, or currency is wrong.

If the values are part of the contract, verify them:

~~~java
verify(paymentGateway).charge(
    eq(new Money(150_000, Currency.VND)),
    eq("ORDER-100")
);
~~~

Exact matcher syntax depends on the mocking library. What matters is that the assertion verifies the data the system must send, not merely that some arbitrary interaction occurred.

Do not verify every internal call. If an interaction detail does not affect the observable contract, checking it makes tests brittle during refactoring. Verify only interactions carrying business meaning or needed to prove side effects happened properly.

## Using JUnit 5 to Make Assertions Clear and Informative

### Comparing Values with Expected and Actual

In JUnit, write the expected value first and the actual value second:

~~~java
assertEquals(expectedTotal, actualTotal);
~~~

Clear variable names and ordering make failure messages easy to read. For complex data, build a dedicated expected object or expected collection rather than writing long expressions hard to inspect.

### Using `assertAll` for Multiple Attributes of One Behavior

When a result has multiple attributes to verify, `assertAll` executes all assertions in the group and reports failures together:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

assertAll(
    "created order",
    () -> assertEquals("ORDER-100", order.id()),
    () -> assertEquals(OrderStatus.CREATED, order.status()),
    () -> assertEquals(2, order.lines().size()),
    () -> assertEquals(150_000, order.total())
);
~~~

Assertions in the group should together describe one meaningful outcome. Do not bundle unrelated checks merely to reduce test method count.

### Using Parameterized Tests for Examples Sharing One Rule

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountBoundaryTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest
    @CsvSource({
        "99999, 0",
        "100000, 10000",
        "150000, 15000"
    })
    void appliesDiscountRule(
        int subtotal,
        int expectedDiscount
    ) {
        assertEquals(
            expectedDiscount,
            calculator.discountFor(subtotal)
        );
    }
}
~~~

Each data row needs an expected result derived independently from requirements. Never generate expected values by calling the method under test or copying the same implementation formula, as formula bugs would then appear in both expected and actual.

## Checking Test Suite Sensitivity

A good test suite must fail when important behavior is broken. Beyond running tests against current code, proactively consider plausible wrong mutations.

For the 10% discount example, plausible bugs include:

- Returning 0 for every order.
- Calculating 1% instead of 10%.
- Applying the discount to orders below the threshold.
- Discounting only when strictly greater than 100,000 instead of greater than or equal.
- Calculating the discount on a value other than subtotal.

Ask whether each such change would fail at least one test. If all tests remain green, the suite may lack examples or have assertions that are not tight enough.

### Using Mutation Testing as a Complementary Check

Mutation testing creates small deliberate code variants, such as changing `>=` to `>`, changing division by 10 to division by 100, or altering return values. A sensitive test suite should detect and fail variants that alter protected behavior.

Mutation testing does not replace reading requirements and designing test cases. A mutant can be behaviorally equivalent within the valid input domain, or lie outside contract scope. Inspect surviving mutants individually to decide whether additional tests are needed.

Do not game mutation scores by adding assertions that lock down implementation details. The goal is catching business-meaningful defects.

## How to Investigate a Suspicious Always-Green Test

When a test stays green even though you suspect behavior is broken, check step by step:

1. **Confirm the test actually ran:** inspect report test counts, skipped/aborted statuses, and run filters.
2. **Confirm the right code was called:** verify target objects, methods, dependency injection, and test doubles.
3. **Read the assertion as a requirement:** determine precisely which conditions the assertion allows.
4. **Construct a deliberate wrong example:** pick a wrong output that could still satisfy the current assertion.
5. **Tighten the assertion:** compare values, state, lists, or exceptions matching the contract.
6. **Check state after failure:** verify rejected operations do not cause unintended side effects.
7. **Re-run related tests:** ensure the tightened assertion does not violate already confirmed behaviors.

If the test did not run due to configuration, fix discovery or filters. If it was skipped, review disabled flags or assumptions. If it ran yet the assertion is too broad, replace it with a tighter condition. If a mock is replacing the very object under test, adjust test wiring to execute real production code.

## Distinguishing Tight Assertions from Brittle Assertions

Assertions need to be tight enough to catch wrong behavior without binding internal details outside the contract.

For example, if requirements specify only that the final outcome is an order in status `CREATED`, tests should not require a specific internal method to be called twice. Refactoring may change call counts without altering behavior.

Conversely, if the system must send exactly one payment request with a specific amount and order ID, that is a meaningful interaction and must be verified.

Check what callers or external systems can observe and rely upon. Avoid assertions so broad they accept wrong behavior; also avoid checking implementation details so tightly that every refactor breaks tests.

## Common Mistakes

- **Using only `assertNotNull`:** the object exists, yet its internal data may be wrong.
- **Using `> 0` instead of an exact value:** many wrong values remain accepted.
- **Checking `contains` when full comparison is needed:** extra items or wrong ordering can slip through.
- **Catching overly broad `RuntimeException`:** unexpected programming bugs may be treated as valid outcomes.
- **Swallowing exceptions:** tests exit normally even though the action failed.
- **Placing assertions in uncertain branches:** the test may verify nothing at all.
- **Using assumptions to skip product bugs:** aborted cases provide no behavioral evidence.
- **Verifying only `any()`:** interaction happened, yet arguments could be wrong.
- **Not checking actual executed test counts:** a green build can accompany zero discovered tests.
- **Never testing whether tests fail when code is wrong:** weak assertions can linger unnoticed for a long time.

## Pre-Completion Assertion Review Checklist

- Assertions originate from confirmed requirements or contracts.
- Expected values are specific enough to distinguish right from wrong outcomes.
- Conditions are no broader than necessary.
- Assertions are guaranteed to execute in every relevant run.
- No exceptions are caught and ignored.
- Exceptions are verified for the exact type and triggering condition.
- Disabled, skipped, or aborted tests are visible in reports.
- Mocks verify exact arguments when interactions are part of the contract.
- Post-failure state is verified when relevant invariants exist.
- You can name a meaningful wrong mutation the test would catch.
- The test runner executed the expected number of tests.

A green test only holds value when it actually ran and its assertion genuinely separates right behavior from wrong behavior. Derive assertions from contracts, tighten overly broad conditions, verify exact exceptions and interactions, and ensure cases are not skipped. In TDD, a sensitive test suite provides trustworthy feedback in Red, supports minimal implementation in Green, and safeguards behavior throughout Refactor.
