# Using TDD to Develop Calculations and Pricing Rules by Example

Pricing calculations often start with a simple formula, but quickly accumulate business rules: volume discounts, tax calculated on the discounted price, currency rounding, input limits, and edge cases. If you write the entire formula at once and test it only afterward, it is very hard to tell which rule caused a discrepancy.

Test-Driven Development (TDD) helps develop pricing logic one small example at a time. Each Red–Green–Refactor cycle adds an observable rule: write a test expressing the expected result, run it to see it fail, write the minimum code to make the test pass, and improve the structure when needed. The test suite gradually accumulates into an executable specification for how pricing is calculated.

This lesson uses a running example: calculating an order price from unit price, quantity, and tax rate. To illustrate rounding clearly, the example assumes a currency with two decimal places. For VND or currencies with different precision rules, the number of decimal places and rounding rules must be adjusted according to the system's currency policy.

## 1. Clarify the Rules Before Writing Tests

Before starting, turn the requirements into concrete rules. For example, the business team agrees on the following:

1. Unit price must not be negative and quantity must be a positive integer.
2. Subtotal equals unit price multiplied by quantity.
3. Volume discount: fewer than 5 items get no discount; 5 to 9 items get a 5% discount; 10 or more items get a 10% discount.
4. Tax is calculated on the amount after discount.
5. Input unit price is normalized to two decimal places before multiplication; derived monetary amounts are rounded to two decimal places using `HALF_UP` at the discount, tax, and total calculation steps.
6. The tax rate is between 0% and 100% within the scope of this example.

These are hypothetical rules for learning how to apply TDD. A real system must confirm with the business team the order in which promotions are applied, how taxes are added, discount thresholds, currency units, and rounding rules. Do not infer these from field names or from the current implementation.

### Initial Test List

| ID | Example | Result to verify | Priority |
|---|---|---|---|
| P01 | Unit price 10.00, quantity 1 | Subtotal 10.00, no discount | P0 |
| P02 | Quantity 4 | Below threshold, 0% discount | P0 |
| P03 | Quantity 5 | Reaches first threshold, 5% discount | P0 |
| P04 | Quantity 9 | Still in the 5% discount tier | P1 |
| P05 | Quantity 10 | Reaches next threshold, 10% discount | P0 |
| P06 | Tax rate 10% | Tax calculated on discounted amount | P0 |
| P07 | Amount with fractional part when calculating percentage | Rounded using `HALF_UP` | P1 |
| P08 | Negative unit price or quantity 0 | Reject invalid input | P0 |
| P09 | Negative tax rate or greater than 100% | Reject invalid input | P1 |

The list helps reveal important boundaries before implementation. You do not have to write all tests at once; pick the next smallest valuable case and iterate with TDD.

## 2. Start with the Subtotal Calculation

Pick the simplest example: one item with a unit price of 10.00 and quantity 1 has a subtotal of 10.00. The first test should accurately describe how clients use the pricing calculator and the expected result.

```java
import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PricingCalculatorTest {
    private final PricingCalculator calculator = new PricingCalculator();

    @Test
    void calculatesSubtotalForOneItem() {
        // Arrange
        var request = new PriceRequest(
            new BigDecimal("10.00"), 1, new BigDecimal("10"));

        // Act
        PriceBreakdown result = calculator.calculate(request);

        // Assert
        assertEquals(new BigDecimal("10.00"), result.subtotal());
    }
}
```

### Red

If `PricingCalculator` or `PriceRequest` does not exist yet, create minimal signatures so the test compiles. The test should fail at the assertion because the result is not yet right; compile errors due to missing classes or wrong imports are not useful Red feedback about behavior.

### Green

Write the minimum code to return the subtotal. There is no need to build a promotion system, tax logic, or complex configuration when the current test only requires multiplying unit price by quantity.

### Refactor

Give clear names to `PriceRequest`, `PriceBreakdown`, and `subtotal`. If the current calculation is readable and has no duplication that hurts maintainability, you can stop refactoring and move to the next example.

## 3. Add the Volume Discount Rule

After the subtotal works, add an example at the 5-item threshold. With a unit price of 10.00 and quantity 5, the subtotal is 50.00; a 5% discount is 2.50.

```java
@Test
void appliesFivePercentDiscountFromFiveItems() {
    var request = new PriceRequest(
        new BigDecimal("10.00"), 5, new BigDecimal("0"));

    PriceBreakdown result = calculator.calculate(request);

    assertEquals(new BigDecimal("50.00"), result.subtotal());
    assertEquals(new BigDecimal("2.50"), result.discount());
}
```

