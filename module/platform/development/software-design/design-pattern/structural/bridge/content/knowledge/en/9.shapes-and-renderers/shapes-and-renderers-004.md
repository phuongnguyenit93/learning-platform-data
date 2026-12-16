# Implementing VectorRenderer and RasterRenderer Under the Same Contract

## Learning Objectives

After this lesson, you can:

- Identify the two dimensions of variation in the geometry example: shape type and rendering approach.
- Design a shared `Renderer` contract for multiple renderers.
- Implement `VectorRenderer` and `RasterRenderer` with the same operation signatures and semantics.
- Pair `Circle` or `Rectangle` with each renderer using composition.
- Explain how to add new shapes or new renderers without creating a class for each combination.

## Problem: Geometry and Rendering Are Two Different Dimensions

A graphics application may support multiple shape types such as circles, rectangles, and triangles, while rendering them in multiple ways such as vector, raster, SVG, or a device command format. These are two independent dimensions of variation:

- **Abstraction dimension:** which shape needs to be described and what geometric properties does it have?
- **Implementation dimension:** how is that shape converted into concrete output?

If the two dimensions are combined with inheritance, we can end up creating `VectorCircle`, `RasterCircle`, `VectorRectangle`, `RasterRectangle`, and keep multiplying classes when adding shapes or renderers. Bridge separates them into two distinct hierarchies. Shape classes hold geometry-level data and behavior; renderers perform rendering operations through a shared contract.

## The Renderer Contract

In this example, `Renderer` defines two foundational operations: drawing a circle and drawing a rectangle. All implementations must interpret the same logical coordinate units and the same valid value ranges. Specifically, circle radius is greater than 0 and does not exceed 10; rectangle width and height are greater than 0 and do not exceed 20. The operations return a string representing the rendered shape.

| Component | Responsibility |
|---|---|
| `Shape` | Abstraction: holds a `Renderer` reference and provides the `draw()` API for clients. |
| `Circle`, `Rectangle` | Refined Abstraction: holds geometric data and calls the corresponding renderer operation. |
| `Renderer` | Implementor: contract for geometric rendering operations. |
| `VectorRenderer` | Concrete Implementor: represents shapes as SVG vector output. |
| `RasterRenderer` | Concrete Implementor: rasterizes shapes onto a character grid to illustrate pixel-style output. |

Both renderers must preserve the same geometric semantics: the same input radius or dimensions represent the same logical shape. Output encoding may differ. `VectorRenderer` generates SVG elements that can scale without depending on a pixel grid; `RasterRenderer` marks grid cells lying inside the geometric region.

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw() String
    }
    class Circle {
        -double radius
        +draw() String
    }
    class Rectangle {
        -double width
        -double height
        +draw() String
    }
    class Renderer {
        <<interface>>
        +drawCircle(radius) String
        +drawRectangle(width, height) String
    }
    class VectorRenderer
    class RasterRenderer
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape o--> Renderer
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

The composition relationship between `Shape` and `Renderer` is the bridge connecting the two hierarchies. `Circle` does not need to know whether it is using SVG or raster; it simply asks the renderer to draw a circle with its stored radius.

## Java Implementation

The example below uses standard Java with no external graphics libraries. The raster renderer builds a grid of `#` and space characters to represent filled cells. This illustrates a rasterization algorithm in a lesson; a real graphics application could replace the character grid with a `BufferedImage`, pixel buffer, or graphics surface.

