# Using Parameterized Tests to Express Multiple Examples of the Same Rule

A parameterized test allows a single test method to run multiple times with different input datasets. Instead of writing several nearly identical methods, we describe one rule with one test and supply examples representing the cases to verify.

In Test-Driven Development (TDD), this turns acceptance criteria into a concrete set of examples right from the Red step. Each dataset is an independent execution of the test, so when one example fails, the report can pinpoint the failing input. With JUnit 5, the `@ParameterizedTest` annotation paired with data sources such as `@ValueSource`, `@CsvSource`, and `@MethodSource` expresses everything from simple rules to scenarios with complex data.

## When Should You Use Parameterized Tests?

Use parameterized tests when multiple examples verify the same behavior, the same invocation, and the same kind of outcome. For example, a free-shipping policy has the rule: orders under 500,000 VND incur a 30,000 VND fee; orders of 500,000 VND or more receive free shipping. One test method can accept multiple order values and expected shipping fees.

| Order Total | Expected Shipping Fee | Meaning |
|---:|---:|---|
| 0 VND | 30,000 VND | Minimum valid value |
| 1 VND | 30,000 VND | Below threshold |
| 499,999 VND | 30,000 VND | Immediately below threshold |
| 500,000 VND | 0 VND | Exactly at threshold |
| 500,001 VND | 0 VND | Immediately above threshold |

These examples all test the same fee calculation rule. They are especially valuable near boundaries, where bugs commonly arise from confusing `>` and `>=`.

Parameterized tests fit well when:

- One rule needs verification across multiple representative or boundary values.
- Multiple inputs must yield corresponding outputs under the same contract.
- The same behavior must be tested across multiple states or data types.
- The team wants to add new examples without duplicating the entire test method.

If each case requires different setup, actions, or verification logic, consider splitting them into separate tests. Do not cram unrelated behaviors into one method just to reduce test count.

## Setting Up JUnit 5

JUnit 5 provides `@ParameterizedTest` in the `junit-jupiter-params` module. If the project uses the aggregator dependency `junit-jupiter`, the parameterization module is already included. Example with Gradle:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:${junitVersion}")
}

tasks.test {
    useJUnitPlatform()
}
```

If the project declares JUnit modules individually, add `junit-jupiter-params` to the test configuration alongside the API and engine. Maven dependency example:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter-params</artifactId>
    <version>${junit.version}</version>
    <scope>test</scope>
</dependency>
```

The JUnit version must match other JUnit modules in the project. Once configured, parameterized tests run alongside regular JUnit tests via Gradle, Maven, or the IDE.

## Starting with `@ValueSource`

`@ValueSource` supplies a list of values for a test with a single parameter. The following example verifies that negative numbers are rejected:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class QuantityValidatorTest {
    private final QuantityValidator validator = new QuantityValidator();

    @ParameterizedTest(name = "rejects negative quantity: {0}")
    @ValueSource(longs = {-1L, -5L, -100L})
    void rejectsNegativeQuantity(long quantity) {
        assertThrows(
            IllegalArgumentException.class,
            () -> validator.validate(quantity)
        );
    }
}
```

JUnit invokes `rejectsNegativeQuantity` once for each value in the source. `longs` matches a `long` parameter; analogous attributes include `ints`, `strings`, `booleans`, `doubles`, and other primitive or special types supported by JUnit. The display name can use `{0}` to insert the parameter value into the report.

`@ValueSource` fits when each run needs only a single value. If you need to compare inputs against expected outcomes or pass multiple parameters, use another data source.

## Using `@CsvSource` for Input-and-Outcome Tables

`@CsvSource` passes multiple columns of data into the test method. Each line is one execution; columns are converted to the corresponding parameter types when a supported converter exists.

First, write the shipping policy class according to the agreed rule:

```java
public final class ShippingFeePolicy {
    public long feeFor(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }

        return subtotal >= 500_000L ? 0L : 30_000L;
    }
}
```

A parameterized test expresses multiple examples of the same rule:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @ParameterizedTest(name = "order of {0} VND has shipping fee {1} VND")
    @CsvSource({
        "0, 30000",
        "1, 30000",
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void calculatesFeeAtAndAroundFreeShippingThreshold(
        long subtotal,
        long expectedFee
    ) {
        assertEquals(expectedFee, policy.feeFor(subtotal));
    }
}
```

Each data row supplies `subtotal` and `expectedFee`. JUnit converts the text values to `long` before invoking the method. When a test fails, the run name displays the input value and expected output, speeding up identification of the failing case.

