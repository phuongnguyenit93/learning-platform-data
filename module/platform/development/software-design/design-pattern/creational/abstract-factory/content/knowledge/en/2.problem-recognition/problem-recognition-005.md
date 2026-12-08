# Identifying Axes of Variation and Behavior That Must Remain Stable

## 1. Why must axes of variation be identified accurately before choosing Abstract Factory?

A common problem in software design is multiple code locations changing together whenever a new variant appears. For example, an application has a profile screen that runs under two UI modes:

- **Desktop:** buttons and text fields optimized for mouse and keyboard.
- **Touch:** buttons and text fields suited for touchscreens.

The screen needs two product roles: `Button` and `TextField`. If clients write `if (device == DESKTOP)` in multiple places to create each widget, adding a new UI mode can force editing duplicated conditionals and create the risk of pairing widgets from different modes.

The **Abstract Factory** design pattern solves this well when related products must be **selected from the same family**. However, not every change needs to become a new concrete factory. Input text, button labels, display language, or a configuration value can vary independently of the widget family.

To recognize the problem accurately, answer two questions:

1. **What changes together?** Those are the *axes of variation* and related configuration decisions.
2. **What should keep working under the same contract even when variants change?** That is the *stable behavior* clients should depend on.

Failing to find this boundary leads to two extremes: clients tightly coupled to concrete classes, or a system creating too many interfaces and factories for differences that only needed parameters.

## 2. Distinguishing product roles, product families, and axes of variation

### 2.1. A product role is the *type of capability* the client needs

In the profile screen, the client needs:

- `Button`: represents the save action.
- `TextField`: represents the name input field.

These two roles can be exposed via Java interfaces. They describe *what the client needs to do with the product*, without deciding how the product looks or which class builds it.

### 2.2. A product family is *a set of implementations of the same variant*

Each family has corresponding implementations for the roles:

| UI family | `Button` | `TextField` |
| --- | --- | --- |
| Desktop | `DesktopButton` | `DesktopTextField` |
| Touch | `TouchButton` | `TouchTextField` |

Reading the table by **row**: one row is **a product family** whose components are designed to work together. Reading by **column**: one column is **a product role** that every family must provide.

Thus, adding the **Kiosk family** typically requires adding `KioskButton`, `KioskTextField`, and `KioskFactory`; whereas adding the **Checkbox role** requires changing the factory contract and all existing families. These two kinds of changes are not the same.

### 2.3. A system also has other axes of variation

| Axis of variation | Example | Must it be an Abstract Factory family? |
| --- | --- | --- |
| **UI environment mode** | Desktop, Touch | **Possibly**, when multiple widget roles must switch together |
| **Product role** | Button, TextField, Checkbox | This is the *set of capabilities the factory provides*, not one family per role |
| **Display language** | Vietnamese, English | Usually localization data; no need to recreate the whole widget family |
| **Screen content** | Name, description, button label | Usually just data passed to products |
| **Color scheme** | Light, dark | Can be shared configuration; split into families only if differences demand separate compatible implementations |
| **Business policy** | Name validation rules, profile edit permissions | Usually belongs to domain service/strategy, independent of widget choice |
| **Resource lifecycle** | Create new, borrow from pool, shared instance | A resource creation and ownership policy; define separately by context |

Do not collapse every axis of variation into a single enum like `DESKTOP_VI_DARK`, `DESKTOP_EN_DARK`, `TOUCH_VI_LIGHT` when those axes can combine independently. Doing so easily causes the number of concrete factories to grow as the product of the options.

For example, 2 environments, 2 languages, and 2 color modes produce **8 combinations**, yet 8 factories are rarely needed. If only the environment determines the widget family, you can keep **2 concrete factories** while passing language and color through an appropriate configuration mechanism.

## 3. Which behaviors need to remain stable?

"Stable" **does not mean source code never changes**. It means the behaviors clients rely on can be expressed as **a shared contract**, so swapping a product family does not force rewriting usage workflows.

