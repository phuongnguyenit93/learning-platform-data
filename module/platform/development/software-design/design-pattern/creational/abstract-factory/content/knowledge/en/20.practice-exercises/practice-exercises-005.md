# Intentionally Introducing a Family-Mixing Bug, Then Adding Detection and Tests

In **Abstract Factory**, a concrete factory is responsible for creating products belonging to **the same family**. For example, `WindowsWidgetFactory` creates `WindowsButton` and `WindowsCheckbox`; `MacWidgetFactory` creates `MacButton` and `MacCheckbox`. The client works through the `Button`, `Checkbox`, and `WidgetFactory` interfaces, so it does not need to know concrete classes.

However, Java only checks that `createButton()` returns a `Button` and `createCheckbox()` returns a `Checkbox`. If a developer accidentally lets the Windows factory return a macOS checkbox, the program **can still compile**. A family-mixing bug may surface only when rendering the UI, wiring resources, or executing a business flow.

This lesson belongs to the **Practice Exercises** chapter of the module **Learning about the Abstract Factory design pattern**. You will **intentionally create a family-mixing bug**, observe why shared interfaces do not catch it on their own, then add **a validation check at the product-set creation boundary**, and write **automated tests** proving the bug is caught. The lesson is aimed at learners who know Java interface and class basics and can read Java 17 code.

## 1. Objectives and Deliverables

After completing this exercise, you should be able to:

1. Explain the difference between **interface type conformance** and **compatibility within the same product family**.
2. Create a `BrokenWidgetFactory` returning `WindowsButton` together with `MacCheckbox` while still conforming to the `WidgetFactory` signature.
3. Design a checkpoint before the Client begins using the product set; reject mismatched pairs with a clear error message.
4. Write tests proving **both valid factories are accepted** and **the family-mixing factory is rejected**.
5. Distinguish a constraint **enforced at runtime** from a constraint **guaranteed directly by API design**.

Deliverables are Java 17 code simulating factories and widgets, a JUnit 5 test suite, a test result table, and a short explanation of the chosen detection mechanism.

### Completion Criteria

| Case | Expected Result |
| --- | --- |
| `WindowsWidgetFactory` creates Windows button + checkbox | Accepted |
| `MacWidgetFactory` creates macOS button + checkbox | Accepted |
| `BrokenWidgetFactory` creates Windows button + macOS checkbox | Rejected before the screen is used |
| Factory returns a `null` product | Rejected with a clear error |
| Product lacks required family verification info | Rejected per the example policy |
| Two screens share the same valid factory | Do not accidentally share checkbox state when each screen must be independent |

> **Exercise safety note:** The broken factory is solely for experimentation and testing. Do not make it a selectable default configuration in an application.

## 2. Reviewing the Abstract Factory Model Before Introducing the Bug

We use two **product types** and two **product families**:

| Family | `Button` Type | `Checkbox` Type |
| --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` |
| macOS | `MacButton` | `MacCheckbox` |

The client `SettingsScreen` needs to display a Save button, toggle notifications, and trigger the Save action. The client knows only:

```java
interface Button {
    String render();
    void setOnClick(Runnable action);
    void click();
}

interface Checkbox {
    String render();
    void setChecked(boolean checked);
    boolean isChecked();
}

interface WidgetFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

None of the signatures in those three interfaces state that a `Button` and a `Checkbox` must both be Windows or both be macOS. That is a **product-set invariant**, normally expected from a concrete factory.

```mermaid
flowchart TD
    C["SettingsScreen (Client)"] --> F["WidgetFactory interface"]
    F --> B["Button interface"]
    F --> X["Checkbox interface"]
    W["WindowsWidgetFactory"] -. "implements" .-> F
    M["MacWidgetFactory"] -. "implements" .-> F
    E["BrokenWidgetFactory"] -. "implements" .-> F
    W --> WB["WindowsButton"]
    W --> WX["WindowsCheckbox"]
    M --> MB["MacButton"]
    M --> MX["MacCheckbox"]
    E --> WB
    E --> MX
```

The paths from `BrokenWidgetFactory` to `WindowsButton` and `MacCheckbox` represent the intentional bug. Each return value still has a valid type; the problem lies in **the combination**.

