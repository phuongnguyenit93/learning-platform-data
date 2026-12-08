# Component Registration, Dependency Declaration, and Object Resolution

In the **DI Containers** chapter of the **Dependency Injection** module, we move from manually calling constructors at the *composition root* to a model where a **DI container** helps create and wire many objects. The essence of the design remains unchanged: a business class **uses** dependencies supplied from outside; the wiring layer decides **which objects to create, who receives them, and within what scope**.

A DI container typically handles three closely related tasks:

1. **Component registration** (*registration/binding*): mapping a contract or key to a way of providing the component.
2. **Dependency declaration**: indicating which components an object requires in order to be created and operate.
3. **Object resolution** (*resolution*): given a requested component, finding its registration rule, creating or retrieving its dependencies, and assembling the entire graph.

These three steps help automate parts of **Dependency Injection (DI)** and **Inversion of Control (IoC)**; they do not replace designing interfaces, constructors, scopes, lifecycles, or tests. This lesson begins with plain Java, builds a tiny educational container to expose the mechanism clearly, and then connects it to framework containers.

After this lesson, you will be able to:

- Distinguish between **registering** how an object is created and **asking the container to resolve** an object.
- Explain the meaning of *service key*, *binding*, *factory/provider*, *constructor dependency*, and *object graph*.
- Describe the sequence in which a container resolves multi-level dependencies, chooses singleton or transient, and detects missing, duplicate, or circular dependencies.
- Perform wiring manually in plain Java, then implement the same example through a simple registry to understand the container's role.
- Keep business code independent of container APIs, preserving testability through constructor injection.

## 1. Before Having a Container: Manual Wiring

Consider an order confirmation flow:

```java
interface OrderRepository {
    void save(String orderId);
}

interface OrderNotifier {
    void confirmed(String orderId);
}

final class OrderService {
    private final OrderRepository repository;
    private final OrderNotifier notifier;

    OrderService(OrderRepository repository, OrderNotifier notifier) {
        this.repository =
                java.util.Objects.requireNonNull(repository, "repository");
        this.notifier =
                java.util.Objects.requireNonNull(notifier, "notifier");
    }

    void place(String orderId) {
        repository.save(orderId);
        notifier.confirmed(orderId);
    }
}
```

Without a container, `main` or a configuration class calls the constructors directly:

```java
OrderRepository repository = new InMemoryOrderRepository();
OrderNotifier notifier = new ConsoleOrderNotifier();
OrderService service = new OrderService(repository, notifier);
service.place("O-01");
```

*Structural example*: `InMemoryOrderRepository` and `ConsoleOrderNotifier` represent hypothetical implementation classes; a complete runnable Java program appears in section 5.

Here, two relationships must be distinguished:

- **Source-code dependencies:** `OrderService` declares that it needs `OrderRepository` and `OrderNotifier` via its constructor.
- **Runtime links:** the composition root creates concrete implementations and passes their references into `OrderService`.

This **is already DI**: the consumer does not instantiate adapters itself. When an application has dozens of components and multiple ways to select implementations, writing all initialization logic manually can become long and hard to manage. A container helps centralize and enforce wiring rules; **it is not a prerequisite for doing DI**.

## 2. Registering a Component Means Registering a Provisioning Rule

A **registration** typically links a **lookup key** (*service key*) to a **way of providing it** (*binding*). The key usually includes the data type, and may include a name/qualifier when multiple implementations share one contract.

Conceptual example:

```text
OrderRepository  -> factory creating InMemoryOrderRepository
OrderNotifier    -> factory creating ConsoleOrderNotifier
OrderService     -> constructor OrderService(OrderRepository, OrderNotifier)
```

When external code requests `OrderService`, the container knows it must create or obtain the repository and notifier before invoking the constructor.

| Part of Registration | Role | Example |
| --- | --- | --- |
| **Service key** | Identifies which dependency is being requested | `OrderRepository.class` |
| **Implementation or factory** | Rule for creating/getting the actual object | `new InMemoryOrderRepository()` |
| **Scope/lifetime** | Determines whether to reuse an instance or create a new one | Singleton within one container, transient per resolution |
| **Qualifier/selection condition** | Distinguishes implementations sharing the same contract | `primary`, `audit`, or environment configuration |
| **Lifecycle rules** | Specifies extra initialization, stopping, and resource closing if applicable | Framework init/destroy callbacks, pool/client ownership |

