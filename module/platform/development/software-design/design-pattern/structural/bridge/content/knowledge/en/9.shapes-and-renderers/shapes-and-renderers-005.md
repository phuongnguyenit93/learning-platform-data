# Connecting Each Shape Type to Each Renderer via Constructor

An easy way to observe the Bridge pattern is to separate **the geometry to be drawn** from **how that shape is drawn**. `Circle` and `Rectangle` describe shape types along with geometric data; `VectorRenderer` and `RasterRenderer` describe how to represent shapes on each output medium. Each shape receives a `Renderer` object via its constructor and holds that reference to delegate when drawing is needed.

This pairing allows combining every shape type with every compatible renderer. We can create vector circles, vector rectangles, raster circles, and raster rectangles without creating four separate classes such as `VectorCircle`, `RasterCircle`, `VectorRectangle`, and `RasterRectangle`.

## 1. Identifying the Two Dimensions of Variation

In this example, there are two independent dimensions of change:

- **Shape types:** circle, rectangle, and new shapes that may appear later.
- **Rendering approaches:** vector, raster, and new representations such as SVG, canvas, or other graphics devices.

If inheritance is used to encode every pair, with `N` shape types and `M` renderers, the number of combined classes can reach `N × M`. Adding a new renderer would require adding a class for every shape type. Adding a new shape would require a class for every renderer.

Bridge separates those two dimensions into two hierarchies:

| Bridge Role | Component in Example | Responsibility |
|---|---|---|
| Abstraction | `Shape` | Holds a `Renderer` reference and defines the `draw()` operation |
| RefinedAbstraction | `Circle`, `Rectangle` | Stores geometric data and invokes the appropriate render operation |
| Implementor | `Renderer` | Declares the drawing operations shapes need |
| ConcreteImplementor | `VectorRenderer`, `RasterRenderer` | Executes drawing operations according to a specific representation |
| Client / composition root | `main()` | Creates renderers, creates shapes, and pairs each combination via constructor |

Note that `Circle` does not inherit from `VectorRenderer`, nor does `VectorRenderer` inherit from `Shape`. Shapes hold a reference to the renderer interface through composition. Inheritance relationships exist only within each dimension: `Circle` and `Rectangle` inherit from `Shape`; renderers implement `Renderer`.

## 2. The Renderer Contract and Shape's Constructor

The `Renderer` contract needs to provide the foundational operations required by shapes. In the example, the two operations are drawing a circle and drawing a rectangle. Parameters are just coordinates and dimensions, so the renderer does not need to know about the `Circle` or `Rectangle` classes.

`Shape` accepts `Renderer` in its constructor, checks for null, and stores it in a `final` field. That way, every subclass is guaranteed to have a valid renderer as soon as it is created. The protected `renderer()` method allows subclasses to call the contract without exposing the internal field to clients.

```java
import java.util.List;
import java.util.Objects;

interface Renderer {
    void drawCircle(double centerX, double centerY, double radius);

    void drawRectangle(double x, double y, double width, double height);
}

abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract void draw();
}
```

The `final` field carries design intent: the renderer is selected at initialization and does not silently change during the shape's lifetime. If changing the renderer is needed, the client can create a new shape with another renderer or design a dedicated replacement operation when runtime requirements truly call for it. Constructor injection makes dependencies explicit right at the object creation site.

## 3. Creating the RefinedAbstractions

Each shape class stores its own geometric data. When `draw()` is called, that class forwards the necessary values through the `Renderer` interface.

```java
final class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;

    Circle(Renderer renderer, double centerX, double centerY, double radius) {
        super(renderer);
        if (!Double.isFinite(centerX) || !Double.isFinite(centerY)) {
            throw new IllegalArgumentException("Circle coordinates must be finite");
        }
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException("Radius must be positive and finite");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.radius = radius;
    }

    @Override
    public void draw() {
        renderer().drawCircle(centerX, centerY, radius);
    }
}

final class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(Renderer renderer, double x, double y,
              double width, double height) {
        super(renderer);
        if (!Double.isFinite(x) || !Double.isFinite(y)) {
            throw new IllegalArgumentException("Rectangle coordinates must be finite");
        }
        if (!Double.isFinite(width) || !Double.isFinite(height)
                || width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Dimensions must be positive and finite");
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public void draw() {
        renderer().drawRectangle(x, y, width, height);
    }
}
```

