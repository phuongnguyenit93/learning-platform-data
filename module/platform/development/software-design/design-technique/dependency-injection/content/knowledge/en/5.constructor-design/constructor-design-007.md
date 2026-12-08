# Keeping Constructors Easy to Use in Both Application Code and Tests

## 1. The Constructor Is the Object Wiring Contract

In **Dependency Injection (DI)**, a constructor does more than initialize starting state. It is also a public contract declaring **which dependencies an object needs to operate properly**. Application code at the **composition root** uses that contract to create and connect objects; test code uses that exact same contract to supply fakes, stubs, or controlled real instances.

In the **Constructor Design** chapter of the **Dependency Injection** module, the goal is to keep this boundary clear, especially when learning **Inversion of Control (IoC)** in plain Java before extending to DI containers. A good constructor separates *using dependencies* from *creating and wiring dependencies*, without forcing tests to boot the entire application.

After this lesson, you will be able to:

1. Recognize when a constructor is awkward to call, hard to test, or hides dependencies.
2. Design constructor injection with required dependencies and clearly expressed validity rules.
3. Use a composition root to configure objects in the application, and use test doubles and `Clock.fixed` for deterministic tests.
4. Choose how to handle optional dependencies, multi-parameter configuration, factories, and lifecycles without turning the constructor into the place doing all the work.

## 2. What Does "Easy to Use" Mean?

**Easy to use does not mean a constructor takes as few parameters as possible.** For example, `new ReportService(repository, renderer, clock)` has three essential dependencies yet is easier to understand than `new ReportService()` if the empty constructor secretly looks up a repository, reads environment variables, and constructs an HTTP client inside.

An easy-to-use constructor typically has these traits:

| Trait | In application code | In tests |
| --- | --- | --- |
| Required dependencies are visible in the signature | Composition root knows what to supply | Tests see which collaborators need substituting |
| Parameters are meaningful and unambiguous | Prevents swapping same-typed arguments or `boolean` flags | No guessing what "`true, false, null`" means |
| Does not instantiate/look up infrastructure services | Root owns configuration and wiring | No opening DBs, calling networks, or reading files just to test logic |
| Performs no heavy work or side effects | Fast object creation, clear moment when processing starts | Cheap test-double instantiation independent of environment |
| Validates invariants early with clear messages | Catches misconfiguration at creation time | Failure tests are easy to pinpoint |
| Dependency lifecycles are well-defined | Root can manage closing resources | Tests do not hang due to stray resources or background threads |

Usability is judged from **both the caller's and maintainer's perspectives**: a constructor can be short yet hide too many decisions, or long yet expose that a class is carrying too many responsibilities.

## 3. Designs That Make Constructors Hard to Use

### 3.1. Creating Dependencies Inside the Constructor

```java
// Design to avoid: service handles business logic and selects infrastructure.
final class PlaceOrderService {
    private final OrderStore store;
    private final ReceiptSender sender;

    PlaceOrderService() {
        this.store = new DatabaseOrderStore();
        this.sender = new SmtpReceiptSender();
    }
}
```

Calling `new PlaceOrderService()` looks short, yet testing the service may require preparing a database, configuring SMTP, and handling connection errors. The service is also locked to two concrete implementations. Changing infrastructure forces editing logic inside the service.

In manual DI, those decisions belong in the composition root; the service receives only `OrderStore` and `ReceiptSender`. The two infrastructure classes above are illustrative and need not be implemented to grasp the problem.

### 3.2. Constructors with Many Flags and "Magic" Values

```java
// Hard to read and easy to swap arguments:
new ExportService(repo, client, true, false, 3, 2000, "fast");
```

Readers cannot tell what feature `true` enables, whether `3` is retry count or thread count, or whether `2000` is milliseconds or buffer size. Numerous overloads to cover combinations of defaults make initialization rules even harder to predict.

The fix is giving related settings meaningful names, such as `RetryOptions` with `maxAttempts` and `timeoutMillis`, or letting a factory/root pick a named configuration. **Merely bundling every parameter into one big object to shorten the constructor does not fix a class with too many responsibilities.**

