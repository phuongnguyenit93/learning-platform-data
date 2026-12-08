# Adding the HighContrast Family and Recording Change Points in the Program

## 1. Practice Objective

This exercise belongs to the **Practice Exercises** chapter of the **Abstract Factory** topic in *Creational Design Patterns*. You will start from a program with two UI **product families**, **Light** and **Dark**, and then add a third family, **HighContrast**.

The goal is not merely to make the program display one more theme. You must **accurately record which places require new code versus modifications** when extending along the *product family* axis, while checking whether the client remains independent of concrete products.

By the end of the exercise, you should have:

- A `HighContrastUiFactory` that creates both `HighContrastButton` and `HighContrastCheckbox`.
- A `high-contrast` theme selection command that runs without changing `PreferencesScreen` logic.
- A **before/after** table of the number of interfaces, concrete products, and concrete factories.
- A log of **change points**, clearly separating *new additions* from *edits to existing code*.
- Verification results for all three families: Light, Dark, and HighContrast.

**Scope:** The exercise uses Java 17+ and prints simulated UI strings so you can focus on architecture. The name “HighContrast” in this example only represents a new product family; **it does not prove that a real UI meets contrast or accessibility standards**.

## 2. Analyzing the Problem Before Writing Code

The initial system has **two product types**:

1. `Button`: a button with a label that can render to a string.
2. `Checkbox`: a checkbox with a state that can render to a string.

And it has **two product families**:

- **Light**: `LightButton` + `LightCheckbox`, created by `LightUiFactory`.
- **Dark**: `DarkButton` + `DarkCheckbox`, created by `DarkUiFactory`.

Current matrix:

| Product Type ↓ / Family → | Light | Dark |
|---|---|---|
| Button | `LightButton` | `DarkButton` |
| Checkbox | `LightCheckbox` | `DarkCheckbox` |

After extension, the desired matrix is:

| Product Type ↓ / Family → | Light | Dark | HighContrast |
|---|---|---|---|
| Button | `LightButton` | `DarkButton` | **`HighContrastButton`** |
| Checkbox | `LightCheckbox` | `DarkCheckbox` | **`HighContrastCheckbox`** |

The key point is **adding one column** in the matrix—a new product family—**without adding a new product type**. Therefore, `Button`, `Checkbox`, and `UiFactory` can keep their contracts unchanged if they were designed properly.

### Desired Collaboration Diagram

```mermaid
flowchart TD
    U["User selects theme"]
    R["Configuration point / Composition root"]
    C["PreferencesScreen (Client)"]
    AF["UiFactory"]
    L["LightUiFactory"]
    D["DarkUiFactory"]
    H["HighContrastUiFactory"]
    BP["Button"]
    CP["Checkbox"]

    U --> R
    R -->|"selects one factory"| C
    C -->|"depends on"| AF
    L -. "implements" .-> AF
    D -. "implements" .-> AF
    H -. "implements" .-> AF
    AF -->|"createButton()"| BP
    AF -->|"createCheckbox()"| CP
```

`HighContrastUiFactory` must return two concrete products of the **same HighContrast family**. Family selection lives in `Demo.main`; `PreferencesScreen` only knows `UiFactory`, `Button`, and `Checkbox`.

## 3. Initial Source Code: Supporting Only Light and Dark

So that the exercise can run standalone, the entire initial example is placed in a single file **`Demo.java`**. In a real project, you may place each type in its own file; counting **logical change points** versus **physical file counts** will be distinguished later.

Create `Demo.java` with the following code:

