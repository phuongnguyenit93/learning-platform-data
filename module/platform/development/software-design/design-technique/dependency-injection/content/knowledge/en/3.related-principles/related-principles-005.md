# Object Composition Instead of Inheritance When Swapping Collaborators

## 1. Design problem: a class must work with multiple changeable components

In object-oriented programming, **inheritance** represents an *is-a* relationship: a subclass is a valid kind of its superclass. **Object composition** represents a *has-a/uses-a* relationship: an object holds references to other objects and delegates work to them.

The principle **"favor object composition over inheritance"** is especially useful when what needs to vary is a **collaborator**—such as fee calculation, data storage, notification delivery, or calling an external system. In such cases, we usually want to swap **the object being used** without creating a **new subclass of the object doing the using**.

In the Dependency Injection (DI) module, this principle connects directly to these ideas:

- **Composition**: a business class holds one or more collaborating objects in fields and delegates work to them.
- **Dependency Injection**: collaborating objects are created, selected, and **passed from outside** into the business class, rather than the business class deciding how to create them itself.
- **Inversion of Control (IoC)**: authority over instantiating and wiring is transferred to the application assembly point, commonly called the **composition root**.

DI is usually implemented using composition, yet they are not synonymous: a class can use composition while still calling `new` on its collaborators; only when collaborators are supplied from outside do we have injection. Both techniques can be used in plain Java without a DI container.

**Learning objectives:** after this lesson, you will be able to recognize when inheritance is being used to swap a dependency, refactor that design to composition and constructor injection, and evaluate the costs and limits of that choice.

## 2. When inheritance is used to swap collaborators, class count grows rapidly

Suppose an order-processing system has two independent choices:

1. **Delivery fee policy:** flat fee or free above an order threshold.
2. **Notification channel:** send email or log notifications to the console in a demo environment.

An easy-to-fall-into design creates a subclass for each combination:

```text
CheckoutService
├── FixedFeeEmailCheckoutService
├── FixedFeeConsoleCheckoutService
├── FreeThresholdEmailCheckoutService
└── FreeThresholdConsoleCheckoutService
```

Each subclass must decide both **how to calculate the fee** and **how to notify**. Adding one more fee policy and one more notification channel can grow combinations from `2 × 2 = 4` to `3 × 3 = 9` subclasses. With `m` fee policies and `n` notification channels, creating a subclass per combination risks producing up to `m × n` variants.

An example reflecting this design smell:

```java
// Anti-pattern illustration, not a standalone runnable program.
class CheckoutService {
    long deliveryFee(long subtotalVnd) {
        return 30_000;
    }

    void notifyCustomer(String orderId, long totalVnd) {
        // Send default email.
    }

    long checkout(String orderId, long subtotalVnd) {
        long totalVnd = subtotalVnd + deliveryFee(subtotalVnd);
        notifyCustomer(orderId, totalVnd);
        return totalVnd;
    }
}

class FreeThresholdConsoleCheckoutService extends CheckoutService {
    @Override
    long deliveryFee(long subtotalVnd) {
        return subtotalVnd >= 500_000 ? 0 : 30_000;
    }

    @Override
    void notifyCustomer(String orderId, long totalVnd) {
        System.out.println(orderId + ": " + totalVnd);
    }
}
```

This style can work, yet it turns two independent collaborators into branches of a class hierarchy. It introduces concrete risks:

- **Combinatorial explosion of variants:** adding an option along one axis forces creating additional classes for the other axes.
- **Binding choices to class types:** the caller creating `CheckoutService` must know the exact subclass combining both policies.
- **Hard to test in parts:** wanting to test total calculation without sending real emails still requires dealing with inherited or overridden behavior.
- **Coupling to superclass details:** subclasses may need to know superclass method call order, internal state, and "hooks." Modifying the superclass can affect many subclasses.

**The issue lies in the axes of change.** Delivery fee and notification channel are two independent collaborating behaviors; they are not inherently different "kinds" of checkout service. Separating them into distinct objects makes more sense when they need to be swapped frequently.

## 3. Turning varying behaviors into composed collaborators

We define two small contracts, each describing a **role that `CheckoutService` actually needs**:

```text
                            Composition root
                           creates and passes
                                /        \
                               v          v
CheckoutService ----uses----> DeliveryFeePolicy
       |
       +------------uses----> OrderNotifier
```

`CheckoutService` holds references to `DeliveryFeePolicy` and `OrderNotifier`; each behavior can have multiple implementations. The composition root decides the **concrete pair of objects** before creating `CheckoutService`.

### 3.1. Runnable example in plain Java

Save the following code to `CheckoutApp.java`:

```java
import java.util.Objects;

interface DeliveryFeePolicy {
    long feeFor(long subtotalVnd);
}

final class FlatDeliveryFee implements DeliveryFeePolicy {
    private final long feeVnd;

    FlatDeliveryFee(long feeVnd) {
        if (feeVnd < 0) {
            throw new IllegalArgumentException("Fee must not be negative");
        }
        this.feeVnd = feeVnd;
    }

    @Override
    public long feeFor(long subtotalVnd) {
        return feeVnd;
    }
}

final class FreeOverThresholdFee implements DeliveryFeePolicy {
    private final long thresholdVnd;
    private final long feeVnd;

    FreeOverThresholdFee(long thresholdVnd, long feeVnd) {
        if (thresholdVnd <= 0 || feeVnd < 0) {
            throw new IllegalArgumentException("Invalid threshold/fee");
        }
        this.thresholdVnd = thresholdVnd;
        this.feeVnd = feeVnd;
    }

    @Override
    public long feeFor(long subtotalVnd) {
        return subtotalVnd >= thresholdVnd ? 0 : feeVnd;
    }
}

interface OrderNotifier {
    void notifyConfirmed(String orderId, long totalVnd);
}

final class ConsoleOrderNotifier implements OrderNotifier {
    @Override
    public void notifyConfirmed(String orderId, long totalVnd) {
        System.out.println("Confirmed " + orderId + ", total: " + totalVnd);
    }
}

final class CheckoutService {
    private final DeliveryFeePolicy feePolicy;
    private final OrderNotifier notifier;

    CheckoutService(DeliveryFeePolicy feePolicy, OrderNotifier notifier) {
        this.feePolicy = Objects.requireNonNull(feePolicy, "feePolicy");
        this.notifier = Objects.requireNonNull(notifier, "notifier");
    }

    long checkout(String orderId, long subtotalVnd) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("Subtotal must be positive");
        }

        long feeVnd = feePolicy.feeFor(subtotalVnd);
        if (feeVnd < 0) {
            throw new IllegalStateException("Delivery fee must not be negative");
        }

        long totalVnd = Math.addExact(subtotalVnd, feeVnd);
        notifier.notifyConfirmed(orderId, totalVnd);
        return totalVnd;
    }
}

public class CheckoutApp {
    public static void main(String[] args) {
        // Composition root of the example: creates and wires objects.
        DeliveryFeePolicy policy = new FreeOverThresholdFee(500_000, 30_000);
        OrderNotifier notifier = new ConsoleOrderNotifier();

        CheckoutService checkout = new CheckoutService(policy, notifier);
        checkout.checkout("ORDER-101", 600_000);  // Total 600_000 VND

        // Swap policy only at the wiring site; CheckoutService remains unchanged.
        CheckoutService anotherCheckout = new CheckoutService(
                new FlatDeliveryFee(25_000),
                notifier);
        anotherCheckout.checkout("ORDER-102", 100_000); // Total 125_000 VND
    }
}
```

Compile and run:

```bash
javac CheckoutApp.java
java CheckoutApp
```

Expected output:

```text
Confirmed ORDER-101, total: 600000
Confirmed ORDER-102, total: 125000
```

Here, `CheckoutService` has no subclasses. If an `EmailOrderNotifier` adapter is needed, simply implement `OrderNotifier` and choose it at the composition root. If another fee policy is needed, simply implement `DeliveryFeePolicy`. Two independent changes do not force creating new checkout classes for every combination.

**Contracts must carry proper semantics:** `DeliveryFeePolicy.feeFor` must return a non-negative fee amount in VND for a valid `subtotalVnd`; `OrderNotifier.notifyConfirmed` is a notification action and can fail due to I/O in a real adapter. An interface does not replace documenting and verifying the semantics of implementations.

### 3.2. Comparing extensibility

| Aspect | Inheritance to choose collaborators | Composition + constructor injection |
| --- | --- | --- |
| Adding a fee policy | May require creating a subclass for each notification channel. | Add one `DeliveryFeePolicy`; choose it at the composition root. |
| Adding a notification channel | May require creating a subclass for each fee policy. | Add one `OrderNotifier`; choose it at the composition root. |
| Business processing class | Tied to superclass extension points and subclasses. | Calls into collaborator contracts. |
| Testing | Often requires creating a subclass or disabling inherited behavior. | Pass fakes/stubs directly. |
| Remaining complexity | Lies in class hierarchy and override rules. | Lies in contracts, object graph, configuration, and object lifecycles. |

