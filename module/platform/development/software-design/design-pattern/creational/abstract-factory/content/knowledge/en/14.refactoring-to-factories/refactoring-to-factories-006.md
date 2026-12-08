# Moving Family Selection to the Composition Root in Small Steps

## 1. Problem to Solve When Refactoring

In a booking application, multiple screens need to create buttons and dialogs under the same **Light** or **Dark** theme. Initially, each screen may check configuration itself to instantiate concrete product classes:

~~~java
class BookingScreen {
    void show(boolean darkMode) {
        Button confirm = darkMode
                ? new DarkButton()
                : new LightButton();

        Dialog message = darkMode
                ? new DarkDialog()
                : new LightDialog();

        confirm.render("Confirm booking");
        message.show("Booking successful");
    }
}
~~~

In the example above, `Button` and `Dialog` are product interfaces, while the Light/Dark classes are implementations. When multiple screens duplicate this product-selection snippet, problems emerge:

- The same configuration can be interpreted differently by each screen.
- One buggy branch might pair `DarkButton` with `LightDialog`.
- Adding a new family, such as High Contrast, requires editing many clients.
- UI code bears both the responsibility of **using products** and the responsibility of **selecting implementation classes**.
- Tests wanting to swap an entire family must meddle with flags or object creation statements inside the client.

**The refactoring goal** is to move the **product family selection** decision out of the screens, centralize it at the **composition root** (dependency assembly point), and pass an appropriate `UIFactory` into clients. This is how the **Abstract Factory** pattern in the *Creational Design Patterns* group is applied.

The important point of this lesson is not writing a new factory as fast as possible. The focus is **shifting responsibilities through multiple small, testable changes while preserving existing behavior**.

## 2. What Is a Composition Root and Why Place the Decision There?

A **composition root** is the place where an application or processing scope **creates, selects, and wires concrete dependencies** to form higher-level objects. In a simple Java application, that may be `main()`. In a web application, it may be dependency injection startup configuration or the dependency creation point for a request/usage scope.

The composition root typically knows:

- Which configuration, platform, or profile the application is running with.
- Which concrete factories and service implementations are available.
- How to supply those dependencies to business or UI classes.

Conversely, `BookingScreen` only needs to know: **"I have a Button and a Dialog to use"**. The screen does not need to know environment variable names, Light/Dark class names, or concrete factory instantiation statements.

Before and after diagram:

~~~mermaid
flowchart LR
    subgraph Before["Before refactoring"]
        S1["BookingScreen"] --> C1["if (darkMode)"]
        S2["HelpScreen"] --> C2["if (theme)"]
        C1 --> P1["Light/Dark Products"]
        C2 --> P1
    end
    subgraph After["After refactoring"]
        Root["Composition root"] --> F["Selected UIFactory"]
        F --> S3["BookingScreen"]
        F --> S4["HelpScreen"]
        S3 --> AP["Button / Dialog interfaces"]
        S4 --> AP
    end
~~~

The diagram illustrates responsibilities: in actual code, the composition root **passes the factory** into the client's constructor; the client **calls product creation methods** on the factory, then uses them through product interfaces.

### 2.1. Selecting a Factory and Creating Products Are Two Distinct Responsibilities

**Selecting the family:** checking configuration to decide `LightUIFactory` or `DarkUIFactory`. This sits at the composition root or a selector called by the root.

**Creating products in the family:** `LightUIFactory.createButton()` creates `LightButton`; `DarkUIFactory.createDialog()` creates `DarkDialog`. This sits in concrete factories.

**Using products:** `BookingScreen` calls `button.render(...)` and `dialog.show(...)` via the interfaces. It neither selects the family nor calls concrete product constructors.

This separation helps client code apply the **depend on abstractions** principle. It also establishes a consistency point: multiple products in the same scope can be created from **the same selected factory**.

### 2.2. "One Selection Point" Does Not Necessarily Mean "One Global Factory"