### 3.3. Constructors Performing Tasks with Side Effects

```java
final class MetricsClient {
    MetricsClient(String endpoint) {
        // If the constructor here connects over the network, spawns background threads,
        // or registers callbacks, object creation becomes hard to control.
    }
}
```

Avoid performing network I/O, database queries, sending notifications, or launching background jobs by default inside business constructors. Callers need to know **when operations start** and how failures are handled. For infrastructure resources that must open at startup, use a factory at the root with an explicit lifecycle contract rather than letting a business service open them silently.

## 4. Clean and Clear Constructor Injection in Plain Java

Let's build a minimal order-placement scenario. `PlaceOrderService` has three dependencies:

- `OrderStore` persists orders.
- `ReceiptSender` sends notifications after saving.
- `java.time.Clock` provides the current time, avoiding direct calls to `Instant.now()` tied to the real clock in testable logic.

Those are the service's three genuine needs; there is no need to invent an extra `TimeProvider` abstraction solely for testing when the JDK already supplies `Clock`.

Create file **`App.java`**:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

interface OrderStore {
    void save(String orderId, Instant createdAt);
}

interface ReceiptSender {
    void sendReceipt(String orderId);
}

final class PlaceOrderService {
    private final OrderStore store;
    private final ReceiptSender sender;
    private final Clock clock;

    PlaceOrderService(OrderStore store, ReceiptSender sender, Clock clock) {
        // Only verify required dependencies and store references.
        this.store = Objects.requireNonNull(store, "store");
        this.sender = Objects.requireNonNull(sender, "sender");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    void place(String orderId) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }
        Instant createdAt = Instant.now(clock);
        store.save(orderId, createdAt);
        sender.sendReceipt(orderId);
    }
}

// Simple implementation solely to demonstrate wiring at the root.
final class InMemoryOrderStore implements OrderStore {
    private final Map<String, Instant> orders = new LinkedHashMap<>();

    @Override
    public void save(String orderId, Instant createdAt) {
        orders.put(orderId, createdAt);
    }

    Instant createdAtOf(String orderId) {
        return orders.get(orderId);
    }
}

final class ConsoleReceiptSender implements ReceiptSender {
    @Override
    public void sendReceipt(String orderId) {
        System.out.println("Receipt sent for " + orderId);
    }
}

public final class App {
    public static void main(String[] args) {
        // Composition root: choose and wire concrete implementations.
        InMemoryOrderStore store = new InMemoryOrderStore();
        ReceiptSender sender = new ConsoleReceiptSender();
        Clock clock = Clock.systemUTC();

        PlaceOrderService orders = new PlaceOrderService(store, sender, clock);
        orders.place("O-100");
        System.out.println("Created at " + store.createdAtOf("O-100"));
    }
}
```

Compile and run with JDK 8 or later:

```bash
javac App.java
java App
```

The example prints a receipt confirmation line and a UTC timestamp provided by `Clock.systemUTC()`. The printed timestamp changes with each run.

**Responsibility observations:**

1. `PlaceOrderService` knows *how to use* `OrderStore` and `ReceiptSender`, not how concrete implementations are instantiated.
2. `App.main` is the **composition root**: instantiates, configures, and passes dependencies. In a real system, this is where DB adapters, HTTP clients, and related services can be constructed.
3. The constructor stores three `final` references and checks `null` immediately. It does not call `save`, `sendReceipt`, or read the time.
4. `place` takes `orderId` as **per-operation data**, so it validates inside the business method instead of mixing it into the constructor.

In the example, saving the order and sending the receipt is an illustrative workflow, **not handling atomicity between saving and sending**. Real applications must consider send failures, retries/outbox, or appropriate transaction boundaries. The goal of this code is organizing dependencies and constructors.

### 4.1. Dependency Diagram

```mermaid
flowchart TB
    Root["Composition root: App"]
    Store["InMemoryOrderStore"]
    Sender["ConsoleReceiptSender"]
    Clock["Clock.systemUTC()"]
    Service["PlaceOrderService"]

    Root -->|"create"| Store
    Root -->|"create"| Sender
    Root -->|"provide"| Clock
    Root -->|"call constructor"| Service
    Service -.->|"OrderStore"| Store
    Service -.->|"ReceiptSender"| Sender
    Service -.->|"Clock"| Clock
