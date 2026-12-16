# Comparing Bridge's Two-Dimensional Separation with Adapter's Interface Conversion

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the design intent of Bridge and Adapter even though both commonly use composition and delegation.
- Identify when to separate two independent dimensions of variation and when to convert two incompatible interfaces.
- Compare the roles of Abstraction, Implementor, Target, Adapter, and Adaptee.
- Read a Java example in which an Adapter connects a legacy rendering library to a Bridge Implementor.
- Choose the right pattern, or combine both when a system needs both a flexible architecture and integration with an existing API.

## Two Patterns Can Look Structurally Similar While Differing in Intent

Bridge and Adapter can both hold another object and forward calls to it. Looking at a snippet with a reference field and delegating methods, they can appear quite similar. However, the two patterns solve two different design problems.

- **Bridge** separates an abstraction from its implementation so the two dimensions of variation can evolve independently. You proactively design two contracts and connect them via composition.
- **Adapter** converts an existing interface into the interface a client expects. It lets two originally incompatible components work together without modifying the source code of the integrated component.

Start from the problem to be solved. If an application has multiple shape types and multiple rendering approaches, those two dimensions need to expand independently; that is the situation for Bridge. If the application already has a legacy library whose API differs from the contract it needs to use, you need an Adapter to translate calls and data.

## Bridge: Designing Two Independent Dimensions of Variation

Suppose a graphics application has multiple shape types such as `Circle` and `Rectangle`, while supporting multiple rendering approaches such as SVG and raster. If you create one class for each combination, you might end up writing `SvgCircle`, `RasterCircle`, `SvgRectangle`, `RasterRectangle`, and continuing to multiply the number of classes whenever adding a shape or a renderer.

Bridge organizes the two dimensions into two separate hierarchies:

- **Abstraction:** `Shape` and variants such as `Circle` and `Rectangle` describe the geometry and behavior the client needs.
- **Implementor:** `Renderer` and variants such as `SvgRenderer` and `RasterRenderer` describe how to perform the rendering operation.

`Shape` holds a `Renderer` through composition. `Circle` asks the renderer to draw a circle; the renderer decides how to produce the output. Adding a shape type does not require rewriting the renderers if the contract is already sufficient. Adding a new renderer also does not require recreating every shape class.

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw() String
    }
    class Circle
    class Rectangle
    class Renderer {
        <<interface>>
        +drawCircle(radius) String
        +drawRectangle(width, height) String
    }
    class SvgRenderer
    class RasterRenderer
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape o--> Renderer
    Renderer <|.. SvgRenderer
    Renderer <|.. RasterRenderer
```

Bridge assumes the two sides are designed to work together through an intentional contract. Its goal is to create a structure that lets both sides change independently in the future.

## Adapter: Converting an Existing Interface

Suppose the application also needs to use a legacy raster library. This library has a `LegacyRasterEngine` class with a `paintDisk(diameterPixels)` method, whereas the application's `Renderer` contract requires `drawCircle(radius)`. The two interfaces do not match:

- The library accepts a diameter in pixels.
- The application passes a radius in logical geometric units.
- Method names and semantics differ.

We do not want to modify the legacy library or let `Circle` know about `LegacyRasterEngine`. The Adapter implements the interface the application expects, holds an instance of the legacy library, and translates calls to that library's API.

In Adapter, the common roles are:

| Role | Responsibility |
|---|---|
| Target | The interface the client wants to use, for example `Renderer`. |
| Adapter | Implements Target, converting calls and data. |
| Adaptee | An existing component with an incompatible interface, for example `LegacyRasterEngine`. |
| Client | Calls Target without needing to know the Adaptee's original API. |

```mermaid
classDiagram
    class Client
    class Renderer {
        <<interface>>
        +drawCircle(radius)
    }
    class LegacyRasterRendererAdapter {
        -LegacyRasterEngine engine
        +drawCircle(radius)
    }
    class LegacyRasterEngine {
        +paintDisk(diameterPixels)
    }
    Client --> Renderer
    Renderer <|.. LegacyRasterRendererAdapter
    LegacyRasterRendererAdapter o--> LegacyRasterEngine
