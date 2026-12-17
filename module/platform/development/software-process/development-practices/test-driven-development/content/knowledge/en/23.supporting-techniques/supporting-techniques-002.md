# Turning Invariant Rules into Testable Properties

In the **Supporting Techniques** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, an invariant is a condition that must always hold true for every valid state or after every permitted operation. For example, an account balance is non-negative, an order total equals the sum of its line items, transferring money does not change the combined balance when there are no fees, or a normalized product code does not change when normalized again.

When writing only concrete example-based tests, teams typically verify a handful of pre-selected inputs. Those examples are vital for expressing requirements and checking boundaries, yet they can miss data combinations the test author did not anticipate. Turning an invariant into a property allows us to describe a relationship that must hold over an input domain, and then generate many inputs to search for counterexamples.

This technique is commonly known as property-based testing. It complements traditional example-based testing in TDD: concrete examples explain behavior; properties verify general rules across many automatically generated inputs.

## Distinguishing Invariants, Properties, and Example Tests

These three related concepts serve distinct roles:

- **Invariant:** a condition that must always hold true for a valid state in the business domain. For example: the quantity in an order line is always greater than 0.
- **Property:** a testable statement about behavior or the relationship between inputs and outputs. For example: adding a zero amount does not change the total.
- **Example-based test:** a fixed example with specific inputs and expected results. For example: 2 items priced at 15,000 VND have a total of 30,000 VND.

An invariant can be checked with an assertion on a single state. Property-based testing extends this by generating many states or inputs that satisfy the preconditions and checking the same rule across all of them.

| Testing Approach | Question | Example |
|---|---|---|
| Example testing | For this input, is the specific result right? | 2 × 15,000 = 30,000 |
| Invariant testing | Does the state always satisfy the domain condition? | Balance is non-negative |
| Property testing | Does this relationship hold across the entire valid input domain? | Adding 0 does not change the value |
| Boundary testing | What happens at the limit or just outside the limit? | Amount 0, negative numbers, maximum value |

Not every invariant needs a data-generation framework. If a rule has a very small domain, enumerated examples may suffice. Property-based testing is valuable when the input domain is large, involves many combinations, or exhibits general relationships you want to verify across many values.

## Start from Business Rules, Not from the Framework

Before writing a property, state the rule in domain language. A good property answers three questions:

1. **Which inputs are considered valid?** Define preconditions, limits, and initial state.
2. **What must always hold true?** State the outcome, relationship, or invariant to protect.
3. **Which conditions are out of scope?** Specify rejected cases, arithmetic limits, or rule exceptions.

For instance, the statement "a transfer must preserve the total balance" is imprecise if the system has fees, exchange rates, or rounding. You must add conditions: transferring between two accounts in the same currency, with no fees, for a valid transaction that does not exceed the source balance. Without defining preconditions, a property might hold under an assumed model while failing against the actual product.

A clearer formulation:

> Given two accounts in the same currency and a valid fee-free transaction, the sum of the two account balances after the transaction equals the sum of their balances before the transaction.

This statement can be translated directly into a test. Cases involving different currencies, transaction fees, or amounts exceeding the balance require separate properties or example tests.

## Categorizing Common Property Patterns

Several property patterns apply across many business domains:

| Property Pattern | Meaning | Example |
|---|---|---|
| State invariant | State always satisfies a condition | Balance is non-negative |
| Identity | Operating with a neutral value does not change the result | Adding 0 does not change an amount |
| Commutativity | Swapping operand order does not change the result | A + B = B + A |
| Associativity | Grouping of operations does not change the result | (A + B) + C = A + (B + C) |
| Idempotence | Repeating an operation does not change the result after the first call | Normalizing twice equals normalizing once |
| Conservation | A quantity remains unchanged after an operation | Combined balance before and after a transfer |
| Monotonicity | As input increases in one direction, output is non-decreasing or non-increasing | Increasing quantity does not decrease total price |
| Invertibility or round-trip | Transforming and transforming back restores the value under stated conditions | Encoding then decoding returns the original data |
| Order invariance | Permuting inputs does not change the result | Order total does not depend on line item order |
| Consistency across implementations | Two ways of expressing the same contract yield equivalent results | Total from line items equals total calculated from details |

