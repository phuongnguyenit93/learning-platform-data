# Distinguishing Configuration-Time Implementation Selection from Direct Runtime Replacement

In the **Bridge** design pattern, the abstraction holds a reference to an implementor and delegates work through that contract. There are two common ways to choose the implementation: **configuring the implementor at object creation** or **replacing the implementor on the same object while the program is running**. Both use composition, yet they have different lifecycle semantics and impact on clients.

The running example in this lesson is a circle that can be represented in SVG or text. **Circle** is the refined abstraction; **Renderer** is the implementor contract. If the output format is selected from configuration at application startup, we can instantiate Circle with the corresponding renderer and keep that reference fixed. If users need to switch representation within an active session, Circle can support controlled renderer replacement.

Runtime implementor replacement is not a mandatory requirement of Bridge. The essential principle is that the abstraction depends on the implementation contract and is connected to an implementor via composition.

## 1. Two Points in Time for Selecting an Implementor

**Selecting via configuration at object creation** means the application reads configuration, chooses a concrete implementor, and passes it into the abstraction's constructor. Once created, the object keeps that implementor. To use another renderer, the application creates a new abstraction with the new renderer.

**Direct runtime replacement** means an existing abstraction allows updating its implementor reference. Subsequent calls use the new implementor according to defined replacement rules. This approach is useful when the product needs to switch formats or backends within the same session.

| Criterion | Selected at object creation | Replaced on a live object |
|---|---|---|
| Selection timing | When reading configuration or initializing the object graph | After the abstraction has already been created |
| Implementor reference | Usually a **final** field | Updatable through a replacement point |
| Changing implementation | Create a new abstraction or reinitialize the relevant scope | Update the implementor of the current abstraction |
| Complexity | Low; lifecycle is easy to follow | Higher due to mutable state and concurrency |
| Appropriate when | Format is decided by environment or configuration | Users or the system need to switch backends mid-session |
| Concerns | Factory, dependency injection, startup configuration | Thread safety, in-flight calls, old resources, and effective timing |

Do not add runtime mutability merely because Bridge uses composition. If the format is chosen only once at startup, an immutable reference is usually the simpler and more controllable option.

## 2. Selecting a Renderer via Startup Configuration

Suppose the application configures the output format as SVG or TEXT. A factory reads that value and constructs the corresponding renderer. The abstraction accepts only the **Renderer** type, so it does not need to know which class the factory chose.

~~~mermaid
flowchart TD
    A[Read output configuration] --> B{Format}
    B -->|SVG| C[Create SvgRenderer]
    B -->|TEXT| D[Create TextRenderer]
    C --> E[Create Circle with Renderer]
    D --> E
    E --> F[Circle.draw delegates through Renderer]
~~~

In this approach, **Circle** can keep a **final Renderer** field. When the format needs to change, the application creates a new renderer and a new Circle object, or reinitializes the corresponding object graph. This suits environment configuration, application backend selection, or services injected at startup.

### Java Example: Configuration-Based Wiring

~~~java
import java.util.Locale;
import java.util.Objects;

public class BridgeConfigurationDemo {
    enum OutputFormat {
        SVG,
        TEXT
    }

    interface Renderer {
        String renderCircle(double x, double y, double radius);
    }

    static final class SvgRenderer implements Renderer {
        @Override
        public String renderCircle(double x, double y, double radius) {
            return String.format(
                    Locale.ROOT,
                    "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" />",
                    x, y, radius);
        }
    }

    static final class TextRenderer implements Renderer {
        @Override
        public String renderCircle(double x, double y, double radius) {
            return String.format(
                    Locale.ROOT,
                    "Circle(center=(%.1f, %.1f), radius=%.1f)",
                    x, y, radius);
        }
    }

    static final class RendererFactory {
        static Renderer create(OutputFormat format) {
            Objects.requireNonNull(format, "format");
            switch (format) {
                case SVG:
                    return new SvgRenderer();
                case TEXT:
                    return new TextRenderer();
                default:
                    throw new IllegalArgumentException(
                            "Unsupported output format: " + format);
            }
        }
    }

