# Explicit Registration vs. Automatic Discovery

In Java, **Dependency Injection (DI)** lets an object receive the collaborators it needs from outside, rather than creating or looking them up itself. As an application grows, writing every `new` call and passing arguments at the **composition root** becomes lengthy. A **DI container** helps build and manage part of the object graph based on configuration. Two common ways to bring components into a container are **explicit registration** and **automatic discovery**.

The key difference is: **how does the container know which implementations are available and which implementation it must select?** The same `OrderService` receives `ReceiptSender` through its constructor, yet container configuration can produce different graphs, or fail at startup if multiple matching implementations exist.

This lesson is part of the **DI Containers** chapter of the **DEPENDENCY_INJECTION** module. We will move from plain Java, simulate component registration and discovery, and then relate to real DI containers. The focus remains on **constructor injection**, **composition root**, dependency contracts, scopes, lifecycles, and testing before relying on a framework.

## 1. What Does a Container Assist With?

A DI container typically handles several of the following tasks, depending on the framework and configuration:

1. **Knowing available components**: an interface or class is bound to an implementation, factory, or instance.
2. **Resolving dependencies**: finding the component that matches a constructor or factory method requirement.
3. **Assembling the object graph**: creating dependencies first and passing them into consumers, even across multiple levels.
4. **Managing scopes**: determining within what boundary an instance is shared, or creating a new one each time it is requested.
5. **Managing lifecycles**: performing initialization and resource cleanup according to the container's mechanism/contract.
6. **Detecting configuration errors**: missing bindings, ambiguous multiple candidates, circular dependencies, or initialization failures; detection timing depends on the container and eager/lazy creation policies.

Not every container supports all six tasks or performs them in the same way. **DI does not require a container**: the plain Java snippet below is already constructor injection:

```java
ReceiptSender sender = new ConsoleReceiptSender();
OrderService service = new OrderService(sender);
```

When using a container, the two decisions still exist: **choosing `ConsoleReceiptSender`** and **supplying it to `OrderService`**. The container merely executes those decisions from declarations, metadata, or configured rules.

### 1.1. Two Graphs to Distinguish

```mermaid
flowchart LR
    Order["OrderService<br/>business type"]
    Port["ReceiptSender<br/>interface"]
    Console["ConsoleReceiptSender<br/>implementation"]
    Email["SimulatedEmailReceiptSender<br/>implementation"]

    Order -->|"constructor requires"| Port
    Console -.->|"implements"| Port
    Email -.->|"implements"| Port
```

The diagram above only shows **type relationships**. It does not answer:

- Does the application choose `ConsoleReceiptSender` or `SimulatedEmailReceiptSender`?
- Is one shared instance created or a new one per request?
- If both are discovered, which implementation does the constructor receive?
- Which instance owns resources and who will close them?

That is the responsibility of **configuration and the object graph assembly process**.

## 2. What Is Explicit Registration?

**Explicit registration** is when bootstrap code or container configuration directly declares a binding, for example:

```java
// Illustrating the idea of a simple registry:
container.register(
    ReceiptSender.class,
    "primary",
    ConsoleReceiptSender::new
);
```

Meaning: when the wiring layer requests `ReceiptSender` with the name `primary`, use the provider `ConsoleReceiptSender::new`. The configuration explicitly specifies the **contract**, the **identifier name**, and **how to create the implementation**.

Common forms of explicit registration include:

- Writing `new` and constructor injection directly at the composition root when not using a container.
- Calling the container's registration API, such as `register` or `bind`.
- Declaring factory methods that construct objects in configuration code.
- Placing interface → implementation mappings in a container configuration file.

"Explicit" does not mean there must be a single file. The main idea is that **binding decisions are declared clearly and intentionally by the designer**.

### Strengths

- You can locate directly where the system decides which implementation to choose.
- Important changes such as swapping a payment gateway, database, or infrastructure client are easy to review.
- You can construct objects requiring special parameters, complex factories, secrets/configuration, or resources that must be closed.
- Components with initialization side effects are controlled at bootstrap.
- Does not depend on whether a package lies within a scan scope or whether annotations are retained at runtime.

### Considerations

- Many dependencies and bindings can make bootstrap lengthy.
- When adding a new component, you must remember to register it.
- If configuration logic becomes scattered or hidden behind many helpers, explicitness diminishes.

