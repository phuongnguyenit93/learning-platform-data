# Characteristics of Fast, Independent, Repeatable, and Self-Validating Tests

In Test-Driven Development (TDD), tests are the primary source of feedback in every Red–Green–Refactor cycle. For that feedback to be useful, the test suite must run fast enough that developers want to run it frequently, operate independently so one test does not corrupt another's result, yield the same outcome when rerun under the same conditions, and determine pass or fail on its own.

These four characteristics reinforce one another. Slow tests disrupt development flow; order-dependent tests undermine trust in results; non-repeatable tests create flaky failures; non-self-validating tests force readers to inspect logs or check manually. As those problems accumulate, teams run tests less often and lose the fast feedback benefits TDD requires.

## Learning Objectives

After this lesson, you will be able to:

- Explain why tests in TDD must be fast, independent, repeatable, and self-validating.
- Identify sources of slowness, cross-test coupling, non-determinism, and ambiguous test results.
- Use JUnit 5, isolated fixtures, and test doubles to write stable tests.
- Control time, data, network, and external resources in tests.
- Design meaningful assertions and organize tests by appropriate execution cost.
- Investigate flaky tests without hiding root causes.

## 1. The Four Characteristics and Their Role in TDD

| Characteristic | Meaning | Self-check question |
|---|---|---|
| Fast | Returns results quickly to sustain the feedback loop | Can I run this test frequently without waiting long? |
| Independent | Can run alone, with the suite, or in any order with unchanged results | Does this test rely on data or state created by another test? |
| Repeatable | Same code, inputs, and controlled conditions produce the same result | Could rerunning this test yield a different result just due to time, network, or environment? |
| Self-validating | The test determines pass or fail automatically via clear assertions | Can tools report pass/fail without a human reading logs to decide? |

These characteristics are commonly grouped under the FIRST principle. Some formulations of FIRST include T for Timely, emphasizing writing tests on time—before or alongside production code. This lesson focuses on the four characteristics in the title; timeliness is connected to the TDD workflow at the end.

## 2. Fast Tests

Fast tests return results soon enough that a developer can run them after a small change. In TDD, we may run the same test multiple times: first to confirm Red, after implementation to confirm Green, and after each Refactor step to catch regressions. If every run takes minutes, flow breaks down and authors tend to delay running tests.

### Causes of Slow Tests

- Booting the application or entire system when only a small rule needs checking.
- Calling real APIs, hitting the network, or waiting on external services.
- Connecting to a real database and seeding more data than necessary.
- Using `Thread.sleep` to wait for a fixed duration.
- Building huge fixtures, reading many files, or starting containers for every test.
- Repeating shared setup steps that could be prepared more leanly.

Using a real database or service is not always wrong. Integration tests need to verify contracts between real components. However, when the goal is verifying a calculation or a domain rule, network calls and infrastructure startup increase runtime without adding necessary evidence.

### Keep Tests at an Appropriately Small Scope

To check a pure calculation, pass inputs directly and assert on the output. For a service needing a data store, use an in-memory fake. For an external API, a stub can return predefined responses so the test focuses on how the service handles that result.

For example, when testing a shipping fee rule, we do not need to call a payment gateway or database:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void waivesFeeWhenSubtotalReachesThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        BigDecimal fee = calculator.calculate(new BigDecimal("500000"));

        assertEquals(0, fee.compareTo(BigDecimal.ZERO));
    }
}
```

This test constructs a small object, calls one method, and checks the result. It runs fast because it requires no external resources. When you need to verify database queries or HTTP configuration, write integration tests at the proper scope to verify those contracts.

### Do Not Trade Evidence for Speed

A fast test that skips important outcomes is not a good test. Never delete assertions, drop error cases, or replace a dependency with an always-succeeding stub solely to shave off runtime. Keep the verification goal intact, then trim unnecessary overhead in setup and execution scope.

When a suite grows large, it can be grouped by execution cost:

| Group | Typical scope | How it is used |
|---|---|---|
| Unit tests | Functions, domain objects, or services with fake dependencies | Run continuously during development and in every TDD cycle |
| Integration tests | Real databases, message brokers, files, or APIs in controlled environments | Run after related changes and in appropriate pipeline stages |
| End-to-end tests | User flows across multiple components | Run less frequently because setup and execution are usually expensive |

This is an organization by cost and intent, not a rigid rule on counts. Favor many fast tests for small rules and enough integration/E2E tests to protect key boundaries.

## 3. Independent Tests

An independent test can run in isolation or in any order and still produce the right result. It prepares its own required data, manages its own resources, and does not rely on undeclared side effects from another test.

### Signs of Inter-Test Coupling

- Test B passes only if Test A runs first because A creates shared data.
- One test mutates a `static` variable or singleton, leaving a later test with altered state.
- Multiple tests write to the same database record, file, or network port.
- A test relies on element ordering when actual data guarantees no order.
- Tests share a mutable object declared in `@BeforeAll`.
- A test leaves behind uncleaned data or resources after finishing.

When tests depend on one another, running individually may pass while running the whole suite fails. Parallel execution can trigger failures even more often because tests contend for resources.

### Create Fresh Fixtures for Each Test

A fixture is the data and objects prepared to run a test. For stateful objects, create a new instance per test, typically via `@BeforeEach` or directly inside the test method. For example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CartTest {
    private Cart cart;

    @BeforeEach
    void setUp() {
        cart = new Cart();
    }

    @Test
    void startsEmpty() {
        assertEquals(0, cart.itemCount());
    }

    @Test
    void addingItemChangesItemCount() {
        cart.add(new Item("BOOK-1"));

        assertEquals(1, cart.itemCount());
    }
}
```

