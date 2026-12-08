# Cross-Platform UI Problem with Matching-Style Button and Checkbox

> **Chapter:** Problem Recognition  
> **Module:** Learning Abstract Factory in Design Patterns — `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY`.  
> **Focus:** Recognizing the need to create **a family of related and compatible objects** when a user interface must run on multiple platforms.

## 1. Scenario: one login screen, multiple platforms

Suppose a team is developing a desktop application that runs on **Windows** and **macOS**. The login screen has two components:

- **Button**: a **Sign in** button for the user to submit their credentials.
- **Checkbox**: a **Remember me** checkbox for the user to toggle their preference.

The functionality of both components remains essentially unchanged across operating systems: a Button receives click actions, and a Checkbox allows checking or unchecking. However, each platform has its own UI style: rendering, dimensions, hover/focus states, spacing, animations, and interaction feedback can differ.

The product requirements are:

| Active platform | Button to display | Checkbox to display |
| --- | --- | --- |
| Windows | `WindowsButton` | `WindowsCheckbox` |
| macOS | `MacButton` | `MacCheckbox` |

The components must **share the style of the selected platform**. A screen with a Windows-style button paired with a macOS-style checkbox looks inconsistent, even though both components still work properly in isolation.

This is what distinguishes the problem from creating a regular Button: the system needs to select **an entire set of related components**, not just a single class to instantiate.

## 2. Correctness condition of the UI: family consistency

Treat `WindowsButton` and `WindowsCheckbox` as products belonging to the **Windows family**; `MacButton` and `MacCheckbox` belong to the **macOS family**.

| Component combination on the same screen | Assessment | Reason |
| --- | --- | --- |
| `WindowsButton` + `WindowsCheckbox` | Valid | Same Windows family |
| `MacButton` + `MacCheckbox` | Valid | Same macOS family |
| `WindowsButton` + `MacCheckbox` | Invalid | Mixes two UI families |
| `MacButton` + `WindowsCheckbox` | Invalid | Mixes two UI families |

The screen's *invariant* can be expressed as follows:

~~~text
family(button) == family(checkbox) == selectedPlatform
~~~

Here, `family(...)` denotes a component's UI family, and `selectedPlatform` is the platform the application has decided to use. This is a **design rule** for checking consistency, not necessarily an actual method in the source code.

This rule must be preserved when opening a new screen, adding another component, or switching platforms. Checking only that "the Button can be clicked" and "the Checkbox can be toggled" is not enough.

### Two dimensions of variation appearing simultaneously

The problem has **two dimensions** to distinguish:

1. **Product type**: Button, Checkbox; later, TextField, Dropdown, and RadioButton may be added.
2. **Product family**: Windows, macOS; later, Linux may be added.

Each family provides a corresponding version of the product types:

~~~text
                     Product type
                 Button       Checkbox
Windows family  WindowsButton  WindowsCheckbox
macOS family    MacButton      MacCheckbox
~~~

**Key requirement:** when selecting a row in the table (one family), the application must create the components in that exact row. If the selection logic for Button and Checkbox is scattered, nothing automatically guarantees this.

## 3. Initial approach and common mistakes

A straightforward implementation is to check the platform each time a component needs to be instantiated:

~~~java
Button loginButton = (platform == Platform.WINDOWS)
        ? new WindowsButton()
        : new MacButton();

Checkbox rememberMe = (platform == Platform.WINDOWS)
        ? new WindowsCheckbox()
        : new MacCheckbox();
~~~

This snippet can handle the two current platforms, yet the UI-consuming code already has to know the names of the concrete classes. More importantly, each component is selected **independently**. As the UI grows and selection branches live in different classes, it is very easy for one branch to use a different configuration or be missed during an update.

The following Java example simulates such a bug. To focus on the object creation problem, the `appearance()` method represents the visual output; this is not a real UI control toolkit yet.

~~~java
public class MixedUiDemo {
    enum Platform { WINDOWS, MACOS }

    interface Button {
        String appearance();
    }

    interface Checkbox {
        String appearance();
    }

    static final class WindowsButton implements Button {
        public String appearance() { return "WindowsButton"; }
    }

    static final class MacButton implements Button {
        public String appearance() { return "MacButton"; }
    }

    static final class WindowsCheckbox implements Checkbox {
        public String appearance() { return "WindowsCheckbox"; }
    }

    static final class MacCheckbox implements Checkbox {
        public String appearance() { return "MacCheckbox"; }
    }

