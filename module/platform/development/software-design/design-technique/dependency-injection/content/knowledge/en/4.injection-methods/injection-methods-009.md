# Choosing an Injection Method by Practical Lifecycle and Scope

## Learning objectives

After this lesson, you will be able to:

- Choose **constructor injection**, **method injection**, or **setter injection** based on when a dependency is needed, its requiredness, and how frequently it changes.
- Distinguish **injection method** from **instance scope and lifecycle**: passing via constructor does not automatically make an object a singleton, just as passing via method does not automatically create a new object.
- Recognize when a service outlives a dependency it needs; handle it via per-call parameters or an appropriate factory/provider.
- Identify who **creates**, who **uses**, and who **owns and closes resources** in a plain Java program before adopting a DI container.
- Verify wiring decisions using fake implementations without calling external systems.

This lesson belongs to the **Injection Methods** chapter of the **Dependency Injection (DI)** and **Inversion of Control (IoC)** topics. The focus is not on finding a single best injection method for every class; the focus is on placing dependency creation and provision decisions in the right place so consumers get needed capabilities within the right time scope.

## 1. Three questions before choosing an injection method

Every object using a dependency raises three questions:

1. **Is the dependency required or optional?** Without it, is the object still valid and able to do its job properly?
2. **How long is the dependency stable?** Fixed throughout the consumer's lifetime, changing per operation, or re-selected when configuration changes?
3. **Who manages the instance's lifecycle?** Is it shared, created separately for each execution, stateful, or required to be closed after use?

You cannot decide solely from a class name. The same `NotificationSender` interface could be implemented by a stateless sender safe to share, or by a stateful connection session used for a single request and then closed. **Behavior, state, and resource ownership** determine the right wiring approach.

### Two concepts to keep separate

| Concept | Which question does it answer? | Examples |
| --- | --- | --- |
| **Injection method** | **Through where** is the dependency delivered to the consumer? | Constructor, method parameter, setter. |
| **Scope / lifecycle** | **Which instance** is created, shared, stays alive, and is closed when? | One shared logger across multiple services; a fresh notification session for each operation. |

An instance passed into a constructor may live only for a single request. Conversely, a shared instance can still be passed via a method parameter. These two dimensions are independent: **the injection method does not decide the lifecycle**.

## 2. Quick selection table based on practical needs

| Scenario | Preferred approach | Why? | What to check |
| --- | --- | --- | --- |
| Dependency is **required**, used in multiple methods, stable during consumer's lifetime | **Constructor injection** | Consumer is valid right at creation; fields can be `final`. | Is the instance safe to retain and share long-term? |
| Dependency is **only needed for one operation**, may differ across calls | **Method injection** via parameter | Expresses usage scope at the call site; avoids storing short-lived state in the service. | Who creates/selects the instance for each call? |
| Dependency is **optional**, has a valid default or is configured before use | **Setter injection** when there is a clear reason | Allows attaching/changing the dependency after creating the consumer. | Unconfigured state, `null`, concurrent updates, and initialization order. |
| Need **a new instance for each operation**, or a resource that must be opened/closed | Inject a **factory/provider** and create during processing | Consumer receives the ability to create resources without holding a short-lived session too long. | Who closes the resource? Does the factory return a fresh or reused instance? |
| Purely **request data**: order code, current user, processing timestamp | **Method parameter** | Data belongs to each processing run; avoids storing in a shared service. | Is the data retained after the request ends? |
| Dependency changes rarely yet is always required | Usually still **constructor injection**, creating a new consumer when a change is needed | Keeps configuration explicit and state stable. | Do you truly need a setter for hot-swapping at runtime? |

**Note:** a method parameter can carry a *collaborator* (such as `FeePolicy`, which is method injection), or carry *input data* (such as `RequestInfo`, which is merely a data parameter). Not every parameter is dependency injection in the design sense.

## 3. Running scenario: confirming order totals

Suppose an application processes multiple order-confirmation requests. We want:

