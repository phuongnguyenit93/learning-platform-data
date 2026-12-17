# Developing a Price Calculator with Boundary Conditions, Priorities, and Rounding Rules

In practice, a price is often determined by multiple rules at once: promotion eligibility thresholds, priority order among offers, maximum discount caps, taxes, and monetary rounding rules. If you write all the logic first and test afterward, it is very easy to miss values right at a threshold or apply two promotions in the wrong order. Test-Driven Development (TDD) helps break the problem into small behaviors, confirming each rule with a test before implementing it.

This practice belongs to module `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. The module guides practicing TDD following the Red–Green–Refactor cycle, using JUnit, test doubles, boundary case testing, and dependency handling to create fast feedback and safe code changes. In the **Practice** chapter, we build an order price calculator using Java and JUnit 5, sequentially testing promotion thresholds, coupon priority, discount caps, and rounding rules.

## 1. Practice Objectives

After this lesson, learners can:

- Translate pricing requirements into conditional rules and clear expected results.
- Write tests for values just below, right at, and just above a threshold.
- Specify the priority order between a coupon and a member discount, while preventing unintended stacking.
- Verify maximum discount caps and rounding using exact decimal arithmetic.
- Use `@ParameterizedTest` to verify multiple datasets against the same rule.
- Perform Red–Green–Refactor in small increments and maintain a regression test suite.

## 2. Problem Statement and Pricing Contract

We build `PriceCalculator` to calculate the final price for an order. Inputs include the item subtotal in Vietnamese Dong, membership status, and whether a coupon is valid. To stay focused on TDD, validating the coupon with an external provider is considered handled in another component; the price calculator simply receives `couponValid` as a fact.

Business rules fixed for this practice:

1. The item subtotal must be within `0` to `1,000,000,000` VND, inclusive of both endpoints. Values outside this range must throw `IllegalArgumentException`.
2. If the coupon is valid and the item subtotal is `500,000` VND or more, apply a `12%` discount, capped at `80,000` VND.
3. An eligible coupon has higher priority than the member discount. The two promotions must not stack.
4. If the coupon is not eligible, members receive a `5%` discount. Non-members without an eligible coupon receive no discount.
5. The discount amount is rounded to whole VND using `HALF_UP` before applying the maximum discount cap.
6. The tax in this exercise is `8%` on the discounted subtotal. The tax amount is rounded to whole VND using `HALF_UP`.
7. The total payable equals the discounted subtotal plus the tax amount.

The exercise scope does not include shipping fees, multiple tax types, refunds, multi-use coupons, or stacking promotions. If those rules are added to a real product, they require separate requirements and tests.

| Component | Rule |
|---|---|
| Input domain | `0 <= subtotalVnd <= 1,000,000,000` |
| Coupon | `couponValid` and subtotal `>= 500,000` |
| Coupon discount | `12%`, maximum `80,000` VND |
| Member discount | `5%` if coupon is not eligible |
| Priority | Eligible coupon beats member discount; no stacking |
| Tax base | Subtotal minus discount |
| Tax | `8%`, rounded `HALF_UP` to whole VND |
| Result | Subtotal, discount, taxable amount, tax, and total |

Independent examples from the rules:

| Subtotal | Member | Valid Coupon | Discount | Taxable | Tax | Total |
|---:|:---:|:---:|---:|---:|---:|---:|
| 100,000 | No | No | 0 | 100,000 | 8,000 | 108,000 |
| 499,999 | No | Yes | 0 | 499,999 | 40,000 | 539,999 |
| 500,000 | No | Yes | 60,000 | 440,000 | 35,200 | 475,200 |
| 600,000 | Yes | Yes | 72,000 | 528,000 | 42,240 | 570,240 |
| 600,000 | Yes | No | 30,000 | 570,000 | 45,600 | 615,600 |
| 1,000,000 | No | Yes | 80,000 | 920,000 | 73,600 | 993,600 |

The expected values in the table are computed directly from the stated contract. They must not be obtained from `PriceCalculator` when tests run.

## 3. Java and JUnit 5 Project Setup

The examples use Java 17 and Maven. Directory structure:

```text
price-calculator/
├── pom.xml
└── src/
    ├── main/java/com/example/pricing/
    │   ├── PriceCalculator.java
    │   └── PriceBreakdown.java
    └── test/java/com/example/pricing/
        └── PriceCalculatorTest.java
```

Minimal configuration in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <junit.version>5.10.2</junit.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.11.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
        </plugin>
    </plugins>
</build>
```

