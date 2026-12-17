# Using PIT to Assess a Java Test Suite Within an Appropriate Scope

A test suite can run green and achieve high line coverage while still missing logic bugs. For example, a test might traverse a shipping fee calculation branch without distinguishing **>** from **>=**. When code is changed at that boundary, the test stays green even though the business result is wrong.

**Mutation testing** evaluates a test suite's fault-detection capability by creating small, intentional variants in production code and running tests against each variant. If tests detect the change and fail, the mutant is **killed**. If tests stay green, the mutant **survived**, showing that the test suite may not yet distinguish original behavior from altered behavior.

**PIT** (PITest) is a mutation testing tool for Java. PIT generates mutants on bytecode, runs relevant tests, and summarizes the results. Using PIT with the right scope helps the team find gaps in tests, especially at boundary conditions and business rules, without turning a percentage into a formalistic target.

This lesson explains how to understand mutants and report results, integrate PIT with Maven/JUnit 5, choose a reasonable execution scope, read surviving mutants, add valuable tests, and bring mutation testing into the Red–Green–Refactor cycle.

## 1. What Does Mutation Testing Measure?

Line coverage shows which lines of code tests executed. Branch coverage shows which control branches tests traversed. Both metrics are useful, but neither directly proves that tests can detect an incorrect result.

Mutation testing asks a different question: **if a piece of logic is altered in a small but fault-inducing way, do tests detect it?**

Example:

~~~java
if (quantity > 0) {
    return reserve(quantity);
}
throw new IllegalArgumentException("quantity must be positive");
~~~

A mutant might change the condition **quantity > 0** to **quantity >= 0**. If the test suite only checks quantities 1 and -1, the mutant can survive because tests never checked the value 0. Tests executed the condition without protecting the rule's boundary.

PIT generates various variants across mutation operator groups, such as:

| Intentional change | Example | Bug that could be missed |
|---|---|---|
| Change arithmetic operator | **a + b** to **a - b** | Tests do not verify the result clearly enough |
| Change boundary condition | **>** to **>=** | Missing test right at the boundary |
| Change logical condition | **&&** to **||** | Tests have not checked condition combinations |
| Change return value | Return **0** instead of computed value | Tests do not verify observable outcome |
| Change constant | **10** to **11** | Tests only use data far from thresholds |
| Remove method call | Remove a call with side effects | Tests do not verify required effect |

Specific mutation operators depend on PIT version and configuration. The table above illustrates the idea, not an exhaustive list of transformations every configuration generates.

## 2. Mutant Statuses in PIT Reports

When PIT runs a mutant, the outcome is classified so developers know how tests reacted:

| Status | Practical meaning | How to read |
|---|---|---|
| Killed | A test failed when the mutant ran | The test suite detected this variant |
| Survived | Executed tests still succeeded | Check for missing assertions, missing boundary data, or equivalent mutant |
| No coverage | No test executed the mutated site | Consider missing tests or unsuitable target scope |
| Timed out | Mutant did not finish within PIT's time limit | Investigate slow tests, loops, or timeout; do not treat as killed by default |
| Non-viable | Variant did not produce validly runnable code | Usually not a gap in the test suite |

A **survived** mutant does not automatically prove tests are poor. The mutant might be an equivalent mutant: altering code without altering observable behavior within the valid input domain. Or the mutation operator might generate a variant with no business meaning. Read the original code, mutant code, and contract before deciding.

Conversely, a **killed** mutant also deserves inspection. A test could fail due to setup errors, timeouts, or side effects unrelated to the mutated behavior. Confirm the test failed specifically because of the outcome the mutant altered.

## 3. Distinguishing Line Coverage and Mutation Coverage

The metrics answer different questions:

| Metric | Question | What cannot be concluded from the metric alone |
|---|---|---|
| Line coverage | Did tests execute the line of code? | Whether tests detect a wrong result at that line |
| Branch coverage | Did tests traverse the branches? | Whether tests verify every boundary condition properly |
| Mutation coverage / mutation score | Did tests detect the generated variants? | Whether every real-world bug will be detected |

For example, a test calling **calculateFee(1000)** can execute the false branch of **weight > 5000**. Yet without tests at weights 5000 and 5001, the test suite might miss a bug changing **>** to **>=**.

Mutation testing adds evidence about test strength; it does not replace line coverage, branch coverage, reviews, integration tests, or acceptance tests.

### Understanding Mutation Score Properly