```

Adapter typically appears when an existing component must be integrated. It focuses on making an external interface conform to Target. It does not necessarily create two hierarchies that can be extended independently.

## Direct Comparison

| Criterion | Bridge | Adapter |
|---|---|---|
| Primary problem | Two dimensions of variation are coupled and need to evolve independently | Two existing interfaces are incompatible |
| Intent | Structure the architecture so abstraction and implementation change separately | Convert an interface so the client can use an existing component |
| Typical timing | When designing or refactoring a system with multiple dimensions of variation | When integrating an existing library, API, or legacy class |
| Contract | Designs Implementor to fit Abstraction's needs | Adapter implements the Target the client expects |
| Wrapped component | Concrete Implementor designed for the Bridge system | Adaptee with an existing API that may not be modifiable |
| Code focus | Separating responsibilities and enabling extension of two hierarchies | Converting calls, parameters, results, and sometimes errors |
| Desired outcome | Adding variants on one side with minimal impact on the other | Using an existing component through a new, compatible interface |

The distinction does not lie in whether a class contains a reference to another object. Both can do so. Look at the intent: Bridge establishes a boundary between two dimensions of variation; Adapter bridges two interfaces that originally do not match.

## Java Example: Bridge Can Use Adapter as a Concrete Implementor

A real-world scenario may require both patterns. The application has already designed a Bridge with `Shape` and `Renderer`, but needs to connect a legacy raster library. We keep Bridge to separate geometry from rendering, while using Adapter to bring the legacy library into the `Renderer` contract.

The code below is a standalone Java example. The shape classes only know `Renderer`; the legacy library only knows its own API.

```java
import java.util.Locale;
import java.util.Objects;

// Implementor / Target: the contract that shapes need.
interface Renderer {
    String drawCircle(double radius);
    String drawRectangle(double width, double height);
}

// Abstraction: holds Renderer via composition.
abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer);
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract String draw();
}

// Refined Abstraction: describes only geometric data.
final class Circle extends Shape {
    private final double radius;

    Circle(double radius, Renderer renderer) {
        super(renderer);
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException("radius must be greater than 0");
        }
        this.radius = radius;
    }

    @Override
    public String draw() {
        return renderer().drawCircle(radius);
    }
}

final class Rectangle extends Shape {
    private final double width;
    private final double height;

    Rectangle(double width, double height, Renderer renderer) {
        super(renderer);
        if (!Double.isFinite(width) || width <= 0
                || !Double.isFinite(height) || height <= 0) {
            throw new IllegalArgumentException("Dimensions must be greater than 0");
        }
        this.width = width;
        this.height = height;
    }

    @Override
    public String draw() {
        return renderer().drawRectangle(width, height);
    }
}

// Concrete Implementor designed directly for the Renderer contract.
final class SvgRenderer implements Renderer {
    @Override
    public String drawCircle(double radius) {
        return String.format(Locale.ROOT,
                "<circle r=\"%.2f\" fill=\"none\" stroke=\"black\"/>",
                radius);
    }

    @Override
    public String drawRectangle(double width, double height) {
        return String.format(Locale.ROOT,
                "<rect width=\"%.2f\" height=\"%.2f\" "
                        + "fill=\"none\" stroke=\"black\"/>",
                width, height);
    }
}

// Adaptee: legacy library with its own API and units.
final class LegacyRasterEngine {
    String paintDisk(int diameterPixels) {
        return "legacy-disk(" + diameterPixels + "px)";
    }

    String paintBox(int widthPixels, int heightPixels) {
        return "legacy-box(" + widthPixels + "px," + heightPixels + "px)";
    }
}

// Adapter: translates the Renderer API to LegacyRasterEngine's API.
final class LegacyRasterRendererAdapter implements Renderer {
    private final LegacyRasterEngine engine;
    private final double pixelsPerUnit;

