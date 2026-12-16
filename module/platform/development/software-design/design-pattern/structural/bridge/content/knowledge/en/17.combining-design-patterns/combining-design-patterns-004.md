# Bridge and Abstract Factory: Instantiating Components Belonging to a Compatible Family

The **Bridge** design pattern decouples an abstraction from its implementation so that two dimensions of variation can evolve independently. When a system has multiple concrete implementors and each implementor requires additional supporting components of its own, creating the right combination of objects also becomes a responsibility to manage. **Abstract Factory** can take on that role: it creates a family of related and mutually compatible objects.

The running example in this article is a shape-drawing application. On the Bridge side, **Shape** serves as the abstraction, **Circle** and **Rectangle** as refined abstractions, and **Renderer** as the implementor contract. The application supports two backend families: SVG and PDF. Each family has its own renderer, color encoder, and text measurer. **SvgBackendFactory** creates SVG components; **PdfBackendFactory** creates compatible PDF components.

The two patterns have distinct roles:

- **Bridge** defines how Shape uses Renderer via composition and delegation.
- **Abstract Factory** decides to create the renderer together with supporting components belonging to the same backend family.

Abstract Factory does not replace Bridge. It helps instantiate and wire the right concrete objects so the Bridge structure works consistently.

## 1. Why Is Abstract Factory Needed Alongside Bridge?

If Bridge only has a simple implementor, the client can pass a renderer directly into Shape's constructor. However, a real-world backend may require several collaborating components:

- **Renderer** converts geometric data into output.
- **ColorCodec** converts a neutral color into the color representation understood by the backend.
- **TextMetrics** measures text dimensions according to the backend's rules.

These components must follow the same conventions. For example, a PDF renderer may expect ARGB color codes and text measurements in points. If it is accidentally paired with an SVG color codec or a measurer using different units, the output can be wrong even though every object implements its Java interface properly.

You could create the components with scattered instantiation statements in multiple places, but as the number of backends and components grows, clients have to remember which combinations are compatible. Abstract Factory centralizes this decision in one place.

| Backend Family | Renderer | ColorCodec | TextMetrics |
|---|---|---|---|
| SVG | SvgRenderer | SvgColorCodec | SvgTextMetrics |
| PDF | PdfRenderer | PdfColorCodec | PdfTextMetrics |

Components in the same row belong to one compatible family. Each concrete factory creates the products of that exact row.

## 2. Roles of Bridge and Abstract Factory in the Same Structure

In Bridge, **Shape** does not know the concrete backend. It only holds a reference of type **Renderer**. The Circle and Rectangle classes supply geometric data and then delegate rendering to the renderer.

Abstract Factory sits at the object-creation layer. The factory creates the renderer and supporting components of the same backend. The composition root obtains the product family and passes the renderer into Shape. Other services in the application can use the text measurer or color codec from the same family.

~~~mermaid
classDiagram
    class Shape {
        <<Bridge Abstraction>>
        -Renderer renderer
        +draw() String
    }
    class Circle
    class Rectangle
    class Renderer {
        <<Bridge Implementor>>
        +renderCircle(...)
        +renderRectangle(...)
    }
    class SvgRenderer
    class PdfRenderer
    class RenderBackendFactory {
        <<Abstract Factory>>
        +createColorCodec()
        +createTextMetrics()
        +createRenderer(...)
    }
    class SvgBackendFactory
    class PdfBackendFactory
    class ColorCodec {
        <<Abstract Product>>
    }
    class TextMetrics {
        <<Abstract Product>>
    }
    class RenderBackend {
        +renderer
        +colorCodec
        +textMetrics
    }

    Shape <|-- Circle
    Shape <|-- Rectangle
    Renderer <|.. SvgRenderer
    Renderer <|.. PdfRenderer
    Shape --> Renderer : Bridge composition
    RenderBackendFactory <|.. SvgBackendFactory
    RenderBackendFactory <|.. PdfBackendFactory
    RenderBackendFactory ..> Renderer : creates
    RenderBackendFactory ..> ColorCodec : creates
    RenderBackendFactory ..> TextMetrics : creates
    RenderBackend o-- Renderer
    RenderBackend o-- ColorCodec
    RenderBackend o-- TextMetrics
~~~

The diagram has two boundaries to distinguish:

1. **Shape → Renderer** is the Bridge relationship. It allows changing the implementation without changing the shape type.
2. **RenderBackendFactory → products** is the object-creation relationship of Abstract Factory. It ensures the renderer, codec, and measurer come from the same family.

