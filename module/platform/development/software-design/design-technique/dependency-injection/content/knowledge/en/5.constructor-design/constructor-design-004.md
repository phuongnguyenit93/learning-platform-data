# Distinguishing Input Validation from Performing Connections or Business Logic During Construction

In **Dependency Injection (DI)** design, a constructor is typically where an object receives its required collaborators. However, receiving dependencies does not mean **immediately using them to connect over the network, query a database, or execute a business task**.

Imagine `InvoiceNotifier` needs a mail-sending component. There are two completely different requirements:

- When creating `InvoiceNotifier`, ensure the mail-sending component is provided and the basic configuration is valid.
- When a request to send an invoice arrives, only then open the necessary connection, send the content, handle errors, and release resources.

Putting both in the constructor blurs the boundary between **initializing valid state** and **executing tasks with side effects**. This lesson clearly distinguishes those responsibilities, connects them to *constructor injection*, *composition roots*, object scope, and lifecycle, and then practices in plain Java before using a DI container.

## 1. What Should a Constructor Guarantee?

For an ordinary class receiving dependencies via its constructor, a useful design goal is:

> After the constructor returns normally, the object is in a valid state according to its own invariants and is ready to be used according to its published contract.

In practice, a constructor typically does three things:

1. **Receive required collaborators:** such as `MailSessionFactory`, `OrderRepository`, `Clock`, or `PricingPolicy`. Choosing the implementation is decided by the wiring site.
2. **Validate local preconditions:** required parameters are non-null, configuration names are non-blank, timeouts are positive, bounds are sensible, and fields are mutually consistent.
3. **Assign state and compute pure derived values:** store `final` fields, copy collections to protect invariants, and normalize data representations when a clear contract exists.

These actions can be performed without contacting external systems. For example:

```java
import java.util.List;
import java.util.Objects;

final class DispatchSettings {
    private final String sender;
    private final int maxAttempts;
    private final List<String> channels;

    DispatchSettings(String sender, int maxAttempts, List<String> channels) {
        if (sender == null || sender.isBlank()) {
            throw new IllegalArgumentException("sender must not be blank");
        }
        if (maxAttempts < 1 || maxAttempts > 5) {
            throw new IllegalArgumentException("maxAttempts must be 1..5");
        }

        this.sender = sender;
        this.maxAttempts = maxAttempts;
        this.channels = List.copyOf(Objects.requireNonNull(channels));
    }
}
```

`List.copyOf(...)` creates an unmodifiable copy from the outside and rejects `null` elements. This is an operation to **protect the object's invariants**, not an out-of-process resource access.

Not every constructor must be strictly pure: computing derived values or creating internal helper objects is normal. What matters is that **the cost, side effects, and resource ownership are clear and intentional**.

## 2. Input Validation Differs from Verifying External-World State

Though all called "validation", the following operations carry very different meanings.

| Operation | Example | Suitable in constructor? | Reason |
|---|---|---|---|
| Null check | `Objects.requireNonNull(gateway)` | Usually yes | Ensures required collaborator is present |
| Range check | `timeoutMs > 0` | Usually yes | Configuration invariant |
| Local syntax check | Parsing a URI using a string-only library | Possibly | No I/O required; catches misconfiguration early |
| Copying data | `List.copyOf(routes)` | Usually yes | Prevents caller from mutating config after creation |
| Existence check over network | Calling API "does tenant exist?" | Usually no | Result depends on network, external state, and timing |
| Checking credential validity | Calling auth service | Better placed at startup/readiness or explicit usage flow | Involves I/O, timeouts, and operational failures |
| Opening socket or DB connection | `connect()`, `dataSource.getConnection()` | Consider moving to lifecycle/method/factory | Requires managing lifetime, errors, and resource closing |
| Sending email, charging money, saving order | `send()`, `charge()`, `save()` | Should not be a hidden task on service construction | This is business behavior requiring an intentional call |

**Local validity validation** answers: "Do the object's parameters satisfy its contract?"  
**External availability checks** answer: "Is the external service/resource responsive at this moment?"  
**Executing business logic** answers: "Has there been a request to perform a specific operation?"

