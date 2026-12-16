# Integrating Dependency Injection Without Coupling Bridge to a Framework

Bridge requires an Implementor object to be passed into an Abstraction to delegate work. Java can achieve this with pure constructor injection; as applications grow, a dependency injection (DI) container such as Spring can create and wire objects automatically. Good integration keeps `Abstraction` and `Implementor` as plain Java code, while annotations, configuration, and framework APIs live in the composition root or configuration classes.

The examples in this lesson use `Shape` and `Renderer`. `Shape` holds a reference to the `Renderer` interface; `Circle` is a RefinedAbstraction; `VectorRenderer` and `RasterRenderer` are two ConcreteImplementors. DI configuration selects a renderer and passes it into the shape's constructor. As a result, backends can be swapped via configuration or deployment environment without pulling Spring into the Bridge classes.

## 1. Distinguishing Bridge from Dependency Injection

Bridge and DI complement each other, yet solve two different problems:

- **Bridge** organizes two independent dimensions of variation: high-level behavior and underlying execution. It defines that the Abstraction holds an Implementor and delegates through a contract.
- **Dependency injection** supplies dependencies to a class from the outside. It decides who creates objects, which implementation is chosen, and how the object graph is assembled.
- **DI framework** automates object creation, configuration, and lifecycle management. It is an assembly tool, not a mandatory component of the Bridge pattern.

Therefore, Bridge still works without a framework. A DI container only replaces manual instantiation when the system needs to manage many objects, multiple configurations, or complex lifecycles.

| Component | Responsibility in the example |
|---|---|
| `Shape` | Abstraction, holds a `Renderer` reference |
| `Circle` | RefinedAbstraction, holds geometry data and calls the renderer |
| `Renderer` | Implementor, contract for drawing operations |
| `VectorRenderer`, `RasterRenderer` | ConcreteImplementor, specific ways to perform drawing |
| Composition root / DI configuration | Selects the renderer and passes it into the constructor |

## 2. Keeping the Bridge Pure Java

Core classes only need to know interfaces and business data. They do not need to import framework annotations, containers, contexts, or configuration APIs.

```java
import java.util.Objects;

interface Renderer {
    void drawCircle(double centerX, double centerY, double radius);
}

abstract class Shape {
    private final Renderer renderer;

    protected Shape(Renderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected final Renderer renderer() {
        return renderer;
    }

    public abstract void draw();
}

final class Circle extends Shape {
    private final double centerX;
    private final double centerY;
    private final double radius;

    Circle(Renderer renderer, double centerX, double centerY, double radius) {
        super(renderer);
        if (!Double.isFinite(radius) || radius <= 0) {
            throw new IllegalArgumentException("Radius must be positive and finite");
        }
        this.centerX = centerX;
        this.centerY = centerY;
        this.radius = radius;
    }

    @Override
    public void draw() {
        renderer().drawCircle(centerX, centerY, radius);
    }
}
```

`Shape` depends on `Renderer` through its constructor and an interface-typed field. `Circle` does not know which concrete renderer was chosen. Parameter validation and `draw()` behavior belong to the Java domain model; they do not need a framework to operate.

The two implementations can also be plain Java classes:

```java
final class VectorRenderer implements Renderer {
    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        System.out.printf("Vector circle at (%.1f, %.1f), r=%.1f%n",
                centerX, centerY, radius);
    }
}

final class RasterRenderer implements Renderer {
    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        System.out.printf("Rasterize circle at (%.1f, %.1f), r=%.1f%n",
                centerX, centerY, radius);
    }
}
```

In a real graphics application, renderers might invoke vector or raster libraries. Library details live inside the ConcreteImplementors. There is no need to add Spring annotations to `Renderer`, `Shape`, `Circle`, or the implementation classes just so the container can instantiate them.

## 3. Manual Wiring Before Introducing a Container

Constructor injection does not mean Spring. Passing dependencies via a constructor is already dependency injection, even when the client instantiates the objects directly.

```java
public class GraphicsApplication {
    public static void main(String[] args) {
        Renderer renderer = new VectorRenderer();
        Shape preview = new Circle(renderer, 50, 50, 20);

        preview.draw();
    }
}
```

This is a minimal composition root: the application creates an implementation and passes it into the abstraction. This approach fits when the object graph is small, configuration is simple, and no container lifecycle management is required. When there are multiple implementations, runtime environments, or nested dependencies, wiring can be moved into a DI framework while keeping `Shape`'s constructor unchanged.

