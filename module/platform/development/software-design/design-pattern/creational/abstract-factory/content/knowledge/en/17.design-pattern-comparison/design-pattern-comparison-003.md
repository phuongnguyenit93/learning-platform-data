# Abstract Factory vs. Builder: Creating Product Families or Assembling a Complex Object

## 1. Two Creation Needs Often Confused

**Abstract Factory** and **Builder** both belong to *creational design patterns*, yet they answer two different design questions:

- **Abstract Factory:** "How does a client receive **related product types belonging to the same family** without knowing their concrete classes?"
- **Builder:** "How do we construct **one complex object** through clear steps or configuration options, avoiding a long list of constructor parameters?"

Suppose an application has two UI styles: **Windows** and **macOS**. A profile screen needs a `Button` and a `TextField` in the matching style. At the same time, the screen's `ProfileForm` object must be assembled from **a title, width, name input field, save button, and an optional cancel button**.

In this situation, there are **two axes of variation**:

| What varies | Example | Suitable design pattern |
| --- | --- | --- |
| **Component family** | `WindowsButton` + `WindowsTextField` or `MacButton` + `MacTextField` | **Abstract Factory** to provide same-family components |
| **Configuration and structure of a form** | Wide/narrow form, title, content, with/without cancel button | **Builder** to organize assembling a `ProfileForm` |

Using only one pattern for both needs can burden the code with extra conditionals, parameters, or inconsistent creation paths. To choose well, you need to understand **which object must vary**, **along which axis it varies**, and **who owns the instantiation**.

## 2. Abstract Factory: Selecting a Product Family

### 2.1. Structure and Responsibilities

In Abstract Factory, the client requests **product roles** through a shared contract:

```java
interface WidgetFactory {
    Button createButton(String label);
    TextField createTextField(String placeholder);
}
```

A `WindowsFactory` implements both methods to return classes from the Windows family; a `MacFactory` returns classes from the macOS family. The client receives a `WidgetFactory` and calls `createButton()` and `createTextField()` without checking the platform.

| Component | Responsibility |
| --- | --- |
| `WidgetFactory` (*AbstractFactory*) | Declares creation methods by **product role** |
| `WindowsFactory`, `MacFactory` (*ConcreteFactory*) | Decides the concrete classes and configuration belonging to **a specific family** |
| `Button`, `TextField` (*AbstractProduct*) | Defines the behaviors available to the client |
| `WindowsButton`, `MacTextField`, etc. (*ConcreteProduct*) | Provides behavior for each family |
| Client | Uses products via interfaces; does not depend on concrete constructors |

The core idea is that **both creation methods belong to the same family choice**. Swapping `WindowsFactory` for `MacFactory` swaps the entire set of products while keeping how the client uses them unchanged.

### 2.2. Benefits and Costs

Abstract Factory fits well when:

1. There are **multiple product roles** that must coordinate, such as `Button` and `TextField`.
2. There are **multiple families/variants** for those roles, such as Windows and macOS.
3. The client needs to **swap the whole family** through a single selection point instead of holding scattered creation branches.
4. The product roles remain relatively stable over time.

If **a new family** (`LinuxFactory`) is added, you can create the corresponding concrete products and a new concrete factory. However, if **a new role** (`Checkbox`) is added, you generally must add a method to `WidgetFactory` and update **every** concrete factory.

**Limitation to remember:** a `Button` return type does not by itself prove the created button is compatible with the neighboring `TextField`. Concrete factories must still implement the correct same-family mapping and be tested for consistency.

## 3. Builder: Assembling an Object Step by Step

### 3.1. Structure and Responsibilities

With Builder, the focus shifts to **how a complete object is constructed**. A `ProfileForm.Builder` might provide operations such as:

```java
ProfileForm form = new ProfileForm.Builder(factory)
        .title("Profile")
        .width(520)
        .namePlaceholder("Username")
        .saveLabel("Save")
        .addCancelButton()
        .build();
```

