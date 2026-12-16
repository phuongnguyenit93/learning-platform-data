# Using composition and delegation in Java method bodies

## Bridge implementation goals in Java

In the **Bridge** pattern, the abstraction holds a reference to an `Implementor` interface. When a client invokes a behavior on the abstraction, the method of the abstraction or refined abstraction forwards the underlying work to the implementor via a method call. That organization combines two familiar Java mechanisms:

- **Composition:** an object holds a reference to another object as part of its structure.
- **Delegation:** a method forwards part or all of its work to the referenced object.

Java has no `composition` or `delegation` keywords. We implement composition using fields and constructors; we implement delegation using method calls on that field. In Bridge, these two mechanisms connect two dimensions of variation without creating a class for each combination.

The running example in this lesson is a shape-drawing application. The Abstraction is `Shape` with variants `Circle` and `Rectangle`. The Implementation is `Renderer` with output formats such as SVG and plain text. `Circle` does not generate SVG or text formatting itself; it delegates representing the circle to the connected renderer.

After this lesson, you will be able to:

- Recognize composition and delegation in Bridge Java code.
- Initialize the bridge reference via constructor injection and protect it with `private final`.
- Write abstraction method bodies to validate data, prepare parameters, and delegate work at the right layer.
- Combine multiple abstractions with multiple concrete implementors without creating wrapper classes per pair.
- Test delegation and error handling without depending on concrete implementation classes.

## Composition builds the bridge between two dimensions

An inheritance relationship expresses an "is-a-kind-of" relationship. Composition expresses that an object has or uses another object. In Bridge, `Circle` is a `Shape`, while `Shape` has a `Renderer` to represent the shape.

```text
              Abstraction                      Implementor
                 Shape ------------------------ Renderer
                   ^                                ^
                   |                                |
           +-------+--------+               +-------+--------+
           |                |               |                |
         Circle         Rectangle        SvgRenderer    TextRenderer
```

In Java, composition is typically expressed as a field typed as an interface:

```java
abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }
}
```

The field is typed as `Renderer`, not `SvgRenderer` or `TextRenderer`. Therefore, `Shape` depends only on the contract. The constructor receives the implementation from outside, allowing the client or composition root to select the concrete implementor.

`private` keeps the wiring detail inside the abstraction. `final` guarantees the reference cannot be reassigned to another renderer object after the constructor completes. `final` does not make the renderer object immutable; it only fixes the reference held by `Shape`.

Holding a reference also does not automatically mean `Shape` owns the renderer's resource lifecycle. If the renderer is shared or managed by a dependency injection container, the creator is typically responsible for closing resources. Only have `Shape` close the renderer when the design explicitly designates `Shape` as the owner of that object.

## Delegation lives in the method body

Once composition is in place, the abstraction uses the field to forward work to the implementor. That is delegation. For example:

```java
@Override
public String draw() {
    return renderer.renderCircle(radius);
}
```

The `draw()` method remains the API that the client calls. `Circle` knows the circle's radius and knows it must ask the renderer to render a circle. `Renderer` decides whether to render it as SVG, text, or another format.

A delegating method can consist of several steps:

1. Validate the abstraction's invariants.
2. Transform domain data into parameters required by the implementor.
3. Invoke one or more operations through the interface.
4. Return the result to the client or translate it into the abstraction's semantics.

Crucially, the abstraction must not reach into backend details. If a method body contains `if (renderer instanceof SvgRenderer)`, calls a specific SDK API, or builds SVG formatting strings, the Bridge boundary has leaked.

## Complete Java example

The following code uses a `Renderer` interface, two concrete implementors, and two refined abstractions. The classes are nested inside one public class so the example can be saved as a single file `BridgeCompositionExample.java`.

