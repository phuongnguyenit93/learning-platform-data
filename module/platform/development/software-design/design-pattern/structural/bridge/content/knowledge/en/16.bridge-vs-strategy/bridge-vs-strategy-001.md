# Comparing the Two Dimensions of Abstraction and Implementation with Strategy's Family of Interchangeable Algorithms

Both **Bridge** and **Strategy** can use interfaces and composition to delegate work. Because their source code shapes look quite similar, the two patterns are often confused. The distinction lies in the design problem they solve: Bridge separates **two independent dimensions of variation** into two hierarchies; Strategy encapsulates **a family of interchangeable algorithms** so a context can choose how to perform an operation.

Bridge allows the abstraction and the implementation to evolve independently. Strategy allows changing the algorithm or policy that performs a behavior without modifying the context's logic. Understanding what varies in the system helps you choose the right pattern and avoid adding unnecessary structure.

## 1. The two patterns solve two different problems

Consider two scenarios.

**Scenario A: multiple shapes and multiple ways of drawing.** An application has circles, rectangles, and triangles. Each shape can be drawn using a vector renderer, a raster renderer, or a platform-specific renderer. Shape type and rendering technology are two dimensions that change independently. If inheritance were used to create a class for every pair, the number of combination classes would grow rapidly. Bridge separates `Shape` from `Renderer`.

**Scenario B: multiple discount policies.** A checkout workflow needs to apply a regular discount, a member discount, or a seasonal discount. The checkout workflow remains the same; only the price calculation algorithm changes. Strategy encapsulates each policy in a separate object and allows `Checkout` to use the selected policy.

| Aspect | Bridge | Strategy |
|---|---|---|
| Primary intent | Separate two dimensions of variation so they can evolve independently. | Encapsulate a family of interchangeable algorithms. |
| Core structure | Abstraction + Implementor, typically with two hierarchies. | Context + Strategy interface + Concrete Strategies. |
| What changes? | Both the type of abstraction and the underlying implementation. | How a behavior or policy is executed within the context. |
| Primary relationship | Abstraction holds an Implementor and delegates primitive operations. | Context holds a Strategy and delegates the algorithm. |
| When adding a variant | Can add an abstraction or an implementation without creating classes for every pair. | Add a new algorithm without modifying the context if the contract is sufficient. |
| Guiding question | “Which two dimensions need to change independently?” | “What interchangeable algorithms exist for the same behavior?” |

## 2. Bridge: two hierarchies that vary independently

In Bridge, the Abstraction provides a high-level API to the Client. It holds a reference to the Implementor and delegates primitive operations through that contract.

Common roles:

- **Abstraction:** defines high-level operations and holds a reference to the Implementor.
- **Refined Abstraction:** extends or specializes the high-level behavior.
- **Implementor:** defines the contract for primitive operations.
- **Concrete Implementor:** implements the contract for a specific device, platform, or technology.

```mermaid
classDiagram
    class Shape {
        <<Abstraction>>
        -Renderer renderer
        +draw()
    }
    class Circle {
        <<Refined Abstraction>>
        -radius
        +draw()
    }
    class Rectangle {
        <<Refined Abstraction>>
        -width
        -height
        +draw()
    }
    class Renderer {
        <<Implementor>>
        +drawCircle(int)
        +drawRectangle(int,int)
    }
    class VectorRenderer {
        <<Concrete Implementor>>
    }
    class RasterRenderer {
        <<Concrete Implementor>>
    }
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape o--> Renderer
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

The two dimensions can be extended separately:

- Add `Triangle extends Shape` to introduce a new shape type.
- Add `SvgRenderer implements Renderer` to introduce a new rendering method.

When the contract is stable enough, `Triangle` does not need to know the concrete renderer; `SvgRenderer` does not need to know which Client is requesting the draw operation. A `Triangle` object can be combined with `VectorRenderer`, `RasterRenderer`, or `SvgRenderer`.

## 3. Java example for Bridge

The following example illustrates two dimensions: shape type and rendering method. It can be saved as `BridgeExample.java`.

```java
import java.util.Objects;

public final class BridgeExample {
    interface Renderer {
        void drawCircle(int radius);
        void drawRectangle(int width, int height);
    }

