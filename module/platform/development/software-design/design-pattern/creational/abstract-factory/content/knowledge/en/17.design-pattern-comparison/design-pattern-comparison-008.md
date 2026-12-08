# Selection Criteria Table Based on Number of Families, Product Types, and Extension Direction

## 1. Why Compare by Number of Families and Product Types?

When designing a Java system, the question is usually not "can we use **Abstract Factory**?" but **"will this pattern reduce the parts of code we have to edit as requirements grow?"**. An application with only one logger type that needs its implementation swapped is completely different from an application that must consistently create buttons, dialogs, and checkboxes for Windows, macOS, or Linux.

Abstract Factory belongs to **Creational Design Patterns**. It provides a contract for creating **multiple related or mutually dependent object types** without requiring the client to know concrete product classes. When deciding whether to choose this pattern, three questions are especially important:

1. How many **product families** does the system have?
2. How many **product types** must each family provide?
3. In the future, will the system more often **add new families** or **add new product types**?

This lesson is a comparison and decision-making tool. Numbers help clarify extension directions, yet they do not replace examining business needs, complexity, compatibility rules, and the actual scope of change.

## 2. Modeling with H and P

Let:

- **H** (*families*): the number of **product families**, or complete variant suites. For example, `Windows`, `macOS`, and `Linux` correspond to `H = 3`.
- **P** (*product types*): the number of **product types** each family must provide. For example, `Button`, `Dialog`, and `Checkbox` correspond to `P = 3`.
- **Cell (family, type)**: a concrete product choice or implementation for that role within a family.

In the simplest model, if every product type in every family has its own implementation class, the number of concrete product classes is roughly **H × P**.

| Product type | Windows family | macOS family | Linux family |
| --- | --- | --- | --- |
| `Button` | `WindowsButton` | `MacButton` | `LinuxButton` |
| `Dialog` | `WindowsDialog` | `MacDialog` | `LinuxDialog` |
| `Checkbox` | `WindowsCheckbox` | `MacCheckbox` | `LinuxCheckbox` |

The table above has **H = 3** family columns and **P = 3** product-type rows, corresponding to **9 implementation cells**. An Abstract Factory structure typically adds:

- **P product interfaces**: `Button`, `Dialog`, and `Checkbox`.
- **One abstract factory interface**: `UIFactory` declaring three creation methods.
- **H concrete factories**: `WindowsUIFactory`, `MacUIFactory`, and `LinuxUIFactory`.
- **Clients**: know only `UIFactory` and the product interfaces.

Contract example:

~~~java
interface Button {
    void render();
}

interface Dialog {
    void show();
}

interface Checkbox {
    boolean isChecked();
}

interface UIFactory {
    Button createButton();
    Dialog createDialog();
    Checkbox createCheckbox();
}
~~~

**Limitation of counting:** `H × P` is an easy-to-learn rectangular model, not a law about class count. Two families can reuse one product implementation; one product type can have multiple configurations; and some combinations may not be supported. Treat `H` and `P` as **design roles and families**, not mandatory class counts.

### 2.1. A Product Family Is Not Just Any Collection of Classes

A family is meaningful only when the products inside it must be **coordinated under a shared rule**. For instance, a screen running the macOS UI should use both buttons and dialogs from the macOS family.

Do not lump `PaymentGateway` and `Logger` into a "family" merely because both classes are instantiated at startup. If the choice of payment provider and logger type are **independent**, a single abstract factory can introduce unnecessary coupling.

You can ask a diagnostic question:

> When switching configuration from family A to family B, do we need to change **multiple product types together** for the system to work correctly or consistently?

If the answer is yes and the product types share common contracts, Abstract Factory is a strong candidate.

## 3. Main Criteria Table: H, P, and Extension Direction

The following table describes selection tendencies, **not hard thresholds**. Class count and maintenance cost depend on codebase size, shared APIs, number of clients, and implementation style.

