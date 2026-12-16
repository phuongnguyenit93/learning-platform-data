# Building a RefinedAbstraction by Composing Implementation Operations

## Learning Objectives

After this lesson, you will be able to:

- Identify which behaviors belong to Abstraction and which primitive operations belong to Implementor.
- Design a stable public API for Abstraction so that clients do not depend on the backend.
- Build a RefinedAbstraction by composing multiple Implementor operations into a business-meaningful behavior.
- Use composition to swap Concrete Implementors without rewriting orchestration logic.
- Recognize when an abstraction is too thin, overly coupled to a backend, or pushes the wrong responsibilities down into Implementor.

## Role of RefinedAbstraction

In Bridge, Abstraction defines the high-level interface used by the client and holds a reference to Implementor. Concrete Implementor supplies primitive operations using a specific mechanism. RefinedAbstraction extends Abstraction to add a business variant or behavior while continuing to use Implementor through composition.

The key point is that RefinedAbstraction can compose multiple implementation operations within a single business call. For instance, suppose a client wants to display a success status icon. It simply calls `render()`. The RefinedAbstraction `SuccessIcon` decides to draw one circle and two strokes forming a checkmark. An SVG backend turns those operations into SVG elements; a command-based backend turns them into drawing commands for another tool.

The client does not need to call individual drawing primitives and does not need to know which backend is in use. Orchestration logic belongs to the abstraction because it describes the icon's meaning. How each primitive shape is drawn belongs to the implementation because it depends on the output mechanism.

## Dividing Responsibilities Before Writing Classes

Classify design decisions by role:

| Role | Question to answer | Example |
|---|---|---|
| Abstraction | What business operation does the client need to call? | `render()` |
| RefinedAbstraction | Which operations does this business variant need to compose and in what order? | `SuccessIcon` draws a circle and then draws two checkmark strokes |
| Implementor | What primitive operations must be supported so business variants can do their work? | `drawCircle`, `drawLine`, `drawLabel` |
| Concrete Implementor | How is each primitive operation translated into concrete output? | Generate SVG elements or generate commands for a plotter |

A balanced design keeps business logic on the abstraction side and technical details on the implementation side. If `SuccessIcon` builds raw SVG strings itself, it already knows the backend's format. If `SvgBackend` decides what constitutes a success icon and where the checkmark goes, business logic has been pushed down into the implementation. Either case couples the two dimensions together.

## Composition Flow

The class diagram below shows the two hierarchies and the composition relationship. `Icon` is the Abstraction, while `SuccessIcon` and `WarningIcon` are RefinedAbstractions. `DrawingBackend` is the Implementor, and concrete backends implement the primitive drawing operations.

```mermaid
classDiagram
    class Icon {
        -DrawingBackend backend
        +render() String
        #drawParts() String
        #circle(...)
        #line(...)
        #label(...)
    }
    class SuccessIcon {
        #drawParts() String
    }
    class WarningIcon {
        #drawParts() String
    }
    class DrawingBackend {
        <<interface>>
        +drawCircle(...)
        +drawLine(...)
        +drawLabel(...)
    }
    class SvgBackend
    class CommandBackend
    Icon <|-- SuccessIcon
    Icon <|-- WarningIcon
    Icon o--> DrawingBackend
    DrawingBackend <|.. SvgBackend
    DrawingBackend <|.. CommandBackend
```

A call flows through these steps:

1. The client calls the stable `render()` API on an `Icon`.
2. Abstraction delegates to the RefinedAbstraction's content definition.
3. RefinedAbstraction decides which primitive shapes are needed and calls helpers provided by Abstraction.
4. The helpers forward each operation to the Implementor held by the object.
5. Concrete Implementor produces the representation corresponding to its backend.
6. RefinedAbstraction combines the operation results into a complete output and returns it to the client.

```mermaid
sequenceDiagram
    actor Client
    participant Icon as SuccessIcon
    participant Backend as DrawingBackend
    participant Concrete as SvgBackend
    Client->>Icon: render()
    Icon->>Icon: drawParts()
    Icon->>Backend: drawCircle(...)
    Backend->>Concrete: dispatch drawCircle(...)
    Concrete-->>Icon: SVG circle fragment
    Icon->>Backend: drawLine(...)
    Backend->>Concrete: dispatch drawLine(...)
    Concrete-->>Icon: SVG line fragment
    Icon->>Backend: drawLine(...)
    Backend->>Concrete: dispatch drawLine(...)
    Concrete-->>Icon: SVG line fragment
    Icon-->>Client: combined output
```

