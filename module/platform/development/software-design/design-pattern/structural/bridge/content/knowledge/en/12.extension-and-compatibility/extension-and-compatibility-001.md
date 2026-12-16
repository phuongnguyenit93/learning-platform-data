# Adding a RefinedAbstraction Using Existing Operations in the Contract

One benefit of Bridge is that you can extend the abstraction hierarchy without modifying existing concrete implementors. When a new high-level behavior can be built from operations already present in `Implementor`, you only need to add a `Refined Abstraction` class and compose those operations according to the new rule.

For example, a drawing system already has `Shape` and two backends: `SvgRenderer` and `RasterRenderer`. The `DrawingBackend` contract provides the `drawCircle(...)` operation. Later, the application needs a circle with a halo (`HaloCircle`). You can draw the outer halo and then draw the core by calling `drawCircle(...)` twice. Both existing renderers still satisfy the requirement and do not need to know about the `HaloCircle` class.

## Extending the abstraction side while keeping the implementation side unchanged

Before the extension, the structure has the following roles:

- `Shape` is the Abstraction, holding a reference to `DrawingBackend`.
- `Circle` is an existing Refined Abstraction.
- `DrawingBackend` is the Implementor contract with the operation for drawing a circle.
- `SvgRenderer` and `RasterRenderer` are Concrete Implementors.

We want to add `HaloCircle` with a high-level behavior: draw a large circle for the halo, then draw a smaller circle for the core. This requirement only needs the existing `drawCircle` operation.

```mermaid
classDiagram
    class Shape {
        <<abstract>>
        -DrawingBackend backend
        +draw()
    }
    class Circle {
        +draw()
    }
    class HaloCircle {
        +draw()
    }
    class DrawingBackend {
        <<interface>>
        +drawCircle(x, y, radius, color)
    }
    class SvgRenderer {
        +drawCircle(...)
    }
    class RasterRenderer {
        +drawCircle(...)
    }
    Shape <|-- Circle
    Shape <|-- HaloCircle
    Shape --> DrawingBackend : references / delegates
    DrawingBackend <|.. SvgRenderer
    DrawingBackend <|.. RasterRenderer
```

The extension point lies on the abstraction side: `HaloCircle` adds a new way of representing a shape. The implementation side still only needs to know how to draw a circle given coordinates, a radius, and a color. There is no reason to add `drawHaloCircle()` to the contract if the halo behavior is simply a composition of already-supported circle operations.

## Confirming the existing contract is sufficient to express the new behavior

Before writing the new class, translate the requirement into primitive operations:

| Step of `HaloCircle.draw()` | Implementor operation | Input data |
|---|---|---|
| Draw outer halo | `drawCircle(...)` | Center, larger radius, halo color |
| Draw core | `drawCircle(...)` | Same center, smaller radius, core color |

Both operations are already in the current contract. If `SvgRenderer` and `RasterRenderer` have both defined the same semantics for `drawCircle`, both can execute `HaloCircle` without any changes.

A sufficient contract is not just about matching method signatures. Implementors must share a consistent understanding of coordinate units, radius meaning, color format, and the effect of each call. This example assumes coordinates and radii use the same logical units, colors are passed explicitly, and each call adds a circle to the output. If a renderer clears previous content on every draw call, two calls will not produce the halo and core as intended; in that case, the contract semantics must be revisited.

## Java example: adding HaloCircle without modifying renderers

Here is the state of the system after adding the new class. `DrawingBackend`, `SvgRenderer`, and `RasterRenderer` are existing components. The `HaloCircle` class is added to the `Shape` hierarchy and uses only the existing method.