- One `OrderProcessor` that can be **reused** across multiple calls.
- `AuditLog` and `ReceiptSessionFactory` as **required, stable** collaborators of the processor.
- `FeePolicy` that can **differ per order**: no fee or a fixed fee.
- `RequestInfo` containing the **request ID and recipient email for the current execution**.
- Each execution opens a `ReceiptSession`, uses it to send confirmation, and then **closes that exact session**.

The example only **simulates audit logging and sending confirmations via the console**. No real payments, emails, or external service connections occur.

### Usage scope diagram

```mermaid
flowchart LR
    M["Main<br/>composition root"] -->|"creates and passes once"| O["OrderProcessor"]
    O -->|"field from constructor"| A["AuditLog"]
    O -->|"field from constructor"| F["ReceiptSessionFactory"]
    C["Caller"] -->|"on each process(...)"| O
    P["FeePolicy"] -.->|"method parameter"| O
    R["RequestInfo"] -.->|"method data"| O
    F -->|"open() for each run"| S["ReceiptSession"]
    O -->|"uses and close() within operation"| S
```

Solid arrows from `OrderProcessor` to `AuditLog`/`ReceiptSessionFactory` represent **dependency references stored in fields**. Dashed lines from `FeePolicy` and `RequestInfo` show two values **arriving per call**; specifically, `FeePolicy` is a method-injected collaborator. `ReceiptSession` is created within the operation's scope and then closed. `Main` is the **wiring site**, not a dependency the processor needs to hold.

## 4. Complete Java example: three lifecycles in one flow

Save the entire snippet below into **`Main.java`**. The code requires only the JDK, with no dependency on Spring, CDI, or a DI container.

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;

// Stable collaborator: can be used across multiple runs.
interface AuditLog {
    void record(String message);
}

final class ConsoleAuditLog implements AuditLog {
    @Override
    public void record(String message) {
        System.out.println("[AUDIT] " + message);
    }
}

// Collaborator selected per order.
interface FeePolicy {
    long feeFor(long subtotalVnd);
}

final class NoFeePolicy implements FeePolicy {
    @Override
    public long feeFor(long subtotalVnd) {
        return 0L;
    }
}

final class FixedFeePolicy implements FeePolicy {
    private final long feeVnd;

    FixedFeePolicy(long feeVnd) {
        if (feeVnd < 0) {
            throw new IllegalArgumentException("feeVnd must be >= 0");
        }
        this.feeVnd = feeVnd;
    }

    @Override
    public long feeFor(long subtotalVnd) {
        return feeVnd;
    }
}

// Request data; does not need to be retained in OrderProcessor.
final class RequestInfo {
    final String requestId;
    final String recipient;

    RequestInfo(String requestId, String recipient) {
        this.requestId = Objects.requireNonNull(requestId, "requestId");
        this.recipient = Objects.requireNonNull(recipient, "recipient");
    }
}

// Each session has its own state and must be closed after use.
interface ReceiptSession extends AutoCloseable {
    void send(String recipient, String message);

    @Override
    void close();
}

interface ReceiptSessionFactory {
    ReceiptSession open();
}

final class ConsoleReceiptSession implements ReceiptSession {
    private final int id;
    private boolean closed;

    ConsoleReceiptSession(int id) {
        this.id = id;
    }

    @Override
    public void send(String recipient, String message) {
        if (closed) {
            throw new IllegalStateException("session already closed");
        }
        System.out.printf("[SESSION %d] %s: %s%n", id, recipient, message);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            System.out.printf("[SESSION %d] đóng%n", id);
        }
    }
}

// Shared factory, but each open() creates a new session.
final class ConsoleReceiptSessionFactory implements ReceiptSessionFactory {
    private final AtomicInteger sequence = new AtomicInteger();

    @Override
    public ReceiptSession open() {
        return new ConsoleReceiptSession(sequence.incrementAndGet());
    }
}

