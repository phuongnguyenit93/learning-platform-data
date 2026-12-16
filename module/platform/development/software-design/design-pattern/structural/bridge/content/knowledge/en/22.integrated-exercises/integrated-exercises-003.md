# Exercise on Implementing a Shape Drawing System with Two Shapes and Two Renderers

This hands-on exercise implements Bridge from scratch in Java. We build a system with two shape types (`Circle`, `Rectangle`) and two rendering backends (`VectorRenderer`, `RasterRenderer`). Each shape receives a renderer via its constructor, holds a reference to the `Renderer` interface, and delegates drawing operations to the selected implementation.

The goal is to produce all four combinations without creating four combined classes such as `VectorCircle`, `RasterCircle`, `VectorRectangle`, and `RasterRectangle`. The exercise brings together the skills of the Bridge module: separating two dimensions of variation, using composition, selecting implementations at the composition root, checking compatibility, testing behavior, and evaluating the cost of the design.

## 1. Context and requirements

A small graphics application needs to display circles and rectangles. The application has two backends:

- **Vector:** creates SVG elements to represent geometry in vector form.
- **Raster:** draws onto a simple character canvas, where each cell represents an illustrative pixel.

Shape types and renderers have different reasons to change. When adding a shape type, we want to keep existing renderers if they satisfy the contract. When adding a renderer, we want to reuse existing shapes without modifying the shape classes.

Functional requirements:

1. Provide a `Renderer` interface with operations to draw a circle and a rectangle.
2. Provide a `Shape` abstraction holding `Renderer` via composition.
3. Provide two refined abstractions: `Circle` and `Rectangle`.
4. Provide two concrete implementors: `VectorRenderer` and `RasterRenderer`.
5. Shape constructors accept a renderer and reject null dependencies.
6. Shapes validate coordinates and dimensions.
7. Clients can construct all four shape–renderer pairs.
8. There are no `if/else` branches checking renderer types inside `Shape`, `Circle`, or `Rectangle`.

## 2. Analyzing Bridge roles

Before writing code, identify the two dimensions of variation and the responsibility of each role:

| Role | Component | Responsibility |
|---|---|---|
| Client / composition root | `DrawingDemo` | Creates renderers, creates shapes, and chooses the pairing |
| Abstraction | `Shape` | Holds `Renderer` and declares the `draw()` behavior |
| RefinedAbstraction | `Circle`, `Rectangle` | Holds geometric data and delegates the corresponding operation |
| Implementor | `Renderer` | Declares primitive rendering operations |
| ConcreteImplementor | `VectorRenderer`, `RasterRenderer` | Implements vector or raster representation |

Structural diagram:

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw() void
    }
    class Circle {
        -double centerX
        -double centerY
        -double radius
        +draw() void
    }
    class Rectangle {
        -double x
        -double y
        -double width
        -double height
        +draw() void
    }
    class Renderer {
        <<interface>>
        +drawCircle(x, y, radius) void
        +drawRectangle(x, y, width, height) void
    }
    class VectorRenderer
    class RasterRenderer

    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer : composition
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

`Shape` does not know whether it is using SVG or a raster canvas. `Renderer` likewise does not know which concrete abstraction type the client is using. The two hierarchies are connected through an interface and composition.

## 3. Step-by-step exercise

Complete the following steps before looking at the sample solution in the next section.

### Step 1 — Declare the Implementor

Create the `Renderer` interface with two methods:

```java
void drawCircle(double centerX, double centerY, double radius);
void drawRectangle(double x, double y, double width, double height);
```

Parameters must be neutral geometric data. Do not pass `Circle` or `Rectangle` into the renderer, because doing so would make the implementor depend back on the abstraction.

### Step 2 — Create the Abstraction

Create the abstract class `Shape` with:

- A `private final Renderer renderer` field.
- A constructor accepting `Renderer` and validating against null.
- A protected `renderer()` method so subclasses can use the dependency.
- A `public abstract void draw()` method.

Do not instantiate a concrete renderer inside `Shape`.

### Step 3 — Create the two shapes

`Circle` stores center coordinates and radius; `Rectangle` stores position, width, and height. Constructors must validate finite values and positive dimensions. The `draw()` method simply calls the matching operation on `renderer()`.

### Step 4 — Create the two renderers

- `VectorRenderer` produces SVG `<circle>` and `<rect>` elements.
- `RasterRenderer` draws `*` characters for circles and `#` characters for rectangles onto a fixed-size character canvas.

### Step 5 — Wire all four combinations

Create a vector circle, a vector rectangle, a raster circle, and a raster rectangle. Call `draw()` on all four and observe the output.