For the profile screen, for example:

| Part that must stay stable | Part allowed to vary |
| --- | --- |
| The screen needs to create a name field and a save button | Concrete classes of the input field and button |
| The screen asks to render an input field with a placeholder | Shape, size, or platform-appropriate rendering rules |
| The screen asks to render a button with a given label | How the widget displays the label and handles interaction |
| Business flow: enter data → validate → save | Desktop/Touch rendering style of the components |
| Components on the same screen must match one UI variant | The factory selected when opening the screen |

A UI contract can be declared as:

```java
interface Button {
    String render(String label);
}

interface TextField {
    String render(String placeholder);
}

interface UIFactory {
    Button createButton();
    TextField createTextField();
}
```

`Button` and `TextField` specify *usage behavior after creation*; `UIFactory` specifies *which roles clients can request*. `DesktopFactory` and `TouchFactory` differ in how they supply concrete products, while the client keeps calling the same methods.

**Distinguish type stability from semantic stability.** Two widgets implementing `render(String)` only shows they satisfy the method signature. If one implementation ignores the label, returns incorrect content, requires unusual permissions, or is incompatible with the other widget, the behavioral contract can still be broken. Consistency must be verified through specifications and tests; it does not appear automatically just because interfaces exist.

## 4. Using real change signals to find axes of variation

A useful technique is analyzing similar change requests and asking **"when this request arrives, which places usually have to change together?"**

### Signal 1: repeated conditional branches across multiple roles

```java
Button button = isTouch
        ? new TouchButton()
        : new DesktopButton();

TextField field = isTouch
        ? new TouchTextField()
        : new DesktopTextField();
```

When `isTouch` must be checked in many places for related roles, "environment mode" is an obvious candidate for **the family selection axis**. If `Kiosk` is added, every branch like this may have to expand.

### Signal 2: created products share a same-variant constraint

If `TouchButton` is designed only to work with `TouchTextField`, creating them from independent sources can lead to mixing families. A concrete factory per environment centralizes product selection decisions and reduces incorrect instantiation paths.

However, **using the same factory does not automatically prove products are compatible**. The concrete factory must implement the mapping properly, and the client must use a single stable family choice for the product group being combined.

### Signal 3: client behavior is nearly identical across variants

If both Desktop and Touch need to display the name field and then the save button, the screen's algorithm does not need to depend on individual concrete products. This is a sign to **keep the workflow in the client and push widget creation into the factory**.

Conversely, if two modes have completely different business workflows, using Abstract Factory only for widgets does not eliminate workflow differences. Strategy or separate application services may also be needed.

### Signal 4: changing information is only an input value

Changing `"Save"` to `"Lưu"` does not require creating `EnglishButton` and `VietnameseButton` if the button's rendering contract does not change. In that case, passing the localized string usually suffices:

```java
button.render(labels.save);
```

**Diagnostic question:** Does the difference change *the implementation type and set of coordinated products*, or only *the data processed by the same implementation*?

## 5. Process for defining variation and stability boundaries

### Step 1 — Describe the client's job without mentioning concrete classes

For example: "The profile screen displays a title, a name input field, and a save button for the active environment." Avoid starting with "The screen must use `DesktopButton`"; that is already an implementation decision.

### Step 2 — List the product roles actually needed

Identify `Button`, `TextField`, and the behaviors the client uses. Do not add roles just because a library happens to have many classes; contract scope should come from client needs.

### Step 3 — Build the role × family matrix

Place each role in a column and each variant in a row. Check:

- Does each family supply all required roles?
- Are products in the same row designed to be used together?
- Does any role have to return `null` or throw `UnsupportedOperationException` for a family? If so, the families may not genuinely share the same contract.

### Step 4 — Separate independent axes

Mark values that can change without swapping the entire product family: language, text content, accent color, user data, validation rules. Choose to pass or manage them separately unless there is evidence they govern the entire set of concrete products.

### Step 5 — Define the invariants to preserve

For example:

- The client always calls through `Button`/`TextField`, without depending on concrete constructors.
- All widgets on one screen are created from the same family selection.
- Label/placeholder values are passed meaningfully to widgets.
- Changing the UI family does not change profile validation and persistence logic.
- Products satisfy defined interaction, lifecycle, and interoperability contracts.

### Step 6 — Place the factory selection point

Startup code or the composition root picks `DesktopFactory` or `TouchFactory` and supplies it to the screen as `UIFactory`. The screen retains the chosen factory for the whole group of widgets it needs to create.

### Step 7 — Test change scenarios

Simulate: adding a `Kiosk` family, adding a `Checkbox` role, switching from Vietnamese to English, adding a dark theme. If each change touches only the expected group of classes, the design boundaries are sound. If changing language forces creating an entire new set of factories, axes were likely conflated.

## 6. Responsibility boundary diagram

```mermaid
flowchart TD
    C["Environment config: Desktop / Touch"] --> S["Select one UIFactory"]
    S --> FD["DesktopFactory or TouchFactory"]
    FD --> B["createButton()"]
    FD --> T["createTextField()"]
    B --> P["Profile screen"]
    T --> P
    L["Display content / language"] --> P
    V["Validation and persistence rules"] --> P
    P --> O["Stable client workflow"]
```

In the diagram, **environment mode** determines the factory; **language and content** are supplied to the client as data; **business rules** keep their own role. A variation axis should become a family-selection axis only when products must be swapped together.

If color completely changes how multiple widgets are implemented and cannot be separated from the platform, a separate family variant might be designed. First, however, assess whether passing color via a shared immutable configuration is sufficient.

## 7. Java example: one product-family axis and one independent content axis

The example below uses two families, `Desktop` and `Touch`. `Texts` holds localized display labels, so it does not belong inside `UIFactory`. `ProfileScreen` keeps the same screen-building workflow across all families.

```java
// Save as VariationAxesDemo.java
public class VariationAxesDemo {

    // Display data that can vary independently of the widget family.
    static final class Texts {
        final String title;
        final String placeholder;
        final String saveLabel;

        Texts(String title, String placeholder, String saveLabel) {
            this.title = title;
            this.placeholder = placeholder;
            this.saveLabel = saveLabel;
        }
    }

    // AbstractProduct: behavior the client needs.
    interface Button {
        String render(String label);
    }

    interface TextField {
        String render(String placeholder);
    }

    // AbstractFactory: required product roles.
    interface UIFactory {
        Button createButton();
        TextField createTextField();
    }

    // Two products belonging to the Desktop family.
    static final class DesktopButton implements Button {
        @Override
        public String render(String label) {
            return "Desktop button: " + label;
        }
    }

    static final class DesktopTextField implements TextField {
        @Override
        public String render(String placeholder) {
            return "Desktop field: " + placeholder;
        }
    }

    // Two products belonging to the Touch family.
    static final class TouchButton implements Button {
        @Override
        public String render(String label) {
            return "Touch button: " + label;
        }
    }

    static final class TouchTextField implements TextField {
        @Override
        public String render(String placeholder) {
            return "Touch field: " + placeholder;
        }
    }

    // ConcreteFactory selects products belonging to the same family.
    static final class DesktopFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new DesktopButton();
        }

        @Override
        public TextField createTextField() {
            return new DesktopTextField();
        }
    }

    static final class TouchFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new TouchButton();
        }

        @Override
        public TextField createTextField() {
            return new TouchTextField();
        }
    }

    // Client knows only the factory and the two product roles.
    static final class ProfileScreen {
        private final UIFactory factory;

        ProfileScreen(UIFactory factory) {
            if (factory == null) {
                throw new IllegalArgumentException("factory required");
            }
            this.factory = factory;
        }

        String render(Texts texts) {
            TextField nameField = factory.createTextField();
            Button saveButton = factory.createButton();
            return texts.title + "\n  "
                    + nameField.render(texts.placeholder)
                    + "\n  " + saveButton.render(texts.saveLabel);
        }
    }

    public static void main(String[] args) {
        Texts vi = new Texts("Hồ sơ", "Nhập tên", "Lưu");
        Texts en = new Texts("Profile", "Your name", "Save");

        ProfileScreen desktop = new ProfileScreen(new DesktopFactory());
        ProfileScreen touch = new ProfileScreen(new TouchFactory());

        System.out.println("=== Desktop / VI ===");
        System.out.println(desktop.render(vi));

        System.out.println("=== Touch / VI ===");
        System.out.println(touch.render(vi));

        System.out.println("=== Desktop / EN ===");
        System.out.println(desktop.render(en));
    }
}
```