Calls like `title()`, `width()`, and `addCancelButton()` describe **the assembly options** for the object. The `build()` call validates the configuration and creates the complete `ProfileForm`. A Builder can hold temporary state, apply defaults, verify valid combinations, and produce an immutable result.

Builder is commonly useful when:

- An object has many parts or many parameters, especially optional ones.
- You need to support a **multi-step creation process** or configure different sets of options.
- You want to separate assembly and validation logic from the resulting object.
- You want to prevent creating an object missing required information.

The final object does not have to involve multiple subclasses or product families. A complex query specification, a multi-field message, or a document structure can all be built with Builder even if there is only **one result type**.

### 3.2. Builder Does Not Mean "Only One Result Class"

In the classic GoF sense, Builder can also **vary the internal representation** of a complex object—for example, using the same sequence of steps to produce different representations. In modern Java, we also commonly see a *fluent builder* returning a single object type with many configurations.

Therefore, **do not rigidly define Builder as creating only one class while Abstract Factory always creates many classes**. The key distinction is **the responsibility being abstracted**:

- Abstract Factory organizes **selecting and supplying related products by family**.
- Builder organizes **the construction process, steps, and configuration of a complex object**.

## 4. Comparison Table by Design Decision

| Criterion | Abstract Factory | Builder |
| --- | --- | --- |
| **Central question** | "Products from **which family** do we need?" | "How should this object be **assembled**?" |
| **What is abstracted** | A set of creation methods for **related product roles** | Construction **steps, parameters, and rules** |
| **Typical input** | A family/variant chosen from config or startup code | Options, parts, order, or data needed to build |
| **Typical output** | Distinct abstract products via methods like `createButton()` | The result of `build()`, usually a fully assembled object |
| **Compatibility control** | Groups products within one concrete factory; requires faithful implementation | Can validate assembly configuration; does not automatically guarantee cross-family compatibility of parts |
| **Natural extension point** | Adding a **product family** when roles are stable | Adding configuration options or assembly steps for the **target object** |
| **Typical cost** | Adding a new product role requires updating all concrete factories | Adding state, validation, or creation steps can bloat the Builder |
| **Signs of misuse** | Creating an entire hierarchy of interfaces and factories just to configure one object | Putting lots of `if (windows)`/`if (mac)` inside build steps to pick each concrete product manually |

An object with many parameters **does not automatically require Builder**: a well-named constructor or simple factory method might suffice. Likewise, having two implementations of `Button` **does not automatically require Abstract Factory**: the pattern is valuable when managing **product families with multiple related roles**.

## 5. Three Typical Selection Scenarios

### Scenario A: Multiple Product Families, Each Product Simple to Create

An application supports two UI systems. A screen area needs a `Button` and a `TextField` in the same style. Each component's constructor might take only a label, yet **selecting the right pair together** is the challenge.

**Choose Abstract Factory:** `WindowsFactory` and `MacFactory` implement `WidgetFactory`. No Builder is needed if the client just retrieves the components and uses them directly without assembling a complex composite object.

### Scenario B: One Complexly Configured Object, No Multiple Families

An application builds a `ReportRequest` with start/end times, filters, export columns, sort order, and a result limit. The goal is to build **one valid request from many options**, not to swap a `Button`/`TextField`/... family for another family.

**Choose Builder:** `ReportRequest.Builder` collects options, validates the time range, and returns a `ReportRequest`. Adding Abstract Factory just to build a report request would increase class count without solving any additional problem.

### Scenario C: Both Multiple Families and an Object Requiring Assembly

An application constructs `ProfileForm` from `TextField`, `Button`, and layout properties. It must support both Windows and macOS, while also having many assembly options.

**Combine both:**

1. Choose **one** `WidgetFactory` for the form at startup.
2. Pass that factory into `ProfileForm.Builder`.
3. Builder collects `title`, `width`, labels, and the optional cancel button.
4. When `build()` is called, Builder uses **the same factory** to create the components and assembles them into `ProfileForm`.

**Abstract Factory decides the source and family of components; Builder decides how to assemble them into a form.** The two responsibilities complement each other without being mutually exclusive.