### Step 6 — Write tests

Verify that shapes invoke the right renderer operation, both renderers support both shape types, and invalid geometric data is rejected.

## 4. Complete Java sample solution

Place the code in a single file `DrawingDemo.java`. The example requires Java 11 or newer and uses only the standard library.

### 4.1. Implementor interface and Abstraction

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

interface Renderer {
    void drawCircle(double centerX, double centerY, double radius);

    void drawRectangle(double x, double y, double width, double height);
}

abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract void draw();
}
```

`renderer` is `final`, so the dependency is fixed when the shape is created. The client is responsible for choosing the implementation at wiring time. `Shape` knows only the `Renderer` interface, so it does not need to change when new renderers arrive.

### 4.2. Two RefinedAbstractions

```java
final class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;

    Circle(Renderer renderer, double centerX, double centerY, double radius) {
        super(renderer);
        if (!Double.isFinite(centerX) || !Double.isFinite(centerY)) {
            throw new IllegalArgumentException("Circle coordinates must be finite");
        }
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException("Radius must be positive and finite");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.radius = radius;
    }

    @Override
    public void draw() {
        renderer().drawCircle(centerX, centerY, radius);
    }
}

final class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(Renderer renderer, double x, double y,
              double width, double height) {
        super(renderer);
        if (!Double.isFinite(x) || !Double.isFinite(y)) {
            throw new IllegalArgumentException("Rectangle coordinates must be finite");
        }
        if (!Double.isFinite(width) || !Double.isFinite(height)
                || width <= 0 || height <= 0) {
            throw new IllegalArgumentException(
                    "Rectangle dimensions must be positive and finite");
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public void draw() {
        renderer().drawRectangle(x, y, width, height);
    }
}
```

The two classes only hold geometric data and invoke the right contract method. They have no knowledge of concrete renderers and contain neither raster algorithms nor SVG syntax.

### 4.3. VectorRenderer producing SVG

```java
final class VectorRenderer implements Renderer {
    private final int canvasWidth;
    private final int canvasHeight;
    private final StringBuilder elements = new StringBuilder();

    VectorRenderer(int canvasWidth, int canvasHeight) {
        if (canvasWidth <= 0 || canvasHeight <= 0) {
            throw new IllegalArgumentException("Canvas dimensions must be positive");
        }
        this.canvasWidth = canvasWidth;
        this.canvasHeight = canvasHeight;
    }

    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        elements.append(String.format(Locale.ROOT,
                "  <circle cx=\"%.2f\" cy=\"%.2f\" r=\"%.2f\" />%n",
                centerX, centerY, radius));
    }

    @Override
    public void drawRectangle(double x, double y, double width, double height) {
        elements.append(String.format(Locale.ROOT,
                "  <rect x=\"%.2f\" y=\"%.2f\" width=\"%.2f\" height=\"%.2f\" />%n",
                x, y, width, height));
    }

    String toSvg() {
        return String.format(Locale.ROOT,
                "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"%d\" height=\"%d\">%n%s</svg>%n",
                canvasWidth, canvasHeight, elements);
    }
}
```

`VectorRenderer` converts geometric parameters into SVG elements. It only receives coordinates and dimensions, without needing to know whether the call came from a specific `Circle` or `Rectangle`. In a real application, color, stroke, transform, or writing SVG to a file could be added.

### 4.4. RasterRenderer producing a character canvas

```java
final class RasterRenderer implements Renderer {
    private final int width;
    private final int height;
    private final char[][] pixels;