## 3. Part A — Intentionally Creating and Observing the Bug

### A1. Write a Broken Factory

Suppose the four concrete products from the table already exist. We intentionally write:

```java
final class BrokenWidgetFactory implements WidgetFactory {
    @Override
    public Button createButton() {
        return new WindowsButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new MacCheckbox(); // Intentionally wrong family
    }
}
```

The code still satisfies both compiler rules:

- `WindowsButton` implements `Button`, so it can be returned as `Button`.
- `MacCheckbox` implements `Checkbox`, so it can be returned as `Checkbox`.

**Question A:** Does `implements WidgetFactory` automatically guarantee that `createButton()` and `createCheckbox()` share the same family? Why or why not?

### A2. Observing Without a Guard

A client lacking detection might do:

```java
WidgetFactory factory = new BrokenWidgetFactory();
Button button = factory.createButton();
Checkbox checkbox = factory.createCheckbox();

System.out.println(button.render() + " / " + checkbox.render());
```

Sample output:

```text
WindowsButton / MacCheckbox
```

This example uses `render()` strings so the bug is obvious. In real UIs, the mismatch can be subtler, such as fonts, keyboard shortcuts, event loops, or native contexts. In other systems, mixing a `Transaction` with a `Statement` from a different connection can cause incorrect behavior without any visible label at all.

**Question B:** If both classes returned the string `"Widget"`, would the bug disappear? Distinguish *not seeing the bug* from *having a compatible product set*.

## 4. Part B — Designing a Boundary Detection Mechanism

In this exercise, we assume the library controls the set of concrete products. Each product carries a family identifier **at an internal layer**. The client must not know `WindowsButton` or `MacCheckbox`; instead, an internal check confirms:

\[
\operatorname{family}(\text{button})
=
\operatorname{family}(\text{checkbox})
=
\operatorname{family}(\text{factory})
\]

This check is meaningful only if family tags are implemented honestly and consistently. It catches accidental wiring mistakes in implementations; it **does not prove all compatibility rules regarding behavior, versions, or resources**.

### B1. Family Identification Metadata

We use an enum holding only **logical family codes**, not native widgets:

```java
enum Family {
    WINDOWS, MAC
}
```

The factory can advertise its expected family:

```java
interface WidgetFactory {
    Family family();
    Button createButton();
    Checkbox createCheckbox();
}
```

Each concrete product additionally implements an internal `FamilyTagged` interface, for example:

```java
private interface FamilyTagged {
    Family familyTag();
}
```

In the complete code, `FamilyTagged` is a **private nested type** inside `Demo`, rather than a required method on the public `Button` or `Checkbox` interfaces. This avoids forcing ordinary clients to ask whether a product is Windows or macOS.

### B2. Checking Products Upon Receipt

Before handing widgets to screen logic, run the check:

```java
private static void requireFamily(
    Family expected, Object product, String role
) {
    if (!(product instanceof FamilyTagged tagged)) {
        throw new IllegalArgumentException(
            role + " lacks a library-managed family tag"
        );
    }
    if (tagged.familyTag() != expected) {
        throw new IllegalArgumentException(
            role + " family mismatch: expected=" + expected
                + ", actual=" + tagged.familyTag()
        );
    }
}
```

`SettingsScreen` calls the guard after the factory creates both widgets, yet **before storing them as usable state**. If the factory declares `WINDOWS` and the checkbox carries `MAC`, the constructor fails immediately with a contextual error message.

### B3. Why Check at a Single Boundary?

Do not write `if (button instanceof WindowsButton)` inside every event handler. That couples the client to concrete classes and forces edits to every screen whenever a new family is added.

A centralized checkpoint (such as assembling a `WidgetSet` or constructing a screen) helps:

- Detect errors **early**, before any user interaction occurs.
- Report **which product type failed** and **what family was expected**.
- Keep business calls like `click()`, `setChecked()`, and `isChecked()` platform-independent.

For products holding real resources, if partial creation of a product set fails, already-created parts must be released per lifecycle contracts. The console example below has no native resources, so it focuses on the family-detection rule.

## 5. Standalone Java 17 Reference Solution

Before reading the solution, try implementing parts A and B yourself. The code below includes valid factories, the intentionally broken factory, and the guard. Concrete products are `private` classes so code outside the library cannot casually construct products directly via their constructors.

