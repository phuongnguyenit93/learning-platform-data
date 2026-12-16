# Using `instanceof` or Casting Backends Inside the Abstraction to Handle Design Exceptions

In the **Bridge** pattern, the abstraction should only know the implementation contract it uses. Concrete implementors are responsible for fulfilling that contract with a specific technology. If the abstraction repeatedly checks `instanceof`, casts to `SvgRenderer`, `JdbcBackend`, or a vendor class before deciding how to act, the two dimensions have been tightly coupled back together.

A single concrete type check can quickly patch an immediate exception. However, as backends are added, libraries change, or wiring evolves, those type-check branches spread through the abstraction. The design loses implementation substitutability, and the number of cases to test grows per combination. The sustainable fix is to move shared behavior into the implementor contract, model optional capabilities with separate interfaces, or place selection policies in the composition root.

## 1. Signs the Abstraction Depends on Concrete Backends

Suppose a drawing application has `Shape` as the abstraction and `Renderer` as the implementor. The application supports SVG and raster output. A shape class might contain code like this:

```java
void draw() {
    if (renderer instanceof SvgRenderer) {
        ((SvgRenderer) renderer).drawCircleAsSvg(x, y, radius);
    } else if (renderer instanceof RasterRenderer) {
        ((RasterRenderer) renderer).paintCirclePixels(x, y, radius);
    } else {
        throw new IllegalStateException("Unsupported renderer");
    }
}
```

This code shows several warning signs:

- `Shape` knows the concrete class names of each renderer.
- The abstraction has to know how each backend fulfills the same business intent.
- Adding `PdfRenderer` forces edits to `Shape` or every shape class with similar branches.
- Renaming or swapping a renderer library can break compilation of the abstraction.
- A new implementation can be passed into the constructor yet get rejected in the `else` branch.

The problem is not the `instanceof` syntax itself. The problem is that the abstraction uses concrete types to decide behavior that should be expressed through a delegation contract.

## 2. Why Backend Type Checks and Casts Break Bridge's Benefits

### Reverse Dependency on Implementation Details

A high-level abstraction should depend on a stable interface. When it imports `SvgRenderer`, `RasterRenderer`, or `VendorPdfEngine`, implementation details have leaked into the side meant to be shielded from technological change.

```mermaid
flowchart TD
    A[Shape abstraction] --> B{instanceof backend?}
    B --> C[SvgRenderer]
    B --> D[RasterRenderer]
    B --> E[PdfRenderer]
    C --> F[Specific SVG API]
    D --> G[Specific pixel API]
    E --> H[Specific PDF API]
```

Each new backend adds another branch and another reason to modify the abstraction. Bridge is then a label in name only; the two dimensions of variation are no longer independent.

### Violating the Open/Closed Principle for Extensions

When adding an implementation, we expect to add a new concrete implementor and wire it at initialization time. If we must open each abstraction to add `if (renderer instanceof NewRenderer)`, extension still requires editing stable code.

### Multiplying Combination Test Cases

Suppose there are four shape types and three renderers. If each shape has branches per renderer, multiple cross-paths must be tested: which shape recognizes which renderer, which branch succeeds, and which throws an error. Adding a fourth renderer increases the number of branches to audit across every shape.

### Masking an Unclear Contract

An `instanceof` branch often appears because the interface does not yet describe the required operation, or because one backend has an unmodeled capability. Adding type-check branches hides the contract gap rather than fixing the root cause.

## 3. Put Shared Operations Into the Implementor Contract

If every renderer can draw circles and rectangles, express those two operations in the shared interface. The shape only passes geometry; the renderer decides how to produce SVG, pixels, or PDF.

```java
record CircleGeometry(double centerX, double centerY, double radius) {}

record RectangleGeometry(double x, double y, double width, double height) {}

interface Renderer {
    void drawCircle(CircleGeometry circle);
    void drawRectangle(RectangleGeometry rectangle);
}
```