final class OrderProcessor {
    private final AuditLog auditLog;
    private final ReceiptSessionFactory sessionFactory;

    // Constructor injection: required and stable for the processor's lifetime.
    OrderProcessor(AuditLog auditLog, ReceiptSessionFactory sessionFactory) {
        this.auditLog = Objects.requireNonNull(auditLog, "auditLog");
        this.sessionFactory = Objects.requireNonNull(sessionFactory, "sessionFactory");
    }

    // Method injection: FeePolicy can vary on each call.
    // RequestInfo is request data, not a service stored in a field.
    long process(String orderId, long subtotalVnd,
                 RequestInfo request, FeePolicy feePolicy) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(feePolicy, "feePolicy");

        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("subtotalVnd must be positive");
        }

        long fee = feePolicy.feeFor(subtotalVnd);
        if (fee < 0) {
            throw new IllegalArgumentException("fee must be >= 0");
        }

        long total = Math.addExact(subtotalVnd, fee);
        auditLog.record("request=" + request.requestId
                + " order=" + orderId + " total=" + total);

        // Each run opens a session and always closes it when exiting the try block.
        try (ReceiptSession session = sessionFactory.open()) {
            session.send(request.recipient,
                    "Đơn " + orderId + " có tổng tiền " + total + " VND");
        }
        return total;
    }
}

// Composition root: select implementations, create and wire objects.
public class Main {
    public static void main(String[] args) {
        AuditLog auditLog = new ConsoleAuditLog();
        ReceiptSessionFactory sessionFactory = new ConsoleReceiptSessionFactory();
        OrderProcessor processor = new OrderProcessor(auditLog, sessionFactory);

        processor.process("DH-01", 100_000L,
                new RequestInfo("req-01", "a@example.com"),
                new FixedFeePolicy(5_000L));

        processor.process("DH-02", 200_000L,
                new RequestInfo("req-02", "b@example.com"),
                new NoFeePolicy());
    }
}
```

Run the program:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
[AUDIT] request=req-01 order=DH-01 total=105000
[SESSION 1] a@example.com: Đơn DH-01 có tổng tiền 105000 VND
[SESSION 1] đóng
[AUDIT] request=req-02 order=DH-02 total=200000
[SESSION 2] b@example.com: Đơn DH-02 có tổng tiền 200000 VND
[SESSION 2] đóng
```

Here, `Main` creates **one** `OrderProcessor` and uses it for **two** operations. The two calls use **two fee policies**, **two request data sets**, and **two distinct sessions**. There is no `currentRequest` or `currentFeePolicy` field on the processor, so one request cannot overwrite another request's data merely because the service is reused.

## 5. Examining each injection method in the example

### 5.1. Constructor injection: valid state from the start

```java
OrderProcessor(AuditLog auditLog, ReceiptSessionFactory sessionFactory) {
    this.auditLog = Objects.requireNonNull(auditLog, "auditLog");
    this.sessionFactory = Objects.requireNonNull(sessionFactory, "sessionFactory");
}
```

`OrderProcessor` cannot work properly without auditing or the ability to open sessions. The constructor requires the creator to supply both dependencies. Since the fields are `final`, the processor's references cannot be swapped after initialization.

This is usually the right choice when **a dependency is required, used repeatedly across operations, and known when creating the consumer**. However, `final` only fixes the **reference**; it does not make the referenced object immutable or thread-safe. If `AuditLog` holds mutable state, how it is shared must still be reviewed separately.

The example also shows that `OrderProcessor` only knows the `AuditLog` and `ReceiptSessionFactory` interfaces. `Main` chooses the implementations; that decision sits in the **composition root**, demonstrating the separation of creation from usage in DI/IoC.

### 5.2. Method injection: dependency varies per execution

```java
long process(String orderId, long subtotalVnd,
             RequestInfo request, FeePolicy feePolicy) { ... }
```

