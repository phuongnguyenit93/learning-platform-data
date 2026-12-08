# The Role of Java Configuration, Object Creation Methods, and Explicit Registration

> **Chapter:** DI in Frameworks  
> **Context:** Dependency Injection (DI) and Inversion of Control (IoC) separate *using* dependencies from *creating and assembling* objects. This lesson progresses from constructor injection and composition roots in plain Java to how DI containers accept Java configuration, factory methods, and explicit bean registration.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what role **Java configuration** plays in defining the object graph of a DI container.
2. Distinguish **object creation methods** (factory methods), **bean registration methods**, and **business methods**.
3. Understand the differences among registration via `@Configuration`/`@Bean`, programmatic registration APIs, and automatic scanning (`component scanning`).
4. Recognize why using `new` inside a `@Bean` method differs from using `new` inside business code, and when an instance is container-managed.
5. Practice configuration and constructor injection in **plain Java**, then read the equivalent Spring code.
6. Weigh `scope`, resource `ownership`, lifecycle callbacks, implementation selection, and testing when wiring with a framework.

## 2. The Problem: Where Should Concrete Class Usage Be Decided?

Suppose `OrderService` needs a notification sender. In a demo environment, we use `ConsoleMessageSender`; later we might switch to an HTTP or email adapter. The business class only needs to know the `MessageSender` contract.

If the adapter is created inside the service itself:

```java
// Anti-example: OrderService decides both business logic and infrastructure.
final class OrderService {
    private final MessageSender sender = new ConsoleMessageSender();

    void confirm(String orderId) {
        sender.send(orderId, "Order confirmed");
    }
}
```

we have embedded a decision about a **concrete class** inside business code. Changing the adapter may force modifying `OrderService`, and tests must contend with the console or external service.

A design with separated responsibilities:

```java
final class OrderService {
    private final MessageSender sender;

    OrderService(MessageSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender, "sender");
    }

    void confirm(String orderId) {
        sender.send(orderId, "Order confirmed");
    }
}
```

The service requires a `MessageSender` via its constructor, yet **does not choose the implementation**. An external party decides which instance to supply. **Selecting, creating, configuring, wiring, and starting** these components is collectively the job of the **composition root**.

In plain Java, the root can be written directly with `new`. With a DI container, the root provides **definitions/registrations** so the container carries out most of the wiring. **Java configuration** is one way to express those decisions in Java code, rather than only in XML or class-scanning conventions.

## 3. Plain Java First: Factory Methods at the Composition Root

We can understand the role of framework configuration by writing the wiring code ourselves. The following example **runs with the JDK alone**, requiring no Spring or DI library.

Create `Main.java`:

```java
import java.util.Objects;

interface MessageSender {
    void send(String recipient, String message);
}

final class ConsoleMessageSender implements MessageSender {
    @Override
    public void send(String recipient, String message) {
        System.out.println("SEND " + recipient + ": " + message);
    }
}

final class AuditedMessageSender implements MessageSender {
    private final MessageSender delegate;

    AuditedMessageSender(MessageSender delegate) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
    }

    @Override
    public void send(String recipient, String message) {
        delegate.send(recipient, message);
        System.out.println("AUDIT " + recipient);
    }
}

final class OrderService {
    private final MessageSender sender;

    OrderService(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void confirm(String orderId) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("orderId is required");
        }
        sender.send(orderId, "Order confirmed");
    }
}

// Centralizes creation and wiring methods.
final class JavaWiring {
    private JavaWiring() {}

    static MessageSender messageSender(boolean audited) {
        MessageSender base = new ConsoleMessageSender();
        return audited ? new AuditedMessageSender(base) : base;
    }

    static OrderService orderService(MessageSender sender) {
        return new OrderService(sender);
    }
}

public class Main {
    public static void main(String[] args) {
        boolean audited = args.length > 0 && "audited".equals(args[0]);

        // Composition root: create dependencies first, then create consumer.
        MessageSender sender = JavaWiring.messageSender(audited);
        OrderService orders = JavaWiring.orderService(sender);
        orders.confirm("ORD-101");
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
java Main audited
```

Default run:

```text
SEND ORD-101: Order confirmed
```

Run with `audited`:

```text
SEND ORD-101: Order confirmed
AUDIT ORD-101
```

Both methods in `JavaWiring` play a **creation/wiring role**, not business processing. They decide concrete classes, while `OrderService` works solely through `MessageSender`.