The composition root may create one factory for the entire application, or choose a separate factory per user session or per request if requirements call for it. There is no need to turn the factory into a Singleton or store it in a global variable.

For example, if each user has their own theme, the factory can be selected when creating **that user's UI scope**. There is still only one place responsible for choosing for that scope; screens within that scope receive the same selection via dependency.

## 3. Scoping Changes Before Modifying Code

To migrate a running system to Abstract Factory, clearly identify:

| Survey question | Examples to look for | How to handle |
| --- | --- | --- |
| Who decides the family? | `if (darkMode)`, `switch (theme)`, reading `APP_THEME` | Move to the assembly boundary |
| Who directly creates products? | `new LightButton()`, `new DarkDialog()` | Consolidate into concrete factories |
| What does the client need to do with products? | `render()`, `show()` | Express via product interfaces |
| Which products must share a family? | Button and dialog within one screen | Create from one `UIFactory` |
| What behavior must stay unchanged? | Content, display order, error branches | Record as comparison baseline |
| What scope does the factory live in? | An app, a session, a request | Define ownership and lifecycle |
| How many client creation sites exist? | `main()`, controllers, test setups | Migrate usage sites incrementally per plan |

**Do not change too many things at once.** When simultaneously renaming methods, swapping UI libraries, altering business flows, and introducing a factory, bugs become very hard to trace. A good refactoring creates steps where each step has an observable goal.

### 3.1. Set Concrete Completion Criteria

After refactoring, a design meets its goals when:

1. Clients use `Button`, `Dialog`, and `UIFactory`; they do not use `DarkButton`, `LightDialog`, or read configuration themselves to pick a family.
2. Products that must work together are created from the same concrete factory for the defined scope.
3. The factory selection decision sits at the composition root or a selector class called by the root.
4. Invalid configuration has explicit handling; it does not silently select an unintended family.
5. Observable behavior of Light and Dark flows remains equivalent before and after refactoring.

These criteria describe **behavior and dependency boundaries**, without requiring any specific DI framework.

## 4. Small-Step Refactoring Roadmap

The work can be split into six steps. Each step produces an intermediate state that can be read, understood, and evaluated.

### Step 0 — Record Current Behavior and Paths

Before moving responsibilities, record at least two cases:

~~~text
theme=light:
  [Light] Button: Confirm booking
  [Light] Dialog: Booking successful

theme=dark:
  [Dark] Button: Confirm booking
  [Dark] Dialog: Booking successful
~~~

If there is important event handling, state, or call ordering, record those characteristics too. Do not merely check that the application "starts up".

In a real project, you can use existing behavioral tests or agreed manual checks. For this article, console outputs are **behavioral simulations** to make tracking easy.

### Step 1 — Ensure Interfaces Exist for Each Product Type

Extract the common behavior the client needs:

~~~java
interface Button {
    void render(String label);
}

interface Dialog {
    void show(String message);
}
~~~

Keep existing classes intact and have them implement the interfaces. If they already implement the interfaces, this step simply verifies the contracts are adequate.

~~~java
class LightButton implements Button {
    @Override
    public void render(String label) {
        System.out.println("[Light] Button: " + label);
    }
}

// DarkButton also implements Button with the same contract.
~~~

**Why do this first?** Only when the client depends on product interfaces does swapping factories avoid forcing the client to know concrete product types. Do not pull Light/Dark-specific methods into the shared contract just for code-migration convenience.

### Step 2 — Create the Abstract Factory and Concrete Factories

Declare one method per product type that needs synchronization:

~~~java
interface UIFactory {
    Button createButton();
    Dialog createDialog();
}
~~~

Implement each family in a factory:

~~~java
class LightUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Dialog createDialog() {
        return new LightDialog();
    }
}

class DarkUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Dialog createDialog() {
        return new DarkDialog();
    }
}
~~~

At this point, product creation code for each family is **grouped and clearly named**. You can verify independently that `LightUIFactory` returns Light products for both Button and Dialog, and similarly for Dark.

There is no need to modify all screens at once. The new concrete factories can coexist with legacy client code during a brief transition period.