The abstraction does not need to know which renderer class is active:

```java
abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract void draw();
}

final class Circle extends Shape {
    private final CircleGeometry geometry;

    Circle(Renderer renderer, double x, double y, double radius) {
        super(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("Radius must be positive");
        }
        geometry = new CircleGeometry(x, y, radius);
    }

    @Override
    public void draw() {
        renderer().drawCircle(geometry);
    }
}

final class Rectangle extends Shape {
    private final RectangleGeometry geometry;

    Rectangle(Renderer renderer, double x, double y, double width, double height) {
        super(renderer);
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Dimensions must be positive");
        }
        geometry = new RectangleGeometry(x, y, width, height);
    }

    @Override
    public void draw() {
        renderer().drawRectangle(geometry);
    }
}
```

Concrete implementors fulfill the contract using their own technology:

```java
final class SvgRenderer implements Renderer {
    @Override
    public void drawCircle(CircleGeometry circle) {
        System.out.printf(
            "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" />%n",
            circle.centerX(), circle.centerY(), circle.radius()
        );
    }

    @Override
    public void drawRectangle(RectangleGeometry rectangle) {
        System.out.printf(
            "<rect x=\"%.1f\" y=\"%.1f\" width=\"%.1f\" height=\"%.1f\" />%n",
            rectangle.x(), rectangle.y(), rectangle.width(), rectangle.height()
        );
    }
}

final class RasterRenderer implements Renderer {
    @Override
    public void drawCircle(CircleGeometry circle) {
        System.out.println("Rasterize circle: " + circle);
    }

    @Override
    public void drawRectangle(RectangleGeometry rectangle) {
        System.out.println("Rasterize rectangle: " + rectangle);
    }
}
```

In this illustrative example, `RasterRenderer` prints information instead of performing real rasterization. In a production application, the method body would invoke a graphics library or device API. What matters is that all renderers provide the same semantics for `drawCircle` and `drawRectangle`.

Adding `PdfRenderer` now only requires implementing `Renderer`. Neither `Circle`, `Rectangle`, nor `Shape` needs to change.

## 4. When Backends Have Specific Capabilities, Do Not Force Every Class Into a Giant Interface

Not every implementation shares every capability. For instance, some renderers support layered drawing, while others only output a flat surface. If `beginLayer()` is added to `Renderer`, unsupported backends may have to provide empty methods or throw `UnsupportedOperationException`.

That is a sign to extract a dedicated capability:

```java
interface LayeredRenderer extends Renderer {
    void beginLayer(String name);
    void endLayer();
}
```

An abstraction that truly requires layers can request `LayeredRenderer` right in its constructor:

```java
final class LayeredDocument {
    private final LayeredRenderer renderer;

    LayeredDocument(LayeredRenderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
    }

    void drawLayer(String name, CircleGeometry circle) {
        renderer.beginLayer(name);
        try {
            renderer.drawCircle(circle);
        } finally {
            renderer.endLayer();
        }
    }
}
```

`LayeredDocument` does not accept an arbitrary `Renderer` and check `instanceof LayeredRenderer` at runtime. The type contract explicitly expresses the required capability. If a backend does not support layers, it cannot be passed into this constructor.

### Choose the Right Owner for Each Capability

| Need | How to Model |
|---|---|
| All renderers can draw circles | Place `drawCircle` on `Renderer`. |
| Only a subset of renderers supports layers and an abstraction needs layers | Create `LayeredRenderer` and have that abstraction require the interface. |
| Optional capabilities discovered when connecting to a device | Return a strongly typed capability descriptor from the factory/connection boundary; avoid casting backends in business logic. |
| Backend does not support a required operation | Reject the combination at configuration time or return a clear capability error before running the workflow. |

Do not split an interface for every minor configuration flag. A separate capability is useful when it represents a meaningful group of operations that can be tested and is required by a specific abstraction.

## 5. Place Implementation Selection in the Composition Root

