# Using an Adapter Inside a ConcreteImplementor to Wrap an Existing Library

In the **Bridge** design pattern, the abstraction holds a reference to an implementor and delegates work through that contract. When an existing graphics or document library needs to be integrated, the library's API may not match the implementor contract that Bridge expects. We can place an **Adapter inside a ConcreteImplementor** to convert the legacy library's calls, parameters, and results into the interface used by the concrete implementor.

The running example in this lesson is a shape-drawing application. **Shape** is the abstraction; **Circle** and **Rectangle** are refined abstractions. **Renderer** is the implementor contract; **SvgRenderer** and **PdfRenderer** are concrete implementors. The application already has a legacy PDF library with its own API. **PdfRenderer** will use an internal port, **PdfCanvas**, while **LegacyPdfKitAdapter** translates calls from PdfCanvas to the legacy library's API.

The two patterns address two different boundaries:

- **Bridge** separates shape types from shape rendering representations.
- **Adapter** makes the existing library's API compatible with the port that PdfRenderer needs.

Because the Adapter lives inside the ConcreteImplementor, details of the legacy library do not leak up to Shape or its refined abstractions.

## 1. Identifying the Positions of Bridge and Adapter

First, identify the roles in the overall structure:

| Role | Component | Responsibility |
|---|---|---|
| Abstraction | **Shape** | Provides high-level operations such as drawing a shape |
| Refined Abstraction | **Circle**, **Rectangle** | Stores geometric data and specializes drawing operations |
| Implementor | **Renderer** | Defines the rendering contract needed by Shape |
| Concrete Implementor | **SvgRenderer**, **PdfRenderer** | Performs rendering for a specific format or backend |
| Internal port of PdfRenderer | **PdfCanvas** | Defines the low-level operations needed by PdfRenderer |
| Adaptee | **LegacyPdfKit** | Legacy library with an incompatible API |
| Adapter | **LegacyPdfKitAdapter** | Translates PdfCanvas into LegacyPdfKit calls |

**Renderer** is the Bridge implementor contract. **PdfCanvas** is only an internal contract inside the PDF concrete implementor. Do not confuse PdfCanvas with the implementor contract that Shape depends on.

~~~mermaid
classDiagram
    class Shape {
        <<Abstraction>>
        -Renderer renderer
        +draw() byte[]
    }
    class Circle
    class Rectangle
    class Renderer {
        <<Bridge Implementor>>
        +renderCircle(...)
        +renderRectangle(...)
    }
    class SvgRenderer
    class PdfRenderer {
        -PdfCanvas canvas
    }
    class PdfCanvas {
        <<Internal Target>>
        +beginPage(title)
        +drawEllipse(...)
        +drawRectangle(...)
        +finishPage()
        +abortPage()
    }
    class LegacyPdfKitAdapter {
        <<Adapter>>
        -LegacyPdfKit adaptee
    }
    class LegacyPdfKit {
        <<Adaptee>>
        +createSheet(...)
        +drawOval(...)
        +drawBox(...)
        +commitAndClose()
    }

    Shape <|-- Circle
    Shape <|-- Rectangle
    Renderer <|.. SvgRenderer
    Renderer <|.. PdfRenderer
    Shape --> Renderer : Bridge composition
    PdfRenderer --> PdfCanvas : internal composition
    PdfCanvas <|.. LegacyPdfKitAdapter
    LegacyPdfKitAdapter --> LegacyPdfKit : adapts
~~~

The link from Shape to Renderer is the Bridge boundary. The links from PdfRenderer to PdfCanvas and from the Adapter to the legacy library are the integration layer inside one concrete implementor.

## 2. Why Not Call the Legacy Library Directly from Shape?

Suppose the legacy PDF library has the following API:

- Create a page using a method taking a title and page dimensions.
- Draw an ellipse using the coordinates of two opposite corners.
- Draw a rectangle using the coordinates of two opposite corners.
- Colors are passed as ARGB integers.
- Finish a page using a close method that returns bytes.

Meanwhile, the application's geometry model uses a center and radius for circles, or position, width, and height for rectangles. If Shape called the library directly, business classes would have to know:

- The library's specific class names and data types.
- How to convert a radius into two corners of an ellipse.
- How to convert a string color into an ARGB integer.
- The workflow for opening a page, writing content, finishing, or aborting a page.

Shape would then both describe geometry and handle the differences of a specific PDF library. Adding a new library could force changes to the shape classes. That is a dependency to avoid.

We keep Renderer as a library-neutral Bridge contract. PdfRenderer translates geometry into operations on PdfCanvas. The Adapter translates PdfCanvas operations into the LegacyPdfKit API. Each class handles its own translation level.

## 3. Defining the Internal Contract Needed by ConcreteImplementor

PdfRenderer needs an interface small enough to:

1. Begin a document page.
2. Draw an ellipse by top-left position, width, and height.
3. Draw a rectangle by position, width, and height.
4. Finish the page and retrieve the output data.
5. Abort the current page if an operation fails.

We define **PdfCanvas** around those needs. This is the Adapter's Target interface in the example. The Adapter implements this interface and wraps the legacy library.

The internal contract should express stable semantics rather than copying the legacy library's parameter names or types verbatim. For instance, PdfCanvas uses left, top, width, and height. The Adapter itself translates those to x1, y1, x2, and y2 if the library requires two-corner coordinates.

Conventions of this example:

- The coordinate origin is at the top-left corner of the page.
- The X axis increases to the right; the Y axis increases downward.
- Dimensions and coordinates are expressed in integer point units.
- Colors are represented as `#RRGGBB` hex strings at the internal port.
- A page session must be started before drawing and must end with finishPage or abortPage.

If the legacy library uses a bottom-left origin, the Adapter can flip the Y axis. If the library uses ARGB integers, the Adapter converts color strings to integers. Those conversion rules belong to the Adapter because they stem from differences between the two APIs.

## 4. Complete Java Example

The following code uses a **LegacyPdfKit** class simulating the legacy library's API so the example can be read and tested standalone. The simulated class outputs a byte-encoded command log rather than a real PDF file. In a real application, replace the simulated class with the actual PDF library in use while keeping the roles of PdfCanvas, Adapter, and PdfRenderer intact.

~~~java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Objects;

public class BridgeAdapterInsideImplementorDemo {

    // Bridge Implementor contract: Shape knows only Renderer.
    interface Renderer {
        byte[] renderCircle(double centerX, double centerY, double radius);

        byte[] renderRectangle(
                double x, double y, double width, double height);
    }

    // Internal port needed by PdfRenderer; this is the Adapter's Target.
    interface PdfCanvas {
        void beginPage(String title);

        void drawEllipse(
                int left, int top, int width, int height, String color);

        void drawRectangle(
                int left, int top, int width, int height, String color);

        byte[] finishPage();

        void abortPage();
    }

    // Simulated legacy PDF library: API has different names and parameters from PdfCanvas.
    static final class LegacyPdfKit {
        private ByteArrayOutputStream currentPage;

        public void createSheet(String title, int pageWidth, int pageHeight) {
            if (currentPage != null) {
                throw new IllegalStateException("A page is already open");
            }
            currentPage = new ByteArrayOutputStream();
            append("NEW_PAGE|" + title + "|" + pageWidth + "|" + pageHeight);
        }

        // Legacy library accepts two-corner coordinates and ARGB color.
        public void drawOval(
                int x1, int y1, int x2, int y2, int argbColor) {
            append("OVAL|" + x1 + "|" + y1 + "|" + x2 + "|"
                    + y2 + "|" + argbColor);
        }

        public void drawBox(
                int x1, int y1, int x2, int y2, int argbColor) {
            append("BOX|" + x1 + "|" + y1 + "|" + x2 + "|"
                    + y2 + "|" + argbColor);
        }

        public byte[] commitAndClose() {
            ensurePageOpen();
            byte[] result = currentPage.toByteArray();
            currentPage = null;
            return result;
        }

        public void discardSheet() {
            currentPage = null;
        }

        private void append(String command) {
            ensurePageOpen();
            byte[] bytes = (command + "\n").getBytes(StandardCharsets.UTF_8);
            currentPage.write(bytes, 0, bytes.length);
        }

        private void ensurePageOpen() {
            if (currentPage == null) {
                throw new IllegalStateException("No page is open");
            }
        }
    }