    // Abstraction: keeps the implementor fixed after initialization.
    abstract static class Shape {
        private final Renderer renderer;

        Shape(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected final Renderer renderer() {
            return renderer;
        }

        abstract String draw();
    }

    // Refined abstraction: circle data and behavior.
    static final class Circle extends Shape {
        private final double x;
        private final double y;
        private final double radius;

        Circle(Renderer renderer, double x, double y, double radius) {
            super(renderer);
            if (radius <= 0) {
                throw new IllegalArgumentException(
                        "radius must be positive");
            }
            this.x = x;
            this.y = y;
            this.radius = radius;
        }

        @Override
        String draw() {
            return renderer().renderCircle(x, y, radius);
        }
    }

    public static void main(String[] args) {
        // In a real application, this value comes from a config file,
        // environment variable, or startup profile selection.
        OutputFormat configuredFormat = OutputFormat.SVG;

        Renderer renderer = RendererFactory.create(configuredFormat);
        Shape circle = new Circle(renderer, 10, 20, 5);

        System.out.println(circle.draw());
    }
}
~~~

Here, the factory is the place that knows the concrete classes. **Circle** knows only the **Renderer** interface. If configuration changes from SVG to TEXT, the application can create another renderer and a new Circle. The **renderer** field is **final**, so an already-created Circle object will not silently change behavior mid-flight.

This wiring style is easy to test: tests can pass a mock or concrete renderer into the constructor. A dependency injection container can perform the same task without altering the Bridge structure.

## 3. When Should an Implementor Be Replaced on the Same Object?

Direct replacement makes sense when the identity or state of the abstraction must be preserved while how it executes can change. For example:

- A drawing tool allows users to switch between SVG view and text description view while keeping the same shape being edited.
- A service can switch between a local processing backend and a remote backend per operational policy.
- A device can switch its communication controller after reconnecting or changing modes.

In such cases, the application can expose a method like **replaceRenderer(next)**. That method must validate the input and specify clearly from what moment new calls use the new implementor.

Do not expose a public setter purely for convenience if changing the implementor can lose state, alter semantics, or break ongoing operations. Determine who is allowed to replace it, under what conditions, and how resources are handled before adding such an API.

## 4. Java Example: Replacing the Renderer at Runtime

When multiple threads can call **draw()** while another thread replaces the renderer, the reference must be updated safely. **AtomicReference** provides atomic reads and reference replacement.

~~~java
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public class BridgeRuntimeReplacementDemo {
    interface Renderer {
        String renderCircle(double x, double y, double radius);
    }

    static final class SvgRenderer implements Renderer {
        @Override
        public String renderCircle(double x, double y, double radius) {
            return String.format(
                    Locale.ROOT,
                    "<circle cx=\"%.1f\" cy=\"%.1f\" r=\"%.1f\" />",
                    x, y, radius);
        }
    }

    static final class TextRenderer implements Renderer {
        @Override
        public String renderCircle(double x, double y, double radius) {
            return String.format(
                    Locale.ROOT,
                    "Circle(center=(%.1f, %.1f), radius=%.1f)",
                    x, y, radius);
        }
    }

    // Abstraction with a runtime-replaceable implementor.
    abstract static class SwitchableShape {
        private final AtomicReference<Renderer> renderer;

        SwitchableShape(Renderer initialRenderer) {
            renderer = new AtomicReference<>(
                    Objects.requireNonNull(
                            initialRenderer, "initialRenderer"));
        }

        public final void replaceRenderer(Renderer nextRenderer) {
            renderer.set(Objects.requireNonNull(
                    nextRenderer, "nextRenderer"));
        }

        protected final Renderer rendererForThisOperation() {
            return renderer.get();
        }

        public abstract String draw();
    }

    // Refined abstraction: circle that can swap its renderer.
    static final class SwitchableCircle extends SwitchableShape {
        private final double x;
        private final double y;
        private final double radius;

        SwitchableCircle(
                Renderer initialRenderer,
                double x, double y, double radius) {
            super(initialRenderer);
            if (radius <= 0) {
                throw new IllegalArgumentException(
                        "radius must be positive");
            }
            this.x = x;
            this.y = y;
            this.radius = radius;
        }

        @Override
        public String draw() {
            // Each draw uses a consistent renderer snapshot.
            Renderer selected = rendererForThisOperation();
            return selected.renderCircle(x, y, radius);
        }
    }

    public static void main(String[] args) {
        SwitchableCircle circle =
                new SwitchableCircle(new SvgRenderer(), 10, 20, 5);

        System.out.println(circle.draw());

        // Same Circle object, swapping the implementation.
        circle.replaceRenderer(new TextRenderer());

        System.out.println(circle.draw());
    }
}
~~~

The first call produces SVG output. After calling **replaceRenderer()**, subsequent **draw()** calls read the new reference and produce text output. The Circle object's geometry data and identity stay intact.

The **selected** variable in **draw()** is intentional: each draw operation grabs a single renderer reference and uses that reference until the operation finishes. If the reference were read multiple times within one operation, a concurrent replacement could cause parts of the same output to be handled by two different renderers.

## 5. Understanding Exactly When Replacement Takes Effect

AtomicReference guarantees that reading or replacing the reference is atomic. It does not mean an in-flight operation immediately switches over to the new renderer.

In the example above:

- A **draw()** call that already read the old renderer may complete with the old renderer.
- A **draw()** call that reads the reference after replacement will use the new renderer.
- There is no guarantee that all concurrently running operations stop immediately at the moment of replacement.

This is usually the appropriate semantics: **replacement affects operations that begin reading the configuration after the update; in-progress operations are allowed to finish with the implementor they selected**.

If the business requirement states that no old operation may continue after switching modes, swapping a reference alone is insufficient. You need a synchronization or lifecycle coordination mechanism, such as locking, transition states, a work queue, or waiting for active operations to complete before closing the old implementor.

## 6. Thread Safety and Resource Lifecycle

Replacing a reference in a multithreaded environment must address three separate issues:

1. **Safe publication of the new reference.** Reading threads must observe a fully initialized renderer object. AtomicReference provides safe reference publication.
2. **Thread safety inside the renderer.** If multiple concurrent **draw()** operations use the same renderer, the concrete renderer itself must be thread-safe or protected by appropriate synchronization. AtomicReference does not make a renderer thread-safe.
3. **Lifecycle of the old renderer.** If the renderer holds files, streams, connections, or native resources, it must not be closed immediately after swapping the reference if an in-flight operation is still using it.

The example above uses stateless renderers that hold no resources, so reference replacement is straightforward. For stateful or resource-holding renderers, establish a clear ownership policy:

- Who creates and who is responsible for closing the renderer?
- Can one renderer be shared across multiple abstractions?
- When replacing the renderer, are in-flight operations allowed to finish?
- When is the old renderer guaranteed to have no remaining users so it can be closed safely?

A simple solution is allowing replacement only at points when no operations are active. High-concurrency systems may require lifecycle managers, reference counting, or a drain mechanism before releasing resources. Never call **close()** on the old renderer immediately after **AtomicReference.set()** without proving no callers remain.

## 7. Replace the Renderer or Create a New Object?

The two choices carry different meanings:

| Scenario | Typical suitable approach | Reason |
|---|---|---|
| Format is selected from startup configuration | Create the abstraction with the chosen renderer | Configuration is stable; mutable state is unnecessary |
| User switches display mode for an open shape | Replace the renderer on the same abstraction | Preserves shape data and identity |
| Two concurrent requests need two different formats | Create two abstractions or two separate configurations | Prevents requests from fighting over one shared object's renderer |
| Old renderer holds long-lived resources | Coordinate lifecycle on replacement or create a new session | Avoids closing resources while operations still use them |
| Backend only changes across application deployments | Rewire at startup | Reduces dynamic state and operational risk |
| Each request needs its own renderer | Factory creates an abstraction per request or passes the implementor per request scope | Each request gets an independent configuration |

One common misconception: **being able to create multiple Bridge compositions at once** does not mean you must replace the implementor on the same object. If one window needs SVG and another needs text, creating two Circles with two renderers is usually cleaner than repeatedly swapping the renderer on a shared Circle.

## 8. Rules to Follow When Designing a Replacement API

If you decide to support runtime implementor replacement, design the API deliberately:

- **Reject null.** An active abstraction requires a valid implementor. Validate the argument before updating.
- **Keep the contract stable.** The new renderer must fulfill the same implementor contract. If a renderer requires different capabilities, revisit the contract or capabilities instead of forcing it into the same type.
- **Define the scope of change.** Does replacing the renderer apply to one Shape, an entire document, a user session, or the whole application? Place the reference at that exact scope.
- **Specify in-flight operation semantics.** Make explicit whether already-started operations finish on the old renderer.
- **Handle resources.** If the renderer has a lifecycle, define who closes it and when.
- **Restrict replacement authority.** Only components responsible for configuration should swap the renderer; do not let arbitrary clients mutate it if doing so can corrupt system state.
- **Verify behavior after replacement.** The same geometry data must retain its meaning even when the renderer changes.

If replacement involves multiple steps such as preparing the new renderer, validating configuration, transferring state, and releasing the old renderer, encapsulate that workflow inside a dedicated method or management service. Avoid letting clients mutate the field directly and handle lifecycle steps themselves.

## 9. Common Mistakes

- **Making the renderer mutable without a requirement.** Mutable fields and setters increase state to manage. Use an immutable reference if selection happens only at startup.
- **Changing renderers by editing Shape classes.** If changing formats requires editing **Circle** or **Rectangle**, the abstraction depends on concrete technology.
- **Replacing a global renderer for a local request.** One user switching formats can accidentally affect other sessions if the reference lives in a singleton. Scope the implementor to the object or request.
- **Closing the old renderer immediately after swapping the reference.** An in-flight operation might still be using it. Synchronization and lifecycle rules are needed.
- **Assuming AtomicReference makes everything thread-safe.** It only manages reading and writing the reference; the concrete renderer must still ensure safety under concurrent use.
- **Replacing an implementor while losing abstraction state.** The renderer should handle only implementation concerns. Geometry data, business choices, and Shape state must remain with the abstraction.
- **Using one renderer for two incompatible contracts.** If a new implementor cannot satisfy the shared semantics, build an adapter or a separate appropriate contract.

## 10. Self-Check

**Scenario A:** The application only selects SVG or TEXT from a configuration file at startup. Does every Shape need a **replaceRenderer()** method?

**Hint:** No. A factory reads the configuration, creates the renderer, and passes it into the constructor. The implementor field can be **final** to keep wiring stable.

**Scenario B:** A user is editing a shape and wants to switch the view from SVG to text without recreating the shape data. Which approach fits?

**Hint:** The abstraction can support replacing the renderer on the same object. Validate the parameter, define when the change takes effect, and specify how in-flight operations are handled.

**Scenario C:** Two concurrent requests need the same shape in two different formats. Should **replaceRenderer()** be called repeatedly on a shared Shape?

**Hint:** No. The two requests would overwrite each other's selection. Create separate abstractions per request or pass the renderer scoped to each request's execution.

**Scenario D:** The old renderer holds a stream and a draw operation is still running when the renderer is swapped. Can the stream be closed right after swapping the reference?

**Hint:** Not if the running operation might still use that stream. Wait for the operation to complete or use a lifecycle management mechanism ensuring the old renderer has no remaining callers before closing.

When deciding how to wire Bridge, start from when the implementor is selected and the scope of change. Configuring at object creation fits stable choices; direct runtime replacement fits when the same abstraction must change execution mid-session. Both preserve the core principle: the abstraction operates through an implementor contract, and composition connects the two dimensions of variation.
