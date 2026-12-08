# Adding Slider to the Example to Observe Changes Along the Product Type Dimension

In the `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` module — **Learning about Abstract Factory in Design Patterns** — we saw how **Abstract Factory** creates objects belonging to the same UI family. This lesson extends the graphical user interface (GUI) example: in addition to `Button` and `Checkbox`, the application needs to add **`Slider`**. Through this change, we clearly see the cost of extending along the **product type dimension** and distinguish it from adding **a new product family**.

## 1. Scenario: the application needs to add a slider control

Suppose an application runs on **Windows** and **macOS**, with UI components styled specifically for each operating system. Previously, each screen needed a button and a checkbox. Now the settings screen also needs a slider to adjust the volume level from 0 to 100.

We have two dimensions of variation:

- **Product family / variant:** Windows and macOS. Each family defines a consistent visual style.
- **Product type:** `Button`, `Checkbox`, and now `Slider`. Each type represents a different UI function.

| UI Family | Before Extension | After Adding Slider |
| --- | --- | --- |
| Windows | `WindowsButton`, `WindowsCheckbox` | `WindowsButton`, `WindowsCheckbox`, **`WindowsSlider`** |
| macOS | `MacButton`, `MacCheckbox` | `MacButton`, `MacCheckbox`, **`MacSlider`** |

The application's goal is to create all three components **through a factory of the same family**, so that the screen-handling code does not need to know whether it is Windows or macOS.

> Key point: adding a product type forces **the contract of the abstract factory and every concrete factory** to expand together. This is an important characteristic when considering whether to use this design pattern.

## 2. Looking at the structure before and after

Before having a slider, the `GUIFactory` interface only declared two methods:

```java
interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
}
```

When adding `Slider`, we add a new **abstract product** and a corresponding creation method:

```java
interface Slider {
    void setValue(int value);
    String render();
}

interface GUIFactory {
    Button createButton();
    Checkbox createCheckbox();
    Slider createSlider(); // New method
}
```

Now `WindowsFactory` is responsible for creating `WindowsSlider`, while `MacFactory` creates `MacSlider`. You should not let the client decide on its own with `new WindowsSlider()` or `new MacSlider()`, because then the client depends directly on the UI family again.

```mermaid
classDiagram
    class GUIFactory {
      <<interface>>
      +createButton() Button
      +createCheckbox() Checkbox
      +createSlider() Slider
    }
    class WindowsFactory {
      +createButton() Button
      +createCheckbox() Checkbox
      +createSlider() Slider
    }
    class MacFactory {
      +createButton() Button
      +createCheckbox() Checkbox
      +createSlider() Slider
    }
    class Slider {
      <<interface>>
      +setValue(value) void
      +render() String
    }
    class WindowsSlider
    class MacSlider
    GUIFactory <|.. WindowsFactory
    GUIFactory <|.. MacFactory
    Slider <|.. WindowsSlider
    Slider <|.. MacSlider
    WindowsFactory ..> WindowsSlider : creates
    MacFactory ..> MacSlider : creates
```

The diagram focuses only on **the new part**. `Button` and `Checkbox` still exist and are created by the same factory; they are omitted from the diagram to make the `Slider` extension path easier to see.

## 3. Complete illustrative implementation in Java

The following example runs on the console to observe **which UI family is selected**. The strings returned by `render()` only **simulate** rendering; in a real GUI application, each component calls the API of the corresponding UI library.

Save the entire code snippet into `AbstractFactorySliderDemo.java`:

```java
public class AbstractFactorySliderDemo {

    // Abstract products: the contract used by the application.
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    // NEW PRODUCT TYPE
    interface Slider {
        void setValue(int value);
        String render();
    }

    // Abstract factory: creates a complete set of products from the same family.
    interface GUIFactory {
        Button createButton();
        Checkbox createCheckbox();
        Slider createSlider(); // New method
    }

    // Windows family: concrete products.
    static class WindowsButton implements Button {
        public String render() {
            return "[Windows] Button";
        }
    }

    static class WindowsCheckbox implements Checkbox {
        public String render() {
            return "[Windows] Checkbox";
        }
    }

    // Shared value logic; does not decide the rendering style.
    static abstract class BaseSlider implements Slider {
        private int value = 0;

        public final void setValue(int value) {
            if (value < 0 || value > 100) {
                throw new IllegalArgumentException(
                    "Slider value must be between 0 and 100"
                );
            }
            this.value = value;
        }

        protected final int getValue() {
            return value;
        }
    }

    // NEW CONCRETE PRODUCT: WindowsSlider.
    static class WindowsSlider extends BaseSlider {
        public String render() {
            return "[Windows] Slider = " + getValue() + "%";
        }
    }

    // macOS family: concrete products.
    static class MacButton implements Button {
        public String render() {
            return "[macOS] Button";
        }
    }

    static class MacCheckbox implements Checkbox {
        public String render() {
            return "[macOS] Checkbox";
        }
    }

    // NEW CONCRETE PRODUCT: MacSlider.
    static class MacSlider extends BaseSlider {
        public String render() {
            return "[macOS] Slider = " + getValue() + "%";
        }
    }

    // Concrete factories create all three product types.
    static class WindowsFactory implements GUIFactory {
        public Button createButton() {
            return new WindowsButton();
        }

        public Checkbox createCheckbox() {
            return new WindowsCheckbox();
        }

        public Slider createSlider() {
            return new WindowsSlider();
        }
    }

    static class MacFactory implements GUIFactory {
        public Button createButton() {
            return new MacButton();
        }

        public Checkbox createCheckbox() {
            return new MacCheckbox();
        }

        public Slider createSlider() {
            return new MacSlider();
        }
    }

    // Client depends only on the interfaces.
    static class SettingsScreen {
        private final GUIFactory factory;

        SettingsScreen(GUIFactory factory) {
            this.factory = factory;
        }

        void show() {
            Button button = factory.createButton();
            Checkbox checkbox = factory.createCheckbox();
            Slider volume = factory.createSlider();
            volume.setValue(70);

            System.out.println(button.render());
            System.out.println(checkbox.render());
            System.out.println(volume.render());
        }
    }

    // Choose a single UI family at the initialization point.
    public static void main(String[] args) {
        boolean useMac = args.length > 0
            && args[0].equalsIgnoreCase("mac");
        GUIFactory factory = useMac
            ? new MacFactory()
            : new WindowsFactory();

        new SettingsScreen(factory).show();
    }
}
```

Run in the directory containing the file:

```bash
javac AbstractFactorySliderDemo.java
java AbstractFactorySliderDemo
java AbstractFactorySliderDemo mac
```

The second command (defaulting to Windows) prints:

```text
[Windows] Button
[Windows] Checkbox
[Windows] Slider = 70%
```

The third command (selecting macOS) prints:

```text
[macOS] Button
[macOS] Checkbox
[macOS] Slider = 70%
```

When changing the argument from default to `mac`, **the entire product family** changes according to a single decision in `main`. `SettingsScreen` still calls `createButton()`, `createCheckbox()`, `createSlider()`, and `render()` as before. In this example, `BaseSlider` only reuses the 0–100 bounds rule; it is an implementation choice, **not a mandatory component** of Abstract Factory.

## 4. Places that must change when adding a product type

Observe the four distinct responsibilities:

| Location | Change | Why it is needed |
| --- | --- | --- |
| Abstract product | Declare `Slider` with `setValue()`, `render()` | The client has a common, OS-independent contract |
| Concrete product | Create `WindowsSlider`, `MacSlider` | Each family provides a compatible rendering |
| Abstract factory | Add `Slider createSlider()` to `GUIFactory` | Every factory must be able to create the new type |
| Concrete factory | Implement `createSlider()` in `WindowsFactory` and `MacFactory` | The factory returns the right variant from its own family |
| Client using the new type | Call `factory.createSlider()`, interact via `Slider` | Add new functionality without checking the OS |

Because Java checks interface contracts at compile time, after adding `createSlider()` to `GUIFactory`, a concrete factory missing this method will **no longer compile** (unless it is an `abstract` class). That helps detect incomplete product families early.

A sensible implementation order is: define the shared behavior of `Slider` → implement all `Slider` variants to support → extend the factory contract → update all concrete factories → integrate into the client. When modifying an existing codebase, updating the interface and its implementing classes usually happens in the same change so the system stays consistent.

## 5. Distinguishing the two dimensions of extension

Abstract Factory organizes products into a **matrix**: rows are UI families; columns are product types.

