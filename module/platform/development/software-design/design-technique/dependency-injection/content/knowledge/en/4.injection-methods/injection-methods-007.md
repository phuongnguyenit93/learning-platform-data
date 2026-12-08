# Distinguishing Methods That Receive Pre-Created Objects from Methods That Fetch Dependencies

In the **Injection Methods** chapter of the **Dependency Injection (DI)** module, there is one question to answer when reading any Java method: **is the object the method needs supplied from outside, or does the method itself find a way to obtain it?** Both styles can produce the same output, yet they differ in implementation substitutability, testability, and lifecycle management.

For example, a payment method needs `PaymentGateway`:

```java
// Approach A: receives a dependency created and chosen elsewhere.
String pay(String orderId, long amountVnd, PaymentGateway gateway) {
    return gateway.charge(orderId, amountVnd);
}

// Approach B: chooses and creates the dependency at the usage site.
String pay(String orderId, long amountVnd) {
    PaymentGateway gateway = new DemoPaymentGateway();
    return gateway.charge(orderId, amountVnd);
}
```

In approach A, the `gateway` parameter is the **path bringing the dependency into the method**. In approach B, the method both executes business logic and decides how to create the dependency. This is a distinguishing mark between **method injection** (passing a dependency via a method parameter) and **fetching dependencies internally** inside a method.

Lesson objectives:

- Look at a method's signature and body to determine whether dependency relationships are explicit.
- Distinguish passing an existing object from creating or looking up a new object.
- Understand why DI and **Inversion of Control (IoC)** separate *usage* from *creation and wiring*.
- Choose among method injection, constructor injection, and factories based on usage scope; test in plain Java before using a DI container.

## 1. Two different questions: "what is needed?" and "where to get it?"

A method performing business logic typically needs two kinds of information:

1. **Operation data**: order ID, amount, list of items, etc.
2. **Collaborators (dependencies)**: payment gateway, repository, notification service, system clock, etc.

Data values describe *what needs to be done*; dependencies provide *the capability to do it*. For example, `orderId` is data, whereas `PaymentGateway` is an object with `charge(...)` behavior. Not every object parameter is a dependency in the design sense: an `Order` is also an object, yet it may simply be input data.

Consider two designs:

```java
// Clearly states which collaborator is needed, without deciding who creates it.
void issue(Invoice invoice, InvoiceSender sender) {
    sender.send(invoice);
}

// Does not mention the collaborator in the signature and instantiates a concrete one.
void issue(Invoice invoice) {
    InvoiceSender sender = new SmtpInvoiceSender();
    sender.send(invoice);
}
```

*The snippet above illustrates signatures; types `Invoice` and `InvoiceSender` would be defined in an actual application.*

In the first design, the caller must provide a valid `sender`. The caller or an assembler higher up decides whether to use `SmtpInvoiceSender`, a logging sender, or a test double. In the second design, changing the sending mechanism usually forces modifying the method's code; a test can hardly avoid depending on the internal choice.

**"Pre-created object" does not necessarily mean created when the application starts.** It only needs to exist **before the method is called** and be passed in by the caller. That object could be created at program startup, at the start of a request, or right before a single operation.

## 2. Three ways a method receives or obtains a dependency

| Style | Where does the dependency appear? | Who picks the implementation? | Main consequence |
| --- | --- | --- | --- |
| **Method injection**: `run(input, gateway)` | Method parameter, typically typed as an interface | The caller or composition root | Clearly visible, swappable per call |
| **Self-instantiation**: `new DemoPaymentGateway()` inside `run` | Method body, referencing a concrete class directly | The method itself | Couples business logic to object creation decisions |
| **Self-lookup**: `GatewayRegistry.get()` inside `run` | Method body via registry/service locator/global | Registry and global configuration; the method decides to look it up | Dependency is hidden from the signature; tests depend on external state |

Diagram of **wiring authority**:

```mermaid
flowchart TD
    Root["Composition root / caller"]
    Impl["PaymentGateway already chosen and created"]
    Inject["checkout(..., gateway)"]
    New["checkout(...) calls new itself"]
    Locator["checkout(...) queries registry itself"]
    Registry["Service locator / registry"]
    Concrete["Concrete gateway class"]

    Root -->|"creates, selects"| Impl
    Root -->|"passes parameter"| Inject
    Impl -->|"is used by"| Inject
    New -->|"decides to create"| Concrete
    Locator -->|"implicitly looks up"| Registry
    Registry -->|"returns instance"| Locator
```