```java
import java.util.Objects;

// Existing Implementor contract.
interface DrawingBackend {
    void drawCircle(double centerX, double centerY,
                    double radius, String color);
}

// Existing Concrete Implementor: does not need to know about HaloCircle.
class SvgRenderer implements DrawingBackend {
    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        System.out.printf(
                "SVG circle: center=(%.1f, %.1f), radius=%.1f, fill=%s%n",
                centerX, centerY, radius, color);
    }
}

// Existing Concrete Implementor: also does not need to know about HaloCircle.
class RasterRenderer implements DrawingBackend {
    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        System.out.printf(
                "Raster circle: center=(%.1f, %.1f), radius=%.1f, color=%s%n",
                centerX, centerY, radius, color);
    }
}

// Existing Abstraction.
abstract class Shape {
    private final DrawingBackend backend;

    protected Shape(DrawingBackend backend) {
        this.backend = Objects.requireNonNull(backend, "backend");
    }

    protected final DrawingBackend backend() {
        return backend;
    }

    public abstract void draw();
}

// Existing Refined Abstraction.
class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;
    private final String color;

    Circle(DrawingBackend backend, double centerX, double centerY,
           double radius, String color) {
        super(backend);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.radius = radius;
        this.color = Objects.requireNonNull(color, "color");
    }

    @Override
    public void draw() {
        backend().drawCircle(centerX, centerY, radius, color);
    }
}

// New Refined Abstraction: coordinates two existing operations.
class HaloCircle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double outerRadius;
    private final double innerRadius;
    private final String haloColor;
    private final String coreColor;

    HaloCircle(DrawingBackend backend, double centerX, double centerY,
               double outerRadius, double innerRadius,
               String haloColor, String coreColor) {
        super(backend);
        if (innerRadius <= 0 || outerRadius <= innerRadius) {
            throw new IllegalArgumentException(
                    "radii must satisfy 0 < innerRadius < outerRadius");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.outerRadius = outerRadius;
        this.innerRadius = innerRadius;
        this.haloColor = Objects.requireNonNull(haloColor, "haloColor");
        this.coreColor = Objects.requireNonNull(coreColor, "coreColor");
    }

    @Override
    public void draw() {
        // Draw the larger circle first so the smaller one sits on top.
        backend().drawCircle(centerX, centerY, outerRadius, haloColor);
        backend().drawCircle(centerX, centerY, innerRadius, coreColor);
    }
}

// Client depends on Shape and does not need changes when adding HaloCircle.
class Canvas {
    public void render(Shape shape) {
        shape.draw();
    }
}

public class BridgeExtensionDemo {
    public static void main(String[] args) {
        Canvas canvas = new Canvas();

        Shape plainCircle =
                new Circle(new SvgRenderer(), 20, 20, 8, "navy");
        Shape svgHalo = new HaloCircle(
                new SvgRenderer(), 20, 20, 12, 7, "lightblue", "navy");
        Shape rasterHalo = new HaloCircle(
                new RasterRenderer(), 40, 40, 10, 6, "yellow", "black");

        canvas.render(plainCircle);
        canvas.render(svgHalo);
        canvas.render(rasterHalo);
    }
}
```

Sample output:

```text
SVG circle: center=(20.0, 20.0), radius=8.0, fill=navy
SVG circle: center=(20.0, 20.0), radius=12.0, fill=lightblue
SVG circle: center=(20.0, 20.0), radius=7.0, fill=navy
Raster circle: center=(40.0, 40.0), radius=10.0, color=yellow
Raster circle: center=(40.0, 40.0), radius=6.0, color=black
```

`HaloCircle` works with both renderers. The new class only needs to call `drawCircle` twice in the right order. `SvgRenderer` and `RasterRenderer` do not check `instanceof HaloCircle`, do not import this class, and do not need any new methods.

## Why do existing clients and implementors remain compatible?

The client `Canvas` accepts a `Shape` and calls `draw()`. `HaloCircle` conforms to that abstraction, so existing clients can use it without knowing its concrete class. This is substitutability on the abstraction side.

Both existing renderers continue to implement the same `DrawingBackend`. `HaloCircle` only uses published operations, so each renderer performs the underlying work in its own way. This is reusability on the implementation side.

| Component | Changed when adding `HaloCircle`? | Reason |
|---|---|---|
| `DrawingBackend` | No | `drawCircle` is already sufficient to express the new behavior. |
| `SvgRenderer` | No | Already knows how to draw a circle according to the contract. |
| `RasterRenderer` | No | Already knows how to draw a circle according to the contract. |
| `Shape` | No | The `draw()` API remains suitable. |
| `Canvas` | No | The client works with the `Shape` type. |
| `HaloCircle` | Newly added | Contains the rule coordinating the two primitive operations. |

The composition root or shape-creation site simply instantiates `HaloCircle` with the chosen renderer. If a client needs an API specific to `HaloCircle`, it can depend on that refined abstraction type only where needed; clients that only need `Shape.draw()` still do not need to change.

## Process for adding a compatible Refined Abstraction

When there is a requirement for a new abstraction variant, follow this sequence:

1. **Describe the high-level behavior.** Identify what kind of object or operation the client needs to add and the specific rules of the new variant.
2. **Decompose into implementor operations.** List the required primitive calls in the exact order. In the example, the halo consists of two calls to `drawCircle`.
3. **Check against the existing contract.** Verify signatures, semantics, parameters, units, and side effects. Do not assume compatibility just because method names look similar.
4. **Create the new Refined Abstraction.** Extend `Abstraction`, accept the implementor through the constructor, and coordinate the existing operations.
5. **Keep implementation selection at the wiring point.** The client or factory instantiates `HaloCircle` with `SvgRenderer`, `RasterRenderer`, or another suitable implementor.
6. **Test order and data.** Use a fake implementor that records each call to verify that the new class passes the right arguments in the right sequence.
7. **Verify supported pairs.** Run contract tests across the implementors and verify the application's compatibility matrix.

## When are existing operations not enough?

Not every new behavior can be expressed using the current contract. When decomposing a requirement fails to find a combination of operations with matching semantics, choose one of the following paths:

- **Extend the shared Implementor contract** if the new operation is a foundational capability that every valid concrete implementor can provide. All implementing classes must be updated and tested, and the impact on clients of the interface must be evaluated.
- **Create a separate capability interface** if only a subset of implementors supports the new operation. A refined abstraction that needs that capability must accept that specific interface or have compatibility checked by a factory before creation.
- **Keep the behavior in the abstraction** if it is merely a business rule or a combination of existing primitives. Do not push a high-level operation like `drawHaloCircle` into the implementor just so the backend knows about a new shape type.

If you add an abstract method to a Java interface, existing implementing classes may fail to compile until updated. A `default` method can preserve source compatibility in some cases, but it does not automatically guarantee appropriate semantics for every implementor. Use it only when there is a default implementation that conforms to the contract and every concrete class can accept that behavior.

Do not force an implementor that does not support a new capability to return dummy values, ignore the operation, or throw `UnsupportedOperationException` just to make it look compatible. Express capabilities and valid pairs explicitly.

## Testing the new Refined Abstraction

A `RecordingBackend` can record each operation requested by the abstraction:

```java
import java.util.ArrayList;
import java.util.List;

class RecordingBackend implements DrawingBackend {
    private final List<String> calls = new ArrayList<String>();

    @Override
    public void drawCircle(double x, double y,
                           double radius, String color) {
        calls.add(radius + ":" + color);
    }

    public List<String> calls() {
        return calls;
    }
}
```

For `HaloCircle`, tests can assert that the call list contains the outer radius and halo color first, followed by the inner radius and core color. This test focuses on the rule of the refined abstraction without depending on SVG or raster output.

In addition, run the same contract tests for `SvgRenderer` and `RasterRenderer` to confirm each class still adheres to `drawCircle` semantics. An integration test can construct `HaloCircle` with each renderer and confirm that no changes to existing configuration or clients are required.

## Mistakes to avoid when extending

- **Adding an implementor operation for every high-level variant.** This bloats the interface and forces all backends to change even when existing primitives are sufficient.
- **Putting coordination logic into a concrete implementor.** `SvgRenderer` should not know how `HaloCircle` combines its halo and core.
- **Modifying the client to inspect the new class.** If the client only needs `draw()`, keep accepting `Shape` and let polymorphism handle the variant.
- **Ignoring operation ordering.** A behavior composed of multiple primitives can produce different results if the call order changes.
- **Assuming every implementor is compatible without checking semantics.** Backends must share the same understanding of units, colors, state, and the effect of each call.
- **Using inheritance to combine both dimensions.** Do not create `SvgHaloCircle` and `RasterHaloCircle`; pass the backend into `HaloCircle` via composition.

## Distinguishing from Adapter and Strategy

Bridge allows adding `HaloCircle` on the abstraction side and combining it with existing renderers through the `DrawingBackend` contract. Adapter is needed if a legacy drawing library has an API incompatible with `drawCircle`; the adapter converts that API to the shared contract. Strategy fits if you want to swap the algorithm for computing the halo effect—such as how colors or radii are calculated—while keeping the shape type and renderer unchanged.

When a new behavior can be expressed using existing implementor operations, prefer adding a Refined Abstraction and keeping the contract stable. This extension approach lets the abstraction hierarchy evolve while existing concrete implementors and clients continue to work.
