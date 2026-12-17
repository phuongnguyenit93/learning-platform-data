# Write API Calls and Assertions Before Implementation

In the Red step of Test-Driven Development (TDD), developers describe desired behavior by writing tests before implementing the feature. An effective way to do this is to start from the perspective of the component's consumer: write the API call that the client expects, then write assertions verifying the required outcome or side effects.

The first test snippet acts as an executable contract. It shows what operations the component must provide, what data it accepts, what it returns, and how it handles invalid cases. When the API and assertions are clearly written, the team can discuss the design based on actual usage before choosing an implementation structure.

## 1. Goals of the Red Step

A quality Red step needs to achieve three goals:

1. **Express behavior from the caller's side:** the test demonstrates how the client uses the feature through the public interface or contract to be provided.
2. **Verify specific outcomes:** assertions clearly state the expected value, state, or side effects.
3. **Fail for the right reason:** when executed, the test fails because the behavior has not yet been implemented or does not yet meet requirements.

For example, a requirement to "normalize search keywords" is not specific enough. The test author must clarify whether normalizing means trimming leading and trailing whitespace, collapsing consecutive spaces, and converting Latin letters to lowercase. Once the rule is agreed upon, the test can call `normalizer.normalize("  Red   Green ")` and assert that the result must be `"red green"`.

Tests should describe what the client can observe. If a test depends on variable names, internal algorithms, or a private method, it restricts the ability to change the design without providing corresponding protection for behavior.

## 2. Design the API from Client Usage

Before writing the implementation, imagine how a simple client will use the feature. From that call, identify the parts of the contract:

- **Component and operation names:** class, function, or endpoint names that accurately convey business meaning.
- **Inputs:** required parameters, data types, units, limits, and validity conditions.
- **Outputs:** return values or result types indicating whether the operation succeeded, failed, or requires further handling.
- **Errors:** which cases are rejected, and which exceptions or error codes are part of the contract.
- **Side effects:** what state is changed, which events are emitted, or which dependencies are invoked.

Choose the smallest API sufficient to express the behavior under test. If a function only needs to normalize a string, there is no need to design extra configuration, factories, or complex service layers. If the feature needs dependencies such as a repository or payment gateway, inject them through a clear interface so tests can substitute test doubles.

### An API Is a Contract, Not a Sketch of the Entire Implementation

In TDD, method signatures and return types can be decided before knowing the algorithm. This helps verify whether the interface feels natural when called.

For example, the following two calls may express the same behavior while creating different experiences:

```java
normalizer.normalize(rawQuery);
```

```java
normalizer.executeNormalizationProcess(rawQuery, true, false, null);
```

The first call states its intent more clearly and does not force the client to understand unnecessary technical parameters. Options should appear only if they are a genuine part of the requirement.

Do not try to design the API for every future possibility. Start from a concrete case, and let subsequent tests show when extension is needed. When requirements are unclear about error types, idempotency, or return status, record questions and clarify them before turning assumptions into assertions.

## 3. Write Tests Using Arrange–Act–Assert

A simple structure that makes tests easy to read is Arrange–Act–Assert (AAA):

1. **Arrange:** prepare the required data and objects.
2. **Act:** call the API that the client will use.
3. **Assert:** verify the expected result or side effects.

Example organization:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void normalizesSearchQuery() {
    // Arrange
    SearchQueryNormalizer normalizer = new SearchQueryNormalizer();
    String rawQuery = "  Red   Green ";

    // Act
    String result = normalizer.normalize(rawQuery);

    // Assert
    assertEquals("red green", result);
}
```

The test name describes the behavior, the input data illustrates the scenario, the API call demonstrates usage, and the assertion verifies the exact outcome. When the test fails, readers can understand the problem without tracing through multiple layers of implementation.

Not every test needs three commented blocks. For short tests, the structure can speak for itself through the lines of code. What matters is that setup, action, and verification are not mixed together to the point of confusion.

## 4. A Complete Red Example with JUnit 5

Suppose the system needs to normalize search keywords according to agreed rules:

- Trim whitespace at the start and end of the string.
- Collapse consecutive spaces into a single space.
- Convert Latin letters to lowercase using a stable locale rule.
- Reject `null` input with `IllegalArgumentException`.

### Write the Test and API Call First

Create tests describing the behavior through the desired interface:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SearchQueryNormalizerTest {
    private final SearchQueryNormalizer normalizer =
        new SearchQueryNormalizer();

    @Test
    void trimsCollapsesWhitespaceAndLowercases() {
        String result = normalizer.normalize("  Red   Green ");

        assertEquals("red green", result);
    }

    @Test
    void rejectsNullInput() {
        assertThrows(IllegalArgumentException.class,
            () -> normalizer.normalize(null));
    }
}
```