Create `Demo.java` with the following contents:

```java
import java.util.Objects;

public final class Demo {
    private Demo() {}

    public enum Family {
        WINDOWS, MAC
    }

    // 1. Product contracts: Client uses shared behavior only.
    public interface Button {
        String render();
        void setOnClick(Runnable action);
        void click();
    }

    public interface Checkbox {
        String render();
        void setChecked(boolean checked);
        boolean isChecked();
    }

    public interface WidgetFactory {
        Family family();
        Button createButton();
        Checkbox createCheckbox();
    }

    // 2. Metadata for verification, hidden from the public product API.
    private interface FamilyTagged {
        Family familyTag();
    }

    private static final class WindowsButton
            implements Button, FamilyTagged {
        private Runnable onClick = () -> {};

        @Override
        public Family familyTag() {
            return Family.WINDOWS;
        }

        @Override
        public String render() {
            return "WindowsButton";
        }

        @Override
        public void setOnClick(Runnable action) {
            onClick = Objects.requireNonNull(action);
        }

        @Override
        public void click() {
            onClick.run();
        }
    }

    private static final class MacButton
            implements Button, FamilyTagged {
        private Runnable onClick = () -> {};

        @Override
        public Family familyTag() {
            return Family.MAC;
        }

        @Override
        public String render() {
            return "MacButton";
        }

        @Override
        public void setOnClick(Runnable action) {
            onClick = Objects.requireNonNull(action);
        }

        @Override
        public void click() {
            onClick.run();
        }
    }

    private static final class WindowsCheckbox
            implements Checkbox, FamilyTagged {
        private boolean checked;

        @Override
        public Family familyTag() {
            return Family.WINDOWS;
        }

        @Override
        public String render() {
            return "WindowsCheckbox";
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

    private static final class MacCheckbox
            implements Checkbox, FamilyTagged {
        private boolean checked;

        @Override
        public Family familyTag() {
            return Family.MAC;
        }

        @Override
        public String render() {
            return "MacCheckbox";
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

    // 3. Valid concrete factories: each creates one family.
    private static final class WindowsWidgetFactory
            implements WidgetFactory {
        @Override
        public Family family() {
            return Family.WINDOWS;
        }

        @Override
        public Button createButton() {
            return new WindowsButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }
    }

    private static final class MacWidgetFactory
            implements WidgetFactory {
        @Override
        public Family family() {
            return Family.MAC;
        }

        @Override
        public Button createButton() {
            return new MacButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }
    }

    // 4. Intentionally broken factory, still valid in Java's type system.
    private static final class BrokenWidgetFactory
            implements WidgetFactory {
        @Override
        public Family family() {
            return Family.WINDOWS;
        }

        @Override
        public Button createButton() {
            return new WindowsButton();
        }

        @Override
        public Checkbox createCheckbox() {
            return new MacCheckbox(); // Wrong family.
        }
    }

    // Factory access: caller uses interface without knowing concrete classes.
    public static WidgetFactory windowsFactory() {
        return new WindowsWidgetFactory();
    }

    public static WidgetFactory macFactory() {
        return new MacWidgetFactory();
    }

    // For exercise and tests only, never use as default.
    public static WidgetFactory brokenFactoryForExercise() {
        return new BrokenWidgetFactory();
    }

    // 5. Guard running at the product-set creation boundary.
    private static void requireFamily(
        Family expected, Object product, String role
    ) {
        if (!(product instanceof FamilyTagged tagged)) {
            throw new IllegalArgumentException(
                role + " lacks a library-managed family tag"
            );
        }
        if (tagged.familyTag() != expected) {
            throw new IllegalArgumentException(
                role + " family mismatch: expected=" + expected
                    + ", actual=" + tagged.familyTag()
            );
        }
    }

    // 6. Client operates products through abstractions.
    public static final class SettingsScreen {
        private final Button saveButton;
        private final Checkbox notifications;
        private int saveCount;

        public SettingsScreen(WidgetFactory factory) {
            Objects.requireNonNull(factory, "factory");
            Family expected = Objects.requireNonNull(
                factory.family(), "factory.family"
            );
            Button button = Objects.requireNonNull(
                factory.createButton(), "factory.createButton"
            );
            Checkbox checkbox = Objects.requireNonNull(
                factory.createCheckbox(), "factory.createCheckbox"
            );

            requireFamily(expected, button, "Button");
            requireFamily(expected, checkbox, "Checkbox");

            this.saveButton = button;
            this.notifications = checkbox;
            saveButton.setOnClick(() -> saveCount++);
        }

        public String preview() {
            return saveButton.render() + " / " + notifications.render();
        }

        public void chooseNotifications(boolean checked) {
            notifications.setChecked(checked);
        }

        public boolean notificationsEnabled() {
            return notifications.isChecked();
        }

        public void clickSave() {
            saveButton.click();
        }

        public int saveCount() {
            return saveCount;
        }
    }

    // Simulates what happens when compatibility validation is skipped.
    private static String previewWithoutGuard(WidgetFactory factory) {
        return factory.createButton().render()
            + " / " + factory.createCheckbox().render();
    }

    public static void main(String[] args) {
        WidgetFactory broken = brokenFactoryForExercise();
        System.out.println(
            "Without guard: " + previewWithoutGuard(broken)
        );

        for (WidgetFactory valid : new WidgetFactory[] {
            windowsFactory(), macFactory()
        }) {
            SettingsScreen screen = new SettingsScreen(valid);
            screen.chooseNotifications(true);
            screen.clickSave();
            System.out.println(
                valid.family() + ": " + screen.preview()
                    + "; checked=" + screen.notificationsEnabled()
                    + "; saves=" + screen.saveCount()
            );
        }

        try {
            new SettingsScreen(broken);
            throw new AssertionError("Broken factory must be rejected");
        } catch (IllegalArgumentException expected) {
            System.out.println("Guard rejected: " + expected.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac -encoding UTF-8 Demo.java
java Demo
```

