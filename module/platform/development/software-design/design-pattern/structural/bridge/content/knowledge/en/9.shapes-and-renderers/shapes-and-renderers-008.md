# Analyzing Independence Limits When a New Shape Requires a New Rendering Operation

Bridge lets two dimensions of variation evolve independently within the scope of the implementor contract that the abstraction uses. However, that independence has limits: when a new shape type needs a rendering capability that the current contract does not yet describe, we must decide whether to extend the shared contract or create a dedicated capability.

This lesson examines a scenario where a drawing application already supports path-based geometric shapes, and then needs to add text labels. A new triangle can be represented with points and reuse the path-rendering operation. A text label needs content, font, and alignment; these data have different semantics from the coordinates of a path. We will analyze the impact on both dimensions, see how to extend the contract, and implement a `TextRenderer` capability in Java.

## 1. How Far Does the Current Contract Reach?

Suppose the application currently has two shape types and two renderers:

- `PolygonShape` describes a shape using a list of points and a closed-path flag.
- `SvgRenderer` converts geometry into SVG.
- `DebugRenderer` converts geometry into strings for inspection in logs or console output.

The current implementor contract can be very small:

```java
interface Renderer {
    RenderedArtifact renderPath(PathGeometry geometry);
}
```

With this contract, adding `TriangleShape` or `HexagonShape` does not require changing renderers. The new shapes only need to build `PathGeometry` with the proper semantics. This is the ideal case: the new variant belongs to the geometric vocabulary that implementors already understand.

However, a new requirement appears: displaying text labels with content, position, font size, font family, and alignment. `PathGeometry` cannot adequately describe text semantics. We need to evaluate contract boundaries before editing code.

## 2. Distinguishing a New Variant from a New Capability

Not every new shape type needs a new implementor operation. Ask the question: does the shape merely supply different data to an existing operation, or does it require a new execution capability?

| Requirement | Can `renderPath` contract be reused? | Expected Impact |
|---|---|---|
| Add triangle | Yes, represented by three points and a closed path. | Only add the `TriangleShape` refined abstraction. |
| Add six-sided polygon | Yes, represented by six points. | Only add the `HexagonShape` refined abstraction. |
| Add polyline | Yes, represented by points and `closed = false`. | Can add a refined abstraction or new geometric data. |
| Add text label with font and alignment | Incomplete if the contract only accepts paths. | Need to define a text-rendering operation or a way to convert text to geometry. |
| Add bitmap image | No, if the contract only describes paths. | Need an image capability or a more general content model. |

The difference lies in semantics, not class count. If a new shape can be described using data the renderer already understands, the abstraction dimension can extend independently. If the new shape needs a different rendering operation, the implementor contract must be re-examined as well.

## 3. What Happens If the Shared Interface Is Extended?

A direct approach is adding a `renderText(...)` method to `Renderer`:

```java
interface Renderer {
    RenderedArtifact renderPath(PathGeometry geometry);
    RenderedArtifact renderText(TextGeometry geometry);
}
```

This makes sense if every renderer in the system is responsible for supporting text. `SvgRenderer` can emit SVG `<text>` elements, while `DebugRenderer` can print content, coordinates, and font to debug text. In that case, extending the contract is an intentional change and every concrete implementor must provide the corresponding semantics.

Problems appear when some renderers cannot or do not need to support text. For example, a renderer that only writes paths to a laser cutter cannot naturally execute `renderText` if the device has no font engine. Forcing that class to add an empty method or throw `UnsupportedOperationException` makes the shared contract promise a capability the object does not actually provide.

| Option | Benefit | Cost or Risk |
|---|---|---|
| Add `renderText` to `Renderer` | Unified API; clients can use any renderer for any shape type. | All implementors must change; renderers not supporting text must fake support or reject at runtime. |
| Create a separate `TextRenderer` | Only renderers with text capability implement that capability. | `TextShape` needs a more specific contract; the client or composition root must choose the right renderer. |
| Convert text into paths | Can reuse `renderPath` across many renderers. | Requires a font converter; may lose searchable, selectable, or accessible text content. |

There is no single right choice for every system. Choose based on the actual capabilities of renderers, output semantics, and the clients needing the new feature.

## 4. Separating Capabilities When Only Some Renderers Support Them

If text rendering is an optional capability, `Renderer` can be kept for paths while a specialized interface extends it:

```java
interface Renderer {
    RenderedArtifact renderPath(PathGeometry geometry);
}

interface TextRenderer extends Renderer {
    RenderedArtifact renderText(TextGeometry geometry);
}
```

`SvgRenderer` can implement `TextRenderer` because SVG supports both paths and text. `DebugRenderer` only implements `Renderer` if it only needs to describe paths. `TextShape` accepts `TextRenderer` in its constructor, so an object lacking the required capability is rejected at compile time during wiring.

```mermaid
classDiagram
    class Shape {
        <<Abstraction>>
        -R renderer
        +draw() RenderedArtifact
    }
    class PolygonShape {
        <<Refined Abstraction>>
    }
    class TextShape {
        <<Refined Abstraction>>
    }
    class Renderer {
        <<Implementor>>
        +renderPath(geometry) RenderedArtifact
    }
    class TextRenderer {
        <<Capability interface>>
        +renderText(text) RenderedArtifact
    }
    class SvgRenderer {
        <<Concrete Implementor>>
    }
    class DebugRenderer {
        <<Concrete Implementor>>
    }
    Shape <|-- PolygonShape
    Shape <|-- TextShape
    Renderer <|.. DebugRenderer
    Renderer <|-- TextRenderer
    TextRenderer <|.. SvgRenderer
    Shape --> Renderer : composition (R)
```

This design preserves two things:

- Path shapes continue using any compatible `Renderer`.
- Text shapes explicitly require `TextRenderer`, so there is no false promise that every renderer supports text.

Capability interfaces are not a way to dodge every change. They clarify that the system has multiple groups of implementors with different capabilities. If all renderers must later support text, the capability can be merged into the shared contract once requirements stabilize.

## 5. Java Example: Paths and Text with Separate Capabilities

The following example uses Java 17. `Shape` is the high-level abstraction. `PolygonShape` uses `Renderer`; `TextShape` uses `TextRenderer`. `SvgRenderer` implements both interfaces, while `DebugRenderer` implements only the path contract.