This test snippet has already made a design decision: the client instantiates `SearchQueryNormalizer`, calls `normalize` with a string, and receives a normalized string. The second test defines how the API responds to `null`. If the contract wants to return an error result instead of throwing an exception, reflect that choice in the result type and assertion.

### Create Minimal Stubs So the Test Can Compile

If the class does not yet exist, the test will not compile. A compilation error is not a useful Red state because the assertions have not been executed. Create minimal signatures so the test can run, without writing the algorithm yet:

```java
final class SearchQueryNormalizer {
    String normalize(String input) {
        return input;
    }
}
```

With this stub, the first test compiles but fails: the actual result is still `"  Red   Green "`, whereas `"red green"` is expected. The second test also fails because the method does not yet throw `IllegalArgumentException` when receiving `null`. This is a meaningful Red: the API exists at a minimal level and the tests point out the missing behavior.

In the next step of the cycle, the developer will implement the minimal amount of code to turn the tests Green. In the Red step, the focus is on clarifying API calls and assertions before writing algorithms.

## 5. Choose Assertions Matching the Contract

Assertions are the clearest expression of expected outcomes. Choose assertions according to the type of behavior under test.

| Behavior | Common JUnit 5 assertion | What to verify |
|---|---|---|
| Return value | `assertEquals(expected, actual)` | Exact result according to the contract |
| True/false condition | `assertTrue(condition)`, `assertFalse(condition)` | A rule is satisfied or rejected |
| Null value | `assertNull(actual)`, `assertNotNull(actual)` | Whether the API produces a result or not |
| Exception | `assertThrows(Type.class, executable)` | Error type declared in the contract |
| Multiple independent conditions | `assertAll(...)` | Multiple properties of the same result |
| Elements in a collection | `assertIterableEquals(expected, actual)` | Contents and order of a list when order is meaningful |

Example checking an exception:

```java
assertThrows(IllegalArgumentException.class,
    () -> normalizer.normalize(null));
```

Only assert on exception messages when that content is part of the contract that clients rely on. If the message is only for logging or internal diagnostics, asserting exact wording will make the test brittle when phrasing is improved.

For results with multiple independent properties, `assertAll` can help report multiple mismatches in a single run:

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