The factory is not the superclass of Shape or Renderer, nor is it the Bridge implementor. The factory is solely responsible for creating compatible concrete objects.

## 3. Contracts of the Product Family

Before writing the factory, define the abstract contracts implemented by the backend families:

- **Renderer** takes geometric data and returns an output representation.
- **ColorCodec** takes a color in a neutral format, such as a hex color string, and converts it into the representation used by the backend.
- **TextMetrics** measures text width according to an agreed font size and unit convention.

The interfaces must be stable enough for Shape or high-level services to use without knowing concrete classes. Concrete products may differ in algorithms and formats, but must adhere to the shared semantics of the interfaces.

An abstract factory defines creation methods for each type of product:

~~~java
interface RenderBackendFactory {
    ColorCodec createColorCodec();
    TextMetrics createTextMetrics();
    Renderer createRenderer(ColorCodec colors, TextMetrics metrics);
}
~~~

Concrete factories create products belonging to one family:

- **SvgBackendFactory** creates **SvgColorCodec**, **SvgTextMetrics**, and **SvgRenderer**.
- **PdfBackendFactory** creates **PdfColorCodec**, **PdfTextMetrics**, and **PdfRenderer**.

The **createRenderer()** method receives supporting products created by the same factory. Thus, the renderer uses the codec and measurer matching its backend. Java interfaces only check abstract types; invoking the product creation methods through the same factory is the wiring convention that guarantees family compatibility.

## 4. Java Example: Creating a Complete Backend Family

The following code illustrates how to combine the two patterns. The renderers return descriptive strings so the example can run standalone; **PdfRenderer** is an illustrative backend and does not generate an actual binary PDF file.

~~~java
import java.util.Locale;
import java.util.Objects;

public class BridgeAbstractFactoryDemo {

    // Abstract product contracts.
    interface ColorCodec {
        String encode(String rgb);
    }

    interface TextMetrics {
        double measureWidth(String text, double fontSize);
    }

    // Bridge Implementor contract.
    interface Renderer {
        String renderCircle(
                double x, double y, double radius,
                String color, String label);
    }

    // Abstract Factory: creates products belonging to the same backend family.
    interface RenderBackendFactory {
        ColorCodec createColorCodec();
        TextMetrics createTextMetrics();
        Renderer createRenderer(ColorCodec colors, TextMetrics metrics);
    }

    // Products of the SVG family.
    static final class SvgColorCodec implements ColorCodec {
        @Override
        public String encode(String rgb) {
            if (rgb == null || !rgb.matches("#[0-9a-fA-F]{6}")) {
                throw new IllegalArgumentException("Expected #RRGGBB");
            }
            return rgb.toUpperCase(Locale.ROOT);
        }
    }

    static final class SvgTextMetrics implements TextMetrics {
        @Override
        public double measureWidth(String text, double fontSize) {
            return text.length() * fontSize * 0.60;
        }
    }

    static final class SvgRenderer implements Renderer {
        private final ColorCodec colors;
        private final TextMetrics metrics;

        SvgRenderer(ColorCodec colors, TextMetrics metrics) {
            this.colors = Objects.requireNonNull(colors, "colors");
            this.metrics = Objects.requireNonNull(metrics, "metrics");
        }

        @Override
        public String renderCircle(
                double x, double y, double radius,
                String color, String label) {
            String fill = colors.encode(color);
            double labelWidth = metrics.measureWidth(label, 12);
            return String.format(
                    Locale.ROOT,
                    "SVG circle(cx=%.1f, cy=%.1f, r=%.1f, "
                            + "fill=%s, labelWidth=%.1f)",
                    x, y, radius, fill, labelWidth);
        }
    }

    static final class SvgBackendFactory implements RenderBackendFactory {
        @Override
        public ColorCodec createColorCodec() {
            return new SvgColorCodec();
        }

        @Override
        public TextMetrics createTextMetrics() {
            return new SvgTextMetrics();
        }

        @Override
        public Renderer createRenderer(
                ColorCodec colors, TextMetrics metrics) {
            return new SvgRenderer(colors, metrics);
        }
    }

    // Products of the PDF family.
    static final class PdfColorCodec implements ColorCodec {
        @Override
        public String encode(String rgb) {
            if (rgb == null || !rgb.matches("#[0-9a-fA-F]{6}")) {
                throw new IllegalArgumentException("Expected #RRGGBB");
            }
            return "ARGB(FF" + rgb.substring(1).toUpperCase(Locale.ROOT) + ")";
        }
    }