```java
// Demo.java — initial version, Java 17+

// Abstract products
interface Button {
    String render();
}

interface Checkbox {
    String render();
}

// Abstract factory
interface UiFactory {
    Button createButton(String label);
    Checkbox createCheckbox(boolean checked);
}

// Concrete products: Light family
record LightButton(String label) implements Button {
    @Override
    public String render() {
        return "Light button: " + label;
    }
}

record LightCheckbox(boolean checked) implements Checkbox {
    @Override
    public String render() {
        return "Light checkbox: " + (checked ? "checked" : "unchecked");
    }
}

// Concrete products: Dark family
record DarkButton(String label) implements Button {
    @Override
    public String render() {
        return "Dark button: " + label;
    }
}

record DarkCheckbox(boolean checked) implements Checkbox {
    @Override
    public String render() {
        return "Dark checkbox: " + (checked ? "checked" : "unchecked");
    }
}

// Concrete factories
final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new LightButton(label);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new LightCheckbox(checked);
    }
}

final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new DarkButton(label);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new DarkCheckbox(checked);
    }
}

// Client knows only interfaces, not Light/Dark.
final class PreferencesScreen {
    private final UiFactory factory;

    PreferencesScreen(UiFactory factory) {
        this.factory = factory;
    }

    void show() {
        Button save = factory.createButton("Save");
        Checkbox notifications = factory.createCheckbox(true);
        System.out.println(save.render());
        System.out.println(notifications.render());
    }
}

// Composition root: decides the product family.
public class Demo {
    public static void main(String[] args) {
        String theme = args.length == 0 ? "light" : args[0];

        UiFactory factory = switch (theme) {
            case "light" -> new LightUiFactory();
            case "dark" -> new DarkUiFactory();
            default -> throw new IllegalArgumentException(
                    "Unknown theme: " + theme);
        };

        new PreferencesScreen(factory).show();
    }
}
```

Compile and run in the folder containing `Demo.java`:

```powershell
javac -encoding UTF-8 Demo.java
java Demo light
java Demo dark
```

Outputs respectively:

```text
Light button: Save
Light checkbox: checked
```

```text
Dark button: Save
Dark checkbox: checked
```

Before editing, confirm that `java Demo high-contrast` is rejected with an unknown theme message. This is the **expected behavior of the initial version** and serves as the baseline for comparison after completing the exercise.

### Why Is the Initial Design Suitable for Extension?

- `UiFactory` returns the **product interfaces** `Button` and `Checkbox`.
- Each concrete factory chooses both concrete products from one family.
- `PreferencesScreen` calls `render()` on received products without checking `instanceof` or concrete class names.
- `Demo.main` is the single place deciding which family to use.

Thanks to this, when adding HighContrast, we expect only to write new implementations and update the **factory selection point**.

## 4. Practice Tasks

Perform the four steps below **before looking at the reference solution**. For each step, note whether it is **adding a new type** or **editing an existing location**.

### Step 1 — Add Concrete Product `HighContrastButton`

Create a `record` or `class` implementing `Button`. It needs to:

- Accept a `label` parameter and preserve the button's label meaning.
- Implement `render()` in the format `HighContrast button: <label>`.
- Require no signature changes to `Button`.

For example, with label `"Save"`, the output should be:

```text
HighContrast button: Save
```

### Step 2 — Add Concrete Product `HighContrastCheckbox`

Create a `record` or `class` implementing `Checkbox`. It needs to:

- Accept a `boolean checked` value.
- Return `HighContrast checkbox: checked` if `true`.
- Return `HighContrast checkbox: unchecked` if `false`.
- Make no changes to `Checkbox`.

Checkpoint: the two new concrete products both represent one HighContrast family; do not mix `DarkCheckbox` into the HighContrast factory just to make the program compile.

### Step 3 — Add `HighContrastUiFactory`

Create a class `final class HighContrastUiFactory implements UiFactory`, fully implementing:

```java
Button createButton(String label);
Checkbox createCheckbox(boolean checked);
```

The first method returns a `HighContrastButton`, and the second returns a `HighContrastCheckbox`. Do not modify method signatures or add a `theme` parameter to `UiFactory`.

### Step 4 — Add an Option at the Factory Selection Point

Open `Demo.main` and add a branch for `"high-contrast"` to the existing `switch`. That branch must select `HighContrastUiFactory`, then pass the factory into `PreferencesScreen` just like the other two branches.

