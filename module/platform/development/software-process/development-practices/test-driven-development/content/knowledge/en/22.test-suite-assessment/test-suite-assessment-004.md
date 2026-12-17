# Mutation Testing and How to Read Surviving Variants

A test suite can run green and have high line coverage while still missing critical bugs. For example, a test might call a discount calculation branch yet only verify that the result is non-negative; if the algorithm returns the wrong amount, the test still passes. To evaluate whether tests actually catch wrong changes in code, we can use **mutation testing**.

Mutation testing creates small modified versions of production code, called **mutants**, and runs the test suite to see whether tests detect those changes. If a test fails because the mutant broke behavior, the mutant is **killed**. If the relevant tests still pass, the mutant **survived**, signaling a need to inspect test strength or the equivalence of the change.

This lesson belongs to the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, chapter **Test Suite Assessment**. The module guides practicing Test-Driven Development through the Red–Green–Refactor cycle, using JUnit, test doubles, boundary case testing, and dependency handling for fast feedback and safe code changes. Mutation testing is a way to assess test suite quality after behavior-describing tests exist.

## 1. How Does Mutation Testing Work?

A mutation testing tool typically performs the following steps:

1. Select target classes and tests according to configuration.
2. Analyze source code or bytecode to find locations where mutation operators can apply.
3. Create a mutant by modifying an expression, operator, condition, or return value.
4. Run tests relevant to the modified code segment.
5. Record whether the mutant was killed, survived, or fell into another state such as no test coverage or timeout.
6. Generate a report so developers can inspect the changed location, tests executed, and status of each mutant.

For example, production code has a condition:

```java
if (subtotal < minimumSubtotal) {
    return 0;
}
```

A mutation operator may change `<` to `<=`:

```java
if (subtotal <= minimumSubtotal) {
    return 0;
}
```

The two versions differ only at the exact threshold `minimumSubtotal`. If a test has a case where subtotal equals the threshold and verifies the right result, the test will fail when running the mutant. If the test suite only checks values below or above the threshold, this change may go undetected.

Mutation testing therefore asks a practical question: **If the code is altered in a way likely to introduce a bug, will the current test suite notice?**

## 2. What Is a Mutation Operator?

A mutation operator is a rule that creates a small intentional change in code. Each application at a site produces one mutant. Common changes include:

| Change group | Illustrative example | Bug the test should detect |
|---|---|---|
| Conditional boundary | `<` changed to `<=`, `>` changed to `>=` | Incorrect handling right at the threshold |
| Logical condition | `&&` changed to `||`, condition negation | Wrongly accepting or rejecting a branch |
| Arithmetic operator | `+` changed to `-`, `*` changed to `/` | Miscalculated result |
| Return value | Returning `true` instead of `false`, returning `0` instead of computed value | Result violates the contract |
| Constant | Changing a constant or boundary value | Wrong threshold, deadline, or limit used |
| Method call | Removing or altering a call with side effects | Missing a required action |
| Loop condition | Changing continuation or termination condition | Skipping elements or looping wrong number of times |

Not every tool supports all mutation operator types, and operator names differ between tools. PIT (PITest) for Java creates mutants on bytecode and provides mutator groups such as conditionals boundary, math, return values, and method call removal. Default tool configuration selects a common set of mutators; this set can be expanded or narrowed depending on goals and execution cost.

A mutant is not a bug found in production. It is a simulated change used to evaluate whether tests distinguish original behavior from altered behavior.

## 3. Killed, Survived, and States to Distinguish

When reading reports, do not lump every non-killed mutant into "survived". Tools may record several distinct states:

| State | Meaning | How to interpret |
|---|---|---|
| KILLED | A test failed or detected the mutant | A test distinguished this change from the original behavior |
| SURVIVED | Executed tests all passed despite the mutant | Check whether assertions are strong enough or whether the mutant is equivalent |
| NO_COVERAGE | No selected test covered the mutant location | May be missing tests for the branch or target configuration is wrong |
| TIMED_OUT | Test run with the mutant exceeded the time limit | Could be an infinite/abnormal loop, slow test, or timeout configured too low |
| NON_VIABLE | Mutant could not be validly created/run, e.g., transformation produced invalid bytecode | Do not treat as evidence that tests caught a bug |
| MEMORY_ERROR or tool run error | Mutation process encountered resource or infrastructure failure | Investigate environment and re-run appropriately |

Exact status names and classifications depend on the tool version. Read the report legend instead of guessing from colors or icons. `NO_COVERAGE` differs from `SURVIVED`: the first had no test run through that location; the second had tests run but fail to detect the mutant.

