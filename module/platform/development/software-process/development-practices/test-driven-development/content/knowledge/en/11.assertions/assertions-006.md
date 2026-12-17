# Creating Expected Results Independent of the Algorithm Under Test

An assertion is only valuable when the expected result has a foundation independent of the actual result produced by production code. If a test uses the very function under test to compute expected values, or copies the same algorithm into a test helper, both sides can share the exact same bug and the test still passes. In that case, the test only verifies that two calculations match, not that the software satisfies requirements.

In Test-Driven Development (TDD), tests are written before production code and serve as executable examples of confirmed behavior. Therefore, before writing an assertion, identify which source tells you the right result: business rules, approved examples, an independent calculation, an external standard, or a verifiable property. Then put the expected value into the test in a clear, explainable, and traceable way. That is how the Red–Green–Refactor cycle produces trustworthy feedback.

This lesson belongs to the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, **Assertions** chapter. The module covers TDD, JUnit, test doubles, boundary testing, and handling dependencies so teams can change code safely.

## 1. Assertions Need a Source Determining What Is Correct

An assertion compares an observed result against what the test expects. For example:

```java
assertEquals(100_000, discountPolicy.discountFor(1_000_000));
```

Where:

- `100_000` is the expected result.
- `discountPolicy.discountFor(1_000_000)` is the actual result computed when the test runs.
- `assertEquals` fails the test if the two values are unequal.

Crucially, the number `100_000` must come from a confirmed rule or independent calculation. If the author takes it from the current output of `discountPolicy`, the assertion may unintentionally accept an existing bug.

In testing, the mechanism or knowledge used to determine the correct result is called a **test oracle**. An oracle can be approved business examples, a reference output table, an independent calculation, a recognized standard, or a system invariant property. An oracle does not have to be a separate program; sometimes it is rules and example sets confirmed by a domain expert.

A test can run reliably, have a clear name, and contain many assertions yet still be untrustworthy if the oracle is wrong. Thus, the quality of the expected result matters just as much as the quality of the test code.

## 2. Why Not Derive Expected Results from the Algorithm Under Test?

Suppose `discountFor` computes a discount amount. The following pattern fails to verify correctness:

```java
@Test
void calculatesDiscount() {
    long subtotal = 1_000_000;
    long expected = discountPolicy.discountFor(subtotal);

    assertEquals(expected, discountPolicy.discountFor(subtotal));
}
```

The test calls the same function twice. If the function always returns 0 even when the rule requires a 100,000 VND discount, both expected and actual are 0 and the test still passes.

Another equally dangerous variant is copying the production algorithm into a test helper:

```java
// Avoid: test helper duplicates the implementation rule in production
private long expectedDiscount(long subtotal) {
    long rawDiscount = subtotal / 10;
    return Math.min(rawDiscount, 100_000);
}
```

If both the production algorithm and the helper omit a condition—for example, failing to handle orders below a minimum threshold—the test can still pass. Two snippets are separate in file location yet not independent in how they derive the result.

Practices to avoid:

- Calling the function under test to generate expected, then calling it again to obtain actual.
- Using another production function that shares the same algorithm or the same defect.
- Copying the exact formula, conditional branches, and execution order into a test helper.
- Automatically updating expected values with new program output without reviewing rules and data sources.
- Treating a current snapshot as a baseline merely because it is the existing output, without verifying whether that output is right.

Not every test helper is wrong. Helpers that build fixtures, format data, or perform a genuinely independent reference calculation can be useful. What to avoid is creating a duplicate of the implementation and using it as an oracle.

## 3. Example: Deriving Expected Values from Confirmed Discount Rules

Suppose the product owner confirmed the following rules for a promotion:

- Subtotal must be non-negative.
- If subtotal is under 500,000 VND, no discount is applied.
- From 500,000 VND upward, the discount equals 10% of the subtotal.
- Fractional amounts below 1 VND are rounded down to a whole VND.
- The maximum discount is 100,000 VND.

We need to test `DiscountPolicy.discountFor(subtotal)`. Before writing tests, calculate expected values directly from the approved rules:

| Subtotal | Rule analysis | Expected discount |
|---:|---|---:|
| 499,999 | Below 500,000 threshold | 0 |
| 500,000 | 10% of 500,000 | 50,000 |
| 999,999 | 10% is 99,999.9; rounded down | 99,999 |
| 1,000,000 | 10% is 100,000 | 100,000 |
| 1,500,000 | 10% is 150,000; cap applied | 100,000 |

These expected values come from business rules and simple arithmetic. They were not generated by calling `discountFor`. Consequently, if the implementation forgets the threshold, rounds incorrectly, or fails to apply the cap, the test can catch it.

Turn the result table into a JUnit 5 parameterized test:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest(name = "subtotal={0}, expected discount={1}")
    @CsvSource({
        "499999, 0",
        "500000, 50000",
        "999999, 99999",
        "1000000, 100000",
        "1500000, 100000"
    })
    void calculatesDiscountFromApprovedRules(long subtotal, long expectedDiscount) {
        long actualDiscount = policy.discountFor(subtotal);

        assertEquals(expectedDiscount, actualDiscount);
    }
}
```

The numbers in `@CsvSource` are explicitly recorded reference data. The test name describes the overall rule; the JUnit report displays each subtotal and corresponding expected value. If one value fails, the team knows precisely which case to investigate.

For negative inputs, the rule clearly states they must be rejected. We can write a separate test:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountPolicyValidationTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.discountFor(-1));
    }
}
```

The test verifies the exception type per the chosen contract. If business rules want a structured error returned instead of throwing an exception, expected values must reflect that contract.

## 4. Independent Sources for Determining Expected Results

Not every problem allows calculating expected values mentally. There are several ways to construct an oracle; choose one fitting the behavior type and algorithm complexity.

### Business Rules and Approved Examples

For fees, taxes, discounts, account limits, or state transitions, a good source is usually approved specifications and examples confirmed by business owners. Record conditions, units, rounding rules, and exception cases. If documentation merely says "roughly 10% off" without stating thresholds or rounding, there is not yet enough basis to pick expected values on your own.

Approved examples should cover normal cases, boundary values, and rejected cases. When rules change, an authorized stakeholder confirms the new example set and the team updates tests with traceability.

### Independent Calculation by a Different Method

For numerical algorithms or data transformations, you can compute expected values using a simple, transparent method different from the production implementation. For instance, if production uses an optimized structure to process large element counts, a small test can use direct calculation on a small dataset.

Independence must lie in the reasoning method, not merely rewriting the same formula in another file. Ask whether a bug in conditions, processing order, or units could appear identically in both approaches.

### Verified Reference Datasets

For formats, protocols, region codes, or conversion tables, you can use example sets from standard specifications or managed sources. Store expected values in test fixtures or resources and note the source, version, and update date when needed. Never treat unverified outputs from the system under test as a baseline.

### Independent Reference Implementation

For complex algorithms, you can use a proven reference implementation or a trusted library. The reference implementation must be independent in origin and approach. If both share the same core library or copy the same snippet, shared bugs can still occur.

Do not use another version of the same implementation as an oracle if that version shares the same bugs or assumptions. When comparing two systems, make clear which system is considered the standard and what evidence backs that choice.

### Properties and Relations That Must Always Hold

Some algorithms make it hard to provide exact expected values for every input. In that case, you can check properties guaranteed by the specification, for example:

- Sorting a list does not change the number of elements.
- Sorted output must be in non-decreasing order.
- Two identical input elements must still appear the exact same number of times if the algorithm does not deduplicate.
- Encrypting then decrypting must restore the original data within the supported input domain.
- An operation specified as idempotent must yield the same state whether called once or multiple times.

This is a form of property-based testing or metamorphic testing, depending on how it is constructed. Properties must come from an independent contract. A single true relation does not necessarily prove the whole output is right; for example, a sort function that always returns an empty list might satisfy non-decreasing order yet lose data. Therefore, combine properties with concrete example tests.

## 5. Choosing an Oracle by Result Type

An expected result is not just a number. It can be a return value, exception, state, persisted data, or boundary interaction.