    public static void main(String[] args) {
        Platform operatingSystem = Platform.WINDOWS;
        Platform savedCheckboxTheme = Platform.MACOS;

        Button loginButton = (operatingSystem == Platform.WINDOWS)
                ? new WindowsButton()
                : new MacButton();

        Checkbox rememberMe = (savedCheckboxTheme == Platform.WINDOWS)
                ? new WindowsCheckbox()
                : new MacCheckbox();

        System.out.println(loginButton.appearance()
                + " + " + rememberMe.appearance());
    }
}
~~~

Output:

~~~text
WindowsButton + MacCheckbox
~~~

In this example, the Button is chosen by the operating system, while the Checkbox is chosen by a saved UI theme configuration. **Both instantiations are type-valid**, yet the screen violates the styling requirement. The Java compiler does not inherently know that the two objects must belong to the same family.

If both branches use the same `platform` variable, the bug above does not appear immediately. However, every screen still has to repeat the family selection rule, and a single incomplete edit anywhere can introduce the same kind of bug. That is the design risk that needs to be resolved.

## 4. Why does the problem get worse as the application grows?

Suppose the application adds Settings, Profile, and Checkout screens. Each screen has a Button, a Checkbox, and later a TextField. The team also receives a requirement to support Linux.

With direct instantiation, changes can spread across many locations:

| Requirement change | What must be reviewed if object creation conditions are scattered | Risk |
| --- | --- | --- |
| Add Linux | Every place selecting Button, Checkbox, TextField | One place uses Linux while another falls back to the default macOS branch |
| Add Checkbox to a new screen | Code selecting the Checkbox variant | Selects a different family from the existing Button |
| Change how style is selected | Multiple `if`/`switch` blocks across screens | Rules are applied inconsistently |
| Test the UI | Every combination of component and platform | Easy to miss mixed-family combinations |

There are three notable technical symptoms:

**Client code depends on concrete classes.** The login screen directly knows `WindowsButton`, `MacButton`, `WindowsCheckbox`, and `MacCheckbox`, even though the screen's main job is simply displaying and handling login. When a new family is added, client code may have to change as well.

**The family selection rule is duplicated.** Each place can write its own platform-selection conditional. The number of places to inspect grows as the number of screens and component types increases. There is no single point responsible for providing a matching-style set of objects.

**Compatibility between objects is not explicitly expressed.** The `Button` type tells what a button can do; the `Checkbox` type tells what a checkbox can do. Those two types do not by themselves state that the concrete instances were created for the same Windows or the same macOS family.

The problem lies in **how the creation of multiple related objects is coordinated**, not in the algorithm for handling button clicks or checking Checkbox state.

## 5. Defining the right requirements before choosing a design pattern

Before choosing a solution, express the problem as verifiable requirements.

### Functional requirements

- The application selects an active UI platform, such as Windows or macOS.
- Screens need to obtain a Button and a Checkbox through shared usage interfaces.
- Components created for **the same screen** must belong to **the same selected family**.
- When a Linux family is added, the application must be able to provide `LinuxButton` and `LinuxCheckbox` together.

### Design and maintainability requirements

- The business logic of screens avoids direct dependency on each platform's concrete class names.
- The family selection rule is centralized so different places do not decide differently.
- Selecting a component set can be tested independently from login logic.
- When extending with a new product type such as TextField, the place responsible for supplying products for each family is clearly defined.

### A minimal acceptance test suite

| Input | Expected components | Result |
| --- | --- | --- |
| Select Windows | `WindowsButton` and `WindowsCheckbox` | Pass |
| Select macOS | `MacButton` and `MacCheckbox` | Pass |
| Select Windows | `WindowsButton` and `MacCheckbox` | Fail |
| Select macOS | `MacButton` and `WindowsCheckbox` | Fail |
| Add valid Linux | `LinuxButton` and `LinuxCheckbox` | Pass after supporting the Linux family |

Real UI testing also needs to verify functionality, *accessibility*, focus/disabled rendering, and OS-specific conventions. The table above isolates the exact **compatible object creation requirement** that this lesson examines.

## 6. The need that leads to Abstract Factory

The development team needs an object that acts as a **family-based component creator**. Instead of letting the screen decide each class individually, the application selects a creator matching the platform and asks that creator to provide the needed product types.

~~~mermaid
flowchart TD
    A["Application selects platform"] --> B{"UI family"}
    B -->|Windows| W["Windows family creator"]
    B -->|macOS| M["macOS family creator"]
    W --> WB["WindowsButton"]
    W --> WC["WindowsCheckbox"]
    M --> MB["MacButton"]
    M --> MC["MacCheckbox"]
