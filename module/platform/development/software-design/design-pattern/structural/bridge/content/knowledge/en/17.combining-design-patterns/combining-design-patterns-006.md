# Bridge and Proxy: Controlling Access to the Implementation Through the Same Contract

Bridge and Proxy can work together in the same design because both use composition and a shared interface, yet their purposes differ. **Bridge decouples an abstraction from its implementation so two dimensions of variation can evolve independently. Proxy stands in front of an object and controls how clients access that object through the same contract.**

When combined, the Bridge abstraction holds a reference to an implementor interface. A Proxy can implement that interface, check permissions, defer creation of the real object, record access, or forward calls to a remote implementation. To the abstraction, the Proxy remains a valid implementor because it conforms to the same contract.

## 1. Distinguishing the Two Design Problems

Consider a drawing application with multiple shape types and multiple rendering engines:

- The abstraction dimension includes `Circle`, `Rectangle`, and other shapes. They hold geometric data and provide drawing behavior.
- The implementation dimension includes `SvgRenderer`, `RasterRenderer`, or `PdfRenderer`. Each renderer produces output using its own format or technology.

This is a Bridge problem: shape types and renderers need to vary independently. Now suppose certain documents may only be rendered by authorized users, and the rendering engine is resource-intensive and should only be created when truly needed. We need to control access to the renderer.

This is a Proxy problem. A Proxy can check permissions before calling the renderer, instantiate the real renderer on the first valid access, and log operations.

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
        +drawCircle(geometry)
        +drawRectangle(geometry)
    }
    class SvgRenderer
    class RasterRenderer
    class AuthorizedRendererProxy {
        -Renderer target
        +drawCircle(geometry)
        +drawRectangle(geometry)
    }
    Shape <|-- Circle
    Shape <|-- Rectangle
    Shape --> Renderer : Bridge holds contract
    Renderer <|.. SvgRenderer
    Renderer <|.. RasterRenderer
    Renderer <|.. AuthorizedRendererProxy
    AuthorizedRendererProxy --> Renderer : controls and delegates
```

In the diagram, `Shape` does not need to know whether it is using `SvgRenderer` directly or `AuthorizedRendererProxy`. The Proxy implements the same `Renderer` interface, then decides whether to permit and forward the call.

## 2. Roles of Bridge and Proxy When Combined

| Component | Role in Design |
|---|---|
| `Shape` | Bridge Abstraction; provides high-level API for the client. |
| `Circle`, `Rectangle` | Refined Abstraction; stores geometric data and decides which operation to invoke. |
| `Renderer` | Implementor; shared contract used by shapes. |
| `SvgRenderer`, `RasterRenderer` | Concrete Implementor; performs actual rendering. |
| `AuthorizedRendererProxy` | Another implementor, standing in front of the real renderer to control access. |
| Client | Creates shapes with the appropriate renderer or proxy. |

Proxy does not replace Bridge. Bridge still separates the two hierarchies. Proxy adds an access-control layer on the implementation side. If you remove the Proxy, Bridge still works with the real renderer. If you remove Bridge, Proxy can still protect a standalone renderer. When both are needed, Proxy is simply an object that can be passed into the abstraction through the implementor interface.

## 3. Proxy Preserves the Same Contract as the Real Object

The key requirement for a Proxy to stand in front of an implementation is that it provides the exact same interface the client uses. In the renderer example, both the real object and the Proxy implement `Renderer`.

```java
interface Renderer {
    void drawCircle(CircleGeometry circle);
    void drawRectangle(RectangleGeometry rectangle);
}
```

`Shape` depends only on `Renderer`:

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

record CircleGeometry(double centerX, double centerY, double radius) {}

final class Circle extends Shape {
    private final CircleGeometry geometry;

    Circle(Renderer renderer, double centerX, double centerY, double radius) {
        super(renderer);
        if (radius <= 0) {
            throw new IllegalArgumentException("Radius must be positive");
        }
        this.geometry = new CircleGeometry(centerX, centerY, radius);
    }

    @Override
    public void draw() {
        renderer().drawCircle(geometry);
    }
}
```

`Circle` does not know whether the renderer has been instantiated yet, whether authorization checks occur, or whether the renderer runs in the current process or on a remote server. Those details belong to the injected implementor.

## 4. Protection Proxy: Checking Permissions Before Access

A protection proxy verifies the caller's identity or permissions before forwarding an operation. In real applications, identity must come from a trusted authentication context, such as a framework-managed security context. Never trust an arbitrary `userId` sent by the client.