For example, a syntactically valid `databaseUrl` cannot prove the database is running. Conversely, a successful connection check at startup does not guarantee the connection stays alive when the next request arrives.

## 3. When a Constructor Does Too Much

Consider a version of `InvoiceNotifier` with hidden behavior in its constructor:

```java
// Pseudocode illustrating an anti-pattern; SmtpClient is application-defined.
final class InvoiceNotifier {
    private final SmtpClient client;

    InvoiceNotifier(String host, int port, String testRecipient) {
        if (host == null || host.isBlank() || port <= 0) {
            throw new IllegalArgumentException("Invalid SMTP configuration");
        }

        client = new SmtpClient(host, port);  // Chooses implementation here.
        client.connect();                      // I/O during construction.
        client.send(testRecipient, "Ready");   // Sends email during construction.
    }
}
```

This snippet mixes at least four responsibilities: validating arguments, choosing an implementation, connecting to a service, and sending an email. It leads to concrete problems:

- **Unpredictable construction cost:** instantiating an object can suddenly wait on DNS, TCP, TLS, or timeouts.
- **Failures happen at hard-to-control times:** code calling `new InvoiceNotifier(...)` can encounter network failures before requesting to send any invoice.
- **Hard to test in isolation:** constructor tests can trigger real connections and real emails.
- **Unclear resource ownership:** if `connect()` or `send()` fails after creating the client, the resource cleanup path must be explicitly designed; you cannot rely on a destructor running automatically.
- **Complicates the object graph:** a composition root or DI container struggles to construct services reliably when object creation depends on external state.
- **Hard-to-spot side effects:** creating multiple instances can send multiple emails; retry mechanisms on failed construction can unintentionally repeat actions.

This does not claim all I/O in constructors is illegal. There are classes specifically designed to **own a resource** from creation. In such cases, the constructor must have a very clear contract for ownership, errors, and resource release. For a **reusable business service**, keeping the constructor focused on wiring and invariants is usually easier to maintain.

## 4. Plain Java Example: Separating Wiring and Sending Emails

Let's redesign so the service receives a `MailSessionFactory` through its constructor. The factory supplies a session when a send command arrives. Invoice and recipient data belong to **each invocation**, rather than being stored on the shared service.

Execution flow:

```text
                   Wiring time
 Composition root ──► MailSessionFactory
          │                     │
          └──► InvoiceNotifier ─┘
               (validates and stores dependencies)
                       │
             Does not open session here
                       │
                       ▼
                  Runtime handling
        Request's SendInvoiceCommand
                       │
                       ▼
          InvoiceNotifier.notifyInvoice()
                       │
                       ├── factory.open() → MailSession
                       ├── session.send(...)
                       └── session.close() on completion
```

Save the complete example as `InvoiceNotificationDemo.java` (Java 17 or later):

```java
import java.util.Objects;

public final class InvoiceNotificationDemo {

    // Data for a single invoice notification.
    record SendInvoiceCommand(String invoiceId, String recipient) {
        SendInvoiceCommand {
            requireText(invoiceId, "invoiceId");
            requireText(recipient, "recipient");
        }
    }

    // Short-lived resource, must be closed after use.
    interface MailSession extends AutoCloseable {
        void send(String sender, String recipient, String content);

        @Override
        void close();
    }

    // Collaborator describing how to create a session per operation.
    @FunctionalInterface
    interface MailSessionFactory {
        MailSession open();
    }

    static final class InvoiceNotifier {
        private final MailSessionFactory sessions;
        private final String senderAddress;

        InvoiceNotifier(MailSessionFactory sessions, String senderAddress) {
            // Only checks local contract and assigns state.
            this.sessions = Objects.requireNonNull(sessions, "sessions");
            this.senderAddress = requireText(senderAddress, "senderAddress");
        }

        void notifyInvoice(SendInvoiceCommand command) {
            Objects.requireNonNull(command, "command");

            // Only the business call requests the resource.
            try (MailSession session = sessions.open()) {
                session.send(
                    senderAddress,
                    command.recipient(),
                    "Invoice " + command.invoiceId()
                );
            }
        }
    }

    // Simulates I/O via console; no real SMTP needed.
    static final class ConsoleMailSessionFactory
            implements MailSessionFactory {
        @Override
        public MailSession open() {
            System.out.println("OPEN session");
            return new MailSession() {
                @Override
                public void send(
                        String sender, String recipient, String content) {
                    System.out.printf(
                        "SEND from=%s to=%s content=%s%n",
                        sender, recipient, content
                    );
                }

                @Override
                public void close() {
                    System.out.println("CLOSE session");
                }
            };
        }
    }

    private static String requireText(String text, String field) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return text;
    }

    public static void main(String[] args) {
        // Composition root: instantiate and wire collaborators.
        MailSessionFactory sessions = new ConsoleMailSessionFactory();
        InvoiceNotifier notifier =
                new InvoiceNotifier(sessions, "billing@example.org");

        System.out.println("CREATED notifier");

        // Only here is a session opened and business logic executed.
        notifier.notifyInvoice(
            new SendInvoiceCommand("INV-100", "customer@example.org")
        );
    }
}
```