    RasterRenderer(int width, int height) {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Canvas dimensions must be positive");
        }
        this.width = width;
        this.height = height;
        this.pixels = new char[height][width];
        clear();
    }

    private void clear() {
        for (int y = 0; y < height; y++) {
            for (int x = 0; x < width; x++) {
                pixels[y][x] = ' ';
            }
        }
    }

    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        double radiusSquared = radius * radius;
        for (int y = 0; y < height; y++) {
            for (int x = 0; x < width; x++) {
                double dx = x + 0.5 - centerX;
                double dy = y + 0.5 - centerY;
                if (dx * dx + dy * dy <= radiusSquared) {
                    pixels[y][x] = '*';
                }
            }
        }
    }

    @Override
    public void drawRectangle(double x, double y, double rectangleWidth,
                              double rectangleHeight) {
        double right = x + rectangleWidth;
        double bottom = y + rectangleHeight;
        for (int row = 0; row < height; row++) {
            for (int column = 0; column < width; column++) {
                double pixelX = column + 0.5;
                double pixelY = row + 0.5;
                if (pixelX >= x && pixelX < right
                        && pixelY >= y && pixelY < bottom) {
                    pixels[row][column] = '#';
                }
            }
        }
    }

    String toText() {
        StringBuilder result = new StringBuilder();
        for (int y = 0; y < height; y++) {
            result.append(pixels[y]).append(System.lineSeparator());
        }
        return result.toString();
    }
}
```

The raster renderer iterates over canvas cells and decides which cells belong to the shape. The center of each pixel is taken as `(column + 0.5, row + 0.5)`. Coordinates outside the canvas are automatically ignored because the loops only traverse the canvas bounds. This is a minimal rasterizer for the exercise; real graphics algorithms may use scan conversion, anti-aliasing, or GPU libraries.

### 4.5. Composition root creating all four combinations

```java
public class DrawingDemo {
    public static void main(String[] args) {
        VectorRenderer vector = new VectorRenderer(20, 10);
        RasterRenderer raster = new RasterRenderer(20, 10);

        List<Shape> shapes = List.of(
                new Circle(vector, 4, 4, 2),
                new Rectangle(vector, 10, 1, 6, 4),
                new Circle(raster, 4, 4, 2),
                new Rectangle(raster, 10, 1, 6, 4)
        );

        shapes.forEach(Shape::draw);

        System.out.println("--- SVG output ---");
        System.out.println(vector.toSvg());

        System.out.println("--- Raster output ---");
        System.out.print(raster.toText());
    }
}
```

The composition root creates the renderers first and passes the appropriate instance into each shape's constructor. `List<Shape>` only needs to know the abstraction; when `draw()` is called, Java polymorphism invokes the method on the renderer attached to each shape.

## 5. Combination matrix and expected output

With two shape types and two renderers, the matrix contains four combinations:

| Abstraction | Vector renderer | Raster renderer |
|---|---|---|
| `Circle` | SVG `<circle>` | `*` cells on canvas |
| `Rectangle` | SVG `<rect>` | `#` cells on canvas |

The SVG output looks like:

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="20" height="10">
  <circle cx="4.00" cy="4.00" r="2.00" />
  <rect x="10.00" y="1.00" width="6.00" height="4.00" />
</svg>
```

The raster output is a character canvas. Exact position and shape depend on the pixel-center rule in the renderer; both `*` and `#` should appear in the output:

```text
          ######
   **     ######
  ****    ######
  ****    ######
   **
```

The illustrative lines omit four trailing blank columns of the canvas for readability; the program still generates a 20-character-wide canvas.

Two renderers can be reused across multiple shapes if their lifecycle and state allow it. In the example, each renderer owns a separate output buffer; two shapes attached to the same renderer write into that same buffer. If an independent canvas is needed per shape or per drawing session, create separate renderers scoped to the resource lifetime.

## 6. Testing delegation with RecordingRenderer

To test `Circle` and `Rectangle`, there is no need to initialize SVG or a canvas. A fake renderer can record the last operation:

```java
final class RecordingRenderer implements Renderer {
    private String operation;
    private double[] values;

    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        operation = "circle";
        values = new double[] {centerX, centerY, radius};
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height) {
        operation = "rectangle";
        values = new double[] {x, y, width, height};
    }

    String operation() {
        return operation;
    }

    double[] values() {
        return values;
    }
}
```

Manual test example:

```java
RecordingRenderer fake = new RecordingRenderer();
Shape circle = new Circle(fake, 3, 4, 2);
circle.draw();

if (!"circle".equals(fake.operation())) {
    throw new AssertionError("Circle must delegate to drawCircle");
}
if (fake.values()[2] != 2) {
    throw new AssertionError("Radius was not forwarded");
}
```

Similar tests can be written for `Rectangle`, verifying parameter order and values. Add tests for constructors rejecting a null renderer, non-positive radius, non-positive dimensions, and non-finite coordinates.

## 7. JUnit 5 example for the four-combination matrix

