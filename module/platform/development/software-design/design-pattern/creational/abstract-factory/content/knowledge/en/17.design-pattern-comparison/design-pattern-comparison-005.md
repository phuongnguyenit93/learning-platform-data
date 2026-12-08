# Abstract Factory vs. Strategy When Swapping Object Creation or Swapping Algorithms

In the module `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` (*Learning Abstract Factory in Design Patterns*), we sometimes encounter two requirements that look similar on the surface: an application needs to **swap the suite of created objects** or needs to **swap how a task is performed**. Both can be solved by defining an interface and passing an implementation into the client, yet they represent two different design intents.

This lesson belongs to the **Design Pattern Comparison** chapter. Its focus is distinguishing **Abstract Factory** from **Strategy** in scenarios involving *swapping object creation* and *swapping algorithms*, identifying when to combine both, and avoiding choosing a pattern merely because both use polymorphism.

## 1. The Deciding Question: What Needs to Change?

- **Abstract Factory** is a **creational** design pattern: it provides an interface for creating **families of related or mutually dependent objects** without letting the client depend on concrete product classes. Example: the same screen needs a `Button` and a `Badge` belonging to either the Light or Dark theme.
- **Strategy** is a **behavioral** design pattern: it encapsulates **interchangeable algorithms or processing approaches** behind a shared contract, allowing the client to delegate work to the selected algorithm. Example: sorting a list of usernames in ascending or descending order.

| Question | Abstract Factory | Strategy |
| --- | --- | --- |
| What is the varying part? | **The product family being created** | **The algorithm/way of performing a task** |
| What does the client ask for? | "Please create compatible objects for me." | "Please process the data using the selected approach." |
| What does the interface usually contain? | Multiple creation methods such as `createButton()`, `createBadge()` | Behavioral methods such as `sort(names)`, `calculate(price)` |
| When adding a variant | Create concrete products/factory for a **new family** | Create a concrete strategy for a **new algorithm** |
| Typical output | Objects conforming to product interfaces | Processing result, state, or algorithm side effects |
| Where the client uses the interface | Calls the factory, then uses the returned products | Directly calls the strategy's behavioral method |

Distinguishing by **responsibility** matters more than method names. A strategy *can* certainly contain an algorithm that creates an object; a factory can also contain complex internal logic. However, when the primary goal is creating **multiple products as a compatible suite**, Abstract Factory expresses the intent more clearly; when the primary goal is **swapping how a computation or operation is performed**, Strategy is the better fit.

## 2. A Scenario with Both Axes of Variation

Suppose we are building a user-management screen. The screen has two independent requirements:

1. **Swap UI family:** display an "Add User" `Button` and a "Total" `Badge` in either the Light or Dark theme.
2. **Swap sorting algorithm:** display the list of names in **A → Z** or **Z → A** order.

We have two options along each axis:

| | Sort A → Z | Sort Z → A |
| --- | --- | --- |
| **Light Theme** | Light Button/Badge + A → Z | Light Button/Badge + Z → A |
| **Dark Theme** | Dark Button/Badge + A → Z | Dark Button/Badge + Z → A |

**Abstract Factory** is responsible for creating the matching *family* of `LightButton` + `LightBadge` or `DarkButton` + `DarkBadge`. **Strategy** is responsible for sorting the list using an algorithm, without deciding which UI family is used.

The key design insight: there is no need to create four classes like `LightAscendingScreen`, `LightDescendingScreen`, `DarkAscendingScreen`, `DarkDescendingScreen`. We can keep a single client and pass in **two independent dependencies**.

## 3. Structure Combining Abstract Factory and Strategy

```mermaid
flowchart TB
    Root["Application startup point"]
    Root -->|Select UI family| AF["UiFactory"]
    Root -->|Select algorithm| ST["NameSortStrategy"]
    AF --> LF["LightUiFactory"]
    AF --> DF["DarkUiFactory"]
    ST --> AZ["AscendingSort"]
    ST --> ZA["DescendingSort"]
    Root --> Client["UsersScreen"]
    Client -->|Call createButton/createBadge| UI["UiFactory interface"]
    Client -->|Call sort| SI["NameSortStrategy interface"]
    UI --> Product["Same-family Button + Badge"]
    SI --> Ordered["Sorted list"]
```

