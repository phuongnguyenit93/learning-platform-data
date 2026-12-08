# Applying DIP, OCP, and ISP to Boundaries Between Client, Factory, and Product

> **Chapter:** Interface Design  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning Abstract Factory in Design Patterns.

## 1. Lesson Objectives

In the **Abstract Factory** design pattern, clients request creation of **related product types** through an abstract factory, while a concrete factory decides which variant of each product type to supply. This design closely relates to three SOLID principles:

- **DIP (Dependency Inversion Principle):** high-level business orchestration components and low-level implementation components both depend on suitable abstractions, rather than clients depending directly on concrete classes.
- **OCP (Open/Closed Principle):** identifies the parts that can be **extended with new implementations** without modifying stable consumer code, while acknowledging the places that still require edits.
- **ISP (Interface Segregation Principle):** a client should depend only on the methods it uses; do not force clients or implementations to deal with bloated interfaces carrying too many responsibilities.

After this lesson, you will be able to read an Abstract Factory design, locate the **client–factory–product boundaries**, analyze all three principles at each boundary, design right-sized interfaces, and evaluate the cost of **adding a product family** versus **adding a product type**.

## 2. Scenario: A Checkout UI with Multiple UI Families

Suppose a ticketing application has two UI component families:

| Product type | Light family | Dark family |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Dialog` | `LightDialog` | `DarkDialog` |
| Factory | `LightUIFactory` | `DarkUIFactory` |

The application has two clients:

1. **`CheckoutScreen`** needs **both `Button` and `Dialog`**: click the pay button and open a confirmation dialog. Both products must come from the same UI family.
2. **`QuickAction`** needs only **`Button`**: a small toolbar action with no need to create dialogs.

Later, a **High Contrast** family and additional product types such as `Tooltip` or `Slider` may be added.

Design requirements:

- `CheckoutScreen` logic must not contain `if (theme)` branches directly instantiating Light/Dark classes.
- Switching UI families must not require rewriting the action logic of either client.
- `QuickAction` must not depend on `Dialog` creation capabilities it does not use.
- For `CheckoutScreen`, the button and dialog must be created from the **same selected factory**.

This is a well-scoped example illustrating how DIP, OCP, and ISP **complement each other yet can lead to distinct design choices**.

## 3. Dependency Boundaries Diagram

```mermaid
flowchart TB
    subgraph Composition["Composition root - chooses family and wires dependencies"]
        Main["Application.main / chooseFactory"]
    end
    subgraph Client["Clients using products"]
        Checkout["CheckoutScreen"]
        Quick["QuickAction"]
    end
    subgraph Contract["Abstractions"]
        UIF["UIFactory"]
        BF["ButtonFactory"]
        DF["DialogFactory"]
        B["Button"]
        D["Dialog"]
    end
    subgraph Impl["Implementations"]
        LF["LightUIFactory"]
        DARKF["DarkUIFactory"]
        LIGHT["LightButton / LightDialog"]
        DARK["DarkButton / DarkDialog"]
    end

    Main -->|"selects and injects"| Checkout
    Main -->|"selects and injects"| Quick
    Main --> LF
    Main --> DARKF
    Checkout --> UIF
    Checkout --> B
    Checkout --> D
    Quick --> BF
    UIF -.->|"extends"| BF
    UIF -.->|"extends"| DF
    LF -.->|"implements"| UIF
    DARKF -.->|"implements"| UIF
    LF -->|"creates"| LIGHT
    DARKF -->|"creates"| DARK
    LIGHT -.->|"implements"| B
    LIGHT -.->|"implements"| D
    DARK -.->|"implements"| B
    DARK -.->|"implements"| D
```

The diagram shows:

- **DIP:** both clients point to the `UIFactory`, `ButtonFactory`, and product interface contracts, never calling concrete classes.
- **OCP:** adding `HighContrastUIFactory` and its concrete products requires no changes to existing interface-based consumer code.
- **ISP:** `QuickAction` depends only on `ButtonFactory`; `CheckoutScreen` uses `UIFactory` because it needs both product types from the same family.

The **composition root** is an intentional exception: it is allowed to know concrete factories in order to instantiate and pass implementations into clients. DIP does not demand that the entire program never mention `new LightUIFactory()`.

## 4. DIP: Inverting Dependencies at the Right Boundary

### 4.1. Wrong Dependency: Client Knows Concrete Variants

An initial design often puts theme selection right inside the screen:

```java
// Example to improve: each screen chooses concrete products itself.
final class CheckoutScreen {
    private final Button payButton;
    private final Dialog confirmDialog;

