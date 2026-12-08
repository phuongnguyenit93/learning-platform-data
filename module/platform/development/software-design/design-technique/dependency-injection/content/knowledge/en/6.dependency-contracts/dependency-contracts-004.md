# When Depending on a Concrete Class Is Still Reasonable

## 1. Depending on a Concrete Class Does Not Mean Missing Dependency Injection

When learning **Dependency Injection (DI)** and **Inversion of Control (IoC)**, a common piece of advice is "depend on interfaces." That advice is valuable at boundaries where implementations need to be swapped, but if applied as an absolute rule, a project can end up with dozens of interfaces that have a single method, a single implementation, and no reason to vary independently.

**DI addresses how an object receives its dependencies**, whereas choosing an interface or a concrete class is a **decision about abstraction level and dependency direction**.

~~~java
// With DI: the service receives a concrete class created externally.
final class ReportService {
    private final PdfFormatter formatter;

    ReportService(PdfFormatter formatter) {
        this.formatter = java.util.Objects.requireNonNull(formatter);
    }
}
~~~

In this example, `ReportService` receives `PdfFormatter` via its constructor. That is **constructor injection**, even though `PdfFormatter` is not an interface. The wiring layer can instantiate `PdfFormatter` and supply it to `ReportService`.

Conversely, if `ReportService` calls `new PdfFormatter(...)` directly inside its constructor, the business class takes over the responsibility of creating and configuring its dependency. That can make testing, swapping configurations, and managing lifecycles harder.

A concrete class still provides a **usage contract**: data types, public methods, preconditions, results, and possible exceptions. A Java interface is a tool for expressing that contract independently of an implementation; it is not a prerequisite for a contract to exist.

## 2. Four Questions Before Adding an Abstraction

Do not decide solely based on the current number of implementations. An interface with a single implementation can still hold great value if it protects an architectural boundary. Conversely, a concrete class used in many places can still be a reasonable choice if it is a stable, easy-to-understand component.

Answer these four questions:

1. **Does the dependency live in the same layer and share the same change ownership?** A pure calculator in the same module can often be used directly. If it is an adapter for a database, HTTP, email, payments, or an external service, consider a business-facing contract.
2. **Is there a need for behavioral substitution or only different configuration data?** If two modes of operation genuinely need to be swapped, an abstraction can help. If only parameters change—such as tax rate, free-shipping threshold, or locale—a concrete class with clear configuration is sometimes enough.
3. **Do side effects or setup costs need to be isolated during testing?** Pure, deterministic, in-memory dependencies can usually be used directly in tests. Components relying on the network, system clock, or external environment may need a seam for substitution.
4. **Who is responsible for creating and managing object lifecycles?** Whether the parameter type is an interface or a class, the service should receive dependencies from the composition root when creation, configuration, and usage are distinct responsibilities.

Condensed decision flow:

~~~mermaid
flowchart TD
    A["Need a new dependency"] --> B{"Infrastructure boundary, side effects, or multiple strategies?"}
    B -->|Yes| C["Define a contract from the consumer's needs"]
    B -->|Unclear| D{"Is the concrete class stable, compact, and directly testable?"}
    D -->|Yes| E["Inject the concrete class via constructor"]
    D -->|No| C
    C --> F["Inject the abstraction and wire implementation in composition root"]
    E --> G["Monitor real change requirements"]
    F --> G
~~~

This is a questioning aid, not a rigid algorithm. For example, a commercial API with only one implementation today may still need an interface because it depends on an external system, while an algorithm processor with many configurations might still remain a single class.

## 3. Appropriate Scenario: Stable, Pure, and Easily Testable Internal Components

Consider an ordering application. The current shipping fee rule is simple: orders meeting a threshold ship free, while other orders incur a flat fee.

`ShippingFeeCalculator`:

- Performs deterministic calculations from inputs and configuration.
- Does not call the network, read a database, or mutate external state.
- Can be used directly in tests.
- Is a rule owned by the ordering module with no multiple swappable shipping strategies right now.