The abstraction should not decide concrete classes from configuration strings or `instanceof`. The composition root, factory, or dependency injection container is where application configuration is known and the right implementation is created.

```java
enum RenderFormat {
    SVG,
    RASTER
}

final class RendererFactory {
    Renderer create(RenderFormat format) {
        return switch (format) {
            case SVG -> new SvgRenderer();
            case RASTER -> new RasterRenderer();
        };
    }
}

public class DrawingApplication {
    public static void main(String[] args) {
        RendererFactory factory = new RendererFactory();
        Renderer renderer = factory.create(RenderFormat.SVG);

        Shape circle = new Circle(renderer, 40, 30, 12);
        circle.draw();
    }
}
```

The factory may select concrete classes because it sits at the assembly boundary and is responsible for object creation. Once created, the object is passed through the `Renderer` interface. `Shape` does not receive `RenderFormat`, does not import `SvgRenderer`, and contains no backend selection switch.

If the system supports plugins or dynamically registered backends, the factory can use a registry mapping `RenderFormat` to providers. Lookup and configuration error reporting stay at the composition boundary; the abstraction only receives a valid `Renderer`.

## 6. Translate Backend Errors Into Contract Errors

Another reason abstractions inspect types is that each backend throws its own exception type. For example, the abstraction catches `SvgWriteException` for SVG and `RasterMemoryException` for raster to handle them differently.

If clients need to understand errors in shared terms, concrete implementors should translate technical failures into contract-level error types:

```java
enum RenderFailureKind {
    INVALID_GEOMETRY,
    RESOURCE_EXHAUSTED,
    OUTPUT_UNAVAILABLE,
    INTERNAL_FAILURE
}

final class RenderException extends RuntimeException {
    private final RenderFailureKind kind;

    RenderException(
        RenderFailureKind kind,
        String message,
        Throwable cause
    ) {
        super(message, cause);
        this.kind = kind;
    }

    RenderFailureKind kind() {
        return kind;
    }
}
```

The concrete implementor is responsible for mapping library-specific exceptions:

```java
// Pseudocode inside a concrete renderer:
try {
    svgLibrary.write(document);
} catch (SvgLibraryOutOfMemoryException error) {
    throw new RenderException(
        RenderFailureKind.RESOURCE_EXHAUSTED,
        "Insufficient memory to render document",
        error
    );
} catch (SvgLibraryException error) {
    throw new RenderException(
        RenderFailureKind.OUTPUT_UNAVAILABLE,
        "Unable to write SVG document",
        error
    );
}
```

The abstraction or client can react based on `RenderFailureKind` without knowing which library threw the exception. Preserve `cause` for logging and diagnostics. Avoid catching every `RuntimeException` and returning success or an empty result, as that hides failures and breaks the contract's semantics.

If an error is specific and meaningful only to a single backend, keep it inside the concrete implementation or expose a dedicated diagnostic API at the operational boundary. Do not pollute the implementor contract with an entire vendor exception hierarchy.

## 7. When Can Type Checking Still Be Reasonable?

There is no need to turn `instanceof` into an absolute taboo. Type checks can be appropriate when handling a well-modeled closed set of types, or at a boundary where the system classifies objects prior to assembly.

Reasonable cases:

- A composition root receives heterogeneous configuration or plugin objects and validates types before registering them.
- A parser processes an AST or event set with a closed set of data variants, each carrying a distinct payload.
- Migration code or a compatibility layer needs to recognize legacy classes to bridge to a new abstraction.
- A diagnostic or telemetry tool records the actual implementation type without using it to alter business semantics.

Cases to avoid:

- `Shape.draw()` checks for `SvgRenderer` or `RasterRenderer` to select a drawing algorithm.
- `Report.export()` casts to `JdbcReportSink` to manage SQL transactions itself.
- `RemoteControl.volumeUp()` checks for `Television` or `Radio` to alter how volume increases.
- The abstraction catches backend-specific exceptions to pick different business branches.

