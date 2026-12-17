# Combining Example-Based Testing with Property-Based Testing

In Test-Driven Development (TDD), *example-based testing* expresses a concrete scenario with specific inputs and expected results. *Property-based testing* adds a broader perspective: instead of selecting only a few inputs, we describe rules that must hold across an entire data domain and let the tool generate many cases to search for counterexamples.

These two testing approaches complement each other. Concrete examples clarify business requirements, help readers understand the behavior immediately, and create maintainable regression tests. General properties help uncover inputs that the test author might not have thought of, especially boundary values, data combinations, and unusual cases. Combining both gives the test suite easy-to-understand behavioral anchors while exploring a much wider input domain.

## How Do Example-Based Testing and Property-Based Testing Differ?

**Example-based testing** selects a few representative inputs and specifies the expected result for each one. For example: a subtotal of 200,000 VND receives a discount of 20,000 VND. The author decides the exact cases to check and writes the expected outcome independently of the production code.

**Property-based testing** describes a general rule that must hold for all valid inputs in a defined domain. The tool generates many values, executes the property with each value, and usually *shrinks* a failing case into a smaller, easier-to-read counterexample.

| Aspect | Example-Based Testing | Property-Based Testing |
|---|---|---|
| Question | For this specific input, what must the result be? | What rule must hold for all valid inputs? |
| Data | Chosen by the author. | Created by a generator according to domain and constraints. |
| Expected | Usually a specific, predetermined value. | A property, relation, or invariant that must hold. |
| Scope | A purposefully selected set of scenarios. | Many generated values and combinations across the domain. |
| Strengths | Easy to understand, easy to trace to requirements, suitable for business examples. | Discovers unthought-of cases, verifies broad rules and boundaries. |
| Limitations | May miss unselected inputs or combinations. | Requires defining accurate properties and generators; failures can be hard to understand if generated data is overly complex. |
| On failure | The failing input written in the test is immediately visible. | The tool reports the seed/input and can shrink it to a small counterexample. |

Property-based testing is not merely generating random numbers and checking that the program does not throw an exception. A property-based test requires three components: a **valid data domain**, a **generator** that produces data within that domain, and a **property** defining what must always hold. Without a clear property, running thousands of inputs may still fail to verify meaningful behavior.

## Start from the Contract and Business Examples

Before writing a property test, understand the contract. A business rule typically has clear examples at key points:

- Typical cases.
- Just below, right at, and just above a threshold.
- Minimum or maximum supported values.
- Invalid inputs.
- Special states or combinations of conditions.

These examples confirm the team's understanding and establish readable anchors. Next, ask: "Beyond these examples, is there a rule that must hold for every value in the domain?" The answer can become a property.

For example, a discount policy specifies:

- A negative subtotal is an invalid input.
- A subtotal below 200,000 VND receives no discount.
- A subtotal of 200,000 VND or more receives a 10% discount.
- The discount amount cannot be negative and cannot exceed the subtotal.

Concrete examples confirm thresholds and calculations. General properties can verify that for every non-negative subtotal, the discount always lies between `0` and the subtotal; or that the discount does not decrease as the subtotal increases. Both testing approaches examine the same feature while verifying different aspects.

## Example of Example-Based Testing with JUnit 5

Suppose the policy is implemented as follows:

```java
final class DiscountPolicy {
    static final int MINIMUM_SUBTOTAL = 200_000;

    int discountFor(int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }
        if (subtotal < MINIMUM_SUBTOTAL) {
            return 0;
        }
        return subtotal / 10;
    }
}
```

