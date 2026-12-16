# ConcreteImplementor: Implementing Operations for Each Implementation Variant

## Role of ConcreteImplementor in Bridge

In the **Bridge** design pattern, `Implementor` is the contract describing the primitive operations that the abstraction needs to use. `ConcreteImplementor` is the concrete class that implements that contract for a specific execution mechanism. Each concrete implementor is responsible for translating general operations into actions suited to the technology, platform, or resources it manages.

For example, a drawing application can provide the same `Shape` abstraction, while exporting shapes in two ways: SVG vector graphics or a character grid. `Renderer` is the `Implementor`; `SvgRenderer` and `AsciiRenderer` are the `ConcreteImplementor`s. `Circle` is an abstraction that uses `Renderer` through composition.

```text
       Abstraction                         Implementor
          Shape -------------------------- Renderer
            |                                  ^
            |                                  |
          Circle                    +----------+----------+
                                    |                     |
                              SvgRenderer           AsciiRenderer
                            ConcreteImplementor   ConcreteImplementor
```

ConcreteImplementor must fulfill the contract properly, keep implementation-specific details inside the class, and avoid depending on concrete abstraction classes. As a result, a new renderer can be added without modifying `Circle`, or a new shape type can be added without creating a separate renderer for each shape.

After this lesson, you can:

- Explain the responsibility of `ConcreteImplementor` compared to `Implementor` and `Abstraction`.
- Implement the same contract in multiple ways while preserving shared semantics.
- Use composition to connect an abstraction with a concrete implementor.
- Add or swap implementations without creating classes for every pair of variants.
- Verify contract consistency and recognize common mistakes when implementing Bridge.

## From Contract to Execution Mechanisms

Let us start with a requirement: an application needs to draw a circle and export the result in multiple formats. The caller cares about the "draw a circle" behavior, while the details of producing SVG or a character grid belong to the implementation.

We have two dimensions of variation:

- **Abstraction:** the shape types the application provides, such as `Circle`, `Rectangle`, or `Triangle`.
- **Implementation:** how the shape is represented or exported, such as SVG, a character grid, or a graphics library.

An initial requirements matrix might look like this:

| Shape / Implementation | SVG | ASCII |
| --- | --- | --- |
| Circle | `<circle>` element in SVG | Characters forming a solid circle |
| Rectangle | `<rect>` element in SVG | Characters forming a solid rectangle |

Each cell is a combination to support, but there is no need for classes like `SvgCircle`, `AsciiCircle`, `SvgRectangle`, or `AsciiRectangle`. We define an abstraction for shapes and a renderer contract for output formats. Concrete implementors implement the contract's operations in their own formats.

`Implementor` must describe the right shared stable level. In this example, the operation is `renderCircle(radius)`. The contract specifies that the radius must be positive and the result represents a solid circle. The output format is a detail of each concrete implementor.

## Implementing Two ConcreteImplementors in Java

The following snippet uses SVG and ASCII to demonstrate two ways of performing the same operation. Both produce a solid circle with a positive integer radius; the difference lies in how the result is represented.

```java
import java.util.Objects;

interface Renderer {
    // Returns the representation of a solid circle with a positive integer radius.
    String renderCircle(int radius);
}

final class SvgRenderer implements Renderer {
    @Override
    public String renderCircle(int radius) {
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }

        int size = 2 * radius + 2;
        int center = radius + 1;
        return "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 "
                + size + " " + size + "\">"
                + "<circle cx=\"" + center + "\" cy=\"" + center
                + "\" r=\"" + radius + "\" fill=\"black\"/>"
                + "</svg>";
    }
}

final class AsciiRenderer implements Renderer {
    @Override
    public String renderCircle(int radius) {
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }

        StringBuilder output = new StringBuilder();
        int radiusSquared = radius * radius;

        for (int y = -radius; y <= radius; y++) {
            for (int x = -radius; x <= radius; x++) {
                boolean inside = x * x + y * y <= radiusSquared;
                output.append(inside ? '#' : ' ');
            }
            if (y < radius) {
                output.append(System.lineSeparator());
            }
        }
        return output.toString();
    }
}

abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract String draw();
}

final class Circle extends Shape {
    private final int radius;

    Circle(int radius, Renderer renderer) {
        super(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        this.radius = radius;
    }

    @Override
    public String draw() {
        return renderer().renderCircle(radius);
    }
}

public class BridgeConcreteImplementorExample {
    public static void main(String[] args) {
        Shape vectorCircle = new Circle(4, new SvgRenderer());
        Shape textCircle = new Circle(4, new AsciiRenderer());

        System.out.println("SVG output:");
        System.out.println(vectorCircle.draw());

        System.out.println("ASCII output:");
        System.out.println(textCircle.draw());
    }
}
```

