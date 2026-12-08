# Considering Generics and Family Marker Types When Compatibility Constraints Are Needed

> **Chapter:** Interface Design  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning Abstract Factory in Design Patterns.

## 1. Learning Objectives

In Abstract Factory, each concrete factory is responsible for creating a **family of related products**. For example, `LightUIFactory` creates both `LightButton` and `LightDialog`, while `DarkUIFactory` creates `DarkButton` and `DarkDialog`. When clients use only the `Button`, `Dialog`, and `UIFactory` interfaces, usage is decoupled from instantiation details.

However, an ordinary contract cannot directly express in the type system that **a `Button` and a `Dialog` must belong to the same family**. For systems with many product-combining sites or APIs passing products across multiple layers, you can consider **generics** and **family marker types** to make this constraint explicit at compile time.

After this lesson, you will be able to:

- Recognize product compatibility boundaries in Abstract Factory.
- Distinguish **marking families via generic types** from **tagging families via runtime data**.
- Design `Button<F>`, `Dialog<F>`, and `UIFactory<F>` to thread the same family type across multiple interfaces.
- Explain **invariance**, wildcards, and *capture conversion* in Java when handling a factory selected at runtime.
- Distinguish errors **preventable by the compiler** from errors **that must be checked at runtime**.
- Decide when a generic solution is worth the added complexity and when a standard Abstract Factory is enough.

## 2. The Problem: Products in the Same Family Must Be Compatible

A UI management application has two families, Light and Dark, each producing a button and a dialog.

| Product type | Light family | Dark family |
| --- | --- | --- |
| `Button` | `LightButton` | `DarkButton` |
| `Dialog` | `LightDialog` | `DarkDialog` |
| Concrete factory | `LightUIFactory` | `DarkUIFactory` |

**Design invariant:** When a screen pairs a `Button` with a `Dialog`, both components must belong to the same UI family.

With the basic Abstract Factory version:

```java
interface Button {
    void click();
}

interface Dialog {
    void open();
}

interface UIFactory {
    Button createButton();
    Dialog createDialog();
}
```

A client receiving **one** `UIFactory` and creating both products from that factory can preserve consistency **by usage convention**:

```java
void render(UIFactory factory) {
    Button button = factory.createButton();
    Dialog dialog = factory.createDialog();
    button.click();
    dialog.open();
}
```

However, if an API accepts two products created in **two independent places**, the types `Button` and `Dialog` provide no information to check whether both are Light or both are Dark:

```java
void show(Button button, Dialog dialog) {
    button.click();
    dialog.open();
}

// Compiles with non-generic interfaces, even though the families mismatch.
show(new LightButton(), new DarkDialog());
```

**This is the problem generic family markers can help address:** encoding the family relationship in signatures so the compiler rejects invalid combinations before the program runs.

## 3. What Is a Family Marker Type?

A **family marker type** is a type representing the identity of a family, used in generic signatures. It does not need to carry any behavior.

Example in Java:

```java
interface ThemeFamily {}

final class LightFamily implements ThemeFamily {}
final class DarkFamily implements ThemeFamily {}
```

Here, `LightFamily` and `DarkFamily` represent **two distinct types**. One way to use them is:

```java
interface Button<F extends ThemeFamily> {
    void click();
}

interface Dialog<F extends ThemeFamily> {
    void open();
}
```

`F` is not color data or a UI object. It is a **type parameter** describing which family a product belongs to:

- `Button<LightFamily>`: a button declared as belonging to the Light family.
- `Dialog<LightFamily>`: a dialog declared as belonging to the Light family.
- `Button<DarkFamily>`: a button declared as belonging to the Dark family.

Using `F` solely in generic types—never in values or behavior—is commonly called the **phantom type** technique. “Phantom” here means the type `F` exists primarily for **static checking**, not that the marker type is useless.

Do not confuse this with a data field like:

```java
enum Theme { LIGHT, DARK }
```

