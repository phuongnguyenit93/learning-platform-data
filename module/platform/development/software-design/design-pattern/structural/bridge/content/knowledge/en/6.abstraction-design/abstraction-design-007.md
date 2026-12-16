# Avoiding Concrete Implementation Type Checks in High-Level Behavior

In Bridge, the abstraction should know only the `Implementor` contract it uses. When a high-level method checks `instanceof`, compares `getClass()`, or casts to a `Concrete Implementor`, the abstraction already knows details of the implementation side. Every time a new backend is added, high-level behavior may have to be edited as well. This destroys a core benefit of Bridge: letting the two dimensions of variation expand independently.

The right design is for the abstraction to invoke operations published on the interface. Java resolves the call to the method on the actual runtime object. Each concrete implementation takes responsibility for turning the shared operation into its own execution mechanism. The abstraction keeps coordinating business behavior without knowing whether the backend is raster, SVG, PDF, or another platform.

## Why Checking Concrete Types Breaks the Bridge Boundary

Suppose an application has shapes to draw (`Circle`, `Rectangle`) and multiple backends (`RasterBackend`, `SvgBackend`). The two dimensions of variation are:

- **Abstraction:** shape kinds and high-level behaviors requested by the client.
- **Implementation:** how drawing is performed on each technology or output format.

Code like the following puts backend details inside the abstraction:

```java
interface DrawingBackend { }

class SvgBackend implements DrawingBackend {
    void drawCircleAsPath(double x, double y, double radius) { }
}

class RasterBackend implements DrawingBackend {
    void drawCirclePixels(double x, double y, double radius) { }
}

class Circle {
    private final DrawingBackend backend;

    Circle(DrawingBackend backend) {
        this.backend = backend;
    }

    void draw(double x, double y, double radius) {
        if (backend instanceof SvgBackend) {
            ((SvgBackend) backend).drawCircleAsPath(x, y, radius);
        } else if (backend instanceof RasterBackend) {
            ((RasterBackend) backend).drawCirclePixels(x, y, radius);
        } else {
            throw new IllegalArgumentException("Unsupported backend");
        }
    }
}
```

This code has several problems:

- `Circle` must know the names of concrete backend classes.
- Adding `PdfBackend` forces opening `Circle.draw()` and adding a new branch.
- With multiple shape kinds, backend-checking branches are easily duplicated across many abstractions.
- Casting couples code to each backend's private API details.
- A new backend may already support drawing circles yet still be rejected solely because it is not listed in the `if/else` chain.

This is a sign that the abstraction is selecting the underlying execution mechanism itself. That responsibility belongs to the implementor side.

## Using Interfaces and Dynamic Dispatch

Place the operations the abstraction needs into a shared interface. Concrete implementors provide the corresponding implementations:

```java
interface DrawingBackend {
    void drawCircle(double x, double y, double radius);
}

class RasterBackend implements DrawingBackend {
    @Override
    public void drawCircle(double x, double y, double radius) {
        System.out.println("Drawing circle with pixels");
    }
}

class SvgBackend implements DrawingBackend {
    @Override
    public void drawCircle(double x, double y, double radius) {
        System.out.println("Creating circle element in SVG");
    }
}

class Circle {
    private final DrawingBackend backend;

    Circle(DrawingBackend backend) {
        this.backend = backend;
    }

    void draw(double x, double y, double radius) {
        backend.drawCircle(x, y, radius);
    }
}
```