A useful review question: **if a new concrete implementor is added tomorrow, would this abstraction class have to change?** If yes, check whether a shared operation, capability interface, refined abstraction, or adapter can replace the type-check branch.

## 8. Distinguishing Bridge Issues from Strategy and Adapter

Some `instanceof` branches arise because a design conflates multiple problems. Choose the right structure to avoid trading one form of tight coupling for another.

| Problem | Appropriate Design Direction | Reason |
|---|---|---|
| Shapes and renderers have two independent dimensions of variation | Bridge | Separates two hierarchies and connects them via composition. |
| One behavior has multiple interchangeable algorithms for the same responsibility | Strategy | Context delegates to the chosen algorithm. |
| A legacy backend API does not match the implementor interface | Adapter | Converts the legacy API into the contract needed by the abstraction. |
| Only one abstraction requires an extra specialized capability | Refined abstraction + capability interface | Expresses requirements through types instead of casting to concrete classes. |
| Selecting a backend from configuration | Factory / composition root | Centralizes assembly decisions at the application boundary. |

If `PdfRenderer` has a different API from `Renderer`, use an Adapter to implement `Renderer`. If compression algorithm selection varies independently of the renderer, Strategy can be a separate collaborator inside the concrete renderer. `Shape` should not know these details.

## 9. Testing to Catch Leaked Concrete Dependencies

Tests should prove that the abstraction uses only the implementor contract and that concrete implementors are interchangeable in valid cases.

### Unit Testing the Abstraction with a Fake Implementor

```java
final class CapturingRenderer implements Renderer {
    CircleGeometry circle;
    RectangleGeometry rectangle;

    @Override
    public void drawCircle(CircleGeometry value) {
        circle = value;
    }

    @Override
    public void drawRectangle(RectangleGeometry value) {
        rectangle = value;
    }
}

// In test:
CapturingRenderer fake = new CapturingRenderer();
Shape shape = new Circle(fake, 10, 20, 5);
shape.draw();

assertEquals(new CircleGeometry(10, 20, 5), fake.circle);
```

This test verifies that `Circle` sends the right data across the contract. It needs no knowledge of SVG or raster.

### Contract Tests for Each Concrete Implementor

For each renderer, verify the same shared guarantees: valid shapes are processed, coordinates and dimensions follow the same conventions, errors are translated according to the contract, and resources are properly closed across their lifecycle. Backend-specific formatting details such as XML escaping or DPI can have dedicated tests for that backend.

### Checking for Reverse Dependencies

- Inspect imports in the abstraction package; it should not import the concrete renderer package.
- Search for `instanceof`, casts, and `getClass()` inside the abstraction.
- Verify abstraction constructors and fields require only the implementor interface or necessary capability interfaces.
- Add a new fake implementor in tests. If the abstraction must be modified for the fake to be accepted, the contract may be wrong.
- Verify the factory rejects invalid configurations before constructing the object graph.

You can use architecture rules or static analysis to prevent the abstraction package from depending on the implementation package. That rule should enforce dependency direction rather than banning `instanceof` across the entire codebase.

## 10. Refactoring Procedure When Many `instanceof` Branches Already Exist

When an abstraction already contains multiple backend type-check branches, migrate one group of behaviors at a time in order:

1. List every `instanceof`, cast, and `getClass()` inside the abstraction; note the behavior performed by each branch.
2. Group branches with the same intent into a shared operation required by the abstraction.
3. Add that operation to the implementor contract and implement it across all concrete implementors.
4. If only a subset of backends supports the operation, extract a capability interface and create a refined abstraction that requires that capability.
5. Move SDK- or protocol-specific logic into the concrete implementor or an Adapter.
6. Move concrete class selection to the factory/composition root.
7. Write unit tests for the abstraction with fakes, contract tests for each implementor, and key combination tests.
8. Remove the type-check branches once callers and all backends use the new contract.
9. Add an architecture rule to prevent concrete dependencies from returning.