In this situation, creating `ShippingFeeCalculatorInterface` just to "do DI properly" brings no clear benefit. Using the `ShippingFeeCalculator` class itself as the constructor parameter type is a sensible decision.

The same application also needs a payment gateway. That part has side effects, depends on an external system, has production and sandbox implementations, and must be isolated during testing. A `PaymentGateway` interface is a better fit.

| Dependency | Current need | Injection type choice | Reason |
| --- | --- | --- | --- |
| `ShippingFeeCalculator` | Pure calculation, single stable policy | Concrete class | Easy to use and test directly; no substitution boundary needed yet |
| `PaymentGateway` | Calls external payment service | Interface or port | Isolates infrastructure, enables adapters and test doubles |
| Java's `Clock` | Current time needs to be fixed in tests | Built-in JDK abstract type | `Clock` is an **abstract class**, showing a seam does not have to be an interface |
| `String`, `BigDecimal`, or immutable value objects | Representing values | Concrete class | Extra abstraction usually serves no substitution need |

Note: the fact that a class currently has one implementation is not enough to conclude a concrete class must be used. What decides it is **the nature of the boundary**, well-grounded expectations of change, and the cost of changing later.

## 4. Runnable Pure Java Example: Combining a Concrete Dependency and an Interface

The following example demonstrates both dependency styles coexisting in a single service, without a DI container. Uses JDK 11 or later. Save everything as `App.java`:

~~~java
import java.util.Objects;

public final class App {
    // Stable internal component: no interface needed just to have DI.
    public static final class ShippingFeeCalculator {
        private final long flatFeeVnd;
        private final long freeShippingFromVnd;

        public ShippingFeeCalculator(long flatFeeVnd, long freeShippingFromVnd) {
            if (flatFeeVnd < 0) {
                throw new IllegalArgumentException("Shipping fee must not be negative");
            }
            if (freeShippingFromVnd <= 0) {
                throw new IllegalArgumentException("Free-shipping threshold must be positive");
            }
            this.flatFeeVnd = flatFeeVnd;
            this.freeShippingFromVnd = freeShippingFromVnd;
        }

        public long feeFor(long subtotalVnd) {
            if (subtotalVnd <= 0) {
                throw new IllegalArgumentException("Order subtotal must be positive");
            }
            return subtotalVnd >= freeShippingFromVnd ? 0 : flatFeeVnd;
        }
    }

    // Port at the boundary with the external payment system.
    public interface PaymentGateway {
        void charge(String orderId, long totalVnd);
    }

    public static final class ConsolePaymentGateway implements PaymentGateway {
        @Override
        public void charge(String orderId, long totalVnd) {
            System.out.println("Charged " + orderId + ": " + totalVnd + " VND");
        }
    }

    public static final class CheckoutService {
        private final ShippingFeeCalculator shipping;
        private final PaymentGateway payments;

        // Both are injected; only one of the two is an interface.
        public CheckoutService(
                ShippingFeeCalculator shipping,
                PaymentGateway payments) {
            this.shipping = Objects.requireNonNull(shipping, "shipping");
            this.payments = Objects.requireNonNull(payments, "payments");
        }

        public long checkout(String orderId, long subtotalVnd) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Invalid orderId");
            }

            long shippingFeeVnd = shipping.feeFor(subtotalVnd);
            long totalVnd = Math.addExact(subtotalVnd, shippingFeeVnd);

            // Only perform side effects after inputs are validated.
            payments.charge(orderId, totalVnd);
            return totalVnd;
        }
    }

    public static void main(String[] args) {
        // Composition root: decides creation and wiring.
        ShippingFeeCalculator shipping = new ShippingFeeCalculator(
                25_000, 200_000);
        PaymentGateway gateway = new ConsolePaymentGateway();

        CheckoutService checkout = new CheckoutService(shipping, gateway);
        checkout.checkout("ORDER-001", 150_000);
        checkout.checkout("ORDER-002", 250_000);
    }
}
~~~

