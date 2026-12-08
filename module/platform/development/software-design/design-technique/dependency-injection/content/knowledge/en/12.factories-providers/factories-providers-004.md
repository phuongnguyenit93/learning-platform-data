# Combining Fixed Dependencies with Data Known Only at Runtime

## Learning Objectives

After this lesson, you can:

- Distinguish **stable dependencies fixed at wiring time** from **data that only appears when handling** a request or operation.
- Choose among **constructor injection**, **method parameters**, **parameterized factories**, and **parameterless providers** based on real needs.
- Create an object requiring both fixed dependencies and runtime data without letting the consumer instantiate infrastructure clients or look up dependencies in a DI container.
- Explicitly define **creation timing**, **scope**, **instance identity**, and **resource closing rights** for objects returned by a factory.
- Test data passing and lifecycle management in **plain Java**, before scaling up to DI containers supporting assisted injection.

This lesson is in the **Factory and Provider** chapter of the **Dependency Injection (DI)** and **Inversion of Control (IoC)** module. DI separates *using dependencies* from *creating and wiring objects*. However, not all information required to construct an object is available when the application starts: request IDs, recipients, tenants, or report export formats may only be known when an operation executes.

## 1. Two Input Groups That Appear at Different Times

Consider an order confirmation feature:

- **Fixed dependencies over the component's lifetime:** `MessageTransport` handles delivering messages and `ActivityLog` records activity. The composition root selects their implementations and creates them when wiring the application. "Fixed" here refers to **the reference chosen for an instance**, not that the whole application must use singletons or stateless dependencies.
- **Data known only at runtime:** `requestId` and `recipient` are known only when a confirmation request arrives. These two values belong to **a specific execution**, not shared startup configuration.

We want to create a `DeliverySession` for each send. The session needs `MessageTransport`, `ActivityLog`, **and** `requestId`, `recipient`. A factory can hold the two stable dependencies in fields and accept the two runtime values when `open(...)` is called.

| Information | Available when? | Where should it live? | Example |
| --- | --- | --- | --- |
| Message delivery contract | When selecting app configuration | Constructor of the factory or appropriate service | `MessageTransport` |
| Activity logging contract | When wiring objects | Constructor of the factory | `ActivityLog` |
| Request ID | Each time a new request arrives | Method parameter / request DTO | `requestId = "req-01"` |
| Recipient | Each time the send feature is invoked | Method parameter / request DTO | `recipient = "a@example.com"` |
| Notification delivery session | When the operation needs it | Result from the factory, used within a defined scope | `DeliverySession` |

**Design question:** *Who chooses implementations? Who knows runtime data? Who creates the session? Who uses and closes the session?* Each role must be clearly expressed in code.

## 2. Why Not Put Everything Into the Service Constructor?

A service serving multiple requests is typically created **once and reused**. If the service's constructor took `recipient` or `requestId`, the service might inadvertently become bound to one specific request:

```java
// Counterexample: a reused instance would retain stale request info.
final class WrongReceiptService {
    private final String recipient;
    private final String requestId;

    WrongReceiptService(String recipient, String requestId) {
        this.recipient = recipient;
        this.requestId = requestId;
    }

    // If shared across multiple requests, the two fields above are inappropriate.
}
```

Another variant is storing `currentRecipient` in a field and using a setter before each send. If two requests run concurrently, request B can overwrite the value request A is about to use. `volatile` or individually synchronized setters do not by themselves solve **per-request data isolation**.

When data is used only to perform **a single call**, the simplest approach is usually **passing via method parameters**:

```java
service.sendReceipt(new ReceiptRequest(
        "DH-01", 150_000L, "req-01", "a@example.com"));
```

`ReceiptRequest` is **business data**, not a behavioral collaborator like `MessageTransport`. There is no need to register `ReceiptRequest` in a container or turn every request into a constructor dependency. The service can hold stable collaborators while varying data travels with the call.

