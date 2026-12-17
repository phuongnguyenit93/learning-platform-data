# Preparing a Java Project with a Compatible JDK and Testing Libraries

To practice Test-Driven Development (TDD), a Java project needs a toolchain that can compile code, run automated tests, and produce consistent results across developer machines and CI environments. Preparation includes selecting a JDK version, configuring the build tool, adding JUnit, synchronizing IDE settings, and verifying that a sample test runs.

This lesson uses Maven as the primary example with JDK 17 and JUnit Jupiter 5.11.4. This is a concrete reference configuration so the whole team can start from the same baseline; it is not a claim that these are the latest versions. If the project already has version standards, prioritize those standards and verify compatibility before upgrading.

## 1. Understanding the Components in a Java Environment

A Java testing project typically includes the following components:

| Component | Role | What to Check |
|---|---|---|
| JDK (Java Development Kit) | Provides the javac compiler, Java Virtual Machine, and development tools | Installed version, JAVA_HOME, and PATH |
| Maven or Gradle | Manages dependencies, compilation, test execution, and packaging | Wrapper version, JDK actually used by the tool |
| JUnit Jupiter | API and engine for writing, discovering, and running JUnit 5 tests | Compatible API and engine versions |
| Maven Surefire or Gradle Test | Connects the build tool's test task to JUnit Platform | Test discovery and execution configuration |
| IDE | Assists with writing, running, and debugging code | Project SDK, language level, and build configuration |
| CI | Re-runs the build and test pipeline on the server | Uses the same agreed JDK, wrapper, and test commands |

The JDK, JUnit, and the build tool have distinct responsibilities. The JDK compiles and runs the program; JUnit provides the way to write and organize tests; Maven or Gradle downloads libraries and orchestrates the build steps. Installing JUnit into the IDE without declaring it in the project configuration will make other team members' environments non-reproducible.

With JUnit 5, JUnit Jupiter is the programming model for writing tests. JUnit Platform is the foundation for discovering and launching test engines. The aggregator artifact junit-jupiter provides the components needed for common cases, including the Jupiter API and engine. Using a compatible Maven Surefire version lets the team run JUnit Platform via Maven's test command.

## 2. Choosing a JDK and Aligning on the Java Version

Before installing, determine the Java version the project needs to support. Consider the following factors:

- The Java version running in the deployment environment.
- Organizational or product policies on supported JDK versions.
- Compatibility of third-party frameworks and libraries.
- Ability to install the same version on development machines and CI.
- Support lifecycle and JDK upgrade plans.

When starting a new project without existing constraints, JDK 17 or JDK 21 are common LTS milestones to consider. The example in this lesson selects Java 17 as the target language level. Team members can run builds with JDK 17 or a newer JDK, provided the project's libraries and tools support that environment.

Distinguish between **the JDK used to run the build** and **the target Java version of the source code**. The release property in the compiler configuration determines the Java level that compiled code is compatible with. If the team sets release to 17, source code cannot accidentally use APIs introduced only in Java 21, even when a developer's machine runs JDK 21.

After installing the JDK, open a new terminal and check:

~~~shell
java -version
javac -version
~~~

Both commands must return an appropriate version. If java runs but javac is not recognized, the machine may only have a runtime installed or PATH may not point to the JDK's bin directory.

On Windows, inspect environment variable settings using PowerShell:

~~~powershell
$env:JAVA_HOME
$env:Path
where.exe java
where.exe javac
~~~

JAVA_HOME should point to the JDK root directory, such as a JDK 17 installation directory; PATH needs to contain the path to the bin directory inside that JDK. Do not set JAVA_HOME to point directly to the bin directory.

On macOS or Linux, use the following commands to check the currently selected paths:

~~~shell
echo "$JAVA_HOME"
which java
which javac
~~~

If the machine has multiple JDKs, verify that commands resolve to the intended version. Changing the JDK in the IDE does not necessarily change the JDK used by the terminal or Maven.

## 3. Choosing and Pinning the Build Tool

Both Maven and Gradle are suitable for building Java projects with JUnit. Choose the tool the team is already familiar with or the one the project already uses. Do not add both to a single project just to run the same test suite.

Maven organizes configuration in pom.xml. Gradle uses build.gradle or build.gradle.kts. Both provide wrappers so the project carries the agreed build tool version. A wrapper ensures team members and CI use the same version without depending on whether Maven or Gradle is preinstalled globally on the machine.