Compile and run:

~~~bash
javac App.java
java App
~~~

Expected output:

~~~text
Charged ORDER-001: 175000 VND
Charged ORDER-002: 250000 VND
~~~

Here, `ShippingFeeCalculator` is a **concrete dependency** injected via constructor. `CheckoutService` neither instantiates nor knows the calculator's configuration parameters. `PaymentGateway` is an **abstraction** protecting the payment boundary.

Dependency diagram:

~~~mermaid
flowchart TB
    Root["App.main() — composition root"]
    Service["CheckoutService"]
    Calc["ShippingFeeCalculator (concrete)"]
    Port["PaymentGateway (interface)"]
    Adapter["ConsolePaymentGateway (adapter)"]

    Root -->|"creates and wires"| Service
    Root -->|"creates"| Calc
    Root -->|"creates"| Adapter
    Service -->|"references concrete class"| Calc
    Service -->|"references contract"| Port
    Adapter -.->|"implements"| Port
~~~

**Distinguish two decisions:**

- **Inject or self-instantiate?** `CheckoutService` receives both dependencies from outside; that is DI.
- **Concrete type or abstract type?** The calculator is known through a concrete class, while the gateway is known through an interface; that is a dependency contract design decision.

`Math.addExact` is used so `long` arithmetic does not silently overflow when adding the fee. This is an illustrative example with integer VND amounts; real systems must agree on currency units and a monetary representation suited to the domain.

## 5. Testing with Concrete Classes: No Need to Mock Every Dependency

One reason learners create interfaces for every class is "so it can be mocked." Yet when a dependency is pure, fast, and deterministic, **using the real implementation in unit tests** is often both simpler and tests more meaningful behavior.

In this example, we use the real `ShippingFeeCalculator` and only replace `PaymentGateway` with a test double that records invocations.

Save as `AppTest.java` next to `App.java`:

~~~java
public final class AppTest {
    static final class RecordingPaymentGateway implements App.PaymentGateway {
        int calls;
        String lastOrderId;
        long lastAmountVnd;

        @Override
        public void charge(String orderId, long totalVnd) {
            calls++;
            lastOrderId = orderId;
            lastAmountVnd = totalVnd;
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        // Use the real concrete calculator, no need to mock it.
        App.ShippingFeeCalculator shipping =
                new App.ShippingFeeCalculator(25_000, 200_000);
        RecordingPaymentGateway gateway = new RecordingPaymentGateway();
        App.CheckoutService checkout = new App.CheckoutService(
                shipping, gateway);

        long firstTotal = checkout.checkout("ORDER-001", 150_000);
        check(firstTotal == 175_000, "Wrong first order total");
        check(gateway.calls == 1, "Must charge once");
        check(gateway.lastAmountVnd == 175_000, "Wrong charged amount");
        check("ORDER-001".equals(gateway.lastOrderId), "Wrong order ID");

        long secondTotal = checkout.checkout("ORDER-002", 250_000);
        check(secondTotal == 250_000, "Order meeting threshold must ship free");
        check(gateway.calls == 2, "Must have charged twice in total");

        // Invalid request must be rejected before calling gateway.
        try {
            checkout.checkout("   ", 150_000);
            throw new AssertionError("Blank order ID must be rejected");
        } catch (IllegalArgumentException expected) {
            check(gateway.calls == 2, "Must not charge when order ID is invalid");
        }

        // Constructor does not accept missing required dependencies.
        try {
            new App.CheckoutService(null, gateway);
            throw new AssertionError("Null shipping must be rejected");
        } catch (NullPointerException expected) {
            // Pass.
        }

        System.out.println("All tests passed.");
    }
}
~~~

Run:

~~~bash
javac App.java AppTest.java
java AppTest
~~~

The test verifies fee calculation, payment totals, gateway invocation counts, data sent to the payment gateway, and certain invalid inputs. No mocking framework, container, or real network connection is required. **Testability should be evaluated from actual behavior and side effects**, not merely from whether a type is an interface.

If a concrete class is hard to construct in tests because it makes network calls, reads environment config, uses global singletons, or demands heavy resources, that is a sign to review its responsibilities and dependency boundaries. Do not reflexively introduce an interface when the root issue is a class doing too much.

## 6. When Should You Switch to an Interface or Another Abstraction?

Suppose later the application introduces multiple shipping policies: domestic orders, express delivery, international shipping, or channel-specific policies. If `CheckoutService` needs to use multiple strategies with different behavior depending on configuration, an abstraction can shield it from knowing each strategy's details.

Example defining a port from the consumer's needs:

~~~java
interface ShippingPolicy {
    long feeFor(long subtotalVnd);
}

final class FlatShippingPolicy implements ShippingPolicy {
    private final long feeVnd;
    private final long freeFromVnd;