A parameterized test can run assertions across each supported pair. The example below checks that each shape type can be paired with both renderers and produce the corresponding output.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class DrawingCombinationTest {
    private static Stream<Arguments> supportedPairs() {
        return Stream.of(
                Arguments.of("circle-vector"),
                Arguments.of("rectangle-vector"),
                Arguments.of("circle-raster"),
                Arguments.of("rectangle-raster")
        );
    }

    @ParameterizedTest(name = "supported pair: {0}")
    @MethodSource("supportedPairs")
    void rendersEachSupportedPair(String pair) {
        VectorRenderer vector = new VectorRenderer(20, 10);
        RasterRenderer raster = new RasterRenderer(20, 10);

        switch (pair) {
            case "circle-vector":
                new Circle(vector, 4, 4, 2).draw();
                assertTrue(vector.toSvg().contains("<circle"));
                break;
            case "rectangle-vector":
                new Rectangle(vector, 10, 1, 6, 4).draw();
                assertTrue(vector.toSvg().contains("<rect"));
                break;
            case "circle-raster":
                new Circle(raster, 4, 4, 2).draw();
                assertTrue(raster.toText().contains("*"));
                break;
            case "rectangle-raster":
                new Rectangle(raster, 10, 1, 6, 4).draw();
                assertTrue(raster.toText().contains("#"));
                break;
            default:
                throw new AssertionError("Unknown pair: " + pair);
        }
    }
}
```

In a larger project, replace test strings with an enum or a strongly typed test factory to avoid typos. This test demonstrates coverage of each pair; other tests still need to verify exact coordinates, dimensions, and boundary behavior. Do not merely check that the output contains `*` or `#` if you need to verify the full raster algorithm.

## 8. Post-completion analysis questions

Answer the following questions to check that you understand the structure, not just how to copy the code:

1. Why is `Renderer` the Implementor while `Shape` is the Abstraction?
2. If `Circle` instantiates `new VectorRenderer()` itself, what happens when raster is needed?
3. Why does `Renderer` accept coordinates and dimensions instead of a `Circle` object?
4. When adding `SvgRenderer`, which classes need to be modified and why?
5. When adding `Triangle`, which method needs to be added to `Renderer`? What is the impact on existing ConcreteImplementors?
6. Should all shapes share a single `RasterRenderer`? How does that depend on canvas state and resource lifecycle?
7. If a renderer only supports rectangles, how should that capability be modeled so the interface does not make false promises?
8. When is reducing the class count from `N × M` to near `N + M` insufficient to justify Bridge?

## 9. Extension suggestions

After the four basic combinations work, pick one or more challenges:

- **Add `Triangle`:** extend the renderer contract and update both ConcreteImplementors. Examine whether a fixed geometric contract remains suitable as the number of shape types grows.
- **Add `SvgRenderer`:** implement a third renderer without modifying `Circle` or `Rectangle`.
- **Add a color attribute:** decide whether color belongs to shape data, a render operation parameter, or a neutral style object.
- **Swap renderer at runtime:** design an intentional replacement API or construct new shapes with another renderer; consider buffer state and resources.
- **Compatibility checking:** if a renderer does not support a shape type, use capabilities or specialized interfaces and reject invalid pairs at the composition root.
- **Measure performance:** compare drawing across different canvas sizes; distinguish Bridge's delegation overhead from raster algorithm cost.

Do not cram every feature into the interface just so the exercise has more methods. Every new operation is a commitment for all ConcreteImplementors. If a group of backends has distinct capabilities, consider capability interfaces or separate contracts.

## 10. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| `Shape` instantiates a concrete renderer | Abstraction is locked to one backend | Inject `Renderer` via constructor |
| Field in `Shape` has type `VectorRenderer` | Cannot be replaced with raster or a fake | Use the `Renderer` interface type |
| `Renderer.draw(Circle circle)` | Implementor depends on refined abstraction | Pass neutral geometric data |
| `if (renderer instanceof RasterRenderer)` inside `Circle` | Shape knows backend details | Let polymorphism pick the ConcreteImplementor |
| Dedicated subclass per pair | Class count grows along two dimensions | Use two hierarchies wired via composition |
| Sharing mutable canvas without rules | Shapes can overwrite or mix state | Explicitly define ownership, scope, and synchronization |
| Testing only one renderer | Misses bugs in the remaining combinations | Cover the matrix of supported pairs |

## 11. Completion criteria

- [ ] `Renderer` defines two operations for drawing a circle and a rectangle.
- [ ] `Shape` holds `Renderer` via composition and receives the dependency through its constructor.
- [ ] `Circle` and `Rectangle` manage only geometric data, then delegate the right operation.
- [ ] `VectorRenderer` produces SVG for both shape types.
- [ ] `RasterRenderer` draws both shape types onto a character canvas.
- [ ] Client constructs and runs all four combinations.
- [ ] Constructors reject null dependencies and invalid geometric data.
- [ ] Tests exist for delegation and the combination matrix.
- [ ] There are no concrete type checks in the abstraction or shape classes.
- [ ] A new renderer can be added without modifying existing shape classes.

The exercise is complete when both shape types work with both renderers through the same contract, all four combinations are tested, and the client is responsible for wiring them together. This is the core benefit of Bridge: shapes and rendering mechanisms can be extended independently, while composition connects them without creating a subclass per pair.
