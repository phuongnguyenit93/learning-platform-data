# Interface Injection and Contracts for Dependency Provision

## 1. Context: providing dependencies through a mandatory contract

In **Dependency Injection (DI)**, an object receives the components it needs from outside, rather than creating or looking them up itself. This is a way of applying **Inversion of Control (IoC)**: instantiation and wiring are moved outside the consuming class, typically to the **composition root**.

There are multiple ways to supply dependencies to an object: passing through a constructor, via a setter method, or through **an interface dedicated to specifying the dependency-receiving operation**. The third approach is called **interface injection**.

With interface injection, the class **receiving the dependency** must implement an interface that declares the injection method. The assembler only needs to know that interface in order to invoke the method that supplies the dependency. Thus, the injection operation is described by a contract that can be verified at compile time.

Example of an injection contract:

```java
interface AuditSinkAware {
    void injectAuditSink(AuditSink auditSink);
}
```

To be supplied with `AuditSink` under this contract, the business class must `implements AuditSinkAware` and implement `injectAuditSink(...)`.

What to distinguish from the outset:

- **`AuditSink`** is the *contract of the service being used*: it describes what the activity-logging object is allowed to do.
- **`AuditSinkAware`** is the *contract of the object needing to receive the service*: it describes how to provide `AuditSink` to that object.
- Simply having a method named `setAuditSink` is **not enough** to count as interface injection. The defining characteristic is that **the receiving class implements an interface dedicated to injection**, and the assembler invokes it through that contract.

This lesson progresses from plain Java to the trade-offs of wiring timing, testability, scope, and lifecycle, before deciding whether a DI container is needed.

## 2. Structure and control flow

Suppose `OrderService` needs `AuditSink` to record confirmed order events.

```text
        COMPOSITION ROOT / INJECTOR
                 |
                 | create AuditSink
                 | create OrderService
                 | call injectAuditSink(...)
                 v
       AuditSinkAware (injection interface)
                 ^
                 | implements
             OrderService
                 |
                 | used in business logic
                 v
             AuditSink (service interface)
                 ^
                 | implements
          ConsoleAuditSink
```

This flow has four steps:

1. The wiring site creates an implementation of `AuditSink`.
2. The wiring site creates `OrderService`, at which point the object does not yet have its required dependency.
3. The assembler views `OrderService` through the `AuditSinkAware` type, then calls `injectAuditSink(...)`.
4. Once wired, the object can process business logic and use `AuditSink`.

The characteristic at step 2 introduces an important trade-off: **interface injection typically lets an object exist temporarily in a partially configured state**. If dependencies can be created right at object creation time, constructor injection usually avoids this intermediate state.

## 3. Complete example in plain Java

The example below uses no framework, container, or testing library. All of the following code belongs in `InterfaceInjectionDemo.java`:

```java
import java.util.Objects;

// Contract of the dependency used by business logic.
interface AuditSink {
    void record(String event);
}

// Contract for objects that NEED to receive the dependency.
interface AuditSinkAware {
    void injectAuditSink(AuditSink auditSink);
}

final class ConsoleAuditSink implements AuditSink {
    @Override
    public void record(String event) {
        System.out.println("AUDIT " + event);
    }
}

// The receiver must implement the injection contract.
final class OrderService implements AuditSinkAware {
    private AuditSink auditSink;

    @Override
    public void injectAuditSink(AuditSink auditSink) {
        Objects.requireNonNull(auditSink, "auditSink");

        // Choose a inject-exactly-once policy in this example.
        if (this.auditSink != null) {
            throw new IllegalStateException(
                    "AuditSink đã được cung cấp trước đó");
        }

        this.auditSink = auditSink;
    }

    void confirm(String orderId, long totalVnd) {
        // Prevent using the object before wiring finishes.
        if (auditSink == null) {
            throw new IllegalStateException(
                    "Chưa inject AuditSink cho OrderService");
        }
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("Mã đơn hàng không hợp lệ");
        }
        if (totalVnd <= 0) {
            throw new IllegalArgumentException("Tổng tiền phải dương");
        }

        auditSink.record("ORDER_CONFIRMED:" + orderId + ":" + totalVnd);
    }
}

public class InterfaceInjectionDemo {

    // Manual injector: depends on the injection interface.
    static void wireAuditSink(AuditSinkAware receiver, AuditSink sink) {
        receiver.injectAuditSink(sink);
    }

    public static void main(String[] args) {
        // Composition root: select, create, and wire components.
        AuditSink sink = new ConsoleAuditSink();
        OrderService orderService = new OrderService();

        wireAuditSink(orderService, sink);

        // Only use after injection has completed.
        orderService.confirm("ORDER-007", 250_000);
    }
}
```

