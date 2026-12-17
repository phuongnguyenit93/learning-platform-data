# Copying the Implementation Algorithm into the Expected Value Calculation

A test is only valuable when it can detect when the program produces a wrong result. If the calculation of the expected result copies the very algorithm under test, both can share the exact same bug and the test still passes. This is a form of **common-mode error**: both the implementation and the verification rely on the same faulty assumption or calculation.

In Test-Driven Development (TDD), the expected value needs to come from the contract, business rules, confirmed examples, or an independent reference source. For small examples, calculate the concrete result by hand and write it as a readable constant. For complex algorithms, use standard datasets, an independent reference model, or well-founded properties/metamorphic relations. Do not call the method under test to produce the expected value, and do not copy production code's loops, conditions, or formulas verbatim into a test helper.

## 1. Why Must the Expected Value Be Independent?

A test typically has three parts:

1. **Arrange:** Prepare inputs and initial state.
2. **Act:** Invoke the behavior under test.
3. **Assert:** Compare the actual result against expected, or check a property of the result.

Expected is the test's oracle: it defines which result is considered correct. If the oracle is generated using the same algorithm as the production code, the test no longer has an independent source of truth.

For example, suppose the requirement states that a shopping cart's subtotal is the sum of `unit price × quantity` across all lines. If the test computes expected using a loop copied from `CartTotalCalculator`, a bug such as skipping the last line or using the wrong quantity field can appear in both places. The test then confirms that two pieces of code match each other rather than confirming the business contract.

An independent expected value should answer the question: **According to the confirmed requirements, for this concrete data, what must the result be?** It should not answer: "What will the current code compute if I run the same calculation again?"

## 2. Error-Prone Ways of Creating Expected Values

### 2.1. Calling the Very Method Under Test

This is the clearest case:

```java
long expected = calculator.subtotal(lines);
long actual = calculator.subtotal(lines);

assertEquals(expected, actual);
```

Both values come from the same call and the same algorithm. The assertion will almost always pass, even when `subtotal` returns the wrong result.

### 2.2. Copying the Algorithm into a Test Helper

Suppose the production code calculates the sum by iterating over each line:

```java
long subtotal(List<CartLine> lines) {
    long total = 0L;
    for (CartLine line : lines) {
        total += line.unitPriceCents() * line.quantity();
    }
    return total;
}
```

A test helper repeating the same loop does not create an independent oracle:

```java
private long expectedSubtotal(List<CartLine> lines) {
    long total = 0L;
    for (CartLine line : lines) {
        total += line.unitPriceCents() * line.quantity();
    }
    return total;
}
```

If both forget to handle overflow, skip a certain line type, or misunderstand the currency unit, the test can still pass. Renaming variables or moving the formula into another helper does not make the algorithm independent.

### 2.3. Using a Different Implementation with the Same Wrong Assumption

Writing two syntactically different pieces of code does not automatically give two independent oracles. For example, production uses `stream().mapToLong(...).sum()` while the test uses a `for` loop, yet both assume quantities are always positive and neither checks arithmetic bounds. Both versions can miss the exact same requirement.

Ensure independence at the level of **expectation source and assumptions**, not just code syntax. Expected values must be derived from requirements or confirmed reference data.

### 2.4. Generating a Snapshot from Actual Output and Accepting It Immediately

Golden master or snapshot tests can record current output to detect future changes. However, if a snapshot is generated automatically from a buggy implementation and accepted without review, the test freezes that bug in place. A snapshot is only a reliable oracle when the baseline has been inspected and verified against the contract.

## 3. Example: Testing a Shopping Cart Total

Suppose a simple contract specifies:

- The subtotal equals the sum of `unit price in cents × quantity` for all lines.
- Example inputs only use non-negative unit prices and quantities that do not overflow `long`.
- An empty cart has a total of 0.

Line item model:

```java
public record CartLine(long unitPriceCents, int quantity) {}
```

Implementation under test:

```java
import java.util.List;

public final class CartTotalCalculator {
    public long subtotal(List<CartLine> lines) {
        long total = 0L;
        for (CartLine line : lines) {
            total += line.unitPriceCents() * line.quantity();
        }
        return total;
    }
}
```