```java
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;

public class ShapeRendererCapabilityDemo {
    record Point(double x, double y) { }

    record PathGeometry(List<Point> points, boolean closed) {
        PathGeometry {
            points = List.copyOf(points);
            if (points.size() < 2) {
                throw new IllegalArgumentException("Path needs at least two points");
            }
        }
    }

    enum TextAlignment { START, MIDDLE, END }

    record TextGeometry(
        String value,
        double x,
        double y,
        String fontFamily,
        double fontSize,
        TextAlignment alignment
    ) {
        TextGeometry {
            Objects.requireNonNull(value, "value");
            Objects.requireNonNull(fontFamily, "fontFamily");
            Objects.requireNonNull(alignment, "alignment");
            if (!Double.isFinite(x) || !Double.isFinite(y)
                    || !Double.isFinite(fontSize) || fontSize <= 0) {
                throw new IllegalArgumentException("Invalid text parameters");
            }
        }
    }

    record RenderedArtifact(String mediaType, String content) { }

    // Base Implementor: renders path data.
    interface Renderer {
        RenderedArtifact renderPath(PathGeometry geometry);
    }

    // Optional Capability: renderer capable of rendering text.
    interface TextRenderer extends Renderer {
        RenderedArtifact renderText(TextGeometry geometry);
    }

    static final class SvgRenderer implements TextRenderer {
        @Override
        public RenderedArtifact renderPath(PathGeometry geometry) {
            StringJoiner points = new StringJoiner(" ");
            for (Point point : geometry.points()) {
                points.add(point.x() + "," + point.y());
            }

            String element = geometry.closed() ? "polygon" : "polyline";
            String svg = "<svg xmlns=\"http://www.w3.org/2000/svg\">"
                + "<" + element + " points=\"" + points + "\" "
                + "fill=\"none\" stroke=\"black\"/>"
                + "</svg>";
            return new RenderedArtifact("image/svg+xml", svg);
        }

        @Override
        public RenderedArtifact renderText(TextGeometry geometry) {
            String anchor = switch (geometry.alignment()) {
                case START -> "start";
                case MIDDLE -> "middle";
                case END -> "end";
            };

            String svg = "<svg xmlns=\"http://www.w3.org/2000/svg\">"
                + "<text x=\"" + geometry.x() + "\" y=\"" + geometry.y()
                + "\" font-family=\"" + escapeXml(geometry.fontFamily())
                + "\" font-size=\"" + geometry.fontSize()
                + "\" text-anchor=\"" + anchor + "\">"
                + escapeXml(geometry.value())
                + "</text></svg>";
            return new RenderedArtifact("image/svg+xml", svg);
        }

        private static String escapeXml(String value) {
            return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&apos;");
        }
    }

    static final class DebugRenderer implements Renderer {
        @Override
        public RenderedArtifact renderPath(PathGeometry geometry) {
            StringJoiner points = new StringJoiner(" -> ");
            for (Point point : geometry.points()) {
                points.add("(" + point.x() + ", " + point.y() + ")");
            }
            String result = (geometry.closed() ? "Closed path: " : "Open path: ")
                + points;
            return new RenderedArtifact("text/plain", result);
        }
    }

    // Abstraction: client requests the shape to be drawn.
    abstract static class Shape<R extends Renderer> {
        private final R renderer;

        protected Shape(R renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected final R renderer() {
            return renderer;
        }

        public abstract RenderedArtifact draw();
    }

    static final class PolygonShape extends Shape<Renderer> {
        private final PathGeometry geometry;

        PolygonShape(Renderer renderer, PathGeometry geometry) {
            super(renderer);
            this.geometry = Objects.requireNonNull(geometry, "geometry");
        }

        @Override
        public RenderedArtifact draw() {
            return renderer().renderPath(geometry);
        }
    }

    static final class TextShape extends Shape<TextRenderer> {
        private final TextGeometry geometry;

        TextShape(TextRenderer renderer, TextGeometry geometry) {
            super(renderer);
            this.geometry = Objects.requireNonNull(geometry, "geometry");
        }

        @Override
        public RenderedArtifact draw() {
            return renderer().renderText(geometry);
        }
    }

    static void preview(Shape<?> shape) {
        RenderedArtifact artifact = shape.draw();
        System.out.println(artifact.mediaType() + ": " + artifact.content());
    }

    public static void main(String[] args) {
        Renderer debug = new DebugRenderer();
        TextRenderer svg = new SvgRenderer();

        Shape<?> triangle = new PolygonShape(
            debug,
            new PathGeometry(List.of(
                new Point(0, 40),
                new Point(30, 0),
                new Point(60, 40)
            ), true)
        );

        Shape<?> label = new TextShape(
            svg,
            new TextGeometry(
                "Revenue & profit",
                100,
                80,
                "Arial",
                16,
                TextAlignment.MIDDLE
            )
        );

        preview(triangle);
        preview(label);
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac ShapeRendererCapabilityDemo.java
java ShapeRendererCapabilityDemo
```

`preview(Shape<?> shape)` only calls `draw()`. It does not need to know whether the object is a polygon or a label, nor call the renderer directly. The difference in capability is expressed in each refined abstraction's constructor: `PolygonShape` accepts `Renderer`, while `TextShape` requires `TextRenderer`.

The SVG example escapes content and font names before placing them into XML. In a real application, you also need to define available-font policies, unsupported characters, and error handling when a renderer cannot represent the content.

## 6. Mapping Source Code to Bridge Roles

| Role | Component in Example | Meaning |
|---|---|---|
| Abstraction | `Shape` | High-level API used by clients: `draw()`. |
| Refined Abstraction | `PolygonShape`, `TextShape` | Provides data and drawing behavior for each shape type. |
| Implementor | `Renderer` | Path-rendering contract. |
| Capability interface | `TextRenderer` | Extends the contract for renderers that support text. |
| Concrete Implementor | `SvgRenderer` | Implements both paths and text. |
| Concrete Implementor | `DebugRenderer` | Implements path rendering for debugging. |
| Client | `preview(...)`, `main(...)` | Invokes the abstraction API and configures combinations. |

The composition point is the `renderer` field of `Shape<R extends Renderer>`. Type parameter `R` lets each refined abstraction hold the exact contract it needs: `PolygonShape` uses `Renderer`, while `TextShape` uses `TextRenderer`. Neither class instantiates a renderer inside `draw()`. Inheritance between `Shape` and its subclasses describes the abstraction dimension; the `Renderer` and `TextRenderer` interfaces describe capabilities on the implementor dimension.

## 7. Impact Matrix When Adding Shape Types or Renderers

