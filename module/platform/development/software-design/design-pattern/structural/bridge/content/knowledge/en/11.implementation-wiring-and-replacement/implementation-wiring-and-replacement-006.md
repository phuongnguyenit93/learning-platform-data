# Design a Setter or Switch Operation Only When Dynamic Replacement Is Truly Needed

In Bridge, the abstraction receives an implementor through its constructor so it can use a concrete implementation. If the implementor does not need to change during the object's lifetime, a `private final` reference is the simple and safe choice. Only when real requirements demand swapping the implementation after the object is created do we need a setter or a controlled switch operation.

For example, a drawing shape may start with a vector renderer and switch to a raster renderer when the user enables preview mode. Replacing the renderer is a change along the implementation axis; the shape keeps its shape type, data, and business rules. This lesson focuses on designing the replacement point, choosing between a setter and a business operation, and keeping that change consistent while the application is running.

## 1. Start with Constructor Injection

Declare the implementor contract and pass an implementation into the abstraction when creating the object:

```java
interface Renderer {
    void render(GeometryPath path);
}

final class Shape {
    private final Renderer renderer;
    private final GeometryPath geometry;

    Shape(Renderer renderer, GeometryPath geometry) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
        this.geometry = java.util.Objects.requireNonNull(geometry);
    }

    public void draw() {
        renderer.render(geometry);
    }
}
```

The `Shape` object always has a valid renderer once the constructor finishes. This is the right choice if the application selects the renderer at initialization and keeps that selection. The `final` field expresses this decision clearly, making the class easy to reason about and test.

Do not add a setter just because the application might someday need to change the renderer. A public mutation point increases the number of states the class must manage: the renderer could be swapped mid-draw, could be `null`, could be incompatible with the geometry data, or could hold resources needing release. Identify a concrete requirement before opening up mutability.

## 2. When Is Runtime Implementor Replacement Needed?

Replacing the implementor after object creation is useful when implementation selection depends on an event occurring while the application is running. For example:

- A user toggles between high-quality vector mode and lightweight raster mode.
- The application fails over to another backend when the current device becomes unavailable.
- A connection or delivery service is swapped to a fallback implementation after the system detects an error.
- A task needs to switch to a differently configured backend while preserving the abstraction and business data.
- The system allows changing rendering or storage configuration without recreating the entire business object.

These scenarios share one trait: the abstraction object must continue existing while how an operation executes can change. If changes only happen when creating a new object, constructor injection remains sufficient. If the user only picks an algorithm per call without retaining the choice on the object, pass a strategy or implementor into the method rather than storing stateful setters.

| Need | Suitable design approach |
|---|---|
| Implementation fixed for the object lifetime | Constructor injection and a `private final` field |
| Replace implementation via a simple operation, appropriately exposed in the API | Setter or controlled replacement method |
| Replacing implementation is a business action with rules, validation, or auditing | Action-named method such as `switchRenderer(...)` or `useFallbackBackend()` |
| Choose a separate implementation per execution without persisting the choice | Pass the implementor as a method parameter |
| Replacement requires resource initialization, compatibility checks, and lifecycle management | Factory or service orchestrating replacement; abstraction only receives a ready implementation |

## 3. Setters and Switch Operations Carry Different Semantics

A setter usually fits when changing the reference is simply updating a dependency with no extra business rules. The name `setRenderer(...)` states clearly that a property value is being replaced. The method still needs to validate input and protect class invariants.

If no special transition rules are needed, the API can simply be a setter:

```java
public void setRenderer(Renderer renderer) {
    this.renderer.set(Objects.requireNonNull(renderer));
}
```

This naming fits when the class simply exposes an updatable property. If the application requires a transition policy, use an operation named for that meaning and do not leave another setter that bypasses the policy.

An operation like `switchRenderer(...)` fits when changing is a meaningful application action. It can check whether the user has permission to switch, verify that the new renderer supports the current data type, record an audit event, prepare resources, or handle errors before publishing the new implementation.

Do not create both a setter and a switch method for the same field if they perform the same job. Two entry points let clients bypass rules: one validates thoroughly while the other merely assigns the field. Pick a single public API and place all replacement conditions in one place.

## 4. Java Example: Replacing the Renderer via a Controlled Operation

