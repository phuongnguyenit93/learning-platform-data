# Identifying Required Products, Optional Products, and Unsupported Combinations

When applying **Abstract Factory** in software design, we often say each concrete factory creates **a compatible product family**. However, families do not always support an identical set of features. Some products **must be created** by every family, some products are only needed when a feature is enabled, and some **combinations of products or features are invalid**.

This lesson in the **Product Families** chapter guides you through analyzing those three cases, building a **support matrix**, designing the factory contract in Java, explicitly handling unsupported cases, and verifying consistency across the entire product suite. This is an essential step before writing factory classes: misclassifying requirements can cause a shared interface to force concrete factories to fabricate dummy products, return null, or push special-case conditionals into clients.

## 1. From product families to support requirements

Suppose an application has a **SettingsScreen** with two interaction modes:

- **Desktop**: uses a mouse and can display hints on hover (*hover tooltip*).
- **Touch**: uses a touchscreen; the example version **does not provide hover tooltips**.

Both modes require a **Button** and a **Checkbox** for the screen to function. **Tooltip** is an additional component that the Desktop UI can use when the user requests hint functionality.

| Product Family | Button | Checkbox | Tooltip When Requested | Hover Support |
| --- | --- | --- | --- | --- |
| **Desktop** | DesktopButton | DesktopCheckbox | DesktopTooltip | Yes |
| **Touch** | TouchButton | TouchCheckbox | No corresponding variant in this lesson | No |

Read the table in two dimensions:

- **By column**, Button, Checkbox, and Tooltip are **product types**, each with a distinct responsibility.
- **By row**, variants like DesktopButton and DesktopCheckbox belong to the **Desktop family**; TouchButton and TouchCheckbox belong to the **Touch family**.

Do not conclude that because Desktop has a Tooltip, every other factory must also create a real Tooltip. You must examine **whether Tooltip is genuinely a required product of the application or merely an optional utility**.

### Three concepts to distinguish

| Concept | Meaning | Appropriate Design Behavior |
| --- | --- | --- |
| **Required product** | The client cannot fulfill its core function without this product type | Factory must return a valid product; failure is a contract or configuration error |
| **Optional product** | The client has a valid way to operate when the product is absent | API explicitly represents absence, e.g., `Optional<T>` |
| **Unsupported combination** | A request pairing products or capabilities violates system constraints | Detect, reject with an explanation, or prompt the user to select a valid configuration |

**Being required is a property of the problem/client and contract, not of the class name.** For a basic settings screen, Tooltip may be optional. For an interactive training feature that requires showing tooltips, that feature cannot run validly on this example's Touch family: the interaction model must change or the configuration must be rejected.

## 2. Identifying required products

A product type should be treated as **required** if removing it makes it impossible to fulfill the core contract advertised by the client.

In SettingsScreen, the two business assumptions are:

1. The user always needs to press Button to save settings.
2. The user always needs to toggle options using Checkbox.

Therefore **Button** and **Checkbox** must exist in **every family that SettingsScreen accepts**. Accordingly, the Abstract Factory interface should declare creation methods returning those product types directly:

~~~java
interface Button {
    String render();
}

interface Checkbox {
    String render();
}

interface ScreenFactory {
    Button createButton();
    Checkbox createCheckbox();
}
~~~

These two methods mean: a valid ScreenFactory **must be able to create** a Button and a Checkbox. No Java language rule stops an implementation from returning null; this is a **design contract** that must be documented and tested.

### Do not use null to bypass a required product

~~~java
// Anti-example: a factory that fails the SettingsScreen contract.
class BrokenTouchFactory implements ScreenFactory {
    public Button createButton() {
        return new TouchButton();
    }

    public Checkbox createCheckbox() {
        return null; // WRONG: Checkbox is a required dependency.
    }
}
~~~

This snippet only illustrates the mistake; assume TouchButton and the interfaces are declared elsewhere. It may compile, yet leads to runtime errors or a broken screen missing functionality. **Do not treat a missing required product as an optional product simply because one concrete factory has not implemented it.**

If a family cannot satisfy core requirements, make an explicit choice: exclude that family from this screen, revise the product requirements at the business level, or design a separate screen with an appropriate contract.

### Questions to help determine necessity

- Can the client complete its primary task without that product?
- Can all supported families provide a meaningful variant?
- Does returning a dummy product just to satisfy the signature distort behavior or mislead users?
- When instantiation fails, should the system report a **configuration error**, or is there a genuine **fallback operating mode**?

