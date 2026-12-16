# Using Generics When Type Constraints Express Compatibility More Clearly

In Bridge, the abstraction holds a reference to an implementor and delegates work through an interface. If every implementor processes the exact same general data type, a plain interface may suffice. However, when each implementor supports only a specific group of data, generics express compatibility directly in type signatures. The compiler can catch mismatches between abstraction and backend before the program runs.

In **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE**, generics are useful when type constraints are a genuine part of the contract. For example, a renderer that only understands circle data should not be passed into a rectangle. We will use **Renderer<T>** and **Shape<T>** to express this, along with lower-bounded wildcards to let a more general renderer handle multiple data types.

## The problem when an interface cannot express data types

Suppose a drawing application has two abstractions: circle and rectangle. One backend knows only how to convert circle data to JSON; another knows only how to convert rectangle data to text.

If the interface has no generics:

~~~java
interface Renderer {
    String render(Object data);
}
~~~

any class can pass any object into **render**. A circle renderer could receive rectangle data; the error is detected only during casting or data processing at runtime. Client code also cannot tell from the signature which data type the backend supports.

You could create a separate interface for each type, but as the number of data types grows, duplicated interfaces and classes multiply as well. Generics keep a single contract while attaching supported data types to type parameters.

## Defining data models and the generic contract

First, define a root marker type for valid geometry models:

~~~java
interface ShapeData {
}

record CircleData(double radius) implements ShapeData {
    CircleData {
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException(
                    "Radius must be finite and greater than 0.");
        }
    }
}

record RectangleData(double width, double height) implements ShapeData {
    RectangleData {
        if (!Double.isFinite(width) || width <= 0
                || !Double.isFinite(height) || height <= 0) {
            throw new IllegalArgumentException(
                    "Width and height must be finite and greater than 0.");
        }
    }
}
~~~

The generic interface sets the bound **T extends ShapeData**:

~~~java
interface Renderer<T extends ShapeData> {
    String render(T data);
}
~~~

**T** is the data type the renderer can accept. The bound **extends ShapeData** ensures substituted types belong to the geometry model family defined by the system. For example, **Renderer<CircleData>** accepts circle data; **Renderer<RectangleData>** accepts rectangle data.

## Using a lower-bounded wildcard in the abstraction

The abstraction is also parameterized by the data type it represents:

~~~java
import java.util.Objects;

abstract class Shape<T extends ShapeData> {
    private final Renderer<? super T> renderer;
    private final T data;

    protected Shape(Renderer<? super T> renderer, T data) {
        this.renderer = Objects.requireNonNull(renderer);
        this.data = Objects.requireNonNull(data);
    }

    public final String draw() {
        return renderer.render(data);
    }
}
~~~

Notice **Renderer<? super T>**. The renderer receives data of type **T**, so it acts as a **consumer** of T. The lower bound **? super T** allows the abstraction to accept:

- A renderer accepting the exact type T, such as **Renderer<CircleData>** for **Shape<CircleData>**.
- A renderer accepting a supertype of T, such as **Renderer<ShapeData>**, which can also handle **CircleData**.

This wildcard disallows passing a renderer that only accepts an incompatible subtype. For instance, **Renderer<RectangleData>** cannot be used for **Shape<CircleData>**.

Two refined abstractions preserve properly typed data models:

~~~java
final class Circle extends Shape<CircleData> {
    Circle(Renderer<? super CircleData> renderer, double radius) {
        super(renderer, new CircleData(radius));
    }
}

final class Rectangle extends Shape<RectangleData> {
    Rectangle(
            Renderer<? super RectangleData> renderer,
            double width,
            double height) {
        super(renderer, new RectangleData(width, height));
    }
}
~~~

**Circle** accepts only a renderer capable of handling **CircleData**; **Rectangle** accepts only a renderer capable of handling **RectangleData**. This relationship is checked at compile time. Shape classes do not need to know whether the concrete renderer outputs text, JSON, or another backend format.

