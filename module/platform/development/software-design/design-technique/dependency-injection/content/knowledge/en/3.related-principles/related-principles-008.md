# Distinguishing DI, Factory, Strategy, and Callbacks

## 1. Four concepts answering four different questions

When building a Java application, we frequently encounter requirements to swap service providers without modifying business logic, instantiate objects from configuration, swap algorithms by policy, and notify another component when work finishes. **Dependency Injection (DI)**, **Factory**, **Strategy**, and **callbacks** can all contribute to solutions, yet they are not the same kind of concept.

Imagine an order checkout feature:

- `CheckoutService` needs a payment gateway (`PaymentGateway`), yet should not decide the concrete implementation class itself.
- The application must create a payment gateway matching the `card` or `wallet` channel.
- Discount rates vary by campaign while keeping the checkout workflow intact.
- When payment succeeds, a function must be called to record or report the result.

Each requirement corresponds to one question:

| Concept | Core question | Role in the example |
| --- | --- | --- |
| **Dependency Injection** | **Where does an object receive** its dependencies from? | `CheckoutService` receives `PaymentGateway` via constructor |
| **Factory** | **How is an object** instantiated? | Creates gateway implementation by payment channel |
| **Strategy** | **Which algorithm/policy** is executed? | Selects how discounts are computed |
| **Callback** | **When and by whom** is a function invoked back? | Runs post-processing after payment succeeds |

This lesson is part of the **Related Principles** chapter of the **Dependency Injection** module. The overarching goal is understanding **Inversion of Control (IoC)** and separating *using* dependencies from *creating and wiring* objects. We will use constructor injection, a composition root, plain Java examples, and testing without a DI container, building a basis for understanding container mechanisms, scopes, and lifecycles later.

## 2. Dependency Injection: who supplies dependencies to an object?

### 2.1. Without DI

`CheckoutService` creates a gateway implementation itself:

```java
final class CheckoutService {
    private final PaymentGateway gateway = new CardGateway();

    void checkout(String orderId, int amountCents) {
        gateway.charge(orderId, amountCents);
    }
}
```

Here the service depends on the concrete decision `new CardGateway()`. To use an e-wallet in another configuration or a fake in tests, we must edit the service or add creation/selection logic inside it.

### 2.2. Constructor injection

Move instantiation outside:

```java
interface PaymentGateway {
    void charge(String orderId, int amountCents);
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = java.util.Objects.requireNonNull(gateway);
    }

    void checkout(String orderId, int amountCents) {
        gateway.charge(orderId, amountCents);
    }
}

// In the composition root, where the application is wired:
PaymentGateway gateway = new CardGateway();
CheckoutService checkout = new CheckoutService(gateway);
```

`CheckoutService`'s constructor declares **what it needs**; code at the **composition root** decides **which instance to pass in**. This is manual DI, requiring no annotations or libraries. The snippet above intentionally considers only the gateway dependency; the complete example in section 7 adds both Strategy and callback.

DI does not require interfaces: a concrete class dependency can also be injected. However, using an abstraction like `PaymentGateway` usually makes swapping implementations and testing easier. DI also does not automatically determine how long a dependency lives: the creation/wiring site still has to establish lifecycle management responsibility.

**Identifying mark of DI:** the object using a dependency receives it across an explicit boundary (constructor, method, or setter), rather than looking up or creating the dependency it needs itself.

## 3. Factory: encapsulating object creation

A Factory centralizes **instantiation logic** in one place. This is useful when creation depends on configuration, arguments, concrete implementations, or multi-step initialization.

```java
final class PaymentGatewayFactory {
    PaymentGateway create(String channel) {
        switch (channel) {
            case "card":
                return new CardGateway();
            case "wallet":
                return new WalletGateway();
            default:
                throw new IllegalArgumentException("Unknown channel: " + channel);
        }
    }
}
```

If the composition root calls:

```java
PaymentGateway gateway = new PaymentGatewayFactory().create("wallet");
CheckoutService checkout = new CheckoutService(gateway);
```

then we are using **both Factory and DI**: the Factory *creates* the gateway, while constructor injection *supplies* the gateway to the service. A Factory by itself does not perform DI if the created product is not passed into the consumer through an injection mechanism.

### 3.1. Is the Factory called outside or inside the service?

The two choices carry different lifecycle implications:

- **Create at composition root, inject instance:** fits when the service uses one chosen gateway for its entire lifetime.
- **Inject factory, create per operation:** fits when each call needs a fresh product, such as a stream, processing session, or gateway depending on runtime arguments.

Second example:

```java
final class OperationService {
    private final PaymentGatewayFactory factory;

    OperationService(PaymentGatewayFactory factory) {
        this.factory = java.util.Objects.requireNonNull(factory);
    }

    void pay(String channel, String orderId, int cents) {
        PaymentGateway gateway = factory.create(channel);
        gateway.charge(orderId, cents);
    }
}
```

Here **the factory itself is the injected dependency**. This makes sense when the product must be chosen/created per operation. If the service always needs a single fixed gateway, injecting `PaymentGateway` directly is usually simpler and expresses responsibilities more clearly.

**A Factory is not synonymous with a DI container.** A container can take on many duties of a factory (instantiating instances) and wiring (injecting), yet a plain Java factory does not inherently provide scopes, lifecycle management, or full object-graph resolution.

## 4. Strategy: encapsulating and swapping an algorithm

**Strategy** is a behavioral design pattern. It defines a contract for a family of algorithms and lets a context use different implementations without embedding numerous algorithmic decision branches itself.

Discount policy example:

```java
interface DiscountPolicy {
    int discountCents(int subtotalCents);
}

final class NoDiscount implements DiscountPolicy {
    @Override
    public int discountCents(int subtotalCents) {
        return 0;
    }
}

final class PercentageDiscount implements DiscountPolicy {
    private final int percent;

    PercentageDiscount(int percent) {
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException("percent must be 0..100");
        }
        this.percent = percent;
    }

    @Override
    public int discountCents(int subtotalCents) {
        return Math.toIntExact((long) subtotalCents * percent / 100);
    }
}
```

`DiscountPolicy` is the **Strategy contract**; `NoDiscount` and `PercentageDiscount` are two interchangeable algorithms. `CheckoutService` calls `discountCents` without needing to know the internal formula.

### How does Strategy differ from DI?

Strategy answers **which algorithm varies**. DI answers **how the object holding the algorithm is supplied into the context**. We can combine both mechanisms:

```java
DiscountPolicy promotion = new PercentageDiscount(10);
PaymentSuccessCallback callback =
    (orderId, amount) -> System.out.println("Paid: " + orderId);
// With the complete CheckoutService from section 7:
CheckoutService checkout = new CheckoutService(gateway, promotion, callback);
```

Here `promotion` is an **injected Strategy**. Not every dependency is a Strategy: an injected logger, clock, repository, or HTTP client may not represent an interchangeable algorithm. Conversely, Strategy does not have to be chosen via DI; a small program can pass a strategy directly into a processing method.

In Java, a Strategy can be represented by a class or a lambda when the contract has a single abstract method. Syntax does not define the concept: **the role of substituting algorithms** is what matters.

## 5. Callback: handing over a function for another party to invoke when ready

A **Callback** is a function/behavior that component A supplies to B so **B decides when to call back** according to a contract. Callbacks are commonly used on events, when an operation completes, while iterating data, or when a library/framework owns execution flow control.

```java
@FunctionalInterface
interface PaymentSuccessCallback {
    void onPaid(String orderId, int chargedCents);
}

final class ConsolePaymentCallback implements PaymentSuccessCallback {
    @Override
    public void onPaid(String orderId, int chargedCents) {
        System.out.println("Paid " + orderId + ": " + chargedCents);
    }
}
```

The consumer can pass a callback as an object or lambda:

```java
PaymentSuccessCallback callback =
    (orderId, chargedCents) ->
        System.out.println("Callback for " + orderId + ": " + chargedCents);
```

In the payment flow, `CheckoutService` calls `callback.onPaid(...)` **after** `gateway.charge(...)` returns successfully. The callback provider decides *what to do when invoked*; the service decides *when to invoke it* according to the workflow.

### 5.1. Callbacks do not necessarily run asynchronously

Calling `onPaid` directly in the example is **synchronous**: the callback runs on the same thread and finishes before `checkout` returns. A callback can also be stored and invoked later by a scheduler, event loop, or upon completion of an asynchronous task. To know actual behavior, inspect the contract regarding invocation timing, thread, ordering, invocation count, and error handling.

### 5.2. How do callbacks differ from Strategy?

