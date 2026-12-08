# Implementing the `DarkButton`, `DarkCheckbox`, and `DarkGUIFactory` Family

## 1. Goal and context

This lesson belongs to the **Java Implementation** chapter of the **Abstract Factory** topic under *Creational Design Patterns*. We will implement a **Dark product family** consisting of two UI components:

- `DarkButton`: a labeled button using the dark theme's color conventions.
- `DarkCheckbox`: a checkbox with a label, checked state, and dark theme color conventions.

Both are created by **`DarkGUIFactory`**. The client depends only on **`GUIFactory`**, **`Button`**, and **`Checkbox`**, so it never has to call the constructor of any concrete product.

After this lesson, you will be able to:

1. Implement `DarkButton implements Button` and `DarkCheckbox implements Checkbox`.
2. Implement `DarkGUIFactory implements GUIFactory` with two creation methods belonging to the **same Dark family**.
3. Place input validation policies, product state, and return types in the right locations.
4. Use `GUIFactory` in the client and select the concrete factory at the application's entry point.
5. Verify types, behavior, product-family consistency, and independence between instances.

The examples use **Java 17+** and represent widgets as strings to keep the focus on the design pattern. This is an architectural simulation; it **does not create real GUI windows** and does not measure UI accessibility compliance.

## 2. Clearly defining roles in Abstract Factory

Before writing code, distinguish the components:

| Pattern role | Java type | Responsibility |
|---|---|---|
| AbstractFactory | `GUIFactory` | Declares how to request a `Button` and a `Checkbox` |
| AbstractProduct A | `Button` | Declares operations the client can perform on a button |
| AbstractProduct B | `Checkbox` | Declares operations on a checkbox and its state |
| ConcreteProduct A | `DarkButton` | Implements the `Button` contract in dark theme style |
| ConcreteProduct B | `DarkCheckbox` | Implements the `Checkbox` contract in dark theme style |
| ConcreteFactory | `DarkGUIFactory` | Creates two concrete products belonging to **the same Dark family** |
| Client | `SettingsScreen` | Uses products through the interfaces |

```mermaid
classDiagram
    direction TB
    class GUIFactory {
        <<interface>>
        +createButton(label) Button
        +createCheckbox(label, checked) Checkbox
    }
    class Button {
        <<interface>>
        +render() String
    }
    class Checkbox {
        <<interface>>
        +isChecked() boolean
        +setChecked(checked) void
        +render() String
    }
    class DarkGUIFactory
    class DarkButton
    class DarkCheckbox
    class SettingsScreen

    GUIFactory <|.. DarkGUIFactory
    Button <|.. DarkButton
    Checkbox <|.. DarkCheckbox
    DarkGUIFactory ..> DarkButton : creates
    DarkGUIFactory ..> DarkCheckbox : creates
    SettingsScreen --> GUIFactory : depends on
```

**Two distinct layers of abstraction:**

- `GUIFactory` is the **product creation** contract: the client requests object types without knowing constructors.
- `Button` and `Checkbox` are the **product usage** contracts: the client invokes behavior without knowing implementations.

Using an interface for the factory while letting `createButton()` return `DarkButton` would still tie the client to Dark classes. Therefore, **the return type of factory methods should be product interfaces**.

## 3. Declare the interfaces before creating products

### 3.1. AbstractProduct: Button

In this example, the client needs a string representation of a button:

```java
interface Button {
    String render();
}
```

`Button` defines common behavior without prescribing colors, how labels are stored, or which UI library is used. `DarkButton`, `LightButton`, or another variant can all implement `Button`.

### 3.2. AbstractProduct: Checkbox

A checkbox has interactive state; thus its contract is broader:

```java
interface Checkbox {
    boolean isChecked();
    void setChecked(boolean checked);
    String render();
}
```

Meaning of the methods:

- `isChecked()` returns the current state.
- `setChecked(boolean)` updates the state of **that specific object**.
- `render()` reflects the appearance and current state.

This is a **mutable product**: two separately created checkboxes must never accidentally share a state field. A later section checks this.

### 3.3. AbstractFactory: GUIFactory

Once you know which product types the client needs, declare the factory interface:

```java
interface GUIFactory {
    Button createButton(String label);
    Checkbox createCheckbox(String label, boolean initiallyChecked);
}
```

Key points to remember:

1. `createButton` returns **`Button`**, not `DarkButton`.
2. `createCheckbox` returns **`Checkbox`**, not `DarkCheckbox`.
3. The parameters describe data required by the **product**, without asking the client to pass a theme name.
4. **The selected concrete factory** determines the concrete class and product family.

In this example, the methods create **new objects on every call**. Abstract Factory does not inherently require every product to be new: reuse or caching is a separate lifecycle policy that must be explicitly designed if used.

## 4. Implementing DarkButton

`DarkButton` needs to hold a label and describe a button belonging to the dark theme. Mark the class `final` since this example does not require inheritance-based extension:

```java
final class DarkButton implements Button {
    private static final String BACKGROUND = "#202124";
    private static final String FOREGROUND = "#FFFFFF";

    private final String label;

    DarkButton(String label) {
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException(
                    "Button label must not be blank");
        }
        this.label = label;
    }

    @Override
    public String render() {
        return "[Dark] Button[label=" + label
                + ", bg=" + BACKGROUND
                + ", fg=" + FOREGROUND + "]";
    }
}
```

Analyzing each part:

- `implements Button` allows a `DarkButton` instance to be used as a `Button`.
- `label` is `private final`: once created, the button label does not change.
- The constructor rejects `null` and whitespace-only strings. This is **a convention of this example**; if a real system allows unlabeled buttons, a different contract should be defined.
- `BACKGROUND` and `FOREGROUND` are simulated Dark theme values.
- `render()` uses `@Override`, letting the compiler verify that the method genuinely implements the `Button` contract.

When calling `new DarkButton("Lưu").render()`, the expected string is:

```text
[Dark] Button[label=Lưu, bg=#202124, fg=#FFFFFF]
```

Choosing colors in the example is a **concrete product detail**. `Button` does not need a `getDarkBackgroundColor()` method or any API specific to a single theme.

**Note:** Color values are illustrative data. Implementing a real UI requires calculating state-dependent contrast, fonts, actual backgrounds, and accessibility requirements; the name `DarkButton` alone does not guarantee those.

## 5. Implementing DarkCheckbox

A checkbox holds two kinds of data: an **immutable label** and **mutable state**.

```java
final class DarkCheckbox implements Checkbox {
    private static final String ACCENT = "#8AB4F8";

    private final String label;
    private boolean checked;

    DarkCheckbox(String label, boolean initiallyChecked) {
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException(
                    "Checkbox label must not be blank");
        }
        this.label = label;
        this.checked = initiallyChecked;
    }

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }

    @Override
    public String render() {
        String state = checked ? "checked" : "unchecked";
        return "[Dark] Checkbox[label=" + label
                + ", state=" + state
                + ", accent=" + ACCENT + "]";
    }
}
```

Interacting with the product:

```java
Checkbox notifications = new DarkCheckbox("Nhận thông báo", false);

System.out.println(notifications.isChecked()); // false
notifications.setChecked(true);
System.out.println(notifications.isChecked()); // true
System.out.println(notifications.render());
```

Final output:

```text
[Dark] Checkbox[label=Nhận thông báo, state=checked, accent=#8AB4F8]
```

`DarkCheckbox` implements **the Checkbox contract properly**: `setChecked(true)` causes `isChecked()` to return `true` and `render()` to reflect the new state. `checked` is a per-object field, so allocating two separate checkboxes ensures modifying one object does not affect the other.

This differentiates it from `DarkButton`: both belong to the Dark family yet have **different behavior and state**. They should not be combined into a `GenericWidget` interface containing every operation for both buttons and checkboxes.

## 6. Implementing DarkGUIFactory

After creating both concrete products, implement **a factory that creates both types**:

```java
final class DarkGUIFactory implements GUIFactory {
    @Override
    public Button createButton(String label) {
        return new DarkButton(label);
    }

    @Override
    public Checkbox createCheckbox(
            String label, boolean initiallyChecked) {
        return new DarkCheckbox(label, initiallyChecked);
    }
}
```