A `SURVIVED` mutant usually deserves closer inspection. It may indicate missing boundary cases, overly weak assertions, wrong expected results, or a behavioral change that does not affect observable outcomes in the valid input domain. Do not automatically add assertions just to raise the score.

## 4. Example: Assessing Tests for a Discount Policy

Suppose an approved business rule states:

- Order subtotal must not be negative.
- Below 500,000 VND receives no discount.
- From 500,000 VND upward receives a 10% discount.
- Maximum discount is 100,000 VND.
- Results are calculated in whole VND; fractions are rounded down.

An illustrative implementation:

```java
public final class DiscountPolicy {
    private static final long MINIMUM_SUBTOTAL = 500_000;
    private static final long MAXIMUM_DISCOUNT = 100_000;

    public long discountFor(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }
        if (subtotal < MINIMUM_SUBTOTAL) {
            return 0;
        }

        long percentageDiscount = subtotal / 10;
        return Math.min(percentageDiscount, MAXIMUM_DISCOUNT);
    }
}
```

A test suite can check values below threshold, at threshold, above threshold, and at the cap:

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
        "500001, 50000",
        "1000000, 100000",
        "1500000, 100000"
    })
    void calculatesDiscountFromApprovedRules(long subtotal, long expectedDiscount) {
        assertEquals(expectedDiscount, policy.discountFor(subtotal));
    }
}
```

Expected values in tests must be derived independently from approved rules, not obtained by calling `policy.discountFor`. Additional test for negative input:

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

Suppose the tool generates a mutant changing `< MINIMUM_SUBTOTAL` to `<= MINIMUM_SUBTOTAL`. With `subtotal = 500000`, the original implementation returns 50,000 while the mutant returns 0. The test at the threshold will fail and the mutant is killed. Without a case equal to the threshold, the mutant could survive.

Another change might remove the maximum discount cap. The case `subtotal = 1500000` expects 100,000 VND; if the mutant returns 150,000 VND, an exact assertion catches it. If the test only checked `discount >= 0`, the mutant could still pass despite the clearly wrong amount.

## 5. Configuring PIT with JUnit 5 and Maven

PIT is a popular mutation testing tool for Java. With Maven, add the plugin to `pom.xml`. The example below scopes execution to the pricing policy package and its corresponding tests:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.pitest</groupId>
      <artifactId>pitest-maven</artifactId>
      <version>1.17.4</version>
      <dependencies>
        <dependency>
          <groupId>org.pitest</groupId>
          <artifactId>pitest-junit5-plugin</artifactId>
          <version>1.2.2</version>
        </dependency>
      </dependencies>
      <configuration>
        <targetClasses>
          <param>com.example.pricing.*</param>
        </targetClasses>
        <targetTests>
          <param>com.example.pricing.*Test</param>
        </targetTests>
        <mutators>
          <mutator>DEFAULTS</mutator>
        </mutators>
      </configuration>
    </plugin>
  </plugins>
</build>
```

The versions in the example are pinned to illustrate configuration; the project must select PIT and JUnit 5 plugin versions compatible with its JDK, Maven, and JUnit. Replace `com.example.pricing` with the actual package. Do not set `targetClasses` too broadly on initial runs because mutant counts and execution time can grow rapidly.

Run the normal test suite first:

```bash
mvn test
```

Once tests are green, run mutation coverage:

```bash
mvn org.pitest:pitest-maven:mutationCoverage
```

PIT typically creates HTML reports under `target/pit-reports/`. Open `index.html` in the corresponding report directory to view the summary, classes, code lines, mutants, and statuses. When using JUnit 5, ensure the JUnit Jupiter support plugin is loaded properly; if PIT does not discover tests, mutation results are meaningless.

## 6. How to Read a Mutation Report

Read the report from overview down to individual mutants:

1. **Check scope:** confirm the right packages, classes, and tests were selected.
2. **Check overall statuses:** counts of generated, killed, survived, no coverage, timed out, or non-viable mutants.
3. **Open classes with survivors:** locate the modified lines and expressions.
4. **Read the mutation:** inspect the exact operator or value that changed.
5. **Check selected tests:** verify which tests ran against the mutant and whether they traversed that branch.
6. **Check assertions:** identify which expected result would change if the mutant were a real bug.
7. **Decide action:** add a test, sharpen an assertion, fix configuration, confirm an equivalent mutant, or document an exclusion reason.

For example, a report line may indicate a mutant changed `<=` to `<` on a limit check, status `SURVIVED`. That alone is not enough to conclude a test must be added. First determine the valid input domain and the rule right at the threshold. If the two expressions give different results for a valid input, the test suite should include that case with a specific expected value.