## 4. Using Spring Configuration as the Composition Root

Spring can create the ConcreteImplementors and select an active renderer. Place this configuration in the application startup package or a configuration module, where depending on Spring and concrete implementations is permitted.

Example configuration using `graphics.renderer` to choose `vector` or `raster`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
class GraphicsConfiguration {

    @Bean(name = "activeRenderer")
    @Primary
    Renderer activeRenderer(
            @Value("${graphics.renderer:vector}") String rendererKind) {
        if ("vector".equalsIgnoreCase(rendererKind)) {
            return new VectorRenderer();
        }
        if ("raster".equalsIgnoreCase(rendererKind)) {
            return new RasterRenderer();
        }
        throw new IllegalArgumentException(
                "Unsupported graphics.renderer: " + rendererKind);
    }

    @Bean
    Shape previewShape(@Qualifier("activeRenderer") Renderer renderer) {
        return new Circle(renderer, 50, 50, 20);
    }
}
```

Set the value in application configuration:

```properties
graphics.renderer=vector
```

Change it to `raster` so the container creates `previewShape` with `RasterRenderer`. `Shape` and `Circle` remain unchanged because they only accept `Renderer`. `@Qualifier` identifies which bean is passed into `previewShape`; it is useful when the context contains multiple beans implementing the same interface. `@Primary` marks the active bean as the default choice for `Renderer` injection points that do not specify a qualifier.

In the example, `activeRenderer` is the bean coordinating selection between the two implementations. This keeps selection rules centralized at the composition root. If the number of backends grows significantly, the `if` branches can be replaced with a registry or dedicated factory in the configuration layer. Do not move backend selection branches into `Shape` or `Circle`.

## 5. Dependency Direction Diagram When Using a DI Framework

The DI configuration knows both the abstraction and concrete implementations in order to wire them. The core Bridge classes know only the `Renderer` interface and the Java types of the design domain.

```mermaid
flowchart TD
    Client --> Shape
    Shape --> Renderer
    Circle -- extends --> Shape
    VectorRenderer -- implements --> Renderer
    RasterRenderer -- implements --> Renderer
    SpringConfig --> Shape
    SpringConfig --> VectorRenderer
    SpringConfig --> RasterRenderer
    SpringConfig --> SpringContainer
```

Reading the diagram by layers:

- `Shape` calls through `Renderer`; it does not call the Spring container.
- `VectorRenderer` and `RasterRenderer` implement the `Renderer` interface.
- `SpringConfig` chooses the implementation and constructs `Shape` via its constructor.
- The Spring container invokes `@Bean` methods and manages the declared beans.

What must be preserved is that domain/core dependencies do not point toward the framework. The configuration module may depend on domain and infrastructure because its responsibility is wiring them together.

## 6. Selecting Implementations by Environment or Configuration

There are multiple ways to select a ConcreteImplementor. Choose the approach that fits the scale of configuration and how the application is deployed.

| Selection approach | Appropriate when | Notes |
|---|---|---|
| Property such as `graphics.renderer` | An application only needs one active renderer at a time | Validate the configuration value at startup |
| `@Qualifier` | Multiple beans share an interface and a wiring point needs a specific bean | Keep qualifier names in configuration or application adapter layers |
| `@Primary` | One default implementation serves most injection points | Use a qualifier when a non-default choice is needed |
| `@Profile` | Bean sets differ by deployment environment | Do not turn profiles into business logic |
| Factory / registry | Selection depends on request type or multiple runtime criteria | Place the factory in the orchestration layer, not inside the Abstraction |

For example, with profiles, separate configurations can be declared for test and production environments. However, a profile is a context-initialization choice; it does not automatically swap a dependency already held inside an instantiated object. If an implementation must be changed on a running object, design an explicit runtime replacement mechanism and account for state, synchronization, resources, and consistency.

For applications that need to handle multiple renderers in the same process, inject a `Map<String, Renderer>` registry or a factory taking the output type. The registry/factory should translate configuration keys into an implementation choice once in the orchestration layer. `Shape` still receives a specific `Renderer` via its constructor.

## 7. Managing Bean Lifecycles and Resources

A DI container does not only instantiate objects—it can also manage their lifecycles. Choose bean scopes based on the state and resources owned by each ConcreteImplementor.

- Stateless renderers or ones safe to share can typically use singleton beans.
- Renderers holding dedicated canvases, documents, buffers, or sessions need a scope matching those resources.
- Renderers opening files, connections, or native handles must have clear closing rules. If the container manages bean destruction, declare destruction callbacks or closing interfaces supported by the framework.
- Do not assume every implementation is thread-safe merely because Spring creates it as a singleton.

For example, a `VectorRenderer` emitting independent commands may hold no per-shape state. A `RasterRenderer` tied to a specific pixel buffer may require one instance per canvas. If a stateful singleton is injected into multiple `Shape` instances, drawing data from different sessions may mix together. Decide scope based on resource ownership and concurrent usage.

## 8. Testing Without Starting Spring

Because `Shape` does not depend on the container, it can be tested by creating a fake renderer and passing it directly through the constructor:

```java
final class RecordingRenderer implements Renderer {
    private double lastRadius;
    private boolean called;

