# Writing Parameterized Tests to Run the Same Client Behavior Across Multiple Factories

## 1. Goal: One Behavioral Test Suite for Every Product Family

In **Abstract Factory**, the client works through **abstract products** and receives products from an **abstract factory**. Multiple **concrete factories** can create different families of objects while still honoring a common contract. Therefore, a key expectation is:

> The same client logic must work properly with every valid concrete factory that the application supports.

For example, a checkout screen has a confirm button and a checkbox to accept terms. The application supports **Light** and **Dark** themes. Regardless of which UI family is chosen, the screen must obey these rules:

- When the user **has not accepted the terms**, payment confirmation must be disallowed.
- After accepting, the confirm operation is permitted.
- If unchecked again, the confirm operation must continue to be rejected.
- The button and checkbox are rendered in the **same** product family.

Writing two nearly identical test suites for `LightFactory` and `DarkFactory` duplicates code and easily misses cases. **Parameterized testing** lets you express the behavior to verify once and re-run it with multiple factory parameter sets.

This lesson uses **Java 17 and JUnit Jupiter 5**. `@ParameterizedTest` defines a test method executed multiple times; `@MethodSource` supplies the data, including factory instances or factory creation functions. This is a technique for testing Abstract Factory, **not a mandatory component of the design pattern**.

## 2. Distinguishing Two Things to Verify

Before writing tests, separate two questions:

| Question | Example | How to Verify |
| --- | --- | --- |
| **Does the client preserve business rules?** | When terms are not accepted, `confirm()` must throw an error in both Light and Dark | Run the **same test** with every factory |
| **Does each factory create the right product family?** | `LightFactory` must supply a Light button and a Light checkbox | Check family-specific observable output or write factory-level contract tests |

The two test groups complement each other. If you only check that the button and checkbox have the right colors, you do not yet know whether the screen enforces payment rules correctly. If you only check the acceptance condition, you might miss a bug where `LightFactory` mistakenly creates a `DarkCheckbox`.

A helpful way to organize this is to **share a single list of factories** across both test groups, while clearly distinguishing shared expectations from variant-specific expectations.

## 3. Parameterized Testing Flow Diagram

```mermaid
flowchart TD
    SOURCE["MethodSource: variant name, Supplier<UiFactory>, expected"] --> RUNNER["JUnit runs the same test method"]
    RUNNER --> LIGHT["LightFactory run"]
    RUNNER --> DARK["DarkFactory run"]
    LIGHT --> CLIENT1["Create CheckoutScreen and test behavior"]
    DARK --> CLIENT2["Create CheckoutScreen and test behavior"]
    CLIENT1 --> RESULT["Compare against the same client contract"]
    CLIENT2 --> RESULT
```

Here, `Supplier<UiFactory>` is a function that **creates a new factory when needed**. Using a supplier instead of sharing a stateful factory instance keeps test runs more independent; each test must also create a new client so checkbox state from an earlier test does not leak over.

## 4. Sample Application Code: Two Factories, One Client

Place the following code in `src/main/java/FactoryTestingDemo.java`. To keep the lesson self-contained and easy to run, all types are nested classes or interfaces inside a single class. The products simply simulate widgets using strings; no real payments occur.

```java
import java.util.Objects;

public final class FactoryTestingDemo {

    private FactoryTestingDemo() {}

    // Abstract product: payment button.
    interface Button {
        String render();
        String click();
    }

    // Abstract product: terms acceptance checkbox.
    interface Checkbox {
        String render();
        void setChecked(boolean checked);
        boolean isChecked();
    }

    // Abstract factory: a set of compatible UI products.
    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // ===== LIGHT product family =====

    static final class LightButton implements Button {
        @Override
        public String render() {
            return "[Light/Button]";
        }

        @Override
        public String click() {
            return "PAYMENT_REQUESTED";
        }
    }

    static final class LightCheckbox implements Checkbox {
        private boolean checked;

        @Override
        public String render() {
            return "[Light/Checkbox:" + (checked ? "on" : "off") + "]";
        }

        @Override
        public void setChecked(boolean checked) {
            this.checked = checked;
        }

        @Override
        public boolean isChecked() {
            return checked;
        }
    }

    static final class LightFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new LightButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new LightCheckbox();
        }
    }

    // ===== DARK product family =====

    static final class DarkButton implements Button {
        @Override
        public String render() {
            return "[Dark/Button]";
        }

        @Override
        public String click() {
            return "PAYMENT_REQUESTED";
        }
    }

    static final class DarkCheckbox implements Checkbox {
        private boolean checked;

        @Override
        public String render() {
            return "[Dark/Checkbox:" + (checked ? "on" : "off") + "]";
        }

        @Override
        public void setChecked(boolean checked) {
            this.checked = checked;
        }

        @Override
        public boolean isChecked() {
            return checked;
        }
    }

    static final class DarkFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new DarkButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new DarkCheckbox();
        }
    }

    // ===== Business client =====

    static final class CheckoutScreen {
        private final Button payButton;
        private final Checkbox acceptTerms;

        CheckoutScreen(UiFactory factory) {
            Objects.requireNonNull(factory, "factory");
            this.payButton = Objects.requireNonNull(
                factory.createButton(), "payButton"
            );
            this.acceptTerms = Objects.requireNonNull(
                factory.createCheckbox(), "acceptTerms"
            );
        }

        String render() {
            return payButton.render() + " | " + acceptTerms.render();
        }

        void acceptTerms(boolean accepted) {
            acceptTerms.setChecked(accepted);
        }

        String confirm() {
            if (!acceptTerms.isChecked()) {
                throw new IllegalStateException(
                    "Terms must be accepted before payment"
                );
            }
            return payButton.click();
        }
    }
}
```

