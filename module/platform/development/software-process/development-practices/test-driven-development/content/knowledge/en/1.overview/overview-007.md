# TDD in Agile Development and Evolutionary Design

Test-Driven Development (TDD) is a software development approach in which a developer writes an automated test describing the desired behavior before writing the code that implements that behavior. After each small change, tests provide feedback confirming that the software is moving closer to requirements and that existing behaviors continue to work.

In the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, this lesson places TDD in the context of Agile development and evolutionary design. The practice centers on the Red–Green–Refactor cycle, using JUnit for testing, using test doubles to control dependencies, and testing boundary cases. The goal is creating a fast feedback loop so the team can change software frequently while maintaining reliability.

## How Does TDD Support Agile Development?

Agile breaks work into small pieces that can be completed and receive feedback frequently. Each piece usually starts from a user need, is clarified with acceptance criteria, and is then implemented, tested, and integrated. TDD adds a technical feedback loop directly inside that process: instead of waiting until the end of a feature to verify, the team checks each small behavior as it is developed.

For example, a user story might require the system to apply a discount rate based on order value. The team can turn the requirement into verifiable rules:

- Orders below 500,000 VND receive a 0% discount.
- Orders from 500,000 to 2,000,000 VND receive a 5% discount.
- Orders above 2,000,000 VND receive a 10% discount.
- Negative order values are invalid data.

These rules form concrete examples to discuss with the product owner and serve as the basis for writing tests. If a criterion remains ambiguous—such as the discount rate at the exact 2,000,000 VND threshold—the team needs to clarify it before turning it into system behavior.

TDD contributes to Agile in several ways:

1. **Early feedback:** bugs are usually detected close to when they are introduced, while the scope of change is still small and root causes are easy to identify.
2. **Progressing in small slices:** the team can complete one valuable behavior, verify it, and then continue expanding.
3. **Clear behavioral agreements:** well-named tests document how the system must respond to important situations.
4. **Safer frequent integration:** automated test suites help detect regressions when multiple changes are integrated into the same codebase branch.
5. **Supporting continuous improvement:** when requirements change, the team can modify or add tests first, then adjust the code and re-check.

TDD does not replace user conversations, acceptance testing, integration testing, or exploratory testing. It helps verify behaviors at the source-code level quickly and repeatably. Teams still need to select the right type of test for each risk.

## The Red–Green–Refactor Cycle

TDD is typically practiced in three short steps. An iteration should focus on a single rule or a small change so results are easy to read and address.

### Red — Write a Failing Test

First, write a test describing an unsupported behavior. Run the test and confirm it fails for the expected reason. Initially, the test may not compile because the API does not exist yet; after creating a minimal skeleton to compile, the red state should show that the actual result does not meet expectations.

For example, with JUnit 5, the first test for the minimum discount rule might be:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    @Test
    void appliesFivePercentAtMinimumThreshold() {
        DiscountPolicy policy = new DiscountPolicy();

        assertEquals(5, policy.rateFor(500_000L));
    }
}
```

If the class does not exist yet, create a small skeleton so the test compiles:

```java
class DiscountPolicy {
    int rateFor(long subtotal) {
        return 0;
    }
}
```

When run, the test fails because the result is `0` instead of `5`. This is a meaningful red state: the test ran and pointed out the missing behavior. A test failing due to misconfiguration, missing libraries, or environment errors is not useful red feedback about requirements.

### Green — Write Minimal Code for the Test to Pass

Next, modify the code as little as possible so the newly written test passes. In the first cycle, a simple implementation may handle only the 500,000 VND threshold:

```java
class DiscountPolicy {
    int rateFor(long subtotal) {
        return subtotal >= 500_000L ? 5 : 0;
    }
}
```

Re-run the test and confirm it turns green. Then add a test for the next rule, such as a 10% discount when the order exceeds 2,000,000 VND. Each new test can reveal a missing piece of behavior; fix the code in small increments.

“Minimal code” does not mean sloppy code. The code should be clear, follow project conventions, and properly uphold the defined contract. The intent of this step is avoiding building capabilities ahead of time that have not been requested or proven necessary by tests.

### Refactor — Improve Structure While Tests Stay Green

While relevant tests are passing, improve code structure without changing observable behavior. You can rename variables, extract a complex expression into a well-named function, eliminate code duplication, or group logic with shared responsibilities together.

After each structural change, re-run the test suite. If tests turn red, identify which change broke behavior and fix it immediately. Do not start major refactoring while the test suite is red because it becomes hard to distinguish preexisting failures from newly introduced ones.

The cycle continues in order: add a behavior example, confirm it fails, implement just enough, then improve the design. Teams should run related tests after each cycle and run the full appropriate test suite before integrating changes.

## Complete Example with JUnit 5

After adding the remaining rules and boundary cases, the discount policy class can be implemented as follows:

```java
public final class DiscountPolicy {
    public int rateFor(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }

        if (subtotal > 2_000_000L) {
            return 10;
        }

        if (subtotal >= 500_000L) {
            return 5;
        }

        return 0;
    }
}
```

The corresponding test suite:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void returnsZeroBelowMinimumThreshold() {
        assertEquals(0, policy.rateFor(499_999L));
    }

    @Test
    void returnsFivePercentAtMinimumThreshold() {
        assertEquals(5, policy.rateFor(500_000L));
    }

    @Test
    void returnsFivePercentAtUpperThreshold() {
        assertEquals(5, policy.rateFor(2_000_000L));
    }

    @Test
    void returnsTenPercentAboveUpperThreshold() {
        assertEquals(10, policy.rateFor(2_000_001L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.rateFor(-1L)
        );
    }
}
```

These tests cover both sides of thresholds, values right at thresholds, and invalid data. When adding a new discount tier, write tests for values just below, right at, and just above the new threshold. This testing approach helps catch `>` versus `>=` condition bugs that are easily overlooked.

In real projects, place test classes in the test source set configured by the build tool, add JUnit Jupiter to test dependencies, and run the project's test task—such as `./gradlew test` with Gradle or `mvn test` with Maven. Specific task names and configurations depend on the project; what matters is that tests run automatically in the continuous integration pipeline.

## TDD and Evolutionary Design

Evolutionary design is the process of adjusting software structure across many small changes as the team learns more about requirements and how the system is used. TDD supports this process by creating a test suite that can be re-run after every change. The test suite acts as a safety net for verified behavior.

TDD also influences API design. When writing tests first, the author must imagine how a component will be called and which outcomes need to be observed. If using a component is hard to test, that can be a signal that responsibilities are mixed or dependencies are hidden. For example, a class that both calculates payment due dates and reads the system clock directly will be hard to test accurately at a fixed point in time. Extracting the time source into an injectable dependency makes behavior clearer.

However, TDD does not automatically create good architecture. A test suite can pass completely while code remains hard to extend if the design has tight coupling, unclear responsibilities, or tests depending on internal details. Teams must proactively refactor, keep component boundaries sensible, and review design during code reviews. TDD provides feedback for safer design changes; design decisions still require technical judgment and product context.

Some signs that design is improving through TDD:

- Small public APIs that express the caller's intent.
- Each class has sufficiently clear responsibilities that behavior can be tested without starting the entire application.
- External dependencies are expressed through clear interfaces or integration points.
- Business logic can be tested with deterministic input and output data.
- Changing internal structure does not force rewriting many unrelated tests.

## Managing Dependencies with Test Doubles

A component often depends on a database, HTTP service, payment gateway, file system, clock, or random number generator. If unit tests call these dependencies directly, results can be slow, unstable, or environment-dependent. A test double is a replacement object used in tests to control or observe interactions with a dependency.

Common forms include:

| Type | Purpose | Usage Example |
|---|---|---|
| Dummy | Passed in to satisfy a method signature but never used | A placeholder object for a required parameter |
| Stub | Returns predefined answers | A lookup service returning a fixed customer |
| Fake | Has a simple yet working implementation | An in-memory data store instead of a real database |
| Spy | Records how an object was called | Recording how many times notifications were sent |
| Mock | Configures and verifies expected interactions | Verifying the payment gateway was called with the right amount |

For example, instead of letting expiration logic call the system clock directly, inject the time source via a small interface:

```java
import java.time.Instant;

interface TimeSource {
    Instant now();
}

final class ExpirationService {
    private final TimeSource timeSource;

    ExpirationService(TimeSource timeSource) {
        this.timeSource = timeSource;
    }

    boolean isExpired(Instant deadline) {
        return !timeSource.now().isBefore(deadline);
    }
}
```

In tests, use a fixed time source:

```java
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ExpirationServiceTest {
    @Test
    void reportsExpiredAtTheDeadline() {
        TimeSource fixedTime =
            () -> Instant.parse("2026-01-01T00:00:00Z");
        ExpirationService service = new ExpirationService(fixedTime);

        boolean expired = service.isExpired(
            Instant.parse("2026-01-01T00:00:00Z")
        );

        assertTrue(expired);
    }
}
```

Because time is fixed, the test produces repeatable results and can verify exact behavior at the deadline timestamp. In the real application, `TimeSource` can be implemented using `Instant.now()` or an adapter suitable for the project's time library.