This is already **constructor injection** and **IoC at the wiring level**, even without any container. Adopting a framework later primarily automates and standardizes repetitive parts of this work when the object graph grows large.

## 4. What Is Java Configuration in a DI Framework?

In Spring, wiring decisions can be declared using a `@Configuration` class and `@Bean` methods.

The idea closely resembles `JavaWiring`, with one key difference: **the container reads these declarations, registers bean definitions, invokes factory methods when needed, and handles injection and scopes according to configuration**. The return value of a `@Bean` method becomes a bean registered in the corresponding context.

### 4.1. Spring example using the same business classes

The example below requires appropriate Spring libraries (especially `spring-context` and its dependencies). **It does not run on a bare JDK alone**. Assume the types `MessageSender`, `ConsoleMessageSender`, and `OrderService` are defined as in `Main.java` in section 3 and in the same package.

Create `SpringMain.java`:

```java
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

public class SpringMain {
    @Configuration(proxyBeanMethods = false)
    static class ApplicationConfiguration {
        @Bean
        MessageSender messageSender() {
            return new ConsoleMessageSender();
        }

        @Bean
        OrderService orderService(MessageSender sender) {
            return new OrderService(sender);
        }
    }

    public static void main(String[] args) {
        try (AnnotationConfigApplicationContext context =
                     new AnnotationConfigApplicationContext(
                             ApplicationConfiguration.class)) {

            OrderService orders = context.getBean(OrderService.class);
            orders.confirm("ORD-101");
        }
    }
}
```

Here:

1. `ApplicationConfiguration` describes **wiring decisions** in Java.
2. `messageSender()` is a **factory method registering the `MessageSender` bean**. It returns a concrete `ConsoleMessageSender` object.
3. `orderService(MessageSender sender)` is another factory method. The container **supplies the `sender` parameter** when creating the `OrderService` bean based on existing bindings.
4. `SpringMain.main` initializes the context and obtains the fully wired service to begin work.
5. Closing the context at the end of `try-with-resources` triggers context shutdown and appropriate destruction callbacks for beans it manages.

The key lies in **factory method parameters**:

```java
@Bean
OrderService orderService(MessageSender sender) {
    return new OrderService(sender);
}
```

Thanks to the `MessageSender sender` parameter, the method **does not need to call `messageSender()` itself**. The container can resolve the dependency according to configured scope, qualifiers, and bindings. This expresses dependency edges more explicitly.

> **Distinction:** `new ConsoleMessageSender()` **inside a `@Bean` method invoked by the container with its result registered** is not the same as `new ConsoleMessageSender()` inside a business service held privately. The former returns an instance participating in container management; the latter does not ordinarily register that instance as a bean.

### 4.2. Java configuration does not require component scanning

`@ComponentScan` lets Spring find classes with appropriate stereotype annotations to register. However, using `@Bean` inside `@Configuration` is **explicit registration**: we actively declare the type and how to construct it.

Situations especially well suited to explicit registration include:

- Adapters from **third-party libraries** where `@Component` cannot be added.
- Implementations needing complex construction parameters: URLs, timeouts, credentials, pools, SSL, or environment configuration.
- Wanting to select different implementations between demo/test and real runtime.
- Wanting to inspect **the key object graph** in one place rather than inferring it from annotations scattered across code.
- Needing explicit configuration of creation, sharing scope, or resource closing.

Automatic scanning and `@Bean` are **not mutually exclusive**. An application can use both: scanning simple services while explicitly registering adapters or resources requiring fine-grained control.

## 5. What Does an Object Creation Method Do?

A factory method is not merely a place to put `new`. It is **the point where a contract-compliant dependency is built**, which can include:

| Task | Example | What to avoid |
| --- | --- | --- |
| **Choose concrete class** | Pick console adapter or HTTP adapter based on configuration. | Placing environment branches inside business logic. |
| **Pass dependencies** | Accept `MessageSender` as a parameter and construct `OrderService`. | Looking up the container deep inside a service. |
| **Configure instance** | Pass timeout, endpoint, retry policy at bootstrap. | Letting individual requests mutate shared config arbitrarily. |
| **Set scope** | Singleton, prototype, or request scope if supported by the environment. | Assuming a short-lived instance fits every call site. |
| **Declare lifecycle** | Register how to destroy resources with `close()` or `shutdown()`. | Letting a non-owner consumer close a shared dependency itself. |
| **Validate configuration** | Reject missing URL/key or invalid mode. | Silently falling back to an unintended dangerous default. |

