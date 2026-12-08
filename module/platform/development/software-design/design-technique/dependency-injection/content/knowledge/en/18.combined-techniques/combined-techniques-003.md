# DI with Decorator to Add Behavior Through the Same Contract

## 1. The Problem: Adding Behavior Without Editing the Business Service

Suppose a system sends notifications to users. Initially, `GreetingService` only needs to call `MessageSender.send(...)`. Later, product requirements ask to log every send attempt and count successful vs. failed deliveries. We could put logging and counting inside `GreetingService`, but then the service has to know about observability systems, gains extra dependencies, and takes on responsibilities outside its core business logic.

**Decorator** lets you wrap an object in another object that **implements the same contract used by the consumer**. The wrapper can perform behavior before or after forwarding the call to the inner object (the delegate). Combined with **Dependency Injection (DI)**, the composition root can build a decorator chain and inject the outermost layer into the service. The service still sees only a single `MessageSender`.

This lesson belongs to the **Combined Techniques** chapter of the **Dependency Injection** module. We continue the goals of **Dependency Injection and Inversion of Control (IoC)**: separating dependency usage from creation, selection, and assembly; practicing **constructor injection**, the **composition root**, **scope and lifecycle** management, and testing in **plain Java** before considering a DI container or mechanisms like interceptors/AOP.

After this lesson, you will be able to:

1. Identify the roles Component, Concrete Component, Decorator, and Client.
2. Create multiple decorators sharing **the same interface** and chain them via constructor injection.
3. Explain execution order, exception propagation, return values, and toggling each wrapper layer via configuration.
4. Distinguish Decorator from Strategy, Adapter, Proxy, and interception mechanisms.
5. Test individual layers as well as the full chain while avoiding ownership, scope, and concurrency bugs.

## 2. Structure of a Decorator

A typical Decorator has four roles:

| Role | Responsibility | In this example |
| --- | --- | --- |
| **Component (shared contract)** | API that the client can call | `MessageSender` |
| **Concrete Component** | Performs the core functionality | `ConsoleSender` |
| **Decorator** | Implements Component and holds a reference to another Component | `LoggingSender`, `CountingSender` |
| **Client** | Knows only Component, unaware of the decorator chain | `GreetingService` |

A Decorator **differs from a plain helper** in that it can stand in for the wrapped object because it implements the exact contract the client expects.

```mermaid
flowchart LR
    Service["GreetingService"]
    Outer["LoggingSender<br/>implements MessageSender"]
    Inner["CountingSender<br/>implements MessageSender"]
    Core["ConsoleSender<br/>implements MessageSender"]
    Log["EventLog"]
    Metrics["DeliveryMetrics"]

    Service -->|"MessageSender"| Outer
    Outer -->|"delegate: MessageSender"| Inner
    Inner -->|"delegate: MessageSender"| Core
    Outer -.->|"record"| Log
    Inner -.->|"increment"| Metrics
```

In this graph, the **`Service → LoggingSender`** edge is a dependency usage relationship. The **`LoggingSender → CountingSender → ConsoleSender`** edges represent the delegation chain. The two edges to `EventLog` and `DeliveryMetrics` are additional dependencies of the decorators; both can also be injected.

The program does not require an abstract `BaseDecorator` class. A class only needs to implement the shared interface and hold a `delegate`. A base class is only useful when multiple decorators genuinely share reusable logic.

### 2.1. Same Interface, Not Necessarily the Same Job

`ConsoleSender` actually delivers content to a destination (the console in the demo). `LoggingSender` does not send in place of its delegate; it adds logging around the send action. `CountingSender` adds metrics. All three share the same `send` signature and can substitute wherever `GreetingService` expects a `MessageSender`.

However, **the same Java signature is not enough to guarantee semantic substitutability**. If the contract requires “at-most-once delivery,” a decorator that automatically retries could violate it. If the contract states exceptions must propagate intact, a decorator should not silently swallow errors. When designing, specify clearly which behaviors a decorator may add and which must be preserved.

## 3. Where Does DI Help Decorator?