Example authorization and logging contracts:

```java
import java.util.Objects;
import java.util.Set;
import java.util.function.Supplier;

record RenderPrincipal(String userId, Set<String> roles) {
    RenderPrincipal {
        Objects.requireNonNull(userId);
        roles = Set.copyOf(roles);
    }
}

interface AccessPolicy {
    boolean isAllowed(RenderPrincipal principal, String operation);
}

interface AuditLog {
    void record(RenderPrincipal principal, String operation, boolean allowed);
}
```

`AccessPolicy` decides whether the user is allowed to perform the operation. `AuditLog` records both permitted and denied requests. If auditing is mandatory, an audit logging failure should fail the operation under a fail-closed policy; do not silently ignore the error and still invoke the renderer.

## 5. Virtual Proxy: Deferring Expensive Implementation Creation

The real renderer may load fonts, initialize a graphics engine, or allocate substantial memory. If the application creates the renderer eagerly whenever any shape is constructed, startup time and memory usage can grow even if many shapes are never drawn.

A Virtual Proxy holds a factory and creates the real renderer only upon the first valid call. In this example, protection and lazy initialization are combined in the same Proxy:

```java
final class AuthorizedRendererProxy implements Renderer {
    private final Supplier<? extends Renderer> rendererFactory;
    private final RenderPrincipal principal;
    private final AccessPolicy accessPolicy;
    private final AuditLog auditLog;
    private volatile Renderer target;

    AuthorizedRendererProxy(
        Supplier<? extends Renderer> rendererFactory,
        RenderPrincipal principal,
        AccessPolicy accessPolicy,
        AuditLog auditLog
    ) {
        this.rendererFactory = Objects.requireNonNull(rendererFactory);
        this.principal = Objects.requireNonNull(principal);
        this.accessPolicy = Objects.requireNonNull(accessPolicy);
        this.auditLog = Objects.requireNonNull(auditLog);
    }

    private void checkAccess(String operation) {
        boolean allowed = accessPolicy.isAllowed(principal, operation);
        auditLog.record(principal, operation, allowed);
        if (!allowed) {
            throw new SecurityException(
                "User is not allowed to perform: " + operation
            );
        }
    }

    private Renderer target() {
        Renderer current = target;
        if (current == null) {
            synchronized (this) {
                current = target;
                if (current == null) {
                    current = Objects.requireNonNull(rendererFactory.get());
                    target = current;
                }
            }
        }
        return current;
    }

    @Override
    public void drawCircle(CircleGeometry circle) {
        checkAccess("drawCircle");
        target().drawCircle(circle);
    }

    @Override
    public void drawRectangle(RectangleGeometry rectangle) {
        checkAccess("drawRectangle");
        target().drawRectangle(rectangle);
    }
}
```

The order inside each method matters:

1. The Proxy checks permissions.
2. The Proxy records the access decision.
3. Only if permitted does the Proxy obtain the real renderer. If no target exists yet, the factory is called to create it.
4. The Proxy forwards the operation to the real renderer.

Because the authorization check happens before `target()`, unauthorized users will not trigger creation of the expensive engine. The `volatile` field with the `synchronized` block ensures lazy initialization creates only one target when multiple threads call concurrently. If the factory fails, `target` remains `null` so subsequent calls can retry; the application can add a retry policy or error state if needed.

## 6. Wiring Bridge with Proxy at the Composition Root

The client creates the Proxy with the real renderer's factory, then passes the Proxy into the shape as a normal `Renderer`:

```java
final class SvgRenderer implements Renderer {
    @Override
    public void drawCircle(CircleGeometry circle) {
        System.out.printf(
            "SVG circle: center=(%.1f, %.1f), radius=%.1f%n",
            circle.centerX(), circle.centerY(), circle.radius()
        );
    }

    @Override
    public void drawRectangle(RectangleGeometry rectangle) {
        System.out.println("SVG rectangle: " + rectangle);
    }
}

public class BridgeProxyDemo {
    public static void main(String[] args) {
        RenderPrincipal principal = new RenderPrincipal(
            "designer-17", Set.of("designer")
        );

        AccessPolicy policy = (user, operation) ->
            user.roles().contains("designer");

        AuditLog audit = (user, operation, allowed) ->
            System.out.printf(
                "user=%s operation=%s allowed=%s%n",
                user.userId(), operation, allowed
            );

        Renderer protectedSvg = new AuthorizedRendererProxy(
            SvgRenderer::new,
            principal,
            policy,
            audit
        );

        Shape circle = new Circle(protectedSvg, 40, 30, 12);
        circle.draw();
    }
}
```