**Registration does not necessarily create an instance immediately.** A container may create singletons at bootstrap (*eager*) or wait until the first request (*lazy*), depending on the framework and configuration. Therefore, do not infer the exact moment a constructor is invoked solely from the existence of a binding.

### Three Common Ways to Provide Dependencies

1. **Registering an implementation:** mapping an interface to a concrete class; the container inspects the implementation's constructor and continues resolving parameters.
2. **Registering a factory:** supplying a callback/configuration function that knows how to create the object and request required dependencies from the container.
3. **Registering an existing instance:** supplying an already-created object directly. It is important to clarify whether the container owns closing that object or merely borrows it to hand out.

Each approach fits different situations. For example, registering a heavily configured HTTP client might use a factory; registering a policy with no special configuration might only need the implementation type.

## 3. Declaring Dependencies: Consumers State What They Need

Registration only tells the container **which components can be provided**. To build a consumer, the container also needs to know which components the consumer requires.

In our example, the constructor is the contract:

```java
OrderService(OrderRepository repository, OrderNotifier notifier)
```

Some containers read constructor metadata via reflection or annotations; others accept explicit declarations via factories:

```java
// Illustrative syntax; 'registry' is a hypothetical configuration API:
registry.bind(
    OrderService.class,
    resolver -> new OrderService(
        resolver.get(OrderRepository.class),
        resolver.get(OrderNotifier.class)));
```

In the second approach, dependencies are declared explicitly by `resolver.get(...)` calls in the **wiring area**. `OrderService` still knows nothing about the container API. In the reflection-based approach, the container reads constructor type metadata and maps each parameter to a matching registration.

**Constructor injection is usually the easiest option to understand and test** for required dependencies: the object is returned only after all necessary parameters have been supplied. If a constructor also needs configuration values such as a timeout or endpoint, the root/container must also know how to parse, validate, and supply those values.

Distinguish **dependencies** from **per-call data**: `OrderRepository` is typically a stable collaborator, whereas `orderId` only appears when a user submits a request. Do not register every `orderId` or request payload as a singleton just so the container can pass them into constructors.

## 4. In What Order Does a Container Resolve an Object Graph?

Suppose an application has these dependencies:

```mermaid
flowchart TD
    Root["Composition root requests OrderController"]
    Controller["OrderController"]
    Service["OrderService"]
    Repo["OrderRepository"]
    Notify["OrderNotifier"]
    Db["Database client / DataSource"]
    Http["HTTP / message client"]
    Root -->|resolve| Controller
    Controller --> Service
    Service --> Repo
    Service --> Notify
    Repo --> Db
    Notify --> Http
```

A simple container can resolve recursively:

1. **Receive request:** the composition root requests `OrderController`.
2. **Look up registration:** find the binding for key `OrderController`.
3. **Inspect dependencies:** the controller needs `OrderService`; the service in turn needs the repository and notifier.
4. **Resolve from leaves up:** create/get the clients, repository, and notifier, then create the service, and finally create the controller.
5. **Apply scope:** some instances are reused according to scope; others are created fresh.
6. **Return result:** the composition root receives the controller with all required dependencies attached.

Not every container executes the exact same creation or validation order; this is a conceptual model for graphs **without dependency cycles**. A container may validate before creating objects, perform lazy initialization, invoke lifecycle callbacks, or apply proxies. Those steps must be understood from the specific container's documentation.

**An object graph** is the set of instances and their links at runtime. Do not confuse this graph with the **source-code** dependency diagram: `OrderService` depends on the `OrderRepository` interface, whereas at runtime it may be wired to a concrete `JdbcOrderRepository`.

## 5. Plain Java Example: Writing a Mini-Container to Observe the Mechanism

The code below is a **minimal educational container**, not a DI library for production use. It supports registering factories by `Class<T>`, recursive resolution, **singleton** and **transient** scopes, as well as detecting missing/duplicate registrations and direct dependency cycles during resolution.

