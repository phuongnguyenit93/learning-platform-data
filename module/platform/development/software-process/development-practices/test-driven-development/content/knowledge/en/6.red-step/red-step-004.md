# Distinguish Intentional Compilation Errors from Behavior Test Failures

In the **Red Step** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, Red is feedback indicating that a new test example has not yet been satisfied. However, not every red indicator in an IDE or every build command with a non-zero exit code proves that business behavior is wrong. It is necessary to distinguish compilation errors, assertion failures, test execution errors, and environment errors to know the next step in Test-Driven Development (TDD).

A test can only verify behavior when it compiles, is discovered by the runner, actually executes, and reaches the point of checking the result. A compilation error can be an intentional initial signal when we have just described an API that does not yet exist. At that moment, however, no assertion has run yet. To check behavior, bring the code to a compilable state and then run the test to observe the actual result.

## What Steps Does a Test Run Go Through?

With JUnit 5 in a Java project, the toolchain usually executes the following sequence:

1. Compile production code.
2. Compile test code and link required dependencies.
3. Discover test classes and test methods.
4. Initialize required fixtures or objects, then execute methods with test annotations.
5. Evaluate assertions and record results.
6. Clean up resources and generate reports.

If the process stops at the compilation step, the test has not executed. If the test class is not discovered, no assertions run. Only when the test method has executed through to the result verification part do we have direct evidence that the expected behavior has not been met.

Therefore, read the detailed output instead of looking only at a red icon or a summary line like "BUILD FAILED". The same command can fail due to a syntax error, an assertion error, an unexpected exception, or failure to initialize the environment.

## Intentional Compilation Errors in the Red Step

When writing tests first, we sometimes describe a production class or method that does not yet exist. For example, a test calls **DiscountCalculator.discountFor(...)** before the **DiscountCalculator** class is created. The compiler reports that the class or method cannot be found.

This can be an intentional compilation error: the test has outlined the API we want to use. It helps clarify the method name, parameters, and result type. However, this error only confirms that the code currently lacks the structure needed to compile. It has not tested the discount rule yet.

There are two steps to distinguish:

- **Feedback on API shape:** test code fails to compile because the expected type or method does not exist yet. This can be the first signal in a TDD approach.
- **Feedback on behavior:** test code has compiled and executed, but the actual result does not match the expected result. Only this is an assertion failure demonstrating unmet behavior.

After seeing a missing class or method error, create the minimal declaration so the project compiles. There is no need to implement the business rule right away. The goal is to move from a structural error to a runnable test so assertions can point out the behavior that needs adding.

Compilation errors are not always intentional. If one stems from a typo in the test class itself, a missing import, wrong data types, syntax errors, a missing JUnit dependency, or JDK configuration, that is an error to fix before continuing. Do not treat those as evidence that the test has detected incorrect business behavior.

## Assertion Failure: The Test Ran and Behavior Is Incorrect

An assertion failure occurs when a test has executed up to the verification statement and the result does not match expectations. For example, a requirement states that orders from 100,000 VND receive a 10% discount. For a 100,000 VND order, the discount must be 10,000 VND.

Write the JUnit 5 test first:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {
    @Test
    void appliesTenPercentDiscountAtThreshold() {
        DiscountCalculator calculator = new DiscountCalculator();

        assertEquals(10_000, calculator.discountFor(100_000));
    }
}
~~~

On the first attempt, the class or method may not exist yet, so the project does not compile. After confirming this is the API being designed, create the minimal declaration:

~~~java
final class DiscountCalculator {
    int discountFor(int subtotal) {
        return 0;
    }
}
~~~

Re-run the test. Now the code compiles and JUnit can execute the method. The test fails because the actual result is 0 while the expected result is 10,000. This is a meaningful Red state regarding behavior: we have proven the specific example is not yet satisfied.

Next, write the smallest amount of code to turn the test green:

~~~java
final class DiscountCalculator {
    int discountFor(int subtotal) {
        return subtotal >= 100_000 ? subtotal / 10 : 0;
    }
}
~~~

Re-run the test. If the assertion succeeds, the threshold example has turned Green. Afterward, continue adding other cases such as orders below the threshold, orders above the threshold, and invalid data according to the contract. Do not infer that one green case confirms every case of the discount rule.

An assertion message usually displays the expected value and the actual value. Use those two values to identify the difference. If expected is 10,000 and actual is 0, the threshold condition or calculation may not be implemented yet. If the two values differ because currency units or rounding rules are unclear, review the requirement before modifying code.

## Distinguishing Assertion Failures from Test Execution Errors

A test may be discovered and start running yet end with an unexpected exception before the assertion is evaluated. The runner usually reports an error status rather than an assertion failure.

For example, if the production method throws a NullPointerException due to accessing an uninitialized object, the test executed but did not reach result verification. That exception may be a bug in production code, in test data setup, or in a test double.

Some common situations:

| Result | What happened | How to handle |
|---|---|---|
| Compilation error | Production or test code does not compile | Read the first error; fix syntax, types, imports, or dependencies |
| Class/method not found | Test calls an undeclared API or wrong name | Confirm the intended API; create minimal declaration or fix the call name |
| Assertion failed | Test ran up to the assertion, but the result differs from expected | Compare expected/actual and cross-check business rules |
| Unexpected exception | Test started running but stopped due to an exception | Determine whether the exception arose in setup, production code, or a test double |
| No tests found | Runner did not discover any test cases | Check annotations, class names, test engine config, and filters |
| Environment/setup failure | Failed to initialize required environment or dependencies | Fix configuration, resources, or test services and re-run |

Do not alter assertions to mask an unexpected exception. First determine whether the exception is part of the contract or an unintended defect. If the requirement says invalid input must throw IllegalArgumentException, write a test verifying that exact exception with **assertThrows**. If NullPointerException occurs while processing valid input, that may be a production bug to fix.

## How to Read Results in the IDE and Command Line

In the IDE, open the run results and identify where the test stopped. If the IDE shows a compilation error, open the first message in the Build section. If JUnit displays a failing method, select that method to inspect expected, actual, and the stack trace. When needed, set breakpoints in setup, the production method call, and the assertion to inspect actual data.

With Gradle, you can run a specific test class:

~~~bash
./gradlew test --tests "com.example.DiscountCalculatorTest"
~~~

With Maven:

~~~bash
mvn -Dtest=DiscountCalculatorTest test
~~~

The package and class names in the examples must be replaced with the project's actual names. Gradle and Maven may return a non-zero exit code for both compilation errors and test failures. The exit code only indicates that the task did not complete successfully; the logs and reports reveal the cause.

When reading logs, look for the first meaningful error. Errors appearing later may merely be consequences of the initial error. For example, if a production class fails to compile, subsequent messages about being unable to load the test class may be a side effect rather than an independent issue.

## A Repeatable Process for Handling Red

When a new test produces a red result, follow this sequence:

1. **Confirm the right command ran:** check the right module, test class, and method to execute.
2. **Check compilation:** if it failed because a new API does not exist yet, confirm that is the design being sketched. If the error is in the test, imports, or configuration, fix that error first.
3. **Create minimal declarations:** when needed, add just enough class and method signatures for the code to compile, without implementing business rules yet.
4. **Re-run the test:** ensure the runner discovers and executes the right method.
5. **Read the failure cause:** identify whether it is an assertion mismatch, an unexpected exception, or an environment setup error.
6. **Confirm a meaningful Red:** the test fails because the specific behavior has not been met, not because of an unrelated error.
7. **Proceed to Green:** write minimal code satisfying the example and re-run both the new test and related tests.

If a test fails because of missing dependencies or because the environment lacks a required service, fix the configuration or replace the dependency with an appropriate test double in unit tests. Do not proceed with implementation based on a run that has not actually verified behavior.

## Example of States Within a Single TDD Cycle

For a rule granting a 10% discount on orders from 100,000 VND:

| Run | Code state | Result | Meaning |
|---|---|---|---|
| 1 | `DiscountCalculator` class does not exist yet | Compilation error: class not found | API not yet declared; no behavioral check yet |
| 2 | Class and method exist, always returning 0 | Assertion failed: expected 10,000, actual 0 | Test ran and behavior is not yet right |
| 3 | Method calculates discount by threshold | Assertion passed | Example at threshold passed |
| 4 | Refactored constant names or conditional structure | Test suite still passes | Confirmed behavior is preserved |

This table shows that the Red state can appear at multiple levels. A compilation error on the first run can help sketch the API, but it does not replace an assertion failure. Only after the test can execute does the team have evidence of the behavior that needs to change.

## Confusions to Avoid

- **Treating every build failure as a valid Red:** builds can stop due to syntax, dependency, or environment errors.
- **Assuming compilation errors already test business rules:** when no test method runs, no behavior has been verified.
- **Ignoring compilation errors thinking they are intentional:** errors in the test itself or configuration must be fixed so assertions can run.
- **Changing too much code before seeing an assertion failure:** when code is written before tests run, the team loses the chance to get specific feedback.
- **Changing expected to match the current result:** only change the expected value when the business requirement has been reconfirmed.
- **Confusing any exception with valid rejection behavior:** tests must verify the exact error type and the exact condition causing the error.

A good Red cycle must have a clear cause. Looking at the result, a developer can explain which test ran, which rule it verifies, and why the current result does not yet pass.

## Review Checklist Before Moving to Green

- The new test has been discovered by the runner.
- If there was a compilation error, it was determined whether it was an undeclared API or an error in tests/configuration.
- Test code compiled successfully before evaluating behavior.
- The test executed up to the assertion or contract exception check.
- The failure's cause is directly related to the behavior to be added.
- Expected values come from requirements, not guesses made to pass the test.
- Environment and dependency errors have been distinguished from product defects.

In TDD, the purpose of the Red step is to produce concrete evidence of an unmet behavior. Intentional compilation errors can help shape the API at the start of the cycle, but you must continue until the test compiles and runs. When the assertion fails as predicted, you have a reliable starting point for writing minimal code in the Green step.