```mermaid
flowchart TD
    A["Startup code: pick platform"] --> B{"UI family?"}
    B -->|Windows| C["WindowsFactory"]
    B -->|macOS| D["MacFactory"]
    C --> E["ProfileForm.Builder"]
    D --> E
    F["Title, dimensions, options"] --> E
    E -->|"build() calls create...() on the same factory"| G["Same-family Buttons/TextFields"]
    G --> H["Complete ProfileForm"]
```

## 6. Complete Java Example: Abstract Factory Supplies Components, Builder Assembles the Form

The following example uses pure Java classes with no GUI framework dependency. The `describe()` method formats the UI as a string for easy execution. In a real application, you can replace them with actual widgets and layouts.

```java
// Save as AbstractFactoryBuilderDemo.java
import java.util.Objects;

public class AbstractFactoryBuilderDemo {

    // Two AbstractProducts: how the client interacts with components.
    interface Button {
        String describe();
    }

    interface TextField {
        String describe();
    }

    // AbstractFactory: product roles that must be supplied.
    interface WidgetFactory {
        Button createButton(String label);
        TextField createTextField(String placeholder);
    }

    // ConcreteProducts belonging to the Windows family.
    static final class WindowsButton implements Button {
        private final String label;

        WindowsButton(String label) {
            this.label = label;
        }

        public String describe() {
            return "WindowsButton(" + label + ")";
        }
    }

    static final class WindowsTextField implements TextField {
        private final String placeholder;

        WindowsTextField(String placeholder) {
            this.placeholder = placeholder;
        }

        public String describe() {
            return "WindowsTextField(" + placeholder + ")";
        }
    }

    // ConcreteProducts belonging to the macOS family.
    static final class MacButton implements Button {
        private final String label;

        MacButton(String label) {
            this.label = label;
        }

        public String describe() {
            return "MacButton(" + label + ")";
        }
    }

    static final class MacTextField implements TextField {
        private final String placeholder;

        MacTextField(String placeholder) {
            this.placeholder = placeholder;
        }

        public String describe() {
            return "MacTextField(" + placeholder + ")";
        }
    }

    // ConcreteFactory: selects products belonging to the same family.
    static final class WindowsFactory implements WidgetFactory {
        public Button createButton(String label) {
            return new WindowsButton(label);
        }

        public TextField createTextField(String placeholder) {
            return new WindowsTextField(placeholder);
        }
    }

    static final class MacFactory implements WidgetFactory {
        public Button createButton(String label) {
            return new MacButton(label);
        }

        public TextField createTextField(String placeholder) {
            return new MacTextField(placeholder);
        }
    }

    // Complex object to assemble: ProfileForm.
    static final class ProfileForm {
        private final String title;
        private final int width;
        private final TextField nameField;
        private final Button saveButton;
        private final Button cancelButton; // may be null if not requested

        private ProfileForm(String title, int width, TextField nameField,
                            Button saveButton, Button cancelButton) {
            this.title = title;
            this.width = width;
            this.nameField = nameField;
            this.saveButton = saveButton;
            this.cancelButton = cancelButton;
        }

        String describe() {
            String result = title + " [width=" + width + "]"
                    + "\n  " + nameField.describe()
                    + "\n  " + saveButton.describe();

            if (cancelButton != null) {
                result += "\n  " + cancelButton.describe();
            }
            return result;
        }

        // Builder: holds assembly choices and builds the complete form.
        static final class Builder {
            private final WidgetFactory factory;
            private String title;
            private int width = 400;
            private String namePlaceholder = "Name";
            private String saveLabel = "Save";
            private boolean includeCancelButton;

            Builder(WidgetFactory factory) {
                this.factory = Objects.requireNonNull(factory, "factory");
            }

            Builder title(String title) {
                this.title = title;
                return this;
            }

            Builder width(int width) {
                this.width = width;
                return this;
            }

            Builder namePlaceholder(String placeholder) {
                this.namePlaceholder = placeholder;
                return this;
            }

            Builder saveLabel(String label) {
                this.saveLabel = label;
                return this;
            }

            Builder addCancelButton() {
                this.includeCancelButton = true;
                return this;
            }

            ProfileForm build() {
                if (title == null || title.trim().isEmpty()) {
                    throw new IllegalStateException("Form title is required");
                }
                if (width < 240) {
                    throw new IllegalStateException("Form width must be >= 240");
                }

                // Every component of one form comes from the SAME factory.
                TextField field = factory.createTextField(namePlaceholder);
                Button save = factory.createButton(saveLabel);
                Button cancel = includeCancelButton
                        ? factory.createButton("Cancel")
                        : null;

                return new ProfileForm(title, width, field, save, cancel);
            }
        }
    }

    // Assembly recipe independent of Windows/macOS.
    static ProfileForm createForm(
            WidgetFactory factory, int width, boolean withCancel) {
        ProfileForm.Builder builder = new ProfileForm.Builder(factory)
                .title("Profile")
                .width(width)
                .namePlaceholder("Username")
                .saveLabel("Save");

        if (withCancel) {
            builder.addCancelButton();
        }
        return builder.build();
    }

    public static void main(String[] args) {
        System.out.println(
                createForm(new WindowsFactory(), 520, true).describe());
        System.out.println(
                createForm(new MacFactory(), 360, false).describe());
    }
}
```

