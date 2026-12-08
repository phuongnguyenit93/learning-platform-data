# Dependencies Between Types in Source Code and Between Objects at Runtime

In Java, the statement "`CheckoutService` depends on `PaymentGateway`" can describe **two different relationships**: the source code of `CheckoutService` needs to know the *type* `PaymentGateway` in order to compile, and a `CheckoutService` *object* holds a reference to a concrete payment object while the program runs. These two graphs are related, but they are not identical.

This is the foundation for understanding **Dependency Injection (DI)** and **Inversion of Control (IoC)**: separating the **usage** of dependencies from **object creation and wiring**, then controlling them at the *composition root* (the application's assembly point). Before using a DI container, we need to see these relationships clearly in plain Java.

## 1. Two Layers of Dependencies to Distinguish

| Aspect | Dependencies between types in source code | Dependencies between objects at runtime |
| --- | --- | --- |
| Question | "Which types must type A's code know in order to be type-checked/compiled?" | "Which object does a concrete object A reference or call?" |
| Unit of observation | Classes, interfaces, field/parameter types, calls, `new` expressions, inheritance... | Concrete instances created during a run, e.g., `checkout#1`, `gateway#1` |
| When it becomes visible | When reading source code and type-checking; some relationships also remain in bytecode | During initialization, wiring, and execution; can vary by configuration or execution path |
| Example | `CheckoutService` declares a field of type `PaymentGateway` | `checkout#1` holds a reference to `simulatedGateway#1` |
| How to intervene | Change API design, switch from an implementation type to an abstraction | Pass a different instance, change how instances are shared, adjust scope/lifecycle |

**Note on terminology:** "compile-time dependency" here refers to **source-code/static type** relationships; it does not mean Java creates that object at compile time. Conversely, types also have a representation in the JVM at runtime. What needs to be distinguished is **relationships between types** versus **relationships between concrete instances**.

### 1.1. Where Do Dependencies Between Types Appear?

Suppose a class has the following declarations:

```java
class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    String checkout(int amountVnd) {
        return gateway.charge(amountVnd);
    }
}
```

In this example, `CheckoutService` **depends at the type level** on `PaymentGateway` because:

- The field and constructor parameter declare the type `PaymentGateway`.
- The call `gateway.charge(...)` must be valid according to `PaymentGateway`'s API.
- If `PaymentGateway`'s API changes incompatibly, `CheckoutService`'s code may have to be edited and recompiled.

A class can also depend on another type through `extends`, `implements`, return types, generics, annotations, static method calls, or `new ConcreteClass()` expressions. These relationships have different degrees of coupling: **depending on an interface** is still a type dependency, but usually makes swapping implementations easier than depending directly on a concrete class.

For example:

```java
// The usage site is directly coupled to how the implementation is created:
class TightlyCoupledCheckoutService {
    private final SimulatedPaymentGateway gateway =
            new SimulatedPaymentGateway();
}
```

Here, the consumer knows both `SimulatedPaymentGateway` and how to instantiate it. To swap the implementation, you typically have to modify this class itself. By contrast, with a constructor accepting `PaymentGateway`, the consumer only needs the agreed-upon API.

### 1.2. What Is a Dependency Between Objects?

Suppose we have these expressions:

```java
PaymentGateway gateway = new SimulatedPaymentGateway();
CheckoutService checkout = new CheckoutService(gateway);
```

When executed:

1. The JVM creates a `SimulatedPaymentGateway` object.
2. The JVM creates a `CheckoutService` object.
3. The constructor passes a reference to the gateway object into `CheckoutService`, and checkout's field holds that reference.

Therefore, one edge in the runtime graph is:

```text
checkout#1 : CheckoutService  ──gateway──>  gateway#1 : SimulatedPaymentGateway
```

`PaymentGateway` in the declaration is the **variable's type**, not an interface object being created. The actual object has the runtime type `SimulatedPaymentGateway`. The same `CheckoutService` class can produce multiple instances pointing to different gateways.

It is also important to distinguish **long-lived held references** (e.g., the `gateway` field) from **short-lived calls** (e.g., local variables). An object diagram typically chooses to show significant references at a specific point in time; it does not necessarily display every call or every temporary object.

## 2. Complete Java Example: Payment and Receipt Delivery

Problem statement: when a payment succeeds, the checkout service calls the payment gateway and then sends the transaction ID to the buyer. `CheckoutService` knows only **two contracts**: `PaymentGateway` and `ReceiptSender`.

Create the file `DependencyModelDemo.java`:

```java
import java.util.Objects;

public class DependencyModelDemo {
    interface PaymentGateway {
        String charge(int amountVnd);
    }

    interface ReceiptSender {
        void send(String transactionId);
    }

    // Simulated implementation for running the lesson, without connecting to a real system.
    static final class SimulatedPaymentGateway implements PaymentGateway {
        private int nextId = 0;

        @Override
        public String charge(int amountVnd) {
            if (amountVnd <= 0) {
                throw new IllegalArgumentException("amountVnd must be positive");
            }
            nextId++;
            return "TX-" + nextId;
        }
    }

    static final class ConsoleReceiptSender implements ReceiptSender {
        @Override
        public void send(String transactionId) {
            System.out.println("Da gui bien nhan: " + transactionId);
        }
    }

    static final class CheckoutService {
        private final PaymentGateway gateway;
        private final ReceiptSender receiptSender;

        // Constructor injection: receives dependencies already created outside.
        CheckoutService(PaymentGateway gateway, ReceiptSender receiptSender) {
            this.gateway = Objects.requireNonNull(gateway, "gateway");
            this.receiptSender =
                    Objects.requireNonNull(receiptSender, "receiptSender");
        }

        String checkout(int amountVnd) {
            String transactionId = gateway.charge(amountVnd);
            receiptSender.send(transactionId);
            return transactionId;
        }
    }

    public static void main(String[] args) {
        // Composition root: creates and connects the objects.
        PaymentGateway gateway = new SimulatedPaymentGateway();
        ReceiptSender sender = new ConsoleReceiptSender();
        CheckoutService checkout = new CheckoutService(gateway, sender);

        String transactionId = checkout.checkout(250_000);
        System.out.println("Giao dich: " + transactionId);
    }
}
```

Run with the JDK:

```bash
javac DependencyModelDemo.java
java DependencyModelDemo
```

Output:

```text
Da gui bien nhan: TX-1
Giao dich: TX-1
```

### 2.1. Dependency Graph Between Types

```mermaid
flowchart LR
    Checkout["CheckoutService<br/>(type)"]
    Gateway["PaymentGateway<br/>(interface)"]
    Sender["ReceiptSender<br/>(interface)"]
    Demo["DependencyModelDemo.main<br/>(wiring code)"]
    Fake["SimulatedPaymentGateway<br/>(implementation type)"]
    Console["ConsoleReceiptSender<br/>(implementation type)"]

    Checkout -->|"declares and calls API"| Gateway
    Checkout -->|"declares and calls API"| Sender
    Fake -. "implements" .-> Gateway
    Console -. "implements" .-> Sender
    Demo -->|"new / constructor"| Fake
    Demo -->|"new / constructor"| Console
    Demo -->|"new / constructor"| Checkout
```

Key edges:

- `CheckoutService → PaymentGateway` and `CheckoutService → ReceiptSender`: the business class knows the **abstractions** it needs to use.
- `SimulatedPaymentGateway → PaymentGateway`: the implementation class conforms to the interface; `implements` is a type relationship, using a different notation from passing references.
- `main → SimulatedPaymentGateway / ConsoleReceiptSender / CheckoutService`: code in the composition root intentionally knows the concrete classes in order to wire them together.

**DI does not eliminate all type dependencies.** It shifts the decision of choosing and instantiating implementations to the wiring site; business code still depends on the contracts it uses.

### 2.2. Object Graph at Runtime

Immediately after the three object-creation statements in `main`, the graph can be visualized as follows:

```mermaid
flowchart LR
    Main["main execution frame<br/>(local variables)"]
    Checkout["checkout#1<br/>CheckoutService"]
    Gateway["gateway#1<br/>SimulatedPaymentGateway"]
    Sender["sender#1<br/>ConsoleReceiptSender"]
    Main -->|"checkout"| Checkout
    Main -->|"gateway"| Gateway
    Main -->|"sender"| Sender
    Checkout -->|"field gateway"| Gateway
    Checkout -->|"field receiptSender"| Sender
```

These are **three objects**, even though the source code also has interfaces. They are created by `new`; variables and fields only **hold references** and do not automatically create additional objects.

When `checkout.checkout(250_000)` runs, the JVM uses the actual runtime type of `gateway#1` to dispatch the `charge` call to `SimulatedPaymentGateway.charge`. The compiler only needs to verify that the method `charge(int)` exists on the declared type `PaymentGateway`.

## 3. Swapping Objects at Runtime Without Modifying the Consumer Class

Imagine another configuration that creates `RealPaymentGateway` instead of `SimulatedPaymentGateway` (both implementing `PaymentGateway`), or a test that passes a fake into the constructor. `CheckoutService` does not need to change, as long as the new implementation honors the contract.

A small test example in plain Java, without a DI container or mocking library. Place the following **inside a method** of `DependencyModelDemo` (the interfaces/classes from the example above must remain in the same class):

```java
PaymentGateway fakeGateway = amountVnd -> "TEST-" + amountVnd;

final String[] capturedReceipt = {null};
ReceiptSender fakeSender = id -> capturedReceipt[0] = id;

CheckoutService checkout = new CheckoutService(fakeGateway, fakeSender);
String transactionId = checkout.checkout(100_000);

if (!"TEST-100000".equals(transactionId)
        || !"TEST-100000".equals(capturedReceipt[0])) {
    throw new AssertionError("Checkout did not use injected dependencies");
}
```

In this configuration, **the types `CheckoutService` depends on do not change**, but the instances behind `PaymentGateway` and `ReceiptSender` have changed to objects created by lambdas. That is enough to test the business flow without calling a real payment service or sending a real receipt.

This is a direct benefit of **constructor injection**: required dependencies appear explicitly in the constructor, the consumer does not choose implementations itself, and tests can control the instances provided.

> In the example, the fake only verifies the call and passed value. In a real system, you also need to test payment errors, failure outcomes, and the behavioral contract of each adapter.

## 4. A Type Can Participate in Multiple Object Graphs

Two variables of type `CheckoutService` do not necessarily point to the same instance. Similarly, multiple checkouts can share one gateway:

```java
PaymentGateway sharedGateway = new SimulatedPaymentGateway();

CheckoutService checkoutA =
        new CheckoutService(sharedGateway, id -> {});
CheckoutService checkoutB =
        new CheckoutService(sharedGateway, id -> {});
```

The `gateway` fields of `checkoutA` and `checkoutB` point to the **same object** `sharedGateway`. If you replace the two arguments with two separate `new SimulatedPaymentGateway()` expressions, you get **two distinct gateways**. The **type** relationships remain unchanged, while the **object** graph and shared state have changed.

| Wiring approach | Gateway objects | Consequence |
| --- | --- | --- |
| Both checkouts receive the same `sharedGateway` variable | One shared instance | State inside the gateway is shared; under concurrent access, thread safety must be considered |
| Each checkout receives a `new SimulatedPaymentGateway()` | Two separate instances | Separate state; may increase creation or resource-management cost |
| Creating a new gateway per request | Lifecycle tied to the request | Must ensure proper closing/releasing of resources when the request ends |

This is the basis for the concepts of **scope** and **lifecycle** when learning DI containers later. "Singleton" usually refers to a container sharing one instance within its management scope; it **does not automatically guarantee thread safety**. "Transient" usually refers to creating a new instance on each request from the container; the exact definition depends on the framework in use.

In plain Java, the author of the composition root decides when to create new instances, reuse them, and release them. For an object owning a socket, file, or connection, a clear lifecycle management strategy is needed (e.g., `AutoCloseable` and `try-with-resources` at the resource owner).

## 5. Relationship Between DI, IoC, and the Two Graphs

The mindset should be applied in this order:

1. **From usage needs**, define the `PaymentGateway` and `ReceiptSender` APIs; the business class uses only the capabilities it needs.
2. **Via constructor injection**, have the business class receive already-provided instances.
3. **At the composition root**, create concrete implementations, wire references, and manage lifecycles appropriately.
4. **When testing or changing configuration**, assemble a different instance graph while keeping business code intact.

`CheckoutService` loses the authority to decide how to create the gateway; an external component controls that. This **inversion of control over wiring** is a manifestation of IoC, and **passing dependencies in** is how DI is carried out. A DI container merely automates building and managing part of the graph; **it is not a prerequisite for DI**.

Some common misconceptions:

- **"Using an interface means you already have DI."** Not sufficient. A class can still call `new ConcreteGateway()` internally, keeping implementation selection hardcoded.
- **"If the constructor takes an interface, the program no longer depends on concrete classes."** False at the application level: the composition root still needs to know the concrete class in order to instantiate it.
- **"The type graph and the object graph have the same number of nodes."** Incorrect. One type can produce many instances, an interface cannot be directly instantiated with `new`, and multiple references can point to the same instance.
- **"Every type dependency creates a field reference edge at runtime."** Incorrect. Static method calls, using a type for a local variable, or creating a temporary object establish type relationships without necessarily creating long-lived field references.
- **"DI automatically resolves circular dependencies."** No. If A needs B and B needs A to initialize, you usually need to revisit responsibility boundaries; constructor injection can even help expose such cycles early.

## 6. How to Analyze a Piece of Java Code Yourself

When encountering code where it is unclear whether dependencies are well separated, answer these questions in order:

| Question | Signals to look for |
| --- | --- |
| **Which types does the consumer class know?** | Types in fields, constructors, methods, `implements`, `new`, static calls... |
| **Which class decides the implementation?** | Where `new ConcreteClass(...)` or instance selection takes place |
| **Which object holds a reference to which object?** | Field assignments, references passed via constructor/setter, shared instances |
| **If changing the payment gateway, where must edits be made?** | Only the composition root, or the business class as well? |
| **If changing sharing scope, who is responsible?** | Wiring code/container and the lifecycle owner |
| **Can it be tested in plain Java?** | Passing fakes/stubs into the constructor and observing outputs and calls |

### Practice Exercises

Starting from `DependencyModelDemo` above:

1. Add a `SilentReceiptSender` implementing `ReceiptSender` that does not print to the console. Change exactly **one wiring line** in `main`; observe that `CheckoutService` does not change.
2. Create two `CheckoutService` instances sharing one `SimulatedPaymentGateway`. Call `checkout` sequentially and explain why the second transaction ID is `TX-2`. Then replace them with two new gateways and explain why both can return `TX-1`.
3. Try moving `new SimulatedPaymentGateway()` inside `CheckoutService`. List the **new type-dependency edges** in the business class, then explain why testing with a fake becomes harder.
4. Redraw both graphs: one **type** diagram that stays stable with the source code, and one **instance** diagram corresponding to each wiring setup.

**Key takeaway:** type dependencies determine which class must know which API; object dependencies determine which instances interact and share state at runtime. Constructor injection keeps that distinction clear, and the composition root is where the object graph is intentionally constructed.
