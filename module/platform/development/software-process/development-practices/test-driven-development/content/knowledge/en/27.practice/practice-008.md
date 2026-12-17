# Using Properties and Mutations to Find Gaps in a Test Suite

A test suite can be green and still miss important bugs. Tests might only check a few familiar examples, omit boundary values, or have assertions so weak that a faulty code change still fails to break any test. Two techniques that provide deeper evaluation of a test suite's fault-detection capability are **property-based testing** and **mutation testing**.

Property-based testing checks general rules across many automatically generated inputs. Instead of only saying "given input 10, the result is 20", we state a property such as "sorting a list twice yields the same result as sorting it once" or "normalizing an already normalized value leaves it unchanged". When an input falsifies a property, the framework usually tries to shrink that input into an understandable counterexample.

Mutation testing evaluates whether tests detect intentional faulty changes in code. A tool creates small variants of the implementation, such as changing boundary conditions, replacing addition with subtraction, or removing a processing branch. If tests remain green with a faulty variant, the test suite may lack assertions or input cases to distinguish right behavior from wrong behavior.

These two techniques complement TDD. Property-based testing helps expand the input space and express invariants; mutation testing evaluates the discriminative power of assertions. They do not replace concrete examples, integration tests, or understanding business requirements. The goal is to find where the test suite is not yet sensitive enough to catch meaningful discrepancies.

## 1. Identifying Gaps in a Test Suite

A test suite can have many tests and high coverage yet still miss bugs. Common reasons include:

- Tests use only typical data and omit boundary values.
- Tests call methods without asserting meaningful results.
- Assertions only check that an object is non-null or a list is non-empty.
- Tests verify implementation details rather than observable behavior.
- Rare conditional branches have no triggering data.
- Test doubles always return favorable outcomes, leaving error paths untested.
- A test checks only a single example while the rule applies to an entire input domain.
- Tests rely on fixtures or data that mask bugs.

For example, a discount policy applies 10% when the total reaches 500,000 VND or more. If tests only check a total of 1,000,000 VND, the implementation could mistakenly use greater-than instead of greater-than-or-equal and tests would still pass. The gap lies right at the threshold value.

Two helpful questions when reviewing a suite:

1. **Are there enough representative inputs to explore behavior?** This is where property-based testing and generators help.
2. **If the implementation is slightly broken, do tests fail?** This is where mutation testing provides evidence.

## 2. What Is Property-Based Testing?

Property-based testing describes a rule that must hold across many inputs within a defined domain. The framework generates data via generators, invokes the test repeatedly, and checks the property on each run.

For example, for a list-sorting function, properties can include:

- The result is in non-decreasing order.
- The result contains the exact original elements.
- Sorting an already sorted list does not change it.
- Sorting twice produces the same result as sorting once.

For a data codec, a property might be that decoding freshly encoded data restores the original value. For monetary business logic, a property might be that the discount amount is non-negative and never exceeds the subtotal.

The difference from example-based tests is that we describe what must hold instead of enumerating every concrete outcome. Concrete examples remain important for expressing named business scenarios, especially boundaries and errors. Property-based testing expands input exploration beyond examples thought of manually.

## 3. What Makes a Good Property?

A useful property needs to be clear, verifiable, and derived from a domain contract or invariant.

Common property patterns:

| Property Type | Question | Example |
|---|---|---|
| Invariant | What must always be true? | Balance is non-negative if business rules forbid negative balances. |
| Preservation | What must remain unchanged? | Sorting neither drops nor duplicates elements. |
| Round-trip | Does encoding then decoding restore data? | decode(encode(value)) equals value. |
| Idempotence | Does repeating an operation cause further change? | normalize(normalize(x)) equals normalize(x). |
| Monotonicity | As input increases, does output follow the expected direction? | Total fee does not decrease as quantity grows, within the applicable domain. |
| Relation between operations | Do two equivalent ways of computing yield the same result? | Sum by group equals sum of the whole dataset. |
| Domain bounds | Does the result stay within valid limits? | Discount amount lies between 0 and subtotal. |

Not every property holds for every domain. For example, total cost may not be monotonic if there is a free-shipping threshold or volume discount. Before writing tests, define the input domain and exception conditions.

Avoid writing overly trivial properties such as "the result is an integer" if that does not help detect real bugs. A good property distinguishes a right implementation from plausible faulty implementations.

## 4. Choosing the Input Domain and Building Generators