```java
import java.util.Locale;
import java.util.Objects;

// Implementor: shared contract for all rendering approaches.
interface Renderer {
    /**
     * Draws a circle with radius in the range (0, 10].
     * The circle center lies at the center of the logical canvas.
     */
    String drawCircle(double radius);

    /**
     * Draws a rectangle with width and height in the range (0, 20].
     * The shape is centered on the logical canvas.
     */
    String drawRectangle(double width, double height);
}

// Shared domain validation so renderers follow the same contract.
final class ShapeDimensions {
    private ShapeDimensions() {}

    static double radius(double radius) {
        if (!Double.isFinite(radius) || radius <= 0 || radius > 10) {
            throw new IllegalArgumentException("radius must be in (0, 10]");
        }
        return radius;
    }

    static double dimension(double value, String name) {
        if (!Double.isFinite(value) || value <= 0 || value > 20) {
            throw new IllegalArgumentException(name + " must be in (0, 20]");
        }
        return value;
    }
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

// Refined Abstraction: describes a circle and delegates rendering.
final class Circle extends Shape {
    private final double radius;

    Circle(double radius, Renderer renderer) {
        super(renderer);
        this.radius = ShapeDimensions.radius(radius);
    }

    @Override
    public String draw() {
        return renderer().drawCircle(radius);
    }
}

// Refined Abstraction: describes a rectangle and delegates rendering.
final class Rectangle extends Shape {
    private final double width;
    private final double height;

    Rectangle(double width, double height, Renderer renderer) {
        super(renderer);
        this.width = ShapeDimensions.dimension(width, "width");
        this.height = ShapeDimensions.dimension(height, "height");
    }

    @Override
    public String draw() {
        return renderer().drawRectangle(width, height);
    }
}

// Concrete Implementor: produces SVG vector output.
final class VectorRenderer implements Renderer {
    private static final String SVG_START =
            "<svg xmlns=\"http://www.w3.org/2000/svg\" "
            + "width=\"210\" height=\"210\" viewBox=\"0 0 21 21\">";

    @Override
    public String drawCircle(double radius) {
        ShapeDimensions.radius(radius);
        return SVG_START
                + String.format(Locale.ROOT,
                        "<circle cx=\"10\" cy=\"10\" r=\"%.2f\" "
                                + "fill=\"none\" stroke=\"black\"/>",
                        radius)
                + "</svg>";
    }

    @Override
    public String drawRectangle(double width, double height) {
        ShapeDimensions.dimension(width, "width");
        ShapeDimensions.dimension(height, "height");
        double x = (21 - width) / 2;
        double y = (21 - height) / 2;
        return SVG_START
                + String.format(Locale.ROOT,
                        "<rect x=\"%.2f\" y=\"%.2f\" "
                                + "width=\"%.2f\" height=\"%.2f\" "
                                + "fill=\"none\" stroke=\"black\"/>",
                        x, y, width, height)
                + "</svg>";
    }
}

// Concrete Implementor: fills grid cells to illustrate raster output.
final class RasterRenderer implements Renderer {
    private static final int SIZE = 21;
    private static final double CENTER = 10;

    @Override
    public String drawCircle(double radius) {
        ShapeDimensions.radius(radius);
        char[][] pixels = blankCanvas();

        for (int row = 0; row < SIZE; row++) {
            for (int col = 0; col < SIZE; col++) {
                double dx = col - CENTER;
                double dy = row - CENTER;
                if (Math.hypot(dx, dy) <= radius) {
                    pixels[row][col] = '#';
                }
            }
        }
        return toText(pixels);
    }

    @Override
    public String drawRectangle(double width, double height) {
        ShapeDimensions.dimension(width, "width");
        ShapeDimensions.dimension(height, "height");
        char[][] pixels = blankCanvas();

        for (int row = 0; row < SIZE; row++) {
            for (int col = 0; col < SIZE; col++) {
                double dx = Math.abs(col - CENTER);
                double dy = Math.abs(row - CENTER);
                if (dx <= width / 2 && dy <= height / 2) {
                    pixels[row][col] = '#';
                }
            }
        }
        return toText(pixels);
    }

    private char[][] blankCanvas() {
        char[][] pixels = new char[SIZE][SIZE];
        for (int row = 0; row < SIZE; row++) {
            java.util.Arrays.fill(pixels[row], ' ');
        }
        return pixels;
    }

    private String toText(char[][] pixels) {
        StringBuilder output = new StringBuilder();
        for (char[] row : pixels) {
            output.append(row).append(System.lineSeparator());
        }
        return output.toString();
    }
}

public class BridgeRendererDemo {
    public static void main(String[] args) {
        Shape vectorCircle = new Circle(5, new VectorRenderer());
        Shape rasterCircle = new Circle(5, new RasterRenderer());
        Shape vectorRectangle = new Rectangle(12, 6, new VectorRenderer());
        Shape rasterRectangle = new Rectangle(12, 6, new RasterRenderer());

        System.out.println("Vector circle:");
        System.out.println(vectorCircle.draw());

        System.out.println("Raster circle:");
        System.out.println(rasterCircle.draw());

        System.out.println("Vector rectangle:");
        System.out.println(vectorRectangle.draw());

        System.out.println("Raster rectangle:");
        System.out.println(rasterRectangle.draw());
    }
}
```

### Reading the Output and Identifying Roles

In the code:

- `Shape` is the Abstraction. It holds `Renderer` and exposes `draw()`.
- `Circle` and `Rectangle` are Refined Abstractions. Each class holds its own geometric data and calls the right renderer operation.
- `Renderer` is the Implementor. Its two methods describe the same geometric contract.
- `VectorRenderer` is a Concrete Implementor generating SVG documents.
- `RasterRenderer` is a Concrete Implementor generating a character grid representing a raster image.

Examples `new Circle(5, new VectorRenderer())` and `new Circle(5, new RasterRenderer())` show that the same shape type can combine with two implementations. Similarly, one renderer can be paired with multiple shape types. The client only calls `draw()` and processes the returned string according to the application context.

## Rendering Flow Across the Bridge

```mermaid
sequenceDiagram
    actor Client
    participant Shape as Circle
    participant Contract as Renderer
    participant Backend as RasterRenderer
    Client->>Shape: draw()
    Shape->>Contract: drawCircle(radius)
    Contract->>Backend: dispatch drawCircle(radius)
    Backend->>Backend: create canvas and fill cells
    Backend-->>Shape: raster string
    Shape-->>Client: draw() result
```

During this process, `Circle` only passes the radius. It does not compute individual pixels itself and does not know whether the renderer uses a character array, `BufferedImage`, or a vector library. Conversely, `RasterRenderer` does not need to know which business state the client is using the circle to represent; it only executes the requested geometric operation.

