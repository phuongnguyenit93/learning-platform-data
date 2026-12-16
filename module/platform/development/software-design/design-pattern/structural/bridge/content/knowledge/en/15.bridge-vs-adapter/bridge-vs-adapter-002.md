# Analyzing Proactive Design Context vs. Integrating Incompatible Interfaces

## Two Different Problems Often Confused

Bridge and Adapter can both use interfaces, composition, and delegation. Therefore, looking at a snippet with an interface reference field is not enough to determine which pattern is being applied. You need to start from the design context and the question the system is trying to answer.

- **Bridge** is suitable when you proactively design an abstraction with multiple variants and an implementation with multiple variants. Because these two dimensions need to change independently, you split them into two hierarchies and connect them through composition.
- **Adapter** is suitable when an existing component or library already provides an API that does not match the API the client needs. You wrap that component and translate calls, parameters, or results so the client can use it through the expected interface.

Consider a graphics system. The product needs to support multiple shapes such as `Circle` and `Rectangle`, while rendering with SVG, Canvas, or a third-party raster library. Having shapes and backends change independently is the context for Bridge. If the legacy raster library has an API that differs from the `Renderer` contract the system chose, translating the legacy API to `Renderer` is the context for Adapter.

The two patterns are not mutually exclusive. An Adapter can act as a Concrete Implementor in a Bridge structure: Bridge organizes the two dimensions of variation; Adapter helps a legacy backend satisfy the contract on the Implementor side.

## Analyzing Context Before Choosing a Pattern

Before writing classes, identify the origin of both sides and why they need to be separated.

| Analysis Question | If the Answer Is... | Design Direction |
|---|---|---|
| Are we building a new API with multiple kinds of abstractions and multiple ways to implement them? | Yes; both dimensions will continue to expand. | Consider Bridge. |
| Do we already have a legacy library or class whose API we cannot modify? | Yes; signatures or call semantics do not match. | Consider Adapter. |
| Do we want to add a new backend without modifying shape classes? | Yes; the backend is an independent dimension of variation. | Place the backend behind Implementor in Bridge. |
| Do we only need to turn `drawEllipse(x, y, w, h)` into `drawCircle(cx, cy, r)`? | Yes; this is conversion between two contracts. | Adapter may be sufficient. |
| Do we need both multiple shape types and multiple drawing libraries, one of which has a legacy API? | Yes; both problems exist. | Bridge for the overall structure and Adapter for the legacy library. |

Do not choose Bridge just because there are two interfaces, or choose Adapter just because one class delegates to another object. The goal of the new design and the incompatibility of an existing component are the primary basis.

## Proactive Design Context: Using Bridge for Shapes and Renderers

Suppose we control the application source code and are designing a new graphics system. Shapes need a high-level `draw()` API. Backends need to provide operations for drawing circles and rectangles. The two dimensions are expected to change separately:

- The domain team may add `Triangle`, `Polygon`, or `RoundedRectangle`.
- The platform team may add `SvgRenderer`, `CanvasRenderer`, or `PdfRenderer`.

If inheritance is used to create a class for each combination, the number of classes grows as the product of the number of shapes and the number of backends. Bridge separates them:

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw()*
    }
    class Circle {
        +draw()
    }
    class Rectangle {
        +draw()
    }
    class Renderer {
        <<interface>>
        +drawCircle(cx, cy, radius, color)
        +drawRectangle(x, y, width, height, color)
    }
    class SvgRenderer
    class CanvasRenderer

    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer : composition
    Renderer <|.. SvgRenderer
    Renderer <|.. CanvasRenderer
```

In this structure, `Shape` is the Abstraction; `Circle` and `Rectangle` are Refined Abstractions; `Renderer` is the Implementor; `SvgRenderer` and `CanvasRenderer` are Concrete Implementors. `Shape` holds a reference to `Renderer` via composition and delegates the drawing operation.

An example contract and abstraction can be written as follows:

```java
import java.util.Objects;

interface Renderer {
    void drawCircle(double centerX, double centerY,
                    double radius, String color);

    void drawRectangle(double x, double y,
                       double width, double height, String color);
}

abstract class Shape {
    private final Renderer renderer;
    private final String color;

    protected Shape(Renderer renderer, String color) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
        this.color = Objects.requireNonNull(color, "color");
    }

    protected final Renderer renderer() {
        return renderer;
    }

    protected final String color() {
        return color;
    }

    public abstract void draw();
}

final class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;

    Circle(Renderer renderer, String color,
           double centerX, double centerY, double radius) {
        super(renderer, color);
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException("radius must be positive and finite");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.radius = radius;
    }

    @Override
    public void draw() {
        renderer().drawCircle(centerX, centerY, radius, color());
    }
}