| Behavior type | Expected can be determined via | What to check |
|---|---|---|
| Numeric value | Business rules, independent calculation, example table | Value, units, precision, and rounding rules |
| String or data structure | Format spec, approved templates | Content, order, encoding, and required fields |
| Exception | Input contract and error policy | Exception type, error code, or required details |
| State | State transition table or business rules | Prior state, action, and resulting state |
| Dependency interaction | Integration contract | Recipient, call count, and outgoing payload when promised |
| Time | Fixed clock and deadline rules | Start point, time zone, boundaries, and precision |
| Unordered results | Set or relational properties | Membership, cardinality, uniqueness; check order only when required |

Do not assert excessive details outside the contract. For example, if an API returns a result set with no ordering guarantee, tests should compare sets or sort inside the test by a defined criterion before comparing. Imposing ordering on your own can fail tests even when behavior is right.

## 6. Avoiding Traps When Constructing Expected Values

### Expected Generated from Actual

Never overwrite expected files with current output and mark tests passing without verification. If using snapshots or golden masters, review diffs and cross-check against requirements or authoritative sources.

### Copying the Algorithm into a Test Helper

A helper computing expected values using the same formula, branches, and execution order as production can reproduce the same defect. If a helper is needed, let it build data or use a short, well-founded independent reference method.

### Using One Oracle for All Cases

An expected value that works for the normal case may not hold for boundary values, empty data, or error states. Determine expectations for each input partition and every significant business branch.

### Ignoring Units and Precision

A value of `100` could mean VND, thousands of VND, grams, or percent. Include units in variable names, test data, and descriptions. For money, use appropriate decimal types and approved rounding rules; avoid exact `double` comparison when calculations have binary representation error.

### Comparing Floats Without Sensible Tolerance

JUnit supports assertions with delta:

```java
assertEquals(0.3, actualRatio, 0.000001);
```

Delta must reflect required precision, not a wide number picked just to make the test pass. For money or decimal values needing business-rule precision, consider `BigDecimal` with confirmed scale and rounding mode. Remember `BigDecimal.equals` compares both value and scale, so `new BigDecimal("1.0")` does not equal `new BigDecimal("1.00")` under `equals`. If the contract cares only about numerical value, use `compareTo`:

```java
assertEquals(0, expectedAmount.compareTo(actualAmount));
```

If scale is also part of the formatting contract, check scale explicitly rather than ignoring that difference.

### Using Snapshots Without Provenance Management

Golden masters are useful for large outputs or results hard to express with small assertions, such as rendered documents or complex JSON structures. However, the initial snapshot must be inspected and approved. When a snapshot changes, inspect the diff, explain the change, and verify against requirements. Never blindly accept every new snapshot.

### Assuming Mutation Testing Proves Expected Values Correct

Mutation testing introduces small changes in production code to see if tests catch them. It helps evaluate test sensitivity, yet does not verify that the oracle is right. A test can kill mutations very well while still using a wrong expected value. Verify both the source of expected values and the test's defect-detection ability.

## 7. Verifying Independence of Expected Values in TDD Practice

Before finalizing a test in the Red step, ask yourself:

1. Which requirement, approved example, standard, calculation, or property does expected come from?
2. Is that source independent of the implementation under test?
3. Can someone else recompute or verify expected without running production code?
4. Do boundary cases and error branches have their own expected values?
5. Are units, precision, rounding, time zones, or ordering specified?
6. If the implementation returns a consistent yet wrong result, will the test fail?

In the TDD cycle:

- **Red:** write a test with an independently grounded expected value, run it to verify it fails because the behavior is unimplemented or wrong.
- **Green:** write minimal code to meet expected. Never alter expected just to turn the test green without a decision to change the rule.
- **Refactor:** improve design without altering expected values or confirmed behavior. If a test must change because the contract changed, record the decision source and update expected from the new source.

When a test is red, distinguish implementation bugs from oracle or setup errors. If expected seems to conflict with documentation, stop editing numbers on your own and clarify with an authorized stakeholder. A green test based on a wrong expected value can still ship defects to production.

## 8. Combining Concrete Examples with Property Testing

For some algorithms, a fixed set of examples and a set of properties complement each other. For example, with an integer sorting function:

```java
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class IntegerSorterTest {
    private final IntegerSorter sorter = new IntegerSorter();

@Test
void sortsKnownValuesInAscendingOrder() {
    List<Integer> input = List.of(4, 1, 3, 1);

    List<Integer> actual = sorter.sort(input);

    assertEquals(List.of(1, 1, 3, 4), actual);
}
}
```