The test should not write a helper repeating the loop above. With a small fixture, expected can be computed directly from each line:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CartTotalCalculatorTest {
    private final CartTotalCalculator calculator = new CartTotalCalculator();

    @Test
    void sumsThePriceOfEachLine() {
        var lines = List.of(
            new CartLine(1_250L, 2),
            new CartLine(3_000L, 1)
        );

        long actual = calculator.subtotal(lines);

        // 1,250 × 2 + 3,000 × 1 = 5,500 cents.
        assertEquals(5_500L, actual);
    }

    @Test
    void returnsZeroForAnEmptyCart() {
        assertEquals(0L, calculator.subtotal(List.of()));
    }
}
```

The expected `5_500` is computed from the fixture and the stated rule: `1_250 × 2 = 2_500`, plus `3_000 × 1` equals `5_500`. This is a small, transparent oracle that does not depend on how production traverses the list.

If production accidentally adds only `unitPriceCents()` and forgets to multiply by `quantity()`, the test will fail. If production skips a line, expected remains unchanged because it was recorded independently.

These examples assume a defined input domain. If negative quantities, negative unit prices, or overflow are meaningful in the system, separate requirements and tests must be added; assumptions in illustrative examples should not be implicitly treated as a universal contract for every application.

## 4. Example: Testing a Discount Threshold with Explicit Expected Values

Suppose the confirmed rules are:

- Totals from 10,000 cents and above receive a 10% discount.
- Below the threshold receives no discount.
- The discount result is rounded down to whole cents via integer division.
- Negative totals are invalid.

A good way to test is using independent examples on both sides of and directly at the threshold:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void givesNoDiscountBelowThreshold() {
        assertEquals(0L, policy.discountFor(9_999L));
    }

    @Test
    void appliesTenPercentAtThreshold() {
        assertEquals(1_000L, policy.discountFor(10_000L));
    }

    @Test
    void roundsDownToWholeCentAboveThreshold() {
        assertEquals(1_000L, policy.discountFor(10_009L));
    }

    @Test
    void rejectsNegativeTotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.discountFor(-1L)
        );
    }
}
```

The expected values are derived directly from the rules: 9,999 is below the threshold so discount is 0; 10,000 × 10% equals 1,000; 10,009 × 10% equals 1,000.9 cents and rounds down to 1,000 cents. If the actual rounding policy is half-up or half-even, expected values and examples must change to match that specification.

Do not write `assertEquals(policy.discountFor(total), policy.discountFor(total))` or call a helper using the same formula to calculate expected. Tests need to be able to catch changing `>=` to `>`, removing the threshold rule, or altering rounding behavior.

## 5. Where Should Expected Values Come From?

The appropriate source of expected values depends on the type of behavior:

| Source | How to Use | What to Control |
|---|---|---|
| Confirmed business rules | Calculate results for small fixtures by hand | Explicitly state units, thresholds, rounding, and edge cases. |
| Reference examples provided by domain experts | Use approved input/output pairs | Record the source, version, and context of the example. |
| Standards or protocol specifications | Use published test vectors | Ensure the exact standard version and profile apply. |
| Golden data | Compare output against reviewed fixtures | Never auto-accept unverified snapshots. |
| Independent reference model | Cross-check the main algorithm against another implementation | The reference model must be independent in logic and assumptions. |
| Metamorphic properties/relations | Verify relationships across multiple inputs/outputs | Need at least some absolute examples to anchor results. |
| Domain invariants | Verify conditions that must always hold | Invariants do not replace confirming specific results. |

For small examples, literal expected values are usually best because they are easy to read and review. For large algorithms, standard vector sets, reference data, or multiple complementary verification methods may be required.

## 6. When to Use Data Tables and Parameterized Tests?

A table of examples can clarify boundary cases without copying the algorithm. JUnit Jupiter supports `@ParameterizedTest` and `@CsvSource`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "9999, 0",
        "10000, 1000",
        "10009, 1000",
        "20000, 2000"
    })
    void calculatesDiscountFromSpecifiedExamples(long total, long expected) {
        assertEquals(expected, policy.discountFor(total));
    }
}
```

The input/expected pairs are explicitly stated according to requirements. This is a test data table, not a second algorithm. When adding a row, be able to explain why the expected value is right.

Parameterized tests are especially helpful for:

- Values just below, directly at, and just above a threshold.
- Empty, minimum, maximum, and invalid values.
- Multiple supported formats following the same rule.
- A set of standard test vectors for a protocol or algorithm.

Do not add rows just to inflate test counts. Each row should represent a specific condition or risk.

## 7. How Do Complex Algorithms Need Independent Oracles?

For simple algorithms, computing expected by hand is appropriate. For complex algorithms such as multi-bracket tax calculations, monetary allocation, schedule optimization, encryption, compression, or geometry processing, computing every result by hand can be labor-intensive and error-prone. One or more of the following approaches can be used.

### 7.1. Use Verified Test Vectors

A test vector consists of an input and a reference result verified from a standard, official documentation, domain expert, or trusted reference system.

For example, if implementing a parser according to a standard, take valid and invalid vectors from the test suite of the exact standard version. Do not generate expected values by running the parser under development and saving its output as the standard.

### 7.2. Use a Truly Different Reference Model

In some cases, the main implementation can be compared against an independent reference model:

- Production uses an optimized algorithm; the reference uses a simpler, easier-to-verify approach.
- Production uses a library or database; the reference uses a confirmed mathematical model.
- Two implementations are built independently from the same specification, then cross-checked over broad data.

The two implementations must be independent in representation and handling of important cases. If both were written from the same buggy sample code or share the same misinterpretation of the specification, agreeing with each other does not prove correctness.

### 7.3. Use Reviewed Golden Masters

A golden master stores reference outputs for a representative set of inputs. When output changes, the test displays the diff so a reviewer can decide whether the change is correct.

Proper workflow:

1. Select representative inputs and identify a trustworthy source for expected results.
2. Generate the baseline and review its contents before accepting.
3. Store fixtures in a readable or easily diffable format.
4. When output changes, review the diff against requirements.
5. Only update the golden master when the change is confirmed to be intentional.

Never have an automatic "accept all snapshots" button or process without inspecting differences. Large snapshots should also be broken down or have unstable fields such as timestamps, randomly generated IDs, and unspecified ordering normalized.

### 7.4. Use Metamorphic Testing

Metamorphic testing checks relationships between outputs of multiple inputs when absolute expected values are hard to know for each individual input. For example, if line item order does not matter, permuting the list must not change the subtotal:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CartTotalMetamorphicTest {
    @Test
    void subtotalDoesNotDependOnLineOrder() {
        var firstOrder = List.of(
            new CartLine(1_250L, 2),
            new CartLine(3_000L, 1)
        );
        var reordered = List.of(
            new CartLine(3_000L, 1),
            new CartLine(1_250L, 2)
        );

        var calculator = new CartTotalCalculator();

        assertEquals(
            calculator.subtotal(firstOrder),
            calculator.subtotal(reordered)
        );
    }
}
```

