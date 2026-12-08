# Describing Invariants That Every Product in the Same Family Must Obey

In the module `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` (*Learning about Abstract Factory in design patterns*), the concept of a **product family** is the foundation of the **Abstract Factory** pattern. A family is not merely a collection of classes with similar names like `LightButton` and `LightDialog`: products in a family must obey **shared rules** so they can be used together consistently.

This lesson belongs to the **Product Families** chapter. We will define **family-level invariants**, distinguish them from individual product-type contracts, express invariants as verifiable criteria, and use a Java example to demonstrate how concrete factories uphold them when creating `Button` and `Dialog`.

## 1. What is an invariant of a product family?

An **invariant** is a condition that must always hold true within a defined scope. With Abstract Factory, we care about the conditions that must hold for **the suite of products created by a single concrete factory**.

Suppose an application supports **Light** and **Dark** themes, each consisting of two product types:

| Product Type | Light Family | Dark Family |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Dialog` | `LightDialog` | `DarkDialog` |
| Family Factory | `LightFactory` | `DarkFactory` |

For a concrete factory `F`, let:

- `b = F.createButton()` be the button created by the factory;
- `d = F.createDialog()` be the dialog created by the same factory;
- `family(x)` be the family identity to which an object belongs.

The first key invariant can be expressed as:

```text
family(b) = family(d) = family(F)
```

In other words, **every related product type must belong to the chosen family**. If `LightFactory` returns a `LightButton` and a `DarkDialog`, the invariant is violated even though both objects implement the right interfaces.

A family typically also has **design and behavioral invariants**, such as a shared color palette, interaction conventions, and accessibility policies. Concrete invariants must come from **system requirements**. Abstract Factory itself **does not dictate** which colors are valid or how a dialog must render.

> Distinguish carefully: **"belonging to the same family"** does not mean all products must be **identical**. Button and Dialog have different functions and dimensions; what is mandatory is that attributes needing coordination between them are **compatible according to the family's contract**.

## 2. Invariants that commonly need to be defined

For a UI suite, the development team can document invariants as follows:

| Invariant Category | Example Requirement Within the Same Family | How to Verify |
| --- | --- | --- |
| **Family identity** | Light factory never creates Dark products | Inspect each product creation method |
| **Theme and design tokens** | Button and Dialog use the same palette/typography version of the chosen theme | Compare style config; UI testing |
| **Interaction rules** | Shared focus, disabled, keyboard navigation, and state feedback conventions | Behavioral and integration testing |
| **Collaboration capability** | Button can trigger Dialog operations via shared interfaces | Contract tests and interaction flows |
| **Dependent resources** | Components use compatible icon sets, formats, or adapters | Check resources/config supplied by factory |
| **Accessibility** | Components meet accessibility criteria defined for the UI suite | Contrast, labels, focus, keyboard checks with proper tools |
| **Lifecycle and environment** | Widgets are created in the matching context/toolkit without using closed resources | Integration testing and lifecycle checks |

Not every project needs every row. For example, a parser/serializer family might require invariants on **data format and protocol version** instead of colors. The general rule is to identify attributes **whose mismatch would prevent products in the same suite from working properly together**.

### Three contract layers to separate clearly

1. **Product-type contract:** `Button` can render/handle button clicks; `Dialog` can render a dialog. This contract applies to **every family**.
2. **Family-level contract:** products from the same factory use the right **context and policies of that family**; e.g., both Button and Dialog belong to the Dark theme.
3. **Client business contract:** the screen can perform its task, e.g., "Save settings and show confirmation," through interfaces without checking concrete class names.

Checking only whether a class `implements Button` or `implements Dialog` verifies only **part of the product-type contract**. It does not prove the family-level invariant.

## 3. Where invariants are defined and maintained

```mermaid
flowchart TD
    A["Composition root selects a concrete factory"] --> B["LightFactory or DarkFactory"]
    B --> C["Shared UiTokens config for the family"]
    C --> D["Button belonging to chosen family"]
    C --> E["Dialog belonging to chosen family"]
    D --> F["Client uses Button via interface"]
    E --> F
    F --> G["Verify interaction contract"]
    B --> H["Test: factory creates the right product suite"]
