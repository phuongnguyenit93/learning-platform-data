# Bridge and Composite: Applying the Same Implementation Backend to a Tree Object Structure

**Bridge** and **Composite** solve different problems, yet they can work together in the same design. Composite organizes objects into tree structures so that Clients can work uniformly with individual objects and compositions of objects. Bridge decouples an abstraction from its implementation backend so each side can vary independently.

When combining the two patterns, you can build a graphical object tree made of circles, rectangles, and groups of shapes while sharing a single backend—such as a vector renderer or raster renderer—across the entire tree. Composite is responsible for managing parent-child relationships and traversing the tree. Bridge is responsible for forwarding drawing operations from the abstraction to the corresponding Implementor.

## 1. The Two Patterns Handle Two Different Dimensions

Consider a scene-rendering application. A scene can contain many individual shapes and nested groups of shapes. The Client wants to call `draw()` on the tree root without distinguishing whether an object is a single shape or a group. This is a Composite problem.

At the same time, the same scene may be drawn using a vector backend, a raster backend, or another platform's backend. We do not want to create classes like `VectorCircle`, `RasterCircle`, `VectorRectangle`, `RasterRectangle`, and then duplicate group classes as well. This is a Bridge problem.

| Pattern | Responsibility in the Example |
|---|---|
| Composite | Builds the `Graphic` tree, manages the list of children, and forwards `draw()` to each element. |
| Bridge | Decouples `Graphic` types from concrete drawing mechanisms through the `Renderer` interface. |
| Client | Works with the tree root via the shared component, without knowing concrete node types or backends. |
| Composition root | Selects one renderer and passes that same backend into the nodes of the tree. |

## 2. Role Structure When Combining Bridge and Composite

In this design, `Graphic` is the shared Component of Composite and simultaneously the Abstraction of Bridge. The classes `Circle`, `Rectangle`, and `GraphicGroup` are variants of the abstraction. `Renderer` is the Implementor; `VectorRenderer` and `RasterRenderer` are Concrete Implementors.

