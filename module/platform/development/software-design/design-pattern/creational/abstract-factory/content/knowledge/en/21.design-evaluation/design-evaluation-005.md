# Evaluating Java Code Quality, Testing, and Error Handling in Practice Exercises

## 1. Objective of the Evaluation Step

In an **Abstract Factory** practice exercise, having a program that runs is not enough to conclude the design is good. A solution can create the right buttons and checkboxes while still letting client (`client`) code inspect variant names, call `new` on concrete classes, or ignore configuration errors. When requirements change, those limitations show up.

This lesson in the **Design Evaluation** chapter guides you through reviewing a Java solution from three interconnected angles:

1. **Java design and code quality:** are the Abstract Factory roles clear, do dependencies point in the right direction, and is the product family kept consistent?
2. **Test quality:** do tests prove common client behavior across multiple factories, catch family-mixing bugs, and cover failure cases?
3. **Error-handling contract:** are invalid arguments, invalid business states, missing products, or infrastructure failures detected and reported at the right time?

The ultimate goal is knowing how to **point to concrete evidence in code** to conclude whether a design is trustworthy or needs improvement, rather than merely checking for classes named `AbstractFactory` and `ConcreteFactory`.

### Sample Problem

An application has two UI families:

- **Light:** `LightButton` and `LightCheckbox`.
- **Dark:** `DarkButton` and `DarkCheckbox`.

The `CheckoutScreen` class uses a confirmation button and a terms-agreement checkbox. Business rule: confirmation is allowed only when the user has agreed. Each run uses **one product family**; adding a new UI family must not require editing the business rule inside `CheckoutScreen`.

To evaluate, rely on observable requirements:

| Requirement | Evidence to Look For |
| --- | --- |
| Client does not know concrete product classes | `CheckoutScreen` uses only `Button`, `Checkbox`, and `UiFactory` |
| All products belong to the same variant | `LightFactory` creates both Light products; `DarkFactory` creates both Dark products |
| Invalid configuration is rejected | `theme=drak` triggers a clear error, does not silently fall back to Light |
| Agreement rule is UI-independent | The same test runs against both factories |
| Errors are not hidden | No `null` returned for required products, no swallowed exceptions |
| Adding variants minimally affects client | Add new factory and products without modifying `CheckoutScreen` |

## 2. Reading Code by Abstract Factory Roles

Before scoring quality, identify the components and dependency directions.

```mermaid
flowchart TD
    START["Application entry point"] --> PICK["Select LightFactory or DarkFactory"]
    PICK --> CLIENT["CheckoutScreen"]
    CLIENT --> AF["UiFactory (interface)"]
    AF --> BUTTON["Button (interface)"]
    AF --> CHECKBOX["Checkbox (interface)"]
    LIGHT["LightFactory"] -. implements .-> AF
    DARK["DarkFactory"] -. implements .-> AF
    LIGHT --> LP["LightButton + LightCheckbox"]
    DARK --> DP["DarkButton + DarkCheckbox"]
```

Reading outward from the client:

- `CheckoutScreen` can receive a `UiFactory` through its constructor, then request creation of `Button` and `Checkbox`.
- `UiFactory` describes **the product types to create**, without reading environment variables or deciding the theme.
- Each concrete factory knows how to create **one complete product family**.
- The application startup point (*composition root*) converts configuration into a concrete factory and hands it to the client.

A red flag that needs fixing:

```java
// Counter-example: client knows and picks each concrete product itself.
if ("dark".equals(theme)) {
    button = new DarkButton();
    checkbox = new DarkCheckbox();
} else {
    button = new LightButton();
    checkbox = new LightCheckbox();
}
```

This snippet is not wrong merely because it has `if` or `new`. It becomes concerning **when the same family-selection decision appears across multiple clients**, because adding a variant spreads changes across many classes. A centralized `switch` at the startup point to select the factory is completely reasonable.

## 3. Criteria for Evaluating Java Code Quality

### 3.1. Role Separation and Dependency on Abstractions

Verify that:

- Concrete factories **implement** the right factory interface.
- Concrete products **implement** the right product interface.
- The client calls only methods declared in the interfaces, without downcasting to `LightButton` or `DarkCheckbox`.
- Constructor injection makes dependencies explicit, instead of having the client read global configuration itself.
- Each factory creates **the right set of products** needed; it does not create products from another provider/variant.