This test will fail because the system does not apply a discount yet. Implement the minimal rule to pass, then add examples for quantities 4 and 10 to verify both sides of the thresholds.

| Quantity | Subtotal at unit price 10.00 | Discount rate | Discount amount |
|---:|---:|---:|---:|
| 4 | 40.00 | 0% | 0.00 |
| 5 | 50.00 | 5% | 2.50 |
| 9 | 90.00 | 5% | 4.50 |
| 10 | 100.00 | 10% | 10.00 |

The 4/5 and 9/10 cases are important because they test tier boundaries. Testing only quantities 5 and 10 can miss mistakes like using `>` instead of `>=` or misconfiguring a discount tier condition.

One way to express the rule after having the corresponding tests:

```java
private BigDecimal discountPercentFor(int quantity) {
    if (quantity >= 10) {
        return new BigDecimal("10");
    }
    if (quantity >= 5) {
        return new BigDecimal("5");
    }
    return BigDecimal.ZERO;
}
```

There is no need to write an abstraction like `DiscountRuleEngine` when there are only two thresholds. When more rules are added, new tests will show whether extracting a policy or price-table configuration brings practical benefits.

## 4. Add Tax and Verify Application Order

Tax is a classic example of why calculation order must be expressed clearly. Under the assumed rules in this lesson, tax is calculated on the amount after discount.

With unit price 10.00, quantity 5, and tax rate 10%:

1. Subtotal: 10.00 × 5 = 50.00.
2. Discount: 50.00 × 5% = 2.50.
3. Taxable amount: 50.00 − 2.50 = 47.50.
4. Tax: 47.50 × 10% = 4.75.
5. Total: 47.50 + 4.75 = 52.25.

The test describes the final result and its key components:

```java
@Test
void calculatesTaxAfterApplyingQuantityDiscount() {
    var request = new PriceRequest(
        new BigDecimal("10.00"), 5, new BigDecimal("10"));

    PriceBreakdown result = calculator.calculate(request);

    assertEquals(new BigDecimal("50.00"), result.subtotal());
    assertEquals(new BigDecimal("2.50"), result.discount());
    assertEquals(new BigDecimal("47.50"), result.taxableAmount());
    assertEquals(new BigDecimal("4.75"), result.tax());
    assertEquals(new BigDecimal("52.25"), result.total());
}
```

If the code calculates tax before the discount, the test will catch the wrong result. Assertions on each component help readers identify whether the discrepancy is in the subtotal, discount, taxable amount, or tax.

The application order in a real system may differ—for example, tax calculated per line item, multiple tax types, or promotions that do not reduce the taxable amount. Write tests according to the rules confirmed by the business.

## 5. Control Precision and Money Rounding

Do not use `double` or `float` for monetary calculations that require decimal precision. Binary floating-point types cannot represent many decimal fractions accurately; rounding errors can accumulate when multiplying, dividing, or summing many line items.

In Java, use `BigDecimal` and construct values from strings:

```java
BigDecimal price = new BigDecimal("19.99");
```

Avoid:

```java
BigDecimal price = new BigDecimal(19.99);
```

The second approach introduces the binary representation error of `double` into `BigDecimal` right from the start.

### Choose the Rounding Rule with Tests

Suppose quantity is 10, unit price is 0.05, and discount rate is 10%:

- Subtotal: 0.50.
- Exact discount: 0.05.
- Taxable amount: 0.45.
- 10% tax: 0.045, rounded `HALF_UP` to 0.05.
- Total: 0.50.

The test clarifies the rounding policy:

```java
@Test
void roundsTaxToTwoDecimalPlacesUsingHalfUp() {
    var request = new PriceRequest(
        new BigDecimal("0.05"), 10, new BigDecimal("10"));

    PriceBreakdown result = calculator.calculate(request);

    assertEquals(new BigDecimal("0.05"), result.tax());
    assertEquals(new BigDecimal("0.50"), result.total());
}
```

`BigDecimal.equals` compares both value and scale. Therefore, if the result is `0.5` while the expected value is `0.50`, `assertEquals` will fail. You can normalize all monetary values to the same scale before returning, or use `compareTo` in assertions if scale is not what is being tested. In this example, a scale of 2 is part of the contract.

### Currency Determines Scale

Not every currency has two decimal places. For VND, systems typically represent amounts in whole dong units; some other currencies have two or three decimal places. Obtain the currency scale from a currency policy or explicit configuration rather than defaulting to 2 for all currencies. You also need to agree on whether rounding happens at the line-item level or the order-total level.

