# Checking and Rejecting Invalid Abstraction–Implementation Combinations Early

Bridge allows an abstraction to work with multiple implementors through composition. However, not every combination is valid. A text shape needs a renderer that supports text; a path shape needs a renderer that supports paths. When paired incorrectly, the error should be detected right at the object wiring site, before the client uses the abstraction or the system performs actions with external side effects.

This lesson shows how to describe implementor capabilities, check compatibility at compile time and runtime, and reject invalid combinations with clear messages. The examples use shapes and renderers to highlight the difference between a concrete implementor that is valid for a given abstraction and an implementor that does not provide the capability required by the abstraction.

## 1. Why check compatibility?

Suppose a drawing application has two kinds of shapes:

- `PathShape` describes a path using points and a closed/open state.
- `TextShape` describes a label using text content, position, and font size.

The application also has multiple renderers:

- `SvgRenderer` can render both paths and text.
- `PlotterRenderer` only sends path commands to a plotter.
- `TextOnlyRenderer` only produces text output for display or inspection.

If every abstraction accepts only a generic type like `Renderer`, a client could pass any renderer into any shape. A combination like `TextShape + PlotterRenderer` could be constructed successfully even though the renderer has no text-rendering operation. The failure would surface later when `draw()` is called, potentially after partial work has already been performed.

We need to identify the capability required by each abstraction and ensure the implementor provides that capability before creating or publishing the object.

## 2. Build a compatibility matrix before wiring

The matrix below describes the capabilities of the renderers in the example:

| Abstraction | `SvgRenderer` | `PlotterRenderer` | `TextOnlyRenderer` |
|---|---:|---:|---:|
| `PathShape` | Valid | Valid | Invalid |
| `TextShape` | Valid | Invalid | Valid |

Validity is determined by contracts, not by class names or a guess on the client side. `SvgRenderer` implements both capabilities. `PlotterRenderer` implements only the path capability. `TextOnlyRenderer` implements only the text capability.

```mermaid
flowchart TD
    REQUEST[Client requests Shape creation] --> RESOLVE[Composition root selects Renderer]
    RESOLVE --> CHECK{Renderer has required capability?}
    CHECK -->|Yes| BUILD[Create Refined Abstraction]
    BUILD --> READY[Return valid object to client]
    CHECK -->|No| REJECT[Reject immediately with clear error]
    REJECT --> FIX[Select compatible renderer or change request]
```

Validation should occur before the object is returned to the client. If a renderer needs to open connections, allocate resources, or send commands to a device, complete compatibility checks before those side effects.

## 3. Express capabilities with separate interfaces

A direct approach in Java is splitting the implementor contract by capability:

```java
interface Renderer { }

interface PathRenderer extends Renderer {
    RenderedArtifact renderPath(PathGeometry geometry);
}

interface TextRenderer extends Renderer {
    RenderedArtifact renderText(TextGeometry geometry);
}
```

`Renderer` is the root type so the system can hold or look up a renderer whose concrete capabilities are not yet known. `PathRenderer` and `TextRenderer` represent the contracts required by abstractions. A class can implement one or more capabilities, depending on its actual abilities.

```mermaid
classDiagram
    class Renderer {
        <<Base interface>>
    }
    class PathRenderer {
        <<Capability>>
        +renderPath(geometry)
    }
    class TextRenderer {
        <<Capability>>
        +renderText(geometry)
    }
    class SvgRenderer {
        <<Concrete Implementor>>
    }
    class PlotterRenderer {
        <<Concrete Implementor>>
    }
    class TextOnlyRenderer {
        <<Concrete Implementor>>
    }
    Renderer <|-- PathRenderer
    Renderer <|-- TextRenderer
    PathRenderer <|.. SvgRenderer
    TextRenderer <|.. SvgRenderer
    PathRenderer <|.. PlotterRenderer
    TextRenderer <|.. TextOnlyRenderer
```

Abstractions also explicitly declare the capability they need. `PathShape` accepts `PathRenderer`; `TextShape` accepts `TextRenderer`. Thus, when the client already knows concrete types, Java can reject invalid combinations at compile time.

Valid examples:

```java
PathShape path = new PathShape(new PlotterRenderer(), geometry);
TextShape label = new TextShape(new SvgRenderer(), textGeometry);
```

Invalid example because `PlotterRenderer` does not implement `TextRenderer`:

```java
// Compile error: PlotterRenderer is not a TextRenderer.
TextShape label = new TextShape(new PlotterRenderer(), textGeometry);
```

Compile-time type checking is the preferred option when combinations are decided in source code and capability types fully capture the constraints.

## 4. When the renderer choice is known only at runtime

In real applications, a renderer may be chosen from a configuration file, plugin registry, HTTP request, or user selection. In those cases, the variable holding the renderer typically has the general type `Renderer`, so the compiler does not yet know which capabilities it has.