```

In this design:

- **Abstract product** defines common operations the client can call.
- **Abstract factory** defines which **types** of products must be created.
- **Concrete product** implements the family's behavior and conventions.
- **Concrete factory** centralizes creating the matching suite and can pass **a shared immutable configuration** to its products.
- **Client** requests all related objects through the same factory, avoiding mixing products from two families.
- **Tests** verify both type-contract adherence and rules the compiler cannot see.

Using a shared configuration object is **an implementation technique**, not a mandatory condition of Abstract Factory. Other projects might pass equivalent configuration values rather than sharing a single reference.

## 4. Java example: Light and Dark sharing per-family configuration

We define `UiTokens` holding theme, background, foreground, and accent colors. Each concrete factory holds **one immutable `UiTokens` object** and passes that same object to both its Button and Dialog.

Thus, the example chooses an invariant that **can be verified automatically**:

```text
button.tokens().theme == factory.family()
dialog.tokens().theme == factory.family()
button.tokens() == dialog.tokens()   // Same reference in this example
```

The third line is a **convention specific to this lesson's implementation**. In another system, two separate token objects with equal values could also be valid. Sharing a reference is safe here because `UiTokens` has no state-mutating methods.

Save the entire listing below as `ProductFamilyInvariantsDemo.java`:

```java
import java.util.Locale;
import java.util.Objects;

public class ProductFamilyInvariantsDemo {

    enum Theme {
        LIGHT, DARK
    }

    // Immutable style config shared within each factory.
    static final class UiTokens {
        final Theme theme;
        final String background;
        final String foreground;
        final String accent;

        UiTokens(Theme theme, String background,
                 String foreground, String accent) {
            this.theme = Objects.requireNonNull(theme, "theme");
            this.background =
                    Objects.requireNonNull(background, "background");
            this.foreground =
                    Objects.requireNonNull(foreground, "foreground");
            this.accent = Objects.requireNonNull(accent, "accent");
        }
    }

    // Abstract products expose behavior and shared style.
    interface StyledProduct {
        UiTokens tokens();
    }

    interface Button extends StyledProduct {
        String render(String label);
    }

    interface Dialog extends StyledProduct {
        String render(String question);
    }

    interface UiFactory {
        Theme family();
        Button createButton();
        Dialog createDialog();
    }

    // Helper base class to reuse configuration in concrete products.
    static abstract class TokenizedProduct implements StyledProduct {
        private final UiTokens tokens;

        TokenizedProduct(UiTokens tokens) {
            this.tokens = Objects.requireNonNull(tokens, "tokens");
        }

        @Override
        public final UiTokens tokens() {
            return tokens;
        }
    }

    // Concrete products of the Light family.
    static final class LightButton
            extends TokenizedProduct implements Button {
        LightButton(UiTokens tokens) {
            super(tokens);
        }

        @Override
        public String render(String label) {
            return "[Light] Button (accent="
                    + tokens().accent + "): " + label;
        }
    }

    static final class LightDialog
            extends TokenizedProduct implements Dialog {
        LightDialog(UiTokens tokens) {
            super(tokens);
        }

        @Override
        public String render(String question) {
            return "[Light] Dialog (fg=" + tokens().foreground
                    + ", bg=" + tokens().background + "): " + question;
        }
    }

    // Concrete products of the Dark family.
    static final class DarkButton
            extends TokenizedProduct implements Button {
        DarkButton(UiTokens tokens) {
            super(tokens);
        }

        @Override
        public String render(String label) {
            return "[Dark] Button (accent="
                    + tokens().accent + "): " + label;
        }
    }

    static final class DarkDialog
            extends TokenizedProduct implements Dialog {
        DarkDialog(UiTokens tokens) {
            super(tokens);
        }

        @Override
        public String render(String question) {
            return "[Dark] Dialog (fg=" + tokens().foreground
                    + ", bg=" + tokens().background + "): " + question;
        }
    }

    // Two concrete factories creating complete theme-consistent product suites.
    static final class LightFactory implements UiFactory {
        private final UiTokens tokens =
                new UiTokens(Theme.LIGHT, "#FFFFFF", "#111111", "#0055AA");