In this example:

1. `Renderer` only publishes the operation the abstraction needs. It does not mention `Circle`, `Shape`, or any concrete output class.
2. `SvgRenderer` converts the radius into an SVG structure. `AsciiRenderer` computes the points inside the circle and builds a character grid.
3. Both concrete implementors enforce the same input constraint and the same "solid circle" semantics. The caller does not need to know which format is being used.
4. `Shape` holds a `Renderer` reference, while `Circle` translates `draw()` into a call to the renderer. This is Bridge's connection via composition.
5. The client decides the combination when creating `Circle`. The same `Circle` can be used with any implementation that satisfies the contract.

Checking the radius in both the abstraction and the concrete implementor is intentional: `Circle` protects the shape object's invariant, while the renderer protects the contract even if called directly from another client. In a larger system, validation rules can be consolidated into a shared component to avoid duplication, as long as all call paths remain protected.

## Responsibilities and Boundaries of ConcreteImplementor

A concrete implementor is typically responsible for:

- **Implementing every operation in the contract.** Each method must have concrete behavior matching the agreed semantics.
- **Hiding technical details.** SVG structure, rasterization algorithms, graphics libraries, device connections, or network protocols stay inside the corresponding implementation.
- **Managing its own resources.** If an implementation opens files, holds sockets, creates buffers, or owns graphics objects, it must clearly define initialization, release, and error handling.
- **Maintaining implementation invariants.** For instance, a raster renderer may bound image dimensions; a device-connection implementation may verify connection state before sending commands.
- **Reporting errors according to the contract.** When an operation cannot be executed, the implementation must return an error result or throw a specified exception; never silently pretend to succeed.

ConcreteImplementor should not decide abstraction-level policies. For example, whether a user is permitted to draw a shape belongs to an appropriate service or abstraction, not `SvgRenderer`. The renderer is only responsible for representing the requested shape.

ConcreteImplementor should also not check concrete abstraction types using `instanceof` to select behavior. If `SvgRenderer` has to know whether it is serving `Circle` or `Rectangle` via concrete classes, the two dimensions have been tightly coupled back together. Let the `Renderer` contract define the necessary operations, or redesign the contract if the shapes have genuinely different requirements.

## Adding and Swapping Implementations

Suppose the application needs to add `PdfRenderer`. If PDF can fulfill the `Renderer` contract, we only need to add a new implementation class:

```java
final class PdfRenderer implements Renderer {
    @Override
    public String renderCircle(int radius) {
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
        // In a real application, this part calls a PDF generation library.
        return "PDF circle: radius=" + radius;
    }
}
```

Then instantiate `Circle` with `PdfRenderer`. `Shape` and `Circle` do not need to change. Similarly, when adding `Rectangle`, the new abstraction class can use the renderer if the contract provides a rectangle-drawing operation. When a contract has multiple operations, every concrete implementor must fully implement all of them.

An abstraction's implementation can be swapped at runtime if the design allows replacing the reference. The following snippet illustrates this idea; a setter should be added to `Shape` only if the application genuinely needs to change renderers after object creation:

```java
// In Shape, if swapping implementations is allowed:
private Renderer renderer;

public final void setRenderer(Renderer renderer) {
    this.renderer = Objects.requireNonNull(renderer, "renderer");
}
```

Swapping implementations is only safe when the new implementation satisfies the same contract and can handle the current state. If the renderer holds resources or session state, you must define who owns the resources, when the old implementation is closed, and whether swapping is permitted mid-draw. For the simple example that only produces output strings, there are no external resources to release.