## 6. From Individual Tests to Rule-Based Test Suites

After several iterations, you can organize tests by behavioral group. JUnit 5 supports `@ParameterizedTest` for cases sharing the same structure:

```java
import java.math.BigDecimal;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class QuantityDiscountTest {
    private final PricingCalculator calculator = new PricingCalculator();

    @ParameterizedTest
    @CsvSource({
        "4, 0.00",
        "5, 2.50",
        "9, 4.50",
        "10, 10.00"
    })
    void appliesTheCorrectDiscountForEachQuantity(int quantity, String expectedDiscount) {
        var request = new PriceRequest(
            new BigDecimal("10.00"), quantity, new BigDecimal("0"));

        PriceBreakdown result = calculator.calculate(request);

        assertEquals(new BigDecimal(expectedDiscount), result.discount());
    }
}
```

These examples all verify the same volume discount rule, so they can share one parameterized test. Cases checking exceptions or tax calculation order serve different purposes and should be kept as separate tests so failure reports remain easy to understand.

## 7. A Reference Implementation Guided by Tests

After examples have been added step by step and turned green, a small implementation might look like the following. In TDD practice, you do not write all of this code before the first test; it is the cumulative result of the iterations.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

record PriceRequest(
    BigDecimal unitPrice,
    int quantity,
    BigDecimal taxRatePercent
) {}

record PriceBreakdown(
    BigDecimal subtotal,
    BigDecimal discount,
    BigDecimal taxableAmount,
    BigDecimal tax,
    BigDecimal total
) {}

final class PricingCalculator {
    private static final int MONEY_SCALE = 2;
    private static final BigDecimal HUNDRED = new BigDecimal("100");
    private static final BigDecimal FIVE_PERCENT = new BigDecimal("5");
    private static final BigDecimal TEN_PERCENT = new BigDecimal("10");

    PriceBreakdown calculate(PriceRequest request) {
        validate(request);

        BigDecimal unitPrice = money(request.unitPrice());
        BigDecimal subtotal = money(
            unitPrice.multiply(BigDecimal.valueOf(request.quantity())));

        BigDecimal discount = percentage(
            subtotal, discountPercentFor(request.quantity()));
        BigDecimal taxableAmount = money(subtotal.subtract(discount));
        BigDecimal tax = percentage(taxableAmount, request.taxRatePercent());
        BigDecimal total = money(taxableAmount.add(tax));

        return new PriceBreakdown(subtotal, discount, taxableAmount, tax, total);
    }