Example-based tests clearly state the expected values at meaningful points:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountPolicyExampleTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void doesNotDiscountBelowMinimumSubtotal() {
        assertEquals(0, policy.discountFor(199_999));
    }

    @Test
    void appliesTenPercentAtMinimumSubtotal() {
        assertEquals(20_000, policy.discountFor(200_000));
    }

    @Test
    void appliesTenPercentAboveMinimumSubtotal() {
        assertEquals(20_001, policy.discountFor(200_010));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
                IllegalArgumentException.class,
                () -> policy.discountFor(-1)
        );
    }
}
```

These tests are easy to trace back to the rules and easy to understand when they fail. They also serve as useful regression examples: if someone changes the condition `subtotal < MINIMUM_SUBTOTAL` to `subtotal <= MINIMUM_SUBTOTAL`, the test right at the threshold will catch the bug.

Do not try to replace important examples with property tests. A generated counterexample might detect a threshold bug, but a concrete test named `appliesTenPercentAtMinimumSubtotal` immediately tells the reader why the value 200,000 matters.

## Identifying Valuable Properties

A good property describes a rule independently of implementation details. You can find properties by asking the following questions:

**Bounds:** Does the result always stay within a valid range? For example, the discount is non-negative and does not exceed the subtotal.

**Invariants:** Must something remain preserved across an operation? For example, normalizing twice yields the same result as normalizing once; encoding and then decoding restores the original data within the supported domain.

**Ordering:** Must the result be independent of input order? For example, the sum of order lines does not change when the list is permuted.

**Monotonicity:** When the input increases, must a result be non-decreasing or non-increasing according to the rule? For example, the discount in the policy above does not decrease when the subtotal increases.

**Relation between two operations:** Do two equivalent ways of performing an action produce the same result? For example, summing a list in one pass versus splitting the list into two parts and adding the subtotals.

**Idempotence:** Does calling an operation multiple times change the result? For example, normalizing already-normalized data does not alter the data again.

**Input/output relationship:** Does changing one part of the input produce a specified effect on the output? For example, adding a line item with a positive quantity cannot make the pre-discount total smaller.

Not every function needs property tests. If there are only a few valid inputs or if the property is hard to express without repeating the implementation, a well-chosen set of examples may be more appropriate. Add properties only when the rule is meaningful and can be verified independently.

## Writing Property Tests with jqwik

jqwik is a property-based testing library integrated with the JUnit Platform. It provides annotations such as `@Property`, `@ForAll`, `@Provide`, and generators (`Arbitrary`) to create data. A `@Property` method runs against many data sets generated by jqwik; when a failure is detected, the framework can shrink the data and report the seed for reproduction.

In a Java project using JUnit 5, add jqwik to the test configuration using the version managed by the project. For example, Gradle can declare the `net.jqwik:jqwik` dependency in `testImplementation`; use the repository's version catalog or existing dependency management mechanism to keep versions consistent. jqwik runs on the JUnit Platform, so ensure the test task uses the corresponding platform.

### Generator for the Valid Data Domain

For the discount policy, the valid domain consists of subtotals from `0` up to a chosen testing limit. We can create a generator:

```java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Provide;

class DiscountPolicyProperties {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Provide
    Arbitrary<Integer> validSubtotals() {
        return Arbitraries.integers().between(0, 1_000_000);
    }
}
```

The upper bound is a test decision, not a claim that every system only supports up to one million VND. Choose a domain wide enough to test behavior while avoiding generating values outside the contract. If the product supports the entire non-negative `int` range, expand the generator; if it uses `long` or `BigDecimal`, adjust the types and limits accordingly.

### Property: Discount Always Stays Within Bounds

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

class DiscountPolicyProperties {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Property
    void discountIsNeverNegativeOrGreaterThanSubtotal(
            @ForAll("validSubtotals") int subtotal
    ) {
        int discount = policy.discountFor(subtotal);

        assertTrue(discount >= 0);
        assertTrue(discount <= subtotal);
    }

    @Provide
    Arbitrary<Integer> validSubtotals() {
        return Arbitraries.integers().between(0, 1_000_000);
    }
}
```

This property does not need to know the exact discount for each input. It verifies an invariant that must always hold for every generated valid subtotal. If the implementation accidentally returns a negative discount or one greater than the subtotal, a generated case will cause the test to fail.

In an actual Java file, imports and provider methods are placed together in the same class as shown in the example. You can separate property tests into their own class to clearly distinguish concrete examples from general rules.

### Property: Discount Does Not Decrease When Subtotal Increases

Under this policy, a higher subtotal cannot lead to a lower discount. We check the relationship between two generated inputs:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.constraints.IntRange;

class DiscountPolicyMonotonicityTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Property
    void discountDoesNotDecreaseWhenSubtotalIncreases(
            @ForAll @IntRange(min = 0, max = 1_000_000) int first,
            @ForAll @IntRange(min = 0, max = 1_000_000) int second
    ) {
        int lower = Math.min(first, second);
        int higher = Math.max(first, second);

        assertTrue(
                policy.discountFor(lower) <= policy.discountFor(higher)
        );
    }
}
```

This property explores many pairs of subtotals, including pairs straddling the threshold. It can uncover a conditional branch or calculation that causes the discount to drop abnormally as the subtotal rises. This property holds only because the policy specifies that rate and threshold; for policies with a discount cap, customer-tier limits, or non-monotonic promotional brackets, re-evaluate the property before applying it.

### Property: No Discount Below the Threshold

We can describe an input domain where the result must equal `0`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.constraints.IntRange;

class DiscountPolicyBelowThresholdTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Property
    void givesNoDiscountBelowMinimum(
            @ForAll @IntRange(min = 0, max = 199_999) int subtotal
    ) {
        assertEquals(0, policy.discountFor(subtotal));
    }
}
```

This property checks a broad range below the threshold. It complements the example just below the threshold, rather than replacing concrete tests at `199_999`, `200_000`, and `200_001`, because those examples are easy to read and clearly express the boundary.

## Combining Both Approaches in the Red–Green–Refactor Cycle

An effective workflow starts with concrete examples to define requirements, then generalizes them into properties:

1. **Select a business behavior.** For example, a 10% discount policy starting at a threshold.
2. **Write concrete examples.** Check just below the threshold, right at the threshold, above the threshold, and invalid inputs.
3. **Run Red.** Confirm the tests fail because the behavior is not yet implemented or is currently wrong.
4. **Implement minimally.** Write just enough code for the examples to pass.
5. **Identify general rules.** The discount is always non-negative, never exceeds the subtotal, and does not decrease as the subtotal rises.
6. **Write property tests.** Create generators for the valid domain and assert the general rules.
7. **Run both test groups.** Examples confirm business anchors; property tests explore many inputs.
8. **Analyze counterexamples.** If a property fails, inspect the seed and shrunk data, determine the bug, or review whether the property itself is sound.
9. **Create a regression example.** Once a concrete failing case is found, add it to the example suite if it represents a bug or boundary worth protecting.
10. **Refactor.** Improve structure without changing expected outcomes or property semantics.

```mermaid
flowchart TD
    A[Read requirements and define oracle] --> B[Write concrete examples]
    B --> C[Red then Green]
    C --> D[Identify general rules]
    D --> E[Design data domain and generator]
    E --> F[Write property test]
    F --> G{Counterexample found?}
    G -->|Yes| H[Inspect seed and shrink]
    H --> I[Identify bug or fix property]
    I --> J[Add regression example if needed]
    J --> F
    G -->|No| K[Run both example and property tests]
    K --> L[Refactor and rerun]
```

Not all property tests must be written after the entire implementation is complete. You can use property tests right during development once the rules are clear. What matters is that each change still yields a meaningful Red–Green signal and that expected outcomes are never derived from the very logic under test.

## Designing Good Generators

The generator determines the input domain that the property test explores. A poor generator can produce too much meaningless data or skip important regions.

### Generate Domain-Valid Data

For a domain object with multiple fields, do not generate each field independently and let most samples violate invariants. For instance, an order line has a non-negative unit price and a positive quantity:

```java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.Provide;

record OrderLine(int unitPrice, int quantity) {
    int lineTotal() {
        return unitPrice * quantity;
    }
}

class OrderLineProperties {
    @Provide
    Arbitrary<OrderLine> validOrderLines() {
        Arbitrary<Integer> prices = Arbitraries.integers().between(0, 500_000);
        Arbitrary<Integer> quantities = Arbitraries.integers().between(1, 20);

        return Combinators.combine(prices, quantities)
                .as(OrderLine::new);
    }
}
```

The generator combines the two defined domains so it only creates valid order lines. If multiplication could overflow `int`, constrain the domain appropriately or change the model to `long`; the generator must also reflect the arithmetic limits of the data types.

### Deliberately Include Boundary Values

A random generator may rarely pick an exact critical value like `200_000`. With property-based testing, configure the generator to include boundary values frequently or write dedicated example tests for them. A generator can combine:

- Small and large values in the domain.
- Values just below, right at, and just above a threshold.
- Zero or the maximum valid value.
- Empty, single-element, and multi-element data if the contract allows.
- Rare but high-risk state combinations.

Do not rely on random chance to ensure an important boundary is selected. Explicit example tests are a reliable and readable way to guard that anchor.

### Avoid Generators That Produce Irrelevant Data