    static final class PdfTextMetrics implements TextMetrics {
        @Override
        public double measureWidth(String text, double fontSize) {
            return text.length() * fontSize * 0.52;
        }
    }

    static final class PdfRenderer implements Renderer {
        private final ColorCodec colors;
        private final TextMetrics metrics;

        PdfRenderer(ColorCodec colors, TextMetrics metrics) {
            this.colors = Objects.requireNonNull(colors, "colors");
            this.metrics = Objects.requireNonNull(metrics, "metrics");
        }

        @Override
        public String renderCircle(
                double x, double y, double radius,
                String color, String label) {
            String fill = colors.encode(color);
            double labelWidth = metrics.measureWidth(label, 12);
            return String.format(
                    Locale.ROOT,
                    "PDF-COMMAND circle(x=%.1f, y=%.1f, r=%.1f, "
                            + "color=%s, textWidthPt=%.1f)",
                    x, y, radius, fill, labelWidth);
        }
    }

    static final class PdfBackendFactory implements RenderBackendFactory {
        @Override
        public ColorCodec createColorCodec() {
            return new PdfColorCodec();
        }

        @Override
        public TextMetrics createTextMetrics() {
            return new PdfTextMetrics();
        }

        @Override
        public Renderer createRenderer(
                ColorCodec colors, TextMetrics metrics) {
            return new PdfRenderer(colors, metrics);
        }
    }

    // Bundle holding products created from the same factory.
    static final class RenderBackend {
        private final Renderer renderer;
        private final ColorCodec colors;
        private final TextMetrics metrics;

        RenderBackend(
                Renderer renderer, ColorCodec colors, TextMetrics metrics) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
            this.colors = Objects.requireNonNull(colors, "colors");
            this.metrics = Objects.requireNonNull(metrics, "metrics");
        }

        Renderer renderer() {
            return renderer;
        }

        ColorCodec colors() {
            return colors;
        }

        TextMetrics metrics() {
            return metrics;
        }
    }

    // Composition root: calls one factory to create the entire product family.
    static RenderBackend createBackend(RenderBackendFactory factory) {
        Objects.requireNonNull(factory, "factory");
        ColorCodec colors = factory.createColorCodec();
        TextMetrics metrics = factory.createTextMetrics();
        Renderer renderer = factory.createRenderer(colors, metrics);
        return new RenderBackend(renderer, colors, metrics);
    }

    // Bridge Abstraction.
    abstract static class Shape {
        protected final Renderer renderer;

        protected Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        public abstract String draw();
    }

    // Refined Abstraction: a circle unaware of the concrete backend.
    static final class Circle extends Shape {
        private final double x;
        private final double y;
        private final double radius;
        private final String color;
        private final String label;

        Circle(
                Renderer renderer,
                double x, double y, double radius,
                String color, String label) {
            super(renderer);
            if (radius <= 0) {
                throw new IllegalArgumentException(
                        "radius must be positive");
            }
            this.x = x;
            this.y = y;
            this.radius = radius;
            this.color = Objects.requireNonNull(color, "color");
            this.label = Objects.requireNonNull(label, "label");
        }

        @Override
        public String draw() {
            return renderer.renderCircle(x, y, radius, color, label);
        }
    }

    public static void main(String[] args) {
        RenderBackend svg = createBackend(new SvgBackendFactory());
        RenderBackend pdf = createBackend(new PdfBackendFactory());

        Shape svgCircle = new Circle(
                svg.renderer(), 40, 50, 18, "#336699", "Center A");
        Shape pdfCircle = new Circle(
                pdf.renderer(), 40, 50, 18, "#336699", "Center A");

        System.out.println(svgCircle.draw());
        System.out.println(pdfCircle.draw());

        // Other services can use products from the same family.
        System.out.println("SVG label width: "
                + svg.metrics().measureWidth("Center A", 12));
        System.out.println("PDF color: " + pdf.colors().encode("#336699"));
    }
}
~~~

In the example, **createBackend()** calls three methods on the same factory and packages the results into **RenderBackend**. The renderer receives the exact color codec and text measurer created by that factory. Shape only receives the renderer via its constructor; it does not know Abstract Factory exists.

The two objects **svgCircle** and **pdfCircle** have the same geometry, color, and label data. The difference in output comes from the renderer and supporting products belonging to the corresponding backend family. There is no need to create **SvgCircle** or **PdfCircle**.

