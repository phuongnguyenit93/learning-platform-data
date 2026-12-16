# Identifying Shape as the Abstraction and Renderer as the Implementation Contract

An intuitive way to recognize the **Bridge** design pattern is to look at a shape-drawing system. On the functional side, there are shape types such as **Circle** and **Rectangle**. On the technology side, there are drawing mechanisms such as SVG or text output. The client wants to request that a shape be drawn without needing to know which technology will represent that shape.

In this structure, **Shape is the abstraction**: it describes a shape and provides a high-level operation such as **draw()**. **Renderer is the implementor contract**: it defines the operations that Shape needs in order to delegate drawing to the implementation. The **Circle** and **Rectangle** classes extend Shape; **SvgRenderer** and **TextRenderer** implement the Renderer contract.

The bridge connecting the two sides is composition. Each Shape holds a **Renderer** reference passed in when the object is created. When the client calls **draw()**, Shape forwards the geometric data to the renderer. As a result, the same shape type can use many different renderers.

## 1. Identifying the Two Dimensions in the Example

Ask two questions when reading the requirements:

1. **What shape is the object to be drawn?** This is the functional or abstraction dimension. For example: circle, rectangle.
2. **How is the shape represented or drawn?** This is the implementation dimension. For example: SVG, text drawing commands, or another graphics backend.

| Bridge Role | Responsibility | Class in Example |
|---|---|---|
| Abstraction | Holds the high-level functional contract and implementor reference | **Shape** |
| Refined Abstraction | Specializes the geometry and data of each shape | **Circle**, **Rectangle** |
| Implementor | Defines the drawing operations needed by Shape | **Renderer** |
| Concrete Implementor | Executes drawing operations according to a specific technology | **SvgRenderer**, **TextRenderer** |

The two dimensions have different reasons to change:

- Adding a shape type is a change in the geometric model or application functionality.
- Adding a renderer is a change in representation or output technology.

For example, the application might need to add a circle while still using SVG and text output. Conversely, the application might need to add a new renderer without changing how **Circle** stores its center point and radius.

## 2. Class Structure and Relationship Between the Two Dimensions

The diagram below shows two independent type hierarchies. Inheritance arrows stay within each hierarchy; the line from **Shape** to **Renderer** represents holding a reference and delegating.

~~~mermaid
classDiagram
    class Shape {
        <<Abstraction>>
        #Renderer renderer
        +draw() String
    }
    class Circle {
        -double x
        -double y
        -double radius
        +draw() String
    }
    class Rectangle {
        -double x
        -double y
        -double width
        -double height
        +draw() String
    }
    class Renderer {
        <<Implementor>>
        +renderCircle(x, y, radius) String
        +renderRectangle(x, y, width, height) String
    }
    class SvgRenderer
    class TextRenderer

    Shape <|-- Circle
    Shape <|-- Rectangle
    Renderer <|.. SvgRenderer
    Renderer <|.. TextRenderer
    Shape --> Renderer : has-a / delegates
~~~

**Shape** does not inherit from **Renderer**, and **SvgRenderer** does not inherit from **Circle**. The two type trees represent two different dimensions. A **Circle** object has a **Renderer**; it uses that contract to draw its own circle.

Do not confuse **Renderer** with a superclass of shapes. Renderer does not describe a type of shape; it describes the capability to perform drawing operations. Similarly, **Shape** does not need to know how to write SVG tags or issue concrete graphics commands.

## 3. High-Level Shape API and Renderer Contract

The abstraction side's API should speak in the client's language:

- **Shape.draw()** requests drawing the current shape.
- **Circle** stores the center point and radius.
- **Rectangle** stores position, width, and height.

The implementor's API describes the drawing operations that Shape needs:

- **renderCircle(x, y, radius)** represents a circle from geometric data.
- **renderRectangle(x, y, width, height)** represents a rectangle from geometric data.

The two APIs do not need to match. The client only calls **draw()**; the concrete shape class delegates to the appropriate **Renderer** operation. The renderer converts the data into output according to its technology.

The Renderer contract must agree on the meaning of parameters and results. For instance, coordinates and dimensions all use the same unit; radius, width, and height must be positive; and the returned result is a representation fragment that can be used in the renderer's output. Each concrete renderer may use different syntax, but must preserve the geometric meaning sent by Shape.

## 4. Java Example: Shape Combined with Multiple Renderers

The following code illustrates Bridge in Java. Two renderers return strings so we can observe the same shape represented in two ways. In a real graphics application, the return value could be replaced with writing to SVG, a canvas, a bitmap, or another drawing target.