`Circle` knows its center and radius; `Rectangle` knows its position and dimensions. They contain no `if` statements checking whether the renderer is vector or raster. Nor is there any SVG-building or pixel-writing logic in either shape class. Their responsibility is translating the high-level `draw()` behavior into the appropriate primitive call through `Renderer`.

## 4. Creating the ConcreteImplementors

Each renderer implements the same contract but can use different algorithms or libraries. The example below simulates output with messages to keep focus on the Bridge structure; in a real application, `VectorRenderer` might write SVG commands while `RasterRenderer` writes to a canvas or pixel buffer.

```java
final class VectorRenderer implements Renderer {
    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        System.out.printf(
                "Vector circle: center=(%.1f, %.1f), radius=%.1f%n",
                centerX, centerY, radius);
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height) {
        System.out.printf(
                "Vector rectangle: x=%.1f, y=%.1f, width=%.1f, height=%.1f%n",
                x, y, width, height);
    }
}

final class RasterRenderer implements Renderer {
    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        System.out.printf(
                "Rasterize circle: center=(%.1f, %.1f), radius=%.1f%n",
                centerX, centerY, radius);
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height) {
        System.out.printf(
                "Rasterize rectangle: x=%.1f, y=%.1f, width=%.1f, height=%.1f%n",
                x, y, width, height);
    }
}
```

Both renderers know how to process geometric parameters, yet neither knows which abstraction type or client is using the shape. If a backend requires a specific graphics library, its imports and SDK objects should appear only inside the ConcreteImplementor.

## 5. Pairing Each Shape with Each Renderer via Constructor

The client creates renderers first, then passes the appropriate renderer into each shape's constructor. This is the assembly point for the two dimensions of variation.

```java
public class ShapeRendererBridgeDemo {
    public static void main(String[] args) {
        Renderer vector = new VectorRenderer();
        Renderer raster = new RasterRenderer();

        List<Shape> shapes = List.of(
                new Circle(vector, 10, 10, 5),
                new Rectangle(vector, 0, 0, 20, 12),
                new Circle(raster, 10, 10, 5),
                new Rectangle(raster, 0, 0, 20, 12)
        );

        shapes.forEach(Shape::draw);
    }
}
```

Illustrative output:

```text
Vector circle: center=(10.0, 10.0), radius=5.0
Vector rectangle: x=0.0, y=0.0, width=20.0, height=12.0
Rasterize circle: center=(10.0, 10.0), radius=5.0
Rasterize rectangle: x=0.0, y=0.0, width=20.0, height=12.0
```

Each shape type is combined with both renderers. `Circle` does not need two separate subclasses for vector and raster; neither does `Rectangle`. If `SvgRenderer` is added, we can pass the new instance into `Circle`'s or `Rectangle`'s constructor without modifying the shape classes.

Combination matrix:

| | `VectorRenderer` | `RasterRenderer` |
|---|---|---|
| `Circle` | `new Circle(vector, ...)` | `new Circle(raster, ...)` |
| `Rectangle` | `new Rectangle(vector, ...)` | `new Rectangle(raster, ...)` |

With `N` shape types and `M` compatible renderers, the client can assemble the pairs it needs without declaring `N × M` combined classes. Shape classes and renderers are defined separately; the constructor simply selects the concrete pair for an object.

## 6. Where to Create Renderers and How to Share Them?

Do not let `Circle` call `new VectorRenderer()` itself or decide the renderer type in a default constructor. If a shape instantiates its own backend, it becomes locked to a specific rendering approach and is hard for clients to swap or test.

Create renderers at the **composition root**: application startup, a factory, or dependency injection configuration. This location knows the output configuration and can wire the appropriate objects. For example:

```java
enum OutputMode { VECTOR, RASTER }
```

In the composition root or initialization method, select the renderer based on configuration:

```java
OutputMode outputMode = OutputMode.VECTOR;
Renderer renderer;
switch (outputMode) {
    case VECTOR:
        renderer = new VectorRenderer();
        break;
    case RASTER:
        renderer = new RasterRenderer();
        break;
    default:
        throw new IllegalArgumentException("Unsupported output mode");
}

Shape shape = new Circle(renderer, 4, 6, 2.5);
shape.draw();
```

