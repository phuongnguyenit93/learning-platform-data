# Defining the Client-Facing API and High-Level Behavioral Boundaries

In Bridge, the abstraction is the API surface that the client uses. Designing a good abstraction starts from what the client needs to accomplish, then groups meaningful business operations into a stable contract. The abstraction manages state and high-level rules; the implementor receives the implementation requests that the abstraction delegates.

This boundary determines whether Bridge can decouple the two dimensions of variation. If the abstraction's API exposes platform-specific commands, the client becomes coupled to the implementation. If the abstraction takes on formatting details or hardware communication as well, the implementor no longer has a clear responsibility. This lesson explains how to derive the API from client needs, choose which behaviors belong to the abstraction, and keep the implementor contract at the right level.

## 1. Start from the work the client needs to perform

Do not start with the question "which interface should I create?". First describe the scenarios the client must support. An intuitive example is a shape-drawing application that can display on multiple types of renderers.

The client needs to:

- Create a rectangle or a triangle.
- Move the shape to a desired position.
- Resize the shape.
- Request that the shape be drawn and receive the result to display or save.

The application can render a shape as SVG or produce a text-based debug representation. These are two different ways of executing the same high-level request: drawing a shape.

We can identify two dimensions of variation:

| Dimension | Question | Example variants |
|---|---|---|
| Abstraction | What kinds of objects and behaviors is the client working with? | `Rectangle`, `Triangle`, and later possibly `Polygon` |
| Implementor | By what mechanism is the high-level behavior carried out? | `SvgRenderer`, `DebugRenderer`, and later possibly another renderer |

The client needs to know that a `Shape` can move, resize, and draw. The client does not need to know whether the renderer generates SVG tags, writes pixels, or issues commands to a display device.

## 2. Derive the high-level API from use cases

From the scenarios above, we can extract the public operations of the abstraction:

| Client need | Proposed abstraction API | Reason it belongs to the abstraction |
|---|---|---|
| Place a shape at a position | `moveTo(x, y)` | Position is geometric state controlled by the client. |
| Change size | `resize(factor)` | This is common shape behavior, independent of output format. |
| Request drawing | `draw()` | The client expresses the intent to draw; the abstraction decides what geometric data to pass to the renderer. |

The API can be envisioned as follows:

```java
abstract class Shape {
    public void moveTo(double x, double y);
    public void resize(double factor);
    public RenderedArtifact draw();
}
```

This is an API in the client's language. A call to `shape.draw()` expresses business intent much more clearly than requiring the client to sequentially create a path, open a drawing area, choose a format, and issue low-level graphics commands.

### Choosing the right granularity of operations

A high-level operation should represent an intent that the client can invoke and whose result it can understand. If the operation is too low-level, the client must know too much about the order of implementation steps. If the operation is too broad, the abstraction can turn into a giant orchestrator class containing many unrelated rules.

For example, `draw()` is a reasonable operation if the client only needs to request drawing the entire shape. Operations such as `beginSvgDocument()`, `appendPolygonTag()`, or `flushPixelBuffer()` belong to renderer details. Conversely, if the client truly needs to control an interactive drawing session step by step, the API may need high-level concepts dedicated to that session; format-specific commands should not be added to `Shape`.

## 3. Separate abstraction behavior from implementor behavior

The boundary can be determined by asking: does this behavior describe **what the object is and what the client wants to do with it**, or does it describe **how the system carries out that request**?

| Behavior or data | Where it belongs | Explanation |
|---|---|---|
| Position, size, and shape | Abstraction / refined abstraction | Describes the object's state and geometric meaning. |
| Rule that a rectangle has valid width and height | `Rectangle` | This rule is tied to the specific shape type. |
| Request to draw the whole shape | `Shape.draw()` API | This is the operation the client needs to use. |
| Converting geometry into SVG | `SvgRenderer` | Depends on the SVG representation. |
| Converting geometry into a debug string | `DebugRenderer` | Depends on a specific output format. |
| Validating coordinates and scaling factors | Abstraction | This is the condition for geometric state to be meaningful. |
| Writing data to a file or graphics buffer | Concrete implementor or its infrastructure component | This is an execution and resource detail. |

