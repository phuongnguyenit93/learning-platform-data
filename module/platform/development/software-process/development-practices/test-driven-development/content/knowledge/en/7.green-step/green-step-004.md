# Using Triangulation Across Multiple Examples to Arrive at a General Rule

In the **Green Step** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, the goal of Green is to make a new test pass with the smallest amount of code possible. When there is only one example, the simplest solution sometimes matches only that specific data. Triangulation adds different cases to force the implementation to reflect the general rule instead of memorizing a concrete result.

In TDD, triangulation is an incremental way of evolving code: start from one example, add another example with a different result to expose the limits of the current solution, then generalize just enough to satisfy both. Continue adding examples at boundaries and related branches to test whether the inferred rule holds up.

## Why Is One Example Not Enough?

Suppose the confirmed business requirement is: orders with a value of 100,000 VND or more receive a 10% discount; orders below the threshold receive no discount. Monetary values are represented as integer VND, and this example does not consider other rounding rules yet.

We start with an example of an order for exactly 100,000 VND:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {
    @Test
    void givesTenPercentDiscountAtThreshold() {
        DiscountCalculator calculator = new DiscountCalculator();

        assertEquals(10_000, calculator.discountFor(100_000));
    }
}
~~~

To make the test compile and run, we create an initial implementation that returns 10,000:

~~~java
final class DiscountCalculator {
    int discountFor(int subtotal) {
        return 10_000;
    }
}
~~~

The test turns Green. However, this example does not prove that the method calculates 10% for every eligible order. It only proves that for an input of 100,000, the result is 10,000. A fixed implementation like the one above still passes the test.

This is the limitation of relying on a single example: multiple different rules can produce the same output for a single input. To distinguish them, we need additional data capable of making different interpretations produce different results.

## Triangulation: Adding Examples to Eliminate Overly Specific Implementations

### Second Example: Varying the Input, Varying the Output

Add a case for a 200,000 VND order. By the 10% rule, the discount must be 20,000 VND:

~~~java
@Test
void givesTenPercentDiscountForLargerSubtotal() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertEquals(20_000, calculator.discountFor(200_000));
}
~~~

The implementation returning a fixed 10,000 will fail. This result shows that the previous solution only matched the first example and does not yet reflect the relationship between the order value and the discount.

A more general change is to compute one-tenth of the order value:

~~~java
final class DiscountCalculator {
    int discountFor(int subtotal) {
        return subtotal / 10;
    }
}
~~~

Now both examples pass. The second example helped distinguish a fixed result from a proportional calculation rule. That is the meaning of triangulation: adding a purposeful data point to test and shape the rule.

### Third Example: Checking Below the Threshold

Both examples so far lie within the discounted region. They have not yet tested the threshold condition. Add a case for a 99,999 VND order, which must receive no discount:

~~~java
@Test
void givesNoDiscountBelowThreshold() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertEquals(0, calculator.discountFor(99_999));
}
~~~

Dividing `subtotal` by 10 will return 9,999, so the test fails. We need to add the threshold condition:

~~~java
final class DiscountCalculator {
    int discountFor(int subtotal) {
        if (subtotal < 100_000) {
            return 0;
        }

        return subtotal / 10;
    }
}
~~~

The three examples now check three different aspects:

- 100,000 VND: the exact value at the threshold receives a discount.
- 200,000 VND: the discount increases with the order value.
- 99,999 VND: the value immediately below the threshold receives no discount.

The solution has moved from a constant matching one example to a more general rule with a condition and calculation. This is the level of generalization supported by the examples and requirements.

## Choosing Examples That Can Distinguish Hypotheses

Simply adding more data does not automatically yield useful triangulation. A new example should check an unconfirmed aspect or distinguish among possible implementations.

For the discount rule, initial hypotheses might be:

| Calculation hypothesis | 100,000 VND | 200,000 VND | 99,999 VND |
|---|---:|---:|---:|
| Always return 10,000 | 10,000 | 10,000 | 10,000 |
| Always return 10% | 10,000 | 20,000 | 9,999 |
| Only discount from 100,000, rate 10% | 10,000 | 20,000 | 0 |

The first example does not distinguish any of the three hypotheses because all three return 10,000. The second example eliminates the constant-return solution. The third example tests the threshold and eliminates applying 10% to all orders.

When choosing the next case, ask:

- Is there a simple but wrong implementation that still passes the existing tests?
- Which input makes different interpretations yield different outputs?
- Which boundary or branch has not been tested yet?
- Is the expected output derived from the agreed requirements?

If multiple examples only vary data while testing the exact same branch, they may not add new information. Choose examples that clarify a missing condition, relationship, or edge case.

## Expanding the Example Set with Parameterized Tests

Once the rule is clearer, JUnit 5 lets you group examples testing the same behavior into a parameterized test. This reduces duplicate code while keeping each dataset and expected outcome explicit:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest
    @CsvSource({
        "99999, 0",
        "100000, 10000",
        "150000, 15000",
        "200000, 20000"
    })
    void appliesTenPercentOnlyAtOrAboveThreshold(
        int subtotal,
        int expectedDiscount
    ) {
        assertEquals(expectedDiscount, calculator.discountFor(subtotal));
    }
}
~~~

The examples in the data table check below the threshold, at the threshold, and multiple values above the threshold. They confirm the condition and proportional calculation. Parameterized tests fit well when examples verify the same rule. If a case has distinct significance or needs different dependency setup, a separate test method can be easier to read.

Do not use parameterized tests to hide different behaviors inside a long, confusing list. Each row should be meaningful and have an explainable expected result.

## Green Does Not Mean Writing the Most General Solution Possible