    LegacyRasterRendererAdapter(
            LegacyRasterEngine engine, double pixelsPerUnit) {
        this.engine = Objects.requireNonNull(engine);
        if (!Double.isFinite(pixelsPerUnit) || pixelsPerUnit <= 0) {
            throw new IllegalArgumentException(
                    "pixelsPerUnit must be a finite positive number");
        }
        this.pixelsPerUnit = pixelsPerUnit;
    }

    @Override
    public String drawCircle(double radius) {
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException("radius must be greater than 0");
        }
        int diameterPixels = toPixels(radius * 2);
        return engine.paintDisk(diameterPixels);
    }

    @Override
    public String drawRectangle(double width, double height) {
        if (!Double.isFinite(width) || width <= 0
                || !Double.isFinite(height) || height <= 0) {
            throw new IllegalArgumentException("Dimensions must be greater than 0");
        }
        return engine.paintBox(toPixels(width), toPixels(height));
    }

    private int toPixels(double logicalSize) {
        long rounded = Math.round(logicalSize * pixelsPerUnit);
        return Math.toIntExact(rounded);
    }
}

public class BridgeAdapterDemo {
    public static void main(String[] args) {
        Renderer svg = new SvgRenderer();
        Renderer legacyRaster = new LegacyRasterRendererAdapter(
                new LegacyRasterEngine(), 3.0);

        Shape vectorCircle = new Circle(4, svg);
        Shape rasterCircle = new Circle(4, legacyRaster);
        Shape rasterRectangle = new Rectangle(6, 3, legacyRaster);

        System.out.println(vectorCircle.draw());
        System.out.println(rasterCircle.draw());
        System.out.println(rasterRectangle.draw());
    }
}
```

In this example:

- `Shape`, `Circle`, and `Rectangle` belong to the Abstraction side of Bridge.
- `Renderer` is the Bridge Implementor and also the Target the client wants to use.
- `SvgRenderer` is a Concrete Implementor designed directly for the contract.
- `LegacyRasterEngine` is the Adaptee with a legacy API.
- `LegacyRasterRendererAdapter` is the Adapter. It also acts as a Concrete Implementor in Bridge because it implements `Renderer`.

A `Circle` does not need to know whether the renderer is SVG or an adapter for a legacy raster library. It only calls `drawCircle(radius)`. The Adapter converts the logical radius into a pixel diameter and calls `paintDisk`. Thus, Bridge keeps the geometry and renderer dimensions independent; Adapter resolves the incompatibility of one specific renderer.

## What Happens If You Only Use Adapter?

If the application only has one shape class and one legacy library, `LegacyRasterRendererAdapter` alone may suffice. The client calls Target, and the Adapter converts to Adaptee. There is no need to create an additional `Shape` and `Renderer` hierarchy if there are no two dimensions of variation to manage.

Conversely, if the application needs multiple shape types and multiple rendering approaches, merely creating an Adapter for the legacy library does not solve the combinatorial explosion of classes between shapes and renderers. Bridge provides the structure for the two dimensions; Adapter only solves integrating one implementation that has a different interface.

## What Happens If You Only Use Bridge?

If every renderer is newly designed and can directly implement the `Renderer` contract, Bridge is enough. No Adapter is needed because there is no legacy or incompatible interface to convert.

If an existing library cannot be modified and its API differs from `Renderer`, you should not force `Shape` to depend directly on that library. Create an Adapter that implements `Renderer`, then plug the adapter into Bridge as a Concrete Implementor. The two patterns solve two different classes of problems within the same architecture.

## Where Can Adapter Appear in a Bridge Architecture?

A Bridge system can have multiple Concrete Implementors: an SVG renderer, a new raster renderer, and an adapter wrapping a legacy raster library. Shape classes do not need to distinguish among them. They only work with `Renderer`.

```mermaid
flowchart LR
    Client[Client] --> Shape[Shape / Abstraction]
    Shape --> Contract[Renderer / Implementor]
    Contract --> SVG[SvgRenderer]
    Contract --> Raster[RasterRenderer]
    Contract --> Adapter[LegacyRasterRendererAdapter]
    Adapter --> Legacy[LegacyRasterEngine / Adaptee]