Do not delete an `instanceof` branch before identifying the behavior it protects. Some branches may enforce real business rules or guard capability limits. Move that responsibility to the right abstraction or contract before removing the old code.

## 11. Common Design Mistakes

- **Casting to call a custom API:** the abstraction must know concrete classes and can no longer swap implementations freely.
- **Using `else` for unknown backends:** valid new implementations are rejected even though they properly implement the interface.
- **Adding empty default methods to avoid updating backends:** the contract becomes ambiguous; clients assume an action occurred while the backend did nothing.
- **Throwing `UnsupportedOperationException` for non-universal capabilities:** sign of an overly broad interface or an abstraction requesting the wrong contract.
- **Putting optional capabilities into the shared interface:** every backend must pretend to support them or callers end up adding check branches.
- **Using `instanceof` in a factory and assuming the whole issue is solved:** the factory may pick implementations, but the abstraction still needs to depend on the interface without concrete branches.
- **Propagating backend exceptions up to the abstraction:** clients are forced to know specific libraries or protocols.
- **Hiding failures with meaningless fallbacks:** returning empty results or silently skipping operations violates the contract.
- **Creating too many tiny capability interfaces:** an interface should exist only when it represents a meaningful capability actually required by clients.

## 12. Review Checklist

Before accepting a Bridge implementation, check:

- The abstraction holds only the implementor interface or required capability interfaces.
- There are no casts to concrete backends to choose how shared operations execute.
- Every concrete implementor obeys the same semantics, not just the same method signatures.
- Non-universal capabilities are modeled explicitly, without empty methods.
- Technology errors are translated into contract errors on the concrete implementor side.
- A factory or dependency injection is responsible for creating and choosing concrete classes.
- Appropriate abstraction unit tests, implementor contract tests, and backend integration tests exist.
- Adding a new backend requires no edits to existing abstractions.

## 13. Self-Check

**Scenario A:** `Circle.draw()` checks `renderer instanceof SvgRenderer` to emit a `<circle>` tag, while for `RasterRenderer` it draws pixels. What is wrong?

**Suggested answer:** The shape knows concrete renderer details and chooses execution strategy by backend. Put `drawCircle(geometry)` onto `Renderer`; each concrete implementor converts geometry into its own output.

**Scenario B:** Only the PDF renderer supports font embedding. Should `embedFont()` be added to `Renderer` with SVG and raster implementing empty methods?

**Suggested answer:** No. If font embedding is a capability needed by a specific abstraction, create `FontEmbeddingRenderer` or an appropriate capability contract. The abstraction requires that capability at assembly time.

**Scenario C:** The application needs to select SVG or raster based on user configuration. Does `Shape` need to check the renderer type to decide?

**Suggested answer:** No. The factory or composition root reads the configuration, creates `SvgRenderer` or `RasterRenderer`, and passes it as `Renderer`.

**Scenario D:** `SvgRenderer` throws `SvgLibraryException`, while `RasterRenderer` throws `BitmapAllocationException`. Does the abstraction need to catch both types?

**Suggested answer:** Not if they represent equivalent errors at the application level. Each concrete implementor translates its technical error into `RenderException` or a contract error result while preserving the original cause.

**Scenario E:** A plugin registry receives various plugin objects and uses `instanceof RendererProvider` to identify which plugins provide renderers. Is this necessarily a Bridge mistake?

**Suggested answer:** Not necessarily. A registry at the assembly boundary may inspect provider types to register plugins. What to avoid is letting business abstractions inspect concrete backend classes to alter execution behavior.

Bridge only pays off when the abstraction delegates through a meaningful contract without depending on the identity of concrete implementors. When you encounter `instanceof` branches or backend casts, look for the missing shared behavior in the interface, which capability needs to be separated, and which decision belongs in the composition root. That allows adding or swapping backends without rewriting high-level logic every time technology changes.