Expected `List.of(1, 1, 3, 4)` is an example computed independently by manually sorting a small dataset. This test checks both ordering and retention of duplicate elements.

General properties can be added:

```java
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class IntegerSorterPropertyTest {
    private final IntegerSorter sorter = new IntegerSorter();

@Test
void preservesElementCount_whenSorting() {
    List<Integer> input = List.of(4, 1, 3, 1);

    List<Integer> actual = sorter.sort(input);

    assertEquals(input.size(), actual.size());
}

@Test
void producesNonDecreasingValues_whenSorting() {
    List<Integer> actual = sorter.sort(List.of(4, 1, 3, 1));

    for (int index = 1; index < actual.size(); index++) {
        assertTrue(actual.get(index - 1) <= actual.get(index));
    }
}
}
```

The two additional properties catch bugs like dropping elements or wrong ordering. Yet they do not prove the output list contains the exact input elements: a list of all 1s can be non-decreasing and have the same length. Concrete example tests remain necessary to verify output contents. For larger datasets, you can add element-frequency checks or compare against an independent reference implementation.

This is an important principle: multiple independent assertions can verify different facets of the same contract. Never expect a single property to replace all expected results.

## 9. Managing Expected Datasets When Rules Change

When business requirements or external standards change, expected values may need updating. Manage changes as traceable decisions:

- Identify the new source and effective date.
- Document which rule or example changed.
- Identify affected tests and reference datasets.
- Independently recompute expected values under the new rule.
- Review test data diffs just as you review production code.
- Run related tests and an appropriate regression suite.

If storing expected values in CSV, JSON, or test resources, name files descriptively and document the data source in docs or appropriate comments. Avoid leaving large data files with no owner or unclear specification version.

If tests use randomized data, save the seed or a way to reproduce failing cases. Randomized data helps explore many inputs yet still requires an independent oracle, such as specified properties or a trusted reference implementation.

## 10. Common Mistakes When Defining Expected Results

| Mistake | Why it is dangerous | How to fix |
|---|---|---|
| Expected taken from the function under test | Two calls returning the same wrong result still pass | Use expected from rules or an independent source |
| Test helper copies implementation | The same logic bug can appear in both places | Use approved examples or a different reference method |
| Blindly accepting new snapshots | May enshrine current bugs as the baseline | Review diffs and verify against requirements |
| Testing only happy paths | Threshold errors and rejection branches go untested | Add expected values for boundaries, bad inputs, and error states |
| Omitting units or rounding | Expected may be numerically right yet wrong in meaning | State units, precision, and rounding rules explicitly |
| Using too wide a delta for floats | Test accepts errors beyond the contract | Choose tolerance from measurement requirements |
| Using too weak a property as the sole oracle | Wrong outputs can still satisfy the property | Combine properties with concrete examples and data-preservation checks |
| Treating mutation testing as proof expected is right | Mutation only measures sensitivity to specific code edits | Verify the oracle and test sensitivity separately |
| Editing expected when test is red without checking specs | Masks production bugs or turns guesses into rules | Investigate root cause and confirm source before editing |

## 11. Checklist Before Accepting an Assertion

- [ ] Expected has a clear source: rule, approved example, standard, independent calculation, or valid property.
- [ ] The source of expected is independent of the algorithm under test.
- [ ] Neither the SUT nor a helper sharing SUT logic is called to generate expected.
- [ ] Others can explain or verify expected without running production code.
- [ ] Boundary cases, error branches, and invalid inputs have appropriate expected outcomes.
- [ ] Units, precision, rounding, time zones, and ordering are specified when relevant.
- [ ] Reference datasets or snapshots have documented provenance and are reviewed on change.
- [ ] General properties are paired with concrete examples when a single property is not strong enough.
- [ ] When expected changes, there is a decision or new source explaining the change.
- [ ] A test that should fail on wrong behavior will actually detect deviations from expected.

Independent expected results ensure assertions verify correctness rather than merely verifying consistency of an algorithm. When every expected outcome has a clear foundation, JUnit provides stronger signals, the Red step accurately pinpoints the gap to requirements, the Green step has a concrete target, and the Refactor step can restructure code while protecting confirmed behavior.