Compile and run with a standard JDK:

```bash
javac InterfaceInjectionDemo.java
java InterfaceInjectionDemo
```

Output:

```text
AUDIT ORDER_CONFIRMED:ORDER-007:250000
```

### 3.1. The injection contract forces the class to implement the method

Because `OrderService implements AuditSinkAware`, Java requires this class to provide `injectAuditSink(AuditSink)` with a compatible signature. If the method is omitted without declaring the class `abstract`, the code will not compile.

The wiring code:

```java
static void wireAuditSink(AuditSinkAware receiver, AuditSink sink) {
    receiver.injectAuditSink(sink);
}
```

does not need to know whether `receiver` is `OrderService` or another class, as long as that class satisfies `AuditSinkAware`. This is the concrete benefit of an **explicitly typed injection contract**.

However, compile-time checking only proves the method exists. Java does not automatically guarantee that the method actually stores the dependency, checks for `null`, is called only once, or is always called **before** using the object. Those obligations belong to the design and the wiring process.

### 3.2. Inject-once policy

The example chooses a rule that `injectAuditSink` may only be called **once** to prevent replacing the dependency while the service is active. Attempting to call it a second time throws `IllegalStateException`.

This is **a decision of this example**, not a mandatory rule for all interface injection. A system might intentionally support reconfiguration, but then it must clearly specify whether changes are permitted while multiple threads are using the object, how in-flight requests are handled, and who is responsible for managing the lifecycle of the old dependency.

The object in the example is wired **before being put into use**. Do not invoke injection and business processing concurrently on the same object if it has not been safely published; the `null` check and inject-once guard here are not enough to make concurrent initialization thread-safe.

## 4. Testing interface injection with a fake

We replace `ConsoleAuditSink` with a fake that keeps track of received events. Create `InterfaceInjectionTest.java` in the same directory as the file above:

```java
final class RecordingAuditSink implements AuditSink {
    String lastEvent;
    int callCount;

    @Override
    public void record(String event) {
        lastEvent = event;
        callCount++;
    }
}

public class InterfaceInjectionTest {
    public static void main(String[] args) {
        OrderService service = new OrderService();

        // An uninjected object must reject processing.
        boolean rejectedBeforeInjection = false;
        try {
            service.confirm("ORDER-TEST", 100_000);
        } catch (IllegalStateException expected) {
            rejectedBeforeInjection = true;
        }
        if (!rejectedBeforeInjection) {
            throw new AssertionError("Thiếu kiểm tra trạng thái injection");
        }

        // Inject fake via the proper interface.
        RecordingAuditSink fake = new RecordingAuditSink();
        AuditSinkAware receiver = service;
        receiver.injectAuditSink(fake);

        service.confirm("ORDER-TEST", 100_000);
        if (fake.callCount != 1
                || !"ORDER_CONFIRMED:ORDER-TEST:100000"
                        .equals(fake.lastEvent)) {
            throw new AssertionError("Ghi sự kiện không đúng");
        }

        // The example requires injecting at most once.
        boolean rejectedSecondInjection = false;
        try {
            receiver.injectAuditSink(new RecordingAuditSink());
        } catch (IllegalStateException expected) {
            rejectedSecondInjection = true;
        }
        if (!rejectedSecondInjection) {
            throw new AssertionError("Không chặn inject lần thứ hai");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac InterfaceInjectionDemo.java InterfaceInjectionTest.java
java InterfaceInjectionTest
```

