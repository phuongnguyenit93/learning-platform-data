# Analyzing Requirements for Multiple Shape Types and Multiple Rendering Mechanisms

When an application must draw multiple shape types using multiple rendering mechanisms, treat the two groups of changes as two separate dimensions of variation. The shape type describes **what needs to be drawn**; the renderer describes **how that shape is produced on a specific target**. If each shape type is written specifically for each renderer, the number of combined classes grows by the product of the two groups.

The **Bridge** pattern fits when both groups have independent reasons to change and need to be combined with each other. Before creating interfaces or subclasses, requirements must be analyzed to accurately identify the two dimensions, the combinations that actually need to be supported, shared behavior, and the constraints of each rendering mechanism.

## 1. Starting from Application Requirements

Suppose a drawing tool is used in a design application. Users can create circles, rectangles, and triangles. They also need to preview the drawing on screen, export it as SVG to scale without losing sharpness, and generate PNG raster images for sharing.

These requirements contain two groups of choices:

- **Shape types:** circle, rectangle, triangle. Each type has its own geometric data and rules.
- **Rendering mechanisms:** SVG, raster (PNG or bitmap), and potentially PDF or another display surface. Each mechanism has its own way of converting geometry into output.

A circle remains a circle whether it is rendered as SVG or PNG. The renderer does not decide the circle's radius; the circle also does not need to know how to write an SVG XML element or paint pixels into a bitmap.

```mermaid
flowchart LR
    subgraph S[Shape Dimension]
        C[Circle]
        R[Rectangle]
        T[Triangle]
    end
    subgraph B[Renderer Dimension]
        V[SvgRenderer]
        P[RasterRenderer]
        D[PdfRenderer]
    end
    C -. combines with .-> V
    C -. combines with .-> P
    R -. combines with .-> V
    R -. combines with .-> P
    T -. combines with .-> D
```

The diagram illustrates two dimensions that can be combined. Not every combination necessarily has to be used in every session, but the design needs to allow the combinations that product requirements expect to support.

## 2. Clarifying Requirement Questions

Do not conclude that Bridge is needed simply because the requirements document mentions multiple shapes and multiple renderers. Ask specifically about how each group is used and changed.

### Which shape types do users need?

List the shape types along with the data needed to describe them:

| Shape Type | Minimum Geometric Data | Rules to Enforce |
|---|---|---|
| Circle | Center `(x, y)`, radius `r` | Positive radius; boundary and center define the shape. |
| Rectangle | Origin corner `(x, y)`, width, height | Valid dimensions; consistent origin corner convention. |
| Triangle | Three vertices or a side-and-angle model | Three points must form a valid triangle. |

Rules on dimensions, coordinates, measurement units, and validity belong to the geometric model or business domain. Do not place these rules into the SVG renderer just because the first renderer implemented happens to be SVG.

### Which rendering mechanisms do users need?

Each renderer needs to produce its output type and meet its own constraints:

| Renderer | Output | Characteristics to Clarify |
|---|---|---|
| SVG | Vector document | Coordinate system, viewBox dimensions, SVG elements, colors, and content escaping. |
| Raster | Bitmap such as PNG | Pixel width/height, DPI, anti-aliasing, image background, and memory. |
| PDF | Paged document | Page size, margins, coordinate system, pagination, and font embedding. |

Determine whether the renderer runs on the client or server, writes to a file or returns in-memory data, needs to support transparent backgrounds, and who is responsible for closing resources.

### Do the two groups need to be combined independently?

Several questions help determine this:

1. When adding a triangle, do existing renderers need to be modified solely because a new shape type appeared?
2. When adding a PDF renderer, do the circle and rectangle classes need to be modified?
3. Can users select a renderer at runtime or change renderers depending on the environment?
4. Can a single shape type be exported through multiple renderers within the same workflow?
5. Do shape types and renderers have different change roadmaps or owning teams?

If the answers show that both dimensions need to evolve independently, Bridge is a suitable candidate. If there is only one fixed renderer and no expansion is expected, adding another hierarchy may bring no benefit.

## 3. Listing the Combination Matrix and Estimating Inheritance Cost

Suppose current requirements have three shape types and three renderers. The possible combinations are:

| Shape Type | SVG | Raster | PDF |
|---|---|---|---|
| Circle | Circle + SVG | Circle + Raster | Circle + PDF |
| Rectangle | Rectangle + SVG | Rectangle + Raster | Rectangle + PDF |
| Triangle | Triangle + SVG | Triangle + Raster | Triangle + PDF |