`Circle` simply calls `drawCircle` on the interface. If the `backend` field holds a `RasterBackend`, Java executes `RasterBackend.drawCircle`; if it holds an `SvgBackend`, Java executes `SvgBackend.drawCircle`. This mechanism is called **dynamic dispatch** (resolving the method based on the object's runtime type).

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
        +drawCircle(...)
        +drawRectangle(...)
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

In the diagram, `Shape` holds a `DrawingBackend` reference via composition. `Circle` and `Rectangle` extend the abstraction side; `RasterBackend` and `SvgBackend` implement the implementor side. Each hierarchy can add new classes without adding combined classes for every pair.

## Complete Java Example: Abstraction Unaware of Concrete Backends

The example below has two refined abstractions and two concrete implementors. Shape classes only describe the shape to draw; the backend decides how to turn the request into output.

```java
import java.util.Objects;

// Implementor: primitive operations needed by Shape.
interface DrawingBackend {
    void drawCircle(double centerX, double centerY,
                    double radius, String color);

    void drawRectangle(double x, double y,
                       double width, double height, String color);
}

// Concrete Implementor A.
class RasterBackend implements DrawingBackend {
    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        System.out.printf("Raster circle (%s), radius %.1f%n", color, radius);
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height, String color) {
        System.out.printf("Raster rectangle (%s), %.1f x %.1f%n",
                color, width, height);
    }
}

// Concrete Implementor B.
class SvgBackend implements DrawingBackend {
    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        System.out.printf("SVG circle (%s), radius %.1f%n", color, radius);
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height, String color) {
        System.out.printf("SVG rectangle (%s), %.1f x %.1f%n",
                color, width, height);
    }
}

// Abstraction: holds the implementor contract, not concrete classes.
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

// Refined Abstraction A.
class Circle extends Shape {
    private final double x;
    private final double y;
    private final double radius;

    Circle(DrawingBackend backend, double x, double y,
           double radius, String color) {
        super(backend, color);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.x = x;
        this.y = y;
        this.radius = radius;
    }

    @Override
    public void draw() {
        backend().drawCircle(x, y, radius, color());
    }
}

// Refined Abstraction B.
class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(DrawingBackend backend, double x, double y,
              double width, double height, String color) {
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

public class AbstractionDesignDemo {
    public static void main(String[] args) {
        // Composition root selects the implementation.
        Shape rasterCircle =
                new Circle(new RasterBackend(), 10, 10, 5, "red");
        Shape svgCircle =
                new Circle(new SvgBackend(), 10, 10, 5, "red");
        Shape svgRectangle =
                new Rectangle(new SvgBackend(), 2, 3, 8, 4, "blue");

        // Client works only with the abstraction.
        rasterCircle.draw();
        svgCircle.draw();
        svgRectangle.draw();
    }
}
```

Sample output:

```text
Raster circle (red), radius 5.0
SVG circle (red), radius 5.0
SVG rectangle (blue), 8.0 x 4.0
```

When `PdfBackend implements DrawingBackend` is added, neither `Circle` nor `Rectangle` needs to be edited. When `Triangle extends Shape` is added, the new class calls the appropriate operation on `DrawingBackend` without checking whether raster, SVG, or PDF is in use.

## Distinguishing Type Checks in the Abstraction from Selecting Implementations at the Composition Root

Not every type check in an application is wrong. It must be placed in the right location for the right purpose.

**In the abstraction's high-level behavior:** never ask what class the backend is in order to decide how to call it. Behavior should rely on the shared contract and dynamic dispatch. This is the core mechanism that lets Bridge decouple the two dimensions.

**At the composition root or factory:** configuration such as `renderer=svg` can be read to choose `new SvgBackend()`. That is the place responsible for constructing and wiring objects. Selecting an implementation from configuration does not couple the abstraction to concrete types.

Example:

```java
DrawingBackend backend;
if ("raster".equals(rendererName)) {
    backend = new RasterBackend();
} else if ("svg".equals(rendererName)) {
    backend = new SvgBackend();
} else {
    throw new IllegalArgumentException(
            "Unsupported renderer: " + rendererName);
}

Shape shape = new Circle(backend, 10, 10, 5, "red");
shape.draw();
```

Concrete-class selection branching is confined to the assembly point. `Shape` and refined abstractions do not need to know configuration strings or backend names.

## When an Abstraction Needs an Optional Capability

Sometimes only certain backends support a capability, such as exporting animations or creating transitions. Do not add a method to the shared interface and have unsupported backends return `false`, ignore the command, or throw `UnsupportedOperationException`.

A dedicated capability can be modeled instead:

```java
import java.util.Objects;

interface DrawingBackend {
    void drawCircle(double x, double y, double radius, String color);
}

interface AnimationBackend extends DrawingBackend {
    void animateCircle(double fromRadius, double toRadius, int durationMs);
}
```

An abstraction that requires animation can accept `AnimationBackend` directly in its constructor:

```java
class AnimatedCircle {
    private final AnimationBackend backend;

    AnimatedCircle(AnimationBackend backend) {
        this.backend = Objects.requireNonNull(backend, "backend");
    }

    void animate() {
        backend.animateCircle(2, 10, 500);
    }
}
```

That way, the constructor parameter type expresses the capability requirement. If implementations are loaded dynamically, a factory can verify the capability before constructing `AnimatedCircle` and return a clear configuration error if the backend does not meet it.

Do not scatter `instanceof AnimationBackend` checks throughout every `Shape` method. If an abstraction genuinely requires that capability, express it in the dependency type or in a factory responsible for compatibility checks.

## Signs the Abstraction Knows Too Much About the Backend

During code reviews, look for these patterns in abstraction and refined abstraction classes:

- `backend instanceof SvgBackend` or `backend instanceof RasterBackend`.
- `backend.getClass() == SvgBackend.class`.
- Casts such as `((SvgBackend) backend).exportDocument()`.
- `switch` or `if/else` statements keyed on concrete class names.
- Calling getters to inspect internal state specific to one backend and deciding the next operation from it.
- Lists of concrete classes that must be updated every time a new implementation is added.

Not every `instanceof` is a bug. Type checks at integration boundaries, data converters, or factories may be necessary. The question to ask is: **does high-level behavior depend on the implementor's concrete identity to accomplish its task?** If so, revisit the interface and the implementor's responsibilities.

## Refactoring Behavior That Checks Concrete Types

When you find backend-checking branches inside an abstraction, you can refactor in this sequence:

1. **Identify the behavior the abstraction wants to achieve.** For example, `Circle` wants to draw a circle, not generate pixels or write SVG.
2. **Extract the operation on the implementor.** Place `drawCircle(x, y, radius, color)` on `DrawingBackend` if all valid backends can carry out this behavior.
3. **Move the details into concrete implementors.** Pixel-generation code moves to `RasterBackend`; vector-element code moves to `SvgBackend`.
4. **Replace conditional branches with an interface call.** `Circle.draw()` calls `backend.drawCircle(...)` without knowing the runtime class.
5. **Move concrete-class selection to the composition root.** A factory or configuration layer instantiates the backend and passes it into the abstraction's constructor.
6. **Verify adding a new implementation.** Create a fake or a third backend solely by implementing the interface. If the abstraction still needs edits, the contract may be incomplete or leaking concrete details.

After refactoring, adding a backend normally requires only implementing the interface and registering it at the assembly point. Existing abstractions continue working through the stable contract.

## Testing to Catch Concrete-Type Dependencies

An effective test technique is to use a fake implementor that is not one of the production concrete classes:

```java
class RecordingBackend implements DrawingBackend {
    String lastOperation;

    @Override
    public void drawCircle(double x, double y,
                           double radius, String color) {
        lastOperation = "circle:" + radius + ":" + color;
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height, String color) {
        lastOperation = "rectangle:" + width + "x" + height + ":" + color;
    }
}
```

Pass `RecordingBackend` into `Circle`, call `draw()`, and assert that the operation and arguments were recorded accurately. If the abstraction only works with pre-known `RasterBackend` and `SvgBackend` classes, it is very likely inspecting concrete types or relying on proprietary APIs.

Testing should cover three levels:

- **Abstraction tests:** use a fake implementor to verify the abstraction calls the right operations with the right data.
- **Implementor contract tests:** run the same contract tests against each backend to verify all classes implement the same semantics.
- **Composition tests:** verify the factory or configuration wires the right abstraction/implementation pair.

## Distinguishing from Adapter and Strategy

Adapter can be used to wrap a legacy library whose API differs from the `Implementor` interface. Once adapted to the shared interface, the abstraction calls only that contract without needing to know which class the adapter wraps.

Strategy also uses polymorphism to swap algorithms through an interface. If `Circle` chooses between two outline-calculation algorithms, Strategy may be suitable. Bridge focuses on decoupling an abstraction hierarchy from an implementation hierarchy. In both cases, high-level behavior should still invoke the published contract rather than inspecting concrete classes to select an execution branch.

When designing the abstraction side, keep the API focused on business intent, use the implementor interface for primitive operations, and let dynamic dispatch select the execution mechanism. If the abstraction needs to know which class the backend is, check whether the contract is missing a shared operation or a dedicated capability. When the boundary is right, adding new implementations requires no edits to existing high-level behavior.