```mermaid
classDiagram
    class Graphic {
        <<Component / Abstraction>>
        -Renderer renderer
        +draw()
    }
    class Circle {
        <<Leaf / Refined Abstraction>>
        -radius
        +draw()
    }
    class Rectangle {
        <<Leaf / Refined Abstraction>>
        -width
        -height
        +draw()
    }
    class GraphicGroup {
        <<Composite / Refined Abstraction>>
        -List~Graphic~ children
        +add(Graphic)
        +remove(Graphic)
        +draw()
    }
    class Renderer {
        <<Implementor>>
        +beginGroup()
        +endGroup()
        +drawCircle(int)
        +drawRectangle(int,int)
    }
    class VectorRenderer {
        <<Concrete Implementor>>
    }
    class RasterRenderer {
        <<Concrete Implementor>>
    }
    Graphic <|-- Circle
    Graphic <|-- Rectangle
    Graphic <|-- GraphicGroup
    GraphicGroup o--> Graphic : children
    Graphic o--> Renderer : delegates
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

`GraphicGroup` manages subtrees per Composite. Every node uses the same `Renderer` contract per Bridge. In the example, the group also calls `beginGroup()` and `endGroup()` so the backend can set up or restore group context, such as transform state or nesting depth.

## 3. Why Not Create a Class for Every Node and Backend Pair?

If there are `m` graphic node types and `n` backends, a tightly coupled design can produce up to `m × n` implementation classes. If Composite is also duplicated per backend, you can end up with `VectorGroup`, `RasterGroup`, `VectorCircle`, `RasterCircle`, and many similar variants.

Bridge separates the two dimensions:

- The abstraction side contains nodes such as `Circle`, `Rectangle`, and `GraphicGroup`.
- The implementation side contains backends such as `VectorRenderer` and `RasterRenderer`.

When adding `Triangle`, you add one node type and its corresponding method in the contract if needed. When adding `SvgRenderer`, you add one Concrete Implementor. There is no need to create `SvgTriangle`, `SvgCircle`, or `SvgGroup` when responsibilities are separated cleanly.

Composite still creates a number of objects matching the tree structure. Bridge does not shrink the tree; it reduces the number of classes you have to write to represent combinations of node types and backends.

## 4. Designing the Implementor Contract for the Drawing Backend

The contract should describe the operations that abstractions need. In this example, the backend needs to draw circles, draw rectangles, and manage group scopes:

```java
interface Renderer {
    void beginGroup();
    void endGroup();
    void drawCircle(int radius);
    void drawRectangle(int width, int height);
}
```

`beginGroup()` and `endGroup()` represent the scope of a group. Backends can use them to increment/decrement nesting depth, save/restore state, or batch draw commands. If a backend does not need group handling, it can still implement these two methods as no-ops, provided the contract clearly defines the semantics.

Do not put data types specific to a concrete graphics library into the contract if the abstraction does not need them. For example, `Renderer` should not require `android.graphics.Canvas` if a desktop Java backend or a mock renderer also needs to implement the same interface.

## 5. Complete Java Example

The following example can be saved as `BridgeCompositeExample.java`. A graphic tree is constructed using Composite. Each node holds the same `Renderer` object via composition. `GraphicGroup` checks this when adding children to ensure the entire tree shares one backend.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class BridgeCompositeExample {
    // Bridge: Implementor contract.
    interface Renderer {
        void beginGroup();
        void endGroup();
        void drawCircle(int radius);
        void drawRectangle(int width, int height);
    }

    // First Concrete Implementor.
    static final class VectorRenderer implements Renderer {
        private int depth;

        private void indent() {
            for (int i = 0; i < depth; i++) {
                System.out.print("  ");
            }
        }

        public void beginGroup() {
            indent();
            System.out.println("vector group {");
            depth++;
        }

        public void endGroup() {
            depth--;
            indent();
            System.out.println("}");
        }

        public void drawCircle(int radius) {
            indent();
            System.out.println("vector circle radius=" + radius);
        }

        public void drawRectangle(int width, int height) {
            indent();
            System.out.println("vector rectangle " + width + "x" + height);
        }
    }

    // Second Concrete Implementor.
    static final class RasterRenderer implements Renderer {
        private int depth;

        private void indent() {
            for (int i = 0; i < depth; i++) {
                System.out.print("  ");
            }
        }

        public void beginGroup() {
            indent();
            System.out.println("raster layer {");
            depth++;
        }

        public void endGroup() {
            depth--;
            indent();
            System.out.println("}");
        }

        public void drawCircle(int radius) {
            indent();
            System.out.println("rasterize circle radius=" + radius);
        }

        public void drawRectangle(int width, int height) {
            indent();
            System.out.println("rasterize rectangle " + width + "x" + height);
        }
    }

    // Composite Component and Bridge Abstraction.
    static abstract class Graphic {
        private final Renderer renderer;

        protected Graphic(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        final Renderer renderer() {
            return renderer;
        }

        public abstract void draw();
    }

    // Composite Leaf and Refined Abstraction.
    static final class Circle extends Graphic {
        private final int radius;

        Circle(Renderer renderer, int radius) {
            super(renderer);
            if (radius <= 0) {
                throw new IllegalArgumentException(
                        "Radius must be positive");
            }
            this.radius = radius;
        }

        @Override
        public void draw() {
            renderer().drawCircle(radius);
        }
    }

    // Composite Leaf and Refined Abstraction.
    static final class Rectangle extends Graphic {
        private final int width;
        private final int height;

        Rectangle(Renderer renderer, int width, int height) {
            super(renderer);
            if (width <= 0 || height <= 0) {
                throw new IllegalArgumentException(
                        "Dimensions must be positive");
            }
            this.width = width;
            this.height = height;
        }

        @Override
        public void draw() {
            renderer().drawRectangle(width, height);
        }
    }

    // Composite Composite and Refined Abstraction.
    static final class GraphicGroup extends Graphic {
        private final List<Graphic> children = new ArrayList<>();

        GraphicGroup(Renderer renderer) {
            super(renderer);
        }

        public void add(Graphic child) {
            Objects.requireNonNull(child, "child");
            if (child == this) {
                throw new IllegalArgumentException(
                        "A group cannot contain itself");
            }
            if (child.renderer() != renderer()) {
                throw new IllegalArgumentException(
                        "All nodes in a tree must share one Renderer instance");
            }
            children.add(child);
        }

        public boolean remove(Graphic child) {
            return children.remove(child);
        }

        @Override
        public void draw() {
            renderer().beginGroup();
            try {
                for (Graphic child : children) {
                    child.draw();
                }
            } finally {
                renderer().endGroup();
            }
        }
    }

    // Composition root: selects one backend for the entire tree.
    static Graphic createScene(Renderer renderer) {
        GraphicGroup root = new GraphicGroup(renderer);
        GraphicGroup header = new GraphicGroup(renderer);

        header.add(new Circle(renderer, 5));
        header.add(new Rectangle(renderer, 12, 4));

        root.add(header);
        root.add(new Circle(renderer, 3));
        root.add(new Rectangle(renderer, 20, 8));
        return root;
    }

    public static void main(String[] args) {
        Graphic vectorScene = createScene(new VectorRenderer());
        System.out.println("Render with vector backend:");
        vectorScene.draw();

        Graphic rasterScene = createScene(new RasterRenderer());
        System.out.println("Render with raster backend:");
        rasterScene.draw();
    }
}
```