```

The two arrow types are kept distinct: the root is responsible for creating and connecting objects, while the service merely uses the dependencies it receives. This is a practical application of **IoC in object instantiation and wiring**.

## 5. That Same Constructor Makes Testing Simpler

A direct benefit of constructor injection is that **tests do not need to spin up real infrastructure**. You only supply objects conforming to the contracts.

In the next example, `RecordingOrderStore` and `RecordingReceiptSender` are **fakes** that record calls. `Clock.fixed` turns time into fixed data. We assert observable business outcomes rather than private details of the service.

Create file **`AppTest.java`** in the same folder as `App.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public final class AppTest {
    static final class RecordingOrderStore implements OrderStore {
        String savedId;
        Instant savedAt;
        int saveCount;

        @Override
        public void save(String orderId, Instant createdAt) {
            savedId = orderId;
            savedAt = createdAt;
            saveCount++;
        }
    }

    static final class RecordingReceiptSender implements ReceiptSender {
        String sentId;
        int sendCount;

        @Override
        public void sendReceipt(String orderId) {
            sentId = orderId;
            sendCount++;
        }
    }

    public static void main(String[] args) {
        RecordingOrderStore store = new RecordingOrderStore();
        RecordingReceiptSender sender = new RecordingReceiptSender();
        Instant fixedTime = Instant.parse("2025-01-01T00:00:00Z");
        Clock clock = Clock.fixed(fixedTime, ZoneOffset.UTC);

        // Same constructor used by the composition root in App.java.
        PlaceOrderService service = new PlaceOrderService(store, sender, clock);
        service.place("O-101");

        check("O-101".equals(store.savedId), "wrong saved order");
        check(fixedTime.equals(store.savedAt), "wrong createdAt");
        check(store.saveCount == 1, "unexpected save count");
        check("O-101".equals(sender.sentId), "wrong receipt id");
        check(sender.sendCount == 1, "unexpected receipt count");

        // Invalid input is blocked before invoking dependencies.
        try {
            service.place("   ");
            throw new AssertionError("expected IllegalArgumentException");
        } catch (IllegalArgumentException expected) {
            // Valid: method rejected blank orderId.
        }
        check(store.saveCount == 1, "invalid order was saved");
        check(sender.sendCount == 1, "invalid order sent receipt");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac App.java AppTest.java
java AppTest
```

Expected output:

```text
PASS
```

No DI container, test framework, database, or sleep. Each test double implements only the methods the service actually needs. When moving to JUnit/Mockito, **the constructor contract needs no changes**; only test setup and assertions differ.

### 5.1. What the Test Proves

- The service saves using the exact `orderId` and `Instant` obtained from `Clock`.
- The service invokes the sender once valid data is accepted.
- Invalid input is rejected before causing effects on either dependency.
- The test chooses all dependencies without modifying `PlaceOrderService` code.

The assertions above **do not prove call ordering between store and sender**; to verify ordering, have both fakes log into a shared event list. This illustrates testing only the behaviors you need to guarantee, without over-specifying implementation details unless required.

### 5.2. Test Ergonomics Is a Quality Check for the API

If creating a service to test one branch of logic forces a test to declare dozens of mocks, configure confusing flags, or boot a container, revisit how responsibilities and dependencies are structured. Do not default to adding a "test-only constructor" to paper over the issue.

Prefer **the same instantiation API** for runtime and tests. Runtime passes configured real implementations; tests pass fakes or simple controllable implementations. This ensures both environments verify the same design contract.

## 6. Required Dependencies, Optional Dependencies, and Defaults

Constructor injection works best when each parameter represents **a genuinely required need** of the object. For optional needs, three approaches are common:

| Situation | Approach to consider | Notes |
| --- | --- | --- |
| Primary feature always requires sending notifications | Inject required `ReceiptSender` | Do not use `null` to represent "do not send" |
| A deployment configuration wants to skip notifications | Root intentionally injects `NoOpReceiptSender` if business rules allow | Intent of not sending must be clear; avoid dropping critical events |
| Several related configuration options | Create an immutable value object for the option group | Do not bundle unrelated dependencies just to reduce parameter count |
| Collaborator varies per request | Inject factory/provider or pass data to methods | Do not keep short-lived objects in a singleton |
| Several optional fields constructed by callers | Consider a builder for *complex configuration values* | Builders do not replace class responsibility analysis |

Clear intent when disabling notifications in a particular run mode:

```java
final class NoOpReceiptSender implements ReceiptSender {
    @Override
    public void sendReceipt(String orderId) {
        // This run mode intentionally does not send receipts.
    }
}

// Decision lives in the composition root:
ReceiptSender sender = new NoOpReceiptSender();
PlaceOrderService service = new PlaceOrderService(store, sender, clock);
```

Do not automatically substitute `new NoOpReceiptSender()` when `sender == null` inside the service, as that forfeits the chance to catch miswiring. Apply the Null Object pattern only when **skipping behavior is a valid business option** and the configurator sees that choice clearly.

### 6.1. Distinguishing Dependencies from Per-Call Data

Not all data belongs in the constructor. In the example:

- `OrderStore`, `ReceiptSender`, and `Clock` are stable collaborators over the lifetime of `PlaceOrderService`.
- `orderId` varies per call, so it belongs in `place(orderId)`.

Putting `orderId` in the constructor would force creating a new service for every order even when all dependencies are safely shared, and would mix *how the system is wired* with *what data this operation processes*.

Still, not every scalar value belongs on a method. A timeout or region configuration fixed for an instance's lifetime can be a valid constructor parameter. The key question is: **is this value determined at wiring time or at operation execution time?**

## 7. Overly Long Constructors: Fix the Root Cause

Suppose:

```java
final class BillingService {
    BillingService(
            InvoiceRepository invoices,
            CustomerRepository customers,
            TaxCalculator taxes,
            DiscountPolicy discounts,
            PaymentGateway gateway,
            EmailSender emails,
            AuditLog audit,
            Clock clock) {
        // ...
    }
}
```

Eight dependencies is not an absolute prohibition, yet it is a **signal to investigate**. The class may simultaneously be generating invoices, pricing, charging, emailing, and logging audits. The fix is usually splitting responsibilities into meaningful collaborators, such as `InvoiceCalculator` and `PaymentProcessor`, with an orchestration service coordinating them.

Do not mask the issue with a `Dependencies` object holding all eight services unless they form a cohesive concept. That makes the constructor look shorter while tests still have to assemble all dependencies and the class still does too much.

### 7.1. Parameter Object When Values Genuinely Belong Together

Conversely, settings serving a shared purpose can be grouped into a value object:

```java
final class RetryOptions {
    final int maxAttempts;
    final long timeoutMillis;

    RetryOptions(int maxAttempts, long timeoutMillis) {
        if (maxAttempts < 1 || timeoutMillis <= 0) {
            throw new IllegalArgumentException("invalid retry options");
        }
        this.maxAttempts = maxAttempts;
        this.timeoutMillis = timeoutMillis;
    }
}

// Illustrative snippet: keeps configuration as one clear concept.
RetryOptions options = new RetryOptions(3, 2_000);
```

`RetryOptions` expresses a group of settings with shared invariants. When multiple places share the same retry settings, wrapping them lets the root and tests pass a single readable, validated value. This addresses **cohesive parameter groups**, not hiding dependencies.

### 7.2. Constructor Overloads, Builders, and Factories

No single choice fits every case:

- **Primary constructor:** suits a moderate number of required dependencies. Maintains a single invariant-checking point and `final` fields.
- **Constructor overloads:** helpful when a very common, well-defined default exists. If adding overloads, delegate to the primary constructor; do not let each overload construct dependencies differently.
- **Builder:** suits configuration objects with many optional fields or hard-to-follow parameter order. Builders must validate required fields before building.
- **Factory:** suits complex instantiation, config-driven implementation selection, or creating resources with separate lifecycles. A factory can be called in the composition root; for per-operation resources, inject the factory itself when needed.

Do not use a builder merely to dodge a long constructor when the class is genuinely carrying too many responsibilities. Nor should you create an empty constructor requiring a sequence of setter calls to become valid: that creates **half-initialized state** and makes tests easy to misconfigure.

## 8. Validation in Constructors: Check the Right Things

A constructor should guard invariants that must hold as soon as the object is created:

```java
PlaceOrderService(OrderStore store, ReceiptSender sender, Clock clock) {
    this.store = Objects.requireNonNull(store, "store");
    this.sender = Objects.requireNonNull(sender, "sender");
    this.clock = Objects.requireNonNull(clock, "clock");
}
```

Checking `null` for required dependencies makes errors fail at the wiring point rather than causing a late `NullPointerException` during a use case. Including the dependency name in the message helps pinpoint missing configuration quickly.

However, do not put all business validation or I/O into the constructor. For example, validate `orderId` in `place` because the ID belongs to the call. Having a constructor query the DB "to make sure the connection is alive" can prevent tests from instantiating the service; health/connectivity checks belong in dedicated operational or startup steps per application architecture.

### 8.1. Do Not Call Overridable Methods in Constructors

A common Java pitfall:

```java
class BaseProcessor {
    BaseProcessor() {
        initialize(); // Dynamic dispatch before subclass finishes initializing.
    }

    void initialize() { }
}

class CustomProcessor extends BaseProcessor {
    private final String prefix = "READY";

    @Override
    void initialize() {
        // prefix may still be null while BaseProcessor() runs.
        System.out.println(prefix);
    }
}
```

In Java, the superclass constructor runs **before** subclass instance field initialization. Calling an overridable method in a constructor can run subclass code against unready state. Keeping constructors simple and only setting the object's own invariants is much safer.

## 9. How Do Constructors Relate to Scope, Ownership, and Lifecycle?

Constructor injection answers **"how does a consumer receive dependencies?"**, not **"who owns and when are dependencies closed?"**

If the composition root creates a `DataSource` or closable client and injects it into multiple services, the root must keep the resource alive as long as the services use it and close it once they stop operating. A consumer should not unilaterally close a shared dependency when the contract only grants borrowed access.

For short-lived resources, a constructor taking the resource directly often leads to holding references too long:

```java
// Scope mismatch risk if the service lives for the whole application:
final class ExportService {
    private final java.io.InputStream input;

    ExportService(java.io.InputStream input) {
        this.input = input;
    }
}
```

If `ExportService` is reused repeatedly while a stream is valid for only one export, supply the resource per operation via a factory:

```java
interface InputStreamFactory {
    java.io.InputStream open() throws java.io.IOException;
}

final class ExportService {
    private final InputStreamFactory inputFactory;

    ExportService(InputStreamFactory inputFactory) {
        this.inputFactory = java.util.Objects.requireNonNull(
            inputFactory, "inputFactory");
    }

    int firstByte() throws java.io.IOException {
        // Each operation acquires a fresh resource and closes it within usage scope.
        try (java.io.InputStream input = inputFactory.open()) {
            return input.read();
        }
    }
}
```

Here the factory is injected into the constructor; **closing each new stream is `firstByte`'s responsibility** per `open()`'s contract. That is the practical connection among DI, factories, scope, and lifecycle management, even without a container.

A DI container later can help instantiate and supply scoped instances, yet the constructor remains the place declaring required dependencies; a container does not eliminate the responsibility of designing ownership, especially for objects created programmatically.

## 10. Signs Your Design Needs Review

| Signal | Why it causes friction | Remedy |
| --- | --- | --- |
| Empty constructor yet service uses real DB/email/clock | Dependencies are hidden; tests require infrastructure | Constructor injection + composition root |
| Constructor takes many unnamed `boolean`s and numbers | Call sites hard to read, arguments easy to swap | Named configuration, cohesive value objects |
| Calls DB, network, or launches background jobs in constructor | Object creation has side effects; slow and flaky tests | Separate execution/startup steps; instantiate infra at root |
| Uses `null` to signal "dependency not needed" | Unclear invariants, late failures | Model the real option; use Null Object if valid |
| Constructor has very many infrastructure services | Possible single-responsibility violation | Split use cases and collaborators by role |
| Needs a separate constructor solely for unit tests | Two diverging initialization paths | Use the same constructor; inject fakes |
| Calls `ServiceLocator.get(...)` inside constructor | Needs are absent from signature | Pass required dependencies directly |
| Singleton holds per-request resource via constructor | Dependency expires before consumer | Inject factory/provider or pass resource per operation |
| All dependencies share a generic `Object` / `Map` | Loses type safety and API readability | Declare concrete types or meaningful abstractions |
| Builder hides eight independent dependencies in one class | Shorter constructor yet heavy design burden remains | Split responsibilities before optimizing syntax |

## 11. Practice Exercises

**Exercise 1 — Convert to constructor injection.** A `NotificationService` calls `new SmtpClient()` and `System.currentTimeMillis()` inside its constructor. Propose a constructor signature so runtime supplies the client, tests send no emails, and time is controllable.

*Hint:* Inject a mail-sending abstraction and `Clock`; obtain time via `Instant.now(clock)` inside the processing method. The composition root picks the real implementation; tests pick a fake and `Clock.fixed`.

**Exercise 2 — Constructor with cryptic flags.** Consider `new ReportService(repo, true, false, 5000, 2)`. Rewrite the API where `true` means CSV export, `false` means uncompressed, `5000` is timeout, and `2` is retry count.

*Hint:* Separate formatting policy, compression, and retry/timeout configuration. Give each option an explicit name, grouping related settings like `RetryOptions`; you do not need an interface for every value.

**Exercise 3 — Testing without network.** A `CurrencyConverter` receives `ExchangeRateClient` in its constructor. Write a fake returning fixed exchange rates and verify converted amounts, including when the client throws an error.

*Hint:* Tests use the exact same constructor as runtime and control the fake's responses; instantiate the real client only in the composition root.

**Exercise 4 — Dependency count warning.** `OrderCoordinator` currently takes a repository, HTTP client, gateway, logger, email sender, tax policy, discount policy, validator, and scheduler. What should you do before adding a builder?

*Hint:* Group behaviors by use case and responsibility; identify which collaborators can own individual business steps. A builder will not fix a class doing too much.

**Exercise 5 — Per-operation resource.** A singleton `ImportService` receives an `InputStream` in its constructor and processes multiple files sequentially. Analyze the bug and propose an improved API.

*Hint:* A stream is usually readable only once; inject a stream-creating factory or pass the stream to each method, clarify who closes it, and test with `ByteArrayInputStream`.

## 12. Checklist Before Finalizing a Constructor

Do a quick self-review:

1. **Do all required dependencies appear in the signature?** Does the service call `new` for infrastructure adapters or use a service locator?
2. **Does every parameter have a clear purpose?** Are there `boolean`s, `null`s, or unitless numbers making calls hard to read?
3. **Is the object valid right after the constructor?** Must callers invoke extra setters or `init()` before use without the contract stating so?
4. **Is the constructor cheap and free of heavy side effects?** Are I/O, notifications, retries, and background tasks placed appropriately?
5. **Do dependencies live long enough and close in the right place?** Are per-request resources held inside long-lived services?
6. **Can tests wire the service in plain Java?** Can fakes and a fixed clock be passed without editing the class or booting the real application?
7. **Does the dependency count reflect sensible responsibilities?** If too high, have you considered splitting the class instead of wrapping everything in one bag object?

## 13. Summary

A good constructor makes **required dependencies obvious, objects valid as soon as created, and wiring easy to understand**. In the application, the composition root chooses implementations, configures them, and supplies dependencies. In tests, that same constructor receives fakes, stubs, or deterministic objects like `Clock.fixed`.

Prefer **simple constructor injection, validate essential invariants, limit side effects, and align dependencies with proper lifecycles**. When constructors grow bulky, revisit responsibilities and collaborator relationships. These principles retain their value as systems grow from plain Java to DI containers and more sophisticated scoping mechanisms.