This test confirms invariance under ordering, not that the absolute total is correct. If the calculator skips the last line in both calls, the two results can still be equal. Therefore, combine metamorphic tests with independent test vectors such as the `5_500L` expected value in the previous section.

Other relations that may be useful if confirmed by business requirements:

- Adding a zero-value line does not change the total.
- Splitting a line of quantity `n` into two lines of the same unit price summing to `n` does not change the total.
- Increasing the quantity of a positive-price line does not decrease the total.
- Encoding then decoding a valid value must restore the original data, if the protocol specifies that round-trip property.

Do not apply a relation merely because it sounds plausible. For instance, splitting a line might change per-line discounts; ordering might matter for priority lists. Each relation must be grounded in the actual contract.

### 7.5. Use Property-Based Testing

Property-based testing generates many inputs and verifies general properties. It can find cases manual examples have not covered. However, the properties must be independent of the implementation.

For example, the property "total is non-negative when all unit prices and quantities are non-negative" is only helpful if the input domain is well-defined and overflow-free. A weak property like "result equals calling the method again" catches almost no algorithmic bugs.

When a random input causes a test failure, save the seed and concrete input to reproduce it; then add an explicit regression test for that failing case. Property-based testing complements standard examples; it does not replace independent expected values.

## 8. Distinguishing Independent Expected Values from Repeating Rules

Some tests need to express the same rule that production performs. That is not wrong. The issue lies in how expected is calculated.

For example, if the contract says "10% off when total reaches the threshold", the test needs to check the 10% rule. Instead of writing an expected function using the same condition and division, pick representative values and record independently calculated outcomes.

| Purpose | Suitable Approach | Error-Prone Approach |
|---|---|---|
| Testing totals | Small fixture and literal expected computed from each line | Test helper repeating the production loop. |
| Testing thresholds | Input/expected table on both sides and at the threshold | Calling the policy again to compute expected. |
| Testing sorting | Explicit expected list for a small dataset | Calling the same comparator/sort logic to generate expected. |
| Testing serialization | Reviewed reference JSON/bytes or independent structural assertions | Re-serializing actual with the same mapper to build expected. |
| Testing complex algorithms | Standard test vectors, independent reference, and properties | Copying the algorithm verbatim into a test helper. |
| Testing snapshots | Verified golden master and diff review | Auto-updating snapshots whenever tests turn red. |

## 9. Special Risks When Using Test Helpers

Helpers reduce duplication, but they should not hide the source of expected values.

- Fixture-building helpers can share static data, causing test order dependencies.
- Builders can apply default values inappropriate for the scenario under test.
- Expected normalization functions can use the same production code or the same wrong configuration.
- Factories can inadvertently call real services or generate random timestamps/IDs.
- An expected value computed from transformed actual data can hide conversion bugs.

Name helpers to reflect the data source and rule, such as `anOrderWithTwoKnownLines()` or `expectedTotalFromApprovedExample()`. For important expected values, keep the calculation or literal close to the assertion so reviewers can verify it easily.

There is no need to avoid all helpers. Helpers that build standard data or construct objects are often very useful. Simply make sure helpers do not duplicate the algorithm under test and do not obscure expected values.

