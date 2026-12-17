# Running Tests with an IDE, Command Line, and Automated Runner

In the **Practical Tools** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, Test-Driven Development (TDD) relies on fast, repeatable feedback. Developers need to know how to run an individual test, run the full test suite, and have the system automatically verify changes. With JUnit, you can perform these actions from an IDE, command-line tools like Gradle or Maven, and a continuous integration (CI) pipeline.

The three ways of running tests complement one another. The IDE is convenient for writing, reading failures, and debugging. The command line executes the exact task the team uses in the build environment. The automated runner executes checks under unified rules whenever code is pushed to the repository or a merge request is opened. Regardless of which one you use, the results must answer: which tests ran, which tests failed, and why?

## Preparing the Project and Test Suite

A Java project using JUnit typically keeps production code and test code in two separate areas:

~~~text
project/
├── src/
│   ├── main/
│   │   └── java/
│   │       └── com/example/checkout/
│   │           └── ShippingFeeCalculator.java
│   └── test/
│       └── java/
│           └── com/example/checkout/
│               └── ShippingFeeCalculatorTest.java
├── build.gradle
└── gradlew
~~~

With Maven, source directories are also typically **src/main/java** and **src/test/java**, while project configuration resides in **pom.xml**. Test code must be placed in the test source set so the build tool compiles and runs it with the test dependencies.

For example, a JUnit 5 test class might contain:

~~~java
package com.example.checkout;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorTest {
    @Test
    void waivesStandardFeeAtThreshold() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        assertEquals(0, calculator.calculate(500_000, false));
    }
}
~~~

Before running tests, confirm the project has declared JUnit Jupiter and configured the corresponding test runner. With Gradle, the **test** task needs to use JUnit Platform, usually via **useJUnitPlatform()**. With Maven, the Surefire configuration must support JUnit Platform. Many projects already have these pieces set up; follow the project's existing configuration.

## Running Tests from an IDE

Popular Java IDEs such as IntelliJ IDEA, Eclipse, and Visual Studio Code can recognize JUnit tests, display status, and allow re-running directly in the editor. Button labels or action locations may vary by version and extensions, but the basic workflow is similar.

1. Open the project by selecting the root directory or the Gradle/Maven configuration file so the IDE recognizes modules and dependencies properly.
2. Wait for the IDE to sync configuration and finish indexing. If JUnit is not recognized yet, check dependencies and reload the project from Gradle or Maven.
3. Open the test class. The IDE usually displays a run icon next to the class or method annotated with **@Test**.
4. Run the method you are currently writing for fast feedback. When you need to check interactions across multiple behaviors, run the entire test class or package.
5. Read the results panel. Select a failed test to inspect the assertion message, expected value, actual value, and stack trace.
6. Set a breakpoint and select Debug when you need to trace execution flow. After fixing code, re-run the failed test and then run a broader set of tests.

In IntelliJ IDEA, actions typically start from the Run icon next to the test method or class; results appear in the Run tool window. In Eclipse, you can select a class or method and use **Run As → JUnit Test**; results display in the JUnit view. In Visual Studio Code, install Java extensions that support testing, open Test Explorer, or use the run icons next to methods. If the IDE does not display these icons, check installed extensions, the selected JDK, source folders, and whether the IDE has reloaded the build configuration.

The IDE is especially useful during the Red or Green steps of TDD: running a single method keeps the loop short. However, before wrapping up work, still run the test suite using the project's standard build task to ensure the IDE environment is not masking a configuration issue.

## Running Tests from the Command Line

The command line provides a consistent way to run tests between developer machines and CI machines. Prefer the Gradle Wrapper (**gradlew** or **gradlew.bat**) or Maven Wrapper (**mvnw** or **mvnw.cmd**) if the project provides one. Wrappers select the tool version declared by the project, reducing discrepancies caused by different local installations on each machine.

### With Gradle

From the project root directory, run all tests:

~~~bash
./gradlew test
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat test
~~~

Run a single test class for fast feedback:

~~~bash
./gradlew test --tests "com.example.checkout.ShippingFeeCalculatorTest"
~~~

You can filter down to a single test method:

~~~bash
./gradlew test --tests "com.example.checkout.ShippingFeeCalculatorTest.waivesStandardFeeAtThreshold"
~~~

In a multi-module project, specify the task of the module to test, for example:

~~~bash
./gradlew :checkout:test
~~~

