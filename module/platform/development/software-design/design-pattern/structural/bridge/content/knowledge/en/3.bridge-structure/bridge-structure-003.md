# Implementor: Declaring Operations Serving the Abstraction Side

In Bridge, **Implementor** is the contract describing the underlying operations that the **Abstraction** side needs to use. This contract establishes the boundary between high-level functionality and how that functionality is executed. **ConcreteImplementor** classes provide the concrete execution, while the abstraction only invokes the operations declared in the contract.

The key point when designing Implementor is choosing the right level of operations. The operations must be sufficient for the abstraction to fulfill its responsibilities, but the contract should not depend on a specific abstraction class or expose internal details of a single platform.

## 1. What Role Does Implementor Play?

A Bridge has two sides that vary independently:

- Abstraction provides the behavior requested by the client. It decides *what needs to be done* at a business or functional level.
- Implementor declares the underlying operations for the abstraction to carry out that behavior. It defines *what the implementation side can be asked to do*.
- ConcreteImplementor implements those operations for a specific technology, device, or environment.

Abstraction holds a reference to Implementor through the contract. Therefore, it does not need to know whether the object behind it is an SVG renderer, an on-screen drawer, a physical device, or a trace recorder for testing.

For example, a drawing system has shapes such as rectangles and triangles. The client calls `draw()` on a shape. A rectangle knows how to decompose its geometry into four edges; a triangle knows how to decompose into three edges. Both only need a primitive operation to draw a line segment. The `DrawingApi` contract can declare `drawLine(...)`, while each renderer decides how to turn a line segment into appropriate output.

In this example:

- `Shape` is the Abstraction.
- `Rectangle` and `Triangle` are variants on the abstraction side.
- `DrawingApi` is the Implementor.
- `SvgDrawingApi` and `TraceDrawingApi` are ConcreteImplementors.

## 2. Which Operations Should Be Placed in Implementor?

Start from the high-level behaviors the abstraction must provide, then identify the minimal primitive operations needed to implement them.

One practical approach:

1. List the behaviors the client calls on the abstraction, such as `draw()` or `resize()`.
2. Analyze which primitive operations each behavior needs from the implementation side.
3. Find the common set of operations that can serve multiple abstraction variants.
4. Place those common operations into the Implementor contract, with parameters and results clear enough for every ConcreteImplementor to implement.
5. Check whether the abstraction can use the contract without inspecting concrete classes.

Not every method on the abstraction must have a corresponding method in Implementor. One high-level behavior can be composed of multiple primitive operations. Conversely, one primitive operation can serve multiple high-level behaviors.

In the shape-drawing example, if Implementor declared `drawRectangle(...)` and `drawTriangle(...)`, implementation classes would have to know the concepts of rectangle and triangle. When adding a new shape type, we might have to update every renderer. The contract would then be carrying knowledge from the abstraction side over to the implementation side.

If the contract only declares `drawLine(...)`, each shape decides for itself which line segments are needed. The renderer only needs to know how to draw a line segment. This design keeps the boundary cleaner and allows adding new shape types without forcing renderers to understand those shape types.

However, smaller operations are not always better. If a platform can only execute a monolithic command, or a monolithic operation is the stable unit of the problem domain, the contract can declare operations at a higher level. Choose the level of abstraction based on what the sides genuinely need to share.

## 3. The Contract Must Also Describe Semantics

Method signatures specify operation names, parameters, and return types. They do not fully describe how every ConcreteImplementor must behave. A good contract clarifies semantics so the abstraction can rely on the same expectations even when the implementation changes.

When designing each operation, specify:

| Contract element | What to clarify |
|---|---|
| Name and purpose | What does the operation do, and at what level? |
| Parameters | What are the units of measurement, valid ranges, coordinate systems, and boundary values? |
| Result | What data is returned, or does it only produce a side effect? |
| Ordering | Must the order of consecutive calls be preserved? |
| Errors | Which cases can fail, and how are errors reported? |
| Resources | Who creates, uses, and releases resources? |
| Execution | Is the operation synchronous or asynchronous; are there calling-thread requirements? |