Generators determine what kinds of data the framework tries. If a generator only produces small positive integers, it can miss negative numbers, large numbers, empty values, null, or values right near limits.

A quality generator should:

- Reflect the valid data domain per the contract.
- Focus on boundary values and high-risk input groups.
- Include typical data to verify common behavior.
- Generate complex structures such as empty lists, single-element lists, duplicate elements, and long data.
- Avoid generating too much invalid data if the test only checks valid rules.
- Record the seed or counterexample data so failures are reproducible.
- Shrink failing inputs into simpler examples if the framework supports shrinking.

Do not use a single generator for every property. Properties about valid data need valid generators; properties about validation need generators intentionally producing invalid data. If filtering discards most generated data, tests become slow and input distributions become skewed. It is better to build well-structured generators from the start.

## 5. Using jqwik with JUnit 5

In the Java ecosystem, jqwik is a property-based testing framework integrated with the JUnit Platform. Tests are written with annotations such as Property, ForAll, and Provide. Generators can use constraint annotations or return Arbitrary.

For example, verifying that reversing a list twice returns the original list:

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ListPropertiesTest {

    @Property
    void reversingTwiceReturnsOriginal(@ForAll List<Integer> values) {
        List<Integer> reversed = new ArrayList<>(values);
        Collections.reverse(reversed);

        Collections.reverse(reversed);

        assertEquals(values, reversed);
    }
}
~~~

The framework generates many different lists, including empty lists, single-element lists, and lists with duplicate elements depending on default generators. When an error occurs, jqwik tries to shrink the data to present a simple counterexample.

This example works well because list reversal is a transformation verifiable through a general relation. If an implementation accidentally drops elements or alters order wrongly, the property can catch the bug across many inputs.

## 6. Writing Property Tests for Business Rules

Suppose a discount policy uses integer cents to avoid floating-point errors. Totals of 500,000 cents or more receive a 10% discount, rounded down in cents. Illustrative function:

~~~java
final class DiscountPolicy {

    static int discountCents(int subtotalCents) {
        if (subtotalCents < 500_000) {
            return 0;
        }
        return subtotalCents / 10;
    }
}
~~~

We can verify several independent properties:

- For non-negative totals, the discount is non-negative.
- The discount never exceeds the subtotal.
- Below the threshold, there is no discount.
- At and above the threshold, the discount equals 10% per the defined rounding rule.

With jqwik:

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.constraints.IntRange;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DiscountPolicyPropertiesTest {

    @Property
    void discountIsNeverNegative(
            @ForAll @IntRange(min = 0, max = 2_000_000) int subtotal) {
        int discount = DiscountPolicy.discountCents(subtotal);

        assertTrue(discount >= 0);
    }

    @Property
    void discountNeverExceedsSubtotal(
            @ForAll @IntRange(min = 0, max = 2_000_000) int subtotal) {
        int discount = DiscountPolicy.discountCents(subtotal);

        assertTrue(discount <= subtotal);
    }

    @Property
    void noDiscountBelowThreshold(
            @ForAll @IntRange(min = 0, max = 499_999) int subtotal) {
        assertEquals(0, DiscountPolicy.discountCents(subtotal));
    }

    @Property
    void appliesTenPercentAtOrAboveThreshold(
            @ForAll @IntRange(min = 500_000, max = 2_000_000) int subtotal) {
        assertEquals(subtotal / 10, DiscountPolicy.discountCents(subtotal));
    }
}
~~~

These properties verify many values across the chosen domain. Concrete tests should still verify the policy right at the 500,000-cent threshold and immediately below it. Property tests do not replace named examples; they add breadth across the input domain.

When writing properties, derive expected values from the specification or an independent reference model. Reusing the implementation's own logic to generate expected values can repeat the same bug and fail to detect discrepancies.

## 7. Testing Relations Instead of Single Values Alone

Some rules are easier to express through relations across multiple function calls. For example:

- Normalizing twice is equivalent to normalizing once.
- Adding an element and then removing that same element restores the original list.
- Encoding then decoding restores data.
- Paginating and concatenating pages in order reconstructs the result set.
- Computing the overall sum equals the sum of disjoint groups.
- Applying the same transformation to identical inputs gives identical outputs if the function is defined as pure.

Round-trip example for a codec:

~~~java
@Property
void decodingEncodedValueRestoresOriginal(
        @ForAll String original) {
    byte[] encoded = codec.encode(original);

    String decoded = codec.decode(encoded);

    assertEquals(original, decoded);
}
~~~