    @Override
    public void drawCircle(double centerX, double centerY, double radius) {
        lastRadius = radius;
        called = true;
    }

    boolean called() {
        return called;
    }

    double lastRadius() {
        return lastRadius;
    }
}

// In a unit test:
RecordingRenderer fake = new RecordingRenderer();
Shape circle = new Circle(fake, 10, 10, 5);
circle.draw();

if (!fake.called() || fake.lastRadius() != 5) {
    throw new AssertionError("Circle did not delegate correctly");
}
```

This unit test verifies Bridge behavior without creating a Spring context. Test the DI configuration separately to verify that the `vector` property selects the right bean, the `raster` property selects the right bean, and invalid values cause the application to fail clearly at startup. That way, logic bugs and wiring bugs are caught at the right layer.

## 9. Integration Practices That Couple Bridge to a Framework

| Practice | Problem | How to reorganize |
|---|---|---|
| Putting `@Autowired` or `@Component` directly on all domain classes | The Bridge model depends on annotations and component scanning | Keep the domain pure Java; declare beans in configuration |
| `Shape` calls `ApplicationContext.getBean()` | The Abstraction becomes a service locator and knows the container | Pass `Renderer` through the constructor |
| Constructor accepts concrete `VectorRenderer` | Hard to swap implementations and test with fakes | Accept the `Renderer` interface |
| `Circle` reads environment properties itself | Domain logic knows deployment configuration | Read properties in configuration and pass the chosen bean |
| ConcreteImplementor calls back into Spring to fetch `Shape` | Creates circular dependencies and inverts architecture | Pass required data via contracts or neutral callbacks |
| Using singleton for a renderer with per-canvas state | State can mix across sessions | Choose scope or factory according to resource lifecycle |

Annotations are not always wrong. For a small application, putting `@Component` on an infrastructure adapter can be a pragmatic choice. What to avoid is letting the framework become a contract the domain is forced to understand. If you want the domain to run standalone, keep core classes plain Java and place integration at the application boundary.

## 10. Steps for Integrating DI with Bridge

1. **Define the Implementor interface.** Declare only the operations the Abstraction needs; do not put container APIs into the contract.
2. **Write the Abstraction with constructor injection.** Type dependencies as interfaces and validate required values.
3. **Implement ConcreteImplementors independently.** Do not require these classes to extend framework base classes without a clear technical reason.
4. **Choose the wiring point.** Place bean definitions, properties, qualifiers, profiles, or factories in the composition root.
5. **Choose scopes based on lifecycle.** Decide whether a renderer can be shared or needs an instance bound to each resource.
6. **Validate selection at startup.** Fail early if a bean is missing, ambiguous, or a property is invalid.
7. **Separate unit tests and wiring tests.** Unit tests pass fakes through constructors; wiring tests confirm the container builds the expected object graph.

## 11. Review Checklist

- [ ] The Abstraction holds a reference to the Implementor interface, not a concrete class or container.
- [ ] Constructor injection works independently of any framework.
- [ ] Core Bridge classes do not import DI framework annotations or APIs.
- [ ] ConcreteImplementors do not invoke a service locator or fetch beans from the container.
- [ ] The composition root is responsible for selecting and wiring implementations.
- [ ] `@Qualifier`, `@Primary`, properties, or profiles are used consistently when multiple beans exist.
- [ ] Bean scopes and lifecycles match state, resources, and concurrency requirements.
- [ ] Unit tests can run without starting the DI container.
- [ ] Wiring tests verify that the expected implementation is injected according to configuration.

A DI framework helps manage the creation and replacement of ConcreteImplementors at application scale. Bridge is still defined by the Implementor contract and composition in the Abstraction. By placing configuration in the composition root and keeping core classes pure Java, you can use a container to wire the object graph without locking the Bridge design to a specific framework.