It uses no annotations, constructor reflection, frameworks, or external libraries. The code targets **Java 17 or higher**. Save the entire file as `DiContainerDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class DiContainerDemo {
    // Consumers know only contracts, not the container.
    interface OrderRepository {
        void save(String id);
    }

    interface OrderNotifier {
        void confirmed(String id);
    }

    static final class InMemoryOrderRepository
            implements OrderRepository {
        private final List<String> saved = new ArrayList<>();

        @Override
        public void save(String id) {
            saved.add(id);
        }

        List<String> snapshot() {
            return List.copyOf(saved);
        }
    }

    static final class RecordingOrderNotifier
            implements OrderNotifier {
        private final List<String> messages = new ArrayList<>();

        @Override
        public void confirmed(String id) {
            messages.add("confirmed:" + id);
        }

        List<String> snapshot() {
            return List.copyOf(messages);
        }
    }

    static final class OrderService {
        private final OrderRepository repository;
        private final OrderNotifier notifier;

        OrderService(OrderRepository repository, OrderNotifier notifier) {
            this.repository =
                    Objects.requireNonNull(repository, "repository");
            this.notifier =
                    Objects.requireNonNull(notifier, "notifier");
        }

        void place(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Invalid order id");
            }
            repository.save(id);
            notifier.confirmed(id);
        }
    }

    // API used only in the configuration layer; never inject Resolver into business logic.
    interface Resolver {
        <T> T resolve(Class<T> type);
    }

    @FunctionalInterface
    interface Factory<T> {
        T create(Resolver resolver);
    }

    static final class Binding<T> {
        private final Factory<? extends T> factory;
        private final boolean singleton;
        private T cached;
        private boolean initialized;

        Binding(Factory<? extends T> factory, boolean singleton) {
            this.factory = Objects.requireNonNull(factory);
            this.singleton = singleton;
        }

        T get(Resolver resolver) {
            if (!singleton) {
                return Objects.requireNonNull(
                        factory.create(resolver), "Factory returned null");
            }
            if (!initialized) {
                T created = Objects.requireNonNull(
                        factory.create(resolver), "Factory returned null");
                cached = created;
                initialized = true;
            }
            return cached;
        }
    }

    static final class MiniContainer implements Resolver {
        private final Map<Class<?>, Binding<?>> registrations =
                new HashMap<>();
        private final Deque<Class<?>> resolving = new ArrayDeque<>();

        <T> void singleton(
                Class<T> type, Factory<? extends T> factory) {
            register(type, factory, true);
        }

        <T> void transientType(
                Class<T> type, Factory<? extends T> factory) {
            register(type, factory, false);
        }

        private <T> void register(
                Class<T> type, Factory<? extends T> factory,
                boolean singleton) {
            Objects.requireNonNull(type, "type");
            Objects.requireNonNull(factory, "factory");
            if (registrations.containsKey(type)) {
                throw new IllegalStateException(
                        "Duplicate registration: " + type.getName());
            }
            registrations.put(type, new Binding<>(factory, singleton));
        }

        @Override
        public <T> T resolve(Class<T> type) {
            Objects.requireNonNull(type, "type");
            Binding<?> binding = registrations.get(type);
            if (binding == null) {
                throw new IllegalStateException(
                        "Missing registration: " + type.getName());
            }
            if (resolving.contains(type)) {
                throw new IllegalStateException(
                        "Circular dependency at: " + type.getName());
            }
            resolving.addLast(type);
            try {
                return type.cast(binding.get(this));
            } finally {
                resolving.removeLast();
            }
        }
    }

    public static void main(String[] args) {
        // Composition root: declare provisioning rules for each component.
        MiniContainer container = new MiniContainer();
        container.singleton(
                OrderRepository.class,
                r -> new InMemoryOrderRepository());
        container.singleton(
                OrderNotifier.class,
                r -> new RecordingOrderNotifier());
        container.transientType(
                OrderService.class,
                r -> new OrderService(
                        r.resolve(OrderRepository.class),
                        r.resolve(OrderNotifier.class)));

        // Resolve: container follows bindings to construct the graph.
        OrderService first = container.resolve(OrderService.class);
        OrderService second = container.resolve(OrderService.class);
        if (first == second) {
            throw new AssertionError("OrderService must be transient");
        }

        first.place("O-01");
        second.place("O-02");

        InMemoryOrderRepository repository =
                (InMemoryOrderRepository) container.resolve(
                        OrderRepository.class);
        RecordingOrderNotifier notifier =
                (RecordingOrderNotifier) container.resolve(
                        OrderNotifier.class);

        if (!repository.snapshot().equals(List.of("O-01", "O-02"))
                || !notifier.snapshot().equals(
                        List.of("confirmed:O-01", "confirmed:O-02"))) {
            throw new AssertionError("Wrong object graph");
        }

        // Test the consumer without a container.
        List<String> stored = new ArrayList<>();
        List<String> notified = new ArrayList<>();
        OrderService isolated = new OrderService(
                stored::add, id -> notified.add("confirmed:" + id));
        isolated.place("TEST");
        if (!stored.equals(List.of("TEST"))
                || !notified.equals(List.of("confirmed:TEST"))) {
            throw new AssertionError("Pure Java test failed");
        }
        System.out.println("PASS: registration and resolution");
        System.out.println("PASS: pure Java constructor injection");
    }
}
```

