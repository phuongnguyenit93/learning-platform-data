# Using Generics or Family Tokens When Standard Type Checking Is Not Enough

In the **Abstract Factory** design pattern, a factory creates **a family of related products**. For example, the Light UI factory creates LightButton and LightCheckbox, while the Dark factory creates DarkButton and DarkCheckbox. The **Button** and **Checkbox** interfaces keep client code loosely coupled to concrete classes, yet checking individual interfaces alone **does not guarantee that two objects belong to the same family**.

This lesson in the **Compatibility Guarantees** chapter explains when to add **Java generics** to bind product families at compile time, when to add a **family token** for runtime checking, how to combine both mechanisms, and the limitations of each approach. The goal is to protect a **design invariant**: products paired together must be compatible according to the system's published rules.

## 1. Why are standard interfaces not enough?

Suppose a screen has two product types:

| Family / Product Type | Button | Checkbox |
| --- | --- | --- |
| Light | LightButton | LightCheckbox |
| Dark | DarkButton | DarkCheckbox |

The concrete classes each implement their corresponding interface:

~~~java
interface Button {
    String render();
}

interface Checkbox {
    String render();
}

// LightButton and DarkButton both implement Button.
// LightCheckbox and DarkCheckbox both implement Checkbox.
~~~

However, the signature of a function combining products like the following still permits family mixing:

~~~java
void showScreen(Button button, Checkbox checkbox) {
    System.out.println(button.render());
    System.out.println(checkbox.render());
}

// Type-valid in Java once concrete classes are defined:
showScreen(new LightButton(), new DarkCheckbox());
~~~

The compiler only verifies that **LightButton is a Button** and **DarkCheckbox is a Checkbox**; it does not know the business rule **“Button and Checkbox must both be Light or both be Dark.”** These are two distinct levels of compatibility:

1. **Product-type compatibility:** each object fulfills the Button or Checkbox contract.
2. **Product-family compatibility:** the coordinated objects belong to the same variant set or satisfy the same binding rule.

Abstract Factory creates **a unified family-selection point**, yet plain Button and Checkbox return types do not force Java to prove every factory always returns the right family. A buggy concrete factory could still return LightButton and DarkCheckbox. If stricter verification is required, **family identity** can be encoded into generic types or a **runtime verification token**.

## 2. Approach 1: Generics binding product families at compile time

### 2.1. Using marker types for each family

Create a marker interface and types representing each family:

~~~java
interface Family {
}

final class Light implements Family {
}

final class Dark implements Family {
}
~~~

**Light** and **Dark** here are *marker types*, not buttons or checkboxes, and instances of them do not even need to be created. They serve as type arguments to express **which family an object belongs to**.

Next, declare the generic contracts:

~~~java
interface Button<F extends Family> {
    String render();
}

interface Checkbox<F extends Family> {
    String render();
}

interface ThemeFactory<F extends Family> {
    Button<F> createButton();
    Checkbox<F> createCheckbox();
}
~~~

**F** denotes the same family within a factory. Consequently:

- **ThemeFactory<Light>** must have `createButton()` return **Button<Light>** and `createCheckbox()` return **Checkbox<Light>**.
- **ThemeFactory<Dark>** returns the corresponding **Dark** pair.
- **Button<Light>** and **Button<Dark>** are distinct parameterized types; standard Java generics are **invariant** in their type parameter.

A concrete factory like the following will be rejected by the compiler if it tries to return the wrong family:

~~~java
// Illustrates a compilation error; do not include in a complete program.
final class WrongLightFactory implements ThemeFactory<Light> {
    public Button<Light> createButton() {
        return new LightButton();
    }

    public Checkbox<Light> createCheckbox() {
        return new DarkCheckbox(); // ERROR: Checkbox<Dark> is not a Checkbox<Light>.
    }
}
~~~

This snippet assumes LightButton implements Button<Light> and DarkCheckbox implements Checkbox<Dark>. When generics are used consistently, family-mixing bugs are caught early at **compile time**, rather than waiting for users to see a broken UI.

### 2.2. Constraining the client with the same type parameter

The client can also carry the **F** parameter:

~~~java
final class Panel<F extends Family> {
    private final Button<F> button;
    private final Checkbox<F> checkbox;

    Panel(ThemeFactory<F> factory) {
        button = factory.createButton();
        checkbox = factory.createCheckbox();
    }
}
~~~

The constructor accepts **one ThemeFactory<F>**, so Button<F> and Checkbox<F> come from the same creation path. Once **F = Light** is known, Java accepts only ThemeFactory<Light> for Panel<Light>:

~~~java
// Illustration: the first two lines are valid; the last line is a compile error.
Panel<Light> lightPanel = new Panel<>(new LightThemeFactory());
Panel<Dark> darkPanel = new Panel<>(new DarkThemeFactory());

Panel<Light> wrongPanel = new Panel<>(new DarkThemeFactory()); // ERROR.
~~~

This turns the **family-selection rule** into an API constraint. The Panel class does not need to know LightButton or DarkCheckbox specifically, yet the compiler can verify the relationship between product types.

### 2.3. Do not use wildcards in place of a same-family constraint

In Java, **Button<? extends Family>** means a Button belonging to *some* family, without specifying whether it is Light or Dark. Two variables of types Button<? extends Family> and Checkbox<? extends Family> can hold **two different families**.

If a method accepts **two separate wildcards**, it does not guarantee that both wildcards refer to the same family:

~~~java
// This method does NOT express the same-family rule.
void displayAny(Button<? extends Family> button,
                Checkbox<? extends Family> checkbox) {
    System.out.println(button.render() + " " + checkbox.render());
}
~~~

When you need to express **the same family**, use **a single shared type parameter F** in the method signature:

~~~java
// Both parameters must share the same F.
static <F extends Family> void displaySameFamily(
        Button<F> button, Checkbox<F> checkbox) {
    System.out.println(button.render() + " " + checkbox.render());
}
~~~

Given Button<Light> and Checkbox<Dark>, Java cannot find a single valid **F** for those two invariant parameters. Note, however, that paths involving **raw types, unsafe casts, or reflection** can still bypass generic type checking. The next section uses tokens to detect some of those errors at such boundaries.

## 3. Approach 2: Family tokens for runtime verification

Generics assist checking at compile time, but after Java **type erasure** (removing type-argument information during compilation), you cannot simply ask an instance whether it is **Button<Light>** or **Button<Dark>** using **instanceof**.

For example, the following check is **invalid in Java**:

~~~java
// Will not compile:
if (button instanceof Button<Light>) {
    // ...
}
~~~

Therefore, when products come from **plugins**, dynamic configuration data, legacy systems, reflection, or unchecked-cast code, you may also need a **family token** that exists at runtime.

### 3.1. What is a family token?

A family token is a **family-identifying value** that the program can compare at runtime. Two common choices:

| Token | Example | When to Use |
| --- | --- | --- |
| **Class token** | Light.class, Dark.class | Families are modeled as Java types and you want to combine them with generic F |
| **Enum or stable ID** | FamilyId.LIGHT, FamilyId.DARK | Families are business categories or stored in configuration/data |

With a Class token, the contracts can declare:

~~~java
interface Button<F extends Family> {
    Class<F> familyType();
    String render();
}

interface Checkbox<F extends Family> {
    Class<F> familyType();
    String render();
}

interface ThemeFactory<F extends Family> {
    Class<F> familyType();
    Button<F> createButton();
    Checkbox<F> createCheckbox();
}
~~~

When creating a screen, the code checks whether **the tokens of the factory and products match**. If a legacy adapter or plugin declares the wrong product kind, the system can detect it before rendering.

### 3.2. Generics and tokens complement each other

~~~mermaid
flowchart TB
    API["Generic API: ThemeFactory<F>"] --> Compile["Compile-time check"]
    Compile --> Family["Button<F> + Checkbox<F>"]
    Family --> Runtime["Token check at construction"]
    Runtime --> Check{"Token factory = Button = Checkbox?"}
    Check -->|Yes| Screen["Create screen"]
    Check -->|No| Error["Reject invalid configuration / factory"]
~~~

Generic checks happen **before runtime** and block family mixing in type-safe Java code. Token checks happen **at runtime** and are useful when code crosses boundaries where generic information is unavailable or not honored.

Neither mechanism completely replaces the other. A token only confirms **the declared family identity**; if a product claims Light while actually rendering like Dark, token comparison will still pass. Product quality, semantics, and interoperability still require **behavioral testing**.

## 4. Complete Java example: both generics and family tokens

The following example fits inside a single **Main.java** file and runs on Java 8 or later. We continue using two families, **Light** and **Dark**, and two product types, **Button** and **Checkbox**. Inside Panel, the factory, button, and checkbox must declare the same type **F**, while tokens are also verified at runtime.

~~~java
import java.util.Locale;
import java.util.Objects;