Compile and run:

```bash
javac InvoiceNotificationDemo.java
java InvoiceNotificationDemo
```

Expected output:

```text
CREATED notifier
OPEN session
SEND from=billing@example.org to=customer@example.org content=Invoice INV-100
CLOSE session
```

The appearance of `CREATED notifier` **before** `OPEN session` shows that the constructor does not open a session. `InvoiceNotifier` can be created and configuration-checked during wiring; connecting and sending happen when the caller actually requests `notifyInvoice`.

Several design points to read carefully:

- `MailSessionFactory` is a **collaborator**, injected into the constructor. This is **constructor injection** in plain Java, without a container.
- `senderAddress` is **stable object configuration**, so it can still go into the constructor even though it is not a behavioral service.
- `SendInvoiceCommand` is **per-call data**. Each request can send to a different recipient and invoice without recreating the service.
- `MailSession` has a **short lifecycle**. `try-with-resources` calls `close()` after sending finishes or when `send(...)` throws an exception.
- `ConsoleMailSessionFactory` is only a demonstration implementation. In real production code, an implementation might use SMTP, an HTTP client, or a pool; how sessions are acquired and closed must match that resource's concrete contract.

In the example, checking for a non-blank string **is not full email validation**. Address validation, recipient authorization, invoice status, and sending conditions must be designed at the appropriate layer, rather than inferred solely from constructor checks.

## 5. Testing to Prove the Constructor Does Not Connect on Its Own

