# Choosing a Minimal Yet Sufficient Set of Primitive Operations for Anticipated Abstractions

In Bridge, the `Implementor` interface defines the operations that the abstraction side needs to delegate. `Concrete Implementor` classes implement this contract using a specific technology, platform, or mechanism. The quality of Bridge depends heavily on how this contract is chosen: if the contract lacks operations, the abstraction has to work around it; if the contract contains too many details or unnecessary operations, concrete implementors are constrained by a bloated API.

The goal is to choose a **minimal yet sufficient set of primitive operations** for the abstractions the system anticipates supporting. "Primitive" here means a foundational operation that is meaningful to the abstraction and can be carried out by implementations in their own ways. It does not necessarily mean low-level CPU instructions, pixels, or operating system calls.

## Where does the implementor contract sit in Bridge?

Bridge splits the system into two sides:

- **Abstraction** defines the high-level API and behavior that the client uses. `Refined Abstraction` classes extend or adapt this behavior.
- **Implementor** defines the contract of foundational operations that the abstraction needs. `Concrete Implementor` classes implement that contract for each specific mechanism.

The abstraction holds a reference typed as the `Implementor` interface. It does not need to know which concrete class stands behind it. A Concrete Implementor only needs to know the contract it must fulfill; it does not need to depend on the abstraction classes.

```mermaid
classDiagram
    class Shape {
        -DrawingBackend backend
        +draw()
    }
    class Circle {
        +draw()
    }
    class Rectangle {
        +draw()
    }
    class DrawingBackend {
        <<interface>>
        +drawCircle(x, y, radius, color)
        +drawRectangle(x, y, width, height, color)
    }
    class RasterBackend {
        +drawCircle(...)
        +drawRectangle(...)
    }
    class SvgBackend {
        +drawCircle(...)
        +drawRectangle(...)
    }
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape *-- DrawingBackend : composition / delegation
    DrawingBackend <|.. RasterBackend
    DrawingBackend <|.. SvgBackend
```

In this example, `Shape` is the abstraction, `Circle` and `Rectangle` are the refined abstractions, `DrawingBackend` is the implementor, and `RasterBackend` and `SvgBackend` are the concrete implementors. The two backend classes can use completely different libraries while still satisfying the same contract.

## Identifying operations from the abstraction's needs

Do not start by listing every feature a backend can provide. Start from the behaviors the abstraction needs to perform. For example, if the application anticipates having `Circle` and `Rectangle`, list the foundational operations those two abstractions need:

| Anticipated abstraction | High-level behavior | Operation needed from Implementor |
|---|---|---|
| `Circle` | Draw a circle at a center point with a radius and color | `drawCircle(x, y, radius, color)` |
| `Rectangle` | Draw a rectangle with position, dimensions, and color | `drawRectangle(x, y, width, height, color)` |
| `ColoredCircle` | Draw a circle with a client-chosen color | Reuse `drawCircle(...)`; color is operation data |
| `OutlinedRectangle` | Draw a rectangle with an outline | Can reuse `drawRectangle(...)` if the contract already describes drawing style; if both separate fill and stroke are needed, add parameters or operations when the requirement actually demands it |

From this table, we can derive a two-operation interface. There is no need to add `drawTriangle`, `drawText`, `loadTexture`, or `setAnimationSpeed` if the anticipated abstractions do not yet require them. Nor should an operation already needed by an abstraction be omitted: if `Circle` has to access the raster library directly to draw, the Bridge boundary has been broken.

The process for defining the contract can follow these steps:

1. **List the abstractions to support.** Record the API and behavior each kind of abstraction must provide to the client.
2. **Find the foundational operations the abstractions need.** Separate what can be performed independently in the backend from the business rules and high-level sequencing of the abstraction.
3. **Group operations with the same semantics.** If multiple abstractions need the same operation, share one clearly named method instead of creating identically named methods with different interpretations.
4. **Verify against each anticipated concrete implementor.** Every implementation must have a reasonable way to fulfill every required method. If an implementation cannot support an operation, determine whether it is a separate capability or a sign that the contract is poorly designed.
5. **Lock down parameter and result semantics.** Specify units, value domains, side effects, possible errors, and synchronous or asynchronous requirements.
6. **Defer unneeded operations.** When a new abstraction actually emerges, evaluate whether to extend the shared contract or create a separate capability.

## Choosing the right level of abstraction

A contract can be too high-level, too low-level, or well-matched to Bridge's responsibilities.

### Contract too high-level: implementor knows abstraction details

Bad example:

```java
interface DrawingBackend {
    void renderShape(Shape shape);
    void renderUrgentNotification(UrgentNotification notification);
}
```

The backend has to know about the `Shape` and `UrgentNotification` classes and may have to inspect each kind of abstraction. When a new refined abstraction is added, the implementor interface has to change as well. The dependency direction is inverted: the implementation side knows details of the abstraction it is supposed to serve.

Let the abstraction decide the high-level behavior and then delegate foundational operations using data or commands that are meaningful to the implementor. For geometry, `drawCircle(...)` and `drawRectangle(...)` tell the backend what to draw without needing to receive a `Circle` or `Rectangle` object.

### Contract too low-level: abstraction must build foundational operations itself

An interface with only `writePixel(x, y, color)` may look general, but if every abstraction has to compute thousands of pixels itself to draw a circle or rectangle, the abstraction is pulled into raster details. The backend no longer provides foundational operations at an appropriate level.

Conversely, if all backends natively support circle and rectangle operations well, `drawCircle` and `drawRectangle` are a reasonable level of abstraction. A raster backend can convert them into pixels; an SVG backend can create geometric elements in a vector document.

### Right-sized contract: stable and commonly meaningful operations

An appropriate operation has three characteristics:

- The abstraction genuinely needs it to perform its behavior.
- Every concrete implementor allowed to be plugged in can carry out its exact semantics.
- Its name, parameters, and result describe a stable concept without exposing the library or internal structure of a backend.

There is no single fixed level of abstraction for every Bridge. For a renderer, `drawCircle` may be the right operation. For a device-control Bridge, `powerOn` may be the right operation. The primitive level must be evaluated relative to the anticipated abstractions and implementations.

## Java example: a drawing contract for multiple backends

The following example uses the same set of operations for a raster backend and an SVG backend. Coordinates and dimensions are expressed in **logical units** of the drawing canvas. Each backend is responsible for mapping those units to pixels or its own vector coordinate system.

