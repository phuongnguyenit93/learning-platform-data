# Limiting Implementation Dependencies on Clients and RefinedAbstraction

In Bridge, the implementation side provides the means to carry out primitive operations through the `Implementor` contract. A `Concrete Implementor` needs to know that contract and the technical APIs it uses. It does not need to know which client is calling, which use case the client is executing, or which concrete abstraction delegated the operation.

If `SvgBackend` has to import `Circle`, check `instanceof UrgentShape`, or call `client.onRendered()`, the implementation side has developed a reverse dependency on classes from the abstraction or application side. Whenever a new `Refined Abstraction` is added or the client changes, the backend may have to be modified too. The Bridge boundary is then no longer independent.

The design principle is: **a Concrete Implementor depends on the Implementor contract and its required technical components; any information it needs must be passed through the contract using neutral data.** The Abstraction orchestrates high-level behavior, while the implementor executes the requested operation.

## Dependency Direction in Bridge

The client calls the `Abstraction` API. The abstraction holds an `Implementor` reference and delegates primitive operations. `Refined Abstraction` extends the abstraction to expand high-level behavior. `Concrete Implementor` implements the implementor interface.

```mermaid
classDiagram
    class Client
    class Abstraction {
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction {
        +extendedOperation()
    }
    class Implementor {
        <<interface>>
        +primitiveOperation(data)
    }
    class ConcreteImplementor {
        +primitiveOperation(data)
    }
    Client --> Abstraction : calls API
    RefinedAbstraction --|> Abstraction
    Abstraction --> Implementor : delegates
    ConcreteImplementor ..|> Implementor : implements
```

The arrows show the key relationships:

- Client knows the abstraction it uses.
- Abstraction knows the implementor interface, without needing to know concrete classes.
- Refined Abstraction knows the base abstraction class to inherit shared behavior.
- Concrete Implementor knows the implementor interface in order to fulfill the contract; it needs no reference to Client or Refined Abstraction.

The composition root (the object wiring point, typically in startup configuration or a factory) may know concrete classes on both sides to assemble a compatible pair. This is where objects are selected and connected. The presence of concrete types in the composition root does not mean the concrete implementor should know about clients or refined abstractions.

## Signs of Inappropriate Reverse Dependencies

Consider a shape-drawing backend example. The following code shows a tightly coupled design:

```java
abstract class Shape { }

class Circle extends Shape {
    double radius() { return 5; }
}

class Rectangle extends Shape {
    double width() { return 8; }
}

class DrawingClient {
    void onRendered(Shape shape) { }
}

interface DrawingBackend {
    void render(Shape shape, DrawingClient client);
}

class SvgBackend implements DrawingBackend {
    @Override
    public void render(Shape shape, DrawingClient client) {
        if (shape instanceof Circle) {
            Circle circle = (Circle) shape;
            System.out.println("Create SVG circle with radius "
                    + circle.radius());
        } else if (shape instanceof Rectangle) {
            Rectangle rectangle = (Rectangle) shape;
            System.out.println("Create SVG rectangle with width "
                    + rectangle.width());
        }

        client.onRendered(shape);
    }
}
```

This design has three problems:

- `SvgBackend` depends on `Shape`, `Circle`, and `Rectangle` from the abstraction side.
- When `Triangle` or `HighlightedCircle` is added, the backend must be modified to recognize the new class.
- The backend knows `DrawingClient` and how the client wants completion notifications. This pulls application logic into primitive infrastructure details.

If there are multiple backends, each backend may have to repeat the refined abstraction type-checking branches. If there are multiple clients, the implementor may have to support different callback APIs. The two dimensions of variation become bound together again.

## Passing Data Through a Neutral Contract

An implementation often needs data to carry out an operation: coordinates, dimensions, color, content, format, or resource IDs. This data should be represented using parameters or neutral data types belonging to the implementor contract.

For instance, instead of passing `Circle` to the backend, the abstraction calls `drawCircle(centerX, centerY, radius, color)`. The backend receives the exact data it needs without knowing whether the data came from `Circle`, `AnimatedCircle`, or another refined abstraction.