Compile and run:

```bash
javac VariationAxesDemo.java
java VariationAxesDemo
```

Expected output:

```text
=== Desktop / VI ===
Hồ sơ
  Desktop field: Nhập tên
  Desktop button: Lưu
=== Touch / VI ===
Hồ sơ
  Touch field: Nhập tên
  Touch button: Lưu
=== Desktop / EN ===
Profile
  Desktop field: Your name
  Desktop button: Save
```

### Identifying the axes in the example

| When changing... | What changes | What stays unchanged |
| --- | --- | --- |
| Desktop → Touch | Selected `TouchFactory`, concrete products created | `ProfileScreen.render()`, `Texts`, interfaces |
| Vietnamese → English | Values inside `Texts` | Factory and set of concrete products |
| Change placeholder | `Texts.placeholder` field | Product family and client structure |
| Add Kiosk family | Add Kiosk products/factory and factory selection site | Client's `render()` method if the contract stays unchanged |
| Add required `Checkbox` role | Add `Checkbox`, `createCheckbox()` to contract and concrete factories | Overall goal: client still depends on abstractions |

The example returns strings to illustrate structure; it is not a real UI toolkit. The Desktop/Touch widgets here differ only in how they describe themselves, making it easy to observe that the **product family** axis and the **language** axis can vary independently.

In particular, `desktop.render(vi)` followed by `desktop.render(en)` illustrates that the same factory can serve multiple languages. Had we initially designed `VietnameseDesktopFactory` and `EnglishDesktopFactory` just to swap labels, we would have overcomplicated family selection.

## 8. Verifying with a change-scenario matrix

A useful matrix pairs axes that are **genuinely independent**, then checks whether each combination behaves properly:

| Family | Language | Expectation |
| --- | --- | --- |
| Desktop | VI | DesktopButton + DesktopTextField, Vietnamese labels |
| Desktop | EN | DesktopButton + DesktopTextField, English labels |
| Touch | VI | TouchButton + TouchTextField, Vietnamese labels |
| Touch | EN | TouchButton + TouchTextField, English labels |

If all four combinations can be produced without writing `if (language)` inside concrete factories, the axes are fairly well separated.

Beyond running correctly, verify the **design invariants**:

1. Every factory supplies all required product roles.
2. One client uses one family at a time, avoiding pairing widgets from two different family-selection sources.
3. Widgets uphold the same behavioral semantics through their interfaces, including error cases, states, and important lifecycle behavior.
4. Changing input data does not unnecessarily force swapping the concrete factory.
5. Adding a new family does not require editing the client's business flow; if it does, check whether concrete classes are leaking into the client.

**Not every combination is valid in every business domain.** For example, a specialized widget might only be supported in a specific environment. If a required role cannot be provided by every family, revisit the abstraction scope or how optional capabilities are modeled instead of forcing a factory to return `null`.

## 9. Signs of blurred design boundaries

### 9.1. A giant enum merging every axis

```java
enum UiVariant {
    DESKTOP_VI_DARK,
    DESKTOP_EN_DARK,
    TOUCH_VI_LIGHT,
    TOUCH_EN_LIGHT
}
```

If language and color can vary independently of widget type, this enum forces reviewing every UI variant each time a language is added. Prefer modeling each axis with separate configuration objects or data sources; combine them only when a real constraint exists.

