# Difference Between a Container's Singleton Scope and the Singleton Pattern

In **Dependency Injection (DI)**, the word *singleton* appears in two contexts that are easily conflated:

- **DI container singleton scope:** the container **reuses one instance for a dependency registration (binding/bean definition)** within its management boundary.
- **The Singleton design pattern:** the class/type itself controls the creation and access of a single instance within the boundary guaranteed by its implementation.

Both can cause multiple objects to receive **the same reference**, but they differ in **who controls the instance count, the scope within which uniqueness holds, configurability, substitutability, and lifecycle management**.

This lesson belongs to the **Lifecycle and Scopes** chapter of the **Dependency Injection** module. We will distinguish the two concepts, simulate singleton scope in plain Java, wire at the *composition root*, verify instance identity, and examine thread safety, scope, and lifecycle before using a real DI container.

## 1. Starting with the Question “Unique Where?”

Suppose **BillingService** and **ShippingService** both log events to an **AuditRecorder**. The application wants both services to use **one recorder during a single run** to track events centrally.

With manual DI, we can write:

```java
AuditRecorder shared = new AuditRecorder();
BillingService billing = new BillingService(shared);
ShippingService shipping = new ShippingService(shared);
```

The wiring code creates one recorder and passes **that exact instance** into both constructors. There is no need to turn **AuditRecorder** into the Singleton pattern, nor is a container required. The sharing relationship is decided **at the composition root**.

With *singleton scope*, the container automates this: for a specific binding, whenever the dependency is requested within that scope, the container supplies the same instance again. By contrast, the Singleton pattern usually places the single-instance policy **inside the class**, via a private constructor and a static access point.

| Question | Container singleton scope | Singleton pattern |
| --- | --- | --- |
| **Who controls the number of instances?** | The container and binding configuration at the composition root | The class and the access mechanism it implements |
| **Within what boundary is one instance counted?** | Usually **per binding** within a **container/context** | The scope guaranteed by the implementation; a static instance is typically tied to a Java **class loader** |
| **Can two containers create two instances?** | Yes, if each container creates its bindings independently | Two containers sharing the same class loader and calling the same static access point may receive the same object |
| **Can two bindings of the same type create two instances?** | Yes; each binding manages its own instance | A class restricted by a single static access point usually prevents callers from choosing multiple instances |
| **Is a private constructor required?** | No; the container can reuse instances of ordinary classes | Usually has a private constructor or uses an enum |
| **Can a fake be injected in tests?** | Usually easy if business code depends on a contract via constructor | Harder when a service directly calls a static method to fetch a global instance |
| **Who closes resources?** | According to the container and registration's lifecycle contract | Needs a separate cleanup mechanism; a class does not gain a lifecycle merely by being a Singleton |

**Key takeaway:** singleton does not automatically mean “only one object of this type exists across the entire JVM, all class loaders, all processes, or all servers.”

## 2. Singleton Scope Belongs to a Registration in the Container

A **binding** or **registration** is the rule specifying which implementation will be supplied for a dependency. Depending on the DI container, a binding is identified by type, name, qualifier, key, or bean definition. When a binding has **singleton scope**, the container typically remembers the created instance and supplies that exact object to consumers within the same scope.

```mermaid
flowchart TD
    Root["Container A"]
    Binding["Binding auditRecorder: singleton"]
    Shared["AuditRecorder A"]
    Billing["BillingService"]
    Shipping["ShippingService"]
    Root --> Binding
    Binding -->|"creates and caches"| Shared
    Root --> Billing
    Root --> Shipping
    Billing -->|"injected"| Shared
    Shipping -->|"injected"| Shared
```

The two services can be **newly created each time** by the container while still receiving the same **AuditRecorder A**. A dependency's scope does not automatically impose that scope on all objects using it.

### Same Type Does Not Mean Same Binding

An application can have two registrations for **AuditRecorder**:

- **primaryAudit** used for recording business events; within this binding, all consumers share one instance.
- **secondaryAudit** used for recording administrative events; this binding also reuses one instance, but a different instance.