This property is useful if the codec is required to support all valid Unicode strings. If the codec only supports a subset of characters, the generator must accurately reflect that limit. Otherwise, the test will fail on out-of-contract data and produce a false signal.

## 8. Shrinking Helps Find Small Counterexamples

When a property fails on large data, the framework can try reducing input complexity to find the smallest case that still falsifies the property. This process is called shrinking.

For example, a bug only occurs in a list containing negative and duplicate elements. The initial generator might produce a 40-element list. After shrinking, the counterexample might be just:

~~~text
[-1, -1]
~~~

A small counterexample helps developers understand the triggering condition, write a clear example test, and fix the implementation more easily.

Shrinking does not always find the absolute minimal counterexample. Outcomes depend on generator structure and the framework's shrinking strategy. If a generator constructs complex data manually or filters heavily, shrinking may struggle to simplify data. Hence, design generators with clear structure and bounds.

When a property fails, save the seed, counterexample input, and relevant code version. After fixing, consider adding a named example test for that counterexample if it represents an important business scenario.

## 9. Controlling Determinism and Reproducibility

Property-based testing often uses random data generation or strategies exploring many values. That does not mean tests are allowed to be irreproducible.

When a property fails:

- Save the seed and counterexample details provided by the framework.
- Rerun with the same seed to confirm the bug.
- Ensure the test does not depend on networks, real-time clocks, or shared state.
- If the test uses a custom random generator, inject the seed or a controllable random source.
- Do not change the generator after logging a counterexample without updating how to reproduce it.
- Keep fixtures small and independent so failures do not depend on test order.

A property test should yield the same outcome given the same implementation, data, and seed. If results vary due to external APIs or global state, isolate those dependencies or move that verification to an integration layer with a controlled environment.

## 10. What Is Mutation Testing?

Mutation testing evaluates how well tests detect faulty changes in the implementation. A mutation tool creates modified versions of the source code, called mutants, and runs tests to see if tests fail.

Common mutation operators:

- Changing comparison operators, e.g. less-than to less-than-or-equal.
- Changing addition to subtraction or multiplication.
- Replacing true with false.
- Removing a method call.
- Replacing a return value with a default value.
- Deleting a conditional branch or altering conditions.
- Changing constant values.
- Altering null or emptiness checks.

A mutant is a hypothetical change used to probe test strength, not an actual bug claimed to exist in production. If tests stay green against a mutant, we have evidence that the test suite does not yet distinguish the original implementation from that variant.

## 11. Common Outcomes When Running Mutation Testing

A mutation tool may classify results as follows:

| Outcome | Meaning | How to Review |
|---|---|---|
| Killed | At least one test failed when the mutant ran. | Tests caught that faulty variant. |
| Survived | Tests stayed green with the mutant. | Check if assertions or triggering inputs are missing. |
| No coverage | No test executed the mutated code. | Add tests covering the related behavior if that behavior needs protection. |
| Timed out | The mutant caused tests to exceed the time limit. | Verify whether infinite loops or slow behavior are detected properly. |
| Run error | Could not evaluate the mutant due to execution or configuration errors. | Investigate environment, build, or tool compatibility. |
| Equivalent mutant | Code change does not alter observable behavior within the relevant domain. | Do not try to write tests to distinguish two equivalent implementations. |

Status names and aggregation formulas may differ across tools. Read detailed reports instead of looking at a single summary number.

## 12. Mutant Examples for the Discount Policy

Given the implementation:

~~~java
if (subtotalCents < 500_000) {
    return 0;
}
return subtotalCents / 10;
~~~

A tool might generate mutants such as:

| Original Implementation | Illustrative Mutant | Needed Test Case |
|---|---|---|
| less than 500,000 | less than or equal to 500,000 | Subtotal equal to the threshold. |
| divided by 10 | divided by 100 | Subtotal above threshold with exact expected value. |
| Returns 0 below threshold | Returns one-tenth below threshold | Subtotal below threshold. |
| Threshold 500,000 | Threshold 50,000 | A value between the two thresholds. |
| Returns calculated result | Returns 0 | A test asserting the discount at or above threshold. |

A test checking only a very large input may miss a mutant changing the condition right at the threshold. A boundary test has stronger discriminative power because it targets where two conditions yield different results.