Do not decide a type is required merely because "the current factory already has that method." Start from **the client's usage requirements**.

## 3. Identifying optional products

An **optional product** only makes sense when the application has defined **valid behavior when the product is absent**.

In our example, SettingsScreen still works with Button and Checkbox without a Tooltip. When configuration enables tooltips, only the Desktop family can satisfy it; the Touch family has no such product in this version.

A Java API can express absence using **Optional<Tooltip>**:

~~~java
import java.util.Optional;

interface Tooltip {
    String render();
}

interface ScreenFactory {
    Button createButton();       // Required.
    Checkbox createCheckbox();   // Required.
    Optional<Tooltip> createTooltip(); // May be absent.
}
~~~

With this contract:

- **DesktopFactory.createTooltip()** can return **Optional.of(new DesktopTooltip())**.
- **TouchFactory.createTooltip()** returns **Optional.empty()**.
- The client checks **isPresent()** or uses appropriate Optional operations before using Tooltip.

**Optional.empty() does not mean an error.** It is a valid result when Tooltip is unnecessary for the requested functionality. If the user **explicitly requested tooltips**, yet the factory returns Optional.empty(), then **the configuration is asking for an unsupported combination**, which the application must handle explicitly.

### Do not use Optional as an excuse to weaken core requirements

A design like the following weakens the contract when both types are required:

~~~java
// Anti-example if Button and Checkbox are always required:
interface TooWeakScreenFactory {
    Optional<Button> createButton();
    Optional<Checkbox> createCheckbox();
}
~~~

The client would have to handle **missing Button or Checkbox** in multiple places, even though no valid business screen looks like that. When a required element is missing, detect and report an error instead of making every product optional.

### Must an optional product always be a method on the main factory?

Not necessarily. There are several ways to model it:

| Design | When Appropriate | Trade-off |
| --- | --- | --- |
| **Optional<Tooltip> in ScreenFactory** | Few optional types, and most clients understand the Tooltip concept | Every concrete factory must implement the method and express absence |
| **Separate optional factory** (e.g., TooltipFactory) | Tooltip represents an independent functional group | Must manage the relationship between the secondary factory and main family |
| **Capability interface** (e.g., HoverTooltipSupport) | Only some families have specialized capabilities and you want to keep the base factory clean | Client must check capability or receive it via the composition root |
| **Well-defined Null Object** | A "do nothing" behavior genuinely satisfies the usage requirement | Can silently hide unsupported features if overused |

This lesson chooses **Optional<Tooltip>** so learners can clearly see the distinction between a **mandatory product** and a **potentially absent product** right in the contract.

## 4. Identifying unsupported combinations

A combination is rejected when **collaboration conditions cannot be jointly satisfied**, even if each individual product may be valid on its own.

### 4.1. Mixing two families

For example:

~~~java
// Anti-example: individual types match, but the two objects belong to different families.
Button button = new DesktopButton();
Checkbox checkbox = new TouchCheckbox();
~~~

Button is a Button, and Checkbox is a Checkbox; however, this pairing breaks the rule **"one screen uses one interaction family"**. Abstract Factory helps maintain consistency by creating the whole suite from **one concrete factory**. When objects come from plugins or legacy code, a **family token** can be checked at runtime.

### 4.2. Requesting a feature that the family lacks

For example, the user requests:

~~~text
family = touch
showHoverTooltip = true
~~~

The Touch family still creates valid Button and Checkbox instances, yet lacks a hover-based Tooltip. This is not a bug in Button or Checkbox; it is an **unsupported family × capability combination**. Silently omitting the tooltip when the user explicitly asked for it can violate actual requirements.

### 4.3. Two products in the same family can still conflict

Family identity is an important condition, yet **insufficient** to prove all combinations are valid. For instance, within one device family, two products might both report **FamilyId.DESKTOP**, yet one requires API v2 while the other only supports API v1. When there are extra constraints around version, protocol, dimensions, permissions, or capabilities, those constraints must be checked separately.

Thus rules should be separated into:

1. **Required types:** which product types must be present?
2. **Family:** do products paired together belong to a compatible family?
3. **Capabilities/features:** does that family support the enabled behavior?
4. **Cross-product constraints:** are the two variants compatible in protocol, version, or configuration?

Do not treat comparing a `familyId` string as **absolute proof** of behavioral compatibility.

## 5. Building a support matrix before writing the factory