## 5. Tracing Object Creation and Usage

Initialization can be read in two phases:

1. **Create the product family:** The composition root selects **SvgBackendFactory** or **PdfBackendFactory**. The factory creates the matching color codec, text measurer, and renderer.
2. **Use Bridge:** The client passes the renderer into **Circle**. When **draw()** is called, Circle delegates to Renderer; the renderer uses the supporting products from the same family to produce output.

~~~mermaid
sequenceDiagram
    participant Client
    participant Factory as SvgBackendFactory
    participant Shape as Circle
    participant Renderer as SvgRenderer
    participant Codec as SvgColorCodec
    participant Metrics as SvgTextMetrics

    Client->>Factory: createColorCodec()
    Factory-->>Client: SvgColorCodec
    Client->>Factory: createTextMetrics()
    Factory-->>Client: SvgTextMetrics
    Client->>Factory: createRenderer(codec, metrics)
    Factory-->>Client: SvgRenderer
    Client->>Shape: new Circle(renderer, ...)
    Client->>Shape: draw()
    Shape->>Renderer: renderCircle(...)
    Renderer->>Codec: encode(color)
    Codec-->>Renderer: SVG color
    Renderer->>Metrics: measureWidth(label, size)
    Metrics-->>Renderer: width
    Renderer-->>Shape: SVG representation
    Shape-->>Client: result
~~~

Abstract Factory decides **which objects are created together**. Bridge decides **how the abstraction delegates work to the implementor**. Keeping these two phases separate gives each pattern a clear responsibility.

## 6. Why Not Let Clients Wire Concrete Classes Themselves?

Without Abstract Factory, a client could write:

~~~java
ColorCodec colors = new SvgColorCodec();
TextMetrics metrics = new PdfTextMetrics();
Renderer renderer = new SvgRenderer(colors, metrics);
Shape shape = new Circle(renderer, 40, 50, 18, "#336699", "Center A");
~~~

This snippet still compiles because all objects implement the right interfaces. Yet it mixes an SVG codec with a PDF measurer. The mismatch only surfaces at runtime or in the output, which is hard to catch through type checking.

When clients have to remember many wiring rules, every instantiation site can accidentally pick the wrong component. Abstract Factory bundles compatible choices into one concrete factory, so the composition root only needs to pick the backend family.

The factory does not completely eliminate the possibility of miswiring if a client intentionally pulls products from different factories. Therefore, keep **RenderBackend** creation at one centralized initialization point, package the products into a bundle, and pass the bundle or required interfaces to the appropriate components.

## 7. Distinguishing Bridge, Abstract Factory, and Factory Method

These three patterns often appear near one another, but they solve different problems:

| Pattern | Core Question | Responsibility in the Example |
|---|---|---|
| Bridge | How can two dimensions of variation evolve independently? | Shape uses Renderer via composition |
| Abstract Factory | How do we create a family of compatible products? | SVG factory creates SVG renderer, codec, and measurer; PDF factory creates the PDF family |
| Factory Method | Which subclass or method decides which concrete object to create? | A method may choose a specific renderer based on request type |

Bridge is the primary structure of the working objects at runtime. Abstract Factory is the mechanism for creating a product family. Factory Method typically focuses on a single product creation point and may be used inside a concrete factory.

Do not call a class an Abstract Factory just because it has a **createRenderer()** method. To fit the Abstract Factory idea, it usually creates multiple related product types in a family. If there is only a single product type, a simple factory or dependency injection may already suffice.

## 8. When Should the Two Patterns Be Combined?

Combining Bridge with Abstract Factory is useful when:

- There are multiple variants in both the abstraction and implementor dimensions.
- Each concrete implementor needs additional accompanying supporting components.
- Components within the same backend must share conventions or resources.
- There are multiple environments or platforms, each needing its own product family.
- The application wants to swap the entire backend family without modifying abstraction classes.

For example, an application may support SVG, PDF, and Canvas backends. Each backend has its own color encoding, text measurement, resource management, and output generation. Bridge keeps shape types independent of the backend; Abstract Factory creates the right set of components for each backend.

Abstract Factory is unnecessary if each renderer is a standalone object with no accompanying supporting products or compatibility rules to protect. In that case, passing Renderer directly into Shape may be simpler.

## 9. Common Mistakes When Combining