    FlatShippingPolicy(long feeVnd, long freeFromVnd) {
        if (feeVnd < 0 || freeFromVnd <= 0) {
            throw new IllegalArgumentException("Invalid fee configuration");
        }
        this.feeVnd = feeVnd;
        this.freeFromVnd = freeFromVnd;
    }

    @Override
    public long feeFor(long subtotalVnd) {
        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("Order subtotal must be positive");
        }
        return subtotalVnd >= freeFromVnd ? 0 : feeVnd;
    }
}
~~~

When moving to this design, `CheckoutService` can accept `ShippingPolicy` instead of `ShippingFeeCalculator`; the composition root selects and injects an implementation. The snippet above shows a refactoring direction **when variation requirements emerge**, not a definition required upfront.

There are also cases where choosing an abstraction from the beginning is appropriate: a payment gateway is always an integration point, a business API owned by another module maintained by another team, or a changing strategy already confirmed in requirements. Waiting until two implementations exist before creating an interface can tie business policy to an infrastructure adapter.

An alternative choice is using an **abstract class** when shared code and state are needed, though you should consider Java's single-inheritance limitation and the risk of creating inheritance hierarchies solely for code reuse. Small capability-focused abstractions usually fit better than heavy base classes.

## 7. Relation to the Dependency Inversion Principle and Architectural Direction

The **Dependency Inversion Principle (DIP)** encourages high-level policies not to depend directly on low-level details; both should depend on appropriate abstractions. This cannot be checked merely by counting interfaces.

In our example:

- `CheckoutService` dictates the business flow; the payment system is an **infrastructure detail**. Having the service depend on `PaymentGateway` keeps dependency direction clean: the payment adapter implements the contract the business needs.
- `ShippingFeeCalculator` is an **internal rule component**, not a DB/HTTP adapter. If it is stable, in the same module, and has a small responsibility, referencing the concrete class can be acceptable.
- If the calculator starts querying fees from a third-party API, reading global state, or changing due to another module's policy, the dependency relationship must be re-evaluated.

An interface placed inside an infrastructure module and imported back by the business layer can still maintain an undesirable dependency direction. **Where the abstraction is owned and how modules are partitioned matter more than the `interface` keyword.**

It is also important to distinguish **Inversion of Control** from the **Dependency Inversion Principle**: IoC is the broad concept of delegating control; DI is the technique of providing dependencies from outside; DIP is the principle defining the relationship between policies and details. A constructor taking a concrete class parameter is still DI; whether it aligns with DIP depends on the architecture and that class's role.

## 8. Scope, Lifecycle, and Dependency Type Selection

Depending on a concrete class does not automatically determine its scope. The composition root must still specify when instances are created, who shares them, and who releases them.

| Concrete dependency characteristic | Management approach to consider |
| --- | --- |
| Immutable, pure, holds no per-request state | Can create one instance and share if the API is genuinely thread-safe |
| Has mutable per-request state | Create per request/operation or isolate state; avoid arbitrary sharing |
| Owns sockets, files, connections, or threads | Must have explicit open/close management, even when injected as a concrete class |
| Expensive to initialize | Consider safe reuse, factories, or appropriate scope; do not judge solely by interface count |