Decorator and DI answer two different questions:

- **Decorator**: how do we add responsibilities around an operation without changing the interface the client uses?
- **DI**: who creates the objects and supplies dependencies to the client and decorators?

Without DI, a decorator might instantiate its inner object directly:

```java
// Example to avoid when flexible configuration and testing are desired:
final class LoggingSender implements MessageSender {
    private final MessageSender delegate = new ConsoleSender();

    // ...
}
```

The snippet above only illustrates the idea and lacks a `send` method, so it does not compile standalone. `LoggingSender` is hard-coded to `ConsoleSender`; swapping the delegate for a fake in tests becomes harder, and you cannot insert `CountingSender` in between without editing the class.

With **constructor injection**:

```java
final class LoggingSender implements MessageSender {
    private final MessageSender delegate;
    private final EventLog eventLog;

    LoggingSender(MessageSender delegate, EventLog eventLog) {
        this.delegate = java.util.Objects.requireNonNull(delegate);
        this.eventLog = java.util.Objects.requireNonNull(eventLog);
    }

    // send(...) logs and forwards the call to delegate.
}
```

The constructor exposes **the two dependencies it actually needs**. The composition root decides whether the concrete delegate is `ConsoleSender` or another decorator. This is **Inversion of Control** at the assembly point: `LoggingSender` uses the objects it receives rather than choosing and creating them itself.

## 4. Complete Plain-Java Example

We build the chain:

```text
GreetingService
  -> LoggingSender
       -> CountingSender
            -> ConsoleSender
```

The outermost layer records start/end events; the middle layer records attempt/success/failure counters; the innermost layer performs the send. Observable events omit message content and sensitive recipient details.

Create **`App.java`** (JDK 11 or later):

```java
import java.io.IOException;
import java.util.Objects;

// Component: shared contract for all implementations and decorators.
interface MessageSender {
    void send(String recipient, String message) throws IOException;
}

// Concrete Component: core functionality of the example.
final class ConsoleSender implements MessageSender {
    @Override
    public void send(String recipient, String message) {
        System.out.println("SEND to " + recipient + ": " + message);
    }
}

// Collaborators recording observable behavior.
interface EventLog {
    void record(String event);
}

interface DeliveryMetrics {
    void increment(String counter);
}

// Decorator 1: adds logging before and after delegate execution.
final class LoggingSender implements MessageSender {
    private final MessageSender delegate;
    private final EventLog log;

    LoggingSender(MessageSender delegate, EventLog log) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        this.log = Objects.requireNonNull(log, "log");
    }

    @Override
    public void send(String recipient, String message) throws IOException {
        log.record("send.start");
        try {
            delegate.send(recipient, message);
            log.record("send.success");
        } catch (IOException | RuntimeException error) {
            log.record("send.failure");
            throw error; // Preserve errors thrown by delegate or log.
        }
    }
}

// Decorator 2: counts call attempts and outcomes.
final class CountingSender implements MessageSender {
    private final MessageSender delegate;
    private final DeliveryMetrics metrics;

    CountingSender(MessageSender delegate, DeliveryMetrics metrics) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        this.metrics = Objects.requireNonNull(metrics, "metrics");
    }

    @Override
    public void send(String recipient, String message) throws IOException {
        metrics.increment("send.attempt");
        try {
            delegate.send(recipient, message);
            metrics.increment("send.success");
        } catch (IOException | RuntimeException error) {
            metrics.increment("send.failure");
            throw error;
        }
    }
}

// Client: uses only MessageSender, unaware of wrappers.
final class GreetingService {
    private final MessageSender sender;

    GreetingService(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void greet(String recipient) throws IOException {
        if (recipient == null || recipient.isBlank()) {
            throw new IllegalArgumentException("recipient is blank");
        }
        sender.send(recipient, "Xin chao!");
    }
}

public final class App {
    public static void main(String[] args) throws IOException {
        // Composition root: creates each dependency and decides wrapping order.
        MessageSender core = new ConsoleSender();
        DeliveryMetrics metrics =
            name -> System.out.println("METRIC " + name);
        EventLog log =
            event -> System.out.println("LOG " + event);

        MessageSender counted = new CountingSender(core, metrics);
        MessageSender logged = new LoggingSender(counted, log);

        // Inject the outermost wrapper via the client's constructor.
        GreetingService greetings = new GreetingService(logged);
        greetings.greet("alice@example.test");
    }
}
```

