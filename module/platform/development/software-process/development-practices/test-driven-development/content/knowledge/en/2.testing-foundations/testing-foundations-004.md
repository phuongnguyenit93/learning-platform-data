# System Under Test, Inputs, and Expected Results

In the **Testing Foundations** chapter, every test needs to make three things explicit: what software is being checked, what data and state are supplied, and what result counts as correct. This forms the foundation for describing behavior with failing tests, writing just enough code, and improving design through the Red–Green–Refactor cycle.

This lesson belongs to module `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, focusing on Test-Driven Development practices along the Red–Green–Refactor cycle: describing behavior with failing tests, writing sufficient code, and refining design. Learners will use JUnit, test doubles, boundary testing, and dependency management to achieve fast feedback and change code safely.

## 1. Three Components of a Test

A test can be understood as an experiment with explicit input conditions and specific evaluation criteria:

| Component | Meaning | Question to answer |
|---|---|---|
| System Under Test (SUT) | The function, class, service, API, or component the test intends to verify | Exactly which component is responsible for this behavior? |
| Input | Parameters, initial state, configuration, and dependency responses affecting the run | What data does the test supply, and under what conditions? |
| Expected result | The observable behavior required by the specification | What must happen for the test to be considered passing? |

When running a test, we obtain an **actual result**. Assertions compare the actual result against the expected result. If the two do not match, the test fails and reports information about the incorrect behavior.

Not every test checks only a return value. An expected result may be:

- A returned value or data structure.
- A specific exception when input violates constraints.
- Updated state, such as an account balance after a transaction.
- An emitted event or message.
- A boundary interaction with an external system, such as a payment request sent exactly once.

Therefore, before writing assertions, identify the behavior observable from outside the SUT. This keeps the test focused on the software's contract rather than depending on internal implementation.

## 2. Identifying the System Under Test Properly

The SUT is the scope the test is evaluating. This scope can be small or large depending on the type of test:

- For a unit test, the SUT is typically a function or a class. For example: `ShippingFeeCalculator` calculating shipping fees from weight and express delivery choice.
- For an integration test, the SUT may be a service together with its integration with a database or another component.
- For an API test, the SUT may be an endpoint. Inputs then include the HTTP method, path, headers, request body, and relevant data state.

Describe the SUT boundary specifically enough. Saying "test the ordering feature" is too broad if the test actually checks only how order totals are calculated. It is clearer to say: "verify `OrderTotalCalculator` computes the total from line items and discounts." When scope is clear, readers know what the test is responsible for confirming and where to look for bugs.

Inputs are also not limited to parameters passed directly to a function. Depending on the SUT, inputs may also include:

- Initial state, such as which products are currently in the cart.
- Configuration, such as transaction limits or time zones.
- Data read from a repository.
- Responses from a payment service or third-party service.
- Current time, random numbers, or environment state.

If a factor can change the outcome, include it in test setup or control it with an appropriate test double. Omitting such a factor can make tests pass intermittently or verify only an unrepresentative scenario.

## 3. Selecting Inputs Intentionally

A good test suite does not need to enumerate every possible value. It chooses cases representative of business rules, equivalence partitions, and error-prone points.

### Equivalence Partitions

Divide the input domain into groups where the software is expected to apply the same rule. For instance, with shipping weight, there might be a 1 to 1,000 gram group, a 1,001 to 5,000 gram group, an over 5,000 gram group, and an invalid group. Pick at least one representative value from each group to verify the primary rule.

### Boundary Values

Bugs frequently appear at transitions from one group to another. If the rule changes at 1,000 grams, try values right below, right at, and right above the threshold: 999, 1,000, and 1,001 grams. Do the same for other limits. This selection strategy helps catch mistakes mixing up `<` and `<=`, or misplacing group transition conditions.

### Invalid Data and Special Cases

Check empty, missing, negative, zero, malformed, or out-of-range values when those cases belong to the SUT's contract. With multiple inputs, consider meaningful combinations, such as standard vs. express delivery at the same weight tier. There is no need to generate every combination if they do not represent distinct rules.

### Determinism and Repeatability

A test should yield the same result when rerun under the same conditions. If the SUT depends on time, random numbers, network, or external services, fix the time, set a seed where appropriate, or replace dependencies with test doubles. Avoid letting tests rely on shared data that other tests could mutate.

## 4. Example: Specifying Inputs and Expected Results

Suppose a business requirement specifies shipping fees as follows:

- Weight must be greater than 0 grams; otherwise, the function throws `IllegalArgumentException`.
- From 1 to 1,000 grams: base fee is 20,000 VND.
- From 1,001 to 5,000 grams: base fee is 35,000 VND.
- Over 5,000 grams: base fee is 50,000 VND.
- Selecting express delivery adds 15,000 VND to the base fee.

The SUT in this example is the `calculate` method of `ShippingFeeCalculator`. The two explicit inputs are `weightGrams` and `express`. Expected results are determined from business rules independently of implementation code:

| Weight (grams) | Express | Expected result |
|---:|:---:|---:|
| 1 | No | 20,000 VND |
| 1,000 | No | 20,000 VND |
| 1,001 | No | 35,000 VND |
| 5,000 | No | 35,000 VND |
| 5,001 | No | 50,000 VND |
| 1,000 | Yes | 35,000 VND |
| 0 or -1 | No | Throws `IllegalArgumentException` |

The values 1,000, 1,001, 5,000, and 5,001 check both sides of each threshold. The express delivery case verifies the surcharge is added to the base fee. The invalid cases verify input validation is enforced. This table also explicitly states the units (grams and VND), avoiding misunderstandings about inputs or outputs.

## 5. Writing Tests with JUnit 5

In TDD, we turn these rules into tests before finalizing the implementation. `@ParameterizedTest` runs the same behavior against multiple data sets; `@CsvSource` provides columns for inputs and expected outcomes. `assertEquals` compares the actual fee, while `assertThrows` verifies invalid input cases.

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest
    @CsvSource({
        "1, false, 20000",
        "1000, false, 20000",
        "1001, false, 35000",
        "5000, false, 35000",
        "5001, false, 50000",
        "1000, true, 35000"
    })
    void calculatesFeeFromWeightAndDeliveryType(
            int weightGrams, boolean express, int expectedFee) {
        assertEquals(expectedFee, calculator.calculate(weightGrams, express));
    }

    @ParameterizedTest
    @ValueSource(ints = {0, -1})
    void rejectsNonPositiveWeight(int weightGrams) {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.calculate(weightGrams, false)
        );
    }
}
```

