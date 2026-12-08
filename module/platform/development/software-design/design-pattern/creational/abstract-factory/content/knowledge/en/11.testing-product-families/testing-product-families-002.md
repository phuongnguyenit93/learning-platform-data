# Writing JUnit Unit Tests for Each ConcreteFactory and Its Return Contract

In the **Abstract Factory** design pattern, each `ConcreteFactory` is responsible for creating **a family of related products**. Testing each factory does not stop at verifying that a creation method was called: you must prove that the factory returns **valid products that belong to the right family and are usable through the interfaces the client depends on**.

This lesson belongs to the **Testing** section of module `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY`, with the goal of **learning about Abstract Factory in design patterns**. We will build a small Java example, write unit tests with **JUnit Jupiter (JUnit 5)** for each `ConcreteFactory`, reuse contract checks, and distinguish guarantees that genuinely need testing from implementation details that should not be tightly coupled.

After this lesson, you will be able to:

- Define the **return contract** of an `AbstractFactory` and each product-creation method.
- Write tests verifying that return values are non-`null`, of the right product type, and of the right variant.
- Catch bugs where a factory accidentally mixes products from different families.
- Organize a shared test suite so every `ConcreteFactory` is held to the same criteria.
- Decide when to test concrete classes, behavior, lifecycle, or exceptions.

## 1. Identify Exactly What Needs to Be Tested

For example, an application has two themes: `LIGHT` and `DARK`. Each theme requires a `Button` and a `Dialog`. A `UiFactory` acts as the Abstract Factory; `LightUiFactory` and `DarkUiFactory` are the two Concrete Factories.

~~~mermaid
classDiagram
    class UiFactory {
      <<interface>>
      +createButton() Button
      +createDialog() Dialog
    }
    class LightUiFactory
    class DarkUiFactory
    class Button {
      <<interface>>
      +theme() Theme
      +render() String
    }
    class Dialog {
      <<interface>>
      +theme() Theme
      +render() String
    }
    UiFactory <|.. LightUiFactory
    UiFactory <|.. DarkUiFactory
    UiFactory ..> Button : creates
    UiFactory ..> Dialog : creates
~~~

From the diagram, translate the design requirements into a **verifiable contract**:

| Contract | What to Verify | Typical Bug |
| --- | --- | --- |
| `createButton()` returns a valid `Button` | Result is non-`null` and usable via the `Button` interface | Factory returns `null` |
| `createDialog()` returns a valid `Dialog` | Result is non-`null` and usable via the `Dialog` interface | Factory has not finished implementing one product |
| Factory creates the **right family** | For `LightUiFactory`, both products have `theme() == LIGHT`; similarly `DARK` | `DarkUiFactory` returns `LightDialog` |
| Products are **consistent** | `button.theme() == dialog.theme()` | Two products are incompatible in theme |
| Products operate via the common API | Calling `render()` succeeds and returns valid output per the example convention | Object is created but unusable |

Here, `theme()` is **part of the example's public contract** so that product family can be observed. In a real system, product family can be checked through existing attributes, user-visible behavior, exposed configuration, or integration tests. There is no need to add a getter solely for testing if the API does not require it.

Note: interfaces already enforce method return types at compile time; unit tests verify **runtime results** and invariants that Java's type system does not guarantee, especially non-`null` and same-family constraints.

## 2. Java Code as the Subject Under Test

To keep the example self-contained, the code below uses a single file `src/main/java/example/abstractfactory/UiModel.java`. All types are *package-private* so they can reside in the same Java file; in a real project, interfaces and implementation classes can be split into separate files.

~~~java
package example.abstractfactory;

enum Theme {
    LIGHT, DARK
}

interface Button {
    Theme theme();
    String render();
}

interface Dialog {
    Theme theme();
    String render();
}

final class LightButton implements Button {
    @Override
    public Theme theme() {
        return Theme.LIGHT;
    }

    @Override
    public String render() {
        return "<button class=\"light\">OK</button>";
    }
}

final class LightDialog implements Dialog {
    @Override
    public Theme theme() {
        return Theme.LIGHT;
    }

    @Override
    public String render() {
        return "<dialog class=\"light\">Notice</dialog>";
    }
}

final class DarkButton implements Button {
    @Override
    public Theme theme() {
        return Theme.DARK;
    }