`Theme.LIGHT` is a **runtime value**, not a type that can be written as a type argument `Button<Theme.LIGHT>` in Java. To attach family identity to generics, we use marker types such as `LightFamily` and `DarkFamily`.

## 4. Threading the Same Family Type Through Abstract Factory

An important constraint must run **across contracts**, not remain isolated inside individual products.

```java
interface Button<F extends ThemeFamily> {
    void click();
}

interface Dialog<F extends ThemeFamily> {
    void open();
}

interface UIFactory<F extends ThemeFamily> {
    Button<F> createButton();
    Dialog<F> createDialog();
}
```

The meaning of `UIFactory<F>` is:

- This factory creates `Button<F>`.
- The same factory creates `Dialog<F>`.
- Both carry the **exact same type parameter `F`**.

Concrete implementations explicitly specify the family:

```java
final class LightUIFactory implements UIFactory<LightFamily> {
    @Override
    public Button<LightFamily> createButton() {
        return new LightButton();
    }

    @Override
    public Dialog<LightFamily> createDialog() {
        return new LightDialog();
    }
}
```

`LightButton` must implement `Button<LightFamily>` and `LightDialog` must implement `Dialog<LightFamily>`. Consequently, a `DarkDialog` implementing only `Dialog<DarkFamily>` cannot be returned directly from `LightUIFactory.createDialog()`.

**However:** an author could still intentionally or accidentally declare a Dark-styled class that implements `Dialog<LightFamily>`. The compiler checks **type declarations**, not colors, protocols, or internal behavior. Contract tests and compatibility tests are still needed for real invariants.

### Constraint on the Client Side

The client also needs to carry `F` through its signatures:

```java
final class SettingsScreen<F extends ThemeFamily> {
    private final Button<F> button;
    private final Dialog<F> dialog;

    SettingsScreen(Button<F> button, Dialog<F> dialog) {
        this.button = button;
        this.dialog = dialog;
    }

    void show() {
        button.click();
        dialog.open();
    }
}
```

When creating `SettingsScreen<LightFamily>`, both arguments must have types `Button<LightFamily>` and `Dialog<LightFamily>`. Passing `Dialog<DarkFamily>` is rejected at compile time in fully type-checked Java code.

## 5. Type Relationship Diagram

```mermaid
classDiagram
    class ThemeFamily {
        <<interface>>
    }
    class LightFamily
    class DarkFamily
    class UIFactory~F~ {
        <<interface>>
        +createButton() Button~F~
        +createDialog() Dialog~F~
    }
    class Button~F~ {
        <<interface>>
        +click()
    }
    class Dialog~F~ {
        <<interface>>
        +open()
    }
    class LightUIFactory
    class DarkUIFactory
    class SettingsScreen~F~ {
        -Button~F~ button
        -Dialog~F~ dialog
    }

    ThemeFamily <|.. LightFamily
    ThemeFamily <|.. DarkFamily
    UIFactory~LightFamily~ <|.. LightUIFactory
    UIFactory~DarkFamily~ <|.. DarkUIFactory
    SettingsScreen~F~ --> UIFactory~F~ : receives factory
    UIFactory~F~ --> Button~F~ : creates
    UIFactory~F~ --> Dialog~F~ : creates
```

The diagram shows the intent: every relationship that must preserve one family shares the **same `F`**. In UML and Mermaid, the generic notation here is illustrative; the authoritative proof of type checking remains the Java signatures and compilation output.

## 6. Complete Java 17 Example

This example uses two Light/Dark families with marker types, two abstract products, a generic abstract factory, and a `SettingsScreen<F>` that accepts only same-family products. The code runs standalone on JDK 17+.

Save as `GenericFamilyFactoryDemo.java`:

```java
import java.util.Objects;

public class GenericFamilyFactoryDemo {
    // Marker types used to tag families at compile time.
    interface ThemeFamily {}

    static final class LightFamily implements ThemeFamily {
        private LightFamily() {}
    }

    static final class DarkFamily implements ThemeFamily {
        private DarkFamily() {}
    }

    // Abstract products parameterized by the same F.
    interface Button<F extends ThemeFamily> {
        void click();
    }

    interface Dialog<F extends ThemeFamily> {
        void open();
    }

    // Abstract factory preserving F across all creation methods.
    interface UIFactory<F extends ThemeFamily> {
        Button<F> createButton();
        Dialog<F> createDialog();
    }

    // Concrete products of the Light family.
    static final class LightButton implements Button<LightFamily> {
        @Override
        public void click() {
            System.out.println("[Light] Button clicked");
        }
    }

    static final class LightDialog implements Dialog<LightFamily> {
        @Override
        public void open() {
            System.out.println("[Light] Dialog opened");
        }
    }

    // Concrete products of the Dark family.
    static final class DarkButton implements Button<DarkFamily> {
        @Override
        public void click() {
            System.out.println("[Dark] Button clicked");
        }
    }

    static final class DarkDialog implements Dialog<DarkFamily> {
        @Override
        public void open() {
            System.out.println("[Dark] Dialog opened");
        }
    }

    static final class LightUIFactory implements UIFactory<LightFamily> {
        @Override
        public Button<LightFamily> createButton() {
            return new LightButton();
        }

        @Override
        public Dialog<LightFamily> createDialog() {
            return new LightDialog();
        }
    }

    static final class DarkUIFactory implements UIFactory<DarkFamily> {
        @Override
        public Button<DarkFamily> createButton() {
            return new DarkButton();
        }

        @Override
        public Dialog<DarkFamily> createDialog() {
            return new DarkDialog();
        }
    }

    // Client depends only on abstractions carrying the same F.
    static final class SettingsScreen<F extends ThemeFamily> {
        private final Button<F> button;
        private final Dialog<F> dialog;

        SettingsScreen(Button<F> button, Dialog<F> dialog) {
            this.button = Objects.requireNonNull(button, "button");
            this.dialog = Objects.requireNonNull(dialog, "dialog");
        }

        SettingsScreen(UIFactory<F> factory) {
            this(factory.createButton(), factory.createDialog());
        }

        void show() {
            button.click();
            dialog.open();
        }
    }

    // Family selection point is allowed to know concrete factories.
    // Wildcard allows carrying a factory chosen at runtime.
    static UIFactory<? extends ThemeFamily> chooseFactory(String theme) {
        if ("light".equalsIgnoreCase(theme)) {
            return new LightUIFactory();
        }
        if ("dark".equalsIgnoreCase(theme)) {
            return new DarkUIFactory();
        }
        throw new IllegalArgumentException("Theme không hỗ trợ: " + theme);
    }

    // Capture conversion: holds one consistent F after selecting the factory.
    static <F extends ThemeFamily> void launch(UIFactory<F> factory) {
        SettingsScreen<F> screen = new SettingsScreen<>(factory);
        screen.show();
    }

    public static void main(String[] args) {
        String theme = args.length == 0 ? "light" : args[0];
        UIFactory<? extends ThemeFamily> factory = chooseFactory(theme);
        launch(factory);
    }
}
```

Run:

```bash
javac GenericFamilyFactoryDemo.java
java GenericFamilyFactoryDemo light
java GenericFamilyFactoryDemo dark
```

Expected output:

```text
# java GenericFamilyFactoryDemo light
[Light] Button clicked
[Light] Dialog opened

# java GenericFamilyFactoryDemo dark
[Dark] Button clicked
[Dark] Dialog opened
```

Notable points:

1. `LightUIFactory` implements `UIFactory<LightFamily>`, so both methods must return products tagged with `LightFamily`.
2. `SettingsScreen<F>` accepts only two products carrying **the same `F`**.
3. `chooseFactory()` decides the family at runtime; `launch()` accepts that factory without casting.
4. The client `SettingsScreen` never mentions concrete Light/Dark classes, while generic parameters still enforce the compatibility constraint.

## 7. Compiler-Rejected vs. Valid Examples

