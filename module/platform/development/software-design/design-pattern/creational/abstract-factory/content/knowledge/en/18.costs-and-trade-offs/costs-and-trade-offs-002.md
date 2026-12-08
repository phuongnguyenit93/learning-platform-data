# Estimating How Interfaces, Classes, and Factories Grow with the Product Matrix

## Objectives

In **Abstract Factory** (a creational design pattern), each *concrete factory* typically provides a **compatible product family**; the factory's methods return *abstract products* instead of depending on concrete classes. This organization allows swapping an entire product family by changing the factory, yet it also introduces costs in terms of the number of data types, implementation classes, and maintenance effort.

This lesson belongs to the **Costs and Trade-offs** chapter and focuses on **estimating the structural size of Abstract Factory from the product matrix**. After this lesson, you will be able to:

- Distinguish between **product type** and **product family**.
- Build a product types × product families matrix to count product interfaces, concrete products, and concrete factories.
- Calculate the incremental growth when adding a new product type or a new family, thereby forecasting change costs.
- Understand the limits of the formula and recognize when implementation reuse can reduce the number of classes.

## 1. The product matrix: two dimensions to count separately

Suppose a UI library supports **three families**: Light, Dark, and High Contrast. Each family must have **four product types**: Button, Checkbox, TextField, and Dialog.

| Product type ↓ / Family → | Light | Dark | High Contrast |
|---|---|---|---|
| Button | `LightButton` | `DarkButton` | `HighContrastButton` |
| Checkbox | `LightCheckbox` | `DarkCheckbox` | `HighContrastCheckbox` |
| TextField | `LightTextField` | `DarkTextField` | `HighContrastTextField` |
| Dialog | `LightDialog` | `DarkDialog` | `HighContrastDialog` |

In the matrix:

- A **column** represents a **product family**. For example, `DarkUiFactory` creates the four Dark products.
- A **row** represents a **product type** that the client uses through an interface. For example, `Button` has three implementations corresponding to the three families.
- A **cell** typically represents a **concrete product**; for example, the cell (Dialog, Dark) is `DarkDialog`.

Let:

- \(F\) = number of **product families**, equivalent to the number of concrete factories in the standard implementation.
- \(P\) = number of **product types** supported by the abstract factory.
- \(N\) = number of **cells with separate implementations** in the matrix.

For a **complete** matrix, every family supports every product type, so:

\[
N = F \times P
\]

The example above has \(F=3\), \(P=4\), and \(N=3\times4=12\) concrete products.

### Assumptions behind the count

The standard formula below assumes:

1. There is **one abstract factory interface** for the entire product family set.
2. Each product type has **one separate product interface**.
3. Each family is implemented by **one concrete factory class**.
4. Each matrix cell has **one separate concrete product class**.
5. Only types directly participating in the pattern are counted; clients, dependency injection configuration, helpers, adapters, base classes, enums, tests, static resources, and generated code are **not** counted yet.

This is a **standard structural estimation model**, not a mandatory Java rule or an absolute upper bound: one concrete factory may reuse a product class across multiple families, or a single product may require multiple internal classes.

## 2. Formulas for counting interfaces, classes, and factories

With a complete matrix and the assumptions above:

| Item | Formula | Why? |
|---|---:|---|
| Abstract factory interface | \(1\) | One shared contract, e.g. `UiFactory` |
| Product interfaces | \(P\) | One contract per product type |
| **Total interfaces** | **\(I=P+1\)** | \(P\) product interfaces + one factory interface |
| Concrete factories | \(F\) | One factory implementing each family |
| Concrete products | \(F\times P\) | One implementation class per matrix cell |
| **Total concrete classes** | **\(C=F+FP=F(P+1)\)** | Factory classes + product classes |
| **Total pattern-participating types** | **\(T=I+C=(F+1)(P+1)\)** | Sum of interfaces and concrete classes |

Note: "**number of factories**" can easily cause confusion. This table has **1 abstract factory interface** and **\(F\) concrete factory classes**. If you count every factory *type*, it is \(F+1\); **do not add 1 a second time** when computing the total \(T\).