`ShippingFeeCalculator` in the example uses `final` integer fields, does not mutate state after construction, and triggers no side effects. It is a reasonable candidate for reuse. However, `final` only prevents reassigning the field reference; for a class holding mutable collections or mutable dependencies, it does not guarantee thread safety.

Using a container later can help register and manage scopes, but a container does not make a class with shared mutable state thread-safe. Choosing to inject concrete classes does not hinder constructor injection or lifecycle management either.

## 9. Misconceptions and Signs to Revisit Design

| Misconception or practice | Problem | How to evaluate |
| --- | --- | --- |
| "To do DI, constructors must take interfaces" | Conflates injection mechanism with declared type | Concrete classes can still be injected |
| "One implementation never needs an interface" | Ignores boundaries with DB, HTTP, external APIs, and module ownership | Examine architectural role, not just implementation count |
| "Creating interfaces upfront always makes extension easier" | Adds types and navigation overhead before meaningful variation exists | Defer abstraction when future refactoring cost is low |
| "Concrete classes cannot be unit tested" | Overlooks testing with real pure objects | Use real concrete objects for deterministic logic; test doubles for I/O |
| "Having an interface automatically makes the system loosely coupled" | The interface might still live in the wrong module or leak infrastructure details | Design ports from business needs |
| "If using concrete classes, just call `new` inside the service" | Mixes usage with dependency creation/configuration | Inject via constructor when wiring is a separate responsibility |
| "`final` makes every object safe to share" | Does not protect mutable internal state inside dependencies | Evaluate real thread safety and lifecycle |
| "Every variant needs a separate class" | Sometimes only data changes, not behavior | Try explicit configuration before adding complex strategies |

A good choice weighs both sides: **the cost of creating an abstraction today** and **the cost of changing when new requirements appear**. When code resides in the same module and can be refactored atomically, starting with a concrete class is often more economical. When multiple modules or implementation teams depend on a contract, a stable abstraction can be cheaper over the long run.

## 10. Decision Checklist and Practice Exercises

Before deciding whether a constructor parameter should be an interface or a class, ask yourself:

1. Is this behavior an internal policy or an external integration detail?
2. Is there concrete evidence of swappable implementations or a module boundary that must remain stable?
3. Can I easily test this behavior using a real in-memory implementation?
4. Should instantiation and lifecycle move to the composition root even if I keep the concrete type?
5. If I convert it to an interface later, will the scope of edits be small and controllable?
6. Can the proposed abstraction be described in terms of the consumer's needs rather than copying the implementation class's entire API?

**Exercise 1 — Do not add interfaces out of habit.** Design `InvoiceService` using `MoneyRounding` (pure, stateless calculation). Write a constructor accepting `MoneyRounding` directly, instantiate it in `main`, and test the service with the real object.

**Exercise 2 — Find the right boundary.** Add an `InvoiceRepository` that saves invoices to a database alongside an in-memory implementation. Explain why a port should be considered here, who should own the port, and which implementation the composition root will pick for production versus tests.

**Exercise 3 — Real variation emerges.** Suppose free shipping also depends on membership tier and region. Compare two options: adding configuration parameters to `ShippingFeeCalculator` versus creating `ShippingPolicy` with multiple implementations. Identify which signs make the second option worthwhile.

**Exercise 4 — Lifecycle.** An immutable `CurrencyFormatter` is shared across many requests, whereas `CartSession` tracks state for each shopping cart. Explain why different scopes can be used even though both are concrete classes.

Key takeaway: **Dependency Injection is the ability to supply dependencies from outside; abstraction is a selective tool for managing variation and boundaries.** Use concrete classes when responsibility, stability, and testability allow; introduce interfaces or other abstractions when there is a need to separate policy from details, swap behaviors, or protect contracts between modules.