        @Override
        public Theme family() {
            return Theme.LIGHT;
        }

        @Override
        public Button createButton() {
            return new LightButton(tokens);
        }

        @Override
        public Dialog createDialog() {
            return new LightDialog(tokens);
        }
    }

    static final class DarkFactory implements UiFactory {
        private final UiTokens tokens =
                new UiTokens(Theme.DARK, "#161616", "#F5F5F5", "#84B6FF");

        @Override
        public Theme family() {
            return Theme.DARK;
        }

        @Override
        public Button createButton() {
            return new DarkButton(tokens);
        }

        @Override
        public Dialog createDialog() {
            return new DarkDialog(tokens);
        }
    }

    // Client knows only interfaces, not Light/Dark class names.
    static final class SettingsScreen {
        private final UiFactory factory;

        SettingsScreen(UiFactory factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        String render() {
            Button save = factory.createButton();
            Dialog confirm = factory.createDialog();
            return save.render("Save settings") + "\n"
                    + confirm.render("Confirm save?");
        }
    }

    // Verify specific invariants of this example.
    static void verifyFamilyInvariant(UiFactory factory) {
        Button button = Objects.requireNonNull(
                factory.createButton(), "button");
        Dialog dialog = Objects.requireNonNull(
                factory.createDialog(), "dialog");

        if (button.tokens().theme != factory.family()
                || dialog.tokens().theme != factory.family()) {
            throw new AssertionError("Product does not match factory theme");
        }

        if (button.tokens() != dialog.tokens()) {
            throw new AssertionError(
                    "Two products do not share the same UiTokens instance");
        }

        if (button.render("Save").isEmpty()
                || dialog.render("Confirm").isEmpty()) {
            throw new AssertionError("Invalid product behavior");
        }
    }

    // Additional check for concrete product mapping at factory boundary.
    static void verifyConcreteFamilies() {
        UiFactory light = new LightFactory();
        UiFactory dark = new DarkFactory();

        verifyFamilyInvariant(light);
        verifyFamilyInvariant(dark);

        if (!(light.createButton() instanceof LightButton)
                || !(light.createDialog() instanceof LightDialog)) {
            throw new AssertionError("LightFactory mixed product families");
        }
        if (!(dark.createButton() instanceof DarkButton)
                || !(dark.createDialog() instanceof DarkDialog)) {
            throw new AssertionError("DarkFactory mixed product families");
        }
    }

    static UiFactory selectFactory(String theme) {
        String key = Objects.requireNonNull(theme, "theme")
                .trim().toLowerCase(Locale.ROOT);
        switch (key) {
            case "light":
                return new LightFactory();
            case "dark":
                return new DarkFactory();
            default:
                throw new IllegalArgumentException(
                        "Unsupported theme: " + theme);
        }
    }