If the report shows `NO_COVERAGE`, verify whether tests were properly selected, the class is in target, and that branch is executed in the current suite. Do not adjust assertions before a test actually reaches that code.

## 7. Analyzing Surviving Mutants by Root Cause

A surviving mutant does not have one single fix. Classify the root cause before changing tests or production code.

### Missing Input Case or Conditional Branch

The mutant changes the outcome at a value the tests have not tried. This is common at boundaries:

- Tests have values below a threshold but lack the exact threshold value.
- Tests have multi-element lists but lack an empty list or single-element list.
- Tests have deadlines far away but lack the exact deadline or immediately past the deadline.
- Tests have success states but lack rejection or intermediate states.

The fix is to add a meaningful case per the contract. For a threshold `N`, commonly consider `N - 1`, `N`, and `N + 1` if the data domain permits and those values distinguish the rule.

### Test Executes the Code but Assertions Are Too Weak

A test may execute the line yet only check a broad condition. For example:

```java
assertTrue(policy.discountFor(1_000_000) >= 0);
```

This assertion does not verify the discount amount. If the mutant returns 0, 50,000, or 1,000,000, the test can still pass. If the requirement specifies expected 100,000, check it directly:

```java
assertEquals(100_000, policy.discountFor(1_000_000));
```

Do not add assertions solely to kill mutants if they do not reflect behavior needing protection. Return to the acceptance criteria and identify the observable outcome.

### Non-Independent or Wrong Expected Result

If expected is computed with the same algorithm as actual, both can share the same bug. When a mutant survives, check whether reference data comes from approved rules, reviewed examples, or an independent calculation. Fixing a wrong oracle matters more than increasing assertion count.

### Missing Verification of Contracted Side Effects

A mutant might delete a call that saves data, emits an event, or sends an external request while the test checks only the return value. If that side effect is part of the contract, verify the persisted state or boundary interaction using an appropriate fake, spy, or mock.

For example, if the contract requires saving a valid order exactly once, the test can check that a fake repository holds one saved order. Avoid verifying internal calls outside the contract just to boost mutation score.

### Tests Not Running in the Right Scope

A survivor can appear because configuration selected the wrong tests, a test filter is too narrow, a test is disabled, or tests do not cover the right package. Confirm the report lists expected tests and run a relevant test independently before drawing conclusions about assertion quality.

### Equivalent Mutant

An equivalent mutant is a code change that does not alter observable behavior within the specified input domain and conditions. For example, an expression is altered, yet that branch cannot be executed with valid data due to an invariant already guaranteed at an earlier boundary.

You cannot conclude a mutant is equivalent just because it is hard to write a test to kill it. You must prove via the contract, invariants, input domain, or logical analysis that the change produces no different observable outcome. If the mutant is only equivalent because of a current test fixture condition, it may still point to a gap in the test suite.

Once equivalence is confirmed:

- Document the reason and evidence clearly.
- If the tool supports it, exclude that specific mutant or location with a narrow scope.
- Avoid adding broad exclusions for whole classes or packages.
- Revisit when the contract or input domain changes.

### Timed-Out or Non-Viable Mutants

A `TIMED_OUT` mutant does not mean tests caught a bug. The mutant might create a long loop, tests might be slow, or the timeout limit might be unsuitable. `NON_VIABLE` is not killed either. Inspect stack traces, runtime, timeout settings, and reproducibility. Classify only after having evidence.

## 8. Workflow for Handling a Survivor

When encountering a surviving mutant, handle it in order:

1. **Open the mutant:** note the class, method, line, and specific change.
2. **Check coverage:** verify whether tests execute the mutant location. If not, it is a scope/coverage issue before evaluating assertions.
3. **Find a distinguishing input:** locate a valid value where original code and mutant produce different results.
4. **Cross-check requirements:** confirm the input and outcome belong to the approved contract.
5. **Check expected:** compute expected independently and note the source.
6. **Add or improve the test:** write a focused test or exact assertion for the missed behavior.
7. **Re-run normal tests:** confirm the new test passes on original code and regression tests remain green.
8. **Re-run mutation:** confirm the mutant is killed or classified as equivalent with concrete reasons.
9. **Record results:** update issues or review notes so the team knows how the test gap was addressed.

Do not modify production code just to make a mutant disappear if that change is not part of the requirements. Mutation testing assesses tests' fault-detection capability; it is not a directive to make the implementation resemble some variant.

## 9. Mutation Score and Limits of the Metric

Mutation score summarizes the percentage of mutants detected by tests. To calculate a simple rate on validly executed mutants, you can use:

\[
\text{Mutation score} = \frac{K}{K + S} \times 100\%
\]

Where:

- `K` is the number of killed mutants.
- `S` is the number of survived mutants.

States like `NO_COVERAGE`, `TIMED_OUT`, or `NON_VIABLE` should be reported separately and not silently included in or excluded from the denominator. Tools may define mutation coverage, test strength, or mutation score under their own conventions; when comparing numbers, use the exact tool definition and the same scope.

For example, out of 80 validly executed mutants, 68 were killed and 12 survived:

\[
\frac{68}{68 + 12} \times 100\% = 85\%
\]

The number 85% does not mean the test suite guarantees 85% of requirements are correct. It only reflects the percentage of simulated changes within the considered mutant set that tests detected. Results depend on the mutation operator set, class scope, test data, and tool capabilities.

A high mutation score can still miss:

- A requirement not yet turned into a test.
- An integration bug with a real service that mocks fail to simulate.
- A security or data bug outside the mutation operator set.
- A wrong oracle that happens to be consistent with the implementation.
- A concurrency or timing bug not produced by existing mutants.

Do not aim for 100% at all costs. The goal is to understand meaningful surviving mutants, improve tests for real risks, and document exceptions with evidence. A high score achieved by excluding many mutants or narrowing targets excessively does not represent higher quality than a well-scoped suite with transparently analyzed survivors.

## 10. Integrating Mutation Testing into TDD and CI

Mutation testing usually takes longer than running normal unit tests because the tool must generate many mutants and execute tests repeatedly. Choose appropriate timing and scope:

- During daily development, run fast unit tests after each change.
- When finishing a set of behaviors or critical logic changes, run mutation testing on the relevant package.
- In CI, mutation testing can run on a schedule, on the main branch, or for high-risk modules rather than running everything on every commit.
- When a new survivor appears in critical logic, write a suitable test and save the analysis in review.
- Track trends over time on the same scope and configuration to catch declining test quality.

A CI pipeline should clearly distinguish test suite failure from a mutation run error. If baseline unit tests are not green, do not proceed to interpret mutation score as a reliable evaluation. If a mutation run times out or runs out of resources, report that status separately rather than treating it as a pass.

To reduce runtime, you can restrict `targetClasses`, select only relevant tests, use an appropriate schedule, and avoid mutating generated or out-of-scope code. Every exclusion needs a clear rationale and specific scope so gaps are not hidden.

## 11. Common Mistakes When Reading Mutation Reports

| Misunderstanding or wrong action | Why it is wrong | Better practice |
|---|---|---|
| Treating every survivor as a missing test | Equivalent mutants or unexecuted states exist | Classify coverage, execution status, and equivalence |
| Treating `NO_COVERAGE` as `SURVIVED` | No test executed that location | Review test selection and target scope |
| Adding arbitrary assertions to kill mutants | May verify details outside the contract | Cross-check requirements and observable outcomes |
| Looking only at total mutation score | Score obscures high-risk packages or mutants | Open survivors by class and prioritize by impact |
| Excluding hard-to-understand mutants | Can hide a real test gap | Prove equivalence and exclude narrowly |
| Running mutation while unit tests are red | Results hard to separate from baseline failures | Ensure baseline tests pass first |
| Setting targets too broadly at the start | Long runtimes and noisy reports | Start with critical packages and expand gradually |
| Treating mutation testing as a substitute for integration tests | Does not verify real services and infrastructure | Combine unit, contract, and integration tests |
| Running mutation only once | Cannot see trends as code changes | Track periodically on consistent scope |

## 12. Surviving Mutant Analysis Checklist

- [ ] Normal unit tests pass before running mutation.
- [ ] Class and test scope in the report matches the assessment goal.
- [ ] Identified which expression, condition, or call the mutant altered.
- [ ] Distinguished `SURVIVED` from `NO_COVERAGE`, `TIMED_OUT`, and `NON_VIABLE`.
- [ ] Verified whether tests execute the mutant location.
- [ ] Found a valid input where original behavior and mutant differ.
- [ ] Expected result determined independently from requirements or reliable sources.
- [ ] Assertions check contracted outcomes or interactions, specific enough to detect deviations.
- [ ] If the mutant is equivalent, evidence and narrow exclusion rationale exist.
- [ ] Re-ran normal tests and mutation after improvements.
- [ ] Recorded significant survivors and resolution decisions for review traceability.

Mutation testing helps evaluate whether a test suite is sensitive enough to detect intentional wrong changes. When reading surviving mutants, check whether tests run through that location, find distinguishing inputs, verify expected values independently, and classify equivalent mutants with evidence. Combining JUnit, TDD, and mutation testing helps the team see test gaps, prioritize improving high-risk behaviors, and maintain a more trustworthy test suite.
# Mutation Testing and How to Read Surviving Variants

