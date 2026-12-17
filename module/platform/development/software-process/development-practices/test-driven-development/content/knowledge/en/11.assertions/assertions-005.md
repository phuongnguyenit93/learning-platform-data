# Comparing Floating-Point Numbers, Money, and Domain Rounding Rules

In Test-Driven Development (TDD), assertions must reflect how the problem domain defines a value as correct. For measurements or floating-point calculation results, two values can differ by a tiny amount due to how computers represent numbers. For money, that small difference can alter the amount charged, taxes, discounts, or balances. Therefore, you should not use the same comparison approach for every kind of number.

Distinguish two groups:

- **Approximate numbers:** scientific results, measurements, coordinates, or calculations using `float`/`double` usually need comparison within an allowable tolerance.
- **Monetary values:** require clearly defined decimal rules, currency units, precision, and rounding points. In Java, `BigDecimal` or integers representing the smallest currency unit are usually more appropriate than `float` and `double`.

A reliable test must clarify the domain under test, units, acceptable precision, and rounding policy. If these rules are not yet defined, clarify requirements before choosing an assertion.

## 1. Why Does Floating-Point Comparison Need a Tolerance?

The `float` and `double` types typically use binary floating-point representation per the IEEE 754 standard. Many finite decimal fractions such as `0.1` do not have a finite binary representation, so the computer stores the closest representable value.

Example:

```java
double total = 0.1 + 0.2;
System.out.println(total); // often prints 0.30000000000000004
```

Mathematically or from a business standpoint, the expected result might be `0.3`. Yet an exact equality comparison between two `double` values can fail due to representation error and accumulation across operations.

In JUnit 5, use the overload with `delta` to specify the maximum allowable absolute error:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MeasurementTest {

    @Test
    void addsDecimalMeasurementsWithinTolerance() {
        double total = 0.1 + 0.2;

        assertEquals(0.3, total, 1e-12);
    }
}
```

The assertion succeeds when the difference between the actual and expected values does not exceed `1e-12`. The delta must come from the precision accepted by the problem domain, not an arbitrary number picked merely to make the test pass.

### Choosing Delta Based on Units and Scale

Delta is an absolute tolerance, so the same delta may fit small measurements yet be too tight or too loose for a large quantity. For instance, an error of `0.001` meters equals one millimeter; it means something very different from an error of `0.001` degrees or `0.001` seconds.

When choosing delta, determine:

- The unit of the value: meters, seconds, degrees, ratio, or another unit.
- The precision of data sources and measurement instruments.
- The maximum error a business decision can tolerate.
- Whether errors accumulate across multiple calculations.
- Whether values near 0 require special handling.

Do not set delta so large that it hides real defects. If an error is large enough to alter a decision—for example, a position falls outside an allowed zone or a calculation crosses a threshold—the test must catch that deviation.

### Absolute Tolerance and Relative Tolerance

Absolute tolerance works when tolerance is defined in a fixed unit. For quantities whose magnitude varies widely, relative tolerance may be needed: the ratio of error to the magnitude of the value.

A combined check is:

\[
|actual - expected| \leq \max(absTolerance, relTolerance \times |expected|)
\]

Example test helper:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

static void assertClose(
        double expected,
        double actual,
        double absoluteTolerance,
        double relativeTolerance) {
    double difference = Math.abs(actual - expected);
    double allowed = Math.max(
        absoluteTolerance,
        relativeTolerance * Math.abs(expected)
    );

    assertTrue(
        Double.isFinite(actual) && difference <= allowed,
        () -> "expected " + expected + " but was " + actual
            + "; allowed difference: " + allowed
    );
}
```

The absolute tolerance term in the formula handles cases where the expected value is zero or near zero. If a calculation can return `NaN` or infinity, the test should explicitly define whether those values are valid; the helper above actively rejects non-finite results.

Do not create a custom tolerance helper for every test. Use relative tolerance only when domain characteristics require it; for a quantity with a clear absolute bound, JUnit's simple delta is usually easier to read.

## 2. Using AssertJ for Floating-Point Numbers

AssertJ provides a fluent API to express that a value is close to an expected number within an error margin:

```java
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

class DistanceCalculatorTest {

    @Test
    void calculatesDistanceWithinMeasurementTolerance() {
        double actual = 0.1 + 0.2;

        assertThat(actual).isCloseTo(0.3, within(1e-12));
    }
}
```