### 9.2. Clients know multiple concrete product classes

```java
if (touch) {
    button = new TouchButton();
    field = new TouchTextField();
} else {
    button = new DesktopButton();
    field = new DesktopTextField();
}
```

A single branch is not necessarily a major issue. Yet when a similar mapping repeats across multiple clients and must stay synchronized, that is a sign to centralize the family decision into concrete factories.

### 9.3. Factories have to know rules outside product creation

If `DesktopFactory` starts validating profile info, saving user data, checking permissions, or translating all UI strings, the factory is taking on responsibilities beyond providing a widget family. Those capabilities need their own contracts and components so they can change independently.

### 9.4. Treating every small difference as a new family

Changing a button color from blue to purple usually only needs a parameter or theme configuration, not a `PurpleButtonFactory`. Conversely, if two themes have substantially different rendering mechanisms and assets, a theme-based factory model can make sense. Base the decision on **the degree of synchronized change across product roles**, not on variant names.

### 9.5. Assuming interfaces guarantee full compatibility

Two concrete products can implement the same interface yet differ in protocol, data format, or lifecycle rules. Abstract Factory groups class selection into one place; it **does not automatically verify** the entire compatibility contract. Product families must be tested in integration.

## 10. When is Abstract Factory the right choice?

| Signal in the problem | Suggested decision |
| --- | --- |
| Multiple product types must change together when the environment changes | **Consider Abstract Factory** |
| Each environment needs its own set of products that should not be mixed | **Consider Abstract Factory** and test compatibility |
| Only one algorithm needs to swap by configuration | **Consider Strategy** or simple polymorphism |
| Only one object type is created through an overridable method | May fit **Factory Method** or a regular factory method |
| One object has many steps or many optional parameters | **Consider Builder** |
| Only data or display labels change | Usually pass **data/configuration**; a factory family is not needed yet |
| Each family supports only part of the interface and must throw `UnsupportedOperationException` | Revisit **product role and family boundaries** |

There is no need to force every change into a design pattern. Using Abstract Factory pays off when you find a **clear family-selection axis**, **multiple related product roles**, and a **stable usage workflow** that the client should preserve.

## 11. Boundary recognition exercises

**Scenario A — Report exporter suite**

An application generates reports in HTML or PDF. Each format needs a `HeaderRenderer`, `BodyRenderer`, and `FooterRenderer` matching that format. A report has a title, author name, and export timestamp.

Try separating:

- **Family selection axis:** HTML/PDF, because all three renderers must switch together.
- **Product roles:** header, body, and footer renderer.
- **Stable behavior:** report generation workflow, fetching content, asking each renderer to process its part, and assembling the result.
- **Independently varying data:** title, author name, export timestamp.

If a PDF renderer cannot be combined with an HTML renderer, select one factory per format for the entire report. Note: document assembly and the return type must be designed to fit both formats; you cannot assume simple string concatenation suffices to produce a valid PDF file.

**Scenario B — A shipping cost calculation algorithm**

An application has three shipping fee calculations: flat rate, weight-based, and distance-based. Each calculation needs only one algorithm, with no set of related products that must change together. This is typically a **Strategy** problem or selecting one implementation of a pricing interface. Do not use Abstract Factory merely because there are multiple implementations.

**Scenario C — Multi-option form**

An application has only one kind of form, yet the user configures many sections, field ordering, and visibility rules. If the primary challenge is **assembling a complex object**, Builder may fit better. If the form also needs to choose a Desktop/Touch widget set, Builder can accept a `UIFactory` to combine both responsibilities without mixing them.

## Takeaway

When recognizing an Abstract Factory problem, **separate product roles, the family selection axis, and independent data/configuration axes**. Identify what client behavior must remain stable: the usage workflow and product role contracts. When multiple products must switch **for the same family** while clients follow a shared workflow, Abstract Factory is a fitting choice. Clean boundaries let you swap families without editing business flows and change data/language without creating a whole new factory hierarchy.