With Maven, generate or add the Maven Wrapper for the version chosen by the team. Then use the wrapper command inside the repository:

~~~shell
mvnw.cmd -version
mvnw.cmd test
~~~

On macOS or Linux:

~~~shell
./mvnw -version
./mvnw test
~~~

The version command shows which JDK Maven is running with. Check the Java information in the output, because Maven may use a different JDK than the java -version command due to JAVA_HOME or IDE configuration.

Commit the wrapper files generated by Maven with the project, including the .mvn/wrapper directory and the corresponding wrapper scripts. Do not commit temporary build directories such as target.

## 4. Configuring Maven and JUnit Jupiter

A typical Maven project structure:

~~~text
tdd-java/
├── .mvn/
│   └── wrapper/
├── mvnw
├── mvnw.cmd
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/
    └── test/
        └── java/
            └── com/example/
~~~

Application code goes in src/main/java. Test code goes in src/test/java and usually mirrors the package structure of the class under test. This allows the build tool to compile application code and test code with separate classpaths.

The minimal pom.xml example below uses Java 17, JUnit Jupiter 5.11.4, Maven Compiler Plugin, and Maven Surefire Plugin:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>tdd-java</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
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
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The dependency has test scope, so JUnit is only on the test classpath and does not become a runtime library of the application. Maven Surefire is responsible for discovering and running tests in the test phase. Using a Surefire version that supports JUnit Platform lets Maven recognize tests written with JUnit Jupiter.

The dependency references the junit.version property to keep a single place for managing the JUnit version. When the project adds other JUnit components, align the related versions rather than arbitrarily declaring incompatible versions.

After saving pom.xml, download dependencies and run the build:

~~~shell
mvnw.cmd test
~~~

If running on macOS or Linux, use ./mvnw test. The first run may take some time because Maven downloads plugins and libraries from the repository. Subsequent runs are usually faster thanks to the local cache.

## 5. Configuring Gradle If the Project Uses Gradle

If the project already uses Gradle, declare JUnit Jupiter in build.gradle.kts as follows:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Gradle Toolchain specifies the JDK version used to compile and run Java tasks according to the project configuration. The useJUnitPlatform configuration instructs the test task to use JUnit Platform to discover and run Jupiter tests. The Gradle wrapper is stored in the repository; use gradlew.bat test on Windows or ./gradlew test on macOS/Linux.

Do not copy a Maven configuration verbatim into a Gradle project. Choose one build tool and manage dependencies in that tool's configuration file. When upgrading the JUnit version, align the corresponding JUnit Platform components and re-verify the test execution configuration.

## 6. Creating a Sample Test with JUnit

After configuring the build tool, create a small test to confirm JUnit is downloaded, discovered, and executed properly. The example below tests addition on a Calculator class.

First, create the file src/test/java/com/example/CalculatorTest.java:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CalculatorTest {

    @Test
    void addsTwoNumbers() {
        Calculator calculator = new Calculator();

        assertEquals(5, calculator.add(2, 3));
    }
}
~~~

After writing the test, create the Calculator class with a minimal skeleton so the code compiles but the behavior is not yet correct:

~~~java
package com.example;

public class Calculator {

    public int add(int first, int second) {
        return 0;
    }
}
~~~

Run the test. JUnit must discover and execute the test method, then report a failure because the actual result is 0 instead of 5. This is the Red step at the assertion level: the environment runs, but the behavior does not yet meet the requirement. If the build fails because JUnit cannot be downloaded or the JDK cannot be found, that is an environment error and must be fixed before continuing the cycle.

Next, replace the skeleton in src/main/java/com/example/Calculator.java with the minimal code that satisfies the test:

~~~java
package com.example;

public class Calculator {

    public int add(int first, int second) {
        return first + second;
    }
}
~~~

Re-run the test command. When the test turns passing, the Green step is reached. You can then improve naming, structure, or code organization while keeping the test passing. For real problems, add tests for boundary cases according to agreed rules before changing the design.

This example simultaneously confirms three things: the JDK compiles the source code, Maven/Gradle finds test classes in the test directory, and JUnit Jupiter executes methods annotated with Test.

## 7. Synchronizing IDE Settings with the Build Tool

An IDE may provide its own way to run tests, but the final result must be consistent with the project's build command. Check the following items in the IDE:

- Project SDK or Gradle/Maven JDK points to a JDK supported by the project.
- Language level matches the target Java version, such as 17.
- The src/main/java directory is recognized as application source code.
- The src/test/java directory is recognized as test source code.
- Maven or Gradle has reloaded dependency configuration after editing the build file.
- The IDE recognizes org.junit.jupiter.api.Test and JUnit assertions.

If the IDE can run tests but the wrapper command fails, check the dependency and plugin configuration in the build file. If the wrapper passes but the IDE reports import errors, reload the Maven/Gradle project and check the IDE's JDK. Avoid adding JUnit JARs manually to the IDE configuration because dependencies must be managed centrally in the build file.

## 8. Managing Test Doubles and Supporting Libraries

JUnit provides test structure and assertions; it does not require the project to have a mocking library. When a test needs to isolate dependencies, the team can create simple test doubles in Java:

- A Stub returns fixed data to test execution branches.
- A Fake provides a simple working implementation, such as an in-memory data store.
- A Mock verifies a specific interaction when that interaction is part of the behavior under test.

If a mocking framework is needed, Mockito is a common choice in the Java ecosystem. Add it only when there is a clear need, declare it in test scope, and choose a version compatible with the JDK, JUnit, and existing libraries. You do not need Mockito just to start writing JUnit tests; handwritten test doubles are often sufficient for small, straightforward dependencies.

A unit test should control its dependencies so results repeat consistently. Avoid real network calls, shared database access, or dependence on the system clock in tests that need to run fast in every Red–Green–Refactor cycle. Integration tests against real services should be organized at the appropriate layer with their own environment configuration.

## 9. Verifying the Entire Environment Before Starting TDD

Use the following checklist to confirm the development machine is ready:

| Check | How to Verify | Expected Result |
|---|---|---|
| JDK | java -version and javac -version | Both use the agreed JDK |
| JAVA_HOME | Inspect the environment variable | Points to the JDK root directory |
| Build tool | mvnw.cmd -version or gradlew.bat --version | Wrapper runs with a compatible JDK |
| Dependency | Run the wrapper test command | JUnit downloads successfully |
| Test discovery | Run CalculatorTest | Test is discovered and executed |
| IDE | Run the same test in the IDE | Result matches the wrapper |
| CI | Run the wrapper command in the pipeline | Build is reproducible on a clean environment |

Common issues:

| Symptom | Possible Cause | Resolution |
|---|---|---|
| java runs but javac is not found | Only runtime is installed or PATH is wrong | Install a full JDK and update JAVA_HOME/PATH |
| Maven reports release version is not supported | Maven is running on an older JDK than the release level | Check the JDK in mvnw.cmd -version output |
| JUnit imports fail | Dependencies not downloaded or IDE out of sync | Check pom.xml/build.gradle and reload the project |
| Tests are not discovered | Class name breaks convention, missing annotation, or wrong runner config | Check test names, JUnit Jupiter imports, and Surefire/useJUnitPlatform |
| IDE passes but wrapper fails | IDE and build tool use different JDKs or dependencies | Run tests with the wrapper and align configuration |
| Tests fail due to dependency download error | Network repository or proxy configuration issue | Fix connectivity or repository configuration before evaluating test results |

To reduce differences across machines, commit the Maven/Gradle Wrapper, declare dependencies with explicit versions, standardize the JDK for CI, and treat wrapper commands as standard in project documentation. When upgrading JDK, JUnit, or build tools, update related version groups in a controlled manner and re-run all tests.

## 10. Starting the Red–Green–Refactor Cycle

Once the environment is ready, a TDD cycle should proceed in order:

1. Pick a small, concrete behavior and agree on the expected outcome.
2. Write a JUnit test for that behavior before writing production code.
3. Run the test using the wrapper and confirm it fails because the behavior is not yet implemented.
4. Write the minimal code to make the test pass.
5. Refactor the code and re-run the tests to catch regressions.
6. Repeat with the next behavior, including boundary cases and dependency failures when appropriate.

A solid environment keeps TDD feedback fast and trustworthy. A red test due to missing behavior is meaningful; a green test indicates the described behavior is working; and a test suite that runs reliably after refactoring gives the team higher confidence when changing code. Therefore, treat the JDK, build wrapper, JUnit, and IDE/CI configuration as part of the development foundation that must be agreed upon and managed alongside source code.