## 10. How Do You Know Tests Are Sensitive Enough to Catch Bugs?

A green test does not by itself prove it can detect every related bug. Check whether the test fails if the implementation is altered wrongly.

Some intentional mutations to evaluate sensitivity:

- Skipping the first or last line item.
- Using unit price instead of `unit price × quantity`.
- Changing `>=` to `>` at the threshold.
- Rounding up instead of rounding down.
- Using the wrong unit such as VND instead of cents.
- Changing priority order when the contract requires a specific order.
- Omitting a required field during serialization.

If the test stays green after an obvious change that violates the contract, the test suite may lack an example or the expected value may not be independent enough. Mutation testing tools can automatically generate code variants to evaluate a test suite's detection capability. A mutation score is a helpful signal, though not full proof of correctness: mutants may not correspond to real bugs, and tests can still miss undocumented requirements.

## 11. Process for Building Reliable Expected Values in TDD

1. **Read the contract:** Identify rules, units, bounds, rounding rules, and error conditions.
2. **Pick small examples:** Use data that reviewers can compute or verify from a reference source.
3. **Write expected before running the implementation:** Do not take actual as expected.
4. **Write a Red test:** Run and confirm it fails because the behavior is not yet met.
5. **Implement Green:** Write just enough code and re-run the test.
6. **Add boundary examples:** Pick values below, at, above thresholds, and invalid cases.
7. **Refactor:** Keep expected independent; do not move the production algorithm into a test helper.
8. **Add other verification:** Use test vectors, reference models, metamorphic/property-based tests, or mutation testing where appropriate.
9. **Review expected changes:** Every update to golden data or expected values needs a business reason and an inspectable diff.

## 12. Practices to Avoid

| Practice | Why It Is Dangerous | Alternative |
|---|---|---|
| Calling the method under test to compute expected | Actual and expected always share the same logic | Use independent reference values. |
| Copying the entire algorithm into a helper | Both copies can share the same bug | Use hand-calculated examples or a truly different reference. |
| Taking actual as snapshot and accepting immediately | May freeze bugs | Review baseline against requirements before accepting. |
| Checking only relationships between two calls | The same bug can appear in both outputs | Combine with test vectors having absolute expected values. |
| Using overly weak properties | Tests run lots of data while catching few bugs | Build properties from confirmed invariants. |
| Creating expected using the same serializer/parser | Mapping bugs can validate themselves | Use standard vectors or an independent parser/format. |
| Editing expected to make tests green without checking requirements | Tests become a record of the bug | Confirm contract changes before updating expected. |

## 13. Expected Value Review Checklist

- [ ] Expected is derived from requirements or an identifiable reference source.
- [ ] Expected does not call back into the method under test.
- [ ] Test helpers do not copy the same loop, condition, or formula from production.
- [ ] Units, precision, and rounding rules are explicitly stated.
- [ ] Examples exist at important boundary values.
- [ ] Reference data is not auto-accepted from unreviewed actual output.
- [ ] Metamorphic/property-based tests check well-founded relations and have test vectors anchoring results.
- [ ] Tests can fail when an incorrect variant of the algorithm is introduced.
- [ ] Expected changes are reviewed and have a business justification.
- [ ] Fixture-building helpers do not introduce shared state or uncontrolled randomness.

## 14. Hands-On Exercise

A `ShippingFeeCalculator` computes shipping fees according to the contract:

- Orders under 500,000 VND incur a 30,000 VND fee.
- Orders from 500,000 VND and above are free of charge.
- Negative totals are invalid.

Carry out the following:

1. Write a test for a 499,999 VND order and record expected as 30,000 VND from the requirement.
2. Write a test for exactly 500,000 VND and record expected as 0 VND.
3. Write a test for 500,001 VND and confirm expected remains 0 VND.
4. Create an expected helper that intentionally copies the production condition, then explain why that helper does not increase oracle independence.
5. Try changing production from `>= 500_000` to `> 500_000`; confirm the threshold test catches the bug.
6. Write a metamorphic test if a valid relation exists, such as reordering line items does not change the order subtotal before applying the fee.
7. Propose an independent test vector source or golden master review approach if the fee formula has multiple tiers and many exceptions.

The result must explain where each expected value comes from, which assumptions are being tested, and which test can catch the bug if the algorithm is modified incorrectly.

## Conclusion

Expected values should not be a mirror of how production calculates results. If both use the same algorithm or the same wrong assumptions, tests can pass even when behavior is wrong. Derive expected values from confirmed contracts, small examples that can be calculated independently, standard test vectors, or a truly independent reference model. For complex algorithms, combine reviewed golden masters, metamorphic/property-based tests, and mutation testing, while keeping some absolute expected values to anchor results. In TDD, an independent oracle keeps Red meaningful, ensures Green reflects real requirements, and keeps Refactor protected by fault-detecting tests.