Each test receives a fresh `Cart`. `addingItemChangesItemCount` does not need to run after `startsEmpty`, and one test's outcome does not alter the other's data.

Avoid placing mutable state in `@BeforeAll` just to avoid recreating fixtures. `@BeforeAll` fits resources that are genuinely shared and never mutated by tests, such as initializing an immutable configuration. If a shared resource holds state, establish explicit isolation or reset mechanisms.

### Isolate Data and Resources

If tests use a database, create isolated data per test or use transactions rolled back afterward. If tests write files, use separate temporary directories. JUnit 5 provides `@TempDir` to supply a temporary directory per test:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportWriterTest {
    @TempDir
    Path tempDirectory;

    @Test
    void createsReportFile() throws Exception {
        Path report = tempDirectory.resolve("report.txt");

        new ReportWriter().write(report, "Monthly summary");

        assertTrue(Files.exists(report));
    }
}
```

JUnit manages the temporary directory lifecycle for the test. Each test gets its own workspace, avoiding collisions with files created by other tests. In a real test, you can also assert on file contents if content is part of the contract.

With test doubles, create separate stubs or fakes for each test so every test controls dependency responses and state. Avoid a global mock whose configuration multiple tests mutate concurrently.

### Do Not Rely on Execution Order

JUnit does not guarantee test order matches declaration order across all configurations. Never use execution order to pass state from one test to another. If you need to test a sequence of actions, put the entire sequence inside a single focused test or create an integration test describing that workflow.

A useful verification technique is running a test individually, running the whole class, shuffling order, or enabling parallel execution when supported by the project. If results change, hunt down shared state or unisolated resources.

## 4. Repeatable Tests

A repeatable test produces the same outcome whenever code, inputs, and controlled conditions remain unchanged. A test should not accidentally depend on when it runs, live production data, machine time zone, or unseeded randomness.

Repeatability does not mean every test must mock out the entire environment. Integration tests can still use real databases or services, provided they establish reproducible environments and data, control versions, and manage state. The goal is understanding which conditions affect outcomes and keeping them stable enough to diagnose.

### Controlling Time

A common mistake is calling `Instant.now()` or `LocalDate.now()` directly inside logic under test. Outcomes can shift depending on when the test runs, especially around expiration boundaries. Pass the time source via `Clock` so tests can supply a fixed clock.

Production code:

```java
import java.time.Clock;
import java.time.Instant;

public final class ExpirationPolicy {
    private final Clock clock;