Mutation testing evaluates a test suite by introducing small, intentional changes into source code and re-running relevant tests. Each change produces a *mutant*. If a test fails because the mutant broke behavior, the mutant is *killed*. If tests stay green, the mutant *survived*. A surviving mutant is a signal to investigate: the test suite might not execute that branch, might lack data distinguishing correct from incorrect behavior, or might have assertions that do not check critical outcomes.

The right action when reading a report is not to mechanically add assertions to raise a score. Identify the exact change the mutant made, find an input that causes original code and mutant to produce different outcomes, and check that difference against the business contract. If the difference is a meaningful deviation, write a test expressing the behavior. If the mutant is equivalent in the valid input domain or alters something outside the contract, record the rationale instead of creating brittle tests.

In the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, reading surviving mutants helps evaluate a test suite by its ability to detect behavioral deviations. It connects directly to Red–Green–Refactor: a mutant can point to a missing example; the new example needs to turn red on the faulty variant, green on correct code, and continue protecting behavior during refactoring.

## What Do Surviving Mutants Tell Us?

Suppose code applies free shipping when the eligible subtotal is at least 500,000 VND:

```java
public long shippingFee(long eligibleSubtotalVnd) {
    return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
}
```

A mutant replaces `>=` with `>`:

```java
return eligibleSubtotalVnd > 500_000L ? 0L : 30_000L;
```

The two versions differ only at exactly 500,000 VND. If the test suite only uses 450,000 and 600,000 VND, both original code and mutant return the same result. A surviving mutant does not necessarily mean the tool is broken; the current dataset simply does not distinguish the two behaviors.

A surviving mutant often suggests one of the following situations:

- No test reaches the modified code segment.
- A test passes through the code segment without checking the affected outcome.
- Test data does not lie in the region where original code and mutant produce different outcomes.
- Assertions check too weakly, e.g., only verifying the result is not `null`.
- Expected values are computed using the same logic under test and thus fail in the same way.
- The altered behavior is outside the contract, or the mutant creates no observable difference within the valid domain.
- The tool failed to run relevant tests as expected, or results were affected by unstable tests.

Therefore, the `survived` status is the starting point of analysis, not an automatic conclusion that a test must be added.

## Reading Statuses in Reports

Status names and display depend on the tool. The concepts below are common in mutation testing reports:

| Status | Practical meaning | First action |
|---|---|---|
| Killed | At least one test failed when the mutant ran | Open the failing test and confirm it caught the exact deviation created by the mutant |
| Survived | Relevant tests stayed green | Read the change, find a distinguishing input, and inspect assertions |
| No coverage | No test was recorded executing the mutated site | Find or add a scenario traversing that code region if it needs protection |
| Timed out | Mutant run exceeded the time limit | Check loops, complexity, inherently slow tests, and environment load |
| Non-viable / compile error | Mutant did not produce a runnable program | Do not treat this as evidence that tests caught a behavioral deviation |
| Equivalent | Change makes no difference in observable behavior within the considered domain | Verify through analysis and record rationale for excluding from evaluation |

Some tools do not automatically detect equivalent mutants. This status usually requires developer review. Also distinguish `No coverage` from `Survived`: the first shows a missing execution path; the second shows selected tests ran without failing the mutant. Depending on the tool, reports may provide additional statuses or details on selected tests.

Do not lump timeouts, compile errors, or equivalent mutants into killed mutants just to make the score look better. Follow the tool's conventions and clearly disclose which statuses are counted in reports.

## Workflow for Reading a Surviving Mutant

When opening a `Survived` mutant, analyze it in sequence:

1. **Identify location:** note the modified class, method, line, and expression.
2. **Read mutation description:** inspect which operator, constant, return value, or call changed.
3. **Compare semantics:** write down clearly what the original code does and what the mutant does, especially at boundary values.
4. **Find a distinguishing input:** choose a valid input where the two versions produce different outcomes.
5. **Check the contract:** confirm which outcome the business requires.
6. **Check test scope:** see which tests execute that site and which assertions observe the outcome.
7. **Classify root cause:** missing path, missing data, weak assertion, wrong oracle, equivalent mutant, or out-of-scope risk.
8. **Decide:** add a test, fix an existing test, fix code if a real bug is found, or document why no new test is needed.
9. **Verify:** run the new test on original code and the mutant; the test must pass on original code and fail for the right reason on the mutant.

Do not start by reading the entire report or adding many random cases. One mutant usually needs only one small example to expose the difference. Keeping analysis close to the contract keeps new tests readable and less coupled to implementation details.

## Diagnosing: No Test Covers the Mutated Location

