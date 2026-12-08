# Setter and Property Injection

In Java, an object can receive collaborators from the outside via a constructor, via a setter method, or via a property-assignment mechanism supported by a framework. All three can serve **Dependency Injection (DI)**: separating the class that *uses* a dependency from the place that *creates and wires* it. However, they establish different guarantees regarding object validity, configuration timing, and mutability after initialization.

This lesson belongs to the **Injection Methods** chapter of the **DEPENDENCY_INJECTION** module. We will practice **setter injection** in plain Java, distinguish it from **property/field injection**, explore its relationship with **Inversion of Control (IoC)** and the **composition root**, and evaluate its impact on scope, lifecycle, and testing before approaching a DI container.

## 1. What is setter injection?

**Setter injection** is when an object receives a collaborator through a public setter method, typically named `setXxx(...)`, after the object has already been created:

```java
final class ReportService {
    private ReportExporter exporter;

    public void setExporter(ReportExporter exporter) {
        this.exporter = java.util.Objects.requireNonNull(exporter, "exporter");
    }
}
```

Here, `ReportExporter` is a collaborator type declared elsewhere. The snippet above illustrates the assignment mechanism; on its own, it does not form a complete program.

The typical usage sequence is:

1. The composition root creates `ReportService`.
2. The composition root creates or obtains an appropriate `ReportExporter`.
3. The composition root calls `service.setExporter(exporter)`.
4. The application invokes the business operations of `service`.

The `ReportService` class **does not `new` the exporter itself**. The wiring site has the authority to supply a real implementation, a mock/fake, or an alternative implementation. This is DI and demonstrates IoC over the decisions of creating, selecting, and wiring collaborators.

Unlike constructor injection, setter injection creates a window of time during which the object **already exists but is not necessarily fully configured**. If `exporter` is required and has no default value, calling a business method too early can fail. If the setter is called again later, the behavior of subsequent calls may change.

## 2. Distinguishing setter, property, and field injection

In documentation and frameworks, the term *property injection* sometimes means **configuring properties via setters**, and at other times is used more broadly to refer to a container populating an object's properties. You need to inspect the actual mechanism rather than assuming all assignment approaches work the same way.

| Dependency provision method | Injection target | Characteristics |
| --- | --- | --- |
| **Constructor injection** | Constructor parameters | Suitable for required dependencies; the object can be created with all collaborators from the start |
| **Setter injection** | A method such as `setExporter(...)` | Suitable for optional configuration or dependencies that need to change after creation; can introduce an unconfigured state |
| **Property injection via setter** | JavaBeans property with a corresponding setter | Mechanically, this is usually setter injection; the container or wiring code calls the setter |
| **Field injection** | Direct assignment to a field, typically via reflection/container | No public setter required, but dependencies are harder to see in the creation API and harder to supply manually in tests |

In JavaBeans, a property named `exporter` can be represented by the methods `getExporter()` and `setExporter(...)`; there does not even need to be a field of the same name. **A Java field does not automatically become an injection point** merely because its name resembles a property. Plain Java does not provide a built-in mechanism to locate objects and assign them to fields upon seeing an arbitrary annotation.

An example of field injection commonly seen in applications using a DI container (illustrative code, requiring a library that provides the annotation and processing mechanism):

```java
class ReportService {
    @Inject
    private ReportExporter exporter;
}
```

`@Inject` here only expresses intent; an appropriate annotation library and a container or processor are required to perform the injection. Calling `new ReportService()` in plain Java **does not supply** `exporter` automatically. In this lesson, we call setters explicitly so that dependency provision can be observed and tested without a framework.

In addition, `setTimeoutMillis(int)` or `setEndpoint(String)` may accept **configuration values**, not necessarily a service object. They are setters syntactically, but should only be called *dependency injection* when that value is genuinely an external input/dependency that must be supplied according to the design.

## 3. Choosing setters when a collaborator is optional

A suitable case is a reservation service that must always store reservation information, while sending a receipt can be enabled or disabled. Storage capability is a **required dependency** and is received via the constructor. Receipt sending is an **optional configuration** with a safe default behavior of not sending; the program can supply a sender via a setter.