    CheckoutScreen(String theme) {
        if ("dark".equalsIgnoreCase(theme)) {
            payButton = new DarkButton();
            confirmDialog = new DarkDialog();
        } else {
            payButton = new LightButton();
            confirmDialog = new LightDialog();
        }
    }
}
```

The issue is not the mere existence of an `if`. The issue is that **high-level screen orchestration code depends on the names and constructors of concrete products**. When adding a theme, multiple screens may have to modify the same selection logic. Keeping button and dialog in the same family relies on developers remembering to update both branches.

### 4.2. Placing Abstractions at Usage Boundaries

Start with the product interfaces:

```java
interface Button {
    void click();
}

interface Dialog {
    void open();
}
```

And the product creation contract:

```java
interface UIFactory {
    Button createButton();
    Dialog createDialog();
}
```

The client uses the **injected** factory:

```java
final class CheckoutScreen {
    private final Button payButton;
    private final Dialog confirmDialog;

    CheckoutScreen(UIFactory factory) {
        payButton = factory.createButton();
        confirmDialog = factory.createDialog();
    }

    void submit() {
        payButton.click();
        confirmDialog.open();
    }
}
```

The wiring point chooses the family:

```java
UIFactory factory = new DarkUIFactory();
CheckoutScreen screen = new CheckoutScreen(factory);
screen.submit();
```

Now the two sides have distinct responsibilities:

| Side | Primary dependencies | Responsibility |
| --- | --- | --- |
| `CheckoutScreen` (high-level client) | `UIFactory`, `Button`, `Dialog` | Orchestrates screen actions |
| `UIFactory` (abstraction) | `Button`, `Dialog` | Defines creation capabilities for product types |
| `DarkUIFactory` (implementation) | `UIFactory`, `DarkButton`, `DarkDialog` | Creates the Dark family suite |
| `Application` (composition root) | Concrete factories and abstract factory | Reads config, selects family, and wires dependencies |

### 4.3. Source-Code Dependency Direction

Regarding **compile-time source-code dependencies**:

- The client knows `UIFactory` and **does not need to know** `DarkUIFactory`.
- Concrete factories implement `UIFactory`.
- The client receives `Button`/`Dialog` product interfaces; concrete products implement those interfaces.

Thus both high-level code and low-level implementations are organized around the contracts the client needs. That is what DIP means in this situation.

**A subtle point:** placing an interface in a package named `api` does not automatically achieve DIP. If the interface exposes concrete classes, such as `DarkButton createButton()`, the client is still tied to Dark. Similarly, if the client accepts `UIFactory` and then casts the product to `DarkButton`, the dependency boundary is broken again.

### 4.4. Do Not Equate DIP with Dependency Injection

**DIP is a design principle about dependency direction.** **Dependency injection (DI)** is a technique for supplying dependencies from outside, often via constructors or a wiring framework.

In the example, the `CheckoutScreen(UIFactory factory)` constructor is **constructor injection**; it supports DIP, yet DIP does not require a DI framework.

A project can use a DI framework and still violate DIP if clients directly request `DarkUIFactory` or inspect concrete types inside business logic.

## 5. OCP: Extending Product Families with Minimal Client Edits

### 5.1. Extending Along the Family Axis

Suppose the application adds the `HighContrast` family:

| Product type | Light | Dark | High Contrast |
| --- | --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` | `HighContrastButton` |
| `Dialog` | `LightDialog` | `DarkDialog` | `HighContrastDialog` |
| Factory | `LightUIFactory` | `DarkUIFactory` | `HighContrastUIFactory` |

If existing interfaces still meet requirements, we can implement:

```java
final class HighContrastUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new HighContrastButton();
    }

    @Override
    public Dialog createDialog() {
        return new HighContrastDialog();
    }
}
```

`CheckoutScreen` and `submit()` **remain untouched**. This is the OCP benefit of Abstract Factory along the **product family** extension axis: usage code stays stable while new families are added via new implementations.