### Concrete calculation for 3 families × 4 types

\[
\begin{aligned}
I &= P+1 = 4+1 = 5\\
C_{\text{factory}} &= F = 3\\
C_{\text{product}} &= F\times P = 3\times 4 = 12\\
T &= 5+3+12 = 20
\end{aligned}
\]

Thus, the standard implementation requires **5 interfaces**, **3 concrete factories**, and **12 concrete product classes**, totaling **20 types** directly involved in the pattern.

The four product interfaces are `Button`, `Checkbox`, `TextField`, and `Dialog`. The fifth interface is `UiFactory`. The three concrete factories are `LightUiFactory`, `DarkUiFactory`, and `HighContrastUiFactory`.

### Scale comparison table

| Families \(F\) | Types \(P\) | Product interfaces | Abstract factory interface | Concrete factories | Concrete products | Total types \(T\) |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 2 | 2 | 1 | 2 | 4 | **9** |
| 3 | 4 | 4 | 1 | 3 | 12 | **20** |
| 4 | 6 | 6 | 1 | 4 | 24 | **35** |
| 5 | 8 | 8 | 1 | 5 | 40 | **54** |
| 10 | 10 | 10 | 1 | 10 | 100 | **121** |

At large scale, the fastest-growing component is the number of concrete products \(FP\). Therefore, structural growth is often described as **\(O(FP)\)** when both dimensions change simultaneously. This is a **two-dimensional product**, not exponential growth like \(2^F\) or \(2^P\).

If \(P\) is held constant and only the number of families increases, the number of types grows **linearly with \(F\)**. Similarly, when \(F\) is held constant, the number of types grows linearly with \(P\).

## 3. Illustration with a small Abstract Factory in Java

Consider a **2 families × 2 types** matrix:

| Product type | Light | Dark |
|---|---|---|
| Button | `LightButton` | `DarkButton` |
| Checkbox | `LightCheckbox` | `DarkCheckbox` |

According to the formula, we need **3 interfaces** (`Button`, `Checkbox`, `UiFactory`), **2 concrete factories**, and **4 concrete products**, for a total of **9 pattern types**.

The following Java 17+ snippet illustrates this exact structure (including a `Demo` class as client code, which is **not** counted among the 9 types):

```java
// Abstract products: 2 interfaces
interface Button {
    String render();
}

interface Checkbox {
    String render();
}

// Abstract factory: 1 interface
interface UiFactory {
    Button createButton(String label);
    Checkbox createCheckbox(boolean checked);
}

// 4 concrete products = 2 families × 2 types
record LightButton(String label) implements Button {
    @Override
    public String render() {
        return "Light button: " + label;
    }
}

record DarkButton(String label) implements Button {
    @Override
    public String render() {
        return "Dark button: " + label;
    }
}

record LightCheckbox(boolean checked) implements Checkbox {
    @Override
    public String render() {
        return "Light checkbox: " + checked;
    }
}

record DarkCheckbox(boolean checked) implements Checkbox {
    @Override
    public String render() {
        return "Dark checkbox: " + checked;
    }
}

// 2 concrete factories = 2 families
final class LightUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new LightButton(label);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new LightCheckbox(checked);
    }
}

final class DarkUiFactory implements UiFactory {
    @Override
    public Button createButton(String label) {
        return new DarkButton(label);
    }

    @Override
    public Checkbox createCheckbox(boolean checked) {
        return new DarkCheckbox(checked);
    }
}

// Client, not counted in the pattern type count.
public class Demo {
    static void draw(UiFactory factory) {
        System.out.println(factory.createButton("Save").render());
        System.out.println(factory.createCheckbox(true).render());
    }

    public static void main(String[] args) {
        draw(new LightUiFactory());
        draw(new DarkUiFactory());
    }
}
```

Output:

```text
Light button: Save
Light checkbox: true
Dark button: Save
Dark checkbox: true
```

The methods of `UiFactory` return product interfaces (`Button`, `Checkbox`), so the client shares the same `draw` method across both families. Each concrete factory is responsible for creating **both product types of the right family**.

