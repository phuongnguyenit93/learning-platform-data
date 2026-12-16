# Designing Primitive Drawing Operations for Circle and Rectangle

## Separating Shape from Rendering Mechanism

A graphics system often has two independent dimensions of change:

- **Shapes to draw:** circles, rectangles, lines, polygons...
- **Rendering mechanisms:** vector, raster, browser canvas, OS graphics libraries, or another backend.

If inheritance is used to combine both dimensions, it is easy to end up creating classes like `VectorCircle`, `RasterCircle`, `VectorRectangle`, and `RasterRectangle`. When adding shapes or backends, the number of combination classes keeps growing.

Bridge separates these two dimensions. The **Abstraction** side describes shapes and holds a reference to the **Implementor**. The Implementor side defines the primitive drawing operations that shapes need. Concrete Implementors implement those operations according to their backend.

In this lesson, we use two shapes, `Circle` and `Rectangle`, along with two backends, `VectorRenderer` and `RasterRenderer`. The goal is to design a `Renderer` contract clear enough that both shapes can delegate work without depending on backend details.

## Choosing Primitive Drawing Operations

With the current scope of shapes, the contract can consist of two operations:

```java
interface Renderer {
    void drawCircle(double centerX, double centerY, double radius);
    void drawRectangle(double x, double y, double width, double height);
}
```

`drawCircle` takes center coordinates and a radius. `drawRectangle` takes top-left corner coordinates, width, and height. These are the geometry-level operations that `Circle` and `Rectangle` need to represent themselves.

A contract usable across multiple backends must specify parameter semantics, not just names and data types. For example, in this design:

| Parameter | Shared Semantics |
|---|---|
| `centerX`, `centerY` | Circle center coordinates in the drawing's logical space. |
| `radius` | Radius in logical units; must be finite and greater than 0. |
| `x`, `y` | Top-left corner of the rectangle in the same logical space. |
| `width`, `height` | Dimensions in logical units; must be finite and greater than 0. |

The coordinate convention in this example puts the origin at the top-left corner, with the X axis pointing right and the Y axis pointing down. A backend may convert units or transform coordinates to fit a device, but the result seen by the client must preserve the same logical position and size.

The contract also needs to specify how invalid values are handled. For instance, shapes validate dimensions upon construction and throw `IllegalArgumentException` if radius, width, or height is non-positive or non-finite. Therefore, every valid call to `Renderer` receives valid geometry.

## Bridge Structure for Circle and Rectangle

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw()*
    }
    class Circle {
        -double centerX
        -double centerY
        -double radius
        +draw()
    }
    class Rectangle {
        -double x
        -double y
        -double width
        -double height
        +draw()
    }
    class Renderer {
        <<interface>>
        +drawCircle(centerX, centerY, radius)
        +drawRectangle(x, y, width, height)
    }
    class VectorRenderer
    class RasterRenderer

    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer : delegates
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

| Role | Component | Responsibility |
|---|---|---|
| Abstraction | `Shape` | Holds a reference to `Renderer` and defines the `draw()` API. |
| Refined Abstraction | `Circle`, `Rectangle` | Stores geometric data and invokes the right primitive operation. |
| Implementor | `Renderer` | Declares drawing contracts for supported shapes. |
| Concrete Implementor | `VectorRenderer`, `RasterRenderer` | Converts logical geometry into commands for the respective backend. |

`Shape` has a `Renderer` through composition. Shape classes do not instantiate backends themselves and do not need to know whether the backend is vector or raster. Conversely, the renderer does not need to create or manage `Circle` and `Rectangle` objects; it only executes the drawing operations provided by the contract.

## Call Flow When Drawing a Shape

The client calls `draw()` on the shape. The shape chooses the appropriate primitive operation and delegates to the renderer held internally.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Circle (Refined Abstraction)
    participant R as Renderer (Implementor)
    participant V as VectorRenderer or RasterRenderer

    C->>S: draw()
    S->>R: drawCircle(centerX, centerY, radius)
    R->>V: execute backend-specific operation
    V-->>R: done
    R-->>S: done
    S-->>C: call ends
```

The shape is responsible for determining *which shape type is being drawn* and its geometric parameters. The renderer is responsible for determining *how those parameters are turned into output*. This separation keeps the two dimensions able to change independently.

## Complete Java Example

The following example groups the types into an outer class so it can be saved as `BridgeShapesAndRenderersDemo.java`. The code uses Java 8 or later. The renderers print illustrative commands to clarify delegation; a real backend would replace the log output with calls to SVG, Java2D, Canvas, or a corresponding raster library.

```java
import java.util.Objects;

public class BridgeShapesAndRenderersDemo {
    // Implementor: primitive drawing contract in logical coordinate space.
    interface Renderer {
        void drawCircle(double centerX, double centerY, double radius);
        void drawRectangle(double x, double y, double width, double height);
    }

    static final class Geometry {
        private Geometry() {}

        static double requirePositiveFinite(String name, double value) {
            if (!Double.isFinite(value) || value <= 0) {
                throw new IllegalArgumentException(
                        name + " must be finite and greater than 0");
            }
            return value;
        }