    @Override
    public String render() {
        return "<button class=\"dark\">OK</button>";
    }
}

final class DarkDialog implements Dialog {
    @Override
    public Theme theme() {
        return Theme.DARK;
    }

    @Override
    public String render() {
        return "<dialog class=\"dark\">Notice</dialog>";
    }
}

interface UiFactory {
    Button createButton();
    Dialog createDialog();
}

final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Dialog createDialog() {
        return new LightDialog();
    }
}

final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Dialog createDialog() {
        return new DarkDialog();
    }
}
~~~

Design point to remember: `UiFactory` only promises to provide `Button` and `Dialog`; **each concrete factory** decides the corresponding set of implementations. Therefore, tests need to verify both the common contract of `UiFactory` and that a specific factory is wired to the right product family.

In the example, `render()` returns a string to illustrate observable behavior without needing a UI library. Android, Swing, JavaFX, or server-side web applications will observe behavior differently.

## 3. Writing Direct Tests for `LightUiFactory`

JUnit Jupiter uses the `@Test` annotation to identify test methods and provides assertions such as `assertNotNull`, `assertEquals`, and `assertInstanceOf`. The following example is placed at `src/test/java/example/abstractfactory/LightUiFactoryTest.java`, in the same package as the production code:

~~~java
package example.abstractfactory;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class LightUiFactoryTest {

    @Test
    void createsNonNullProductsOfLightFamily() {
        UiFactory factory = new LightUiFactory();

        Button button = factory.createButton();
        Dialog dialog = factory.createDialog();

        assertNotNull(button, "Button must not be null");
        assertNotNull(dialog, "Dialog must not be null");

        assertAll("LIGHT family",
                () -> assertEquals(Theme.LIGHT, button.theme()),
                () -> assertEquals(Theme.LIGHT, dialog.theme()),
                () -> assertEquals(button.theme(), dialog.theme())
        );
    }

    @Test
    void returnsExpectedLightImplementations() {
        UiFactory factory = new LightUiFactory();

        assertInstanceOf(LightButton.class, factory.createButton());
        assertInstanceOf(LightDialog.class, factory.createDialog());
    }

    @Test
    void productsCanRenderThroughTheirInterfaces() {
        UiFactory factory = new LightUiFactory();

        Button button = factory.createButton();
        Dialog dialog = factory.createDialog();

        String buttonMarkup = assertDoesNotThrow(button::render);
        String dialogMarkup = assertDoesNotThrow(dialog::render);

        assertFalse(buttonMarkup.trim().isEmpty());
        assertFalse(dialogMarkup.trim().isEmpty());
    }
}
~~~

The three tests answer three different questions:

1. **Does the factory return a complete, same-family set of products?** Check for `null` before calling `theme()` so that when something fails, the message is clear rather than turning a missing product into a hard-to-read `NullPointerException`.
2. **Does this specific factory return the designated classes?** `assertInstanceOf` catches incorrect mappings of `LightButton` or `LightDialog`. Only keep this check when mapping to specific concrete classes is actually a guaranteed requirement.
3. **Are the products usable through their abstractions?** `assertDoesNotThrow` and checking for non-empty strings prove the basic call flow works. In real production code, verify more meaningful behavior if `render()` has a strict specification.

`assertAll` groups related assertions so multiple discrepancies are reported in a single run. However, `assertAll` does not replace checking for `null` before accessing methods on the result.

## 4. Writing Corresponding Tests for `DarkUiFactory`

File `src/test/java/example/abstractfactory/DarkUiFactoryTest.java`:

~~~java
package example.abstractfactory;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DarkUiFactoryTest {

    @Test
    void createsNonNullProductsOfDarkFamily() {
        UiFactory factory = new DarkUiFactory();

        Button button = factory.createButton();
        Dialog dialog = factory.createDialog();

        assertNotNull(button, "Button must not be null");
        assertNotNull(dialog, "Dialog must not be null");

        assertAll("DARK family",
                () -> assertEquals(Theme.DARK, button.theme()),
                () -> assertEquals(Theme.DARK, dialog.theme()),
                () -> assertEquals(button.theme(), dialog.theme())
        );
    }

    @Test
    void returnsExpectedDarkImplementations() {
        UiFactory factory = new DarkUiFactory();

        assertInstanceOf(DarkButton.class, factory.createButton());
        assertInstanceOf(DarkDialog.class, factory.createDialog());
    }

    @Test
    void productsCanRenderThroughTheirInterfaces() {
        UiFactory factory = new DarkUiFactory();

        Button button = factory.createButton();
        Dialog dialog = factory.createDialog();

        String buttonMarkup = assertDoesNotThrow(button::render);
        String dialogMarkup = assertDoesNotThrow(dialog::render);

        assertFalse(buttonMarkup.trim().isEmpty());
        assertFalse(dialogMarkup.trim().isEmpty());
    }
}
~~~