Compile and run:

```bash
javac AbstractFactoryBuilderDemo.java
java AbstractFactoryBuilderDemo
```

Expected output:

```text
Profile [width=520]
  WindowsTextField(Username)
  WindowsButton(Save)
  WindowsButton(Cancel)
Profile [width=360]
  MacTextField(Username)
  MacButton(Save)
```

### Responsibility Analysis from the Example

- `WidgetFactory` defines **product roles**, not form width, title, or how many buttons appear on the form.
- `WindowsFactory` and `MacFactory` perform **concrete product selection**. The same `createButton("Save")` call creates different variants.
- `ProfileForm.Builder` handles **defaults, options, input validation, and assembly steps**; it contains no `if (windows)` or `new WindowsButton()`.
- `ProfileForm` stores the constructed structure. Its fields are `final`, so component references and form configuration cannot be reassigned after building in this example.
- `createForm(...)` is an assembly recipe usable with both families. Simply changing the factory object and configuration parameters produces two different forms.

**Important design point:** Builder uses **a fixed `WidgetFactory`** to create all components within a single `build()` call. If Builder called `new WindowsButton()` in one step and fetched `MacTextField` from elsewhere, combining the two patterns would still fail the same-family goal.

The example does not establish a type-system guarantee that products are always compatible; correct implementation of each concrete factory and integration testing remain essential.

## 7. When Requirements Change, Which Class Should Change?

| Requirement change | Primary change path | Reason |
| --- | --- | --- |
| Add **Linux** style with buttons and text fields | Create `LinuxButton`, `LinuxTextField`, `LinuxFactory`; add selection in startup code | Adding a new product **family** |
| Add a `Checkbox` role to forms | Add `Checkbox` and `createCheckbox()` to the factory contract; update concrete factories, then Builder can use it | Changing the **set of roles** supported by all families |
| Add a `helpText` field to the form | Add option and layout/assembly logic in Builder/`ProfileForm` | Changing the **result object's structure**, without necessarily adding a product role |
| Form gets an **optional cancel button** | Add `addCancelButton()` config method and build logic | Same `Button` role, just an extra assembly option |
| Change minimum width rule | Update validation in `build()` | Changing the **validity constraints for a form** |
| Change how `MacButton` is built | Edit `MacFactory` or `MacButton` | Changing **how one concrete product is created** |

Distinguish between **adding a new product role** and **creating more objects of an existing role**: a form having two buttons instead of one does not require adding a method to `WidgetFactory`; Builder simply calls `createButton()` multiple times.

## 8. Common Mistakes When Choosing Patterns