Output: `PASS`.

The test above verifies three properties: not usable before injection, business logic calls the fake collaborator properly, and no second injection is allowed. It does not prove that writing audits to a real system works properly; the real adapter still needs appropriate integration tests.

No mocking framework or DI container is required to practice interface injection. In terms of testing, the biggest difference compared to constructor injection is that the test must **create the object, inject, and only then use it**. Missing the middle step can produce errors that only surface at runtime.

## 5. How does interface injection differ from constructor injection and setter injection?

The three common injection approaches differ mainly in **where the contract is expressed** and **when the dependency is present**.

| Criterion | Constructor injection | Setter/method injection | Interface injection |
| --- | --- | --- | --- |
| Delivery mechanism | Via constructor parameters. | Via a public method, typically a setter. | Via a method declared in an **injection interface** implemented by the receiving class. |
| Mandatory contract of receiver | Constructor signature. | Method signature of the receiving class itself; no separate injection interface needed. | Interface specifying the injection method, checked by Java upon implementation. |
| State right after creation | Required dependencies are already present if the constructor succeeds. | Dependency may not be present yet. | Dependency may not be present before the injector calls the method. |
| Swapping dependency after creation | Usually unnecessary; can keep `final` fields. | Can be allowed, depending on design. | Depends on contract and implementation; re-injection is not allowed by default. |
| Additional complexity | Long constructors if a class has too many dependencies. | Must ensure configuration and usage ordering. | Requires an extra injection interface and wiring-order control. |
| Suitable scenarios | Most required business dependencies. | Optional components or controlled configuration changes. | Frameworks/plugins with a standard contract to supply dependencies after object creation. |

### 5.1. Constructor injection: required dependencies supplied immediately

With the same `AuditSink`, if constructor injection is used, `OrderService` can be written as:

```java
// Separate illustrative example; avoid duplicate class name in the same demo file.
final class ConstructorOrderService {
    private final AuditSink auditSink;

    ConstructorOrderService(AuditSink auditSink) {
        this.auditSink = java.util.Objects.requireNonNull(
                auditSink, "auditSink");
    }

    void confirm(String orderId, long totalVnd) {
        auditSink.record("ORDER_CONFIRMED:" + orderId + ":" + totalVnd);
    }
}
```

This class has no "created but not yet injected" state. A composition root can create `new ConstructorOrderService(sink)` and use it right away. This is normally the default choice for dependencies required for the class to function properly.

If you only need to ensure that `OrderService` receives `AuditSink` without special lifecycle or framework-dictated contract requirements, **interface injection adds an extra step that constructor injection can avoid**.

### 5.2. Setter injection: method called without requiring a separate interface

```java
final class SetterOrderService {
    private AuditSink auditSink;

    public void setAuditSink(AuditSink auditSink) {
        this.auditSink = java.util.Objects.requireNonNull(
                auditSink, "auditSink");
    }
}
```

This is setter injection when external code calls `setAuditSink(...)` to provide the dependency. There is no `AuditSinkAware` or equivalent interface that the class must implement.

If `implements AuditSinkAware` is added and `injectAuditSink(...)` is implemented properly, the design takes on the character of **interface injection**. The two approaches can use very similar-looking methods, but differ in that **interface injection standardizes the dependency-provision operation into a dedicated contract**.

### 5.3. DI containers and annotated methods

Some DI containers can invoke setters or methods marked with annotations, such as a method annotated with `@Inject` according to the appropriate library standard. **Annotation-based method injection is not inherently interface injection**: if the class does not implement an interface specifying the dependency-receiving operation, there is no `AuditSinkAware`-style contract as described in this lesson.