## Why Does Sharing a Contract Enable Swapping Renderers?

A shared contract allows the Abstraction to rely on stable operations. `Circle` always calls `drawCircle(radius)` and `Rectangle` always calls `drawRectangle(width, height)`. Every renderer must accept the same data range and represent the same geometry in a manner suitable for its format.

When replacing `VectorRenderer` with `RasterRenderer`, the shape classes do not need modification. The difference lies only in the object passed into the constructor:

```java
Renderer renderer = new VectorRenderer();
Shape circle = new Circle(5, renderer);
System.out.println(circle.draw());

renderer = new RasterRenderer();
Shape sameKindOfCircle = new Circle(5, renderer);
System.out.println(sameKindOfCircle.draw());
```

Both `Circle` objects have the same data and the same abstraction-level behavior; how the output is represented is decided by the renderer. If you need to swap the renderer on an existing object, the design can provide a controlled replacement method. In that case, you must determine whether the renderer holds state or resources that need to be transferred. With stateless renderers, creating a new Shape is usually simpler and more predictable.

## Extending Both Dimensions Independently

Suppose `Triangle` needs to be added. We add a Refined Abstraction and extend the `Renderer` contract with a triangle operation if all renderers must support this shape. Each Concrete Implementor needs to implement the new operation. Conversely, when adding a new renderer and the contract is already sufficient, only a new Concrete Implementor needs to be created.

| Change Need | Part Typically Added or Edited |
|---|---|
| Add a circle with different business rules | A new Refined Abstraction or a variant of `Circle` |
| Add a triangle and all renderers must support it | `Triangle`, the corresponding method in `Renderer`, and implementations in each renderer |
| Add a new renderer supporting all current shapes | A new Concrete Implementor |
| Improve rasterization algorithm | `RasterRenderer` |
| Change how SVG is generated | `VectorRenderer` |

One limitation to keep in mind is that adding a method to `Renderer` may force all existing Concrete Implementors to update. If some renderers do not have the capability to execute the new operation, consider separate capabilities or splitting contracts by functional group. Do not create a default method that pretends to succeed while failing to produce valid output.

## Comparing Class Counts When Using Bridge

Suppose there are `M` shape types and `N` renderers. If one class is created for each combination, the number of combined classes can reach `M × N`. With Bridge, we have roughly `M + N` variant classes, plus the two shared types: Abstraction and Implementor.

For example, with 3 shape types and 2 renderers:

| Organization Approach | Classes Needed |
|---|---:|
| Combination classes per pair | 3 × 2 = 6 |
| Bridge, counting only variant classes | 3 + 2 = 5 |
| Bridge, including the two base types | 3 + 2 + 2 = 7 |

With small numbers of variants, the type count of Bridge may not be smaller than simple pairwise combinations. The benefit emerges when each dimension can evolve independently: adding a shape does not require rewriting each renderer, and adding a renderer does not require recreating every shape class. Reducing class counts does not eliminate the need to test supported compatibility pairs.

## Testing the Two Independent Hierarchies

Bridge can be tested at three levels:

1. **Geometry tests:** verify `Circle` passes the right radius and `Rectangle` passes the right width and height to the renderer. Use a fake renderer that records parameters to avoid depending on output formats.
2. **Individual renderer tests:** verify `VectorRenderer` generates valid SVG and `RasterRenderer` fills the right cells according to geometric rules.
3. **Combination tests:** pair each shape with each supported renderer to verify the same contract works end-to-end.

Include boundary cases for radius and dimensions, such as minimum valid value, maximum value, 0, negative numbers, `NaN`, and infinity. Both renderers must reject data outside the contract domain in the same way. Output tests should not expect SVG and raster to produce the exact same string; they should verify the same geometric meaning according to the characteristics of each format.

## Common Design Mistakes

- **Creating a class per combination:** `VectorCircle`, `RasterCircle`, `VectorRectangle`, `RasterRectangle` merge two dimensions of variation into one inheritance hierarchy.
- **Letting Shape build output formats itself:** if `Circle` concatenates SVG strings or manipulates pixels directly, it already depends on a backend.
- **Letting Renderer decide business shape types:** if the renderer has methods like `drawWarningCircle` or `drawSuccessRectangle`, abstraction-dimension logic gets duplicated across backends.
- **Inconsistent contracts:** if one renderer interprets radius in pixels and another interprets it in different units without defining conversion, the same Shape can produce results that are hard to compare.
- **Extending interfaces arbitrarily:** adding operations without assessing every renderer's capabilities can make the contract hard to implement or force some classes to fake support.

## Takeaways

`Shape` and its subclasses describe geometry on the abstraction side; `Renderer` and its implementations describe rendering on the implementation side. `VectorRenderer` and `RasterRenderer` obey the same contract so a shape can use any compatible renderer through composition. Bridge keeps the two dimensions of variation independent, reduces the need to create classes for every combination, and makes it easier to extend shapes or rendering approaches without forcing the other dimension to change along.