### Step 3 — Switch One Client to Accept the Factory via Constructor

Pick a simple screen first. Instead of letting the screen instantiate concrete classes itself, pass `UIFactory` in:

~~~java
class BookingScreen {
    private final Button confirmButton;
    private final Dialog confirmationDialog;

    BookingScreen(UIFactory factory) {
        this.confirmButton = factory.createButton();
        this.confirmationDialog = factory.createDialog();
    }

    void show() {
        confirmButton.render("Confirm booking");
        confirmationDialog.show("Booking successful");
    }
}
~~~

During this phase, **the screen's call site** may instantiate the factory right next to the call:

~~~java
// Temporary call site during transition.
UIFactory factory = darkMode
        ? new DarkUIFactory()
        : new LightUIFactory();

BookingScreen screen = new BookingScreen(factory);
screen.show();
~~~

This approach eliminates the Light/Dark decision **inside `BookingScreen`**, though the decision may still be scattered across multiple call sites. This is an **intermediate state**, not the final destination.

Strength of this step: you can migrate screens one by one without forcing every screen to change its constructor simultaneously. Keep temporary code within a managed scope and plan for its removal.

### Step 4 — Centralize Family Selection at the Composition Root

Once clients accept `UIFactory`, consolidate reading configuration and selecting the concrete factory at the application assembly point:

~~~java
final Theme theme = Theme.parse(rawTheme);
final UIFactory factory = chooseFactory(theme);

BookingScreen bookingScreen = new BookingScreen(factory);
HelpScreen helpScreen = new HelpScreen(factory);
~~~

Note the roles:

- `Theme.parse(rawTheme)` validates and converts configuration into a strongly typed value.
- `chooseFactory(theme)` maps a valid theme to a concrete factory.
- The composition root supplies **the same factory** to two screens belonging to the same scope.
- `BookingScreen` and `HelpScreen` do not take a `darkMode` flag and do not know theme names.

You do not have to cram configuration parsing and factory creation into one huge function. You can extract a dedicated `ThemeResolver` or `UIFactorySelector` for easier testing, as long as **the composition root remains the coordinator of selection and wiring**.

### Step 5 — Migrate Remaining Clients and Clean Up Old Branches

After one screen works properly, sequentially migrate the other screens to the same constructor injection mechanism. After each site is migrated, remove the Light/Dark selection branches and unused concrete constructors in **that client**.

Signs of completion:

~~~text
Client: no more if (darkMode), new LightButton(), new DarkDialog().
Factory: holds concrete product new ... statements.
Composition root: holds LightUIFactory or DarkUIFactory selection.
~~~

Do not keep **two parallel selection paths** for too long — a new path at the root and an old path in clients — because some screens could end up picking the wrong family when configuration updates.

### Step 6 — Verify Behavior and Dependency Scope

Re-verify the Light/Dark flows recorded in Step 0. At the same time, inspect **dependency relationships**:

- Does any client still read `APP_THEME` itself or call `new DarkButton()`?
- Does any place create a Button from one factory and a Dialog from another?
- When adding a new family, does client handling code need to be modified?
- Can a fake factory be passed to clients in tests?
- When configuration input is invalid, does the application handle it according to policy?

A complete refactoring may change **code structure and dependency locations**, but must not arbitrarily change display content, business control flow, or user-facing outcomes.

## 5. Complete Java: Selecting One Factory at the Composition Root

The following program shows **the post-refactoring state**. There are two product families (`Light` and `Dark`), two product types (`Button` and `Dialog`), and two screens sharing the same selection.

To keep the example self-contained, `main()` acts as the composition root. The no-argument case is specified to default to Light; if an argument is supplied with an invalid theme name, the program **reports an error**, avoiding silently overriding configuration intent.

Save all code as **`CompositionRootDemo.java`**:

~~~java
import java.util.Locale;

// 1. Abstract Products
interface Button {
    void render(String label);
}

interface Dialog {
    void show(String message);
}