**Do not claim “zero lines of code modified.”** The composition root or registry may need an update so users can select `high-contrast`. OCP focuses on confining edits to **configuration/wiring points**, rather than letting changes ripple across business orchestration in many clients.

### 5.2. Closed Boundaries and Open Extension Points

```mermaid
flowchart TD
    A["Requirement to support High Contrast family"] --> B["Create HighContrastButton and HighContrastDialog"]
    B --> C["Create HighContrastUIFactory"]
    C --> D["Update composition root / registry"]
    D --> E["CheckoutScreen uses UIFactory as before"]
    E --> F["Run contract tests and compatibility tests"]
```

This design pays off when:

- The system is expected to add more themes, vendors, or platforms.
- **Product types are relatively stable**, e.g., multiple families all have Button and Dialog.
- Clients should continue operating through the same contract.

### 5.3. OCP Does Not Mean Everything Is Easy to Add

If a new requirement adds a **`Tooltip` product type** across all families, the existing abstract factory cannot create it. You typically must:

1. Add the `Tooltip` interface.
2. Add `Tooltip createTooltip()` to the abstract factory.
3. Add `LightTooltip`, `DarkTooltip`, and variants for all remaining families.
4. Update **every concrete factory** implementing the contract.
5. Extend tests and the clients that actually need tooltips.

| Change | Parts usually kept stable | Parts that must be extended/modified |
| --- | --- | --- |
| **Add High Contrast family** | Product interfaces, `UIFactory`, client code | One concrete factory, new family's products, selection point, tests |
| **Add Tooltip type** | Many clients not using tooltips | Abstract product, abstract factory, concrete products, and **every concrete factory** |
| **Change Button contract** | Existing code may not remain untouched | Interfaces, implementations, and affected clients according to change scope |

OCP means **designing for extensibility along the primary axes of change**, not predicting and preventing every future edit.

## 6. ISP: Clients Depend Only on Capabilities They Use

### 6.1. Signs of an Overly Broad Interface

Suppose the entire system uses one shared interface:

```java
interface MegaUIFactory {
    Button createButton();
    Dialog createDialog();
    Tooltip createTooltip();
    Chart createChart();
    AudioPlayer createAudioPlayer();
}
```

A client needing only a button is still coupled to an abstraction defining dialogs, tooltips, charts, and audio players. Whenever the contract grows by another product type, implementations must be updated, and clients can be impacted by changes to capabilities they never use.

ISP advises organizing **interfaces around client needs**. We can split them:

```java
interface ButtonFactory {
    Button createButton();
}

interface DialogFactory {
    Dialog createDialog();
}

interface UIFactory extends ButtonFactory, DialogFactory {
    // Composite contract: products from the same UI family.
}
```

Now:

- `QuickAction` accepts only `ButtonFactory`.
- `CheckoutScreen` accepts `UIFactory` because it needs both `Button` and `Dialog` from **the same family**.
- Each concrete family factory implements `UIFactory`, thereby supplying both capabilities.

### 6.2. ISP Does Not Always Mean “One Method per Interface”

If `Button` and `Dialog` must be created consistently along one theme axis, a **composite factory** like `UIFactory` still adds value. Do not replace it with two completely independent factories and let `CheckoutScreen` receive a Light `ButtonFactory` and a Dark `DialogFactory` without constraint.

ISP aims for **abstractions small enough for each client group**, whereas Abstract Factory aims for **product family consistency**. A sound approach is usually:

- Define small **capability interfaces** for clients needing only a subset.
- Provide a **composite family factory** for workflows needing multiple product types from the same family.
- Let the composition root supply the appropriate interface to each client.

### 6.3. ISP Also Applies to Product Interfaces

For example, a `Dialog` interface packed with capabilities:

```java
// May be too broad if clients only need open/close.
interface HugeDialog {
    void open();
    void close();
    void playVideo();
    void exportPdf();
    void recordAudio();
}
```

If a dialog kind only confirms actions, it should not have to pretend to support `playVideo()` or `recordAudio()`. Consider splitting abstractions such as `Dialog` (open/close), `VideoPlayer` (play video), and `DocumentExporter` (export files) according to what client groups actually need.