However, if a **new collaborator object** must be constructed from both fixed dependencies and request data, a parameterized factory is the right way to express that need.

## 3. How Does a Parameterized Factory Combine Both Input Groups?

We define three separate contracts:

```java
interface MessageTransport {
    void send(String recipient, String body);
}

interface DeliverySession extends AutoCloseable {
    void send(String body);

    @Override
    void close();
}

interface DeliverySessionFactory {
    DeliverySession open(String requestId, String recipient);
}
```

`MessageTransport` represents the capability to transport messages. `DeliverySession` is a session bound to **one request and one recipient**, with an explicit closing step. `DeliverySessionFactory` defines precisely **what object is provisioned** and **what runtime data is required to provision it**.

Dependency combination diagram:

```mermaid
flowchart TB
    Root["Main / composition root"] -->|"creates"| T["MessageTransport"]
    Root -->|"creates"| L["ActivityLog"]
    Root -->|"creates and injects"| F["DefaultDeliverySessionFactory"]
    F -->|"fixed dependency"| T
    F -->|"fixed dependency"| L
    Root -->|"creates and injects factory"| S["ReceiptService"]
    S -->|"open(requestId, recipient)"| F
    R["ReceiptRequest<br/>per-call data"] -.->|"passed via method"| S
    F -->|"supplies one session per open"| D["DeliverySession"]
    S -->|"send and close"| D
```

In the diagram, `MessageTransport` and `ActivityLog` are **long-lived dependencies of the factory**; `requestId` and `recipient` come from **the current request**. The factory does not need to know who `ReceiptService` is. Nor does the service need to know how `DefaultDeliverySession` is initialized.

One name for this pattern is **assisted injection**: part of the object's construction parameters are supplied by the DI mechanism, while the rest are passed by the caller at runtime. In plain Java, we implement it directly using constructors and a factory method; no framework with an "assisted" feature is needed yet.

## 4. Complete Plain Java Example

This example only prints notifications to the console and writes simulated logs. It does not send real emails or connect to external systems.

Save the entire snippet below into **`Main.java`** (JDK 8 or later):

