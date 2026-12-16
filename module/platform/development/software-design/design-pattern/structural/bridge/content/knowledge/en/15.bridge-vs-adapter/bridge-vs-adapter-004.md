# Explaining Why Similar Composition Structures Are Not Enough to Identify the Same Pattern

Many design patterns use **composition** and **delegation**: one object holds a reference to another interface or object, then forwards calls to it. Therefore, merely seeing an interface-typed field in a class diagram is not enough to conclude that it is Bridge, Adapter, or Strategy. All three patterns can look nearly identical in Java code while solving different problems.

To identify a pattern accurately, ask what the structure was created to achieve, who the client is, which contract is kept stable, and which axes of change must be separated. **Bridge** separates abstraction from implementation so two dimensions of variation evolve independently. **Adapter** converts an existing interface into the interface a client expects. **Strategy** encapsulates interchangeable algorithms or policies within the same context. Composition is a common implementation mechanism for all three; design intent determines the pattern name.

## 1. Why Can the Class Diagrams Look Alike?

Consider three simple structures:

```mermaid
flowchart TB
    subgraph B[Bridge]
        BC[Client] --> BA[Abstraction]
        BA --> BI[Implementor]
        BI -. implemented by .-> BCI[ConcreteImplementor]
    end
    subgraph A[Object Adapter]
        AC[Client] --> AT[Target interface]
        AT -. implemented by .-> AA[Adapter]
        AA --> AD[Adaptee]
    end
    subgraph S[Strategy]
        SC[Client] --> SX[Context]
        SX --> SI[Strategy]
        SI -. implemented by .-> SCI[ConcreteStrategy]
    end
```

In all three structures, one class can hold a reference to an interface and delegate calls. Yet the role of that reference differs:

- In Bridge, `Abstraction` holds `Implementor` because the design needs two independent variation hierarchies.
- In Object Adapter, `Adapter` holds `Adaptee` to convert between two originally incompatible interfaces.
- In Strategy, `Context` holds `Strategy` to use an interchangeable algorithm or policy.

Consequently, questions such as "Does the class have an interface field?" or "Does the method call a delegate?" only tell you about the implementation mechanics. They do not tell you which design problem is being solved.

## 2. Bridge: Proactively Separating Two Dimensions of Variation

Bridge fits when there are two dimensions of change with independent reasons to evolve. For example, a graphics application has multiple shape types and multiple ways to render:

- Abstraction side: `Circle`, `Rectangle`, and new shape types.
- Implementation side: `VectorRenderer`, `RasterRenderer`, and new renderers.

`Shape` holds the `Renderer` interface. Shape classes extend `Shape`, while renderers implement `Renderer`. The client can pair any compatible combination via the constructor.

```java
interface Renderer {
    void drawCircle(double x, double y, double radius);
}

abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
    }

    protected Renderer renderer() {
        return renderer;
    }

    public abstract void draw();
}

final class Circle extends Shape {
    private final double x;
    private final double y;
    private final double radius;

    Circle(Renderer renderer, double x, double y, double radius) {
        super(renderer);
        this.x = x;
        this.y = y;
        this.radius = radius;
    }

    @Override
    public void draw() {
        renderer().drawCircle(x, y, radius);
    }
}

final class VectorRenderer implements Renderer {
    @Override
    public void drawCircle(double x, double y, double radius) {
        System.out.println("Draw vector path: " + x + ", " + y + ", " + radius);
    }
}

final class RasterRenderer implements Renderer {
    @Override
    public void drawCircle(double x, double y, double radius) {
        System.out.println("Rasterize pixels: " + x + ", " + y + ", " + radius);
    }
}
```

The client assembles the dimensions:

```java
Shape vectorCircle = new Circle(new VectorRenderer(), 10, 10, 5);
Shape rasterCircle = new Circle(new RasterRenderer(), 10, 10, 5);

vectorCircle.draw();
rasterCircle.draw();
```

The key point is that `Circle` is not created separately for each renderer. If `SvgRenderer` is added, it can be paired with `Circle` without creating `SvgCircle`. If `Rectangle` is added, it can use the existing renderers. Bridge organizes the two dimensions of change and allows them to expand independently through the `Renderer` contract.

Bridge does not guarantee that every pair is valid. If a renderer lacks a capability required by a shape, capabilities or compatibility rules must be modeled separately. That does not change the primary intent of Bridge.

## 3. Adapter: Making Incompatible Interfaces Work Together