| | Button | Checkbox | Slider |
| --- | --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` | `WindowsSlider` |
| macOS | `MacButton` | `MacCheckbox` | `MacSlider` |
| *Linux (hypothetically added later)* | `LinuxButton` | `LinuxCheckbox` | `LinuxSlider` |

**Adding a product family** (for example, Linux) mainly creates additional concrete product classes for that family and a `LinuxFactory` implementing **the existing factory contract**. The client only needs to be provided with the new factory at the configuration point; the `Button`, `Checkbox`, and `Slider` interfaces do not need to change.

**Adding a product type** (for example, `Slider`) changes **the `GUIFactory` contract**, requiring updates to **all existing concrete factories** to create that type. If there are \(N\) UI families, in principle at least \(N\) corresponding concrete products and \(N\) implemented factory methods are needed for the new type.

Therefore:

- Abstract Factory is **favorable when the number of product types is relatively stable**, while the number of families/variants may grow.
- Abstract Factory is **more costly when product types are continuously added**, because changes ripple through the entire factory hierarchy.
- Every family must provide **a corresponding set of products**. If a family truly does not support `Slider`, you should redesign the capability model or contract; you should not silently return `null` and push the error onto the client.

This is an intentional trade-off. You should not interpret the *Open/Closed* principle as claiming that Abstract Factory lets you add **every kind of feature** without modifying existing code. In this lesson, adding `Slider` clearly **requires modifying** the factory contract; the pattern's strength lies in creating **consistent families of objects** and reducing coupling to concrete classes.

## 6. Why not create Slider directly in the client?

Suppose `SettingsScreen` checks the operating system itself:

```java
// Counter-example: family selection logic is pushed into the client.
Slider volume = isMac ? new MacSlider() : new WindowsSlider();
```

In that case, the client must know about `MacSlider`, `WindowsSlider`, and the OS selection condition. Every place that creates a Slider risks duplicating this logic. Worse, the client might obtain a Windows `Button` from the factory yet instantiate `MacSlider` itself, resulting in a UI that mixes families.

When using `Slider volume = factory.createSlider();`, the client only knows the `Slider` contract. The rule for creating matching products resides in `WindowsFactory` or `MacFactory`. The client still decides **what the Slider needs to do** (here, setting the value to 70), but does not decide **which family the Slider belongs to**.

## 7. Common mistakes and how to self-check

1. **Forgetting to update a concrete factory:** after declaring `createSlider()`, review every class implementing `GUIFactory`. The Java compiler usually reports an error immediately if a class is missing the method.
2. **Returning the wrong product family:** `MacFactory.createSlider()` returning `WindowsSlider` can still compile because both implement `Slider`, but it violates the consistency intent of Abstract Factory. Cross-check against the family–type matrix.
3. **Casting in the client:** if you must cast from `Slider` to `WindowsSlider` to call an essential capability, the shared contract may be missing genuinely common behavior. Review the interface before adding concrete dependencies.
4. **Putting UI logic into `GUIFactory`:** the factory's job is to *create* objects; setting volume, reacting to events, or rendering screens belongs to the appropriate products and clients.
5. **Ignoring valid state constraints:** the slider value must be validated. In the example code, `setValue(-1)` or `setValue(101)` throws `IllegalArgumentException` as defined.

You can verify three core behaviors yourself: selecting `WindowsFactory` creates all three Windows products; selecting `MacFactory` creates all three macOS products; swapping the input `factory` requires no changes to `SettingsScreen`. Then try replacing 70 with 0, 100, and 101 to observe the valid boundaries.

## 8. Extension exercises

**Exercise 1 — Add the Linux family.** Keep the three product interfaces and `GUIFactory` unchanged. Write `LinuxButton`, `LinuxCheckbox`, and `LinuxSlider`, then create `LinuxFactory`. Try adding a `linux` option at the initialization point. Track which files/classes must be added and which places do not need modification.

**Exercise 2 — Add the ProgressBar type.** Define a `ProgressBar` interface with `setProgress(int)` and `render()`. Add corresponding products for each family, extend `GUIFactory` with `createProgressBar()`, and then use it in `SettingsScreen`. Compare the number of places that must be edited with Exercise 1.

**Reflection question:** If the roadmap expects adding a new control type every week while rarely adding new operating systems, is Abstract Factory still the most convenient choice? Evaluate based on the change frequency of **both dimensions** and the requirement to keep the UI consistent, rather than choosing a design pattern just because an application has many classes.

**Takeaway:** `Slider` illustrates the **product type** extension dimension. It requires a new product contract, implementations for each family, and a new creation method across **all** factories. In return, client code continues working with abstractions and receives a complete, consistent UI set from the selected factory.