Run the example with Java 8 or later:

```bash
javac BridgeCompositeExample.java
java BridgeCompositeExample
```

`createScene` builds the same tree structure for every backend. When `VectorRenderer` is passed in, every node in the tree holds the same vector instance. When `RasterRenderer` is passed in, the tree structure is rebuilt with the same raster backend. `GraphicGroup` does not need to know the concrete backend; it just traverses its `Graphic` children. Leaf nodes delegate drawing operations through `Renderer`.

## 6. Why Share the Same Backend Instance?

In the example, `GraphicGroup.add()` compares the child node's renderer reference against the group's renderer. This guarantees that the entire tree uses the exact same backend object, not merely the same class type.

Reasons this can matter in real systems:

- A renderer may hold drawing session state, resources, or a shared buffer.
- `beginGroup()` and `endGroup()` need to operate on the same context.
- Nodes in the same tree need consistent configuration, resolution, colors, or target device.
- Switching backends must be a consistent tree-wide decision.

If an application allows each branch to use a different backend, the identity check can be relaxed. However, you must then explicitly define how parent groups, drawing state, and transformations behave across backend boundaries. Avoid accidentally mixing multiple renderers merely because constructors accept an interface.

## 7. Division of Responsibilities Between Bridge and Composite

| Responsibility | Handled by Bridge | Handled by Composite |
|---|---|---|
| Decouple shape types from drawing backend | Yes | No |
| Define the renderer contract | Yes, via Implementor | No |
| Add a new backend | Add a Concrete Implementor | Does not affect tree structure |
| Add a new leaf node type | Add a Refined Abstraction and required operations in the contract | New node implements Component |
| Manage child node lists | No | Yes |
| Traverse the tree structure | Not primary responsibility | Yes |
| Let Client invoke uniformly on single nodes and groups | Provides the abstraction API | Provides a shared Component for Leaf and Composite |

Composite does not decide how drawing works; it only organizes and forwards calls. Bridge does not decide which node is a child of which; it only connects the abstraction to the backend. Keeping this boundary clear ensures each pattern addresses a single reason to change.

## 8. Extending Both Dimensions Independently

Once the structure is separated, each side can be extended independently.

**Adding a new backend:** create `SvgRenderer implements Renderer`. The new backend implements the drawing operations and group scoping. `Circle`, `Rectangle`, and `GraphicGroup` do not need separate SVG classes. The composition root simply passes `SvgRenderer` into `createScene`.

**Adding a new node type:** create `Triangle extends Graphic`, store the triangle data, and call a corresponding operation on `Renderer`. If the contract does not yet have `drawTriangle`, adding that operation is an Implementor contract change and requires updating all existing backends. Another option is to use a general operation such as `drawPath(ShapeData)` if the domain fits and the contract is designed up front for multiple shapes.

**Adding a new group type:** you can create another Refined Abstraction that still extends `Graphic`, such as `ClippedGroup` or `TransformedGroup`. The new group continues using Composite to hold children and Bridge to delegate the necessary foundational operations.

The key is that each dimension only touches its relevant contracts. Adding a backend should not force modifying the object tree; adding a new node should not create a separate node class per backend.

## 9. Switching Backends and Tree Lifecycle

Because every `Graphic` in the example holds an immutable (`final`) `Renderer`, changing the backend means recreating the tree with the same data and a different renderer. In larger applications, separate the scene description data from the rendering objects:

1. Store the scene structure or graphic model independently of any backend.
2. The composition root selects a `Renderer`.
3. A factory builds the `Graphic` tree from the model and passes the same renderer to every node.
4. The Client calls `draw()` on the tree root.