RefinedAbstraction coordinates the count and order of operations. Concrete Implementor is responsible for executing each operation. This is what enables the same business variant to work with multiple backends.

## Java Example: Icons Composing Multiple Drawing Operations

This example uses a simple drawing API. `DrawingBackend` declares only primitive shapes. `Icon` provides the stable `render()` API and protected helpers. Subclasses do not need direct access to the backend field or knowledge of Concrete Implementor class names.

```java
enum Ink {
    GREEN("#18864b"),
    RED("#c62828"),
    DARK("#222222"),
    NONE("none");

    private final String value;

    Ink(String value) {
        this.value = value;
    }

    String value() {
        return value;
    }
}

// Implementor: primitive drawing operations, without icon rules.
interface DrawingBackend {
    String drawCircle(int x, int y, int radius, Ink stroke, Ink fill);
    String drawLine(int x1, int y1, int x2, int y2, Ink color, int width);
    String drawLabel(int x, int y, String text, Ink color);
}

// Abstraction: holds the backend via composition and publishes a stable render API.
abstract class Icon {
    private final DrawingBackend backend;

    protected Icon(DrawingBackend backend) {
        this.backend = java.util.Objects.requireNonNull(backend);
    }

    public final String render() {
        return drawParts();
    }

    // RefinedAbstraction supplies concrete content via this method.
    protected abstract String drawParts();

    // Helpers restrict how subclasses interact with Implementor.
    protected final String circle(
            int x, int y, int radius, Ink stroke, Ink fill) {
        return backend.drawCircle(x, y, radius, stroke, fill);
    }

    protected final String line(
            int x1, int y1, int x2, int y2, Ink color, int width) {
        return backend.drawLine(x1, y1, x2, y2, color, width);
    }

    protected final String label(int x, int y, String text, Ink color) {
        return backend.drawLabel(x, y, text, color);
    }
}

// RefinedAbstraction: composes three primitive operations into a success icon.
final class SuccessIcon extends Icon {
    SuccessIcon(DrawingBackend backend) {
        super(backend);
    }

    @Override
    protected String drawParts() {
        return circle(12, 12, 10, Ink.GREEN, Ink.NONE)
                + line(6, 12, 10, 16, Ink.GREEN, 2)
                + line(10, 16, 18, 7, Ink.GREEN, 2);
    }
}

// Another RefinedAbstraction composes the same set of operations with a different meaning.
final class WarningIcon extends Icon {
    WarningIcon(DrawingBackend backend) {
        super(backend);
    }

    @Override
    protected String drawParts() {
        return circle(12, 12, 10, Ink.RED, Ink.NONE)
                + line(12, 6, 12, 13, Ink.RED, 2)
                + label(12, 19, "!", Ink.RED);
    }
}

// Concrete Implementor: turns primitive shapes into SVG elements.
final class SvgBackend implements DrawingBackend {
    @Override
    public String drawCircle(int x, int y, int radius, Ink stroke, Ink fill) {
        return "<circle cx=\"" + x + "\" cy=\"" + y + "\" r=\"" + radius
                + "\" stroke=\"" + stroke.value() + "\" fill=\""
                + fill.value() + "\"/>";
    }

    @Override
    public String drawLine(
            int x1, int y1, int x2, int y2, Ink color, int width) {
        return "<line x1=\"" + x1 + "\" y1=\"" + y1
                + "\" x2=\"" + x2 + "\" y2=\"" + y2
                + "\" stroke=\"" + color.value()
                + "\" stroke-width=\"" + width + "\"/>";
    }

    @Override
    public String drawLabel(int x, int y, String text, Ink color) {
        String escaped = text.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
        return "<text x=\"" + x + "\" y=\"" + y
                + "\" fill=\"" + color.value() + "\">"
                + escaped + "</text>";
    }
}

// Another Concrete Implementor: produces a command string for a command-based plotter.
final class CommandBackend implements DrawingBackend {
    @Override
    public String drawCircle(int x, int y, int radius, Ink stroke, Ink fill) {
        return "circle(" + x + "," + y + "," + radius + ","
                + stroke + "," + fill + ");\n";
    }

    @Override
    public String drawLine(
            int x1, int y1, int x2, int y2, Ink color, int width) {
        return "line(" + x1 + "," + y1 + "," + x2 + "," + y2
                + "," + color + "," + width + ");\n";
    }

    @Override
    public String drawLabel(int x, int y, String text, Ink color) {
        String escaped = text.replace("\\", "\\\\").replace("\"", "\\\"");
        return "label(" + x + "," + y + ",\"" + escaped
                + "\"," + color + ");\n";
    }
}

public class BridgeAbstractionDemo {
    public static void main(String[] args) {
        Icon successSvg = new SuccessIcon(new SvgBackend());
        Icon warningCommands = new WarningIcon(new CommandBackend());

        System.out.println(successSvg.render());
        System.out.println(warningCommands.render());

        // Keep the same abstraction type while pairing with a different backend.
        Icon successCommands = new SuccessIcon(new CommandBackend());
        System.out.println(successCommands.render());
    }
}
```