The example below uses `AtomicReference` to store the active renderer. `Shape` holds immutable geometry data; `switchRenderer` checks that the new reference is non-null and replaces it atomically. Each `draw()` call grabs a local reference, so that entire draw invocation uses the same renderer even if another thread performs a switch.

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class GeometryPath {
    private final String description;

    GeometryPath(String description) {
        this.description = Objects.requireNonNull(description);
    }

    String getDescription() {
        return description;
    }
}

interface Renderer {
    void render(GeometryPath path);
}

final class VectorRenderer implements Renderer {
    @Override
    public void render(GeometryPath path) {
        System.out.println("Render vector: " + path.getDescription());
    }
}

final class RasterRenderer implements Renderer {
    @Override
    public void render(GeometryPath path) {
        System.out.println("Render raster: " + path.getDescription());
    }
}

final class Shape {
    private final GeometryPath geometry;
    private final AtomicReference<Renderer> renderer;

    Shape(GeometryPath geometry, Renderer initialRenderer) {
        this.geometry = Objects.requireNonNull(geometry);
        this.renderer = new AtomicReference<>(
                Objects.requireNonNull(initialRenderer));
    }

    public void draw() {
        Renderer selected = renderer.get();
        selected.render(geometry);
    }

    public void switchRenderer(Renderer nextRenderer) {
        Renderer checked = Objects.requireNonNull(nextRenderer);
        renderer.set(checked);
    }
}

public class DynamicBridgeDemo {
    public static void main(String[] args) {
        GeometryPath triangle = new GeometryPath("triangle: A-B-C");
        Shape shape = new Shape(triangle, new VectorRenderer());

        shape.draw();

        // Switch implementation while keeping the same Shape.
        shape.switchRenderer(new RasterRenderer());
        shape.draw();
    }
}
```

Sample output:

```text
Render vector: triangle: A-B-C
Render raster: triangle: A-B-C
```

`Shape` does not modify its geometry data when the renderer changes. It does not need to know whether the new renderer is vector or raster; it simply continues calling the `Renderer` contract. This is an independent change on the implementation side.

In the example, `switchRenderer` simply assigns the reference after a `null` check. Real applications can add compatibility checks or switch permissions here. `AtomicReference.set()` guarantees that other threads see the new reference and that reading/writing the reference is atomic. It does **not** automatically make `VectorRenderer` or `RasterRenderer` safe when multiple threads call `render()` concurrently; concurrency safety of the implementation itself must still be designed separately.

## 5. Changes Must Complete Before Publishing the New Implementation

If the new renderer needs configuration, connections, or resources, do not assign it to the abstraction first and initialize it afterward. Prepare the implementation externally, verify it is ready, and only then swap the reference:

```java
Renderer candidate = rendererFactory.create("raster");
rendererValidator.validate(candidate, currentGeometry);
candidateInitializer.initialize(candidate);

shape.switchRenderer(candidate);
```

This snippet illustrates the coordination order; the factory, validator, and initializer components depend on the application's architecture. The idea is to publish only a renderer that was created and validated successfully. If preparation fails, the old renderer remains in use.

For a rule-governed switch operation, a service can orchestrate the transition:

```java
import java.util.Objects;

interface RendererFactory {
    Renderer create(String rendererKey);
}

interface RendererValidator {
    void validate(Renderer renderer, GeometryPath geometry);
}

final class RendererSwitchService {
    private final RendererFactory factory;
    private final RendererValidator validator;

    RendererSwitchService(RendererFactory factory, RendererValidator validator) {
        this.factory = Objects.requireNonNull(factory);
        this.validator = Objects.requireNonNull(validator);
    }