For a given screen, construct a matrix with **families** as rows and **product types** as columns. Three symbols can be used:

- **R** (*required*): must provide a valid product.
- **O** (*optional, available*): the family can provide it; created/used only when needed.
- **N** (*not supported*): no valid variant of this type exists in the given family.

| Family / Type | Button | Checkbox | Hover Tooltip |
| --- | --- | --- | --- |
| Desktop | R | R | O |
| Touch | R | R | N |

**Note:** R/O/N is a notation for **documenting rules of a problem**, not mandatory Java language values. A product might be optional in application A yet required in application B.

Next, build the **feature request × family** matrix:

| Screen Configuration | Desktop | Touch | Explanation |
| --- | --- | --- | --- |
| Button + Checkbox | Supported | Supported | Both families satisfy required products |
| Button + Checkbox + hover tooltip | Supported | **Unsupported** | Touch does not provide hover tooltip capability |
| DesktopButton + TouchCheckbox | **Invalid** | **Invalid** | Mixes two families; cannot form a consistent suite |
| Missing Checkbox | **Invalid** | **Invalid** | Missing a required product type of SettingsScreen |

The two matrices answer two different questions: **can the factory create a given product type** and **is a specific configuration allowed to run**. Building only the first matrix can leave collaboration conflicts undetected.

### An easy-to-implement decision rule

~~~mermaid
flowchart TD
    A["Request to create SettingsScreen"] --> B{"Both Button and Checkbox present?"}
    B -->|No| X["Reject: missing required product"]
    B -->|Yes| C{"Products in the same family?"}
    C -->|No| Y["Reject: mixed product families"]
    C -->|Yes| D{"User requested tooltip?"}
    D -->|No| G["Render basic screen"]
    D -->|Yes| E{"Can factory create Tooltip?"}
    E -->|No| Z["Reject unsupported combination"]
    E -->|Yes| F{"Is Tooltip compatible?"}
    F -->|No| Z
    F -->|Yes| H["Render screen with tooltip"]
~~~

The diagram illustrates a **fail-fast policy**: when a feature is requested yet cannot be fulfilled, report an error while assembling the products instead of silently rendering a screen with missing functionality.

## 6. Complete Java example: required, optional, and rejecting invalid combinations

This example runs standalone in a single **Main.java** file using Java 8 or newer with no external libraries. Classes are nested for readability; real-world projects can split them into interfaces and classes across packages.

~~~java
import java.util.Objects;
import java.util.Optional;

public class Main {
    enum FamilyId {
        DESKTOP, TOUCH
    }

    // Each product can declare its family for verification during assembly.
    interface Product {
        FamilyId family();
        String render();
    }

    interface Button extends Product {
    }

    interface Checkbox extends Product {
    }

    interface Tooltip extends Product {
    }

    // Shared contract: Button and Checkbox are always required.
    // Tooltip may be absent, but must not return a null Optional.
    interface ScreenFactory {
        FamilyId family();
        Button createButton();
        Checkbox createCheckbox();
        Optional<Tooltip> createTooltip();
    }

    // ===== Desktop Family =====
    static final class DesktopButton implements Button {
        public FamilyId family() {
            return FamilyId.DESKTOP;
        }

        public String render() {
            return "[DESKTOP] Button (mouse)";
        }
    }

    static final class DesktopCheckbox implements Checkbox {
        public FamilyId family() {
            return FamilyId.DESKTOP;
        }

        public String render() {
            return "[DESKTOP] Checkbox (mouse)";
        }
    }

    static final class DesktopTooltip implements Tooltip {
        public FamilyId family() {
            return FamilyId.DESKTOP;
        }

        public String render() {
            return "[DESKTOP] Tooltip (hover)";
        }
    }

    static final class DesktopFactory implements ScreenFactory {
        public FamilyId family() {
            return FamilyId.DESKTOP;
        }

        public Button createButton() {
            return new DesktopButton();
        }

        public Checkbox createCheckbox() {
            return new DesktopCheckbox();
        }

        public Optional<Tooltip> createTooltip() {
            return Optional.of(new DesktopTooltip());
        }
    }

    // ===== Touch Family =====
    static final class TouchButton implements Button {
        public FamilyId family() {
            return FamilyId.TOUCH;
        }

        public String render() {
            return "[TOUCH] Button (touch)";
        }
    }

    static final class TouchCheckbox implements Checkbox {
        public FamilyId family() {
            return FamilyId.TOUCH;
        }