public class Main {
    // Marker types to identify families in Java's type system.
    interface Family {
    }

    static final class Light implements Family {
    }

    static final class Dark implements Family {
    }

    // Abstract products parameterized by F with a family token.
    interface Button<F extends Family> {
        Class<F> familyType();
        String render();
    }

    interface Checkbox<F extends Family> {
        Class<F> familyType();
        String render();
    }

    // Abstract Factory responsible for creating the same F.
    interface ThemeFactory<F extends Family> {
        Class<F> familyType();
        Button<F> createButton();
        Checkbox<F> createCheckbox();
    }

    static final class LightButton implements Button<Light> {
        @Override
        public Class<Light> familyType() {
            return Light.class;
        }

        @Override
        public String render() {
            return "[Light] Button";
        }
    }

    static final class LightCheckbox implements Checkbox<Light> {
        @Override
        public Class<Light> familyType() {
            return Light.class;
        }

        @Override
        public String render() {
            return "[Light] Checkbox";
        }
    }

    static final class DarkButton implements Button<Dark> {
        @Override
        public Class<Dark> familyType() {
            return Dark.class;
        }

        @Override
        public String render() {
            return "[Dark] Button";
        }
    }

    static final class DarkCheckbox implements Checkbox<Dark> {
        @Override
        public Class<Dark> familyType() {
            return Dark.class;
        }

        @Override
        public String render() {
            return "[Dark] Checkbox";
        }
    }

    static final class LightThemeFactory implements ThemeFactory<Light> {
        @Override
        public Class<Light> familyType() {
            return Light.class;
        }

        @Override
        public Button<Light> createButton() {
            return new LightButton();
        }

        @Override
        public Checkbox<Light> createCheckbox() {
            return new LightCheckbox();
        }
    }

    static final class DarkThemeFactory implements ThemeFactory<Dark> {
        @Override
        public Class<Dark> familyType() {
            return Dark.class;
        }

        @Override
        public Button<Dark> createButton() {
            return new DarkButton();
        }

        @Override
        public Checkbox<Dark> createCheckbox() {
            return new DarkCheckbox();
        }
    }

    // Client receives a factory belonging to a single family F.
    static final class Panel<F extends Family> {
        private final Button<F> button;
        private final Checkbox<F> checkbox;

        Panel(ThemeFactory<F> factory) {
            Objects.requireNonNull(factory, "factory");

            Class<F> expected = Objects.requireNonNull(
                    factory.familyType(), "factory.familyType()");
            button = Objects.requireNonNull(
                    factory.createButton(), "button");
            checkbox = Objects.requireNonNull(
                    factory.createCheckbox(), "checkbox");

            ensureSameFamily(expected, button.familyType(), "Button");
            ensureSameFamily(expected, checkbox.familyType(), "Checkbox");
        }

        private static void ensureSameFamily(
                Class<?> expected, Class<?> actual, String kind) {
            if (!expected.equals(actual)) {
                throw new IllegalArgumentException(
                        kind + " wrong family: expected "
                                + expected.getSimpleName()
                                + ", got "
                                + (actual == null
                                        ? "null" : actual.getSimpleName()));
            }
        }

        String render() {
            return button.render() + System.lineSeparator()
                    + checkbox.render();
        }
    }

    // Preserves the same F parameter across Panel creation.
    static <F extends Family> Panel<F> createPanel(
            ThemeFactory<F> factory) {
        return new Panel<>(factory);
    }

    static ThemeFactory<? extends Family> selectFactory(String theme) {
        if ("light".equals(theme)) {
            return new LightThemeFactory();
        }
        if ("dark".equals(theme)) {
            return new DarkThemeFactory();
        }
        throw new IllegalArgumentException("Invalid theme: " + theme);
    }

    public static void main(String[] args) {
        String theme = args.length == 0
                ? "light" : args[0].toLowerCase(Locale.ROOT);

        // Factory selected dynamically: concrete family type unknown at compile time.
        ThemeFactory<? extends Family> factory = selectFactory(theme);

        // Wildcard captured for ONE call, creating a same-family Panel.
        Panel<?> panel = createPanel(factory);
        System.out.println(panel.render());
    }
}
~~~

Compile and run:

~~~text
javac -encoding UTF-8 Main.java
java Main
[Light] Button
[Light] Checkbox

java Main dark
[Dark] Button
[Dark] Checkbox
~~~

Pay attention to three details:

1. **ThemeFactory<Light>** returns only **Button<Light>** and **Checkbox<Light>** in a Java program using generics properly.
2. **Panel<F>** accepts **one** ThemeFactory<F> and compares each product's token against the factory's token. The check occurs **before** `render()`.
3. The configuration layer can return **ThemeFactory<? extends Family>** because Light vs. Dark is unknown at compile time. The generic method **createPanel** uses *wildcard capture* to keep a single consistent F parameter for the factory and panel within that call. The result is stored as **Panel<?>** because callers outside need not know the specific F.

Do not force-cast **ThemeFactory<? extends Family>** to **ThemeFactory<Light>** just because a config string says light; generics cannot deduce that fact from a runtime string. Selecting the factory happens at the configuration boundary, while consistency during product creation is protected inside `createPanel` and `Panel`.

## 5. When can generics be bypassed, and how do tokens help detect it?

Java permits legacy code or code using raw types to perform unsafe casts. The snippet below demonstrates an **intentional bug**, not a recommended implementation:

~~~java
// Simulated legacy adapter/plugin violating the generic contract.
// Types here match the Main.java example.
@SuppressWarnings({"rawtypes", "unchecked"})
static Checkbox<Light> unsafeLegacyCheckbox() {
    Checkbox raw = new DarkCheckbox();
    return (Checkbox<Light>) raw;
}
~~~

If a **ThemeFactory<Light>** uses `unsafeLegacyCheckbox()` to return a Checkbox<Light>, the generic check can be bypassed after the cast. When Panel calls **checkbox.familyType()**, the product actually returns **Dark.class**, differing from the factory's **Light.class**. Token comparison throws **IllegalArgumentException** before rendering.

In practice, similar discrepancies commonly occur at:

- **Legacy components:** APIs using Object, raw collections, or generic casts.
- **Reflection and name-based dependency injection:** classes resolved from configuration at runtime.
- **Plugins or SPIs:** external providers implementing contracts that may be misconfigured.
- **Decoded data:** objects carrying family names/IDs from JSON, databases, or messages without inherent compile-time type arguments.

**Important distinction:** the runtime check above only catches **a product declaring a different token** from the factory. If a buggy or dishonest provider makes both the product and the factory **report Light** even though behavior is not Light, the token check will not catch it. This is a **family-metadata control**, not a full behavioral verifier or a security boundary against untrusted code.

## 6. Enum or ID family tokens when marker types are not used

Some systems do not need generic type parameters on every class, for example when product families come from **configuration files**, database tables, or external services. A simpler runtime token can be used:

~~~java
enum FamilyId {
    LIGHT, DARK
}

interface FamilyTagged {
    FamilyId familyId();
}

interface SimpleButton extends FamilyTagged {
    String render();
}

interface SimpleCheckbox extends FamilyTagged {
    String render();
}

static void checkFamily(
        FamilyId selected, SimpleButton button, SimpleCheckbox checkbox) {
    if (selected != button.familyId()
            || selected != checkbox.familyId()) {
        throw new IllegalArgumentException("Mixed UI families");
    }
}
~~~

This snippet illustrates the declarations and helper method; to incorporate it into a complete Java program, place **checkFamily** inside a class and provide implementations of SimpleButton and SimpleCheckbox.

**Advantage:** tokens are easy to represent in configuration, logs, and databases, and can be validated before assembling products. **Limitation:** because SimpleButton and SimpleCheckbox do not carry F, the compiler still allows passing a LightButton and DarkCheckbox together, and the error surfaces only **at runtime**.

If the system extends families via plugins where the family list is not fixed, a central enum can become hard to maintain because adding each family forces modifying the enum. In that case, use **normalized IDs** or an immutable FamilyKey type and enforce **ID uniqueness** in a registry. With Class tokens, note that two classes with the same name loaded by **different class loaders** are two distinct Class objects; unify how APIs are loaded if the application uses a complex plugin architecture.

## 7. Choosing a mechanism based on trust boundaries

| Scenario | Suitable Mechanism | Reason |
| --- | --- | --- |
| All concrete products and factories are controlled within the same project | **Generics parameterized by F** | Catches many family-mixing errors right at compile time |
| Client uses one factory for the entire product group | **ThemeFactory<F> + Panel<F>** | Expresses relationships between product types via a shared parameter |
| Factory/products come from plugins, reflection, or legacy code | **Generics + runtime token** | Adds checks when generic info is erased or bypassed |
| Family identity is read from data or configuration | **Enum, ID, or FamilyKey** | Easy to convert, store, and report in errors |
| Product behavior must match in protocol, version, and features | **Token + capability checks and integration tests** | Matching family IDs alone do not confirm full interoperability |
| Multiple families are active simultaneously on different screens | **Per-scope factories** | Maintains consistency within each group without forcing one family app-wide |