```java
import java.util.Objects;

// Data specific to a single receipt-sending request.
final class ReceiptRequest {
    final String orderId;
    final long totalVnd;
    final String requestId;
    final String recipient;

    ReceiptRequest(String orderId, long totalVnd,
                   String requestId, String recipient) {
        this.orderId = requiredText(orderId, "orderId");
        this.requestId = requiredText(requestId, "requestId");
        this.recipient = requiredText(recipient, "recipient");
        if (totalVnd <= 0) {
            throw new IllegalArgumentException("totalVnd must be positive");
        }
        this.totalVnd = totalVnd;
    }

    static String requiredText(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value;
    }
}

// Stable dependency: how receipt content is formatted.
interface ReceiptTemplate {
    String render(String orderId, long totalVnd);
}

final class SimpleReceiptTemplate implements ReceiptTemplate {
    @Override
    public String render(String orderId, long totalVnd) {
        return "Order " + orderId + " has total amount " + totalVnd + " VND";
    }
}

// Infrastructure dependencies provided to the factory by the composition root.
interface MessageTransport {
    void send(String recipient, String body);
}

interface ActivityLog {
    void record(String message);
}

final class ConsoleTransport implements MessageTransport {
    @Override
    public void send(String recipient, String body) {
        System.out.println("[DEMO] " + recipient + " <- " + body);
    }
}

final class ConsoleActivityLog implements ActivityLog {
    @Override
    public void record(String message) {
        System.out.println("[LOG] " + message);
    }
}

// Contract for a delivery session bound to one request and one recipient.
interface DeliverySession extends AutoCloseable {
    void send(String body);

    @Override
    void close();
}

interface DeliverySessionFactory {
    DeliverySession open(String requestId, String recipient);
}

// Performs sending behavior for a short-lived session.
final class DemoDeliverySession implements DeliverySession {
    private final MessageTransport transport;
    private final ActivityLog log;
    private final String requestId;
    private final String recipient;
    private boolean closed;

    DemoDeliverySession(MessageTransport transport, ActivityLog log,
                        String requestId, String recipient) {
        this.transport = Objects.requireNonNull(transport, "transport");
        this.log = Objects.requireNonNull(log, "log");
        this.requestId = ReceiptRequest.requiredText(requestId, "requestId");
        this.recipient = ReceiptRequest.requiredText(recipient, "recipient");
    }

    @Override
    public void send(String body) {
        if (closed) {
            throw new IllegalStateException("session already closed");
        }
        log.record("SEND " + requestId);
        transport.send(recipient, body);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            log.record("CLOSE " + requestId);
        }
    }
}

// Holds fixed dependencies; receives runtime data in open().
final class DefaultDeliverySessionFactory implements DeliverySessionFactory {
    private final MessageTransport transport;
    private final ActivityLog log;

    DefaultDeliverySessionFactory(MessageTransport transport, ActivityLog log) {
        this.transport = Objects.requireNonNull(transport, "transport");
        this.log = Objects.requireNonNull(log, "log");
    }

    @Override
    public DeliverySession open(String requestId, String recipient) {
        DeliverySession session = new DemoDeliverySession(
                transport, log, requestId, recipient);
        log.record("OPEN " + requestId);
        return session;
    }
}

// Consumer depends only on the contracts it needs.
final class ReceiptService {
    private final ReceiptTemplate template;
    private final DeliverySessionFactory sessionFactory;

    ReceiptService(ReceiptTemplate template, DeliverySessionFactory sessionFactory) {
        this.template = Objects.requireNonNull(template, "template");
        this.sessionFactory = Objects.requireNonNull(sessionFactory, "sessionFactory");
    }

    void sendReceipt(ReceiptRequest request) {
        Objects.requireNonNull(request, "request");
        String body = template.render(request.orderId, request.totalVnd);

        // Request data enters only the session for the current operation.
        try (DeliverySession session =
                     sessionFactory.open(request.requestId, request.recipient)) {
            session.send(body);
        }
    }
}

// Composition root: decides implementations and object instance graph.
public class Main {
    public static void main(String[] args) {
        MessageTransport transport = new ConsoleTransport();
        ActivityLog log = new ConsoleActivityLog();
        ReceiptTemplate template = new SimpleReceiptTemplate();

        DeliverySessionFactory factory =
                new DefaultDeliverySessionFactory(transport, log);
        ReceiptService service = new ReceiptService(template, factory);

        service.sendReceipt(new ReceiptRequest(
                "DH-01", 150_000L, "req-01", "a@example.com"));
        service.sendReceipt(new ReceiptRequest(
                "DH-02", 220_000L, "req-02", "b@example.com"));
    }
}
```