    public static void main(String[] args) {
        verifyConcreteFamilies();
        System.out.println("PASS: Light and Dark preserve defined invariants");

        String theme = args.length == 0 ? "light" : args[0];
        UiFactory factory = selectFactory(theme);
        System.out.println(new SettingsScreen(factory).render());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 ProductFamilyInvariantsDemo.java
java ProductFamilyInvariantsDemo light
java ProductFamilyInvariantsDemo dark
```

Expected output for `light`:

```text
PASS: Light and Dark preserve defined invariants
[Light] Button (accent=#0055AA): Save settings
[Light] Dialog (fg=#111111, bg=#FFFFFF): Confirm save?
```

Expected output for `dark`:

```text
PASS: Light and Dark preserve defined invariants
[Dark] Button (accent=#84B6FF): Save settings
[Dark] Dialog (fg=#F5F5F5, bg=#161616): Confirm save?
```

In both runs, **the exact same `SettingsScreen` code** receives a concrete factory through the interface. That factory passes **the same `UiTokens`** to every product in the suite it creates. The concrete products still retain distinct responsibilities: `Button` displays an action label, while `Dialog` displays a confirmation prompt.

This example uses colors solely to illustrate **sharing a family's configuration**. You cannot claim a UI meets accessibility standards based solely on these color codes; real applications must verify contrast ratios, focus states, error states, and corresponding requirements.

## 5. Why don't interfaces automatically guarantee family-level invariants?

Suppose someone mistakenly writes:

```java
// Anti-example: hypothetically placed inside LightFactory.
@Override
public Dialog createDialog() {
    return new DarkDialog(
            new UiTokens(Theme.DARK, "#161616", "#F5F5F5", "#84B6FF"));
}
```

This snippet is still **type-valid** because `DarkDialog implements Dialog`. The Java compiler does not know that `LightFactory` is only permitted to create Light components. However, `verifyFamilyInvariant()` will detect that the dialog's tokens belong to Dark and do not match the button's token set; `verifyConcreteFamilies()` will also catch the mixed concrete product type.

This illustrates three distinct levels:

| Level | Primary Enforcer | Limitation |
| --- | --- | --- |
| **Method signature compatibility** | Java type system and compiler | Does not check the meaning of "same family" |
| **Correct product suite** | Concrete factory implementation and family-level contract tests | Can still contain wrong logic or configuration |
| **Real behavioral/design consistency** | Requirements definitions and integration/visual/accessibility testing | Cannot be inferred from class names or color codes |

Furthermore, two products both reporting `theme = LIGHT` is still not enough to prove other attributes are compatible. If a Button uses an older token revision while Dialog uses a newer one, or one widget ignores disabled behavior, **actual invariants** can still be broken. Rules must be written as explicit criteria and verified separately.

## 6. Invariants must reflect collaboration needs, not absolute uniformity

A common design mistake is demanding every attribute of Button and Dialog be identical. In practice:

- Button and Dialog have **different roles**: one initiates an action, the other presents a confirmation.
- Font size, padding, or width may differ according to **each product type's design rules**.
- Focus/disabled states may have different visual expressions while still adhering to **a shared interaction system**.
- Sharing a theme does not mean two objects must be **the same instance**; they are usually separate objects.

Therefore, write a requirement such as:

> "Every Button and Dialog created by `DarkFactory` uses tokens from the Dark theme; each component's focus state must have a clear indicator consistent with the UI suite's conventions."

Instead of:

> "Every Dark component must have the exact same background color, font size, and padding."

The first requirement describes **family compatibility**, whereas the second can impose inappropriate sameness across distinct product types.

### Do not misuse a shared configuration object

The Java example shares `UiTokens` because it is an **immutable** object. If a factory shares a **mutable** configuration object, one product could accidentally alter shared colors or state, affecting other products. When runtime theme switching is required, explicitly design how widgets update, recreate, or observe changes.

Sharing **configuration values** does not mean sharing **interactive state**: a checked checkbox or an open dialog typically has its own lifecycle. Invariants should cover compatibility without bundling all runtime state into the factory.

## 7. Defining invariants for a non-GUI product family

Abstract Factory is not limited to UI widgets. Suppose a system needs to create a `Parser` and `Serializer` pair for two data format versions, V1 and V2:

| Product Type | V1 Family | V2 Family |
| --- | --- | --- |
| Parser | `V1Parser` | `V2Parser` |
| Serializer | `V1Serializer` | `V2Serializer` |
| Factory | `V1CodecFactory` | `V2CodecFactory` |

Possible invariants include:

1. **Same format version:** `V1CodecFactory` creates a parser and serializer that are both V1-compatible.
2. **Same data conventions:** encoding, naming, null handling, or date formats align with the published contract.
3. **Interoperable:** valid data produced by the family's serializer can be parsed back by the same family's parser under system rules.
4. **Consistent error handling:** products report errors using conventions the client understands.

A conceptual family-level invariant check might look like:

```text
factory = V2CodecFactory
parser = factory.createParser()
serializer = factory.createSerializer()
data = serializer.serialize(sample)
assert parser.parse(data) == sample
```

The comparison must follow the application's **data equivalence rules** (for example, ignoring field order when order is insignificant). This illustrates a **semantic contract between products**, not a claim that every parser and serializer guarantees an absolute byte-for-byte round-trip for all inputs.

This example shows that family-level invariants can be **protocol compatibility**, quite different from color consistency across UI widgets.

## 8. Testing invariants across responsibility layers

A practical verification strategy should separate three groups:

### 8.1. Testing each product type

Verify that every `Button` or `Dialog` implements its public methods properly. In the example, `render()` must return output matching its input. For real GUIs, verify critical interactions and states of each widget.

### 8.2. Testing concrete factories and product suites

For **every factory**, call **every product creation method**, verify they return valid objects belonging to the same family and using the right configuration/version. `verifyFamilyInvariant()` and `verifyConcreteFamilies()` in the example belong to this group.

When adding a third product type, such as `Checkbox`, add checks for `createCheckbox()` in both LightFactory and DarkFactory. To automate this in larger projects, build a **shared contract test suite** that accepts a factory and runs the same criteria across every family.

### 8.3. Testing client flows and integration

Pass each factory in turn into **the same client**, verifying that business logic has no dependency on Light/Dark class names and that the products collaborate properly. When UI is involved, visual or automated UI tests must also confirm contrast, focus, keyboard shortcuts, and actual rendering.

Avoid putting `instanceof LightButton` or `instanceof DarkDialog` branches into **business code** to vary behavior by family. They may legitimately appear **in factory tests**, while the client should operate solely through `Button`, `Dialog`, and `UiFactory`.

## 9. Common mistakes when designing invariants

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Checking only `implements` interface | Fails to catch factories producing wrong-family products | Verify the entire product suite produced by each factory |
| Factory mixes Light and Dark internally | Inconsistent UI despite compiling cleanly | Centralize per-family config and test mappings |
| Vague invariants ("must stay in sync") | No clear acceptance or test criteria | Specify concrete attributes, relationships, and scopes |
| Overly rigid invariants (every padding must match) | Prevents product types from serving their distinct roles | Distinguish identical values from convention compatibility |
| Sharing mutable config across all products | Unexpected mutations, hard-to-predict state | Use immutable config or clear update lifecycles |
| Testing only one factory method | Misses other products in the same family | Exercise all product types exposed by the factory |
| Treating the name `HighContrast` as proof of accessibility | UI may fail real-world requirements | Define/measure accessibility criteria and test real UI |

When introducing a new family, write the invariant criteria **before** focusing purely on creating classes. For example, adding `HighContrastFactory` is not just creating `HighContrastButton` and `HighContrastDialog`; you must specify the contrast, focus, and interaction requirements that all new products must jointly satisfy.

## 10. Practice exercises

**Exercise 1 — Deliberately break a family.** Change `LightFactory.createDialog()` to return a `DarkDialog` with Dark tokens. Predict the compilation outcome and the result of running `verifyConcreteFamilies()`. Explain why the `Dialog` interface does not catch this error at compile time.

**Exercise 2 — Add a product type.** Define `Checkbox extends StyledProduct` and add `createCheckbox()` to `UiFactory`. Implement `LightCheckbox` and `DarkCheckbox`, passing them the factory's config. Extend tests to assert all three product types belong to the same family.

**Exercise 3 — Add a High Contrast family.** Write `HighContrastFactory` with its corresponding products. Define at least three observable or measurable invariants. Distinguish what can be checked via unit tests from what requires real UI testing.

**Exercise 4 — Apply outside GUI.** Design a `Parser`/`Serializer` pair for V1 and V2. Write a versioning contract and a round-trip test scenario. Identify cases requiring normalization or semantic comparison instead of raw byte comparison.

**Self-assessment questions:** Why do products in the same family **not have to share every attribute identically**? Which invariants are checked by Java's type system, and which must be enforced by factories and tests? When adding a new family, how do you verify that both new products and existing clients still obey compatibility rules?

## Conclusion

A **product family** in Abstract Factory should be specified by **meaningful, verifiable invariants**: created products belong to the right family, follow appropriate shared conventions, and collaborate according to the established contract. Abstract Factory centralizes creation of the product suite, while invariant correctness depends on **concrete factory implementations, concrete products, and tests**. When these invariants are clearly designed, expanding to a new family becomes safer and easier to evaluate than relying solely on class names or type compatibility.