If a test only accepts positive quantities, do not let most generated runs produce negative numbers and then discard them with an assumption. Generate directly within the valid range using `between(1, max)`. Assumptions are appropriate when validity depends on multiple fields and is hard to express directly, but if too many samples are rejected, the test may run far fewer useful cases than expected.

### Generate Invalid Data When Testing Validation

Not every property test only generates valid data. You can build generators for invalid inputs to verify that the system always rejects them properly. Separate valid and invalid domains into distinct properties so the property remains unambiguous.

For example, for order line quantities:

- Valid property: every quantity of `1` or greater is summed according to the contract.
- Invalid property: every quantity of `0` or negative is rejected.

When a generator intentionally produces invalid inputs, the expected outcome is rejection behavior, not an arbitrary computed result.

## Shrinking and Handling Counterexamples

When a property fails, the tool usually tries to shrink the data to find a simpler case that still causes the property to fail. That process is called *shrinking*.

For example, a test processing a list of 40 order lines fails. Shrinking might reduce the list to two lines, then lower the unit price and quantity to the smallest values that still reproduce the error. A small counterexample helps reveal bugs such as:

- Overflow when multiplying unit price by quantity.
- Incorrect handling of an empty list.
- Failure to handle duplicate elements.
- Bugs at a threshold or when quantity equals `1`.
- A condition that only fails for negative or extremely large values.

When a property fails, do not immediately modify the implementation. First:

1. Save the seed, library version, and shrunk input.
2. Check whether the counterexample lies within the valid domain.
3. Compare the property against the contract and business examples.
4. Determine whether the defect is in the production code, the generator, or the property itself.
5. Reproduce the minimal case with a concrete test.
6. Fix the implementation or the property based on the confirmed decision.

A counterexample outside the valid domain may indicate that the generator is not properly constrained. A valid counterexample that breaks the property may be a production bug or evidence that the property made too strong an assumption. Both must be analyzed, never ignored just to make the test green.

## Example Properties for Other Kinds of Behavior

### Sorting: Order and Element Preservation

For a function that sorts a list of integers, two properties can be checked:

- The result is sorted in non-decreasing order.
- The result contains the exact same input elements, including the multiplicity of duplicates.

An example-based test might check `sort([3, 1, 2]) = [1, 2, 3]`. A property test can generate lists of varying sizes, including duplicates, negative numbers, and empty lists, to verify both general properties. Use independent checks to verify order and element frequencies; do not call the sorting function itself to compute the expected result.

### Normalization: Idempotence

If a string normalization function is defined such that its output is already in canonical form, calling it a second time must not alter the result:

```java
@Property
void normalizationIsIdempotent(@ForAll("inputStrings") String input) {
    String once = normalizer.normalize(input);
    String twice = normalizer.normalize(once);

    assertEquals(once, twice);
}
```

This property fits when the contract actually requires idempotence. It does not replace examples for Unicode characters, whitespace, letter casing, or unsupported characters. The generator must produce strings within the input domain the normalizer commits to handling.

### Encoding and Decoding: Round Trip

If an encoder and decoder are designed as an inverse pair within the valid data domain, you can test:

```java
@Property
void decodingEncodedValueReturnsOriginal(@ForAll("validValues") String value) {
    assertEquals(value, decoder.decode(encoder.encode(value)));
}
```

This is a round-trip relationship. However, for encodings that normalize or are lossy by design, the property should reflect the canonical form rather than demanding verbatim recovery. Also keep example tests for special bytes, Unicode, empty strings, and reserved characters.

### Order Total: Independence from Line Order

If an order total is purely the sum of its lines and has no position-dependent rules, permuting the line list must not change the total. You can generate a list and compare the total before and after permutation. This property catches bugs where the implementation accidentally skips an element, depends on indices, or stops early.

## Combining Example-Based, Property-Based, and Model-Based Testing

These three approaches can complement one another:

| Approach | Description | When Useful |
|---|---|---|
| Example-based | Choose specific inputs and expected results. | Business rules, edge cases, regression tests. |
| Property-based | Generate many inputs and verify general rules. | Large data domains, invariants, relationships between operations. |
| Model-based | Compare the system against an independent model or state machine. | Multi-state workflows, complex state transitions, transactions. |

For instance, in an order lifecycle, an example-based test can check `PENDING -> CONFIRMED` upon successful payment. A property test can verify that every state transition preserves invariants, such as a canceled order never being confirmed again. Model-based testing can generate sequences of operations and compare the system's state against a simple independent model.