~~~java
import java.util.Locale;
import java.util.Objects;

// Implementor: implementation contract for drawing operations.
interface Renderer {
    String renderCircle(double x, double y, double radius);

    String renderRectangle(
            double x, double y, double width, double height);
}

// Concrete Implementor: generates SVG elements.
final class SvgRenderer implements Renderer {
    @Override
    public String renderCircle(double x, double y, double radius) {
        return String.format(
                Locale.ROOT,
                "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" />",
                x, y, radius);
    }

    @Override
    public String renderRectangle(
            double x, double y, double width, double height) {
        return String.format(
                Locale.ROOT,
                "<rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\" />",
                x, y, width, height);
    }
}

// Concrete Implementor: generates textual geometric descriptions.
final class TextRenderer implements Renderer {
    @Override
    public String renderCircle(double x, double y, double radius) {
        return String.format(
                Locale.ROOT,
                "Circle(center=(%.1f, %.1f), radius=%.1f)",
                x, y, radius);
    }

    @Override
    public String renderRectangle(
            double x, double y, double width, double height) {
        return String.format(
                Locale.ROOT,
                "Rectangle(origin=(%.1f, %.1f), size=%.1f x %.1f)",
                x, y, width, height);
    }
}

// Abstraction: represents a shape and holds a Renderer.
abstract class Shape {
    protected final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    public abstract String draw();
}

// Refined Abstraction: circle.
final class Circle extends Shape {
    private final double x;
    private final double y;
    private final double radius;