Expected output:

```text
Without guard: WindowsButton / MacCheckbox
WINDOWS: WindowsButton / WindowsCheckbox; checked=true; saves=1
MAC: MacButton / MacCheckbox; checked=true; saves=1
Guard rejected: Checkbox family mismatch: expected=WINDOWS, actual=MAC
```

On the last line, the factory was still passed as `WidgetFactory` and the product still had type `Checkbox`. It was the internal guard that verified information **not present in the product interface signatures**.

## 6. Part C — Writing Automated Tests

With `Demo.java` above, create `DemoTest.java` in the test source folder of a project configured with **JUnit Jupiter 5**. The example below uses `@ParameterizedTest` and `@MethodSource`, so `junit-jupiter-params` is required in test dependencies.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.*;

class DemoTest {
    static Stream<Arguments> validFactories() {
        return Stream.of(
            Arguments.of(
                "Windows",
                Demo.windowsFactory(),
                "WindowsButton / WindowsCheckbox"
            ),
            Arguments.of(
                "macOS",
                Demo.macFactory(),
                "MacButton / MacCheckbox"
            )
        );
    }

    @ParameterizedTest(name = "{0}: creates product set of matching family")
    @MethodSource("validFactories")
    void acceptsValidFamilies(
        String name, Demo.WidgetFactory factory, String expectedPreview
    ) {
        Demo.SettingsScreen screen = new Demo.SettingsScreen(factory);

        assertEquals(expectedPreview, screen.preview());
        assertFalse(screen.notificationsEnabled());

        screen.chooseNotifications(true);
        screen.clickSave();

        assertTrue(screen.notificationsEnabled());
        assertEquals(1, screen.saveCount());
    }

    @Test
    void rejectsIntentionallyMixedFamilyBeforeUse() {
        IllegalArgumentException error = assertThrows(
            IllegalArgumentException.class,
            () -> new Demo.SettingsScreen(
                Demo.brokenFactoryForExercise()
            )
        );

        assertTrue(error.getMessage().contains("Checkbox"));
        assertTrue(error.getMessage().contains("expected=WINDOWS"));
        assertTrue(error.getMessage().contains("actual=MAC"));
    }