In many applications, choosing the implementation at initialization time is sufficient. A composition root, configuration, or dependency injection can decide whether to use `SvgRenderer`, `AsciiRenderer`, or `PdfRenderer`, then pass that object into the abstraction. Not every domain class needs permission to swap backends on its own.

## Testing a ConcreteImplementor

Testing a concrete implementor should verify both the shared contract and its specific characteristics.

| Test aspect | Question to answer | Example with `SvgRenderer` |
| --- | --- | --- |
| Valid input | Are valid values processed properly? | Positive radius produces a `<circle>` element. |
| Invalid input | Are contract violations handled consistently? | Zero or negative radius is rejected. |
| Semantics | Does the output represent the promised behavior? | Shape is filled solid; center and radius match. |
| Independence | Does the implementation avoid depending on concrete abstractions? | `SvgRenderer` only takes radius, not `Circle`. |
| Technical errors | Are library or resource errors translated into proper error results? | Errors when writing an SVG file are reported to the caller. |

A contract test suite can be run against every implementation. For instance, every `Renderer` must reject non-positive radii and produce a non-empty representation for valid radii. Afterward, format-specific tests verify details: SVG contains a `circle` element, while ASCII contains characters filling the circle.

When there are multiple concrete implementors, use the same contract test suite to catch any implementation that deviates from the convention. If an implementation cannot support an operation in the interface, reconsider interface boundaries or split the contract by capability rather than writing empty methods or returning dummy results.

## Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| ConcreteImplementor knows concrete abstraction classes | Both dimensions depend on each other; adding a new shape may force renderer changes. | Depend only on the `Implementor` contract. |
| Implementations interpret the same operation with different semantics | Clients get inconsistent behavior when swapping implementations. | Document preconditions, postconditions, units, and semantics in the contract. |
| Interface contains operations that some implementations cannot support | Empty methods or "unsupported" exceptions appear across many classes. | Split interfaces by capability or adjust the Bridge scope. |
| Putting business policy into concrete implementor | Formatting details get mixed with permissions, workflows, or application rules. | Place policy in the abstraction or an appropriate service layer. |
| Creating one concrete implementor per abstraction–implementation pair | Class count grows with combinations again; Bridge benefits are lost. | One concrete implementor serves all abstractions compatible with the contract. |
| Ignoring resource lifecycles | Leaks of files, sockets, buffers, or graphics objects. | Define clear ownership, closing times, and error behavior. |

## Distinguishing from Strategy and Adapter

`ConcreteImplementor` can look like a strategy because both are objects called through an interface. Look at the structure and intent of the overall design:

- In **Bridge**, implementation is an independent dimension of variation connected to abstraction. There can be multiple abstraction types and multiple concrete implementors; the two hierarchies evolve separately.
- In **Strategy**, objects encapsulate interchangeable algorithms within a single context. Strategy does not require a second independent abstraction hierarchy.
- In **Adapter**, a class converts an existing interface into an interface the client expects. Adapter resolves incompatibility between interfaces, whereas ConcreteImplementor is one way of fulfilling a contract already defined by Bridge.

An Adapter can still be used as a concrete implementor if it implements the `Implementor` interface and wraps a legacy library. In that case, Adapter handles interface conversion internally, while Bridge continues to manage independence between abstraction and implementation.

## Checklist When Writing a ConcreteImplementor

Before finalizing an implementation, confirm:

1. The class implements the `Implementor` interface properly and adds no reverse dependency on concrete abstractions.
2. The semantics of each operation, units of measurement, preconditions, and postconditions are clear.
3. Handling of invalid inputs, technical errors, and invalid state is consistent with the contract.
4. Technology details and resources are encapsulated inside the implementation.
5. The new implementation can combine with compatible abstractions without needing a dedicated pairing class.
6. The contract test suite passes for the new implementation, along with tests specific to that format or platform.

ConcreteImplementor is where an abstract contract becomes concrete action. When each class fulfills the contract accurately and keeps technical details private, Bridge enables changing how things are implemented without propagating changes to the abstractions that use it.