**Do not modify `PreferencesScreen`** to add `if (theme.equals("high-contrast"))` or `new HighContrastButton(...)`. If you feel forced to do so, review the design: the client is depending on concrete products or family selection logic.

## 5. Change-Point Self-Tracking Table

Copy and fill in the table below as you practice. A **logical change point** is a location with a distinct responsibility that must be added or modified; it is not synonymous with one line of code, one commit, or one file.

| Location/Type | New or Edited? | Action Taken | Done? |
|---|---|---|---|
| `HighContrastButton` | New | Implement `Button` and `render()` | ☐ |
| `HighContrastCheckbox` | New | Implement `Checkbox` and `render()` | ☐ |
| `HighContrastUiFactory` | New | Supply both HighContrast products | ☐ |
| `Demo.main` — `switch` branch | Edit existing location | Add `"high-contrast"` option | ☐ |
| `Button` | Expected unchanged | Contract already suffices for the new product | ☐ |
| `Checkbox` | Expected unchanged | Contract already suffices for the new product | ☐ |
| `UiFactory` | Expected unchanged | Both creation methods already suffice | ☐ |
| `PreferencesScreen` | Expected unchanged | Client depends only on abstractions | ☐ |
| `LightUiFactory` / `DarkUiFactory` | Expected unchanged | No need to edit working families | ☐ |

Record your own three numbers as well:

- **Number of new types added**: ______
- **Number of existing code locations modified**: ______
- **Total logical change points**: ______

If you place each class in its own separate file, also record **number of new files** and **number of existing files modified** to avoid confusing file counts with type/logical-location counts.

## 6. Reference Solution

This section provides a **minimal, runnable** solution. You may use different class names as long as the contract is satisfied and the product family stays consistent.

### 6.1. Adding the Three HighContrast Types

Insert the definitions below into `Demo.java` outside the existing classes (for example, after `DarkUiFactory`):

```java
record HighContrastButton(String label) implements Button {
    @Override
    public String render() {
        return "HighContrast button: " + label;
    }
}

record HighContrastCheckbox(boolean checked) implements Checkbox {
    @Override
    public String render() {
        return "HighContrast checkbox: "
                + (checked ? "checked" : "unchecked");
    }
}

final class HighContrastUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new HighContrastButton(label);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new HighContrastCheckbox(checked);
    }
}
```

These are **three new types**: two concrete products and one concrete factory. In the single-file example, they are three new code blocks within the same `Demo.java`.

### 6.2. Editing Exactly One Existing Location

Replace the **`switch` expression** in `Demo.main` with:

```java
UiFactory factory = switch (theme) {
    case "light" -> new LightUiFactory();
    case "dark" -> new DarkUiFactory();
    case "high-contrast" -> new HighContrastUiFactory();
    default -> throw new IllegalArgumentException(
            "Unknown theme: " + theme);
};
```

Compared to the initial version, the meaningful change is **adding one `case` branch**. That is **one existing location modified**: the composition root. `PreferencesScreen`, `UiFactory`, `Button`, `Checkbox`, `LightUiFactory`, and `DarkUiFactory` remain untouched.

### 6.3. Recompiling and Comparing Results

```powershell
javac -encoding UTF-8 Demo.java
java Demo high-contrast
java Demo light
java Demo dark
```

Expected output for `java Demo high-contrast`:

```text
HighContrast button: Save
HighContrast checkbox: checked
```

Both existing commands must still produce the exact Light and Dark outputs as before. If the HighContrast button displays properly while the checkbox still has the `Dark` prefix, the code may still be valid in terms of **return type**, yet the factory created a product from a **different family**.

### 6.4. Verifying the Unchecked State

The sample application in `PreferencesScreen` always creates the checkbox with `true`. To test the `false` branch without modifying the client, you can add a small temporary verification snippet at a check point or inside a test:

```java
UiFactory factory = new HighContrastUiFactory();
String unchecked = factory.createCheckbox(false).render();
if (!"HighContrast checkbox: unchecked".equals(unchecked)) {
    throw new AssertionError("Wrong HighContrast checkbox");
}
```