Adapter typically appears when the client already has a target interface it expects, while an existing library or system provides a different API. We create an Adapter that implements the target interface, holds an Adaptee instance, and translates calls or data.

For example, the application wants to draw images through an `ImageRenderer` interface, while a legacy library only provides `LegacyBitmapLibrary.drawBitmap()` with a different method name and parameters:

```java
interface ImageRenderer {
    void render(String filePath, int width, int height);
}

final class LegacyBitmapLibrary {
    void drawBitmap(String path, int targetWidthPx, int targetHeightPx) {
        System.out.printf("Legacy bitmap: %s (%d x %d)%n",
                path, targetWidthPx, targetHeightPx);
    }
}

final class BitmapRendererAdapter implements ImageRenderer {
    private final LegacyBitmapLibrary adaptee;

    BitmapRendererAdapter(LegacyBitmapLibrary adaptee) {
        this.adaptee = java.util.Objects.requireNonNull(adaptee);
    }

    @Override
    public void render(String filePath, int width, int height) {
        adaptee.drawBitmap(filePath, width, height);
    }
}
```

The client only knows `ImageRenderer`:

```java
ImageRenderer renderer =
        new BitmapRendererAdapter(new LegacyBitmapLibrary());
renderer.render("logo.png", 320, 180);
```

`BitmapRendererAdapter` uses composition and delegation just like the Bridge example. However, its purpose is to convert the legacy library's interface into the contract the client already expects. We are not creating two variation hierarchies that need to evolve independently; we are creating a boundary class to integrate an incompatible API.

An Adapter may need to convert method names, parameter orders, units of measurement, data types, error models, or resource lifecycles. For instance, a legacy API accepts monetary amounts in cents while the new interface uses major currency units; the Adapter is responsible for converting and checking for overflow if needed.

## 4. Comparing Intent, Roles, and Reasons to Change

| Criterion | Bridge | Adapter | Strategy |
|---|---|---|---|
| Problem to solve | Two dimensions of variation are tightly coupled | Two incompatible interfaces need to be connected | A context needs to swap algorithms or policies |
| Object holding the dependency | Abstraction holds Implementor | Adapter holds Adaptee | Context holds Strategy |
| Role of the held interface | Implementation contract designed for the abstraction | Existing API wrapped to satisfy Target | Shared algorithm contract for multiple strategies |
| Primary dimensions of change | Two dimensions: abstraction and implementation | Focus is interface conversion | One family of algorithms or policies |
| Reason for creating classes | Allow two hierarchies to evolve independently | Integrate an existing component without modifying client or Adaptee | Encapsulate interchangeable processing methods |
| Identifying question | Do both abstraction and execution mechanism need independent extension? | Is there an existing API that must be converted to Target? | Are there multiple algorithms solving the same task for Context to choose from? |

Roles should not be identified solely by class name. A class named `RendererAdapter` may be an Adapter if it translates a legacy graphics library API to `Renderer`; a class named `Renderer` in Bridge may be an Implementor if the abstraction was designed to use multiple rendering approaches. Look at the contracts and reasons to change.

## 5. Strategy Also Uses Composition but Has Different Intent

Strategy encapsulates a family of interchangeable algorithms. Context holds a Strategy and invokes it when performing a task. For example, a billing service can select how to calculate tax according to a policy:

```java
interface TaxStrategy {
    long calculateTax(long taxableAmount);
}

final class StandardTaxStrategy implements TaxStrategy {
    @Override
    public long calculateTax(long taxableAmount) {
        return taxableAmount / 10;
    }
}

final class ReducedTaxStrategy implements TaxStrategy {
    @Override
    public long calculateTax(long taxableAmount) {
        return taxableAmount / 20;
    }
}

final class InvoiceCalculator {
    private final TaxStrategy taxStrategy;

    InvoiceCalculator(TaxStrategy taxStrategy) {
        this.taxStrategy = java.util.Objects.requireNonNull(taxStrategy);
    }

    long total(long netAmount) {
        return netAmount + taxStrategy.calculateTax(netAmount);
    }
}
```

`InvoiceCalculator` delegates one calculation step to `TaxStrategy`. The primary intent is replacing the tax calculation algorithm. This example has only one algorithm dimension; there is no need for a second abstraction hierarchy corresponding to underlying execution mechanisms.

Strategy can be used inside Bridge. For example, `PdfExporter` is a RefinedAbstraction in Bridge and may use a `CompressionStrategy` to select a compression algorithm. An object in a system can participate in multiple patterns across different relationships; that does not make the patterns the same.

