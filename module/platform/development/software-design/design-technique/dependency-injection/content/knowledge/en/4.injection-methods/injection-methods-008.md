# Combining Multiple Injection Methods in the Same Class

> **Chapter:** Injection Methods  
> **Topic:** Intentionally choosing and combining constructor injection, setter injection, and method injection in plain Java.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why a class sometimes needs **multiple ways to receive dependencies** instead of relying on a single one.
2. Classify dependencies by **requiredness**, **optionality**, **stability**, and **per-call variation** to choose the right injection point.
3. Write a Java class combining constructor injection, setter injection, and method injection while maintaining valid state.
4. Identify wiring responsibilities at the **composition root**, while recognizing scope and lifecycle implications.
5. Test each injection path using **plain Java** before considering a DI container.

## 2. Why combine multiple injection methods?

**Dependency Injection (DI)** separates *using* collaborators from *creating and wiring* them. Within a single object, dependencies do not necessarily share the same role or lifecycle.

Consider a notification-sending service:

- The service **must** have a delivery channel to perform its work. This channel is typically chosen when creating the service and used long-term.
- The service **may** write audit logs. Small applications might turn this feature off; other environments might configure an appropriate recorder during initialization.
- Each send operation may need a **different content formatting style**, depending on the recipient or situation; formatting is decided at call time.

If all three are forced into the constructor, callers must supply even the optional component and fix a single formatter for the object's entire lifetime. If all three are moved to setters, the object could be created without its required delivery channel. If callers are required to pass the delivery channel on *every* call, the API repeats an otherwise stable configuration.

Combining injection methods resolves these differences, provided each choice reflects a real design requirement.

| Dependency characteristic | Injection method to consider | Reason |
| --- | --- | --- |
| Required, stable throughout the object's lifetime | **Constructor injection** | Object is valid right at creation; clearly expresses the mandatory contract. |
| Optional, with a safe default; configured before use | **Setter injection** | Callers can override the default when genuinely needed. |
| Needed only for one operation or varies per call | **Method injection** | Each call selects the appropriate dependency without changing shared state. |
| Required yet supplied only via setter | **Consider redesigning** | Creates a window of time where the object is not ready to operate. |
| Assigned directly to a field by a framework (field injection) | **Limit in new designs** | Harder to recognize dependencies and instantiate manually in framework-free tests. |

> **Principle:** A class can combine multiple dependency injection styles, but **any specific dependency should have one clear provision path**. Do not both allow passing the same object through the constructor and changing it via a setter without a concrete business requirement.

## 3. Complete example: three injection methods in one service

The example below runs entirely on the JDK, without Spring, Guice, or extra libraries.

We define three contracts:

- `DeliveryChannel`: delivers content to a destination; **required and stable**, passed via constructor.
- `AuditRecorder`: stores a delivery trace; **optional**, defaults to doing nothing, can be attached via setter.
- `MessageFormatter`: formats content; **can vary per notification**, passed via the `send` method.

Create `Main.java`:

```java
import java.util.Objects;

interface DeliveryChannel {
    void deliver(String recipient, String message);
}

interface AuditRecorder {
    void record(String recipient, String message);
}

interface MessageFormatter {
    String format(String message);
}

// Safe default when the application does not need audit logging.
final class NoOpAuditRecorder implements AuditRecorder {
    static final NoOpAuditRecorder INSTANCE = new NoOpAuditRecorder();

    private NoOpAuditRecorder() {}

    @Override
    public void record(String recipient, String message) {
        // Intentionally does nothing.
    }
}

final class NotificationService {
    private final DeliveryChannel channel;
    private AuditRecorder auditRecorder = NoOpAuditRecorder.INSTANCE;

    // 1. Constructor injection: required dependency.
    NotificationService(DeliveryChannel channel) {
        this.channel = Objects.requireNonNull(channel, "channel");
    }

    // 2. Setter injection: optional dependency, with default.
    void setAuditRecorder(AuditRecorder auditRecorder) {
        this.auditRecorder = Objects.requireNonNull(
                auditRecorder, "auditRecorder");
    }

    // 3. Method injection: dependency used only for this send operation.
    void send(String recipient, String content, MessageFormatter formatter) {
        Objects.requireNonNull(recipient, "recipient");
        Objects.requireNonNull(content, "content");

        MessageFormatter selected =
                Objects.requireNonNull(formatter, "formatter");
        String formatted = Objects.requireNonNull(
                selected.format(content), "formatted");

        channel.deliver(recipient, formatted);
        auditRecorder.record(recipient, formatted);
    }
}

final class ConsoleChannel implements DeliveryChannel {
    @Override
    public void deliver(String recipient, String message) {
        System.out.println("SEND " + recipient + ": " + message);
    }
}

final class ConsoleAuditRecorder implements AuditRecorder {
    @Override
    public void record(String recipient, String message) {
        System.out.println("AUDIT " + recipient + ": " + message);
    }
}

final class PrefixFormatter implements MessageFormatter {
    private final String prefix;

    PrefixFormatter(String prefix) {
        this.prefix = Objects.requireNonNull(prefix, "prefix");
    }

    @Override
    public String format(String message) {
        return prefix + message;
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root: create and configure objects.
        DeliveryChannel channel = new ConsoleChannel();
        NotificationService service = new NotificationService(channel);
        service.setAuditRecorder(new ConsoleAuditRecorder());

        // Caller provides a formatter for each operation.
        service.send(
                "an@example.test",
                "Đơn hàng đã xác nhận",
                new PrefixFormatter("[VI] "));
        service.send(
                "binh@example.test",
                "Payment completed",
                new PrefixFormatter("[EN] "));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
SEND an@example.test: [VI] Đơn hàng đã xác nhận
AUDIT an@example.test: [VI] Đơn hàng đã xác nhận
SEND binh@example.test: [EN] Payment completed
AUDIT binh@example.test: [EN] Payment completed
```