~~~

Both creators can follow the same creation contract:

~~~java
interface WidgetFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

Then, screen code can express its needs in terms of shared interfaces:

~~~java
// selectFactory is the step that picks a creator by platform, illustrated conceptually.
WidgetFactory factory = selectFactory(platform);

Button loginButton = factory.createButton();
Checkbox rememberMe = factory.createCheckbox();
~~~

This snippet only outlines the **needed responsibility boundary**, not a complete implementation. The point to observe is that the screen does not select `WindowsButton` or `MacCheckbox` itself. A concrete creator is responsible for supplying the products corresponding to its family.

This is precisely the need addressed by the **Abstract Factory** design pattern in the *Creational Design Patterns* group: **providing an interface for creating families of related or dependent objects without client code depending on their concrete classes**.

In the example:

| Role in the problem | Corresponding element |
| --- | --- |
| Abstract products | `Button`, `Checkbox` |
| Concrete products | `WindowsButton`, `WindowsCheckbox`, `MacButton`, `MacCheckbox` |
| Abstract creator | `WidgetFactory` with `createButton()` and `createCheckbox()` |
| Expected concrete creators | Windows creator and macOS creator |
| Client code | Login screen, Settings, Profile… |

One important convention must still be upheld: **a screen consistently uses the same selected creator**. Abstract Factory centralizes per-family creation, but if client code intentionally takes a Button from the Windows creator and a Checkbox from the macOS creator, it can still break the rule. The solution works effectively when how the creator is provisioned and used also follows the chosen architecture.

## 7. When is this approach actually needed?

Not every UI with a Button and a Checkbox needs Abstract Factory. Check the nature of the variation:

| Situation | Assessment |
| --- | --- |
| Only one Button type with a few colors changed via properties | Usually only color configuration, style, or theme is needed |
| Only need to pick one of several Button types, with no other related products | A single-product creation mechanism like Factory Method or a dedicated constructor may suffice |
| Need Button, Checkbox, and TextField simultaneously with compatible Windows/macOS versions | Sign that fits Abstract Factory |
| Components are chosen independently, with no constraint to share one family | No clear reason yet to build a per-family creator |
| About to add Linux and want screens to receive an entire Linux component set | The need to manage product families becomes even clearer |

In particular, if the difference is only **visual appearance controllable via a theme system**, using a theme can be simpler. Abstract Factory makes sense when each platform requires **concrete object variants** with their own initialization or behavior, and those variants must be used as a matched set.

Abstract Factory also comes with a trade-off: adding **a new family** is usually straightforward because you add one creator and its same-family products; however, adding **a new product type** such as `Slider` requires updating the creator contract and existing concrete creators. This is worth weighing before deciding which products to group into the same factory.

## 8. Self-check on problem recognition

**Scenario A.** A team already has a Windows screen using `WindowsButton` and `WindowsCheckbox`. The team adds a Profile screen, where the developer selects the Button by operating system but hardcodes `MacCheckbox` by copying code from an old feature.

- Can each component work normally on its own? **Yes.**
- Does the screen satisfy the styling requirement? **No**, because the two products belong to different families.
- Is the bug mainly in Checkbox behavior or in the object selection mechanism? **In the object selection and coordinated creation mechanism.**

**Scenario B.** The application adds Linux with `LinuxButton` and `LinuxCheckbox`. Object creation code is written directly across 15 screens.

- Which pieces of code are at risk of needing edits? Every place that decides how to create Button and Checkbox by platform.
- How can the risk of missing a place be reduced? Centralize selection of **one creator for the Linux family**, so each screen requests product types through the same contract.

**Scenario C.** The application only switches from a light theme to a dark theme; Button and Checkbox keep the exact same classes and behavior, changing only colors.

- Is Abstract Factory required? **No.** A theme system or stylesheet can solve this directly with less complexity.

### Review questions

1. Why can two objects both have valid `Button` and `Checkbox` types yet still produce an invalid UI?
2. What are the two dimensions of variation in this problem? Draw the matrix yourself when adding TextField and Linux.
3. When adding a new platform, why do scattered `if`/`switch` branches increase risk?
4. Which part of object creation should be moved out of the login screen?
5. What is the difference between "choosing one Button variant" and "choosing a compatible Button + Checkbox family"?

If you can clearly identify the **product families**, the **product types within each family**, and the **constraint to use them consistently**, you have recognized the core motivation of Abstract Factory in the cross-platform UI problem.
