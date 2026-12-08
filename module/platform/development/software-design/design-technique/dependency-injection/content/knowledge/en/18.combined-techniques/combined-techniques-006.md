# Ports and Adapters in an Architecture Separating Business Logic and Infrastructure

A business class may need to persist data, send notifications, or accept requests from users. Yet **business logic does not need to know whether a request arrived over HTTP, the command line, or a message broker**, nor whether results are saved via JDBC, files, or an in-memory store.

**Ports and Adapters** (often called *Hexagonal Architecture*) organizes those relationships around a boundary: **ports describe how to communicate with the application core; adapters connect ports to specific technologies or interaction mechanisms**. Infrastructure pieces outside the core are replaceable as long as they honor the contracts the core relies on.

When combined with **Dependency Injection (DI)**, the idea becomes immediately practical in plain Java: business classes receive the required ports via constructor, while the **composition root** decides which adapters are instantiated, places them into the object graph, and manages lifecycles. This lesson belongs to the **Combined Techniques** chapter of the **DEPENDENCY_INJECTION** module, focusing on separating *using* dependencies from *creating and assembling* them before scaling up to a DI container.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain the roles of the **business/application core**, **inbound ports**, **outbound ports**, **inbound adapters**, and **outbound adapters**.
- Distinguish **runtime call flow** from **source-code dependency direction**; identify where to apply the Dependency Inversion Principle (DIP).
- Design ports around the consumer's needs rather than mirroring library or database APIs.
- Wire an inbound adapter and multiple outbound adapters using **constructor injection** and a **composition root** in plain Java.
- Swap interaction or storage technologies without modifying business rules when contracts stay unchanged.
- Test use cases with fakes/spies and verify wiring at the composition root boundary.
- State the limits: DI does not automatically create transactions, authorization, thread safety, or handle resource lifecycles.

## 2. The Problem When Business Logic Is Tightly Coupled to Technology

Suppose we need to process equipment repair requests. When a user submits a ticket ID, asset ID, and contact address, the application must validate the input, persist the ticket, and request a confirmation notification.

An initial implementation might pack everything into one class:

```java
// Anti-pattern sketch; JdbcTicketStore and SmtpClient are hypothetical APIs.
final class TicketService {
    String submit(String ticketId, String assetId, String email) {
        if (ticketId == null || ticketId.isBlank()) {
            throw new IllegalArgumentException("ticket ID is required");
        }

        JdbcTicketStore store = new JdbcTicketStore(
                System.getenv("DB_URL"));
        store.insert(ticketId, assetId, email);

        SmtpClient smtp = new SmtpClient(
                System.getenv("SMTP_HOST"));
        smtp.send(email, "Ticket created: " + ticketId);
        return ticketId;
    }
}
```

This is **architectural illustrative code**, not a standalone compilable program. Key issues:

1. **Business logic knows specific technologies:** the service must import JDBC and SMTP classes and read environment variable names.
2. **Adapters cannot be swapped independently:** storing in memory for unit tests requires editing or hijacking dependency creation.
3. **Unclear lifecycle:** if a client opens sockets, who is responsible for closing and reusing them?
4. **Hard-to-control failure paths:** saving successfully followed by an SMTP failure can make the caller receive an error while the ticket still persists.
5. **Multiple entry points easily duplicate logic:** adding an HTTP controller and a message consumer later may invoke divergent flows or duplicate validation/policy rules.

**The goal is not to ban every `new` inside the core.** Creating a `Ticket` value object to represent domain data is normal. What needs separation is deciding *which database to use*, *how SMTP is initialized*, *what transport receives requests*, and *who owns resources*.

## 3. Building Blocks of Ports and Adapters

| Component | Responsibility | Example in the repair-ticket system |
| --- | --- | --- |
| **Domain / business core** | Data, invariants, infrastructure-free rules | `Ticket` and input validity checks |
| **Application service / use case** | Orchestrates a use case; invokes needed ports | `SubmitTicketService` |
| **Inbound / input port** | Contract describing capabilities the application offers to callers | `SubmitTicketUseCase.submit(command)` |
| **Inbound / driving / primary adapter** | Receives external data and translates it into inbound port calls | CLI, HTTP controller, message consumer |
| **Outbound / output port** | Contract for capabilities the core requires from outside | `TicketRepository`, `NotificationSender` |
| **Outbound / driven / secondary adapter** | Implements an outbound port using specific technology | JDBC repository, in-memory repository, SMTP adapter |
| **Composition root** | Selects, creates, and wires adapters with use cases; manages config and lifecycle | `Main.compose(...)` |

The terms *primary/secondary* refer to **the direction of interaction control**, not that secondary adapters are less important. One port can have multiple adapters, and one adapter can serve multiple ports if the design calls for it.

**“Hexagonal” is an architectural metaphor**, not a requirement to have exactly six ports or six adapters. The number of ports should reflect meaningful interactions, not the number of sides in a polygon.

### 3.1. Inbound Port: What Capabilities Does the Application Offer?

An inbound port describes the actions an application consumer is allowed to request:

```java
interface SubmitTicketUseCase {
    String submit(SubmitTicketCommand command);
}
```

This contract mentions no HTTP status codes, request headers, `Scanner`, or message broker syntax. Both an HTTP controller and a CLI can **translate input into `SubmitTicketCommand`** and call the same inbound port.