The versions above are pinned examples so the practice is reproducible; existing projects should use dependency management and versions compatible with their build configuration. Run the test suite with `mvn test` from the project root directory.

## 4. First Red: Price Without Promotions

Start with the simplest case: subtotal `100,000` VND, non-member customer, and no coupon. No discount applies; tax is `8,000`; total payable is `108,000`.

Create `PriceCalculatorTest.java`:

```java
package com.example.pricing;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {
    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void calculatesBasePrice_whenNoPromotionApplies() {
        PriceBreakdown result = calculator.calculate(100_000, false, false);

        assertEquals(100_000, result.subtotalVnd());
        assertEquals(0, result.discountVnd());
        assertEquals(100_000, result.taxableVnd());
        assertEquals(8_000, result.taxVnd());
        assertEquals(108_000, result.totalVnd());
    }
}
```

Run `mvn test`. Initially the test may not compile because the class and record do not exist yet. Create the minimal skeleton so the test compiles, then have the method temporarily return wrong results, such as zeroed fields. Run again and confirm the test fails on the assertion with expected `108000` and a different actual value. Import, package, or JUnit configuration errors are not meaningful Red signals.

## 5. Green: Implement the Basic Path

Create the result record `PriceBreakdown.java`:

```java
package com.example.pricing;

public record PriceBreakdown(
        long subtotalVnd,
        long discountVnd,
        long taxableVnd,
        long taxVnd,
        long totalVnd) {
}
```

Create the minimal implementation in `PriceCalculator.java`:

```java
package com.example.pricing;

public final class PriceCalculator {
    public PriceBreakdown calculate(long subtotalVnd, boolean member, boolean couponValid) {
        long taxVnd = Math.round(subtotalVnd * 0.08);
        return new PriceBreakdown(
                subtotalVnd, 0, subtotalVnd, taxVnd, subtotalVnd + taxVnd);
    }
}
```

Run the test again. With the first dataset, the result should turn green. This is a starting implementation to illustrate the Green step; in subsequent steps we will replace the tax calculation with exact decimal arithmetic and add each rule. Do not treat this temporary code as the final design.

## 6. Add Coupon Threshold: Below, At, and Above Threshold

The coupon rule applies only when the coupon is valid and the subtotal is `500,000` VND or more. The three key values around the threshold are `499,999`, `500,000`, and `500,001`. They distinguish `<`, `<=`, and `>=` conditions.