If one class is used per combination, the system may end up with classes like `SvgCircle`, `RasterCircle`, `PdfCircle`, `SvgRectangle`, and keep growing. With `m` shape types and `n` renderers, the number of combined classes can reach `m × n`.

When using Bridge, we keep variations on each side: shape classes and renderer classes. Objects are composed together when needed. If `Hexagon` is added, only the corresponding shape variant needs to be added when the renderer contract supports it. If `WebGlRenderer` is added, we have a new concrete implementor and can use it with existing abstractions.

Bridge does not make the number of paired combinations disappear. It avoids having to define a separate class for each pair. If product requirements only use a few fixed pairs, compare the structural cost of Bridge against direct implementation; do not apply the pattern merely because an `m × n` multiplication appears on paper.

## 4. Defining Responsibilities Before Designing Interfaces

Good requirements analysis needs to identify which data and behavior belong to each dimension.

| Responsibility | Appropriate Side | Example |
|---|---|---|
| Store coordinates and dimensions of the shape | Shape / abstraction | `Circle` holds center and radius. |
| Validate radius or valid dimensions | Shape / geometry domain | Reject negative radius. |
| Decide which shapes are drawn and in what order | Scene or higher-level abstraction | Draw background first, foreground shapes later. |
| Convert geometry into SVG elements | SVG renderer | Create `<circle>` or `<rect>`. |
| Compute pixel positions and paint colors onto bitmap | Raster renderer | Convert coordinate units to pixels. |
| Split content into pages and embed fonts | PDF renderer | Create pages and write vector paths to PDF. |

Some attributes such as color, stroke width, opacity, or transforms may appear on both sides. Clarify their meaning. Color is a shape attribute if the user selects a color for the shape. Mapping that color to a limited palette or a device-specific color code is the renderer's responsibility.

Similarly, drawing zoom scale may be scene or camera state. Transforming logical coordinates to pixels according to DPI is a detail of the raster renderer. Do not merge those responsibilities into one class simply because both multiply coordinates.

## 5. From Requirements to the Bridge Skeleton

With the requirements above, the roles can be identified as follows:

| Bridge Role | Component in Example | Responsibility |
|---|---|---|
| Abstraction | `Shape` | Holds a renderer and provides the `draw` operation. |
| Refined Abstraction | `Circle`, `Rectangle`, `Triangle` | Stores geometric data and describes the behavior of each shape type. |
| Implementor | `Renderer` | Defines the rendering operations that shapes need. |
| Concrete Implementor | `SvgRenderer`, `RasterRenderer`, `PdfRenderer` | Executes operations according to a specific rendering mechanism. |
| Client | Scene-building or application code | Selects shapes, selects renderers, and combines them. |

The key relationship is that `Shape` holds a `Renderer` through an interface. Shape classes do not instantiate `new SvgRenderer()` or check `instanceof RasterRenderer` to decide how to draw.

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw()
    }
    class Circle {
        -double x
        -double y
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
        +drawCircle(x, y, radius)
        +drawRectangle(x, y, width, height)
    }
    class SvgRenderer
    class RasterRenderer
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer
    Renderer <|.. SvgRenderer
    Renderer <|.. RasterRenderer
```

## 6. Java Example: Combining Shapes and Renderers

When the list of shapes has a known scope and is relatively stable, the implementor can define a dedicated operation for each shape type. The following example focuses on circles and rectangles to illustrate the two dimensions.

```java
interface Renderer {
    void drawCircle(double x, double y, double radius);
    void drawRectangle(double x, double y, double width, double height);
}

final class SvgRenderer implements Renderer {
    @Override
    public void drawCircle(double x, double y, double radius) {
        System.out.printf(
            "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" />%n",
            x, y, radius
        );
    }

    @Override
    public void drawRectangle(double x, double y, double width, double height) {
        System.out.printf(
            "<rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\" />%n",
            x, y, width, height
        );
    }
}

final class RasterRenderer implements Renderer {
    @Override
    public void drawCircle(double x, double y, double radius) {
        System.out.printf(
            "Rasterize circle at (%.1f, %.1f), radius %.1f%n",
            x, y, radius
        );
    }