Do not apply algebraic properties mechanically. For example, floating-point numbers may not be strictly associative due to representation error. Integer division with rounding can also break certain properties. Verify the exact semantics required by the business domain.

## Example: Turning Money Invariants into Properties

Suppose the system represents money in its smallest unit, such as dong or cents, as an integer. The `Money` object forbids negative values. Addition must detect overflow rather than silently wrapping around.

~~~java
record Money(long minorUnits) {
    Money {
        if (minorUnits < 0) {
            throw new IllegalArgumentException(
                "money must be non-negative"
            );
        }
    }

    Money plus(Money other) {
        return new Money(
            Math.addExact(minorUnits, other.minorUnits)
        );
    }

    static Money zero() {
        return new Money(0);
    }
}
~~~

Some rules that can be tested:

- `Money` values are always non-negative.
- Adding zero money does not change the amount.
- Addition is commutative.
- Addition is associative within the non-overflowing domain.
- Adding two valid amounts never produces a negative value.
- Values exceeding the `long` range must raise an arithmetic error rather than producing an incorrect result.

Property-based testing with jqwik can generate many valid values:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MoneyProperties {
    @Provide
    Arbitrary<Money> amounts() {
        return Arbitraries.longs()
            .between(0, 1_000_000)
            .map(Money::new);
    }

    @Property(tries = 500)
    void zeroIsTheAdditiveIdentity(
        @ForAll("amounts") Money amount
    ) {
        assertEquals(
            amount,
            amount.plus(Money.zero())
        );
    }

    @Property(tries = 500)
    void additionIsCommutative(
        @ForAll("amounts") Money left,
        @ForAll("amounts") Money right
    ) {
        assertEquals(
            left.plus(right),
            right.plus(left)
        );
    }

    @Property(tries = 500)
    void additionIsAssociative(
        @ForAll("amounts") Money first,
        @ForAll("amounts") Money second,
        @ForAll("amounts") Money third
    ) {
        assertEquals(
            first.plus(second).plus(third),
            first.plus(second.plus(third))
        );
    }
}
~~~

The generator only produces numbers from 0 to 1,000,000, so the sum of up to three values stays safely within the `long` range. This is an intentional choice: the addition properties above describe addition within the non-overflowing domain. Overflow is a separate contract and needs example tests:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class MoneyBoundaryTest {
    @Test
    void rejectsAdditionThatOverflowsLong() {
        Money largest = new Money(Long.MAX_VALUE);
        Money one = new Money(1);

        assertThrows(
            ArithmeticException.class,
            () -> largest.plus(one)
        );
    }

    @Test
    void rejectsNegativeAmount() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new Money(-1)
        );
    }
}
~~~

Both kinds of tests complement each other. Properties check rules across many common values; example tests lock down behavior at special boundaries. Do not narrow the generator so much that you avoid all difficult data and forget to verify critical limits.

## Properties Need Proper Preconditions and Generation Domains

The generator determines which inputs are fed into the property. If the generator produces invalid data, tests may fail due to precondition violations rather than bugs in the behavior under test.

There are two ways to handle this:

- Build a generator that only produces domain-valid data.
- Use assumptions to filter out inputs that violate preconditions, while ensuring you do not discard so many samples that too few values are tested.

For example, a transfer property applies only when the transfer amount is greater than 0 and does not exceed the source balance. The generator can generate the amount first, generate the remaining balance, and construct the source balance as their sum:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

record TransferCase(
    long sourceBalance,
    long targetBalance,
    long amount
) {}

record TransferResult(long sourceBalance, long targetBalance) {}

interface TransferService {
    TransferResult transfer(
        long sourceBalance,
        long targetBalance,
        long amount
    );
}

final class TransferServiceImpl implements TransferService {
    @Override
    public TransferResult transfer(
        long sourceBalance,
        long targetBalance,
        long amount
    ) {
        if (sourceBalance < 0 || targetBalance < 0
                || amount <= 0 || amount > sourceBalance) {
            throw new IllegalArgumentException("invalid transfer");
        }

        return new TransferResult(
            sourceBalance - amount,
            Math.addExact(targetBalance, amount)
        );
    }
}

class TransferProperties {
    private final TransferService transferService = new TransferServiceImpl();