For example, if `DarkFactory.createCheckbox()` returns `LightCheckbox`, the program may still compile and run, yet the **same-family invariant** is broken. This is a design defect that must be caught, even when both checkboxes implement the same interface.

### 3.2. Placing Responsibilities in the Right Place

| Component | Should Do | Should Avoid |
| --- | --- | --- |
| `Theme.parse` | Normalize and validate `light`/`dark` choices | Creating widgets or deciding checkout business rules |
| `selectFactory` | Map a valid theme to a concrete factory | Duplicating decisions across multiple clients |
| `LightFactory` / `DarkFactory` | Create products belonging to the same family | Reading CLI args or choosing another family |
| `CheckoutScreen` | Use products and enforce the agreement rule | Knowing concrete class names, calling SDKs, or reading env vars |
| `Button` / `Checkbox` | Expose shared behavior needed by the client | Leaking too many variant-specific details |

Also ask: is a single method doing **config validation, object creation, and business processing** at once? If so, consider splitting responsibilities.

### 3.3. Evaluating Data Types, Readability, and Immutability

With Java 17, a solution can take advantage of:

- `enum Theme` to avoid passing free-form strings throughout the system.
- `switch expression` when selecting a factory so the compiler reminds you to add branches if the enum gains variants and no `default` masks missing cases.
- `private final` for injected dependencies to prevent unintended reassignment after construction.
- `Objects.requireNonNull` to catch missing required factories/products right at the constructor boundary.
- Consistent method names such as `createButton()` and `createCheckbox()`, not mixed with business operations.
- Avoiding abstract interfaces created solely to wrap a value if they do not aid substitutability or testing.

Do not equate more classes with better design. A trustworthy solution needs **enough abstraction to protect the axis of change**, while avoiding intermediary layers without clear responsibility.

## 4. Java 17 Benchmark Example for Evaluation

Save the code in `FactoryReviewDemo.java`. This is a self-contained example for observing **design and behavior**; products simulate UI with strings and perform no real payment.

```java
import java.util.Locale;
import java.util.Objects;

public final class FactoryReviewDemo {
    private FactoryReviewDemo() {}

    // Two abstract products.
    interface Button {
        String render();
        String click();
    }

    interface Checkbox {
        String render();
        void setChecked(boolean checked);
        boolean isChecked();
    }

    // Abstract factory.
    interface UiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Light family.
    static final class LightButton implements Button {
        @Override
        public String render() {
            return "[Light/Button]";
        }

        @Override
        public String click() {
            return "CONFIRM_REQUESTED";
        }
    }

    static final class LightCheckbox implements Checkbox {
        private boolean checked;

        @Override
        public String render() {
            return "[Light/Checkbox]";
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

    // Dark family.
    static final class DarkButton implements Button {
        @Override
        public String render() {
            return "[Dark/Button]";
        }

        @Override
        public String click() {
            return "CONFIRM_REQUESTED";
        }
    }

    static final class DarkCheckbox implements Checkbox {
        private boolean checked;

        @Override
        public String render() {
            return "[Dark/Checkbox]";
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

    // Client does not reference LightButton or DarkCheckbox.
    static final class CheckoutScreen {
        private final Button button;
        private final Checkbox terms;

        CheckoutScreen(UiFactory factory) {
            Objects.requireNonNull(factory, "factory");
            this.button = Objects.requireNonNull(
                factory.createButton(), "button"
            );
            this.terms = Objects.requireNonNull(
                factory.createCheckbox(), "checkbox"
            );
        }

        String render() {
            return button.render() + " | " + terms.render();
        }

        void acceptTerms(boolean accepted) {
            terms.setChecked(accepted);
        }

        String confirm() {
            if (!terms.isChecked()) {
                throw new IllegalStateException(
                    "Phải đồng ý điều khoản trước khi xác nhận"
                );
            }
            return button.click();
        }
    }

    enum Theme {
        LIGHT, DARK;

        static Theme parse(String raw) {
            if (raw == null || raw.isBlank()) {
                throw new IllegalArgumentException(
                    "theme phải là light hoặc dark"
                );
            }
            return switch (raw.strip().toLowerCase(Locale.ROOT)) {
                case "light" -> LIGHT;
                case "dark" -> DARK;
                default -> throw new IllegalArgumentException(
                    "Theme không hỗ trợ: " + raw
                );
            };
        }
    }

    // Composition root selects the factory once.
    static UiFactory selectFactory(Theme theme) {
        return switch (Objects.requireNonNull(theme, "theme")) {
            case LIGHT -> new LightFactory();
            case DARK -> new DarkFactory();
        };
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException(
                "Cú pháp: java FactoryReviewDemo [light|dark]"
            );
        }

        // Default applies only when the caller provides no argument.
        Theme theme = args.length == 0
            ? Theme.LIGHT : Theme.parse(args[0]);

        CheckoutScreen screen = new CheckoutScreen(
            selectFactory(theme)
        );

        System.out.println(screen.render());
        screen.acceptTerms(true);
        System.out.println(screen.confirm());
    }
}
```