In this example, `Circle` is Bridge's refined abstraction, `Renderer` is the implementor, `SvgRenderer` is the concrete renderer, and `AuthorizedRendererProxy` is an implementor wrapping the real renderer. When `circle.draw()` runs, the call passes through the Proxy before reaching `SvgRenderer`.

If PDF or raster is needed, the composition root can create another Proxy with the corresponding factory. `Circle` requires no modification because it still depends on `Renderer`.

## 7. Proxy Types and Use Cases

Proxy has several variants based on the access-control goal:

| Proxy Type | Purpose | Example in a Bridge System |
|---|---|---|
| Protection Proxy | Check permissions before calling the real object. | Only authorized users may export confidential documents. |
| Virtual Proxy | Defer creating or loading an expensive object. | Initialize the PDF engine only when PDF export is actually needed. |
| Remote Proxy | Represent an object in another process or machine. | `Renderer` forwards commands to a remote rendering service. |
| Caching Proxy | Store results to avoid repeated computation or retrieval. | Cache an immutable preview of a scene keyed by content hash. |
| Logging/Auditing Proxy | Record invocations and access outcomes. | Log who exported which drawing and when. |

A single Proxy can combine multiple responsibilities, but execution order must be considered carefully. For example, authorization checks must happen before reading a cache holding sensitive data; if the cache returns data before permissions are checked, the Proxy can leak information.

Not every wrapper is a Proxy. A wrapper designed to add behaviors such as compression, encryption, or data transformation may align with Decorator or Adapter depending on its goal. Name it according to its primary responsibility and the contract it maintains.

## 8. Distinguishing Proxy from Adapter and Decorator

Proxy, Adapter, and Decorator often look structurally similar from the outside: a class holding a reference to another object and possibly delegating calls. Design intent distinguishes them.

| Pattern | Wrapper's Interface | Primary Purpose |
|---|---|---|
| Proxy | Keeps the same interface as the real object. | Controls access permissions, creation timing, location, or how the object is invoked. |
| Adapter | Provides a different interface from the adaptee. | Translates an interface so clients can use an existing object. |
| Decorator | Keeps the same interface as the component. | Adds responsibilities or behaviors before/after a call. |

In a Bridge + Proxy design, `AuthorizedRendererProxy` must implement `Renderer`, the same contract as `SvgRenderer`. If an old canvas library exposes an incompatible API, an Adapter is needed to translate the old API to `Renderer`. Proxy by itself does not resolve interface incompatibility.

## 9. Security Boundaries and Risks to Address

A Protection Proxy is only effective if every access path to the implementation goes through it. If another module holds a direct reference to `SvgRenderer` and can invoke it without going through the Proxy, the Proxy's authorization checks can be bypassed.

When using Proxy to protect resources, verify:

- **Identity source:** the principal must come from a trusted authentication context, never directly from arbitrary user-supplied input.
- **Per-operation permissions:** permission for `drawCircle` may differ from exporting PDF or reading private documents. Avoid checking only a single coarse flag if business rules require granular permissions.
- **Check timing:** if permissions can be revoked mid-session, check on every operation or use a time-bounded permission cache policy.
- **Check-and-cache ordering:** never return cached data before verifying the user is allowed to access that data.
- **Auditing:** decide whether to log both allowed and denied attempts; specify behavior when the audit system fails.
- **Error handling:** do not swallow `SecurityException`, network errors, or errors from the real renderer. Propagate errors according to the contract while preserving root causes for diagnostics.
- **Lifecycle:** if the Proxy creates and owns the target, establish resource-closing rules. If the target is shared from a container, the Proxy must not arbitrarily close a shared resource.
- **Concurrency:** lazy targets, caches, and permission states must be safe under concurrent multi-threaded access.

An application-layer Proxy does not replace service-layer or OS-level access controls when resources can be accessed directly from elsewhere. For sensitive data, the backend still needs authentication and authorization at the trust boundary.

## 10. Testing Bridge and Proxy Separately

Separating tests by responsibility makes it clear whether a bug lies in the abstraction, the renderer, or the access-control layer.

### Testing Bridge

- Use a fake `Renderer` to verify `Circle.draw()` sends the right geometry.
- Use multiple renderers to verify the same abstraction works with different concrete implementors.
- Verify adding a new renderer does not force modifications to shape classes.