**Trade-off:** to keep the client independent of Light/Dark, we define more types than writing `new LightButton(...)` directly. This cost is worthwhile when the system genuinely needs to swap **an entire product family** and maintain compatibility among its members.

## 4. Adding a product family vs. adding a product type

The two extension axes incur **different costs**. Using the formula:

\[
T(F,P)=(F+1)(P+1)
\]

### Case A — Adding a new family

Keep \(P\) constant, increase from \(F\) to \(F+1\):

\[
\begin{aligned}
\Delta T_{\text{add family}}
&=T(F+1,P)-T(F,P)\\
&=(F+2)(P+1)-(F+1)(P+1)\\
&=\boxed{P+1}
\end{aligned}
\]

Direct work in the standard model:

- **Add 1 concrete factory** to create the new family.
- **Add \(P\) concrete product classes**: one implementation for each existing product type.
- **No need to modify the abstract factory interface** or the product interfaces if all contracts still fit.

For example, starting from **3 families × 4 types**, adding the Solarized family requires **1 SolarizedUiFactory + 4 concrete products**, increasing from 20 to **25 types**. Clients depending on `UiFactory` typically do not need to change their usage logic; the composition root needs to know how to select the new family.

### Case B — Adding a new product type

Keep \(F\) constant, increase from \(P\) to \(P+1\):

\[
\begin{aligned}
\Delta T_{\text{add type}}
&=T(F,P+1)-T(F,P)\\
&=(F+1)(P+2)-(F+1)(P+1)\\
&=\boxed{F+1}
\end{aligned}
\]

Direct work:

- **Add 1 product interface** for the new type.
- **Add \(F\) concrete product classes**, one class for each family.
- **Add a product creation method to the abstract factory interface**, and then update **all \(F\) concrete factories** to implement that method.

For example, starting from **3 families × 4 types**, adding `Slider` requires the `Slider` interface, `LightSlider`, `DarkSlider`, `HighContrastSlider`, along with `createSlider()` on `UiFactory` and all three concrete factories. The number of **types** increases from 20 to **24**, yet the number of **files/classes that must be modified** can be larger than \(F+1=4\), because all existing factories must be updated.

> **Distinguish added types from places that need editing:** \(\Delta T\) only counts **new** types. It does not measure all method edits, tests, dependency injection configurations, API documentation, code examples, or compatibility releases.

### Adding multiple families and multiple types simultaneously

If you add \(a\) families and \(b\) product types:

\[
\begin{aligned}
\Delta T
&=T(F+a,P+b)-T(F,P)\\
&=\boxed{a(P+1)+b(F+1)+ab}
\end{aligned}
\]

The \(ab\) term represents the **new intersecting cells** between the new families and the new product types; do not overlook it during planning.

For example, with \(F=3\), \(P=4\), adding 2 families and 1 type:

\[
\Delta T=2(4+1)+1(3+1)+2(1)=16
\]

The new total is \(20+16=36\), matching \(T(5,5)=6\times6=36\).

## 5. Actual design cost is greater than the class count

Class count is a **signal** of complexity, not a direct measure of development hours. Two classes can differ dramatically in difficulty, source code size, and integration effort.

| Cost category | Relation to the matrix | Additional things to estimate |
|---|---|---|
| Structural setup | Typically \(P+1\) interfaces, \(F\) factories, \(FP\) concrete products | Contract design, naming, package organization |
| Product implementation | At most one separate implementation per cell in the standard model | Behavioral complexity, state handling, SDK dependencies |
| Extending with a family | Typically increases by \(P+1\) types | Implementing all products, verifying family consistency |
| Extending with a type | Typically increases by \(F+1\) new types | Modifying the factory interface and **every concrete factory**, API compatibility |
| Contract testing | Must verify product types in each family | Minimum baseline cases grow with \(FP\); interaction tests may be higher |
| Long-term maintenance | More cells mean more places where bugs can arise | Multi-variant bug fixes, reviews, documentation, usage conventions |

To estimate work realistically, effort can be broken down as:

\[
E_{\text{estimate}}
\approx E_{\text{interface design}}
+ E_{\text{cell implementation}}
+ E_{\text{factory implementation}}
+ E_{\text{testing}}
+ E_{\text{integration}}
\]

This is a **work-breakdown framework**, not a fixed time formula. In real projects, the effort to implement each cell can vary widely; a differently colored button might need only a bit of configuration, whereas a dialog depending on a different UI library could require substantial integration work.

### How does testing grow?

For a complete matrix, at a minimum there should be tests verifying that **each concrete factory provides the right product interfaces and the right product family** for each type. The minimum number of per-cell verifications is \(F\times P\). If you also need to test interactions among products within a family (for example, Dialog containing Button and Checkbox), the number of scenarios can grow faster and depends on the actual relationships among them.

Testing the client with a *fake* `UiFactory` can reduce duplication for client logic; it **does not replace** compatibility testing for each family inside the concrete factories.

## 6. Incomplete matrices or implementation reuse

The \(FP\) formula assumes **each cell is implemented by a dedicated class**. At least three situations produce a different result.

### A. Two families share the same implementation

If `LightCheckbox` and `HighContrastCheckbox` truly have identical behavior and carry no separate state/theme, both concrete factories can return **the same class** `BasicCheckbox` implementing `Checkbox`.

In that case, even though the logical matrix still has \(FP\) **functional cells**, the number of **distinct concrete product classes** can be **less than \(FP\)**. If \(U\) is the number of distinct product implementation classes, a more accurate count is:

\[
T_{\text{actual}}=(P+1)+F+U
\]

assuming there is still one abstract factory interface and \(F\) concrete factory classes.

**Caution:** sharing an implementation is only valid when it genuinely satisfies each family's contract. Do not reuse a class with a hardcoded Light label for the Dark family merely to reduce the class count.

### B. Matrix with missing products

For example, a Console family has no `Dialog`. Then the matrix no longer has \(F\times P\) supported cells. If \(K\) is the number of implemented cells and each cell corresponds to one class, the number of product classes is \(K\), so:

\[
T=(P+1)+F+K
\]

However, **the contract problem** must be addressed: if `UiFactory` still forces every concrete factory to provide `createDialog()`, developers should not silently return `null` or throw `UnsupportedOperationException` to hide a nonexistent cell that clients expect to be supported.

Design options to consider:

- Split the factory interface into meaningful **capability groups** so clients only request products that the family commits to providing.
- Separate the Console family into a different abstraction if its products do not belong to the same contract set.
- Only use an optional-style return when **optionality is explicitly designed** and every client knows how to handle it.

A matrix with missing cells can be a sign that the grouped families are not truly homogeneous.

### C. Sharing product construction logic

Instead of creating a standalone class hundreds of lines long for every cell, you can reuse **design tokens, configuration components, delegates, strategies, or composition**. For example, `ThemedButton` takes an immutable `ThemeTokens`, while concrete factories pass in Light/Dark configurations.

This reduces source code duplication and even lowers the number of concrete product classes, yet introduces a new trade-off: increased reliance on configuration and the risk of mixing tokens across families. Decisions should be based on **how much actual behavior varies**, not solely on minimizing class count.

## 7. Reading the matrix to make architectural decisions

Several signs indicate that Abstract Factory delivers substantial value:

- There are **multiple product families** and clients need to swap **the entire suite** without modifying usage logic.
- Products within a family have clear **compatibility constraints** (same-theme UI, same-vendor connectors, same-platform drivers).
- Product types are relatively **stable**, while **new families** are frequently added: adding a family usually does not force changes to the factory interface.

Conversely, consider a simpler solution if:

- There is only one family, few product types, and no need to swap families.
- Products differ almost exclusively in configuration data rather than behavior; a parameterized implementation may be easier to maintain.
- The system continuously adds **new product types** while having many concrete factories: every addition touches every factory.
- Too many cells are invalid or unsupported: fundamentally different product groups may have been forced into a single contract.

**There is no fixed threshold** such as "above 20 classes, do not use Abstract Factory." You must weigh structural creation cost against the benefits of replacing product families, dependency isolation, and testing cost.