### 7.1. Mixing Products from Two Families

The following **intentionally invalid** snippet is not part of the runnable program in Section 6:

```java
Button<LightFamily> lightButton = new LightButton();
Dialog<DarkFamily> darkDialog = new DarkDialog();

// Compile error: Dialog<DarkFamily> is not Dialog<LightFamily>.
SettingsScreen<LightFamily> invalid =
        new SettingsScreen<LightFamily>(lightButton, darkDialog);
```

Type parameter `F` is fixed as `LightFamily` in `SettingsScreen<LightFamily>`. The compiler rejects this combination even though both products implement valid `click()` and `open()` behaviors.

### 7.2. Concrete Factory Returning the Wrong Marker

```java
// Invalid: Light factory returns Dialog<DarkFamily>.
final class BrokenLightFactory implements UIFactory<LightFamily> {
    @Override
    public Button<LightFamily> createButton() {
        return new LightButton();
    }

    @Override
    public Dialog<LightFamily> createDialog() {
        return new DarkDialog(); // Compile-time type error.
    }
}
```

This is a direct benefit of generic family markers: product signatures give the compiler enough information to catch **many family-mismatch mistakes**.

### 7.3. Same Family, Different Instances

```java
UIFactory<LightFamily> lightFactory = new LightUIFactory();

Button<LightFamily> buttonA = lightFactory.createButton();
Dialog<LightFamily> dialogA = lightFactory.createDialog();
Button<LightFamily> buttonB = lightFactory.createButton();

SettingsScreen<LightFamily> screen =
        new SettingsScreen<>(buttonB, dialogA);
```

This is valid: two products do not need to be created **at the same time** or share object identity. What must hold is **the same family marker**, plus any runtime constraints if products relate to a specific session, tenant, configuration, or shared resource.

**Important limitation:** Two products sharing `LightFamily` from **two different tenants** can still be incompatible at the business level. Light/Dark markers do not prove every possible invariant.

## 8. Invariance: Why Can't Types Be Substituted Arbitrarily?

Generics in Java are **invariant** by default. For example:

- `LightFamily` implements `ThemeFamily`.
- Yet `Button<LightFamily>` is **not** a subtype of `Button<ThemeFamily>`.
- Similarly, `UIFactory<LightFamily>` is **not** a subtype of `UIFactory<ThemeFamily>`.

That is why the following line is invalid:

```java
// Does not compile:
UIFactory<ThemeFamily> factory = new LightUIFactory();
```

If such an assignment were allowed, the API would lose specific marker information in certain contexts. The way to represent a factory whose family type parameter is unknown is:

```java
UIFactory<? extends ThemeFamily> factory = new LightUIFactory();
```

However, the wildcard `? extends ThemeFamily` means **some specific unknown family**, not “any product from any family can be freely mixed together.”

### Using Capture Conversion to Preserve Type Relationships

Suppose the factory is chosen from runtime configuration:

```java
UIFactory<? extends ThemeFamily> selected = chooseFactory(theme);
launch(selected);
```

The `launch` method is declared as:

```java
static <F extends ThemeFamily> void launch(UIFactory<F> factory) {
    SettingsScreen<F> screen = new SettingsScreen<>(factory);
    screen.show();
}
```

Java can **capture** the wildcard type of `selected` into a distinct type `F` for that call. Inside `launch`, `createButton()` and `createDialog()` both carry **the same `F`**.

This allows an application to **select a factory at runtime** while preserving the type relationship within subsequent operations, instead of using unchecked casts.

### Avoid Wildcards at Pairing Boundaries

The following signature **loses the same-family constraint**:

```java
// Too broad when the same family is required.
void showAny(
        Button<? extends ThemeFamily> button,
        Dialog<? extends ThemeFamily> dialog) {
    button.click();
    dialog.open();
}
```

The two wildcards in this signature are **two independent unknown types**. The method could accept a `Button<LightFamily>` and a `Dialog<DarkFamily>`.