Even though this test closely resembles `LightUiFactory`'s test, instantiating `new DarkUiFactory()` directly is necessary: test results from the light factory cannot serve as proof for the dark factory. If `DarkUiFactory.createDialog()` accidentally returns `new LightDialog()`, this test catches it immediately.

As the number of variants grows, copying similar tests easily leads to overlooking a criterion in one of the factories. The next section organizes them into a **shared contract test suite**.

## 5. Reusing the Same Contract Test Suite for Every ConcreteFactory

JUnit Jupiter supports inheriting `@Test` methods from an abstract superclass. We create a standard test class with two customizable inputs: **the factory under test** and **the expected variant**.

File `src/test/java/example/abstractfactory/UiFactoryContractTest.java`:

~~~java
package example.abstractfactory;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

abstract class UiFactoryContractTest {

    protected abstract UiFactory createFactory();

    protected abstract Theme expectedTheme();

    @Test
    void createsCompleteAndConsistentFamily() {
        UiFactory factory = createFactory();
        assertNotNull(factory);

        Button button = factory.createButton();
        Dialog dialog = factory.createDialog();
        assertNotNull(button, "createButton() must not return null");
        assertNotNull(dialog, "createDialog() must not return null");

        assertAll("family contract",
                () -> assertEquals(expectedTheme(), button.theme()),
                () -> assertEquals(expectedTheme(), dialog.theme()),
                () -> assertEquals(button.theme(), dialog.theme())
        );
    }

    @Test
    void createdProductsSupportTheirPublicOperations() {
        UiFactory factory = createFactory();

        Button button = factory.createButton();
        Dialog dialog = factory.createDialog();
        assertNotNull(button);
        assertNotNull(dialog);

        String buttonMarkup = assertDoesNotThrow(button::render);
        String dialogMarkup = assertDoesNotThrow(dialog::render);

        assertNotNull(buttonMarkup);
        assertNotNull(dialogMarkup);
        assertFalse(buttonMarkup.trim().isEmpty());
        assertFalse(dialogMarkup.trim().isEmpty());
    }
}
~~~

Inherit the standard test suite for each concrete factory, declaring only its specific traits.

File `LightUiFactoryTest.java` under the **reused contract** approach:

~~~java
package example.abstractfactory;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

class LightUiFactoryTest extends UiFactoryContractTest {

    @Override
    protected UiFactory createFactory() {
        return new LightUiFactory();
    }

    @Override
    protected Theme expectedTheme() {
        return Theme.LIGHT;
    }

    @Test
    void mapsToTheExpectedImplementations() {
        UiFactory factory = createFactory();
        assertInstanceOf(LightButton.class, factory.createButton());
        assertInstanceOf(LightDialog.class, factory.createDialog());
    }
}
~~~

File `DarkUiFactoryTest.java` under the **reused contract** approach:

~~~java
package example.abstractfactory;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

class DarkUiFactoryTest extends UiFactoryContractTest {

    @Override
    protected UiFactory createFactory() {
        return new DarkUiFactory();
    }

    @Override
    protected Theme expectedTheme() {
        return Theme.DARK;
    }

    @Test
    void mapsToTheExpectedImplementations() {
        UiFactory factory = createFactory();
        assertInstanceOf(DarkButton.class, factory.createButton());
        assertInstanceOf(DarkDialog.class, factory.createDialog());
    }
}
~~~

**Choose one of the two organizational styles:** use the direct test classes in sections 3–4 **or replace them with** the two inheriting test classes in this section. Do not place two duplicate versions named `LightUiFactoryTest` or `DarkUiFactoryTest` in the same package.