Run with JDK 17 or later:

```bash
javac -encoding UTF-8 FactoryReviewDemo.java
java FactoryReviewDemo dark
```

Expected output:

```text
[Dark/Button] | [Dark/Checkbox]
CONFIRM_REQUESTED
```

If invoked with `java FactoryReviewDemo drak`, the program throws `IllegalArgumentException` with a message naming the unsupported variant, rather than silently defaulting to Light. The sample program intentionally lets the exception propagate to `main` so errors are easy to see on the command line; real services or applications should handle them at an appropriate input boundary, such as converting them into a CLI message or an API error code.

### Observing the Sample Code as a Reviewer

**Good points:** client depends only on three interfaces; two factories create the right two families; control data has `Theme`; invalid config values are rejected; critical dependencies cannot be `null` once the client finishes constructing.

**Intentional limitations:** `render()` returns strings for teaching purposes and does not reflect real UI; `confirm()` only returns a simulated event without payment integration; accessibility, thread safety, and resource lifecycles are not tested because the example has no corresponding requirements. Do not infer that a solution is production-ready merely from the code running successfully.

## 5. Evaluating Tests: Proving Behavior and Invariants

A practice submission should have **runnable evidence** or at least clearly designed tests, rather than claiming "tested." With Abstract Factory, separate two goals:

- **Common client behavior:** confirmation is blocked when not agreed, succeeds after agreeing, and is blocked again if unchecked. These requirements **do not change** between Light and Dark.
- **Product-family consistency:** both button and checkbox belong to Light or both belong to Dark. These expectations **vary by factory**.

### 5.1. One Parameterized Test Applied to Every Factory