    @Override
    public void drawRectangle(double x, double y, double width, double height) {
        System.out.printf(
            "Rasterize rectangle at (%.1f, %.1f), size %.1f x %.1f%n",
            x, y, width, height
        );
    }
}

abstract class Shape {
    protected final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
    }

    public abstract void draw();
}

final class Circle extends Shape {
    private final double x;
    private final double y;
    private final double radius;

    Circle(Renderer renderer, double x, double y, double radius) {
        super(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("Radius must be positive");
        }
        this.x = x;
        this.y = y;
        this.radius = radius;
    }

    @Override
    public void draw() {
        renderer.drawCircle(x, y, radius);
    }
}

final class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(Renderer renderer, double x, double y, double width, double height) {
        super(renderer);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Dimensions must be positive");
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public void draw() {
        renderer.drawRectangle(x, y, width, height);
    }
}

public class ShapesAndRenderersDemo {
    public static void main(String[] args) {
        Shape circleAsSvg = new Circle(new SvgRenderer(), 10, 20, 5);
        Shape rectangleAsRaster =
            new Rectangle(new RasterRenderer(), 0, 0, 100, 50);

        circleAsSvg.draw();
        rectangleAsRaster.draw();

        // Same shape type, swapping renderer as needed.
        Shape circleAsRaster = new Circle(new RasterRenderer(), 10, 20, 5);
        circleAsRaster.draw();
    }
}
```

In the illustrative example, `RasterRenderer` logs the operation to show where rasterization occurs. In a real application, this class would delegate to a graphics library to create a bitmap and save a PNG or return an image surface for the UI.

`Circle` validates the radius and holds the geometry. `SvgRenderer` is responsible for generating the SVG element. `RasterRenderer` is responsible for converting geometry into pixels. The client combines the two sides using constructor injection.

## 7. Choosing the Renderer Contract Based on Variation Scope

The interface in the example has two methods, each corresponding to one shape type. This approach is easy to read when the set of shapes is limited and every renderer supports those operations. However, it has a consequence when the shape set expands: adding `Triangle` requires adding `drawTriangle` to `Renderer`, and then updating every concrete renderer.

Before locking in the contract, clarify what extensibility is expected:

| Requirement Situation | Design Direction That May Fit |
|---|---|
| Small, stable list of shapes; every renderer must support every shape | An interface with dedicated operations like `drawCircle` and `drawRectangle` is easy to understand and test. |
| Shapes are frequently added; renderers should process the same neutral geometric model | Consider a path/scene model or a stable set of primitives for renderers to interpret. |
| Each renderer has different capabilities; some do not support certain shapes | Clearly define support requirements, capabilities, or unsupported errors in the contract; do not silently skip shapes. |
| Need to export multiple formats simultaneously from one scene | Allow multiple renderers to read an immutable scene model or produce separate outputs. |

Another approach is to define a neutral geometric model such as `Path`, `Line`, `Curve`, `Fill`, and `Stroke`. Shapes convert their geometry into those primitives; renderers interpret the primitives to produce SVG, bitmaps, or PDF. This can make the renderer contract more stable when many new shapes are added, but increases the complexity of the scene model and primitives.

There is no single contract that fits every system. Choose based on change frequency, expected shape set, degree of difference between renderers, and the need to support combinations.

## 8. Constraints to Specify in Requirements

Two renderers may receive the same geometry yet produce different results if conventions are not defined. Before implementing, agree on the following points:

- **Coordinate system:** where is the origin, which direction does the Y axis increase, and are units pixels or logical units?
- **Precision:** are coordinates rounded, and how many decimal places are kept in SVG or PDF?
- **Output dimensions:** SVG needs `viewBox`; raster needs width, height, and DPI; PDF needs page size.
- **Styling:** are stroke color, fill color, stroke width, opacity, gradients, and fonts shared?
- **Drawing order:** which shape is in the background, and which overlays another? This rule belongs to the scene or drawing model.
- **Clipping and transforms:** are clipping, rotation, scaling, translation, and shape groups supported?
- **Renderer capabilities:** are transparent backgrounds, embedded fonts, gradients, or dashed strokes supported? How are unsupported features handled?
- **Output lifecycle:** does the renderer return a string, byte array, stream, or write to a file? Who owns and closes the stream?
- **Performance:** what are the maximum scene size, raster resolution, export time, and memory limits?

These points should become test requirements or acceptance criteria. If each renderer is left to choose its own conventions, the same scene may render differently than expected.

## 9. Testing Across Both Dimensions and Combinations

Analyzing the combination matrix helps build a testing strategy. There is no need to test every combination with a heavy end-to-end test, but each side and important interactions must be tested.

1. **Geometry tests:** verify radius, dimensions, coordinates, and shape data of each shape class. These tests do not need a real renderer.
2. **Renderer tests:** feed sample geometry into each renderer and verify SVG, bitmap, or PDF output against format criteria.
3. **Delegation tests:** use a fake renderer to verify that `Circle.draw()` sends the right coordinates and radius; verify that `Rectangle.draw()` sends the right dimensions.
4. **Combination tests:** verify meaningful pairs, such as `Circle + SvgRenderer`, `Circle + RasterRenderer`, and `Rectangle + SvgRenderer`.
5. **Boundary tests:** out-of-viewport coordinates, oversized shapes, high image dimensions, unsupported colors, and file write errors.

If a renderer does not support a capability, tests must verify the defined behavior, such as reporting a clear error or applying a documented fallback. A renderer should not skip a shape while the client still receives a success result.

## 10. When Is Bridge the Right Choice?

Bridge is justified when the following conditions appear together:

- There are multiple shape types with distinct behavior or geometric data.
- There are multiple rendering approaches with distinct technologies, protocols, or outputs.
- Both shape types and renderers have the potential to extend independently.
- Many combinations between the two dimensions are valid or likely to appear in the near future.
- A shared renderer contract can adequately describe the operations shapes need.

If the application only has a circle and only exports SVG, a simple class may suffice. If there is only an algorithm selecting a renderer for the same shape, Strategy may fit that responsibility. If an old graphics API needs to be converted to a new renderer interface, Adapter can handle compatibility. Bridge focuses on separating two hierarchies of variation.

## 11. Pre-Coding Analysis Process

When receiving a requirement to "support multiple shape types and multiple rendering mechanisms", follow these steps:

1. Record the use cases: creating shapes, editing, previewing, exporting files, printing, or sending to a service.
2. List the shape types and the geometric data required for each type.
3. List the renderers and the output characteristics, libraries, protocols, or platforms of each type.
4. Build the combination matrix; mark mandatory pairs, optional pairs, and unsupported pairs.
5. Classify responsibilities: geometry and meaning belong to shapes; conversion to output belongs to renderers; ordering and overall layout belong to the scene if needed.
6. Choose the implementor contract based on shape scope and expected extensibility.
7. Define shared conventions such as coordinates, units, styles, drawing order, and error handling.
8. Try adding a new shape and a new renderer on paper. Estimate which classes must be modified before finalizing the structure.
9. Create tests for each side and important combinations.

## 12. Self-Check

**Scenario A:** An application has `Circle`, `Rectangle`, `SvgRenderer`, and `RasterRenderer`. Why not create `SvgCircle`, `RasterCircle`, `SvgRectangle`, and `RasterRectangle`?

**Suggested Answer:** Because each class combines two reasons to change. When adding a shape or renderer, the number of combined classes grows by the product of the two groups. Bridge keeps the two sides separate and pairs them via composition.

**Scenario B:** The renderer decides whether a circle with a negative radius is accepted. Is this assignment reasonable?

**Suggested Answer:** Usually not. Geometric validity should be checked in the shape or geometry domain. The renderer may check its own technical limits such as maximum bitmap size, but should not decide the valid meaning of a shape.

**Scenario C:** The development team adds a new triangle or polygon variant every week, while the set of renderers is stable. Is a `Renderer` interface with `drawCircle`, `drawRectangle`, `drawTriangle` still suitable?

**Suggested Answer:** It may become costly because each new shape type forces all renderers to update. Evaluate a neutral geometric model such as path or scene primitives for renderers to interpret. The decision depends on shared expressive power and the cost of that model.

**Scenario D:** PNG needs DPI and pixel dimensions; SVG needs `viewBox`. Should all these parameters be placed into `Shape`'s constructor?

**Suggested Answer:** No. These are output options of the renderer. Shapes should keep geometry in a neutral coordinate system; the renderer receives rendering configuration appropriate for its format.

Before implementing Bridge, prove two things: shape types and renderers are truly two separate dimensions of variation, and the contract between them accurately reflects the needed operations. Clear upfront analysis avoids building an inheritance tree for every pair and keeps geometry independent of rendering technology.