Save the entire program below into `SetterInjectionExample.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class SetterInjectionExample {
    interface ReservationStore {
        void save(String reservationCode);
    }

    interface ReceiptSender {
        void sendReceipt(String reservationCode);
    }

    static final class InMemoryReservationStore implements ReservationStore {
        private final List<String> savedCodes = new ArrayList<>();

        @Override
        public void save(String reservationCode) {
            savedCodes.add(reservationCode);
        }

        List<String> savedCodes() {
            return List.copyOf(savedCodes);
        }
    }

    static final class ConsoleReceiptSender implements ReceiptSender {
        @Override
        public void sendReceipt(String reservationCode) {
            System.out.println("Da gui bien nhan: " + reservationCode);
        }
    }

    static final class ReservationService {
        private final ReservationStore store;

        // Default: do not send receipt; this is an optional capability.
        private ReceiptSender receiptSender = reservationCode -> { };

        ReservationService(ReservationStore store) {
            this.store = Objects.requireNonNull(store, "store");
        }

        public void setReceiptSender(ReceiptSender receiptSender) {
            this.receiptSender =
                Objects.requireNonNull(receiptSender, "receiptSender");
        }

        void confirm(String reservationCode) {
            if (reservationCode == null || reservationCode.isBlank()) {
                throw new IllegalArgumentException("reservationCode is blank");
            }
            store.save(reservationCode);
            receiptSender.sendReceipt(reservationCode);
        }
    }

    public static void main(String[] args) {
        // Composition root: create, configure, and then put the service into use.
        InMemoryReservationStore store = new InMemoryReservationStore();
        ReservationService service = new ReservationService(store);

        service.confirm("R-001"); // Save without sending a receipt.

        ReceiptSender sender = new ConsoleReceiptSender();
        service.setReceiptSender(sender);
        service.confirm("R-002"); // Save and send a receipt.

        System.out.println("Da luu: " + store.savedCodes());
    }
}
```

Run with JDK 11 or later:

```bash
javac SetterInjectionExample.java
java SetterInjectionExample
```

Output:

```text
Da gui bien nhan: R-002
Da luu: [R-001, R-002]
```

In the example, both `ReservationStore` and `ReceiptSender` are explicit collaboration contracts. `ReservationService` does not know how to create `ConsoleReceiptSender`. Enabling receipt sending is decided at the composition root. The `confirm()` method still actively saves and then requests sending; IoC does not mean all business control flow must be handed over to a framework.

Intentional distinction: `store` is a `final` field present in every valid `ReservationService`; `receiptSender` has a default behavior and can be changed after creation. For business rules that require sending a receipt every time, a default *no-op* design could silently drop functionality. In that case, you should receive the sender via the constructor or have an explicit configuration verification mechanism.

## 4. Setters for required dependencies: the unready state

Suppose a service can only operate after being given a `PaymentGateway`. If a setter is used instead of a constructor, the object needs to block business calls before configuration:

```java
import java.util.Objects;

interface PaymentGateway {
    void charge(int amount);
}

final class PaymentService {
    private PaymentGateway gateway;

    public void setPaymentGateway(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    public void pay(int amount) {
        if (gateway == null) {
            throw new IllegalStateException(
                "PaymentGateway chua duoc cau hinh");
        }
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        gateway.charge(amount);
    }
}
```

Calling `new PaymentService().pay(100)` will throw an `IllegalStateException`; this error helps identify missing configuration, yet it still only occurs **at runtime**. A constructor `PaymentService(PaymentGateway gateway)` can require the creator to pass the argument immediately at instantiation, reducing the risk of using an unready instance. For dependencies that are required and stable throughout the lifecycle, **constructor injection is usually the easier-to-control default choice**.

Required setters may be used when constrained by an object-creation protocol, such as a framework requiring a no-argument constructor. In that case, you need clear rules for the initialization phase, checks for missing configuration, and guarantees that the object is not published to business code before configuration completes.

Minimal lifecycle diagram:

```mermaid
flowchart LR
    A["Create service"] --> B["Call setter"]
    B --> C["Verify configuration"]
    C --> D["Allow business usage"]
    A -. "If required dependency not yet provided" .-> E["Unready state"]
    E -. "Business method called too early" .-> F["Runtime error"]
```