Compile and run:

```bash
javac App.java
java App
```

Expected output:

```text
LOG send.start
METRIC send.attempt
SEND to alice@example.test: Xin chao!
METRIC send.success
LOG send.success
```

The example does not send real email: `ConsoleSender` only prints to the console. `IOException` on the interface represents the possibility that a future infrastructure adapter fails while sending. `EventLog` and `DeliveryMetrics` are synchronous here; real-world contracts must define how failures in observability systems are handled.

### 4.1. Reading Execution Order Outside-In

```mermaid
sequenceDiagram
    participant S as GreetingService
    participant L as LoggingSender
    participant M as CountingSender
    participant C as ConsoleSender

    S->>L: send(recipient, message)
    Note over L: log send.start
    L->>M: send(recipient, message)
    Note over M: increment attempt
    M->>C: send(recipient, message)
    C-->>M: succeed
    Note over M: increment success
    M-->>L: return
    Note over L: log send.success
    L-->>S: return
```

**Before the delegate call**, decorators execute from **outside in**. **After the delegate returns**, the trailing code runs in the **reverse direction**. If the delegate throws an exception, inner and outer `catch` blocks execute in call-stack unwind order.

### 4.2. Changing Wrapping Order Changes Measurement Semantics

If the root wires:

```java
MessageSender loggedFirst = new LoggingSender(core, log);
MessageSender countedOuter = new CountingSender(loggedFirst, metrics);
GreetingService service = new GreetingService(countedOuter);
```

then the attempt counter runs **before** the start log; the success counter runs **after** the success log. When adding caching, retry, rate-limiting, or transaction decorators, wrapping order also directly affects business semantics:

| Chain (outer → inner) | What to understand |
| --- | --- |
| Logging → Counting → Core | Logging wraps both counting and sending; metrics count one delegate call |
| Counting → Logging → Core | Metrics wrap logging and sending; metrics may also count logger errors |
| Retry → Counting → Core | If retries happen, Count typically records **each inner attempt** |
| Counting → Retry → Core | Count typically records **one outer request** regardless of retry count |

The two retry rows in the table **illustrate ordering only**, not a recommendation to automatically retry real send operations. For I/O with external side effects, retries require an idempotency contract, timeouts, deduplication, and a way to determine the outcome of prior calls. **Decorators do not automatically provide exactly-once guarantees.**

## 5. Toggling Decorators at the Composition Root

With startup configuration, the root can create only the needed wrappers. `GreetingService` does not need a `boolean enableLogging` flag or `if` branches for observability logic:

```java
// Assembly illustration; core/metrics/log are already prepared by the root.
MessageSender sender = core;

if (enableMetrics) {
    sender = new CountingSender(sender, metrics);
}
if (enableLogging) {
    sender = new LoggingSender(sender, log);
}

GreetingService greetings = new GreetingService(sender);
```

This is a configuration fragment where `enableMetrics` and `enableLogging` come from configuration parsed and validated at startup. Those flags can come from application config in whatever way the project defines. When both are enabled, Logging is outermost; when both are disabled, the client still receives `core` through the exact same constructor.

DI's strength is that **a single consumer API** works with every assembly:

- No decorators: `new GreetingService(core)`.
- With logging: `new GreetingService(new LoggingSender(core, log))`.
- With metrics: `new GreetingService(new CountingSender(core, metrics))`.
- Both: pass the chain built by the composition root.

Depending on requirements, an application can use profiles/`@Bean`/conditional registration in a DI container to produce an equivalent chain. Even with a framework, **the wrapping order rule must be explicit** and avoid accidentally registering multiple beans of the same type that cause ambiguous resolution or self-referential cycles.