The abstraction can build a neutral geometric description and then delegate. The implementor does not need to know which business-level shape the client requested; it only needs to understand the geometry contract that the abstraction provides.

```mermaid
flowchart TD
    C[Client: wants to draw a shape] --> A[Shape API: moveTo / resize / draw]
    A --> S[Abstraction: manages state and geometry]
    S --> G[Geometry: neutral description]
    G --> I[Renderer interface]
    I --> R1[SvgRenderer]
    I --> R2[DebugRenderer]
    R1 --> O1[SVG artifact]
    R2 --> O2[Debug artifact]
```

## 4. Design a minimal, sufficient implementor contract

Only after defining the client API should we design the contract the abstraction needs to fulfill that API. In this example, the abstraction only needs to turn a geometric description into an artifact. Thus the implementor interface can be small:

```java
interface Renderer {
    RenderedArtifact render(Geometry geometry);
}
```

`Geometry` is neutral data consisting of points and closed-path information. The contract does not mention `SvgElement`, `BufferedImage`, `CanvasContext`, or any specific library. Each concrete renderer is responsible for interpreting `Geometry` in its own way.

If the interface instead had `drawRectangle()`, `drawTriangle()`, `drawSvgTag()`, and `writePixel()`, it would be mixing two concerns. Every time a new shape type was added, every renderer might have to add a method. Every time a new format was added, the abstraction would risk needing to understand more format details. A neutral contract allows both dimensions to be extended with fewer dependencies.

However, "small" does not mean forcing a single method at all costs. The contract must be sufficient to implement the high-level behavior. If renderers need to support multiple geometry kinds, choose a common geometry model with clear semantics. If renderers have genuinely different capabilities, capabilities can be separated into distinct interfaces rather than adding dummy methods to the primary contract.

## 5. Java example: renderer-independent geometry API

The example below uses Java 17. `Shape` provides the API for the client; `Rectangle` and `Triangle` define their own geometry; `Renderer` is the implementor contract. `SvgRenderer` and `DebugRenderer` turn the same geometric data into two different kinds of results.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.StringJoiner;

public class AbstractionApiDemo {
    record Point(double x, double y) {
        Point {
            if (!Double.isFinite(x) || !Double.isFinite(y)) {
                throw new IllegalArgumentException("Coordinates must be finite");
            }
        }
    }

    record Geometry(List<Point> points, boolean closed) {
        Geometry {
            points = List.copyOf(points);
            if (points.size() < 2) {
                throw new IllegalArgumentException("At least two points are required");
            }
        }
    }

    record RenderedArtifact(String mediaType, String content) {
        RenderedArtifact {
            Objects.requireNonNull(mediaType, "mediaType");
            Objects.requireNonNull(content, "content");
        }
    }

    interface Renderer {
        RenderedArtifact render(Geometry geometry);
    }

    static final class SvgRenderer implements Renderer {
        @Override
        public RenderedArtifact render(Geometry geometry) {
            StringJoiner points = new StringJoiner(" ");
            for (Point point : geometry.points()) {
                points.add(String.format(
                    Locale.ROOT, "%.2f,%.2f", point.x(), point.y()
                ));
            }

            String element = geometry.closed()
                ? "polygon" : "polyline";
            String svg = "<svg xmlns=\"http://www.w3.org/2000/svg\" "
                + "viewBox=\"0 0 500 500\">"
                + "<" + element + " points=\"" + points + "\" "
                + "fill=\"none\" stroke=\"black\"/>"
                + "</svg>";

            return new RenderedArtifact("image/svg+xml", svg);
        }
    }

    static final class DebugRenderer implements Renderer {
        @Override
        public RenderedArtifact render(Geometry geometry) {
            StringJoiner points = new StringJoiner(" -> ");
            for (Point point : geometry.points()) {
                points.add("(" + point.x() + ", " + point.y() + ")");
            }

            String description = (geometry.closed() ? "Closed path: " : "Open path: ")
                + points;
            return new RenderedArtifact("text/plain", description);
        }
    }