| Situation | H/P indicator | Direction to consider | Reason |
| --- | --- | --- | --- |
| Creating only one simple class | `H = 1, P = 1` | Constructor or direct dependency injection | No clear benefit yet from adding a factory system |
| One product type, multiple implementations | `H > 1, P = 1` | Simple factory, Factory Method, or supplying dependency via interface | No need yet to synchronize **multiple** product types |
| One family with multiple product types | `H = 1, P > 1` | Direct creation, assembly module, or compact factory if initialization is complex | No choice between **families** to isolate |
| Multiple families, multiple types, must be compatible | `H > 1, P > 1` | **Abstract Factory** | Centralizes picking one family and creating multiple product types consistently |
| New families added frequently | `H` grows rapidly, `P` fairly stable | **Abstract Factory is usually favorable** | Can add new concrete factories/families while clients keep the same contract |
| New product types added frequently | `P` grows rapidly, many existing families | Consider splitting factories, separating contracts, or other organization | Each new type can force updating every concrete factory |
| Roles vary independently | Many variants but no same-family rule | Separate factories, dependency injection, Strategy, or composition | A "fixed" family would impose unnecessary coupling |
| Only a few combinations in the matrix are valid | **Sparse** product system | Capability/adapter design per actual combination, or smaller factories | One factory forcing every type risks unsupported methods |
| Many steps to build **one** complex object | Not characterized by H/P | Builder | Primary issue is the assembly process for a single object |

### 3.1. There Is No Rule Saying "H >= 3 Means You Must Use Abstract Factory"

Examples:

- **H = 2, P = 2**, yet 30 screens depend on same-theme products: Abstract Factory can yield clear benefits.
- **H = 10, P = 1**, yet only one client picks one strategy: a simple factory may suffice.
- **H = 2, P = 12**, yet each product type changes its interface frequently: one large abstract factory can become a bottleneck.

What must be measured is not only **current H/P size**, but also **compatibility rules, change frequency, and change propagation scope**.

## 4. How Does Extension Direction Affect Code Modification Cost?

Suppose we start with `H = 2` families and `P = 3` product types:

~~~text
              Button        Dialog        Checkbox
Light         LightButton   LightDialog   LightCheckbox
Dark          DarkButton    DarkDialog    DarkCheckbox
~~~

### 4.1. Adding a New Family: Increasing H

To add the **High Contrast** family, a full setup typically requires:

1. Adding product `HighContrastButton`.
2. Adding product `HighContrastDialog`.
3. Adding product `HighContrastCheckbox`.
4. Writing `HighContrastUIFactory implements UIFactory`.
5. Updating the factory-selection/configuration point to recognize High Contrast.
6. Verifying that created products belong to the same family and are compatible.

**Usually neither `UIFactory` nor clients using the interfaces need to change**, provided product contracts stay unchanged.

In the simple model, new implementation work grows with **P product types per family** plus one concrete factory. We can say the implementation effort for a new family **scales with P** in this model, though this is not runtime algorithmic complexity.

### 4.2. Adding a New Product Type: Increasing P

To add a `Slider` type across all families, we typically must:

1. Create interface `Slider`.
2. Add `Slider createSlider()` to `UIFactory`.
3. Create `LightSlider` and `DarkSlider`.
4. Add `createSlider()` implementations in `LightUIFactory` and `DarkUIFactory`.
5. Update all other existing concrete factories if there are more families.
6. Add `Slider` contract tests and per-family creation tests.

**Pain point:** the `UIFactory` interface changes and **every existing concrete factory** must support the new method. In the simple model, implementation work grows with the **H existing families**, though clients that do not use `Slider` usually do not need edits.

### 4.3. Impact Comparison Table