    // Adapter: translates PdfCanvas to LegacyPdfKit's incompatible API.
    static final class LegacyPdfKitAdapter implements PdfCanvas {
        private static final int PAGE_WIDTH = 595;
        private static final int PAGE_HEIGHT = 842;

        private final LegacyPdfKit adaptee;

        LegacyPdfKitAdapter(LegacyPdfKit adaptee) {
            this.adaptee = Objects.requireNonNull(adaptee, "adaptee");
        }

        @Override
        public void beginPage(String title) {
            adaptee.createSheet(title, PAGE_WIDTH, PAGE_HEIGHT);
        }

        @Override
        public void drawEllipse(
                int left, int top, int width, int height, String color) {
            int right = left + width;
            int bottom = top + height;
            adaptee.drawOval(left, top, right, bottom, toArgb(color));
        }

        @Override
        public void drawRectangle(
                int left, int top, int width, int height, String color) {
            int right = left + width;
            int bottom = top + height;
            adaptee.drawBox(left, top, right, bottom, toArgb(color));
        }

        @Override
        public byte[] finishPage() {
            return adaptee.commitAndClose();
        }

        @Override
        public void abortPage() {
            adaptee.discardSheet();
        }

        private int toArgb(String color) {
            if (color == null || !color.matches("#[0-9a-fA-F]{6}")) {
                throw new IllegalArgumentException(
                        "Color must use #RRGGBB format");
            }
            return 0xFF000000 | Integer.parseInt(color.substring(1), 16);
        }
    }

    // Bridge Concrete Implementor; the Adapter is held inside this class.
    static final class PdfRenderer implements Renderer {
        private final PdfCanvas canvas;

        PdfRenderer(PdfCanvas canvas) {
            this.canvas = Objects.requireNonNull(canvas, "canvas");
        }

        @Override
        public byte[] renderCircle(
                double centerX, double centerY, double radius) {
            int diameter = toPoint(radius * 2);
            int left = toPoint(centerX - radius);
            int top = toPoint(centerY - radius);
            return renderPage("Circle", () ->
                    canvas.drawEllipse(
                            left, top, diameter, diameter, "#202020"));
        }

        @Override
        public byte[] renderRectangle(
                double x, double y, double width, double height) {
            int left = toPoint(x);
            int top = toPoint(y);
            int pixelWidth = toPoint(width);
            int pixelHeight = toPoint(height);
            return renderPage("Rectangle", () ->
                    canvas.drawRectangle(
                            left, top, pixelWidth, pixelHeight, "#202020"));
        }

        private byte[] renderPage(String title, Runnable drawing) {
            canvas.beginPage(title);
            try {
                drawing.run();
                return canvas.finishPage();
            } catch (RuntimeException failure) {
                try {
                    canvas.abortPage();
                } catch (RuntimeException abortFailure) {
                    failure.addSuppressed(abortFailure);
                }
                throw failure;
            }
        }

        private int toPoint(double value) {
            return (int) Math.round(value);
        }
    }

    // Another Bridge concrete implementor that does not use the PDF library.
    static final class SvgRenderer implements Renderer {
        @Override
        public byte[] renderCircle(
                double centerX, double centerY, double radius) {
            String svg = String.format(
                    Locale.ROOT,
                    "<svg xmlns=\"http://www.w3.org/2000/svg\">"
                            + "<circle cx=\"%.1f\" cy=\"%.1f\" "
                            + "r=\"%.1f\" fill=\"#202020\"/>"
                            + "</svg>",
                    centerX, centerY, radius);
            return svg.getBytes(StandardCharsets.UTF_8);
        }

        @Override
        public byte[] renderRectangle(
                double x, double y, double width, double height) {
            String svg = String.format(
                    Locale.ROOT,
                    "<svg xmlns=\"http://www.w3.org/2000/svg\">"
                            + "<rect x=\"%.1f\" y=\"%.1f\" "
                            + "width=\"%.1f\" height=\"%.1f\" "
                            + "fill=\"#202020\"/>"
                            + "</svg>",
                    x, y, width, height);
            return svg.getBytes(StandardCharsets.UTF_8);
        }
    }

    // Bridge Abstraction.
    abstract static class Shape {
        protected final Renderer renderer;