A few points to note:

- `CheckoutScreen` does not mention `LightButton`, `DarkCheckbox`, or variant names. It uses only `Button`, `Checkbox`, and `UiFactory`.
- Both factories supply both products from the **same family**. This is the assumption that the contract test suite must verify.
- `Checkbox` holds checked or unchecked state. Therefore, **do not reuse the same `CheckoutScreen` across tests**.
- The `"PAYMENT_REQUESTED"` value merely represents a simulated event. In a real system, you can verify calls to a *fake payment gateway* instead of triggering real payments.
- `Objects.requireNonNull` catches factories missing a product early; verifying the right product family still requires separate assertions.

## 5. Writing JUnit 5 @ParameterizedTest with @MethodSource

Place the code below in `src/test/java/FactoryTestingDemoTest.java`. Both tests share the `factories()` method to run against both Light and Dark.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.function.Supplier;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

public class FactoryTestingDemoTest {

    // Each tuple holds variant name, factory supplier, and expected family label.
    static Stream<Arguments> factories() {
        return Stream.of(
            Arguments.of(
                "light",
                (Supplier<FactoryTestingDemo.UiFactory>)
                    FactoryTestingDemo.LightFactory::new,
                "Light"
            ),
            Arguments.of(
                "dark",
                (Supplier<FactoryTestingDemo.UiFactory>)
                    FactoryTestingDemo.DarkFactory::new,
                "Dark"
            )
        );
    }

    @ParameterizedTest(name = "{0}: payment confirmation behavior")
    @MethodSource("factories")
    void sameClientBehaviorForEveryFactory(
            String variant,
            Supplier<FactoryTestingDemo.UiFactory> factorySupplier,
            String expectedFamily) {

        FactoryTestingDemo.CheckoutScreen screen =
            new FactoryTestingDemo.CheckoutScreen(
                factorySupplier.get()
            );

        // Not accepted yet: confirmation forbidden.
        assertThrows(IllegalStateException.class, screen::confirm);

        // Accepted: operation allowed across all variants.
        screen.acceptTerms(true);
        assertEquals("PAYMENT_REQUESTED", screen.confirm());

        // Acceptance revoked: must reject again.
        screen.acceptTerms(false);
        assertThrows(IllegalStateException.class, screen::confirm);
    }

    @ParameterizedTest(name = "{0}: products belong to the right family")
    @MethodSource("factories")
    void productsFromFactoryRenderConsistentFamily(
            String variant,
            Supplier<FactoryTestingDemo.UiFactory> factorySupplier,
            String expectedFamily) {

        FactoryTestingDemo.CheckoutScreen screen =
            new FactoryTestingDemo.CheckoutScreen(
                factorySupplier.get()
            );

        assertEquals(
            "[" + expectedFamily + "/Button] | ["
                + expectedFamily + "/Checkbox:off]",
            screen.render()
        );

        screen.acceptTerms(true);

        assertEquals(
            "[" + expectedFamily + "/Button] | ["
                + expectedFamily + "/Checkbox:on]",
            screen.render()
        );
    }
}
```

### Why Choose @MethodSource?

`@CsvSource` is convenient for strings, numbers, and types convertible from strings. However, in this problem, the test needs **a concrete factory or a function that can construct a factory**. `@MethodSource` allows returning a `Stream<Arguments>` containing a `Supplier<UiFactory>`, while also passing along the variant label and expected value.

`@ParameterizedTest(name = "{0}: ...")` displays the case name using the first parameter. This makes it immediately obvious which family failed, such as `dark: products belong to the right family`, rather than only seeing the test method name.

The `factories()` method here is `static`, matching JUnit Jupiter's default rule: a data provider method in the same test class usually must be static unless the test class uses the `PER_CLASS` lifecycle.

The two parameters `variant` and `expectedFamily` serve different purposes: `variant` gives a readable case name; `expectedFamily` is used for family-specific assertions. In the method testing **client behavior**, they do not alter test logic — the same rules apply to every factory.

### How Many Times Does Each Test Actually Run?

With two data rows for Light and Dark, JUnit creates **four test runs**:

| Test Method | Light Factory | Dark Factory |
| --- | --- | --- |
| `sameClientBehaviorForEveryFactory` | 1 run | 1 run |
| `productsFromFactoryRenderConsistentFamily` | 1 run | 1 run |

Each run invokes `factorySupplier.get()` to obtain a fresh factory, then creates a new `CheckoutScreen`. As a result, `Checkbox` state is never shared across test runs.

## 6. Running the Example with Maven

You can structure the project as follows:

```text
abstract-factory-tests/
├── pom.xml
└── src/
    ├── main/java/FactoryTestingDemo.java
    └── test/java/FactoryTestingDemoTest.java