Not every application needs a separate interface per use case. If there is only a simple call site and no need to split contracts across modules, an application service with clear public methods can itself act as the inbound port. In this lesson, we use an interface to make the boundary visually explicit.

### 3.2. Outbound Port: What Capabilities Does the Core Need?

The core needs to save tickets and request confirmation delivery:

```java
interface TicketRepository {
    void saveNew(Ticket ticket);
}

interface NotificationSender {
    void requestConfirmation(String email, String ticketId);
}
```

These contracts are written in **the language and data types of the use case**, not `java.sql.Connection`, `ResultSet`, SMTP sessions, or SDK-specific types. They describe what the core needs; adapters translate those calls into SQL, API requests, or appropriate actions.

This is a central part of the **Dependency Inversion Principle**: business-side classes depend on abstractions tailored to their needs; infrastructure implementations depend on those contracts rather than business logic depending directly on technology.

### 3.3. An Adapter Is Not a “Second Business Core”

Adapters translate and bridge:

- An HTTP adapter reads the request, maps it to a command, calls the use case, and maps the result to an HTTP response.
- A JDBC adapter converts `saveNew(ticket)` into database write commands.
- An email adapter converts `requestConfirmation(...)` into the appropriate send command.

**Shared business rules**—such as when a ticket may be created, whether an ID is valid, or which state transitions are allowed—should not be duplicated separately in controllers and repositories. Conversely, **transport-level checks** like valid JSON or HTTP token verification belong at the corresponding adapter boundary. Both kinds of validation can coexist while serving different purposes.

## 4. Call Direction and Dependency Direction Are Two Different Things

At **runtime**, an operation typically flows as follows:

```text
User / external system
  -> Inbound adapter (CLI, HTTP, consumer)
  -> Inbound port / application service
  -> Domain rules
  -> Outbound port (repository, notification)
  -> Outbound adapter
  -> Database or external service
```

Yet when inspecting **source-code dependencies**, the crucial directions are:

- Inbound adapters know the **inbound port** (or core use case).
- The application service knows the **domain** and **outbound ports**.
- Outbound adapters know the **outbound ports** in order to implement them.
- The **composition root** knows both ports and concrete adapters to perform wiring.
- The core **does not need to import** JDBC, SMTP, web frameworks, or container APIs.

```mermaid
flowchart LR
    CLI["CLI adapter<br/>inbound"]
    HTTP["HTTP adapter<br/>inbound"]
    Input["SubmitTicketUseCase<br/>inbound port"]
    Core["SubmitTicketService<br/>use case"]
    Domain["Ticket<br/>domain"]
    RepoPort["TicketRepository<br/>outbound port"]
    NotifyPort["NotificationSender<br/>outbound port"]
    Memory["InMemoryTicketRepository<br/>outbound adapter"]
    Jdbc["JdbcTicketRepository<br/>outbound adapter"]
    Console["ConsoleNotificationAdapter<br/>outbound adapter"]

    CLI -->|"calls"| Input
    HTTP -->|"calls"| Input
    Core -.->|"implements"| Input
    Core --> Domain
    Core --> RepoPort
    Core --> NotifyPort
    Memory -.->|"implements"| RepoPort
    Jdbc -.->|"implements"| RepoPort
    Console -.->|"implements"| NotifyPort
```

The diagram shows **primary source-code relationships and port calls**, not every runtime object wire. The composition root sits outside the core and can pick `InMemoryTicketRepository` or `JdbcTicketRepository` for the same `TicketRepository`.

**A common misconception:** just because a use case *calls* a repository method at runtime does not mean the use case has to import `JdbcTicketRepository`. Source-code dependencies can point toward an abstraction, while at runtime the call dispatches to the concrete implementation via Java polymorphism.

## 5. How Do DI, DIP, and Ports and Adapters Differ?

These concepts reinforce one another but are not synonymous:

| Concept | Core question | Role in this lesson |
| --- | --- | --- |
| **Ports and Adapters** | Along what boundaries do we separate the core from interaction/infrastructure mechanisms? | Separates inbound/outbound ports, inbound/outbound adapters, and core |
| **Dependency Inversion Principle (DIP)** | Does core source code depend on details or abstractions? | `SubmitTicketService` depends on `TicketRepository`, not JDBC |
| **Dependency Injection (DI)** | Who creates and provides collaborators to the consumer? | Root calls `new SubmitTicketService(repository, sender)` |
| **Inversion of Control (IoC)** | How is creation/wiring and invocation control inverted toward an outer host/framework? | Core does not look up adapters; inbound adapters trigger use cases |

A program can use DI and still **lack a good Ports and Adapters boundary** if the service takes `JdbcTicketRepository` and `SmtpClient` directly in its constructor. It is *injected*, yet still coupled to technology details.

Conversely, a system with interfaces that “look like ports” where the service still calls `GlobalContainer.get(...)` or `new`s adapters internally does not achieve clean substitutability and isolated testing.

**An interface name alone does not prove good design.** A port should reflect a stable need with documented behavior and error semantics, not a mechanical copy of an external SDK.

## 6. Designing the Use Case from the Business Problem

For creating an equipment repair ticket, we identify:

**Meaningful inputs:** ticket ID, asset ID, contact address.

**Minimum invariants in the example:** fields must not be `null` or blank whitespace. This is simple validation for demonstration; a real system needs identifier formatting, authorization checks, user/tenant isolation, and proper email validation.