    static final class VectorRenderer implements Renderer {
        public void drawCircle(int radius) {
            System.out.println("Draw vector circle, radius=" + radius);
        }

        public void drawRectangle(int width, int height) {
            System.out.println(
                    "Draw vector rectangle " + width + "x" + height);
        }
    }

    static final class RasterRenderer implements Renderer {
        public void drawCircle(int radius) {
            System.out.println("Draw raster circle, radius=" + radius);
        }

        public void drawRectangle(int width, int height) {
            System.out.println(
                    "Draw raster rectangle " + width + "x" + height);
        }
    }

    static abstract class Shape {
        private final Renderer renderer;

        protected Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer);
        }

        protected Renderer renderer() {
            return renderer;
        }

        public abstract void draw();
    }

    static final class Circle extends Shape {
        private final int radius;

        Circle(Renderer renderer, int radius) {
            super(renderer);
            if (radius <= 0) {
                throw new IllegalArgumentException("Radius must be positive");
            }
            this.radius = radius;
        }

        public void draw() {
            renderer().drawCircle(radius);
        }
    }

    static final class Rectangle extends Shape {
        private final int width;
        private final int height;

        Rectangle(Renderer renderer, int width, int height) {
            super(renderer);
            if (width <= 0 || height <= 0) {
                throw new IllegalArgumentException(
                        "Dimensions must be positive");
            }
            this.width = width;
            this.height = height;
        }

        public void draw() {
            renderer().drawRectangle(width, height);
        }
    }

    public static void main(String[] args) {
        Shape vectorCircle = new Circle(new VectorRenderer(), 5);
        Shape rasterRectangle = new Rectangle(new RasterRenderer(), 8, 4);

        vectorCircle.draw();
        rasterRectangle.draw();

        // The same shape type can use a different renderer.
        Shape rasterCircle = new Circle(new RasterRenderer(), 5);
        rasterCircle.draw();
    }
}
```

`Shape` does not inherit from `VectorRenderer` or `RasterRenderer`. It holds `Renderer` via composition. `Circle` and `Rectangle` represent the abstraction dimension; `VectorRenderer` and `RasterRenderer` represent the implementation dimension.

With `m` shape types and `n` renderers, a design that creates a separate class for every pair could require `m × n` classes. Bridge keeps the variants in two groups, so the number of variant classes is typically close to `m + n`, aside from the base types. The number of usable combinations remains the product of the two dimensions; Bridge reduces the number of classes to write and dependencies to maintain, rather than eliminating valid combinations.

## 4. Strategy: a family of interchangeable algorithms in a Context

Strategy focuses on a single behavior that has multiple ways of being carried out. The Context uses a Strategy interface and does not need to know the concrete algorithm.

Roles:

- **Context:** contains the business workflow and delegates the varying algorithm part.
- **Strategy:** defines a common contract for the algorithm.
- **Concrete Strategy:** implements each specific algorithm or policy.
- **Client:** selects or supplies an appropriate Strategy to the Context.

```mermaid
classDiagram
    class Checkout {
        <<Context>>
        -DiscountStrategy strategy
        +totalFor(subtotal)
        +setStrategy(strategy)
    }
    class DiscountStrategy {
        <<Strategy>>
        +apply(subtotal)
    }
    class NoDiscount {
        <<Concrete Strategy>>
    }
    class MemberDiscount {
        <<Concrete Strategy>>
    }
    class SeasonalDiscount {
        <<Concrete Strategy>>
    }
    Checkout o--> DiscountStrategy
    DiscountStrategy <|.. NoDiscount
    DiscountStrategy <|.. MemberDiscount
    DiscountStrategy <|.. SeasonalDiscount