Run using the JDK:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
[LOG] OPEN req-01
[LOG] SEND req-01
[DEMO] a@example.com <- Order DH-01 has total amount 150000 VND
[LOG] CLOSE req-01
[LOG] OPEN req-02
[LOG] SEND req-02
[DEMO] b@example.com <- Order DH-02 has total amount 220000 VND
[LOG] CLOSE req-02
```

`Main` creates one `ReceiptService`, one `DefaultDeliverySessionFactory`, one `MessageTransport`, and one `ActivityLog` for the demo program. `ReceiptService` is **reused** for both requests, yet each `open(...)` call creates **a new `DemoDeliverySession`** holding the exact `requestId` and `recipient` of that send.

### Tracing Step by Step

| Moment | Action | Related dependencies/data |
| --- | --- | --- |
| **Startup** | Create transport, log, template, and factory | Dependencies are fixed at the composition root. |
| **Wiring** | `new ReceiptService(template, factory)` | Constructor injection: service receives stable collaborators. |
| **Request 1 arrives** | Receive `ReceiptRequest(..., "req-01", "a@example.com")` | Runtime data arrives via method parameter. |
| **Create session 1** | `factory.open("req-01", "a@example.com")` | Factory combines fixed dependencies with runtime data. |
| **Request 1 finishes** | Send and `close()` session 1 | Only session 1 ends; factory, transport, and service remain alive. |
| **Request 2 arrives** | Create session 2 with `req-02` and recipient B | Another instance, inheriting no data from session 1. |

That is how **runtime-parameterized factories** work: you do not recreate the entire `ReceiptService` or `MessageTransport` on every request; nor do you overwrite `currentRecipient` in a singleton to serve another request.

## 5. Factory vs. Provider: Picking the Tool by Creation Need

In many DI ecosystems, *provider* refers to an object from which a dependency can be obtained **after the consumer has been constructed**. *Factory* usually describes creating/provisioning objects under a more explicit contract, especially when **runtime parameters** exist. Names and APIs vary across frameworks, so always inspect the **contract** rather than guessing from the name.

| Question | Parameterless provider | Parameterized factory |
| --- | --- | --- |
| Must the caller supply data known only at runtime? | No, or the data already resides in a clearly specified context. | **Yes**, e.g. `open(requestId, recipient)`. |
| Minimal API | `T get()` or `T create()` | `T create(Args args)` / `T open(String id, ...)` |
| When is the instance obtained? | When calling the provider. | When calling the factory with all parameters. |
| Guaranteed to create a new instance each time? | **No**, depends on contract/provider scope. | **No**, unless the factory specifies it. |
| Can it hide dependencies if abused? | Yes, if the provider is a lookup portal for any type. | Yes, if a generic factory accepts any `Class<T>`. |

A parameterless provider in plain Java can be represented by `Supplier<T>`:

```java
import java.util.function.Supplier;

// Syntax illustration only, not used in Main.java above.
Supplier<StringBuilder> bufferProvider = StringBuilder::new;
StringBuilder first = bufferProvider.get();
StringBuilder second = bufferProvider.get();
System.out.println(first == second); // false for this specific supplier
```

In this example **this supplier** is programmed to call `new` every time; the `Supplier<T>` interface **does not itself promise** the result is always a new instance. A provider fetching a dependency from the current scope can return the same instance multiple times.

For the session problem, `Supplier<DeliverySession>` **cannot receive** the call's `requestId` and `recipient` unless they are tucked into external state or context. Using global variables or `ThreadLocal` to smuggle those two values in can cause bugs under concurrency or asynchronous thread handoffs. `DeliverySessionFactory.open(requestId, recipient)` expresses the required data much more explicitly.

When you only need to pass a value per **call** without managing an object longer than the call itself, sometimes no factory is needed: a `send(String recipient, String body)` method on an already injected transport can suffice. Add a factory only for concrete reasons such as **stateful sessions, closeable resources, implementation selection by runtime data, or ensuring independent object creation**.

## 6. Error-Prone Implementation Approaches

### 6.1. Consumer Creates Infrastructure Dependencies Itself

```java
// Counterexample: service is deciding transport and log itself.
void sendReceipt(ReceiptRequest request) {
    MessageTransport transport = new ConsoleTransport();
    ActivityLog log = new ConsoleActivityLog();
    try (DeliverySession session = new DemoDeliverySession(
            transport, log, request.requestId, request.recipient)) {
        session.send("Confirmation content");
    }
}
```

This is an **abbreviated illustrative snippet**, not an intact replacement method in `Main.java`. It works conceptually, yet the business service decides which transport to use, how to configure it, and manages stable dependencies. To swap in an SMTP client, message queue, or test fake, you would have to modify or patch the business class.

Creating **short-lived data objects** inside business logic such as `new ReceiptRequest(...)` does not have the same problem. What should be kept outside the consumer is **the decision to create collaborators providing behavior or infrastructure resources**.

### 6.2. Holding Request Data in a Shared Field

```java
// Counterexample when a singleton serves concurrent requests.
class UnsafeDeliveryService {
    private String currentRecipient;

