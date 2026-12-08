# Required Dependencies, Null Checks, and Invariants

## 1. The Constructor Is the Boundary Protecting Valid State

In **Dependency Injection (DI)** design, a class that consumes dependencies receives the required objects from outside instead of instantiating them itself. With **constructor injection**, the dependencies an object needs to operate are passed in immediately upon instantiation. This establishes an important commitment:

> **A successfully created object must have all required dependencies and satisfy the invariants that the constructor is responsible for protecting.**

An **invariant** is a rule that must always hold true for a valid object state, from the moment the constructor completes until the object is used. In a `CheckoutService`, for example:

- The payment gateway (`PaymentGateway`) must exist.
- The receipt sender (`ReceiptSender`) must exist if the service's functionality always requires sending receipts.
- The shop code must have content, not just whitespace.
- The minimum amount must be positive, and the maximum amount must not be less than the minimum.

DI and invariants address two complementary aspects: **the outside decides which dependencies to supply**, while **the constructor decides whether the received configuration satisfies the conditions to create a valid object**. A DI container, if present, does not replace this responsibility.

### Why Fail Early?

The following snippet receives a dependency via the constructor without protecting its state:

```java
final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    void checkout(long amountVnd) {
        gateway.charge(amountVnd); // NullPointerException may occur late.
    }
}
```

`new CheckoutService(null)` succeeds. The error only surfaces when `checkout` is called, possibly minutes later or during a production request. When an error occurs far from the point of instantiation, tracing the misconfiguration is harder.

For required dependencies, checking right in the constructor enables **fail fast**: object creation fails at the wiring point before an invalid object enters the system.

## 2. Classifying Inputs: Required Dependencies, Configuration, and Per-Call Data

Not every value passed into a method plays the same role.

| Value kind | Examples | Where to validate? | Reason |
| --- | --- | --- | --- |
| Required dependency | `PaymentGateway`, `ReceiptSender` | Constructor | Object cannot fulfill its responsibility without it |
| Instance-bound configuration | Shop code, min/max amounts | Constructor | Configuration must stay consistent across the instance lifecycle |
| Per-operation data | Order ID, recipient email, transaction amount | Business method | Changes per invocation and needs operation-level validation |
| Truly optional dependency | Metrics recorder optional under design requirements | Express clearly in the API | Should not let a `null` parameter obscure intent |

For example: the **maximum allowed** amount is a configuration of `CheckoutService`, validated at construction. The amount **of an individual transaction** is validated when calling `checkout`.

An invariant differs from a **method precondition**: an invariant protects the state of an instance; a precondition requires the inputs of a specific call to be valid. Where mutable state exists, every method must also preserve invariants after execution.

## 3. Writing Constructor Injection That Protects Invariants in Plain Java

The following example uses Java 11 or later, without Spring or any DI container. Save the entire snippet as `ConstructorInjectionDemo.java`.

```java
import java.util.Objects;

public final class ConstructorInjectionDemo {
    public interface PaymentGateway {
        void charge(String shopCode, String orderId, long amountVnd);
    }

    public interface ReceiptSender {
        void send(String email, String orderId);
    }

    public static final class CheckoutService {
        private final PaymentGateway gateway;
        private final ReceiptSender receipts;
        private final String shopCode;
        private final long minChargeVnd;
        private final long maxChargeVnd;

        public CheckoutService(
                PaymentGateway gateway,
                ReceiptSender receipts,
                String shopCode,
                long minChargeVnd,
                long maxChargeVnd) {

            // 1. Validate required dependencies.
            this.gateway = Objects.requireNonNull(gateway, "gateway");
            this.receipts = Objects.requireNonNull(receipts, "receipts");

            // 2. Validate configuration: must not be null/empty/whitespace-only.
            if (shopCode == null || shopCode.isBlank()) {
                throw new IllegalArgumentException("shopCode must not be blank");
            }

            // 3. Validate cross-parameter constraints.
            if (minChargeVnd <= 0) {
                throw new IllegalArgumentException("minChargeVnd must be > 0");
            }
            if (maxChargeVnd < minChargeVnd) {
                throw new IllegalArgumentException(
                        "maxChargeVnd must be >= minChargeVnd");
            }

            // 4. Store valid state for use throughout the lifecycle.
            this.shopCode = shopCode.strip();
            this.minChargeVnd = minChargeVnd;
            this.maxChargeVnd = maxChargeVnd;
        }

        public void checkout(String orderId, String email, long amountVnd) {
            // Preconditions for each call, not constructor configuration.
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Invalid orderId");
            }
            if (email == null || email.isBlank()) {
                throw new IllegalArgumentException("Invalid email");
            }
            if (amountVnd < minChargeVnd || amountVnd > maxChargeVnd) {
                throw new IllegalArgumentException("Amount out of allowed range");
            }

            // Perform side effects only after validating inputs.
            gateway.charge(shopCode, orderId, amountVnd);
            receipts.send(email, orderId);
        }
    }

    public static final class LoggingGateway implements PaymentGateway {
        @Override
        public void charge(String shopCode, String orderId, long amountVnd) {
            System.out.println(
                    "Charged " + amountVnd + " VND for " + orderId
                            + " at " + shopCode);
        }
    }

    public static final class LoggingReceiptSender implements ReceiptSender {
        @Override
        public void send(String email, String orderId) {
            System.out.println("Sent receipt " + orderId + " to " + email);
        }
    }

    public static void main(String[] args) {
        // Composition root: create, select, and wire objects.
        PaymentGateway gateway = new LoggingGateway();
        ReceiptSender sender = new LoggingReceiptSender();

        CheckoutService service = new CheckoutService(
                gateway, sender, "SHOP-01", 1_000, 10_000_000);

        service.checkout("ORDER-01", "an@example.com", 150_000);
    }
}
```