| Change type | Product interface | Abstract factory interface | Concrete product | Concrete factory | Existing clients |
| --- | --- | --- | --- | --- | --- |
| **Add a family** | Usually unchanged | Usually unchanged | Add up to roughly `P` implementations (if each cell is distinct) | Add one factory | Usually unchanged; update selection at root |
| **Add a product type** | Add one interface | Add one creation method | Add up to roughly `H` implementations | Edit `H` factories | Old clients usually unchanged; clients needing the new type add logic |
| **Change constructor of one concrete product** | Usually unchanged | Unchanged | Edit the relevant class | Edit creation in the corresponding factory | Usually unchanged |
| **Change shared contract of a product type** | Edit that type's interface | May stay unchanged if return type stays the same | Edit relevant implementations | May change depending on instantiation | Clients depending on the changed contract may need updates |
| **Swap family via configuration** | Unchanged | Unchanged | No edits needed | No edits needed if family already exists | Supply a different concrete factory at the wiring point |

Here **"adding a type"** assumes every family supports that product type. If only a few families have `Slider`, extending a shared factory interface may be inappropriate: other families risk throwing `UnsupportedOperationException`. Consider **splitting factory interfaces** by capability before introducing a method that cannot be implemented in every family.

### 4.4. Design Cost Differs from Number of Classes Written

Class count is only an initial indicator. In practical evaluation, also consider:

- How many places must be edited and tested when adding a variant.
- How many clients currently use concrete classes directly.
- How much duplication exists in `if/switch` branches selecting products.
- The cost of ensuring products in the same family stay compatible.
- Opportunities to share implementations across families.
- Whether public APIs have external consumers.
- Independent testability when adding families or product types.

Sometimes a concrete factory has little code yet involves heavy configuration, lifecycle, and resources, making testing and deployment cost more significant than line count.

## 5. Decision Flowchart by Direction of Change

~~~mermaid
flowchart TD
    A["Need to change how objects are created?"] --> B{"Multiple related product types?"}
    B -->|No| C["Direct creation / Factory Method / simple factory"]
    B -->|Yes| D{"Multiple families selected by one context?"}
    D -->|No| E["Direct wiring or small factories"]
    D -->|Yes| F{"Must products be compatible within each family?"}
    F -->|No| G["Separate independent choices"]
    F -->|Yes| H{"Primary extension direction?"}
    H -->|Add families, keep types| I["Abstract Factory is favorable"]
    H -->|Add types, rarely change families| J["Weigh the cost of updating every factory"]
    H -->|Both vary| K["Partition factory boundaries / capabilities suitably"]
    I --> L["Verify contracts and lifecycle"]
    J --> L
    K --> L
~~~

The flowchart does not replace designing **Abstract Product contracts**. Two variants of the same type must expose shared operations with equivalent meaning. If a client constantly has to cast from `Button` to `WindowsButton`, counting H and P has not solved the dependency problem.

## 6. Comparing Abstract Factory with Neighboring Options

### 6.1. Direct Instantiation or Dependency Injection

When there is only one implementation and a few call sites:

~~~java
BookingService service = new BookingService(
    new SimpleNotifier()
);
~~~

Direct instantiation at the **composition root** can be completely reasonable. Simply using `new` is not by itself a reason to add Abstract Factory.

If there are multiple implementations of **one** interface, you can pick the dependency during wiring without needing a family-creating factory:

~~~java
Notifier notifier = useSms
        ? new SmsNotifier()
        : new EmailNotifier();
~~~

This is merely selecting one product role; there is no rule combining multiple product types.

### 6.2. Simple Factory

A function or class can accept an enum and return a product:

~~~java
static Button createButton(Theme theme) {
    switch (theme) {
        case LIGHT:
            return new LightButton();
        case DARK:
            return new DarkButton();
        default:
            throw new IllegalArgumentException("Unsupported theme");
    }
}
~~~

This is an example of **Simple Factory** (a common term, not one of the five GoF creational patterns). It is usually concise when `P = 1` or selection logic is small.

If a client needs both `Button` and `Dialog` and separately calls two selection functions, you must ensure both receive **the same theme**. Abstract Factory expresses more clearly the requirement that a **selected factory object** creates the whole family.

### 6.3. Factory Method

Factory Method as described by GoF relies on an **extension point in a Creator class**, typically letting subclasses override a product-creation method:

~~~java
interface Document {
    void open();
}