## 6. A Single Composition Structure Can Carry Multiple Intents

Consider three questions for a class with an interface field:

1. **Why was this interface created?** If it is a stable foundational contract for multiple abstraction types to use, it may be a Bridge Implementor. If it is a legacy interface requiring conversion, it may be Target or Adaptee in Adapter. If it defines interchangeable algorithms, it may be Strategy.
2. **Who owns that contract?** In Bridge, the Implementor contract is designed alongside the abstraction to keep both dimensions independent. In Adapter, Target is usually expected by the client or application, while Adaptee existed prior to Adapter. In Strategy, Context uses an algorithm contract to delegate part of its work.
3. **What will change next?** If adding abstraction types and adding implementations are both expected needs, Bridge has a reason to exist. If only integrating a legacy library is required, Adapter is enough. If changing how something is computed or selected is needed, Strategy is usually clearer.

For example, the same `LegacyBitmapLibrary` can be wrapped by `BitmapRendererAdapter`. Then the Adapter can be used as a ConcreteImplementor in Bridge if the system has multiple shape types needing multiple renderers and wants to separate those two dimensions. In that case, Adapter resolves the incompatibility at the boundary; Bridge organizes variation at the architectural level. Patterns can be combined and are not necessarily mutually exclusive.

## 7. Signs of Labeling Patterns by Syntax

| Hasty Claim | Why It Is Insufficient | What Else to Check |
|---|---|---|
| "The class has an interface field, so it is Bridge" | Adapter and Strategy also commonly hold interfaces | Intent, two dimensions of variation, and the interface's role |
| "There is delegation, so it is Adapter" | Bridge and Strategy also delegate | Is an incompatible API being converted? |
| "Objects can be swapped at runtime, so it is Strategy" | Bridge can also select implementations at construction or runtime | Is there one family of algorithms or two independent hierarchies? |
| "There are two interfaces, so it is Bridge" | Adapter also commonly involves Target and Adaptee | Is one interface a contract designed for the abstraction or an API needing conversion? |
| "It uses constructor injection, so it is Bridge" | Constructor injection is a DI technique, not a pattern definition | Are two dimensions of variation actually separated? |

A design can use composition without belonging to any specific GoF pattern. There is no need to force every class with a dependency into a pattern. Name a pattern only when the intent and structure solve the exact problem that pattern describes.

## 8. Identification Workflow During Code Review

When reviewing a design that uses composition and delegation, follow these steps in order:

1. **Identify which interface the client sees.** Note the API the client calls and where that API is defined.
2. **Find the held dependency.** Identify which class holds the reference, who owns the reference's interface, and how calls are forwarded.
3. **Ask about compatibility.** If the dependency is a legacy library or API that does not match Target, check for Adapter intent and actual translation logic.
4. **Count dimensions of variation with independent reasons to change.** If both abstraction and execution mechanism must expand separately, check Bridge roles and the corresponding hierarchies.
5. **Look for a family of algorithms.** If the dependency only swaps one algorithm or policy inside the same Context, check Strategy.
6. **Check where object selection happens.** A composition root, factory, or configuration can choose the dependency, but instantiation location alone does not determine the pattern.
7. **Name by intent.** Describe the problem the structure solves first, then record the pattern name in documentation or reviews.

## 9. Checklist for Distinguishing Bridge and Adapter

- [ ] Clearly identified the client and the interface the client needs to use.
- [ ] Identified whether the held dependency is an Implementor, Adaptee, or Strategy.
- [ ] If called Adapter, verified there is a real incompatibility requiring conversion.
- [ ] If called Bridge, verified there are two dimensions of variation with reasons to evolve independently.
- [ ] If called Strategy, verified there is a family of interchangeable algorithms or policies in Context.
- [ ] Did not use composition, delegation, or constructor injection alone as classification proof.
- [ ] Considered the possibility that an Adapter is used as a ConcreteImplementor inside a larger Bridge.
- [ ] Class names and diagrams reflect actual roles rather than substituting for intent analysis.

Composition is a mechanism for connecting objects; Bridge, Adapter, and Strategy are ways of organizing designs around different intents. Bridge creates a boundary so abstraction and implementation can evolve independently. Adapter converts one interface into the interface a client expects. Strategy lets Context change algorithms or policies. Classifying by problem, contract, and direction of change helps avoid mislabeling patterns just because a few classes share a similar form.