If the report indicates `No coverage`, first confirm whether that code region belongs to behavior needing protection. It might be an important untested error branch; it might also be unused code, generated code, or a branch unreachable within the valid input domain.

Example:

```java
public int discountRate(long subtotal) {
    if (subtotal < 0) {
        throw new IllegalArgumentException("subtotal must be non-negative");
    }
    return subtotal >= 500_000L ? 5 : 0;
}
```

If no test passes a negative subtotal, the validation branch may remain uncovered. If the contract requires rejecting negative numbers, add an example:

```java
@Test
void rejectsNegativeSubtotal() {
    DiscountPolicy policy = new DiscountPolicy();

    assertThrows(
        IllegalArgumentException.class,
        () -> policy.discountRate(-1L)
    );
}
```

If the uncovered site is a branch impossible under the data type or an invariant already protected at an earlier boundary, verify that fact. Do not construct invalid data via reflection or break invariants solely to make the tool report higher coverage, unless the specific goal of the test is checking defense against invalid state.

## Diagnosing: Tests Ran Yet the Mutant Survived

This situation requires inspecting assertions and data closely. The code may have been executed, yet the test failed to observe the difference.

For example, the test only checks that the result is non-null:

```java
@Test
void calculatesDiscount() {
    DiscountPolicy policy = new DiscountPolicy();

    Integer rate = policy.discountRate(500_000L);

    assertNotNull(rate);
}
```

If the mutant returns `0` instead of `5`, the test still passes. A more appropriate assertion verifies the business result:

```java
@Test
void appliesFivePercentAtMinimumEligibleSubtotal() {
    DiscountPolicy policy = new DiscountPolicy();

    assertEquals(5, policy.discountRate(500_000L));
}
```

Do not mechanically replace every `assertNotNull` with a fixed value. Identify the exact contract to protect. For an API returning an optional object, `assertNotNull` can be part of the check, but meaningful contents or states usually need verification as well.

## Reading Mutants That Change Conditional Operators

Mutants altering comparison operators often expose gaps at boundary values. Build a table of values handled differently by original code and mutant before writing tests.

For example, a rule allows up to three attempts:

```java
boolean canRetry(int attempts, int maxAttempts) {
    return attempts < maxAttempts;
}
```

A mutant can change `<` to `<=`. When `attempts` equals `maxAttempts`, original code returns `false`, while the mutant returns `true`.

| attempts | maxAttempts | Original `<` | Mutant `<=` |
|---:|---:|---|---|
| 1 | 3 | true | true |
| 2 | 3 | true | true |
| 3 | 3 | false | true |
| 4 | 3 | false | false |

A test at 1 or 2 does not distinguish the two versions. Only a test right at the limit catches the deviation:

```java
@Test
void doesNotRetryWhenMaximumAttemptsHaveBeenReached() {
    assertFalse(policy.canRetry(3, 3));
}
```

The same technique applies to `>=`/`>`, `<=`/`<`, `&&`/`||` conditions, and empty-check branches. Choose data based on where two expressions produce different outcomes, rather than just adding more cases around the code region.

## Reading Mutants That Change Return Values

A mutant may replace a return value with a constant or default value. Check whether that outcome can be distinguished by existing assertions.

Example:

```java
public int retryLimitFor(Plan plan) {
    return plan == Plan.PREMIUM ? 5 : 2;
}
```

If tests only check the Premium plan, a mutant can alter the Basic branch result and survive. Test all meaningful branches:

```java
@ParameterizedTest
@CsvSource({
    "PREMIUM, 5",
    "BASIC, 2"
})
void returnsRetryLimitForEachPlan(Plan plan, int expectedLimit) {
    assertEquals(expectedLimit, policy.retryLimitFor(plan));
}
```

If a mutant changes `return 5` to `return 4`, the test must compare against an independently determined expected value. Avoid computing expected values by calling the same production method or using the same logic expression; if both sides share a bug, the test may fail to detect it.

## Reading Mutants That Remove Calls or Side Effects

Some mutation operators delete method calls or alter behavior with side effects. These mutants can survive if tests only verify return values without checking contracted side effects.

For example, when an order is confirmed, the system must persist the new state:

```java
public void confirm(Order order) {
    order.confirm();
    repository.save(order);
}
```

If a mutant deletes `repository.save(order)`, a test checking only `order.status()` may remain green because the in-memory object transitioned state. If the service contract requires the state to be persisted durably, the test must observe through the repository boundary or an integration test:

```java
service.confirm(orderId);

Order saved = repository.findById(orderId).orElseThrow();
assertEquals(OrderStatus.CONFIRMED, saved.status());
```