        static double requireFinite(String name, double value) {
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException(name + " must be finite");
            }
            return value;
        }
    }

    // Abstraction: owns rendering reference and delegates to Renderer.
    static abstract class Shape {
        private final Renderer renderer;

        protected Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected final Renderer renderer() {
            return renderer;
        }

        public abstract void draw();
    }

    // First Refined Abstraction.
    static final class Circle extends Shape {
        private final double centerX;
        private final double centerY;
        private final double radius;

        Circle(Renderer renderer, double centerX, double centerY, double radius) {
            super(renderer);
            this.centerX = Geometry.requireFinite("centerX", centerX);
            this.centerY = Geometry.requireFinite("centerY", centerY);
            this.radius = Geometry.requirePositiveFinite("radius", radius);
        }

        @Override
        public void draw() {
            renderer().drawCircle(centerX, centerY, radius);
        }
    }

    // Second Refined Abstraction.
    static final class Rectangle extends Shape {
        private final double x;
        private final double y;
        private final double width;
        private final double height;

        Rectangle(Renderer renderer, double x, double y,
                  double width, double height) {
            super(renderer);
            this.x = Geometry.requireFinite("x", x);
            this.y = Geometry.requireFinite("y", y);
            this.width = Geometry.requirePositiveFinite("width", width);
            this.height = Geometry.requirePositiveFinite("height", height);
        }

        @Override
        public void draw() {
            renderer().drawRectangle(x, y, width, height);
        }
    }

    // Concrete Implementor: emits commands in vector/SVG format.
    static final class VectorRenderer implements Renderer {
        @Override
        public void drawCircle(double centerX, double centerY, double radius) {
            System.out.printf(
                    "SVG: <circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\"/>%n",
                    centerX, centerY, radius);
        }

        @Override
        public void drawRectangle(double x, double y, double width, double height) {
            System.out.printf(
                    "SVG: <rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\"/>%n",
                    x, y, width, height);
        }
    }

    // Concrete Implementor: converts logical units to pixels and emits raster commands.
    static final class RasterRenderer implements Renderer {
        private final double pixelsPerUnit;

        RasterRenderer(double pixelsPerUnit) {
            this.pixelsPerUnit = Geometry.requirePositiveFinite(
                    "pixelsPerUnit", pixelsPerUnit);
        }

        private long toPixel(double logicalValue) {
            return Math.round(logicalValue * pixelsPerUnit);
        }

        @Override
        public void drawCircle(double centerX, double centerY, double radius) {
            System.out.printf(
                    "RASTER: circle center=(%d,%d) radius=%d px%n",
                    toPixel(centerX), toPixel(centerY), toPixel(radius));
        }

        @Override
        public void drawRectangle(double x, double y, double width, double height) {
            System.out.printf(
                    "RASTER: rectangle origin=(%d,%d) size=%dx%d px%n",
                    toPixel(x), toPixel(y), toPixel(width), toPixel(height));
        }
    }

    public static void main(String[] args) {
        Renderer vector = new VectorRenderer();
        Renderer raster = new RasterRenderer(2.0);

        Shape vectorCircle = new Circle(vector, 10, 12, 5);
        Shape vectorRectangle = new Rectangle(vector, 2, 3, 8, 4);
        Shape rasterCircle = new Circle(raster, 10, 12, 5);
        Shape rasterRectangle = new Rectangle(raster, 2, 3, 8, 4);

        vectorCircle.draw();
        vectorRectangle.draw();
        rasterCircle.draw();
        rasterRectangle.draw();
    }
}
```

The illustrative output looks like:

```text
SVG: <circle cx="10.0" cy="12.0" r="5.0"/>
SVG: <rect x="2.0" y="3.0" width="8.0" height="4.0"/>
RASTER: circle center=(20,24) radius=10 px
RASTER: rectangle origin=(4,6) size=16x8 px
```

`Circle` always calls `drawCircle`; `Rectangle` always calls `drawRectangle`. Neither changes when the backend changes. `RasterRenderer` applies its pixel scale, while `VectorRenderer` emits SVG commands. Unit conversion lives inside the Concrete Implementor.

## Why Not Put Backend Code Inside Shape Classes?

If `Circle.draw()` checked `renderer instanceof VectorRenderer` and emitted SVG, or checked `RasterRenderer` to call pixel APIs, `Circle` would know about concrete backends. Every new backend would force shape classes to add conditional branches.

The Bridge design keeps calls going through the interface:

```java
// Inside Circle:
renderer().drawCircle(centerX, centerY, radius);
```

There is no branching by renderer type. The object passed into the constructor decides how execution happens. This also makes it easy to test `Circle` using a fake renderer without generating real SVG or bitmaps.

## Choosing the Abstraction Level for Primitive Operations

`drawCircle` and `drawRectangle` are shape-level operations. They are convenient when the shape set is relatively stable and each backend can render each type directly. However, choosing the primitive level affects extensibility.

| Design Approach | Contract Example | Pros | Trade-offs |
|---|---|---|---|
| Shape-level primitives | `drawCircle`, `drawRectangle` | Easy to understand, clear parameters, backend can optimize each shape specifically. | Adding a new shape usually requires adding a method to every renderer. |
| Lower-level geometric primitives | `moveTo`, `lineTo`, `arcTo`, `closePath`, `fill` | Backends need a shared set of geometric operations; many shapes can be built from them. | Logic to convert shapes into paths can be complex and duplicated across shape classes. |
| General path | `drawPath(Path path)` | The contract can serve many shapes and curves. | Requires a stable `Path` model independent of backend APIs. |

For requirements with only `Circle` and `Rectangle`, two shape-level methods create a direct and easy-to-learn contract. If a system has hundreds of shape types changing frequently, a contract based on `Path` or general geometric operations may fit better.

Avoid creating a generic method like `draw(Object shape)` and letting renderers check `instanceof Circle` or `instanceof Rectangle`. That shifts shape-type branching down to the backend, forcing every renderer to know the Abstraction hierarchy and still requiring edits to renderers whenever a shape is added.

## When Adding Shapes or Backends

With the current shape-based contract:

- **Adding a backend:** create a new class implementing `Renderer` and implement both `drawCircle` and `drawRectangle`. Shape classes do not need edits.
- **Adding a shape:** create a new subclass of `Shape` and call the corresponding operation. If the contract needs a new operation, update the `Renderer` interface and all Concrete Implementors.
- **Adding a shape variant:** if it only has specific data or business rules, create an appropriate Refined Abstraction; do not create a class for each backend combination.

| Shape | Vector | Raster |
|---|---|---|
| Circle | `Circle` + `VectorRenderer` | `Circle` + `RasterRenderer` |
| Rectangle | `Rectangle` + `VectorRenderer` | `Rectangle` + `RasterRenderer` |

We have four object combinations yet only need two shape classes and two renderer classes. When adding `SvgRenderer` or `CanvasRenderer`, we only add a Concrete Implementor. When adding `Triangle`, we add a shape class and extend the contract according to the chosen primitive level.

## Testing the Contract and Delegation

A `RecordingRenderer` can record operations and arguments to verify that shapes call the right primitive. This tests Abstraction behavior without depending on real backend output.

```java
static final class RecordingRenderer implements Renderer {
    String operation;
    double[] arguments;

    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        operation = "circle";
        arguments = new double[] {centerX, centerY, radius};
    }

    @Override
    public void drawRectangle(double x, double y, double width, double height) {
        operation = "rectangle";
        arguments = new double[] {x, y, width, height};
    }
}