With TDD, you can start with two or three rows representing unsupported behavior, run to confirm the test is red, and then implement just enough for those rows to turn green. Afterward, add values immediately below, at, and immediately above the threshold. Adding examples to clarify the contract before refactoring prevents accidentally altering boundary handling.

Several notes about CSV:

- Each row must have the same number of columns as the method's parameters.
- Column order determines parameter order; put inputs first and expected outputs afterward.
- You can use `delimiter` or `delimiterString` when data needs a separator other than a comma.
- For strings containing commas or quotes, use proper CSV quoting syntax.
- An empty CSV field may be converted to `null` for reference types; quoted empty strings have distinct representation. Verify explicitly what empty data means in your test case.

## Using `@MethodSource` for Complex Data

When data requires constructing objects, using `BigDecimal`, lists, dates/times, or needing a custom description per scenario, `@MethodSource` lets a factory method supply the data. The source method typically returns `Stream<Arguments>`.

For example, an expiration policy check needs to verify instants before, at, and after a deadline:

```java
import java.time.Instant;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ExpirationPolicyTest {
    private final ExpirationPolicy policy = new ExpirationPolicy();

    static Stream<Arguments> expirationExamples() {
        Instant deadline = Instant.parse("2026-01-01T00:00:00Z");

        return Stream.of(
            Arguments.of(
                "before deadline",
                deadline.minusSeconds(1),
                deadline,
                false
            ),
            Arguments.of(
                "at deadline",
                deadline,
                deadline,
                true
            ),
            Arguments.of(
                "after deadline",
                deadline.plusSeconds(1),
                deadline,
                true
            )
        );
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("expirationExamples")
    void determinesWhetherAnInstantIsExpired(
        String description,
        Instant now,
        Instant deadline,
        boolean expected
    ) {
        assertEquals(expected, policy.isExpired(now, deadline));
    }
}
```

The example assumes `ExpirationPolicy.isExpired(now, deadline)` returns `true` when `now` is equal to or after `deadline`. Each `Arguments.of(...)` builds one parameter set, where the first field acts as the display name and subsequent fields are passed to the test method. Using fixed timestamps makes the result repeatable without depending on a real clock.

With `@MethodSource`, a factory method in the same class normally must be `static`. Non-static methods can be used when the test class is configured with the `PER_CLASS` lifecycle. If the source resides in another class, specify the class and method name using JUnit syntax. Sources can return `Stream<Arguments>`, collections, or other JUnit-supported data types.

## Other Useful Data Sources

JUnit provides several source annotations to reduce data-preparation boilerplate:

| Annotation | When to Use | Example |
|---|---|---|
| `@EnumSource` | Run a test with one or more enum constants | Order statuses |
| `@NullSource` | Test `null` input for a reference-type parameter | Missing username |
| `@EmptySource` | Test empty values for supported types | Empty string or list |
| `@NullAndEmptySource` | Combine `null` and empty cases | Filter with no keyword |
| `@CsvFileSource` | Read a data table from a CSV file on the classpath | Large rule tables managed separately |
| `@ArgumentsSource` | Use a custom provider to generate parameter sets | Datasets built by custom rules |

Example with an enum:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

import static org.junit.jupiter.api.Assertions.assertFalse;

class OrderStatusTest {
    @ParameterizedTest
    @EnumSource(value = OrderStatus.class, names = {"CANCELLED", "REJECTED"})
    void terminalFailureStatusesCannotBePaid(OrderStatus status) {
        assertFalse(status.canBePaid());
    }
}
```

Example with empty strings and `null`:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;

import static org.junit.jupiter.api.Assertions.assertTrue;

class SearchQueryTest {
    @ParameterizedTest
    @NullAndEmptySource
    void treatsMissingQueryAsBlank(String query) {
        assertTrue(SearchQuery.isBlank(query));
    }
}
```

`@EmptySource` supports types such as `String`, arrays, collections, and maps; `@NullSource` works only with reference types. If you also need to test whitespace-only strings, add those examples with `@ValueSource(strings = {" ", "   "})` or use `@MethodSource` to name each case.

## Parameter Conversion and Invocation Names

JUnit automatically converts many common types from source values to parameter types, such as CSV strings into integers, booleans, enums, or certain date/time types. When custom conversion rules are needed, use `@ConvertWith` alongside a custom `ArgumentConverter`. Add converters only when the conversion is a clear, reusable part of the test data; otherwise, `@MethodSource` is usually easier to read.

Display names help test reports show which dataset is running. For example:

```java
@ParameterizedTest(name = "{index}: subtotal={0}, expectedFee={1}")
@CsvSource({"0, 30000", "500000, 0"})
void calculatesShippingFee(long subtotal, long expectedFee) {
    // assertion
}
```

Common placeholders include `{index}` for the 1-based invocation index, `{0}`, `{1}` for parameter values, and `{displayName}` for the method's display name. Choose short names that are meaningful to report readers. With `@MethodSource`, you can put a description in a dedicated parameter and reference it in the name template.

## Designing Good Datasets

The quality of a parameterized test depends on choosing examples well. A long list of arbitrary values does not guarantee a rule is thoroughly tested. Start from business conditions, partition inputs into groups, and pick representatives from each group.

For a numeric threshold, typically consider:

1. Minimum valid value.
2. A typical value below the threshold.
3. Value immediately below the threshold.
4. Value exactly at the threshold.
5. Value immediately above the threshold.
6. Maximum supported value if an upper bound exists.
7. Invalid values, such as negative numbers or out-of-range values.

Not every rule needs all seven cases. Choose examples based on risk and the meaning of each branch. For text data, consider empty strings, whitespace-only strings, Unicode characters, minimum and maximum lengths, and invalid characters. For dates and times, consider moments immediately before, exactly at, and immediately after milestones, time zones, and day rollovers.

Expected outcomes in test data should be determined independently of the implementation code. For instance, do not call the same fee-calculation function to compute `expectedFee`, because when the algorithm has a bug, both actual and expected values may fail in the exact same way. Write expected results explicitly or derive data from a verified rule table.

Each parameterized method should verify one behavior or one rule. If a dataset needs multiple different kinds of verification, split it into separate specifically named methods. Avoid placing complex conditional logic inside the test method itself; reading the data table should be simpler than reading duplicated test methods.

## Integrating Parameterized Tests into the TDD Cycle

A practical workflow applicable to each rule:

1. **Clarify the rule:** discuss acceptance criteria and agree on boundary behavior.
2. **Select examples:** build a table of inputs and expected outputs, including typical cases and meaningful boundary cases.
3. **Write a parameterized test:** use `@ValueSource` for a single parameter, `@CsvSource` for input-output pairs, or `@MethodSource` for complex data.
4. **Run Red:** verify the test is discovered and fails because the behavior is not yet implemented, not due to configuration or environment errors.
5. **Implement Green:** write minimal code so examples pass; when an example fails, use the data and invocation name to locate the faulty case.
6. **Refactor:** improve code and datasets while tests are green, then re-run related tests.
7. **Expand deliberately:** add examples when new rules, regressions, or newly discovered risks emerge.

During code review, reviewers should check whether examples reflect acceptance criteria, whether thresholds are represented accurately, whether expected results are independent of production code, and whether invocation names help diagnose failures. Parameterized tests must also run deterministically, remain order-independent, and share no mutable state across runs.

## Common Pitfalls

- **Bundling multiple rules into one method:** when one invocation fails, it is unclear which rule was violated. Split into methods by behavior.
- **Choosing values only from the middle of the domain:** tests may pass while missing bugs at thresholds. Add values immediately below, at, and immediately above boundaries.
- **Computing expected results using the code under test:** this can mask bugs because both sides share the same flawed algorithm. Define expectations independently.
- **Using unreadable data sources:** an overly long `@MethodSource` or many meaningless columns confuse readers. Use descriptive names or split datasets.
- **Confusing invocation count with method count:** one parameterized method generates multiple invocations in reports; that is intentional and does not mean tests are unintentionally duplicated.
- **Using inappropriate test doubles:** if an example requires a controllable dependency, inject a deterministic stub or fake; never let unit tests rely on real networks or clocks.
- **Omitting failure cases:** testing normal outcomes without verifying invalid data or specified exceptions.

If a data table grows too large, consider `@CsvFileSource` or a structured source method. CSV files should live in test resources and include column headers or documentation explaining the rule so maintainers understand where the data comes from. Do not move all test logic into external files, as doing so makes expected behavior harder to review alongside code.

## Summary

Parameterized tests allow a single test method to express multiple examples of the same rule. With JUnit 5, `@ValueSource` suits single-parameter lists, `@CsvSource` suits input-and-output tables, and `@MethodSource` supports complex data or clear case descriptions. By selecting examples around partitions and boundaries, defining expectations independently of implementation code, and using clear invocation names, parameterized tests become an effective tool in Red–Green–Refactor: delivering fast feedback, pinpointing failing inputs, and helping the team extend behavior safely.