`within(...)` creates an absolute offset. The assertion reads close to the intent: the actual value must be close to `0.3` within the chosen tolerance. If the project uses plain JUnit, the `assertEquals(expected, actual, delta)` overload is sufficient for most cases.

Do not use `isEqualTo` or `assertEquals` without a delta for computed `double` results unless the domain requires bit-for-bit identical representation. Conversely, if testing a `double` copied verbatim or a special rule requiring exact representation, state why exact comparison is used.

## 3. Do Not Use Binary Floating-Point Numbers to Store Money

Money is a decimal value governed by business rules. Using `double` can introduce errors even in basic addition:

```java
double price = 0.1;
double quantity = 3;
double total = price * quantity;
```

The result may be close to `0.3`, yet when many line items, taxes, discounts, and currency conversions are computed in sequence, errors can accumulate. Never solve this by widening delta in monetary tests; that masks a data-modeling issue.

In Java, `BigDecimal` represents decimal numbers with arbitrary precision and fits many monetary calculations:

```java
import java.math.BigDecimal;

BigDecimal unitPrice = new BigDecimal("0.10");
BigDecimal quantity = new BigDecimal("3");
BigDecimal total = unitPrice.multiply(quantity);

// total has decimal value 0.30
```

Constructing `BigDecimal` from a decimal string preserves the exact written value. You can also use `BigDecimal.valueOf(0.1)` when an input is already a `double` and needs converting to its canonical decimal representation. Avoid `new BigDecimal(0.1)`, because that constructor translates the exact binary approximation inside the `double`, producing many unwanted digits.

```java
new BigDecimal("0.1");       // decimal value 0.1
BigDecimal.valueOf(0.1);     // sensible decimal representation of the double
new BigDecimal(0.1);         // carries the binary error of the double
```

If the system only needs whole amounts in the smallest unit of a single currency, an integer type like `long` can store cents or the corresponding unit. That is simple and exact for addition and subtraction, though you must know the currency's decimal places and guard against overflow. For percentage calculations or keeping fractional parts before rounding, `BigDecimal` is usually more convenient.

## 4. Understanding the Difference Between `BigDecimal.equals` and `compareTo`

`BigDecimal` stores both value and scale (the number of digits after the decimal point). Therefore:

```java
new BigDecimal("10.0").equals(new BigDecimal("10.00")); // false
new BigDecimal("10.0").compareTo(new BigDecimal("10.00")); // 0
```

The two values have the same numerical value but different scales. `equals` compares both value and scale; `compareTo` compares numerical ordering.

In JUnit, if the contract cares only about monetary value without requiring a specific scale, you can write:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

assertEquals(
    0,
    new BigDecimal("10.00").compareTo(actualAmount)
);
```

With AssertJ, you can use:

```java
import static org.assertj.core.api.Assertions.assertThat;

assertThat(actualAmount).isEqualByComparingTo("10.00");
```

If scale is part of the contract—for instance, an API must return exactly two decimal places for formatting or export—check both scale and value as required. In that case, comparing with `equals` or checking `scale()` is intentional.

Do not automatically normalize every `BigDecimal` to two decimal places. Some intermediate calculations need to retain extra precision until the specified rounding point.

## 5. Clarifying Currency Units and Decimal Digits

Not every currency uses two digits after the decimal point. Currencies are commonly represented with 0, 2, or 3 decimal places. Therefore, do not assume every monetary amount has a scale of 2.

Java provides `java.util.Currency` to look up ISO currency codes and default minor-unit fraction digits:

```java
import java.util.Currency;

int digits = Currency.getInstance("JPY").getDefaultFractionDigits();
// typically 0

int usdDigits = Currency.getInstance("USD").getDefaultFractionDigits();
// typically 2
```

This information helps for display or defaults, yet it does not determine every enterprise rounding policy. A system may need higher internal precision, special tax rules, or cash-rounding policies. Separate:

- **Internal precision:** digits retained during intermediate calculations.
- **Accounting unit:** precision stored in the ledger or accounting system.
- **Display format:** digits shown to the user.
- **Settlement rule:** final amount sent to the payment gateway or collected in cash.

These may match in a simple system, but do not assume they are always identical.

A safe monetary model keeps both amount and currency code:

```java
import java.math.BigDecimal;
import java.util.Currency;