## 3. What Is Automatic Discovery?

**Automatic discovery** is when a framework finds candidates based on a convention or metadata and places them into the registry. For instance, a framework may scan packages for classes marked with an annotation:

```java
// Notation simulating a framework annotation:
@Component
class ConsoleReceiptSender implements ReceiptSender {
    // ...
}
```

*`@Component` in the illustrative snippet is a common concept in frameworks with component scanning. It is not a standard Java SE annotation and this snippet does not run standalone.*

A system may perform discovery via:

- **Classpath/package scanning** combined with annotations.
- **Metadata indexes** generated at build time.
- **Code generation** or compile-time annotation processing.
- **Provider discovery mechanisms** based on service configuration files, such as `ServiceLoader` in Java.
- A **list of candidates** prepared externally whose metadata the container then inspects.

These approaches differ in cost, execution phase, reflection usage, and how they handle Java modules. Do not assume every framework "scans the entire classpath at runtime."

**Discovering candidates does not mean uniquely selecting a single dependency.** If two beans both implement `ReceiptSender`, the container still needs a selection policy: qualifiers, names, priority, conditional configuration, or reporting an ambiguity error.

### General Flow

```mermaid
flowchart TD
    Classes["Discoverable classes / metadata"]
    Scan["Scan, read index, or inspect metadata"]
    Candidates["Candidate set"]
    Validate["Check validity and binding conflicts"]
    Registry["Container registry"]
    Need["Constructor needs ReceiptSender"]
    Choice["Resolve by type + qualifier + scope"]
    Instance["Created/provided instance"]

    Classes --> Scan --> Candidates --> Validate --> Registry
    Need --> Choice
    Registry --> Choice --> Instance
```

If a class is not scanned, an annotation is ignored, or an index omits it, that class may **not be registered**, even though the program contains valid interface implementation code.

## 4. Direct Comparison of the Two Registration Approaches

| Criterion | Explicit Registration | Automatic Discovery |
| --- | --- | --- |
| **Source of decision** | Explicitly declared binding code/configuration | Conventions, annotations, indexes, or candidate metadata |
| **Adding a component** | Usually requires adding a registration line | May only require placing the component in the right location with metadata |
| **Choosing an implementation** | Easily visible at the binding site | May require checking qualifiers, priorities, and conditions |
| **Risk of missing component** | Forgetting to register | Outside scan scope, missing annotation/index, excluded by condition |
| **Risk of conflict** | Duplicate key registration | Multiple candidates for the same requirement |
| **Reviewability** | Easy to trace from the composition root | Requires understanding bean lookup and selection rules |
| **Building special objects** | Convenient when a factory or specific configuration is needed | May require supplemental declarations/factories |
| **Impact when adding libraries** | Registered only if declared | Some systems may automatically detect additional components |
| **Scope and lifecycle control** | Defined by declared binding/owner | Defined by metadata and container rules |
| **Error detection timing** | Can be checked at bootstrap | May occur at scan, bootstrap, or first use, depending on container |

The two approaches **are not mutually exclusive**. An application can scan simple services while still explicitly registering infrastructure adapters needing configuration, instances created outside the container, or beans with multiple implementations.

## 5. Plain Java Example: A Small Registry and Metadata-Based Discovery

The following example simulates two steps of a DI container: **registering bindings** and **finding candidates via annotations**. It has only one port, `ReceiptSender`; it intentionally avoids building a complete framework.

We will run two configurations:

1. **EXPLICIT:** the composition root registers `ReceiptSender → ConsoleReceiptSender` with qualifier `main`.
2. **DISCOVERED:** a list of classes is passed to the discoverer; annotations indicate `console` and `email` as two distinct bindings, and then the composition root requests `email`.