abstract class Editor {
    protected abstract Document createDocument();

    void openNewDocument() {
        createDocument().open();
    }
}
~~~

Here, subclasses of `Editor` decide which `Document` type is created. If the main variation point is **one product chosen via subclasses**, Factory Method may be appropriate.

Abstract Factory is typically used when a client receives **a factory object via composition**, and that factory has methods creating **multiple product types of a family**. The two patterns can be combined; a `create...()` method name alone is not enough to conclude a design is the Factory Method pattern.

### 6.4. Builder and Prototype

| Pattern | Focus | Directly solves the H × P matrix? |
| --- | --- | --- |
| **Builder** | Step-by-step assembly of **one complex object**, possibly with many options | Not by default; can be created or used by a factory |
| **Prototype** | Creates new instances by **copying from a prototype** | Not by default; a concrete factory can use prototypes to create products |
| **Abstract Factory** | Creates **multiple product types in the same family** | Yes; this is its central design question |

If a `ReportRequest` has 20 parameters, Builder may solve the problem better. If you need a `PdfFormatter` + `PdfExporter` pair or an `HtmlFormatter` + `HtmlExporter` pair, selecting a family can fit Abstract Factory. The two patterns do not exclude each other.

### 6.5. Strategy and Bridge: When Axes of Variation Are Independent

**Strategy** encapsulates and swaps an **approach to behavior**. For example, choosing a pricing algorithm does not necessarily require creating multiple objects belonging to the same family. A concrete strategy can be selected at the composition root without using Abstract Factory.

**Bridge** decouples abstraction and implementation axes that can change independently. If "theme" and "platform" must combine freely, forcing every pair into a separate family can make combinations multiply rapidly. In that case, consider separating the two axes via composition instead of writing `WindowsDarkFactory`, `WindowsLightFactory`, `MacDarkFactory`, and `MacLightFactory` for every pair.

There is no rule that Strategy or Bridge always replaces Abstract Factory. The question to settle is **must the choices travel together as a family, or can they be configured independently?**

### 6.6. Pattern Selection Table by Problem

| Prominent problem | Typically sensible starting choice |
| --- | --- |
| Only one simple class needs creation | Direct constructor |
| Swapping one dependency via an interface | DI / simple factory |
| Subclass decides a product at an extension point | Factory Method |
| Selecting **an entire family of multiple compatible product types** | **Abstract Factory** |
| Assembling one complex object in multiple steps | Builder |
| Copying a pre-configured object as a template | Prototype |
| Encapsulating an interchangeable algorithm | Strategy |
| Two axes vary independently and need free combination | Consider Bridge or multi-dependency composition |

## 7. Complete Java Example: H = 2, P = 2

The following example uses **two families** `Light` and `Dark`, and **two product types** `Button` and `Dialog`. It shows why a client can select **one factory** and receive a complete suite of compatible products.

Save into file **`FamilyCriteriaDemo.java`**:

~~~java
// Abstract Product 1
interface Button {
    String render();
}

// Abstract Product 2
interface Dialog {
    String render();
}

// Abstract Factory: creates P = 2 product types.
interface UIFactory {
    Button createButton();
    Dialog createDialog();
}

// Light Family
class LightButton implements Button {
    @Override
    public String render() {
        return "[Light] Button";
    }
}

class LightDialog implements Dialog {
    @Override
    public String render() {
        return "[Light] Dialog";
    }
}

// Dark Family
class DarkButton implements Button {
    @Override
    public String render() {
        return "[Dark] Button";
    }
}

class DarkDialog implements Dialog {
    @Override
    public String render() {
        return "[Dark] Dialog";
    }
}

// Concrete Factory 1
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

// Concrete Factory 2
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

// Client uses only contracts, unaware of concrete classes.
class ReportScreen {
    private final Button button;
    private final Dialog dialog;

    ReportScreen(UIFactory factory) {
        button = factory.createButton();
        dialog = factory.createDialog();
    }