Run:

```bash
javac ConstructorInjectionDemo.java
java ConstructorInjectionDemo
```

Here, `CheckoutService` only uses the `PaymentGateway` and `ReceiptSender` contracts. `main` acts as the **composition root**: deciding which implementations are created, then passing them into the constructor. Everything happens in plain Java.

**Conditions guaranteed by the constructor:** If `new CheckoutService(...)` returns an object successfully, `gateway` and `receipts` fields are non-null, `shopCode` has content, `minChargeVnd > 0`, and `maxChargeVnd >= minChargeVnd`. This does not mean the gateway will always succeed over the network or that receipts are guaranteed to be delivered: those are external conditions that cannot be guaranteed by the constructor alone.

### Validation Order and Side Effects

Prefer **validating input values before performing external side effects**. Constructors should generally avoid network connections, sending notifications, writing data, or registering callbacks that leak `this` while state is incomplete. When a dependency actually needs to connect or close resources, the composition root or a lifecycle-managing component can take on that responsibility.

In the example, `checkout` validates data before charging. Still, if `charge` succeeds while `send` fails, the application still needs a business policy such as retry or an outbox mechanism. **DI does not automatically create transactions across systems.**

## 4. Choosing Null Checks and Exception Types

### `Objects.requireNonNull`

```java
this.gateway = Objects.requireNonNull(gateway, "gateway");
```

If `gateway` is `null`, Java throws `NullPointerException` right when constructing the service. The `"gateway"` name argument helps the error message identify which field is missing.

Manual checking is also valid:

```java
if (gateway == null) {
    throw new IllegalArgumentException("gateway is required");
}
this.gateway = gateway;
```

What matters is **choosing a consistent convention and failing early and clearly**, rather than mandating a single exception type.

| Situation | Common Java exception | Example |
| --- | --- | --- |
| Required reference is `null` | `NullPointerException` via `Objects.requireNonNull`, or `IllegalArgumentException` per API convention | Missing `PaymentGateway` |
| Passed value is invalid | `IllegalArgumentException` | `minChargeVnd <= 0`, whitespace-only shop code |
| An operation cannot run due to current object state | `IllegalStateException` where appropriate | Calling a method after the object has been closed |
| Error originating from an external service | Domain- or adapter-defined exception | Payment gateway not responding |

`Objects.requireNonNull` **only checks for non-null**. It does not guarantee a non-empty string, positive number, non-empty list, existing file, or healthy connection. Those rules must be checked separately whenever they are actual API constraints.

For strings, `isBlank()` detects empty or Unicode-whitespace-only strings as defined by Java; `strip()` removes leading and trailing whitespace. On Java 8, use equivalent methods or build another suitable validation rule since `isBlank()` and `strip()` were introduced in Java 11.

### Do Nullability Annotations Replace Runtime Checks?

Annotations such as `@NonNull` and `@NotNull` can assist IDEs, static analysis tools, or validation libraries. However, **their semantics and enforcement mechanisms depend on the annotation and ecosystem**; merely writing an annotation does not automatically ensure Java will throw an error in the constructor. If the non-null constraint is part of the runtime contract, verify that a validation mechanism is active or check explicitly in code.

## 5. Invariants Are Stronger Than Marking Fields `final`

`private final PaymentGateway gateway;` prevents reassigning the `gateway` **reference** after initialization, but the gateway object itself can still hold mutable state. Similarly, `final List<String>` does not prevent external code from modifying that list's contents.

For instance, if the constructor receives a list of supported currencies, keeping the original reference can allow invariants to be broken from outside:

```java
// Unsafe if caller retains a reference and mutates the list:
this.supportedCurrencies = supportedCurrencies;
```

When a list is part of state that must stay stable, make a defensive copy:

```java
import java.util.List;
import java.util.Objects;

final class PaymentPolicy {
    private final List<String> supportedCurrencies;

    PaymentPolicy(List<String> supportedCurrencies) {
        Objects.requireNonNull(supportedCurrencies, "supportedCurrencies");
        if (supportedCurrencies.isEmpty()
                || supportedCurrencies.stream().anyMatch(
                        value -> value == null || value.isBlank())) {
            throw new IllegalArgumentException(
                    "At least one valid currency code is required");
        }
        this.supportedCurrencies = List.copyOf(supportedCurrencies);
    }

    List<String> supportedCurrencies() {
        return supportedCurrencies;
    }
}
```

`List.copyOf` (Java 10+) creates a list that cannot be modified via the list API and rejects `null` elements. Checking beforehand provides a more specific message for invalid data. If the elements are **mutable** objects, copying the list is not yet a **deep copy**: you still need to decide whether to copy each element.

**Invariants must be maintained after construction.** If a class allows changing configuration through setters or update methods, those methods must validate and preserve the corresponding constraints. Preferring `final` fields and immutable configuration reduces the number of code paths you have to guard.

## 6. Truly Optional Dependencies Should Be Modeled Explicitly

Do not assume every parameter can accept `null`. If sending a receipt is a mandatory business requirement, this is a misconfiguration:

```java
CheckoutService service = new CheckoutService(
        paymentGateway, null, "SHOP-01", 1_000, 10_000_000);
```

If the business **genuinely allows skipping receipts**, choose one of these expressive APIs:

- Design two separate use cases if behavior and responsibilities differ significantly.
- Supply an intentional `NoOpReceiptSender` when skipping is an accepted policy. With this approach, the interface remains required, while the caller explicitly picks a "do nothing" implementation.
- Use an option expressed clearly in configuration or the constructor if the optional behavior makes sense for the domain.

`null` is not a good tool for expressing policy because callers have trouble distinguishing "intentionally disabled" from "forgot to pass dependency." Nor should you use `Objects.requireNonNullElse(...)` to silently substitute a **required** dependency: that can mask configuration bugs.

## 7. Testing Constructors and Invariants in Plain Java

You do not need a DI container to verify an object's validity. Create `ConstructorInjectionDemoTest.java` alongside the example file:

```java
public final class ConstructorInjectionDemoTest {
    static final class RecordingGateway
            implements ConstructorInjectionDemo.PaymentGateway {
        int calls;
        long lastAmount;

        @Override
        public void charge(String shopCode, String orderId, long amountVnd) {
            calls++;
            lastAmount = amountVnd;
        }
    }

    static final class RecordingSender
            implements ConstructorInjectionDemo.ReceiptSender {
        int calls;

        @Override
        public void send(String email, String orderId) {
            calls++;
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expect(
            Class<? extends RuntimeException> expected, Runnable action) {
        try {
            action.run();
        } catch (RuntimeException exception) {
            if (expected.isInstance(exception)) {
                return;
            }
            throw new AssertionError(
                    "Wrong exception type: " + exception.getClass(), exception);
        }
        throw new AssertionError("Missing exception " + expected.getName());
    }

    public static void main(String[] args) {
        RecordingGateway gateway = new RecordingGateway();
        RecordingSender sender = new RecordingSender();

        // Required dependencies: do not accept null.
        expect(NullPointerException.class,
                () -> new ConstructorInjectionDemo.CheckoutService(
                        null, sender, "SHOP-01", 1_000, 10_000));
        expect(NullPointerException.class,
                () -> new ConstructorInjectionDemo.CheckoutService(
                        gateway, null, "SHOP-01", 1_000, 10_000));

        // Configuration must satisfy invariants.
        expect(IllegalArgumentException.class,
                () -> new ConstructorInjectionDemo.CheckoutService(
                        gateway, sender, "   ", 1_000, 10_000));
        expect(IllegalArgumentException.class,
                () -> new ConstructorInjectionDemo.CheckoutService(
                        gateway, sender, "SHOP-01", 0, 10_000));
        expect(IllegalArgumentException.class,
                () -> new ConstructorInjectionDemo.CheckoutService(
                        gateway, sender, "SHOP-01", 10_000, 1_000));

        // Valid object is created successfully.
        ConstructorInjectionDemo.CheckoutService service =
                new ConstructorInjectionDemo.CheckoutService(
                        gateway, sender, "SHOP-01", 1_000, 10_000);

        // Invalid input must be rejected before side effects.
        expect(IllegalArgumentException.class,
                () -> service.checkout("ORDER-01", "an@example.com", 500));
        check(gateway.calls == 0, "Must not charge");
        check(sender.calls == 0, "Must not send receipt");

        service.checkout("ORDER-02", "an@example.com", 5_000);
        check(gateway.calls == 1, "Must charge exactly once");
        check(gateway.lastAmount == 5_000, "Wrong amount");
        check(sender.calls == 1, "Must send exactly one receipt");

        System.out.println("All tests passed.");
    }
}
```