Run:

```bash
javac DiContainerDemo.java
java DiContainerDemo
```

Expected output:

```text
PASS: registration and resolution
PASS: pure Java constructor injection
```

### Reading the Program in Three Stages

**Registration:** The three calls to `singleton(...)` and `transientType(...)` create the bindings. They have **not** created `OrderService` yet.

**Dependency declaration:** The factory registered for `OrderService` explicitly states that the service needs `OrderRepository` and `OrderNotifier`. The container is called here because this is **wiring code**, not logic inside `OrderService`.

**Resolution:** `resolve(OrderService.class)` invokes the service's factory. The factory goes on to request the repository and notifier; the two singleton bindings provide the same instances within the container. Two resolutions of `OrderService` create **two different instances** due to the transient binding.

At the end of the example, casting the repository/notifier to concrete adapters only occurs in **demonstration code to inspect the results**. `OrderService` still depends solely on interfaces, and its test does not need the container.

### Intentional Limitations of the Mini-Container

The mini-container is suitable only for **explaining the algorithm**, and should not be put into production:

- Registration/resolution and singleton caching **have no synchronization**, so it is unsafe if multiple threads resolve concurrently; real containers have their own initialization and instance-publication rules.
- No automatic class scanning, no annotation reading, no reflective constructor selection.
- No support for qualifiers/named bindings, scoped proxies, request scopes, or pre-resolution graph validation.
- Does not manage init/destroy callbacks or `AutoCloseable` ownership; users must manage resources manually if factories create them.
- Does not break dependency cycles with proxies/lazy injection. Detecting a cycle during resolution and throwing an error is safer behavior for an example.

The program shows that **registration and resolution** are essentially operations on object-creation rules and references, not framework-specific magic.

## 6. How Does Scope Affect Resolution Results?

In the example above, each registration has a simple rule:

| Binding | Rule | Two Direct Resolutions |
| --- | --- | --- |
| `OrderRepository` | Singleton | Returns the **same** `InMemoryOrderRepository` |
| `OrderNotifier` | Singleton | Returns the **same** `RecordingOrderNotifier` |
| `OrderService` | Transient | Creates **two** `OrderService` instances, both referencing the singleton repository/notifier |

A subtle point easily misunderstood: if a **singleton** is created and receives a **transient** dependency via its constructor, the singleton still keeps a reference to the **transient instance provided at the time the singleton was initialized**:

```text
Create SingletonConsumer #1
  -> container provides TransientWorker #1
  -> constructor SingletonConsumer(TransientWorker #1)

Subsequent calls on SingletonConsumer #1
  -> still use TransientWorker #1
```

To **get a fresh worker for each task**, the consumer can accept a `WorkerFactory` or `Provider<Worker>` via its constructor and request creation when needed. However, a provider must also have a clear contract: whether it returns a new object or reuses one, who closes resources, and whether the object can be used across multiple threads.

**A singleton is not automatically thread-safe.** In the mini-container, two `OrderService` instances share an `InMemoryOrderRepository` backed by an `ArrayList`; the example runs sequentially, so it is valid. If multiple requests call the repository concurrently, appropriate data structures, synchronization, or infrastructure adapters must be used. `final` on the consumer only prevents reassigning the reference, not mutating the repository's internal state.

## 7. What If There Are Two Implementations for the Same Interface?

Suppose we have `EmailNotifier` and `SmsNotifier` both implementing `OrderNotifier`. When a constructor simply asks for `OrderNotifier`, the container needs an explicit rule to choose an implementation. There are several options:

- **Pick a default at the composition root:** map `OrderNotifier` to the implementation used in the current environment.
- **Use names/qualifiers:** such as logical keys `("OrderNotifier", "email")` and `("OrderNotifier", "sms")`. How qualifiers are represented depends on the framework.
- **Inject a collection of implementations:** when the consumer genuinely needs to send across multiple channels or choose among strategies, ordering, error policies, and selection criteria must be designed.
- **Use an application-level factory/strategy resolver:** when the channel choice depends on business data arriving at runtime, avoid putting that decision into static configuration annotations where it does not fit.