The deciding factor is not the presence of the `new` keyword anywhere in the program. **Somewhere still has to create objects.** The question is whether the decision to create and choose implementations sits inside the business code using the dependency, or is moved out to the **composition root** or a dependency-providing component with clear responsibility.

## 3. Plain Java example: comparing three methods executing the same logic

Put the following code in `MethodInjectionDemo.java`. The example runs standalone without any framework or DI container.

```java
import java.util.Objects;

public class MethodInjectionDemo {
    interface PaymentGateway {
        String charge(String orderId, long amountVnd);
    }

    static final class DemoPaymentGateway implements PaymentGateway {
        private int sequence = 0;

        @Override
        public String charge(String orderId, long amountVnd) {
            if (amountVnd <= 0) {
                throw new IllegalArgumentException("Amount must be positive");
            }
            sequence++;
            return "PAY-" + orderId + "-" + sequence;
        }
    }

    // Approach A: dependency is a parameter passed from outside.
    static final class InjectedCheckoutService {
        String checkout(String orderId, long amountVnd,
                        PaymentGateway gateway) {
            Objects.requireNonNull(gateway, "gateway");
            return gateway.charge(orderId, amountVnd);
        }
    }

    // Approach B: method creates a concrete gateway itself on each call.
    static final class SelfCreatingCheckoutService {
        String checkout(String orderId, long amountVnd) {
            PaymentGateway gateway = new DemoPaymentGateway();
            return gateway.charge(orderId, amountVnd);
        }
    }

    // Simple service locator example to show how the dependency is hidden.
    static final class GatewayRegistry {
        private static PaymentGateway current;

        static void set(PaymentGateway gateway) {
            current = Objects.requireNonNull(gateway, "gateway");
        }

        static PaymentGateway get() {
            return Objects.requireNonNull(
                    current, "GatewayRegistry has not been configured");
        }
    }

    // Approach C: method looks up a gateway registered elsewhere.
    static final class LocatingCheckoutService {
        String checkout(String orderId, long amountVnd) {
            return GatewayRegistry.get().charge(orderId, amountVnd);
        }
    }

    public static void main(String[] args) {
        // Composition root for approach A: select, create, and pass dependency.
        PaymentGateway sharedGateway = new DemoPaymentGateway();
        InjectedCheckoutService injected = new InjectedCheckoutService();

        System.out.println(injected.checkout("O-101", 120_000, sharedGateway));
        System.out.println(injected.checkout("O-102", 150_000, sharedGateway));

        SelfCreatingCheckoutService selfCreating =
                new SelfCreatingCheckoutService();
        System.out.println(selfCreating.checkout("O-103", 120_000));
        System.out.println(selfCreating.checkout("O-104", 150_000));

        // Only to illustrate service locator; not a recommended pattern.
        GatewayRegistry.set(new DemoPaymentGateway());
        LocatingCheckoutService locating = new LocatingCheckoutService();
        System.out.println(locating.checkout("O-105", 120_000));
    }
}
```

Compile and run with the JDK:

```bash
javac MethodInjectionDemo.java
java MethodInjectionDemo
```

Output:

```text
PAY-O-101-1
PAY-O-102-2
PAY-O-103-1
PAY-O-104-1
PAY-O-105-1
```

### 3.1. Why do the results differ?

- Both calls to `InjectedCheckoutService.checkout` receive **the same instance** `sharedGateway`, so the gateway's counter increases from 1 to 2. Sharing is a decision made by the **caller**.
- Both calls to `SelfCreatingCheckoutService.checkout` run `new DemoPaymentGateway()` each time, so each separate gateway starts with a counter of 0. The method decided both the **concrete type** and **per-call instantiation**.
- `LocatingCheckoutService.checkout` has no gateway parameter yet still depends on it. If `GatewayRegistry` has not been configured, the method throws an error at runtime; the signature does not warn callers of this requirement.

The example uses a counter to highlight **object identity and sharing scope**; it does not imply a real payment gateway should generate transaction IDs using an in-memory counter.

### 3.2. Dependency relationships between types

```mermaid
flowchart LR
    Injected["InjectedCheckoutService"]
    SelfCreating["SelfCreatingCheckoutService"]
    Locating["LocatingCheckoutService"]
    Gateway["PaymentGateway"]
    Demo["DemoPaymentGateway"]
    Registry["GatewayRegistry"]
    Root["main / composition root"]

    Injected -->|"parameter + calls API"| Gateway
    SelfCreating -->|"new"| Demo
    Demo -.->|"implements"| Gateway
    Locating -->|"calls get()"| Registry
    Registry -->|"stores, returns"| Gateway
    Root -->|"new + passes"| Demo
    Root -->|"new + calls"| Injected
```