    @Provide
    Arbitrary<TransferCase> validTransfers() {
        Arbitrary<Long> amounts =
            Arbitraries.longs().between(1, 1_000_000);
        Arbitrary<Long> remaining =
            Arbitraries.longs().between(0, 1_000_000);
        Arbitrary<Long> targets =
            Arbitraries.longs().between(0, 1_000_000);

        return Combinators.combine(amounts, remaining, targets)
            .as((amount, left, target) ->
                new TransferCase(amount + left, target, amount)
            );
    }

    @Property(tries = 500)
    void transferPreservesCombinedBalance(
        @ForAll("validTransfers") TransferCase sample
    ) {
        TransferResult result = transferService.transfer(
            sample.sourceBalance(),
            sample.targetBalance(),
            sample.amount()
        );

        long before =
            sample.sourceBalance() + sample.targetBalance();
        long after =
            result.sourceBalance() + result.targetBalance();

        assertEquals(before, after);
        assertEquals(
            sample.sourceBalance() - sample.amount(),
            result.sourceBalance()
        );
        assertEquals(
            sample.targetBalance() + sample.amount(),
            result.targetBalance()
        );
    }
}
~~~

This example assumes no fees, no currency conversion, and balances within a safe range. In a real system, you might also need to verify transaction permissions, closed accounts, transfer limits, fees, and atomicity. Each of those conditions is a separate contract and should not be crammed into a single unreadable property.

If a generator uses addition to construct `sourceBalance`, ensure the generation limits cannot overflow. Generators are also code that must be reviewed and tested; a faulty generator can cause a property to skip critical data regions.

## Idempotence: Example with SKU Normalization

A normalization operation should usually be idempotent: after normalizing once, normalizing again does not change the result.

Suppose a product SKU is trimmed of leading and trailing whitespace and converted to uppercase using a locale-independent rule:

~~~java
import java.util.Locale;

final class SkuNormalizer {
    String normalize(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("sku is required");
        }

        String normalized = raw.strip().toUpperCase(Locale.ROOT);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }

        return normalized;
    }
}
~~~

Property:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SkuNormalizerProperties {
    private final SkuNormalizer normalizer = new SkuNormalizer();

    @Provide
    Arbitrary<String> nonBlankSkus() {
        return Arbitraries.strings()
            .ofMinLength(1)
            .ofMaxLength(30)
            .filter(value -> !value.isBlank());
    }

    @Property(tries = 500)
    void normalizationIsIdempotent(
        @ForAll("nonBlankSkus") String raw
    ) {
        String once = normalizer.normalize(raw);
        String twice = normalizer.normalize(once);

        assertEquals(once, twice);
    }
}
~~~

jqwik generates non-null strings; empty or whitespace-only strings are rejected under the current contract. Therefore, add example tests for rejected inputs:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class SkuNormalizerBoundaryTest {
    private final SkuNormalizer normalizer = new SkuNormalizer();

    @Test
    void rejectsBlankSku() {
        assertThrows(
            IllegalArgumentException.class,
            () -> normalizer.normalize("   ")
        );
    }

    @Test
    void rejectsNullSku() {
        assertThrows(
            IllegalArgumentException.class,
            () -> normalizer.normalize(null)
        );
    }
}
~~~

An idempotence property does not prove every code is valid or satisfies categorization rules. It only verifies one specific relationship. If an SKU must also obey length, prefix, or character-set constraints, separate properties and example tests are needed for those constraints.

## Order Invariance and Input Transformations

Many aggregate calculations should not depend on element order. For example, the total value of order lines does not change when the list of lines is reordered.

You can write a property by transforming the input:

~~~java
@Property
void orderTotalDoesNotDependOnLineOrder(
    @ForAll("validOrderLines") List<OrderLine> lines
) {
    List<OrderLine> reversed = new ArrayList<>(lines);
    Collections.reverse(reversed);

    assertEquals(
        calculator.total(lines),
        calculator.total(reversed)
    );
}
~~~

The `validOrderLines` generator must produce non-null lists with positive quantities and unit prices within a non-overflowing range. If the order total involves line-level rounding or discount allocation rules, ordering may affect the outcome; in that case, this property holds only if the business contract confirms order-independent calculation.

Other useful transformation relationships include:

- Adding a line item with value 0 does not change the total if the domain permits zero-value lines.
- Sorting the list by code does not change the total.
- Filtering out irrelevant elements does not change the result of a calculation on the remaining items.
- Encoding and then decoding restores the original data if the format supports round-tripping.
- Normalizing and normalizing again preserves the result.
- Splitting a dataset into two parts, computing each separately, and combining the results must match computing over the whole dataset if the aggregation is associative.