**However:** do not split every single small method into its own interface when behaviors form one cohesive business contract. ISP has no numeric rule on maximum methods per interface.

## 7. Complete Java 17 Example: Combining DIP, OCP, and ISP

The following example demonstrates a structure with three families: `Light`, `Dark`, and `HighContrast`. `CheckoutScreen` uses the composite factory, while `QuickAction` requires only `ButtonFactory`.

Save as `SolidAbstractFactoryDemo.java`:

```java
import java.util.Objects;

public class SolidAbstractFactoryDemo {
    // Abstract products: clients use only shared behaviors.
    interface Button {
        String click();
    }

    interface Dialog {
        String open();
    }

    // Small capability interfaces for specific client groups.
    interface ButtonFactory {
        Button createButton();
    }

    interface DialogFactory {
        Dialog createDialog();
    }

    // Composite Abstract Factory: creates one UI family.
    interface UIFactory extends ButtonFactory, DialogFactory {
    }

    static final class LightButton implements Button {
        @Override
        public String click() {
            return "[Light] Đã nhấn nút";
        }
    }

    static final class LightDialog implements Dialog {
        @Override
        public String open() {
            return "[Light] Đã mở hộp thoại";
        }
    }

    static final class DarkButton implements Button {
        @Override
        public String click() {
            return "[Dark] Đã nhấn nút";
        }
    }

    static final class DarkDialog implements Dialog {
        @Override
        public String open() {
            return "[Dark] Đã mở hộp thoại";
        }
    }

    static final class HighContrastButton implements Button {
        @Override
        public String click() {
            return "[HighContrast] Đã nhấn nút";
        }
    }

    static final class HighContrastDialog implements Dialog {
        @Override
        public String open() {
            return "[HighContrast] Đã mở hộp thoại";
        }
    }

    // Concrete factories create only products of their own family.
    static final class LightUIFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new LightButton();
        }

        @Override
        public Dialog createDialog() {
            return new LightDialog();
        }
    }

    static final class DarkUIFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new DarkButton();
        }

        @Override
        public Dialog createDialog() {
            return new DarkDialog();
        }
    }

    static final class HighContrastUIFactory implements UIFactory {
        @Override
        public Button createButton() {
            return new HighContrastButton();
        }

        @Override
        public Dialog createDialog() {
            return new HighContrastDialog();
        }
    }

    // Client needing two products from the same family.
    static final class CheckoutScreen {
        private final Button payButton;
        private final Dialog confirmDialog;

        CheckoutScreen(UIFactory factory) {
            Objects.requireNonNull(factory, "factory");
            payButton = factory.createButton();
            confirmDialog = factory.createDialog();
        }

        void submit() {
            System.out.println(payButton.click());
            System.out.println(confirmDialog.open());
        }
    }

    // Client needing only one capability, not DialogFactory.
    static final class QuickAction {
        private final Button actionButton;

        QuickAction(ButtonFactory factory) {
            Objects.requireNonNull(factory, "factory");
            actionButton = factory.createButton();
        }

        void run() {
            System.out.println(actionButton.click());
        }
    }

    // Composition root: legitimate place to know concrete factories.
    static UIFactory chooseFactory(String theme) {
        return switch (theme.toLowerCase(java.util.Locale.ROOT)) {
            case "light" -> new LightUIFactory();
            case "dark" -> new DarkUIFactory();
            case "high-contrast" -> new HighContrastUIFactory();
            default -> throw new IllegalArgumentException(
                    "Theme không hỗ trợ: " + theme);
        };
    }

    public static void main(String[] args) {
        String theme = args.length == 0 ? "high-contrast" : args[0];
        UIFactory factory = chooseFactory(theme);

        CheckoutScreen checkout = new CheckoutScreen(factory);
        QuickAction quickAction = new QuickAction(factory);

        checkout.submit();
        quickAction.run();
    }
}
```

Compile and run with JDK 17+:

```bash
javac SolidAbstractFactoryDemo.java
java SolidAbstractFactoryDemo high-contrast
```

Expected output:

```text
[HighContrast] Đã nhấn nút
[HighContrast] Đã mở hộp thoại
[HighContrast] Đã nhấn nút
```

Changing the argument to `light` or `dark` switches the implementation suite in `chooseFactory()`; both clients run the exact same processing logic.