Mutation score is usually understood as the percentage of meaningful mutants killed by tests among evaluable mutants, after accounting for equivalent or invalid mutants. PIT reports distinguish statuses such as killed, survived, no coverage, timed out, and non-viable. Therefore, when comparing figures, read the definition and denominator shown by the report version in use; do not blindly sum every status into one denominator.

Do not compare scores across two runs if target classes, tests, mutation operators, or PIT versions differ without explaining those differences.

## 4. Setting Up PIT for a Java Project with Maven and JUnit 5

Before running PIT, ensure normal tests run stably:

~~~bash
mvn test
~~~

PIT needs to know which classes are mutated and which tests evaluate them. With JUnit 5, the project needs the JUnit 5 support plugin compatible with the PIT version in use. The Maven configuration example below illustrates the structure; choose versions verified compatible with your project and manage them centrally in the build:

~~~xml
<plugin>
    <groupId>org.pitest</groupId>
    <artifactId>pitest-maven</artifactId>
    <version>${pitest.version}</version>
    <dependencies>
        <dependency>
            <groupId>org.pitest</groupId>
            <artifactId>pitest-junit5-plugin</artifactId>
            <version>${pitest.junit5.plugin.version}</version>
        </dependency>
    </dependencies>
    <configuration>
        <targetClasses>
            <param>com.example.order.*</param>
        </targetClasses>
        <targetTests>
            <param>com.example.order.*Test</param>
        </targetTests>
        <threads>4</threads>
        <outputFormats>
            <param>HTML</param>
            <param>XML</param>
        </outputFormats>
    </configuration>
</plugin>
~~~

The two properties **pitest.version** and **pitest.junit5.plugin.version** hold the chosen versions in **properties** or the project's version catalog. Do not copy an arbitrary version pair from an example without checking compatibility with your existing Java, Maven, JUnit, and plugins.

Run the mutation coverage goal:

~~~bash
mvn org.pitest:pitest-maven:mutationCoverage
~~~

If the plugin is declared and configured in **pom.xml**, Maven will use that configuration. PIT typically creates reports in the **target/pit-reports** directory; open the HTML report to inspect each mutant, code location, status, and related tests. Report paths and directory names may vary by configuration.

### Purposeful Scope Configuration

In the example:

- **targetClasses** restricts which production classes PIT mutates.
- **targetTests** restricts which tests PIT may run.
- **threads** controls parallel execution level.
- **outputFormats** requests HTML and XML reports.

Start with a single package or a small group of business classes. Once results are useful and runtime is acceptable, expand the scope. If targets are too broad, PIT can generate very many mutants, take a long time, and make it harder for the team to focus on critical rules.

Package names in the example are samples only. Replace them with real project packages and verify that patterns match the classes to assess.

## 5. Choosing Suitable Classes for Mutation Testing

Mutation testing consumes more resources than running normal tests because PIT must generate and evaluate many mutants. Choose classes whose logic bugs could cause significant consequences:

- Calculating prices, taxes, discounts, or fees.
- Checking permissions, states, and state transition conditions.
- Handling limits, quantities, expiration dates, and boundary values.
- Applying classification rules or business decisions.
- Data transformations affecting user-visible outcomes.

Classes that generally yield less value from mutation testing:

- DTOs or records holding only data with no rules.
- Generated code.
- Simple getters/setters.
- Framework configuration or wiring.
- Thin adapters merely forwarding calls, if the contract is already tested at another layer.
- Code directly coupled to external systems lacking suitable test seams.

This is not an absolute exclusion list. If an adapter contains complex mapping or critical security configuration, it can still be a worthwhile target. Select based on risk and testability, not class type names alone.

## 6. Example: Detecting Missing Boundary Tests with PIT

Suppose an application calculates shipping fees by weight:

~~~java
public final class ShippingFeePolicy {
    public long feeFor(int weightGrams) {
        if (weightGrams <= 0) {
            throw new IllegalArgumentException(
                "weight must be positive"
            );
        }
        if (weightGrams > 5_000) {
            return 50_000L;
        }
        return 20_000L;
    }
}
~~~

An initial test suite only checks values far from the boundary:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeForLightPackage() {
        assertEquals(20_000L, policy.feeFor(1_000));
    }

    @Test
    void chargesHeavyFeeForHeavyPackage() {
        assertEquals(50_000L, policy.feeFor(6_000));
    }
}
~~~