The example uses JDK 11 or higher, with no external libraries. Create the file `DiContainerRegistrationDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

public class DiContainerRegistrationDemo {

    // Contract required by business logic.
    interface ReceiptSender {
        String send(String orderId);
    }

    // Simulated metadata specifically for this lesson.
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @interface ComponentBinding {
        Class<?> port();
        String qualifier();
    }

    @ComponentBinding(
            port = ReceiptSender.class,
            qualifier = "console")
    public static final class ConsoleReceiptSender
            implements ReceiptSender {

        public ConsoleReceiptSender() {
        }

        @Override
        public String send(String orderId) {
            return "CONSOLE:" + orderId;
        }
    }

    // Simulated adapter; does not connect to real email.
    @ComponentBinding(
            port = ReceiptSender.class,
            qualifier = "email")
    public static final class SimulatedEmailReceiptSender
            implements ReceiptSender {

        public SimulatedEmailReceiptSender() {
        }

        @Override
        public String send(String orderId) {
            return "SIMULATED_EMAIL:" + orderId;
        }
    }

    static final class OrderService {
        private final ReceiptSender sender;

        OrderService(ReceiptSender sender) {
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        String confirm(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Invalid orderId");
            }
            return sender.send(orderId);
        }
    }

    // Binding identifier containing both type and qualifier.
    static final class Key {
        final Class<?> port;
        final String qualifier;

        Key(Class<?> port, String qualifier) {
            this.port = Objects.requireNonNull(port, "port");
            this.qualifier =
                    Objects.requireNonNull(qualifier, "qualifier");
        }

        @Override
        public boolean equals(Object other) {
            if (!(other instanceof Key)) {
                return false;
            }
            Key that = (Key) other;
            return port.equals(that.port)
                    && qualifier.equals(that.qualifier);
        }

        @Override
        public int hashCode() {
            return Objects.hash(port, qualifier);
        }
    }

    // Minimal registry: each resolve() calls supplier once.
    static final class MiniContainer {
        private final Map<Key, Supplier<?>> bindings = new HashMap<>();

        <T> void register(
                Class<T> port,
                String qualifier,
                Supplier<? extends T> supplier) {

            Objects.requireNonNull(supplier, "supplier");
            Key key = new Key(port, qualifier);

            if (bindings.putIfAbsent(key, supplier) != null) {
                throw new IllegalStateException(
                        "Duplicate binding: "
                                + port.getSimpleName() + "/" + qualifier);
            }
        }

        <T> T resolve(Class<T> port, String qualifier) {
            Supplier<?> supplier = bindings.get(new Key(port, qualifier));

            if (supplier == null) {
                throw new IllegalStateException(
                        "Missing binding: "
                                + port.getSimpleName() + "/" + qualifier);
            }

            Object value = Objects.requireNonNull(
                    supplier.get(), "Supplier returned null");
            return port.cast(value);
        }
    }

    // Example limitation: inspects only the passed classes,
    // does not perform classpath scanning.
    static void discover(
            MiniContainer container, Class<?>... candidates) {

        for (Class<?> candidate : candidates) {
            ComponentBinding binding =
                    candidate.getAnnotation(ComponentBinding.class);

            if (binding == null) {
                continue;
            }

            if (binding.port() != ReceiptSender.class
                    || !ReceiptSender.class.isAssignableFrom(candidate)) {
                throw new IllegalArgumentException(
                        "Invalid port binding: " + candidate.getName());
            }

            // Sample program only supports a public no-arg constructor.
            try {
                candidate.getConstructor();
            } catch (NoSuchMethodException error) {
                throw new IllegalArgumentException(
                        "No public no-arg constructor: "
                                + candidate.getName(),
                        error);
            }

            container.register(
                    ReceiptSender.class,
                    binding.qualifier(),
                    () -> instantiate(candidate));
        }
    }

    private static ReceiptSender instantiate(Class<?> candidate) {
        try {
            Object result = candidate.getConstructor().newInstance();
            return ReceiptSender.class.cast(result);
        } catch (ReflectiveOperationException error) {
            throw new IllegalStateException(
                    "Cannot create: " + candidate.getName(), error);
        }
    }

    public static void main(String[] args) {
        // A. Explicit registration at the composition root.
        MiniContainer explicit = new MiniContainer();
        explicit.register(
                ReceiptSender.class,
                "main",
                ConsoleReceiptSender::new);

        OrderService first = new OrderService(
                explicit.resolve(ReceiptSender.class, "main"));
        System.out.println("EXPLICIT: " + first.confirm("O-101"));

        // B. Discovery via annotation from a provided list of candidates.
        MiniContainer discovered = new MiniContainer();
        discover(
                discovered,
                ConsoleReceiptSender.class,
                SimulatedEmailReceiptSender.class);

        OrderService second = new OrderService(
                discovered.resolve(ReceiptSender.class, "email"));
        System.out.println("DISCOVERED: " + second.confirm("O-102"));
    }
}
```