The mini-container supports **only one binding per `Class<?>`** and fails on duplicate registrations. This is an intentional choice to avoid "randomly picking" an implementation. In a real framework, missing a qualifier may trigger an ambiguity error, or the framework may have its own priority/primary rules. Never rely on class-scanning order or implicit behavior when the outcome must be deterministic.

## 8. Resolution Errors and How to Diagnose Them

A graph can look valid at each individual constructor yet fail to assemble as a whole:

| Error | Situation | How to Handle |
| --- | --- | --- |
| **Missing registration** | `OrderService` needs `OrderNotifier` but no binding provides it | Register an adapter or check environment configuration |
| **Ambiguous registration** | Multiple implementations qualify for a single key | Choose explicitly via qualifier, policy, or intentional configuration |
| **Circular dependency** | `A` needs `B`, and `B` also needs `A` during construction | Re-examine responsibilities, extract orchestration, or redesign dependency direction |
| **Factory failure** | Constructor/provider throws an error, misconfiguration, unavailable network | Preserve cause information, fail fast, or apply appropriate retry policy |
| **Scope mismatch** | Singleton holds a request-scoped resource or closed session | Pass data per call, design a factory/provider, or choose an appropriate scope |
| **Use-after-close** | Container/owner already closed a resource while consumer still uses it | Define owner and shutdown order; stop tasks before closing |
| **Wrong key/qualifier** | Request asks for a different implementation than registered | Review type, name, generic type, and selection conditions |

For circular dependencies:

```mermaid
flowchart LR
    A["A: constructor(B)"] --> B["B: constructor(A)"]
    B --> A
```

If both dependencies are required for constructors to complete, the container cannot construct `A` before `B` or `B` before `A` using ordinary construction. Some frameworks offer deferral or proxies to break cycles at creation time, but **that does not mean the business design is sound**. First examine separating responsibilities or moving shared behavior into a third service.

A container may report errors **at startup** if it performs validation/eager creation, or **upon first resolution** if dependencies are created lazily. Therefore, error logs should include the dependency path, such as `OrderController -> OrderService -> OrderNotifier`, to pinpoint the offending binding.

## 9. The Container Must Still Stay at the Application Boundary

One anti-pattern is **Service Locator**:

```java
// Do not let business logic look up its own dependencies:
final class BadOrderService {
    void place(String id) {
        OrderRepository repository =
                GlobalContainer.get(OrderRepository.class);
        repository.save(id);
    }
}
```

In this approach, real dependencies do not appear in the constructor, the service knows the container's structure, and tests have to set up a global environment/container. We may be using a DI container while losing a primary benefit of **dependency injection**.

A clearer approach:

```java
final class GoodOrderService {
    private final OrderRepository repository;

    GoodOrderService(OrderRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }

    void place(String id) {
        repository.save(id);
    }
}
```

The composition root or container configuration is allowed to call `resolve(...)` to obtain **root objects** such as handlers/controllers, schedulers, or application entry points. Once the graph is assembled, consumers use the injected dependencies. Any factories/providers injected to create resources at runtime should be **specific contracts** for the task, not gateways to the entire container.

## 10. Lifecycle Management and Ownership After Resolution

Successful resolution **does not mean** the object graph can operate safely or close at the right time on its own.

If a binding creates a pool, HTTP client, or scheduler, you must identify who **owns** it and who **closes** it:

| Component | Typically Appropriate Scope | Typical Ownership |
| --- | --- | --- |
| Immutable config | Application | Created by composition root/container, no close needed |
| Application service holding no request state | Shared when dependencies are thread-safe | Only uses ports; does not close shared adapters itself |
| Shared connection pool/HTTP client | Application | Root/container closes when the host stops |
| JDBC connection/transaction | Per operation/request | Adapter/transaction manager returns or closes at transaction boundary |
| Job session | Per job | Job runner or factory contract specifies who closes it |
| Request context | Per request | Not stored in a singleton's field |

If a shared service receives a short-lived resource and keeps it forever, the container may still construct the object successfully, but errors will occur **when the next request uses the closed resource**. Constructor injection and containers only make relationships clearer; the designer must still check for scope mismatches.