In unit tests, the repository can be an in-memory fake. In integration tests, a real database is needed if the goal is verifying SQL and transactions. Choose the test layer by risk; do not mock every internal call if public state outcomes suffice to protect the contract.

## Distinguishing Surviving Mutants from Equivalent Mutants

An equivalent mutant is a variant that does not alter observable behavior within the valid input domain under consideration. For example, replacing one expression with another that produces the same result for all valid values can yield an equivalent mutant. No valid test can make it fail without changing the contract or supplying inputs outside the valid domain.

To evaluate whether a mutant may be equivalent:

- Identify the input conditions and invariants of the domain.
- Compare the semantics of both versions across the entire valid domain, not just a few examples.
- Check for observable differences in return values, state, exceptions, or side effects.
- Determine whether the difference belongs to the contract or appears only for forbidden inputs.
- Record the reason along with evidence when marking a mutant equivalent under team process.

Never call a mutant equivalent merely because it is hard to write a test or because current tests fail to kill it. If a valid input exists that makes the two versions differ, the mutant is not equivalent; it is an opportunity to find a valuable example.

## Distinguishing Surviving Mutants from Faults in the Test Suite

Sometimes a mutant survives not because of missing assertions, but because tests did not run or did not run properly. Before modifying tests, verify:

- Did the tool select tests to run for that mutant?
- Are tests disabled, filtered by tags, or excluded from the mutation task?
- Do tests depend on external data, time, execution order, or shared state?
- Were tests skipped due to environment conditions?
- Was the mutant code compiled and loaded properly?
- Is the report stale relative to current source?

If a test fails on original code, mutation results are unreliable until the suite is stabilized. If a test fails due to an environment error during a mutant run, do not treat it as a killed mutant. Distinguish assertion failures caused by wrong behavior from database initialization errors, network timeouts, or runtime configuration errors.

## Reading Reports in Priority Order

When many mutants survive, prioritize by impact rather than processing in display order. A practical reading order:

1. Start with mutants in critical business logic such as money, permissions, states, limits, and data.
2. Prioritize mutants that alter public outcomes or remove a required side effect.
3. Inspect mutants in boundary conditions before mutants changing low-impact expressions.
4. Review uncovered areas to identify behaviors lacking examples.
5. Group similar mutants sharing one root cause, such as multiple threshold conditions missing cases right at the boundary.
6. Record equivalent, non-viable, or out-of-scope mutants with clear rationales.

A mutant in critical data transformation code can deserve higher priority than many mutants in simple getters. Risk-based evaluation helps the team invest analysis time in the right places.

## Example: Reading a Simulated Report

Suppose a report for a `ShippingPolicy` class shows the following results:

| Location | Mutation | Status | Initial assessment |
|---|---|---|---|
| Line 18 | `>=` to `>` | Survived | Possibly missing test right at threshold |
| Line 24 | `return 30_000` to `return 0` | Killed | Open failing test to confirm it verifies fee below threshold |
| Line 31 | Removed call `repository.save` | Survived | Test may only check in-memory object |
| Line 42 | Altered negative input check branch | No coverage | No test executes branch or test was not selected |
| Line 50 | Altered expression in branch unreachable per invariant | Survived | Check valid domain and potential equivalence |

Do not read the table as an automatic to-do list. For line 18, add an example at the exact threshold if required by the contract. For line 31, determine whether the service commits durable persistence or only updates the object; choose an appropriate fake or database integration test. For line 42, check whether negative input is allowed to reach this class. For line 50, exclude the mutant only after semantic analysis and invariant verification.

A good investigation note might state: "Mutant changing `>=` to `>` survived because tests only used 499,999 and 500,001. Business rule includes the exact value 500,000. Added test at threshold, confirmed green on original code and killed on mutant." This note helps reviewers understand both root cause and decision.

## Using PIT to Investigate Mutants in Java

PIT (Pitest) is a popular mutation testing tool in the Java ecosystem. Depending on Gradle or Maven configuration and plugin version, reports typically let you inspect class, method, line of code, mutation operator, mutant status, and related tests.

When using PIT, you can follow these steps:

1. Run the normal test suite first and ensure the entire suite is green.
2. Run the mutation task for the package or class under assessment.
3. Open the HTML report or corresponding output for your plugin version.
4. Filter `SURVIVED` and `NO_COVERAGE` mutants.
5. Open source locations and read mutation descriptions.
6. Check which tests PIT selected to run or reported as related, if available.
7. Run target tests standalone on original code to confirm test stability.
8. Create or verify a behavior-distinguishing test and re-run mutation.

Task names, report paths, and status details depend on the plugin and project configuration. Use the tasks declared in the current build and documentation for your PIT version; do not assume all Gradle projects share the same task names.