### Visualizing change directions

```mermaid
flowchart TD
    A["Start: F families, P product types"] --> B{"Which dimension changes?"}
    B -->|"Add a family"| C["Add 1 concrete factory + P concrete products"]
    B -->|"Add a type"| D["Add 1 product interface + F concrete products"]
    D --> E["Modify abstract factory and F concrete factories"]
    C --> G["Test that new family creates all product types"]
    E --> H["Test new contract across all families"]
```

In terms of total **new types**, adding a family costs \(P+1\) and adding a type costs \(F+1\). However, in terms of **API impact**, adding a type is usually harder because it modifies the shared contract implemented by every concrete factory; adding a family is primarily adding new implementations if the interface is stable.

## 8. Estimation example for a real project

Suppose a reporting application supports three export providers: PDF, HTML, and Excel. Each provider/family must supply three compatible component types: `ReportWriter`, `ChartRenderer`, and `TableRenderer`.

Using a complete matrix:

- \(F=3\) families.
- \(P=3\) types.
- \(I=4\) interfaces: one `ExportFactory` and three product interfaces.
- \(C_{\text{factory}}=3\) concrete factories.
- \(C_{\text{product}}=9\) concrete products.
- Total \(T=4+3+9=\mathbf{16}\) types.

If a `FooterRenderer` type is added: the new total is \(T(3,4)=4\times5=20\), adding **4 new types**, while requiring edits to `ExportFactory` and all three concrete factories.

If a Markdown family is added instead: the new total is \(T(4,3)=5\times4=20\), also adding **4 types**, yet typically without modifying the contract of existing factories.

**Point to verify before applying:** in this example, are "PDF/HTML/Excel" truly **compatible product families**? If each format only needs **a single writer** and there are not multiple coordinating product types, a simple factory or a format-based strategy may fit better. Abstract Factory is only worthwhile when organizing **a family of multiple related products** creates real design value.

## 9. Self-calculation exercises and checklist

### Exercise 1 — Counting types

A system has **4 product families** and **6 product types**. Assume the matrix is complete and each cell has a separate class. How many interfaces, concrete factories, concrete products, and total types are there?

<details>
<summary>Answer and calculation</summary>

- \(I=P+1=6+1=7\) interfaces.
- \(C_{\text{factory}}=F=4\).
- \(C_{\text{product}}=F P=4\times6=24\).
- \(T=7+4+24=\mathbf{35}\) types.

</details>

### Exercise 2 — Forecasting changes

From the 4 families × 6 types system above, **2 families** and **1 type** need to be added. How many new types will there be?

<details>
<summary>Answer and calculation</summary>

Applying \(a=2\), \(b=1\):

\[
\Delta T=2(6+1)+1(4+1)+2\times1=14+5+2=\mathbf{21}
\]

New total: \(35+21=\mathbf{56}\) types, matching \(T(6,7)=7\times8=56\).

</details>

### Estimation checklist

1. **Identify \(F\):** how many product families actually need to be swapped synchronously?
2. **Identify \(P\):** how many product types does the client require via product interfaces?
3. **Draw the matrix:** which cells need separate implementations, which are shared, and which are invalid?
4. **Pick the counting model:** use \(FP\) for a complete matrix with dedicated classes per cell; use distinct product classes \(U\) when reusing implementations.
5. **Separate additions from modifications:** when adding a type, include the effort of updating the factory interface and all existing concrete factories.
6. **Estimate testing/integration effort:** especially verifying compatibility among products in the same family.
7. **Evaluate benefits:** does this structure let clients swap an entire product family clearly and stably?

**Takeaway:** with \(F\) families, \(P\) product types, one abstract factory interface, and one concrete class per cell, the standard model has **\(P+1\) interfaces**, **\(F\) concrete factories**, and **\(FP\) concrete products**, totaling **\((F+1)(P+1)\) types**. The increments of **\(P+1\)** when adding a family and **\(F+1\)** when adding a type serve as a basis for forecasting cost, while the final design decision must also consider interface stability, implementation duplication, and the consistency requirements of the product families.
