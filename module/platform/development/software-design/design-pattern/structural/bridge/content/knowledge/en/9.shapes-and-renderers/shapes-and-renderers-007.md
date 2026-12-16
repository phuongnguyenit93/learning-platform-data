# Adding a New Renderer and Verifying Existing Shape Types

Bridge allows adding a new display representation without modifying existing shape classes. To see this clearly, we build a system with two shape types—circle and rectangle—and multiple renderers with different representations. Then we add **JsonRenderer** and rerun both shape types using the same abstraction API.

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE** module, the abstraction side represents geometry and holds a reference to the **Renderer** implementor via composition. Shape classes determine the geometric data to draw; the renderer determines how to represent that data. When the two dimensions are separated properly, adding a new renderer does not force editing **Circle** or **Rectangle**.

## Two Dimensions of Variation in the Example

We have two independent axes of change:

| Dimension | Bridge Role | Classes |
|---|---|---|
| Shape type | Abstraction / Refined Abstraction | **Shape**, **Circle**, **Rectangle** |
| Display mechanism | Implementor / Concrete Implementor | **Renderer**, **TextRenderer**, **SvgRenderer**, **JsonRenderer** |

**Shape** provides the common **draw()** API. Each shape holds a **Renderer** and delegates converting data into output. **Circle** knows its radius; **Rectangle** knows its width and height. They do not need to know whether the output will be text, SVG, or JSON.

Class diagram:

~~~mermaid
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
        +renderCircle(radius) String
        +renderRectangle(width, height) String
    }
    class TextRenderer
    class SvgRenderer
    class JsonRenderer
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape o--> Renderer : composition
    Renderer <|.. TextRenderer
    Renderer <|.. SvgRenderer
    Renderer <|.. JsonRenderer
~~~

**Renderer** is the contract of the implementation dimension. In the example, the contract has one operation for each current shape type. Every concrete renderer must provide a representation for both circle and rectangle.

## Defining the Abstraction and Implementor

The **Renderer** interface describes the operations a renderer must execute:

~~~java
interface Renderer {
    String renderCircle(double radius);
    String renderRectangle(double width, double height);
}
~~~

The abstract **Shape** class holds a reference to the interface. Its constructor requires a valid renderer and provides controlled access to subclasses:

~~~java
import java.util.Objects;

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
~~~

Two refined abstractions hold geometric data and invoke the right operation on the renderer:

~~~java
final class Circle extends Shape {
    private final double radius;

    Circle(Renderer renderer, double radius) {
        super(renderer);
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException(
                    "Radius must be finite and greater than 0.");
        }
        this.radius = radius;
    }

    @Override
    public String draw() {
        return renderer().renderCircle(radius);
    }
}

final class Rectangle extends Shape {
    private final double width;
    private final double height;

    Rectangle(Renderer renderer, double width, double height) {
        super(renderer);
        if (!Double.isFinite(width) || width <= 0
                || !Double.isFinite(height) || height <= 0) {
            throw new IllegalArgumentException(
                    "Width and height must be finite and greater than 0.");
        }
        this.width = width;
        this.height = height;
    }

    @Override
    public String draw() {
        return renderer().renderRectangle(width, height);
    }
}
~~~

Dimension validation lives in the abstraction because it is a geometric invariant, independent of output format. The renderer receives already-validated data and focuses on representation.

## Existing Renderers

Suppose the system already has text and SVG renderers. **TextRenderer** produces readable strings in logs or terminals:

~~~java
import java.util.Locale;

final class TextRenderer implements Renderer {
    @Override
    public String renderCircle(double radius) {
        return String.format(
                Locale.ROOT, "Circle(radius=%.1f)", radius);
    }

    @Override
    public String renderRectangle(double width, double height) {
        return String.format(
                Locale.ROOT,
                "Rectangle(width=%.1f, height=%.1f)",
                width, height);
    }
}
~~~

**SvgRenderer** converts data into SVG elements:

~~~java
import java.util.Locale;

final class SvgRenderer implements Renderer {
    @Override
    public String renderCircle(double radius) {
        double diameter = radius * 2;
        return String.format(
                Locale.ROOT,
                "<svg viewBox=\"0 0 %.1f %.1f\">"
                + "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\"/>"
                + "</svg>",
                diameter, diameter, radius, radius, radius);
    }

    @Override
    public String renderRectangle(double width, double height) {
        return String.format(
                Locale.ROOT,
                "<svg viewBox=\"0 0 %.1f %.1f\">"
                + "<rect x=\"0\" y=\"0\" width=\"%.1f\" height=\"%.1f\"/>"
                + "</svg>",
                width, height, width, height);
    }
}
~~~