**Order of outbound port usage:**

1. Construct a valid `Ticket`.
2. Ask the repository to save the new ticket.
3. Request sending a confirmation notification.
4. Return the ticket ID to the caller.

The use case coordinates **when** to use the repository and sender. The composition root decides **which concrete repository and sender** are provided.

### 6.1. Failure Contracts Must Be Designed Alongside Success Contracts

`TicketRepository.saveNew(...)` needs clear semantics: if an ID already exists, does it refuse to overwrite or throw an exception? Does the adapter return after durable persistence or merely enqueue a write? Does `NotificationSender.requestConfirmation(...)` mean the message was actually delivered or only that a delivery request was handed to another system?

In this self-contained example:

- The fake repository **rejects duplicate IDs** with `IllegalArgumentException`.
- The console notification adapter only **prints a line**; that is no proof a real email reached anyone.
- If `saveNew` throws, the use case **does not invoke the sender**.
- If the sender fails after saving succeeds, persisted data **is not automatically rolled back**.

These are illustrative choices. In production, define failure semantics, transactions, idempotency, and consistency strategies explicitly.

## 7. Complete Plain-Java Program: Ports, Adapters, and Composition Root

To make running easy, all classes live in **a single `Main.java` file**. In real applications, these components can sit in separate packages/modules; section 9 gives a reference layout.