Keep factory methods **easy to understand and clearly scoped**. The method creating `OrderService` should not place real orders, send notifications, charge money, or run request-triggered business logic.

### 5.1. `@Bean` parameters are a form of injection

Spring can resolve `@Bean` method parameters from the context:

```java
// Illustrative; PaymentGateway and PaymentService are hypothetical types.
@Bean
PaymentService paymentService(PaymentGateway gateway) {
    return new PaymentService(gateway);
}
```

This is **method parameter injection at bean creation time**; the result can still follow constructor injection on `PaymentService`. Do not confuse it with the container supplying parameters automatically on every business method call.

If multiple beans share the same type, the container may not know which one to pick. You must express the choice more clearly, for example via qualifiers or framework priority policies.

### 5.2. When multiple implementations share an interface

The Spring example below illustrates naming and selecting the right bean with `@Qualifier`; `MessageSender`, `ConsoleMessageSender`, `AuditedMessageSender`, and `OrderService` still come from section 3:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class NotificationConfiguration {
    @Bean("consoleSender")
    MessageSender consoleSender() {
        return new ConsoleMessageSender();
    }

    @Bean("auditedSender")
    MessageSender auditedSender(
            @Qualifier("consoleSender") MessageSender base) {
        return new AuditedMessageSender(base);
    }

    @Bean
    OrderService orderService(
            @Qualifier("auditedSender") MessageSender sender) {
        return new OrderService(sender);
    }
}
```

In this example, two `MessageSender` beans can coexist. `@Qualifier` states explicitly **which bean is used along each edge of the object graph**, avoiding reliance on registration order.

Another Spring option is `@Primary` when there is a preferred default implementation. However, when the choice is an important environmental or business decision, configuring explicit names/qualifiers is usually easier to review than implicit defaults.

## 6. Explicit Registration Does Not Have to Use Annotations

Registration with `@Bean` is **declarative registration through Java configuration**. In addition, some frameworks provide **programmatic registration** APIs.

In Spring, `AnnotationConfigApplicationContext` has a `registerBean(...)` API. You can use it at the **composition root** when you need dynamic bindings or minimal configuration.

Illustrative example (depends on Spring; uses `MessageSender`, `ConsoleMessageSender`, and `OrderService` already defined):

```java
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

public class ProgrammaticMain {
    public static void main(String[] args) {
        try (AnnotationConfigApplicationContext context =
                     new AnnotationConfigApplicationContext()) {

            context.registerBean(
                    MessageSender.class,
                    ConsoleMessageSender::new);

            context.registerBean(
                    OrderService.class,
                    () -> new OrderService(
                            context.getBean(MessageSender.class)));

            context.refresh();

            context.getBean(OrderService.class).confirm("ORD-102");
        }
    }
}
```

Key points:

- `registerBean(...)` **registers a bean definition with a supplier**; when the container creates the bean, the supplier returns the instance assembled by our code.
- `refresh()` completes context initialization under this model.
- `context.getBean(...)` appears above **only inside wiring code at the composition root/initialization supplier**, not inside `OrderService`.
- Some APIs that register **existing instances** (as opposed to registering bean definitions) follow distinct rules for post-processing and destruction. You cannot infer that every registration form yields identical lifecycle/proxy behavior.

**Comparing choices:** `@Bean` with explicit parameters is usually easier to read when the object graph is stable. `registerBean(...)` is useful when configuration must be generated dynamically from runtime conditions or plugin modules, though overusing it can obscure dependency relationships. Pick the simpler option suited to your context.

> **Service Locator warning:** Calling `context.getBean(...)` in **bootstrap** to wire objects can be acceptable. Calling `context.getBean(...)` inside business methods to grab repositories/gateways/loggers arbitrarily hides real dependencies and couples the service directly to the container.

## 7. A Subtle Trap: Calling `@Bean` Methods Directly

Consider this style:

```java
@Bean
MessageSender messageSender() {
    return new ConsoleMessageSender();
}