To preserve compatibility in product-combining APIs, use a **shared** type parameter:

```java
static <F extends ThemeFamily> void showTogether(
        Button<F> button,
        Dialog<F> dialog) {
    button.click();
    dialog.open();
}
```

Do not replace those parameters with `Button<? extends F>` and `Dialog<? extends F>` when the goal is **requiring the exact same marker**: Java can infer a broader common `F` for independent wildcards.

## 9. What Generic Markers Protect Against—and What They Do Not

| Situation | Do generic markers help? | Why? |
| --- | --- | --- |
| Passing `Dialog<DarkFamily>` to `SettingsScreen<LightFamily>` | **Yes** | The two type arguments are incompatible |
| Writing `LightUIFactory.createDialog()` returning `DarkDialog implements Dialog<DarkFamily>` | **Yes** | Concrete product does not match the factory signature |
| `LightButton` mistakenly uses dark colors while declaring `Button<LightFamily>` | **No** | The compiler does not read the visual meaning of an implementation |
| Two objects sharing Light marker from different tenants/sessions | **No** | Current markers do not model tenant/session |
| Using raw type `Button` and unchecked casts | **Not guaranteed** | Raw types and unchecked casts can bypass generic checking |
| Selecting a factory from an invalid theme value | **No** | Theme comes from runtime and must be validated |
| Receiving products via JSON, database, or plugins | **Not automatically** | Java type parameters do not travel with serialized data |
| Combining products with matching markers but incompatible palettes | **No** | Real contracts and styles must be tested |

The most notable point is Java's **type erasure**: most generic type argument information does not exist as type parameters for direct runtime matching.

For example, you cannot write:

```java
// Java does not allow checking generic type arguments like this.
if (button instanceof Button<LightFamily>) {
    // ...
}
```

Because of type erasure, separate runtime data is required if you need to check families on objects arriving from dynamic sources.

### Should You Carry a Runtime Family Code?

When you need to verify products coming from the network, plugins, or a registry, you can add an explicit contract:

```java
enum ThemeId { LIGHT, DARK }

interface HasThemeId {
    ThemeId themeId();
}
```

A product can implement both `Button<LightFamily>` and `HasThemeId`; tests can verify `themeId() == ThemeId.LIGHT`. When pairing at runtime, check that both products share the same `ThemeId`.

**However:** `themeId()` is still a self-declared value from the implementation, so testing against actual output is still necessary. Sharing the same family code alone does not prove all palettes, asset versions, or cross-product behaviors are compatible.

The two mechanisms serve different purposes:

- **Generic markers:** express **static** relationships between types.
- **Runtime family codes:** support **observation, routing, and verification** after objects are created.

Use both only if your application boundaries genuinely require both levels of protection.

## 10. Not Every Abstract Factory Needs Generics

A plain, non-generic design can be completely adequate:

```java
interface UIFactory {
    Button createButton();
    Dialog createDialog();
}

final class SettingsScreen {
    SettingsScreen(UIFactory factory) {
        // Always retrieves products from the same factory.
    }
}
```

If a client **receives only a single factory** and no API allows pairing independently created products, the creation boundary is already clear enough. Adding `<F>` to every interface in that case may hurt readability while adding little value.

Conversely, generic markers are worth considering when:

- Multiple objects belonging to one family are passed through different classes, modules, or callbacks before being combined.
- Public APIs accept **multiple products** and need to rule out cross-family combinations at compile time.
- Product families are a **stable concept** with well-defined meaning.
- The team is comfortable managing type parameters, wildcards, and runtime-selected typed factories.
- Tests and build tooling can thoroughly cover all supported implementations.

### Decision Table

