# Practice Your First TDD Cycle with a Simple Calculation or Conversion Rule

Test-Driven Development (TDD) becomes easiest to understand when practiced on a small rule with clear inputs and expected results. Instead of writing an entire feature and then testing it afterward, we start with a test that describes the behavior, run the test to see it fail, write the minimal code to make the test pass, and then improve the structure while keeping the result unchanged. That is the **Red–Green–Refactor** cycle.

This practice belongs to module `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. The module guides practicing TDD with JUnit, test doubles, boundary case testing, and dependency handling to create fast feedback and safe code changes. In the **Practice** chapter, we will practice a first TDD cycle with a temperature conversion problem from degrees Celsius to degrees Fahrenheit. The problem is small enough to focus on the process, while still allowing us to verify multiple representative values and boundary values.

## 1. Practice Objectives

After this lesson, learners can:

- Turn a simple rule into a test with a clear expected result.
- Run the test before implementing behavior and recognize a meaningful failure.
- Write minimal code to move the test from red to green.
- Add test cases without making tests depend on each other.
- Refactor test names and structure while all behavior remains protected.
- Explain why the expected result must be determined independently of production code.

## 2. Problem Statement and Requirements

We need to create a `TemperatureConverter` class with a `celsiusToFahrenheit` method to convert temperature from degrees Celsius (°C) to degrees Fahrenheit (°F).

Defined rule:

\[
F = C \times \frac{9}{5} + 32
\]

Where `C` is the input Celsius temperature and `F` is the returned Fahrenheit temperature. The method accepts a `double` value and returns a `double`. This exercise considers finite Celsius values; no additional rounding rules or handling of non-finite data such as `NaN` and infinity are specified yet.

Reference examples calculated independently from the formula:

| Celsius Input | Calculation | Expected Fahrenheit Result |
|---:|---|---:|
| 0 | (0 \times 9/5 + 32) | 32 |
| 100 | (100 \times 9/5 + 32) | 212 |
| -40 | (-40 \times 9/5 + 32) | -40 |
| 25 | (25 \times 9/5 + 32) | 77 |

These values are sufficient to begin. `0` is an easy reference point to check, `100` is the boiling point of water at standard pressure, `-40` is the point where the two temperature scales meet, and `25` verifies another typical value. Expected values are written as constants in the test; do not call the method under test to generate the expected result itself.

## 3. Project Setup

The examples use Java 17 or later and JUnit 5. With Maven, the minimal directory structure is as follows:

```text
temperature-converter/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/temperature/
    │           └── TemperatureConverter.java
    └── test/
        └── java/
            └── com/example/temperature/
                └── TemperatureConverterTest.java
```

In `pom.xml`, JUnit Jupiter in the test scope and a Maven Surefire version that supports JUnit 5 are required. Example dependency and plugin configuration:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <junit.version>5.10.2</junit.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.11.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
        </plugin>
    </plugins>
</build>
```

If the project already has JUnit 5 configured, there is no need to add the dependency again. With Gradle, the corresponding dependency is usually declared using `testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")` and the `test` task needs to use the JUnit Platform.

Run tests with `mvn test`. In this example, commands are run from the project root directory.

## 4. Red – Write the Test First

Start with a single test for the case where `0°C` must convert to `32°F`. Create `TemperatureConverterTest.java` in `src/test/java/com/example/temperature/`:

```java
package com.example.temperature;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TemperatureConverterTest {
    private final TemperatureConverter converter = new TemperatureConverter();

    @Test
    void convertsZeroCelsiusTo32Fahrenheit() {
        double actual = converter.celsiusToFahrenheit(0.0);

        assertEquals(32.0, actual, 0.0001);
    }
}
```

The test clearly describes three elements:

- **Arrange:** create `TemperatureConverter`.
- **Act:** call `celsiusToFahrenheit(0.0)`.
- **Assert:** the result must equal `32.0`, with a tolerance of `0.0001`.

Run:

```bash
mvn test
```

On the first run, the test may not compile yet because the class or method does not exist. This is a signal that the API needs to be created. Add the minimal skeleton so the project compiles, for example having the method temporarily return `0.0`, then run it again. At this point, the test must fail on the assertion: expected is `32.0`, actual is `0.0`.

What to observe is that the test fails because the conversion behavior has not been implemented yet. If the error is due to a wrong import, mismatched package, unconfigured JUnit, or undiscovered test, that is not yet a meaningful Red signal. Fix configuration or compilation issues before continuing.

## 5. Green – Write Minimal Code

Create `TemperatureConverter.java` in `src/main/java/com/example/temperature/`. Once the test is red due to the assertion, replace the temporary body with the given formula:

```java
package com.example.temperature;

public class TemperatureConverter {
    public double celsiusToFahrenheit(double celsius) {
        return celsius * 9.0 / 5.0 + 32.0;
    }
}
```