        public String render() {
            return "[TOUCH] Checkbox (touch)";
        }
    }

    static final class TouchFactory implements ScreenFactory {
        public FamilyId family() {
            return FamilyId.TOUCH;
        }

        public Button createButton() {
            return new TouchButton();
        }

        public Checkbox createCheckbox() {
            return new TouchCheckbox();
        }

        public Optional<Tooltip> createTooltip() {
            // Hover-based tooltip is not supported in the Touch family.
            return Optional.empty();
        }
    }

    // ===== Client uses only abstract contracts =====
    static final class SettingsScreen {
        private final Button button;
        private final Checkbox checkbox;
        private final Optional<Tooltip> tooltip;

        SettingsScreen(ScreenFactory factory, boolean requestTooltip) {
            Objects.requireNonNull(factory, "factory");
            FamilyId expected = Objects.requireNonNull(
                    factory.family(), "factory.family()");

            // The two required products must not be null and must share the same family.
            Button b = Objects.requireNonNull(
                    factory.createButton(), "Factory missing Button");
            Checkbox c = Objects.requireNonNull(
                    factory.createCheckbox(), "Factory missing Checkbox");
            checkFamily(expected, b, "Button");
            checkFamily(expected, c, "Checkbox");

            Optional<Tooltip> selectedTooltip = Optional.empty();
            if (requestTooltip) {
                Optional<Tooltip> available = Objects.requireNonNull(
                        factory.createTooltip(), "Factory returned null Optional");
                if (!available.isPresent()) {
                    throw new UnsupportedOperationException(
                            "Family " + expected + " does not support hover tooltip");
                }
                checkFamily(expected, available.get(), "Tooltip");
                selectedTooltip = available;
            }

            this.button = b;
            this.checkbox = c;
            this.tooltip = selectedTooltip;
        }

        private static void checkFamily(
                FamilyId expected, Product product, String kind) {
            if (product.family() != expected) {
                throw new IllegalArgumentException(
                        kind + " does not belong to factory family: " + expected);
            }
        }

        String render() {
            String result = button.render()
                    + System.lineSeparator() + checkbox.render();
            if (tooltip.isPresent()) {
                result += System.lineSeparator() + tooltip.get().render();
            }
            return result;
        }
    }

    public static void main(String[] args) {
        if (args.length > 2) {
            throw new IllegalArgumentException(
                    "Usage: java Main [desktop|touch] [tooltip]");
        }

        String familyName = args.length == 0 ? "desktop" : args[0];
        ScreenFactory factory;
        if ("desktop".equalsIgnoreCase(familyName)) {
            factory = new DesktopFactory();
        } else if ("touch".equalsIgnoreCase(familyName)) {
            factory = new TouchFactory();
        } else {
            throw new IllegalArgumentException(
                    "Unsupported family: " + familyName);
        }

        if (args.length == 2 && !"tooltip".equalsIgnoreCase(args[1])) {
            throw new IllegalArgumentException(
                    "Invalid option: " + args[1]);
        }
        boolean requestTooltip = args.length == 2;

        SettingsScreen screen = new SettingsScreen(
                factory, requestTooltip);
        System.out.println(screen.render());
    }
}
~~~

### 6.1. Running valid combinations

Save the code to **Main.java** in your working directory and compile:

~~~text
javac -encoding UTF-8 Main.java
~~~

Run the Desktop screen with only the two required products:

~~~text
java Main desktop
[DESKTOP] Button (mouse)
[DESKTOP] Checkbox (mouse)
~~~

Request Tooltip as well for the Desktop family:

~~~text
java Main desktop tooltip
[DESKTOP] Button (mouse)
[DESKTOP] Checkbox (mouse)
[DESKTOP] Tooltip (hover)
~~~

Run the Touch screen:

~~~text
java Main touch
[TOUCH] Button (touch)
[TOUCH] Checkbox (touch)
~~~

If no arguments are passed, the program defaults to Desktop and does not display a Tooltip.

### 6.2. Testing an unsupported combination

~~~text
java Main touch tooltip
~~~

The program throws **UnsupportedOperationException** with the message **"Family TOUCH does not support hover tooltip"**. The stack trace and exit code depend on the runtime environment.

This failure is **intentional behavior**: Touch Button and Checkbox are still valid, yet additionally requesting Tooltip violates the support matrix.

### 6.3. Three layers of validation in SettingsScreen