### Mapping the Three Principles in the Code

| Principle | Evidence in the example | Direct benefit |
| --- | --- | --- |
| **DIP** | `CheckoutScreen(UIFactory)`, `QuickAction(ButtonFactory)`, and product interfaces | Client code does not import/instantiate Light/Dark/HighContrast products |
| **OCP** | `HighContrastUIFactory` implements the existing contract; `CheckoutScreen.submit()` unchanged | Add families via new implementations and update only the selection point |
| **ISP** | `ButtonFactory` and `DialogFactory`; `UIFactory` extends both | Clients using one capability can request the smaller interface |
| **Abstract Factory constraint** | `CheckoutScreen` retrieves both products from one `UIFactory` | Prevents mixing products from different families |

**Limitation:** the code above does not prove at the type-system level that a concrete factory can never return the wrong family. For example, `HighContrastUIFactory.createDialog()` could return `DarkDialog` and still satisfy the `Dialog` type. Contract tests and compatibility tests are needed for each family.

## 8. Analyzing Difficult Design Choices

### 8.1. Should `UIFactory` Always Be Split into Small Factories?

**Not necessarily.** If every client in the system needs the full product suite and the set of product types is stable, a single `UIFactory` can be the simplest to understand.

Splitting capability interfaces is helpful when there are clear clients needing only a small subset, when multiple implementations do not share the same capabilities, or when changes in one capability group frequently impact unrelated clients unnecessarily.

Even with smaller interfaces, the **composite concrete factory** must still guarantee its products belong to the same family. Do not apply ISP in a way that breaks Abstract Factory's core invariant.

### 8.2. Does a Client Receiving `ButtonFactory` Always Get the Right Theme's Button?

`QuickAction` knows only `ButtonFactory`; it cannot verify on its own that the supplied factory matches the current theme. That decision belongs to the composition root.

If the same screen scope needs synchronized products, the wiring component must supply the same family decision. Using a mutable global singleton factory does not automatically guarantee consistency across requests or sessions either.

### 8.3. Why Not Pass `theme` into the Client?

```java
// Do not push theme configuration logic back into the client.
void submit(String theme) {
    if ("dark".equals(theme)) {
        new DarkButton().click();
    } else {
        new LightButton().click();
    }
}
```

This makes the client depend on concrete products again. You may keep `theme` as presentation data when the client genuinely needs it, but **creating the product suite** should be handled by the selected factory.

### 8.4. Does Every Class Need an Interface?

No. DIP and ISP do not require every class to have a “mirror” interface with a single implementation. Introduce abstractions when there is a **stable usage contract** or when implementation differences represent an axis of change to hide.

Pure data value objects, internal helpers, or classes not sitting at a substitution boundary often do not need separate interfaces.

## 9. Anti-Patterns: Signs of Misapplying DIP, OCP, or ISP

### Mistake 1 — Abstract Factory Exposing Concrete Products

```java
interface UIFactory {
    DarkButton createButton(); // Client is still locked to Dark.
}
```

This is an interface in syntax only and fails to protect the dependency boundary. Return `Button` and let concrete factories choose the implementation.

### Mistake 2 — Casting to Call Family-Specific Behavior

```java
Button button = factory.createButton();
((DarkButton) button).enableDarkGlow(); // Breaks substitutability.
```

If clients need a shared capability, model it with an appropriate contract. If it is a detail specific to one family, handle it on the implementation/configuration side. Do not add chains of `instanceof` checks to patch each family.

### Mistake 3 — Throwing `UnsupportedOperationException` to Bypass ISP

```java
final class LegacyFactory implements MegaUIFactory {
    @Override
    public Chart createChart() {
        throw new UnsupportedOperationException("Không hỗ trợ chart");
    }
    // Other methods...
}
```

If clients are promised that `createChart()` is always available yet an implementation cannot provide it, the contract does not match actual capabilities. Revisit factory scope, split appropriate capabilities, or model optional capabilities explicitly.

### Mistake 4 — Splitting Factories So Clients Mix Two Families

```java
// Both factories are valid individually, but come from different sources.
Button button = lightButtonFactory.createButton();
Dialog dialog = darkDialogFactory.createDialog();
```