The numbers in `@CsvSource` are expected results written directly from the specification. Do not call another fee calculation function in production code to compute `expectedFee`: if both functions share a buggy rule, the test could pass even though the result violates business rules.

A minimal implementation to turn the tests green might look like:

```java
public final class ShippingFeeCalculator {
    public int calculate(int weightGrams, boolean express) {
        if (weightGrams <= 0) {
            throw new IllegalArgumentException("Weight must be greater than 0");
        }

        int baseFee;
        if (weightGrams <= 1_000) {
            baseFee = 20_000;
        } else if (weightGrams <= 5_000) {
            baseFee = 35_000;
        } else {
            baseFee = 50_000;
        }

        return express ? baseFee + 15_000 : baseFee;
    }
}
```

This example uses `int` to represent amounts in VND and weight in grams. In a real system, select data types and units suitable for the business domain, and explicitly specify rounding rules if fractional calculations are involved.

## 6. Fitting Tests into the Red–Green–Refactor Cycle

1. **Red – write a failing test:** Pick a specific behavior, record inputs and expected outcomes, and run the test. The test may not compile yet because the API does not exist, or it may compile and fail at an assertion. Once it runs, verify it fails due to the missing behavior rather than flawed test setup.
2. **Green – write just enough code:** Implement the smallest piece needed for the new test to pass. Rerun the newly written test and all related tests to catch regressions.
3. **Refactor – improve design:** Once tests pass, rename variables, extract rules, eliminate duplication, or clarify structure. Do not alter the described behavior. Rerun tests after each meaningful change.

After one case passes, add boundary cases and invalid data. Every new test should guard a rule you can explain. When a test fails, read the assertion output to identify input values, expected result, and actual result; never edit the expected value just to make a test green without checking the specification first.

## 7. When the SUT Has Dependencies

If the SUT calls a database, system clock, payment service, or external API, results can be affected by those components. Identify which dependencies belong inside the test scope and which need to be controlled.

A **test double** is a substitute object used in tests to control or observe a dependency. Common forms:

- **Stub:** returns predefined responses, e.g., an inventory service always returning a stock count of 5 in a test.
- **Fake:** has a simple working implementation, e.g., an in-memory repository.
- **Mock:** allows verifying meaningful interactions at boundaries, e.g., that a payment charge request was issued with the right amount.

For time-dependent behavior, inject a `Clock` into the SUT and use a fixed clock in tests. For persistence-dependent behavior, use a fake repository in unit tests and reserve integration tests for verifying real connectivity. Pick test doubles according to test goals; avoid mocking every internal call since tests will easily break when code structure changes despite unchanged external behavior.

## 8. Common Mistakes When Specifying Inputs and Expected Results

- **Testing only the happy path:** tests miss thresholds, invalid data, or alternate business branches. Map each rule to at least one test case.
- **Leaving units or preconditions unspecified:** `1000` could mean grams or kilograms; an amount could be before or after tax. State units, state, and required configuration right in the test.
- **Computing expected values with the same logic as the SUT:** this can replicate the exact same bug. Derive expected values from approved examples, business rules, or independently verified results.
- **Testing implementation details instead of behavior:** tests invoke or verify too many internal methods. Prioritize outputs, state, and interactions belonging to the observable contract.
- **Letting the environment dictate outcomes:** tests depending on real time, network, or shared data flake easily. Fix inputs and isolate dependencies as needed.
- **Bundling unrelated behaviors into one test:** when it fails, it is hard to tell which rule broke. Split tests by behavior, and use parameterized tests when multiple data sets test the same rule.

## 9. Checklist Before Considering a Test Complete

- [ ] Clearly stated the SUT and its boundary.
- [ ] Listed explicit inputs along with influential state, configuration, or dependency responses.
- [ ] Defined expected results per the specification, including exceptions or state effects where applicable.
- [ ] Tested at least the main equivalence partitions and key boundary values.
- [ ] Determined expected values independently from production code logic.
- [ ] Ensured the test runs repeatably with the same result.
- [ ] Confirmed the test describes observable behavior and supports a fast Red–Green–Refactor loop.

When the SUT, inputs, and expected results are clearly defined, tests become executable specifications of software behavior. As a result, JUnit provides fast feedback, test doubles keep dependencies under control, and boundary cases protect error-prone rules while code evolves.