static void verifyCircleDelegation() {
    RecordingRenderer renderer = new RecordingRenderer();
    Shape circle = new Circle(renderer, 4, 6, 3);
    circle.draw();

    if (!"circle".equals(renderer.operation)
            || renderer.arguments[0] != 4
            || renderer.arguments[1] != 6
            || renderer.arguments[2] != 3) {
        throw new AssertionError("Circle did not delegate the expected geometry");
    }
}
```

In addition to delegation tests, each Concrete Implementor needs coordinate and dimension contract tests. Given the same logical input, backends must represent the same geometry even though they store or emit commands differently. For example, if `RasterRenderer` uses a `pixelsPerUnit` factor, tests must verify that unit conversion is applied consistently to both position and size.

Cases to test include:

- Zero or negative radius, width, and height are rejected in the shape classes.
- `NaN` or infinite coordinates are rejected.
- `Circle.draw()` correctly calls `drawCircle` with the stored center and radius.
- `Rectangle.draw()` correctly calls `drawRectangle` with the stored origin and dimensions.
- A new renderer can be used with both shapes without modifying their code.

## Common Design Mistakes

- **Letting shapes call backend APIs directly:** `Circle` depends directly on SVG, Java2D, or Canvas and is no longer independent.
- **Using an overly vague interface:** `draw(Object)` forces renderers to probe types and know concrete shape classes.
- **Not specifying a coordinate system:** backends interpret origin, axis direction, or units differently, causing inconsistent positions and sizes for the same shape.
- **Putting too many backend details into the contract:** parameters like `SvgElement` or `BufferedImage` tie the interface to a single platform.
- **Choosing an unsuitable primitive level:** primitives that are too high-level prevent backends from controlling rendering; primitives that are too low-level force the Abstraction to coordinate unnecessary geometric commands.
- **Forgetting to update all renderers when extending a mandatory contract:** a Concrete Implementor that does not properly support a primitive breaks substitutability.

## Takeaways

To make `Circle` and `Rectangle` work with multiple backends, have `Shape` hold a `Renderer` and delegate through primitive operations with clear semantics such as `drawCircle` and `drawRectangle`. The contract must agree on how coordinates, dimensions, and invalid inputs are interpreted. Each Concrete Implementor converts logical parameters into backend-specific commands. When choosing the primitive level, balance the directness of shape-level operations against the reusability of general geometric primitives.