Both Strategy and callback can be single-method interfaces or lambdas. They differ primarily in **design intent**:

- Strategy supplies a **policy/algorithm** for the context to carry out a processing step, such as computing a discount.
- Callback supplies a **reaction/hook** triggered at a particular point or event, such as notifying on payment success.

A function received from outside can play either role depending on the contract; there is no absolute syntactic boundary. For example, a `Comparator` passed to sorting typically plays the Strategy role for comparison, even though the library repeatedly "calls back" into `compare`.

## 6. Quick comparison along the same design axes

| Criterion | DI | Factory | Strategy | Callback |
| --- | --- | --- | --- | --- |
| Mechanism type | Supplying/wiring dependencies | Instantiating objects | Behavioral pattern for swapping algorithms | Mechanism handing over function invocation authority |
| Primary axis of change | Source supplying dependencies | How implementations are created or chosen | Calculation/behavior rules | Reaction when a step/event occurs |
| Where is it selected? | Composition root or injection site | Where the factory is called | Root, config, or runtime | Party registering/passing the callback |
| Who initiates at usage time? | Consumer calls received dependency | Caller asks factory to create | Context calls selected algorithm | Party holding the callback triggers it |
| Requires an interface? | Not mandatory | Not mandatory | Usually has a shared contract | Functional interface, lambda, or method reference |
| Manages scope/lifecycle automatically? | No | Not by default | No | No |
| Example | `new CheckoutService(gateway)` | `factory.create("card")` | `discountPolicy.discountCents(total)` | `callback.onPaid(orderId, due)` |

**Rule of thumb when reading code:** seeing `new` inside a factory points to *creation*; seeing a constructor accept dependencies points to *injection*; seeing multiple implementations of one behavior points to *strategy*; seeing a function registered or passed to be called back on an event points to *callback*.

## 7. Complete combined example in plain Java

The following example simulates a checkout run on Java 8 or later. It does not perform real transactions; the gateways simply log to the console to make control flow clear.

Create `DiFactoryStrategyCallbackDemo.java`:

```java
import java.util.Objects;

// Checkout dependency contract.
interface PaymentGateway {
    void charge(String orderId, int amountCents);
}

final class CardGateway implements PaymentGateway {
    @Override
    public void charge(String orderId, int amountCents) {
        System.out.println("CARD charged " + orderId + ": " + amountCents);
    }
}

final class WalletGateway implements PaymentGateway {
    @Override
    public void charge(String orderId, int amountCents) {
        System.out.println("WALLET charged " + orderId + ": " + amountCents);
    }
}

// FACTORY: decides how to create a PaymentGateway implementation.
final class PaymentGatewayFactory {
    PaymentGateway create(String channel) {
        switch (channel) {
            case "card":
                return new CardGateway();
            case "wallet":
                return new WalletGateway();
            default:
                throw new IllegalArgumentException("Unknown channel: " + channel);
        }
    }
}

// STRATEGY: discount algorithm contract.
@FunctionalInterface
interface DiscountPolicy {
    int discountCents(int subtotalCents);
}

final class PercentageDiscount implements DiscountPolicy {
    private final int percent;

    PercentageDiscount(int percent) {
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException("percent must be 0..100");
        }
        this.percent = percent;
    }

    @Override
    public int discountCents(int subtotalCents) {
        return Math.toIntExact((long) subtotalCents * percent / 100);
    }
}

// CALLBACK: behavior invoked after a successful charge.
@FunctionalInterface
interface PaymentSuccessCallback {
    void onPaid(String orderId, int chargedCents);
}

final class CheckoutService {
    private final PaymentGateway gateway;
    private final DiscountPolicy discountPolicy;
    private final PaymentSuccessCallback onPaid;

    // DI: receives three collaborators, does not instantiate their implementations.
    CheckoutService(
            PaymentGateway gateway,
            DiscountPolicy discountPolicy,
            PaymentSuccessCallback onPaid) {
        this.gateway = Objects.requireNonNull(gateway);
        this.discountPolicy = Objects.requireNonNull(discountPolicy);
        this.onPaid = Objects.requireNonNull(onPaid);
    }

    void checkout(String orderId, int subtotalCents) {
        Objects.requireNonNull(orderId);
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("subtotalCents must be >= 0");
        }

        int discount = discountPolicy.discountCents(subtotalCents);
        if (discount < 0 || discount > subtotalCents) {
            throw new IllegalStateException("Invalid discount: " + discount);
        }

        int due = subtotalCents - discount;
        gateway.charge(orderId, due);
        // Invoked synchronously after gateway.charge does not throw.
        onPaid.onPaid(orderId, due);
    }
}

public final class DiFactoryStrategyCallbackDemo {
    public static void main(String[] args) {
        // Composition root: creates, selects, and wires the object graph.
        PaymentGatewayFactory factory = new PaymentGatewayFactory();
        PaymentGateway gateway = factory.create("card"); // Factory

        DiscountPolicy promotion = new PercentageDiscount(10); // Strategy
        PaymentSuccessCallback callback = (orderId, chargedCents) ->
            System.out.println("Callback: " + orderId +
                               " completed with " + chargedCents);

        CheckoutService checkout =
            new CheckoutService(gateway, promotion, callback); // DI
        checkout.checkout("O-42", 100_000);
    }
}
```