This is a simulated example: `ConsoleChannel` prints notifications to the screen rather than sending real emails. `ConsoleAuditRecorder` likewise prints only to the console.

### 3.1. Reading the example by dependency provision timing

```mermaid
flowchart TD
    Root["Composition root (Main.main)"]
    Channel["ConsoleChannel"]
    Audit["ConsoleAuditRecorder"]
    Service["NotificationService"]
    Caller["send(...) call"]
    Formatter["PrefixFormatter"]

    Root -->|"creates"| Channel
    Root -->|"creates and passes via constructor"| Service
    Channel -->|"constructor injection"| Service
    Root -->|"configures setter"| Audit
    Audit -->|"setter injection"| Service
    Caller -->|"calls send(..., formatter)"| Service
    Formatter -->|"method injection, per call"| Service
```

**Constructor:** `NotificationService` has no state missing `DeliveryChannel` after successful construction; the `final` field prevents changing the delivery channel reference via reassignment.

**Setter:** if `setAuditRecorder` is not called, the service still runs with `NoOpAuditRecorder`. The recorder is genuinely optional. In the example, the setter is called **before sending begins**, during the application configuration step.

**Method:** two calls to `send` use two different `PrefixFormatter` instances. The formatter is not stored in a field of `NotificationService`, so it does not accidentally become shared state across calls.

## 4. Choosing boundaries between the three injection styles

### 4.1. Required dependency: constructor

When missing a collaborator makes it **impossible for the service to function properly**, express that requirement in the constructor. Check for `null` right at object creation:

```java
NotificationService service = new NotificationService(channel);
// new NotificationService(null) throws NullPointerException immediately.
```

The benefit is that configuration errors surface early rather than waiting for the first business call. Anyone reading the constructor signature also sees what the service needs.

### 4.2. Optional dependency: setter with an intentional default

Setters fit when an additional feature may **remain unconfigured**, yet the object still carries well-defined behavior. In the example, the default `NoOpAuditRecorder` keeps the service valid without depending on `null`:

```java
NotificationService service = new NotificationService(channel);
service.send("a@example.test", "Hello", new PrefixFormatter(""));
// Still sends, without an AUDIT line.
```

If business rules require recording an audit trail for **every** send, `AuditRecorder` is no longer optional. In that case, move it to the constructor:

```java
// Illustrating an alternative design when auditing is a mandatory requirement.
final class AuditedNotificationService {
    private final DeliveryChannel channel;
    private final AuditRecorder audit;

    AuditedNotificationService(DeliveryChannel channel, AuditRecorder audit) {
        this.channel = Objects.requireNonNull(channel);
        this.audit = Objects.requireNonNull(audit);
    }
}
```

Avoid creating an object missing required dependencies and forcing callers to remember to call setters before any operation. That introduces **temporal coupling**: correctness depends on the order in which methods are called.

### 4.3. Operation-bound dependency: method

Method injection fits when implementation choice depends on **the context of that specific call**. For example, one notification is formatted in Vietnamese and the next in English; the caller picks the corresponding formatter.

There is no rule that every method parameter is dependency injection. The strings `recipient` and `content` are **input data**; `MessageFormatter` is a **collaborator performing behavior**. Making this distinction helps the API express its true intent.

If every send uses the exact same `MessageFormatter`, passing it repeatedly on each call may be unnecessary. In that case, you can move the formatter to the constructor. Do not use method injection simply to reduce constructor parameter count.

## 5. How far does the composition root's responsibility extend?

In plain Java, the **composition root** is usually `main` or application startup code. It creates concrete adapters, passes them through constructors, calls setters to complete optional configuration, and only then puts services into operation.