The two tests can achieve line/branch coverage for both branches. However, a mutant changing **weightGrams > 5_000** to **weightGrams >= 5_000** can still survive because no test uses exactly 5,000 grams.

Add tests per contract at the boundary:

~~~java
@Test
void chargesStandardFeeAtTheMaximumStandardWeight() {
    assertEquals(20_000L, policy.feeFor(5_000));
}

@Test
void chargesHeavyFeeImmediatelyAboveTheBoundary() {
    assertEquals(50_000L, policy.feeFor(5_001));
}
~~~

The test at exactly 5,000 grams will fail when the mutant changes **>** to **>=**. This is a valuable test because it protects an established business boundary, rather than merely being added to raise the PIT score.

### Reading a Surviving Mutant

When a report points out a surviving mutant at the condition above:

1. Open the original line of code and the mutant variant.
2. Identify the smallest input where the two versions yield different results.
3. Check what behavior requirements specify at that input.
4. Write a test with that value and an observable assertion.
5. Run normal tests to confirm the new test passes on original code.
6. Re-run PIT within the same scope to confirm the mutant is killed.

If no valid input makes the two versions differ, the mutant may be equivalent. Record the rationale instead of adding a meaningless test.

## 7. Reading the HTML Report in Order

When opening a PIT report, go from overview down to individual mutants:

1. **Package/class overview:** locate classes with many surviving mutants or no coverage.
2. **Code lines:** inspect sites with mutants and the applied transformation type.
3. **Status:** distinguish killed, survived, no coverage, timed out, and non-viable.
4. **Related tests:** inspect which tests ran for that mutant if the report provides them.
5. **Mutant code:** compare the original expression and the modified expression.
6. **Contract:** determine whether the difference affects required behavior.

Interpretation examples:

| Outcome | Question to ask | Potentially appropriate action |
|---|---|---|
| Mutant changing **>** to **>=** survived | Is a test right at the threshold missing? | Add boundary test if the contract distinguishes the two values |
| Mutant replacing return value survived | Do tests verify the output result? | Add assertion for the business outcome |
| Mutant has no coverage | Is the class within test scope? | Add tests or exclude class from target with rationale |
| Mutant timed out | Do tests or code have abnormal loops/waits? | Investigate timeout and performance |
| Mutant non-viable | Does the variant form valid code? | Record and ignore if unevaluable |
| Equivalent mutant | Does any valid input alter the outcome? | Record rationale; do not add pointless tests |

Do not just look at green/red colors in the report. Read the cause and decide whether the mutant reflects a bug the system needs to prevent.

## 8. A Survived Mutant Does Not Always Mean Missing Tests

A surviving mutant can fall into several cases:

**Missing test data.** Tests have not touched boundary values, branches, or condition combinations that expose the difference. This is the case where tests usually should be added.

**Missing assertions.** Tests call methods without verifying key outcomes, or check another object without verifying the required effect.

**Unclear contract.** The mutant produces a different result, yet requirements do not specify which result is right. Clarify the rule before writing assertions.

**Equivalent mutant.** The variant does not alter observable behavior within the valid input domain. Document the reason and avoid writing tests solely to kill it.

**Dead code or unreachable branch.** Unused code may need removal, conditions may need fixing, or targets may need adjusting. Do not add artificial tests for impossible paths.

**Tests not running as expected.** `targetTests` configuration, JUnit engine, or filters may prevent PIT from using the right tests. Verify configuration before drawing conclusions about test quality.

**Mutant killed for an unrelated reason.** A test may fail due to timeout, environment, or setup issues. Inspect which test killed the mutant and which assertion failed.

## 9. Do Not Optimize Scores with Pointless Tests

The goal of mutation testing is to find meaningful gaps in the test suite. Avoid:

- Adding assertions for every internal detail just to kill mutants.
- Testing private methods or call ordering outside the contract.
- Adding tests repeating the same data just to boost test count.
- Removing mutation operators or excluding classes from scope just because they lower the score, without documenting rationale.
- Ignoring surviving mutants without reading them.
- Treating timed-out mutants as killed.
- Setting a 100% threshold for every package regardless of equivalent mutants and appropriate scope.

A good test should fail because of wrong behavior observable to a user or caller, or because an important invariant was broken. If a test fails solely when renaming variables, changing private structure, or reordering meaningless calls, the test may be coupled too tightly to implementation.

## 10. Setting Reasonable Mutation Thresholds

Thresholds help track trends, but are not absolute measures of quality. You can start by:

1. Choosing a small business package with stable tests.
2. Running PIT to get a baseline.
3. Reading important surviving mutants and adding valuable tests.
4. Recording equivalent or non-applicable mutants with rationales.
5. Setting an initial threshold based on the real baseline.
6. Gradually raising the threshold as the team improves tests.

PIT Maven supports configurations such as **mutationThreshold** and **coverageThreshold**. Only enable build-blocking thresholds after the team understands how scope and reports are computed. If a project is just starting, PIT can run as a reporting job first before enforcing gates on critical packages.

Illustrative threshold configuration example:

~~~xml
<configuration>
    <mutationThreshold>70</mutationThreshold>
    <coverageThreshold>80</coverageThreshold>
</configuration>
~~~

These numbers are examples only, not universal standards. **coverageThreshold** and **mutationThreshold** are two distinct conditions; do not substitute one for the other. Verify configuration semantics with your plugin version before enforcing them in CI.

When adding new classes to targets, changing mutation operators, or upgrading PIT, treat that as a measurement scope change and update the baseline if necessary.

## 11. Keeping Execution Time Within Reasonable Bounds

PIT can run many mutants per class. If scope is too large, runtime and CI resources grow rapidly. Ways to keep it under control:

- Run PIT on packages or modules with critical business logic first.
- Narrow **targetClasses** and **targetTests** accurately.
- Use fast, independent, deterministic tests.
- Exclude end-to-end or network-dependent tests from the mutation test set unless needed.
- Run with a thread count suited to CI resources; too many threads can overload the machine.
- Use only the mutation operators needed for assessment goals.
- Save reports to track trends, avoiding unnecessary full re-runs during small development iterations.

If using incremental analysis or optimization features of a PIT version, verify they do not omit mutants that need assessment in the pipeline. Runtime optimization must preserve result meaning.

## 12. Bringing PIT into the Red–Green–Refactor Cycle

PIT does not replace test-first development. It is a supplementary assessment tool after behavior tests already exist.

**Red:** write a test describing a rule and boundary case before implementation. The test fails because behavior is missing or wrong.

**Green:** write minimal code to turn the test green. Run all relevant tests to confirm behavior.

**Refactor:** improve code and test structure while preserving behavior. After normal tests pass, run PIT on an appropriate scope to see if the suite catches important logic variants.

If a meaningful surviving mutant appears:

1. Identify the difference between original code and mutant.
2. Find an input where the two versions give different results.
3. Cross-check the business contract.
4. Write a new test expressing the behavior to protect.
5. Run normal tests, then re-run PIT.

This cycle creates an extra feedback loop: tests describe requirements, while mutation testing checks whether tests are sensitive enough to nearby logic changes.

## 13. A Test Suite Assessment Workflow Using PIT

1. Select a high-risk business package or class.
2. Run normal tests and confirm a green baseline.
3. Configure PIT with appropriate target classes, target tests, and engine.
4. Run mutation coverage and save reports.
5. Classify mutants by status.
6. Prioritize surviving mutants in boundary conditions, calculations, permissions, and state transitions.
7. Verify meaningful mutants against the contract; distinguish equivalent mutants.
8. Add tests with assertions aimed at observable behavior.
9. Re-run normal tests and PIT within the same scope.
10. Record baselines, valid exemptions, and change trends.
11. Expand scope incrementally and apply gates only once results are sufficiently stable.

## 14. Self-Check List

- [ ] Normal tests pass before running PIT.
- [ ] PIT version and JUnit plugin are compatible with the project build.
- [ ] **targetClasses** includes only code to assess.
- [ ] **targetTests** includes tests that genuinely protect those classes.
- [ ] HTML/XML reports are generated and can be opened.
- [ ] I distinguish killed, survived, no coverage, timed out, and non-viable.
- [ ] Surviving mutants were read alongside original code and the business contract.
- [ ] Equivalent mutants are documented with rationales.
- [ ] New tests verify meaningful behavior rather than just boosting scores.
- [ ] Mutation scores are compared on consistent scope and configuration.
- [ ] Thresholds are set by baseline and risk, not applied mechanically.
- [ ] Runtime and CI resources stay within reasonable limits.

PIT helps assess whether a Java test suite detects small yet potentially fault-inducing logic changes. The tool's value lies in highlighting surviving mutants for team inspection, especially at boundaries and business rules. When choosing a manageable scope, reading reports carefully, and adding tests only for meaningful behavior, mutation testing raises the reliability of TDD feedback without turning scores into a formalistic target.