Compile and run:

```bash
javac DiFactoryStrategyCallbackDemo.java
java DiFactoryStrategyCallbackDemo
```

Expected output:

```text
CARD charged O-42: 90000
Callback: O-42 completed with 90000
```

In this example, calling `new PercentageDiscount(10)` at the root is **creating a Strategy**; passing it into the constructor is **DI**. Calling `factory.create("card")` is **Factory**; the service calling `discountPolicy.discountCents` is **applying Strategy**; calling `onPaid.onPaid` when charge succeeds is **triggering a callback**.

### 7.1. Two diagrams of the same flow

**Wiring structure:**

```mermaid
flowchart TB
    Root["Composition root"]
    F["PaymentGatewayFactory"]
    G["PaymentGateway: CardGateway"]
    S["DiscountPolicy: PercentageDiscount"]
    C["PaymentSuccessCallback"]
    Checkout["CheckoutService"]

    Root -->|"calls create"| F
    F -->|"creates"| G
    Root -->|"selects Strategy"| S
    Root -->|"declares Callback"| C
    Root -->|"constructor injection"| Checkout
    Checkout -.->|"uses"| G
    Checkout -.->|"uses"| S
    Checkout -.->|"calls on success"| C
```

**Runtime execution order:**

```mermaid
sequenceDiagram
    participant Root as Composition root
    participant Factory as GatewayFactory
    participant Checkout as CheckoutService
    participant Strategy as DiscountPolicy
    participant Gateway as PaymentGateway
    participant Callback as Callback

    Root->>Factory: create("card")
    Factory-->>Root: gateway
    Root->>Checkout: new(gateway, strategy, callback)
    Root->>Checkout: checkout("O-42", 100000)
    Checkout->>Strategy: discountCents(100000)
    Strategy-->>Checkout: 10000
    Checkout->>Gateway: charge("O-42", 90000)
    Gateway-->>Checkout: success
    Checkout->>Callback: onPaid("O-42", 90000)
```

**Important note:** in the simulation example, `charge` returns `void` and not throwing an exception is treated as success. Real systems need contracts explicitly representing payment outcomes and handling failures, timeouts, or duplicate requests.

## 8. How do DI and callbacks relate to Inversion of Control?

**Inversion of Control (IoC)** is a broad principle: part of the decision authority originally inside an application object is transferred to another party under a contract. However, where control inversion happens differs:

- **DI:** the consumer does not control *creating and locating dependencies*; the composition root/container supplies dependencies to it.
- **Callback:** the party supplying the callback does not decide *when the callback executes*; the receiver invokes it when the promised event/condition occurs.
- **Strategy:** the context remains the active party calling the algorithm, while the algorithm logic sits inside the chosen strategy. Selecting a Strategy via DI combines both mechanisms.
- **Factory:** the caller actively requests creating a product while delegating *instantiation details* to the factory; this is dividing object-creation responsibility, not automatically synonymous with full IoC.

Do not say every callback is DI, or every factory is an IoC container. Two concepts can be combined while serving different concerns.

A related principle is the **Dependency Inversion Principle (DIP)**: high-level business policy should depend on appropriate abstractions rather than being tied to low-level implementation details. `CheckoutService` depending on `PaymentGateway` applies that spirit; **DI is the mechanism supplying instances per contract**. Using DI does not automatically guarantee the system follows DIP well, especially when a constructor still accepts a concrete class packed with infrastructure details.