If there are many parameters or complex structures, you can create a value object such as `CircleSpec` or `RenderRequest`. Place this data type in the shared contract package, not in the package containing `Refined Abstraction` classes. Value objects should carry data and stable semantics; they should not hold references to clients or contain business behavior from the abstraction.

Pass enough data for the implementor to perform the operation, without putting the entire abstraction object into the contract just so the backend can read internal state itself. Whenever the implementor needs a new attribute, evaluate whether that attribute truly belongs to the primitive operation's semantics or is merely a rule of a refined abstraction.

## Java Example: Backend Independent of Client and Refined Abstraction

In the example below, `DrawingBackend` is the implementor contract. `SvgBackend` and `RasterBackend` accept only geometric data and color. `Shape` holds the backend via composition; `Circle` and `Rectangle` orchestrate the appropriate operations. The client works solely with `Shape`.

```java
import java.util.Objects;

// Implementor contract: contains only operations and data needed by the backend.
interface DrawingBackend {
    void drawCircle(double centerX, double centerY,
                    double radius, String color);

    void drawRectangle(double x, double y,
                       double width, double height, String color);
}

// Concrete Implementor: depends on DrawingBackend and its technical API.
class SvgBackend implements DrawingBackend {
    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        System.out.printf(
                "SVG circle: cx=%.1f, cy=%.1f, r=%.1f, fill=%s%n",
                centerX, centerY, radius, color);
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height, String color) {
        System.out.printf(
                "SVG rectangle: x=%.1f, y=%.1f, w=%.1f, h=%.1f, fill=%s%n",
                x, y, width, height, color);
    }
}

class RasterBackend implements DrawingBackend {
    @Override
    public void drawCircle(double centerX, double centerY,
                           double radius, String color) {
        System.out.println("Raster: draw circle " + color);
    }

    @Override
    public void drawRectangle(double x, double y,
                              double width, double height, String color) {
        System.out.println("Raster: draw rectangle " + color);
    }
}

// Abstraction: depends only on the Implementor interface.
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

// Refined Abstraction: decides to invoke the circle operation.
class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;

    Circle(DrawingBackend backend, double centerX, double centerY,
           double radius, String color) {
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

// Refined Abstraction: decides to invoke the rectangle operation.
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

// Client: unaware of concrete backends and never calls backends directly.
class DrawingClient {
    public void display(Shape shape) {
        shape.draw();
    }
}

public class ImplementationBoundaryDemo {
    public static void main(String[] args) {
        // The composition root is allowed to select concrete classes.
        Shape circle = new Circle(new SvgBackend(), 10, 12, 5, "red");
        Shape rectangle = new Rectangle(
                new RasterBackend(), 2, 3, 8, 4, "blue");

        DrawingClient client = new DrawingClient();
        client.display(circle);
        client.display(rectangle);
    }
}
```

Sample output:

```text
SVG circle: cx=10.0, cy=12.0, r=5.0, fill=red
Raster: draw rectangle blue
```

`SvgBackend` does not import or call `DrawingClient`, `Shape`, `Circle`, or `Rectangle`. It simply implements `DrawingBackend` and receives the values needed for drawing. When `Triangle` is added, the backend needs no modification if the contract already has suitable operations or the refined abstraction can express the behavior using existing operations.

## When the Implementor Needs to Return Results or Emit Events

Not every primitive operation only has side effects. An implementor might need to return a resource ID, a file write result, or an execution status. Represent the result in the contract instead of having the backend call back into the client.

For example, if the backend creates a document and needs to return an identifier:

```java
interface DocumentBackend {
    String createDocument(String title, String content);
}
```

The abstraction receives the `String` or a neutral result type and decides the next step. The concrete implementor does not need to know whether the client will display the identifier, store it, or forward it to another service.

If asynchronous notifications are needed, the contract can be designed to return a `CompletionStage<Result>` or accept a neutral listener interface declared alongside the implementor contract. The listener should only describe technical events or results that the implementor needs to publish. Avoid passing a concrete `DrawingClient` or `RefinedAbstraction` as a callback.

Callbacks are not always wrong. They become an inappropriate reverse dependency when the implementor knows the API or specific rules of a client or refined abstraction. A neutral listener can be a valid part of the contract when asynchrony is a genuine requirement and the callback lifecycle is clearly specified.