First, add the following imports at the top of `PriceCalculatorTest.java` if not already present:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
```

Then add this test method inside the `PriceCalculatorTest` class:

```java
@ParameterizedTest(name = "subtotal={0}, expected discount={1}")
@CsvSource({
    "499999, 0",
    "500000, 60000",
    "500001, 60000"
})
void appliesCouponAtMinimumSubtotal(long subtotal, long expectedDiscount) {
    PriceBreakdown result = calculator.calculate(subtotal, false, true);

    assertEquals(expectedDiscount, result.discountVnd());
}
```

On the first run, the tests at the threshold and above the threshold will fail because the coupon logic does not exist yet. Write the minimal condition:

```java
if (couponValid && subtotalVnd >= 500_000) {
    discountVnd = Math.round(subtotalVnd * 0.12);
}
```

Run the tests again. If the `500,000` test still fails, check whether the boundary uses `>` instead of `>=`. The value immediately below the threshold must keep the discount at 0.

## 7. Priority Order: Coupon Beats Member Discount

The requirement specifies that the two promotions do not stack. When the coupon is valid and the subtotal meets the threshold, apply the 12% coupon first. Only when the coupon is not eligible is the 5% member discount considered.

Add a test verifying both conditions being true at the same time:

```java
@Test
void usesCouponInsteadOfMemberDiscount_whenBothAreEligible() {
    PriceBreakdown result = calculator.calculate(600_000, true, true);

    assertEquals(72_000, result.discountVnd());
    assertEquals(528_000, result.taxableVnd());
}
```

The expected discount is `72,000` (12% of `600,000`), not `102,000` (adding both 12% and 5%) and not `30,000` (using only the member discount). This is an important test to prove the priority order and the non-stacking rule.

Implement the priority branch:

```java
if (couponValid && subtotalVnd >= 500_000) {
    discountVnd = couponDiscount(subtotalVnd);
} else if (member) {
    discountVnd = memberDiscount(subtotalVnd);
} else {
    discountVnd = 0;
}
```

Using `else if` makes it explicit that only one promotion type is selected. Two independent `if` statements can accidentally stack or overwrite the discount, depending on how they are written.

## 8. When the Coupon Is Not Eligible, Membership Is Considered

A coupon may be invalid or the subtotal may be below the threshold. In those cases, if the customer is a member, the 5% member discount applies. Add the test method below to `PriceCalculatorTest`; the method accepts `couponValid` as well to distinguish a valid coupon below threshold from an invalid coupon:

```java
@ParameterizedTest
@CsvSource({
    "499999, true, true, 25000",
    "600000, false, false, 0",
    "600000, true, false, 30000"
})
void appliesMemberDiscountOnlyWhenCouponIsNotEligible(
        long subtotal, boolean member, boolean couponValid, long expectedDiscount) {
    PriceBreakdown result = calculator.calculate(subtotal, member, couponValid);

    assertEquals(expectedDiscount, result.discountVnd());
}
```

The first data row confirms that the coupon is valid but has not met the threshold, so the member receives a 5% discount. `499,999 × 5% = 24,999.95`, rounded `HALF_UP` to `25,000`. The second row confirms that a non-member gets no discount when the coupon is invalid. The third row confirms that a member still gets a 5% discount when the coupon is invalid.

## 9. Coupon Discount Cap

The coupon gives 12% off but does not exceed `80,000` VND. With a subtotal of `1,000,000`, 12% equals `120,000`, so the discount must be capped at `80,000`.

```java
@Test
void capsCouponDiscount_whenPercentageExceedsMaximum() {
    PriceBreakdown result = calculator.calculate(1_000_000, false, true);

    assertEquals(80_000, result.discountVnd());
    assertEquals(920_000, result.taxableVnd());
}
```

Implement using `Math.min` after rounding the percentage:

```java
long percentageDiscount = roundVnd(subtotalVnd, COUPON_RATE);
long discountVnd = Math.min(percentageDiscount, MAX_COUPON_DISCOUNT_VND);
```

This order matters: calculate the percentage, round according to the rule, and then apply the cap. With a cap in whole VND, the comparison remains clear. If requirements change the rounding method or whether the cap applies before rounding, tests must be updated according to the new business decision.

## 10. Exact Monetary Rounding with BigDecimal

`double` should not be used for monetary calculations because decimal fractions often cannot be represented accurately in binary. For example, `0.1` has no finite binary representation. Small errors can push results to either side of a rounding boundary.

In Java, use `BigDecimal` created from decimal strings or integers, then specify an explicit `RoundingMode`. With the `HALF_UP` rule, a fractional part of 0.5 VND or greater is rounded up by one VND; a fractional part smaller than 0.5 is rounded down.

Example test for rounding the member discount. Add this method to the existing test class:

```java
@Test
void roundsMemberDiscountHalfUp_whenFractionIsExactlyHalfDong() {
    PriceBreakdown result = calculator.calculate(500_010, true, false);

    // 500010 * 5% = 25000.5, rounded HALF_UP to 25001.
    assertEquals(25_001, result.discountVnd());
}
```

Example test for rounding tax:

```java
@ParameterizedTest
@CsvSource({
    "100006, 8000",
    "100007, 8001"
})
void roundsTaxHalfUp_toWholeVnd(long taxableVnd, long expectedTaxVnd) {
    PriceBreakdown result = calculator.calculate(taxableVnd, false, false);

    assertEquals(expectedTaxVnd, result.taxVnd());
}
```

For `100,006 × 8% = 8,000.48`, expected is `8,000`; for `100,007 × 8% = 8,000.56`, expected is `8,001`. These values distinguish `HALF_UP` from always truncating the fractional part.

Helper method that can be used:

```java
private long roundVnd(long amountVnd, BigDecimal rate) {
    return BigDecimal.valueOf(amountVnd)
            .multiply(rate)
            .setScale(0, RoundingMode.HALF_UP)
            .longValueExact();
}
```

`BigDecimal.valueOf(long)` creates an exact decimal value from an integer. Do not use `new BigDecimal(0.08)` because it receives a `double` value that already carries precision error. Create rates using `new BigDecimal("0.08")` or similar string constants.

## 11. Validating Input Domain and Boundary Values

Valid input is in the closed interval from 0 to 1 billion VND. Both endpoints are accepted; negative numbers and numbers above the limit must be rejected.

If not already present, add `import static org.junit.jupiter.api.Assertions.assertThrows;` to the imports of the test class.

```java
@ParameterizedTest
@CsvSource({
    "-1",
    "1000000001"
})
void rejectsSubtotalOutsideSupportedRange(long subtotal) {
    assertThrows(IllegalArgumentException.class,
            () -> calculator.calculate(subtotal, false, false));
}

