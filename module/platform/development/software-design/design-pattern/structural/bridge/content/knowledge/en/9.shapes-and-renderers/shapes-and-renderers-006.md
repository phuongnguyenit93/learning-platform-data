# Adding New Shape Types Without Modifying Capable Renderers

A key benefit of Bridge is the ability to extend the abstraction side without modifying each implementation. With the drawing example, we want to add `Triangle` or `Polygon` while existing vector and raster renderers continue to work. This is achieved only when the `Renderer` contract describes a sufficiently general capability, such as rendering a geometric path (`GeometryPath`) along with stroke and fill style, rather than defining a separate method for every shape type.

The condition "capable renderers" is important: the new shape must be expressible using data and operations that the current contract supports. If the new shape demands a genuinely missing capability, such as 3D surface rendering or special material effects, you cannot simply add an abstraction class and expect the backend to understand it automatically. In that case, you need to design a contract extension or an appropriate compatibility mechanism.

## 1. Seeing the Problem in an Overly Specific Contract

Suppose the system initially only has circles and rectangles. A simple design might declare:

```java
interface Renderer {
    void drawCircle(double radius);
    void drawRectangle(double width, double height);
}
```

When adding `Triangle`, we have to add `drawTriangle(...)` to `Renderer`. All implementing classes such as `VectorRenderer`, `RasterRenderer`, and other renderers must add this method to keep compiling. Every new shape type alters the contract of every backend.

```mermaid
classDiagram
    class Renderer {
        <<Implementor>>
        +drawCircle(radius)
        +drawRectangle(width, height)
        +drawTriangle(a, b, c)
    }
    class VectorRenderer {
        +drawCircle(radius)
        +drawRectangle(width, height)
        +drawTriangle(a, b, c)
    }
    class RasterRenderer {
        +drawCircle(radius)
        +drawRectangle(width, height)
        +drawTriangle(a, b, c)
    }
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

The contract is describing a list of shape types instead of describing general rendering capability. Abstraction and implementation therefore become coupled per shape type. With many renderers, every newly added shape triggers a wave of edits across the implementation side.

An alternative is to have the renderer accept a general geometric representation:

```java
interface Renderer {
    void render(GeometryPath path, PaintStyle style);
}
```

`GeometryPath` describes the outline using points or geometric commands. `PaintStyle` describes fill and stroke styling. The renderer only needs to understand this geometric contract; it does not need to know whether the path was produced by `Circle`, `Rectangle`, or `Triangle`.

## 2. Bridge Structure After Stabilizing the Contract

In this design, the abstraction side contains shape types. Each shape type is responsible for converting its own data into a `GeometryPath`, then delegating to the renderer. The implementation side contains ways to render that path, such as vector or raster.

```mermaid
classDiagram
    class Shape {
        <<Abstraction>>
        -Renderer renderer
        -PaintStyle style
        #createGeometry() GeometryPath
        +draw()
    }
    class Circle {
        <<Refined Abstraction>>
        -double radius
        #createGeometry() GeometryPath
    }
    class Rectangle {
        <<Refined Abstraction>>
        -double width
        -double height
        #createGeometry() GeometryPath
    }
    class Triangle {
        <<Refined Abstraction>>
        -Point a
        -Point b
        -Point c
        #createGeometry() GeometryPath
    }
    class Renderer {
        <<Implementor>>
        +render(path, style)
    }
    class VectorRenderer {
        <<Concrete Implementor>>
    }
    class RasterRenderer {
        <<Concrete Implementor>>
    }
    class GeometryPath {
        <<Value Object>>
        -List~Point~ points
        -boolean closed
    }
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape <|-- Triangle
    Shape --> Renderer : delegates
    Shape ..> GeometryPath : creates
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

Roles are divided as follows:

- `Shape` is the **Abstraction**. It holds a `Renderer` reference, holds the paint style, and coordinates the `draw()` operation.
- `Circle`, `Rectangle`, and `Triangle` are **Refined Abstractions**. Each class knows how to build its own geometric representation.
- `Renderer` is the **Implementor**. This contract describes the stable operation: rendering a path with a style.
- `VectorRenderer` and `RasterRenderer` are **Concrete Implementors**. They convert the path into output in their own ways.
- `GeometryPath` is the intermediate data object. It is neither a renderer nor a shape type; it is the geometric representation that all renderers have agreed to support.