Run:

```bash
javac ConstructorInjectionDemo.java ConstructorInjectionDemoTest.java
java ConstructorInjectionDemoTest
```

Each constructor test uses an intentional combination of inputs; test doubles record calls and help prove that invalid requests cause no side effects. In a real project, these cases can be converted into parameterized tests with JUnit, though the properties being tested remain unchanged.

Add boundary cases where meaningful to the domain: amounts equal to min/max limits, whitespace-only strings, `null` data, lists mutated externally, or dependencies throwing exceptions.

## 8. Design Decisions That Easily Go Wrong

| Signal | Risk | Adjustment |
| --- | --- | --- |
| Constructor only assigns fields without `null` checks | Objects missing dependencies can still be created | Validate required dependencies right inside the constructor |
| Checks `null` but ignores empty values or cross-field constraints | Meaningless or contradictory state | Add domain rules into the constructor |
| Uses setters for always-required dependencies | Object spends time in an unusable state | Switch to constructor injection |
| Lets `null` implicitly represent "optional" | Hard to know caller intent | Design an API that explicitly expresses optional policy |
| Constructor creates clients, makes network calls, or reads global config | Mixes invariant validation with infrastructure setup | Wire at the composition root; let adapters handle infrastructure |
| `final` while keeping a reference to a mutable collection from caller | Caller can still break invariants | Defensive copy, minimize mutable state |
| Constructor takes too many unrelated dependencies | Class may be carrying multiple responsibilities | Review service scope; split appropriate use cases or policies |
| Checks dependency health only in the constructor | Does not guarantee external service stays available | Handle call-time failures; add retry/timeout/circuit breaker if needed |
| Checks monetary amounts using `double` | Floating-point representation error can affect money calculations | Use smallest unit with `long` or `BigDecimal` per domain convention |

A constructor should **establish a valid, clear state that is cheap to verify**. Do not try to verify every external-world condition upon creation. For instance, a gateway may be reachable when creating the service yet lose connectivity when an actual transaction occurs.

Regarding lifecycle and scope, if the same `CheckoutService` is shared across multiple requests, the dependencies it holds must also be evaluated for thread safety. `final` prevents field reassignment, but does not automatically make a gateway with mutable state thread-safe. The party creating and wiring objects is responsible for choosing an appropriate reuse scope.

## 9. From Plain Java to a DI Container

In plain Java, the wiring point can be written directly:

```java
PaymentGateway gateway = new LoggingGateway();
ReceiptSender sender = new LoggingReceiptSender();
CheckoutService service = new CheckoutService(
        gateway, sender, "SHOP-01", 1_000, 10_000_000);
```

When an application uses a DI container, the container can instantiate `gateway` and `sender`, then invoke that exact constructor. **Invariants inside the constructor must still be protected**, even when a framework wires dependencies automatically. A container can help catch missing beans or misconfiguration at startup, but it does not inherently understand every business rule such as "maximum amount must be greater than or equal to minimum."

Therefore, learn constructor injection, composition roots, scope, and lifecycles in plain Java first. When extending to a container, you can still distinguish two responsibilities: **the wiring site supplies dependencies; the receiving class protects its own valid state.**

## 10. Practice Exercises

**Exercise 1 — Invariant analysis:** Write a `RetryPolicy` class taking `maxAttempts`, `initialDelayMillis`, and `maxDelayMillis`. Determine which conditions must hold in the constructor: attempts must be positive, delays must be non-negative, and max delay must not be less than initial delay. Add at least four tests for invalid data.

**Exercise 2 — Separating boundaries:** Given a `ReportService` needing a required `ReportRepository`, a `Clock` to determine the current date, and a `reportId` that varies per export. Decide which components should use constructor injection, which values should be passed to methods, and the right place to instantiate `Clock.systemUTC()`.

**Exercise 3 — Invariants and mutable collections:** Create a `DeliveryPolicy` class taking a list of service regions. Write a test that mutates the original list after creating the policy and proves the policy is unaffected. Use `List.copyOf` or an appropriate copying strategy.

**Self-check:** If a constructor completes successfully, what can you assert with certainty about the object? What can still fail later due to network, request data, scope, or external dependencies? Answering both questions clearly helps design the constructor contract at the right level, avoiding both under-checking and over-promising beyond its scope.