@ParameterizedTest
@CsvSource({
    "0",
    "1000000000"
})
void acceptsSubtotalAtInclusiveRangeBoundaries(long subtotal) {
    PriceBreakdown result = calculator.calculate(subtotal, false, false);

    assertEquals(subtotal, result.subtotalVnd());
}
```

Input validation condition:

```java
if (subtotalVnd < 0 || subtotalVnd > MAX_SUBTOTAL_VND) {
    throw new IllegalArgumentException("Subtotal is outside the supported range");
}
```

Do not write `subtotalVnd <= 0` if 0 is valid according to the contract. Do not write `subtotalVnd >= MAX_SUBTOTAL_VND` if 1 billion is still accepted. The two tests at the endpoints help catch off-by-one errors.

## 12. Finalizing the Implementation

Once the tests have driven each rule, the implementation can be consolidated into two files. `PriceCalculator.java`:

```java
package com.example.pricing;

import java.math.BigDecimal;
import java.math.RoundingMode;

public final class PriceCalculator {
    private static final long MIN_COUPON_SUBTOTAL_VND = 500_000L;
    private static final long MAX_SUBTOTAL_VND = 1_000_000_000L;
    private static final long MAX_COUPON_DISCOUNT_VND = 80_000L;

    private static final BigDecimal COUPON_RATE = new BigDecimal("0.12");
    private static final BigDecimal MEMBER_RATE = new BigDecimal("0.05");
    private static final BigDecimal TAX_RATE = new BigDecimal("0.08");

    public PriceBreakdown calculate(long subtotalVnd, boolean member, boolean couponValid) {
        validateSubtotal(subtotalVnd);

        long discountVnd = calculateDiscount(subtotalVnd, member, couponValid);
        long taxableVnd = subtotalVnd - discountVnd;
        long taxVnd = roundVnd(taxableVnd, TAX_RATE);
        long totalVnd = taxableVnd + taxVnd;

        return new PriceBreakdown(
                subtotalVnd, discountVnd, taxableVnd, taxVnd, totalVnd);
    }

    private long calculateDiscount(long subtotalVnd, boolean member, boolean couponValid) {
        if (couponValid && subtotalVnd >= MIN_COUPON_SUBTOTAL_VND) {
            long percentageDiscount = roundVnd(subtotalVnd, COUPON_RATE);
            return Math.min(percentageDiscount, MAX_COUPON_DISCOUNT_VND);
        }

        if (member) {
            return roundVnd(subtotalVnd, MEMBER_RATE);
        }

        return 0L;
    }

    private long roundVnd(long amountVnd, BigDecimal rate) {
        return BigDecimal.valueOf(amountVnd)
                .multiply(rate)
                .setScale(0, RoundingMode.HALF_UP)
                .longValueExact();
    }

    private void validateSubtotal(long subtotalVnd) {
        if (subtotalVnd < 0 || subtotalVnd > MAX_SUBTOTAL_VND) {
            throw new IllegalArgumentException(
                    "Subtotal is outside the supported range");
        }
    }
}
```

`PriceBreakdown.java`:

```java
package com.example.pricing;