    @Test
    void rejectsNullProductBeforeUse() {
        Demo.WidgetFactory factory = new Demo.WidgetFactory() {
            @Override
            public Demo.Family family() {
                return Demo.Family.WINDOWS;
            }

            @Override
            public Demo.Button createButton() {
                return null;
            }

            @Override
            public Demo.Checkbox createCheckbox() {
                return Demo.windowsFactory().createCheckbox();
            }
        };

        assertThrows(
            NullPointerException.class,
            () -> new Demo.SettingsScreen(factory)
        );
    }

    @Test
    void rejectsProductWithoutInternalFamilyTag() {
        Demo.Button unknownButton = new Demo.Button() {
            private Runnable action = () -> {};

            @Override
            public String render() {
                return "ExternalButton";
            }

            @Override
            public void setOnClick(Runnable action) {
                this.action = action;
            }

            @Override
            public void click() {
                action.run();
            }
        };

        Demo.WidgetFactory factory = new Demo.WidgetFactory() {
            @Override
            public Demo.Family family() {
                return Demo.Family.WINDOWS;
            }

            @Override
            public Demo.Button createButton() {
                return unknownButton;
            }

            @Override
            public Demo.Checkbox createCheckbox() {
                return Demo.windowsFactory().createCheckbox();
            }
        };

        IllegalArgumentException error = assertThrows(
            IllegalArgumentException.class,
            () -> new Demo.SettingsScreen(factory)
        );
        assertTrue(error.getMessage().contains("Button"));
    }