**Do not add tokens to every product type by default.** When all instantiation lives inside controlled Java code and generic interfaces already enforce the needed constraints, duplicating tokens can bloat APIs and raise maintenance cost. Tokens pay off when there is a **realistic path** where the compiler cannot prove a shared family.

### Family tokens vs. capability and version checks

Two products both reporting **FamilyId.DARK** are not necessarily compatible if one supports protocol v2 while the other only supports v1. When there are requirements on **protocol version**, regional configuration, permissions, or feature sets, represent them with dedicated contracts and verify them explicitly. You can add a capability descriptor object or specific compatibility checks; comparing `familyId` alone is insufficient.

Similarly, a factory returning proper **Button<Light>** and **Checkbox<Light>** generics can still produce buggy objects, missing resources, or broken rendering. Generics provide **type guarantees**, whereas behavioral correctness requires appropriate unit and integration tests.

## 8. Common design mistakes

### 8.1. Treating abstract interfaces as proof of the same family

Merely because two objects implement Button and Checkbox does not imply they are compatible. To protect same-family consistency, use one factory for the product bundle and, where needed, attach **F** or tokens to the contracts.

### 8.2. Declaring generics on the factory but dropping them in the client

If the factory uses ThemeFactory<F> yet the client immediately assigns results to raw Button and raw Checkbox, the benefit of checking a shared F is lost at assembly time. Preserve **F** on APIs that must verify the relationship, using wildcards only at boundaries where the specific family is not yet known.

### 8.3. Using casts to silence the compiler

Unchecked casts at runtime can hide Light/Dark mismatches. Use them only at truly unavoidable boundaries, narrow their scope, verify tokens before use, and document the adapter's assumptions.

### 8.4. Believing instanceof can check generic F

You cannot write **instanceof Button<Light>** because of type erasure. If runtime family identification is required, provide an explicit token and compare tokens according to clear rules.

### 8.5. Using a string ID without defining source and lifecycle rules

If two plugins register the ID dark, or IDs differ in casing, the system may pick the wrong factory. Normalize keys, reject duplicates in the registry, and verify tokens before pairing products. With plugins, clarify which tokens belong to the shared API.

## 9. Verification exercises

**Exercise A — Static check:** using the generic code in Section 4, try modifying **LightThemeFactory.createCheckbox()** to **return new DarkCheckbox();**. Explain why the compiler rejects it, even though DarkCheckbox implements the same Checkbox type.

**Exercise B — Dynamic check:** create an adapter that intentionally uses raw types to return a **DarkCheckbox** from a **ThemeFactory<Light>**. Predict what happens when Panel checks tokens and explain why generics could not stop the cast code.

**Exercise C — Dynamic configuration:** select ThemeFactory<? extends Family> based on a Light/Dark argument. Use a generic method like `createPanel` in the example to build Panel<?> without casting to ThemeFactory<Light> or ThemeFactory<Dark>.

**Exercise D — Upgrading from enum to plugins:** suppose a plugin adds a HighContrast family and the application must not edit the FamilyId enum. Propose a FamilyKey using an immutable ID, duplicate-prevention rules, and where token validation sits in the provider-discovery flow.

**Exercise E — Defining guarantee limits:** if Button and Checkbox share the Light token, yet Button uses schema v1 while Checkbox uses schema v2, propose adding a version or capability check. Indicate which parts are handled by generics, which by tokens, and which by behavioral testing.

## 10. Takeaways

- **Standard interfaces** verify which **product type** each object belongs to; they do not bind different types into **the same family**.
- **Generic F** lets you express **ThemeFactory<F> → Button<F> + Checkbox<F>** and catch many family-mixing errors at compile time.
- **Family tokens** such as **Light.class**, **Dark.class**, or **FamilyId** allow comparing family identity at runtime, useful at plugin, dynamic-configuration, or legacy-code boundaries.
- **Type erasure** makes **instanceof Button<Light>** invalid; use an explicit token when runtime checking is needed.
- **Generics and tokens do not replace behavioral tests**: matching types or matching family IDs still do not prove products work properly, match versions, or satisfy all technical requirements.

When you need compatibility guarantees in Abstract Factory, start with **one factory creating the full family**. When correctness requires stronger constraints, use **generics to link products in Java code** and add **family tokens at the exact boundaries that require runtime verification**.