For example, a registry returns a `Renderer` by configuration name:

```java
Renderer renderer = registry.find("plotter");
```

If the client wants to create a `TextShape`, the system must check the capability at runtime. You can use `instanceof` with pattern matching in Java 17:

```java
if (!(renderer instanceof TextRenderer textRenderer)) {
    throw new IllegalArgumentException(
        "Selected renderer does not support text rendering"
    );
}

TextShape shape = new TextShape(textRenderer, textGeometry);
```

After the check, the `textRenderer` variable has type `TextRenderer`; no manual cast is needed. If the renderer is unsuitable, the factory stops immediately and returns an error that can be handled at the configuration boundary.

Do not write code that skips checking and casts blindly:

```java
TextRenderer textRenderer = (TextRenderer) renderer;
```

If the renderer does not support text, the cast throws `ClassCastException` without clearly stating which capability is missing. A contextual error message helps operators know how to fix the configuration or which implementor to choose.

## 5. Complete Java example: validating before creating a Shape

The following example uses Java 17. `Shape` holds the implementor via the generic type `R`, while each refined abstraction requires its exact capability. `ShapeFactory` accepts the general `Renderer` type to simulate selecting a plugin at runtime, checks the capability, and only then invokes the constructor.

```java
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;

public class BridgeCompatibilityDemo {
    record Point(double x, double y) {
        Point {
            if (!Double.isFinite(x) || !Double.isFinite(y)) {
                throw new IllegalArgumentException("Coordinates must be finite");
            }
        }
    }

    record PathGeometry(List<Point> points, boolean closed) {
        PathGeometry {
            points = List.copyOf(points);
            if (points.size() < 2) {
                throw new IllegalArgumentException("Path requires at least two points");
            }
        }
    }

    record TextGeometry(String value, double x, double y, double fontSize) {
        TextGeometry {
            Objects.requireNonNull(value, "value");
            if (!Double.isFinite(x) || !Double.isFinite(y)
                    || !Double.isFinite(fontSize) || fontSize <= 0) {
                throw new IllegalArgumentException("Invalid text parameters");
            }
        }
    }

    record RenderedArtifact(String mediaType, String content) {
        RenderedArtifact {
            Objects.requireNonNull(mediaType, "mediaType");
            Objects.requireNonNull(content, "content");
        }
    }

    // Root type so the registry can return a renderer with unknown capabilities.
    interface Renderer { }

    interface PathRenderer extends Renderer {
        RenderedArtifact renderPath(PathGeometry geometry);
    }

    interface TextRenderer extends Renderer {
        RenderedArtifact renderText(TextGeometry geometry);
    }

    static final class SvgRenderer implements PathRenderer, TextRenderer {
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
            String svg = "<svg xmlns=\"http://www.w3.org/2000/svg\">"
                + "<text x=\"" + geometry.x() + "\" y=\"" + geometry.y()
                + "\" font-size=\"" + geometry.fontSize() + "\">"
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

    static final class PlotterRenderer implements PathRenderer {
        @Override
        public RenderedArtifact renderPath(PathGeometry geometry) {
            StringJoiner commands = new StringJoiner("\n");
            List<Point> points = geometry.points();
            Point first = points.get(0);
            commands.add("MOVE " + first.x() + " " + first.y());

            for (int i = 1; i < points.size(); i++) {
                Point point = points.get(i);
                commands.add("LINE " + point.x() + " " + point.y());
            }

            if (geometry.closed()) {
                commands.add("CLOSE");
            }
            return new RenderedArtifact("text/x-plotter", commands.toString());
        }
    }

    static final class TextOnlyRenderer implements TextRenderer {
        @Override
        public RenderedArtifact renderText(TextGeometry geometry) {
            String result = "TEXT '" + geometry.value() + "' AT "
                + geometry.x() + "," + geometry.y()
                + " SIZE " + geometry.fontSize();
            return new RenderedArtifact("text/plain", result);
        }
    }

    // Abstraction holds an implementor with capability specified by R.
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

    static final class PathShape extends Shape<PathRenderer> {
        private final PathGeometry geometry;

        PathShape(PathRenderer renderer, PathGeometry geometry) {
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

    // Validate capability before calling constructor and returning the object to the client.
    static final class ShapeFactory {
        static PathShape path(Renderer renderer, PathGeometry geometry) {
            Objects.requireNonNull(renderer, "renderer");
            Objects.requireNonNull(geometry, "geometry");

            if (!(renderer instanceof PathRenderer pathRenderer)) {
                throw new IllegalArgumentException(
                    "Renderer " + renderer.getClass().getSimpleName()
                        + " does not support paths; requires PathRenderer"
                );
            }
            return new PathShape(pathRenderer, geometry);
        }

        static TextShape text(Renderer renderer, TextGeometry geometry) {
            Objects.requireNonNull(renderer, "renderer");
            Objects.requireNonNull(geometry, "geometry");

            if (!(renderer instanceof TextRenderer textRenderer)) {
                throw new IllegalArgumentException(
                    "Renderer " + renderer.getClass().getSimpleName()
                        + " does not support text; requires TextRenderer"
                );
            }
            return new TextShape(textRenderer, geometry);
        }
    }

    static void preview(Shape<?> shape) {
        RenderedArtifact artifact = shape.draw();
        System.out.println(artifact.mediaType() + ": " + artifact.content());
    }

    public static void main(String[] args) {
        Renderer svg = new SvgRenderer();
        Renderer plotter = new PlotterRenderer();
        Renderer textOnly = new TextOnlyRenderer();

        PathGeometry triangleGeometry = new PathGeometry(List.of(
            new Point(0, 40),
            new Point(30, 0),
            new Point(60, 40)
        ), true);
        TextGeometry labelGeometry = new TextGeometry(
            "Bridge pattern", 100, 80, 16
        );

        // Valid combinations.
        preview(ShapeFactory.path(svg, triangleGeometry));
        preview(ShapeFactory.text(svg, labelGeometry));
        preview(ShapeFactory.path(plotter, triangleGeometry));
        preview(ShapeFactory.text(textOnly, labelGeometry));

        // Invalid combination is rejected before TextShape is created.
        try {
            ShapeFactory.text(plotter, labelGeometry);
            throw new AssertionError("Combination TextShape + PlotterRenderer must be rejected");
        } catch (IllegalArgumentException expected) {
            System.out.println("Rejected early: " + expected.getMessage());
        }
    }
}
```