    void setRecipient(String recipient) {
        currentRecipient = recipient;
    }

    String recipientForCurrentSend() {
        return currentRecipient;
    }
}
```

Request A may call `setRecipient("a@example.com")`, and request B changes it to `b@example.com` before A reads the field back. Then the two requests' data gets mixed. Replacing this with a separate `ReceiptRequest` per call and passing the recipient into `factory.open(...)` isolates data per operation.

In particular, a `ThreadLocal` does not automatically solve passing request context into async tasks: callbacks may run on another thread. If implicit context is used, the whole system must have clear propagation, cleanup, and lifecycle rules; explicit parameters are generally easier to test.

### 6.3. Passing the Entire Container Into Business Logic

```java
// Service Locator style counterexample.
class WrongService {
    private final Container container;

    WrongService(Container container) {
        this.container = container;
    }

    void run(String requestId, String recipient) {
        DeliverySessionFactory factory =
                container.resolve(DeliverySessionFactory.class);
        try (DeliverySession session = factory.open(requestId, recipient)) {
            session.send("Confirmation content");
        }
    }
}
```

In the snippet above, `Container` is a hypothetical API with `resolve(...)`, used to illustrate the anti-pattern; there is no `Container` class in section 4's runnable program. The service must know the general lookup mechanism and hides its real dependencies. Replacing `Container` with a `DeliverySessionFactory` field injected via constructor keeps contracts clear, makes fake substitution easy, and avoids pulling DI container code into business classes.

## 7. Scope, Lifecycle, and Resource Ownership

In the program, the factory is held inside `ReceiptService`, while **each session exists only within the scope of `sendReceipt(...)`**. When `session.send(...)` succeeds, `try-with-resources` closes the session; if `send` throws an exception, Java still calls `close()` upon leaving the block.

The graph of two executions can be visualized as follows:

```mermaid
sequenceDiagram
    participant M as Main
    participant S as ReceiptService
    participant F as DeliverySessionFactory
    participant A as session A
    participant B as session B
    M->>S: sendReceipt(request A)
    S->>F: open(req-01, a@example.com)
    F-->>S: session A
    S->>A: send(body A)
    S->>A: close()
    M->>S: sendReceipt(request B)
    S->>F: open(req-02, b@example.com)
    F-->>S: session B
    S->>B: send(body B)
    S->>B: close()