## Writing concrete implementors per type

A renderer handling only circles can implement **Renderer<CircleData>**:

~~~java
final class CircleTextRenderer implements Renderer<CircleData> {
    @Override
    public String render(CircleData data) {
        return "Circle(radius=" + data.radius() + ")";
    }
}
~~~

A renderer handling only rectangles implements **Renderer<RectangleData>**:

~~~java
final class RectangleTextRenderer implements Renderer<RectangleData> {
    @Override
    public String render(RectangleData data) {
        return "Rectangle(width=" + data.width()
                + ", height=" + data.height() + ")";
    }
}
~~~

Both classes fulfill the same **Renderer<T>** contract, yet each declares the exact data type it supports. The abstraction calls **render(data)** through the interface; no casting or **instanceof** checks are needed.

## Using a generic implementor to reuse formatting logic

When execution can be supplied as a formatting function, you can write one generic concrete implementor reused across multiple data types:

~~~java
import java.util.Objects;
import java.util.function.Function;

final class FunctionRenderer<T extends ShapeData> implements Renderer<T> {
    private final Function<? super T, String> formatter;

    FunctionRenderer(Function<? super T, String> formatter) {
        this.formatter = Objects.requireNonNull(formatter);
    }

    @Override
    public String render(T data) {
        return formatter.apply(data);
    }
}
~~~

**FunctionRenderer<T>** implements the **Renderer<T>** interface. **Function<? super T, String>** also receives data of type T, so the lower bound allows passing a function accepting T or a supertype of T.

Create renderers for text and JSON:

~~~java
Renderer<CircleData> circleText = new FunctionRenderer<>(
        data -> "Circle(radius=" + data.radius() + ")");

Renderer<RectangleData> rectangleText = new FunctionRenderer<>(
        data -> "Rectangle(" + data.width() + " x "
                + data.height() + ")");

Renderer<CircleData> circleJson = new FunctionRenderer<>(
        data -> "{\"shape\":\"circle\",\"radius\":"
                + data.radius() + "}");

Renderer<RectangleData> rectangleJson = new FunctionRenderer<>(
        data -> "{\"shape\":\"rectangle\",\"width\":"
                + data.width() + ",\"height\":" + data.height() + "}");
~~~

This is the same generic implementor class configured with different functions. Type parameters stay explicit: **circleJson** is **Renderer<CircleData>**, while **rectangleJson** is **Renderer<RectangleData>**.

## Wiring multiple combinations without casting

The composition root builds abstractions with compatible renderers:

~~~java
import java.util.List;

public class GenericBridgeDemo {
    public static void main(String[] args) {
        Renderer<CircleData> circleText = new FunctionRenderer<>(
                data -> "Circle(radius=" + data.radius() + ")");
        Renderer<RectangleData> rectangleText = new FunctionRenderer<>(
                data -> "Rectangle(" + data.width() + " x "
                        + data.height() + ")");
        Renderer<CircleData> circleJson = new FunctionRenderer<>(
                data -> "{\"shape\":\"circle\",\"radius\":"
                        + data.radius() + "}");
        Renderer<RectangleData> rectangleJson = new FunctionRenderer<>(
                data -> "{\"shape\":\"rectangle\",\"width\":"
                        + data.width() + ",\"height\":" + data.height() + "}");

        List<Shape<?>> shapes = List.of(
                new Circle(circleText, 5.0),
                new Circle(circleJson, 3.0),
                new Rectangle(rectangleText, 4.0, 2.0),
                new Rectangle(rectangleJson, 6.0, 3.0));

        for (Shape<?> shape : shapes) {
            System.out.println(shape.draw());
        }
    }
}
~~~

**Shape<?>** allows the list to contain shapes with different type arguments. The client simply calls **draw()**, which does not need to know the concrete data type inside each element. Type safety is preserved at the constructor and inside each shape object.

Expected output:

~~~text
Circle(radius=5.0)
{"shape":"circle","radius":3.0}
Rectangle(4.0 x 2.0)
{"shape":"rectangle","width":6.0,"height":3.0}
~~~

## Sharing a general renderer across multiple data types

Because **CircleData** and **RectangleData** both implement **ShapeData**, a renderer accepting the supertype **ShapeData** can handle both. Thanks to the **? super T** wildcard, each shape type's abstraction can accept this renderer:

~~~java
Renderer<ShapeData> summaryRenderer = new FunctionRenderer<>(
        data -> "Model=" + data.getClass().getSimpleName());

Shape<?> circleSummary = new Circle(summaryRenderer, 5.0);
Shape<?> rectangleSummary = new Rectangle(summaryRenderer, 4.0, 2.0);

System.out.println(circleSummary.draw());
System.out.println(rectangleSummary.draw());
~~~

Output:

~~~text
Model=CircleData
Model=RectangleData
~~~

A general renderer must genuinely be able to process every data type it receives. If a backend supports only circles, declare **Renderer<CircleData>** instead of declaring it broadly as **Renderer<ShapeData>** and throwing errors when given a rectangle. Type signatures should reflect the real contract.

## Understanding generic invariance and mismatch errors

In Java, generics are invariant. Even though **CircleData** is a **ShapeData**, **Renderer<CircleData>** is not a subtype of **Renderer<ShapeData>**. This prevents using a circle-only renderer where it might be asked to accept any kind of shape.

The following code does not compile:

~~~java
Renderer<RectangleData> rectangleOnly = new RectangleTextRenderer();

// Compile error: this renderer cannot accept CircleData.
Circle invalid = new Circle(rectangleOnly, 5.0);
~~~

The compiler rejects the constructor call because **Renderer<RectangleData>** is incompatible with **Renderer<? super CircleData>**. The error is caught before the application runs, without waiting for the renderer to cast data.

If you used **? extends T** for a renderer receiving data, the contract would be unsuitable. A **Renderer<? extends ShapeData>** might be a renderer accepting only **CircleData**; the abstraction could not safely call **render** with a **RectangleData**. For objects receiving data, the lower bound **? super T** accurately expresses compatibility.

## When to use ? extends and ? super?

The PECS rule (Producer Extends, Consumer Super) guides wildcard selection:

| Case | Appropriate type | Reason |
|---|---|---|
| Renderer receives shape data to process | **Renderer<? super CircleData>** | Renderer is a consumer of **CircleData**. |
| Client only reads a list of shapes from a source | **List<? extends Shape<?>>** | The list is a producer of shape objects for the client to read. |
| A function accepts circle data or its supertype | **Function<? super CircleData, String>** | The function consumes **CircleData**. |

Do not add wildcards just to make signatures look flexible. Choose wildcards according to the direction data flows across the boundary. With **Renderer<T>**, the **render(T data)** method accepts data, so **? super T** is the natural choice when an abstraction needs to accept a more general renderer.

## Testing type compatibility and behavior

JUnit can verify valid combinations at runtime:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GenericBridgeTest {
    @Test
    void circleRendererReceivesCircleDataProperly() {
        Renderer<CircleData> renderer = new FunctionRenderer<>(
                data -> "radius=" + data.radius());

        Shape<?> circle = new Circle(renderer, 4.0);

        assertEquals("radius=4.0", circle.draw());
    }

    @Test
    void supertypeRendererWorksAcrossMultipleShapes() {
        Renderer<ShapeData> renderer = new FunctionRenderer<>(
                data -> data.getClass().getSimpleName());

        Shape<?> circle = new Circle(renderer, 4.0);
        Shape<?> rectangle = new Rectangle(renderer, 2.0, 3.0);

        assertEquals("CircleData", circle.draw());
        assertEquals("RectangleData", rectangle.draw());
    }

    @Test
    void jsonRendererPairsWithMatchingShapeType() {
        Renderer<CircleData> circleJson = new FunctionRenderer<>(
                data -> "{\"radius\":" + data.radius() + "}");

        assertEquals(
                "{\"radius\":2.5}",
                new Circle(circleJson, 2.5).draw());
    }
}
~~~