    void show() {
        System.out.println(button.render());
        System.out.println(dialog.render());
    }
}

public class FamilyCriteriaDemo {
    public static void main(String[] args) {
        // Composition root: verify both families in turn.
        UIFactory[] factories = {
            new LightUIFactory(),
            new DarkUIFactory()
        };

        for (UIFactory factory : factories) {
            new ReportScreen(factory).show();
        }
    }
}
~~~

Compile and run with the JDK:

~~~bash
javac -encoding UTF-8 FamilyCriteriaDemo.java
java FamilyCriteriaDemo
~~~

Expected output:

~~~text
[Light] Button
[Light] Dialog
[Dark] Button
[Dark] Dialog
~~~

The program has **H = 2** concrete factories, **P = 2** product interfaces, and **4 distinct concrete products**. `ReportScreen` receives only `UIFactory`; it never needs to check Light/Dark to instantiate Button or Dialog.

### 7.1. Trying Extension by Family

Suppose we need to add **High Contrast** without adding new product roles. Under the current structure, we can write:

~~~java
class HighContrastButton implements Button {
    @Override
    public String render() {
        return "[High Contrast] Button";
    }
}

class HighContrastDialog implements Dialog {
    @Override
    public String render() {
        return "[High Contrast] Dialog";
    }
}

class HighContrastUIFactory implements UIFactory {
    @Override
    public Button createButton() {
        return new HighContrastButton();
    }

    @Override
    public Dialog createDialog() {
        return new HighContrastDialog();
    }
}
~~~

The extension snippet above can be added to the Java example, followed by registering `HighContrastUIFactory` at the composition root. **No edits to `UIFactory` or `ReportScreen` are required**.

That is the strength of Abstract Factory when **the number of families grows** and **the set of product types stays the same**.

### 7.2. Trying Extension by Product Type

Suppose we want to add `Checkbox`. The contract must change:

~~~java
interface Checkbox {
    boolean isChecked();
}

// In existing UIFactory, we must add:
// Checkbox createCheckbox();
~~~

Then `LightUIFactory`, `DarkUIFactory`, and `HighContrastUIFactory` (if added) must all implement `createCheckbox()`. Each family needs its corresponding product implementation.

Clients that **do not call** `createCheckbox()` usually do not need edits, yet **all concrete factories are impacted** by changing the abstract factory interface. That is the cost to weigh if the number of product types tends to grow continuously.

## 8. Three Practical Selection Scenarios

### 8.1. Cross-Platform UI: H Grows, P Is Stable

A desktop application has the product suite:

- `Button`, `Dialog`, `Checkbox`, `Menu`.
- Families: Windows, macOS, and Linux.
- Every screen must use platform-consistent widgets.

Here `H = 3, P = 4`; the practical need is **adding support for new platforms** while GUI roles stay fairly stable.

**Assessment:** Abstract Factory makes sense. Adding a new OS typically requires only the matching concrete products, one concrete factory, and updating the composition root. Screen code using the interfaces can stay unchanged.

Watch out for components that do not exist on every platform; an overly broad contract leads to unsupported methods. In that case, partition factory boundaries by capability instead of assuming a full matrix.

### 8.2. Plugin Tool with Many New Types: P Grows Rapidly

Suppose a reporting system currently has only **PDF and HTML** (`H = 2`), yet every month adds many new component types: tables, charts, forms, signatures, annotations, embedded video, etc. (`P` grows continuously).

If one `ReportFactory` declares creation methods for every component, every new plugin forces both `PdfReportFactory` and `HtmlReportFactory` to update, even when a component makes no sense in HTML or PDF.

**Assessment:** a single Abstract Factory may not fit. Group by genuinely shared capabilities, keep interfaces small, or design a separate registry/plugin mechanism for optional components. You can still use Abstract Factory within **fixed product groups** where format compatibility is mandatory.

### 8.3. Choosing a Compatible Adapter Suite: Both H and P Are Meaningful

A booking system supports two integration suites:

- **Provider A:** `PaymentClientA` and `RefundClientA`.
- **Provider B:** `PaymentClientB` and `RefundClientB`.

If a transaction lifecycle requires **payment** and **refund** from the same provider, then `H = 2, P = 2` with a clear compatibility constraint.

**Assessment:** Abstract Factory is a good candidate for creating the `PaymentPort` and `RefundPort` pair per provider. Clients do not need to know the SDK of A or B, reducing the risk of charging through A and sending a refund request to B.

However, refund rules must still bind to the **originating transaction**, rather than simply picking "the current provider" when a user requests a refund days later. Store the transaction's provider/transaction ID and supply the adapter matching the historical context. Abstract Factory helps with family selection; it does not by itself manage transaction lifecycles.

## 9. Change-Direction Matrix: Don't Look Only at Today's Numbers

A practical approach is to examine **the codebase's growth trajectory**, not just count today's classes.

| | **P changes rarely** | **P grows frequently** |
| --- | --- | --- |
| **H changes rarely** | Direct wiring or small factories may suffice; use Abstract Factory if synchronization rules are especially critical | Be cautious with a large factory interface; consider splitting roles |
| **H grows frequently** | **Favorable zone for Abstract Factory** when families share the same set of product types | Extending along both axes is costly; consider partitioning families, capabilities, and standardizing contracts |

**Explaining the bottom-right cell:** when both H and P grow frequently, the system can suffer from a growing number of implementation combinations. Abstract Factory can still be useful in **a portion of the problem domain** with clear families, but do not assume one interface containing every product type can scale indefinitely.

### 9.1. Reference Formula for a Complete Matrix

In an idealized model:

- Each family has exactly one implementation per product type.
- No implementations are shared across families.
- No product types are optional.
- Each family has one concrete factory.

We can expect:

\[
N_{\text{concrete products}} = H \times P
\]

Examples:

| H | P | Number of family × type pairs in the model | Interpretation |
| ---: | ---: | ---: | --- |
| 2 | 2 | 4 | Small, easy to illustrate and verify |
| 3 | 4 | 12 | Must control consistency across multiple products |
| 5 | 8 | 40 | Number of combinations to maintain/test becomes notable |
| 10 | 12 | 120 | Should consider sharing, splitting factories, or reducing combinations |

**Do not treat 12, 40, or 120 as thresholds for switching design patterns.** They merely illustrate the impact of two-dimensional growth. Sharing implementations lowers class count; sub-variants per pair increase it.

Over time, evaluate both **cost of change** and **cost of compatibility testing**, not merely how many objects are instantiated at runtime.

## 10. Mistakes When Using the H/P Table

**Mistake 1 — "H > 1 and P > 1 always means you must use Abstract Factory".** No. If products are chosen independently and have no same-family rule, separate the decisions and use corresponding factories/strategies.

**Mistake 2 — "Abstract Factory always produces fewer classes".** Usually the opposite: the pattern adds interfaces and concrete factories in exchange for reducing coupling between clients and implementations. It optimizes **change boundaries**, not raw class count.

**Mistake 3 — "Interfaces automatically guarantee same-family products".** No. `DarkUIFactory.createDialog()` can still return `LightDialog` since both implement `Dialog`. You need compatibility/family tests and sound concrete factory design.

**Mistake 4 — "Adding a product type only requires editing UIFactory".** Not enough. Every concrete factory must implement the new method, and matching concrete products are usually needed for every family.

**Mistake 5 — "Adding a new family never touches existing code".** Not completely. You must update factory selection, configuration, dependency registration, and tests; clients typically remain unchanged **if shared contracts do not change**.

**Mistake 6 — "A factory must instantiate every product of the family at once".** No. A factory can be held by the client and create products only when needed. What matters is that calls belong to **the same family selection**.

**Mistake 7 — "If there is only one family today, never use Abstract Factory".** If there is a concrete requirement to extend by provider/platform and guarantee a shared product suite, establishing the factory contract early can make sense. Conversely, a vague "maybe someday" is not enough to justify complex structure.