```

This combination is useful when a new architecture must support multiple implementations while some implementations must rely on legacy libraries or devices. Adapter keeps conversion details at the integration boundary; Bridge keeps the rest of the system independent of each rendering approach.

## How to Decide Which Pattern to Use

Use the following questions to choose the right intent:

1. **Are there two dimensions of variation that need to evolve independently?** If yes, consider Bridge. For example: multiple report types and multiple export formats; multiple shapes and multiple renderers.
2. **Is there an existing interface that does not match the interface the client needs?** If yes, consider Adapter. For example: a legacy API takes pixels while the application works with geometric units.
3. **Do both problems exist?** Use Bridge to organize the two dimensions, then use Adapter for any Concrete Implementor that needs to integrate a legacy API.
4. **Is only a one-off interface conversion needed with no two dimensions of variation?** A standalone Adapter may suffice; do not build a Bridge merely because composition can be used.

| Scenario | Suitable Choice |
|---|---|
| Multiple shape types need to run on multiple renderers designed around the same contract | Bridge |
| Client needs to use a legacy library with different methods or data units | Adapter |
| Multiple shape types need multiple renderers, where one renderer is a legacy library | Bridge combined with Adapter |
| Only one stable backend exists and no second variant is expected | A simpler design can be used; Bridge is not yet needed |

## Common Misconceptions

- **Calling every delegating class an Adapter:** delegation is only a mechanism. An Adapter must convert an incompatible interface into Target.
- **Using Bridge solely to wrap a legacy library:** if only API conversion is needed, Adapter is enough. Bridge makes sense when two dimensions of variation must remain independent.
- **Assuming Bridge and Adapter are mutually exclusive:** an Adapter can certainly serve as a Concrete Implementor in a Bridge.
- **Letting Abstraction know the Adaptee's API:** if `Shape` calls `paintDisk()` or passes pixel units, library details have leaked across the boundary.
- **Designing Target around the legacy API:** Target should reflect the client's needs or the Implementor contract, not mechanically mirror the Adaptee's API.
- **Converting data with unclear semantics:** the Adapter must define units, rounding, value ranges, errors, and limits when converting parameters or results.

## Testing the Two Separate Responsibilities

When using both Bridge and Adapter, separate tests by role:

1. **Testing the Abstraction:** use a fake `Renderer` to verify `Circle` and `Rectangle` pass the right geometric arguments. These tests do not depend on SVG or the legacy raster library.
2. **Testing Concrete Implementors:** verify that directly designed renderers produce output matching the contract.
3. **Testing the Adapter:** verify that Target calls are translated into the right Adaptee methods, right units, and right error-handling rules.
4. **Integration testing:** wire shapes with each compatible renderer, including the renderer wrapped by the Adapter.

For example, with `pixelsPerUnit = 3`, a circle of radius 4 units must be converted by the Adapter into a diameter of 24 pixels. The adapter test should verify that the value 24 is sent to `paintDisk`. The `Circle` test only needs to verify that radius 4 is sent to `Renderer`; it does not need to know where the pixel conversion happens.

When the legacy library changes its API, the code that needs checking or updating usually lives inside the Adapter. When adding a shape type, the code to extend usually lives in the Abstraction and the renderer contract if a new operation is introduced. When adding a new renderer that conforms to Target, existing shape classes do not need to change.

## Key Takeaways

Bridge separates abstraction and implementation into two independent dimensions of variation, whereas Adapter converts an existing interface to match the interface a client expects. Both patterns may use composition and delegation, but their intents differ. When a Bridge system needs to integrate a legacy library, an Adapter can implement the Implementor contract and become a Concrete Implementor. Choose the pattern according to the problem to be solved: organizing two dimensions of variation, converting an interface, or both.