A sound sequence for `NotificationService`:

1. Select the `DeliveryChannel` implementation for the environment and create the delivery channel.
2. Create `NotificationService(channel)`, ensuring required dependencies are present.
3. If auditing is desired, create and pass `AuditRecorder` via the setter **before the service is shared or serves requests**.
4. When handling each operation, the caller passes the appropriate `MessageFormatter`.
5. When the application shuts down, the resource owner disposes of any adapters requiring closing.

**Inversion of Control (IoC)** appears here in that `NotificationService` does not decide on creating the delivery channel or recorder itself. The **Dependency Inversion Principle (DIP)** is supported because `NotificationService` depends on the interfaces `DeliveryChannel`, `AuditRecorder`, and `MessageFormatter` rather than binding directly to console classes. DI is a technique for supplying dependencies; IoC and DIP are related concepts, not synonyms.

When using a DI container later, the container can automatically create and wire stable dependencies. Choices that are **per-call**, such as `MessageFormatter` in `send`, still need to be expressed clearly via the API or an appropriate mechanism; the container does not automatically know how to pick context for each individual request.

## 6. Testing the combination in plain Java

Mixing multiple injection styles must be tested against each style's contract:

- The constructor rejects invalid required dependencies.
- Skipping the setter still works thanks to a safe default.
- Calling the setter changes the recorder as configured.
- The formatter passed via the method affects **that specific send**.

Keep `Main.java` from section 3 and create `NotificationServiceTest.java` in the same directory:

```java
final class RecordingChannel implements DeliveryChannel {
    int sendCount;
    String lastRecipient;
    String lastMessage;

    @Override
    public void deliver(String recipient, String message) {
        sendCount++;
        lastRecipient = recipient;
        lastMessage = message;
    }
}

final class RecordingAudit implements AuditRecorder {
    int recordCount;
    String lastMessage;

    @Override
    public void record(String recipient, String message) {
        recordCount++;
        lastMessage = message;
    }
}

public class NotificationServiceTest {
    public static void main(String[] args) {
        RecordingChannel channel = new RecordingChannel();
        NotificationService service = new NotificationService(channel);

        // Setter not called: audit is optional and the service still sends.
        service.send("a@example.test", "Ready", new PrefixFormatter("A: "));
        check(channel.sendCount == 1, "Must send exactly once");
        check("A: Ready".equals(channel.lastMessage), "Formatter call 1");

        // With audit enabled and formatter changed per call.
        RecordingAudit audit = new RecordingAudit();
        service.setAuditRecorder(audit);
        service.send("b@example.test", "Done", new PrefixFormatter("B: "));

        check(channel.sendCount == 2, "Must have two sends");
        check("b@example.test".equals(channel.lastRecipient), "Recipient");
        check("B: Done".equals(channel.lastMessage), "Formatter call 2");
        check(audit.recordCount == 1, "Audit only enabled after setter");
        check("B: Done".equals(audit.lastMessage), "Audit content");

        // Constructor rejects a missing required dependency.
        boolean rejectedNull = false;
        try {
            new NotificationService(null);
        } catch (NullPointerException expected) {
            rejectedNull = true;
        }
        check(rejectedNull, "Constructor must reject null");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }
}
```

```bash
javac -encoding UTF-8 Main.java NotificationServiceTest.java
java NotificationServiceTest
```

Expected output: `PASS`. The test uses handwritten fakes without touching networks or databases. It verifies **dependency substitutability** and the coordination across injection styles; it does not yet prove the actual sending capability of an email/SMS adapter.

## 7. Scope, lifecycle, and thread safety when combining methods

In the example, `NotificationService` can be reused multiple times; `DeliveryChannel` is kept in a `final` field, `AuditRecorder` is kept in a mutable field, and `MessageFormatter` exists only within the scope of a `send` call.

| Component | Who supplies it? | How long the reference is held in the service | What to control |
| --- | --- | --- | --- |
| `DeliveryChannel` | Composition root via constructor | Throughout the lifetime of `NotificationService` | Is it designed to be shared? Who closes resources? |
| `AuditRecorder` | Composition root via setter (if needed) | Until reconfigured or the service ends | Avoid reconfiguring while concurrent calls are active. |
| `MessageFormatter` | Caller via `send` | Only while processing that send operation | Do not store in a shared field if the formatter is valid only for one request. |

**Concurrency warning:** the setter in the example is intended for a **single-threaded configuration phase**, before the service is shared. If one thread calls `setAuditRecorder` while another calls `send`, the current code does not guarantee synchronization or visibility of the update. If changing the recorder at runtime is genuinely necessary, design synchronized access explicitly (such as an `AtomicReference`), while also considering per-operation consistency.