`DarkGUIFactory` has three direct responsibilities:

1. **Map to the right product types**: `createButton` produces `DarkButton`, `createCheckbox` produces `DarkCheckbox`.
2. **Maintain the same family**: both methods return Dark products, avoiding mixing `DarkButton` with `LightCheckbox`.
3. **Hide concrete constructors from the client**: code using the factory only sees `GUIFactory` and the product interfaces.

Usage through the abstractions:

```java
GUIFactory factory = new DarkGUIFactory();

Button save = factory.createButton("Lưu");
Checkbox notifications = factory.createCheckbox("Nhận thông báo", true);

System.out.println(save.render());
System.out.println(notifications.render());
```

The compiler knows `save` is a `Button` and `notifications` is a `Checkbox`. It does not require the client to cast to `DarkButton` or `DarkCheckbox`.

### Why not create a separate factory per product?

If split into `DarkButtonFactory` and `DarkCheckboxFactory`, the client would have to select **two factories** and ensure they share the same theme. A single `DarkGUIFactory` moves the entire **product family** behind one selection point. If product types have no compatibility requirement, Abstract Factory may be unnecessary.

### Can a concrete factory return concrete types?

Java allows **covariant** return types when overriding—for example, a method in `DarkGUIFactory` declaring `DarkButton createButton(String label)` can still implement `Button createButton(String label)` from `GUIFactory`. However, when the client invokes it through a `GUIFactory` variable, the result is still typed as `Button`.

In this lesson, we declare return types using the **product interfaces even on the concrete factory** to emphasize the shared contract and limit dependence on implementations.

## 7. Standalone runnable Java 17+ program

To run the example end-to-end, place **all of the following code** into a file named `Demo.java`. This is a standalone example requiring no libraries beyond the JDK.

```java
import java.util.Objects;

// AbstractProduct A
interface Button {
    String render();
}

// AbstractProduct B
interface Checkbox {
    boolean isChecked();
    void setChecked(boolean checked);
    String render();
}

// AbstractFactory
interface GUIFactory {
    Button createButton(String label);
    Checkbox createCheckbox(String label, boolean initiallyChecked);
}

// ConcreteProduct A: belongs to the Dark family
final class DarkButton implements Button {
    private static final String BACKGROUND = "#202124";
    private static final String FOREGROUND = "#FFFFFF";

    private final String label;

    DarkButton(String label) {
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException(
                    "Button label must not be blank");
        }
        this.label = label;
    }

    @Override
    public String render() {
        return "[Dark] Button[label=" + label
                + ", bg=" + BACKGROUND
                + ", fg=" + FOREGROUND + "]";
    }
}

// ConcreteProduct B: belongs to the Dark family
final class DarkCheckbox implements Checkbox {
    private static final String ACCENT = "#8AB4F8";

    private final String label;
    private boolean checked;

    DarkCheckbox(String label, boolean initiallyChecked) {
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException(
                    "Checkbox label must not be blank");
        }
        this.label = label;
        this.checked = initiallyChecked;
    }

    @Override
    public boolean isChecked() {
        return checked;
    }

    @Override
    public void setChecked(boolean checked) {
        this.checked = checked;
    }

    @Override
    public String render() {
        String state = checked ? "checked" : "unchecked";
        return "[Dark] Checkbox[label=" + label
                + ", state=" + state
                + ", accent=" + ACCENT + "]";
    }
}

// ConcreteFactory: creates all product types belonging to the Dark family
final class DarkGUIFactory implements GUIFactory {
    @Override
    public Button createButton(String label) {
        return new DarkButton(label);
    }

    @Override
    public Checkbox createCheckbox(
            String label, boolean initiallyChecked) {
        return new DarkCheckbox(label, initiallyChecked);
    }
}

// Client does not depend on DarkButton/DarkCheckbox
final class SettingsScreen {
    private final GUIFactory factory;

    SettingsScreen(GUIFactory factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    void show() {
        Button save = factory.createButton("Lưu");
        Checkbox notifications =
                factory.createCheckbox("Nhận thông báo", false);

        notifications.setChecked(true);

        System.out.println(save.render());
        System.out.println(notifications.render());
    }
}

public class Demo {
    public static void main(String[] args) {
        // Composition root selects the concrete factory.
        GUIFactory factory = new DarkGUIFactory();

        new SettingsScreen(factory).show();

        // Verify independence between two mutable products.
        Checkbox first = factory.createCheckbox("Điều khoản", false);
        Checkbox second = factory.createCheckbox("Điều khoản", false);
        first.setChecked(true);

        System.out.println("First checked: " + first.isChecked());
        System.out.println("Second checked: " + second.isChecked());
    }
}
```