final class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(Renderer renderer, String color,
              double x, double y, double width, double height) {
        super(renderer, color);
        if (!Double.isFinite(width) || width <= 0
                || !Double.isFinite(height) || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive and finite");
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public void draw() {
        renderer().drawRectangle(x, y, width, height, color());
    }
}
```

The two shape classes do not know whether the renderer generates SVG or draws onto a Canvas. When adding `PdfRenderer`, we implement a new `Renderer` and can use it with both `Circle` and `Rectangle`. When adding `Triangle`, we add a shape abstraction and extend the contract according to the chosen primitives.

## Integration Context: Using Adapter for an Incompatible Legacy API

Suppose the system already has the `Renderer` contract above, but a legacy raster library does not implement that interface. We cannot modify the library. Its API looks like this:

```java
final class LegacyRasterEngine {
    void ellipse(int left, int top, int width, int height, int argb) {
        // Call legacy raster API to draw an ellipse.
    }

    void rectangle(int left, int top, int width, int height, int argb) {
        // Call legacy raster API to draw a rectangle.
    }
}
```

The differences from `Renderer` include:

- The library uses top-left coordinates and integer dimensions; `Renderer` uses center coordinates and a `double` radius for circles.
- The library accepts colors as ARGB integers; `Renderer` accepts colors as `#RRGGBB` strings.
- Method names and parameter orders differ.

This is an API integration problem. We create an **object Adapter** to hold a `LegacyRasterEngine` and convert calls from `Renderer` to the legacy API.

```java
import java.util.Objects;

final class LegacyRasterRendererAdapter implements Renderer {
    private final LegacyRasterEngine engine;

    LegacyRasterRendererAdapter(LegacyRasterEngine engine) {
        this.engine = Objects.requireNonNull(engine, "engine");
    }

    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        int left = roundPixel(centerX - radius);
        int top = roundPixel(centerY - radius);
        int diameter = roundPixel(radius * 2.0);
        engine.ellipse(left, top, diameter, diameter, toArgb(color));
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height, String color) {
        engine.rectangle(roundPixel(x), roundPixel(y),
                roundPixel(width), roundPixel(height), toArgb(color));
    }

    private int roundPixel(double value) {
        if (!Double.isFinite(value)
                || value < Integer.MIN_VALUE || value > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("coordinate outside raster range");
        }
        return (int) Math.round(value);
    }

    private int toArgb(String color) {
        Objects.requireNonNull(color, "color");
        if (!color.matches("#[0-9a-fA-F]{6}")) {
            throw new IllegalArgumentException("Expected color in #RRGGBB format");
        }
        return (int) (0xFF000000L | Long.parseLong(color.substring(1), 16));
    }
}
```

The Adapter is responsible for converting geometry and colors. For a circle, it computes the left and top coordinates by subtracting the radius from the center, then converts the diameter to integer pixels. Rounding can lose sub-pixel precision; that is a behavior of the adapter that should be documented and tested. If the backend has different rules for pixels or coordinate origins, the adapter must perform the corresponding transformation.

## Combining Bridge and Adapter in the Same System

When `LegacyRasterRendererAdapter` is used as a Concrete Implementor, the whole system exhibits both patterns:

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw()*
    }
    class Circle
    class Rectangle
    class Renderer {
        <<interface>>
        +drawCircle(cx, cy, radius, color)
        +drawRectangle(x, y, width, height, color)
    }
    class SvgRenderer
    class LegacyRasterRendererAdapter {
        -LegacyRasterEngine engine
        +drawCircle(...)
        +drawRectangle(...)
    }
    class LegacyRasterEngine

    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer : Bridge composition
    Renderer <|.. SvgRenderer
    Renderer <|.. LegacyRasterRendererAdapter : Adapter
    LegacyRasterRendererAdapter --> LegacyRasterEngine : wraps and converts
```

The client constructs shape objects with the appropriate renderer:

```java
Renderer svg = new SvgRenderer();
Renderer legacyRaster =
        new LegacyRasterRendererAdapter(new LegacyRasterEngine());

Shape circleOnSvg = new Circle(svg, "#3366CC", 50, 40, 12);
Shape rectangleOnRaster =
        new Rectangle(legacyRaster, "#CC6633", 10, 15, 80, 30);