**Scope warning:** do not place a dependency valid only for a single request directly into a field of an application-wide shared service. If a formatter, transaction context, or user data is only valid for one request, passing via method helps avoid accidentally storing request state in a long-lived object. However, method injection by itself does not replace proper resource and scope management.

**Resource ownership warning:** if `DeliveryChannel` in practice uses connections or executors, the party creating and managing the lifecycle must specify when to close them. Dependency injection does not call `close()` automatically; a container also needs proper lifecycle configuration to clean up properly.

## 8. Error-prone combinations

### 8.1. Required via setter without a default

```java
// Anti-example: object can be created even when configuration is missing.
final class FragileSender {
    private DeliveryChannel channel;

    void setChannel(DeliveryChannel channel) {
        this.channel = channel;
    }

    void send(String to, String text) {
        channel.deliver(to, text); // NPE if setChannel(...) was forgotten
    }
}
```

With a required `channel`, use constructor injection to eliminate the unready state.

### 8.2. Passing the same dependency through multiple doors without rules

Suppose the constructor takes `AuditRecorder`, yet a setter can also replace it; another method also accepts a separate `AuditRecorder`. API users will not know which recorder takes precedence and when each is used. Choose **a single source** for each responsibility or document explicit override rules when truly needed.

### 8.3. Calling setters between concurrent requests

A singleton service serving multiple requests must not use setters to load `userContext`, `currentTenant`, or `requestId` per request. A later request can overwrite the previous request's state. Pass context per call or design an appropriately scoped object.

### 8.4. Using method injection for everything

```java
// This API forces callers to repeat a stable dependency on every call.
void send(
        String recipient,
        String content,
        DeliveryChannel channel,
        MessageFormatter formatter) {
    // ...
}
```

If the delivery channel does not change between calls, keeping `DeliveryChannel` in the constructor reduces omission errors and keeps the service's responsibilities clear. Conversely, if channel selection genuinely differs per request, method injection may make sense; base the decision on actual behavior.

### 8.5. Hiding dependencies with field injection or a service locator

A field implicitly assigned by a framework can make the constructor appear to need no dependencies, while plain Java tests do not know what to supply. Similarly, querying a global registry from inside business logic makes dependency sources hard to trace. For new code, prefer APIs that explicitly show injection via constructor, setter, or method.

### 8.6. An ever-growing constructor

A constructor with too many unrelated dependencies may indicate that the class holds too many responsibilities. **Do not blindly move them to setters** just to shorten the signature. Review business boundaries, group related behaviors, and split services first.

## 9. Decision process when designing a class

For **each** dependency, ask in order:

1. **Without it, does the object still operate validly?** If no, prefer constructor injection.
2. **Does it vary per operation?** If yes and the choice belongs to the call context, consider method injection.
3. **Is it genuinely optional with a safe default?** If yes, a setter may fit when configured prior to use.
4. **Will the object be used concurrently or outlive a request?** If yes, avoid mutable fields holding request state; review thread safety and scope.
5. **Who creates and who cleans up resources?** Define clear responsibilities at the composition root or lifecycle manager.

For example, a `ReportService` that always needs `ReportRepository` and `Renderer` can put both in the constructor; if each call needs a different `ExportPolicy` choice, the policy can pass through a method. If tracing is an optional feature with a `NoOpTraceSink` default, a setter can be used during initialization. This combination should keep the object's contract **predictable** and **independently testable**.

## 10. Self-practice

**Exercise 1 — Choosing injection methods:** `PaymentService` needs `PaymentGateway` for every transaction; some environments enable `FraudAuditSink`; each payment receives a distinct `ExchangeRateProvider` according to pricing time. Identify the appropriate injection method for each dependency, explain why, and state one lifecycle risk.

**Exercise 2 — Fixing a design flaw:** A singleton `EmailService` calls `setCurrentUser(...)` before every send in a multi-threaded application. Identify the potential bug and propose a method-signature change to avoid shared state.

**Exercise 3 — Extending the example:** Write `UppercaseFormatter` implementing `MessageFormatter`, pass it to **one** `send` call, and verify that other calls still use their individually passed formatters. Do not modify `NotificationService`.

**Suggested answers:** (1) Required gateway should go through constructor; optional audit with a safe default can go through setter; per-transaction provider can go through method. Do not keep a request-scoped provider inside a singleton. (2) `currentUser` state can be overwritten by another request; pass the user/context into `send(...)` per call. (3) Add an implementation of the `MessageFormatter` interface and pass it via the `send` parameter without changing constructor or setter wiring.

## 11. Summary

Combining injection methods within the same class is a decision about **contract, provision timing, and lifecycle**. Constructor injection guarantees what is required; setter injection fits optional components with clear defaults; method injection allows choosing collaborators per operation. By placing creation and configuration at the composition root, protecting valid state, and controlling concurrency, you can apply this design entirely in plain Java before scaling up to a DI container.