## 6. Testing Decorators in Plain Java

The key is creating a **fake delegate** and **fake collaborators**, then asserting the observed calls. Thanks to constructor injection, unit tests need no real console, database, HTTP client, or DI container.

Create **`AppTest.java`** in the same directory as `App.java`:

```java
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public final class AppTest {
    public static void main(String[] args) throws IOException {
        testSuccessfulChain();
        testFailurePropagation();
        System.out.println("PASS");
    }

    static void testSuccessfulChain() throws IOException {
        List<String> calls = new ArrayList<>();

        MessageSender fake = (recipient, message) ->
            calls.add("delegate.send");
        EventLog fakeLog = calls::add;
        DeliveryMetrics fakeMetrics =
            counter -> calls.add("metric." + counter);

        MessageSender chain = new LoggingSender(
            new CountingSender(fake, fakeMetrics),
            fakeLog
        );
        new GreetingService(chain).greet("bob@example.test");

        List<String> expected = List.of(
            "send.start",
            "metric.send.attempt",
            "delegate.send",
            "metric.send.success",
            "send.success"
        );
        check(calls.equals(expected), "wrong call order: " + calls);
    }

    static void testFailurePropagation() {
        List<String> calls = new ArrayList<>();

        MessageSender failing = (recipient, message) -> {
            calls.add("delegate.failure");
            throw new IOException("simulated transport failure");
        };
        EventLog fakeLog = calls::add;
        DeliveryMetrics fakeMetrics =
            counter -> calls.add("metric." + counter);

        MessageSender chain = new LoggingSender(
            new CountingSender(failing, fakeMetrics),
            fakeLog
        );
        try {
            chain.send("bob@example.test", "hello");
            throw new AssertionError("expected IOException");
        } catch (IOException expected) {
            check("simulated transport failure".equals(expected.getMessage()),
                  "original exception was not propagated");
        }

        List<String> expectedCalls = List.of(
            "send.start",
            "metric.send.attempt",
            "delegate.failure",
            "metric.send.failure",
            "send.failure"
        );
        check(calls.equals(expectedCalls),
              "wrong failure path: " + calls);
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile:

```bash
javac App.java AppTest.java
java AppTest
```

Expected output is `PASS`. The tests prove three distinct points:

1. **Client is unaware of decorators:** `GreetingService` is constructed with a fake or a real chain via the same constructor.
2. **Correct ordering:** wrappers run before and after the delegate as designed.
3. **Delegate errors are not swallowed:** when the delegate throws `IOException`, both decorators record failure and propagate the exception to the caller.

The example records all events into a single `List<String>` to verify order. Since the test runs single-threaded, `ArrayList` suffices; under multithreaded testing, that list would need thread safety or another verification mechanism.

### 6.1. Test Each Decorator Individually or Just the Chain?

Use purposeful tests:

| Test target | What to verify |
| --- | --- |
| `LoggingSender` with fake delegate | Logs start/end or failure, calls delegate once, propagates errors appropriately |
| `CountingSender` with fake delegate | Attempt/success/failure match single-call contract |
| Combined chain | Wrapper order and combined result are right |
| `GreetingService` with fake `MessageSender` | Business logic supplies right recipient/message without caring about decorators |
| Composition root/configuration | Expected decorators and wrapping order are enabled, no missing/duplicate bindings |

Do not just check that `new LoggingSender(...)` returns a non-`null` object: such a test does not verify the Decorator preserves behavior. Conversely, you do not need to re-test every `GreetingService` rule through every decorator chain when you can test business logic and assembly separately.

## 7. Exception and Return-Value Handling

### 7.1. Decorators Must Preserve Contract Semantics

In the example, `MessageSender.send` returns `void` and may throw `IOException`. Wrappers record logs/metrics and let exceptions continue upward. If an API returns a value, a decorator must return **the delegate's result** unless its contract allows transforming it:

```java
interface PriceCalculator {
    int calculate(int subtotalCents);
}

final class LoggingPriceCalculator implements PriceCalculator {
    private final PriceCalculator delegate;
    private final EventLog log;