The key lies in dependency direction: shape classes produce paths; renderers consume paths. The renderer does not need to check the shape class's type to decide how to draw.

## 3. Java Example: Adding Triangle Without Modifying Renderers

The following example uses `GeometryPath` consisting of points and a closed-path flag. The vector renderer produces SVG-like path commands; the raster renderer turns points into a `Path2D` and draws onto an image. This simple path model suffices to illustrate polygons and closed outlines. Real graphics systems can extend paths with Bézier curves, transforms, or clipping if those are shared required capabilities.

Save the code to `BridgeShapeDemo.java`. Types are nested inside one class so the example compiles standalone using Java with the standard `java.desktop` graphics library.

```java
import java.awt.BasicStroke;
import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.geom.Path2D;
import java.awt.image.BufferedImage;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BridgeShapeDemo {

    static final class Point {
        final double x;
        final double y;

        Point(double x, double y) {
            this.x = x;
            this.y = y;
        }
    }

    // General geometric representation, independent of concrete Shape types.
    static final class GeometryPath {
        private final List<Point> points;
        private final boolean closed;

        GeometryPath(List<Point> points, boolean closed) {
            if (points == null || points.size() < 2) {
                throw new IllegalArgumentException("A path needs at least two points");
            }
            this.points = Collections.unmodifiableList(new ArrayList<>(points));
            this.closed = closed;
        }

        List<Point> getPoints() {
            return points;
        }

        boolean isClosed() {
            return closed;
        }
    }

    static final class PaintStyle {
        private final Color fill;
        private final Color stroke;
        private final float strokeWidth;

        PaintStyle(Color fill, Color stroke, float strokeWidth) {
            this.fill = Objects.requireNonNull(fill);
            this.stroke = Objects.requireNonNull(stroke);
            if (strokeWidth <= 0) {
                throw new IllegalArgumentException("strokeWidth must be positive");
            }
            this.strokeWidth = strokeWidth;
        }

        Color getFill() {
            return fill;
        }

        Color getStroke() {
            return stroke;
        }

        float getStrokeWidth() {
            return strokeWidth;
        }
    }

    // Implementor: only knows how to render a general path and style.
    interface Renderer {
        void render(GeometryPath path, PaintStyle style);
    }

    // Concrete Implementor: converts path into vector commands.
    static final class VectorRenderer implements Renderer {
        @Override
        public void render(GeometryPath path, PaintStyle style) {
            StringBuilder data = new StringBuilder();
            List<Point> points = path.getPoints();

            for (int i = 0; i < points.size(); i++) {
                Point point = points.get(i);
                data.append(i == 0 ? "M " : " L ")
                    .append(point.x).append(' ').append(point.y);
            }

            if (path.isClosed()) {
                data.append(" Z");
            }

            System.out.println("VECTOR path=" + data
                    + " fill=" + toHex(style.getFill())
                    + " stroke=" + toHex(style.getStroke()));
        }

        private String toHex(Color color) {
            return String.format("#%02x%02x%02x",
                    color.getRed(), color.getGreen(), color.getBlue());
        }
    }

    // Concrete Implementor: rasterizes path using Graphics2D.
    static final class RasterRenderer implements Renderer {
        @Override
        public void render(GeometryPath path, PaintStyle style) {
            BufferedImage image = new BufferedImage(
                    256, 256, BufferedImage.TYPE_INT_ARGB);
            Graphics2D graphics = image.createGraphics();

            try {
                Path2D.Double geometry = new Path2D.Double();
                List<Point> points = path.getPoints();
                Point first = points.get(0);
                geometry.moveTo(first.x, first.y);

                for (int i = 1; i < points.size(); i++) {
                    Point point = points.get(i);
                    geometry.lineTo(point.x, point.y);
                }

                if (path.isClosed()) {
                    geometry.closePath();
                    graphics.setColor(style.getFill());
                    graphics.fill(geometry);
                }

                graphics.setColor(style.getStroke());
                graphics.setStroke(new BasicStroke(style.getStrokeWidth()));
                graphics.draw(geometry);
            } finally {
                graphics.dispose();
            }

            System.out.println("RASTER image=" + image.getWidth()
                    + "x" + image.getHeight());
        }
    }

    // Abstraction: holds renderer and delegates after creating path.
    static abstract class Shape {
        private final Renderer renderer;
        private final PaintStyle style;

        protected Shape(Renderer renderer, PaintStyle style) {
            this.renderer = Objects.requireNonNull(renderer);
            this.style = Objects.requireNonNull(style);
        }

        protected abstract GeometryPath createGeometry();

        public final void draw() {
            renderer.render(createGeometry(), style);
        }
    }

    static final class Circle extends Shape {
        private final double centerX;
        private final double centerY;
        private final double radius;

        Circle(Renderer renderer, PaintStyle style,
               double centerX, double centerY, double radius) {
            super(renderer, style);
            if (radius <= 0) {
                throw new IllegalArgumentException("radius must be positive");
            }
            this.centerX = centerX;
            this.centerY = centerY;
            this.radius = radius;
        }

        @Override
        protected GeometryPath createGeometry() {
            List<Point> points = new ArrayList<>();
            int segments = 48;
            for (int i = 0; i < segments; i++) {
                double angle = 2.0 * Math.PI * i / segments;
                points.add(new Point(
                        centerX + radius * Math.cos(angle),
                        centerY + radius * Math.sin(angle)));
            }
            return new GeometryPath(points, true);
        }
    }

    static final class Rectangle extends Shape {
        private final double x;
        private final double y;
        private final double width;
        private final double height;

        Rectangle(Renderer renderer, PaintStyle style,
                  double x, double y, double width, double height) {
            super(renderer, style);
            this.x = x;
            this.y = y;
            this.width = width;
            this.height = height;
        }

        @Override
        protected GeometryPath createGeometry() {
            return new GeometryPath(Arrays.asList(
                    new Point(x, y),
                    new Point(x + width, y),
                    new Point(x + width, y + height),
                    new Point(x, y + height)), true);
        }
    }

    // New Refined Abstraction: only builds triangle geometry.
    static final class Triangle extends Shape {
        private final Point a;
        private final Point b;
        private final Point c;

        Triangle(Renderer renderer, PaintStyle style,
                 Point a, Point b, Point c) {
            super(renderer, style);
            this.a = Objects.requireNonNull(a);
            this.b = Objects.requireNonNull(b);
            this.c = Objects.requireNonNull(c);
        }

        @Override
        protected GeometryPath createGeometry() {
            return new GeometryPath(Arrays.asList(a, b, c), true);
        }
    }

    public static void main(String[] args) {
        PaintStyle style = new PaintStyle(Color.WHITE, Color.BLACK, 2.0f);
        Renderer vector = new VectorRenderer();
        Renderer raster = new RasterRenderer();

        new Circle(vector, style, 80, 80, 30).draw();
        new Rectangle(raster, style, 20, 20, 100, 60).draw();

        // New shape paired with both existing renderers.
        new Triangle(vector, style,
                new Point(40, 180), new Point(100, 120), new Point(160, 180)).draw();
        new Triangle(raster, style,
                new Point(40, 180), new Point(100, 120), new Point(160, 180)).draw();
    }
}
```

