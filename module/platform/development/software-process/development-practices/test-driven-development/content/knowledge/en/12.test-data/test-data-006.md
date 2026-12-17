# Parameterizing Examples While Keeping Each Case Identifiable

In Test-Driven Development (TDD), a rule often needs to be verified against multiple inputs: below a threshold, at a threshold, above a threshold, empty data, or invalid data. Writing a separate test for each dataset gives every case an independent name, yet can produce many nearly identical Arrange–Act–Assert blocks. Conversely, packing all data into a loop inside a single test can make reports fail to pinpoint which case broke.

JUnit Jupiter provides **parameterized tests** to run the same behavior across multiple datasets while reporting each invocation separately. When parameterized properly, teams reduce code duplication while still identifying the context, input, and expected outcome of every single case.

This lesson covers selecting test data, using JUnit parameter sources, naming individual invocations, keeping expected values independent, and deciding when to parameterize versus split into separate tests.

## 1. Why Parameterize Data?

Suppose a shipping policy states that orders of 500,000 VND or more qualify for free shipping, while lower orders pay 30,000 VND. A list of examples might include:

| Case label | Goods subtotal | Expected fee | Meaning |
|---|---:|---:|---|
| Just below threshold | 499,999 | 30,000 | Still pays the fee |
| At threshold | 500,000 | 0 | Free shipping begins |
| Just above threshold | 500,001 | 0 | Remains free |
| Larger order | 800,000 | 0 | Rule applies to higher values |

All four examples verify the same rule: shipping fee is calculated from subtotal. They differ only in input data and expected outcome. This is a strong candidate for a parameterized test.

Parameterization brings several benefits:

- **Reduces duplication:** object setup, behavior invocation, and assertions are written once.
- **Covers many examples:** easy to add boundary values and equivalence partitions.
- **Maintains a single consistent contract:** all datasets are verified using the same interpretation.
- **Reports each invocation:** with labeled naming, you immediately see which dataset failed.
- **Easy to extend:** adding a row of data is usually simpler than copying an entire test method.

Parameterization is not an end in itself. If cases involve different behaviors, different assertions, or substantially different setups, splitting into separate tests is usually easier to read and diagnose.

## 2. When Should You Use a Parameterized Test?

Parameterize when datasets verify **one rule and one kind of outcome**. For example:

- Multiple subtotals verifying the free-shipping threshold rule.
- Multiple quantities verifying a line-item total calculation.
- Multiple statuses verifying a valid transition.
- Multiple input strings verifying a normalization rule.
- Multiple boundary values verifying a comparison condition.

Split into separate tests when:

- One case checks a numeric return value while another checks an exception.
- Cases have different preconditions or actions.
- One case has multiple distinct postconditions needing individual explanation.
- Datasets represent different business rules.
- A parameterized test has too many parameters, making each row hard to follow.
- Even custom invocation naming fails to clarify what each case means.

For example, "orders below the threshold pay a fee" and "negative subtotals must be rejected" do not necessarily belong in the same parameterized test. The first verifies a return value; the second may verify an exception and state. Describing the two behaviors separately ensures reports clearly indicate which rule broke.

## 3. Using @ValueSource for a Single Simple Parameter

When a test needs only one parameter of the same type, `@ValueSource` is a concise choice. For example, a rule accepting valid quantities greater than 0:

~~~java
package com.example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertTrue;

class QuantityValidationTest {

    @ParameterizedTest(name = "quantity {0} is a valid positive number")
    @ValueSource(ints = {1, 2, 5, 100})
    void acceptsPositiveQuantity(int quantity) {
        assertTrue(
            quantity > 0,
            "Data for this case must be a positive quantity"
        );
    }
}
~~~

In a real test, the assertion should invoke production behavior under test, such as a validator or ordering service. The snippet above merely demonstrates passing multiple values into a single test method; it does not replace testing an implementation by asserting a condition on the parameter itself.

`@ValueSource` supports primitive types and several simple types such as `String`, `Class`, or enums via the corresponding annotation attributes. When you need multiple parameters, expected results, or descriptive labels, pick a more suitable data source.