```

A minimal `pom.xml` for the Java 17 and JUnit 5 example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>abstract-factory-tests</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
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
```

From the directory containing `pom.xml`, run:

```bash
mvn test
```

If the classes are saved at the right paths and the environment has JDK 17/Maven, the expected result is **4 runs and 0 failures** (excluding other runs if the project has additional tests). The dependency versions above are fixed example versions for the lesson; a real project can use versions already verified in its build.

> This guide describes how to run the code standalone for learner practice. Authoring this lesson does not include executing Maven or running tests in the learning-material workspace.

## 7. How to Catch Bugs When a Factory Mixes Product Families

Suppose there is a bug in `DarkFactory`:

```java
// Counter-example: faulty change in DarkFactory.
@Override
public Checkbox createCheckbox() {
    return new LightCheckbox(); // Wrong family.
}
```

In that case:

- `sameClientBehaviorForEveryFactory` **can still PASS**, because `LightCheckbox` also supports checking and unchecking, and the client still blocks confirmation when terms are unaccepted.
- `productsFromFactoryRenderConsistentFamily` labeled `Dark` will **FAIL**, because actual output contains `[Light/Checkbox:off]` instead of `[Dark/Checkbox:off]`.

This clearly illustrates **two layers of assurance**: client behavior tests prove business rules do not depend on the variant; product-family contract tests detect when a factory creates an inconsistent set of objects.

There is no need to force business tests to check concrete types via `instanceof DarkCheckbox`. Doing so couples tests too tightly to implementation classes. In the example, rendered strings serve as observable output; in a real system, you can inspect the DOM, message types, output format, or compatibility properties promised by the products.

Another bug: if `LightCheckbox.setChecked(true)` fails to update state, Light's behavior run will FAIL at the confirmation step. Thus, parameterized tests can catch bugs **that impact the client**, even when the root cause lies inside a concrete product.

## 8. How to Add a New Factory Without Duplicating Tests

Suppose the application adds a **High Contrast** family with `HighContrastButton`, `HighContrastCheckbox`, and `HighContrastFactory` implementing the existing interfaces. Once these classes are implemented, you only need to add an entry to `factories()`:

```java
Arguments.of(
    "high-contrast",
    (Supplier<FactoryTestingDemo.UiFactory>)
        FactoryTestingDemo.HighContrastFactory::new,
    "HighContrast"
)
```

The snippet above is an addition **after creating** `HighContrastFactory`; it does not run by itself with sample code containing only Light/Dark. Both test methods remain unchanged, yet each method now executes three runs.

That is the value of parameterized testing: **expanding the variant matrix without duplicating test rules**. Whenever a concrete factory is added, adding it to the test data source should be treated as part of the definition of done.

However, a manually maintained list can omit a new factory. For systems with a configuration registry, you can build the parameter source from the **officially registered factory list**, provided test objects do not hit external infrastructure unpredictably. In large applications, contract tests can live in a base class or dedicated utility while each provider module registers its own set of factories.

## 9. Situations That Make Tests Unreliable

### 9.1. Sharing State Across Runs

A classic mistake is using a `static CheckoutScreen` across all cases. If one test run calls `acceptTerms(true)`, the next run may start already accepted, leading to order-dependent results.

**Fix:** instantiate the client and all stateful objects **inside each test run**. If a factory holds caches or state, use `Supplier<UiFactory>` to create a fresh factory per run; add proper cleanup when clients open files, sockets, or connections.

### 9.2. Letting the Test Pick the Factory by String Name

The following re-implements selection logic inside the test:

```java
UiFactory factory = variant.equals("light")
    ? new LightFactory()
    : new DarkFactory();
```

This often duplicates application logic and can silently skip a variant. Pass `Supplier<UiFactory>` directly from `@MethodSource`. If the goal is to test the **factory selector**, write dedicated tests for the configuration-based selection function, including invalid cases.

### 9.3. A Single Generic Assertion Is Not Enough to Confirm Family Correctness

If you only write:

```java
assertEquals("PAYMENT_REQUESTED", screen.confirm());
```

after acceptance, the test can still PASS even if the factory creates a checkbox from the wrong family. You must add a check on **variant-specific observable values**, or test the factory contract independently.

### 9.4. Over-Specifying Implementation Details

A test protecting business rules should not check every class name, `new` call, constructor invocation count, or CSS detail outside the contract. UI rendering can change while business behavior remains correct. Clearly separate:

- **Shared client behavior tests:** which rules must remain invariant?
- **Product family contract tests:** which output must match the family/format?
- **Component detail tests:** is the appearance or rendering algorithm of an individual product right?

### 9.5. Using Real Shared Environments in Unit Tests

If factories return SDKs calling storage, queues, or payment services, running the same test across multiple factories can cause side effects, incur costs, and introduce network flakiness. In such cases, use **in-memory fakes** or test adapters in unit tests; per-provider integration tests need separate resources and cleanup.

## 10. Scaling Testing Techniques: From Example to Production

### 10.1. Contract Tests per Product Family

For complex abstract products, you can write a shared contract suite for each interface:

| Contract | Question to Verify |
| --- | --- |
| `Button` | On click, does it emit the documented event or request? |
| `Checkbox` | Does checked/unchecked state follow the contract? |
| `UiFactory` | Does it create all non-null products belonging to the same family? |
| `CheckoutScreen` | Does it uphold business rules across every factory? |

These are distinct levels. Avoid making a single integration test shoulder every kind of failure, as pinpointing the root cause becomes difficult when it fails.

### 10.2. Table-Driven Case Testing

For clients with multiple states or actions, you can build a matrix:

| Factory | Terms Acceptance State | Action | Expected |
| --- | --- | --- | --- |
| Light | Not accepted | Confirm | Rejected |
| Light | Accepted | Confirm | Allowed |
| Dark | Not accepted | Confirm | Rejected |
| Dark | Accepted | Confirm | Allowed |

Rows in the table can be generated by combining the factory list with the set of states. However, **you do not need every combination** if many cases add no testing value; prioritize important invariants and business paths.

### 10.3. Readable Failure Messages

To tell which variant failed, name cases using `@ParameterizedTest(name = "{0}: ...")`. If a test checks multiple conditions in one run and failures are hard to read, use `assertAll(...)` or include the variant name in assertion messages. Avoid packing too many unrelated assertions into one test, which makes root-cause analysis harder.

### 10.4. Factory Tests Do Not Replace Real Interaction Testing

Tests written with simple concrete products do not prove that a real user interface works with mouse, keyboard, accessibility, or browser environments. Likewise, cloud fake adapters do not prove the real SDK authenticates and transmits data properly. Every project needs integration/UI tests at appropriate boundaries.

## 11. Practice Exercise

A report-export application supports two families:

- `HtmlReportFactory` creates `TextRenderer` and `TableRenderer` using HTML.
- `MarkdownReportFactory` creates `TextRenderer` and `TableRenderer` using Markdown.

The `ReportClient` class takes a `ReportFactory` and builds the same sales report in any format.

Complete these steps:

1. Define the `ReportFactory` interface and the two required abstract products.
2. Write `@MethodSource` supplying variant names, `Supplier<ReportFactory>`, and some format expectations.
3. Write **one** `@ParameterizedTest` verifying both factories preserve the title, data row count, and total revenue in the report.
4. Write another `@ParameterizedTest` verifying that both text and table match the format of the selected factory.
5. Intentionally modify `MarkdownReportFactory` to return `HtmlTableRenderer`. Predict which test must FAIL and explain why.
6. When adding `PdfReportFactory`, identify which parts of the test suite need additions and which parts can be reused; note that PDF cannot be compared like plain text strings.

**Self-check:** if a new factory is added to the parameter source, does the entire client behavior suite run with that factory without editing the bodies of individual test methods? If yes, your test structure is on the right track.

---

**Key takeaway:** in Abstract Factory, concrete factories **differ in how they create an entire product family**, while the client depends on a **shared contract**. Parameterized testing with `@ParameterizedTest` and `@MethodSource` enables reusing the same behavioral scenarios across multiple factories while still verifying family-specific outcomes to catch mixed-family products.