record Money(BigDecimal amount, Currency currency) {
    Money {
        if (amount == null || currency == null) {
            throw new IllegalArgumentException("amount and currency are required");
        }
    }
}
```

When adding or comparing two `Money` values, ensure they share the same currency. Never directly add 100 USD to 100 EUR just because both have scale 2. Currency conversion is a separate operation requiring a defined exchange rate, effective timestamp, rate source, and rounding policy.

## 6. Choosing `RoundingMode` According to Business Rules

When reducing decimal places, `BigDecimal.setScale(scale, roundingMode)` allows choosing an explicit rounding mode. Java provides these modes:

| Mode | Meaning | Example rounding `2.5` to integer |
|---|---|---:|
| `UP` | Rounds away from zero if discarding non-zero digits. | 3 |
| `DOWN` | Discards remainder, toward zero. | 2 |
| `CEILING` | Rounds toward positive infinity. | 3 |
| `FLOOR` | Rounds toward negative infinity. | 2 |
| `HALF_UP` | Nearest neighbor; midpoint rounds away from zero. | 3 |
| `HALF_DOWN` | Nearest neighbor; midpoint rounds toward zero. | 2 |
| `HALF_EVEN` | Nearest neighbor; midpoint chooses even last digit. | 2 |
| `UNNECESSARY` | Disallows rounding; throws if non-zero digits would be discarded. | `ArithmeticException` |

For negative numbers, `UP`, `DOWN`, `CEILING`, and `FLOOR` behave differently. For instance, rounding `-2.1` to an integer gives: `UP` yields `-3` (away from zero), `DOWN` yields `-2` (toward zero), `CEILING` yields `-2` (toward positive infinity), `FLOOR` yields `-3` (toward negative infinity). Do not infer these modes from positive examples alone.

Example rounding money to two decimal places:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("10.005");

BigDecimal halfUp = amount.setScale(2, RoundingMode.HALF_UP);
// 10.01

BigDecimal halfEven = amount.setScale(2, RoundingMode.HALF_EVEN);
// 10.00
```

With `HALF_EVEN`, the last retained digit in `10.00` is 0 (even), so the midpoint rounds toward it. `HALF_EVEN` is often called banker's rounding, yet it is not universally the right default for every domain. Taxes, retail, accounting, and contracts may mandate different modes.

Do not pick `HALF_UP` solely out of habit. Base the choice on legal regulations, contracts, accounting standards, or system business decisions. State the mode explicitly in code rather than relying on an overload that hides the policy.

## 7. Determining When to Round

The rounding mode alone does not determine the result. You must know **where rounding occurs** in the calculation chain. Rounding each line item then summing can produce a different result from summing exactly first then rounding the total.

For example, three line items each with a taxable amount of `0.05`, a tax rate of 10%, and a policy requiring per-line rounding to two digits with `HALF_UP`:

```java
BigDecimal rate = new BigDecimal("0.10");
BigDecimal lineAmount = new BigDecimal("0.05");

BigDecimal taxPerLine = lineAmount.multiply(rate)
    .setScale(2, RoundingMode.HALF_UP); // 0.01

BigDecimal lineRoundedTotal = taxPerLine
    .multiply(new BigDecimal("3"));    // 0.03

BigDecimal invoiceRoundedTotal = lineAmount
    .multiply(new BigDecimal("3"))
    .multiply(rate)
    .setScale(2, RoundingMode.HALF_UP); // 0.02
```

The two approaches yield different answers: `0.03` when rounding per line and `0.02` when rounding the invoice total. There is no universal answer for every system. Regulations may require rounding per tax line, by tax-rate group, or on the invoice total.

Clarify each step:

1. At what precision is the base amount calculated?
2. Are percentages, taxes, or discounts computed per line or on the total?
3. Do you round each line or keep internal precision until the end?
4. Do you sum rounded lines or round the exact sum?
5. Must rounding residuals be allocated to a specific line?

For invoices, taxes, and payments, this policy must be confirmed by the business. Tests should clearly illustrate examples where rounding order makes a difference to prevent accidental regressions.

## 8. Distinguishing Calculation Rounding from Display Rounding

An application may retain an internal value of `12.34567` while displaying `12.35`. Formatting for presentation does not necessarily mean the underlying value was rounded and persisted.