    abstract static class Shape {
        private volatile Renderer renderer;
        private double x;
        private double y;
        private double scale = 1.0;

        protected Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        public final void moveTo(double x, double y) {
            this.x = requireFinite(x, "x");
            this.y = requireFinite(y, "y");
        }

        public final void resize(double factor) {
            if (!Double.isFinite(factor) || factor <= 0) {
                throw new IllegalArgumentException(
                    "Resize factor must be positive and finite"
                );
            }
            double nextScale = scale * factor;
            if (!Double.isFinite(nextScale) || nextScale <= 0) {
                throw new IllegalArgumentException("Scale exceeds limit");
            }
            scale = nextScale;
        }

        public final RenderedArtifact draw() {
            Renderer selectedRenderer = renderer;
            Geometry local = geometry();
            List<Point> transformed = new ArrayList<>();

            for (Point point : local.points()) {
                transformed.add(new Point(
                    x + point.x() * scale,
                    y + point.y() * scale
                ));
            }

            Geometry placed = new Geometry(transformed, local.closed());
            return selectedRenderer.render(placed);
        }

        // Only expose if the product genuinely needs to swap renderers at runtime.
        public final void changeRenderer(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected abstract Geometry geometry();

        private static double requireFinite(double value, String name) {
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException(name + " must be finite");
            }
            return value;
        }
    }

    static final class Rectangle extends Shape {
        Rectangle(Renderer renderer) {
            super(renderer);
        }

        @Override
        protected Geometry geometry() {
            return new Geometry(List.of(
                new Point(0, 0),
                new Point(60, 0),
                new Point(60, 30),
                new Point(0, 30)
            ), true);
        }
    }

    static final class Triangle extends Shape {
        Triangle(Renderer renderer) {
            super(renderer);
        }

        @Override
        protected Geometry geometry() {
            return new Geometry(List.of(
                new Point(0, 30),
                new Point(30, 0),
                new Point(60, 30)
            ), true);
        }
    }

    // The client only accepts Shape and uses the high-level API.
    static void preview(Shape shape) {
        RenderedArtifact artifact = shape.draw();
        System.out.println("Media type: " + artifact.mediaType());
        System.out.println(artifact.content());
    }

