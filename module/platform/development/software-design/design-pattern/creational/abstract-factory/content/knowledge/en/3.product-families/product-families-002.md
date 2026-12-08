# Building a Product Type and Variant Matrix to Define Factory Scope

When designing an **Abstract Factory**, the first question should not be "how many factory classes do we need?", but rather: **which types of objects need to collaborate, and across which variant families do they change?** A *product type × variant* matrix helps answer this question before writing any interfaces or concrete factories.

In the **Product Families** topic, the matrix serves as a design blueprint: each **row** is an abstract product type that the client needs; each **column** is a variant or family that can be consistently selected; each **cell** is a concrete implementation of that product type for the corresponding variant. From the columns of the matrix, we identify concrete factories; from the rows, we identify the creation methods of the abstract factory.

## 1. Understanding the three concepts before building the matrix

| Concept | Question to Answer | UI Example |
| --- | --- | --- |
| **Product type** | Which object roles does the client need? | `Button`, `Dialog`, `Checkbox` |
| **Variant** | What implementations exist for the same role? | `LightButton`, `DarkButton` are two variants of `Button` |
| **Product family** | Which combination of variants is designed to work together? | The `LightButton`, `LightDialog`, `LightCheckbox` suite |

A **product type** is usually represented by an interface or abstract class. A **product family** is a set of implementations for **multiple product types** that adhere to a shared variant decision, such as UI theme, service provider, protocol, or deployment environment.

Therefore, "three Button classes" are only three variants of **one type**. To apply Abstract Factory meaningfully, you need to identify other **product types** that collaborate and are selected along the same variant axis. If there is only a single independent product type, Factory Method or a simple factory is usually sufficient.

## 2. Example: building a matrix for a UI component suite

Suppose an application displays a form. The form needs a confirmation button (`Button`), a dialog (`Dialog`), and a checkbox (`Checkbox`). Users can choose between the **Light** or **Dark** theme; all three components within the same form must follow the selected theme.

| Product Type ↓ / Family → | **Light** | **Dark** |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Dialog` | `LightDialog` | `DarkDialog` |
| `Checkbox` | `LightCheckbox` | `DarkCheckbox` |

Read the matrix by **row** to see the product interfaces and their corresponding implementations. Read by **column** to see a **complete product suite** that a concrete factory must provide.

From the table above, we can derive the design:

- **Abstract products:** `Button`, `Dialog`, `Checkbox`.
- **Abstract factory:** `UiFactory` with `createButton()`, `createDialog()`, `createCheckbox()`.
- **Concrete factories:** `LightUiFactory` and `DarkUiFactory`; each factory creates the exact three products in one column.
- **Client:** `FormScreen` receives a `UiFactory` and uses the products created by that factory.

```mermaid
flowchart TB
    Client[FormScreen] --> AF[UiFactory]
    AF --> M1[createButton]
    AF --> M2[createDialog]
    AF --> M3[createCheckbox]
    L[LightUiFactory] -. implements .-> AF
    D[DarkUiFactory] -. implements .-> AF
    L --> L1[LightButton]
    L --> L2[LightDialog]
    L --> L3[LightCheckbox]
    D --> D1[DarkButton]
    D --> D2[DarkDialog]
    D --> D3[DarkCheckbox]