Composition reduces the need to **define classes for each combination**; it does not eliminate the actual number of configurations. If a system supports 9 combinations, we still need to decide whether those 9 combinations are valid and test the important ones.

## 4. Constructor injection enables testing without calling external systems

Suppose the real notification adapter sends emails. The test only wants to verify the fee-addition business logic and calling the right collaborator, without sending any emails. We pass a simple fake through the constructor.

Save the following to `CheckoutAppTest.java`, in the same directory as `CheckoutApp.java`:

```java
final class RecordingNotifier implements OrderNotifier {
    int callCount;
    String orderId;
    long totalVnd;

    @Override
    public void notifyConfirmed(String orderId, long totalVnd) {
        callCount++;
        this.orderId = orderId;
        this.totalVnd = totalVnd;
    }
}

public class CheckoutAppTest {
    public static void main(String[] args) {
        // Fixed 7_000 VND fee stub, no need to construct a delivery system.
        DeliveryFeePolicy feePolicy = subtotalVnd -> 7_000;
        RecordingNotifier fake = new RecordingNotifier();
        CheckoutService checkout = new CheckoutService(feePolicy, fake);

        long returnedTotal = checkout.checkout("ORDER-TEST", 100_000);

        if (returnedTotal != 107_000
                || fake.callCount != 1
                || !"ORDER-TEST".equals(fake.orderId)
                || fake.totalVnd != 107_000) {
            throw new AssertionError("Checkout handled collaborators incorrectly");
        }
        System.out.println("PASS");
    }
}
```

Run:

```bash
javac CheckoutApp.java CheckoutAppTest.java
java CheckoutAppTest
```

Result: `PASS`.

This test verifies **how `CheckoutService` collaborates with its dependencies** without needing a DI container or mocking library. It **does not test** email connectivity, fee calculation accuracy in real adapters, configuration, or external system error handling. Those require appropriate contract tests or integration tests.

The key point is that we do not need to add `TestCheckoutService extends CheckoutService` to replace the notification method: the fake object is passed in through an **explicit dependency seam**.

## 5. How do object composition, Strategy, DIP, and IoC relate?

These concepts often appear together yet play distinct roles:

| Concept | Role in the example |
| --- | --- |
| **Composition** | `CheckoutService` holds and uses two objects: `feePolicy` and `notifier`. |
| **Strategy pattern** | `DeliveryFeePolicy` encapsulates interchangeable fee calculation algorithms. |
| **Dependency Injection** | The constructor accepts two objects created outside. |
| **Inversion of Control** | `CheckoutApp.main` controls selection and wiring instead of `CheckoutService`. |
| **Dependency Inversion Principle (DIP)** | Business logic depends on the `DeliveryFeePolicy` and `OrderNotifier` contracts rather than concrete adapters. |
| **Open/Closed Principle (OCP)** | A new fee policy can be added via a new implementation without editing checkout logic, if the contract stays unchanged. |

Not every composition obeys DIP. This example **uses composition yet stays coupled to dependency creation**:

```java
// Illustrative code: dependency choice is fixed inside the class.
class TightlyCoupledCheckout {
    private final DeliveryFeePolicy feePolicy = new FlatDeliveryFee(30_000);
}
```

It holds a collaborating object yet still decides the implementation. DI moves the creation and collaborator-selection decision outside. Conversely, passing `VendorEmailSdk` directly into a constructor via DI can still couple business logic to a vendor's API; **DI does not automatically guarantee DIP**.

Similarly, OCP does not mean never modifying existing classes. If business requirements or contract semantics change, modifying existing classes is normal. The benefit is that **anticipated variations** can be added at sensible extension points without modifying orchestration logic.

## 6. When is inheritance still the right choice?

Favoring composition does not mean "banning `extends`." Inheritance can be appropriate when:

- There is a genuine **is-a** relationship, and the subclass can substitute for the superclass while still satisfying relevant assumptions, preconditions, and postconditions (**Liskov Substitution Principle**).
- There is a stable, documented, and well-controlled extension protocol; for example, a framework requires extending a base class with defined hooks.
- Classes share a stable **abstraction**, rather than merely happening to share a few lines of code.

For instance, multiple classes implementing `OrderNotifier` demonstrate polymorphism through an interface. Composition does not eliminate polymorphism or the need to organize types; it reduces reliance on **implementation inheritance** for swapping collaborators.

A useful rule of thumb:

- If the description is **"A is a kind of B"** and every valid call on B must also make sense on A, consider a type hierarchy.
- If the description is **"A needs to use B to do its job"**, especially when B can vary independently, consider composition and inject B.