These relationships allow checking behavior without knowing a separate expected value in advance for every input.

## Metamorphic Testing When an Independent Expected Value Is Hard to Obtain

Sometimes it is not easy to determine the exact correct result for a complex input. Metamorphic testing checks the relationship between multiple runs whose inputs are transformed according to a known rule.

For example, a product-list transformer might take a list and return a normalized list. If the input is permuted, the output after sorting by key must still be equivalent. If a duplicate element is added, the resulting element count should increase or remain unchanged according to the exact deduplication rule.

A metamorphic relation must have a business basis. Do not assume every transformation preserves the result. For example, reordering transactions can change intermediate balances or outcomes if there are per-step balance limits, even though the final arithmetic sum would be the same.

When using metamorphic testing:

1. Choose a valid input.
2. Define a meaningful input transformation.
3. State the relationship between the original output and the transformed output.
4. Check that relationship across many generated inputs.
5. Add concrete examples to clarify exceptions.

## Shrinking Helps Find Understandable Counterexamples

When a property fails, the generated data can be very large or complex. Shrinking is the process by which the framework finds a smaller input that still causes the property to fail.

For example, a property checking that order total is order-independent fails on a 30-line list. Shrinking might reduce the list to 2 lines with small values, revealing that the root cause is rounding or overflow on a specific combination.

A small counterexample typically helps you:

- Understand the condition under which the bug appears.
- Write a clear example-based regression test.
- Identify whether the property is missing a precondition.
- Distinguish a production bug from a faulty generator.
- Create a concrete Red case before fixing the implementation.

Never ignore a counterexample just because rerunning the test does not fail. Save the input, seed, or replay token provided by the framework, and turn the root cause into a regression test when appropriate.

## Determinism and Reproducibility

Property-based testing generates data automatically, yet tests must be reproducible when they fail. Frameworks usually provide a seed or replay token in the failure report. When a run finds a counterexample:

- Save the seed/replay token along with the test version and environment.
- Rerun the exact failing case to confirm.
- Check whether the generator produced the intended data domain.
- Convert the minimal counterexample into an example test if it represents a significant bug.
- Do not repeatedly change the seed to avoid seeing the failure.

Using a fixed seed for a test aids reproducibility, though always running a single seed reduces data diversity. You can let the framework pick a new seed on normal runs and save the seed from a failing run for replay. If CI requires full determinism, configure an explicit seed using the framework's mechanism and record it in the logs.

## Combining Property-Based Tests with Red–Green–Refactor

Property-based testing still follows TDD. The main difference is that the test describes a general rule rather than a single input.

A useful sequence:

1. **Read the requirement and identify invariants:** state the condition that must hold in domain language.
2. **Define preconditions:** describe valid states and inputs.
3. **Write the property before the implementation:** use a name expressing the rule and clear assertions.
4. **Build purposeful generators:** cover the valid domain and important partitions.
5. **Run to observe Red:** verify the property can detect a bug or missing behavior.
6. **Implement minimally:** satisfy the property without breaking existing contracts.
7. **Refactor:** simplify the logic and generators while keeping the property green.
8. **Add example tests:** lock down boundaries, discovered bugs, and easy-to-read business cases.
9. **Rerun with more data:** observe counterexamples, runtime, and reproducibility.

Properties do not have to replace all examples. A test named "forbids negative balance after transaction" can complement a property that conserves total balance. Example tests are often easier to read for concrete rules and keep failure reports close to business language.

## Designing High-Quality Generators

A generator does not just produce random data. It embodies domain knowledge and determines which parts of the input space get tested.

A good generator should:

- Generate data valid under the property's preconditions.
- Cover important partitions, not only average-case data.
- Produce enough values near boundaries such as 0, 1, maximum limits, and values adjacent to thresholds.
- Avoid creating too much meaningless data that the framework has to discard.
- Keep size and structure small enough for shrinking to be effective.
- Be named in domain terms, such as `validOrders` or `positiveBalances`.
- Be reproducible when saving seeds or replay data.

You can create separate generators for different data kinds instead of using a single generator for every property. For instance, `positiveQuantity` should not generate 0 or negative numbers if the property assumes valid quantities; however, another generator should produce both 0 and negative numbers to test rejection behavior.