ISP is not license to discard the **same-family** constraint. For clients coordinating multiple products, accept a composite `UIFactory` or use an appropriate compatibility-enforcing mechanism.

### Mistake 5 — Demanding Absolute OCP

“Adding any new product without touching any interface” is an unrealistic expectation for an Abstract Factory with fixed interfaces. Every time a **product type** is added to the mandatory suite, the contract must reflect the new type and every concrete factory must fulfill it.

Dynamic registry designs can reduce signature changes, but at the cost of losing static type checking and increasing runtime verification burden. Do not pick a dynamic registry solely to avoid ever editing an interface.

### Mistake 6 — Creating Dozens of Tiny Unused Interfaces

Splitting `ButtonFactory`, `DialogFactory`, `ChartFactory`, and `TooltipFactory`, then making every client arbitrarily wire multiple factories together increases complexity and risks mismatched families.

ISP should be grounded in **real client groups and needs**. A composite factory with a clear responsibility remains a valuable abstraction.

## 10. Design Review Workflow Based on the Three Principles

When reviewing a pull request involving Abstract Factory, follow these steps in order:

### Step 1 — Identify Clients, Families, and Products

Draw the **product type × product family** matrix. Note which clients need one type, which need multiple types, and the compatibility invariants for each scope.

### Step 2 — Check DIP at Each Client

Inspect constructors, fields, return types, imports, and method bodies:

- Does the client call `new LightButton()` or `new DarkDialog()`?
- Does the client depend on `LightUIFactory` instead of `UIFactory` unnecessarily?
- Do product interfaces expose concrete return types?
- Does the client use `instanceof` or cast to implementations?

Distinguish the **composition root** (permitted to know concrete classes) from **client logic** (must use abstractions). Do not treat searching for the `new` keyword as an absolute ban.

### Step 3 — Check OCP via an Add-Family Scenario

Assume `HighContrastUIFactory` is being added:

- Do `CheckoutScreen` or `QuickAction` need modifications?
- Must conditionals be added across multiple clients?
- Are changes confined to creating implementations, registering/selecting the factory, and tests?

If multiple clients must change just to add a family under the same contract, boundaries may not be cleanly separated.

### Step 4 — Check ISP Using a Client Capability Matrix

| Client | Needs Button? | Needs Dialog? | Appropriate interface |
| --- | ---: | ---: | --- |
| `QuickAction` | Yes | No | `ButtonFactory` |
| `CheckoutScreen` | Yes | Yes, must match family | Composite `UIFactory` |
| `ConfirmationDialogOnly` | No | Yes | `DialogFactory` |

If a client needs only one capability yet depends on a large interface, consider whether a **narrower abstraction** is warranted. If two products must stay in sync, ensure narrower interfaces do not accidentally break the family constraint.

### Step 5 — Verify Implementations and Run Tests

- Each concrete factory must create complete, right-family products.
- Products must satisfy shared behavioral contracts.
- Clients must work with fake factories in tests without needing concrete Light/Dark classes.
- Adding a new family must continue passing shared contract tests and compatibility tests.
- Factory selection points must include cases for configuring new families and handling unsupported values.

A design can **satisfy DIP in its signatures** yet still produce the wrong family at runtime; that is why both structure and behavior must be verified.

## 11. Illustrative Testing with Fake Factories

To test that clients depend only on abstractions, pass a fake factory:

```java
// Sketch; uses the same interfaces from the previous example.
final class FakeUIFactory implements UIFactory {
    int buttonsCreated;
    int dialogsCreated;

    @Override
    public Button createButton() {
        buttonsCreated++;
        return () -> "Fake button clicked";
    }

    @Override
    public Dialog createDialog() {
        dialogsCreated++;
        return () -> "Fake dialog opened";
    }
}
```

Because `Button` and `Dialog` in the example are single-method functional interfaces, lambdas can be used.

When instantiating `CheckoutScreen` with `FakeUIFactory`, the button and dialog creation counts should match the client's usage; this confirms both types are requested without needing `LightUIFactory`. When instantiating `QuickAction`, the fake factory only needs to provide `ButtonFactory`.

Example verifying interface narrowness:

```java
final class FakeButtonFactory implements ButtonFactory {
    @Override
    public Button createButton() {
        return () -> "Quick action";
    }
}

QuickAction action = new QuickAction(new FakeButtonFactory());
action.run();
```