Even though the `PaymentGateway` interface exists in the system, the **self-creating method** still references the `DemoPaymentGateway` implementation directly. The **lookup method** merely routes the dependency through an intermediary layer: the required gateway information no longer appears in the `checkout` signature.

## 4. Method injection is not "creating dependencies via a method"

In DI practice, "method injection" usually refers to **supplying a dependency to a method via a parameter**. Some frameworks also use related names for setters or container-invoked configuration methods; always check the specific framework's definition. In this plain Java lesson, we primarily examine **dependencies passed via parameters on each call**.

```java
void exportReport(Report report, ReportWriter writer) {
    writer.write(report);
}
```

Here:

- `report` is primarily the data for the operation.
- `writer` is the collaborator providing report-writing behavior.
- The method **uses** `writer`, while the responsibility for selecting and creating it belongs to the caller.
- If `writer` holds resources that must be closed, passing the parameter **does not automatically transfer ownership**. There must be a contract specifying who manages its lifecycle.

Even if a caller writes `service.exportReport(report, new FileReportWriter(...))`, the dependency is still passed via a parameter to the receiving method. However, the call site itself is now tied to a concrete implementation; instantiation decisions should be placed at an appropriate wiring boundary if substitution or resource management is needed.

### Passing a parameter does not determine lifetime scope

```java
PaymentGateway first = new DemoPaymentGateway();
PaymentGateway second = new DemoPaymentGateway();

service.checkout("O-201", 100_000, first);
service.checkout("O-202", 200_000, second);
service.checkout("O-203", 300_000, first);
```

The same parameterized method can use different instances per call or reuse a single instance. **Method injection does not inherently imply a "transient" scope**; the place that creates and passes the dependency decides that.

## 5. Constructor injection or method injection?

Both can separate using a dependency from creating it. The main difference lies in **how long and over what scope the receiving object retains the dependency**.

| Criterion | Constructor injection | Method injection |
| --- | --- | --- |
| Provision style | `new Service(gateway)` | `service.run(input, gateway)` |
| Provision timing | When creating the service | On each method invocation |
| Suitable for | Required dependencies stable for most of the service's lifecycle | Dependencies varying by operation, or needed by only one method |
| Signature reveals | Requirements to create a valid instance | Requirements to perform each operation |
| Usage pattern | Service typically stores it in a field | Method may use it only during the call |
| Design risk | Retaining short-lived dependencies inside a long-lived service | Long parameter lists; callers must supply everything |

Example switching from method injection to constructor injection when the gateway is a stable collaborator:

```java
final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = java.util.Objects.requireNonNull(gateway);
    }

    String checkout(String orderId, long amountVnd) {
        return gateway.charge(orderId, amountVnd);
    }
}
```

In the snippet above, `PaymentGateway` belongs to the required dependency set of the **`CheckoutService` instance**. Conversely, if each transaction actively chooses a different gateway based on allowed input, method injection can express that variation more easily.

**Do not use method injection merely to avoid declaring required dependencies in the constructor.** If a service always needs the exact same dependency on every call, forcing repeated parameter passing makes the API cumbersome. Similarly, do not push a request-scoped dependency into the constructor of an application-lived singleton.

## 6. Testing: explicit behavior is easier to isolate

With method injection, a test can create a test double itself and pass it into a single call. There is no need to modify global variables or set up a registry.

Create `MethodInjectionTest.java` in the same directory as `MethodInjectionDemo.java`:

```java
public class MethodInjectionTest {
    static final class RecordingGateway
            implements MethodInjectionDemo.PaymentGateway {
        String receivedOrderId;
        long receivedAmount;
        int calls;

        @Override
        public String charge(String orderId, long amountVnd) {
            receivedOrderId = orderId;
            receivedAmount = amountVnd;
            calls++;
            return "FAKE-TX";
        }
    }

    public static void main(String[] args) {
        RecordingGateway fake = new RecordingGateway();
        MethodInjectionDemo.InjectedCheckoutService service =
                new MethodInjectionDemo.InjectedCheckoutService();

        String result = service.checkout("O-900", 99_000, fake);

        if (!"FAKE-TX".equals(result)
                || !"O-900".equals(fake.receivedOrderId)
                || fake.receivedAmount != 99_000
                || fake.calls != 1) {
            throw new AssertionError("Gateway was not used as expected");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac MethodInjectionDemo.java MethodInjectionTest.java
java MethodInjectionTest
```