    LoggingPriceCalculator(PriceCalculator delegate, EventLog log) {
        this.delegate = java.util.Objects.requireNonNull(delegate);
        this.log = java.util.Objects.requireNonNull(log);
    }

    @Override
    public int calculate(int subtotalCents) {
        log.record("calculate.start");
        int result = delegate.calculate(subtotalCents);
        log.record("calculate.success");
        return result;
    }
}
```

Here, `LoggingPriceCalculator` does not alter the price. If it silently added a 10% fee, that would change **pricing semantics** and should be designed and named explicitly rather than treated as pure observation.

### 7.2. Define the Error Policy of the Decorator Itself

`LoggingSender` and `CountingSender` in section 4 illustrate **synchronous observation**. If `log.record` or `metrics.increment` throws a `RuntimeException`, they **can cause the send operation to fail or report an error**, even when the delegate already sent successfully. For example, if `metrics.increment("send.success")` throws, `CountingSender` enters `catch`, tries to record `send.failure`, and rethrows. This shows the illustrative model **does not guarantee metrics match send status when the metrics backend itself fails**.

In real applications, choose an appropriate policy:

- **Fail-open for telemetry:** failures in logging/metrics systems must not fail the business operation; record or route telemetry errors via a separate channel. Avoid catching broadly and silently ignoring every error.
- **Fail-closed for mandatory requirements:** mandatory auditing or security policies may require rejecting the operation when an event cannot be recorded. In that case, blocking the flow must be a documented part of the contract.
- **When the delegate already caused side effects:** an exception after the delegate returns does not mean the send definitely did not occur. Callers must not retry unconditionally if the API lacks idempotency.

Therefore, when using Decorator, distinguish **errors from the delegate** from **errors from added behavior**. The tests in section 6 only check delegate failure and have not tested log/metrics failure policies.

### 7.3. Record Errors Without Exposing Sensitive Data

Log only information needed for observability: operation name, event code, timestamp, approved correlation ID. Do not automatically log full message contents, passwords, tokens, or recipient data in telemetry. Decorators sit at shared boundaries affecting many consumers; sensitive-data logging bugs spread just as broadly.

## 8. Managing Scope, Ownership, and Lifecycle in Decorator Chains

**Constructor injection transfers references, not ownership.** In the demo, decorators are created by the root and live for the application lifecycle; they **borrow** delegates wired by the root unless another contract specifies otherwise. `GreetingService` likewise only borrows `MessageSender`.

Suppose the core is an adapter holding an HTTP client or file writer that must be closed, while the log uses another file:

```text
Composition root (owner)
  ├── opens and owns CoreSender with close()
  ├── opens and owns EventLog with close()
  ├── builds LoggingSender(CountingSender(core, metrics), log)
  └── provides outermost layer to GreetingService