On the other hand, a framework may define callback interfaces that classes implement to receive framework-provided objects. That *can* take the form of interface injection, though you must inspect the exact contract and specific framework mechanism. Do not confuse receiving an entire container and calling `get(...)` everywhere with a good DI boundary: that easily turns into a **Service Locator**, hiding real dependencies and coupling business logic to the framework's lookup mechanism.

## 6. When does interface injection add value?

Interface injection fits best when **the party creating or managing objects has the authority to enforce a uniform injection contract**, especially if objects have already been instantiated before all dependencies are available.

### 6.1. Plugin or extension systems

For example, a plugin is instantiated by an extension mechanism using a no-argument constructor. Afterward, the host wants to provide an `AuditSink` to plugins that support audit logging:

```java
// Illustrates a host API, independent of any specific framework.
static void configurePlugin(Object plugin, AuditSink sink) {
    if (plugin instanceof AuditSinkAware) {
        ((AuditSinkAware) plugin).injectAuditSink(sink);
    }
}
```

The host does not need to know the concrete plugin class, only whether the plugin implements `AuditSinkAware`. However, if `AuditSink` is a **required dependency** for every plugin, calling injection conditionally and skipping classes that do not implement the interface will create latent bugs. In that case, the host should enforce a mandatory contract in the plugin API or report configuration errors immediately.

### 6.2. Objects created by a third party

There are cases where a library or framework controls instantiation while the application only receives the object afterward. If the constructor cannot be changed and there is a formal API for supplying dependencies, interface injection helps formalize that supplemental step.

However, before choosing this approach, check whether the framework already provides a constructor factory, adapter, or suitable lifecycle callback. Do not add a custom injection system when a well-designed creation mechanism already solves the problem.

### 6.3. Requiring a group of objects to implement the same dependency-provision operation

If multiple objects genuinely need a dependency serving the same role and the host is responsible for injecting it, sharing `AuditSinkAware` lets the host wire them through a single explicit type. Yet if objects have differing needs, an overly broad interface like `AllDependenciesAware` with dozens of methods creates coupling and hinders independent evolution.

Designs should favor **small, role-specific interfaces**; only classes that truly need `AuditSink` should have to implement `AuditSinkAware`.

## 7. Costs and limitations to recognize

### 7.1. Incomplete state and initialization order

The biggest risk of interface injection is that a class can be created before receiving its required dependencies. The object might be used too early, or some initialization path might forget to call the injector.

In the example, `confirm(...)` reports a clear error if `auditSink == null`. This is a runtime detection safeguard and cannot replace the guarantees of constructor injection. When using interface injection, you need **rules on when wiring completes** and fail-fast checks at usage boundaries or system startup.

### 7.2. Coupling from the injection interface

The receiving class must know about and implement `AuditSinkAware`. If this interface is defined by a framework, the class may become aware of that framework; switching frameworks will require changing the dependency-receiving code. If the interface is an application-owned contract, coupling to frameworks decreases, yet there are still extra types and methods to maintain.

The criterion is not "having an interface is good": ask **what practical benefit this contract brings to the assembler**. If the assembler only creates a single concrete class, interface injection may be redundant.

### 7.3. Consistency on re-injection and concurrent usage

If the injection method allows replacing the dependency after initialization, the object may observe two different implementations across calls. In a multi-threaded environment, overwriting the dependency reference also requires memory-safety mechanisms and proper synchronization rules.

The example in section 3 chooses to inject once and only publish the object after wiring completes. This choice makes behavior boundaries easier to reason about, yet **does not make the injection process itself thread-safe** if multiple threads arbitrarily call it concurrently.

### 7.4. Scope and lifecycle of collaborators

A dependency can be a shared object, a fresh object per task, or an object tied to a request. If a collaborator holding user state is injected into a service that persists across multiple requests, the risk of data leakage arises just as in other DI methods.