public record PriceBreakdown(
        long subtotalVnd,
        long discountVnd,
        long taxableVnd,
        long taxVnd,
        long totalVnd) {
}
```

The implementation above keeps the rules in small methods: validating the input domain, selecting promotions in order, rounding rates, and calculating tax. Constants are named so readers can cross-reference them against the contract. The maximum total within the input domain remains safely within the `long` type.

## 13. Consolidated Parameterized Test Suite

After individual tests have driven the logic, examples sharing the same rule can be grouped into `@ParameterizedTest`. Example verifying all discount cases:

```java
@ParameterizedTest(name = "subtotal={0}, member={1}, coupon={2}, discount={3}")
@CsvSource({
    "100000, false, false, 0",
    "499999, false, true, 0",
    "500000, false, true, 60000",
    "500001, false, true, 60000",
    "499999, true, true, 25000",
    "600000, true, false, 30000",
    "600000, true, true, 72000",
    "1000000, false, true, 80000"
})
void selectsExpectedDiscountByPriorityAndThreshold(
        long subtotal, boolean member, boolean couponValid, long expectedDiscount) {
    PriceBreakdown result = calculator.calculate(subtotal, member, couponValid);

    assertEquals(expectedDiscount, result.discountVnd());
}
```

Keep named tests for important contracts such as non-stacking promotions or exact half-dong rounding if separate names and assertions explain them better. Parameterization is a way to reduce duplication, not a reason to lump distinct behaviors into one hard-to-understand test.

## 14. Refactor Without Changing Behavior

When all tests are green, review the design:

- Do method names clearly express calculating discounts, tax, and total?
- Are rates and thresholds defined as named constants?
- Is the priority logic directly readable from the `if / else if` structure?
- Do monetary calculations use `BigDecimal` and the defined rounding mode?
- Do tests have independent expected values and verify only behavior belonging to the contract?
- Can test datasets be separated into threshold, priority, rounding, and validation groups?

`calculate` can be renamed to `quote` or a clearer input type can be introduced if it fits the project API. However, there is no need to add a factory, strategy, or promotion framework for an exercise with only two promotion types. Refactoring must make code easier to understand while tests remain green; if you want to change a rule, write a new test first.

## 15. Reading Test Failures and Handling Discrepancies

| Failure Symptom | Possible Cause | How to Investigate |
|---|---|---|
| Coupon not applied at 500,000 | Used `>` instead of `>=` | Check the threshold condition and test right at the boundary |
| Member discount stacked with coupon | Used two independent `if` statements | Check priority branches and test both conditions being true |
| Discount exceeds 80,000 | Missing `Math.min` or cap applied at the wrong time | Check the large subtotal test and percentage calculation |
| 25,000.5 rounded to 25,000 | Used truncation or wrong rounding mode | Use `BigDecimal` with `HALF_UP` |
| Tax 8,000.56 returns 8,000 | Truncated fractional part instead of rounding | Check the 100,007 VND test |
| Total wrong even though discount is right | Calculated tax on raw subtotal instead of taxable amount | Separate assertions for taxable and tax |
| Value 0 rejected | Used `<= 0` condition | Check the closed input domain contract |
| Value 1 billion rejected | Used `>= MAX` condition | Check that the upper endpoint is inclusive |

When a test fails, do not change expected to match actual without verifying the contract again. Reading each component of `PriceBreakdown` helps pinpoint whether the bug is in discount, taxable amount, tax, or total.

## 16. Extension Exercises

Complete the following requirements using separate Red–Green–Refactor cycles. Before writing code, record expected results from the given rules:

1. Add a new coupon type with a 15% rate that still uses the same maximum discount cap. Clarify whether the new coupon has higher priority than the current coupon or is selected by a specific code.
2. Add a fixed shipping fee after discount and before tax. Clarify whether the shipping fee is taxable before writing tests.
3. Add a tax-exemption policy for a group of orders. Specify which group is exempt and how it is represented in the result.
4. Replace the `member` and `couponValid` booleans with an input record that has clear field names. Preserve all current behavior.
5. Try a mutation test by changing `>=` to `>` at the coupon threshold. Confirm which test detects the change.

Do not add the rules above to the main implementation until corresponding tests and expected results exist. Each new requirement should have a clear scope and business decision.

## 17. Practice Completion Checklist

- [ ] Clearly documented the input domain and independent expected results.
- [ ] Tested values just below, right at, and just above the coupon threshold.
- [ ] Confirmed an eligible coupon takes priority over the member discount.
- [ ] Confirmed the two promotions do not stack.
- [ ] Verified the maximum discount cap.
- [ ] Verified `HALF_UP` rounding for discount and tax.
- [ ] Verified tax is calculated on the discounted amount.
- [ ] Verified both endpoints of the input domain and out-of-range values.
- [ ] Tests are clearly organized, independent, and runnable with JUnit 5.
- [ ] Refactored after tests were green and reran all tests.

## 18. Conclusion

The price calculator is a practical example showing how TDD can control rules that appear small yet are error-prone at boundaries, priority order, and rounding. By starting with tests that have independent expected values, verifying each condition, and only then adding implementation, a team can catch off-by-one threshold bugs, promotion stacking, or monetary inaccuracies early. JUnit 5 helps express datasets clearly; `BigDecimal` and `RoundingMode` ensure monetary calculations follow the confirmed rules. Repeating Red–Green–Refactor for each behavior produces a price calculator that is easy to understand, verify, and safely change.