The snippet above is **additional verification code** and is not required for the main program to run. If you promote it to a formal test, record it under the **testing cost** column rather than mixing it up with the **four main code change points**.

## 7. Change-Count Answer Key

Given the baseline and reference solution above:

| Item | Before | After | Delta |
|---|---:|---:|---:|
| Number of product families \(F\) | 2 | 3 | +1 |
| Number of product types \(P\) | 2 | 2 | 0 |
| Product interfaces | 2 | 2 | 0 |
| Abstract factory interfaces | 1 | 1 | 0 |
| Concrete product classes | 4 | 6 | **+2** |
| Concrete factory classes | 2 | 3 | **+1** |
| **Total direct pattern types** | **9** | **12** | **+3** |
| Existing code locations requiring edits | — | `Demo.main` | **1** |

**Change-point log answer key:**

- **3 new types added:** `HighContrastButton`, `HighContrastCheckbox`, and `HighContrastUiFactory`.
- **1 existing code location edited:** the factory selection branch in `Demo.main`.
- **4 main logical change points total:** 3 type additions + 1 edit.

Keep **“+3 types”** clearly separate from **“4 change points”**. The three new types are three structural elements added. The `switch` branch does not introduce a new type, yet it is still an integration point that must be edited.

### Why Does the Formula Yield Exactly Three New Types?

With \(F\) families and \(P\) product types, the standard model (one class per matrix cell) has:

\[
T(F,P)=(F+1)(P+1)
\]

This exercise goes from \(F=2,P=2\) to \(F=3,P=2\):

\[
T(2,2)=3\times3=9,\qquad T(3,2)=4\times3=12
\]

Therefore:

\[
\Delta T=12-9=P+1=2+1=\boxed{3}
\]

This is the number of **new types to add**, not the total number of edits across the entire application. Factory selection, dependency injection configuration, tests, and documentation can raise the overall change cost.

### Physical File Count Differs from Logical Point Count

Because the example places all types in **one `Demo.java`**, in terms of files:

- **New Java files:** 0.
- **Modified Java files:** 1 (`Demo.java`).
- **Additional Java types declared:** 3.
- **Integration locations edited:** 1.

If you follow the common convention of **one public/top-level class per file**, there may be **3 new Java files** (`HighContrastButton.java`, `HighContrastCheckbox.java`, `HighContrastUiFactory.java`) and **1 existing file edited** (`Demo.java` or the factory configuration location). Both layouts represent the **same architectural change**, even though the file counts differ.

In a system using a DI container, the edit at the composition root might be updating factory registration, a theme selection map, or a registry instead of a `switch` branch. Record the **actual** integration points rather than assuming every system has exactly four points.

## 8. Checking Correctness, Not Just Class Counts

The exercise is behaviorally complete when the following hold:

| Criterion | How to Observe |
|---|---|
| Runs with HighContrast | `java Demo high-contrast` outputs the two corresponding HighContrast lines |
| Does not break Light/Dark | `java Demo light` and `java Demo dark` still produce the original outputs |
| Correct product types | `HighContrastButton implements Button` and `HighContrastCheckbox implements Checkbox` |
| Correct product family | `HighContrastUiFactory` does not create `LightButton` or `DarkCheckbox` |
| Client independent of implementations | `PreferencesScreen` has no theme branches, `instanceof`, or casts |
| Stable factory interface | `UiFactory` still has only `createButton` and `createCheckbox` |
| State testing | Both `true` and `false` checkboxes render properly |
| Clear change log | Distinguishes **3 new types**, **1 edited location**, and any extra test changes |

You can use the following simple contract check in a test class or standalone runner method:

```java
static void verify(UiFactory factory, String family) {
    Button button = factory.createButton("OK");
    Checkbox checked = factory.createCheckbox(true);
    Checkbox unchecked = factory.createCheckbox(false);

    if (!button.render().equals(family + " button: OK")) {
        throw new AssertionError("Wrong button family");
    }
    if (!checked.render().equals(family + " checkbox: checked")) {
        throw new AssertionError("Wrong checked checkbox");
    }
    if (!unchecked.render().equals(family + " checkbox: unchecked")) {
        throw new AssertionError("Wrong unchecked checkbox");
    }
}

// Run cases:
// verify(new LightUiFactory(), "Light");
// verify(new DarkUiFactory(), "Dark");
// verify(new HighContrastUiFactory(), "HighContrast");
```

This checks **the practice exercise's output strings**. In real UI products, theme verification typically relies on style configuration, color tokens, behavior, and accessibility requirements—not just string prefix checks.

## 9. Common Pitfalls When Adding HighContrast

### Pitfall 1 — Adding More Conditionals into the Client

```java
// Improper approach when practicing Abstract Factory:
if ("high-contrast".equals(theme)) {
    System.out.println(new HighContrastButton("Save").render());
}
```

Now the client must know class names and how to instantiate products for each family. When another theme is added, branches in the client keep growing. Keep selection logic at the composition root and pass `UiFactory` to the client.

### Pitfall 2 — Changing the Factory Interface to Return Concrete Classes

```java
// Do not narrow the shared contract to HighContrast's specific product type:
interface BadUiFactory {
    HighContrastButton createButton(String label);
}
```

Then the Light and Dark factories can no longer be substituted under the same intended abstraction. The factory interface must return `Button` and `Checkbox`.

### Pitfall 3 — Adding Only One Product of the New Family

`HighContrastUiFactory` creating `HighContrastButton` while reusing `DarkCheckbox` might compile if both implement the right product interfaces. However, it violates the goal of producing a **compatible product family**. The exercise requires both products to belong to HighContrast.

### Pitfall 4 — Counting Every Edited Line as a “Point”

Adding 20 lines to declare `HighContrastUiFactory` does not mean “20 design points.” When evaluating **structural impact**, count each new type and each existing logical location that had to change. If you want to measure **code volume**, also use metrics like lines added/removed, file count, or test complexity; do not conflate them.

### Pitfall 5 — Concluding Abstract Factory Has Zero Cost

Adding a family looks clean because the client stays untouched, yet it still requires:

- Implementing all new products in the family.
- Registering and providing selection for the new factory.
- Testing both factory methods and cross-product compatibility.
- Updating documentation or theme-selection UI if a real product requires it.

The pattern **localizes impact**, rather than eliminating implementation and testing work.

## 10. Advanced: Predicting the Impact of the Next Extension

Once you have three families (Light, Dark, HighContrast) and two types (Button, Checkbox), try answering:

**Question A.** If you add a `Solarized` family, how many new types does the standard model add?

**Question B.** If instead of adding a family, you add a **`TextField` product type**, how many new types are needed, and which factories must be modified?

**Question C.** Why does `PreferencesScreen` stay untouched when adding the HighContrast family, yet may need changes if the screen wants to use `TextField`?

**Suggested answers:**

- **A:** \(P+1=2+1=3\) new types: one `SolarizedUiFactory` and two concrete products; the family registration/selection point may also need editing.
- **B:** \(F+1=3+1=4\) new types: one `TextField` interface and three concrete products, plus adding `createTextField()` to `UiFactory` and updating **all three concrete factories**. The type count grows by four, and the number of edits to existing code is larger.
- **C:** When adding a family, the contracts of the products the client already uses remain unchanged. When the client needs a **new product type**, the screen's usage logic adds interactions with `TextField`; that is a **new functional requirement**, not a flaw in Abstract Factory.

**Remember:** In this specific exercise, adding the HighContrast family results in **2 new concrete products, 1 new concrete factory, and 1 factory-selection edit**. Three new types come from the single-family extension formula; four change points come from directly counting edits in the sample program. The value of Abstract Factory is that `PreferencesScreen`, the product interfaces, and the existing concrete factories continue working through the established contract.