Not every contract needs to specify all of the items above. Document what affects how the abstraction uses the operation and what every ConcreteImplementor must follow.

For `DrawingApi.drawLine(x1, y1, x2, y2)`, for example, you can specify that coordinates use the same logical coordinate system, the X-axis increases to the right, the Y-axis increases downward, each call represents one line segment, and call order is preserved. An SVG renderer can convert logical coordinates into SVG elements; another renderer can convert them into custom drawing commands. Both must still obey the shared meaning of the operation.

If one implementation silently ignores invalid commands while another throws an exception, the abstraction will behave differently when objects are swapped. Thus, error-reporting behavior is also part of the contract whenever errors affect the abstraction's control flow.

## 4. Java Example: A Line-Drawing Contract

The example below uses a single primitive operation `drawLine`. Shapes decompose their geometry into line segments themselves; renderers are only responsible for representing each line segment in their own way.

~~~java
import java.util.Locale;
import java.util.Objects;

// Implementor: primitive operation contract needed by Shape.
interface DrawingApi {
    /**
     * Draws a line segment in the shared logical coordinate system.
     * Each call represents one segment and call order is preserved.
     */
    void drawLine(double x1, double y1, double x2, double y2);
}

// ConcreteImplementor: converts a line segment into an SVG element.
final class SvgDrawingApi implements DrawingApi {
    @Override
    public void drawLine(double x1, double y1, double x2, double y2) {
        System.out.printf(
                Locale.ROOT,
                "<line x1=\"%.1f\" y1=\"%.1f\" x2=\"%.1f\" y2=\"%.1f\" />%n",
                x1, y1, x2, y2
        );
    }
}

// ConcreteImplementor: records commands for observation or testing.
final class TraceDrawingApi implements DrawingApi {
    @Override
    public void drawLine(double x1, double y1, double x2, double y2) {
        System.out.printf(
                Locale.ROOT,
                "drawLine (%.1f, %.1f) -> (%.1f, %.1f)%n",
                x1, y1, x2, y2
        );
    }
}

// Abstraction: holds Implementor and provides a delegation point.
abstract class Shape {
    private final DrawingApi drawingApi;

    protected Shape(DrawingApi drawingApi) {
        this.drawingApi = Objects.requireNonNull(drawingApi, "drawingApi");
    }

    protected final void drawLine(
            double x1, double y1, double x2, double y2
    ) {
        drawingApi.drawLine(x1, y1, x2, y2);
    }

    public abstract void draw();
}

// Abstraction variant: rectangle composed of four line segments.
final class Rectangle extends Shape {
    private final double x;
    private final double y;
    private final double width;
    private final double height;

    Rectangle(
            DrawingApi drawingApi,
            double x, double y, double width, double height
    ) {
        super(drawingApi);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException(
                    "width and height must be positive"
            );
        }
        this.x = x;
        this.y = y;
        this.width = width;
        this.height = height;
    }

    @Override
    public void draw() {
        double right = x + width;
        double bottom = y + height;

        drawLine(x, y, right, y);
        drawLine(right, y, right, bottom);
        drawLine(right, bottom, x, bottom);
        drawLine(x, bottom, x, y);
    }
}

// Another abstraction variant: triangle composed of three line segments.
final class Triangle extends Shape {
    private final double x1, y1;
    private final double x2, y2;
    private final double x3, y3;

    Triangle(
            DrawingApi drawingApi,
            double x1, double y1,
            double x2, double y2,
            double x3, double y3
    ) {
        super(drawingApi);
        this.x1 = x1;
        this.y1 = y1;
        this.x2 = x2;
        this.y2 = y2;
        this.x3 = x3;
        this.y3 = y3;
    }

    @Override
    public void draw() {
        drawLine(x1, y1, x2, y2);
        drawLine(x2, y2, x3, y3);
        drawLine(x3, y3, x1, y1);
    }
}