Property tests for domains below the threshold and at/above the threshold can also kill the corresponding mutants. However, do not assume that having property tests kills every mutant; read the mutation report to find actual gaps.

## 13. Using PIT to Run Mutation Testing for Java

PIT is a popular mutation testing tool for Java. It integrates with build tools and JUnit, generates mutants, identifies which tests execute the relevant code, and runs the matching tests.

With Gradle, the project needs the PIT plugin and appropriate options configured. Once configured, the typical command is:

~~~bash
./gradlew pitest
~~~

With Maven, once the PIT Maven plugin is declared:

~~~bash
mvn org.pitest:pitest-maven:mutationCoverage
~~~

Task names and configuration depend on plugin versions and the project build. HTML reports are typically generated in the module's PIT report directory. Check the path reported by build output rather than assuming every project shares the exact same layout.

PIT can run slower than regular unit tests because it prepares many mutants and runs tests repeatedly. Start with a package or class holding critical logic, then expand scope once the pipeline and runtime are understood.

## 14. Interpreting the Mutation Score Properly

Mutation score is usually understood as the percentage of killed mutants out of evaluable mutants, though the denominator and handling of special statuses depend on the tool. One common interpretation is:

~~~text
Mutation score = Killed / (Killed + Survived) * 100%
~~~

Do not compute the score manually by mixing statuses if the tool already defines its own calculation. No coverage, timeout, run error, and equivalent mutants may be reported separately or handled differently.

Mutation score is not the percentage of correct code, nor the probability that the system is bug-free. It indicates how many variants in the tool-generated mutant set the test suite caught. A high score does not prove requirements were understood properly, and a low score does not automatically mean the product has many bugs.

Do not impose a single threshold across all projects. Track trends within the same module, examine surviving mutants in critical logic, and weigh the cost of adding valuable tests. The goal is improving detection of meaningful bugs, not maximizing a metric at all costs.

## 15. Investigating Surviving Mutants

When a mutant survives, ask:

1. Which tests can execute the modified code?
2. Do current inputs traverse the mutated branch?
3. Does the mutant's output differ from the original implementation in observable outputs?
4. Do tests have strong enough assertions to tell the two outputs apart?
5. Is the mutant behaviorally equivalent within the valid input domain?
6. Should an example test, property test, or integration test be added?

For instance, a mutant changing less-than to less-than-or-equal survives. That suggests tests do not use the exact threshold value or do not assert the result at the threshold. Adding a boundary test can close the gap.

If a mutant survives because no test executes that code, assess whether that code belongs to behavior needing protection. Not every line of code requires an isolated test, but important logic should not sit outside test verification.

## 16. Distinguishing Equivalent Mutants from Real Test Gaps

Not every surviving mutant indicates a missing test. Some variants do not alter observable behavior within the valid input domain. These are equivalent mutants.

For example, if the contract guarantees inputs are always non-negative, altering an expression handling negative numbers unreachable through the public API may create no difference within the valid domain. If no valid input separates the mutant from the original implementation, adding tests just to kill the mutant couples the suite to details outside the contract.

How to evaluate:

- Identify the valid input domain according to requirements.
- Identify observable outputs and side effects.
- Look for a valid input that makes the two versions differ.
- If one exists, add a test targeting that difference.
- If none exists, record the equivalent mutant per tool/project workflow.
- Do not change requirements or invent out-of-contract data solely to boost mutation score.

Determining equivalence can sometimes be hard and require manual review. Do not rush to mark a mutant as equivalent merely because you have not found a test yet. Understand the mutation operator and related behavior domain first.

## 17. Combining Property-Based Testing and Mutation Testing

The two techniques answer two different questions:

| Technique | Core Question | Evidence Produced |
|---|---|---|
| Property-based testing | Does the rule hold across many inputs in the chosen domain? | Property runs and counterexamples upon failure. |
| Mutation testing | Do tests catch specific faulty changes in the implementation? | List of killed, survived, or unevaluated mutants. |
| Example-based testing | Do important business scenarios behave as required? | Named assertions with clear expected values. |
| Coverage | Which parts of code were executed by tests? | Line/branch execution reports. |

A property can run hundreds of inputs yet remain weak if it only checks that the result is non-null. Mutation testing can reveal that a mutant changing the result still survives. Conversely, mutation testing might generate a small set of mutants without exploring broad input data; property testing can uncover counterexamples outside cases thought of manually.

Combine them as follows:

1. Use example tests to express key business scenarios.
2. Use property tests to describe invariants over input domains.
3. Run the unit suite to confirm a green baseline.
4. Run mutation testing to uncover faulty changes that slip through.
5. Analyze surviving mutants and add valuable tests.
6. Rerun both the test suite and mutation report to confirm improvement.

## 18. TDD with Properties and Mutations

Property-based testing can participate directly inside the TDD loop. Instead of writing only one example, developers can state a property that must hold for an entire data domain. The test must fail because the implementation does not yet satisfy the rule; then implement minimally and refactor.

Mutation testing is typically used after a set of tests is green to evaluate their sensitivity. When a mutant survives, that is a signal to go back and add tests or strengthen assertions. TDD and mutation analysis form an iterative learning loop:

1. Define behavior and input domain.
2. Write an example test or property test.
3. Run Red and confirm the reason.
4. Write minimal code to reach Green.
5. Refactor and keep tests green.
6. Run mutation testing over an appropriate scope.
7. Review surviving mutants and decide whether a real gap exists.
8. Add meaningful tests and repeat.

There is no need to run PIT after every single line of code. Run unit/property tests frequently during development; run mutation analysis at appropriate checkpoints such as pre-merge, on a schedule, or on high-risk modules.

## 19. Choosing Generator Strategies for Complex Data

For domain objects with multiple fields, generators must produce both valid data and boundary variants. For example, a transaction with amount, currency, status, and timestamp:

- Amount equal to 0, minimum valid, maximum, and intermediate values.
- Valid and invalid currency codes.
- Allowed and disallowed state transitions.
- Timestamps before/after key cutoffs.
- Compatible field combinations and invariant-violating combinations.

Do not generate arbitrary combinations unconstrained. Define domain constraints and use structured generators to produce meaningful data. For example, if `REFUNDED` status requires the transaction to have been `CAPTURED`, the valid generator must build a state history following that rule.

Two groups can be separated:

- Valid generators to test invariants and normal behavior.
- Invalid generators to test validation, errors, and rejection of bad data.

If an invalid generator produces data broken in multiple ways at once, the test may only catch the first error and fail to show which rule was violated. For validation, create targeted invalid data so assertions verify the corresponding error code or message.

## 20. Bounding Attempts and Execution Cost

Property tests can generate many inputs; mutation testing can run tests repeatedly for each mutant. Both must be balanced against feedback speed.

A sensible strategy:

- Fast property tests with moderate iteration counts during development.
- Broader datasets on CI during PRs or scheduled runs.
- Mutation testing scoped to specific packages or modules initially.
- Expanded mutation scope for financial logic, authorization, validation, or high-risk algorithms.
- Separating tests that depend on real services from property unit tests.
- Tracking execution times and increasing iteration counts only with good reason.

Do not reduce attempts so far that properties effectively test only a handful of examples, nor raise them endlessly until developers stop running tests. Measure execution time and feedback usefulness.

## 21. Common Mistakes When Using Property-Based Testing

- **Overly weak properties:** checking null or data types without protecting business rules.
- **Unrepresentative generators:** generating only small numbers or trivial data.
- **Over-filtering:** framework discards lots of generated data and tests become slow.
- **Undefined valid domain:** properties fail on out-of-contract inputs.
- **Expected reusing implementation:** tests repeat the same buggy logic.
- **Not saving seeds:** failures are hard to reproduce after CI fails.
- **Skipping shrinking:** large counterexamples make investigation harder.
- **Only properties, lacking business examples:** readers cannot clearly see key scenarios.
- **Using uncontrolled random data for external dependencies:** tests become flaky and hard to reproduce.

## 22. Common Mistakes When Using Mutation Testing

- **Running mutations when the unit suite is not green:** results are polluted by baseline failures.
- **Looking only at the mutation score:** ignoring surviving mutants and specific reasons.
- **Trying to kill every mutant:** writing tests for equivalent variants or out-of-contract details.
- **Adding meaningless assertions:** tests exist only to kill mutants without checking user-needed behavior.
- **Running across the whole project too early:** mutation time becomes huge and hard to run regularly.
- **Not distinguishing no coverage from survived:** the two states need different investigations.
- **Ignoring timeouts and run errors:** reports are incomplete for judging test strength.
- **Setting one global score threshold for all modules:** incentivizes optimizing metrics rather than reducing risk.
- **Not archiving reports:** teams cannot track which gaps were addressed.