Formatting example:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal internalAmount = new BigDecimal("12.34567");
BigDecimal displayAmount = internalAmount.setScale(2, RoundingMode.HALF_UP);
```

If formatting only for display, you can use `NumberFormat` or `DecimalFormat` with the appropriate locale and currency. Never alter stored monetary amounts solely to satisfy UI formatting. Conversely, when preparing an amount to send to a payment gateway, apply the published settlement policy, not merely string prettification.

Tests should distinguish two contracts: the stored or computed value and the display string. Checking only the formatted string can miss errors in the real value; checking only the value can miss locale or display-separator bugs.

## 9. Writing Tests for Rounding Rules

Rounding tests should focus on midpoints, values just below and above the midpoint, negative numbers when applicable, and cases requiring no rounding.

Example with a `HALF_UP` policy to two decimal places:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.math.BigDecimal;
import java.math.RoundingMode;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MoneyRoundingTest {

    @ParameterizedTest
    @CsvSource({
        "10.004, 10.00",
        "10.005, 10.01",
        "10.006, 10.01",
        "-10.005, -10.01",
        "12.34, 12.34"
    })
    void roundsAmountUsingHalfUp(String input, String expected) {
        BigDecimal actual = new BigDecimal(input)
            .setScale(2, RoundingMode.HALF_UP);

        assertEquals(new BigDecimal(expected), actual);
    }
}
```

In this example, scale is also part of the expectation: the result must have exactly two decimal places. Hence `assertEquals(BigDecimal, BigDecimal)` is appropriate. If the contract cares only about numerical value, use `compareTo` or AssertJ's `isEqualByComparingTo`.

Test `HALF_EVEN` separately to demonstrate midpoint behavior:

```java
@Test
void roundsMidpointToEvenDigit() {
    BigDecimal actual = new BigDecimal("10.005")
        .setScale(2, RoundingMode.HALF_EVEN);

    assertEquals(new BigDecimal("10.00"), actual);
}
```

Do not test only an ordinary value like `10.123`. Policy bugs typically surface at midpoints or when negative numbers are handled differently from expectations.

## 10. Testing Division and Intermediate Precision

`BigDecimal` division can produce repeating non-terminating decimals. For example, `1 / 3` has no finite decimal representation. Calling `divide` without specifying a scale or `MathContext` in that case throws `ArithmeticException`.

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

BigDecimal ratio = one.divide(three, 8, RoundingMode.HALF_UP);
```

Here, the result retains eight decimal digits using the chosen rounding mode. If division is an intermediate step in a monetary calculation chain, do not automatically round down to two digits in the first step if policy requires rounding only when producing the final monetary amount.

`MathContext` can limit significant digits rather than digits after the decimal point. These two concepts differ:

- `scale` specifies the number of digits to the right of the decimal point.
- `precision` in `MathContext` specifies the total number of significant digits.

Choose the control mechanism based on the calculation and contract. For monetary amounts requiring fixed scale, `setScale` is usually clear. For ratios or scientific calculations needing significant figures, `MathContext` may be more appropriate.

## 11. Being Careful with Percentages and Allocation

Percentages should be represented clearly. You can use `BigDecimal("0.075")` for 7.5%, instead of a binary float or an integer with an unclear unit. Variable names should clarify whether a value is a rate or a percentage:

```java
BigDecimal taxRate = new BigDecimal("0.075"); // 7.5%
BigDecimal tax = taxableAmount.multiply(taxRate);
```

Do not use `7.5` in one place and `0.075` in another without a convention. A `Percentage` type or named factory method can help if the system frequently confuses 7.5 and 0.075.

When allocating a shared discount or fee across multiple lines, the sum of rounded shares can differ by a small unit from the original total. The system needs a remainder allocation rule, such as assigning the remainder to the last line or by largest weight. Do not let this discrepancy disappear randomly depending on collection order.

Tests should verify both invariants:

- The sum of allocated parts equals the exact total to be allocated.
- Each part obeys the rounding rule and does not produce negative or out-of-bounds values if forbidden by the contract.

## 12. Checking Money with AssertJ

AssertJ supports comparing `BigDecimal` by numeric value:

```java
import java.math.BigDecimal;

import static org.assertj.core.api.Assertions.assertThat;

BigDecimal actual = new BigDecimal("125.0");