Run again:

```bash
mvn test
```

The first test should turn green. The calculation uses `9.0` and `5.0` so the expression is evaluated using floating-point arithmetic. If you write `celsius * 9 / 5 + 32` with integer types across all intermediate operands in a similar problem, integer division can drop the fractional part. Here the parameter is `double`, yet writing floating-point literals explicitly still helps readers understand the floating-point calculation intent.

In the Green step, there is no need to create a general conversion framework, unit enum, locale configuration, or factory class. One small method satisfies the current behavior. New capabilities are only added when there are separate requirements and tests.

## 6. Expand with New Tests

After the first case passes, add one case at a time. Before each code change, write a test describing the new data and result, run it to confirm the test fails as expected, and only then update the implementation if needed.

### The 100°C Case

Add the following test method to `TemperatureConverterTest`:

```java
@Test
void converts100CelsiusTo212Fahrenheit() {
    double actual = converter.celsiusToFahrenheit(100.0);

    assertEquals(212.0, actual, 0.0001);
}
```

Run the test. If the current formula is already general and the test passes, there is no need to change production code. TDD does not require making a production change for every new test; the goal is for tests to verify the rule and only add code when behavior is not yet supported.

### The -40°C Case

Add the following test method to `TemperatureConverterTest`:

```java
@Test
void convertsMinus40CelsiusToMinus40Fahrenheit() {
    double actual = converter.celsiusToFahrenheit(-40.0);

    assertEquals(-40.0, actual, 0.0001);
}
```

This case helps catch bugs where adding 32 is forgotten or the sign in the formula is wrong. If the test fails, read actual and expected before fixing the code; do not change expected to match the current result.

### The 25°C Case

Add the following test method to `TemperatureConverterTest`:

```java
@Test
void converts25CelsiusTo77Fahrenheit() {
    double actual = converter.celsiusToFahrenheit(25.0);

    assertEquals(77.0, actual, 0.0001);
}
```

This is another ordinary value, avoiding a test suite that contains only special examples like 0, 100, and -40.

After the steps above, all tests need to pass together. Run `mvn test` after each added case to get fast feedback and catch regressions as soon as they appear.

## 7. Refactor – Improve Structure When Tests Are Green

When tests are passing, we can improve how tests are organized without changing behavior. The four separate tests currently check the same conversion rule, differing only in input data and expected values. JUnit 5 provides `@ParameterizedTest` and `@CsvSource` to express those datasets more concisely.

Replace the test section with:

```java
package com.example.temperature;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TemperatureConverterTest {
    private final TemperatureConverter converter = new TemperatureConverter();

    @ParameterizedTest(name = "{0}°C converts to {1}°F")
    @CsvSource({
        "0.0, 32.0",
        "100.0, 212.0",
        "-40.0, -40.0",
        "25.0, 77.0"
    })
    void convertsCelsiusToFahrenheit(double celsius, double expectedFahrenheit) {
        double actual = converter.celsiusToFahrenheit(celsius);

        assertEquals(expectedFahrenheit, actual, 0.0001);
    }
}
```

Run all tests again. If the tests still pass, the refactoring preserved behavior. The parameterized report displays each dataset row, so you still know exactly which input failed.

Refactoring does not mean having to change code just to make it different. If the implementation is already simple and easy to understand, it can be kept as is. We should only extract constants, rename, or split methods when the change makes code clearer without introducing unnecessary complexity.

## 8. Complete Code After the First TDD Cycle

After the steps above, the two main files can look as follows.

`src/main/java/com/example/temperature/TemperatureConverter.java`:

```java
package com.example.temperature;

public class TemperatureConverter {
    public double celsiusToFahrenheit(double celsius) {
        return celsius * 9.0 / 5.0 + 32.0;
    }
}
```

`src/test/java/com/example/temperature/TemperatureConverterTest.java`:

```java
package com.example.temperature;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TemperatureConverterTest {
    private final TemperatureConverter converter = new TemperatureConverter();

    @ParameterizedTest(name = "{0}°C converts to {1}°F")
    @CsvSource({
        "0.0, 32.0",
        "100.0, 212.0",
        "-40.0, -40.0",
        "25.0, 77.0"
    })
    void convertsCelsiusToFahrenheit(double celsius, double expectedFahrenheit) {
        double actual = converter.celsiusToFahrenheit(celsius);

        assertEquals(expectedFahrenheit, actual, 0.0001);
    }
}
```

The expected values in `@CsvSource` are independent reference examples. Do not write a helper like `expected = converter.celsiusToFahrenheit(celsius)` because then the test would compare the function against itself and fail to detect formula bugs.

## 9. How to Read Results When a Test Fails

When a test is red, check in this order:

1. **Test name and data:** which scenario is running?
2. **Expected and actual:** what did the test expect, and what did the code return?
3. **Assertion line:** at which check did the mismatch occur?
4. **Setup:** are the object and input data correct?
5. **Implementation:** are the formula, data types, or order of operations wrong?

Some mistakes you might encounter in this exercise:

| Implementation Mistake | Observable Symptom | How to Check |
|---|---|---|
| Forgot to add 32 | `0°C` produces `0°F` | Check the offset between the two temperature scales |
| Used the reverse formula by mistake | Results do not match at 0, 100, or 25 | Verify the conversion direction is Celsius to Fahrenheit |
| Used the wrong factor | Result diverges proportionally to input magnitude | Cross-check the `9/5` factor |
| Wrong sign or misplaced parentheses | Negative values, especially -40, are incorrect | Check the order of multiplication, division, and addition |
| Expected computed using the SUT itself | Test can stay green even when the formula is wrong | Record expected values independently from verified examples |
| Wrong package or JUnit not configured | Test does not compile or is not discovered | Check source set structure, imports, and build configuration |

Do not edit the test to match actual without reviewing the requirement first. If the result differs from expected, verify the formula and reference data first. A green test is meaningful only when expected is right.

## 10. Extended Practice: Reverse Conversion

Once the first cycle is complete, perform a new TDD cycle on your own for the `fahrenheitToCelsius` method. The independently defined formula:

\[
C = (F - 32) \times \frac{5}{9}
\]

Reference examples:

| Fahrenheit Input | Expected Celsius Result |
|---:|---:|
| 32 | 0 |
| 212 | 100 |
| -40 | -40 |
| 77 | 25 |

Write the first test for `32°F` yourself first. Run the test to see it red because the method does not exist yet, implement the minimal code, and then add the remaining values. Only after the tests pass should you consider general refactoring.

A complete parameterized test method can look like the following when placed inside `TemperatureConverterTest` (the class needs `converter` as in the main exercise example):

```java
@ParameterizedTest(name = "{0}°F converts to {1}°C")
@CsvSource({
    "32.0, 0.0",
    "212.0, 100.0",
    "-40.0, -40.0",
    "77.0, 25.0"
})
void convertsFahrenheitToCelsius(double fahrenheit, double expectedCelsius) {
    double actual = converter.fahrenheitToCelsius(fahrenheit);

    assertEquals(expectedCelsius, actual, 0.0001);
}
```

Complete the Red–Green cycle yourself before looking at this test hint. Then implement the formula and run both the forward and reverse conversion tests to check for regressions.

## 11. Self-Assessment Exercises

After completing the main lesson, answer the following questions:

1. Why should the first test verify a concrete example like `0°C` instead of immediately writing a large test suite?
2. On the first run, how does a compilation error from a missing class differ from an assertion error from a wrong result?
3. Why must the expected value `32.0` be written directly or taken from an independent source?
4. If the `100°C` test passes right after being added without modifying production code, does that violate TDD? Why or why not?
5. Why is `@ParameterizedTest` suitable when multiple datasets test the same rule?
6. If we want to round the result to one decimal place, which requirement needs to be clarified before writing the test?
7. If we add checks for `NaN` or infinity, how must the input and output contract be defined?

Self-assessment hints:

- Each test should have a single understandable goal and provide fast feedback.
- A compilation error indicates the API or configuration is not ready; an assertion error after the test compiles indicates behavior does not yet meet expected.
- Expected must be independent of implementation to detect bugs in the formula itself.
- A new test can pass immediately if the existing code already satisfies the behavior; TDD does not require editing production code for every test.
- Parameterized tests reduce duplication while still displaying each dataset in the report.
- Rounding rules and the input domain must be confirmed before turning them into test criteria.

## 12. Checklist for Completing the First TDD Cycle

- [ ] Described a simple rule and defined inputs and outputs.
- [ ] Expected results come from an independent formula or reference examples.
- [ ] Wrote the first test before implementing the behavior.
- [ ] Ran the test and observed a meaningful failure.
- [ ] Wrote minimal code to make the test pass.
- [ ] Added representative cases and boundary values.
- [ ] Tests can run independently, without relying on order or shared state.
- [ ] Refactored when helpful and reran all tests.
- [ ] Did not add out-of-scope rounding rules or data handling without a requirement.
- [ ] Can explain where Red, Green, and Refactor occurred in the steps.

## 13. Practice Conclusion

The first TDD cycle does not need a complex system. Just a clear rule, a test with an independent expected result, and a small implementation are enough to experience Red–Green–Refactor in full. When a test is red for the right reason, the Green step has a concrete target; when tests are green, the Refactor step can improve structure while protecting behavior. Repeating this approach with boundary cases, dependencies, and test doubles will help learners build the habit of getting fast feedback and making safe code changes.