You do not need to apply all three to every module. Choose the approach that matches the nature of the behavior and maintenance cost.

## Property Tests Do Not Replace Example and Integration Tests

Property tests execute many inputs, but they do not automatically prove the oracle is correct. If a property is written wrongly, the test can pass for thousands of cases while validating an incorrect business rule. If the generator misses high-risk domains, a high iteration count will not help.

Unit-level property tests typically use in-memory data and do not directly verify:

- HTTP client configuration or serialization with a real partner.
- Database transactions, isolation levels, or locking.
- Schema compatibility between consumer and provider.
- Permissions, configuration, and resources in a production-like environment.
- External system side effects.

Therefore, retain the necessary integration tests and contract tests. Property tests can be used at the integration level if safe generators and an isolated environment exist, but never generate random load against production services.

## Integrating into CI and Controlling Runtime

Property tests can run many more cases than an ordinary unit test. Balance iteration count with feedback speed:

- Use a moderate number of tries during rapid development loops for fast feedback.
- Increase tries or expand the data domain in CI according to risk and available time.
- Pin or save the seed when reproducing a run.
- On failure, save the report, seed, and shrunk data.
- Separate heavy property tests or stress tests from the fast unit test suite if necessary.
- Do not rely on running more iterations to compensate for a weak generator or unclear property.

In jqwik, the number of tries can be configured on the annotation or at the framework level depending on the version in use. Use a shared project configuration rather than letting each test pick an arbitrary number. Tests with different execution costs can be grouped via tags or separate tasks.

A failing property test run must contain enough information to reproduce. Keep the seed, property name, counterexample data, and dependency versions in CI artifacts. Once the bug is fixed, add a regression example if the case has standalone significance, then continue keeping the general property to check other inputs.

## Common Mistakes

- **Using randomness without a property:** generating thousands of inputs and only checking that no exception is thrown. Define a meaningful rule before generating data.
- **Property repeating the implementation:** expected outcome computed with the same algorithm as production code. Use independent invariants or relations.
- **Using only properties and dropping business examples:** readers struggle to understand thresholds and key decisions. Keep concrete examples for core behavior.
- **Generator producing too much invalid data:** tests waste tries on rejected cases. Build generators for the valid domain or separate properties for validation.
- **Overusing assumptions:** most samples are discarded and useful coverage is low. Model the domain directly in the generator.
- **Omitting boundary values from generators or examples:** randomness may never hit the exact threshold. Write explicit tests at boundaries.
- **Ignoring shrunk counterexamples:** bugs may recur or become hard to investigate. Save the seed and turn important cases into regression tests.
- **Assuming every property is true:** a property may assume too much or mismatch policy. Verify against the oracle and business owner.
- **Using an overly wide domain causing out-of-scope overflow:** the generator produces values unsupported by the data type or contract. Pick an appropriate domain and numeric type.
- **Merely increasing try counts:** more runs cannot fix a poor generator or weak property. Improve data quality and rules.
- **Using property tests instead of integration tests:** fails to verify real protocols, transactions, or configuration. Add tests at required boundaries.

## Checklist for Designing a Combined Test Suite

- [ ] Requirements and oracles are clarified before writing tests.
- [ ] Concrete examples exist for the main flow, boundary cases, and invalid inputs.
- [ ] Each property expresses a meaningful general rule independent of the implementation.
- [ ] Input domains are clearly defined, including data type limits and object invariants.
- [ ] Generators produce valid data; they do not rely on assumptions to discard most samples.
- [ ] Key boundary values are covered by examples or deliberately prioritized by generators.
- [ ] Properties can detect incorrect results, not merely confirm no exception is thrown.
- [ ] Seeds and counterexamples are saved for reproduction on failure.
- [ ] Important failing cases are converted into regression examples.
- [ ] Property tests and example tests run together in appropriate pipeline stages.
- [ ] Integration/contract tests continue to guard boundaries not covered by unit property tests.
- [ ] Try counts and runtime fit TDD and CI feedback loops.

Combining example-based testing with property-based testing yields a test suite that both clearly expresses business decisions and broadly explores rules that must always hold. Concrete examples create readable anchors and guard boundaries; property tests uncover additional counterexamples across the data domain; shrinking narrows failures down into investigable cases. When oracles and generators are carefully designed, both approaches support the Red–Green–Refactor cycle with deeper feedback and higher confidence.