- **Passing the factory into Shape.** If Shape calls **factory.createRenderer()** itself, the abstraction must know the object-creation mechanism. Create the backend at the composition root and inject Renderer instead.
- **Confusing the factory with the implementor.** The factory creates Renderer; it does not perform the rendering operation that Shape delegates.
- **Mixing products from multiple families.** An **SvgRenderer** using **PdfColorCodec** can produce incorrect output. Create and package products from the same factory.
- **Turning the factory into a large switch.** If a factory has numerous branches for every backend and shape type, split concrete factories by product family.
- **Making the factory create everything in the application.** Only include related products that must be compatible in the family. Do not turn a backend factory into a creator for repositories, payment services, or unrelated components.
- **Losing Bridge because the factory returns concrete classes.** Clients should still use the **Renderer** type; do not force Shape to accept **SvgRenderer** or **PdfRenderer**.
- **Creating a bundle without clear ownership.** If products hold resources, specify who closes them and whether the products share a lifecycle.
- **Using Abstract Factory just to avoid one constructor call.** Adding a factory layer is only worthwhile when it protects a product family or isolates a meaningful creation decision.

## 10. Testing the Product Family and the Bridge Connection

The two responsibilities should be tested separately:

### Testing Abstract Factory

- **SvgBackendFactory** creates **SvgRenderer**, **SvgColorCodec**, and **SvgTextMetrics**.
- **PdfBackendFactory** creates **PdfRenderer**, **PdfColorCodec**, and **PdfTextMetrics**.
- The created renderer receives the supporting products supplied by the same factory.
- Color encoding and text measurement adhere to the abstract contracts.

### Testing Bridge

- **Circle** works with any valid Renderer.
- Circle does not inspect the concrete class of the renderer.
- The same geometric data can be rendered by different backends.
- Adding a refined abstraction does not force changes to factories if the Renderer contract already supports it.

### Integration Testing

- Instantiate each backend from its corresponding factory.
- Create Circle using the renderer in the bundle.
- Verify that the renderer uses the codec and measurer from the same family.
- Intentionally test an incompatible combination in a separate test to ensure the composition root cannot produce that combination in the application.

If stronger enforcement is needed, you can use concrete product types or an immutable bundle to restrict accidental passing of mismatched parts. However, do not put **instanceof** checks inside Shape; enforcing compatibility belongs to the object-creation layer.

## 11. Swapping the Entire Backend Family

When switching from SVG to PDF, the composition root creates a new bundle from **PdfBackendFactory**. New Shapes are constructed with the renderer in the PDF bundle. The Circle and Rectangle classes require no changes.

If the application needs to swap backends for existing Shapes, you can combine Bridge's implementor-swapping technique with a bundle update operation. In that case, you must clearly define:

- Whether the swap applies to one Shape, one document, or the entire session.
- Whether supporting products such as the codec and measurer are swapped at the same time as the renderer.
- Whether in-flight operations complete using the old family.
- Who is responsible for closing resources of the old backend family.

Do not swap a renderer alone if the new renderer depends on a codec or measurer from another family. Transition the entire dependency group as a unit, or recreate the abstraction with the corresponding bundle.

## 12. Self-Check

**Scenario A:** An application has Shape and Renderer, but each renderer needs no other supporting components. Is it strictly necessary to add Abstract Factory?

**Hint:** No. Bridge can receive Renderer directly via its constructor. Abstract Factory is only useful when you need to create a family of related products or protect compatibility rules.

**Scenario B:** A PDF backend needs PdfRenderer, PdfColorCodec, and PdfTextMetrics. An SVG backend needs the corresponding SVG components. Which pattern helps create each family accurately?

**Hint:** Abstract Factory defines the product creation methods; PdfBackendFactory and SvgBackendFactory create the components belonging to each family. Bridge still connects Shape to Renderer.

**Scenario C:** A client calls a factory to create Renderer, and then Shape calls **renderer.renderCircle()**. Is the factory the Bridge implementor?

**Hint:** No. Renderer is the implementor. The factory only creates the renderer object; Shape does not delegate drawing operations to the factory.

**Scenario D:** A client takes SvgRenderer from SvgBackendFactory but takes PdfColorCodec from PdfBackendFactory. Why is this a design flaw?

**Hint:** Products from two families may use different conventions. Create them through the same factory and package them into a backend bundle before injecting them into consuming components.

When combining Bridge with Abstract Factory, identify the two Bridge dimensions of variation first, then list the products that must collaborate within each implementor family. Bridge keeps functional classes independent of implementation; Abstract Factory creates compatible components so the composition root wires the right family and passes the implementor into the abstraction.