PIT optimizes by selecting tests likely related to the mutated region. Therefore, if the report says a mutant survived, verify selected tests and mutation scope. If necessary tests were excluded by tags, package filters, or configuration, adjust the run scope before concluding the test suite is weak.

## Mutation Score Does Not Replace Reading Mutants

Mutation score summarizes the percentage of killed mutants within the group counted under the tool's convention. A score does not tell you which mutants survived, whether deviations are severe, or whether the test suite is locking onto implementation details.

Two packages with the same score can carry very different risks. A package with one surviving mutant in a payment condition can be far more concerning than a package with several surviving mutants in non-critical formatting logic. Therefore:

- Read each surviving mutant in high-risk areas.
- Do not compare scores across reports with different operators, scopes, or conventions.
- Track trends and causes of change rather than setting only an absolute threshold.
- Document equivalent mutants and exclusion reasons.
- Do not add tests just to raise the score if the difference is outside the contract.

Mutation score is an indicator for choosing where to investigate, not a complete measure of product quality.

## From a Surviving Mutant Back to a Red–Green–Refactor Cycle

Once a mutant is confirmed to represent a meaningful deviation, bring the finding back into the TDD workflow:

1. **Red:** write a test describing the behavior to protect. Run on current code to verify the test passes; run on the mutant to verify the test fails on the right assertion.
2. **Green:** if current production code is wrong, make the minimal fix so the test passes. If original code is already right and only the test was missing, keep production code, add the test, and confirm the suite is green.
3. **Refactor:** improve test naming, fixtures, or structure without losing the ability to detect the mutant.
4. **Re-assess:** run target tests, relevant suites, and mutation testing within an appropriate scope.

Not every mutant requires changing code. If original code is correct per the contract, what needs improvement is usually data or assertions. If original code is wrong, the mutant simply helped uncover a class of deviation; the new test must describe the requirement before implementing the fix.

## Common Mistakes When Reading Surviving Mutants

- **Adding tests without understanding the mutation:** the new test may fail to distinguish original code from the mutant. First write down the two different outcomes.
- **Looking only at the code line:** an expression can depend on an invariant elsewhere. Read the contract and related data flow within the code scope being assessed.
- **Confusing `No coverage` with `Survived`:** an untraversed case differs from a traversed case where assertions failed to detect it.
- **Treating every surviving mutant as a defect:** some variants are equivalent or outside the contract. Semantic analysis is needed.
- **Treating every killed mutant as a success:** tests can fail due to environment or unrelated errors. Open results and verify the cause.
- **Using invalid out-of-domain data:** tests may kill mutants without protecting committed behavior. Define the valid input domain first.
- **Checking implementation details:** assertions on internal call ordering can make tests brittle. Prefer public outcomes unless the interaction itself is contracted.
- **Ignoring side effects:** tests checking only in-memory objects while requirements demand durable persistence or event emission. Choose the right observation boundary.
- **Ignoring unstable tests:** flaky tests can cause mutation results to vary between runs. Stabilize the suite before assessing.
- **Running mutation on too broad a scope initially:** large reports and long runtimes. Start from high-risk packages or behaviors.
- **Chasing score at all costs:** writing tests for equivalent mutants or non-contract changes. Document limits and prioritize real risks.

## Surviving Mutant Investigation Checklist

- [ ] Identified class, method, line, and mutation operator.
- [ ] Clearly described the behavior of original code and mutant.
- [ ] Found a valid input where the two versions differ.
- [ ] Confirmed whether the difference violates the business contract.
- [ ] Distinguished `Survived`, `No coverage`, `Timed out`, `Non-viable`, and `Equivalent`.
- [ ] Checked that relevant tests actually ran and are stable.
- [ ] Identified whether root cause is missing path, data, assertion, or oracle.
- [ ] If adding a test, assertions verify observable outcomes and independent expectations.
- [ ] New test passes on original code and fails target mutant for the right reason.
- [ ] Did not add tests for out-of-contract differences or equivalent mutants without justification.
- [ ] Recorded decisions and remaining risks so reviewers understand.

## Conclusion

A surviving mutant is an invitation to investigate how the test suite distinguishes correct from incorrect behavior. Read the changed location and operator, compare semantics, find a valid input where the two versions produce different results, and check against the contract. Distinguish surviving mutants from uncovered areas, timeouts, compile errors, and equivalent mutants; each status requires its own handling. When the difference is a meaningful deviation, write a test with clear data and observable assertions, and confirm it passes on original code and kills the mutant. This approach turns mutation testing into a tool for improving Red–Green–Refactor examples, rather than just a race for mutation score.