```

Each concrete factory corresponds to **one column**, while the methods of `UiFactory` correspond to **the rows**. This is the easiest mapping rule to verify when translating requirements analysis into class structure.

## 3. Process for building the matrix from business requirements

### Step 1 — List the product types that the client actually uses together

Start from a concrete task, such as *displaying and confirming a form*. Record the object roles the task needs to create and the interactions among them:

| Role | Why is it needed? | Relationship with other products |
| --- | --- | --- |
| `Button` | Provides the confirmation action | May reside inside `Dialog` |
| `Dialog` | Displays messages and actions | Contains or invokes `Button` |
| `Checkbox` | Captures user selection | Must share a consistent look with the form |
| `AnalyticsClient` | Logs usage events | Independent of the UI theme |

`AnalyticsClient` may be used by the form, but it **does not need** to be inside `UiFactory`: switching Light ↔ Dark does not require changing how analytics is implemented. The matrix should contain product types that share a **meaningful variant axis**, not every dependency of the client.

### Step 2 — Identify the shared variant axis

Ask: "If a variant is chosen, which product types must change together?" In this example, the variant axis is **theme** (`Light`, `Dark`). The key point is that the same theme selection applies to `Button`, `Dialog`, and `Checkbox` within the scope of the form.

Attributes that vary independently—such as language (`vi`, `en`), access permissions, or window size—are **not necessarily** new columns. Combine them onto the same axis only when there is a real constraint requiring an entire product suite to be swapped per combination.

### Step 3 — Fill each cell with a concrete implementation

For each *(product type, variant)* pair, identify the concrete class or component and the conventions it must follow. Do not just invent class names: check whether each cell truly fulfills the role in that row.

If a cell does not yet have an implementation, explicitly mark it as **unsupported**. That is critical design information and should not be masked by arbitrarily borrowing a product from another family.

### Step 4 — Verify completeness and compatibility of each column

A column qualifies as a concrete factory candidate when it provides **all product types required by the factory contract** and those products collaborate properly. Check two aspects:

1. **Completeness:** Every method on the abstract factory has a valid implementation in this family.
2. **Consistency:** Products in the same column share the necessary conventions, such as theme, protocol, data format, API version, or session context.

A matrix filled with class names only shows **structural coverage**; behavioral compatibility still needs to be confirmed through contract design and testing.

### Step 5 — Choose the lifecycle scope and factory selection point

Determine when the client selects a column and the scope over which that choice must hold. For a themed form, the factory can be chosen when constructing a screen and then passed into `FormScreen`. Every component on the screen uses this factory to create same-family products.

The entire application does not have to use a single global singleton factory. Two windows can use two different themes, as long as **each window maintains a consistent factory choice across the scope of products that must collaborate**.

## 4. From matrix to Java code

The example below maps the three rows and two columns of the matrix directly into Java. To keep the focus on Abstract Factory, rendering behavior is simulated with `System.out.println`.

```java
public class ProductFamilyMatrixDemo {
    enum Theme { LIGHT, DARK }

    // Three rows of the matrix: three abstract product types.
    interface Button {
        Theme theme();
        void render();
    }

    interface Dialog {
        Theme theme();
        void open(Button action);
    }

    interface Checkbox {
        Theme theme();
        void render();
    }

    // Factory contract: one method per row.
    interface UiFactory {
        Button createButton();
        Dialog createDialog();
        Checkbox createCheckbox();
    }

    // Light column.
    static final class LightButton implements Button {
        public Theme theme() { return Theme.LIGHT; }
        public void render() { System.out.println("Button: Light"); }
    }

    static final class LightDialog implements Dialog {
        public Theme theme() { return Theme.LIGHT; }
        public void open(Button action) {
            requireSameTheme(theme(), action);
            System.out.println("Dialog: Light");
        }
    }

    static final class LightCheckbox implements Checkbox {
        public Theme theme() { return Theme.LIGHT; }
        public void render() { System.out.println("Checkbox: Light"); }
    }

    // Dark column.
    static final class DarkButton implements Button {
        public Theme theme() { return Theme.DARK; }
        public void render() { System.out.println("Button: Dark"); }
    }

    static final class DarkDialog implements Dialog {
        public Theme theme() { return Theme.DARK; }
        public void open(Button action) {
            requireSameTheme(theme(), action);
            System.out.println("Dialog: Dark");
        }
    }

    static final class DarkCheckbox implements Checkbox {
        public Theme theme() { return Theme.DARK; }
        public void render() { System.out.println("Checkbox: Dark"); }
    }

    // Each concrete factory implements a complete column.
    static final class LightUiFactory implements UiFactory {
        public Button createButton() { return new LightButton(); }
        public Dialog createDialog() { return new LightDialog(); }
        public Checkbox createCheckbox() { return new LightCheckbox(); }
    }

    static final class DarkUiFactory implements UiFactory {
        public Button createButton() { return new DarkButton(); }
        public Dialog createDialog() { return new DarkDialog(); }
        public Checkbox createCheckbox() { return new DarkCheckbox(); }
    }