assertAll(
    () -> assertEquals("red green", result.normalizedText()),
    () -> assertEquals(2, result.wordCount()),
    () -> assertTrue(result.isSearchable())
);
```

Use this approach only when the properties jointly describe a single result and can be checked independently. If each assertion represents a different rule or requires different setup data, split them into separate tests.

## 6. Write Assertions Independent of the Implementation

A good assertion verifies the outcome against requirements rather than recomputing the result using the very logic under test. If a test calls the same helper function to produce both expected and actual values, a bug in that function could cause both to be wrong while the test still passes.

For example, if the requirement specifies that a query has two words after normalization, explicitly write the expected value `"red green"`. Do not call `normalizer.normalize(...)` to compute the expected value and compare it with a second call.

Prefer the following assertions:

- Compare output values against results determined from the rules.
- Verify public state after the operation, if that is part of the behavior.
- Verify important side effects such as a transaction being persisted or an event being emitted.
- Verify that a dependency is not called when the request is invalid and the contract requires stopping early.

Avoid asserting internal details such as how many times a private method is called, what a variable is named, or which loop an algorithm uses. Those are usually not things the client needs to know.

## 7. Verify Results, State, and Side Effects

Return values do not always describe the entire behavior. An operation may return success yet update data incorrectly or invoke a dependency multiple times.

For example, if the `reservationService.confirm(id)` API confirms a reservation, the contract may include:

- The return value indicates the reservation is confirmed.
- The reservation status is saved as `CONFIRMED`.
- Seats are reserved exactly once.
- The payment gateway is called only once.

When writing tests, identify which side effects genuinely belong to the contract and assert them explicitly. Test doubles are useful for observing interactions across boundaries such as payment gateways or message publishers. Do not mock every call between internal classes, as that forces tests to mirror the implementation structure closely.

If the behavior changes database data, it can be verified through a repository or by querying post-operation state in integration tests. If a unit test only verifies decision logic, replace the repository with an appropriate fake or mock and verify the contract at the component's level.

## 8. Make the Red State Reliable

Not every failing run is a good Red. A test can be red because of missing imports, misconfiguration, unprepared data, or an unready environment. Before treating a failure as evidence, check its cause.

A short workflow:

1. Confirm the new test is discovered by JUnit and compiles.
2. Run just the relevant test or test group to shorten feedback.
3. Read the assertion error and confirm actual differs from expected according to the rule being described.
4. If the test fails due to a setup or environment error, fix the test condition and re-run.
5. Record the Red state once the test has executed and failed because the behavior is missing or incorrect.

For example, a test expecting `"red green"` but receiving `"  Red   Green "` shows the function does not yet normalize the string. Conversely, an error like `cannot find symbol: SearchQueryNormalizer` only indicates that the stub API does not exist yet; add the minimal signature before evaluating behavior.

Do not modify assertions to match an incorrect program output just to make the test green. When actual differs from expected, review the requirement and the test; if the original contract is right, keep the assertion unchanged and implement the code to satisfy it.

## 9. Common Mistakes When Writing API Calls and Assertions First

- **Over-designing the API:** adding unrequested parameters and options makes the interface awkward to use. Start from the case the client needs most.
- **Uninformative API names:** names like `process()` or `execute()` do not tell the behavior. Pick verbs tied to the domain.
- **Unclear inputs and units:** monetary amounts, durations, or rates without explicit units can lead the test and implementation to assume different things.
- **Non-independent expected values:** using production logic itself to compute expected values causes tests to repeat the same bugs.
- **Overly broad assertions:** merely checking that the result is non-`null` can miss wrong values.
- **Assertions overly coupled to internals:** checking private calls or class structure makes tests obstruct refactoring.
- **Accepting compilation errors as Red:** when the test does not compile, assertions have not run, so wrong behavior has not been proven.
- **Failing to check side effects:** return value is right, but data or external services are mutated incorrectly.
- **Bundling multiple behaviors into one test:** when it fails, it is hard to pinpoint which rule was violated.

## 10. When the API Is HTTP or an External Service

The principle of designing from the client's perspective also applies to HTTP APIs. Tests should describe the request the client sends and the response specified by the contract, such as:

- Method and path: `POST /reservations`.
- Request body: reservation code and seat list.
- Status code: `201 Created` on success or an appropriate error code when data is invalid.
- Response body: reservation identifier and status.
- Side effects: data is persisted or not persisted according to the outcome.

For controller or contract tests, send requests via a test client and assert on status, headers, body, or persisted state as needed. For service unit tests, call the class's API directly and use test doubles for dependencies. Unit tests should not call real services over the network if the goal is solely to verify internal decision logic.

## 11. Checklist Before Moving to Green

| Question | Passing criterion |
|---|---|
| Can the API be called naturally by a client? | Name, parameters, and return type clearly express intent |
| Is the contract clear? | Valid inputs, errors, and side effects are described |
| Does the test compile? | Minimal API signatures exist if needed |
| Are assertions accurate? | Expected values are determined independently and reflect requirements |
| Is the test focused on behavior? | Does not depend on internal implementation details |
| Is Red for the right reason? | Test runs and fails because the behavior is not yet satisfied |
| Have important side effects been considered? | Contract-level state and interactions are verified |

Once these points are clear, the first test becomes an executable description of the API the client needs. The team can step into Green with a concrete goal: write the minimal amount of code to satisfy the assertions, then refactor while all tests remain green.