1. **Objects.requireNonNull** guards **required** products and prevents a factory from returning null instead of an Optional.
2. **checkFamily** compares each product's token against the factory's token to catch some **family-mixing** mistakes.
3. **Optional.isPresent()** distinguishes **no Tooltip** from **has Tooltip**, and throws a missing-capability error only when **requestTooltip=true**.

When `requestTooltip=false`, SettingsScreen **does not call** `createTooltip()`. This avoids instantiating an optional product when the client does not need it, which is particularly helpful if creating the real product is expensive.

**Limitation:** the family token only checks **the family identity self-reported by the object**. It does not prove that `render()` behavior is truly compatible. In a real system, protocol rules, versions, and other critical behaviors must be tested.

## 7. API options when a family lacks a variant

Suppose the company wants to develop a **Voice** family. This new family interacts via voice and **has no graphical Checkbox**. Should we implement VoiceFactory returning null from `createCheckbox()` so it can participate in ScreenFactory?

**No.** Because ScreenFactory currently defines Button and Checkbox as required. There are three better design directions depending on actual requirements:

1. **Exclude VoiceFactory from SettingsScreen's factory group** if this screen requires graphical controls. Voice may belong to a different abstraction.
2. **Design a higher-level interface**, such as SelectableOption or ConfirmAction, if the families can genuinely perform a shared behavior through different mechanisms.
3. **Split contracts by capability** if the problem has a shared core and completely independent feature groups, while avoiding interfaces created solely to ignore every unsupported method.

Which direction to choose depends on **the contract the client needs**, rather than a rule that every family must force-implement every product type.

### Why not overuse Null Object?

Null Object is useful when "doing nothing" is an **explicitly accepted** behavior. However, replacing a required Checkbox with a no-op object makes the user's selection action ineffective. In doing so, the system conceals an unfulfillable requirement.

Similarly, if the user explicitly requested a tooltip, silently returning Optional.empty() and skipping it without notice causes silent feature loss. The handling policy must reflect business semantics: **validly omit**, **use an approved alternative**, or **reject the configuration**.

### Should default methods in interfaces be used?

Java 8 allows an interface to define default methods:

~~~java
interface ScreenFactory {
    Button createButton();
    Checkbox createCheckbox();

    default Optional<Tooltip> createTooltip() {
        return Optional.empty();
    }
}
~~~

This can reduce the effort of updating existing concrete factories when adding **an optional product type**, provided you clearly document that Optional.empty() means **unsupported**. It also does not exempt you from updating clients/tests for the new rule. If Tooltip becomes **required** for every family, `default Optional.empty()` is no longer appropriate for that contract.

## 8. When extending families or product types

In Abstract Factory, **adding a family** and **adding a type** have different costs.

### Adding a new family to a stable contract

For example, creating **GamepadFactory** for a gaming controller:

- Check whether ScreenFactory genuinely fits the gamepad use case.
- If it does, provide **GamepadButton** and **GamepadCheckbox** to satisfy the two required types semantically.
- Decide whether Tooltip is supported, and return the appropriate Optional.
- Test all cross-product combinations before registering GamepadFactory for client use.

Do not declare a family **fully supported** just because classes implement interfaces; satisfying **screen invariants** is the real criterion.

### Adding a new product type to existing families

If the application needs a **required TextField**:

- Add the TextField interface and `createTextField()` to ScreenFactory.
- Provide matching DesktopTextField **and** TouchTextField.
- Update every concrete factory and screen test.

If TextField is **only optional**:

- Agree on screen behavior when TextField is absent.
- Use `Optional<TextField>` or a dedicated capability.
- Update the **support matrix** and corresponding feature-request test cases.

**Design insight:** Abstract Factory fits particularly well when the list of **core product types is relatively stable**, while the number of supported families may grow. If new types appear frequently and are absent from most families, consider splitting factory groups by responsibility or capability.

## 9. Testing key scenarios

A matrix containing multiple "supported/unsupported" cells should be verified with corresponding test cases rather than testing only one concrete factory.

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Basic Desktop | Select Desktop, do not request Tooltip | Creates matching-family Button and Checkbox |
| Desktop with Tooltip | Select Desktop, enable Tooltip | Creates all three products in the same family |
| Basic Touch | Select Touch, do not request Tooltip | Creates Button and Checkbox; screen is valid |
| Touch + Tooltip | Select Touch, request Tooltip | Rejects with a clear capability error |
| Factory missing Checkbox | Factory returns null for required type | Fails fast upon screen construction |
| Factory mixing DesktopButton with TouchCheckbox | Factory returns two different families | Family token check rejects it |
| Factory returns null Optional | `createTooltip()` returns null when called | Detects Optional contract violation |
| Invalid family name | Select an unregistered family | Rejects selection rather than silently switching families |