## 23. Practical Workflow for Finding Test Gaps

A workflow applicable to a module under refactoring:

1. **Define the contract:** state valid inputs, outputs, errors, and invariants.
2. **Check the current suite:** run unit tests and save a baseline.
3. **Select high-risk rules:** prioritize conditional logic, calculations, state transitions, and validation.
4. **Add example tests:** express common scenarios and boundary values.
5. **Add property tests:** build domain generators and check invariants/relations.
6. **Run properties:** save seeds and shrink counterexamples on failure.
7. **Fix implementation via TDD:** Red, Green, then Refactor.
8. **Run mutation testing:** generate mutants over the selected scope.
9. **Classify mutants:** killed, survived, no coverage, timed out, run error, or equivalent.
10. **Investigate surviving mutants:** find tests that distinguish right from wrong behavior.
11. **Add valuable tests:** do not write tests solely to raise scores.
12. **Rerun the suite:** verify all tests are stable and mutation reports improve on targeted risks.

~~~mermaid
flowchart TD
    A[Define contract and invariants] --> B[Example tests]
    B --> C[Property tests and generators]
    C --> D[Run tests: RED]
    D --> E[Minimal implementation: GREEN]
    E --> F[Refactor]
    F --> G[Run unit and property suite]
    G --> H[Mutation testing]
    H --> I{Surviving mutants?}
    I -->|No| J[Review scope and results]
    I -->|Yes| K[Analyze behavioral difference]
    K --> L{Real gap?}
    L -->|Yes| M[Add meaningful tests]
    L -->|No| N[Record equivalent mutant]
    M --> G
    N --> J
    J --> O[CI and monitoring]
~~~

## 24. Bringing These Techniques into CI Pragmatically

It is not necessary to run mutation testing across the entire project on every commit. You can structure it as:

| Event | Suggested Checks | Purpose |
|---|---|---|
| During coding | Module unit tests and property tests | Fast feedback and input exploration. |
| Pre-commit | Related test groups, fast property tests | Keep the TDD loop short. |
| Pull request | Unit suite, key property tests, and targeted mutation scope | Verify test sensitivity for recently changed logic. |
| Scheduled | Broader mutation testing, coverage reports, and trends | Find gaps outside PR scope. |
| Pre-release | Risk-based test suite and mutation analysis of critical logic | Increase evidence for critical rules. |

If mutation jobs take too long, split by package or module, use incremental analysis if supported by the tool, and save report artifacts. Never let a heavy pipeline push developers into skipping all checks. At the same time, do not abandon mutation testing forever just because it takes time; start with high-risk logic and expand gradually.

## 25. Property-Based and Mutation Testing Review Checklist

**Property-based testing**

- [ ] Do properties come from meaningful requirements or invariants?
- [ ] Are valid and invalid input domains clearly defined?
- [ ] Do generators include boundary values, empty structures, and appropriate complex data?
- [ ] Are overly broad filters or skewed input distributions avoided?
- [ ] Are expected values computed independently of the implementation?
- [ ] Are seeds and counterexamples reproducible?
- [ ] Does shrinking yield understandable inputs when a property fails?
- [ ] Do important business examples still have dedicated tests?

**Mutation testing**

- [ ] Is the unit suite green before running mutations?
- [ ] Does mutation scope focus on high-risk logic?
- [ ] Does the report distinguish killed, survived, no coverage, and error states?
- [ ] Have surviving mutants been analyzed against the input domain and observable behavior?
- [ ] Do equivalent mutants have clear evidence and documentation?
- [ ] Do new tests protect behavior rather than merely boosting mutation score?
- [ ] Are execution times and report artifacts practical for CI?

**TDD integration**

- [ ] Do tests describe behavior before editing implementation?
- [ ] Did Red fail for the right reason and Green implement only what was needed?
- [ ] Did refactoring preserve behavior protected by tests?
- [ ] Do properties reflect invariants and example tests reflect business scenarios?
- [ ] Are mutation reports used to locate real gaps rather than treated as score targets?

Using properties and mutations lets you examine a test suite from two angles: property-based testing broadens the tested inputs, while mutation testing probes whether assertions catch faulty changes. Combined with example tests and the Red–Green–Refactor cycle, teams can uncover missed boundary values, overly weak properties, and unprotected branches. Focus on counterexamples and mutants meaningful to the product contract; a good test suite should catch important bugs and help developers understand behavior, not merely hit a coverage or mutation score number.