`FeePolicy` is a **behavior-providing collaborator**: the processor calls `feePolicy.feeFor(...)`, and the caller decides which policy applies to this order. Storing `FeePolicy` in a shared field and continually swapping it before each request could cause concurrent requests to interfere with one another.

Passing via method makes sense when the call itself **decides which dependency is needed** and the consumer does not need to keep it after completing the work. Other examples include filters or report-export algorithms chosen per run.

`RequestInfo` is also passed via the method, yet it serves as **request input data**. Passing data per call is good design; there is no need to call every such parameter DI.

A stateless `FeePolicy` can still **be shared across multiple calls**. Method injection does not mean callers are forced to `new FeePolicy()` before every call; creating new instances in `Main` merely illustrates picking separate policies.

### 5.3. Injected factory to obtain short-lived dependencies

```java
try (ReceiptSession session = sessionFactory.open()) {
    session.send(request.recipient, "Thông báo của đơn hàng");
}
```

`ReceiptSessionFactory` is a **stable** dependency and is therefore constructor-injected; `ReceiptSession` is a **short-lived** resource and is therefore opened at usage time. Upon leaving the `try` block — even if `send` throws an exception — Java invokes `close()` on the session via `try-with-resources`.

The design must clearly define **the factory's contract**. In the example, each `open()` returns a new instance. Another factory might use a pool and return a *handle* to a shared resource; in that case, `close()` might mean returning the handle to the pool. The word "factory" by itself does not guarantee `new` every time unless the contract says so.

Notice two distinct lifecycle responsibilities:

- The **factory** decides how to open/create the session.
- The **consumer using the session** decides the session usage scope and calls `close()` per the example's ownership contract.

If a factory or container is responsible for managing closing instead of the consumer, that must be stated clearly in the API and configuration; never assume a dependency receiver always has the right to close a shared instance.

## 6. When is setter injection appropriate?

**Setter injection** supplies a dependency after the object has been created. This is useful when a dependency is **genuinely optional**, has a valid default value, or needs configuration changes on a local object before use.

The standalone example below allows a preview pane to change its presentation style; when the setter has not been called, it uses the original plain text style:

```java
import java.util.Objects;

interface PreviewStyle {
    String format(String text);
}

final class PreviewPane {
    private PreviewStyle style = text -> text; // valid default

    void setStyle(PreviewStyle style) {
        this.style = Objects.requireNonNull(style, "style");
    }

    String show(String text) {
        return style.format(text);
    }
}

// A call site in the application:
// PreviewPane pane = new PreviewPane();
// pane.setStyle(text -> text.toUpperCase(java.util.Locale.ROOT));
// System.out.println(pane.show("xin chào"));
```

Here, `PreviewPane` remains valid even if the setter is not called. Changing `style` is an **intentional feature**. Choosing a setter for a **required** dependency with no default easily produces an unready object:

```java
// Illustrating an invalid state, not used in the main program.
class RiskyProcessor {
    AuditLog auditLog; // not guaranteed to have a value

    void setAuditLog(AuditLog auditLog) {
        this.auditLog = auditLog;
    }

    void run() {
        auditLog.record("running"); // NullPointerException if unconfigured
    }
}
```

**Do not use a setter to swap a dependency currently used by multiple threads** without synchronization design, change visibility guarantees, and consistency rules. Normally, for required and stable dependencies, creating a new consumer via its constructor is clearer than hot-swapping a shared field.

### Is field injection an equivalent choice?

Field injection is often seen as a framework assigning directly to a field, such as `@Inject` on a property. It can make dependencies **hard to spot from the constructor**, make valid objects hard to create with `new` in plain Java tests, and make reference immutability difficult to express. Because this lesson does not use a DI container yet, prefer constructors or method parameters; rely on field injection only when there is a specific reason tied to a framework and its lifecycle.

## 7. Instance scopes: long-lived, short-lived, and shared