```

`Checkout` still performs the same total calculation workflow. The selected Strategy determines the discount policy. When adding a new policy, we add a Concrete Strategy and provide it to the Context; there is no need to create a new `Checkout` class for each policy.

## 5. Java example for Strategy

The following example uses `BigDecimal` to avoid precision errors common when calculating money with `double`. It can be saved as `StrategyExample.java`.

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class StrategyExample {
    interface DiscountStrategy {
        BigDecimal apply(BigDecimal subtotal);
    }

    static final class NoDiscount implements DiscountStrategy {
        public BigDecimal apply(BigDecimal subtotal) {
            return subtotal;
        }
    }

    static final class MemberDiscount implements DiscountStrategy {
        public BigDecimal apply(BigDecimal subtotal) {
            return subtotal.multiply(new BigDecimal("0.90"));
        }
    }

    static final class SeasonalDiscount implements DiscountStrategy {
        public BigDecimal apply(BigDecimal subtotal) {
            return subtotal.multiply(new BigDecimal("0.85"));
        }
    }

    static final class Checkout {
        private DiscountStrategy strategy;

        Checkout(DiscountStrategy strategy) {
            setStrategy(strategy);
        }

        void setStrategy(DiscountStrategy strategy) {
            this.strategy = Objects.requireNonNull(strategy);
        }

        BigDecimal totalFor(BigDecimal subtotal) {
            Objects.requireNonNull(subtotal);
            if (subtotal.signum() < 0) {
                throw new IllegalArgumentException(
                        "Subtotal cannot be negative");
            }
            return strategy.apply(subtotal);
        }
    }

    public static void main(String[] args) {
        BigDecimal subtotal = new BigDecimal("100.00");
        Checkout checkout = new Checkout(new NoDiscount());
        System.out.println(checkout.totalFor(subtotal));

        checkout.setStrategy(new MemberDiscount());
        System.out.println(checkout.totalFor(subtotal));

        checkout.setStrategy(new SeasonalDiscount());
        System.out.println(checkout.totalFor(subtotal));
    }
}
```

The `Checkout` Context holds a `DiscountStrategy`. When the policy changes, the Client can supply another strategy via the constructor or `setStrategy`. The algorithm family shares the same signature and semantics: accept a subtotal, return the amount after discount. There is no second abstraction dimension like the shape types in the Bridge example.

## 6. Why are the two patterns easily confused?

Both can be represented as an object holding a reference to an interface:

- Bridge: `Shape` holds `Renderer`.
- Strategy: `Checkout` holds `DiscountStrategy`.

In both cases, the main class does not call a concrete class directly but delegates through an interface. However, looking at a snippet with composition alone is not enough to identify the pattern. You need to examine the intent and the structure of variation.

**Bridge proactively separates two dimensions.** The abstraction side can have multiple subclasses representing high-level types or operations; the implementation side has multiple renderers. Both sides can evolve independently and be combined with each other.

**Strategy swaps an algorithm.** The Context has a single delegation point for a family of policies. Concrete Strategies are different ways of performing the same behavior. The Context usually does not need its own hierarchy for every combination with a Strategy.

A Strategy can be swapped at runtime. Bridge can also support swapping the Implementor if the Abstraction provides a replacement mechanism. The ability to swap an object at runtime is not the sole criterion for distinguishing the two patterns.

## 7. Comparing through extension scenarios

| New requirement | Bridge | Strategy |
|---|---|---|
| Add a new shape type | Add a Refined Abstraction such as `Triangle`; existing renderers can continue to be used if the contract supports it. | Not directly related to the discount algorithm family. |
| Add a new renderer | Add a Concrete Implementor such as `SvgRenderer`; shape types do not need to be rewritten. | Not adding a discount algorithm. |
| Add a new discount algorithm | No need to change the Bridge if discounts are an independent responsibility. | Add a new Concrete Strategy; Context continues using the existing contract. |
| Add another independent dimension | May require a separate abstraction/implementor or collaborator, depending on responsibility. | If it is just another family of algorithms, create a different Strategy interface; do not merge all algorithms into one interface. |

The Bridge example has two dimensions: `Shape` and `Renderer`. If `SvgRenderer` needs to be added, only the implementation side expands. If `Triangle` needs to be added, only the abstraction side expands, provided the Implementor contract has appropriate operations or is designed to support that shape.

The Strategy example has one algorithm dimension: `DiscountStrategy`. When adding `StudentDiscount`, you only add a new strategy class and register or select it. `Checkout` does not need to know which concrete class is being used.

## 8. Criteria for choosing a pattern in practice

Start by identifying what is changing and whether that change is independent of another dimension.

Choose **Bridge** when:

- There are two genuinely independent dimensions of variation, such as control types and device types, or document types and rendering platforms.
- Pairwise inheritance causes the number of classes to grow as the product of the choices.
- You want the abstraction not to depend on concrete backends and the backends not to depend on the abstraction.
- You need to extend both hierarchies without modifying every existing combination.

Choose **Strategy** when:

- A context needs multiple interchangeable algorithms or policies for the same responsibility.
- The client or configuration selects the appropriate algorithm based on the situation.
- You want to eliminate conditional branches for selecting algorithms from the context.
- There is no need to model an abstraction hierarchy independent of the algorithm family.

If only one algorithm dimension varies, Strategy is usually simpler and more direct. If there are two independent dimensions and each needs to evolve separately, Bridge expresses that structure more clearly.

## 9. Further distinction from Adapter

Adapter also commonly uses composition and delegation, but its goal is different: converting an existing interface into an interface that the Client expects. Adapter is useful when integrating a legacy library or an incompatible vendor API.

Bridge is typically designed up front so that two hierarchies can vary independently. Adapter is typically added to connect two existing interfaces that do not match. A Bridge Concrete Implementor can contain an Adapter internally to translate a backend API into the Implementor contract; the two patterns can work together, but they do not replace each other's goals.

## 10. Can Bridge and Strategy be combined?

Yes. A system may need to decouple an abstraction from its backend while also swapping algorithms for a high-level behavior. For example, a report-exporting application can use Bridge to separate `Report` from `OutputDevice` (PDF, screen, or printer), while Strategy selects the pagination or content compression algorithm.

```mermaid
flowchart TD
    C[Client] --> A[Report Abstraction]
    A --> I[OutputDevice Implementor]
    I --> PDF[PdfOutput]
    I --> SCREEN[ScreenOutput]
    A --> S[PaginationStrategy]
    S --> FIXED[FixedPagination]
    S --> ADAPTIVE[AdaptivePagination]
```

In a combined design, each interface retains its own responsibility:

- `OutputDevice` represents Bridge's implementation dimension.
- `PaginationStrategy` represents Strategy's algorithm family.
- `Report` coordinates report generation, using the two collaborators for two different purposes.

Do not combine patterns just because it is possible. Only add Strategy if there really are multiple interchangeable algorithms; only use Bridge if the abstraction and implementation need to evolve independently. Every new class and interface must address a real reason to change.

## 11. Common selection mistakes

**Calling every injected interface a Bridge.** A class holding an interface is not enough to form a Bridge. There must be two dimensions of variation and an abstraction delegating to an implementor hierarchy.

**Calling every injected algorithm a Bridge.** If you are only swapping an algorithm within a context, Strategy is usually the better fit. Do not introduce an extra abstraction hierarchy when there is no second dimension of variation.

**Using Strategy to solve a combinatorial class explosion between two hierarchies.** Strategy can extract a varying behavior, but if both the abstraction types and the backends need to evolve independently, merely adding Strategy may not adequately express those two dimensions.

**Using Bridge for a single algorithm.** If there is only one calculation method and no plan to expand backends, Bridge can overcomplicate the design without commensurate benefit.

**Confusing runtime swappability with pattern intent.** Both Bridge and Strategy can support swapping objects via composition. Distinguish them by the structure of variation and reasons to change, not merely by when the object is replaced.

## 12. Review checklist

- Are two independent dimensions of variation clearly identified when choosing Bridge?
- Does the Abstraction hold the Implementor through an interface rather than depending on a concrete class?
- Does the Implementor contract describe primitive operations rather than an unrelated optional business algorithm?
- If using Strategy, are the Concrete Strategies genuinely interchangeable algorithms for the same responsibility?
- Can the Context use the Strategy without containing conditional branches for each algorithm?
- Does adding a new variant force modifications to classes in the other dimension?
- Does each interface have a clear purpose and semantics?
- Are Bridge and Strategy being combined for two real needs, or merely adding structural complexity?

## Conclusion

Bridge separates two independent dimensions of variation: Abstraction and Implementor. Strategy encapsulates a family of interchangeable algorithms within a Context. Both can use composition and interfaces, yet they differ in structure and intent. When adding abstraction types or backends, think of Bridge; when changing how a behavior is carried out within the same context, think of Strategy. If a system has both needs, the two patterns can be combined, provided each contract maintains a clear responsibility.