    public ExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

Test:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpirationPolicyTest {
    private static final Instant NOW = Instant.parse("2026-06-01T10:00:00Z");

    @Test
    void isNotExpiredBeforeDeadline() {
        Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
        ExpirationPolicy policy = new ExpirationPolicy(clock);

        assertFalse(policy.isExpired(NOW.plusSeconds(1)));
    }

    @Test
    void isExpiredAtDeadline() {
        Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
        ExpirationPolicy policy = new ExpirationPolicy(clock);

        assertTrue(policy.isExpired(NOW));
    }
}
```

A fixed clock keeps both tests immune to wall-clock time. The example also clarifies the exact-deadline rule: `isExpired` returns true when the current instant equals `expiresAt`. If the business rule states expiration happens only strictly after that instant, change the operator and corresponding test example.

### Controlling Random Numbers

If code uses random numbers, inject a generator or supply a fixed seed in tests. Then tests can reproduce the exact same sequence of values. Avoid asserting a specific outcome from an unseeded real random generator.

For randomized algorithms, two kinds of tests may be needed: unit tests confirming handling when the random source yields a known sequence; separate statistical tests evaluating distributions or probabilistic properties. Statistical tests should not serve as the sole proof for a deterministic rule.

### Controlling Network and External Services

Real APIs can be slow, flaky, rate-limited, or return changing data. When the goal is checking how a service handles responses, use a stub with predefined outcomes:

```java
interface PaymentGateway {
    PaymentResult charge(String orderId, long amountInCents);
}

final class StubPaymentGateway implements PaymentGateway {
    private final PaymentResult result;

    StubPaymentGateway(PaymentResult result) {
        this.result = result;
    }