When a backend switch is needed, rebuild the tree from the model with the new renderer. This keeps the scene's business state independent of backend-specific resources. If you must switch backends on a live tree, you can design a shared `RendererHandle` and allow swapping the inner delegate, but synchronization and resource lifecycle must be managed explicitly.

## 10. Common Mistakes When Combining the Two Patterns

**Creating classes per node/backend pair.** Classes like `VectorCircle`, `RasterCircle`, or `VectorGroup` couple the two dimensions right back together. Keep node types in the abstraction and drawing mechanisms in the Implementor.

**Letting Composite know concrete backends.** If `GraphicGroup` checks `instanceof VectorRenderer`, Composite depends on the implementation. It should only call `Renderer` through the contract.

**Letting the backend manage tree structure.** If `Renderer` holds a list of `Graphic` objects and decides which nodes are children, the two responsibilities are inverted. The tree belongs to Composite; the backend only executes rendering operations.

**Allowing nodes to use different backends unintentionally.** When a backend holds session state, the tree's context can become inconsistent. Select the backend at the composition root and enforce sharing a single instance when a unified tree-wide backend is required.

**Forgetting to handle nested groups.** Composite must ensure every group begin has a matching end, even when a child node throws an exception. The example uses `try/finally` to call `endGroup()`.

**Not guarding against cycles in the tree.** A Composite could accidentally contain itself or an ancestor, causing infinite recursion during traversal. The example blocks the direct `child == this` case; production implementations must also check for indirect cycles if the structure can be mutated arbitrarily.

**Putting too many specialized operations on Renderer.** If every new node type forces adding multiple methods understood by only one backend, the contract may be overly tied to concrete classes. Consider shared geometric data types or appropriate capability interfaces, while evaluating the impact on existing backends.

## 11. Testing the Tree Structure and Backends

Test the two dimensions separately as well as their collaboration.

| Test Type | What to Verify |
|---|---|
| Composite test | `GraphicGroup` calls `draw()` on all child nodes and nested groups. |
| Bridge test | Each node type invokes the right `Renderer` method. |
| Backend contract test | Each Concrete Implementor adheres to `beginGroup`, `endGroup`, and drawing semantics. |
| Shared backend test | Adding a node using a different renderer is rejected when the tree requires a single backend. |
| Exception test | `endGroup()` is still invoked when a child node fails. |
| Integration test | The entire tree renders properly with every supported backend. |

A fake renderer can record the sequence of events to verify ordering:

```text
beginGroup
  beginGroup
    drawCircle(5)
    drawRectangle(12, 4)
  endGroup
  drawCircle(3)
  drawRectangle(20, 8)
endGroup
```

This test confirms Composite traverses the tree in the right order and Bridge forwards operations through the same implementor. Testing against real backends is still necessary when renderers use drivers, graphics libraries, or external resources.

## 12. When Should Bridge and Composite Be Combined?

Combining the two patterns is helpful when two needs coexist:

- Clients need to work uniformly with individual objects and groups of objects arranged in a tree structure.
- Nodes in the tree need to operate across multiple backends or implementation platforms.

Suitable examples include multi-backend graphic scenes, document structures exported across multiple formats, UI trees with platform-specific renderers, or command trees executed across multiple environments.

Do not add Bridge if there is only one fixed backend with no expected change. Do not add Composite if there is no part-whole structure or need to treat single nodes and groups uniformly. Use both only when both design reasons are genuinely present.

## 13. Review Checklist

- `Graphic` provides a shared Component API and holds the Implementor via composition.
- `Circle`, `Rectangle`, and leaf nodes do not depend on concrete renderers.
- `GraphicGroup` only manages children and forwards calls per Composite.
- `Renderer` defines a foundational contract clear enough for all backends.
- Concrete Implementors have no knowledge of the tree structure or Client.
- The composition root selects one backend and passes the same instance to the entire tree when a shared backend is required.
- No separate classes exist for individual node/backend pairs.
- Nested groups always close their scope properly, even on exception.
- Unit tests cover each pattern separately and integration tests cover the full tree.

## Conclusion

Composite organizes objects into trees and lets Clients treat single nodes and groups uniformly through the same Component API. Bridge decouples node abstractions from implementation backends through an Implementor contract. When combined, every node in the tree can use the same renderer selected at the composition root; Composite manages structure and traversal, while Bridge delegates foundational operations. This design lets node types and backends evolve independently without creating classes for every combination.