Gradle typically writes the HTML report to **build/reports/tests/test/index.html** and XML results to **build/test-results/test/**. The HTML report gives an overview of passed, failed, or skipped tests; XML is typically read by CI systems to aggregate results.

### With Maven

Run all tests in the project:

~~~bash
mvn test
~~~

Run a single class:

~~~bash
mvn -Dtest=ShippingFeeCalculatorTest test
~~~

Run a single method within a class:

~~~bash
mvn -Dtest=ShippingFeeCalculatorTest#waivesStandardFeeAtThreshold test
~~~

In a multi-module project, you can run a target module along with its dependent modules using the **-pl** and **-am** options, for example:

~~~bash
mvn -pl checkout -am test
~~~

Maven Surefire typically saves reports in **target/surefire-reports/**. Open the corresponding report to view test names, error messages, and stack traces.

Package, module, and method names in the commands above are examples; replace them with your project's actual names. If the project uses a wrapper, replace **mvn** with the corresponding wrapper command. When you need to see what a task is doing, you can increase the tool's log verbosity, but prioritize reading the first meaningful error message instead of only looking at the end of the log.

## Integrating Tests into an Automated Runner

An automated runner in CI executes build and test steps on a system-managed machine. It is usually triggered on new commits or when opening/updating a pull request. As a result, every change is verified by a repeatable process and the team receives results before merging code.

A simple GitHub Actions workflow for a Gradle project might look like this. Save the contents to **.github/workflows/tests.yml**:

~~~yaml
name: tests

on:
  push:
  pull_request:

jobs:
  unit-tests:
    runs-on: ubuntu-latest
    steps:
      - name: Get source code
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Run unit tests
        run: ./gradlew test

      - name: Save test report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-test-report
          path: build/reports/tests/test/
~~~

The Java version in the example must match the version required by the project. If the project uses Maven, the test step can use **mvn -B test** or the Maven Wrapper; ensure the CI environment has Maven and the corresponding JUnit configuration. For multi-module projects, select the appropriate task or module rather than accidentally running only part of the codebase by default.

A test workflow typically includes the following parts:

- **Fetch source code:** check out the exact commit under test.
- **Set up environment:** install the JDK and configure the matching Gradle/Maven version.
- **Build and run tests:** compile production code, compile test code, and execute test tasks.
- **Save results:** retain reports so developers can inspect the cause when a job fails.
- **Report status:** report pass or fail status back to the commit or pull request.

In repository settings, the team can require the test job to pass before allowing a pull request to merge. This turns the test suite into a verifiable quality gate. When a job fails, inspect the logs and reports of that exact commit; do not merge simply because a re-run happened to pass without understanding the cause.

## Combining IDE, Command Line, and CI in the TDD Cycle

The three ways of running tests should be used according to your workflow rhythm:

| Moment | Suitable Execution Method | Purpose |
|---|---|---|
| Writing a new test | Run the method in the IDE or filter one test from the command line | Confirm the test fails because the behavior is not yet implemented |
| Writing code to reach Green | Re-run the newly added test | Verify the smallest change satisfies the example |
| Before and after Refactor | Run the entire relevant test suite | Ensure existing behaviors remain intact |
| Before creating a commit or pull request | Run the standard task from the command line | Verify against the project's build configuration |
| When pushing code or opening a pull request | Let CI run automatically | Verify changes in the team's unified environment |

For example, when adding a free-shipping rule at a threshold, a developer can write **waivesStandardFeeAtThreshold()** and run that method alone from the IDE. If the assertion fails because the actual fee is still 30,000 VND while the expected fee is 0, we have a meaningful Red state. After fixing the condition, re-run the method to reach Green. Next, run the whole class and the full test task to detect impacts on existing behaviors. When opening a pull request, CI re-runs the standard task and stores reports so reviewers can inspect the results.

This approach keeps feedback fast during development while still providing a broad, repeatable verification before changes are merged.

## Reading Results and Handling Common Failures

A test runner typically classifies tests into statuses such as passed, failed, error, or skipped. Exact terminology varies by tool, so you need to distinguish causes to choose the right next step.

| Symptom | Common Meaning | How to Investigate |
|---|---|---|
| Assertion failed | Test ran, but the result did not match expectations | Read expected/actual, check business rules and input data |
| Compilation error | Production code or test code failed to compile | Fix syntax, types, imports, or dependencies; this is not a valid Red yet |
| No tests found | Runner discovered no tests | Check **@Test** annotation, class names, source sets, test engine, and command filters |
| IDE passes but CLI fails | Configuration or environment differs between the two | Align JDK, build configuration, dependencies, and working directory |
| Fails only on CI | CI machine may differ from local machine in JDK, OS, locale, timezone, or env vars | Read CI logs, reproduce matching environment, and eliminate unstable dependencies |
| Test passes sometimes and fails other times | Test may depend on time, network, execution order, or shared state | Isolate data, control time/randomness, and replace external dependencies with test doubles when appropriate |

When a test fails, open the first stack trace frame pointing to project code and examine the relevant assertion. If an error occurs during setup or when calling an external service, determine whether it is an environment issue or the behavior under test. A run that fails due to being unable to connect to a database does not prove that a business assertion detected a bug.

If a test fails only when run with the full suite, check for shared state, static data, execution order, and unreleased resources. Unit tests should be independent so they can run alone or in any order and still produce the same result.

Do not skip failing tests, disable the test task, or alter assertions just to turn CI green. If business rules changed, intentionally update examples and expected results while documenting the reason. If the issue is environmental, fix the configuration or isolate dependencies so subsequent runs are reproducible.

## Practices for Fast and Reliable Feedback

- Run a single method or small class in the IDE while developing one behavior.
- Run all related tests after any change affecting multiple behaviors.
- Use the Gradle/Maven Wrapper and the same JDK version as the team's configuration.
- Before submitting changes, run the standard test task from the command line.
- Let CI run automatically on commits and pull requests; preserve reports on failure.
- When results differ between IDE, local machine, and CI, compare environments and actual commands before modifying code.
- Keep tests fast, independent, and deterministic; use test doubles to control dependencies when unit tests need immediate feedback.

Code coverage can help identify unexecuted code paths, but high coverage alone does not prove that expected outcomes are verified properly. Evaluate quality by meaningful behaviors, boundary cases, and the ability to detect incorrect changes.

In TDD, test runners are part of the feedback loop. The IDE enables quick testing of individual examples, the command line verifies the standard build task, and CI repeats verification on every shared change. When all three ways produce consistent results and reports are clear enough to trace failures, the team can advance in small steps and improve design with confidence.