The diagram illustrates responsibility relationships, not all implementations running simultaneously. The startup point selects **one** concrete factory and **one** concrete strategy and supplies them to `UsersScreen`.

One way to read the participants:

| Role | Example | What does the client see? |
| --- | --- | --- |
| Abstract factory | `UiFactory` | `createButton()`, `createBadge()` |
| Concrete factory | `LightUiFactory`, `DarkUiFactory` | Selected outside the client |
| Abstract product | `Button`, `Badge` | `render(...)` |
| Concrete product | `LightButton`, `DarkBadge`, ... | Hidden behind product interfaces |
| Strategy interface | `NameSortStrategy` | `sort(List<String>)` |
| Concrete strategy | `AscendingSort`, `DescendingSort` | Selected outside the client |
| Context/client | `UsersScreen` | Calls both the factory and the strategy via interfaces |

**Strategy is not responsible for creating the widget suite**, and **Abstract Factory does not decide username ordering**. Separating these two axes allows each part to change for one specific reason.

## 4. Complete Java Example

The example below uses strings to simulate the UI in order to clarify object organization. `render()` does not draw actual widgets; in a real GUI project, concrete products would call the corresponding UI library.

Save the entire code as `AbstractFactoryVsStrategyDemo.java`. The program uses standard Java APIs and is compatible with Java 11 and later.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class AbstractFactoryVsStrategyDemo {

    // ===== ABSTRACT FACTORY: product types to create =====
    interface Button {
        String render(String title);
    }

    interface Badge {
        String render(String label);
    }

    interface UiFactory {
        Button createButton();
        Badge createBadge();
    }

    // Concrete products of the Light family.
    static final class LightButton implements Button {
        @Override
        public String render(String title) {
            return "[Light] Button: " + title;
        }
    }

    static final class LightBadge implements Badge {
        @Override
        public String render(String label) {
            return "[Light] Badge: " + label;
        }
    }

    // Concrete products of the Dark family.
    static final class DarkButton implements Button {
        @Override
        public String render(String title) {
            return "[Dark] Button: " + title;
        }
    }

    static final class DarkBadge implements Badge {
        @Override
        public String render(String label) {
            return "[Dark] Badge: " + label;
        }
    }

    // Each factory creates all product types of the same family.
    static final class LightUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new LightButton();
        }

        @Override
        public Badge createBadge() {
            return new LightBadge();
        }
    }

    static final class DarkUiFactory implements UiFactory {
        @Override
        public Button createButton() {
            return new DarkButton();
        }

        @Override
        public Badge createBadge() {
            return new DarkBadge();
        }
    }

    // ===== STRATEGY: interchangeable ways to process data =====
    interface NameSortStrategy {
        List<String> sort(List<String> names);
    }

    static final class AscendingSort implements NameSortStrategy {
        @Override
        public List<String> sort(List<String> names) {
            List<String> result = new ArrayList<>(names);
            result.sort(Comparator.naturalOrder());
            return result;
        }
    }

    static final class DescendingSort implements NameSortStrategy {
        @Override
        public List<String> sort(List<String> names) {
            List<String> result = new ArrayList<>(names);
            result.sort(Comparator.reverseOrder());
            return result;
        }
    }

    // ===== CLIENT: uses both abstractions independently =====
    static final class UsersScreen {
        private final UiFactory uiFactory;
        private final NameSortStrategy sortStrategy;

        UsersScreen(UiFactory uiFactory, NameSortStrategy sortStrategy) {
            this.uiFactory = Objects.requireNonNull(uiFactory, "uiFactory");
            this.sortStrategy = Objects.requireNonNull(
                    sortStrategy, "sortStrategy");
        }

        void show(List<String> names) {
            List<String> ordered = sortStrategy.sort(names);
            Button addButton = uiFactory.createButton();
            Badge totalBadge = uiFactory.createBadge();

            System.out.println(addButton.render("Add user"));
            System.out.println(totalBadge.render("Total: " + ordered.size()));
            System.out.println("List: " + String.join(", ", ordered));
        }
    }

    // Configuration point deciding the product family.
    static UiFactory selectUiFactory(String theme) {
        switch (theme.trim().toLowerCase(Locale.ROOT)) {
            case "light":
                return new LightUiFactory();
            case "dark":
                return new DarkUiFactory();
            default:
                throw new IllegalArgumentException(
                        "Unsupported theme: " + theme);
        }
    }

    // Configuration point deciding the algorithm.
    static NameSortStrategy selectSortStrategy(String order) {
        switch (order.trim().toLowerCase(Locale.ROOT)) {
            case "az":
                return new AscendingSort();
            case "za":
                return new DescendingSort();
            default:
                throw new IllegalArgumentException(
                        "Unsupported order: " + order);
        }
    }

    public static void main(String[] args) {
        String theme = args.length > 0 ? args[0] : "light";
        String order = args.length > 1 ? args[1] : "az";

        UiFactory factory = selectUiFactory(theme);
        NameSortStrategy strategy = selectSortStrategy(order);
        UsersScreen screen = new UsersScreen(factory, strategy);

        screen.show(List.of("Chi", "An", "Binh"));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 AbstractFactoryVsStrategyDemo.java
java AbstractFactoryVsStrategyDemo light az
java AbstractFactoryVsStrategyDemo dark za
```

Expected output for `light az`:

```text
[Light] Button: Add user
[Light] Badge: Total: 3
List: An, Binh, Chi
```

Expected output for `dark za`:

```text
[Dark] Button: Add user
[Dark] Badge: Total: 3
List: Chi, Binh, An
```

Try running the other two combinations, `light za` and `dark az`. The colors/theme in the first two lines vary with the **factory**, while the name ordering in the last line varies with the **strategy**. Both decisions sit at the startup point; `UsersScreen` has no `switch` or `instanceof` to distinguish Light/Dark or A→Z/Z→A.

In the example, each concrete strategy makes a **copy** of the list before sorting, so the input list is not mutated. That is a **decision about the algorithm contract** in this example, not a mandatory requirement of the Strategy pattern.

## 5. Call Flow Analysis: Creating Products vs. Executing an Algorithm

Suppose the startup point passed `DarkUiFactory` and `DescendingSort` to a `UsersScreen`. When `show(names)` runs:

```mermaid
sequenceDiagram
    participant Client as UsersScreen
    participant Strategy as DescendingSort
    participant Factory as DarkUiFactory
    Client->>Strategy: sort(names)
    Strategy-->>Client: [Chi, Binh, An]
    Client->>Factory: createButton()
    Factory-->>Client: DarkButton
    Client->>Factory: createBadge()
    Factory-->>Client: DarkBadge
    Note over Client: Use Button, Badge via interfaces
    Note over Client: Display list using Strategy result
```

Analyzing each call:

1. `sortStrategy.sort(names)` **executes an algorithm** and returns the sorted list. The client does not need to know which comparator is used.
2. `uiFactory.createButton()` and `uiFactory.createBadge()` **instantiate two products** belonging to the Dark family. The client does not need to know concrete class names.
3. `button.render(...)` and `badge.render(...)` use the **behavior of the newly created products**.

This clarifies the boundary: the factory **supplies objects**, whereas the strategy **supplies how a task is performed**. Both can be injected via constructors, yet dependency injection is a code-organization technique and does not turn them into the same pattern.

## 6. Comparing Extension Costs

Suppose the screen needs a new **High Contrast theme** option. With Abstract Factory, we add the corresponding concrete products (`HighContrastButton`, `HighContrastBadge`), a `HighContrastUiFactory` implementing `UiFactory`, and then update factory selection. The sorting code in `UsersScreen` and the two existing strategies need no knowledge of the new theme.

If we want to add a **sort by name length** algorithm, with Strategy we create `LengthSort implements NameSortStrategy` and update where strategies are chosen. `LightUiFactory`, `DarkUiFactory`, and the concrete products need no knowledge of the new algorithm.

| Change | Primary place to extend | Parts that typically remain unchanged |
| --- | --- | --- |
| Add a product family (High Contrast) | Corresponding concrete products, concrete factory, and family selection registration | `UiFactory`, `UsersScreen`, sorting strategies |
| Add an algorithm (by name length) | One concrete strategy and algorithm selection registration | UI products/factories, `UsersScreen` |
| Add a **product type** (`TextField`) | `TextField` interface, concrete products, and **all** concrete factories | Sorting strategies; clients not yet using TextField |
| Change the **algorithm contract** (`sort` requires an extra mandatory parameter) | Strategy interface, implementations, and clients calling the method | UI factories |

Abstract Factory is especially favorable when **product types are relatively stable** while new product families are added frequently. It is less convenient when product types are added continuously, because the factory interface and every concrete factory must be updated. Strategy is typically convenient when the number of algorithm choices grows while **the behavioral contract stays stable**. Both share a limitation: changing the shared contract can affect all implementations.

## 7. Situations Where Choosing the Wrong Pattern Is Easy

### 7.1. Using Strategy to Model an Entire Product Family

Suppose there is a `ThemeStrategy` containing `createButton()` and `createBadge()`, where each implementation creates an entire widget family. If the real goal is **supplying a suite of compatible objects**, this structure plays an **Abstract Factory role**, even if the interface is named `Strategy`. Name and document responsibilities based on what an object **does**, not merely the shape of its interface.

### 7.2. Using Abstract Factory to Select One Algorithm

If the requirement is simply swapping how a list is sorted, creating `AscendingSortFactory` and `DescendingSortFactory` classes just to instantiate each sorter can make the design unnecessarily complex. Often you only need to inject a `NameSortStrategy`, or even a `Comparator<String>` when the problem is solely order comparison.

Conversely, there are cases where **a factory creates strategies** or a strategy is chosen from **a factory**: that organization is not wrong, provided there is a clear reason involving lifecycle, configuration, or multiple objects to initialize.

### 7.3. Treating Every Runtime Choice as Strategy

Both patterns can select implementations at runtime. `selectUiFactory(theme)` selects how to create a UI family; `selectSortStrategy(order)` selects a sorting algorithm. **Selection timing** is not a sign that distinguishes the two patterns; look at the **responsibility after selection**.

### 7.4. Using Abstract Factory Just to Change Colors

If widgets are identical in creation and behavior and differ only by a few color codes, an existing **design tokens** system, theme provider, or style configuration may be simpler. Abstract Factory is worth considering when there are **genuinely distinct product variants** that must be created as a cohesive suite.

### 7.5. Trying to Swap the Factory After Products Have Been Created

Switching `uiFactory` from Light to Dark does not automatically turn an already created `LightButton` into a `DarkButton`. You must recreate components, update UI state, or use an appropriate dynamic theming mechanism. Likewise, swapping the sort strategy does not automatically re-sort an already displayed list unless the client re-runs the algorithm and re-renders the result.

## 8. When to Combine Both?

The combination in section 4 fits when **two axes vary independently**: theme governs the UI suite, while sort preference governs the algorithm. Combining them is typically beneficial when an application has:

- Multiple **families of related objects**, such as platform-specific components, driver suites for compatible services, or format-specific parser/serializer pairs.
- Multiple **interchangeable processing approaches**, such as algorithms for sorting, pricing, routing, or promotion rules.
- Clients that need to **mix and match options** from both groups without creating a separate class for every combination.

In a real application, selecting the factory and strategy can live in the composition root, DI container, or per-request configuration. If one request can use a different theme/algorithm than another, supply dependencies with an **appropriate scope** to avoid accidentally sharing mutable global configuration across requests.

A decision method:

| Check question | Option to consider |
| --- | --- |
| Do we need to create **multiple object types** that must stay compatible under one variant? | Abstract Factory |
| Do we need to perform **the same task** using multiple algorithms? | Strategy |
| Do both the product suite **and** the algorithm need to swap independently? | Combine both patterns with two interfaces |
| Creating only one simple object type? | Factory Method or simple factory, depending on context |
| Is the algorithm a very short call already covered by a standard interface like `Comparator`? | Leverage library interfaces/functions before creating a new class hierarchy |

Do not mistake Abstract Factory for a fix for every `new` statement, or Strategy for a fix for every `if` statement. Both patterns are useful when there are **clear axes of change** and encapsulating those axes genuinely reduces coupling between parts.

## 9. Verifying Design and Behavior

With the demo program, you can verify the independence of the two axes without a testing library:

```java
// Place this method inside AbstractFactoryVsStrategyDemo
// and call it from main() if you want a self-check.
static void verifyIndependentChoices() {
    List<String> names = List.of("Chi", "An", "Binh");
    NameSortStrategy asc = new AscendingSort();
    NameSortStrategy desc = new DescendingSort();

    if (!asc.sort(names).equals(List.of("An", "Binh", "Chi"))) {
        throw new AssertionError("AscendingSort is wrong");
    }
    if (!desc.sort(names).equals(List.of("Chi", "Binh", "An"))) {
        throw new AssertionError("DescendingSort is wrong");
    }
    if (!names.equals(List.of("Chi", "An", "Binh"))) {
        throw new AssertionError("Strategy mutated input data");
    }

    UiFactory light = new LightUiFactory();
    UiFactory dark = new DarkUiFactory();
    if (!(light.createButton() instanceof LightButton)
            || !(light.createBadge() instanceof LightBadge)) {
        throw new AssertionError("LightUiFactory mixed families");
    }
    if (!(dark.createButton() instanceof DarkButton)
            || !(dark.createBadge() instanceof DarkBadge)) {
        throw new AssertionError("DarkUiFactory mixed families");
    }
}
```

The Strategy checks observe **sort order** and keeping input data untouched; the Abstract Factory checks observe that **each product type belongs to the right family**. Testing `UsersScreen` output across all four combinations confirms that both choices work together. Using `instanceof` in **factory tests** is appropriate for catching cross-family mixing; business clients should continue using interfaces rather than inspecting concrete classes.

If the application requires Vietnamese collation order, the natural string comparison in the example (`Comparator.naturalOrder()`) **does not replace** a locale-aware comparator. In that case, the Strategy implementation can use a properly configured `Collator`; doing so does not change Abstract Factory.

## 10. Practice Exercises

**Exercise 1 — Add a product family.** Add `HighContrastButton`, `HighContrastBadge`, and `HighContrastUiFactory`. Add a `contrast` option in `selectUiFactory()`, then run both strategies with the new family. Identify which classes did not need changes.

**Exercise 2 — Add an algorithm.** Write `LengthSort` to sort names by ascending length; when lengths are equal, sort alphabetically. Add a `length` option in `selectSortStrategy()`. Verify that both Light and Dark work with the new algorithm without editing factories.

**Exercise 3 — Spot misplaced responsibility.** Suppose `DarkUiFactory` adds `List<String> sortNames(...)`. Explain why this behavior does not belong to the responsibility of creating a UI product family, then move it to a concrete strategy.

**Exercise 4 — Evaluate a simpler alternative.** An application only needs to sort a table A→Z/Z→A and already uses a UI framework with a built-in theme provider. Consider whether you need to build both `UiFactory` and `NameSortStrategy`, or whether configuring the framework's theme and a `Comparator` is sufficient.

**Self-check:** If the theme changes while the sorting algorithm stays the same, which classes must change? If the algorithm changes while widgets stay Light, which classes must change? If a `TextField` product type is added, why must every concrete factory be revisited while the two sorting strategies do not?

## Conclusion

**Abstract Factory** answers **"which family's object suite should we create?"**; **Strategy** answers **"which algorithm should perform the task?"**. When an application needs both, separate **product variation** from **behavioral variation**, pass two independent abstractions into the client, and test each responsibility separately. Choose patterns based on what needs to change and which contracts you want to keep stable; that keeps code extensible without creating unnecessary classes or conditional branches.