    static void requireSameTheme(Theme expected, Button button) {
        if (button == null || button.theme() != expected) {
            throw new IllegalArgumentException("Button and Dialog have different themes");
        }
    }

    // Client only knows the abstract factory and abstract products.
    static final class FormScreen {
        private final UiFactory factory;

        FormScreen(UiFactory factory) {
            this.factory = factory;
        }

        void render() {
            Button confirm = factory.createButton();
            Dialog dialog = factory.createDialog();
            Checkbox acceptTerms = factory.createCheckbox();

            // Contract check for this example, in case of a buggy factory.
            if (confirm.theme() != acceptTerms.theme()
                    || dialog.theme() != acceptTerms.theme()) {
                throw new IllegalStateException("Factory created products from different families");
            }

            confirm.render();
            acceptTerms.render();
            dialog.open(confirm);
        }
    }

    public static void main(String[] args) {
        boolean dark = args.length > 0
                && "dark".equalsIgnoreCase(args[0]);
        UiFactory factory = dark
                ? new DarkUiFactory()
                : new LightUiFactory();

        new FormScreen(factory).render();
    }
}
```

Save the code to `ProductFamilyMatrixDemo.java`, compile, and run:

```bash
javac -encoding UTF-8 ProductFamilyMatrixDemo.java
java ProductFamilyMatrixDemo dark
```

Output for the Dark variant:

```text
Button: Dark
Checkbox: Dark
Dialog: Dark
```

To select Light, run `java ProductFamilyMatrixDemo`. Notably, `FormScreen` contains no `if` branches per product type. The Light or Dark decision is made **once** where `UiFactory` is created, and then all three products are obtained through the same factory interface.

## 5. Handling empty cells and uneven matrices

Suppose a new feature requires `Tooltip`, but currently only `LightTooltip` exists:

| Product Type ↓ / Family → | Light | Dark |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Dialog` | `LightDialog` | `DarkDialog` |
| `Checkbox` | `LightCheckbox` | `DarkCheckbox` |
| `Tooltip` | `LightTooltip` | **Unsupported** |

The matrix immediately reveals that **the new factory contract cannot yet be fully implemented for both families**. How to handle this depends on the requirements:

- If every Light and Dark screen **must have a Tooltip**, implement `DarkTooltip` according to the contract before adding `createTooltip()` to the shared `UiFactory`.
- If Tooltip is a feature that **only exists on a subset of screens**, consider placing it behind a separate capability interface or another factory with a narrower scope.
- If Tooltip is truly **theme-independent** and can behave the same across all screens, it does not need to go into `UiFactory`. An independent service or object can be injected separately.
- If a combination is **invalid by business rules**, explicitly represent support limits at the feature/variant selection layer rather than returning `null`, borrowing a product from another family, or throwing `UnsupportedOperationException` from a method that clients assume always works.

An empty cell does not always mean you should create another class. Sometimes it indicates that **the abstract factory boundary is too broad** and the rows do not genuinely belong to the same family.

## 6. When multiple variant axes exist, do not rush to multiply everything into one huge matrix

Suppose an application has two themes (`Light`, `Dark`), two languages (`vi`, `en`), and two platforms (`Desktop`, `Mobile`). Combining them all into a single product family could yield **2 × 2 × 2 = 8** configuration columns. As options grow, creating a factory for every combination explodes quickly.

Check whether the axes **genuinely need to vary together**:

| Axis of Change | Primary Impact | Suggested Scope |
| --- | --- | --- |
| Light/Dark theme | Colors and states of Button, Dialog, Checkbox | Theme-based `UiFactory` |
| vi/en language | Message copy and translations | Independent `Localization` service if not tied to UI structure |
| Desktop/Mobile platform | Layout, interaction, device capabilities | Platform components or separate factory if an entire platform-specific suite is needed |

**Create a factory per variant combination only** when the components of that combination are genuinely coupled and must be implemented, tested, and released as a unit. If the axes are independent, small abstractions can be composed at the composition layer. This keeps the matrix reflective of **real compatibility relationships**, avoiding a proliferation of concrete factories just to represent every permutation.