        protected Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        public abstract byte[] draw();
    }

    // Refined Abstraction: holds only circle geometric data.
    static final class Circle extends Shape {
        private final double x;
        private final double y;
        private final double radius;

        Circle(Renderer renderer, double x, double y, double radius) {
            super(renderer);
            if (radius <= 0) {
                throw new IllegalArgumentException(
                        "radius must be positive");
            }
            this.x = x;
            this.y = y;
            this.radius = radius;
        }

        @Override
        public byte[] draw() {
            return renderer.renderCircle(x, y, radius);
        }
    }

    // Refined Abstraction: holds only rectangle geometric data.
    static final class Rectangle extends Shape {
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
        public byte[] draw() {
            return renderer.renderRectangle(x, y, width, height);
        }
    }

    public static void main(String[] args) {
        Renderer svgRenderer = new SvgRenderer();

        // Adapter is created inside PdfRenderer's configuration.
        PdfCanvas legacyCanvas =
                new LegacyPdfKitAdapter(new LegacyPdfKit());
        Renderer pdfRenderer = new PdfRenderer(legacyCanvas);

        Shape svgCircle = new Circle(svgRenderer, 100, 120, 30);
        Shape pdfCircle = new Circle(pdfRenderer, 100, 120, 30);
        Shape pdfRectangle = new Rectangle(pdfRenderer, 20, 30, 160, 90);

        System.out.println(new String(
                svgCircle.draw(), StandardCharsets.UTF_8));
        System.out.println(new String(
                pdfCircle.draw(), StandardCharsets.UTF_8));
        System.out.println(new String(
                pdfRectangle.draw(), StandardCharsets.UTF_8));
    }
}
~~~

### Tracing a Call from Shape to the Legacy Library

When the client calls **pdfCircle.draw()**, the steps proceed as follows:

1. **Circle.draw()** sends center and radius through **Renderer.renderCircle()**.
2. The actual object is **PdfRenderer**. It converts center and radius into the bounding box of an ellipse in points.
3. **PdfRenderer** calls **PdfCanvas.drawEllipse(left, top, width, height, color)**.
4. The actual PdfCanvas object is **LegacyPdfKitAdapter**. The Adapter computes the opposite corner coordinates and converts the hex color into an ARGB integer.
5. The Adapter calls **LegacyPdfKit.drawOval(x1, y1, x2, y2, argbColor)**.
6. When done, PdfRenderer calls finishPage; the Adapter translates the call into the legacy library's commitAndClose and returns the data.

Each class handles only one boundary. Circle knows geometry; PdfRenderer knows how to convert geometry into operations on the PDF port; Adapter knows how to call the legacy API; the legacy library executes the concrete operation.

## 5. Why Does the Adapter Live Inside ConcreteImplementor?

PdfRenderer is responsible for implementing Bridge's implementor contract. It receives geometry-level operations from Shape and orchestrates PDF page creation. To do so, PdfRenderer needs a port with stable semantics such as PdfCanvas.

The legacy library has a different API. The Adapter is placed behind PdfCanvas to translate:

| Concept in PdfCanvas | Legacy Library API | Conversion Performed by Adapter |
|---|---|---|
| beginPage(title) | createSheet(title, width, height) | Supplies default page dimensions |
| drawEllipse(left, top, width, height, color) | drawOval(x1, y1, x2, y2, argb) | Computes right and bottom corners; converts color |
| drawRectangle(left, top, width, height, color) | drawBox(x1, y1, x2, y2, argb) | Converts dimensions to two-corner coordinates |
| finishPage() | commitAndClose() | Maps completion operation and result |
| abortPage() | discardSheet() | Maps cancellation operation |

This structure offers a major benefit: **PdfRenderer does not need to know the legacy library's class names, data types, or calling conventions**. If the PDF library is replaced, we can create another adapter that still implements PdfCanvas. PdfRenderer and the Shapes do not need to change as long as the PdfCanvas contract remains intact.

The Adapter is also the right place to translate library exceptions, normalize error codes, handle coordinate conventions, and manage lifecycle differences. Put only necessary translations into the adapter; do not push Shape's business rules down here.

## 6. Distinguishing Bridge and Adapter Responsibilities

The two patterns can appear together without replacing each other:

| Question | Bridge | Adapter Inside ConcreteImplementor |
|---|---|---|
| Problem solved | Separates two dimensions of variation so they evolve independently | Makes an existing API compatible with a contract a component needs |
| Scope | Main structure of abstraction and implementor | Integration boundary with a legacy library |
| In the example | Shape combined with Renderer | LegacyPdfKitAdapter translates PdfCanvas to LegacyPdfKit |
| Reason for change | Shape types and rendering formats change separately | Library API, version, or integration conventions change |
| What does the client know? | Client works with Shape | PdfRenderer works with PdfCanvas; unaware of the legacy API |

Bridge is designed to separate two dimensions right within the application's structure. Adapter is typically introduced when an existing component must be used whose interface does not match the expected interface.

In this example:

- **Shape** does not depend on LegacyPdfKit.
- **Renderer** does not mention types from the PDF library.
- **PdfRenderer** implements Renderer and uses PdfCanvas.
- **LegacyPdfKitAdapter** implements PdfCanvas while holding a reference to the legacy library.

Thus, the Adapter is not the Bridge link between Shape and Renderer. It is an integration class composed inside PdfRenderer.

## 7. An Alternative: Adapter Directly Implementing Renderer

If integration is very simple, the Adapter can directly implement the implementor contract:

~~~java
final class LegacyPdfRendererAdapter implements Renderer {
    private final LegacyPdfKit legacy;

    LegacyPdfRendererAdapter(LegacyPdfKit legacy) {
        this.legacy = Objects.requireNonNull(legacy, "legacy");
    }

    @Override
    public byte[] renderCircle(
            double centerX, double centerY, double radius) {
        // Directly translate Renderer parameters to the library API.
        // Specific body depends on the integrated PDF SDK.
        throw new UnsupportedOperationException("Illustrative adapter");
    }

    @Override
    public byte[] renderRectangle(
            double x, double y, double width, double height) {
        throw new UnsupportedOperationException("Illustrative adapter");
    }
}
~~~

In this structure, the adapter acts as both Adapter and Bridge ConcreteImplementor because it directly implements Renderer. This approach makes sense when the translation layer is small and no separate orchestration layer is needed.

The main lesson uses a separate PdfRenderer because it also bears responsibility for converting geometry, managing page lifecycle, and coordinating multiple operations. PdfCanvas helps isolate the library integration. Choose one layer or two layers based on the number of responsibilities and real complexity; avoid adding another adapter merely to increase the number of classes.

## 8. Placing the Adapter in the Right Place During Wiring

A factory or composition root is the right place to construct the concrete object graph:

~~~java
static Renderer createPdfRenderer() {
    LegacyPdfKit library = new LegacyPdfKit();
    PdfCanvas canvas = new LegacyPdfKitAdapter(library);
    return new PdfRenderer(canvas);
}
~~~

Afterward, the client only receives Renderer:

~~~java
Renderer renderer = createPdfRenderer();
Shape shape = new Circle(renderer, 100, 120, 30);
byte[] document = shape.draw();
~~~

Do not let Circle instantiate PdfRenderer or LegacyPdfKitAdapter itself. Doing so makes the abstraction aware of concrete technology and makes it difficult to swap renderers across environments.

Creating the adapter in the composition root also helps testing. A mock or fake PdfCanvas can be passed to PdfRenderer to test operations and call order without loading the real PDF library. A fake Renderer can be passed to Circle to verify that geometric data is passed accurately.

## 9. Testing the Two Separate Boundaries

Because Bridge and Adapter have different responsibilities, test them in two groups.

### Testing the Bridge Contract

- The same Circle can be paired with SvgRenderer or PdfRenderer.
- Rectangle can also use valid renderers.
- Shape calls only methods on Renderer.
- Adding a renderer does not require modifying Circle or Rectangle.

### Testing Adapter Conversion

- Left/top coordinates and dimensions are converted into the correct two corners.
- `#RRGGBB` colors are converted into ARGB integers with the appropriate alpha.
- Page dimensions are passed correctly when creating a page.
- finishPage translates to the library's right completion call.
- abortPage cancels an open session.
- Library errors are translated into meaningful errors per the internal contract.

### Integration Testing