**Mistake 8 — "H × P is an exact formula for file count and coding time".** No. It is a simplified teaching model that ignores code reuse, composite factories, configuration, and nonexistent combinations.

## 11. Decision Checklist for a Java Project

Before choosing Abstract Factory, answer these questions:

1. **Product types:** which product roles does the client need? Are there at least two related roles used together?
2. **Families:** which variant suites exist? Is there a requirement to coordinate them under one shared choice?
3. **Contracts:** can variants of each type share a stable product interface?
4. **Extension direction:** over the next 6–12 months, are we more likely to grow H, grow P, or grow both?
5. **Spread:** how many places currently `new` concrete classes or branch by platform/provider?
6. **Compatibility assurance:** could a factory return a cross-family product undetected? Where is that checked?
7. **Wiring point:** which composition root or dependency-creation point decides the family?
8. **Lifecycle:** must products be reused, created per request, or swapped when configuration changes?
9. **Simpler alternatives:** would a simple factory, Factory Method, Builder, or DI solve the requirement adequately?
10. **Maintenance cost:** if a new product type is added, is the team willing to update all concrete factories?

You can summarize with three deciding questions:

> **Is there genuinely a family that must be selected together consistently?**  
> **Can clients work with shared product interfaces?**  
> **Is the primary direction of change more favorable to adding families than continuously adding product types?**

When all three are clear, Abstract Factory usually deserves priority. If only the first is true while the latter two are shaky, reconsider **product boundaries** before implementing.

## 12. Self-Assessment Scenarios

**Question 1.** An application has six logger types with no accompanying dependent products. Since `H = 6, P = 1`, is Abstract Factory mandatory?

**Answer:** No. This is primarily multiple implementations of **one** product type. Dependency injection, Simple Factory, or Factory Method can be simpler and sufficient.

**Question 2.** A GUI system has three families and four product types. Under the rectangular model, if a fourth family is added, how many new product cells are added?

**Answer:** **4 new cells**, one for each existing product type, plus the new family's concrete factory if each family has one factory. The actual number may be lower if products are reused across families.

**Question 3.** In that same system, if a fifth product type is added across all families, what must be modified?

**Answer:** Add a product interface for the new type, add a creation method to the abstract factory, add implementations for each family, and update the corresponding concrete factories. With three existing families, three factories must supply the new method.

**Question 4.** A system has `H = 5, P = 5`, yet each role varies independently. Should all of them be forced into one shared Abstract Factory?

**Answer:** Do not rely solely on counts. Without a same-family synchronization rule, bundling into one factory creates artificial coupling. Separating independent choices is usually more appropriate.

**Question 5.** Why might you still use Abstract Factory when `H = 2, P = 2`?

**Answer:** When many clients must use two compatible products according to a variant, centralizing family selection and hiding concrete classes can provide value even at small scale.

**Question 6.** If there are many product types while families are few and nearly static, and new types are added frequently, what should you watch out for?

**Answer:** Adding a method to the abstract factory forces every concrete factory to update. Consider smaller factories grouped by stable roles or an alternative architecture supporting plugins/capabilities instead of one huge contract.

**Question 7.** A concrete factory instantiates the right classes for the theme, yet the products are incompatible in protocol version. Does Abstract Factory fix this automatically?

**Answer:** No. Shared interfaces guarantee only part of the type contract. Real compatibility requires versioning rules, accurate implementations, and proper tests.

## 13. Summary

**The Abstract Factory selection criteria table must consider the number of families (H), the number of product types (P), and the future direction of change together.** This pattern is especially beneficial when **multiple product types must be compatible within a family**, clients can rely on stable interfaces, and the system more commonly **adds new families** than continuously alters the set of product types.

In the basic model, adding a family typically incurs work proportional to **P**, whereas adding a product type impacts **H concrete factories**. That is why Abstract Factory favors extending along **product families**, while carrying a trade-off when extending along **product types**. Use the comparison table as a tool to anticipate change scope, not as a mechanical rule based on numerical thresholds.