### Testing Proxy

- Authorized user: Proxy logs the audit entry and forwards the call exactly once to the target.
- Denied user: Proxy throws an exception and does not instantiate the target when using lazy initialization.
- Factory failure: Proxy does not cache an invalid target and reports the error clearly.
- Concurrent calls from multiple threads: factory creates only one target if the design requires sharing one instance.
- Audit failure: behavior matches the documented fail-closed or best-effort policy.
- Revoked permissions: subsequent operations are denied according to the authorization policy.

### Integration Testing

Create a shape with a Proxy wrapping a real or fake renderer. Verify the order: authorization, audit logging, target instantiation (if needed), and only then invoking the renderer method. Test with both SVG and raster renderers to ensure the Proxy still satisfies the same Bridge contract.

## 11. Common Design Mistakes

- **Proxy changes the interface:** if the wrapper renames methods or transforms data structures because the client expects a different API, it is acting as an Adapter.
- **Proxy does not control all access paths:** other clients can invoke the target directly and bypass policies.
- **Instantiating the target before checking permissions:** unauthorized callers can still trigger loading expensive resources.
- **Checking permissions once and caching too long:** permissions are revoked, yet the Proxy keeps allowing access.
- **Writing audit logs after returning sensitive data:** if auditing is mandatory, this ordering can violate policy.
- **Proxy contains shape business logic:** computing radii or deciding which shape to draw belongs to the abstraction, not the Proxy.
- **Proxy becomes a standalone implementor needing no target:** if the class does all the work without controlling or representing another object, it may simply be a concrete implementor.
- **Failing to define target ownership:** a Proxy closing a shared renderer can break other clients.

## 12. Process for Designing Bridge with Proxy

When requirements call for both multiple abstraction/implementation types and access control, proceed in order:

1. Identify the two dimensions of variation and why they must vary independently.
2. Define the implementor interface around the operations the abstraction actually needs.
3. Build direct concrete implementors for each technology.
4. Identify the access-control concern: authorization, lazy initialization, remote access, caching, or auditing.
5. Create a Proxy implementing the same implementor interface and holding a reference or factory for the real target.
6. Place access policies, identity, and auditing in explicit dependencies; avoid hard-coding users or permissions inside renderers.
7. Wire the abstraction with the Proxy at the composition root or dependency injection container.
8. Ensure clients cannot bypass the Proxy if the Proxy is a mandatory security boundary.
9. Test Bridge, Proxy, and key combinations separately; verify lifecycle and concurrency.

## 13. Self-Check

**Scenario A:** A `Circle` holds a `Renderer`; the renderer can be SVG or raster. Which pattern is responsible for this?

**Suggested Answer:** Bridge. It separates the shape type from the rendering mechanism so the two dimensions can vary independently.

**Scenario B:** Only users with the `designer` role may call `drawCircle`. A class implements `Renderer`, checks permissions, and forwards calls to `SvgRenderer`. Which pattern is responsible for this?

**Suggested Answer:** Protection Proxy. It preserves the same `Renderer` interface and controls access to the real object.

**Scenario C:** A PDF engine is very heavy and only needs to be instantiated when the user exports a document for the first time. Can Proxy be combined with Bridge?

**Suggested Answer:** Yes. A Virtual Proxy implements `Renderer`, holds a factory, and instantiates the PDF engine on the first valid call. Shape continues using the same Bridge interface.

**Scenario D:** A legacy drawing library has `drawEllipse(left, top, width, height)`, whereas `Renderer` requires `drawCircle(centerX, centerY, radius)`. Can Proxy solve this?

**Suggested Answer:** The primary issue is an incompatible interface, so Adapter is appropriate to translate the call. That Adapter can become a Bridge concrete implementor. Proxy is only needed in addition if access control or lifecycle management is also required.

**Scenario E:** The Proxy checks permissions when constructing the shape, but a user's permissions may be revoked while the application is still running. What needs to be considered?

**Suggested Answer:** Check permissions at access time according to security policy, or use a time-bounded permission cache with an explicit revocation mechanism. Checking once at object creation time is insufficient if permissions can change.

Bridge and Proxy collaborate effectively when each pattern keeps its proper responsibility: Bridge organizes two dimensions of variation; Proxy controls how an implementor is accessed through the same contract. When clients only know that interface, authorization checks, lazy initialization, or remote access can be added without leaking those details into the abstraction.