Runtime tests confirm the outputs of valid combinations. Type-mismatch cases are guarded by the compiler and can be illustrated with a non-compiling example; do not put that invalid line into the regular test suite because it would prevent the test source from compiling.

When testing a generic library API, you can add compile-testing or dedicated compilation checks in a separate build. For ordinary applications, keeping type parameters explicit and enabling compiler warnings for raw types/unchecked conversions typically catches most mistakes.

The examples use **record**, so JDK 16 or later is required; JDK 17 or later is a good choice for new projects. You can place the types in the same package across separate files such as **ShapeData.java**, **CircleData.java**, **RectangleData.java**, **Renderer.java**, **Shape.java**, **Circle.java**, **Rectangle.java**, **FunctionRenderer.java**, and **GenericBridgeDemo.java**. Each import belongs in the file containing the corresponding type; if combining examples into one file, group imports at the top and declare them once. Place **GenericBridgeTest** in a separate test source root and add JUnit 5 to the test classpath. The invalid-pairing example above is solely for illustrating a compile error—do not place it in a runnable source set.

## Cases where generics are unnecessary

Generics do not always make Bridge better. If all renderers accept the same general intermediate model and can handle every variant according to the contract, a non-parameterized interface or **Renderer<ShapeData>** may be simpler.

Use generics when:

- Each implementor accepts only a concrete data type or family of types.
- Pairing the wrong abstraction/implementation is a realistic mistake that should be blocked at compile time.
- The API needs to allow a renderer to accept a specific data type or a supertype of that data.
- A generic implementor can be reused without losing type information.

Avoid adding generics when:

- All implementations share the same data contract and have no per-type compatibility constraints.
- Type parameters are not used to control behavior or relationships among objects.
- Overly complex generic signatures make the API harder to understand than the benefit provides.

Generics also do not verify semantics. **Renderer<CircleData>** may compile yet produce malformed JSON, ignore the radius, or format incorrectly. Contract tests are still required to verify behavior, formatting, and error handling of every concrete implementor.

## Common mistakes when designing a generic Bridge

| Mistake | Consequence | Fix |
|---|---|---|
| Using **Object** instead of concrete data types | Loses compile-time compatibility checks. | Use **Renderer<T>** with appropriate type bounds. |
| Using raw types like **Renderer** | Bypasses generic checks and can cause warnings or runtime cast errors. | Keep full type arguments on fields, constructors, and local variables. |
| Using **? extends T** for a renderer accepting T | Cannot safely call the method receiving data. | Use **? super T** for consumers. |
| Declaring a renderer more general than its actual capability | Signature allows data the backend does not support. | Use a supertype only when the implementation truly handles all relevant subtypes. |
| Creating excessive unnecessary type parameters | API becomes hard to read and maintain. | Parameterize only meaningful type relationships. |
| Assuming generics guarantee correct output | Code compiles yet behavior can still be wrong. | Combine type checking with contract tests. |

## Checklist before adding generics to Bridge

Before replacing a plain interface with generics, verify:

1. What data type flows from the abstraction to the implementor?
2. Does each implementor support a concrete type or an entire supertype?
3. Does the **T extends ...** bound restrict substituted types accurately to the data domain?
4. Is the renderer a consumer of data or a producer of results?
5. Does the **? super T** or **? extends T** wildcard reflect the actual data flow direction?
6. Is there a mismatch example that gets rejected by the compiler?
7. Do contract tests verify the semantics of each concrete implementor?
8. Do generics make the API clearer than a simple shared interface?

When type relationships are part of the contract, generics make compatibility between abstraction and implementation explicit. Bridge retains composition and two independent dimensions of variation; generics add a compile-time safeguard to prevent invalid combinations right as code is written.