## 4. Using @CsvSource When Each Case Has Input and Expected Output

`@CsvSource` fits when a rule requires multiple columns of data, such as inputs and expected results. For the shipping policy:

~~~java
package com.example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingPolicyTest {

    @ParameterizedTest(
        name = "[{index}] {0}: subtotal {1}, expected fee {2}"
    )
    @CsvSource({
        "'just below threshold', 499999, 30000",
        "'at threshold', 500000, 0",
        "'just above threshold', 500001, 0",
        "'large order', 800000, 0"
    })
    void calculatesShippingFee(
        String caseName,
        long subtotal,
        long expectedFee
    ) {
        ShippingPolicy policy = new ShippingPolicy();

        long actualFee = policy.shippingFee(subtotal);

        assertEquals(
            expectedFee,
            actualFee,
            () -> "Wrong shipping fee for case: " + caseName
        );
    }
}
~~~

Each row holds three values: case label, subtotal, and expected fee. The label is included in both the invocation name and the assertion message. If the "at threshold" case fails, the report highlights that exact case rather than just naming a generic test method.

When using CSV, keep column order consistent with method parameters. Choose meaningful parameter names like `subtotal` and `expectedFee`; avoid generic names like `value1` or `input2`.

Strings containing commas or quotes must be quoted per CSV syntax. For complex data, multiple optional fields, or nested objects, `@MethodSource` is usually easier to maintain than a long CSV line.

## 5. Naming Each Invocation to Keep Cases Identifiable

A parameterized test has one method name yet produces multiple executions. Without customized naming, reports may display only indices or unhelpful parameter representations.

The `name` attribute of `@ParameterizedTest` supports common placeholders:

| Placeholder | Meaning |
|---|---|
| {index} | Invocation index |
| {0} | First parameter |
| {1} | Second parameter |
| {2} | Third parameter |
| {arguments} | List of invocation parameters |

Example:

~~~java
@ParameterizedTest(
    name = "[{index}] order of {0} VND has fee {1} VND"
)
@CsvSource({
    "499999, 30000",
    "500000, 0",
    "700000, 0"
})
void shippingFeeFollowsThreshold(long subtotal, long expectedFee) {
    // ...
}
~~~

Report output can appear as:

~~~text
[1] order of 499999 VND has fee 30000 VND
[2] order of 500000 VND has fee 0 VND
[3] order of 700000 VND has fee 0 VND
~~~

For datasets with identical numbers but different meanings, showing only numbers may not suffice. Add descriptive labels such as "just below threshold", "at threshold", or "maximum quantity". Each invocation name should answer the question "which dataset failed and why does it matter?".

Avoid stuffing too much data into the name. Include only the label, boundary value, or distinguishing detail. Expected and actual values can already be shown by assertions.

## 6. Using @MethodSource for Complex Data

When data consists of multiple fields, objects, collections, or values hard to express in CSV, use `@MethodSource` to supply a `Stream`, `Collection`, `Iterable`, or suitable argument source.

Example checking shipping fee by region:

~~~java
package com.example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RegionalShippingPolicyTest {

    static Stream<Arguments> shippingExamples() {
        return Stream.of(
            Arguments.of(
                "inner city below threshold",
                "INNER_CITY",
                300000L,
                20000L
            ),
            Arguments.of(
                "suburb below threshold",
                "SUBURB",
                300000L,
                35000L
            ),
            Arguments.of(
                "inner city at threshold",
                "INNER_CITY",
                500000L,
                0L
            )
        );
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("shippingExamples")
    void calculatesFeeForRegion(
        String caseName,
        String region,
        long subtotal,
        long expectedFee
    ) {
        ShippingPolicy policy = new ShippingPolicy();

        long actualFee = policy.shippingFee(region, subtotal);

        assertEquals(
            expectedFee,
            actualFee,
            () -> "Wrong shipping policy: " + caseName
        );
    }
}
~~~

The factory method name `shippingExamples` indicates this is a collection of shipping policy examples. Each `Arguments.of` holds a label and corresponding values. The first label is used in the invocation name for readable reporting.

In JUnit Jupiter, a method source in the same class is typically declared `static` under the default lifecycle. If using `@TestInstance` with an appropriate lifecycle, you may choose an instance method per JUnit rules. To keep examples reusable and minimize configuration dependencies, a static factory is the common choice.

If the method source resides in another class, specify the class name and method name in `@MethodSource`. This is helpful when data is intentionally shared across multiple test classes, though avoid creating an oversized shared data repository where each example's origin becomes unclear.

## 7. Using @EnumSource When Rules Depend on Enums

If behavior must be tested per enum value, `@EnumSource` helps list states explicitly. For example, only certain order statuses permit cancellation:

~~~java
package com.example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderCancellationTest {

    @ParameterizedTest(name = "order in status {0} can be cancelled")
    @EnumSource(
        value = OrderStatus.class,
        names = {"PENDING", "CONFIRMED"}
    )
    void allowsCancellationForEligibleStatuses(OrderStatus status) {
        Order order = new Order(status);

        assertTrue(order.canBeCancelled());
    }
}
~~~

You can use enum inclusion or exclusion modes as needed. However, weigh whether to explicitly list allowed or excluded statuses. If the rule is "only PENDING and CONFIRMED can be cancelled", an allowlist usually expresses the contract more clearly. When a new status is added to the enum, the test forces the team to decide which rule applies to that status.

If each status has a different outcome, use `@MethodSource` to pair each enum value with an expected result and descriptive label.

## 8. Testing Null, Empty Strings, and Empty Collections

JUnit Jupiter provides several specialized data sources:

- `@NullSource` supplies a `null` value.
- `@EmptySource` supplies an empty value appropriate to supported parameter types such as `String` or collections.
- `@NullAndEmptySource` combines both cases.
- `@ValueSource` can supplement with other concrete values.

Example checking that a promo code is rejected when null or empty:

~~~java
package com.example;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;

import static org.junit.jupiter.api.Assertions.assertFalse;

class PromotionCodeValidationTest {

    @ParameterizedTest(name = "rejects null or empty promotion code")
    @NullAndEmptySource
    void rejectsMissingPromotionCode(String code) {
        PromotionCodeValidator validator = new PromotionCodeValidator();

        assertFalse(validator.isValid(code));
    }
}
~~~

If you also need to test whitespace-only strings, you can add `@ValueSource(strings = {" ", "   "})` or combine `@NullAndEmptySource` with `@ValueSource` on the same method under appropriate JUnit configuration.

Distinguish `null`, empty string, and whitespace-only string. They can be three separate conditions in the contract. Do not lump them together merely because they all look like "no data"; confirm the business rule first.

## 9. Using Arguments and Clear Labels for Multi-Condition Cases

With complex datasets, a label explaining why each example exists is very helpful. For example, when verifying stock reservation limits:

~~~java
static Stream<Arguments> reservationExamples() {
    return Stream.of(
        Arguments.of("one unit", 8, 1, true, 7),
        Arguments.of("reserve entire stock", 8, 8, true, 0),
        Arguments.of("exceed stock by one unit", 8, 9, false, 8)
    );
}

@ParameterizedTest(name = "[{index}] {0}")
@MethodSource("reservationExamples")
void reservesOnlyAvailableQuantity(
    String caseName,
    int initialStock,
    int requestedQuantity,
    boolean expectedAccepted,
    int expectedAvailable
) {
    Stock stock = new Stock(initialStock);

    boolean accepted = stock.reserve(requestedQuantity);

    assertAll(
        caseName,
        () -> assertEquals(expectedAccepted, accepted),
        () -> assertEquals(expectedAvailable, stock.available())
    );
}
~~~

Here the examples verify the same reservation behavior and share the same group of postconditions: acceptance outcome and remaining stock. Descriptive boundary labels keep reports easy to read.

If one case needs to assert an exception, do not force it into the same test just to share a factory. Create a separate test for invalid inputs so assertions and names accurately reflect the different outcome type.

## 10. Keeping Expected Values Independent of the Logic Under Test

A common mistake when creating test data is computing expected values using the same formula or function as the implementation. When that happens, if the production rule is wrong, the expected data can be wrong in lockstep and the test still passes.

Example to avoid:

~~~java
long expectedFee = policy.shippingFee(subtotal);
assertEquals(expectedFee, policy.shippingFee(subtotal));
~~~

Expected values must come from requirements, business-confirmed examples, or independent calculations. With a known fee schedule, state each expected value explicitly in the data source:

~~~java
@CsvSource({
    "'below threshold', 499999, 30000",
    "'at threshold', 500000, 0"
})
~~~

For complex calculations, compute expected values by an independent method or use verified examples. Never call the same production method to compute expected values.

Also avoid inputs so trivial they cannot distinguish a correct implementation from a broken one. For instance, when testing multiplying unit price by quantity, picking unit price 1 and quantity 1 may fail to catch bugs like omitting multiplication. Data such as unit price 120,000 and quantity 3 catches errors much better.

## 11. Choosing Data via Equivalence Partitions and Boundary Values

You do not need to pick hundreds of arbitrary values. Analyze inputs into groups with similar behavior, then choose a representative for each group. This approach is commonly called equivalence partitioning.

For the 500,000 VND free-shipping threshold, you can partition:

- Below 500,000: must pay fee.
- 500,000 or above: free shipping.
- Invalid values: negative or null if the data type permits.

Then pick boundary values:

| Position | Example value | What to verify |
|---|---:|---|
| Just below threshold | 499,999 | Not eligible for free shipping |
| At threshold | 500,000 | Eligible for free shipping |
| Just above threshold | 500,001 | Eligible for free shipping |
| Lowest valid value | 0 if business allows | Rule for zero-value order |
| Invalid value | -1 | Reject or handle per contract |

A parameterized test can include examples representing multiple equivalence partitions, provided they all verify the same rule. If invalid data throws an exception while valid data returns a fee, split the behavioral groups.

Do not add data just to inflate invocation counts. Every case should have a reason: checking a branch, a boundary, a data partition, or a past bug.

## 12. Organizing Data Sources for Maintainability

As the number of examples grows, keep data sources structured:

- Use factory method names reflecting the rule or feature.
- Add labels for important cases.
- Keep data close to the test using it if used in only one place.
- Share a factory when multiple tests genuinely share the same data contract.
- Avoid external CSV files if file reading makes tests harder to run or data harder to locate.
- If data lives in files, manage versioning, paths, and file-reading errors cleanly.
- Never use real production data when synthetic data can express the same behavior.

For large datasets, create specialized builders or factories to assemble objects. However, helpers must expose key attributes of each case. If a test depends on quantity, status, or permissions, readers must see those values without tracing through multiple helper layers.

For example, a helper named **anOrderAtFreeShippingThreshold()** is more helpful than **defaultOrder()**, because it describes the business context. If a helper hides subtotal and other conditions, pass parameters or build a builder with clear property names.

## 13. Avoiding Shared State and Unstable Data

Every invocation of a parameterized test must be independent. Do not rely on a previous invocation to establish state for the next one. Avoid static mutable collections, global counters, or external data that can change between runs.

Unstable data sources that need control:

- Current time: inject a `Clock` or fixed time source.
- Random numbers: use a fixed seed if tests need reproducibility.
- Auto-generated IDs: supply a fake generator or known values.
- Database data: create isolated data and clean up per test.
- Network services: use stubs/fakes for unit tests, reserving integration tests for controlled environments.

If a test fails intermittently, labels and parameters must carry enough information to reproduce that exact invocation. Do not embed unlogged timestamps or random values inside messages and expect someone else to reproduce the failure.

## 14. Parameterized Tests vs. Loops Inside a Single Test

You could write a loop to test multiple datasets:

~~~java
@Test
void checksSeveralShippingExamples() {
    ShippingPolicy policy = new ShippingPolicy();

    long[][] examples = {
        {499999, 30000},
        {500000, 0},
        {700000, 0}
    };

    for (long[] example : examples) {
        assertEquals(example[1], policy.shippingFee(example[0]));
    }
}
~~~

This can run, yet when an assertion fails, the report points to the same method and does not generate distinct names per dataset. Without extra messages, it is hard to tell which row failed.

A parameterized test creates a separate execution for each dataset. JUnit can display the index, parameters, or label in reports, and each invocation gets an independent result. Therefore, when multiple datasets verify the same contract, a parameterized test is usually a better fit than a loop inside one test.

A loop can still make sense when elements belong to a single output structure and the assertion verifies that whole structure. For instance, checking that every item in a returned list satisfies a shared property can use a loop or stream assertion. Pick the construct that makes what you are proving clearest.

## 15. Common Mistakes When Parameterizing

**Invocation names with only indices.** When case 7 fails, readers have to open the data source to understand its meaning. Add labels or display key parameters.

**Overly long, unreadable CSVs.** Many columns, commas, and strings with special characters make data hard to inspect. Switch to `@MethodSource` with `Arguments` formatted line by line.

**Mixing different behaviors in one test.** One dataset checks a return value, another checks an exception, and another checks side effects. Split by contract so reports stay clear.

**Expected values computed using the implementation.** This can cause bugs to appear on both sides simultaneously. Record expected values independently from requirements or verified examples.

**Data failing to test boundary values.** Using only values far from thresholds can miss equality or greater-than comparison bugs. Include values just below, at, and just above thresholds.

**Data sources holding shared state.** One invocation affecting the next leads to flaky results. Each invocation needs fresh data and deterministic setup.

**Meaningless parameters.** Names like `value1`, `value2`, or unlabeled columns force readers to guess. Name parameters and labels in domain terms.

**Over-parameterization.** If a test has only one example or each example needs bespoke logic, a regular test is often clearer.

## 16. Workflow for Creating Parameterized Tests in TDD

When a single behavior needs multiple examples, follow this sequence:

1. Write the business rule as a testable single sentence.
2. Partition inputs into equivalence classes and identify boundary values.
3. Choose representative examples and record independent expected values.
4. Decide between `ValueSource`, `CsvSource`, `MethodSource`, `EnumSource`, or specialized sources.
5. Add labels and invocation names to identify each case.
6. Write one test body following Arrange–Act–Assert.
7. Run every invocation and confirm tests are discovered and report data properly.
8. If a case turns red, fix the implementation per the rule, or fix the test if the data/expected value was wrong per requirements.
9. Add or split tests when a behavior diverges from the original contract.

~~~mermaid
flowchart TD
    A["One rule needs multiple examples"] --> B["Partition data and find boundary values"]
    B --> C["Determine independent expected values"]
    C --> D{"Do examples test the same behavior?"}
    D -- "Yes" --> E["Choose parameter source"]
    E --> F["Add labels for each invocation"]
    F --> G["Run parameterized test"]
    G --> H{"Did any case fail?"}
    H -- "No" --> I["Keep test and continue"]
    H -- "Yes" --> J["Diagnose via label, input, and actual"]
    J --> K["Fix implementation or test data"]
    K --> G
    D -- "No" --> L["Split into tests by behavior"]
~~~

## 17. Parameterized Data Review Checklist

Before completing a parameterized test, verify:

- [ ] All datasets verify the same rule or contract.
- [ ] Each dataset has clear inputs and expected values.
- [ ] Expected values are determined independently of the implementation.
- [ ] Important equivalence partitions and boundary values are considered.
- [ ] Each invocation name has a label or parameters sufficient for identification.
- [ ] CSV column order matches method parameter order.
- [ ] Data source matches the complexity of the objects.
- [ ] Exception cases or distinct behaviors are split out when appropriate.
- [ ] Each invocation has independent setup without relying on previous run state.
- [ ] Data does not depend on uncontrolled time, randomness, or external systems.
- [ ] JUnit reports pinpoint exactly which dataset failed.
- [ ] Every example exists for a testing reason, not merely to inflate test counts.

Parameterization helps a test suite cover many examples while keeping a unified expression of behavior. When every invocation has a label, independent expected output, and purposefully chosen data, failure reports point directly to the case needing investigation. Use parameterized tests for examples sharing a contract, keep distinct behaviors separate, and let test data clarify the rules TDD is driving.