Dependency injection—passing dependencies into an object from the outside, typically via constructor—helps substitute real dependencies with test doubles. This approach is helpful for hard-to-control elements like networking, time, and storage. In some projects, Mockito can assist in creating mocks and stubs; JUnit handles organizing and running tests. Regardless of library choice, keep tests focused on meaningful behavior.

Do not mock every object. Simple value objects and domain classes can usually be used directly. Mocking too many internal details makes tests brittle during refactoring even when external behavior does not change. Prefer verifying meaningful outcomes and state; only verify interactions when the interaction itself is part of the contract, such as not submitting a payment twice.

## Testing Boundary Cases and Dependencies

Testing one normal value is usually insufficient to confirm a rule. For each behavior, identify input groups and boundary points that can change the outcome.

| Category to Consider | Guiding Question | Example |
|---|---|---|
| Thresholds | What happens just below, right at, and just above the threshold? | 499,999, 500,000, and 500,001 VND |
| Empty values | How does the system handle empty lists or content? | A shopping cart with no items |
| Invalid data | How are negative values, invalid formats, or missing fields handled? | Item quantity equal to -1 |
| Limits | What happens at the minimum or maximum supported value? | Page number 0 or exceeding total pages |
| Time | How does it behave at day transitions, expiration, or timezone changes? | Timestamp exactly equal to payment deadline |
| Dependency failures | How does the system react when an external service errors or times out? | Payment gateway not responding |
| Repetition and concurrency | Does retrying a request cause duplicate side effects? | A payment request sent twice |

For each dependency, identify what needs to be controlled in tests:

1. **Returned data:** use stubs or fakes to supply deterministic responses.
2. **Time and randomness:** inject replaceable time sources or value generators.
3. **Side effects:** use spies or mocks when a mandatory interaction needs verification.
4. **Real integration:** reserve integration tests for verifying that application code communicates properly with real databases, services, or file systems in a test environment.

Unit tests should be fast and independent so they can run frequently. Integration tests are usually slower, yet necessary to uncover configuration, query, protocol errors, or mismatches between test doubles and real systems. Both test types complement each other.

## Bringing TDD into the Team Workflow

A team can adopt TDD through the following short workflow:

1. Clarify user stories and acceptance criteria; align on ambiguous rules.
2. Choose a small behavior that can be verified independently.
3. Write a JUnit test describing the behavior and run it to confirm the red state for the right reason.
4. Write minimal code to pass the test, then re-run related tests.
5. Refactor while tests are green; keep test names and structure expressive of behavior.
6. Run the full appropriate test suite, check continuous integration results, and address failures before finishing the change.
7. Update tests when acceptance criteria or business rules change.

In code reviews, reviewers can check whether tests would fail if behavior broke, whether test names express the rule, whether important boundary cases were considered, and whether test doubles replace the right dependencies that need control. A good test typically follows the Arrange–Act–Assert structure: prepare data, perform action, then assert result. Each test should have a clear objective and not depend on execution order.

TDD should also be reflected in the team's Definition of Done: new behavior has appropriate automated tests, relevant tests pass, changes have been refactored as needed, and the continuous integration pipeline is error-free. Do not use a 100% coverage ratio as a target replacing test quality. Coverage shows which code was executed, but does not prove important outcomes were asserted.

## Common Pitfalls

- **Writing tests after code is finished:** the team loses the benefit of using tests to shape APIs and think through behavior before implementation.
- **Writing overly large tests:** a test covering many rules makes failure causes hard to pinpoint. Split into small, specifically named examples.
- **Testing implementation details:** tests calling private methods or depending on internal structure hinder refactoring. Test behavior through public interfaces.
- **Over-mocking:** tests verifying every internal call can become fragile. Simulate only boundaries needing control and meaningful interactions.
- **Skipping the refactor step:** code still runs, yet duplication and complexity grow over time, slowing down later change cycles.
- **Running tests only on local machines:** configurations or integration environments may differ. Tests must run in the shared pipeline.
- **Equating TDD with comprehensive testing:** TDD does not automatically uncover every security, performance, usability, or integration flaw. A test plan aligned with product risks is needed.

For legacy systems without tests, teams can start with characterization tests documenting current behavior around the code about to be changed. Once a baseline of protection exists, continue adding tests for new requirements and refactor step by step. There is no need to convert the entire system to TDD in one go.

## Conclusion

TDD embeds behavior verification into each step of development: write a failing test, implement just enough for the test to pass, and refactor while the test suite is green. In Agile workflows, this loop generates frequent technical feedback and helps teams integrate small functional slices. In evolutionary design, the test suite supports structural changes at lower risk, while JUnit, test doubles, dependency injection, and boundary testing help control the quality of each component. TDD's effectiveness comes from small loops, tests expressing real behavior, and maintaining continuous refactoring.