The JUnit Jupiter 5 example below assumes `FactoryReviewDemo.java` and `FactoryReviewDemoTest.java` reside in the same package. The project requires the `junit-jupiter` test dependency and a compatible JUnit runner.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.function.Supplier;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class FactoryReviewDemoTest {

    static Stream<Arguments> factories() {
        return Stream.of(
            Arguments.of(
                "light",
                (Supplier<FactoryReviewDemo.UiFactory>)
                    FactoryReviewDemo.LightFactory::new,
                "[Light/Button] | [Light/Checkbox]"
            ),
            Arguments.of(
                "dark",
                (Supplier<FactoryReviewDemo.UiFactory>)
                    FactoryReviewDemo.DarkFactory::new,
                "[Dark/Button] | [Dark/Checkbox]"
            )
        );
    }

    @ParameterizedTest(name = "{0}: quy tắc đồng ý")
    @MethodSource("factories")
    void clientBehaviorDoesNotDependOnFamily(
            String family,
            Supplier<FactoryReviewDemo.UiFactory> createFactory,
            String expectedRender) {

        FactoryReviewDemo.CheckoutScreen screen =
            new FactoryReviewDemo.CheckoutScreen(
                createFactory.get()
            );

        assertThrows(IllegalStateException.class, screen::confirm);

        screen.acceptTerms(true);
        assertEquals("CONFIRM_REQUESTED", screen.confirm());

        screen.acceptTerms(false);
        assertThrows(IllegalStateException.class, screen::confirm);
    }

    @ParameterizedTest(name = "{0}: sản phẩm cùng họ")
    @MethodSource("factories")
    void factoryProducesConsistentProducts(
            String family,
            Supplier<FactoryReviewDemo.UiFactory> createFactory,
            String expectedRender) {

        FactoryReviewDemo.CheckoutScreen screen =
            new FactoryReviewDemo.CheckoutScreen(
                createFactory.get()
            );

        assertEquals(expectedRender, screen.render());
    }
}
```

With two factory sources and two test methods, JUnit runs **four test invocations**. `Supplier<UiFactory>` creates a fresh factory per run, avoiding shared state across tests. The first test verifies business rules; the second verifies observable characteristics of the product family.

If `DarkFactory.createCheckbox()` is mistakenly changed to `new LightCheckbox()`, the **common behavior** test may still pass, whereas the **right family** test will fail. This explains why both kinds are needed.

In real applications, render strings are only an illustrative device. Check appropriate observable contracts (UI, DOM structure, output format, API behavior) rather than only comparing `getClass().getName()` of concrete products.

### 5.2. Testing Invalid Input and Invalid State

Error branches need a separate group of tests. Illustrative additions to `FactoryReviewDemoTest` above:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest
@NullAndEmptySource
@ValueSource(strings = {"drak", "blue", "   "})
void rejectsInvalidTheme(String raw) {
    assertThrows(
        IllegalArgumentException.class,
        () -> FactoryReviewDemo.Theme.parse(raw)
    );
}

@Test
void rejectsNullFactory() {
    assertThrows(
        NullPointerException.class,
        () -> new FactoryReviewDemo.CheckoutScreen(null)
    );
}

@Test
void parsesThemeCaseInsensitively() {
    assertEquals(
        FactoryReviewDemo.Theme.DARK,
        FactoryReviewDemo.Theme.parse(" DARK ")
    );
}
```

This is an **illustrative snippet added to the same test class**: imports must go at the top of the Java file alongside existing imports, and the methods must live **inside** `FactoryReviewDemoTest`. Do not paste the whole block including `import` at the end of the class, because Java requires imports at file scope.

If `@NullAndEmptySource` is unavailable or more granular error classification is desired, separate standalone tests can also be used. The key is that **each error contract is tested**; do not test only the happy path.

### 5.3. Minimal Trustworthy Test Suite

| Group | Case | Rationale |
| --- | --- | --- |
| Creation | `LightFactory` creates non-null Button and Checkbox | Catches missing products in factory |
| Creation | `DarkFactory` creates both products of the same family | Catches family-mixing factory |
| Behavior | Not agreed → `confirm()` throws | Protects business invariant |
| Behavior | Agreed → returns `CONFIRM_REQUESTED` | Verifies happy flow |
| Behavior | Unchecked again → confirmation blocked | Verifies state updates |
| Configuration | Valid `light`/`dark`, case-insensitive | Verifies parsing |
| Configuration | Empty string, `null`, wrong name | No silent fallback |
| Dependency | `null` factory or returning null product | Catches defects early |
| Extension | Add new factory to parameter source | Re-runs existing behavior tests on new variant |

A submission with many tests that all just call `createButton()` should not be considered well-covered. Choose tests based on **contracts and real risks**, not assertion counts.

## 6. Evaluating the Error-Handling Contract

Error-handling quality shows in how the program reacts **when it cannot fulfill an interface's promise**. Different errors must be distinguished.

| Error | Example | Evaluated Suitable Behavior |
| --- | --- | --- |
| **Invalid argument** | `Theme.parse("drak")` | `IllegalArgumentException` or structured exception; names the invalid value |
| **Missing required dependency** | `new CheckoutScreen(null)` | Fail-fast via `Objects.requireNonNull`; identifies the dependency |
| **Invalid business state** | Confirming without agreement | `IllegalStateException`, or a business result type with an explicit rejection status |
| **Factory does not support an optional product** | Text-export factory does not provide charts | Expose capabilities/split interfaces or throw `UnsupportedProductException` consistently |
| **Operational error** | Cannot connect to external service | Preserve cause and safe details, handle retry/cleanup at the proper layer |

Two principles deserve attention in Abstract Factory:

**First, required product creation methods must honor their contract.** If `UiFactory` promises to create Button and Checkbox for every family, `createCheckbox()` should not return `null` or throw `UnsupportedOperationException` in one concrete factory. That prevents clients from trusting the interface. If a product type is genuinely optional, consider capability-split interfaces or an explicitly documented support contract.

**Second, a configuration error is not equivalent to a default value.** For instance, an absent `theme` may use Light if the specification permits; `theme="drak"` is a provided but invalid value and must be reported clearly. Silently switching to Light hides configuration errors and makes testing harder.

### Fail-Fast and Handling at the Right Boundary

`Objects.requireNonNull` surfaces dependency errors immediately when creating the client. `Theme.parse` surfaces config errors before choosing a concrete factory. The agreement rule is checked right before `confirm()`. This keeps errors closer to their origin and reduces side effects.

However, **fail-fast does not mean crashing the whole application with a stack trace in every context**. A CLI can print a message and exit non-zero; a REST API can return a 4xx error message; a UI can display a prompt. Business layers should preserve structured error information, while the input boundary decides presentation.

### Counter-Example: Swallowing Errors and Continuing

```java
// Counter-example: suppresses invalid configuration signals.
UiFactory choose(String rawTheme) {
    try {
        return selectFactory(Theme.parse(rawTheme));
    } catch (IllegalArgumentException ex) {
        return new LightFactory(); // Masks invalid input.
    }
}
```

The snippet above is illustrative with `selectFactory` and `Theme` in the same scope. If the product requires honoring declared configuration, this fallback is a bug. Only fall back when the specification **explicitly states permitted cases**, with proper logging/observability and tests.

## 7. Step-by-Step Solution Review Process

An effective review process moves from requirements to code to test evidence:

1. **Record families and product types.** For example: two types Button/Checkbox; two families Light/Dark. Ask: does each factory supply a complete set?
2. **Trace dependency paths.** Start at `CheckoutScreen`; check whether any `new Light...`, `new Dark...`, `instanceof`, or `switch(theme)` resides inside the client. Identify where factory selection actually belongs.
3. **Inspect public contracts.** Do creation methods return the right abstract product types? Do invalid inputs and states have clear rules? Are there out-of-contract `null` returns or casts?
4. **Test a hypothetical change.** Try adding a `HighContrast` family. Does the client have to change? Where and how many edits are required? This tests maintainability.
5. **Map tests to requirements.** Look for evidence of common behavior, family consistency, error cases, and dependency boundaries.
6. **Evaluate test outcomes.** Compare actual output against criteria; if tests have not been run, note explicitly that this is still a static review.
7. **Classify findings by impact.** Wrong family, broken contracts, and returning `null` for required products are high-priority fixes; naming or formatting issues that do not alter behavior can wait.

A review table can record:

| Finding | Evidence | Impact | Recommendation |
| --- | --- | --- | --- |
| `CheckoutScreen` calls `new DarkButton()` | Client branches on theme | Adding variants requires editing client | Move selection to composition root, inject `UiFactory` |
| `DarkFactory` returns `LightCheckbox` | Dark render output shows Light checkbox | Violates family consistency | Fix concrete factory, add contract tests |
| `parse("drak")` falls back to Light | Wrong config produces no error | Hides operational errors | Reject invalid values |
| Tests run only Light | No Dark case source | Dark behavior unproven | Parameterize tests over factory list |
| Missing uncheck test | Only tests agreed state | Might miss state-management bugs | Add state-transition test case |

## 8. Practice Exercise Evaluation Rubric (Reference)

The following **illustrative 100-point** scale helps learners or reviewers give comparable feedback. It is not a mandatory Abstract Factory standard and can be adjusted to exercise requirements.

| Criterion | Max Points | Strong Performance |
| --- | ---: | --- |
| **Abstract Factory design and family consistency** | 30 | Clear roles, client depends on abstractions, each factory creates the right family |
| **Java implementation quality** | 20 | Proper types, clear dependencies, focused logic, minimal duplication |
| **Testing** | 25 | Common behavior tests across all factories, right-family tests, error-branch tests |
| **Error-handling contract** | 15 | Proper parsing and null checks, no silent fallback, appropriate exception types |
| **Readability and extensibility** | 10 | Clear names, runnable guide/README, adding new families barely touches client |
| **Total** | **100** | Backed by evidence from code, tests, and run outputs |

