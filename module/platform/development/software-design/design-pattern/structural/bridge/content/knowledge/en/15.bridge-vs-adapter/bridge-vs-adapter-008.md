# Establishing Criteria to Choose Bridge, Adapter, or Both for Real-World Problems

Bridge and Adapter can both use composition, interfaces, and delegation, but they solve two different problems. **Bridge separates two dimensions of variation so they evolve independently. Adapter converts an existing interface into the interface a client needs.** A system may need both when it has two clear dimensions of variation while a legacy technology must be integrated into the new implementation contract.

To choose the right pattern, start from the problem causing friction: are two hierarchies changing together, is there an incompatible API, or both? Counting interfaces or wrapper classes is not enough to draw a conclusion. You need to look at reasons to change, dependency direction, and the behavior each class is responsible for.

## 1. Identifying the Problem Before Choosing a Pattern

Use these first three questions:

1. **Are there two conceptual dimensions that need to change independently?** For example, an application has multiple shapes and multiple renderers; multiple report types and multiple export formats; multiple controllers and multiple devices.
2. **Is there an existing class or library with an unsuitable interface?** For example, the client needs `PaymentGateway.charge(...)`, while the legacy SDK only provides `LegacyBankApi.transfer(...)`.
3. **If you remove the wrapper class or one inheritance tree, which problem remains?** If two independent variation systems are still needed, Bridge has a reason to exist. If only changing how a legacy API is called remains, Adapter may be enough.

A system with many classes does not automatically need Bridge. A system with many libraries also does not automatically need Adapter. Identify the responsibility each class is separating or converting.

## 2. When to Choose Bridge?

Choose Bridge when both abstraction and implementation have meaningful variants that can evolve separately. Abstraction represents the high-level concept the client uses. Implementation provides the contract for underlying operations that abstraction delegates.

For example, a drawing application has:

- Abstraction dimension: `Circle`, `Rectangle`, `Triangle`.
- Implementation dimension: `SvgRenderer`, `RasterRenderer`, `PdfRenderer`.

A circle remains a circle whether drawn as SVG, bitmap, or PDF. The renderer does not decide geometric rules; the shape does not need to know how to build SVG elements or write pixels.

```mermaid
classDiagram
    class Shape {
        -Renderer renderer
        +draw()
    }
    class Circle
    class Rectangle
    class Renderer {
        <<interface>>
        +drawCircle(circle)
        +drawRectangle(rectangle)
    }
    class SvgRenderer
    class RasterRenderer
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer : delegates
    Renderer <|.. SvgRenderer
    Renderer <|.. RasterRenderer
```

If there are `m` shape types and `n` renderers, creating a dedicated class for every pair can yield up to `m × n` combination classes. Bridge keeps variants on two sides and pairs objects as needed.

### Signs Bridge Fits

- There are at least two groups of variants with separate reasons to change.
- Both groups are likely to expand in the future.
- An implementation contract can express the operations the abstraction needs.
- Multiple combinations between the two groups are meaningful in the product.
- Adding a variant on one side should not force modifying every class on the other side.

Bridge carries a cost: additional interfaces, classes, and assembly steps. If there is only one fixed shape and one fixed renderer, or one side is unlikely to change, a Bridge structure may be more complex than necessary.

## 3. When to Choose Adapter?

Choose Adapter when a useful component already exists, but its interface does not match the interface expected by the client or current architecture. Adapter converts calls, parameters, results, or data conventions so the two sides can work together.

For example, the application expects a payment contract:

```java
record PaymentReceipt(String transactionId, boolean accepted) {}

interface PaymentGateway {
    PaymentReceipt charge(String accountId, long amountInCents);
}
```

However, a legacy bank SDK provides a different API:

```java
final class LegacyBankApi {
    LegacyBankResult transfer(String sourceAccount, long cents) {
        // Call legacy banking system.
        return new LegacyBankResult("TX-1042", true);
    }
}

record LegacyBankResult(String reference, boolean success) {}
```

Adapter implements the interface the client needs and delegates to the legacy API:

```java
final class LegacyBankPaymentAdapter implements PaymentGateway {
    private final LegacyBankApi legacyApi;

    LegacyBankPaymentAdapter(LegacyBankApi legacyApi) {
        this.legacyApi = java.util.Objects.requireNonNull(legacyApi);
    }

    @Override
    public PaymentReceipt charge(String accountId, long amountInCents) {
        LegacyBankResult result = legacyApi.transfer(accountId, amountInCents);
        return new PaymentReceipt(result.reference(), result.success());
    }
}
```

The client depends only on `PaymentGateway`:

```java
PaymentGateway gateway = new LegacyBankPaymentAdapter(new LegacyBankApi());
PaymentReceipt receipt = gateway.charge("ACC-100", 25_000);
```