Output: `PASS`.

This test proves one exact thing: `InjectedCheckoutService` uses the **passed-in gateway object** to process the transaction. Because the fake is an object controlled by the test, it can record arguments and call counts without connecting to a real payment gateway.

With `SelfCreatingCheckoutService`, doing the same thing requires changing the design, intercepting object creation, or using more complex testing techniques. With `LocatingCheckoutService`, the test can call `GatewayRegistry.set(fake)` but will mutate **shared state**: other tests can be affected if state is not restored. Under parallel execution, a mutable global registry also introduces data race hazards.

## 7. Methods "fetching" via an injected factory: a distinct case to understand properly

Not every call creating an object **inside** a method violates DI. There is a major difference between:

```java
// Hidden dependency coupled to the usage site:
InputStream input = GlobalStorage.open("orders.csv");
```

and:

```java
// Factory is an explicit injected dependency:
// input is created according to the operation's needs.
InputStream input = sourceFactory.open("orders.csv");
```

The following plain Java example clarifies the difference:

```java
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

interface SourceFactory {
    InputStream open(String name) throws IOException;
}

final class ImportService {
    private final SourceFactory sourceFactory;

    ImportService(SourceFactory sourceFactory) {
        this.sourceFactory = Objects.requireNonNull(sourceFactory);
    }

    long countBytes(String name) throws IOException {
        // Open a resource for this operation, then close it within the proper scope.
        try (InputStream input = sourceFactory.open(name)) {
            long count = 0;
            while (input.read() != -1) {
                count++;
            }
            return count;
        }
    }
}
```

Here `ImportService` **has an explicit dependency requirement** on `SourceFactory`, supplied via its constructor. The `countBytes` method actively asks the factory to create a new `InputStream` when needed; yet it **does not decide the factory's implementation**. It also owns the stream it receives **under the assumed contract of `SourceFactory.open`** and closes it via `try-with-resources`.

For this design to be sound, the contract documentation of `SourceFactory.open` must specify that the returned stream becomes the caller's responsibility and must be closed. If the factory returns a shared resource that must not be closed, that convention would no longer hold.

This approach is especially useful for resources that must be created per operation, such as streams, transactions, sessions, or request-bound objects. **A DI container is not required**: the composition root can pass a `SourceFactory` implementation in plain Java.

### When is `new` inside a method still reasonable?

`new` is not an automatic error signal. Creating local data objects such as `new StringBuilder()` or `new ArrayList<>()` is usually a normal implementation detail. What to examine is **whether the created object is an external collaborator/integration point that needs to be substituted, controlled, or lifecycle-managed**. For instance, a database connection adapter requires a different configuration policy than a temporary buffer living only within one call.

## 8. Lifecycle, sharing, and safety when passing dependencies

Passing a dependency to a method passes a **reference value**. It does not copy the object, does not automatically close resources, and does not transfer ownership under Java language rules.

Suppose two calls use the same gateway:

```java
PaymentGateway gateway = new DemoPaymentGateway();
service.checkout("O-301", 100_000, gateway);
service.checkout("O-302", 200_000, gateway);
```

Both observe the state of a single instance. If the gateway has mutable state, thread safety under concurrent calls must be considered. If the gateway has `close()` or holds connections, you must specify **who creates, who uses, and who closes**. A method that only receives a reference is normally understood to *borrow* the dependency per contract; it should not close a shared dependency managed by the caller.

| Case | Design suggestion | What must be guaranteed |
| --- | --- | --- |
| Same gateway used for multiple operations | Constructor injection or pass one instance across multiple calls | Gateway is suitable for shared state and concurrency |
| Each operation needs a different gateway | Method injection | Caller picks the right implementation and manages lifecycle |
| Each operation needs a fresh stream | Inject a factory, create stream within operation scope | Factory contract specifies who closes the stream |
| Long-lived service, yet resource only lives per request | Pass per call or use scoped factory/provider | Do not retain references after the request ends |
| Dependency with sensitive configuration or expensive resources | Create/wire at a responsible boundary | Do not arbitrarily instantiate repeatedly on every call |

A **composition root** is where core collaborators are instantiated, sharing is decided, and they are handed to consumers. When scaling up to a DI container, the container can help instantiate objects and manage scopes, yet responsibility for defining boundaries remains with the application design.

## 9. How to read and improve code that "fetches" dependencies itself