Do not let generators filter out all boundary values. If all values sit in the middle of the domain, a property could run thousands of times without ever exercising a critical boundary.

## When Is Property-Based Testing Not Appropriate?

Property-based testing is not mandatory for every problem.

It may offer little benefit when:

- The input domain is very small and can be exhaustively enumerated.
- Behavior is specified by a few concrete examples with no clear general relationship.
- Generating valid data is overly complex relative to the value gained.
- Expected outcomes must be judged by humans or external data sources.
- The property is stated vaguely and preconditions cannot be defined.
- The framework or generator makes the test far harder to read than ordinary examples.

In such cases, use example-based tests, table-driven tests, or parameterized tests. You can combine techniques when the data domain is large enough yet certain special business examples still need to be kept separately.

## Avoiding Faulty or Overly Weak Properties

A property can pass repeatedly without protecting the contract. Warning signs:

- **Tautology:** the expected value is computed using the very method under test.
- **Overly broad property:** ignores conditions such as fees, rounding, or currency.
- **Overly narrow generator:** generates only easy data and never touches edge cases.
- **Weak assertion:** checks only that the result is non-null or non-negative when the contract requires something stricter.
- **Inaccurate arithmetic:** assumes floating-point numbers have exact associativity.
- **Missing error behavior:** the property tests only valid inputs and ignores rejected data.
- **Too many assumptions:** the framework discards so many samples that very few useful checks actually run.
- **Not saving counterexamples:** failures are hard to reproduce after CI finishes.

Read a property as a sentence in a business contract. If someone else cannot explain which rule it protects, rewrite it before trusting the results.

## Organizing Property Tests in JUnit and CI

jqwik integrates with the JUnit Platform, so it can run alongside the JUnit 5 test suite once dependencies are configured appropriately. In Gradle, add the jqwik test dependency using a version compatible with the project's JUnit Platform:

~~~groovy
dependencies {
    testImplementation("net.jqwik:jqwik:<project-compatible-version>")
}
~~~

You can group property tests by execution time or generator cost. For example:

- Fast properties with a few hundred tries run in the regular test loop.
- More expensive properties run in full CI or on a nightly schedule.
- Example-based regression tests for known counterexamples always run in the fast loop.

Do not relegate property tests solely to nightly builds if they guard critical invariants in code the team changes frequently. Core properties should remain in a feedback loop fast enough to catch defects close to the change.

When a property fails in CI, the report should preserve the property name, seed/replay token, shrunk data, code version, and environment. This information lets developers rerun the exact failure instead of guessing.

## Process for Turning an Invariant into a Property

You can follow this short process for each rule:

1. Write the invariant as an unambiguous sentence.
2. Identify valid states and inputs.
3. Choose the appropriate property pattern: conservation, idempotence, commutativity, monotonicity, round-trip, or metamorphic relation.
4. Build a named generator with clear bounds.
5. Write the test with assertions that accurately reflect the contract.
6. Run Red and confirm the property can detect deviations.
7. Implement or fix the minimal logic to reach Green.
8. Refactor both the implementation and the generator.
9. Add examples for boundaries, errors, and discovered counterexamples.
10. Save the seed/replay token and place the property in the right CI stage.

## Pre-Completion Review Checklist

- The invariant is stated clearly in business language.
- Preconditions and valid input domains are defined.
- The property tests a specific rule, not a vague assertion.
- The generator produces diverse data and covers boundary regions.
- The generator does not discard too many samples via assumptions.
- Expected values or comparison relations are independent of the implementation under test.
- Arithmetic operations and limits match the data domain.
- Example tests exist for edge cases and rejected data.
- Shrinking produces counterexamples small enough to investigate.
- Seed/replay data is saved on failure.
- Property tests run in a feedback loop appropriate to their cost.
- CI records enough information to reproduce failures.
- Properties and generators remain readable and maintainable after refactoring.

Turning invariants into properties elevates testing from a few fixed examples to relationships verifiable across many inputs. Start from business rules, define preconditions, build suitable generators, and write properties before modifying the implementation. Combining property-based testing with boundary examples, shrinking, and replay capability enables the Red–Green–Refactor loop to discover valuable counterexamples, preserve determinism, and protect critical system rules.