Here, Adapter converts the interface and the result. This example does not yet have two abstraction/implementation hierarchies needing independent evolution, so Bridge is not needed merely because there is a target interface and an adapter class.

### Signs Adapter Fits

- The client already has a desired interface or a contract it must adhere to.
- The component being reused has an API that differs in method names, parameters, data types, or conventions.
- The legacy component remains valuable and does not need to be rewritten just to change its interface.
- The primary work is translating calls or data across a compatibility boundary.
- There is no need to design two independent variation hierarchies.

Adapter does not automatically turn a legacy API into a good API. If semantics differ, the adapter must convert explicitly, reject unsupported cases, or return meaningful errors. Simply renaming methods while ignoring unit, state, or error differences produces a broken integration.

## 4. When Are Both Bridge and Adapter Needed?

Use both when the system needs Bridge to separate two dimensions of variation, yet an existing concrete implementation does not conform to the implementor interface defined by Bridge.

For example, a drawing tool still needs shape types and renderers to evolve independently. The application has `Renderer` as the implementor contract, while a legacy canvas library provides `LegacyCanvasApi` with different method names and geometric conventions. We create `LegacyCanvasRendererAdapter`:

- With respect to Bridge, the adapter class is a **Concrete Implementor** that can be paired with `Circle` or `Rectangle`.
- With respect to Adapter, that class converts `LegacyCanvasApi`'s interface to the `Renderer` interface required by the abstraction.

Both patterns appear in one class because they solve two problems at two different boundaries. Bridge organizes the dimensions of variation; Adapter handles the incompatibility of a specific technology.

```mermaid
flowchart LR
    C[Client] --> S[Shape abstraction]
    S -->|holds reference| R[Renderer interface]
    R -. implements .-> SVG[SvgRenderer]
    R -. implements .-> Raster[RasterRenderer]
    R -. implements .-> A[LegacyCanvasRendererAdapter]
    A --> L[LegacyCanvasApi]
```

### Java Example Combining Bridge and Adapter

First, Bridge defines the renderer contract and shape classes:

```java
record CircleGeometry(double centerX, double centerY, double radius) {}

record RectangleGeometry(double x, double y, double width, double height) {}

interface Renderer {
    void drawCircle(CircleGeometry circle);
    void drawRectangle(RectangleGeometry rectangle);
}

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
        this.geometry = new CircleGeometry(x, y, radius);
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
        this.geometry = new RectangleGeometry(x, y, width, height);
    }

    @Override
    public void draw() {
        renderer().drawRectangle(geometry);
    }
}
```

A new renderer written directly against the contract could be:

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
```

The legacy library has its own API:

```java
interface LegacyCanvasApi {
    void setStrokeColor(String color);
    void drawEllipse(double left, double top, double width, double height);
    void drawRect(double left, double top, double width, double height);
}
```

Adapter translates geometric data and calls to the legacy API:

```java
final class LegacyCanvasRendererAdapter implements Renderer {
    private final LegacyCanvasApi canvas;
    private final String strokeColor;

    LegacyCanvasRendererAdapter(LegacyCanvasApi canvas, String strokeColor) {
        this.canvas = java.util.Objects.requireNonNull(canvas);
        this.strokeColor = java.util.Objects.requireNonNull(strokeColor);
    }

    @Override
    public void drawCircle(CircleGeometry circle) {
        double diameter = circle.radius() * 2;
        double left = circle.centerX() - circle.radius();
        double top = circle.centerY() - circle.radius();
        canvas.setStrokeColor(strokeColor);
        canvas.drawEllipse(left, top, diameter, diameter);
    }

    @Override
    public void drawRectangle(RectangleGeometry rectangle) {
        canvas.setStrokeColor(strokeColor);
        canvas.drawRect(
            rectangle.x(), rectangle.y(), rectangle.width(), rectangle.height()
        );
    }
}
```

The client assembles shapes with the adapter just like any other renderer:

```java
LegacyCanvasApi oldCanvas = obtainLegacyCanvas();
Renderer legacyRenderer = new LegacyCanvasRendererAdapter(oldCanvas, "navy");

Shape circle = new Circle(legacyRenderer, 40, 30, 12);
Shape rectangle = new Rectangle(legacyRenderer, 5, 8, 60, 24);