Run from the directory containing the file:

```powershell
javac -encoding UTF-8 Demo.java
java Demo
```

Expected output:

```text
[Dark] Button[label=Lưu, bg=#202124, fg=#FFFFFF]
[Dark] Checkbox[label=Nhận thông báo, state=checked, accent=#8AB4F8]
First checked: true
Second checked: false
```

The first two lines are produced by `SettingsScreen`. The last two lines confirm that two calls to `createCheckbox` produce objects **with separate state**: changing `first` does not change `second`.

If splitting the program into multiple Java files, you can organize them by interface/class name, such as `GUIFactory.java`, `Button.java`, `Checkbox.java`, `DarkButton.java`, `DarkCheckbox.java`, `DarkGUIFactory.java`, and `SettingsScreen.java`. The single-file example keeps supporting types package-private for ease of running; in a real project, `public` visibility and packages should be chosen according to API boundaries.

## 8. Runtime collaboration flow

When the client needs a button and a checkbox, the sequence proceeds as follows:

```mermaid
sequenceDiagram
    participant A as Demo (composition root)
    participant C as SettingsScreen
    participant F as DarkGUIFactory
    participant B as DarkButton
    participant X as DarkCheckbox

    A->>F: new DarkGUIFactory()
    A->>C: new SettingsScreen(factory)
    C->>F: createButton("Lưu")
    F->>B: new DarkButton("Lưu")
    B-->>F: Button
    F-->>C: Button
    C->>F: createCheckbox("Nhận thông báo", false)
    F->>X: new DarkCheckbox(..., false)
    X-->>F: Checkbox
    F-->>C: Checkbox
    C->>X: setChecked(true)
    C->>B: render()
    C->>X: render()
```

The diagram shows **the classes executing at runtime**. At the level of variable declarations and contracts, `SettingsScreen` only sees `GUIFactory`, `Button`, and `Checkbox`. This differs from having the client call `new DarkButton(...)` directly: creation responsibility is delegated to the concrete factory.

### Which components should know the Dark class names?

| Component | Needs to know `DarkButton` / `DarkCheckbox`? | Reason |
|---|---|---|
| `DarkGUIFactory` | **Yes** | Responsible for instantiating concrete products of the Dark family |
| `SettingsScreen` | **No** | Only uses the contracts of the product interfaces |
| `GUIFactory` | **No** | Declares product types, independent of theme |
| `Button`, `Checkbox` | **No** | Describe shared behavior for all families |
| `Demo.main` | Knows `DarkGUIFactory` | Configuration point selecting the family for the application |

In a real application, `Demo.main` may pick the factory via dependency injection, configuration, or a factory registry. That selection policy does not belong in `SettingsScreen`'s processing code.

## 9. Verifying the contract and Dark family consistency

Sample code can compile yet still have business-logic errors if the factory returns a product from the wrong family, fails to update state properly, or shares a mutable object unintentionally. A simple standalone manual check can be written separately as follows.

The methods below **assume the Java types from section 7 already exist**; they can be placed in a test class or added to a separate helper runner:

```java
static void check(boolean condition, String message) {
    if (!condition) {
        throw new AssertionError(message);
    }
}

static void verifyDarkFactory(GUIFactory factory) {
    Button button = factory.createButton("Lưu");
    Checkbox first = factory.createCheckbox("Đồng ý", false);
    Checkbox second = factory.createCheckbox("Đồng ý", false);

    check(button != null, "Button must not be null");
    check(first != null && second != null,
            "Checkbox must not be null");

    // Check both the product type and family representation.
    check(button.render().startsWith("[Dark] Button["),
            "Button is not from Dark family");
    check(first.render().startsWith("[Dark] Checkbox["),
            "Checkbox is not from Dark family");

    // Verify each created checkbox has independent state.
    check(first != second, "Checkboxes must be distinct instances");
    check(!first.isChecked() && !second.isChecked(),
            "Initial state must be false");
    first.setChecked(true);
    check(first.isChecked(), "First checkbox must be checked");
    check(!second.isChecked(),
            "Second checkbox state must not change");

    try {
        factory.createButton("  ");
        throw new AssertionError("Blank label was accepted");
    } catch (IllegalArgumentException expected) {
        // Matches the example's input validation convention.
    }
}

// Call when running the test suite:
// verifyDarkFactory(new DarkGUIFactory());
```

Here, checking the `"[Dark]"` string works because the example defines an explicit `render()` format. In a real GUI, check **style properties, color tokens, state, and observable behavior** rather than assuming class names or string prefixes are always sufficient to identify a theme.

### Distinguishing right type vs. right family

Java guarantees that `DarkButton` can be assigned to `Button` and `DarkCheckbox` can be assigned to `Checkbox`. However, Java **does not automatically prove** that `DarkGUIFactory` only produces Dark products. Wrong example:

```java
// Suppose LightCheckbox also implements Checkbox.
// This may be valid Java typing yet violates Abstract Factory's goal.
@Override
public Checkbox createCheckbox(
        String label, boolean initiallyChecked) {
    return new LightCheckbox(label, initiallyChecked);
}
```

Therefore, you must test **product-family consistency** in addition to checking that methods return the right product interfaces.

## 10. Common mistakes when implementing the Dark family

| Mistake | Why it causes problems | How to fix |
|---|---|---|
| `DarkGUIFactory.createButton` returns `DarkButton` directly in the shared contract | Clients using `GUIFactory` are forced to know the concrete product | Declare return type `Button` in `GUIFactory` |
| Client calls `new DarkCheckbox(...)` in scattered places | Family selection and creation logic become fragmented | Call `factory.createCheckbox(...)` |
| `DarkGUIFactory` returns one Dark product and one Light product | The two widgets may be incompatible | Every factory method must follow the same family policy |
| Two factory calls return the same mutable `DarkCheckbox` | One client's checkbox state affects another client | Create a new instance each time or clearly design ownership |
| A concrete product ignores the input `checked` parameter | Behavior violates the contract | Store `initiallyChecked` and verify `isChecked()` |
| Factory checks the theme inside each `create...` method | Family selection is duplicated; the factory no longer represents one fixed family | Choose the concrete factory upfront; each factory belongs to one family |
| Product interface exposes Dark-specific colors or APIs | Other families cannot cleanly implement the contract | Keep theme details inside concrete products or private factory configuration |
| Factory returns `null` on invalid input | Clients easily hit `NullPointerException` elsewhere | Choose clear, consistent input/error validation rules |
| Different places use inconsistent Dark colors | The product family lacks a unified style | Consider sharing immutable theme tokens within the same family |

## 11. Extending to another theme without modifying the client

With the existing interfaces, we can add another concrete factory such as `LightGUIFactory implements GUIFactory`, along with `LightButton implements Button` and `LightCheckbox implements Checkbox`. Then `SettingsScreen` continues using the exact same API.

Conceptual example (not a standalone runnable program):

```java
// Assume LightButton and LightCheckbox implement
// the two corresponding product interfaces.
final class LightGUIFactory implements GUIFactory {
    @Override
    public Button createButton(String label) {
        return new LightButton(label);
    }

    @Override
    public Checkbox createCheckbox(
            String label, boolean initiallyChecked) {
        return new LightCheckbox(label, initiallyChecked);
    }
}
```

At the composition root, select **one** concrete factory to supply to the entire client:

```java
// Illustrates when both LightGUIFactory and DarkGUIFactory exist:
GUIFactory factory = useDarkTheme
        ? new DarkGUIFactory()
        : new LightGUIFactory();

SettingsScreen screen = new SettingsScreen(factory);
screen.show();
```