In this design:

- `Icon` is the Abstraction. The client only needs to know `render()`.
- `SuccessIcon` and `WarningIcon` are RefinedAbstractions. Each class combines multiple primitive operations into a meaningful icon.
- `DrawingBackend` is the Implementor. The contract describes geometric operations independent of output format.
- `SvgBackend` and `CommandBackend` are Concrete Implementors. They decide how each primitive shape is represented.

The result of `render()` is a content fragment for the calling system to embed into an external document or canvas. The example focuses on composing operations; a real-world application may add contracts for canvas dimensions, coordinate units, color systems, layer ordering, and packaging a complete document.

In the example, `backend` is a `final` field, so each Icon holds a stable Concrete Implementor for its entire lifetime. Swapping backends is done by constructing the same RefinedAbstraction type with a different implementation, such as `SuccessIcon(new SvgBackend())` and `SuccessIcon(new CommandBackend())`. If the business requirements genuinely call for changing the backend on the same object at runtime, design a controlled replacement operation and clearly specify which state is preserved, transferred, or reinitialized. Do not add a setter merely for convenience when a backend may hold its own state or resources.

## Why Protected Helpers Instead of Exposing the Backend?

The `Icon` class keeps the `backend` field `private` and provides `circle`, `line`, and `label` helpers at `protected` visibility. As a result, RefinedAbstractions only use operations designed for extension.

This brings several benefits:

- Clients cannot call backend operations directly to bypass `Icon`'s business behavior.
- Subclasses do not depend on the names or structure of Concrete Implementors.
- Abstraction can enforce or add common rules in the helpers, such as validating dimensions or normalizing coordinates.
- How the reference is stored or delegated inside Abstraction can change without forcing every subclass to change.

Not every design needs one helper per Implementor method. If the interface is small and direct access does not expose inappropriate details, a `protected` accessor to the contract can be used. Even so, keep Concrete Implementors behind the Implementor type and avoid returning a concrete backend object to the client.

## Choosing the Granularity of Implementor Operations

An important decision is how coarse or fine each implementation operation should be.

If Implementor has only one overly general operation such as `drawEverything(String description)`, Concrete Implementors must interpret the icon's meaning themselves. Orchestration logic can then be duplicated across backends, and RefinedAbstraction loses control over the behavior's structure.

Conversely, if Implementor exposes too many low-level details such as allocating buffers, managing memory, creating handles, or issuing individual device commands, Abstraction gets pulled into backend technical decisions. The contract becomes awkward to use and leaks implementation mechanisms.

Choose operations small enough that multiple RefinedAbstractions can compose them as needed, yet meaningful enough not to describe internal details of a specific library. In the drawing example, `drawCircle`, `drawLine`, and `drawLabel` are primitive shapes that both SVG and a command-based plotter can represent.

## Keeping Orchestration Rules on the Abstraction Side

RefinedAbstraction is responsible for deciding:

- Which implementation operations are called to produce the business behavior.
- The order in which operations are called.
- Business parameters such as coordinates, color, or label text.
- Shared rules across operations, such as ensuring the checkmark sits inside the circle.

Concrete Implementor is responsible for:

- Translating contract parameters into a specific format or command.
- Handling library, protocol, and resource details of the backend.
- Upholding the conditions of the implementation contract.
- Returning results with consistent semantics so RefinedAbstraction can combine them.

If two backends need different optimizations, they can optimize internally as long as they still satisfy the contract. Do not duplicate business rules into each backend simply because their output implementations differ.

## When a Composed Behavior Has Side-Effecting Operations