`Triangle` only adds three-vertex data and how to build a `GeometryPath`. This class does not check whether `renderer` is vector or raster. Both renderers also do not check whether the path came from a triangle or a rectangle. They only handle a shared contract, so there is no need to modify `Renderer`, `VectorRenderer`, or `RasterRenderer` when adding triangles.

## 4. Process for Adding a New Shape Type

When needing to add `Triangle`, `Polygon`, or another shape type, follow these steps:

1. Determine whether the new shape can be represented using the current `GeometryPath` and `PaintStyle`.
2. Create a refined abstraction class inheriting from `Shape`, holding data specific to that shape.
3. Implement `createGeometry()` to convert data into a valid path.
4. Use a constructor that passes a `Renderer` into the shape, without instantiating a concrete renderer inside the shape class.
5. Test the new shape with every existing renderer to confirm both fulfill the contract.
6. Re-test old shapes to make sure the addition did not alter prior behavior.

These steps only add a class on the abstraction side. They leave the implementation side intact when the rendering contract already suffices to express the new geometry.

## 5. Conditions for Not Having to Modify Renderers

Not every new shape type is automatically compatible. Situations can be divided into three groups:

| Change Type | Example | Handling Approach |
|---|---|---|
| New shape only uses existing geometric capabilities | Triangle, polygon, rounded rectangle approximated by line segments | Add refined abstraction creating `GeometryPath`; leave renderers unchanged |
| New shape needs richer representation, but the shared data model can be extended | Bézier curves, multiple subpaths, transforms | Extend `GeometryPath` into a path model with stable geometric commands; intentionally update renderers for the new contract |
| New shape requires a completely different backend capability | 3D surfaces, shaders, materials, or text needing a dedicated engine | Design additional capability/interface, adapter, or suitable renderer; do not assume old backends can perform unsupported capabilities |