The word "scope" is commonly used for the duration and boundary within which an instance is reused. In plain Java, code in the composition root and factories decides that; names like `singleton`, `request`, or `prototype` have no automatic mechanism without a container.

| Practical scope | Suitable creation and provision approach | Risk to avoid |
| --- | --- | --- |
| **Application-shared**: stateless or thread-safe logger | Create one instance in the composition root, pass via constructor to consumers | Sharing objects holding non-thread-safe state. |
| **Per request / per operation**: current customer info, correlation ID | Pass as method parameters; if a separate collaborator is needed, create within the request and pass it in | Storing the current request in a field on a shared service, causing leaks or mixed data. |
| **Per resource opening**: session/transaction/stream | Inject a stable factory, `open()` at the right time, `close()` per contract | Retaining a closed session in a field, or accidentally closing a shared instance. |
| **Per consumer with private state**: counter or buffer serving that specific consumer | Create a separate instance and inject via constructor | Accidentally sharing across consumers, mixing state. |

### Timeline of the example

```mermaid
sequenceDiagram
    participant M as Main
    participant O as OrderProcessor
    participant F as ReceiptSessionFactory
    participant S as ReceiptSession
    M->>O: new OrderProcessor(audit, factory)
    Note over O,F: audit and factory live alongside the processor
    M->>O: process(DH-01, req-01, feePolicyA)
    O->>F: open()
    F-->>O: session #1
    O->>S: send(...)
    O->>S: close() session #1
    M->>O: process(DH-02, req-02, feePolicyB)
    O->>F: open()
    F-->>O: session #2
    O->>S: send(...)
    O->>S: close() session #2
```

The diagram shows that **the processor is reused**, while **the policy, request, and session are chosen or created for each run**. In a real program, `ReceiptSession` might be a connection, stream, or resource handle; closing does not necessarily mean memory is freed immediately.

### Common mistake: request data stored in a shared service

```java
// Anti-example: do not use in a concurrent system.
class SharedOrderService {
    private RequestInfo currentRequest;

    void process(RequestInfo request) {
        currentRequest = request;
        // Other async/multi-threaded tasks can overwrite currentRequest.
    }
}
```

If `SharedOrderService` processes multiple requests concurrently, one call can observe another call's `currentRequest`. Passing the request via a parameter and keeping it in a call-local variable avoids this *shared field* bug. Even so, thread safety of the overall processing flow still depends on internal collaborators and is not automatically guaranteed by method injection alone.

## 8. Testing lifecycle choices in plain Java

We can verify two things: the processor calls the audit log the right number of times, and **each run opens and closes its own session**. The test below replaces real implementations with behavior-recording implementations.

Save as **`OrderProcessorCheck.java`** next to `Main.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class OrderProcessorCheck {
    static final class RecordingAudit implements AuditLog {
        int calls;

        @Override
        public void record(String message) {
            calls++;
        }
    }

    static final class RecordingSession implements ReceiptSession {
        int sends;
        int closes;
        String recipient;

        @Override
        public void send(String recipient, String message) {
            if (closes > 0) {
                throw new IllegalStateException("session already closed");
            }
            this.recipient = recipient;
            sends++;
        }

        @Override
        public void close() {
            closes++;
        }
    }

    static final class RecordingSessionFactory implements ReceiptSessionFactory {
        final List<RecordingSession> sessions = new ArrayList<>();

        @Override
        public ReceiptSession open() {
            RecordingSession session = new RecordingSession();
            sessions.add(session);
            return session;
        }
    }

    public static void main(String[] args) {
        RecordingAudit audit = new RecordingAudit();
        RecordingSessionFactory factory = new RecordingSessionFactory();
        OrderProcessor processor = new OrderProcessor(audit, factory);

        long first = processor.process("DH-01", 100_000L,
                new RequestInfo("test-01", "a@example.com"),
                new FixedFeePolicy(5_000L));
        long second = processor.process("DH-02", 200_000L,
                new RequestInfo("test-02", "b@example.com"),
                new NoFeePolicy());

        if (first != 105_000L || second != 200_000L || audit.calls != 2
                || factory.sessions.size() != 2
                || factory.sessions.get(0) == factory.sessions.get(1)) {
            throw new AssertionError("Sai giá trị hoặc sai số session");
        }

        RecordingSession one = factory.sessions.get(0);
        RecordingSession two = factory.sessions.get(1);
        if (one.sends != 1 || one.closes != 1
                || two.sends != 1 || two.closes != 1
                || !"a@example.com".equals(one.recipient)
                || !"b@example.com".equals(two.recipient)) {
            throw new AssertionError("Session không được sử dụng và đóng đúng");
        }

        System.out.println("PASS: mỗi xử lý dùng đúng policy và một session riêng");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java OrderProcessorCheck.java
java OrderProcessorCheck
```