In a real Java project, you can use **JUnit** or an appropriate test framework to write assertions for each case. The demo code above allows manual testing of the three valid combinations and Touch + Tooltip; factory-bug cases require a mock/fake implementation or dedicated unit tests to reproduce.

### Limitations of checks

- **Type checks** confirm objects implement Button/Checkbox/Tooltip; they do not automatically prove **same family**.
- **Family token checks** catch some family-mismatch cases, yet rely on tokens self-reported by the objects.
- **Optional checks** confirm presence/absence of an optional product in the creation context.
- **Integration tests** verify constraints beyond types and tokens, such as initialization order, protocol version, resource lifecycle, and real behavior.

These safeguards complement one another. Never claim a combination is "guaranteed compatible" merely because it compiles or shares a familyId.

## 10. Common mistakes when designing a support matrix

**Mistake 1 — Treating every product as required.** Concrete factories are forced to write meaningless classes or throw UnsupportedOperationException from methods clients assume always succeed. Keep required constraints only where the business genuinely needs them.

**Mistake 2 — Treating every product as optional.** The API becomes flooded with Optional and clients must handle missing core components everywhere. Keep strong contracts for required products.

**Mistake 3 — Using null instead of Optional.empty().** Callers cannot distinguish an implementation bug from "product absent" and easily run into hard-to-diagnose NullPointerExceptions.

**Mistake 4 — Silently substituting a product from another family.** If Touch does not support hover tooltips, injecting DesktopTooltip into a Touch screen to avoid an error can break compatibility rules. Only use a substitute when the product is **genuinely compatible** and approved in requirements.

**Mistake 5 — Silently dropping a user request.** When Tooltip is requested yet unsupported, ignoring it without notification causes the UI to misrepresent the configuration. Clearly define the error policy or graceful feature negotiation.

**Mistake 6 — Treating the product-type matrix as exhaustive.** That matrix does not capture every constraint around protocol, version, or feature interactions. Add cross-product rules whenever business logic demands them.

## 11. Practice exercises

### Exercise A — Build a three-family matrix

Add the **TVRemote** family to the application. TVRemote has Button and Checkbox, but no hover tooltip. Write the R/O/N matrix, classify which combinations are valid, and explain why **DesktopTooltip should not be used** to fill the missing cell.

### Exercise B — Add an optional product type

Add a **HelpIcon** interface provided only by the Desktop family. Update the factory contract to return **Optional<HelpIcon>** and update SettingsScreen with the rule: if the help icon is not requested, do not create it; if requested when unsupported, return a clear error.

### Exercise C — Add a required product type

Suppose SettingsScreen requires a **TextField** for all configurations. Add TextField to the matrix, update the abstract factory and both concrete factories. Write a test for the case where a factory returns null or returns a TextField from the wrong family.

### Exercise D — Design a conflict rule

Within one screen family, both **Tooltip** and **ModalOverlay** can exist, yet they must not be active **at the same time** because they obscure content. Extend the feature-combination matrix and propose a validation point before rendering. Note: two products can belong to **the same family** and still conflict.

### Exercise E — Analyze alternative choices

The system needs to support Voice, yet Voice cannot provide a Checkbox under its current semantics. Compare three options: excluding Voice from SettingsScreen, designing a higher-level contract, or splitting client/factory by capability. Explain why **returning null from createCheckbox()** is not a proper fix.

## 12. Takeaways

- **Required products** are components the client needs to operate properly; a valid factory must supply them and never silently omit them.
- **Optional products** may be absent when a feature is not requested; express absence explicitly and instantiate only when needed.
- **Unsupported combinations** can stem from a family lacking a capability, mixing families, or compatibility constraints between products even within the same family.
- **Support matrices** are pre-coding design tools: they distinguish which products are available and which combinations of requests are valid.
- **Abstract Factory helps select and create a consistent family**, yet does not automatically guarantee every implementation obeys the contract or every component combination is compatible.

A sound design clarifies the boundary between **a missing required product**, **an absent optional product**, and **an unsupported configuration request**. As a result, clients can use Abstract Factory while retaining predictable behavior as the system expands to new product families.