You can verify resource creation timing using a fake, without making network calls or starting a DI container. Save the following code as `InvoiceNotificationCheck.java` next to the example file:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public final class InvoiceNotificationCheck {
    public static void main(String[] args) {
        AtomicInteger opens = new AtomicInteger();
        AtomicInteger closes = new AtomicInteger();
        AtomicReference<String> lastSent = new AtomicReference<>();
        AtomicBoolean shouldFail = new AtomicBoolean(false);

        InvoiceNotificationDemo.MailSessionFactory fake = () -> {
            opens.incrementAndGet();
            return new InvoiceNotificationDemo.MailSession() {
                @Override
                public void send(
                        String sender, String recipient, String content) {
                    lastSent.set(sender + "|" + recipient + "|" + content);
                    if (shouldFail.get()) {
                        throw new IllegalStateException("send failed");
                    }
                }

                @Override
                public void close() {
                    closes.incrementAndGet();
                }
            };
        };

        var notifier = new InvoiceNotificationDemo.InvoiceNotifier(
            fake, "billing@example.org"
        );

        // Input invariants were checked, yet no session has been opened.
        if (opens.get() != 0) {
            throw new AssertionError("Constructor opened a session");
        }

        notifier.notifyInvoice(
            new InvoiceNotificationDemo.SendInvoiceCommand(
                "INV-7", "reader@example.org"
            )
        );

        if (opens.get() != 1 || closes.get() != 1) {
            throw new AssertionError("Session lifecycle was incorrect");
        }
        if (!"billing@example.org|reader@example.org|Invoice INV-7"
                .equals(lastSent.get())) {
            throw new AssertionError("Wrong request data");
        }

        // When sending fails, the session must still be closed.
        shouldFail.set(true);
        try {
            notifier.notifyInvoice(
                new InvoiceNotificationDemo.SendInvoiceCommand(
                    "INV-8", "reader@example.org"
                )
            );
            throw new AssertionError("Expected send to fail");
        } catch (IllegalStateException expected) {
            if (!"send failed".equals(expected.getMessage())) {
                throw expected;
            }
        }

        if (opens.get() != 2 || closes.get() != 2) {
            throw new AssertionError("Failed send leaked a session");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac InvoiceNotificationDemo.java InvoiceNotificationCheck.java
java InvoiceNotificationCheck
```

Expected result: `PASS`.

This test isolates three facts: the constructor **opens no resources**, the business operation **uses the current call's data**, and the session **is closed even when sending fails**. This is a direct benefit of separating dependency wiring and lifecycle from business logic.

Note: if `sessions.open()` itself fails before returning a valid session, the `try-with-resources` block has no session to close; **the factory is responsible for cleaning up partially allocated resources during open**. In addition, when `close()` also throws an error, Java has a suppressed-exception mechanism; production code must handle and log it according to the resource contract.

## 6. "Fail Fast" Does Not Mean Connecting in the Constructor

"Fail fast" is the principle of detecting errors early **at the appropriate point**. Distinguish carefully:

**Local configuration errors:** the service must not be created if a required parameter is missing, a timeout is invalid, or configuration fields contradict each other. The constructor can and usually should reject immediately.

```java
final class RetryPolicy {
    private final int attempts;

    RetryPolicy(int attempts) {
        if (attempts < 1 || attempts > 10) {
            throw new IllegalArgumentException("attempts must be 1..10");
        }
        this.attempts = attempts;
    }
}
```

**Infrastructure availability errors:** the database is down, DNS fails, credentials are revoked, or an endpoint times out. These errors should be checked via **startup initialization**, **readiness checks**, or directly during **usage operations**, depending on product requirements.

An application that must refuse traffic if the database is not ready can perform a connection check **explicitly at startup**, after wiring the object graph:

```java
// Composition root pseudocode.
DatabaseConfig config = readAndValidateConfig();
ConnectionProvider provider = new ConnectionProvider(config);
OrderRepository repository = new JdbcOrderRepository(provider);
OrderService service = new OrderService(repository);

// Check infrastructure per startup policy, after wiring.
// startupChecks.verifyDatabase(provider); // May time out and fail.

// Only when conditions are met, mark the application ready for requests.
// server.markReady(service);
```

This illustration assumes infrastructure classes are already defined, not a standalone runnable Java file. Its purpose is to **give a clear name and location** to infrastructure checks. Confirming "healthy at startup" is still only a point-in-time snapshot; at runtime you still need retry policies, timeouts, circuit breakers, or appropriate error handling.

When using a DI container, a bean's lifecycle may include construction, injection, initialization hooks, and destruction hooks. Mandatory I/O can be moved to an initialization hook **if the framework and startup contract allow it**, though doing so does not automatically make it safer: you must decide timeouts, error handling, startup ordering, and how to roll back already-opened resources.

## 7. Separating Responsibilities by Lifecycle Phase

A system can have several valid moments to perform work, and they do not overlap:

| Phase | Primary purpose | Examples |
|---|---|---|
| Constructor | Build an object satisfying local invariants | Receive `OrderRepository`, validate `retryLimit` |
| Composition root | Select implementations and wire the object graph | `new OrderService(repository)` |
| Intentional startup/init | Prepare shared resources or check availability | Start pools, preload needed caches |
| Business invocation | Execute a specific request | `placeOrder(request)`, `sendInvoice(command)` |
| Request/transaction scope | Acquire and close resources for a unit of work | Open session, commit/rollback, close connection |
| Shutdown/close | Release long-lived resources owned by components | Close pool, stop workers, bounded flush |

Not every system needs all six stages. In a small Java program, `main` may be the composition root and exit after a few calls. In a web application, a container may manage scopes. What matters is **never using the constructor as an implicit business execution trigger**.

### Resource Ownership: Whoever Opens It Closes It?

The practical rule is that ownership must be explicit in the contract rather than guessed from variable names:

- If a factory provides a session owned by the caller, the method using the session must close it when done, as with `try-with-resources` in the example.
- If the DI container creates a shared pool, the composition root/container is typically responsible for closing the pool on shutdown. A service injected with the pool **should not close the shared pool after every request**.
- If an injected collaborator has a framework-managed scope, the service must use it according to the scope contract; do not retain a reference into a longer lifetime phase.
- If a resource-owning class's constructor **must open** a resource, it needs to handle exceptions and clean up partial opens. That is a specialized design decision, not a general DI requirement.

For instance, injecting `DataSource` does not mean the constructor should call `getConnection()` to "test" it first. Acquiring a connection belongs in a transaction or a clearly named readiness check, while closing connections/pools follows the contract of the API being used.

## 8. "Input Validation" That Is Actually Business Logic

A common design mistake is saying "I am only validating" and calling collaborators that perform I/O right in the constructor:

```java
// Anti-pattern: service constructor checks external state.
AccountTransferService(AccountRepository accounts, String accountId) {
    if (!accounts.exists(accountId)) { // May query the DB.
        throw new IllegalArgumentException("Unknown account");
    }
    this.accounts = accounts;
    this.accountId = accountId;
}
```

`accountId` is usually **data for a single transfer**, not fixed configuration of a shared service. Checking whether an account exists depends on system data at request time; even if the constructor check succeeds, the account can still be locked afterward.

A more suitable design:

```java
final class AccountTransferService {
    private final AccountRepository accounts;

    AccountTransferService(AccountRepository accounts) {
        this.accounts = Objects.requireNonNull(accounts);
    }

    void transfer(TransferCommand command) {
        Objects.requireNonNull(command);
        // Perform authorization and account state checks here,
        // inside an appropriate transaction/consistency policy.
        // Only then transfer funds and record the result.
    }
}
```

The example only depicts structure: `AccountRepository` and `TransferCommand` are application-defined types. An actual transfer operation needs authorization checks, amount validation, atomicity, and transaction handling; moving code out of the constructor **does not automatically guarantee** that correctness.

Some questions for classifying checks:

- "Is `gateway` `null`?" → Constructor contract check.
- "Is the endpoint string a valid URI syntax?" → Can be checked locally when building config.
- "Does the endpoint currently return HTTP 200?" → Infrastructure check at an intentional moment.
- "Does the customer have sufficient balance?" → Business rule of the transaction command, requiring consistency control.
- "Should a welcome email be sent automatically when the service is created?" → That is business behavior and should not be hidden in a constructor.

## 9. Java Gotchas Easily Overlooked

### Never Call Overridable Methods from a Constructor

A superclass constructor can run **before** subclass fields are fully initialized. If a constructor calls an overridable method, Java dispatches to the subclass implementation; that logic may observe unready state.

```java
class BaseJob {
    BaseJob() {
        run(); // Dangerous: call may execute subclass code.
    }

    void run() {}
}

final class NamedJob extends BaseJob {
    private final String name = "daily";

    @Override
    void run() {
        System.out.println(name); // May print null while BaseJob() runs.
    }
}
```

Avoid starting threads, registering callbacks, or publishing `this` from a constructor before construction completes. Those too can expose an incomplete object to other code. For tasks that must run at startup, use a lifecycle/startup hook intentionally after wiring.

### Do Not Turn Constructors into Heavy Workstations

Even purely local computation can be too expensive: building huge indexes, decompressing datasets, compiling massive expressions. When startup performance matters, consider precomputation, controlled lazy loading, or a separate startup step. Still, minor normalization and computing immutable hashes are normal constructor work.

### Avoid Equating "Light Constructor" with "Every Object Is Always Ready to Process"

A client may be validly configured yet not connected. The class's contract should state clearly whether it **opens connections on demand**, requires **starting first**, or has an **unready state**. If a class has `start()` and `close()`, specify behavior when called twice, when start fails, under concurrent access, and while closing is in progress. Do not add complex lifecycles when a per-call factory/session suffices.

## 10. How to Refactor a Constructor That Has Side Effects

Suppose existing code looks like this:

```java
final class ReportSender {
    private final ReportGateway gateway;

    ReportSender(String endpoint) {
        gateway = new HttpReportGateway(endpoint);
        gateway.ping();
        gateway.sendDailySummary();
    }
}
```

Refactoring can proceed in order:

1. **Identify local invariants:** required endpoint, URI format, and retry configuration. Keep them in the constructor of a configuration object or dedicated factory, avoiding network calls to prove validity.
2. **Identify collaborators:** `ReportGateway` provides sending behavior; move implementation selection and instantiation to the composition root and pass it via the constructor.
3. **Extract business behavior into methods:** `sendDailySummary()` must be invoked by a caller or triggered on schedule by a scheduler; do not tie it to every service instantiation.
4. **Place connectivity checks in the right spot:** if pinging at startup is mandatory, do it in a separate readiness step with timeouts and defined failure handling.
5. **Define ownership:** if `HttpReportGateway` holds long-lived resources, the creator/owner closes it on shutdown; do not let each `ReportSender` close a shared client.
6. **Test with fakes:** verify constructing `ReportSender` calls neither `ping` nor `sendDailySummary`, while the business operation sends exactly once when invoked.

Resulting shape in the business class:

```java
final class ReportSender {
    private final ReportGateway gateway;

    ReportSender(ReportGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    void sendDailySummary() {
        gateway.sendDailySummary();
    }
}
```

This snippet illustrates design once `ReportGateway` already exists. Relying on constructor injection alone is not enough to ensure the application works; the composition root must supply a suitable implementation and startup policy must account for infrastructure availability.

## 11. Self-Check Exercise

Classify the following actions as **A — check/assign invariants in constructor**, **B — intentional startup/infrastructure check**, **C — per-call business logic**, or **D — lifecycle/resource closing**.

| Action | Choice |
|---|---|
| `Objects.requireNonNull(clock)` | ? |
| Reject `maxConnections <= 0` | ? |
| Call `repository.findById(customerId)` to process the current order | ? |
| Ping the database before marking the application ready | ? |
| Call `paymentGateway.charge(order)` | ? |
| Close session after completing a transaction | ? |
| Shut down workers and close pool on application shutdown | ? |
| `URI.create(endpoint)` to detect invalid syntax without connecting | ? |

<details>
<summary>Suggested Answers</summary>

In order: **A, A, C, B, C, D, D, A**.

`repository.findById(...)` and `paymentGateway.charge(...)` are operations for the current request; exact placement also depends on transactions, permissions, and business rules. `URI.create(...)` only parses syntax and does not perform an HTTP request on its own, so it can live in configuration validation. For any specific API, confirm whether a call performs I/O before classifying it.

</details>

A follow-up question: if the system strictly must connect to a broker before accepting requests, should you add `broker.connect()` to every service's constructor, or create a connection-managing component started explicitly at the composition root and injected into services? The second approach centralizes timeouts, retries, shutdown, and resource sharing. Still, the exact design depends on the broker client, thread safety, and connection pooling contracts.

## 12. Takeaways

- **Constructor checks** protect local invariants: required dependencies, valid configuration, and consistent state.
- **Connecting, remote querying, and business processing** are operations with their own timing, failures, and ownership. Express them through business methods, factories, or intentional lifecycles.
- **Fail fast** does not mean putting I/O in constructors. You can reject invalid configuration immediately on creation while checking infrastructure at startup/readiness per system requirements.
- **Constructor injection** makes required collaborators explicit; the **composition root** selects and wires implementations; **scope/lifecycle** decides where resources are opened, used, and closed.
- **Plain Java tests** can prove side-effect timing: creating a service opens no connections, business commands use fake sessions, and resources still close on failure.