assertThat(actual).isEqualByComparingTo("125.00");
```

If scale needs checking, assert it explicitly:

```java
assertThat(actual.scale()).isEqualTo(1);
```

For money, do not use `isCloseTo` with an offset as a substitute for a rounding policy. Tolerances fit approximate quantities; monetary amounts must follow agreed-upon units and rounding rules. For example, a one-cent discrepancy can be a business defect even though it is numerically tiny.

## 13. Extracting Rounding Policy into a Domain Rule

If multiple features use the same policy, put it in one named place with dedicated tests rather than scattering `setScale` calls with varying parameters.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

final class InvoiceRoundingPolicy {
    private static final int MONEY_SCALE = 2;
    private static final RoundingMode MODE = RoundingMode.HALF_UP;

    BigDecimal roundLineTax(BigDecimal tax) {
        return tax.setScale(MONEY_SCALE, MODE);
    }
}
```

The name `roundLineTax` shows this is the rule for per-line tax. If invoice-total tax has a different policy, represent it separately or pass an explicit policy. Avoid a generic `round(value)` function that hides scale, mode, and when it applies from readers.

You do not need a generalized rounding framework if the application only has one simple policy. A small domain-named class or a clear domain method is usually enough.

## 14. Common Mistakes in Numeric Assertions

- **Comparing `double` with exact equality:** tests can fail due to binary representation error. Use a delta or domain-appropriate tolerance.
- **Using a large delta to mask monetary errors:** small discrepancies can still be financial defects. Switch to `BigDecimal` or integer minor units.
- **Creating `BigDecimal` from `double` via constructor:** carries binary representation error. Use strings or `BigDecimal.valueOf` when appropriate.
- **Confusing `equals` with `compareTo`:** two numbers with the same value but different scales may not be equal under `equals`.
- **Assuming every currency has two decimal places:** fraction digits depend on currency and system rules.
- **Relying on an unclear default rounding mode:** specify `RoundingMode` explicitly.
- **Rounding too early:** per-line totals and invoice totals can diverge.
- **Testing only positive numbers:** refunds and negative adjustments can behave differently under rounding.
- **Mixing internal values with display strings:** formatting must not inadvertently mutate stored monetary values.
- **Ignoring currency units:** never add or compare values belonging to different currencies.

## 15. Workflow for Designing Floating-Point and Monetary Tests

When writing tests for a numeric calculation, clarify in order:

1. **Identify the quantity kind:** approximate measurement, ratio, count, or money.
2. **Identify the unit:** meters, seconds, percent, VND, cents, or a specific currency code.
3. **Choose the data type:** `double` for many approximate calculations; `BigDecimal` or integer minor units for money.
4. **Determine precision:** absolute/relative delta, scale, precision, and smallest unit.
5. **Lock down rounding policy:** mode, decimal places, and rounding point.
6. **Write boundary tests:** values just below, exactly at, and just above midpoints or thresholds.
7. **Check negative values and special cases:** refunds, zero, very large values, `NaN`, or infinity if the data type allows them.
8. **Run tests and read results:** ensure assertions check the actual contract rather than merely making tests pass.

```mermaid
flowchart TD
    A[Choose quantity to test] --> B{Approximate domain or money?}
    B -->|Approximate| C[Determine unit and tolerance]
    C --> D[JUnit delta or AssertJ offset]
    B -->|Money| E[Choose BigDecimal or minor unit]
    E --> F[Determine scale, RoundingMode, and rounding point]
    F --> G[Test midpoints, boundaries, negatives, and sums]
    D --> H[Run tests and verify contract]
    G --> H
```

## 16. Pre-Completion Assertion Checklist

- [ ] Have you identified whether the quantity is approximate or monetary?
- [ ] Are measurement units or currency codes explicit?
- [ ] For `double`, is delta grounded in real domain tolerance?
- [ ] For money, are monetary calculations kept free of `float`/`double`?
- [ ] Are `BigDecimal` instances constructed from strings or appropriate decimal sources?
- [ ] Have you determined whether the contract needs `equals` or numeric comparison via `compareTo`?
- [ ] Are scale and currency digits based on the right policy?
- [ ] Is `RoundingMode` chosen explicitly and tested at midpoints?
- [ ] Have you clarified per-line rounding versus rounding on the total?
- [ ] Do tests cover negative values, zero, and meaningful boundary cases?
- [ ] Are internal values, accounting values, and display formatting kept distinct?

Good numeric assertions reflect the true nature of the quantity. Approximate measurements need justified tolerances; monetary values need decimal or integer minor-unit representations with explicit rounding policies. When tests cover scale, midpoints, negative values, and rounding points, the test suite protects domain rules and makes code changes safer across Red–Green–Refactor cycles.
