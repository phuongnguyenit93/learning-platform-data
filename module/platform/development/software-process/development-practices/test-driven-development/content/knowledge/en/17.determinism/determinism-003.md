# Controlling Random Number Generators and Capturing Failure Reproduction Data

In Test-Driven Development (TDD), a test needs to provide reliable feedback: the same code, inputs, and controlled execution conditions must lead to the same result. However, many features involve randomness, such as picking prizes, assigning experiments, shuffling lists, generating sample data, or simulating load. If tests let a random number generator run without controlling its source of values, bugs may appear only intermittently and be very hard to reproduce.

The solution is to route the random source across a controllable boundary, use fixed seeds or deterministic sequences in tests, and capture complete information from any failing run. When a bug is found, the team needs enough data to replay that exact case, investigate the root cause, write a stable regression test, and continue the Red–Green–Refactor cycle.

A seed is an important part of reproducibility, though it is not always sufficient on its own. The generation algorithm, call order, execution threads, runtime version, and generated inputs can all affect the outcome. Therefore, best practice is to record both the seed and the specific failing case, along with the necessary environment details.

## Learning Objectives

After this lesson, you will be able to:

- Explain why uncontrolled randomness can create flaky tests.
- Pass a random number generator from the outside so tests can control it.
- Use a fixed seed to reproduce the same pseudo-random sequence under compatible conditions.
- Build fakes or deterministic value sources to test branches and boundary cases.
- Record the seed, algorithm, failing case index, and specific input data.
- Distinguish reproducing a random sequence from reproducing an exact observed bug.
- Turn a random failure into a stable regression test in a TDD workflow.
- Avoid using pseudo-random generators or predictable seeds for security purposes in production.

## 1. Randomness and Determinism in Testing

A pseudo-random number generator (PRNG) produces a sequence of numbers that appears random from an initial state. Given the same algorithm and the same seed, it generally produces the same sequence of values. This property is very useful for testing: we can choose a seed to generate diverse data while still being able to replay the exact same sequence.

For example, a dice-rolling game might use random numbers to select an outcome from 1 to 6. If a test directly calls an arbitrarily initialized random source, each run may verify a different result. If the source is initialized with a known seed, the sequence of outcomes can be regenerated under the same conditions.

### Separating the Random Source from Input Data

In design, a random number generator is a dependency. The generated data is an input to the rule being tested. Separating these two concerns lets tests control the data without modifying business logic.

For example:

- `PrizeSelector` is responsible for picking a prize from a list.
- `RandomGenerator` supplies the index to select.
- The list of prizes is the input data for the call.

One test can replace the random source with a deterministic one to verify the first element, last element, or boundary indices. Another test can use a seed to exercise many pseudo-random cases.

### Why Can Random Tests Be Flaky?

A test may pass on one run and fail on another because:

- The seed changes on every run and the test does not log the seed.
- A rare case only surfaces after many data-generation iterations.
- Tests share a generator or global state, causing execution order to alter the sequence.
- Tests run in parallel and multiple threads share a stateful generator.
- Code changes the number of RNG calls, shifting subsequent values out of their previous positions.
- The algorithm or runtime version changes, producing a different sequence of values.
- The test logs only the seed without logging the specific input data and cannot recreate the same execution path.

Having random numbers does not automatically make a test nondeterministic. A test using a fixed seed, an isolated source, and controlled conditions can be repeatable. Risk arises when the random source or associated state is unmanaged.

## 2. Passing the Random Number Generator Across a Dependency Boundary

Avoid calling `new Random()` or accessing a global generator directly inside business logic. Pass the generator into the component that needs it. This follows Dependency Injection: production code receives a collaborator from the outside, while tests can supply a deterministic source.

### Example with Java 17 and Above

Java provides the `RandomGenerator` interface in the `java.util.random` package. Classes like `Random` implement this interface. We can accept the interface in the constructor:

```java
import java.util.List;
import java.util.Objects;
import java.util.random.RandomGenerator;

public final class PrizeSelector {
    private final RandomGenerator random;

    public PrizeSelector(RandomGenerator random) {
        this.random = Objects.requireNonNull(random);
    }

    public Prize select(List<Prize> prizes) {
        Objects.requireNonNull(prizes);
        if (prizes.isEmpty()) {
            throw new IllegalArgumentException("Prize list must not be empty");
        }

        int index = random.nextInt(prizes.size());
        return prizes.get(index);
    }
}
```

`PrizeSelector` does not choose the algorithm or seed itself. Responsibility for constructing the random source lives where the application is wired up. Tests can pass a fixed source or a fake returning a specified index.

At the application's composition root, create a generator suited to the purpose:

```java
import java.util.Random;
import java.util.random.RandomGenerator;

RandomGenerator random = new Random();
PrizeSelector selector = new PrizeSelector(random);
```

In production, `Random`'s default seed is initialized automatically. When a simulation session or replayable job needs to be reproduced, the application can accept a seed from controlled configuration and log that seed alongside the job ID. Do not use a fixed seed for all users if doing so removes desired product randomness.

### If the Project Uses an Older Java Version

For Java versions without `RandomGenerator`, you can inject `java.util.Random` directly or create a small interface containing only the operations the application needs. Only create a custom abstraction when it helps control the dependency or express a meaningful contract; there is no need to wrap the standard library just to add an extra layer.

## 3. Using a Deterministic Fake Source for Specific Cases

A fixed seed is useful when testing a pseudo-random sequence. However, for a unit test verifying a specific branch, a fake returning a known value is usually clearer. The test does not have to rely on an RNG algorithm to hit the exact case.

Example fake for `RandomGenerator`:

```java
import java.util.random.RandomGenerator;

final class FixedRandomGenerator implements RandomGenerator {
    private final int value;

    FixedRandomGenerator(int value) {
        this.value = value;
    }

    @Override
    public long nextLong() {
        return value;
    }

    @Override
    public int nextInt(int bound) {
        if (value < 0 || value >= bound) {
            throw new IllegalArgumentException("Configured value is outside the bound");
        }
        return value;
    }
}
```

The test can control which item is picked:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class PrizeSelectorTest {
    @Test
    void selectsTheItemAtTheGeneratedIndex() {
        Prize first = new Prize("BOOK");
        Prize second = new Prize("MUG");
        Prize third = new Prize("VOUCHER");
        PrizeSelector selector = new PrizeSelector(new FixedRandomGenerator(1));

        Prize selected = selector.select(List.of(first, second, third));

        assertEquals(second, selected);
    }
}
```

This test verifies that `PrizeSelector` uses the received index to pick an element. It does not test the statistical distribution quality of the algorithm. Those are two different goals and should have separate tests.

### Testing Boundary Cases

For a list with three elements, the valid indices are 0, 1, and 2. Use deterministic sources to test:

- The first index (`0`) picks the first element.
- The last valid index (`size - 1`) picks the last element.
- An empty list is rejected before asking the RNG to generate an index.
- An out-of-range index is rejected by the fake or is not produced by a valid RNG.

Unit tests should verify the component's logic. There is no need to test whether an RNG algorithm produces a proper distribution if that is not the responsibility of the component under test.

## 4. Using a Fixed Seed to Reproduce a Pseudo-Random Sequence

A seed is the initial state used to generate a pseudo-random sequence. When using the same algorithm, the same seed, and the same call sequence, tests can recreate the same sequence under compatible conditions.

Example with `java.util.Random`:

```java
import java.util.Random;
import java.util.random.RandomGenerator;

long seed = 0x5EED_C0DEL;
RandomGenerator random = new Random(seed);
PrizeSelector selector = new PrizeSelector(random);
```

Each time a new `Random` is created with this seed, the generated sequence repeats according to `java.util.Random`'s algorithm. It is important to create a fresh source for each test or independent case. If multiple tests share one instance, the number of calls made by an earlier test will shift the starting point for subsequent tests.

### A Test Confirming Replayability

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Random;
import org.junit.jupiter.api.Test;

class RandomReplayTest {
    @Test
    void sameSeedProducesSameSequenceForTheSameGenerator() {
        long seed = 0x5EED_C0DEL;
        Random first = new Random(seed);
        Random replay = new Random(seed);

        for (int i = 0; i < 100; i++) {
            assertEquals(first.nextInt(6), replay.nextInt(6));
        }
    }
}
```

The test illustrates that two `Random` instances initialized with the same seed generate the same sequence in the same environment. This is a check of source reproducibility, not a business test for `PrizeSelector`. Business tests should check the concrete outputs or rules the application guarantees.

### A Seed Is Not the Entire State

To reproduce a bug, you may need more than just the seed:

- The name of the RNG algorithm or class used.
- The runtime and library versions that affect the algorithm.
- The number of calls before the failure occurred.
- The order of calls and parameters passed to the RNG.
- Whether multiple threads or tasks share the RNG.
- Other non-random inputs such as fixture data, clock, locale, and configuration.

If a test changes from one `nextInt` call to two calls, every subsequent value in the sequence can change. The old seed remains identical, yet the failure might not reproduce because the call flow changed. Hence, save the exact input case that triggered the failure as well.

## 5. Capturing Reproduction Information When a Test Fails