    private void validate(PriceRequest request) {
        if (request == null
                || request.unitPrice() == null
                || request.taxRatePercent() == null) {
            throw new IllegalArgumentException("Pricing input is required");
        }
        if (request.unitPrice().signum() < 0) {
            throw new IllegalArgumentException("Unit price must not be negative");
        }
        if (request.quantity() <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (request.taxRatePercent().signum() < 0
                || request.taxRatePercent().compareTo(HUNDRED) > 0) {
            throw new IllegalArgumentException("Tax rate must be between 0 and 100");
        }
    }

    private BigDecimal discountPercentFor(int quantity) {
        if (quantity >= 10) {
            return TEN_PERCENT;
        }
        if (quantity >= 5) {
            return FIVE_PERCENT;
        }
        return BigDecimal.ZERO;
    }

    private BigDecimal percentage(BigDecimal amount, BigDecimal percent) {
        return amount.multiply(percent)
            .divide(HUNDRED, MONEY_SCALE, RoundingMode.HALF_UP);
    }

    private BigDecimal money(BigDecimal amount) {
        return amount.setScale(MONEY_SCALE, RoundingMode.HALF_UP);
    }
}
```

This snippet assumes all monetary results are normalized to two decimal places. If the application supports multiple currencies, `MONEY_SCALE` and the rounding policy should be supplied per currency rather than using a global constant.

## 8. Test Invalid Data and Edge Cases

Once the main flow works, add tests for invalid inputs. These tests help pricing rules fail early and clearly instead of producing wrong totals.

```java
import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class PricingValidationTest {
    private final PricingCalculator calculator = new PricingCalculator();

    @Test
    void rejectsNegativeUnitPrice() {
        var request = new PriceRequest(
            new BigDecimal("-0.01"), 1, new BigDecimal("10"));

        assertThrows(IllegalArgumentException.class,
            () -> calculator.calculate(request));
    }

    @Test
    void rejectsZeroQuantity() {
        var request = new PriceRequest(
            new BigDecimal("10.00"), 0, new BigDecimal("10"));

        assertThrows(IllegalArgumentException.class,
            () -> calculator.calculate(request));
    }

    @Test
    void rejectsTaxRateAboveOneHundredPercent() {
        var request = new PriceRequest(
            new BigDecimal("10.00"), 1, new BigDecimal("100.01"));

        assertThrows(IllegalArgumentException.class,
            () -> calculator.calculate(request));
    }

    @Test
    void rejectsNegativeTaxRate() {
        var request = new PriceRequest(
            new BigDecimal("10.00"), 1, new BigDecimal("-0.01"));

        assertThrows(IllegalArgumentException.class,
            () -> calculator.calculate(request));
    }
}
```

Other important edge cases to consider according to the contract:

- Quantities immediately below, exactly at, and immediately above discount thresholds.
- 0% and 100% tax rates.
- Unit price equal to 0.
- Large order totals near storage limits or business limits.
- Discount equal to the entire subtotal.
- Multiple line items with different rounding effects if the system calculates per line.
- `null` values or mismatched currencies if the model allows multiple currencies.

Do not create tests for every arbitrary combination. Select representative cases for distinct rules, boundaries, and meaningful risks.

## 9. Refactor Using Evidence from Tests

When all tests are green, review the structure without changing behavior:

- Extract `discountPercentFor` if threshold conditions make the total calculation method hard to read.
- Name `subtotal`, `discount`, `taxableAmount`, and `tax` clearly to reflect the business order.
- Move scale and rounding mode into a currency policy object if the system supports multiple currencies.
- Avoid creating a generic abstraction for a simple formula before a second need exists.
- Keep tests verifying business outcomes rather than coupling them to private methods or how internal variables are stored.

After each structural change, rerun the pricing calculator tests and related tests. If a test fails, determine whether the refactor unintentionally changed behavior or whether the assertion depends on an implementation detail. Refactoring should preserve all verified outcomes.

## 10. Organize Tests by Component and Scope

As pricing rules grow, tests can be split by business concept:

```text
src/test/java/com/example/pricing/
  PricingCalculatorTest.java
  QuantityDiscountTest.java
  TaxCalculationTest.java
  PricingValidationTest.java
```

There is no need to split files prematurely when there are only a few tests. Split classes once a behavioral group is large enough to have its own name and purpose. If a test needs a database to verify that a price table is loaded properly, that is a separate integration test for the repository or adapter; there is no need to use a database to test a pure discount formula.

## 11. Common Mistakes When Applying TDD to Pricing Logic

| Mistake | Consequence | Prevention |
|---|---|---|
| Writing the entire formula first and testing afterward | Hard to pinpoint which rule causes a discrepancy | Add one example at a time via Red–Green–Refactor |
| Using `double` for money | Decimal inaccuracies can accumulate | Use `BigDecimal` and an explicit scale policy |
| Leaving discount and tax order unspecified | Calculation components may be interpreted differently | Document the order in requirements and tests |
| Testing only typical values | Misses bugs at thresholds | Test immediately below, at, and above thresholds |
| Using `>` instead of `>=` or vice versa | Wrong discount tier at the boundary | Test both sides of every threshold |
| Rounding inconsistently in multiple places | Line totals and order total diverge | Define rounding points and apply consistently |
| Computing expected values with the same production logic | Tests can repeat the same bug | Write expected outcomes independently from business examples |
| Mixing pricing calculations with database access | Slow tests that are hard to isolate | Separate pure policies from adapters and repositories |
| Changing requirements while keeping outdated tests | Test suite asserts obsolete rules | Update tests according to confirmed business decisions |

## 12. Checklist for Each TDD Cycle on Pricing Calculations

| Step | Check question |
|---|---|
| Clarify example | Are inputs, applicable rules, and expected outcomes concrete? |
| Red | Does the test compile and fail because the behavior is not yet met? |
| Green | Is the new code the minimum needed to make the test pass? |
| Rounding | Are scale, currency, and rounding mode specified? |
| Boundary | Have discount thresholds, tax boundaries, and input limits been tested? |
| Regression | Do existing tests still pass after adding the new rule? |
| Refactor | Is the structure clearer while preserving the exact same results? |
| Next example | Does the next example add a genuinely distinct rule or risk? |

Developing pricing logic with TDD ensures every added rule has a concrete example and a verifiable outcome. Start from the subtotal calculation, then add discount tiers, tax order, rounding, and input validation step by step. When tests are kept and run after every change, they become a safety net allowing the team to expand price tables and promotion policies while keeping agreed-upon behavior under control.