Run:

```bash
javac DiContainerRegistrationDemo.java
java DiContainerRegistrationDemo
```

Expected output:

```text
EXPLICIT: CONSOLE:O-101
DISCOVERED: SIMULATED_EMAIL:O-102
```

### 5.1. Which Part Does the Container Automate?

In **EXPLICIT**, the root author actively declares:

```java
explicit.register(
        ReceiptSender.class,
        "main",
        ConsoleReceiptSender::new);
```

In **DISCOVERED**, the root only supplies the candidate class list:

```java
discover(
        discovered,
        ConsoleReceiptSender.class,
        SimulatedEmailReceiptSender.class);
```

The discoverer reads `@ComponentBinding` and registers two bindings by qualifier. Because `qualifier = "email"` exists, the call `resolve(ReceiptSender.class, "email")` selects the simulated email implementation.

**This is a constrained discovery model**, not classpath scanning. Candidate classes are supplied explicitly, so this example itself does not automatically search all classes in a package. Real frameworks can build candidate lists from scan regions, indexes, modules, or build-time generated code.

### 5.2. Constructor Injection Remains the Same

Both constructions of the service use:

```java
new OrderService(sender)
```

`OrderService` does not read annotations, call the registry, check qualifiers, or know about `ConsoleReceiptSender` or `SimulatedEmailReceiptSender`. **The decision of which implementation to pick stays outside the service.** What changed is how the wiring component finds the `sender` instance.

Note: `MiniContainer` in the example only stores **suppliers** and executes `resolve`; it **does not inspect `OrderService`'s constructor itself**, does not assemble the whole graph, and does not manage scopes or clean up resources. This scope is intentional to illustrate the difference in registration.

### 5.3. Does Every `resolve()` Create the Same Instance?

In `MiniContainer`, each `resolve` calls `supplier.get()`. With the binding:

```java
explicit.register(
        ReceiptSender.class,
        "main",
        ConsoleReceiptSender::new);
```

each successful `resolve` creates a new `ConsoleReceiptSender`. However, you can register an existing instance:

```java
ReceiptSender shared = new ConsoleReceiptSender();

explicit.register(
        ReceiptSender.class,
        "shared",
        () -> shared);
```

Now multiple calls to `resolve(..., "shared")` return **the same object**. **How a component is registered** (explicitly or via discovery) does not itself determine **scope**. Scope belongs to the provider/binding contract and container policy.

## 6. Testing Bindings in Plain Java