```java
import java.util.Objects;

// Implementor: exposes only the drawing operations Shape needs.
interface DrawingBackend {
    void drawCircle(
            double centerX,
            double centerY,
            double radius,
            String color
    );

    void drawRectangle(
            double x,
            double y,
            double width,
            double height,
            String color
    );
}

// Concrete Implementor A: translates operations into raster drawing.
class RasterBackend implements DrawingBackend {
    @Override
    public void drawCircle(
            double centerX, double centerY, double radius, String color) {
        System.out.printf(
                "Raster circle: center=(%.1f, %.1f), radius=%.1f, color=%s%n",
                centerX, centerY, radius, color
        );
    }

    @Override
    public void drawRectangle(
            double x, double y, double width, double height, String color) {
        System.out.printf(
                "Raster rectangle: x=%.1f, y=%.1f, width=%.1f, height=%.1f, color=%s%n",
                x, y, width, height, color
        );
    }
}

// Concrete Implementor B: translates operations into vector drawing.
class SvgBackend implements DrawingBackend {
    @Override
    public void drawCircle(
            double centerX, double centerY, double radius, String color) {
        System.out.printf(
                "SVG: <circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" fill=\"%s\"/>%n",
                centerX, centerY, radius, color
        );
    }

    @Override
    public void drawRectangle(
            double x, double y, double width, double height, String color) {
        System.out.printf(
                "SVG: <rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\" fill=\"%s\"/>%n",
                x, y, width, height, color
        );
    }
}

// Abstraction: holds the implementor and shared shape data.
abstract class Shape {
    private final DrawingBackend backend;
    private final String color;

    protected Shape(DrawingBackend backend, String color) {
        this.backend = Objects.requireNonNull(backend, "backend");
        this.color = Objects.requireNonNull(color, "color");
    }

    protected final DrawingBackend backend() {
        return backend;
    }

    protected final String color() {
        return color;
    }

    public abstract void draw();
}

// Refined Abstraction: defines a circle at the domain level.
class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;

    public Circle(
            DrawingBackend backend,
            double centerX,
            double centerY,
            double radius,
            String color) {
        super(backend, color);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.radius = radius;
    }

    @Override
    public void draw() {
        backend().drawCircle(centerX, centerY, radius, color());
    }
}

// Refined Abstraction: defines a rectangle at the domain level.
class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    public Rectangle(
            DrawingBackend backend,
            double x,
            double y,
            double width,
            double height,
            String color) {
        super(backend, color);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public void draw() {
        backend().drawRectangle(x, y, width, height, color());
    }
}

public class BridgeContractDemo {
    public static void main(String[] args) {
        Shape rasterCircle =
                new Circle(new RasterBackend(), 10, 12, 5, "red");
        Shape vectorRectangle =
                new Rectangle(new SvgBackend(), 2, 3, 8, 4, "blue");
        Shape vectorCircle =
                new Circle(new SvgBackend(), 20, 20, 7, "green");

        rasterCircle.draw();
        vectorRectangle.draw();
        vectorCircle.draw();
    }
}
```

Sample output:

```text
Raster circle: center=(10.0, 12.0), radius=5.0, color=red
SVG: <rect x="2.0" y="3.0" width="8.0" height="4.0" fill="blue"/>
SVG: <circle cx="20.0" cy="20.0" r="7.0" fill="green"/>
```

`Circle` only knows that the backend can draw a circle. `RasterBackend` and `SvgBackend` decide on their own how to turn the request into a concrete result. The same abstraction can be combined with two different implementors without needing `RasterCircle` or `SvgCircle` classes.

## Specifying contract semantics

Method signatures only describe names and data types. For concrete implementors to be interchangeable, the contract must also specify observable behavior.

For `DrawingBackend`, at least the following must be agreed upon:

- **Coordinate units:** `x`, `y`, `radius`, `width`, `height` use logical units of the drawing canvas; one backend must not interpret them as pixels while another interprets them as centimeters.
- **Value domains:** radius, width, and height must be positive. Validation rules can live in the abstraction as in the example, or in the implementor if the contract allows multiple clients to call it directly.
- **Color:** `color` uses a published common format, such as standard color names or `#RRGGBB` codes. Each backend is responsible for converting the common format to its own representation.
- **Completion timing:** `draw...` methods complete once the operation has been recorded or executed according to the shared definition. If a backend is asynchronous, the contract must reflect that explicitly with a return type such as `CompletionStage` instead of letting one implementation return early silently.
- **Errors:** specify the exceptions that may be thrown, for example `RenderingException` for backend errors. Do not let each concrete implementor use a different set of exceptions unknown to the abstraction.
- **Side effects and state:** state clearly whether an operation only adds a shape to the current drawing surface or mutates state used for subsequent draw calls. Explicit parameters are usually easier to understand and less dependent on call order than hidden state.

For instance, if a backend holds the current color in internal state and requires calling `setColor()` before `drawCircle()`, a client could accidentally omit that step or an interleaved call could overwrite the color. Passing the color directly into `drawCircle` makes the contract self-describing and reduces call-order coupling.

Not every contract needs all of the above properties encoded into separate methods. What matters is that concrete implementors share the same semantics and can be swapped without requiring the client to change how it uses them.