## Package Organization to Preserve Dependency Boundaries

For small applications, interfaces can live in the same package. As the system grows, packages can help express dependency direction:

```text
drawing/
  contract/
    DrawingBackend.java
    RenderResult.java
  abstraction/
    Shape.java
    Circle.java
    Rectangle.java
  implementation/
    SvgBackend.java
    RasterBackend.java
  application/
    DrawingClient.java
  bootstrap/
    DrawingConfiguration.java
```

In this organization:

- `abstraction` depends on `contract`.
- `implementation` depends on `contract` and the technical libraries it uses.
- `application` depends on the abstraction API.
- `bootstrap` may depend on concrete classes to wire objects together.
- `implementation` does not import `application` or `abstraction`.

You do not need to create many modules just to apply Bridge. What matters is keeping the dependency direction in code correct. Separate packages or modules are helpful when they prevent an accidental reverse dependency from creeping in.

## When Can Depending on Refined Abstraction Be a Design Smell?

Some common indicators:

- A concrete implementor accepts `Shape`, `Circle`, or `UrgentNotification` as a parameter and checks its type.
- The backend calls methods specific to a refined abstraction to retrieve data instead of receiving needed data through the contract.
- The concrete implementor keeps a list of clients or refined abstractions to call back upon completion.
- The backend has a `switch` on abstraction class names to select how to handle them.
- When adding a refined abstraction, every existing backend must be edited even though primitive operations have not changed.

If you encounter these signs, identify the information actually required for the primitive operation. Convert that information into parameters or neutral value objects; let the abstraction decide how to turn business state into data; let the implementor process only the data according to the contract.

## Refactoring Reverse Dependencies

You can resolve them in this sequence:

1. **Locate concrete dependencies.** Search for imports, parameters, return types, callbacks, and branching checks related to clients or refined abstractions inside the implementation package.
2. **Identify the data actually needed.** Note which attributes the backend needs to carry out the operation. Do not pass the entire abstraction object if only a few values are needed.
3. **Move the data into the neutral contract.** Use explicit parameters or value objects in the contract package. Lock down units, value domains, and error semantics.
4. **Move orchestration back to the abstraction.** Refined abstractions translate business state into appropriate implementor calls. Concrete implementors do not guess the abstraction type.
5. **Keep callbacks at the contract level if genuinely needed.** Use return values or neutral listeners for technical events; avoid callbacks tied to concrete clients.
6. **Test adding one class on each side.** Add a new refined abstraction and a new concrete implementor. If classes on the opposite side must be modified merely because of a new class name, the boundary is still leaking.

## Testing Dependency Direction

Behavioral testing remains necessary, yet structural dependencies can also be verified:

- **Contract tests:** run the same test suite across all concrete implementors to verify operations share the same semantics.
- **Abstraction tests:** use a fake implementor to verify refined abstractions send the right data through the contract without needing a real backend.
- **Composition tests:** verify bootstrap selects and wires appropriate classes.
- **Package checks:** audit imports or use an architecture analysis tool to prevent the implementation package from depending on application/abstraction packages. If automated architecture rules are used, scope them accurately to the relevant packages.

A helpful test is adding `RecordingBackend implements DrawingBackend` to record called operations and arguments. If you can pass this backend into `Circle` without editing `Circle`, the abstraction is working through the contract. Similarly, you can add `Triangle` without editing `SvgBackend` or `RasterBackend` if the existing primitive operations are sufficient to express the requirement.

## Distinguishing from Adapter and Strategy

An Adapter can wrap a legacy library and make it implement `DrawingBackend`. The concrete adapter will depend on the legacy library API and the implementor contract, yet it still does not need to know about the client or `Circle`. Adapter resolves interface incompatibility on the implementation side.

Strategy also uses an interface to swap algorithms. If a backend needs to choose a rasterization algorithm between two strategies, Strategy can live inside `RasterBackend`. Bridge still keeps refined abstractions independent of the backend and the backend's internal algorithms.

When designing the implementation side, keep concrete classes focused on primitive operations, receive data through a neutral contract, and depend only on components they genuinely need. When the implementor knows neither the client nor refined abstractions, the two sides of Bridge can be developed, tested, and substituted independently.