If a dependency owns files, connections, sockets, or executors, the contract must specify who creates and who closes them. Implementing `AuditSinkAware` **does not automatically transfer resource ownership** to `OrderService`, nor does it automatically call `close()`. A DI container can assist with lifecycle management, yet proper scopes and configuration are still required.

### 7.5. Testing and error visibility

Tests must remember to call the exact sequence `new` -> `inject` -> `use`. Unlike constructor injection, a test that accidentally omits the inject step still compiles and may only fail at runtime.

Therefore, an appropriate test suite should cover: behavior before injection, `null` checks, re-injection rules, execution with fakes, and attempting to initialize the entire object graph with the configuration used by the real application.

## 8. Guidelines for choosing an approach

| Scenario | Suggestion | Reason |
| --- | --- | --- |
| Dependency is needed for business logic to always work properly; you control object creation | **Constructor injection** | Makes requirements clear at initialization, allows `final` fields, avoids intermediate states. |
| Dependency is genuinely optional or needs late configuration, without a shared injection contract | **Setter/method injection** if there is a concrete benefit | Avoids adding an interface just to call a setter. |
| Host/plugin framework requires a group of objects to receive the same dependency type via a contract | **Interface injection** | Host can invoke injection through the interface and verify implementing classes at compile time. |
| Dependency creation and usage logic are mixed inside the business class | **Extract the composition root** first | Centralizes implementation choices, scope, and lifecycle outside business logic. |
| Large object graph, multiple scopes/configurations | **Consider a DI container** | A container can reduce manual wiring, though it is not required for DI. |
| Value object, DTO, or simple computation with no swappable collaborators | **Instantiate directly** | Avoids pointless complexity. |

You can ask yourself four questions before choosing interface injection:

1. **Who creates the dependency-receiving object?** Is it truly impossible to use a constructor to receive the dependency upfront?
2. **Who calls the injection method?** Is there an injector or framework that needs to work with multiple implementations through a single contract?
3. **When is the object valid for use?** Is injection completion guaranteed, and are missing dependencies reported early?
4. **Who manages scope, replacement, and disposal of the dependency?** Are those rules documented and properly tested?

If the answers to the first two questions do not demonstrate a real need, constructor injection is usually simpler and safer for required dependencies.

## 9. Practice exercise: designing an injection contract for a report processor

**Context:** a host instantiates `ReportProcessor` instances from plugins using a no-argument constructor. After creation, the host needs to supply a `ReportStore` so plugins can save results. Some plugins do not need to save data.

Complete the requirements:

1. Define `ReportStore` with a method `save(String reportId, String content)`.
2. Define `ReportStoreAware` with `injectReportStore(ReportStore store)`. Have `PersistingReportProcessor` implement this interface and describe its state before and after injection.
3. Write a `configurePlugin(Object plugin, ReportStore store)` method that checks `instanceof ReportStoreAware` and injects if supported.
4. Write a fake `ReportStore` that records the number of `save` calls to verify that the plugin uses the dependency properly.
5. Analyze what must change if **every plugin** is required to have a `ReportStore`, or if the host can pass the dependency into the constructor from the start.

**Self-review hint:** if saving reports only applies to some plugins, interface injection can serve as an optional host contract. If all plugins are required to receive `ReportStore`, the host needs a mandatory contract and explicit validation; using `instanceof` and silently skipping non-implementers will hide bugs. If the host actively constructs plugins with all dependencies via constructor, constructor injection usually expresses the requirements better.

**Key takeaway:** Interface injection is characterized by **a contract for the dependency-receiving object**. This mechanism allows an assembler to invoke the dependency-provision operation through a common type, but it also introduces an additional interface and a potentially unconfigured state. For most required dependencies in plain Java, prefer constructor injection at the composition root. Only use interface injection when host, plugin, or object lifecycle requirements genuinely call for a dedicated dependency-provision contract.