    @Test
    void twoScreensFromSameFactoryHaveIndependentState() {
        Demo.WidgetFactory factory = Demo.macFactory();
        Demo.SettingsScreen first = new Demo.SettingsScreen(factory);
        Demo.SettingsScreen second = new Demo.SettingsScreen(factory);

        first.chooseNotifications(true);
        first.clickSave();

        assertTrue(first.notificationsEnabled());
        assertEquals(1, first.saveCount());
        assertFalse(second.notificationsEnabled());
        assertEquals(0, second.saveCount());
    }
}
```

### C1. Why Both Positive and Negative Tests Are Needed

- **Positive tests** with Windows/macOS ensure the guard does not reject valid product sets; the system still performs `setChecked()` and `click()` behaviors properly.
- **Negative test** with the family-mixing factory proves the new mechanism actually catches the target bug; testing only the two valid factories is insufficient.
- **Null test** confirms handling of an invalid factory output right at the boundary.
- **Unknown-product test** confirms the policy rejecting products lacking an internal identifier. This is a policy of the closed-implementation example, not a mandatory rule for every Abstract Factory.
- **Isolation test** protects product lifecycle: the same factory can create multiple fresh sets without screens unexpectedly sharing state.

Error messages require care as well. Asserting partial message fragments such as `expected=WINDOWS` aids diagnostics, though in larger projects you can use **exception types** or **stable error codes** instead of coupling tests to exact message text.

### C2. Minimum Test Matrix

| ID | Input Factory | Generated Data | Expected Outcome |
| --- | --- | --- | --- |
| TC01 | Valid Windows | WindowsButton + WindowsCheckbox | PASS |
| TC02 | Valid macOS | MacButton + MacCheckbox | PASS |
| TC03 | Broken (declares Windows) | WindowsButton + MacCheckbox | Throws `IllegalArgumentException`, identifies wrong Checkbox |
| TC04 | Factory returns `null` | Button is `null` | Throws `NullPointerException` early |
| TC05 | Factory builds untagged product | Button outside managed implementations | Rejected per example policy |
| TC06 | macOS creates two screens | New widgets created each time | State between screens is independent |

**Practice requirement:** do not merely read the tests and assume they pass. Run them with JUnit 5 in your learning environment, observe the test turn red when the guard is removed, and turn green once the guard is restored.

## 7. Part D — Mutation Experiments to Verify Test Quality

To make sure tests are not passing by sheer luck, apply each intentional change one at a time, run the corresponding test, and **revert that change** before moving to the next step.

| Intentional Mutation | Which Test Should Fail? | What Is Verified |
| --- | --- | --- |
| `BrokenWidgetFactory.createCheckbox()` returns `MacCheckbox` and guard is removed | `rejectsIntentionallyMixedFamilyBeforeUse` | Test catches family-mixing bug |
| `WindowsWidgetFactory.createCheckbox()` returns `MacCheckbox` | Windows case of `acceptsValidFamilies` | A “correctly named” factory can still be implemented wrong |
| `MacWidgetFactory.createButton()` returns `WindowsButton` | macOS case of `acceptsValidFamilies` | Guard checks both product types |
| `MacWidgetFactory.createCheckbox()` returns a singleton `MacCheckbox` | `twoScreensFromSameFactoryHaveIndependentState` | Lifecycle / independent state check |
| `WindowsButton.click()` skips invoking callback | Windows case of `acceptsValidFamilies` | Tests verify behavior beyond family tags |
| Remove `Objects.requireNonNull` check for button | `rejectsNullProductBeforeUse` may change error type/timing | Detects error-contract regressions |

**Note:** For the `null` mutation, if a `NullPointerException` still gets thrown elsewhere later, asserting only the exception class cannot distinguish an early error from a late one. When protecting a strict error contract, also verify the message or exact construction failure point and confirm no unintended side effects occur.

## 8. Part E — Architectural Improvements After Bug Detection

The `FamilyTagged` mechanism in the example provides a **runtime guard** when the library owns all concrete products. It is useful for learning the principle, yet has limitations:

1. **A tag does not prove absolute correctness.** A `MacCheckbox` mistakenly given `familyTag() = WINDOWS` will pass the guard even though its behavior remains wrong. Contract and integration tests are still needed.
2. **Closed implementation set.** `FamilyTagged` is a `private` interface, so external plugin products cannot implement it through normal means. Hence the example proactively **rejects** external products.
3. **Runtime checking.** The bug passes compilation and is caught only when assembling the screen. That beats failing when the user clicks a button, though it is weaker than an API that forbids creating mismatched sets altogether.
4. **Guarantees also depend on lifecycle and environment.** Two products both tagged `WINDOWS` might still rely on incompatible contexts or require different API versions.

For production architecture, consider these additional directions:

### E1. Restrict Constructors So Callers Cannot Mix Two Products

Design the Client to receive **one factory** or one **family handle**:

```java
SettingsScreen(WidgetFactory factory)
```

Avoid exposing the following public constructor unless business requirements genuinely need arbitrary product mixing:

```java
SettingsScreen(Button button, Checkbox checkbox)
```

The second constructor allows callers to grab a button from Windows and a checkbox from macOS and pass them in while bypassing the factory. When multiple places consume products, centralize compatible set assembly in one place.

### E2. Select the Family at the Composition Root

The application decides on a single `WidgetFactory` for the screen at its configuration point, for example based on OS or theme. Event handlers never call `new WindowsButton()` or branch on concrete types.

### E3. If Plugins Are Needed, Provide a Public Validation Protocol

You cannot simultaneously require third-party plugins to implement `FamilyTagged` while keeping that interface `private`. When third-party factories are needed, design an explicit **extension contract**: such as a `ProductDescriptor` holding family ID, version, and context/capabilities, with a registry accepting only complete product sets. Add integration tests to verify behavior; matching family IDs alone is insufficient.

### E4. Use Generics or Sealed Types When Compile-Time Protection Is Needed

With a closed set of families, you can design family-typed markers or `sealed` models to reduce invalid combinations. However, this is an advanced option: Java's type erasure and unchecked casts can still weaken guarantees. Avoid adding complex generic layers if factories and constructors already protect practical cases adequately.

### E5. Combine Assembly and Validation Into a Single Unit

Another approach is having the factory hand out an already-validated `WidgetSet`:

```java
record WidgetSet(Button button, Checkbox checkbox) {
    WidgetSet {
        Objects.requireNonNull(button);
        Objects.requireNonNull(checkbox);
    }
}
```

`WidgetSet` above **only checks for non-null**, and does not automatically check same-family membership. If using this approach, place the guard at a **controlled `WidgetSet` creation point** and avoid exposing a public constructor that lets callers pair arbitrary instances. A public record with a public constructor like this small snippet does not prevent family mixing on its own.

## 9. Troubleshooting Guide When Tests Fail

| Symptom | First Place to Check | Resolution |
| --- | --- | --- |
| BrokenFactory test still creates the screen | Is the guard called before assigning products to Client fields? | Place check at the product-set receipt boundary |
| Windows test fails with `actual=MAC` | `WindowsWidgetFactory.createCheckbox()` | Check that it returns the right concrete product |
| Valid test rejected for “lacking tag” | Do products implement the internal `FamilyTagged`? | Update validation protocol or clarify plugin policy |
| Cross-screen state test fails | Is the factory returning a stateful singleton? | Create new widgets or define proper scoping |
| Click test fails even though guard passes | Are `setOnClick()` and `click()` implemented per contract? | Fix concrete product behavior; family tags do not replace contract tests |
| Exception occurs only on user interaction | Is validation happening after UI is already displayed? | Move validation earlier; consider cleanup on partial creation |

A useful guard must address the **root defect to be caught** without masking bugs through silent fallbacks like “if the checkbox is macOS, swap it to Windows.” Such fallbacks can discard state or hide misconfigurations, making incidents hard to trace.

## 10. Self-Assessment Questions

**1. Why does the broken code still compile?**

Because Java checks return types per method: `WindowsButton` is a `Button` and `MacCheckbox` is a `Checkbox`. The `WidgetFactory` interface does not express the same-family relationship between those two return values.

**2. If `BrokenWidgetFactory.family()` returned `MAC` instead of `WINDOWS`, would the guard still catch it?**

Yes, in the current example. `WindowsButton` is tagged `WINDOWS`, differing from `MAC`; the guard will reject it at the `Button` product.

**3. If both `Button` and `Checkbox` declare the `WINDOWS` tag while one product actually uses a macOS native context, is the guard enough?**

No. The tag is merely metadata supplied by the implementation; proper behavioral, context, and integration tests are still required.

**4. Why shouldn't the Client use `instanceof WindowsButton` everywhere to check?**

Because the Client would then depend on concrete class names, making new families hard to add and scattering platform-dependent logic. Keep checks at the configuration/assembly boundary.

**5. Must every Abstract Factory project add `family()` or `FamilyTagged`?**

No. That is one choice for a runtime bug-detection exercise. With closed factory designs, restricted constructors, and strong contract/integration tests, putting family metadata on products may be unnecessary.

## 11. Extension Exercises

**Level 1 — Move the bug to a different product.** Modify `BrokenWidgetFactory` to create `MacButton` and `WindowsCheckbox`, still declaring family `WINDOWS`. Write a test confirming the guard rejects right at `Button` with a message containing `expected=WINDOWS`, `actual=MAC`.

**Level 2 — Solve the bug at configuration.** Build a `WidgetFactoryRegistry` that selects the right factory by `Family`. Allow the Client to obtain factories only from the registry; keep concrete factories internal. Write tests proving both valid selections work and `null` input is handled clearly.

**Level 3 — Add a product type.** Create `Dialog` and two implementations, `WindowsDialog` and `MacDialog`; add `createDialog()` to `WidgetFactory`. Create a broken factory returning a dialog from the wrong family, and add guards/tests so checks do not stop at `Button` and `Checkbox`.

**Level 4 — Real-world risk analysis.** Replace the UI context with reporting: a factory creates `Formatter` and `Exporter` for the same PDF/HTML format. Describe a case where a PDF formatter is paired with an HTML exporter; design a validation mechanism covering version and protocol. Explain why a single `familyId` field alone can fall short.

## 12. Self-Grading Criteria

| Criterion | Weight | Required Evidence |
| --- | ---: | --- |
| Successfully introduce targeted family-mixing bug | 20% | Broken factory compiles; Windows/Mac pair observed |
| Guard runs at right boundary with clear error | 25% | Prevents constructing `SettingsScreen` with broken factory |
| Meaningful positive/negative tests | 25% | Valid tests pass for both families; test fails when guard is removed |
| Client not coupled to concrete classes | 15% | Client keeps `Button`, `Checkbox`, `WidgetFactory` only |
| Analysis of limitations and improvements | 15% | Explains why tags are insufficient, constructor/factory lifecycle, and plugins |

**Remember:** Abstract Factory helps create products by **family**, yet merely implementing shared product interfaces does not guarantee products are paired **within the right family**. Intentionally introduce a family-mixing bug in a controlled way to understand that limit, add detection at the assembly boundary, and write tests that both accept valid sets and reject mismatched ones. When applying this to real projects, combine API control, lifecycle management, and contract testing to safeguard full-family compatibility.