**Example:** `CheckoutService` "uses a delivery fee policy," rather than "is a delivery fee policy." Therefore, the service should hold a `DeliveryFeePolicy` rather than extending it or creating subclasses just to swap policies.

## 7. Choosing the right time and place to swap collaborators

### 7.1. Swapping at startup differs from swapping per request

Constructor injection typically selects implementations **when building the object graph**. In the example above, a `CheckoutService` keeps the fee policy passed into it; it does not swap policies by itself on every request.

If the policy depends on per-order data, such as delivery zone or membership tier, we can:

- Inject a `DeliveryFeePolicy` that knows how to compute based on input data passed at call time; or
- Inject a `DeliveryFeePolicyResolver`/factory tasked with selecting the appropriate policy for the order context.

Using a resolver should only be done when per-request variation is a real requirement. Do not turn fixed choices into a hard-to-trace dynamic registry. Avoid letting business classes call directly into a global service locator like `Container.get(...)` to find dependencies: that hides what the class needs and makes isolated testing harder.

### 7.2. Usage scope and lifecycle must match

Composition and DI give us the ability to pass the same collaborator to multiple services or create a new collaborator for each service. However, the designer must decide:

- An **immutable fee policy holding no request state** can be shared if its implementation is safe for concurrent use.
- An object holding state **specific to one request** must not be accidentally injected into a long-lived shared service, which would mix data across requests.
- Collaborators owning connections, streams, thread pools, or resource-holding clients must have rules for **who creates, who closes, and when to close**. Constructor injection does not automatically release resources.

A DI container can help configure scopes or lifecycles, yet it cannot fix a non-thread-safe object or automatically make mismatched scopes compatible.

### 7.3. Avoid over-abstracting beyond actual needs

Not every variation deserves its own interface. A simple calculation function, data object, monetary value, or temporary collection can usually be instantiated directly. Creating an interface for every class and injecting every `new` increases the number of objects to comprehend without necessarily reducing coupling.

Costs of composition include numerous collaborators, long constructors, assembly code, contracts to maintain, and configuration combinations to test. If a class receives too many dependencies, re-evaluate its responsibilities before merely adding a container to auto-wire them.

## 8. How to migrate an inheritance-based system to composition

When encountering a class hierarchy using overrides to swap collaborators, follow these steps:

1. **Identify axes of variation:** list which behaviors differ across subclasses and which always remain the same.
2. **Extract collaborator contracts:** name them by the needed role, such as `DeliveryFeePolicy`, rather than by current technology details or existing subclasses.
3. **Move each variant's logic:** implement the contracts as independent classes, avoiding reliance on private/protected data of the base class.
4. **Pass via constructor:** the business class accepts required collaborators and invokes them via their contracts; validate required dependencies at construction time.
5. **Move implementation selection:** relocate configuration and object creation to the composition root; determine scopes and resource ownership.
6. **Test behavior and integration:** use fakes for business logic, real tests for adapters and wiring; finally remove subclasses that are no longer needed.

In a real system, the entire change does not have to happen all at once. You can migrate one axis of variation at a time to preserve behavior while shrinking the class hierarchy.

## 9. Practice exercise

**Context:** `ReportService` currently has four subclasses: `CsvFileReportService`, `CsvEmailReportService`, `PdfFileReportService`, `PdfEmailReportService`. Each class overrides how to **format the report** and **deliver the report**.

Perform the following:

1. Identify the two axes of variation and explain why each axis suits a separate collaborator.
2. Propose two contracts, such as `ReportFormatter` (input is report data, output is formatted content) and `ReportPublisher` (takes content along with destination info).
3. Write the constructor `ReportService(ReportFormatter formatter, ReportPublisher publisher)`; create a composition root wiring `CsvFormatter` with `EmailPublisher`.
4. Write a fake publisher to verify the report is published exactly once; indicate which parts still require integration testing.
5. Give one case where inheritance may still be reasonable, and one case where adding an interface is unnecessary.

**Self-check hint:** `ReportService` orchestrates the report-generation task, while formatter and publisher vary independently. The composition root selects each implementation; unit tests pass a fake publisher and thus do not need file I/O or email sending. Integration tests must still verify CSV/PDF formatting and the real delivery mechanism. If a framework provides a base class with a stable extension contract, inheritance may fit; if creating a DTO for each report, there is no need to pass that DTO through DI.

**Takeaway:** When the requirement is to **swap components that a class uses**, prefer extracting them as collaborators and connecting them via a *has-a/uses-a* relationship. Constructor injection makes dependencies explicit; the composition root controls instantiation and wiring. Inheritance still plays a role when a valid *is-a* relationship exists, while scope, lifecycle, integration testing, and contract clarity still require intentional design.