The example uses **JDK 11 or later**, with no DI container, database connection, or real email sending.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class Main {
    // INBOUND PORT DATA: contains no HTTP/CLI-specific APIs.
    static final class SubmitTicketCommand {
        final String ticketId;
        final String assetId;
        final String contactEmail;

        SubmitTicketCommand(
                String ticketId,
                String assetId,
                String contactEmail) {
            this.ticketId = ticketId;
            this.assetId = assetId;
            this.contactEmail = contactEmail;
        }
    }

    // DOMAIN: enforces valid invariants before invoking outbound ports.
    static final class Ticket {
        final String id;
        final String assetId;
        final String contactEmail;

        Ticket(SubmitTicketCommand command) {
            Objects.requireNonNull(command, "command");
            if (command.ticketId == null || command.ticketId.isBlank()
                    || command.assetId == null || command.assetId.isBlank()
                    || command.contactEmail == null
                    || command.contactEmail.isBlank()) {
                throw new IllegalArgumentException(
                        "ticket ID, asset ID and email are required");
            }
            this.id = command.ticketId;
            this.assetId = command.assetId;
            this.contactEmail = command.contactEmail;
        }
    }

    // INBOUND PORT: use case exposed by the application.
    interface SubmitTicketUseCase {
        String submit(SubmitTicketCommand command);
    }

    // OUTBOUND PORTS: capabilities the core requires.
    interface TicketRepository {
        void saveNew(Ticket ticket);
    }

    interface NotificationSender {
        void requestConfirmation(String email, String ticketId);
    }

    // APPLICATION SERVICE: knows only domain and ports.
    static final class SubmitTicketService
            implements SubmitTicketUseCase {
        private final TicketRepository tickets;
        private final NotificationSender notifications;

        SubmitTicketService(
                TicketRepository tickets,
                NotificationSender notifications) {
            this.tickets = Objects.requireNonNull(tickets, "tickets");
            this.notifications =
                    Objects.requireNonNull(notifications, "notifications");
        }

        @Override
        public String submit(SubmitTicketCommand command) {
            Ticket ticket = new Ticket(command);
            tickets.saveNew(ticket);
            notifications.requestConfirmation(
                    ticket.contactEmail, ticket.id);
            return ticket.id;
        }
    }

    // OUTBOUND ADAPTER #1: in-memory fake repository.
    static final class InMemoryTicketRepository
            implements TicketRepository {
        private final Map<String, Ticket> records = new LinkedHashMap<>();

        @Override
        public void saveNew(Ticket ticket) {
            Objects.requireNonNull(ticket, "ticket");
            if (records.putIfAbsent(ticket.id, ticket) != null) {
                throw new IllegalArgumentException(
                        "duplicate ticket ID: " + ticket.id);
            }
        }

        Optional<Ticket> find(String ticketId) {
            return Optional.ofNullable(records.get(ticketId));
        }

        int count() {
            return records.size();
        }
    }

    // OUTBOUND ADAPTER #2: simply prints confirmation requests.
    static final class ConsoleNotificationAdapter
            implements NotificationSender {
        @Override
        public void requestConfirmation(String email, String ticketId) {
            System.out.println("Notification requested: "
                    + email + " for " + ticketId);
        }
    }

    // ANOTHER OUTBOUND ADAPTER: intentionally drops side effect in demo mode.
    static final class SilentNotificationAdapter
            implements NotificationSender {
        @Override
        public void requestConfirmation(String email, String ticketId) {
            // Demo mode; never use as a silent production default.
        }
    }

    // SPY for unit tests: records outbound port calls.
    static final class RecordingNotificationAdapter
            implements NotificationSender {
        final List<String> calls = new ArrayList<>();

        @Override
        public void requestConfirmation(String email, String ticketId) {
            calls.add(email + ":" + ticketId);
        }
    }

    // INBOUND ADAPTER: parses CLI arguments and invokes the inbound port.
    static final class CommandLineTicketAdapter {
        private final SubmitTicketUseCase useCase;

        CommandLineTicketAdapter(SubmitTicketUseCase useCase) {
            this.useCase = Objects.requireNonNull(useCase, "useCase");
        }

        void handle(String[] arguments) {
            if (arguments.length != 3) {
                throw new IllegalArgumentException(
                        "Usage: java Main [--silent] "
                        + "<ticket-id> <asset-id> <email>");
            }
            SubmitTicketCommand command = new SubmitTicketCommand(
                    arguments[0], arguments[1], arguments[2]);
            String createdId = useCase.submit(command);
            System.out.println("Submitted ticket: " + createdId);
        }
    }

    static final class Application {
        final CommandLineTicketAdapter cli;
        final InMemoryTicketRepository repository;

        Application(
                CommandLineTicketAdapter cli,
                InMemoryTicketRepository repository) {
            this.cli = Objects.requireNonNull(cli, "cli");
            this.repository = Objects.requireNonNull(
                    repository, "repository");
        }
    }

    // COMPOSITION ROOT: knows implementations and wires the graph.
    static Application compose(boolean silent) {
        InMemoryTicketRepository repository =
                new InMemoryTicketRepository();
        NotificationSender sender = silent
                ? new SilentNotificationAdapter()
                : new ConsoleNotificationAdapter();

        SubmitTicketUseCase useCase =
                new SubmitTicketService(repository, sender);
        CommandLineTicketAdapter cli =
                new CommandLineTicketAdapter(useCase);
        return new Application(cli, repository);
    }

    // PLAIN JAVA UNIT TESTS: no CLI or database startup needed.
    static void runChecks() {
        InMemoryTicketRepository fake =
                new InMemoryTicketRepository();
        RecordingNotificationAdapter spy =
                new RecordingNotificationAdapter();
        SubmitTicketUseCase sut = new SubmitTicketService(fake, spy);

        // Happy path: persists and requests notification with right data.
        String createdId = sut.submit(new SubmitTicketCommand(
                "TEST-1", "LAPTOP-2", "test@example.test"));
        if (!"TEST-1".equals(createdId)
                || fake.find("TEST-1").isEmpty()
                || !spy.calls.equals(
                        List.of("test@example.test:TEST-1"))) {
            throw new AssertionError("wrong successful behavior");
        }

        // Invalid input rejected before invoking outbound ports.
        boolean invalidRejected = false;
        try {
            sut.submit(new SubmitTicketCommand(
                    "TEST-BAD", " ", "test@example.test"));
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        if (!invalidRejected
                || fake.count() != 1
                || spy.calls.size() != 1) {
            throw new AssertionError("invalid input reached adapters");
        }

        // Failing repository: service must not call notification sender.
        TicketRepository failingRepository = ticket -> {
            throw new IllegalStateException("storage unavailable");
        };
        RecordingNotificationAdapter afterFailure =
                new RecordingNotificationAdapter();
        SubmitTicketUseCase failingSut = new SubmitTicketService(
                failingRepository, afterFailure);
        boolean saveFailed = false;
        try {
            failingSut.submit(new SubmitTicketCommand(
                    "TEST-2", "LAPTOP-3", "second@example.test"));
        } catch (IllegalStateException expected) {
            saveFailed = true;
        }
        if (!saveFailed || !afterFailure.calls.isEmpty()) {
            throw new AssertionError("notified after save failure");
        }
    }

    public static void main(String[] args) {
        // Bootstrap configuration; keep --silent flag out of the use case.
        boolean silent = args.length > 0
                && "--silent".equals(args[0]);
        String[] ticketArgs = silent
                ? Arrays.copyOfRange(args, 1, args.length)
                : args;

        if (ticketArgs.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: java Main [--silent] "
                    + "<ticket-id> <asset-id> <email>");
        }

        Application app = compose(silent);
        app.cli.handle(ticketArgs);
        runChecks();
        System.out.println("Plain Java checks: PASS");
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main T-100 A-25 learner@example.test
```

Expected output:

```text
Notification requested: learner@example.test for T-100
Submitted ticket: T-100
Plain Java checks: PASS
```

Switch to a different notification adapter without editing the use case:

```bash
java Main --silent T-100 A-25 learner@example.test
```

Output:

```text
Submitted ticket: T-100
Plain Java checks: PASS
```

**Note:** `--silent` is strictly a **demo option** to observe adapter substitution. In an application with mandatory notification obligations, a no-op adapter must never become a default or silent fallback. In-memory storage is also **non-durable** across runs and not safe under concurrent threads.

### 7.1. Tracing a Request Through the Ports

1. `main()` reads the bootstrap flag (`--silent`) and calls `compose(...)`.
2. The root creates an `InMemoryTicketRepository` and selects a `NotificationSender` implementation.
3. The root constructs `SubmitTicketService(repository, sender)` and injects it into `CommandLineTicketAdapter` as `SubmitTicketUseCase`.
4. The CLI adapter converts the three arguments into `SubmitTicketCommand` and calls `useCase.submit(command)`.
5. The service builds `Ticket` and checks business invariants; then it uses `TicketRepository.saveNew(...)` and `NotificationSender.requestConfirmation(...)`.
6. Outbound adapters perform persistence/logging per contract. The use case contains no `if (silent)`, `System.getenv()`, or concrete adapter names.

The exact same path works if you replace the CLI adapter with an HTTP controller: the HTTP adapter only builds the corresponding command and calls the inbound port. **The use case never needs to know endpoints, JSON, HTTP statuses, or framework annotations.**

### 7.2. Testing Without Spinning Up Inbound Adapters

`runChecks()` never instantiates `CommandLineTicketAdapter`. It directly creates:

- A **fake** `InMemoryTicketRepository` to verify whether the ticket was saved.
- A **spy** `RecordingNotificationAdapter` to record notification requests.
- A **failing stub** `failingRepository` to verify behavior when saving fails.

Because the SUT is `SubmitTicketService` supplied with outbound ports via constructor, unit tests can exercise business logic **without a CLI, HTTP server, or database**. This does not replace testing production adapters/graphs, but it shrinks the scope needed to pinpoint business logic bugs.

### 7.3. Intentional Boundaries of the Example

The program uses minimal validation and in-memory adapters, running synchronously in a single process. `NotificationSender.requestConfirmation(...)` is a **request to produce a notification**, not a guarantee that an email was sent or received. If sending fails after saving, the example has no automatic rollback or recovery mechanism.

That is a **transactional and reliability boundary**, not a flaw fixable merely by adding another port. Real systems must define ticket states, idempotency, retries, an outbox, or compensation mechanisms as required.

## 8. Where Should Ports Live to Preserve Dependency Direction?

One reference layout when splitting the nested classes into separate Java files:

```text
src/main/java/example/tickets/
  domain/
    Ticket.java
  application/
    SubmitTicketCommand.java
    SubmitTicketUseCase.java
    SubmitTicketService.java
    TicketRepository.java
    NotificationSender.java
  adapters/
    in/
      cli/
        CommandLineTicketAdapter.java
      http/
        HttpTicketController.java
    out/
      persistence/
        InMemoryTicketRepository.java
        JdbcTicketRepository.java
      notification/
        ConsoleNotificationAdapter.java
        SmtpNotificationAdapter.java
  bootstrap/
    Main.java
    Application.java
```

This is **not a mandatory structure**. A small project can use fewer packages; a large application may use separate Java modules or Gradle subprojects to enforce dependency direction.

**Principles worth keeping over folder names:**

- `domain` does not depend on infrastructure or request transport protocols.
- `application` may depend on `domain` and the contracts it owns, but never imports controllers, JDBC, or SMTP implementations.
- `adapters.in` depends on inbound ports and relevant request/response types; it does not decide business policies itself.
- `adapters.out` implements outbound ports and may import specific SDKs/frameworks.
- `bootstrap` knows concrete implementations and decides the assembled graph.

An interface named `TicketRepository` placed in package `application` that returns a JDBC `ResultSet` **still leaks infrastructure details into the core**. File placement cannot rescue a poorly abstracted contract.

### 8.1. Do Ports Always Have to Live in Domain?

No. Place ports in **the layer that owns the need**:

- Contracts truly belonging to domain concepts can live in domain.
- Repository or notification ports serving only use-case orchestration can live in application.
- Inbound ports are defined as application use-case APIs.

What matters is **dependency direction** and **contract stability**. Do not move every adapter-specific API into domain just to satisfy a directory diagram.

### 8.2. Can Adapters Call Domain Directly?

In some interactions, adapters use domain value objects; that is not automatically wrong. However, inbound adapters should not **stitch together multiple business rules** themselves instead of going through the defined use case. If a controller bypasses `SubmitTicketUseCase` to call repository, notification, and mutate ticket state directly, different entry points will quickly diverge in policy.

## 9. Design Ports Around Need Instead of Copying Infrastructure

A poor “port” might look like:

```java
// Counter-example showing wrong direction: core contract leaks JDBC.
interface TicketStorePort {
    java.sql.ResultSet executeQuery(String sql) throws java.sql.SQLException;
}
```

To use this port, the application service must still understand SQL, cursors, checked exceptions, and closing result sets. Simply putting “Port” in the name does not remove the technology coupling.

A more business-meaningful port:

```java
interface TicketRepository {
    void saveNew(Ticket ticket);
}
```

The JDBC adapter translates this call into SQL and manages mapping, connections, and transactions according to the application's contract. This model also enables writing a fake repository for unit tests.

### 9.1. Do Not Bloat an Interface for Every Hypothetical Future Feature

A repository with dozens of unrelated methods forces consumers into broad coupling. Design contracts around **current actual needs**: save a new ticket, look up by ID, or update status if the use case truly requires it.

You do not necessarily need one interface per method, yet avoid a “universal gateway” mixing HTTP, email, data queries, caching, and unrelated policies in one object. That is an issue of **Interface Segregation** and cohesion, not solved by injecting a bigger object.

### 9.2. Ports Must Also Specify Failures

For instance, `saveNew(ticket)` must clarify duplicate ID handling, storage errors, and durability. If adapter A rejects duplicate IDs, adapter B silently overwrites, and adapter C merely buffers in a non-durable queue, they are **not behaviorally interchangeable** even though they implement the same interface.

Contracts around exceptions, return types, side effects, retry/idempotency, and execution order matter just as much as method signatures. That is why **contract tests** are essential when multiple outbound adapters exist.

## 10. How Do Inbound Adapters Differ from Outbound Adapters?

| Aspect | Inbound adapter | Outbound adapter |
| --- | --- | --- |
| Interaction direction | Outside **triggers** application functionality | Core **requests** capability from outside |
| Related contract | Calls inbound port | Implements outbound port |
| Examples | CLI, REST controller, message listener, scheduled job | JDBC repository, HTTP client, mail sender, file store |
| Primary translation | External request/event → use-case command/query | Use-case call → infrastructure protocol/resource |
| Common mistake | Controller holds business logic or calls DB directly | Adapter leaks JDBC/SDK details back into core |
| Suitable tests | Protocol mapping/validation and right use-case invocation | Contract, integration, I/O errors, transactions, cleanup |

**A single component can appear on both sides in different interactions.** For instance, a message-broker adapter may consume an event to trigger a use case (inbound adapter) while publishing another event on behalf of another use case (outbound adapter). Classify by **the role in each interaction**, not by technology name.

### 10.1. HTTP Controller Calling an Application Service

Hypothetical controller sketch:

```java
// Conceptual code; HttpRequest/HttpResponse are not standard Java APIs.
final class HttpTicketController {
    private final SubmitTicketUseCase useCase;

    HttpTicketController(SubmitTicketUseCase useCase) {
        this.useCase = useCase;
    }

    HttpResponse post(HttpRequest request) {
        SubmitTicketCommand command = new SubmitTicketCommand(
                request.ticketId(),
                request.assetId(),
                request.contactEmail());
        String id = useCase.submit(command);
        return HttpResponse.created(id);
    }
}
```

The HTTP adapter can also authenticate requests, parse JSON, handle error states, and return status codes. Yet business formulas, persistence rules, and notifications still belong to the use case or domain. This snippet is an **architectural sketch**, not a runnable HTTP program.

## 11. Swapping Adapters at the Composition Root

When multiple adapters exist for the same port, the root decides the choice:

```java
// Sketch code: JDBC connection details and adapter classes are assumed.
TicketRepository repository = mode.equals("production")
        ? new JdbcTicketRepository(dataSource)
        : new InMemoryTicketRepository();

NotificationSender sender = new SmtpNotificationAdapter(smtpClient);
SubmitTicketUseCase useCase =
        new SubmitTicketService(repository, sender);
```

However, **never fall back automatically to an in-memory repository if production database configuration is invalid or unreachable**. Defaults and fallbacks must have explicit policies; for critical data, **failing fast** is safer than an adapter that drops durability.

The composition root is also responsible for:

- Reading **typed configuration** and rejecting invalid values.
- Creating and sharing only instances with compatible scopes.
- Retaining **ownership** of long-lived connection pools, clients, or listeners.
- Starting side-effecting activities **after the graph is ready**, then closing them in proper order.
- Ensuring request-scoped dependencies are never injected into application-scoped objects that will hold them beyond their lifetime.

A **DI container** can automate wiring, bindings, and scopes. However, a DI container cannot replace deciding what behavior a port specifies, which adapter is safe in the current environment, or who owns transactions.

## 12. Lifecycle, Transactions, and Consistency Across Adapters

Ports and Adapters separates infrastructure details, yet **it does not make operational concerns disappear**.

### 12.1. Which Objects Can Be Shared?

A thread-safe HTTP client, connection pool, or repository adapter can be shared by the root. Yet a transaction, request context, or borrowed pool connection is typically valid only within **one unit of work**.

If an application-shared `SubmitTicketService` stores request A's `RequestSession` in a field, it creates a **captive dependency**. Typical fixes are injecting a properly contracted factory/provider, passing request data per method call, or creating short-lived subgraphs per request.

### 12.2. Who Closes Resources?

Typically:

- The root/host creates and closes shared pools/clients on shutdown.
- A handler or unit-of-work boundary creates and closes per-request/task leases, streams, and transactions.
- The JDBC adapter manages borrowing/returning connections per the real pool API; use cases should never call `Connection.close()` directly.
- Event-listener adapters need explicit `start()/close()` control to avoid processing events while constructors are still running.

A port expressing data persistence **does not necessarily need to extend `AutoCloseable`**. Usually adapters or resource owners manage lifecycles at the appropriate layer.

### 12.3. What If Saving Succeeds but Notification Fails?

Suppose `tickets.saveNew(ticket)` succeeds, and then `notifications.requestConfirmation(...)` throws an exception. Calling two interfaces from a use case does not create a transaction spanning both systems.

Practical strategies may include:

1. **Persisting a notification-pending status** alongside the ticket and processing delivery asynchronously.
2. **Transactional outbox** when the database supports writing the ticket and an outbox record in the same transaction.
3. **Idempotent retries**, deduplication keys, and contract-defined duplicate handling.
4. **Accepting intermediate states** with monitoring and recovery tooling.

The choice depends on business requirements and infrastructure. Never assume that merely returning from an adapter guarantees the external system processed the action exactly once.

## 13. Testing Along the Boundaries

You can layer tests without booting everything for every test:

| Test level | What it proves | Suggested approach |
| --- | --- | --- |
| **Domain tests** | Invariants and policies of `Ticket` | Construct valid/invalid data in plain Java |
| **Use-case unit tests** | Saves before notifying; invalid input skips adapters; save error prevents notifying | Fake repository, spy sender, failing stub |
| **Inbound adapter tests** | CLI/HTTP maps data correctly; errors translate to protocol outputs | Fake `SubmitTicketUseCase` or recording stub |
| **Outbound contract tests** | Repositories honor duplicate-ID rules, error semantics, and required fields | Run shared test suite against each adapter |
| **Outbound integration tests** | JDBC mapping, schema, transactions, SMTP/HTTP, timeouts | Real adapter in controlled environment |
| **Composition/wiring tests** | Root selects expected adapters, satisfies dependencies, scopes, and shutdown | Boot environment-specific graph |
| **End-to-end tests** | A full path across real boundaries meets requirements | Run integrated system with appropriate infrastructure |

In section 7, `runChecks()` illustrates use-case unit tests:

- Fake repository verifies the ticket was saved.
- Spy sender verifies notification arguments.
- A command with a blank asset ID is rejected before calling outbound ports.
- A failing fake repository confirms the sender is not called after a save failure.

It **does not prove** the CLI parser handles every edge case, that real SMTP/JDBC works, that distributed transactions are sound, or that components close safely under multithreading. Choose additional tests based on real risks.

### 13.1. Contract Tests Help When Swapping Adapters

Suppose both `InMemoryTicketRepository` and `JdbcTicketRepository` implement `TicketRepository`. A shared suite should verify:

1. `saveNew(ticket)` works per contract for new tickets.
2. Duplicate IDs are handled as specified, **never silently overwriting** if forbidden by contract.
3. Persisted records retain all required fields without altering formats or tenants.
4. On infrastructure failure, the adapter raises an error the application service can handle per policy.

For JDBC, real database tests are still needed to prove unique constraints and transactions; an in-memory fake only simulates part of that behavior.

## 14. Common Misconceptions and Anti-Patterns

| Misconception / practice | Issue | Corrective direction |
| --- | --- | --- |
| “DI automatically gives you Hexagonal Architecture” | Constructor injection can still inject JDBC/SDK classes directly | Design ports around core needs; implement adapters outside |
| “Every interface is a good port” | Interface may merely mirror a framework API or lack a contract | Name and define behavior by use case; verify dependency direction |
| “Hexagonal requires exactly six ports” | Confuses the visual hexagon with a technical rule | Create ports matching real interactions |
| Use case calls `System.getenv()` to pick adapters | Scatters wiring and hinders testing | Root reads config, constructs, and injects implementations |
| Controller calls the database directly and computes policy | Each inbound adapter diverges in logic | Route through shared inbound ports/use cases |
| Port returns `ResultSet` or SDK types | Leaks infrastructure into core via contracts | Use domain or application types |
| Adapter silently swallows errors or fakes success | Violates contract, fools business logic into thinking work succeeded | Document errors and valid fallbacks |
| Business layer defines interfaces for every tiny helper | Excess abstraction without useful boundaries | Introduce abstractions only for clear needs/contracts |
| Repository adapter holds all business rules | Rules get duplicated or tied to the database | Put policies in domain/application layers |
| In-memory fake used silently in production | Non-durable, risks data loss | Configure selection transparently; fail fast in production |
| Singleton retains transaction/request context | Captive dependency, use-after-close bugs | Factory/parameter/request-scoped graph, clear ownership |
| Assuming save + notification are automatically atomic | Failure of one adapter leaves partial state | Design proper transactions, outbox, or idempotency |

### 14.1. You Do Not Need an Interface for Every Class

`SubmitTicketService` has only one implementation in this example, yet the inbound port `SubmitTicketUseCase` lets inbound adapters depend on a clear contract. In a small system where that extra interface brings no concrete benefit, adapters can call public methods on the application service while still keeping infrastructure boundaries intact.

By contrast, outbound ports are especially valuable because they shield the core from database, email, queue, or external API details. **Substitutability needs and contract stability matter more than interface count.**

### 14.2. Does an “Adapter” Always Have to Be a Class?

No. An adapter can be a class, a group of classes, a lambda, a factory, or a module bridging protocols. In plain Java, a lambda:

```java
NotificationSender sender =
        (email, id) -> System.out.println("Requested for " + id);
```

is already a valid outbound port implementation for a small example. Once an adapter involves configuration, retries, circuit breakers, resources, or complex mapping, a dedicated class is usually clearer and easier to test.

## 15. Step-by-Step Workflow for Combining Ports and Adapters with Manual DI

A practical sequence when decoupling a tightly coupled application:

1. **Isolate a real use case.** E.g., creating a repair ticket; identify inputs, outputs, and required side effects.
2. **Write clear business rules.** What data is valid, what operations are permitted, what errors must be raised?
3. **Design the inbound port.** Describe the capabilities CLI/HTTP/message adapters may request.
4. **Design outbound ports from core needs.** Instead of picking a database first and copying its API, ask what the use case needs to save or read.
5. **Write the service depending on ports via constructor.** Check required dependencies and never instantiate adapters inside the service.
6. **Build simple plain-Java adapters.** An in-memory repository and recording sender are easy to inspect at the start.
7. **Write the composition root.** Select, instantiate, and wire the graph; separate startup configuration from per-request data.
8. **Create inbound adapters.** Translate CLI/HTTP inputs into commands/use-case calls, and map results or errors back to protocol outputs.
9. **Test boundaries independently.** Domain/use-case unit tests, adapter contract tests, plus wiring and integration tests as needed.
10. **Introduce real adapters in a controlled way.** Define transactions, timeouts, retries, scope, readiness, cleanup, and safe logging.

Following this order puts **DI to work as an assembly mechanism**, instead of treating annotations as the goal of architecture.

## 16. Extended Practice Exercises

### Exercise A: Add an HTTP Adapter Without Editing the Core

Prompt: the system needs to accept `POST /tickets` in addition to the CLI.

Task: identify which JSON fields the controller maps into `SubmitTicketCommand`, which contract the controller calls, and whether the application service needs to import HTTP request/response types.

**Hint:** The controller parses/validates protocol input, builds the command, and calls `SubmitTicketUseCase`. The application service does not need to know HTTP. Define error-to-status mapping and security checks at the boundary.

### Exercise B: Replace the In-Memory Repository with JDBC

Prompt: create `JdbcTicketRepository implements TicketRepository`.

Task: identify which classes must know `DataSource`, who owns the connection pool, whether the use case must change, and what extra tests are needed.

**Hint:** The JDBC adapter and root know `DataSource`; the application service still calls `saveNew(ticket)`. Test duplicate ID constraints, mapping, transactions, connection cleanup, and I/O errors with integration/contract tests.

### Exercise C: Handle Notification Failure After Saving

Prompt: the ticket was persisted, but sending confirmation failed. Should we catch the exception and claim the ticket was “not saved”?

**Hint:** Never misreport state that already took effect. Define the outcome and consistency policy: record a pending delivery request for retry, use a transactional outbox, or mark a notification-pending status. DI does not automatically roll back side effects.

### Exercise D: Control Scope

Prompt: a shared `SubmitTicketService` receives request A's `RequestTransaction` in its constructor and reuses it on request B.

**Hint:** This is a captive-dependency risk. Create transactions inside the request handler or via a factory matching the right lifetime, or instantiate a short-lived subgraph per request. Never extend a transaction just so a singleton can hold it.

## 17. Self-Check

**Scenario 1.** An HTTP controller receives a request, parses JSON, and directly calls `JdbcTicketRepository` and `SmtpClient`. The existing use case is only called by the CLI. What is the architectural issue?

**Hint:** The HTTP adapter bypasses the inbound port/use case, making it easy to duplicate and diverge business rules across entry points. Have the controller translate inputs and call `SubmitTicketUseCase`.

**Scenario 2.** `TicketRepository` has a method returning `java.sql.ResultSet`. Even though it sits in the `application` package, has this port cleanly decoupled the core from JDBC?

**Hint:** No. The port leaks technology through its return type. Return/accept domain or appropriate DTO types and let the adapter translate.

**Scenario 3.** The composition root calls `new SubmitTicketService(new JdbcTicketRepository(...), sender)`. Is this constructor injection? Does the service necessarily know about JDBC?

**Hint:** Yes, provided the service accepts `TicketRepository` through its constructor. The root knows the JDBC implementation, while the service does not import JDBC classes. That is the critical boundary.

**Scenario 4.** Unit tests pass `InMemoryTicketRepository` and `RecordingNotificationAdapter` into the service without starting an HTTP server or SMTP. Are they properly testing the use case?

**Hint:** Yes, provided they check the service's behavior and outbound port contracts. They do not yet verify real wiring or real adapters; add risk-appropriate tests for those.

**Scenario 5.** Two notification adapters exist: one prints to the console and one actually sends email. Should production silently fall back to console printing if SMTP loses connectivity?

**Hint:** No, unless the product explicitly defines that fallback policy and users understand what it means. Printing to the console is not equivalent to sending email; silent fallbacks can violate contracts.

**Scenario 6.** A team plans to create exactly six interfaces to “do Hexagonal properly.” Is that a reliable design criterion?

**Hint:** No. The six sides of a hexagon are merely illustrative. Ports should emerge from meaningful interactions and the core's needs.

**Scenario 7.** A `MessageConsumer` both receives events to invoke `SubmitTicketUseCase` and publishes events via another outbound port. Is it an inbound or outbound adapter?

**Hint:** It depends on **the role in each interaction**: receiving events and triggering the use case is an inbound adapter role; publishing events requested by the core is an outbound adapter role.

**Scenario 8.** The service saves successfully, and notification fails. If interfaces and constructor injection are used properly everywhere, is the consistency bug automatically solved?

**Hint:** No. DI and Ports and Adapters only clarify boundaries. You still need to design transactional policies, retries/outboxes, statuses, or compensation appropriately.

## 18. Key Takeaways

- **A port is a contract for communicating with the core; an adapter bridges that contract to a specific protocol or technology.**
- **Inbound ports** express capabilities the application exposes; **inbound adapters** trigger use cases. **Outbound ports** express capabilities the core needs; **outbound adapters** implement them.
- **Runtime call direction differs from source-code dependency direction.** An application service can invoke a repository through an interface without depending directly on JDBC.
- **DIP** directs dependencies toward abstractions; **DI** supplies collaborators from outside; **Ports and Adapters** organizes boundaries; the **composition root** wires the real graph.
- **Good contracts never leak SDK/framework types** and specify errors and substitutability clearly enough to test.
- **Plain Java is sufficient to practice the architecture** using constructor injection, fakes/spies, and a composition root before adopting a DI container.
- **No architecture automatically creates transactions, thread safety, or proper lifecycles.** Scope, ownership, side effects, and cleanup must still be designed and verified.

Whenever adding a new technology, ask: **“What capability does the core truly need, which port should express that need, which adapter handles the translation, and where will the composition root wire it?”** Answering these questions clearly keeps business logic independent of infrastructure and makes the system easier to change and test.