// 2. Abstract Factory
interface UIFactory {
    Button createButton();
    Dialog createDialog();
}

// 3. Concrete Products: Light
class LightButton implements Button {
    @Override
    public void render(String label) {
        System.out.println("[Light] Button: " + label);
    }
}

class LightDialog implements Dialog {
    @Override
    public void show(String message) {
        System.out.println("[Light] Dialog: " + message);
    }
}

// 4. Concrete Products: Dark
class DarkButton implements Button {
    @Override
    public void render(String label) {
        System.out.println("[Dark] Button: " + label);
    }
}

class DarkDialog implements Dialog {
    @Override
    public void show(String message) {
        System.out.println("[Dark] Dialog: " + message);
    }
}

// 5. Concrete Factories
class LightUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Dialog createDialog() {
        return new LightDialog();
    }
}

class DarkUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Dialog createDialog() {
        return new DarkDialog();
    }
}

// 6. Client 1: uses both Button and Dialog
class BookingScreen {
    private final Button button;
    private final Dialog dialog;

    BookingScreen(UIFactory factory) {
        this.button = factory.createButton();
        this.dialog = factory.createDialog();
    }

    void show() {
        button.render("Confirm booking");
        dialog.show("Booking successful");
    }
}

// 7. Client 2: uses Dialog, does not select theme
class HelpScreen {
    private final Dialog dialog;

    HelpScreen(UIFactory factory) {
        this.dialog = factory.createDialog();
    }

    void show() {
        dialog.show("Booking guide");
    }
}

// 8. Validated configuration value
enum Theme {
    LIGHT, DARK;

    static Theme parse(String raw) {
        if (raw == null) {
            // Example specifies that no option means using Light.
            return LIGHT;
        }

        String value = raw.trim()
                .toLowerCase(Locale.ROOT);

        switch (value) {
            case "light":
                return LIGHT;
            case "dark":
                return DARK;
            default:
                throw new IllegalArgumentException(
                    "Invalid theme: please choose 'light' or 'dark'."
                );
        }
    }
}

// 9. Composition root
public class CompositionRootDemo {
    private static UIFactory chooseFactory(Theme theme) {
        switch (theme) {
            case LIGHT:
                return new LightUIFactory();
            case DARK:
                return new DarkUIFactory();
            default:
                throw new IllegalStateException(
                    "No factory for theme " + theme
                );
        }
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            System.err.println(
                "Usage: java CompositionRootDemo [light|dark]"
            );
            System.exit(2);
            return;
        }

        try {
            String rawTheme = args.length == 0
                    ? null
                    : args[0];

            // Read/validate configuration once.
            Theme theme = Theme.parse(rawTheme);

            // Select exactly one concrete factory for app scope.
            UIFactory factory = chooseFactory(theme);

            // Supply the same factory to related clients.
            BookingScreen booking = new BookingScreen(factory);
            HelpScreen help = new HelpScreen(factory);

            booking.show();
            help.show();
        } catch (IllegalArgumentException ex) {
            System.err.println("[ERROR] " + ex.getMessage());
            System.exit(2);
        }
    }
}
~~~

### 5.1. Running the Example

Compile and run using the JDK:

~~~bash
javac -encoding UTF-8 CompositionRootDemo.java
java CompositionRootDemo
java CompositionRootDemo dark
java CompositionRootDemo drak
~~~

With no arguments, the program displays:

~~~text
[Light] Button: Confirm booking
[Light] Dialog: Booking successful
[Light] Dialog: Booking guide
~~~

Passing `dark`, the program displays:

~~~text
[Dark] Button: Confirm booking
[Dark] Dialog: Booking successful
[Dark] Dialog: Booking guide
~~~

Passing `drak`, the program reports:

~~~text
[ERROR] Invalid theme: please choose 'light' or 'dark'.
~~~

In the invalid case, the program uses a non-zero exit code (`2`). No screen has to decide whether to use Light or Dark.

### 5.2. Which Part of the Code Is the Composition Root?