```

Here, the factory and service can be shared long-term, yet **the two sessions are two distinct instances** because `DefaultDeliverySessionFactory.open(...)` creates a new one each time. If replaced with a pooling factory, `close()` might mean **returning a handle to the pool**, not necessarily destroying a physical connection. The factory contract must state clearly when a new instance is issued, when it is shared, and who holds closing rights.

| Component | Lifecycle in the example | Responsible party |
| --- | --- | --- |
| `ReceiptService` | Created once, serves two requests | `Main` creates and holds the reference. |
| `ReceiptTemplate` | One shared instance | `Main` selects the implementation. |
| `MessageTransport`, `ActivityLog` | One instance of each, reused by the factory | `Main` creates them and manages them if the implementation holds resources. |
| `DefaultDeliverySessionFactory` | One instance holding two fixed dependencies | `Main` creates and injects into the service. |
| `ReceiptRequest` | Per-call data | Caller creates and passes to `sendReceipt(...)`. |
| `DemoDeliverySession` | One instance per `open(...)` | Service uses and closes the session within a single scope. |

**Do not call `close()` on a shared transport** from inside `DemoDeliverySession` if the contract did not transfer transport ownership to the session. The demo session only marks itself closed and writes a log entry. A real implementation using sockets/connections must explicitly design which object owns the connection and how it is returned to a pool.

### Note on Asynchronous Processing

The example uses **synchronous** `send(...)`: the send operation has finished by contract before leaving the `try` block. If changed to `CompletionStage<Void> sendAsync(...)`, you **must not** open a session, schedule the send, and immediately close it in the same `try` block while background work has not finished:

```java
// Counterexample when sendAsync only schedules work.
try (DeliverySession session = factory.open(requestId, recipient)) {
    // future = session.sendAsync(body); // task might still be running
} // session gets closed too early
```

An async contract must define **the completion boundary**, error handling, and closing time. One approach is for the orchestrator to hold the session until the stage completes, ensuring closure on both success and failure paths. Using callbacks or managing async scopes must be designed explicitly; constructor injection does not automatically solve that lifecycle.

## 8. Testing Runtime Data Passing and Session Closing in Plain Java

We want to verify three things: `ReceiptService` forwards each request's data accurately to the factory, each `open()` call returns an independent session, and the session is **closed even when sending fails**.

Save the entire snippet below as **`ReceiptServiceCheck.java`** beside `Main.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class ReceiptServiceCheck {
    static final class RecordingSession implements DeliverySession {
        final String requestId;
        final String recipient;
        final boolean failOnSend;
        String body;
        int sends;
        int closes;

        RecordingSession(String requestId, String recipient, boolean failOnSend) {
            this.requestId = requestId;
            this.recipient = recipient;
            this.failOnSend = failOnSend;
        }

        @Override
        public void send(String body) {
            sends++;
            this.body = body;
            if (failOnSend) {
                throw new IllegalStateException("demo failure");
            }
        }

        @Override
        public void close() {
            closes++;
        }
    }

    static final class RecordingFactory implements DeliverySessionFactory {
        final List<RecordingSession> sessions = new ArrayList<>();
        boolean failNext;

        @Override
        public DeliverySession open(String requestId, String recipient) {
            RecordingSession session =
                    new RecordingSession(requestId, recipient, failNext);
            failNext = false;
            sessions.add(session);
            return session;
        }
    }

    public static void main(String[] args) {
        RecordingFactory factory = new RecordingFactory();
        ReceiptService service =
                new ReceiptService(new SimpleReceiptTemplate(), factory);

        service.sendReceipt(new ReceiptRequest(
                "DH-01", 150_000L, "req-01", "a@example.com"));
        service.sendReceipt(new ReceiptRequest(
                "DH-02", 220_000L, "req-02", "b@example.com"));

        if (factory.sessions.size() != 2
                || factory.sessions.get(0) == factory.sessions.get(1)) {
            throw new AssertionError("Factory must issue two distinct sessions");
        }

        RecordingSession one = factory.sessions.get(0);
        RecordingSession two = factory.sessions.get(1);
        if (!"req-01".equals(one.requestId)
                || !"a@example.com".equals(one.recipient)
                || !"req-02".equals(two.requestId)
                || !"b@example.com".equals(two.recipient)
                || !"Order DH-01 has total amount 150000 VND".equals(one.body)
                || !"Order DH-02 has total amount 220000 VND".equals(two.body)
                || one.sends != 1 || one.closes != 1
                || two.sends != 1 || two.closes != 1) {
            throw new AssertionError("Incorrect session data or lifecycle");
        }

        factory.failNext = true;
        try {
            service.sendReceipt(new ReceiptRequest(
                    "DH-03", 300_000L, "req-03", "c@example.com"));
            throw new AssertionError("Must fail when send fails");
        } catch (IllegalStateException expected) {
            if (!"demo failure".equals(expected.getMessage())) {
                throw expected;
            }
        }

        RecordingSession failedSession = factory.sessions.get(2);
        if (failedSession.sends != 1 || failedSession.closes != 1) {
            throw new AssertionError("Failed session must still be closed");
        }

        System.out.println("PASS: runtime data and session lifecycle are accurate");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java ReceiptServiceCheck.java
java ReceiptServiceCheck
```

The test needs no real client or DI container. `ReceiptService` uses only the two interfaces `ReceiptTemplate` and `DeliverySessionFactory`; we can swap the factory implementation without editing the consumer. When sending fails, `try-with-resources` still calls `close()`, demonstrating a clear resource ownership contract at the method boundary.

## 9. When Moving to a DI Container

A DI container can manage `MessageTransport`, `ActivityLog`, `ReceiptTemplate`, `DeliverySessionFactory`, and `ReceiptService` according to configured scopes. In some frameworks, **assisted injection** even generates factories automatically without hand-writing the wiring between fixed dependencies and runtime data.

However, a DI container **cannot automatically know** the `requestId` and `recipient` of each `sendReceipt(...)` call. That data must be passed to where it is needed via an appropriate API or a clearly designed request scope. Avoid letting business classes call `container.resolve(...)` to look up every dependency, as doing so obscures contracts and pushes wiring responsibility down into the consumer.

In particular, configuring a class as **prototype/transient** is not enough to ensure a shared service receives a fresh dependency **on every method call**. If a prototype is resolved **once at the constructor** of a shared service, the service retains that injected instance. When a fresh session per operation is required, express that requirement through a factory/provider called at the appropriate time or a framework-specific scope.

## 10. Checklist for Combining Dependencies and Runtime Data

1. **What is stable behavior?** Clients, repositories, loggers, and templates can be selected at the composition root and injected via constructor.
2. **What is known only when a request arrives?** `requestId`, `recipient`, `tenantId`, format, or report export date should travel via method parameters/operation DTOs.
3. **Is creating a new collaborator truly necessary?** If calling a method on an existing dependency works, consider a direct method before adding a factory.
4. **If creation is needed, which parameters does the factory take?** Only the required runtime data; stable dependencies go into the factory's constructor.
5. **Does a parameterless provider have enough information?** If not, avoid smuggling data via globals; use a parameterized factory or an explicitly managed request context.
6. **Does `open()` issue a new instance or reuse one?** Specify this in the contract, especially if the object holds state or cannot be called concurrently.
7. **Who owns and closes resources?** The service, factory, pool, or container must have clear responsibilities; never accidentally close a shared dependency.
8. **Is there a risk of two requests mixing data?** Do not store `currentRecipient` in a singleton; ensure runtime data is bound to a separate session.
9. **Is there async processing?** If so, ensure resources stay alive long enough until the task truly finishes.
10. **Can the factory be swapped with a fake?** If yes, tests will not depend on initialization details or frameworks.

### Applied Exercise

Suppose an application-lived `ReportService` runs throughout the application's lifetime. Each `export(...)` call receives `reportId`, `locale`, and `fileName`, and needs to open a report export session using a pre-configured `StorageClient` and a shared `AuditLog`.

Try designing:

- `ReportService` should receive **`ReportSessionFactory` via its constructor** if a separate session must be opened each time.
- `ReportSessionFactory` receives **`StorageClient` and `AuditLog` in its constructor**; the `open(reportId, locale, fileName)` method takes the runtime values and returns a session per contract.
- `ReportService.export(...)` forwards the data into `factory.open(...)`, writes the report, and closes the session within the right scope.
- If storage holds shared resources, the factory/session must not arbitrarily close a client owned by the composition root; if opening a dedicated stream, clarify who closes the stream.
- In tests, replace the factory with a fake recording `reportId`, `locale`, `fileName`, number of provisioned sessions, and close count, rather than starting real storage.

The foundation of this design is **two non-overlapping moments in time**: the composition root prepares stable dependencies, while the request supplies runtime data when an operation needs to create a new object. A narrowly contracted factory bridges those two groups of information, helping the consumer preserve clean usage responsibilities and keeping scope, lifecycle, and plain Java testing transparent before scaling to a DI container.