The following matrix helps determine the scope of changes as the system grows:

| Change | Abstraction Needs Edits? | Implementor Needs Edits? | Reason |
|---|---|---|---|
| Add `TriangleShape` using paths | Add refined abstraction class | No | `renderPath` contract is already sufficient. |
| Add `HexagonShape` using paths | Add refined abstraction class | No | The new shape only supplies different path data. |
| Add `TextShape` before a text capability exists | Add refined abstraction class and matching contract | Renderers supporting text must implement the capability | This is a new capability, not just new path data. |
| Add `SvgRenderer` | No | Add concrete implementor | The new class implements the capabilities it supports. |
| Add a path-only renderer | No | Add concrete implementor for `Renderer` | No need to implement the text capability if unsupported. |
| Change how SVG generates XML | No | Edit `SvgRenderer` | Internal change to one implementor. |
| Change shared semantics of `renderPath` | May need review | Implementors implementing the contract may need edits | The contract changed; impact intentionally propagates to executors. |

The matrix shows that Bridge does not eliminate all changes across both dimensions. When the shared contract changes, implementors depending on that contract may need updates. The goal is for changes to propagate only to components that genuinely need to fulfill the new capability.

## 8. When Should the Shared Contract Be Extended?

Adding a method to `Renderer` is a reasonable choice when all implementors within the contract scope can and must support that operation. Before changing it, check:

1. Can every concrete implementor provide a meaningful result for the new operation?
2. Does the new operation belong to the same foundational concept as existing operations?
3. Do clients need to use that operation across all renderers?
4. Can semantics, inputs, outputs, and errors be defined consistently?

If the answers are all clear, extending the shared interface can keep the API simpler. For example, if both SVG and debug renderers must display text under an agreed contract, `renderText` can become part of `Renderer`.

Conversely, if only some renderers can support text, a capability interface usually reflects capabilities more accurately. Avoid implementing empty methods or throwing exceptions for classes lacking that capability.

## 9. When to Split Capabilities or Change the Data Model?

### Splitting Capabilities

Choose a capability interface when a feature is optional and determinable before wiring objects. The client or composition root passes the right implementor type to the refined abstraction needing that feature. This detects invalid combinations early, though it requires accepting that not every `Shape` can be paired with every `Renderer`.

### Using a More General Content Model

If the product expects to support many content types such as paths, text, images, and shape groups, a `RenderNode` or `Scene` model may be more suitable. The renderer receives a content tree and processes the nodes defined by the contract. However, this model works well only with clear semantics per node and a capability-handling policy. Otherwise, the interface can turn into a giant command set every renderer must understand.

### Converting Content to a Normalized Form

Text can be converted into paths by a font engine before being sent to a renderer supporting only `PathGeometry`. This is useful for cutting or engraving devices that understand only paths. In return, converted text no longer retains full text semantics such as being searchable, selectable, readable by accessibility tools, or easily restyled with another font.

## 10. Process for Evaluating a New Requirement

When a new shape type requires a new rendering operation, follow this sequence:

1. **Describe the requirement via use cases.** Identify the data and results the client expects.
2. **Try representing with the current contract.** If the new data can be faithfully represented using `PathGeometry`, add a refined abstraction without extending the implementor.
3. **Identify missing capabilities.** If new semantics cannot be represented with the old contract, document the needed operation and data types.
4. **Evaluate implementor scope.** Determine whether all renderers or only a subset can support that capability.
5. **Choose an extension approach.** Extend the shared interface, split capabilities, or normalize data before rendering.
6. **Verify valid combinations.** Confirm each refined abstraction receives the right implementor type and there are no dummy methods.
7. **Test the contract.** Verify identical input/output semantics across concrete implementors supporting the capability.

## 11. Takeaways

- Bridge lets two dimensions of variation evolve independently within the shared contract, but does not make the impact of a new capability vanish.
- A new shape type can reuse existing operations if it is faithfully represented by the data model implementors already understand.
- If a new rendering operation is needed, determine whether all implementors must support it or only a group holds a dedicated capability.
- Do not force unsupported implementors to provide empty methods or throw exceptions just to satisfy an overly broad interface.
- Capability interfaces, general content models, and conversion to normalized data are options with different trade-offs.
- Evaluate change scope using an impact matrix and contract tests before concluding the two dimensions are properly separated.