In TDD, Green requires code sufficient to satisfy the current tests. Triangulation helps us recognize when a solution is too specific, but it does not ask us to build a complex rule engine for every unrequested possibility.

For the discount example, there is no need to create a discount policy engine, a configuration system for multiple promotion types, or an inheritance hierarchy just to calculate a 10% discount. Implement the requested condition and calculation. If later requirements add promo codes, customer tiers, or a maximum discount cap, add corresponding examples before expanding the design.

You can use the following principle:

- A first example defines concrete behavior.
- The next example challenges the current solution.
- Examples on another branch or boundary help determine necessary conditions.
- Code is generalized just enough to satisfy confirmed rules.
- The existing test suite is re-run after every change.

If a new example does not cause code changes, it is still useful: it can confirm that the current solution already handles an additional case. Do not add complexity just so every new test forces a code edit.

## Distinguishing Generalization from Matching Test Data

One risk is writing code solely to match the exact values present in the test list. For example, if tests have inputs 100,000 and 200,000, you should not write:

~~~java
int discountFor(int subtotal) {
    if (subtotal == 100_000) {
        return 10_000;
    }
    if (subtotal == 200_000) {
        return 20_000;
    }
    return 0;
}
~~~

This code passes the known examples but fails to express the 10% rule for all eligible orders. An intermediate example such as 150,000 VND will expose that data-matching approach. However, the goal is not to keep adding lots of random numbers; the goal is to test the general rule inferred from the requirements.

Prefer tests based on conditions and business relationships. When possible, check an intermediate example, a boundary value, and a value outside the valid domain. For large input domains, combine equivalence partitioning, boundary value analysis, and property-based testing to increase the chance of catching solutions that only fit a few examples.

## Handling Edge Cases and Invalid Data

Triangulation should be applied together with boundary analysis. After establishing the discount rule, clarify further points such as:

- Does a value exactly at the threshold receive the discount?
- Does a value one unit below the threshold receive the discount?
- Is a value of 0 valid?
- Is a negative value rejected with an exception or an error result?
- If the discount has a fractional part, how is the rounding rule defined?

If the contract specifies that `subtotal` must not be negative, you can add a test:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeSubtotal() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertThrows(
        IllegalArgumentException.class,
        () -> calculator.discountFor(-1)
    );
}
~~~

After the test fails specifically because input validation is missing, add the corresponding condition:

~~~java
final class DiscountCalculator {
    int discountFor(int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }

        if (subtotal < 100_000) {
            return 0;
        }

        return subtotal / 10;
    }
}
~~~

The new test extends the confirmed contract: negative values are rejected. If the requirements have not yet stated how to handle negative numbers or rounding, clarify before treating a specific result as correct.

## Using Test Doubles When Examples Depend on Other Systems

A business rule may need data from another service. For instance, the discount rate may depend on a membership tier stored in an account system. If a unit test calls the real service, responses can be slow and unstable.

You can separate the dependency behind an interface and supply a stub or fake in tests. For example, a simulated **MemberTierProvider** returning a specific membership tier helps test discount calculations under deterministic conditions. When adding other examples, vary the membership tier or order value to distinguish the rules.

A test double must reflect the contract the code actually uses. If you only create a mock to verify internal call details without checking the business outcome, tests can become brittle when the structure is refactored. Verify observable outcomes and leave integration tests to confirm connectivity with the real service.

## Process for Applying Triangulation in the Green Step

Once a new test has produced a meaningful Red state, proceed as follows:

1. **Review existing examples:** identify which inputs and branches have already been tested.
2. **Find the simplest solution:** implement the minimal code for the new example to pass.
3. **Look for surviving wrong hypotheses:** think of a simple yet incorrect implementation that still passes current tests.
4. **Add a discriminating example:** choose an input where that wrong implementation produces a different output from the requirement.
5. **Generalize just enough:** replace the overly specific solution with a rule expressing the confirmed relationship or condition.
6. **Run all related tests:** ensure the new example and old behaviors all pass.
7. **Update the test list:** record what has been confirmed, which assumptions were disproved, and open questions.

A new test may lead the team to realize a requirement is unclear. In that case, do not pick a desired result yourself just to continue. Clarify the contract, update the example, and only then implement.

## Common Mistakes

- **Writing code that only matches the first example:** the solution remains a constant or a special branch for a single input.
- **Adding many similar examples:** test count increases without eliminating any additional wrong hypothesis.
- **Premature generalization:** creating abstractions or configuration for rules not yet requested.
- **Matching individual test values:** code handles a list of examples instead of expressing the business rule.
- **Skipping boundaries:** examples are all in the middle of the valid domain, leaving an off-by-one threshold condition undetected.
- **Changing assertions to stay green:** expected outcomes must be grounded in agreed requirements.
- **Failing to re-run old tests:** a new solution may break previously confirmed behavior.

## Post-Generalization Review Checklist

Before concluding the Green step, confirm:

- Multiple distinct examples jointly support the implemented rule.
- The new example genuinely distinguishes the current solution from at least one plausible wrong hypothesis.
- The code expresses the business rule rather than merely matching values in the test list.
- Boundary conditions and invalid inputs have been considered according to the contract.
- No unrequested abstractions or capabilities were added.
- Both the new test and related tests pass.
- You can explain why the current general rule is supported by the examples and requirements.

Triangulation helps the Green step progress from a solution just sufficient for one example to a rule that can be explained and verified with multiple examples. Choose data purposefully, use results to eliminate false assumptions, generalize only to the necessary extent, and keep all tests green. Afterward, the Refactor step can improve structure on top of confirmed behavior.