```

A reasonable shutdown sequence is:

1. Stop accepting new work and ensure in-flight `send` calls complete or are safely canceled.
2. Close decorators that have their **own resources** per contract, if any.
3. Close the core adapter and underlying resources owned by the root once no consumers still need them.
4. Close log/metrics backends after no decorators remain that need to record shutdown events.

If a decorator is designed to **own its delegate and close it** on `close()`, state that clearly in its contract; the root **must not also close the same instance as a second owner**. Conversely, if a decorator only borrows its delegate, its `close()` (if any) manages only its own resources. No Java rule requires every decorator to implement `AutoCloseable`; lifecycle depends on the resources it holds.

### 8.1. Why Must Scopes Be Compatible?

A singleton `LoggingSender` holding a per-request `RequestContext` directly could use that context after the request finishes. If a decorator needs request data, pass it per call (e.g., a correlation ID supplied by the caller), or inject a provider/scope abstraction designed for the runtime with guaranteed lifecycle semantics.

In multithreaded applications, mutable state such as manual counters must be synchronized, use `AtomicLong`, or delegate to a suitable metrics backend. Holding `final` fields in a decorator does not make it thread-safe: the delegate, logger, and counters all need consistent concurrency contracts. In particular, `close()` must not run concurrently with `send` unless the implementation supports it.

### 8.2. Should Decorators Be Shared or Created Fresh?

| Situation | Typically sensible option | Question to check |
| --- | --- | --- |
| Application-wide stateless logging/metrics | A single wrapper chain can be shared | Are underlying dependencies and logger thread-safe? |
| Per-request data | Pass data per call or use per-request decorators | Ensure instances/request state never outlive scope |
| Retry with per-call temporary state | Keep state in local variables inside the method call | Is it safe when concurrent requests share the decorator? |
| Decorator owns a dedicated file/socket | Scope tied to the resource's owner | Who closes it and in what order? |

Do not recreate the entire chain on every call just for the sake of DI. Conversely, never let a singleton retain expired request or transaction data.

## 9. How Decorator Differs from Strategy, Adapter, Proxy, and AOP

These techniques can all appear around dependencies, yet their design focus differs:

| Technique | Primary goal | Distinguishing sign |
| --- | --- | --- |
| **Decorator** | Add behavior to an object while keeping the same contract | Holds a delegate of the same Component, usually runs before/after |
| **Strategy** | Swap an algorithm/policy | Context selects a strategy; does not necessarily wrap another strategy |
| **Adapter** | Convert an external API/contract into what the client needs | Input/output interfaces typically differ |
| **Proxy** | Control access to an object: lazy, remote, protection, caching... | May share interface; focus is representation/access control |
| **AOP / interceptor** | Insert cross-cutting behavior at join points via config/framework | Can achieve Decorator-like effects but is wired automatically |
| **DI** | Supply/wire dependencies | Does not dictate wrapping behavior itself |

Sometimes boundaries overlap: a caching proxy sharing an interface can also be described structurally as a Decorator. What matters is **reading responsibilities and contracts**, not merely spotting “a class implementing the same interface.”

### 9.1. When Is Decorator Better Than Editing the Service?

If you want to add logging/metrics across multiple services sharing a contract, Decorator promotes reuse and keeps business classes less coupled. If a behavior is a **distinct business rule**—such as computing VIP discounts—consider Strategy or explicitly named domain logic instead of hiding it inside a “logging decorator.”

Decorator shines when the addition truly belongs at the **boundary of a single dependency**. A condition spanning multiple transactional operations or an entire business workflow may call for orchestration or an interceptor at a different boundary rather than wrapping individual adapters.

### 9.2. Containers and Frameworks Only Change the Assembly Mechanism

In a DI container, you might register:

```java
// Conceptual example at the composition root, framework-agnostic.
MessageSender concrete = new ConsoleSender();
MessageSender decorated = new LoggingSender(
    new CountingSender(concrete, metrics),
    log
);
GreetingService service = new GreetingService(decorated);
```

Spring can do the same with `@Bean` methods. However, if both the core and decorators are registered under the same interface and Spring autowires by type, there must be a rule distinguishing **which bean is core and which is outermost**—for example, meaningful names/qualifiers or explicit wiring config. If a `@Bean` creating a decorator unconditionally injects the very bean type it is registering, it can create a circular dependency or ambiguity.

Therefore, writing a **clear wrapping graph in plain Java** is good practice before moving to a container.

## 10. Common Design Mistakes

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Decorator calls `new` on core instead of receiving via constructor | Hard to swap core and test separately | Inject delegate via constructor |
| Decorator does not implement the same contract | Client has to know concrete wrapper | Keep shared interface, separate management APIs if needed |
| Forgetting to call delegate | Core functionality disappears | Test delegate invocation count and order |
| Calling delegate twice due to “timing” logic | May execute side effects twice | Call delegate once; measure before/after that call |
| Swallowing exceptions to log success | Reports wrong outcome and breaks retry logic | Propagate errors or use a documented error policy |
| Telemetry failure fails a successful business action | Caller might retry even though work happened | Define fail-open/fail-closed in the contract |
| Undefined order among Retry/Count/Cache | Misleading metrics or wrong results | Diagram wrapper chain and test ordering |
| Two wrappers both close the core | Double close or use-after-close | One clear owner; wrappers borrow or transfer ownership by contract |
| Storing request state in a singleton decorator | Stale data, races, or out-of-scope access | Compatible scope or pass data per call |
| Registering multiple beans of same interface without distinguishing core/decorator | Missing/ambiguous/circular DI bindings | Explicit wiring at composition root |
| Wrapping every behavior just because you can | Hard-to-trace chains, unnecessary classes | Add only when a genuinely independent responsibility exists |

## 11. Self-Check Exercises

**Exercise 1 — Identify the roles.** In the chain `GreetingService → LoggingSender → CountingSender → ConsoleSender`, which are Component, Concrete Component, Decorator, and Client?

*Hint:* `MessageSender` is Component; `ConsoleSender` is Concrete Component; the two wrappers are Decorators; `GreetingService` is Client.

**Exercise 2 — Swap order and predict logs.** The root makes `CountingSender` outermost and `LoggingSender` inner. List the event sequence for a successful send.

*Hint:* metric attempt, log start, core send, log success, metric success. Write a test using a shared event list to verify.

**Exercise 3 — Add input validation.** Create `ValidatingSender` implementing `MessageSender`, rejecting blank recipients and forwarding valid inputs to the delegate. Would you place this wrapper outside or inside Logging/Counting? Which decision causes the attempt metric to count rejected requests too?

*Hint:* ordering is meaningful. If validation is outside the entire chain, invalid requests never enter Counting; if Counting is outside Validating, attempts may include invalid requests.

**Exercise 4 — Handling metrics exceptions.** The delegate succeeds, but `metrics.increment("send.success")` throws an exception. Predict the behavior of the code in section 4 and propose a suitable fail-open policy when metrics exist solely for observation.

*Hint:* the metric exception is caught by Counting's catch block, then Counting attempts to record failure; the caller may receive an error even though the send completed. Separate telemetry errors from delegate errors and test the desired policy.

**Exercise 5 — Scope.** A singleton `LoggingSender` holds a request-scoped `RequestContext`. Point out the risk and propose a revised API.

*Hint:* pass needed request data per call or use a properly scoped provider; never hold an expired context directly.

**Exercise 6 — Ownership.** Both `FileSender` and `FileEventLog` require `close()`. The root creates both resources and injects them into `LoggingSender`. If the decorator does not own the resources, who closes them and in what order?

*Hint:* the root stops consumers first, then closes the core and logger when no longer in use. Do not let `GreetingService` close injected dependencies.

## 12. Checklist When Combining DI and Decorator

1. **Is there a clear Component contract?** Does the client need only that contract?
2. **Does the Decorator truly preserve the contract?** Do parameters, return values, and exceptions retain the same meaning?
3. **Is the delegate injected?** Does any class instantiate the core or query a service locator?
4. **Is the delegate called the expected number of times per invocation?** Any risk of duplicate side effects?
5. **Is the wrapper order deliberate?** Do logging, metrics, retry, and caching make sense in their positions?
6. **Is error behavior defined?** Delegate errors vs. telemetry errors—who propagates what?
7. **Can wrappers be toggled on/off from the composition root?** Does the business service stay untouched?
8. **Are scopes compatible?** Does any shared singleton hold mutable state or request context?
9. **Is ownership defined?** Who closes core/decorator resources and when?
10. **Are there tests with fakes?** Covering order, exceptions, results, and the required graph configuration?

## 13. Key Takeaways

**Decorator adds behavior through the same contract** by holding and calling a delegate. **Dependency Injection decides who supplies the delegate and extra collaborators**, so each decorator does not have to locate or build infrastructure itself. The composition root is the natural place to decide which layer wraps which, in what order, and with what toggle config, then inject the outermost layer into the consumer.

This model lets business services focus on using dependencies while logging, metrics, and independent concerns can be tested individually in plain Java. When scaling up to a DI container, keep **wrapping order, result/error contracts, scope, ownership, and lifecycle** explicit; the container automates instantiation and wiring but does not replace those design decisions.