The premise of the problem is that existing renderers are already capable. If a backend cannot represent paths or styles per the contract, leaving the backend unchanged will lead to wrong results or force special-case branches. In that case, clarify supported capabilities instead of hiding limitations.

If the contract has many optional capabilities, they can be expressed as separate capabilities such as `GradientRenderer` or `TextRenderer`, instead of adding meaningless default methods across every renderer. The object-creation side can check capabilities at configuration or backend-selection time. Do not let each shape class check concrete renderer types itself, because that inverts dependencies and exposes implementation details to shape variants.

## 6. Practices That Defeat Bridge

**Adding per-shape methods to `Renderer`.** This forces every existing renderer to change with each new shape. Keep the contract at the level of general operations that backends genuinely support.

**Letting the renderer accept `Shape` and use `instanceof`.** For example, `if (shape instanceof Triangle) ... else if (shape instanceof Circle) ...` forces the backend to know the entire abstraction tree. Every new shape requires editing every renderer, merely shifting class explosion from inheritance to conditional branches.

**Instantiating renderers inside shape classes.** If `Triangle` calls `new VectorRenderer()`, the new shape is locked to one backend. Accept `Renderer` via constructor so the client or factory selects combinations.

**Putting rendering algorithms into shape classes.** If `Triangle.draw()` directly generates SVG or manipulates `Graphics2D`, the abstraction contains implementation logic. Have the shape produce the geometric model and delegate rendering.

**Making the contract overly generic.** A method taking `Object` or `Map<String, Object>` might avoid editing the interface initially, but forces renderers to cast, look up keys, and perform unsafe data checks. A shared contract must have clear structure and types like `GeometryPath` and `PaintStyle`.

## 7. Reviewing the Design After Extension

After adding a shape type, check the following points:

- The new shape class depends only on the `Renderer` abstraction.
- The new shape class converts its data into shared geometric data types.
- Renderers do not need `instanceof`, casting, or comparing shape class names.
- No method specific to the new shape type was added to the implementor interface if general capability already sufficed.
- The same shape can be used with multiple renderers via its constructor.
- Existing renderers still satisfy the contract for both old and new shapes.
- If the new shape exceeds backend capability, that limitation is expressed clearly via capabilities or intentional unsupported results.

You can test the contract by sending the same `GeometryPath` to each renderer and confirming it handles closed paths, open paths, valid point counts, and styles. Then verify that a `Triangle` can render through both `VectorRenderer` and `RasterRenderer`. This verifies implementor substitutability and abstraction extensibility.

Bridge makes it possible to add shape types without modifying renderers when the implementor contract accurately describes shared rendering capabilities. The abstraction is responsible for turning shapes into geometric representations; the implementation is responsible for turning those representations into concrete output. When this boundary is stable, each side can be extended independently and combination classes do not multiply across every shape-and-renderer pair.