If you only run the application's happy path, you may miss errors such as missing declarations, duplicate keys, mistyped annotations, or bindings creating the wrong objects. Create `DiContainerRegistrationTest.java` in the same directory as the main example:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class DiContainerRegistrationTest {

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectConfigurationError(Runnable operation) {
        try {
            operation.run();
            throw new AssertionError("Expected configuration error");
        } catch (IllegalStateException expected) {
            // Registry detected missing or duplicate binding.
        }
    }

    public static void main(String[] args) {
        // 1. Explicit binding: lazy, creation count, and identity.
        var counter = new AtomicInteger();
        var explicit = new DiContainerRegistrationDemo.MiniContainer();

        explicit.register(
                DiContainerRegistrationDemo.ReceiptSender.class,
                "counted",
                () -> {
                    counter.incrementAndGet();
                    return new DiContainerRegistrationDemo.ConsoleReceiptSender();
                });

        check(counter.get() == 0, "Not lazy");

        var first = explicit.resolve(
                DiContainerRegistrationDemo.ReceiptSender.class,
                "counted");
        var second = explicit.resolve(
                DiContainerRegistrationDemo.ReceiptSender.class,
                "counted");

        check(counter.get() == 2, "Expected two creations");
        check(first != second, "Supplier should create new instances");

        // 2. Two resolutions can return the same instance if registered that way.
        var shared = new DiContainerRegistrationDemo.ConsoleReceiptSender();
        explicit.register(
                DiContainerRegistrationDemo.ReceiptSender.class,
                "shared",
                () -> shared);

        check(explicit.resolve(
                        DiContainerRegistrationDemo.ReceiptSender.class,
                        "shared")
                == explicit.resolve(
                        DiContainerRegistrationDemo.ReceiptSender.class,
                        "shared"),
                "Expected same shared instance");

        // 3. Discovery from two classes with different metadata and qualifiers.
        var discovered = new DiContainerRegistrationDemo.MiniContainer();
        DiContainerRegistrationDemo.discover(
                discovered,
                DiContainerRegistrationDemo.ConsoleReceiptSender.class,
                DiContainerRegistrationDemo.SimulatedEmailReceiptSender.class);

        var service = new DiContainerRegistrationDemo.OrderService(
                discovered.resolve(
                        DiContainerRegistrationDemo.ReceiptSender.class,
                        "email"));
        check("SIMULATED_EMAIL:O-777".equals(service.confirm("O-777")),
                "Wrong implementation selected");

        // 4. Missing binding must fail clearly.
        expectConfigurationError(() -> discovered.resolve(
                DiContainerRegistrationDemo.ReceiptSender.class,
                "unknown"));

        // 5. Duplicate binding key must fail instead of silently overwriting.
        var duplicate = new DiContainerRegistrationDemo.MiniContainer();
        expectConfigurationError(() ->
                DiContainerRegistrationDemo.discover(
                        duplicate,
                        DiContainerRegistrationDemo.ConsoleReceiptSender.class,
                        DiContainerRegistrationDemo.ConsoleReceiptSender.class));

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac DiContainerRegistrationDemo.java DiContainerRegistrationTest.java
java DiContainerRegistrationTest
```

Expected output: `PASS`.

This test cleanly separates four things: **a binding is registered**, **an implementation is chosen**, **whether an instance is reused**, and **configuration errors are detected**. In a real system, add startup tests with the actual application configuration and contract tests for critical adapters.

## 7. Common Pitfalls with Automatic Discovery

### 7.1. No Candidates Found

For example, `OrderService` needs `ReceiptSender`, yet the implementation class sits outside the scanned package, lacks the annotation, or was excluded by conditional configuration.

The outcome depends on the container: it may fail while building the graph, at bootstrap, or only upon first dependency resolution due to lazy creation. **No bean found** does not mean **no implementation class exists in the source code**; it means the current container has no matching binding in the active configuration and scope.

To fix this, inspect the list of registered candidates, scanning scope, configuration conditions, and required qualifiers, then verify bootstrap.

### 7.2. Multiple Matching Candidates

If both adapters are registered under `ReceiptSender` while a constructor only asks for `ReceiptSender`, the container needs a selection rule. Some containers report ambiguity; some support default/primary, bean names, or qualifiers.

In our example, qualifiers separate the two bindings:

```text
ReceiptSender / console -> ConsoleReceiptSender
ReceiptSender / email   -> SimulatedEmailReceiptSender
```

If a container picks a "first candidate" without an explicit contract, behavior can change when scan order or classpath changes. Declare an explicit selection mechanism for dependencies where the wrong implementation carries significant consequences.

### 7.3. Duplicate Bindings

If two candidates register under the same key, a container may reject it, allow overriding, or apply precedence rules depending on configuration. This lesson's `MiniContainer` **intentionally rejects duplicates** to catch mistakes early. That is a choice made by the example, not a universal rule across all frameworks.

### 7.4. Valid Metadata but Unable to Instantiate

A component may be discovered yet lack a suitable constructor, have an unregistered dependency, or throw an exception during construction. Discovering a type is only the first step; the container still has to **construct the instance** and supply all collaborators.

In the example, the discoverer only supports a `public` no-arg constructor; therefore it rejects components that fail that check. Real containers typically support **multi-parameter constructor injection**, factory methods, or providers. Exact support depends on the framework.

### 7.5. Classpath Changes Alter Scan Results

When adding libraries, renaming packages, or updating indexes, the set of discovered candidates can change without any direct edit to the composition root. Test bootstrap configuration in the test pipeline, especially when multiple profiles or environments exist.

## 8. Configuration and Conditional Implementation Selection

A real application typically has environments like local, test, and production. For instance, local uses a simulated notification adapter, while production uses an adapter integrated with the live system.

With **explicit registration**, the root can select from configuration:

```java
// Illustrative code: AppConfig and RealEmailSender are not defined.
ReceiptSender sender;

if (config.isLocal()) {
    sender = new ConsoleReceiptSender();
} else {
    sender = new RealEmailSender(config.emailSettings());
}

OrderService service = new OrderService(sender);
```

With **automatic discovery**, a framework may support conditional registration by profile, configuration, or environment. However, you must understand clearly what condition activates each component and how conflicts are resolved if multiple conditions hold simultaneously.

Do not let `OrderService` read profiles itself and call `new RealEmailSender(...)`. That puts infrastructure selection decisions inside business logic, losing the benefit of separating **use** from **creation/wiring**.

### 8.1. Combining Both Approaches

A practical strategy is:

- Discover application services and simple adapters that instantiate cleanly by convention.
- Explicitly register critical bindings with multiple implementations, complex configuration, resources requiring clear ownership, or objects outside container construction.
- Keep environment-based selection in one place and verify configuration before serving requests.

When using a framework, follow that framework's documentation on how to combine scanning and explicit registration. Some frameworks lean toward explicit declarations, while others lean toward metadata or build-time code generation.

## 9. Scope and Lifecycle Are Independent of Discovery Mode

Explicit registration or automatic discovery answers **how a component becomes known**. Scope and lifecycle answer **which object the container provides whenever a dependency is requested, and when it is closed**.

| Concern | Question to Verify |
| --- | --- |
| **Singleton/application scope** | Do consumers in the same scope receive the same instance? Is the instance thread-safe when shared? |
| **Request scope** | Do two dependencies within the same request share the exact instance; do different requests get separate objects? |
| **Transient/prototype** | Does each new request create a distinct instance? For resources with `close()`, who owns them? |
| **Lazy/eager** | Is the bean created at startup or on first use? When do configuration errors surface? |
| **Shutdown** | Which resources are managed by the container; which were created outside; what is the closing order? |

Scope names and resource-cleanup policies differ across containers. Do not infer that "found by component scanning" **automatically makes it a singleton**, or "registered by factory" **is always transient**.

### 9.1. Plain Java Example of Ownership

Suppose a shared adapter has `close()`. The composition root creates it and passes it to two services:

```java
// Suppose AuditClient implements AutoCloseable and is opened by openAudit().
try (AuditClient client = openAudit()) {
    OrderService orders = createOrderService(client);
    ReportService reports = createReportService(client);

    orders.run();
    reports.run();
} // The root closes the client after both services stop using it.
```

*The snippet above illustrates the ownership model; `AuditClient`, `openAudit`, `createOrderService`, and `createReportService` are illustrative symbols not belonging to the runnable program in section 5.*

If the root passes an existing instance into a container, the container **does not necessarily take ownership to close it**; that follows the framework's registration API and lifecycle contract. Similarly, if the container creates a resource for a short-lived scope, do not inject that resource directly into a long-lived singleton without understanding proxies/providers and scope mechanisms.

### 9.2. Do Not Let Discovery Hide Short-Lived Dependencies

For example, a request-scoped context is discovered and automatically supplied to a singleton service. If the framework uses a proxy, the singleton's reference may be a stable proxy while the real target changes per request. If the framework does not support an appropriate scoping mechanism, errors may surface when building the graph or during use.

Therefore, beyond verifying **the right bean is registered**, also verify **the right lifecycle**: in what boundary the object is created and closed, whether it can be used after closing, and whether state leaks across requests.

## 10. Observability and Verifying Container Configuration

To know which bindings an application actually runs with, verify against the **effective configuration**, rather than just reading scattered annotations or registration calls.

A useful checklist:

1. **List required dependencies** of entry points and key services.
2. **Identify binding sources**: registration code, annotations, indexes, or provider modules.
3. **Inspect the effective candidate set** under the exact active profile/configuration.
4. **Check the final selection**: specific interface, qualifier, implementation, scope, and factory.
5. **Boot the graph in tests or bootstrap** to catch missing/duplicate bindings, dependency cycles, and constructor errors early.
6. **Verify identity and behavior** using fakes/spies or integration tests, especially when multiple implementations exist.
7. **Verify shutdown and lifecycle** for `AutoCloseable` adapters or container-managed resources.

A container may provide diagnostic APIs to list bindings, though no Java SE standard forces all containers to expose the same inspection mechanism. When logging configuration, avoid exposing secrets, tokens, or sensitive connection details; usually implementation names and non-sensitive configuration identifiers suffice.

## 11. When to Choose Which Approach?

There is no one-way rule like "the more automatic the better" or "everything must be explicitly registered." The decision should depend on how critical implementation selection is, component count, and verifiability.

**Explicit registration is often suitable** when:

- The application is small or medium, the graph is simple, and the number of bindings is manageable.
- An interface has multiple critical implementations that must be selected clearly by configuration.
- Adapters require credentials, paths, connection pools, factories, or complex ownership.
- The system needs a bootstrap that is easy to review and reproduce in tests.

**Automatic discovery is often suitable** when:

- There are many uniform components following conventions, requiring little custom construction configuration.
- The framework provides strong scanning/indexing and validation support.
- The team has clear conventions for annotations, qualifiers, packages, and registration conditions.
- Tests verify the actual graph to avoid relying on assumptions about scanning.

Both registration styles can yield **the exact same object graph** if they make the same choices of implementations, scopes, and wiring. Conversely, the same registration style can produce different graphs if profiles, qualifiers, or scopes change.

## 12. Moving from Manual DI to a Container Step by Step

You do not need to convert a plain Java application to auto discovery all at once. A practical roadmap:

1. **Keep constructor injection intact** for `OrderService` and its ports. Ensure the service works when instantiated with `new`.
2. **Identify the current composition root**: locate where adapters, decorators, services, and entry points are created.
3. **Turn clear choices into explicit bindings** in the container. Verify the same shared instances and business behavior.
4. **Move only a subset of components to discovery** when there is real benefit. Verify scan regions, qualifiers, and configuration conditions.
5. **Keep critical invariants in tests**: right adapter chosen, no missing/duplicate bindings, valid scopes, resources closed on time.
6. **Do not modify business services to depend on container APIs** if the service only needs injected interfaces. If consumers keep calling `container.get(...)`, dependencies risk becoming hidden as a service locator.

The meaning of **Inversion of Control** remains intact: services do not decide how adapters are created and selected; that authority stays in the composition root/container. **Constructor injection** remains where a service advertises its true needs.

## 13. Practice Exercises

**Exercise 1 — Detecting a missing binding.** Remove the `explicit.register(...)` line in `main`. Re-run the program and identify why `resolve` fails. Is it because the `ConsoleReceiptSender` class does not exist? Explain the difference between *a class existing* and *a binding being registered*.

**Exercise 2 — Two implementations.** In the DISCOVERED configuration, try requesting `"console"` instead of `"email"`. How does the output differ? Next, create a new annotation with the same qualifier `"console"` on another adapter and observe duplicate-key handling.

**Exercise 3 — Scope.** Register `ReceiptSender` using a constructor reference and compare the identity of two `resolve` calls. Then register a shared instance and check with `==`. Conclude why the source of a binding does not dictate its scope.

**Exercise 4 — Discovery boundaries.** Remove `SimulatedEmailReceiptSender.class` from the `discover(...)` list while keeping `@ComponentBinding` on the class. Why does `resolve(..., "email")` fail to find it? Relate this to classes sitting outside a scan package in a real framework.

**Exercise 5 — Choosing a wiring style.** A real payment adapter needs multiple configuration parameters, timeouts, credentials, and a client with `close()`. Decide which parts should be explicitly registered, which can be discovered by convention, and who owns the resource.

**Exercise 6 — Pre-production verification.** Write a table for `OrderService` listing required ports, qualifiers, implementations per environment, scopes, and closing points. Propose a startup test to detect unexpected differences between local and production.

## 14. Takeaways

**Explicit registration** states directly *which interface is bound to which implementation/factory*. **Automatic discovery** finds candidates via metadata or conventions and lets the container apply binding-selection rules. Both can be combined, yet both require verifying **missing/duplicate bindings, qualifiers, scopes, lifecycles, and actual behavior**.

A DI container automates object creation and wiring; it does not replace designing dependency contracts. With **plain Java**, constructor injection and an explicit composition root are already enough to practice IoC and test dependencies. When scaling up to a container, keep implementation-selection decisions at the wiring boundary and keep business services depending only on the interfaces they require.