## 5. Testing setter injection in plain Java

The best way to test is to create an object that records invocations rather than sending emails, making HTTP calls, or depending on real infrastructure. With setter injection, a test can configure a fake directly using the object's public API.

Create `SetterInjectionCheck.java` in the same directory as `SetterInjectionExample.java`:

```java
import java.util.ArrayList;
import java.util.List;

public final class SetterInjectionCheck {
    public static void main(String[] args) {
        SetterInjectionExample.InMemoryReservationStore store =
            new SetterInjectionExample.InMemoryReservationStore();
        SetterInjectionExample.ReservationService service =
            new SetterInjectionExample.ReservationService(store);

        List<String> receiptCodes = new ArrayList<>();
        service.setReceiptSender(receiptCodes::add);

        service.confirm("TEST-001");
        check(store.savedCodes().equals(List.of("TEST-001")),
            "Ma dat cho chua duoc luu dung");
        check(receiptCodes.equals(List.of("TEST-001")),
            "Bo gui chua nhan ma dat cho");

        boolean rejectedNull = false;
        try {
            service.setReceiptSender(null);
        } catch (NullPointerException expected) {
            rejectedNull = true;
        }
        check(rejectedNull, "Setter phai tu choi dependency null");

        SetterInjectionExample.ReservationService withoutSender =
            new SetterInjectionExample.ReservationService(store);
        withoutSender.confirm("TEST-002");
        check(store.savedCodes().equals(List.of("TEST-001", "TEST-002")),
            "Cau hinh tuy chon khong duoc chan thao tac luu");
        check(receiptCodes.equals(List.of("TEST-001")),
            "Service khac khong duoc dung nham sender da tiem");

        System.out.println("PASS: setter injection");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

```bash
javac SetterInjectionExample.java SetterInjectionCheck.java
java SetterInjectionCheck
```

Expected output: `PASS: setter injection`.

The test verifies four behaviors: data is still saved; the fake sender receives the right code; the setter rejects `null`; an instance without a configured sender still operates under the *do not send* policy. No DI container and no real network calls are needed. In a real product, separate integration tests must verify that `ConsoleReceiptSender`, an email adapter, or actual sending infrastructure works.

For field injection, substituting a fake in tests may require starting a container, using reflection, or adding separate configuration hooks. That is a practical reason to prefer public constructors/setters when classes need to be tested in plain Java.

## 6. Why must changing setters after initialization be handled carefully?

A public setter represents **reconfigurability**, not just an initial setup mechanism. If an object is actively serving requests, swapping the sender or repository mid-flight can cause unpredictable behavior:

- **Configuration timing:** a thread calling a business operation before the composition root calls the setter may observe the default state or fail due to a missing collaborator.
- **Consistency:** one call might use sender A, and the next call might use sender B. If the business logic requires an immutable configuration, this can be a design bug.
- **Thread safety:** mutable fields read/written from multiple threads without synchronization can cause visibility or consistency issues. Adding `volatile` can help make a new reference visible, but does not by itself guarantee the entire business operation is atomic.
- **Sharing scope:** an application-scoped service receiving a dependency carrying per-request data can retain the wrong data or use an expired object.
- **Resources:** replacing a dependency that owns connections, files, or threads may require rules for closing/reclaiming resources. A simple setter does not automatically manage the lifecycle of the old collaborator.

**Practical approach:** configure setters at the composition root **before publishing the object to components that use it**; avoid swapping collaborators while requests are running unless it is an intentional design requirement with proper synchronization and lifecycle management.

When configuration needs to change frequently, consider injecting a policy object with an API to query current data, or designing a dedicated configuration-update mechanism. Which approach to choose depends on the required level of consistency; do not simply expose setters on a shared singleton.

## 7. Setter injection, scope, and lifecycle in a DI container

A DI container can instantiate objects, call setters according to configuration, and manage lifecycles. However, container support for setter injection does not eliminate design questions:

| Scenario | Question to resolve |
| --- | --- |
| Service created fresh per request | Has the setter been called before the request accesses the service? |
| Singleton service | Is the injected dependency safe to share across multiple threads? |
| Dependency living only for a single request | Is it retained longer than the request when assigned to a longer-lived service? |
| Setter called again | Who is allowed to change it, when, and which version will in-flight calls see? |
| Dependency managing resources | Who closes the resources, and does replacing the reference leak resources? |

Containers may offer application/singleton, request, session, or custom scopes depending on the technology. There is no universal rule that every setter-injected dependency shares the same lifecycle as the receiving object. You must examine how the container actually creates proxies, supplies instances, and manages resources, especially when the two sides have different scopes.

In plain Java, the composition root does this explicitly. For example, `main()` creates a sender and calls `setReceiptSender` before letting the service handle calls. When moving to a container, the primary change is the **wiring mechanism**; requirements for validity, consistency, and lifecycle remain.

## 8. Choosing constructor, setter, or field injection?

Decide based on **the object's contract** before deciding how a framework will supply the dependencies:

| Criterion | Constructor injection | Setter injection | Field injection via container |
| --- | --- | --- | --- |
| Required dependencies | Usually the best fit | Can be used, but must guard against unready state | Requires the container to verify and assign properly before use |
| Optional dependencies | Use overloaded constructors/defaults when appropriate | Suitable if there is a clear, valid default | Can be supported, though configuration varies by container |
| Reconfiguration after initialization | Not directly via `final` references | Possible; requires concurrency and lifecycle management | May be difficult or unsupported as a public configuration API |
| Visibility of requirements in API | Visible in constructor signature | Visible in setters; calls can be missed | Usually requires reading annotations/fields and knowing the container |
| Testing without a framework | Pass fake at creation time | Call setter with fake | May require a container or reflection |
| Immutability of dependency references | Easy to enforce with `final` | Fields are typically mutable | Usually controlled by the container, depending on implementation |

Prefer **constructor injection** for components that are required and stable throughout the service's lifecycle. Use **setter injection** when a dependency is genuinely optional, has a valid default, or when integration requirements mandate instantiating first and configuring afterward. Limit **field injection** when an explicit instantiation API or plain Java testing is needed, as dependencies are hidden inside framework details.

Some pitfalls to avoid:

1. **Having a setter while still creating an implementation internally:** `setSender(...)` exists, yet `send()` calls `new MailSender()`; execution paths still depend on creation order and internal implementations.
2. **Required dependencies while merely hoping the framework remembers to call the setter:** missing configuration checks can cause late `NullPointerException` failures in business logic.
3. **Accepting `null` in a setter to disable a feature without clear specification:** the same `null` value is easily misinterpreted as missing configuration or intentional behavior. Have a default policy or an explicit enable/disable API.
4. **Too many setters on one service:** may indicate the class holds too many responsibilities or overly complex configuration. Review class boundaries rather than merely adding injection points.
5. **Passing the entire container/service locator into a class:** hides real dependencies behind lookup calls, diminishing the benefits of DI.

## 9. Applied exercise

An `InvoiceService` needs an `InvoiceStore` to save invoices, and optionally an `AuditLogger` if the deployment environment enables auditing. The object is used in an application handling multiple requests.

**Requirements:**

1. Use a constructor to receive `InvoiceStore`; use a setter to receive `AuditLogger` if this is genuinely an optional feature.
2. Define a valid default behavior when no logger is configured, such as a logger that records nothing.
3. Place creation and wiring in `main()`, without creating the logger directly inside the invoice-saving logic.
4. Write a fake `InvoiceStore` and a logger that records a list of events; verify that data is saved and logs are written only when the logger is enabled.
5. Explain why you should not call the setter again to swap the logger concurrently with running requests without a synchronization mechanism.

**Design hint:** `InvoiceService(InvoiceStore store)` creates a service with its required dependency; `setAuditLogger(AuditLogger logger)` configures optional behavior. If business policy mandates that every invoice must have an audit record, move `AuditLogger` to the constructor so no execution path can silently skip auditing.

**Key takeaway:** Setter injection is a valid form of DI, often useful for optional capabilities and post-creation configuration. Property injection can use setters or a container-defined mechanism; field injection requires framework support. Choose the injection point based on **requiredness, configuration timing, testability, scope, and lifecycle**, and let the composition root or DI container handle object creation and wiring.