    void switchTo(Shape shape, String rendererKey, GeometryPath geometry) {
        Renderer candidate = factory.create(rendererKey);
        validator.validate(candidate, geometry);
        shape.switchRenderer(candidate);
    }
}
```

This service separates backend selection and validation from `Shape`'s geometry logic. If the application has access control, auditing, or complex switching policies, the service is the right place to enforce them. `Shape` simply receives a contract-compliant implementation and continues delegating.

## 6. Controlling State When Replacing the Implementor

Before switching, determine which state must be preserved and which state belongs solely to the implementation.

**Abstraction state** such as shape type, dimensions, business data, or content to render usually must be preserved. It belongs to the abstraction object and should not be discarded just because the renderer changes.

**Backend-specific state** such as caches, connection pools, drawing contexts, buffers, or device handles may not be transferable to the new backend. The new backend should build its required state from neutral configuration or input data. If a portion of technical state must be carried over, define a neutral snapshot or data structure with an explicit contract; avoid casting from the old renderer to the new renderer.

For example, when switching from a raster renderer to a vector renderer, geometry and styles can remain intact. However, a `BufferedImage` sitting in the raster cache does not automatically become a valid resource for the vector renderer. The new renderer must produce output using its own mechanism.

| Component | When replacing the implementor |
|---|---|
| Business data of the abstraction | Preserve, unless business rules explicitly require changing it |
| Implementor contract | Keep stable so the new implementation can substitute cleanly |
| Internal backend caches or buffers | Recreate or refresh according to backend policy |
| Open resources | Release per lifecycle rules once no longer in use |
| Shared configuration needed by the new backend | Pass through neutral configuration or a factory |

## 7. Concurrency and Resource Lifecycle

For stateless renderers or ones requiring no resource release, `AtomicReference` is a clean way to publish a new implementation. When a renderer holds closeable resources, calling `getAndSet(next)` and immediately closing the old renderer can cause bugs: another thread may have already obtained the old reference inside `draw()` and still be using it.

There are three common ways to handle this:

1. **Synchronize draw and switch operations.** Use the same lock for `draw()` and `switchRenderer()`. This is easy to understand, though a long render holds the lock and delays switching the renderer.
2. **Manage lifecycles via leases or reference counting.** The old renderer is closed only once no draw calls are still using it. This fits better when there are many threads and long render operations, though it is more complex.
3. **Delegate lifecycle management to a container or service.** The abstraction only swaps the reference; a management component knows when a backend is created, stops accepting requests, and releases resources.

Simple synchronization example:

```java
final class SynchronizedShape {
    private Renderer renderer;
    private final GeometryPath geometry;

    SynchronizedShape(Renderer renderer, GeometryPath geometry) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
        this.geometry = java.util.Objects.requireNonNull(geometry);
    }

    public synchronized void draw() {
        renderer.render(geometry);
    }

    public synchronized void switchRenderer(Renderer nextRenderer) {
        this.renderer = java.util.Objects.requireNonNull(nextRenderer);
    }
}
```

Because both methods synchronize on the same object, switching the renderer waits for any running draw call to finish; the next draw call uses the new renderer. This example does not close the old renderer itself. If the class owns resources, add an explicit closing policy and handle exceptions during close. If a renderer is shared across multiple `Shape` objects, an individual `Shape` must not unilaterally close the shared backend.

## 8. Avoiding Replacement Approaches That Leak Implementation Details

**Exposing the renderer field.** Clients could assign `null`, swap backends bypassing rules, or inspect internal details. Keep the field `private` and provide a single validated replacement operation.

**Instantiating concrete renderers inside the abstraction.** If `switchRenderer()` calls `new RasterRenderer()` itself or checks class names to choose a backend, the abstraction starts depending on concrete implementors. Let a factory or composition root choose the implementation and pass it in.

**Adding setters without a dynamic replacement requirement.** Setters give objects extra mutable state and complicate testing. If implementation selection is fixed after creation, keep the field `final`.

**Replacing the renderer mid-operation without a consistency policy.** If a multi-step operation reads the renderer field repeatedly, it might use multiple backends within a single execution. Grab a snapshot of the reference at the start of the operation or synchronize the entire operation.

**Closing the old backend immediately after swapping the reference.** Other threads may still be using that backend. Manage release timing according to actual lifecycles.

**Transferring state via concrete casts.** For example, extracting a cache from `RasterRenderer` and casting or assigning it directly to `VectorRenderer` couples two implementations to each other. If data must be transferred, use a neutral structure understood by both sides.

## 9. Checklist Before Adding a Setter or Switch Operation

Before opening an implementor-replacement API, confirm:

1. Is there a specific event or requirement to replace the implementation after the object is created?
2. Is the replacement a simple dependency update or an action requiring validation and auditing?
3. Does the new renderer fulfill the same contract and remain compatible with current abstraction data?
4. Has the new renderer been initialized and validated before publication?
5. Can an in-flight operation safely continue using the old renderer?
6. Who owns the renderer and is responsible for releasing resources after replacement?
7. Which business state must stay intact and which technical state must be recreated?
8. Can replacement be tested with a fake implementor to verify behavior?

If there is no runtime change requirement, constructor injection with a `private final` reference remains the right design. If replacement is needed, pick a single entry point, place validation and transition rules in the right place, prepare the new backend before publishing it, and handle the old backend's lifecycle according to how the application uses it. That way Bridge keeps its two dimensions independent without turning implementor replacement into an unmanageable source of state.