## 7. Using the matrix to decide Abstract Factory boundaries

Having a table with many rows and columns does not automatically mean you should use Abstract Factory. Before locking down the design, ask yourself the following questions:

| Check Question | Signal to Group into One Factory | Signal to Split Scope |
| --- | --- | --- |
| Are the product types **used or coordinated in the same task**? | Button, Dialog, and Checkbox together form a screen | Analytics operates independently of UI theme |
| Do they share the **same variant selection axis**? | All three switch between Light/Dark | One type varies by provider, another by language |
| Do you need to **select and swap the whole suite**? | Changing screen theme must switch all three types in sync | Each type is chosen independently without affecting others |
| Does every column have **complete valid implementations**? | Every factory method produces a compatible product | Some variants lack required products |
| Does the factory have a **clear lifecycle scope and configuration**? | One screen uses one theme configuration | A global factory has its config mutated while multiple screens use it |

Three design conclusions can be drawn from the matrix:

1. **Multiple rows, multiple columns, must swap together:** A classic candidate for Abstract Factory.
2. **One row, multiple columns:** May fit Factory Method or a simple factory better; there is no need to manage a family yet.
3. **Multiple rows, but independent variants or no collaboration needed:** Consider smaller factories or separate dependency injection per group.

## 8. Verifying the matrix after implementation

The matrix should serve as the basis for contract tests. For each **column**, create all products and verify that they share the same conventions, while exercising realistic collaboration flows. For each **row**, verify that variants adhere to the interface the client uses.

For the Java example above, you can add a check inside a test runner method of `ProductFamilyMatrixDemo`:

```java
UiFactory[] factories = {
    new LightUiFactory(),
    new DarkUiFactory()
};

for (UiFactory factory : factories) {
    Button button = factory.createButton();
    Dialog dialog = factory.createDialog();
    Checkbox checkbox = factory.createCheckbox();

    if (button.theme() != dialog.theme()
            || button.theme() != checkbox.theme()) {
        throw new AssertionError("A column contains products from different families");
    }

    dialog.open(button); // Verify a real interaction.
}
```

In a real system, checking the same `theme()` is only a simple example. Compatibility contracts may include protocol version, connection configuration, error semantics, object lifecycle, or access permissions. **Abstract Factory structures how consistent product suites are created, but it does not automatically prove every pair of products works properly** if concrete factories or their contracts are implemented incorrectly.

When adding a new row to the abstract factory, test **every column**; when adding a new column, test **every row**. This rule helps catch changes affecting multiple implementations before code reaches production.

## 9. Design exercise: payment integration matrix

A payment system needs to create **charge** and **refund** requests across two providers, A and B. Both operations must use the transaction format and reference identifiers of the same provider.

Sketch the matrix yourself:

| Product Type ↓ / Provider → | Provider A | Provider B |
| --- | --- | --- |
| `ChargeService` | `AChargeService` | `BChargeService` |
| `RefundService` | `ARefundService` | `BRefundService` |

From this, define `PaymentFactory` with two methods `createChargeService()` and `createRefundService()`, along with two implementations `ProviderAPaymentFactory` and `ProviderBPaymentFactory`. Note that each column may also need to share a **merchant account**, **sandbox/production environment**, and **transaction context**. Simply having the same provider name does not guarantee that two objects are operating on the same account or environment.

**Self-check question:** If you add a `NotificationSender` to email after payment, should you add `createNotificationSender()` to `PaymentFactory`? Usually not, if the system sends emails the same way regardless of payment provider. It does not share the same variant axis as the charge and refund processors; keep it as an independent dependency unless a real requirement forces it to vary per provider.

## Summary

To define the scope of an Abstract Factory, start from **the products that need to collaborate**, place them as **rows**, identify the **shared variant axis** as **columns**, and inspect each cell for feasibility and compatibility. An abstract factory has methods corresponding to the rows; each concrete factory is responsible for providing **one complete column**.

The matrix is a boundary-design tool: it reveals which products belong together, which are independent, which variants are missing, and at what scope the factory should be selected. When boundaries are right, clients can switch between families by swapping the factory without manually coordinating concrete implementation classes.