The test calls no external resources. `RecordingSessionFactory` records both instances, allowing us to assert **distinct object identity** (`one != two`), `send` call counts, and `close` counts. We can swap the logger, factory, and policy without modifying `OrderProcessor` — the exact benefit of separating **usage** from **creation and wiring**.

## 9. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| "Constructor injection means singleton." | A constructor is only an injection point. Whether an instance is shared or separate depends on where it is created and how it is passed. |
| "Method injection creates a new dependency every time." | A method receives a reference. Callers can pass the same instance multiple times. |
| "Setter injection is always more flexible, hence better." | Setters introduce mutable state and unconfigured-use risks; use only when the need to change is real. |
| "A factory always `new`s an object." | A factory contract can create fresh instances, pull from a pool, or return shared objects. Read/define it clearly. |
| "A shared service can store `currentUser` in a field." | Request data held in a field can leak across calls; prefer method parameters. |
| "DI automatically closes dependencies." | Closing resources follows ownership and lifecycle contracts; plain Java needs `try-with-resources` or explicit closing steps. |
| "Using DI requires a DI container." | Passing via constructor/method and wiring in `Main` is already DI in plain Java. |

## 10. Selection workflow when introducing a new dependency

When adding a collaborator to a consumer, check in order:

1. **Is it required for the consumer to be valid?** If yes, start with constructor injection.
2. **Does it change per call?** If yes and it is only needed within that operation, consider method injection.
3. **Is it a short-lived resource with open/close steps?** If yes, consider injecting a factory/provider and using the resource inside `try-with-resources`.
4. **Is it genuinely optional or needed to change after initialization?** Only then consider a setter with default-state and synchronization design.
5. **Does the consumer outlive the dependency?** If yes, avoid retaining references to short-lived requests or sessions in long-lived fields.
6. **Is a single instance shared by multiple consumers?** Review thread safety, mutable data, and resource-closing authority.
7. **Can implementations be swapped at the wiring site for testing?** If not, locate where the consumer is `new`-ing collaborators internally.

### Applied exercise

Suppose a system has a long-running `ReportService`, a `ReportRepository` safe for sharing, a `ReportFilter` varying per report, and a `FileOutput` opened for writing and required to close after each export.

Try choosing how to pass each component before checking the answer:

- `ReportRepository` is a required dependency reused across many reports: **constructor injection**.
- `ReportFilter` varies per report: **method injection** if it is a collaborator providing filtering behavior; filter criteria data are also typically method parameters.
- `FileOutput` is opened and closed within each operation: inject **`FileOutputFactory` via constructor**, invoke the factory when exporting the report, and close the file upon completion.
- If a report-viewing screen has an **optional** presentation style with a valid default that needs to change upon user interaction, a **setter** can fit a local UI component; avoid mutating a shared field that concurrent requests are reading.

When scaling up to a DI container, you will encounter configured scopes such as singleton, request, or prototype. Those concepts do not change the core principle: **you must know when a dependency is needed, who it may be shared with, and who is responsible for ending its lifecycle**. From those questions, you choose constructor, method, setter, or factory to deliver the right instance at the right time.