    public static void main(String[] args) {
        // The composition root chooses the appropriate implementation for the application.
        Shape rectangle = new Rectangle(new SvgRenderer());
        rectangle.moveTo(10, 20);
        rectangle.resize(1.5);

        // The client calls the same API before and after changing the renderer.
        preview(rectangle);
        rectangle.changeRenderer(new DebugRenderer());
        preview(rectangle);

        Shape triangle = new Triangle(new DebugRenderer());
        triangle.moveTo(100, 50);
        preview(triangle);
    }
}
```

Save the code to `AbstractionApiDemo.java`, then compile and run with JDK 17 or later:

```bash
javac AbstractionApiDemo.java
java AbstractionApiDemo
```

The `preview(Shape shape)` method only knows about `Shape`. It calls `draw()` and receives a `RenderedArtifact`, without calling `SvgRenderer` or `DebugRenderer` directly. The `main` method acts as the composition root: the application configuration layer that is allowed to pick a concrete renderer and wire it to the abstraction.

### Why does this API preserve the boundary?

- `moveTo`, `resize`, and `draw` express client needs and make no mention of SVG or debug format.
- `Rectangle` and `Triangle` decide the geometry of each shape kind.
- `Shape` manages position and scale state, and transforms local geometry into positioned geometry.
- `Renderer` accepts a neutral geometric description and returns an artifact with common metadata.
- `SvgRenderer` and `DebugRenderer` decide on their own how to represent that data.

Using a common `Geometry` model also avoids adding `drawRectangle()` or `drawTriangle()` to the interface whenever a new refined abstraction appears. The implementor contract describes the capability to render geometry, not an enumeration of every business class.

This example only illustrates the API and delegation flow. `SvgRenderer` would need escaping or input sanitization if the input contained text content; the current code only emits numeric coordinates. The `Shape` class also assumes state-mutating operations are called sequentially; if multiple threads concurrently modify position, scale, or renderer, an appropriate synchronization policy must be added.

## 6. Rules for keeping the abstraction API stable

### Name by intent, not by technology

Method names should describe what the client wants to achieve. `draw()` makes sense at the geometry level; `writeSvg()` already ties the client to a format. Similarly, `moveTo()` describes a change of position; `setCanvasOrigin()` ties the operation to a specific implementation.

### Return neutral data types

If the client needs a result back, choose a stable return type with sufficient information. `RenderedArtifact` provides a media type and content. Do not return `SvgDocument` in one renderer while returning `DebugBuffer` in another, because the abstraction's return type would then depend on the concrete implementation.

### Place invariant rules on the right side

The abstraction is responsible for enforcing common conditions such as finite coordinates, positive scaling factors, and a non-null renderer. Refined abstractions are responsible for rules specific to a particular shape. The implementor may validate its own technical limits, such as a maximum buffer size, but should not redefine the business meaning of `resize()`.

### Put only common behavior into the base abstraction class

A method belongs in the shared API only if every refined abstraction can execute it with the same semantics. If only a subset of shapes has a special capability, a separate capability interface can be used. Do not add `selectHdmiInput()` to every device just because a TV supports that operation; likewise, do not add a curve-editing method to every shape if some shapes have no curves.

### Control exposure of the implementor

Business clients normally do not need to call `getRenderer()` and decide how to use the renderer themselves. Choosing the right concrete implementor belongs in the composition root, a factory, or the configuration layer. Expose `changeRenderer()` on the public API only when changing the renderer is genuinely a capability the client needs. If the format choice is fixed at initialization, keeping the reference immutable is simpler.

## 7. Signs the abstraction is crossing the boundary

Review the API if you observe the following signs:

- The client must import a package or library of a specific renderer just to invoke normal operations.
- The public API has parameters such as `SvgElement`, `Graphics2D`, `CanvasContext`, or a vendor-specific data type.
- The abstraction has `if`/`switch` branches based on the concrete renderer type.
- The implementor must know whether a shape is `Rectangle` or `Triangle` to apply business rules instead of simply receiving neutral geometry.
- A shared method makes no sense for some refined abstractions, forcing subclasses to return dummy values or throw "unsupported" exceptions.
- Adding a new shape type forces every renderer to add a dedicated method, even though all renderers only need the same form of geometric data.
- Swapping the renderer changes the return type or forces the client to change how it calls the API.

These signs are prompts to inspect the design. An API sometimes does need to provide a specialized capability or format information to a client. In that case, identify clearly which client needs that information and place it in an appropriate contract rather than coupling all clients to one implementation's details.

## 8. Process for designing an abstraction

When starting a new Bridge, you can proceed step by step:

1. **List the client's use cases.** Write down the concrete scenarios and the outcomes the client expects.
2. **Extract high-level operations.** Name them according to client intent and choose the right granularity for each operation.
3. **Identify state and business rules.** Decide which data belongs to the abstraction and which belongs to each refined abstraction.
4. **Separate execution details.** Identify the parts that vary by platform, format, or technical mechanism to move into the implementor.
5. **Design the implementor contract.** Include only the operations and data types the abstraction genuinely needs; prefer neutral models.
6. **Test multiple combinations.** Pair multiple refined abstractions with multiple concrete implementors and confirm the client still uses the same API.
7. **Review mutability.** Decide whether configuration is immutable or replaceable at runtime, along with lifecycle and concurrency policies.

## 9. Takeaways

- The abstraction's API must originate from client use cases and client language.
- The abstraction manages high-level behavior, state, and rules; the implementor performs the delegated technical work.
- The implementor contract should use neutral data and remain small enough not to depend on individual refined abstractions or specific technologies.
- Do not let concrete implementor data types, method names, or exceptions leak into the client API unless the client needs them.
- Keep the shared API semantically consistent across all subclasses; separate specialized capabilities when only some abstractions support them.
- Verify the boundary by swapping renderers and adding new shape types without forcing client code to change how it makes calls.