Save the code to `BridgeCompatibilityDemo.java`, then compile and run with JDK 17 or later:

```bash
javac BridgeCompatibilityDemo.java
java BridgeCompatibilityDemo
```

The program successfully creates four valid combinations. When attempting `TextShape` with `PlotterRenderer`, the factory detects that the renderer does not implement `TextRenderer` and throws `IllegalArgumentException` before invoking the `TextShape` constructor. The client receives the error right at the wiring step and can choose another renderer or report an invalid configuration.

## 6. Mapping source code to Bridge roles

| Role | Java component | Responsibility |
|---|---|---|
| Abstraction | `Shape<R extends Renderer>` | Holds the implementor via composition and provides the `draw()` API. |
| Refined Abstraction | `PathShape` | Describes a path and requires `PathRenderer`. |
| Refined Abstraction | `TextShape` | Describes a label and requires `TextRenderer`. |
| Root implementor | `Renderer` | Common type so a registry or configuration can reference renderers. |
| Capability implementor | `PathRenderer`, `TextRenderer` | Explicitly declares the operations needed by each abstraction group. |
| Concrete Implementor | `SvgRenderer` | Supports both paths and text. |
| Concrete Implementor | `PlotterRenderer` | Supports only paths. |
| Concrete Implementor | `TextOnlyRenderer` | Supports only text. |
| Factory / composition root | `ShapeFactory` and `main` | Validates capabilities, builds combinations, and hands valid objects to the client. |
| Client | `preview(...)` | Calls only the high-level `Shape` API. |

The Bridge point remains the composition in `Shape.renderer`. The factory does not replace Bridge; it is responsible for ensuring the object attached to the abstraction satisfies the contract required by the refined abstraction.

## 7. Choosing where to validate: compile time or runtime?

Both kinds of checks complement each other:

| Situation | Appropriate validation | Outcome |
|---|---|---|
| Source code knows the concrete renderer | Constructor accepts `PathRenderer` or `TextRenderer` | Compiler rejects invalid combinations. |
| Renderer is selected from configuration or a plugin registry | Factory accepts `Renderer`, checks capability via `instanceof` | Configuration errors are caught at runtime before constructing the abstraction. |
| Compatibility depends on runtime settings such as resolution or device format | Capability descriptor or `supports(request)` method | Factory checks detailed conditions before initialization or execution. |
| Combination depends on backend version or live resources | Validator using queried metadata and state | Detects unmet environmental conditions before publishing the object. |

Prefer compile-time type checking whenever possible. Runtime checking is necessary at boundaries where data arrives externally, such as configuration, plugins, or user requests. Do not defer a detectable error until `draw()` is called or after commands have already been sent to a device.

## 8. Dynamic capability checks beyond Java types

Interfaces express stable capabilities of a class. Some conditions are only known at runtime, such as whether a renderer supports the requested image dimensions, color space, protocol version, or installed fonts. In those cases, add a request-validation contract:

```java
interface RuntimeCompatibleRenderer extends Renderer {
    CompatibilityResult check(RenderRequest request);
}

record CompatibilityResult(boolean supported, String reason) { }
```

The factory calls `check(request)` before creating the abstraction. The result should state the incompatibility reason clearly, such as "requested format CMYK, but renderer only supports RGB" or "device does not support A3 paper size." Avoid a plain boolean when the client or operator needs to know how to resolve the issue.

A validator can check multiple conditions in order:

1. Does the renderer provide the basic capability required by the abstraction?
2. Does the renderer support the configured format or feature?
3. Are the input parameters within technical limits?
4. Are mandatory resources available and ready to be initialized?
5. Only after all steps above succeed does the factory create or publish the wired object.

If resource checks require opening connections or allocating resources, separate the "check capability" step and the "initialize" step cleanly. If verification cannot happen before opening resources, ensure there is a close/rollback mechanism when initialization fails so no half-configured object is left behind.

## 9. Designing actionable error messages

A good compatibility error should indicate:

- **The requested combination:** for example, `TextShape` with `PlotterRenderer`.
- **The missing capability:** for example, `TextRenderer` or `renderText`.
- **Where the error occurred:** the name of the factory, configuration entry, or request that selected that combination.
- **How to resolve it:** choose `SvgRenderer`/`TextOnlyRenderer`, or convert the request into paths if the business rules permit.

Do not silently substitute another default renderer implementation. The client might unknowingly receive output in a different format, quality, or behavior than requested. If fallback is a product rule, declare it explicitly in policy, record the actual renderer chosen, and test the fallback path.

## 10. Testing both valid and invalid combinations

Test both acceptance and rejection cases. A small test table might include:

| Case | Expectation |
|---|---|
| `PathShape` + `SvgRenderer` | Created successfully and `renderPath` can be invoked. |
| `PathShape` + `PlotterRenderer` | Created successfully and `renderPath` can be invoked. |
| `TextShape` + `SvgRenderer` | Created successfully and `renderText` can be invoked. |
| `TextShape` + `TextOnlyRenderer` | Created successfully and `renderText` can be invoked. |
| `TextShape` + `PlotterRenderer` | Factory rejects with a message indicating missing `TextRenderer`. |
| `PathShape` + `TextOnlyRenderer` | Factory rejects with a message indicating missing `PathRenderer`. |
| Renderer is `null` | Rejected immediately at the factory/constructor boundary with a clear dependency error. |
| Invalid geometry | Rejected when creating data or the abstraction, before calling the renderer. |

A test for an invalid case should confirm that no render commands were sent. If the renderer has side effects, use a fake or spy to verify the implementation method was never invoked when validation fails.

As the number of capabilities grows, represent the compatibility matrix in structured test data or parameterized tests. Each row is an abstraction–implementor pair and its expected outcome. That way, adding a new renderer or capability forces the development team to update the matrix and related tests.

## 11. Anti-patterns to avoid

- **Casting directly without checking:** easily produces `ClassCastException` and does not identify which capability is missing.
- **Creating the object first and validating later:** clients or other components may receive an abstraction unable to fulfill its API.
- **Waiting until method invocation to throw errors:** failures appear late, potentially after partial work has already been performed.
- **Returning `null` on incompatibility:** pushes errors to every call site and obscures the true root cause.
- **Using empty methods or "unsupported" exceptions in the implementor:** the interface promises a capability the class does not have.
- **Silent fallback:** produces results that differ from the request without the client knowing.
- **Confusing capability checks with full environment checks:** `instanceof TextRenderer` only confirms the type has text capability; it does not guarantee specific fonts, devices, or resources are ready.

## 12. Safe wiring workflow

When constructing a Bridge combination from configuration or runtime data, follow this sequence:

1. Read the abstraction request and identify the mandatory implementor capability.
2. Select the concrete implementor at the composition root or registry.
3. Check the capability type via interfaces or generic types.
4. Check additional runtime conditions if the request constrains devices, formats, or resources.
5. If incompatible, reject with an error specifying the combination and missing capability.
6. If valid, create the refined abstraction using the constructor accepting the capability interface.
7. Publish the object to the client only after wiring completes.
8. Test the acceptance/rejection matrix and verify no side effects occur when validation fails.

## 13. Key takeaways

- Not every abstraction is compatible with every implementor; express the capability each abstraction requires.
- Use capability interfaces and typed constructors so the compiler eliminates invalid combinations whenever possible.
- When the renderer is selected at runtime, the factory must validate capabilities before creating and returning the object to the client.
- For runtime constraints, add a validator returning clear outcomes and reasons; validate before side effects whenever possible.
- Reject early with actionable messages instead of blind casts, returning `null`, waiting for late failures, or silent fallbacks.
- Test both valid and invalid combinations to protect the boundary between abstraction and implementor as the system grows.