Both renderers obey **Renderer**, yet produce two different formats. Shape classes do not need to change when the application chooses another renderer.

## Adding JsonRenderer

Suppose a new requirement is exporting geometric data as JSON to send over an API or save as interchange data. We only need to add a new concrete implementor:

~~~java
final class JsonRenderer implements Renderer {
    @Override
    public String renderCircle(double radius) {
        return "{\"shape\":\"circle\",\"radius\":"
                + Double.toString(radius) + "}";
    }

    @Override
    public String renderRectangle(double width, double height) {
        return "{\"shape\":\"rectangle\",\"width\":"
                + Double.toString(width)
                + ",\"height\":" + Double.toString(height) + "}";
    }
}
~~~

**JsonRenderer** implements the exact same contract that **TextRenderer** and **SvgRenderer** use. **Circle** and **Rectangle** do not need to import, instantiate, or check **JsonRenderer**. They continue calling **Renderer.renderCircle(...)** or **Renderer.renderRectangle(...)**.

In the example, output data only contains numbers and fixed shape names, so arbitrary string escaping is unnecessary. If JSON later includes user-entered labels, use a JSON library to encode values properly instead of manual string concatenation.

## Running All Shape Types with Each Renderer

The composition root instantiates concrete renderers and pairs them with shapes. A client method accepts the **Renderer** interface, then creates both shape types and invokes the shared **draw()** API:

~~~java
import java.util.List;

public class ShapesBridgeDemo {
    public static void main(String[] args) {
        List<Renderer> renderers = List.of(
                new TextRenderer(),
                new SvgRenderer(),
                new JsonRenderer());

        for (Renderer renderer : renderers) {
            chayVoiRenderer(renderer);
        }
    }

    private static void chayVoiRenderer(Renderer renderer) {
        System.out.println();
        System.out.println("Renderer: "
                + renderer.getClass().getSimpleName());

        List<Shape> shapes = List.of(
                new Circle(renderer, 5.0),
                new Rectangle(renderer, 4.0, 3.0));

        for (Shape shape : shapes) {
            System.out.println(shape.draw());
        }
    }
}
~~~

Each shape object holds the same renderer passed into its constructor. The **chayVoiRenderer** method depends only on the **Renderer** interface and the **Shape** abstraction; it has no **if** branches on renderer type or shape type. The loop calls **draw()** on every **Shape**, dynamic dispatch selects **Circle**'s or **Rectangle**'s method, and the concrete renderer produces the output.

The Java code blocks above belong to the same package and can be placed in separate source files such as **Renderer.java**, **Shape.java**, **Circle.java**, **Rectangle.java**, **TextRenderer.java**, **SvgRenderer.java**, **JsonRenderer.java**, and **ShapesBridgeDemo.java**. Each block includes imports at the top of its respective file; when combining into one file, gather imports at the top of the file and declare each only once. **ShapesBridgeDemo** is the public class, so the main runnable file must be named **ShapesBridgeDemo.java**.

## Expected Run Output

With circle radius **5.0** and rectangle width **4.0** and height **3.0**, the output looks like:

~~~text
Renderer: TextRenderer
Circle(radius=5.0)
Rectangle(width=4.0, height=3.0)

Renderer: SvgRenderer
<svg viewBox="0 0 10.0 10.0"><circle cx="5.0" cy="5.0" r="5.0"/></svg>
<svg viewBox="0 0 4.0 3.0"><rect x="0" y="0" width="4.0" height="3.0"/></svg>

Renderer: JsonRenderer
{"shape":"circle","radius":5.0}
{"shape":"rectangle","width":4.0,"height":3.0}
~~~

The output shows that both shape types run with all three renderers. When adding **JsonRenderer**, the code for **Circle**, **Rectangle**, and **Shape** stays untouched. The only additions needed are the new renderer class and registering it at the composition root.

## Regression Testing Across All Combinations

Adding a new renderer requires verifying two things: the new renderer supports all existing shape types, and old renderers still produce the same results as before. JUnit 5 can be used to verify the shared contract:

~~~java
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class ShapeRendererContractTest {
    private List<Renderer> allRenderers() {
        return List.of(
                new TextRenderer(),
                new SvgRenderer(),
                new JsonRenderer());
    }

    @Test
    void moiRendererDeVeDuocTatCaLoaiHinhHienCo() {
        for (Renderer renderer : allRenderers()) {
            Shape circle = new Circle(renderer, 5.0);
            Shape rectangle = new Rectangle(renderer, 4.0, 3.0);

            assertNotNull(circle.draw());
            assertFalse(circle.draw().isBlank());
            assertNotNull(rectangle.draw());
            assertFalse(rectangle.draw().isBlank());
        }
    }

    @Test
    void jsonRendererTraVeDuLieuDungChoHaiLoaiHinh() {
        Renderer renderer = new JsonRenderer();

        assertEquals(
                "{\"shape\":\"circle\",\"radius\":5.0}",
                new Circle(renderer, 5.0).draw());
        assertEquals(
                "{\"shape\":\"rectangle\",\"width\":4.0,\"height\":3.0}",
                new Rectangle(renderer, 4.0, 3.0).draw());
    }

    @Test
    void rendererSvgCuVanVeDungPhanTu() {
        Renderer renderer = new SvgRenderer();

        assertTrue(new Circle(renderer, 5.0).draw().contains("<circle"));
        assertTrue(new Rectangle(renderer, 4.0, 3.0)
                .draw().contains("<rect"));
    }

    @Test
    void rendererVanBanCuVanTraVeMoTaHinh() {
        Renderer renderer = new TextRenderer();

        assertEquals(
                "Circle(radius=5.0)",
                new Circle(renderer, 5.0).draw());
        assertEquals(
                "Rectangle(width=4.0, height=3.0)",
                new Rectangle(renderer, 4.0, 3.0).draw());
    }
}
~~~

The first test is a contract test: every renderer must handle every existing shape type and return a non-empty result. The remaining tests verify the concrete JSON format and protect existing SVG and text behavior. If a new renderer fails to support an operation in the contract, the failure surfaces immediately in the contract test rather than only appearing in a rarely used configuration.

Expand the test matrix when adding shape types or renderers. With **n** shape types and **m** renderers, there are **n × m** combinations to consider. Not every combination necessarily needs a separate integration test, but every abstraction/implementor pair must have at least one appropriate contract check.

## What If a New Shape Type Is Added?

In the current contract, **Renderer** has dedicated methods for circle and rectangle. If **Triangle** is added, we must decide how to extend the contract. A direct option is adding **renderTriangle(...)** to **Renderer**, then updating all concrete renderers to implement the new operation. This shows that Bridge separates two dimensions of change without eliminating the relationship between the contract and implementors: contract changes still need to be implemented in every concrete class.

If many arbitrary shape types are expected, the implementor can be designed at a more general primitive level, such as **drawPath(...)** or accepting an intermediate geometric model. In that case, weigh the complexity of the intermediate model, the expressive power of each renderer, and data validation. Do not over-generalize the interface prematurely if the system only has a few stable shape types.

## Common Mistakes When Adding a Renderer

| Mistake | Consequence | Fix |
|---|---|---|
| Adding **if (renderer instanceof JsonRenderer)** branches to **Circle** | Abstraction knows concrete implementors and must be edited when a new renderer arrives. | Call operations through the **Renderer** interface. |
| Letting **JsonRenderer** accept **Circle** and **Rectangle** directly | Implementation depends back on refined abstractions. | Have the renderer receive geometric data through the defined contract. |
| Only testing circles with the new renderer | Unimplemented or buggy rectangle operations may go unnoticed. | Run contract tests across all existing shape types. |
| Only testing the new renderer and skipping old renderers | Contract or configuration changes can break legacy output. | Keep regression tests for existing concrete renderers. |
| Mixing dimension validation into each renderer | Renderers might accept different data ranges. | Put geometric invariants in the abstraction or geometric data types. |
| Putting formatting logic into **Shape.draw()** | Every shape must know every output format. | Have **Shape** delegate representation to the renderer. |

## Steps to Add a Renderer in a Project

When adding a new display representation, you can follow this sequence:

1. Read the **Renderer** interface and identify all operations that implementors must support.
2. Create a new concrete renderer class and implement every method in the contract.
3. Convert geometric data into the new format; preserve the meaning and measurement units of the data.
4. Register the renderer at the composition root or factory.
5. Run contract tests for all shape types with the new renderer.
6. Run regression tests for existing renderers.
7. Review clients to ensure no branching on renderer class names appears.

This example illustrates adding a renderer without modifying shape classes. When the **Renderer** contract is stable and concrete implementors adhere to the same semantics, the abstraction side can continue evolving independently. That is the core benefit of Bridge when a system needs multiple shape types and multiple display representations.

For examples using **List.of** and **String.isBlank** in the tests, use JDK 11 or later. Place the test file in a separate test source root. To compile the demo without JUnit, run **javac Renderer.java Shape.java Circle.java Rectangle.java TextRenderer.java SvgRenderer.java JsonRenderer.java ShapesBridgeDemo.java**, then run **java ShapesBridgeDemo**. To run the contract test, add JUnit 5 to the project's test classpath.