    @Override
    public PaymentResult charge(String orderId, long amountInCents) {
        return result;
    }
}
```

Tests can supply an `APPROVED` or `DECLINED` outcome to exercise each branch. Separate integration tests verify the adapter communicates with the real payment gateway in a controlled test sandbox. Never use a stub to conclude that the real connection works; each test type proves a different contract.

### Controlling Locale, Time Zone, and Data

Date, decimal, and text formatting can vary by locale. If a rule depends on a specific locale, pass that locale explicitly. If logic handles instants in time, prefer `Instant` or an explicit time zone over the machine's default time zone. Test data should be declared in the test or versioned fixtures rather than relying on a shared record someone else could edit.

## 5. Self-Validating Tests

A self-validating test renders a clear pass or fail verdict using executable assertions. The runner does not require reading logs, looking at a UI, or performing manual comparisons to know whether the outcome is right or wrong.

A self-validating test needs:

- The action or operation to check.
- One or more expected outcomes expressed via assertions.
- Assertion scope strong enough to tell right behavior from wrong behavior.
- Helpful failure messages so readers know which condition failed.

For example, the following test is not self-validating because it only calls the method:

```java
@Test
void calculatesShippingFee() {
    calculator.calculate(new BigDecimal("100000"));
}
```

If the method returns the wrong value without throwing an exception, the test still passes. Assert on the result:

```java
@Test
void chargesStandardFeeBelowThreshold() {
    BigDecimal fee = calculator.calculate(new BigDecimal("100000"));

    assertEquals(0, fee.compareTo(new BigDecimal("30000")),
            "Orders below the threshold should pay the standard fee");
}
```

The assertion checks the actual behavior and the message explains the rule. If the test fails, JUnit displays the actual value and assertion location.

### Choosing Assertions by Contract

| Outcome to verify | Common JUnit assertion |
|---|---|
| Value equals expected | `assertEquals(expected, actual)` |
| Boolean true/false condition | `assertTrue(condition)`, `assertFalse(condition)` |
| Null or non-null value | `assertNull(value)`, `assertNotNull(value)` |
| Specified exception | `assertThrows(ExpectedException.class, action)` |
| Multiple related conditions reported together | `assertAll(...)` |
| Contents or elements in a collection | `assertTrue`, `assertIterableEquals`, or type-appropriate assertions |

Do not use `assertNotNull` as sufficient proof when the contract specifies a concrete value. Never catch any arbitrary exception just to pass a test if requirements specify a particular error type. Assertions must reflect what consumers are entitled to expect.

### Verifying Meaningful Side Effects

Some behaviors cannot be checked solely through a return value. For example, when a service issues a refund request, a mock can verify the request was sent with the right transaction ID and amount. When the outcome to verify is order status, read the status through a public interface or fake repository. Avoid asserting internal calls that carry no contractual meaning.

### Avoiding Manual Checks and Weak Assertions

These practices erode self-validation:

- Running the program and asking a tester to visually inspect the screen to decide correctness.
- Printing values to the console without assertions.
- Only checking that the test does not throw an exception when the return value could still be wrong.
- Using overly broad assertions, such as checking a list is non-empty when a specific element is required.
- Swallowing errors by catching a generic exception without checking its details.

For UIs, screenshots can serve as supplementary evidence, yet automated assertions should still verify critical state, content, or attributes. If visual review requires human judgment, label that part explicitly as manual review rather than treating it as a fully self-validating test.

## 6. Combining All Four Characteristics in One Test

The four characteristics are not four separate steps. A well-designed test satisfies all of them at once. In the expiration policy example above:

- **Fast:** creates `Clock.fixed` and in-memory objects without calling real services.
- **Independent:** each test creates its own clock and policy instance.
- **Repeatable:** the timestamp is fixed, independent of wall-clock execution time.
- **Self-validating:** `assertTrue` or `assertFalse` checks the outcome directly.

When a test falls short on one characteristic, weigh real cost and risk. A slow integration test may be necessary to verify database transactions. A multi-component test may use a managed shared resource. What matters is bounding dependency scope, making execution conditions explicit, and keeping results interpretable.

## 7. Investigating Flaky Tests

A flaky test is a test whose outcome varies across runs with the same code under seemingly identical conditions. It typically violates one or more characteristics: time dependence breaks repeatability, shared data breaks independence, or waiting on services makes tests slow and unstable.

| Symptom | Possible cause | How to address |
|---|---|---|
| Fails only when running the full suite | Shared data or state | Run each test alone, inspect fixtures and cleanup |
| Passes intermittently around expiration times | Using the real clock | Inject `Clock` and fix timestamps in tests |
| Occasional timeouts | Network, machine load, synchronization, or fixed waits | Replace network dependencies with stubs in unit tests; wait on conditions with timeouts in async tests |
| Outcome varies with run order | Test depends on side effects from a prior test | Create isolated data and do not pass state between tests |
| Outcome differs on another machine | Locale, time zone, runtime version, or environment data | Declare configuration explicitly and pin relevant conditions |
| Parallel tests overwrite files or records | Unisolated shared resources | Use unique names or directories, transactions, and cleanup |

Never "fix" a flaky test by rerunning until green, raising timeouts indefinitely, or removing the test from the suite without investigation. Retries can help in certain distributed tests to measure resilience, but they are no substitute for finding root causes when a test verifies deterministic behavior.

A short investigation workflow:

1. Record the test name, command run, environment, and full logs.
2. Run the test in isolation multiple times to determine whether it fails on its own or only in the suite.
3. Run the entire class or suite in a different order if supported by tooling.
4. Check time, randomness, network, shared data, and uncleaned resources.
5. Isolate non-deterministic sources using fresh fixtures, test doubles, or explicit configuration.
6. Rerun the single test and related suite to confirm the fix.

If a bug occurs only in a real distributed system, keep targeted integration tests to observe that behavior. Document the test's conditions and limits rather than pretending a stub proves everything about production environments.

## 8. Writing Tests Timely and Sustaining Feedback in TDD

Some sources use T in FIRST to stand for Timely: writing tests at the right time, typically before implementing behavior in TDD. Writing tests early forces the team to clarify expectations before being biased by an existing implementation. Once a test passes, every Refactor step can rerun it to verify the contract still holds.

An effective workflow:

1. Pick a small behavior and write a self-validating test.
2. Run the test to confirm it is red because the behavior is not yet implemented.
3. Write minimal code to make the test green.
4. Run related tests and the fast suite.
5. Refactor in small steps, rerunning tests after changes.
6. Run appropriate integration tests when changes touch data, network, or external system boundaries.

If a test is red because of missing configuration or an unavailable service, that is not yet a behavioral Red signal. If a test is green merely because it lacks assertions, it is not protecting the contract. The quality of feedback matters more than the green or red color shown by the runner.

## 9. Test Evaluation Checklist

Before adding a test to the suite, check:

- [ ] The test sets up only the dependencies needed for the behavior under test.
- [ ] The test finishes fast enough to be run frequently at its intended scope.
- [ ] The test creates its own required data and state.
- [ ] The test can run alone and does not depend on other tests' execution order.
- [ ] Resources such as files, connections, and data are isolated or cleaned up.
- [ ] Time, randomness, locale, and time zone are controlled when they affect outcomes.
- [ ] External dependencies are replaced with test doubles when targeting internal logic.
- [ ] The test has concrete assertions for contracted outcomes or side effects.
- [ ] Failure messages help pinpoint which behavior failed.
- [ ] The test does not require a human reading logs or watching a UI to judge pass/fail.
- [ ] The test has been rerun after changes and produces stable results.

Fast, independent, repeatable, and self-validating tests form a reliable foundation for TDD. When a test suite exhibits these characteristics, developers get early feedback, fix bugs in the right place, and refactor with confidence that verified behaviors remain protected.