With the inheritance approach, JUnit executes **two inherited contract tests and one dedicated mapping test** per concrete class, totaling six tests across the two subclasses; `UiFactoryContractTest` is abstract so it is not executed on its own. If `HighContrastUiFactory` is added later, you only need to create a subclass test with the matching `expectedTheme()` and appropriate mapping check. Writing a test class for each factory is part of the responsibility when adding a new variant.

### Why Separate the Common Contract from Specific Mapping?

The two test levels answer two different kinds of questions:

- **Common contract (stable):** every `UiFactory` must return valid, same-variant `Button` and `Dialog` instances; clients use them via interfaces.
- **Concrete mapping (requirement-dependent):** `LightUiFactory` currently creates `LightButton` and `LightDialog`. If the architecture allows swapping in an adapter or decorator while preserving behavior and variant, tests asserting concrete classes may be overly strict.

Thus, `assertInstanceOf` is not always necessary. If the commitment is strictly through interfaces and behavior, checking the contract and observable output may be more appropriate.

## 6. Reading Test Failures to Find Contract Violations

Suppose a developer accidentally modifies the dark factory:

~~~java
final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Dialog createDialog() {
        return new LightDialog(); // Wrong product family
    }
}
~~~

The code still **compiles successfully** because `LightDialog` implements `Dialog`. However, `DarkUiFactoryTest`'s contract test will detect that `dialog.theme()` is `LIGHT` instead of `DARK`; the dedicated mapping test will also detect that the wrong class was returned.

| Fault Mutation Introduced into Factory | Check Expected to Catch It |
| --- | --- |
| `createButton()` returns `null` | `assertNotNull(button)` |
| `DarkUiFactory.createDialog()` returns `LightDialog` | `assertEquals(DARK, dialog.theme())` and possibly `assertInstanceOf(DarkDialog.class, ...)` |
| Two products belong to two different families | `assertEquals(button.theme(), dialog.theme())` |
| Product `render()` throws an exception | `assertDoesNotThrow` |
| `render()` returns an empty string | `assertFalse(markup.trim().isEmpty())` |
| `render()` returns `null` | `assertNotNull(markup)` before calling `trim()` |

Watch out for a subtle test-writing mistake: if you only assert `button.theme() == dialog.theme()`, a factory could return **both wrong products from the same wrong family** and the test would still pass. Therefore, you must verify **both each product's expected variant** and the consistency relationship between them.

## 7. Additional Contracts to Consider in Real Designs

### 7.1. Lifecycle: Fresh Instance or Shared?

The Abstract Factory pattern itself **does not dictate** that every call to a creation method must return a new instance. If the application API **promises** fresh creation, you can add:

~~~java
@Test
void createsDifferentButtonsOnSeparateCalls() {
    UiFactory factory = new LightUiFactory();

    Button first = factory.createButton();
    Button second = factory.createButton();

    assertNotSame(first, second);
}
~~~

This test passes for the illustrative implementation above because each call uses `new LightButton()`. However, if requirements allow caching or sharing immutable instances, `assertNotSame` locks in a decision that is not part of the contract and can break tests during valid refactorings. Similarly, **do not automatically assert `assertSame`** if the design does not guarantee a singleton.

### 7.2. Invalid Parameters and Exception Handling

Some factories have signatures like `createDialog(Locale locale)` or `createButton(ButtonConfig config)`. If the contract explicitly specifies what happens with `null`, add a test for that case:

~~~java
// Hypothetical example for a different interface accepting a configuration parameter.
@Test
void rejectsNullConfig() {
    ConfigurableUiFactory factory = new ConfigurableLightUiFactory();

    assertThrows(
            IllegalArgumentException.class,
            () -> factory.createButton(null)
    );
}
~~~

`ConfigurableUiFactory` and `ConfigurableLightUiFactory` are purely **hypothetical names to illustrate another contract** and are not part of `UiModel.java`. The test above is only appropriate **if requirements specify** that the factory throws `IllegalArgumentException` on a `null` configuration. Do not invent exception rules and turn them into requirements through tests.

### 7.3. Objects Depending on External Resources

A factory producing connections, network clients, database adapters, or file wrappers may need external dependencies. When writing **unit tests for the factory itself**, inject fake dependencies or stubs at a controllable boundary to verify proper assembly; avoid forcing a unit test to open real connections. If the goal is to verify that the factory works with a real driver or service, that is an **integration test**, requiring its own environment and resource lifecycle.