@Bean
OrderService orderService() {
    return new OrderService(messageSender());
}
```

This behaves **differently depending on Spring's configuration mode**:

- With **full `@Configuration` enhanced by the default proxy** (`proxyBeanMethods = true`), Spring can intercept calls between `@Bean` methods to return the context-managed bean according to scope rules.
- With **`@Configuration(proxyBeanMethods = false)`** or cases where `@Bean` methods are not proxied that way, `messageSender()` is just a plain Java call; it may create **an extra instance** outside the instance managed by the container.
- Calling `messageSender()` on a configuration object created manually with `new` likewise does not automatically carry Spring proxy semantics.

If you want `OrderService` to receive the exact `MessageSender` bean managed by the container, the way that **does not rely on method-call interception** is declaring the dependency as a parameter:

```java
@Bean
OrderService orderService(MessageSender sender) {
    return new OrderService(sender);
}
```

This is also a readability advantage: the `@Bean` method signature immediately documents the dependency that must be resolved.

**Do not** repeatedly call a bean-creating method yourself inside business code assuming it always returns a singleton; if you need a container-managed instance, receive the bean through DI.

## 8. Scope and Lifecycle: How Far Does Configuration's Responsibility Go?

A container can manage multiple scopes; in Spring, **singleton is the default scope** of a bean within one context. That is not a promise that the object is immutable or thread-safe. Those are two separate concerns:

| Aspect | Example | What must be clarified |
| --- | --- | --- |
| **Singleton** | One `MessageSender` shared across the context. | Is the adapter safe when called concurrently by multiple requests? |
| **Prototype** | Each container resolution request yields a new instance. | Who is responsible for cleaning up each instance after receiving it? |
| **Request scope** | An object lives for one HTTP request when supported by a web context. | Is it retained past the request by a singleton or async task? |
| **Resource lifecycle** | Pool/HTTP client/executor needing `close()` or `shutdown()`. | Does the container truly own the resource and know the right destroy callback? |
| **Objects from custom factories** | A factory bean returns `new Task(...)` inside a method. | Is the returned task registered in the container, or still owned by the caller/factory? |

### 8.1. A `prototype` bean does not mean "a new instance per method call"

When a `prototype` bean is injected directly into the constructor of a **singleton**, the dependency is normally resolved **when the singleton is created**, not automatically recreated every time the singleton handles a request.

If a fresh object is needed per operation, you can use a **strongly typed factory/provider**, such as `ObjectProvider<ReportSession>` in Spring or an application-defined `ReportSessionFactory` interface.

A provider needs a contract: does `get()` create a new object, can it throw, which scope does the object belong to, and who closes it if it holds resources? Avoid replacing every dependency with a generic provider capable of looking up arbitrary beans.

### 8.2. The container does not automatically close every resource that appears

If the container manages a bean that is a resource, an appropriate destroy callback can be declared:

```java
// Spring illustration; ManagedTransport is a hypothetical AutoCloseable type.
@Bean(destroyMethod = "close")
ManagedTransport transport() {
    return new ManagedTransport(/* infrastructure config */);
}
```

The meaning is declaring how to close a **context-managed bean** when the appropriate lifecycle ends. This snippet is a configuration example, not standalone plain Java, because `ManagedTransport` is not defined.

At the same time:

- Supplying a bean to a consumer does not mean **the consumer owns the right to close it**; consumers typically borrow shared dependencies.
- A resource created by a service inside a method is not necessarily known to the container for closing.
- Spring **does not automatically invoke destruction callbacks for individual prototype instances after handing them to the caller** in the same way it does for singletons.
- If a factory returns a short-lived connection/session, the caller or scope manager may be responsible for `close()`, even if the factory itself is a bean.

The plain-Java principle has not changed: **who creates, who uses, who owns, and who closes** must be specified clearly.

### 8.3. Shutdown ordering and asynchronous tasks

If a bean holds an executor or resource serving background tasks, closing the context **before tasks finish** can cause running tasks to access an already-closed dependency. Shutdown must be designed: stop accepting new work, wait for or cancel running work per policy, and then close background resources.

This is an application-wide lifecycle responsibility, not solved automatically just because a class has `@Bean`.

## 9. When Should You Prefer Java Configuration and Explicit Registration?

Explicit configuration is especially helpful when:

1. **Multiple implementations** of an interface exist and you need to see exactly which one is injected.
2. **Integrating external libraries** with complex constructors or builders.
3. **Configuration differs by environment**, requiring parameter validation before startup.
4. **Resources have explicit lifecycles** such as connection pools, clients, schedulers, or executors.
5. **You want to test the composition root** to catch missing bindings or wrong qualifiers early.
6. **The system has distinct modules**, needing clear bean boundaries and object-graph creation responsibilities.

Conversely, component scanning can reduce boilerplate for simple, self-contained classes that only need constructor injection. Not every bean needs its own factory method if creation is completely straightforward and involves no meaningful configuration decisions.

### 9.1. Explicit configuration does not mean writing `new` everywhere

`new` statements that instantiate adapters should be concentrated in the root/configuration/factories coordinated by the root. Creating **data objects** such as `new OrderLine(...)` or `new Money(...)` inside business logic can still be completely appropriate.

Avoid placing logic like "when does an order qualify for free shipping" or "how much tax to charge" inside `@Bean` methods. Configuration describes **how to build services**, not **how services process requests**.

## 10. Testing: Separating Business Unit Tests and Wiring Tests

A service designed with constructor injection can be tested **without running Spring**. Keeping `Main.java` from section 3, create `OrderServiceTest.java`:

```java
final class RecordingSender implements MessageSender {
    int count;
    String lastRecipient;
    String lastMessage;