| Design approach | When to choose | Advantages | Limitations |
| --- | --- | --- | --- |
| **Non-generic Abstract Factory** | Client receives one factory and directly uses the full suite from it | Simple, readable, fewer type parameters | Compiler does not block mixing different-family products in external APIs |
| **Factory and products generic over `F`** | APIs pass, store, or combine products across multiple boundaries and need static constraints | Catches many wrong-family combinations at compile time | Wildcards and generic inference add complexity |
| **Runtime family ID / capability metadata** | Families are determined dynamically from config, data, or plugins | Observable and matchable at runtime | Matching ID alone does not guarantee correct behavior |
| **Generic + runtime check** | Both statically type-checked APIs and verification of dynamic data sources are needed | Covers two different error classes | Higher design, testing, and maintenance cost |

**Pragmatic rule:** Start from the **invariant to protect**. If a client needs only one factory and the main risks lie inside implementations, strengthening family-level tests can be more effective than spreading generics throughout the codebase.

## 11. Common Mistakes When Adding Generics

### Mistake 1 — Defining Markers Without Threading Them Through Interfaces

```java
interface Button<F extends ThemeFamily> {
    void click();
}

// Defeats the goal: factory loses F on the return type.
interface UIFactory<F extends ThemeFamily> {
    Button<?> createButton();
}
```

If `createButton()` returns `Button<?>`, the factory's specific marker is no longer attached to the product. Better:

```java
interface UIFactory<F extends ThemeFamily> {
    Button<F> createButton();
}
```

### Mistake 2 — Using a Broad Generic and Casting to a Specific Family

```java
// Do not use this to bypass type checking:
@SuppressWarnings("unchecked")
static <F extends ThemeFamily> UIFactory<F> unsafeChoose(String theme) {
    return (UIFactory<F>) chooseFactory(theme);
}
```

This method promises to return **whichever `F` the caller requests**, while the actual factory is determined by the `theme` string. A caller could ask for `UIFactory<LightFamily>` and receive Dark; the unchecked cast hides the mismatch.

Keep `UIFactory<? extends ThemeFamily>` at the selection boundary and hand off to a capturing generic helper like `launch(factory)`.

### Mistake 3 — Storing Different Families in One Collection and Assuming Safety

```java
// This collection can hold multiple families.
List<Button<? extends ThemeFamily>> buttons = new ArrayList<>();
buttons.add(new LightButton());
buttons.add(new DarkButton());
```

This structure **does not preserve** the relationship between a specific button and a specific dialog. If business logic must store compatible pairs, wrap them in `ScreenParts<F>` or `SettingsScreen<F>` and create pairs only from a factory with the same `F`.

### Mistake 4 — Confusing “Right Marker” with “Right Behavior”

A class can declare `Button<LightFamily>` while applying Dark CSS or loading assets from an incompatible version. The compiler cannot catch such mismatches.

Test separately that each concrete factory creates **complete, right-family** products and that those products work together on an actual screen.

### Mistake 5 — Using Generics to Model All Runtime Information

Do not create countless marker types per user, per request, or per constantly changing configuration set. Those values are typically known only at runtime and unbounded in number.

If the constraint is “two objects must belong to the currently logged-in tenant,” a `tenantId`, an explicitly passed context object, or permission checks are usually more suitable. Generic family markers fit **a set of families meaningful at the type-design level**.

## 12. Checking Compatibility in Real Systems

A suggested test matrix for two families:

| Test case | Light | Dark | Rationale |
| --- | --- | --- | --- |
| Factory creates both `Button` and `Dialog` | PASS expected | PASS expected | Factory contract |
| Products implement shared behaviors | PASS expected | PASS expected | Product contract |
| Factory returns products with matching declared markers | Compile + review | Compile + review | Static type relationship |
| Rendering style matches family and works together | Light UI test | Dark UI test | Runtime consistency |
| API `SettingsScreen<LightFamily>` receives `Dialog<DarkFamily>` | Compiler must reject | N/A | Negative type-compatibility test |
| Selecting factory with invalid configuration | Rejected explicitly | Rejected explicitly | Runtime check |
| Switching Light to Dark without changing client logic | Supported | Supported | Whole-family substitutability |

In dedicated generic library projects, you can add a **compile-negative test**: intentionally compiling an invalid example to confirm the compiler **rejects** mixing two families. Never leave code that intentionally fails compilation inside production files.