`outputMode` and the `VECTOR`, `RASTER` constants represent application configuration. This selection logic sits outside the shape classes. If a dependency injection container is used, the container can instantiate the renderer and pass it into the constructor instead of the switch block.

A single renderer can be shared across multiple shapes if it does not hold per-draw state or is designed to be safe when shared. If a renderer is bound to a specific canvas, document, window, or buffer, create and pass the proper instance scoped to that resource. Do not share a mutable renderer across multiple threads without defining synchronization.

## 7. Testing the Wiring

Constructor injection makes it possible to test shapes without a graphics library. A fake renderer can be created to record invoked operations:

```java
final class RecordingRenderer implements Renderer {
    private String lastCall;

    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        lastCall = "circle:" + centerX + "," + centerY + "," + radius;
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height) {
        lastCall = "rectangle:" + x + "," + y + "," + width + "," + height;
    }

    String lastCall() {
        return lastCall;
    }
}

// In a test:
RecordingRenderer fake = new RecordingRenderer();
Shape circle = new Circle(fake, 2, 3, 4);
circle.draw();

if (!"circle:2.0,3.0,4.0".equals(fake.lastCall())) {
    throw new AssertionError("Circle did not delegate to drawCircle");
}
```

Similar tests can verify that `Rectangle` calls `drawRectangle` properly, constructors reject a null renderer, and invalid dimensions are rejected. Besides delegation tests, each renderer's algorithm should have dedicated tests using known geometric inputs.

An integration test can iterate over supported pairs in the combination matrix. The goal is to confirm every shape works with every renderer promised by the contract. If a renderer does not support a shape type, express that limitation in the contract or a capability interface, and verify compatibility at wiring time rather than letting failures surface late when `draw()` runs.

## 8. When Adding a Shape Type or Renderer

When adding a new renderer, implement `Renderer` and configure it at the composition root. Existing shape classes do not need to change if the renderer fully supports the contract.

When adding a new shape type, create a subclass of `Shape` and call the corresponding operation on `Renderer`. This may require adding a method to `Renderer` and updating ConcreteImplementors. Therefore, the renderer contract should represent a stable set of geometric operations suited to the problem domain. If the number of shapes and operations keeps growing, consider an intermediate geometric model such as path or commands for renderers to process instead of adding unbounded specialized methods.

Do not add a dummy default method for unsupported renderers. If renderers have different capabilities, split capabilities into separate interfaces or define the valid pair set. A clear contract helps clients know which pairs can be wired together.

## 9. Common Mistakes When Connecting via Constructor

| Mistake | Consequence | Fix |
|---|---|---|
| Shape instantiates a concrete renderer itself | Shape is locked to a backend | Accept the `Renderer` interface via constructor |
| Constructor accepts `VectorRenderer` instead of `Renderer` | Cannot swap with raster or a fake | Use the interface type for parameters and fields |
| Renderer accepts concrete `Circle` or `Rectangle` | Implementation contract depends on abstraction | Pass neutral geometric data through renderer operations |
| Shape class has `if (renderer instanceof ...)` branches | Every shape must know every backend | Move specialized behavior into ConcreteImplementors |
| Using one mutable renderer for independent resources | Drawing state can get mixed up | Choose an instance scope matching the canvas or session |
| Adding subclasses for each shape–renderer pair | Combined classes grow by the product of both dimensions | Keep two separate hierarchies and connect via composition |

## 10. Review Checklist

- [ ] `Shape` holds a `Renderer` reference via composition.
- [ ] Every shape class accepts `Renderer` via constructor and validates required dependencies.
- [ ] Shape classes do not instantiate concrete renderers themselves.
- [ ] ConcreteImplementors only implement the renderer contract and handle their own algorithms.
- [ ] `Renderer` parameters are neutral geometric data, not concrete abstraction classes.
- [ ] The composition root is responsible for selecting and pairing renderers with each shape.
- [ ] Renderer lifecycle and shareability are clearly defined.
- [ ] Supported combinations have appropriate tests.

Connecting shapes to renderers via constructors makes the implementation choice explicit right at object creation. The Abstraction remains responsible for describing shapes, the renderer remains responsible for representing shapes, and the client decides how to pair the two dimensions. When adding new shape types or rendering approaches, you can extend the exact side that needs change without multiplying every combination into separate subclasses.