Thus, **the same type** can still have **multiple singleton-scoped instances**, because uniqueness is evaluated **per binding**. For example, in Spring, a singleton bean normally means **one instance per bean definition within one application context**. Two bean definitions of the same class or two different application contexts can have different instances. You should not infer JVM-wide rules solely from an annotation name.

### Independent Containers and Sharing Relationships

```mermaid
flowchart LR
    A["Container A"] --> AB["Binding audit"]
    AB --> AI["AuditRecorder A"]
    B["Container B"] --> BB["Binding audit"]
    BB --> BI["AuditRecorder B"]
```

When each container **creates dependencies itself**, they usually own separate instances. However, if the composition root actively supplies **the same existing object** to both containers, they can still share that object. Scope describes the **reuse policy within a binding**, not a requirement that every container have distinct objects.

## 3. The Singleton Pattern Lives Inside the Class Itself

A common way to write the Singleton pattern:

```java
public final class GlobalAuditRegistry {
    private static final GlobalAuditRegistry INSTANCE =
            new GlobalAuditRegistry();

    private GlobalAuditRegistry() {
    }

    public static GlobalAuditRegistry getInstance() {
        return INSTANCE;
    }
}
```

Calls to **getInstance()** from code using the same class definition in the same class loader return the same object. The **private** constructor prevents external code from creating objects with a normal constructor; the **static final** field is initialized according to Java's class initialization rules.

A service using a Singleton directly might be written as:

```java
final class ShippingService {
    void ship() {
        GlobalAuditRegistry.getInstance();
        // Remaining operations...
    }
}
```

Here, the service **looks up a global dependency itself**. Its constructor does not reveal the need for a registry; tests struggle to supply a separate recorder. If the registry holds mutable state, multiple tests or multiple tasks can interfere with each other.

**Limits of uniqueness:** a static field is tied to **a class definition loaded by one class loader**. Different class loaders can load independent class definitions; separate JVMs or processes also do not share static memory. Some Singleton implementations must also watch out for reflection or serialization. Therefore, a JVM-local Singleton cannot be used to guarantee uniqueness across a distributed system.

Sometimes the Singleton pattern is implemented with an **enum** to leverage Java's built-in guarantees around instances, initialization, and serialization. Whether via an enum or a static field, this remains a **policy managed by the type itself**, distinct from the policy of a registration in a DI container.

## 4. Java 17 Practice: Simulating a Singleton-Scoped Binding

The following example uses a tiny **SingletonBinding<T>** class: the binding holds a factory, creates the instance at most once, and returns that object on subsequent requests. A **MiniContainer** holds two separate bindings of the same type, while **GlobalSingleton** demonstrates the Singleton pattern using a static field.

This is only a **simulation for learning**, not a complete DI container: there is no automatic dependency graph discovery, automatic qualifiers, cycle detection, or lifecycle callbacks. The goal is to observe **identity and reuse scope**. Save the full code to **Main.java**:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

// Each binding manages at most one instance.
final class SingletonBinding<T> {
    private final Supplier<? extends T> factory;
    private T instance;
    private boolean initialized;

    SingletonBinding(Supplier<? extends T> factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    synchronized T get() {
        if (!initialized) {
            instance = Objects.requireNonNull(
                    factory.get(), "factory result");
            initialized = true;
        }
        return instance;
    }
}

// An ordinary class that does not impose the Singleton pattern on itself.
final class AuditRecorder {
    private final AtomicInteger events = new AtomicInteger();

    void record(String event) {
        Objects.requireNonNull(event, "event");
        events.incrementAndGet();
    }

    int eventCount() {
        return events.get();
    }
}

final class BillingService {
    private final AuditRecorder audit;

    BillingService(AuditRecorder audit) {
        this.audit = Objects.requireNonNull(audit, "audit");
    }

    void charge() {
        audit.record("charged");
    }
}

final class ShippingService {
    private final AuditRecorder audit;

    ShippingService(AuditRecorder audit) {
        this.audit = Objects.requireNonNull(audit, "audit");
    }

    void ship() {
        audit.record("shipped");
    }
}

// Each MiniContainer owns two bindings of the same type AuditRecorder.
final class MiniContainer {
    private final SingletonBinding<AuditRecorder> primaryAudit =
            new SingletonBinding<>(AuditRecorder::new);
    private final SingletonBinding<AuditRecorder> secondaryAudit =
            new SingletonBinding<>(AuditRecorder::new);