```java
import java.util.Objects;

public class BridgeCompositionExample {
    interface Renderer {
        // Input dimensions must be positive integers.
        String renderCircle(int radius);
        String renderRectangle(int width, int height);
    }

    static final class SvgRenderer implements Renderer {
        @Override
        public String renderCircle(int radius) {
            long size = 2L * radius + 2;
            long center = (long) radius + 1;
            return "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 "
                    + size + " " + size + "\">"
                    + "<circle cx=\"" + center + "\" cy=\"" + center
                    + "\" r=\"" + radius + "\" fill=\"black\"/>"
                    + "</svg>";
        }

        @Override
        public String renderRectangle(int width, int height) {
            return "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 "
                    + width + " " + height + "\">"
                    + "<rect width=\"" + width + "\" height=\"" + height
                    + "\" fill=\"black\"/>"
                    + "</svg>";
        }
    }

    static final class TextRenderer implements Renderer {
        @Override
        public String renderCircle(int radius) {
            return "Circle(radius=" + radius + ")";
        }

        @Override
        public String renderRectangle(int width, int height) {
            return "Rectangle(width=" + width + ", height=" + height + ")";
        }
    }

    static abstract class Shape {
        private final Renderer renderer;

        protected Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected final Renderer renderer() {
            return renderer;
        }

        public abstract String draw();
    }

    static final class Circle extends Shape {
        private final int radius;

        Circle(Renderer renderer, int radius) {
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

    static final class Rectangle extends Shape {
        private final int width;
        private final int height;

        Rectangle(Renderer renderer, int width, int height) {
            super(renderer);
            if (width <= 0 || height <= 0) {
                throw new IllegalArgumentException("dimensions must be positive");
            }
            this.width = width;
            this.height = height;
        }

        @Override
        public String draw() {
            return renderer().renderRectangle(width, height);
        }
    }

    public static void main(String[] args) {
        Renderer svg = new SvgRenderer();
        Renderer text = new TextRenderer();

        Shape svgCircle = new Circle(svg, 5);
        Shape textCircle = new Circle(text, 5);
        Shape svgRectangle = new Rectangle(svg, 8, 4);
        Shape textRectangle = new Rectangle(text, 8, 4);

        System.out.println(svgCircle.draw());
        System.out.println(textCircle.draw());
        System.out.println(svgRectangle.draw());
        System.out.println(textRectangle.draw());
    }
}
```

### Reading the structure in code

| Component | Bridge role | What to notice |
| --- | --- | --- |
| `Renderer` | `Implementor` | Contract describing shape rendering operations. |
| `SvgRenderer`, `TextRenderer` | `ConcreteImplementor` | Implements the same contract in two formats. |
| `Shape` | `Abstraction` | Holds the bridge reference and exposes `draw()`. |
| `Circle`, `Rectangle` | `RefinedAbstraction` | Holds shape-specific data and delegates the corresponding operation. |

`Shape` does not instantiate the renderer inside its constructor. It receives an already-created object from outside. This approach is called **constructor injection**. The client can pass the same renderer to multiple shapes, or create a different renderer for each shape as needed.

In `Circle.draw()`, the method retrieves the renderer via `renderer()` and calls `renderCircle(radius)`. This is direct delegation. `Circle` does not need to know whether the result is XML tags, plain text, or binary graphics data.

Similarly, `Rectangle.draw()` delegates to `renderRectangle(width, height)`. Both refined abstractions can share the same concrete implementor, and each abstraction can work with multiple concrete implementors. The four combinations in `main` are created by pairing the two dimensions via constructors.

## Why not create a class per combination?

If variants are combined through inheritance, we easily end up creating classes like:

```java
class SvgCircle { /* draws Circle as SVG */ }
class TextCircle { /* draws Circle as text */ }
class SvgRectangle { /* draws Rectangle as SVG */ }
class TextRectangle { /* draws Rectangle as text */ }
```

With (n) shape types and (m) formats, this approach can require (n \times m) classes. Adding `Triangle` or `PdfRenderer` continues to grow the number of combined classes.

With Bridge, each dimension has its own class hierarchy. If there are (n) refined abstractions and (m) concrete implementors, we typically need about (n + m) variant classes, plus the base interfaces and classes. The matrix still has (n \times m) combinations to test, but you do not have to write a separate class for every cell.

Inheritance still has a place inside the abstraction dimension: `Circle` and `Rectangle` can extend `Shape`. What makes it Bridge is the composition between `Shape` and `Renderer`, not the elimination of all inheritance relationships.

## What should method bodies do?

Delegation does not mean a method body must always be a single line. The abstraction can perform logic within its own responsibility before and after calling the implementor.

For instance, a method might check permissions or shape data before delegating. However, business rules belong in the abstraction or business layer; formatting algorithms belong in the renderer.

| Task | Appropriate place | Example |
| --- | --- | --- |
| Validate positive radius | `Circle` | Reject invalid shapes in the constructor. |
| Store shape dimensions | `Circle` or `Rectangle` | Fields `radius`, `width`, `height`. |
| Choose SVG tags or text formatting | `ConcreteImplementor` | `SvgRenderer` or `TextRenderer`. |
| Return render result to client | `draw()` | `return renderer().renderCircle(radius);` |
| Decide whether user is allowed to draw | Business layer or appropriate abstraction | Check permissions before calling `draw()`. |
| Translate SDK exceptions into common errors | `ConcreteImplementor` | Map library errors to contract exceptions or results. |

If the abstraction invokes multiple implementor operations to complete one behavior, ensure the ordering and semantics are clearly documented. Do not let a concrete implementor call back up into a concrete abstraction; the primary dependency direction remains abstraction calling implementor.

## Propagating results and errors through delegation

In the example, renderer methods return `String`. `draw()` returns that result directly to the client. If the renderer throws an exception, the exception propagates through `draw()` unless the abstraction has a clear reason to translate it.

Practical guidelines:

- Use neutral return types that every concrete implementor can provide.
- Never require the client to cast the result to `SvgRenderer` or `TextRenderer`.
- Never catch all exceptions in `draw()` and return an empty string; that hides failures and produces false success results.
- If a technical error must be translated into a domain error, map it at a layer that understands both semantics and preserve the cause when diagnostics are needed.
- Clearly define whether the result means "representation generated", "written to file", or "sent to destination". Do not use the same status for different completion levels.

## Selecting and replacing implementations

Constructor injection is the simple choice when the implementation is selected when creating the abstraction. To change backends, you can create a new abstraction with a different renderer:

```java
Shape svgCircle = new Circle(new SvgRenderer(), 5);
Shape textCircle = new Circle(new TextRenderer(), 5);
```

Two instances of the same abstraction type using two different implementations. This is usually sufficient for application configuration, dependency injection, or startup backend selection.

If a requirement mandates replacing the implementation of the same instance at runtime, you can design a setter or replacement method. When doing so, consider:

- Is replacement allowed while an operation is in progress?
- Does the old renderer have resources to close, and who owns them?
- Does the new renderer support all operations the abstraction needs?
- Is synchronization needed when multiple threads read and swap the bridge reference?

Do not add a setter just because it is possible. A `final` field and constructor injection yield simpler invariants when runtime replacement is not a real requirement.

## Testing composition and delegation

You can test delegation without generating real SVG or calling graphics libraries. A fake or spy implementor helps verify that the abstraction invokes the right method with the right arguments.

Conceptual JUnit test example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CircleDelegationTest {
    static final class RecordingRenderer
            implements BridgeCompositionExample.Renderer {
        private int receivedRadius;

        @Override
        public String renderCircle(int radius) {
            receivedRadius = radius;
            return "circle-result";
        }

        @Override
        public String renderRectangle(int width, int height) {
            return "rectangle-result";
        }
    }

    @Test
    void drawDelegatesRadiusAndReturnsRendererResult() {
        RecordingRenderer renderer = new RecordingRenderer();
        BridgeCompositionExample.Circle circle =
                new BridgeCompositionExample.Circle(renderer, 7);

        String result = circle.draw();

        assertEquals(7, renderer.receivedRadius);
        assertEquals("circle-result", result);
    }
}
```

This test assumes the nested classes in the example are placed in the same package or adjusted to appropriate visibility for the project structure. The goal is to verify two things: `Circle` passes the exact radius to the renderer and returns the result produced by the renderer.

Test cases to include:

1. Constructor rejects `null` for the implementor.
2. Constructor rejects invalid dimensions.
3. `Circle.draw()` invokes `renderCircle` once with the shape's radius.
4. `Rectangle.draw()` invokes `renderRectangle` once with width and height.
5. The same abstraction works with each concrete implementor.
6. Errors from the implementor are propagated or mapped according to the defined contract.
7. The client operates via the `Shape` type without needing to cast to a concrete abstraction or concrete implementor.

## Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Field declared with type `SvgRenderer` | Abstraction is locked to a single backend | Declare the field with the `Renderer` interface. |
| Creating a concrete implementor with `new` inside `Shape` | Abstraction chooses the backend itself and is hard to replace when configuration changes | Pass the implementor via constructor or dependency injection. |
| Using `instanceof` to choose rendering logic | Abstraction knows concrete implementor details | Delegate directly through the contract. |
| Copying SVG or text algorithms into `Circle` | Mixes abstraction behavior with implementation details | Move representation algorithms into the renderer. |
| Using inheritance to create `SvgCircle`, `TextCircle` | Couples both dimensions and grows class count combinatorially | Use `Circle` with an injected `Renderer`. |
| Catching and ignoring all exceptions | Client cannot tell an operation failed | Propagate errors or map them according to the contract. |
| Adding an arbitrary setter to swap implementor | Can swap backends mid-operation or complicate resource lifecycles | Only allow swapping when required and with clear synchronization and ownership rules. |

## Checklist before finalizing Java code

- [ ] The Abstraction holds the implementor via an interface-typed field.
- [ ] The bridge reference is passed from outside via the constructor.
- [ ] The field has appropriate visibility and is immutable if runtime replacement is unnecessary.
- [ ] Method bodies delegate underlying work through the interface without checking concrete classes.
- [ ] The Abstraction holds only data and policies belonging to its own dimension.
- [ ] Concrete implementors hold formatting, protocol, or library details.
- [ ] Results and errors flow through delegation under a clear contract.
- [ ] Tests use fakes/spies to verify calls and implementor substitutability.

Composition creates the connection between two dimensions of variation; delegation turns that connection into behavior inside each Java method. When the abstraction depends on an interface and delegates the right work to the implementor, the codebase can add new shapes or new renderers without creating classes for every combination, while preserving clear responsibilities on each side of the Bridge.