public class BridgeImplementorDemo {
    public static void main(String[] args) {
        Shape svgRectangle =
                new Rectangle(new SvgDrawingApi(), 10, 10, 80, 40);
        Shape tracedTriangle =
                new Triangle(
                        new TraceDrawingApi(),
                        10, 10, 50, 70, 90, 10
                );

        // The same abstraction can be combined with a different implementation.
        Shape tracedRectangle =
                new Rectangle(new TraceDrawingApi(), 0, 0, 30, 20);
        Shape svgTriangle =
                new Triangle(
                        new SvgDrawingApi(),
                        0, 0, 20, 30, 40, 0
                );

        svgRectangle.draw();
        tracedTriangle.draw();
        tracedRectangle.draw();
        svgTriangle.draw();
    }
}
~~~

### Tracing Calls Across the Contract

When `svgRectangle.draw()` is called, `Rectangle` computes four edges based on its coordinates, width, and height. Each edge becomes a `drawLine(...)` call. The call goes through `Shape`'s `drawingApi` field to `SvgDrawingApi`, where the coordinates are turned into SVG elements.

When `tracedTriangle.draw()` is called, `Triangle` computes three edges and sends three calls to the same `DrawingApi` contract. The target object receiving the calls this time is `TraceDrawingApi`, so the output consists of trace lines. `Triangle` does not need any changes to work with this renderer.

| Component | Role | What it needs to know |
|---|---|---|
| `Shape` | Abstraction | Has a `DrawingApi` to delegate operations to |
| `Rectangle`, `Triangle` | Abstraction variants | How to decompose geometry into line segments |
| `DrawingApi` | Implementor | The semantics and signature of the `drawLine` operation |
| `SvgDrawingApi` | ConcreteImplementor | How to represent a line segment as SVG |
| `TraceDrawingApi` | ConcreteImplementor | How to record a drawing command |

The contract does not declare `drawRectangle` or `drawTriangle`, so renderers do not need to depend on shape classes. When adding `Hexagon`, we only need to create a new abstraction variant and use the line segments already in the contract. When adding a new renderer, that class only needs to implement `DrawingApi`.

## 5. Keeping Implementor Stable and Sufficient

The Implementor contract is the shared dependency point between the abstraction and all concrete implementations. Changing the contract can affect all implementation classes, so think carefully before adding or altering operations.

**Only declare operations the abstraction actually needs.** A method not used by the abstraction can force every ConcreteImplementor to implement unnecessary work. If there are multiple groups of optional operations, consider splitting them into smaller capability contracts instead of putting everything into one large interface.

**Do not put backend-specific types into the shared contract.** If `DrawingApi` accepts an `SvgElement` object or a graphics class available only in one particular library, other implementations will have to depend on that technology. Use stable data types and concepts that all sides can understand.

**Do not hide a vague contract behind a generic parameter.** A method like `execute(Object command)` looks flexible, but implementors do not know which command types to support, what data is valid, or what the result should be. If the operation domain has clear structure, express that structure using specific methods or data types.

**Do not let the abstraction check the ConcreteImplementor type.** Branches such as `instanceof SvgDrawingApi` or `instanceof TraceDrawingApi` inside `Shape` defeat the benefit of the contract. If the abstraction needs a shared capability, express that capability in Implementor; if a capability exists only in some backends, reconsider the contract design or scope the feature explicitly.

**Keep semantics consistent across implementations.** Two classes implementing the same interface that interpret units, call ordering, or errors differently will make swapping implementations unsafe. Document important rules in API documentation and verify them with contract tests.

## 6. Checking Whether an Implementor Is Well Designed

Before finalizing the contract, review these questions:

1. Do the declared operations directly serve the behaviors provided by the abstraction?
2. Is the operation level fundamental enough to be shared by multiple abstraction variants?
3. Can ConcreteImplementors fulfill the contract without knowing concrete abstraction classes?
4. Do names, parameters, results, and errors have consistent semantics across implementations?
5. Does the contract avoid depending on libraries, devices, or formats specific to a single backend?
6. When adding a new abstraction or ConcreteImplementor, do unrelated classes remain untouched?

If the answers show that the contract is stable, clear in semantics, and small enough to serve high-level behaviors, it is fulfilling its Implementor role in Bridge. Abstraction can focus on its functionality, while each ConcreteImplementor is responsible for turning shared operations into actions suited to its environment.