circle.draw();
rectangle.draw();
```

`obtainLegacyCanvas()` represents how the application acquires an instance of the legacy library. The `Shape` classes do not know `LegacyCanvasApi`; they only depend on `Renderer`. If the canvas library is later replaced, only the corresponding adapter or concrete renderer needs to be swapped, provided the `Renderer` contract continues to meet requirements.

## 5. Comparison Table for Selection

| Criterion | Bridge | Adapter | Bridge + Adapter |
|---|---|---|---|
| Primary problem | Two dimensions of variation need to evolve independently. | Existing interface is incompatible with the interface the client needs. | Two dimensions of variation exist and a legacy implementation requires interface conversion. |
| Typical appearance | When designing or refactoring an architecture to separate two dimensions. | When integrating an existing class, SDK, or system. | When designing a Bridge and integrating technology that does not follow the new contract. |
| Role of central class | Abstraction holds implementor. | Adapter wraps or references adaptee. | Adapter implements Bridge's implementor and wraps adaptee. |
| What can change independently? | Both abstraction and implementation. | Mainly the adaptee or adapter per integration needs. | Both Bridge hierarchies; integration details are swapped inside the adapter. |
| Decision question | "Which two dimensions need to be separated?" | "How can we use this API through the other interface?" | "How can we separate two dimensions while still using the legacy API?" |

### How to Read an Existing Design

Look at relationships and responsibilities:

- If an abstraction hierarchy holds an implementor interface, with multiple refined abstractions and multiple concrete implementors, the structure may be Bridge.
- If a class receives an adaptee and implements the interface the client expects, that class may be Adapter.
- If an adapter also acts as a concrete implementor behind an abstraction hierarchy, the design combines Bridge and Adapter.
- If a class wraps an object only to add logging, caching, or access control without converting interfaces, consider Decorator or Proxy rather than calling it Adapter.

## 6. Decision-Making Process

Use the following sequence during a design review:

1. **Identify reasons to change.** List the variant groups and the owners responsible for changing each group.
2. **Look for two independent dimensions.** If two hierarchies can expand separately and need to be combined, evaluate Bridge.
3. **Look for incompatible boundaries.** If an existing API does not satisfy the contract the client needs, evaluate Adapter.
4. **Determine where conversion lives.** If the system needs Bridge and a legacy API is a retained implementation, place Adapter on the concrete implementor side.
5. **Check semantics.** Confirm Adapter translates units, data, results, errors, state, and lifecycle correctly.
6. **Estimate costs.** Compare class count, contract complexity, migration cost, and practical extensibility.
7. **Write boundary tests.** Separately test abstraction, concrete implementor, and legacy API conversion.

```mermaid
flowchart TD
    A[Start from the design problem] --> B{Two independent dimensions of variation?}
    B -- Yes --> C[Bridge needed]
    B -- No --> D{Incompatible existing API?}
    C --> E{Does a legacy API need to serve as an implementation?}
    E -- Yes --> F[Bridge + Adapter]
    E -- No --> G[Bridge]
    D -- Yes --> H[Adapter]
    D -- No --> I[Consider configuration, Strategy, or a simpler design]