    Circle(Renderer renderer, double x, double y, double radius) {
        super(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.x = x;
        this.y = y;
        this.radius = radius;
    }

    @Override
    public String draw() {
        return renderer.renderCircle(x, y, radius);
    }
}

// Refined Abstraction: rectangle.
final class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(
            Renderer renderer,
            double x, double y, double width, double height) {
        super(renderer);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException(
                    "width and height must be positive");
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public String draw() {
        return renderer.renderRectangle(x, y, width, height);
    }
}

public class ShapesAndRenderersDemo {
    public static void main(String[] args) {
        Renderer svg = new SvgRenderer();
        Renderer text = new TextRenderer();

        Shape svgCircle = new Circle(svg, 10, 20, 5);
        Shape textCircle = new Circle(text, 10, 20, 5);
        Shape svgRectangle = new Rectangle(svg, 0, 0, 30, 15);
        Shape textRectangle = new Rectangle(text, 0, 0, 30, 15);

        System.out.println(svgCircle.draw());
        System.out.println(textCircle.draw());
        System.out.println(svgRectangle.draw());
        System.out.println(textRectangle.draw());
    }
}
~~~

Observe the four objects in **main**:

| Object | Shape Dimension | Renderer Dimension |
|---|---|---|
| **svgCircle** | **Circle** | **SvgRenderer** |
| **textCircle** | **Circle** | **TextRenderer** |
| **svgRectangle** | **Rectangle** | **SvgRenderer** |
| **textRectangle** | **Rectangle** | **TextRenderer** |

The two circle objects use the same geometric data yet produce different representations. Similarly, one **SvgRenderer** can be used by both **Circle** and **Rectangle**. Classes like **SvgCircle**, **TextCircle**, **SvgRectangle**, or **TextRectangle** are not needed.

## 5. Why Composition Avoids Combination Classes

If both shape types and technologies are merged into the same inheritance hierarchy, each combination may require a separate class:

| Shape Type | SVG | Text |
|---|---|---|
| Circle | **SvgCircle** | **TextCircle** |
| Rectangle | **SvgRectangle** | **TextRectangle** |

With 3 shape types and 4 renderers, merging the two dimensions can lead to 3 × 4 = 12 combined classes. When adding a renderer, combined classes must be considered for every shape. When adding a shape, combined classes must be considered for every renderer.

Bridge keeps variations in two separate type hierarchies. With 3 shape classes and 4 renderers, we can have 3 shape classes plus 4 renderer classes, and create combinations by passing a renderer into Shape's constructor. Many objects may be instantiated, but the number of classes to maintain does not need to grow across every combination.

Bridge does not automatically guarantee that all dimensions are always completely independent. The Renderer contract in the example has a dedicated method per shape. When adding **Triangle**, we may need to add **renderTriangle()** and update every renderer. That is a dependency at the primitive contract level. If the system expects to add many shape types frequently, consider a more neutral geometric contract such as **renderPath(path, style)**, so Shapes convert geometry into a shared path and renderers only process that path.

Choose the abstraction level according to real needs. An interface of explicit primitives is easy to understand when the shape set is relatively stable. A general **Path** model is useful when geometry must extend independently of technology, though it also requires clearly defining path commands, units, colors, and transformation rules.

## 6. How to Identify Bridge in a Codebase

When examining an existing drawing system, look for these signs:

1. **An abstraction with geometric data and a high-level API.** For example, **Shape** has **draw()**, **Circle** has radius, **Rectangle** has width and height.
2. **An implementation contract held by the abstraction via composition.** For example, the **Renderer renderer** field in **Shape**.
3. **Multiple implementation classes implementing that same contract.** For example, **SvgRenderer** and **TextRenderer**.
4. **High-level methods delegating through the contract.** **Circle.draw()** calls **renderer.renderCircle()** instead of constructing SVG tags itself.
5. **No dependency on concrete renderer classes inside shape classes.** The constructor receives **Renderer**, without calling **new SvgRenderer()** itself.

If you see **Circle** building SVG strings itself, **Rectangle** writing canvas commands itself, or each shape class having an **if/else** branch to select technology, the two dimensions are mixed. Representation logic can be extracted into Renderer while Shape passes geometric data through the contract.

## 7. Common Design Mistakes

- **Shape instantiating a concrete renderer itself.** For example, **new SvgRenderer()** inside **Circle** forces modifying the shape class whenever technology changes. Pass **Renderer** via constructor or a factory.
- **Renderer depending on concrete shape classes.** If **SvgRenderer** takes a **Circle** and reads its internal fields, it must know the abstraction's structure. Have Shape pass the needed geometric values through the contract.
- **Swapping the roles of the two dimensions.** **Circle** is not an implementor and **SvgRenderer** is not a refined abstraction. Classify by responsibility: shape is functionality, renderer is how it is carried out.
- **A contract lacking capability for all shapes.** If adding a new shape forces the renderer to guess or receive incomplete data, revisit the primitive API or neutral geometric model.
- **Using Bridge when there is only one dimension of variation.** If the application only has one shape and one stable drawing method, two hierarchies may be unnecessary structure.
- **Confusing swapping renderers with changing shapes.** Replacing **SvgRenderer** with **TextRenderer** does not turn a circle into a rectangle; it only changes how the circle is represented.

## 8. Swapping Renderers and Extending the System

In the example, the renderer is passed into the constructor, so the representation can be chosen as soon as the shape is created:

~~~java
Shape circleAsSvg = new Circle(new SvgRenderer(), 5, 5, 3);
Shape circleAsText = new Circle(new TextRenderer(), 5, 5, 3);
~~~

The two objects have the same geometric type but different implementations. If you want to swap the renderer on the same object at runtime, **Shape** can hold an updatable reference and provide a controlled replacement method. This is an optional addition; Bridge still works when the renderer is fixed at initialization.

When adding **PdfRenderer**, **Circle** and **Rectangle** can still use the new renderer if it fully implements the contract. When adding **Triangle**, the new class extends **Shape** and uses the existing Renderer contract if the contract already expresses the required geometry. If not yet sufficient, adjust the contract or move to a neutral geometric model as analyzed.

Creating valid combinations should be placed in a factory or composition root when the application has many configuration rules. Clients can request a configured **Shape** without knowing concrete implementation classes.

## 9. Self-Check

**Scenario A:** An application has **Circle**, **Rectangle**, and **Triangle**. Each shape can be exported to SVG or sent to a canvas backend. What are the two dimensions of variation?

**Hint:** The shape types are the abstraction dimension; SVG and canvas are the implementor dimension. **Shape** holds a **Renderer** reference and delegates representation.

**Scenario B:** **Circle** directly calls **graphics.fillOval(...)**, and **Rectangle** directly calls **graphics.fillRect(...)**. When wanting to add SVG, the team has to edit all shape classes. Which part should be extracted?

**Hint:** Graphics API calls belong to the implementation dimension. Move them into the **Renderer** contract; let **Circle** and **Rectangle** send geometric data through that contract.

**Scenario C:** One **SvgRenderer** is used by both **Circle** and **Rectangle**. Does this require the renderer to know which object is calling it?

**Hint:** Not necessarily. Shape calls the appropriate contract operation and passes geometric data. Renderer only executes the corresponding operation and does not need to hold a back-reference to Shape.

When identifying Bridge through the Shape and Renderer example, look for two separate answers: **which shape is being modeled** and **how the shape is being represented**. If shape types and renderers reside in two separate type hierarchies, connected via an implementor reference and delegating calls, you have found the core structure of Bridge.