In `main()`, the block:

~~~java
Theme theme = Theme.parse(rawTheme);
UIFactory factory = chooseFactory(theme);

BookingScreen booking = new BookingScreen(factory);
HelpScreen help = new HelpScreen(factory);
~~~

is where **concrete objects are wired into the application structure**. `chooseFactory()` is just a helper method; `main()` itself coordinates the configuration source, factory selection, and dependency provision.

Notice that `chooseFactory()` knows `LightUIFactory` and `DarkUIFactory`, whereas the screens **do not know those two classes**. Having a `switch` at the assembly boundary is normal. Abstract Factory does not require eliminating all conditionals from a program; it requires **not scattering family selection decisions into product-consuming code**.

### 5.3. What Changed and What Was Preserved?

| Component | Before refactoring | After refactoring |
| --- | --- | --- |
| `BookingScreen` | Received flag and decided product classes itself | Receives `UIFactory` and uses product interfaces |
| `HelpScreen` | Chose `LightDialog`/`DarkDialog` itself | Receives the same `UIFactory` |
| Theme configuration | Could be read/interpreted multiple times | Read and resolved once at the root |
| Concrete class selection | Duplicated in clients | Centralized in concrete factories |
| Light/Dark output | Buttons and dialogs match theme | Behavior per theme preserved |
| Adding a family | Had to update multiple clients | Mainly add concrete products/factory and update selector |

This is the effect of **moving responsibilities**; the screen handling algorithm itself remains calling `render()` and `show()`.

## 6. Ensuring Every Small Step Is Verifiable

Refactoring should proceed at a clear cadence: **change one dependency boundary, verify behavior, then move to the next part**.

| Milestone | Key change | Evidence needed |
| --- | --- | --- |
| 0 | Record current Light/Dark behavior | Baseline outputs for screens exist |
| 1 | Extract product interfaces | Old classes implement them and old clients still work |
| 2 | Add concrete factories | Each factory creates matching same-family products |
| 3 | Switch one screen to constructor injection | Screen supports both Light and Dark without editing logic |
| 4 | Select factory at composition root | Multiple screens receive the same choice per scope |
| 5 | Migrate remaining screens, remove old branches | Clients have no theme-based conditionals |
| 6 | Cross-check and verify dependencies | Old behaviors preserved; only root knows family selection |

### 6.1. Testing Clients with a Fake Factory

Once a client accepts `UIFactory` via constructor, a fake factory can be passed in tests:

~~~java
// Supplementary example; uses the same Button, Dialog, UIFactory from Section 5.
class RecordingFactory implements UIFactory {
    int buttonsCreated;
    int dialogsCreated;

    @Override
    public Button createButton() {
        buttonsCreated++;
        return label -> {};
    }

    @Override
    public Dialog createDialog() {
        dialogsCreated++;
        return message -> {};
    }
}
~~~

Because `Button` and `Dialog` in the example are both functional interfaces, the lambdas above are valid.

A quick verification:

~~~java
RecordingFactory fake = new RecordingFactory();
new BookingScreen(fake).show();

if (fake.buttonsCreated != 1 || fake.dialogsCreated != 1) {
    throw new AssertionError("BookingScreen must request all required products");
}
~~~

This check confirms **the client obtains dependencies through the factory**. It is not enough to prove Light/Dark render properly or GUI events operate correctly. Those behaviors must be tested at a level appropriate for the application.

### 6.2. Specifically Testing Same-Family Creation

The `Button` and `Dialog` interfaces do not inherently prevent a buggy factory such as:

~~~java
class IncorrectDarkFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new DarkButton();
    }

    @Override
    public Dialog createDialog() {
        return new LightDialog(); // Wrong family.
    }
}
~~~

The code above still compiles because `LightDialog` implements the `Dialog` interface. Therefore, you must test that **concrete factories create the right set of products**, via concrete types in internal tests or better yet via observable compatible behavior per real requirements.