### 7.4. Ensuring Compatibility Beyond a Single Attribute

`theme()` is just one simple invariant. In real systems, a product family may need to align on protocol version, data encoding, access standards, transactions, or security contexts. Describe invariants at the level of **observable behavior** and test pairs of products together when they interact, rather than just comparing class names.

For example: a factory for a data store creates an `Encoder` and a `Decoder` of the same format. A good test must prove that data produced by the encoder can be read back by the same-family decoder; checking that both carry a `"JSON"` label is not enough to prove interoperability.

## 8. Running JUnit and Organizing Files

The illustrative snippets above assume **JUnit Jupiter 5.8 or newer** (because `assertInstanceOf` is used), running on a Java version compatible with the chosen JUnit release. At minimum, you need the JUnit Platform runtime and build-tool configuration to discover Jupiter tests. With Gradle Groovy DSL, the configuration typically looks like:

~~~groovy
dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

Version `5.11.4` is a **fixed example to illustrate JUnit 5 configuration**, not a claim of the latest release; in a real project, use the appropriate managed version or BOM. After placing the files in the right packages and configuring dependencies, you can run them with Gradle:

~~~bash
./gradlew test --tests "example.abstractfactory.LightUiFactoryTest"
./gradlew test --tests "example.abstractfactory.DarkUiFactoryTest"
./gradlew test
~~~

On Windows, use `gradlew.bat` instead of `./gradlew`. These commands are practical instructions, **not output executed within this lesson**.

Reference source structure for the **shared contract test approach**:

~~~text
src/
  main/java/example/abstractfactory/
    UiModel.java
  test/java/example/abstractfactory/
    UiFactoryContractTest.java
    LightUiFactoryTest.java
    DarkUiFactoryTest.java
~~~

When reviewing results, check that every `ConcreteFactory` class actually appears in the test report. The total number of tests run does not guarantee per-factory coverage if a variant is omitted or if tests accidentally instantiate the same factory across multiple test classes.

## 9. Practice Exercises

**Exercise 1 — Finding a contract flaw.** A `WindowsWidgetFactory` must create `WindowsButton` and `WindowsMenu`, yet the test only writes:

~~~java
assertNotNull(factory.createButton());
assertNotNull(factory.createMenu());
~~~

What do these two assertions miss? Add checks for the Windows family on both products and an assertion verifying that both products belong to Windows.

**Exercise 2 — Adding a ConcreteFactory.** Add `HighContrastUiFactory` with `HighContrastButton` and `HighContrastDialog` to the example. Write `HighContrastUiFactoryTest` extending `UiFactoryContractTest`, implement `createFactory()` and `expectedTheme()`, and add a dedicated test if mapping to concrete classes is required.

**Exercise 3 — Spotting an overly tight test.** A team replaces `LightButton` with `InstrumentedLightButton`, which still implements `Button`, preserves `Theme.LIGHT`, and behaves correctly. Which test could fail even though the public contract did not change? When should concrete class mapping tests be removed or adjusted?

**Exercise 4 — Mixing-family bug.** Intentionally modify `DarkUiFactory.createDialog()` to return `LightDialog`, and predict exactly which assertions will fail before running the tests. Then restore the code to its correct structure.

## 10. Checklist for Reviewing a ConcreteFactory Unit Test

- [ ] Every `ConcreteFactory` has a test class or test case invoked directly with that factory.
- [ ] Every product-creation method in `AbstractFactory` is exercised.
- [ ] Results are checked for non-`null` before accessing methods.
- [ ] Product type or behavior is verified against the **public contract**.
- [ ] **Expected variant** for each product and consistency within the family are verified.
- [ ] Tests do not hard-lock implementation classes, lifecycle, or initialization order unless promised by the API.
- [ ] If parameters, errors, or resources exist, their corresponding contracts are defined before writing assertions.
- [ ] Tests can expose bugs where a `ConcreteFactory` mistakenly creates a product from another family.
- [ ] Factory unit tests are distinguished from integration tests of dependent components.

**Conclusion:** The most valuable unit test for Abstract Factory verifies that **each ConcreteFactory fully upholds the same contract and always creates a valid, consistent product family**. Dedicated tests protect each variant's mapping; shared contract tests keep verification standards uniform as new factories are added to the system.