### 8.1. Using Abstract Factory Just to Replace a Many-Parameter Constructor

If the requirement is simply to build a `ReportRequest` with `startDate`, `endDate`, `filters`, and `sortOrder`, creating `ReportRequestFactoryA`/`ReportRequestFactoryB` with no related product families adds unnecessary complexity. Builder (or a simple constructor/factory method, if parameters are few) is usually more direct.

### 8.2. Using Builder as a Per-Step Family Selector

```java
// Sketch of a hard-to-maintain approach:
if (platform.equals("windows")) {
    builder.withButton(new WindowsButton("Save"));
} else {
    builder.withButton(new MacButton("Save"));
}
// Similar branches repeated for TextField, Checkbox, Menu...
```

Builder now has to know every concrete product; every new family forces edits across multiple build steps. If products need to stay in the same family, move that decision to **a concrete factory** and let Builder obtain components through interfaces.

### 8.3. Assuming Builder Automatically Guarantees Same-Family Products

Builder only manages the creation process as implemented by the programmer. If it exposes independent `withButton(WindowsButton)` and `withTextField(MacTextField)`, Builder can easily assemble an inconsistent form. You can reduce this risk by passing a factory into Builder, restricting direct product-injection paths, or validating compatibility at the build boundary.

### 8.4. Thinking Abstract Factory Must Also Own All Assembly Rules

There is no need to put `title()`, `width()`, and `withCancel()` into `WidgetFactory` if those parameters describe **how to assemble a form** rather than how to create individual widget types. Concrete factories should focus on supplying products of a family; Builder focuses on the composite object and its constraints.

### 8.5. Using Builder for an Overly Simple Object

For an immutable object with only a few required parameters and few options, a well-named constructor can be easier to read and maintain. Builder is a tool for **genuine complexity**, not a mandatory requirement for every object instantiation.

## 9. Quick Selection from a Problem Statement

```mermaid
flowchart TD
    A["What creation problem are we solving?"] --> B{"Need to swap an entire family<br/>of product roles?"}
    B -->|Yes| C["Consider Abstract Factory"]
    B -->|No| D["Do not use Abstract Factory just because there are multiple constructors"]
    C --> E{"Does the final object have many steps<br/>or assembly options?"}
    D --> E
    E -->|Yes| F["Consider Builder"]
    E -->|No| G["A simple constructor or creation method may suffice"]
    F --> H["If you also need families: Builder uses an Abstract Factory"]
```

Ask two independent questions when evaluating:

1. **Product variation axis:** Do we need to switch multiple related product types together consistently? If yes, Abstract Factory is a strong candidate.
2. **Assembly complexity axis:** Are there many steps, options, defaults, or invariants for a single final object? If yes, Builder is a strong candidate.

If both answers are "yes", combining the two patterns makes sense. If both are "no", you likely need neither pattern.

## 10. Check Your Understanding

**Scenario 1.** A report exporter supports PDF and HTML. For each format, the system needs a compatible `HeaderRenderer`, `BodyRenderer`, and `FooterRenderer`. Which pattern helps swap the whole set of renderers? **Abstract Factory**, because the renderers are multiple roles in a format-specific family.

**Scenario 2.** A report export request has only one `ExportJob` type, yet needs configuration for many filters, date ranges, date formats, and error policies. Which pattern helps construct `ExportJob` step by step? **Builder**, because the focus is assembling and validating one multi-option object.

**Scenario 3.** `ExportJob` needs multi-step assembly; at the same time, each export format has its own suite of renderers. How can this be structured? Use **Abstract Factory** to provide renderers per format, and **Builder** to assemble `ExportJob` using the chosen renderers. Verify that all renderers actually match the active format.

## Key Takeaway

**Abstract Factory manages swapping a product family; Builder manages assembling a complex object.** The distinguishing criterion is not just the number of classes or parameters, but the responsibility to abstract: **which same-variant products to choose** vs. **which steps and options construct the final result**. When both problems appear together, Builder can use a selected Abstract Factory to create consistent components and assemble them into the complete object.