## 9. How do Factory, Strategy, and callbacks affect lifecycle and scope?

**Being able to create an object does not mean knowing who owns it and when to close it.** DI, Factory, Strategy, and callbacks do not establish ownership or scope on their own in plain Java.

Consider a resource-holding dependency such as a `Connection`, stream, or socket:

1. If the composition root creates one instance and injects it into multiple services, the root must decide when the instance's lifecycle ends and whether sharing it is safe.
2. If a factory creates a new instance for **each operation**, the factory contract must state whether the caller receives **ownership** of the resource and must close it.
3. If a Strategy holds mutable state, decide whether it is shared across the application or created per request. Immutable stateless Strategies are typically easier to share.
4. If a callback runs asynchronously, pay attention to the lifetime of objects captured by the callback. A callback invoked after a scope ends can touch already-closed resources.

Example of a factory supplying a per-operation resource where the caller takes responsibility for closing it:

```java
interface InputFactory {
    java.io.InputStream open() throws java.io.IOException;
}

final class ImportService {
    private final InputFactory inputFactory;

    ImportService(InputFactory inputFactory) {
        this.inputFactory = inputFactory;
    }

    long countBytes() throws java.io.IOException {
        // Factory is injected; the stream is owned and closed by this operation.
        try (java.io.InputStream input = inputFactory.open()) {
            long count = 0;
            while (input.read() != -1) {
                count++;
            }
            return count;
        }
    }
}
```

Conversely, if a factory returns a connection **borrowed** from a pool, `close()` may mean returning the connection to the pool; you must follow the specific API/pool contract. Ownership cannot be inferred merely from seeing the name `create` or `get`.

Another case to watch out for: a callback retained long-term by the application whose lambda closes over short-lived request data, such as a context tied to a finished transaction. In scoped systems, verify when the callback runs and avoid directly retaining shorter-lived objects.

## 10. Testing each role without a DI container

Constructor injection lets us replace the real gateway with a fake, customize the Strategy, and record the callback. We can assert **amounts**, **call order**, and **trigger conditions** in plain Java.