Additionally, contract tests should run **the same test suite** across both existing and new factories. When adding `HighContrastFamily`, test both product contracts and family compatibility. The new marker enforces type constraints, but does not replace accessibility, behavioral, and UI asset tests.

## 13. Practice Exercise

You are designing a document export tool with two format families, `XmlFamily` and `JsonFamily`. Each family provides:

- `Parser<F>` to read input data.
- `Validator<F>` to check format rules.
- `Serializer<F>` to write output data.
- `DocumentFactory<F>` to create all three products.

Independent reading and writing flows may pass products through different services before processing a document together.

**Tasks:**

1. Write the two marker types `XmlFamily` and `JsonFamily` along with `DocumentFamily`.
2. Write signatures for `Parser<F>`, `Validator<F>`, `Serializer<F>`, and `DocumentFactory<F>`; ensure all creation methods preserve `F`.
3. Write a `DocumentPipeline<F>` accepting three products **of the same `F`** and running `parse → validate → serialize`.
4. Explain why `new DocumentPipeline<XmlFamily>(xmlParser, jsonValidator, xmlSerializer)` must be rejected by the compiler.
5. Build a factory selector based on a runtime `format` parameter without using unchecked casts.
6. Explain why an XML parser and a JSON serializer **can legitimately appear together in an intentional format-conversion workflow**, yet do not belong in **a single same-format round-trip pipeline**.
7. List at least two things generic markers do not guarantee: for example, actual XML schema validity, data fidelity, or document version compatibility.

**Signature hints:**

```java
interface DocumentFamily {}

interface Parser<F extends DocumentFamily> {
    Document parse(String input);
}

interface Validator<F extends DocumentFamily> {
    void validate(Document document);
}

interface Serializer<F extends DocumentFamily> {
    String serialize(Document document);
}

interface DocumentFactory<F extends DocumentFamily> {
    Parser<F> createParser();
    Validator<F> createValidator();
    Serializer<F> createSerializer();
}
```

`Document` here is a shared internal model assumed by the exercise to already exist. Product interfaces use `F` to constrain the **implementation family**, without necessarily forcing `Document` itself to be generic if the internal model is genuinely shared.

### Advanced Question

Suppose you need to integrate both `XmlFamily` and `JsonFamily` into a conversion workflow. Should you:

- Force both factories to `DocumentFactory<DocumentFamily>` to use them uniformly?
- Or explicitly separate the **source-family reading pipeline** and **target-family writing pipeline**, keeping each side's distinct marker with a clear internal data conversion step in between?

**Guidance:** Choose the second option. Two different families can coexist in a **conversion use case**, but you should never erase type relationships just to make them look like a single family.

## 14. Design Checklist

- [ ] Clearly identified **product types**, **product families**, and the compatibility invariant to protect.
- [ ] If using marker types, each family has its own distinct type rather than sharing an overly broad marker type.
- [ ] Abstract product interfaces all use the same parameter `F` when family binding is required.
- [ ] Abstract factory returns `Product<F>`, without losing type information into `Product<?>`.
- [ ] Clients combining same-family products thread **the same `F`** through parameters, fields, and constructors.
- [ ] Distinguished the **runtime selection** boundary from the **compile-time matching** boundary.
- [ ] No raw types or unchecked casts used to bypass family constraints.
- [ ] Checked whether wildcards in APIs accidentally allow mixing products from different families.
- [ ] Contract tests and compatibility tests exist for real behavior of concrete factories.
- [ ] Generics are applied only when static bug-prevention benefits outweigh the added complexity.

**Takeaway:** Generics and marker types help the compiler enforce the relationship **“these products belong to the same family `F`”** when `F` is threaded consistently across **abstract products, the abstract factory, and clients**. They cannot prove every runtime behavior and data invariant. A good Abstract Factory design combines **clear responsibility boundaries**, **just-enough type contracts**, and **real compatibility testing**.