## When should a capability be split into a separate interface?

If every anticipated abstraction needs an operation and every implementor allowed to connect can support it, that operation belongs in the shared contract. If only a subset of abstractions needs an optional capability, that capability can be split into a specialized interface.

For example, one backend might support exporting animations while another only supports static images. If animation is a mandatory requirement for every abstraction in the module, `DrawingBackend` can explicitly define the corresponding operation and every implementor must satisfy it. If only `AnimatedShape` needs that capability, a separate `AnimationBackend` can be created to avoid forcing static backends to provide empty methods or throw `UnsupportedOperationException`.

When splitting interfaces, decide how the abstraction receives the capability. You can use a separate constructor accepting `AnimationBackend` for the refined abstraction that needs animation, or a factory that checks capabilities before assembling the pair. Avoid arbitrary downcasts from `DrawingBackend` to `AnimationBackend` scattered throughout the code.

Capability splitting should not be overly granular either. If every single method becomes its own interface, readers have a hard time knowing which set of interfaces a backend must implement to support an abstraction. Group operations that are commonly used together and share the same domain meaning.

## Evolving the contract as the system grows

A good contract should be stable, yet new abstractions can still emerge in the system. When that happens, evaluate the change across three cases:

1. **Existing operations suffice.** If the new abstraction only needs to combine existing operations, there is no need to modify the interface. The new abstraction orchestrates them in its own way.
2. **A new operation is needed that all implementors can support.** Extend the shared contract and update the concrete implementors. In Java, adding an abstract method to an interface breaks compilation for all existing implementations until they are updated. This is a contract change that must be managed intentionally.
3. **A new capability is needed only by some implementors.** Create a separate capability interface or a specialized abstraction with its own contract. Do not bloat the shared interface with methods that do not apply to everyone.

Do not add methods merely because "they might be needed later." Every operation increases the responsibility that every implementor must understand and test. Waiting until a concrete abstraction or use case exists keeps the contract aligned with real needs.

## Testing the contract and its implementations

Both sides can be tested independently because the abstraction depends only on the interface.

- **Test the abstraction with a fake implementor:** pass a `FakeDrawingBackend` into `Circle`, call `draw()`, and assert that `drawCircle` was called with the expected coordinates, radius, and color. This verifies that the abstraction delegates the operation properly.
- **Test each concrete implementor:** run the same contract test suite against `RasterBackend` and `SvgBackend`, verifying that each class obeys the same coordinate units, value domains, color rules, and error behavior.
- **Integration testing:** wire refined abstractions with real backends in an appropriate environment, verifying that the composition root selects the right pairs and manages resources properly.

A shared contract test suite is especially valuable when there are multiple concrete implementors. If a `PdfBackend` is added, you can rerun the same contract tests to detect whether the new backend interprets coordinates, colors, or errors differently.

## Distinguishing from Adapter and Strategy

Bridge uses an implementor interface as a designed contract for abstractions to rely upon. Adapter converts the interface of an existing class or library into an interface the client expects. Therefore, if a legacy raster library has `paintEllipse()` instead of `drawCircle()`, you can write `LegacyRasterAdapter implements DrawingBackend` to translate the call. Adapter makes the library conform to the contract; Bridge keeps `Shape` decoupled from drawing mechanisms.

Strategy also encapsulates an interchangeable behavior behind an interface. If the goal is to swap antialiasing algorithms between `FastAntialiasing` and `QualityAntialiasing`, that is a Strategy scenario. If geometric shapes and drawing backends need to evolve independently, Bridge is the primary structure; Strategy can be used inside a concrete backend to select an algorithm.

Before finalizing `Implementor`, ask yourself: exactly which operations do the anticipated abstractions need, can every concrete implementor carry them out with the same semantics, and does the contract force either side to know internal details of the other? When the answers are clear, the interface will be small enough to remain stable and complete enough for abstractions to delegate without workarounds.