    @Override
    public void send(String recipient, String message) {
        count++;
        lastRecipient = recipient;
        lastMessage = message;
    }
}

public class OrderServiceTest {
    public static void main(String[] args) {
        RecordingSender fake = new RecordingSender();
        OrderService service = new OrderService(fake);

        service.confirm("ORD-A");
        check(fake.count == 1, "Must send exactly once");
        check("ORD-A".equals(fake.lastRecipient), "Wrong recipient");
        check("Order confirmed".equals(fake.lastMessage),
                "Wrong message");

        boolean invalidRejected = false;
        try {
            service.confirm(" ");
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        check(invalidRejected, "Blank orderId must be rejected");
        check(fake.count == 1, "Invalid order must not send");

        boolean missingDependencyRejected = false;
        try {
            new OrderService(null);
        } catch (NullPointerException expected) {
            missingDependencyRejected = true;
        }
        check(missingDependencyRejected, "Sender is required");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

```bash
javac -encoding UTF-8 Main.java OrderServiceTest.java
java OrderServiceTest
```

Expected output: `PASS`. Note that in `Main.java`, `OrderService` sends `"Order confirmed"` if you updated it to English, or match the exact string used in `Main.java`—wait: in `Main.java` above we translated `"Đơn hàng đã xác nhận"` to `"Order confirmed"`, so both `Main.java` and `OrderServiceTest.java` match! This test verifies **the behavior of `OrderService` with a fake**, without needing a Spring context.

To verify framework configuration, a separate **wiring test** or **context smoke test** is needed:

- Does the context start successfully with the given configuration?
- Does the `OrderService` bean receive the intended `MessageSender`?
- When multiple beans share a type, do qualifiers/primary select the right bean?
- Are there resources needing cleanup where the context lacks a destroy callback?
- Do scopes match how objects are shared and concurrent workloads?

**Do not rely solely on business unit tests to conclude Spring configuration is correct.** Unit tests only verify the class works when dependencies are provided; wiring tests verify the container supplies the right object graph.

## 11. Typical Mistakes When Using Java Configuration

### 11.1. Forgetting to register the configuration

Writing a `@Configuration` class does not mean every context in the JVM automatically sees it. The application must have a mechanism to **register or scan** the configuration appropriately. In `AnnotationConfigApplicationContext(ApplicationConfiguration.class)` in section 4, the configuration class is passed explicitly.

### 11.2. Confusing a manually created instance with a container-managed bean

`new OrderService(sender)` inside another service does not automatically create a context bean. By contrast, `new OrderService(sender)` inside a `@Bean` method called by the container to register its return value **can** become a managed bean. Do not conflate the two cases.

### 11.3. Passing the wrong implementation when multiple beans exist

When two beans both implement `MessageSender`, injecting purely by type can cause ambiguity. Use qualifiers, bean names, primary, or purpose-built factories suited to the context.

### 11.4. Calling a `@Bean` method directly and assuming it always yields a singleton

Behavior depends on `@Configuration` proxy mode and how the method is invoked. Use **factory method parameters** to receive the container-resolved dependency; avoid tying logic to implicit interceptor mechanics.

### 11.5. Registering a factory while forgetting the lifecycle of its products

The container may manage `TaskFactory`, yet `Task` objects that the factory creates with `new` inside `create()` are **not automatically** registered as beans with full destroy/proxy/scope callbacks.

### 11.6. Treating registering an existing instance and creating a bean definition as identical

An API that registers an **existing singleton instance** may bypass normal initialization/post-processing steps or follow different closing rules. Do not infer from the word "register" that every registration form has the same semantics.

### 11.7. Embedding a Service Locator into business code

An `OrderService` calling `applicationContext.getBean(PaymentGateway.class)` hides real dependencies and binds business logic to the framework. Move that resolution to bootstrap or configuration, and pass the gateway via constructor.

### 11.8. Assuming the container fixes circular dependencies or wrong scopes

A container may detect some constructor cycles, but it does not replace dividing responsibilities properly. Likewise, successfully injecting a request-scoped dependency into a long-lived component **does not prove** using it after the request is valid. Scope and logic must be designed deliberately.

## 12. Process for Moving from Plain Java to Framework Configuration

A safe roadmap:

1. **Define dependency contracts:** for example `OrderService(MessageSender sender)`; keep constructors clear.
2. **Write and run plain-Java tests:** prove the service works with fakes.
3. **Place adapter selection at the composition root:** you can use plain-Java factory methods such as `JavaWiring.messageSender(...)`.
4. **Move wiring decisions into framework configuration:** use `@Configuration`/`@Bean` or explicit registration APIs.
5. **Let the container resolve dependencies via parameters:** avoid overusing direct calls to bean-creation methods.
6. **Declare scopes/lifecycles:** shared objects, closable resources, factories returning short-lived objects, shutdown handling.
7. **Verify wiring with context tests:** catch missing beans, undistinguished implementations, and invalid configs.
8. **Keep business code framework-independent if possible:** adapters and bootstrap know the framework; use cases know the contracts they need.

This process shows that a DI container is a **wiring tool**, not a prerequisite for DI. When an object graph is simple, plain Java may be sufficient; a framework provides clearer benefits as bean count, environment configuration, and lifecycle requirements grow.

## 13. Practice Exercises

**Exercise 1 — Identify roles.** In the `SpringMain` example, what roles do `messageSender()` and `orderService(MessageSender sender)` play? Who invokes them, and who is responsible for starting order processing?

**Exercise 2 — Distinguish two `new` statements.** Compare `return new ConsoleMessageSender()` inside `@Bean` with `new ConsoleMessageSender()` inside `OrderService.confirm(...)`. Which instance can be managed by the container, and why?

**Exercise 3 — Implementation selection.** Both `consoleSender` and `auditedSender` are registered for type `MessageSender`. Write a `@Bean` method creating `OrderService` and explicitly select `auditedSender` using `@Qualifier`.

**Exercise 4 — Scope.** A singleton service directly injects a `prototype` bean. Does every method call on the singleton automatically receive a new prototype instance? If a new session is needed per request, how should the design change?

**Exercise 5 — Lifecycle.** A `@Bean` method creates a shared HTTP client. Two services use the client; the first service calls `close()` after every request. Point out the ownership bug and how to configure or organize shutdown properly.

**Exercise 6 — Proxy.** With `@Configuration(proxyBeanMethods = false)`, what must you watch out for when calling one `@Bean` method directly from another `@Bean` method? Why is receiving dependencies via parameters less risky?

**Reference hints:**

1. `messageSender` and `orderService` are bean creation/registration methods; Spring invokes them during bean creation, while `main` retrieves the wired service and orchestrates starting the work.
2. The value returned by `@Bean` is registered in the context; an object created with `new` inside business logic normally sits outside bean management.
3. `@Bean OrderService orderService(@Qualifier("auditedSender") MessageSender sender) { return new OrderService(sender); }`.
4. No. A singleton normally receives the dependency resolved at initialization time; a typed factory/provider or appropriate scope is needed if a new instance per request is required.
5. Services are borrowers and must not close a shared client; the owner/context or lifecycle manager closes it once services have stopped using it.
6. A direct call is an ordinary Java method call and can create a new object; parameters let the container resolve the right bean and scope.

## 14. Takeaways

**Java configuration** describes implementation selection and wiring at the startup boundary; **`@Bean` factory methods** state how beans are created; and **explicit registration** brings those decisions into the container without relying completely on automatic scanning. These mechanisms do not replace constructor injection, contracts, or the composition root: they help automate the wiring part.

Keep business code using dependencies without looking up the container itself; use `@Bean` method parameters to express dependency relationships; and always inspect **scope, ownership, lifecycle, and substitutability between implementations**. Mastering the plain-Java version first will help you read and verify DI framework configurations accurately.