`FakeButtonFactory` does not have to implement `createDialog()`. That is a simple demonstration of ISP's benefit.

However, fake factories test only **client decoupling**. They do not replace testing that `DarkUIFactory` actually creates `DarkButton`, `DarkDialog`, or compatible products. That belongs in contract tests and compatibility tests on each real factory.

## 12. Practice Exercise: Cross-Platform UI System

Suppose an application runs on **Windows** and **macOS**, and each platform has `Button`, `Dialog`, and `NotificationBadge`. Products must match the same platform within a single screen.

There are three clients:

- `CheckoutScreen` needs `Button` and `Dialog` from the same platform.
- `NotificationCounter` needs only `NotificationBadge`.
- `SettingsScreen` needs all three types.

### Tasks

1. Build the matrix of three product types across the two Windows/macOS families.
2. Sketch `Button`, `Dialog`, `NotificationBadge`, and a composite abstract factory.
3. Identify sensible small capability interfaces for `NotificationCounter` and explain why `CheckoutScreen` should receive a factory guaranteeing the same family.
4. Rewrite a `CheckoutScreen` currently calling `new WindowsButton()` and `new WindowsDialog()` into an abstraction-based client; point out where DIP applies.
5. Add the `Linux` family. List the new classes and factory selection point to update; explain which parts stay stable per OCP.
6. Add a mandatory `Slider` product type for all families; show why the abstract factory and every concrete factory must change.
7. Suppose `LinuxNotificationBadge` is not yet supported while a client still requests this capability. Propose how to make the contract explicit instead of returning `null` or throwing an unexpected `UnsupportedOperationException`.
8. State at least three test cases: client substitutability, intra-family compatibility, and verifying the new factory is registered.

### Design Hint

One possible declaration layout:

```java
interface ButtonFactory {
    Button createButton();
}

interface DialogFactory {
    Dialog createDialog();
}

interface BadgeFactory {
    NotificationBadge createBadge();
}

// When needing to guarantee a product suite for the same platform:
interface PlatformUIFactory
        extends ButtonFactory, DialogFactory, BadgeFactory {
}
```

Then `NotificationCounter` takes only `BadgeFactory`; `SettingsScreen` takes `PlatformUIFactory`. For `CheckoutScreen`, it can take `PlatformUIFactory` or a composite interface designed for the Button/Dialog pair, as long as **supplying the implementation preserves the same-family constraint**.

## 13. Self-Assessment Rubric

| Criterion | Max points | Passing indicator |
| --- | ---: | --- |
| **DIP** | 25 | Clients use only factory/product interfaces at defined boundaries; distinguishes composition root |
| **OCP** | 25 | Adding a new family requires no client logic edits; understands limits when adding product types |
| **ISP** | 20 | Small clients receive only needed capabilities; composite factory used when same family is required |
| **Compatibility** | 20 | Never mixes products from different families; includes behavioral and family-consistency tests |
| **Explainability and testing** | 10 | Provides change scenarios, fake factories, and a review workflow |
| **Total** | **100** | |

## 14. Project Adoption Checklist

- [ ] Clearly defined product types, families, and compatibility invariants.
- [ ] Clients use factory/product interfaces instead of instantiating concrete products directly.
- [ ] Interfaces do not expose concrete classes in return types without clear justification.
- [ ] The composition root is responsible for choosing the concrete factory and passing it to clients.
- [ ] Adding a **new family** does not force edits to orchestration code in clients using shared contracts.
- [ ] When adding a **product type**, impact across all concrete factories has been reviewed.
- [ ] Each client depends only on the product-creation capabilities it actually needs.
- [ ] Clients needing coordinated products do not accept independent factories that risk family mismatches.
- [ ] Missing capabilities are never hidden behind `null`, silent no-op defaults, or unexpected exceptions.
- [ ] Contract tests exist for products, compatibility tests exist for same-family suites, and integration tests exist for factory selection.

**Takeaway:** In Abstract Factory, **DIP** keeps clients depending on the right contracts; **OCP** concentrates adding **product families** in implementations and wiring points; **ISP** keeps interfaces right-sized for each client group. Applying all three must always protect the pattern's core invariant: **products coordinated within the same scope must belong to a compatible family**.