```

## 7. Distinguishing from Strategy and Similar Structures

Bridge sometimes looks like Strategy because both can have an object hold an interface and delegate behavior. Look at the number of dimensions of variation and the goal:

| Pattern | Question | Typical Structure |
|---|---|---|
| Bridge | Which two hierarchies need to evolve independently? | Abstraction hierarchy holds implementor hierarchy. |
| Adapter | How do we convert an existing object's interface to the required interface? | Adapter wraps adaptee and translates calls. |
| Strategy | Is there an algorithm or policy to swap for the same responsibility? | Context holds a strategy interface with multiple algorithms. |
| Decorator | How do we add responsibilities to an object while preserving its interface? | Decorator wraps a component with the same interface. |
| Proxy | How do we control access to the real object? | Proxy holds a reference to subject and controls calls. |

If only a `CheckoutService` swaps fee-calculation algorithms among strategies, Strategy usually suffices. If `Report` has multiple business types and multiple independent export formats, Bridge may fit. If a legacy PDF export library has a different API from `ReportRenderer`, Adapter can help it implement that contract.

## 8. Design Decisions to Document

When choosing Bridge, Adapter, or both, document the following decisions so reviewers understand the rationale:

### What are the two dimensions of variation?

Name the two groups, current variants, and likely future variants. State clearly why each group changes. If two independent groups cannot be identified, explain why Bridge is still worthwhile.

### What does the implementation contract represent?

Document operations, units, value ranges, results, errors, and lifecycle. The contract should be technology-neutral yet concrete enough that concrete implementors share consistent semantics.

### What does the Adapter convert?

Specify the target interface, source API, and required conversions—for example: parameter reordering, unit conversion, enum mapping, error normalization, converting synchronous results to asynchronous ones, or resource management.

### Which cases are unsupported?

Do not assume every combination is valid. Document missing capabilities, legacy library limitations, fallback behavior, and errors the client will receive.

### When can the Adapter be removed?

If the legacy API is replaced, the adapter can be removed while Bridge remains. If only one legacy implementation needs an adapter, do not let conversion details spread into the abstraction or new implementations.

## 9. Testing Along Each Pattern's Boundary

When using Bridge only:

- Test refined abstractions with a fake implementor to verify they send the right operations and data.
- Test each concrete implementor against contract tests.
- Test key combinations across the two dimensions.

When using Adapter only:

- Test that the client calls the right target interface.
- Verify mapping of parameters, units, enums, results, and errors.
- Test cases where the adaptee does not support an operation or behaves differently from the contract.

When combining Bridge and Adapter:

1. Test the abstraction with a fake `Renderer`, without initializing the legacy library.
2. Test `LegacyCanvasRendererAdapter` with a fake `LegacyCanvasApi` to verify coordinates and calls are translated accurately.
3. Test that the adapter satisfies the shared contract like `SvgRenderer` and `RasterRenderer` for the capabilities it advertises.
4. Test a few shape combinations with the adapter to verify both boundaries coordinate properly.
5. Verify errors from the legacy library are translated into appropriate errors without leaking internal types outside the contract.

You do not need to multiply all end-to-end tests across every combination if contract tests already cover each side. Select representative pairs and high-risk interaction cases.

## 10. Common Selection Mistakes

- **Using Bridge just because there are multiple interfaces:** multiple collaborators with distinct responsibilities do not automatically form two variation hierarchies.
- **Using Adapter to mask an unclear design:** converting an interface does not fix mixed abstraction and implementation responsibilities.
- **Using Bridge when only API compatibility is needed:** if there are no two dimensions of variation, Adapter can be simpler.
- **Treating all implementations as interchangeable:** sharing an interface does not guarantee identical semantics, limits, or capabilities.
- **Letting Adapter hold high-level business logic:** an adapter should convert APIs and data; business rules belong in the abstraction or domain layer.
- **Letting abstraction call adaptee directly:** this leaks legacy library details across the Bridge boundary.
- **Creating an oversized adapter:** if an adapter must execute many unrelated business rules, split responsibilities and redefine the contract.
- **Having no removal plan:** a temporary adapter for a legacy SDK can live a long time; clearly document replacement conditions or maintenance rationale.

## 11. Selection Workflow in a Real-World Scenario

When reviewing a request to integrate a new or legacy library, this checklist can be used:

1. Describe the problem in one sentence, avoiding starting with a design pattern name.
2. List the dimensions of variation and the reason each dimension changes.
3. Sketch the planned abstraction hierarchy and implementor hierarchy if choosing Bridge.
4. Record the interface the client needs and the interface the library currently provides if there is an incompatibility.
5. List every conversion the Adapter must perform.
6. Check whether the Adapter can act as a concrete implementor behind Bridge.
7. Define valid combinations, errors, missing capabilities, and resource lifecycles.
8. Estimate structural cost and extensibility within the real product scope.
9. Write contract tests for each boundary before scaling up integration.

## 12. Self-Check

**Scenario A:** The application has `Circle`, `Rectangle`, and two new renderers developed independently. Which pattern should be chosen?

**Suggested answer:** Bridge, because shape types and renderers are two dimensions of variation that can combine and change independently.

**Scenario B:** The client needs `PaymentGateway.charge`, while the legacy SDK only has `LegacyBankApi.transfer`. There is no second payment hierarchy. Which pattern should be chosen?

**Suggested answer:** Adapter. It converts the legacy API's interface and data into the contract the client needs. There is no reason yet to create Bridge.

**Scenario C:** A drawing application needs multiple shapes and renderers while wanting to retain a legacy canvas library with an incompatible API. How should it be organized?

**Suggested answer:** Use Bridge to separate `Shape` from `Renderer`; create `LegacyCanvasRendererAdapter` implementing `Renderer` and translating calls to the legacy library. The Adapter serves as a concrete implementor in Bridge.

**Scenario D:** A wrapper class adds logging to `Renderer` while keeping the same interface and performing no API conversion. Should it be called Adapter?

**Suggested answer:** Not necessarily. If the goal is adding behavior before/after calls while preserving the interface, Decorator may be a more accurate description.

**Scenario E:** A `ReportService` holds `Repository` and `EmailSender`. Can we conclude this is Bridge because there are two interfaces?

**Suggested answer:** No. Two interfaces may simply be two collaborators with separate responsibilities. You must identify an abstraction hierarchy and an implementor hierarchy that can change independently, along with a delegation contract, before choosing Bridge.

Before naming a design pattern, state the problem clearly: **Bridge separates two dimensions of variation; Adapter converts an interface; combine both when an implementation in Bridge needs to adapt to an existing API.** If the problem does not fit these criteria, choose a simpler structure or consider Strategy for an interchangeable algorithm.