- Construct PdfRenderer with LegacyPdfKitAdapter and draw a shape.
- Verify output data is returned upon completion.
- Intentionally fail an operation and verify the page is aborted.
- Swap the adapter for an adapter to a different PDF library that still implements PdfCanvas; PdfRenderer does not need to know about the change.

Do not check only that the Adapter class has enough methods to compile. You must verify the semantics of the translation, because coordinate or color bugs can still produce syntactically valid output with incorrect visuals.

## 10. Managing Library Errors and Lifecycle

Adapters often have to handle differences beyond method signatures:

- **Exceptions:** The legacy library may throw its own exceptions. The Adapter can translate them into errors belonging to the PdfCanvas contract while preserving the root cause.
- **Resources:** The library may hold files, streams, or native handles. Determine whether the Adapter or the factory is responsible for closing them.
- **State:** The library may require opening a page before drawing. The Adapter must respect that ordering and keep session state consistent.
- **Units:** The library may use pixels, points, or two-corner coordinates. The Adapter must convert according to a clearly documented convention.
- **Thread safety:** The legacy library might not be thread-safe when shared across threads. The Adapter does not solve that automatically; synchronization or per-request instances/sessions may be required.

In the example, PdfRenderer calls abortPage when drawing or finishing fails. The Adapter translates this call to discardSheet. With a real SDK, verify that aborting is safe if the page has not finished initializing and does not destroy resources of another session.

If the adapter owns the legacy library instance, it can implement AutoCloseable and close the library where lifecycle is managed. If the library instance is shared externally, the Adapter should not close it unilaterally when it is not the owner.

## 11. Signs of Poor Design

- **Shape knows the legacy library.** If Circle imports LegacyPdfKit or accepts a library object, the Bridge boundary has leaked.
- **Renderer contract contains SDK types.** For example, Renderer accepts LegacyPaint or LegacyPage. The implementation contract is no longer library-independent.
- **Adapter contains domain geometry rules.** Converting a radius into geometric data belongs to PdfRenderer or Shape; Adapter should only translate calls and representations for the library API.
- **PdfRenderer calls multiple legacy APIs directly.** If each method contains its own coordinate, color, command-name, and lifecycle logic, conversion has not been isolated.
- **Adapter becomes an empty pass-through class.** If it only forwards the same names and parameters without providing a useful boundary, an Adapter may not be needed.
- **Creating an Adapter for every ConcreteImplementor out of habit.** Use an Adapter only where an API needs conversion.
- **One Adapter tries to support multiple unrelated APIs.** Keep each adapter focused on a single adaptee or a cohesive group of APIs.

## 12. Self-Check

**Scenario A:** Shape calls Renderer. PdfRenderer calls PdfCanvas. LegacyPdfKitAdapter implements PdfCanvas and calls the legacy PDF library. Where is the Bridge seam, and where is the Adapter?

**Hint:** Shape to Renderer is the Bridge seam. LegacyPdfKitAdapter translating PdfCanvas to the LegacyPdfKit API is the Adapter.

**Scenario B:** The legacy PDF library accepts two-corner coordinates, whereas PdfCanvas accepts position and dimensions. Which class should compute the right and bottom corners?

**Hint:** The Adapter should perform the conversion because that is a representation difference between the two APIs. PdfRenderer continues working with PdfCanvas under a stable contract.

**Scenario C:** A new library has an API that matches PdfCanvas completely. Do we need to create an Adapter?

**Hint:** Not necessarily. It can be used directly if that dependency fits the architecture. An Adapter is useful only when converting or isolating an incompatible interface.

**Scenario D:** When adding a new PDF library, the team had to modify Circle and Rectangle. Where does that indicate a problem?

**Hint:** Library details leaked across the Bridge boundary. Keep Renderer stable, create a new ConcreteImplementor, or swap PdfRenderer's internal adapter to wrap the new library.

When using an Adapter inside a ConcreteImplementor, first define the Bridge contract needed by the abstraction, then define the internal port needed by the concrete implementor to fulfill that contract. Place the Adapter at the boundary with the existing library, where it converts signatures, parameters, units, state, and errors. This structure keeps business classes independent of legacy APIs while allowing libraries to be swapped without changing how Bridge connects the two dimensions of variation.