In the example above, each drawing operation returns a string fragment and does not mutate backend state. RefinedAbstraction can combine results without managing lifecycle or rolling back prior operations. Real backends can behave differently: one command opens a page, the next writes content, and the final command closes the page or sends data to a service.

If the third operation fails after the first two have already completed, Bridge does not automatically roll back those effects. The design must specify clearly:

- **Valid ordering:** which operations must occur first, and which may only be called after successful initialization.
- **State after failure:** whether the backend remains in a resumable state, or must discard buffers or close resources.
- **Atomicity:** if business rules require the whole behavior to succeed or fail as a unit, Implementor needs to provide a transaction boundary or a composite operation with appropriate semantics.
- **Retryability:** if calls may be retried after failure, define which operations are idempotent and how to avoid creating duplicate data.

Keep business rules and orchestration order in RefinedAbstraction. Concrete Implementor is responsible for executing the backend protocol, managing resources, and obeying the contract's error rules. Do not assume that multiple consecutive interface calls automatically form a transaction.

## Extending Both Dimensions Independently

When adding a new icon type, such as `InfoIcon`, we create a RefinedAbstraction and compose existing operations. `SvgBackend` and `CommandBackend` do not need to change if the current contract suffices.

When adding a new backend, such as `PdfVectorBackend`, we create a Concrete Implementor for the `DrawingBackend` operations. `SuccessIcon` and `WarningIcon` can use that backend without modifying orchestration logic.

| Change | Component usually added or modified |
|---|---|
| Add an icon type | A new RefinedAbstraction |
| Add a backend that supports all current operations | A new Concrete Implementor |
| Add a primitive operation genuinely needed by multiple variants | Implementor and Concrete Implementors; review RefinedAbstractions that need that operation |
| Change icon composition order or rules | The relevant RefinedAbstraction |
| Change SVG representation | `SvgBackend` |

Extending Implementor can impact all Concrete Implementors because they must satisfy the new contract. Therefore, add operations only when there is a genuine shared need. If an operation fits only a subset of backends, consider a capability or specialized contract rather than bloating the shared interface.

## Design Smells to Review

**RefinedAbstraction is too thin:** If each subclass merely forwards one-to-one to a single operation and contains no business logic of its own, consider whether that abstraction hierarchy is needed. A simple Abstraction may already be enough.

**RefinedAbstraction knows the concrete backend:** If a subclass checks `instanceof SvgBackend` or builds SVG strings directly, the Bridge boundary has been broken. Move format conversion back to Concrete Implementor.

**Implementor contains business logic:** If `DrawingBackend` has methods like `drawSuccessIcon()` and `drawWarningIcon()`, each backend may end up duplicating each icon's structure. Move that composition rule back to RefinedAbstraction and keep the contract at the primitive-shape level.

**The contract has too many operations:** If many operations are used by only one variant, check whether capabilities can be split or the interface trimmed while preserving composition power.

**Call ordering lacks explicit rules:** If a backend requires a special call sequence that the contract does not describe, RefinedAbstractions can call them in the wrong order. When order is a mandatory part of the protocol, encapsulate that sequence into an operation with appropriate semantics or document the state contract clearly.

## Testing Orchestration Logic vs. Testing Backends

Tests should be separated by responsibility:

1. **Test RefinedAbstraction:** use a fake `DrawingBackend` that records calls. For `SuccessIcon`, verify one circle call and two line calls with the expected arguments.
2. **Test Concrete Implementor:** verify `SvgBackend` generates the right SVG elements and `CommandBackend` generates the right commands according to the contract.
3. **Combination tests:** pair each RefinedAbstraction with supported backends to verify the same business behavior runs across multiple implementations.

A fake backend is particularly useful because it lets you verify order and arguments without parsing the output strings of a real backend. For instance, the fake can store `CircleCall` and `LineCall` records in a list; the test simply compares that list against the expected sequence of operations.

When adding a new backend, you can re-run the same combination test suite. When adding a new RefinedAbstraction, test it with the fake first to verify orchestration logic, and then test it across each compatible backend.

## Takeaways

RefinedAbstraction turns primitive implementation operations into meaningful client-facing behavior by deciding which operations to call, with which parameters, and in what order. Abstraction keeps the public API stable and delegates through Implementor via composition. Concrete Implementor is responsible only for executing each operation in a specific technology. This clear boundary lets business variants expand and backends change independently while keeping orchestration logic in the right place.