    AuditRecorder primaryAudit() {
        return primaryAudit.get();
    }

    AuditRecorder secondaryAudit() {
        return secondaryAudit.get();
    }

    // Services are created on demand but receive the same primaryAudit.
    BillingService billing() {
        return new BillingService(primaryAudit());
    }

    ShippingService shipping() {
        return new ShippingService(primaryAudit());
    }
}

// Singleton pattern: the class itself manages a static access point.
final class GlobalSingleton {
    private static final GlobalSingleton INSTANCE = new GlobalSingleton();

    private GlobalSingleton() {
    }

    static GlobalSingleton getInstance() {
        return INSTANCE;
    }
}

public class Main {
    public static void main(String[] args) {
        MiniContainer first = new MiniContainer();

        AuditRecorder a1 = first.primaryAudit();
        AuditRecorder a2 = first.primaryAudit();
        check(a1 == a2,
                "Same binding in a container must return the same instance");

        BillingService billing = first.billing();
        ShippingService shipping = first.shipping();
        billing.charge();
        shipping.ship();
        check(a1.eventCount() == 2,
                "Both services must use the same recorder");

        // Same type, but belonging to two independent singleton bindings.
        AuditRecorder secondary = first.secondaryAudit();
        check(a1 != secondary,
                "Two bindings of the same type can have two instances");
        check(secondary == first.secondaryAudit(),
                "The second binding also reuses its instance");
        check(secondary.eventCount() == 0,
                "The second binding does not receive the first binding's events");

        // A new container has a new set of bindings.
        MiniContainer second = new MiniContainer();
        check(first.primaryAudit() != second.primaryAudit(),
                "Two containers create separate instances");

        // Singleton pattern does not depend on MiniContainer.
        GlobalSingleton global1 = GlobalSingleton.getInstance();
        GlobalSingleton global2 = GlobalSingleton.getInstance();
        check(global1 == global2,
                "Singleton pattern shares an instance within the class loader");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run with **JDK 17 or higher**:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
PASS
```

Verified scenarios:

1. Two resolutions of **primaryAudit** in the same container return **the same identity**.
2. **BillingService** and **ShippingService** receive the same recorder, so the total event count is 2.
3. **primaryAudit** and **secondaryAudit** have **two separate instances** despite having the same type; each binding still reuses its own object.
4. Two independent **MiniContainer** instances create two separate recorders.
5. **GlobalSingleton.getInstance()** relies on a static field, not on the lifecycle of MiniContainer.

The **==** operator on references checks **identity**. Do not substitute **equals()** if you want to know whether two variables point to the exact same object; two objects can be equal by value while still having different identities.

**SingletonBinding.get()** uses **synchronized** to ensure instance creation does not run concurrently multiple times on the same binding. This **does not** make every method of the returned dependency thread-safe. The recorder in this example uses **AtomicInteger** to count events; a recorder writing to a mutable list or using a network client still requires separate evaluation.

## 5. Scope Determines Reuse Boundary and Lifecycle

A singleton-scoped object is created or provisioned according to container rules and reused within that **context boundary**. When the context ends, the container **may** support lifecycle callbacks, closing dependencies, or running cleanup **according to its specific contract and configuration**. Not every container automatically calls **close()** on every registered object.

A static instance following the Singleton pattern is usually kept until the class/class loader is no longer in use or the program exits. If the instance holds sockets, files, thread pools, or resources that must be released earlier, the class or coordinating code must provide an explicit cleanup mechanism. The Singleton pattern does not bring a lifecycle manager with it.

| Characteristic | Singleton-scoped binding | Static instance of Singleton pattern |
| --- | --- | --- |
| **Initialization** | Eager or lazy depending on container and configuration | Depends on implementation; `static final` is created when the class is initialized |
| **Reuse** | Resolutions of the same binding/context | Accesses to the same static point of the class |
| **End of lifecycle** | Usually tied to context and lifecycle contract | Usually tied to the class/class loader or custom cleanup |
| **Swapping implementations** | Change registration at the composition root | Services calling the static class directly require redesign or an added abstraction |
| **Multiple configurations in one JVM** | Multiple contexts/bindings can have separate instances | A static access point usually makes creating differently configured instances harder |

### A Singleton-Scoped Dependency Does Not Turn Every Consumer Into a Singleton

The container can create a new **BillingService** on every resolution while still injecting the same **AuditRecorder**. Conversely, a singleton-scoped service can also handle request-scoped dependencies **when access is designed properly**, such as receiving context via parameters or a scoped provider.

A common mistake is **a singleton service retaining the first request's RequestContext** in a field and accidentally reusing that data for subsequent requests. Request context must remain per-request even when the service is reused application-wide.

```mermaid
flowchart TD
    App["Application context"]
    Service["Singleton-scoped service"]
    RequestA["Request A"]
    RequestB["Request B"]
    ContextA["RequestContext A"]
    ContextB["RequestContext B"]
    App --> Service
    App --> RequestA
    App --> RequestB
    RequestA --> ContextA
    RequestB --> ContextB
    RequestA -->|"passes context on call"| Service
    RequestB -->|"passes context on call"| Service
```

In this diagram, the service is reused while **the context always belongs to its individual request**. DI containers may provide request scope or scoped providers, but understanding this boundary properly before using a container is essential.

## 6. The Singleton Pattern Does Not Create Dependency Injection

Compare two designs:

```java
// Hidden dependency: the service looks up global state itself.
final class BadService {
    void execute() {
        GlobalSingleton.getInstance();
    }
}
```

```java
// Explicit dependency: the caller injects the collaborator via constructor.
final class BetterService {
    private final AuditRecorder audit;

    BetterService(AuditRecorder audit) {
        this.audit = java.util.Objects.requireNonNull(audit, "audit");
    }

    void execute() {
        audit.record("executed");
    }
}
```

The second snippet uses **constructor injection**: the composition root can pass a shared instance to multiple services, supply an isolated recorder for a test, or swap in a different implementation. **AuditRecorder** does not need to know how many instances the application wants.

The Singleton pattern and DI **are not mutually exclusive**: you can register **GlobalSingleton.getInstance()** in a container and inject that instance into services. Yet in that case, uniqueness comes from **the class's static field**, while DI solves **how the object is provided** to consumers. If the class already enforces one global instance, the container cannot magically make it create multiple independent configurations for tests or tenants.

You should not force every object to become a Singleton. Creating an **ArrayList**, value objects, or collaborators at the composition root using **new** can all be appropriate. DI/IoC separates **usage rights** from **the authority to choose and wire** collaborators that need external control.

## 7. Sharing an Object Does Not Automatically Guarantee Thread Safety

Singleton scope only governs **quantity and reuse scope**; it **does not** guarantee that operations on the instance are safe under multithreading.

```java
final class UnsafeCounter {
    private int count;

    void increment() {
        count++; // Not an atomic operation under multithreading.
    }

    int value() {
        return count;
    }
}
```

If multiple requests call **increment()** concurrently, updates can be lost. Having the container create only one instance does not solve race conditions. Depending on the contract, consider immutable objects, **AtomicInteger**, synchronization locks, or shorter lifetimes.

Before sharing a dependency, determine:

1. Does it have mutable state? Does that state belong to the **application**, **user**, **request**, or **transaction**?
2. Can it be called simultaneously by multiple threads? What does the implementation's thread-safety contract state?
3. Does it hold sockets, executors, connection pools, or files that must be closed? **Who is responsible for closing them?**
4. Is it shared across application contexts or tenants? Is there a risk of leaking state?

A connection pool designed for multiple threads can be shared at application scope, whereas a database connection or request-scoped transaction/session is usually **unsuitable for application-wide sharing**. Sharing a pool/factory differs from sharing an active connection/session performing work.

## 8. Testing Behavior and Testing Scope Are Two Different Tasks

**Unit tests for a service** focus on behavior: pass a fake recorder via the constructor, invoke the functionality, and check how many times events were recorded. They can run in plain Java without a container.

**Wiring and scope tests** focus on how objects are assembled: do two consumers receive the exact same object; are two bindings that should be separate actually separate; does a new context create a new instance as expected; is lifecycle cleanup executed per contract?

Two services can pass every individual unit test, yet the application still fails if the composition root accidentally passes **two different recorders**, preventing events from being aggregated in one place. That is why object graph relationships must be verified separately.

A Singleton pattern with mutable state can allow data from one test to linger into the next test in the same class loader. With a typical singleton-scoped binding, a test can create a new context to obtain a fresh object, **provided** the context creates the instance itself rather than pointing to an existing global Singleton.

## 9. Common Misunderstandings

| Misconception | Accurate understanding |
| --- | --- |
| “A singleton annotation guarantees one object across the entire JVM.” | Scope must be evaluated according to the container's **binding/context**. |
| “The Singleton pattern and singleton scope only differ in syntax.” | They differ in **where identity is controlled**, configurability, and lifecycle. |
| “A container needs a class with a private constructor to create a singleton.” | A container can manage classes with ordinary public constructors. |
| “A singleton is naturally thread-safe.” | A single shared instance can still suffer data races on mutable state. |
| “With the same class, all singleton beans are the same object.” | Two bean definitions/registrations can have two instances. |
| “Singletons are always closed automatically when no one uses them.” | Cleanup must be designed and configured according to the lifecycle contract. |
| “The DI container automatically solves every scope bug.” | Wrong scope, retaining request context too long, or closing resources early remain architectural mistakes. |

## 10. Practice Exercises

**Exercise 1 — Two contexts:** rerun the example with two **MiniContainer** instances and compare recorder references. Explain why the two objects differ even though they have the same class and both belong to singleton-scoped bindings.

**Exercise 2 — Two bindings of the same type:** modify **primaryAudit** and **secondaryAudit** to record two kinds of events. Verify that each binding has a stable instance while the two counters do not affect each other.

**Exercise 3 — Remove hidden dependency:** a **ReportService** calls **MetricsRegistry.getInstance()** directly inside a method. Refactor it so the service receives **MetricsRecorder** via constructor and the composition root provides the instance. Write a unit test with a fake.

**Exercise 4 — Choose scope:** propose a scope for an immutable **Clock**, a connection pool, a **RequestContext** holding user info, an open transaction, and a stateless formatter. Explain the thread-safety and ownership conditions.

**Exercise 5 — Lifecycle:** a container creates a network client and injects it into three services. What happens if one service closes the client itself while the remaining services are still using it? Identify the appropriate place to manage lifecycle.

## 11. Self-Check Questions

**Question 1.** Is it valid for a class with a public constructor to be managed by a container with singleton scope? **Yes.** Scope is decided by the container/binding; the class does not need to implement the Singleton pattern.

**Question 2.** Must two contexts declaring a singleton-scoped **AuditRecorder** always return the same object? **No.** If each context creates its own dependencies, they have separate instances; passing an existing instance to both is a different wiring choice.

**Question 3.** Does **GlobalSingleton.getInstance()** guarantee a single instance across all JVMs? **No.** Statics are not shared across JVMs, and different class loaders can also load independent class definitions with the same name.

**Question 4.** Can two singleton bindings of the same type produce two instances? **Yes.** Uniqueness usually applies per binding/bean definition.

**Question 5.** Can a singleton service handle request context? **Yes**, if it receives the proper per-request context via parameters or a scoped provider, rather than retaining one request's context long-term in a shared field.

**Question 6.** Why is a singleton-scoped object not inherently thread-safe? **Because** the container controls creation/reuse, while methods operating on mutable state can still be called concurrently and race.

## Key Takeaways

- **DI container singleton scope** is a policy of reusing one instance per **binding within a container/context boundary**. Multiple instances of the same type can exist across different bindings or contexts.
- **The Singleton pattern** puts instance control and access inside **the class/type itself**, typically using a static field; uniqueness has limits tied to implementation mechanisms such as the class loader.
- **Constructor injection and the composition root** allow sharing one exact instance without forcing the class into the Singleton pattern, making substitution and testing easier.
- **Scope does not guarantee thread safety** and does not automatically determine ownership, resource closing timing, or request/transaction boundaries.
- Practicing manual wiring and verifying **object identity** in plain Java helps build an accurate understanding of scope before scaling up to a DI container.