The main benefit of Abstract Factory becomes clear only when **replacing an entire product family** without changing creation calls or usage logic in the client. Implementing only Dark is the step of building one concrete factory; adding another family using the same abstractions demonstrates the pattern's extensibility.

## 12. Lifecycle, thread safety, and resource considerations

In the example:

- `createButton` creates a new `DarkButton` on every call.
- `createCheckbox` creates a new `DarkCheckbox` on every call.
- `DarkButton` holds immutable data; `DarkCheckbox` holds mutable state **per instance**.
- `DarkGUIFactory` holds no external resources, so there is no `close()` step in the sample.

These are **choices of this implementation**, not mandatory rules for every Abstract Factory.

If you want to **cache products**, only cache types that are safe to share (usually immutable) and clearly define the cache key, scope, lifetime, and invalidation policy. Do not cache mutable checkboxes by label if multiple screens need independent state.

If a concrete product holds resources that must be closed (such as image handles), clarify who owns and closes those resources; a shared/cached product must not be closed arbitrarily by one client while other clients still use it. If multiple threads access the same `DarkCheckbox`, the `checked` field in this example is **not synchronized**; this object is designed for typical single-thread ownership/access contexts. Synchronization mechanisms or another state model must be added if shared across threads.

In real GUI applications, always follow the toolkit's UI thread rules; the string-rendering sample here does not replace those rules.

## 13. Self-practice exercises

**Exercise 1 — Add Button behavior.** The client needs to know whether a button is enabled. Which method would you add to `Button`, and how would you implement it in `DarkButton`? Be careful not to include any theme name in the method signature.

**Exercise 2 — Verify new instance creation.** Write code that calls `createCheckbox("A", false)` twice, modifies the first object, and verifies that the second object remains `false`. Explain why caching checkboxes by label is inappropriate in this context.

**Exercise 3 — HighContrast family.** Create `HighContrastButton`, `HighContrastCheckbox`, and `HighContrastGUIFactory` conforming to the three existing interfaces. Verify that `SettingsScreen` requires no logic changes to use the new factory.

**Exercise 4 — Detect a cross-family mismatch.** A `DarkGUIFactory` returns `DarkButton` and `LightCheckbox`. Explain why Java can still compile it and how to write a test that catches the error at the business-requirement level.

<details>
<summary>Evaluation hints</summary>

- **Exercise 1:** Add a contract like `boolean isEnabled()` to `Button`, and implement it consistently across concrete buttons. If choosing mutable state, consider adding `setEnabled(boolean)` and clearly specifying its semantics.
- **Exercise 2:** Two calls must return independent objects under **this example's instantiation policy**; updating the first object does not affect the second.
- **Exercise 3:** Add three new concrete types and swap the factory at the composition root; `GUIFactory`, `Button`, `Checkbox`, and `SettingsScreen` can stay unchanged.
- **Exercise 4:** `LightCheckbox` still implements `Checkbox`, so it satisfies the return type. You must test family compatibility—for example, via rendering attributes or Dark-specific contract tests.

</details>

### Completion checklist

- [ ] `DarkButton implements Button`, rendering according to the Dark family convention.
- [ ] `DarkCheckbox implements Checkbox`, reading/writing state accurately.
- [ ] `DarkGUIFactory implements GUIFactory` and implements both methods.
- [ ] The factory returns `Button` and `Checkbox` via abstractions.
- [ ] Both products created by the factory belong to the Dark family.
- [ ] The client knows only the interfaces, without casting or directly instantiating concrete products.
- [ ] Invalid arguments are handled according to a clear convention.
- [ ] Two newly created checkboxes have independent state.
- [ ] Can be swapped with a concrete factory from another family without modifying the client.

**Remember:** `DarkButton` and `DarkCheckbox` implement **two AbstractProduct types**, while `DarkGUIFactory` implements **AbstractFactory** to create **a consistent Dark family**. The client depends on `GUIFactory`, `Button`, and `Checkbox`; concrete class details, Dark styling, and instantiation live inside the concrete factory and concrete products. This lays the groundwork for adding other UI families while keeping product-consuming code unchanged.