circleOnSvg.draw();
rectangleOnRaster.draw();
```

Here:

- Bridge allows the same `Circle` or `Rectangle` to work with different renderers.
- Adapter allows the legacy raster library to appear as a valid `Renderer`.
- `Shape` does not know the adapter exists; it only knows the `Renderer` interface.
- Adapter does not need to know the `Circle` or `Rectangle` classes; it only translates the contract operations.

This combination keeps domain code free from direct dependencies on third-party APIs while allowing backends to be swapped without creating combinatoric classes per shape.

## Distinguishing Object Adapter and Class Adapter

The example above is an **object Adapter**: the adapter contains a `LegacyRasterEngine` object and delegates calls to it. This approach is usually flexible because it can wrap an already-configured instance, works with `final` classes, and does not depend on inheriting from the adaptee class.

A **Class Adapter** uses inheritance to adapt an API, typically implementing the target interface while extending the adaptee. This approach is constrained by Java's single class inheritance and cannot be used if the adaptee is `final`. It also tightly couples the adapter to a concrete class.

For third-party libraries, an object Adapter is usually the more practical choice because you do not own the library's lifecycle or inheritance hierarchy.

## When Adapter Alone Suffices vs. When Bridge Is Needed

| Context | Suitable Pattern | Reason |
|---|---|---|
| A new client needs to use a legacy library with a mismatched API; only one significant dimension of change exists. | Adapter | Only interface conversion is needed so the client can use the existing component. |
| The application proactively supports multiple shapes and multiple backends, with both sides evolving independently. | Bridge | Two hierarchies must be separated and combined via composition. |
| The application has multiple shapes and multiple backends, where one backend is a legacy library. | Bridge and Adapter | Bridge provides the variation structure; Adapter brings the legacy library into the Implementor contract. |
| Two interfaces are already compatible, and only choosing an implementation at runtime is needed. | Composition alone or Strategy depending on the goal | There is no incompatible API to convert; Bridge is only necessary when there are truly two abstraction/implementation dimensions to separate. |

A clear indicator: if removing the legacy library from the example still leaves a need for both the shape and renderer hierarchies, Bridge still has a reason to exist. If the only remaining need is making the legacy library compatible with an existing interface, Adapter is sufficient.

## Testing the Two Separate Responsibilities

Because Bridge and Adapter solve two different problems, test them at two boundaries.

**Testing Bridge:** use a fake `RecordingRenderer` to verify that `Circle.draw()` calls `drawCircle()` with the right center, radius, and color, and `Rectangle.draw()` calls `drawRectangle()` with the right coordinates and dimensions. The same fake can be used with multiple shapes to verify that the Abstraction does not depend on a concrete backend.

**Testing Adapter:** use a fake `RecordingLegacyRasterEngine` to verify that the adapter converts coordinates, dimensions, and ARGB properly. For example, for a circle with center `(10, 12)` and radius `5`, the adapter must send the bounding box `(5, 7, 10, 10)` according to the chosen rounding rule. The color `#3366CC` must be converted to ARGB `0xFF3366CC`.

Cases worth testing include:

- Negative coordinates and coordinates outside the backend's integer range.
- Non-finite, zero, or negative radius or dimensions.
- Malformed colors, colors with alpha, or lowercase/uppercase hex colors.
- Circles with odd diameters after rounding and acceptable geometric error.
- Backend throwing an error; the adapter propagates or translates the error according to the published contract.
- Passing a different renderer into `Circle` without modifying the shape class.

Do not check only that `LegacyRasterRendererAdapter` implements `Renderer`. What matters is that the conversion preserves geometric and color semantics. An adapter that compiles but converts center coordinates into top-left coordinates incorrectly is still a broken adapter.

## Common Design Mistakes

- **Using Adapter instead of Bridge when two independent dimensions of variation exist:** you only wrap one API while still creating shape/backend combination classes.
- **Using Bridge to hide an incompatible legacy API:** if signatures and semantics do not match, a conversion layer at the integration boundary is still required.
- **Letting Abstraction depend on the adaptee:** `Circle` directly calls `LegacyRasterEngine`, coupling shape code to a third-party library.
- **Letting Adapter know concrete shape classes:** the adapter should translate the target contract, not inspect `instanceof Circle` or `Rectangle`.
- **Converting units without defining rules:** coordinates, dimensions, colors, or coordinate axes can become misaligned between the two APIs.
- **Using Adapter to fabricate nonexistent capabilities:** interface conversion cannot give a backend a capability it lacks.
- **Creating an Adapter class for every shape/backend combination:** an adapter should represent a specific API boundary; Bridge handles combining the two dimensions of variation.

## Key Takeaways

Use Bridge when proactively designing two dimensions of variation that need to evolve independently, such as shapes and renderers. Use Adapter when integrating a component with an incompatible API by translating calls and data. In a larger system, an Adapter can implement Bridge's Implementor: Bridge manages how abstractions combine with backends, while Adapter shields the system from legacy or third-party APIs. Choose the pattern based on the real problem, then separately test Bridge's delegation structure and Adapter's conversion accuracy.