### Score Interpretation Guide

- **85–100:** clear evidence of consistency, variant tests, and error tests; design is easy to extend.
- **70–84:** most requirements met; minor gaps in tests, error contracts, or structure.
- **50–69:** some flows run, but substantial concrete dependencies remain or tests omit key invariants.
- **Under 50:** several core requirements are unaddressed or behavior is unreliable.

**Must-fix conditions before acceptance:** even with a high total score, a solution with a family-mixing factory, widespread client dependence on concrete products, `null` returned for required products, or silently ignored invalid configuration **has not met design and behavioral safety goals**. Easy points for code formatting must not mask critical functional defects.

### A Concrete Grading Example

Suppose a submission has the right factory structure and two families, yet `CheckoutScreen` still contains an `if (theme)` to choose the checkbox; tests cover only the Light happy path; invalid configuration produces a reasonable error message.

Feedback could read: "The interfaces and factories are in place, but the client still knows how to choose a concrete product, making variants harder to add and risking family mixing. Pass the factory into the constructor, remove the checkbox selection branch, add shared tests for Light/Dark, and add a check for wrong-family checkboxes." This feedback **states exact next actions**; assigning a numeric score is secondary.

## 9. Evaluating Extensibility Using Change Scenarios

Try posing a new requirement: add `HighContrastButton`, `HighContrastCheckbox`, and `HighContrastFactory`.

Expectations for a good design:

- Add new concrete products and a new concrete factory.
- Add `HIGH_CONTRAST` to the enum/factory selection mechanism at startup.
- Add the new factory to `@MethodSource` to re-run common behavior tests.
- Do not edit `confirm()`, `acceptTerms()`, or how the client calls `render()`.

Expectations do **not** mean every change only adds classes. If adding a **new product type** such as `Slider`, the abstract factory must declare a Slider creation contract and existing concrete factories must implement it. This is a key trade-off: Abstract Factory generally makes adding **product families** easy, whereas adding **product types** can affect many factories.

Evaluate designs along the **most likely axis of change**, rather than applying the pattern merely because a problem currently has two configuration values. If only colors change via data without changing product types, a `ThemeConfig` may fit better.

## 10. Self-Evaluation Exercise

A reporting application has `PdfReportFactory` and `HtmlReportFactory`. Both must create `TextRenderer`, `TableRenderer`, and `ChartRenderer`. The `SalesReport` client takes a `format` parameter, creates text/table using the factory, yet uses `new HtmlChartRenderer()` in all cases.

The submission has 5 tests: two tests create factories, two tests export HTML data, and one test checks `format="pdf"`. When a user inputs `format="pdff"`, the program automatically selects HTML.

Do the following:

1. **Identify at least three review findings** from code, testing, and error handling; note their impact and fixes.
2. **Redraw the dependency relationships** so `SalesReport` does not need to know `HtmlChartRenderer` or `PdfChartRenderer`.
3. **Propose a parameterized test suite** running across both PDF and HTML, plus a test proving renderers from different families are not mixed.
4. **Design error behavior** when `format` is invalid or a factory lacks the required `ChartRenderer`.
5. **Apply the 100-point rubric** above, justifying with concrete evidence rather than subjective impressions.
6. **Simulate adding `MarkdownReportFactory`**. Identify which parts must change and which must stay intact; note that Markdown may need a chart representation different from PDF/HTML.

### Analysis Guide

- Using `new HtmlChartRenderer()` directly inside the client is a sign of **abstraction violation and family-mixing risk** when PDF is chosen.
- Tests that only inspect constructors are insufficient to prove compatibility across the whole product set.
- `format="pdff"` must be reported as invalid configuration rather than silently switching formats.
- A good test suite separates **common `SalesReport` behavior**, **format-specific outputs**, and **error branches**.
- When adding Markdown, add a concrete factory and re-verify the **chart contract**, without assuming every format supports the exact same representation.

---

**Key takeaway:** evaluating an Abstract Factory practice exercise requires looking simultaneously at **correct structure**, **tested behavior**, and **clear error contracts**. A good solution lets the client use products through abstractions, protects family consistency, and surfaces invalid configuration or state clearly at the right boundary.