Place `DiFactoryStrategyCallbackTest.java` next to the demo file from section 7:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class DiFactoryStrategyCallbackTest {
    public static void main(String[] args) {
        List<String> calls = new ArrayList<>();

        // Fake gateway: performs no real payment.
        PaymentGateway fakeGateway = (id, cents) ->
            calls.add("charge:" + cents);

        // Test strategy: flat 100 cents discount.
        DiscountPolicy policy = subtotal -> 100;

        // Test callback: records after gateway processing.
        PaymentSuccessCallback callback = (id, cents) ->
            calls.add("callback:" + cents);

        CheckoutService service =
            new CheckoutService(fakeGateway, policy, callback);
        service.checkout("O-test", 1_000);

        List<String> expected =
            Arrays.asList("charge:900", "callback:900");
        if (!calls.equals(expected)) {
            throw new AssertionError("Unexpected calls: " + calls);
        }

        // If gateway throws, the success callback must not run.
        int[] successCallbacks = {0};
        PaymentGateway failingGateway = (id, cents) -> {
            throw new IllegalStateException("declined");
        };
        CheckoutService failing = new CheckoutService(
            failingGateway,
            subtotal -> 0,
            (id, cents) -> successCallbacks[0]++
        );

        try {
            failing.checkout("O-failed", 1_000);
            throw new AssertionError("Expected gateway failure");
        } catch (IllegalStateException expectedFailure) {
            // Expected: gateway threw before callback ran.
        }

        if (successCallbacks[0] != 0) {
            throw new AssertionError("Callback ran after failure");
        }
        System.out.println("PASS");
    }
}
```

Run:

```bash
javac DiFactoryStrategyCallbackDemo.java DiFactoryStrategyCallbackTest.java
java DiFactoryStrategyCallbackTest
```

Key takeaway: the test **does not need to construct a Factory** because the service only cares about the injected `PaymentGateway`; the test can swap the Strategy to verify calculation rules; the callback can be observed independently. This is a direct benefit of separating roles.

To test the Factory itself, verify it produces the expected implementations for valid inputs and rejects invalid inputs. To test each Strategy, check boundary values such as 0%, 100%, zero subtotal, and invalid inputs. Those tests serve a different purpose from testing the checkout workflow.

## 11. Common misconceptions and design mistakes

| Misconception | Why is it inaccurate? | Clearer design |
| --- | --- | --- |
| "Using a Factory means applying DI." | A Factory only encapsulates creation; the service may still pick/call a fixed factory itself. | Let the composition root select and inject an instance, or inject a factory when per-operation creation is needed. |
| "Having an interface means it's a Strategy." | Interfaces can represent repositories, loggers, gateways; not all are interchangeable algorithms. | Identify Strategy by its policy/behavior role and the context using it. |
| "Callbacks always run on a different thread." | Callbacks can be invoked synchronously inside the method. | Clearly define sync/async, thread, and error contracts. |
| "Injecting a Strategy makes Strategy itself DI." | Strategy is what is selected; DI is how it is supplied. | Separate algorithm decisions from wiring mechanisms. |
| "A lambda is always a callback." | A lambda is just a syntax for implementing a functional interface. | Check its role: algorithm, callback, mapper, filter, or another dependency. |
| "The DI container automatically resolves all resources." | Ownership/scope varies, especially when factory-created objects outlive or exit a scope. | Explicitly identify owner, close point, and usage scope. |
| "Callback success means the whole system transaction succeeded." | A callback can fail after the gateway has already charged. | Define success semantics, error handling, retries/idempotency. |
| "Every class needs a Factory, Strategy, and callback." | Too many intermediate layers make code hard to follow. | Choose the mechanism matching the variation actually required. |

### 11.1. Special caution on callback failures after irreversible operations

In the example, `gateway.charge` completes before the callback is called. If the callback throws an exception, `checkout` may also throw **even though the gateway already completed processing**. Therefore, real payment systems must design outcome contracts, retries, idempotency, and decouple notification tasks from transaction state decisions. A callback is purely a call mechanism; it does not create transactions or rollback capability by itself.

## 12. Practice exercises

**Exercise 1 — Identify roles.** An application calls `new EmailSender(smtpClient)` at startup, while `smtpClient` is created by `SenderFactory.create(config)`. After sending an email, `EmailSender` invokes `onDelivered.accept(messageId)`. Identify DI, Factory, and callback.

*Hint:* constructor is injection; factory creates the SMTP client; `onDelivered` is the callback. If the application has multiple interchangeable ways to choose email content/policy, that policy can be a Strategy.

**Exercise 2 — Swapping policies.** `ShippingService` calculates fees using several `if/else` blocks for "standard," "express," and "same-day." Design `ShippingCostPolicy` with two implementations, then inject the chosen implementation into the service.

*Hint:* shipping cost is a Strategy behavior; constructor injection keeps the service from selecting concrete classes. If the policy changes per request, pass the strategy per call or inject a Strategy selector with a clear contract.

**Exercise 3 — Per-operation Factory.** `ImageProcessor` opens a new stream for each image. If a single stream is constructor-injected and the service processes multiple images, what can go wrong?

*Hint:* the stream has a single-operation lifetime; inject a stream-creating factory, use `try-with-resources`, and define who is responsible for closing. Do not share an already-read/closed stream across multiple processing runs.

**Exercise 4 — Asynchronous callback.** A service registers a callback holding a reference to `RequestContext`. The callback is only invoked after the request has finished. What should be checked?

*Hint:* context lifetime, callback execution timing, data validity, thread safety, invocation count, and error handling. Consider passing an immutable data snapshot instead of retaining a request-scoped object.

**Exercise 5 — Choosing appropriate mechanisms.** Requirement: "Each file import must create a new parser by format; the checksum verification algorithm can vary; after import succeeds, log a record."

*Hint:* Factory creates parsers by format; Strategy represents checksum; callback or observer notifies when import finishes; DI wires required dependencies such as parser factory, checksum policy, and event sink.

## 13. Takeaways

**DI supplies dependencies; Factory creates objects; Strategy swaps algorithms; callbacks hand over behavior to be invoked at specified points.** They frequently appear together in a system yet do not replace one another.

A sound plain Java design usually starts at the **composition root**: selecting implementations, constructing the object graph, and injecting dependencies via constructors; adding a Factory only when creation needs encapsulation or per-operation instantiation; using Strategy when policies are interchangeable; and using callbacks when handing reactions to an event controller. Finally, explicitly attach **scope, ownership, and lifecycle end points** to objects and test each contract independently before scaling up to a DI container.