**Do not** add a `getThemeName()` method to every Abstract Product solely to satisfy a test, if that is not a client need. Choose test evidence according to contracts and business rules.

## 7. Common Pitfalls When Moving the Decision

### 7.1. Selecting the Factory in Every Client Instead of at the Composition Root

~~~java
class BookingScreen {
    BookingScreen(String theme) {
        UIFactory factory = "dark".equals(theme)
                ? new DarkUIFactory()
                : new LightUIFactory();
        // ...
    }
}
~~~

The screen uses a factory yet still selects the family itself. When adding a third variant, this code still needs edits and the conditional can be duplicated again.

**Adjustment:** replace the `String theme` parameter with `UIFactory factory`; the decision of choosing the concrete factory resides at the assembly point outside the screen.

### 7.2. Putting Environment Configuration on Product Interfaces

~~~java
interface Button {
    void render(String label);
    boolean isDarkMode();
}
~~~

If `isDarkMode()` only serves to let the client branch when deciding which `Dialog` to create, then the family decision has not been moved to the right place.

A product should describe **its own business capabilities**. The factory represents the product family, while the composition root represents contextual family selection.

### 7.3. Creating Two Separate Factories for the Same Screen

~~~java
Button button =
        new LightUIFactory().createButton();

Dialog dialog =
        new DarkUIFactory().createDialog();
~~~

This breaks the synchronization rule. If a screen needs a consistent theme, it must receive **one consistent factory selection**. Products can be created at different times, yet the source of family selection must remain unified within that scope.

### 7.4. Using a Global Mutable Factory as a Shortcut

~~~java
// Dangerous example in a multi-user-session application.
class GlobalTheme {
    static UIFactory currentFactory;
}
~~~

One user changing the theme can affect other users if every client reads the same mutable static variable. This also makes tests dependent on execution order.

**Adjustment:** pass dependencies per appropriate scope via constructor or DI mechanism; if theme is per session, each session receives its corresponding factory. A factory does not have to be a Singleton.

### 7.5. Defaulting Silently on Every Invalid Configuration

~~~java
UIFactory factory = "dark".equalsIgnoreCase(raw)
        ? new DarkUIFactory()
        : new LightUIFactory();
~~~

If `raw = "drak"`, the application silently chooses Light. For critical configuration, this is an operational bug.

In the standalone example, **omitting a theme** is treated as Light by default per contract, while **a supplied but invalid value** results in an error. A fallback policy can be used if genuinely permitted, but it must be documented and emit warnings.

### 7.6. Mixing Refactoring with Behavioral Changes

Moving `new DarkDialog()` into a factory is not the time to change message text, alter business call ordering, or rewrite the entire product lifecycle. Those changes should be separated unless required.

An easy-to-review approach is keeping existing API names and outputs during the dependency-moving step, then opening separate work for functional improvements. If a method needs to be added to an interface, consider the scope of impact on **all concrete factories**.

### 7.7. Changing Public Constructors Too Abruptly

In a library used by other modules, changing:

~~~java
BookingScreen(boolean darkMode)
~~~

to:

~~~java
BookingScreen(UIFactory factory)
~~~

can break source code of callers outside your refactoring scope. Assess **API compatibility**, migrate known call sites, and if necessary provide a transitional adapter/compatibility constructor with a clear deprecation and removal plan.

An old constructor can temporarily delegate to the factory selection mechanism, yet **variant selection code should not be kept in the client long term** since that is the target to eliminate. For internal applications with no external API consumers, updating callers directly in the same small change is sometimes simpler.

## 8. What If the Theme Changes While the Application Is Running?

A composition root at startup is just **one case**. An application allowing users to switch themes immediately needs an assembly boundary aligned with the update scope.

Suppose `BookingScreen` creates `LightButton` in its constructor. When configuration changes to Dark, changing a factory variable elsewhere **does not automatically turn `LightButton` into `DarkButton`**. Abstract Factory controls **subsequent instantiations**, not mutating already existing instances.

An update workflow could be:

~~~text
User selects Dark
→ Validate theme value
→ Obtain Dark factory for the UI scope
→ Recreate related components or update them per UI design
→ Replace old screens/components in a controlled manner
~~~

If form inputs, cursor position, checkbox state, or GUI resources must be preserved, you must decide how to **transfer state** and **release resources**. Those tasks belong to lifecycle and UI management, not automatically granted by Abstract Factory.

In multi-tenant or multi-request systems, ensure products in the same request use **the same configuration snapshot**. Do not re-read configuration between `createButton()` and `createDialog()` calls, as two products could then be chosen from two different families.

## 9. When Should and Shouldn't Decisions Move to the Composition Root?

A useful principle is distinguishing **"how the client should use objects"** from **"which implementation the application creates and supplies"**.

| Decision | Usually appropriate location | Reason |
| --- | --- | --- |
| Whether to use Light or Dark theme? | Composition root or selector called by root | It is a configuration decision selecting a family |
| Which `DarkButton` class does `DarkUIFactory` create? | `DarkUIFactory` | The factory knows concrete products in the family |
| What text does the button display? | Screen or consuming logic | That is client content/behavior |
| When should the Dialog be shown? | Client or business logic | That is the product usage flow |
| Should screens be recreated when theme changes? | UI/lifecycle coordination layer | Requires managing instances and state |
| On invalid config, fail or fallback? | Configuration mechanism at assembly boundary | Depends on operational requirements |
| Does `createDialog()` always return a new instance? | Factory contract and concrete factory | Depends on product lifecycle rules |

**Do not cram all logic into `main()`.** The composition root can call dedicated `ThemeResolver` and `FactorySelector` components. The core point is that the rest of the application **receives the chosen dependency**, rather than re-making the decision itself.

## 10. Self-Check Questions

**Question 1.** `BookingScreen` already calls `factory.createButton()`, yet its constructor still takes `boolean darkMode` and creates `DarkUIFactory` itself. Has the goal been reached?

**Answer:** Not completely. The family selection decision is still in the client. A `UIFactory` already selected at the composition root should be passed into the screen.

**Question 2.** Why migrate one screen before migrating the entire system?

**Answer:** To have a small change that is easy to compare against previous behavior. Once the way of receiving the factory and using product interfaces is stable, it can be applied to other clients while keeping bug localization easy.

**Question 3.** Can a factory create `DarkButton` and `LightDialog` and still compile in Java?

**Answer:** Yes, because both dialogs implement the `Dialog` interface. Family compatibility must be ensured by implementation discipline and appropriate tests.

**Question 4.** If each user has a different theme, should the factory be a global static variable?

**Answer:** Usually no. Supply the factory per user or session scope to prevent one choice from unintentionally affecting others.

**Question 5.** Can `switch (theme)` stay in `main()`?

**Answer:** Yes. Choosing a factory is the composition root's responsibility; Abstract Factory does not forbid every `switch`. What must be avoided is `switch` duplicated inside clients using the products.

**Question 6.** When a user switches from Light to Dark, why doesn't swapping the factory automatically update old UI elements?

**Answer:** Existing Light objects have already been instantiated and have their own lifecycle. They must be recreated or updated through an appropriate UI mechanism.

**Question 7.** Where do code edits go when adding a High Contrast family?

**Answer:** Add concrete products, a concrete factory, and update the factory selector. Clients using shared interfaces generally need no modification, provided product contracts do not change.

## 11. Conclusion

When refactoring to **Abstract Factory**, moving family selection to the **composition root** leaves clients such as `BookingScreen` depending only on `UIFactory`, `Button`, and `Dialog`. Concrete factories take care of creating compatible products within the same family, while the root decides which family is used based on configuration and usage scope.

Working in small steps — recording behavior, extracting product interfaces, adding factories, migrating clients one by one via constructor injection, centralizing selection at the root, and cleaning up old branches — keeps changes verifiable and minimizes errors. The end destination is **a consistent family selection decision at the assembly boundary**, while product-using logic remains stable when switching between variants.