If you encounter a method like this:

```java
public void sendReceipt(String orderId) {
    EmailSender sender = EmailSenderSingleton.getInstance();
    sender.send(orderId);
}
```

Analyze it step by step:

1. **Identify the collaborator**: `EmailSender` is the service used to send receipts.
2. **Find the dependency-acquisition decision**: the `getInstance()` call sits right inside the method; this is a hidden relationship with a singleton/service locator.
3. **Determine the true scope**: is the sender shared or holding resources? Who closes it? The current code gives no clear answer.
4. **Choose the dependency injection point**: if the sender is stable throughout the handler object's lifetime, use constructor injection; if it changes per operation, consider a method parameter.
5. **Move implementation selection outside**: the composition root or caller supplies the sender.
6. **Write tests using a fake**: verify the right method, data, and call count without using a global singleton.

Refactor to method injection when sender selection needs to vary per call:

```java
public void sendReceipt(String orderId, EmailSender sender) {
    java.util.Objects.requireNonNull(sender, "sender");
    sender.send(orderId);
}
```

*The `EmailSender` and `EmailSenderSingleton` snippets in this section illustrate the refactoring technique; they do not belong to the standalone runnable program in section 3.*

Changing the signature may require updating callers. That very cost often reveals that the dependency was previously **hidden**: now the requirement to supply a sender is expressed directly at the usage site.

### Common misconceptions

- **"Having an interface means you already have DI."** Not enough: if the method still calls `new` or looks up a concrete implementation itself, dependency selection still resides at the usage site.
- **"Passing parameters is always method injection."** Data parameters are not necessarily dependencies. Method injection applies when the passed object provides a capability the consumer needs and is wired from outside.
- **"A method looking it up via a registry has no dependency."** The dependency still exists; it just does not appear on the API.
- **"If you use a factory, you have to create everything yourself inside the service."** A service can receive a factory via DI and request resource creation when needed. You must clearly understand ownership of the returned resource.
- **"Passing a dependency automatically transfers ownership."** Java only passes reference values; closing responsibility depends on contracts and lifecycle.
- **"Method injection replaces constructor injection in all cases."** The two solve different needs: per-call versus per-service-lifetime.

## 10. Practice exercises and self-assessment

**Exercise 1 — Classification.** Determine whether the dependency is explicit or hidden, and who chooses the implementation:

```java
// A
void print(Receipt receipt, Printer printer) {
    printer.print(receipt);
}

// B
void print(Receipt receipt) {
    Printer printer = PrinterRegistry.defaultPrinter();
    printer.print(receipt);
}

// C
void print(Receipt receipt) {
    Printer printer = new ConsolePrinter();
    printer.print(receipt);
}
```

**Hint:** A receives the dependency from the caller; B looks it up itself; C creates a concrete class itself. `Receipt` is data. B and C both have a dependency on the printer even though their signatures do not show it.

**Exercise 2 — Swapping implementations.** Starting from `MethodInjectionDemo`, create a `PaymentGateway` implementation that returns `"FAKE-OK"`. Pass it into `InjectedCheckoutService.checkout`; verify that `InjectedCheckoutService` needs no changes. Try doing the same with `SelfCreatingCheckoutService` and note why it cannot be done by swapping a parameter.

**Exercise 3 — Scope analysis.** A method `generateReport(report, writer)` receives a writer from the caller. The caller passes the same writer for five reports and closes the writer after the last report. Should the method close the writer after each report? **Hint:** no, if the contract is borrowing the writer; the caller owns it and needs to reuse it for subsequent reports.

**Exercise 4 — Choosing the injection method.** An `AuditService` always records events through the same `AuditLog` across its entire lifecycle. An `ExportService` receives a different `OutputStream` for each file. **Hint:** `AuditLog` usually fits constructor injection; `OutputStream` can be passed per call or created from an injected factory, accompanied by a clear closing contract.

## 11. Takeaways

To distinguish **a method receiving a pre-created object** from **a method fetching dependencies itself**, do not merely check whether the method calls an API. Look for **who decides the implementation, who creates the instance, who passes the reference, and who manages the lifecycle**.

When a dependency is passed via a parameter, the method clearly states the collaborator it needs and can be tested in plain Java with a fake. When a method calls `new` or looks up via a registry itself, part of the wiring decision stays hidden inside the usage logic. Constructor injection, method injection, and injected factories help place that responsibility at the right boundary, embodying **Dependency Injection and Inversion of Control** before scaling up to a DI container.