A DI container typically supports lifecycle callbacks for objects **it manages**; however, management boundaries, callback timing, and prototype/transient cleanup vary by framework. An instance created manually by a factory outside container management is not automatically closed by the container. For caller-owned resources, use `try-with-resources` and `AutoCloseable` contracts at the right work boundary.

When shutting down the application, the proper sequence is usually: **stop accepting new requests**, drain running work, stop schedulers/consumers, and only then close shared dependencies. Avoid closing pools while tasks still need to use them.

## 11. From a Plain Java Container to a Framework Container

A full-featured container may additionally provide:

| Capability | Mini-Container in This Lesson | Real Container/Framework |
| --- | --- | --- |
| Binding an interface to an implementation | Yes, via code-registered factories | Can use code config, annotations, modules, or files |
| Automatic constructor inspection | Not yet | Can use reflection/metadata, depending on framework |
| Multi-level dependency resolution | Yes | Yes |
| Singleton and transient | Simple illustrative version | Runtime scopes with specific rules |
| Qualifiers, generic keys, conditional bindings | Not yet | May be supported, depending on framework |
| Missing/cycle/ambiguity detection | Simple missing, cycle, and duplicate key checks | Richer error/validation systems |
| Lifecycle and cleanup | Not yet | Can manage callbacks and shutdown of registered objects |
| Proxies, lazy, interceptors, AOP | Not yet | May support these additional mechanisms |

Do not write your own production DI container just because a few dozen lines of Java can resolve a basic object graph. For simple applications, a manual composition root is often sufficient and easy to control. When registration rules, implementation selection, scopes, lifecycles, and framework integration grow complex, a battle-tested container reduces wiring code.

**An effective learning path:** master Java references and constructor injection; draw and assemble object graphs by hand; test with fakes in plain Java; practice choosing scopes and ownership; and finally observe how frameworks register, resolve, validate, and close those components.

## 12. Practice Exercises and Self-Check Questions

### Exercise 1 — Counting Instances

In `DiContainerDemo.java`, explain why `first != second` yet both services still write to the same `InMemoryOrderRepository`. Change the `OrderRepository` binding from singleton to transient and try resolving two services: how does the stored result differ, and why?

### Exercise 2 — Detecting a Missing Registration

Remove the `OrderNotifier` binding while keeping the `OrderService` binding. Predict at what exact moment `resolve(OrderService.class)` fails; explain the path from the service to the missing key.

### Exercise 3 — Duplicate Keys and Implementation Selection

Try registering two different factories for the same `OrderNotifier.class`. Observe the mini-container's error rule. Then propose how to extend the service key into a **type + qualifier** pair if the application needs two different notification channels.

### Exercise 4 — Designing Out a Circular Dependency

Suppose `ServiceA` has a constructor taking `ServiceB`, and `ServiceB` also takes `ServiceA`. Draw the graph, explain why it cannot be built with two ordinary required constructors, and propose how to split responsibilities to eliminate the cycle-inducing edge.

### Exercise 5 — Avoiding Service Locator

Given a service that calls `container.resolve(OrderRepository.class)` inside a business method, refactor it to constructor injection, then test it with a `List<String>` and a method reference without creating a container.

### Exercise 6 — Scope and Resources

Replace the in-memory repository with an adapter backed by a connection pool. Identify which binding is shared application-wide, where connections are borrowed/returned per transaction, and who closes the pool when the host stops. Explain why a borrowed `Connection` should not be injected into a singleton service.

### Self-Check Questions

- How does registration differ from resolution?
- Constructors declare dependencies; what do bindings declare?
- Why does registering a singleton not guarantee the instance is created immediately at startup?
- When multiple implementations exist for the same interface, what selection rules does a container need?
- Does a transient dependency injected once into a singleton constructor refresh itself automatically when the singleton is called again?
- Why does calling the container directly inside business logic obscure real dependencies?
- After resolution succeeds, who decides scope and resource disposal?

A **DI container** is a mechanism for storing and executing rules for **registration, dependency declaration, and object graph resolution**. Its value lies in reducing wiring effort and managing configuration as systems grow; dependency clarity still comes from **good contracts, constructor injection, composition roots, and properly designed scopes and ownership**. Understanding the mechanism in plain Java helps you read container errors, test services independently, and use frameworks without blindly relying on automatic initialization.