When a random test fails, the first priority is preserving evidence. Do not re-run the test multiple times before recording the details; the next run may generate different data and lose the original failure case.

A sufficient bug report should record the following information:

| Information | Why it is needed |
|---|---|
| Seed | Recreates the PRNG's initial state |
| RNG algorithm or class | The same seed with a different algorithm produces a different sequence |
| Java/runtime and library versions | Some algorithms or implementations can change across versions |
| Test name and property name | Identifies which rule failed |
| Case index or call count | Locates the exact position in the generated sequence |
| Specific generated inputs | Replays the case even if the RNG call sequence changes |
| Expected and actual results | Shows the observed discrepancy |
| Stack trace or error message | Pinpoints the failure site |
| Commit or revision | Identifies the exact version of code executed |
| Relevant configuration | Reproduces locale, timezone, environment, and run flags |

### Example of Logging the Seed and Failing Case in JUnit

A test generating multiple cases with a fixed seed or a seed passed from the test runner:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Random;
import org.junit.jupiter.api.Test;

class LineTotalPropertyTest {
    @Test
    void lineTotalMatchesPriceTimesQuantity() {
        long seed = Long.getLong("test.seed", 0x5EED_C0DEL);
        Random random = new Random(seed);
        LineTotalCalculator calculator = new LineTotalCalculator();

        for (int caseIndex = 0; caseIndex < 1000; caseIndex++) {
            int unitPriceInCents = random.nextInt(0, 1_000_001);
            int quantity = random.nextInt(0, 100_001);
            long expected = (long) unitPriceInCents * quantity;
            long actual = calculator.calculate(unitPriceInCents, quantity);

            assertEquals(
                    expected,
                    actual,
                    "seed=" + seed
                            + ", caseIndex=" + caseIndex
                            + ", unitPriceInCents=" + unitPriceInCents
                            + ", quantity=" + quantity);
        }
    }
}
```

The test uses a repeatable default seed and allows overriding the seed via the `test.seed` system property. When the assertion fails, the message records the seed, the case index, and both input values. This example can catch an overflow bug if the implementation multiplies two integers as `int` before converting to `long`.

In CI, if running with varying seeds, log the active seed in each test run's output. On failure, copy the seed and inputs into the bug report or issue. Never record just a single line saying "random test failed"; that information is not enough to reproduce it.

### Save the Concrete Input, Not Just the Seed

A seed is how you recreate a sequence. Concrete inputs are how you recreate an example. If a bug is found at `caseIndex=527`, record the `unitPriceInCents` and `quantity` for that case. You can turn that example directly into a fixed regression test:

```java
@Test
void handlesThePreviouslyFailingLargeLineTotal() {
    LineTotalCalculator calculator = new LineTotalCalculator();

    assertEquals(
            73_420_000_000L,
            calculator.calculate(734_200, 100_000));
}
```

The numbers in the example illustrate a case that could be saved; when writing an actual regression test, use the exact data captured from the failure. A fixed regression test does not depend on seeds, RNG ordering, or prior call counts.

## 6. Replaying Bugs at Multiple Levels

When you have a bug report, choose the replay approach suited to the recorded information.

### Level 1: Replay with Concrete Inputs

This is usually the most stable approach. Create a dedicated test with the exact data that caused the failure. If the failure occurs, you can investigate the logic without regenerating the whole sequence.

### Level 2: Replay with Seed and Case Index

Create a new RNG with the recorded seed, execute the same sequence of calls, and stop at the failing case index. Keep the algorithm, call count, call order, and auxiliary data identical.

### Level 3: Replay the Entire Scenario

If the bug depends on multiple random actions or accumulated state, replay the entire scenario from the beginning. Record every input and step performed, not just the final value.

### Level 4: Replay in an Equivalent Environment

If the bug involves concurrency, processing order, runtime version, or library version, recreate those conditions. The same seed cannot reproduce a race condition if thread scheduling or thread count differs.

## 7. Turning a Random Failure into a Regression Test in TDD

Once a failure is reproduced, turn it into an explicit test example before fixing the code. Workflow:

1. Save a report containing the seed, algorithm, input case, actual result, and revision.
2. Create a regression test using the concrete input that caused the failure.
3. Run the test to confirm it is Red because of the bug to be fixed.
4. Write the minimal implementation to make the test turn Green.
5. Re-run related tests, including the seeded test and the fixed regression test.
6. Refactor if needed, preserving the confirmed behavior.
7. Retain the seed or random scenario in a supplementary test if it still provides distinct test value.

Regression tests should describe the condition and outcome directly. If a bug occurs with an empty list, a maximum value, or a specific combination of states, a fixed test for that case is usually easier to read and more durable than relying on an RNG in hopes the situation recurs.

### When to Keep the Seeded Test?

Keep the seeded test when it verifies a property across many inputs or uncovers interactions among cases not yet covered by fixed tests. For instance, a property test might run hundreds of values to check a calculation invariant.

At the same time, keep the fixed regression test for the case that failed. That way, critical bugs are guarded on every run while data-generating tests continue exploring new cases.

## 8. Property-Based Testing and Random Data Generation

Property-based testing verifies a general rule across many automatically generated inputs. Rather than asserting only a single example, the test asserts an invariant that must hold over an entire data domain.

For example, for a line-total calculation:

- With non-negative unit price and quantity, the total is non-negative.
- The total equals unit price multiplied by quantity within the non-overflow range.
- Recomputing the same inputs always produces the same result.
- Adding a line item with zero value does not change the total.

These properties complement concrete boundary examples such as price 0, quantity 0, and the maximum supported value.

### Using a Property-Based Testing Framework

Libraries such as jqwik can generate data, manage seeds, try numerous cases, and shrink a failing input down to a simpler example. When using a framework:

- Read how the framework stores and passes seeds.
- Enable printing the seed on test failure.
- Save the counterexample after shrinking as well.
- Keep the number of tries aligned with CI time budgets.
- Understand that changing a generator or property can change the generated case sequence.

A framework report can provide the seed and counterexample. The counterexample after shrinking is often the best data for creating a regression test because it is small and focused on the root cause.

### Shrinking Does Not Replace Capturing Evidence

Shrinking tries to find a smaller input that still causes the property to fail. It helps developers understand the bug, yet information from the original run and the shrunk result should both be kept. Some bugs appear only in a sequence of actions or accumulated state; a single shrunk value alone may not be enough to reproduce the entire cause.

## 9. Preventing Other Nondeterministic Sources from Skewing Results

Controlling the RNG addresses only one part of determinism. If a test still depends on time, network, collection ordering, or global state, a fixed seed does not guarantee repeatability.

Also control:

- **Time:** inject `Clock` and use `Clock.fixed` for tests needing a specific instant.
- **Data:** create isolated fixtures per test and do not depend on changing live data.
- **Ordering:** sort data before comparing if ordering is not guaranteed by the source.
- **Network:** use stubs or test servers; do not rely on public services in unit tests.
- **Locale and timezone:** set explicit values when formatting or parsing dates, numbers, and currency.
- **Parallelism:** avoid sharing mutable RNGs across tests; use a separate instance or stream per task.
- **Configuration:** record profiles, runtime flags, and library versions that affect outcomes.

### Shared RNGs and Parallel Tests

Do not let multiple tests call a shared static stateful RNG variable. One test's outcome will depend on how many calls another test made and can change during parallel execution.

Create a separate RNG per test or pass a distinct source to each task. For algorithms needing stream splitting across parallel tasks, choose a splitting mechanism supported by the library and record both the seed and the splitting rules. Do not arbitrarily derive seeds via addition if that can produce correlated or overlapping streams.

## 10. Choosing an RNG Algorithm and Recording Its Identity

Java provides multiple `RandomGenerator` implementations. Different algorithms vary in speed, statistical quality, stream-splitting capability, and intended use. Do not record just a numeric seed and assume any RNG will produce the same sequence.

When long-term reproducibility is needed, explicitly record:

- The class name or algorithm name.
- The seed and how the seed maps to initial state.
- The Java and library versions.
- How streams are split if running in parallel.
- The order and count of calls before the failure occurred.

For example, `new Random(seed)` and another generator initialized with the same seed do not produce the same sequence. With `RandomGeneratorFactory`, record the chosen algorithm name and relevant configuration. If an application needs to reproduce a simulation across multiple runtime versions, define the algorithm guarantee clearly and store the generated input data so you do not rely solely on runtime sequence regeneration.

### Do Not Use Test RNGs for Security

`Random` and many general-purpose PRNGs are unsuitable for generating authentication tokens, password reset codes, keys, or data that must resist guessing. In security scenarios, use `SecureRandom` or the platform's recommended cryptographic secret generator.

Tests can inject a deterministic fake source through an abstraction to verify token-handling logic, but production implementations must continue using a cryptographically secure source. Never hardcode seeds, never log secret seeds, and never replace `SecureRandom` with a predictable RNG just to simplify testing.

## 11. Recording and Sharing Reproducible Bugs

A random bug report needs enough information for someone else to reproduce it without guessing. You can use the following template:

```text
Test/property:
Commit or revision:
Run timestamp and environment:
Java/runtime version:
RNG class/algorithm:
Seed:
Trial count or case index:
RNG call count before failure:
Generated inputs:
Shrunk counterexample (if any):
Expected result:
Actual result:
Exception/stack trace:
Replay command:
```

Example command to replay a seed in Gradle:

```bash
./gradlew test --tests '*LineTotalPropertyTest' -Dtest.seed=1592639710
```

The command illustrates passing a seed via a system property; the test must read that property as in the earlier example. Use the test name and task syntax appropriate for your project. If running from an IDE, record the corresponding run configuration.

### What Information Should Not Be Logged?

Do not log tokens, passwords, private keys, personal data, or sensitive payloads simply to aid bug reproduction. Replace them with synthetic data or fake identifiers. If a seed or RNG state could expose sensitive data due to how the system uses it, treat it as protected data and follow the project's log retention policy.

## 12. Workflow for Investigating a Failing Random Test

When CI or a developer's machine reports a random test failure, proceed in order:

1. **Preserve the logs:** save the seed, algorithm, runtime, revision, case index, input data, and stack trace before re-running.
2. **Replay the exact case:** prefer running a regression test with the concrete input; if unavailable, replay the seed and call sequence.
3. **Confirm repeatability:** re-run the same test under similar conditions to determine whether the failure reproduces consistently.
4. **Narrow down the cause:** inspect arithmetic, numeric boundaries, RNG call order, shared state, and other nondeterministic sources.
5. **Create a regression test:** turn the failing input into a fixed example and verify it is Red before fixing.
6. **Apply the minimal fix:** implement the change needed to turn the regression test Green.
7. **Run related tests:** run the regression test, the property test with the recorded seed, and the component's test suite.
8. **Document the outcome:** record the root cause, minimized data, and replay instructions in the bug report or change history.

If it does not reproduce with the seed, check whether the algorithm, call count, execution order, or environment differed. Never conclude a bug is gone just because a single re-run passed.

## 13. Common Mistakes

- **Using a fresh seed per test without logging it:** the test fails but cannot be reproduced. Log the seed and inputs as the run executes.
- **Saving only the seed:** sequences can shift due to algorithm, call counts, or runtime version. Save both the algorithm and the concrete counterexample.
- **Using one global RNG for the whole suite:** results depend on test order and parallel execution. Create a separate source per test or task.
- **Using randomness to test a deterministic branch:** the test might fail to hit the intended branch. Use a fake returning a specific value.
- **Re-running until Green:** masks flaky bugs and destroys evidence. Preserve the first failure.
- **Omitting the case index or call count:** makes locating the failure in the sequence difficult. Record the index and generated data.
- **Keeping only the property test without a regression test:** a critical bug case might not appear on every run. Add a fixed test for the counterexample.
- **Assuming the same seed means all RNGs behave identically:** each algorithm has its own sequence. Record the generator's identity.
- **Ignoring parallelism and shared state:** a seed does not recreate thread scheduling. Isolate RNGs and control concurrency conditions.
- **Using a general-purpose PRNG for security tokens:** outputs can be predicted. Use a cryptographic random source for sensitive data.
- **Logging full sensitive payloads:** reproducibility must not leak secrets. Use synthetic fixtures and strip sensitive fields.

## 14. Checklist for Controlling RNGs and Reproducing Failures

Before finalizing tests with random data, verify:

- [ ] The random source is passed in from outside rather than hidden inside business logic.
- [ ] Tests use an isolated source or deterministic fake without unintended shared mutable state.
- [ ] Important branches and boundary cases are tested with concrete values.
- [ ] Seeds are fixed or logged when running with varying seeds.
- [ ] The RNG algorithm/class name and runtime version are recorded when long-term reproducibility is needed.
- [ ] Case index, call count, and concrete inputs are saved on failure.
- [ ] Assertion messages or test reports contain enough data to replay.
- [ ] Shrunk counterexamples are saved when using property-based testing.
- [ ] Fixed regression tests are added for known failing cases.
- [ ] Other nondeterministic sources such as time, locale, and external data are controlled.
- [ ] Parallel tests do not unintentionally share a stateful RNG.
- [ ] Predictable seeds or PRNGs are not used for security features in production.
- [ ] Logs do not contain tokens, keys, or sensitive data.

Controlling random number generators lets tests both explore diverse cases and remain reproducible. Inject RNGs from outside, use deterministic sources for specific branches, log seeds along with algorithms and inputs on failure, and turn counterexamples into fixed regression tests. This practice keeps TDD feedback trustworthy, aids investigation of rare bugs, and allows the team to keep improving the design without losing gathered evidence.
