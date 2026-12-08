# Criteria for Needing a Container and When Manual DI Is Enough

## 1. Choose Tools Based on the Wiring Problem, Not Framework Names

**Dependency Injection (DI)** is the technique of supplying dependencies to a consuming object from outside, via constructors, method parameters, or another suitable mechanism. **Inversion of Control (IoC)** is the broader idea of moving part of the decision-making and orchestration authority out of the consuming component. A **DI container** is a tool that assists with registering, creating, connecting, and sometimes managing object lifecycles.

These three concepts are related but not identical. **An application still has DI without using Spring, CDI, Guice, or any container:** a constructor receiving dependencies instantiated in `main()` is a valid example.

~~~java
// Plain Java: constructor injection and composition root.
PaymentGateway gateway = new SandboxPaymentGateway();
ReceiptSender receipts = new ConsoleReceiptSender();
CheckoutService checkout = new CheckoutService(gateway, receipts);
~~~

The snippet above only illustrates the relationship; the classes are defined in the application. The place containing instantiation and wiring statements near startup is called the **composition root**. It is responsible for selecting implementations, configuring dependencies, and defining who owns resources.

A container can reduce wiring effort as a system grows complex, yet it also adds registration mechanisms, multi-candidate resolution rules, scopes, lifecycle hooks, and framework conventions that the team must understand. Therefore, the right question is:

> **Is managing the object graph manually currently creating real costs and errors that a container can significantly reduce?**

This lesson belongs to the **DI Containers** chapter of the **DEPENDENCY_INJECTION** module. We will establish decision criteria from constructor injection, composition roots, scopes/lifecycles, and plain Java testing before examining what parts a container automates.

## 2. Two Ways to Wire the Same Object Graph

Picture a receipt-issuing feature:

- `ReceiptService` needs `MessageSender`, `AuditLog`, `ReceiptFormatter`, and `Clock`.
- `ConsoleSender` is an implementation of `MessageSender`.
- `FileAuditLog` writes to a file and must be closed when the application ends.
- `ReceiptFormatter` and `Clock` provide formatting and time.

~~~mermaid
flowchart TD
    Root["Composition root or DI container"]
    Service["ReceiptService"]
    Sender["ConsoleSender : MessageSender"]
    Audit["FileAuditLog : AuditLog"]
    Formatter["ReceiptFormatter"]
    Clock["Clock"]

    Root -->|"creates and wires"| Service
    Root -->|"creates"| Sender
    Root -->|"opens resource"| Audit
    Root -->|"creates"| Formatter
    Root -->|"selects"| Clock
    Service --> Sender
    Service --> Audit
    Service --> Formatter
    Service --> Clock
~~~

**With manual DI**, code in the composition root explicitly writes each creation and wiring step. **With a container**, we provide registrations, metadata, or factory methods; the container looks up and creates nodes according to contracts. In both approaches, `ReceiptService` can keep the **exact same constructor**.

| Design Decision | Manual DI | DI Container |
| --- | --- | --- |
| What the service needs | Constructor parameters | Still the service's constructor parameters / contract |
| Which implementation is chosen | `new` calls / factories / config in composition root | Component registrations, qualifiers, factory methods, or container config |
| Creation timing | Determined by startup/factory code | Determined by container initialization settings and scopes |
| Shared vs. new instance | Code manages instances and factories explicitly | Scopes or providers supported by the container |
| When resources are closed | `try-with-resources`, `close()`, lifecycle manager | Container hooks/lifecycles if registered properly |
| Catching misconfigurations | Checking and running the application's graph-building path | Container may report missing/duplicate/cycles at resolution; mechanism-dependent |
| Testing the service | Pass fakes/stubs in plain Java | **Can still** pass fakes/stubs without booting the container |

The primary difference is **how wiring is executed**, not the need to separate using dependencies from creating dependencies.

## 3. Runnable Example: Manual DI Is Enough for a Small Application

A CLI tool issuing receipts has a single notification method and one audit-logging resource. Its graph has just a few components, minimal configuration variants, and needs to close a file upon completion. We can manage it transparently in plain Java.

Save the entire snippet below as **`ManualDiDecisionDemo.java`** (Java 11 or higher):

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class ManualDiDecisionDemo {

    public interface MessageSender {
        void send(String destination, String text);
    }

    public interface AuditLog {
        void append(String event) throws IOException;
    }

    public static final class ConsoleSender implements MessageSender {
        @Override
        public void send(String destination, String text) {
            System.out.println("TO " + destination + ": " + text);
        }
    }

    public static final class FileAuditLog
            implements AuditLog, AutoCloseable {
        private final BufferedWriter writer;

        public FileAuditLog(Path file) throws IOException {
            this.writer = Files.newBufferedWriter(
                    Objects.requireNonNull(file, "file"),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND);
        }

        @Override
        public void append(String event) throws IOException {
            writer.write(event);
            writer.newLine();
            writer.flush();
        }

        @Override
        public void close() throws IOException {
            writer.close();
        }
    }

    // Pure, stable component: using a concrete class is also DI.
    public static final class ReceiptFormatter {
        public String format(String orderId, Instant issuedAt) {
            return "Biên nhận " + orderId + " lúc " + issuedAt;
        }
    }

    public static final class ReceiptService {
        private final MessageSender sender;
        private final AuditLog audit;
        private final ReceiptFormatter formatter;
        private final Clock clock;

        public ReceiptService(
                MessageSender sender,
                AuditLog audit,
                ReceiptFormatter formatter,
                Clock clock) {
            this.sender = Objects.requireNonNull(sender, "sender");
            this.audit = Objects.requireNonNull(audit, "audit");
            this.formatter = Objects.requireNonNull(formatter, "formatter");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public void issue(String orderId, String destination)
                throws IOException {
            if (orderId == null || !orderId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("orderId không hợp lệ");
            }
            if (destination == null || destination.isBlank()) {
                throw new IllegalArgumentException(
                        "destination không được để trống");
            }

            String message = formatter.format(orderId, clock.instant());
            sender.send(destination, message);
            audit.append("RECEIPT_SENT:" + orderId);
        }

        // The service only uses AuditLog; it does not close the shared resource.
    }

    // Composition root owns the file resource.
    public static final class ApplicationGraph implements AutoCloseable {
        private final FileAuditLog audit;
        private final ReceiptService receipts;

        private ApplicationGraph(
                FileAuditLog audit, ReceiptService receipts) {
            this.audit = audit;
            this.receipts = receipts;
        }

        public static ApplicationGraph open(Path auditFile)
                throws IOException {
            FileAuditLog audit = new FileAuditLog(auditFile);
            try {
                MessageSender sender = new ConsoleSender();
                ReceiptFormatter formatter = new ReceiptFormatter();
                Clock clock = Clock.systemUTC();
                ReceiptService service = new ReceiptService(
                        sender, audit, formatter, clock);
                return new ApplicationGraph(audit, service);
            } catch (RuntimeException | Error failure) {
                // File was opened before graph handoff: must close it.
                try {
                    audit.close();
                } catch (IOException closeFailure) {
                    failure.addSuppressed(closeFailure);
                }
                throw failure;
            }
        }

        public ReceiptService receipts() {
            return receipts;
        }

        @Override
        public void close() throws IOException {
            audit.close();
        }
    }

    public static void main(String[] args) throws IOException {
        try (ApplicationGraph app =
                ApplicationGraph.open(Path.of("receipt-audit.log"))) {
            app.receipts().issue("ORDER-001", "an@example.com");
        }
    }
}
~~~

Compile and run:

~~~bash
javac ManualDiDecisionDemo.java
java ManualDiDecisionDemo
~~~

Console output looks like:

~~~text
TO an@example.com: Biên nhận ORDER-001 lúc <ISO-8601 timestamp>
~~~

The actual timestamp depends on when the program runs, so it is **not fixed** like the illustrative line. The file `receipt-audit.log` is created or appended with a line `RECEIPT_SENT:ORDER-001`. The example only illustrates wiring and lifecycle; **sending a notification successfully while audit logging fails remains a partial-side-effect scenario**, requiring its own business policy in a real system.

Here, the composition root controls everything cleanly:

1. **Selects the notification implementation**.
2. **Opens the audit resource** and holds ownership.
3. **Wires** `ReceiptService` via constructor injection.
4. **Returns the completed graph**; if an error occurs while building the graph after opening the file, attempts to close the file.
5. **Closes the resource** after processing via `try-with-resources`.

No technical constraint here requires a container. For a relatively small application with few variants, this wiring snippet is readable and sufficient to operate.

## 4. Plain Java Testing Shows You Can Have DI Without a Container

A reason often cited for introducing a DI framework is "to make code testable." Yet testing `ReceiptService` only requires supplying dependencies through its constructor. We do not need to start an application context, scan components, or use annotations.

Create **`ManualDiDecisionDemoTest.java`** alongside the program:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public final class ManualDiDecisionDemoTest {

    static final class RecordingSender
            implements ManualDiDecisionDemo.MessageSender {
        int calls;
        String recipient;
        String text;

        @Override
        public void send(String destination, String message) {
            calls++;
            recipient = destination;
            text = message;
        }
    }

    static final class RecordingAudit
            implements ManualDiDecisionDemo.AuditLog {
        final List<String> events = new ArrayList<>();

        @Override
        public void append(String event) {
            events.add(event);
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        RecordingSender sender = new RecordingSender();
        RecordingAudit audit = new RecordingAudit();

        Clock fixedClock = Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC);

        ManualDiDecisionDemo.ReceiptService service =
                new ManualDiDecisionDemo.ReceiptService(
                        sender,
                        audit,
                        new ManualDiDecisionDemo.ReceiptFormatter(),
                        fixedClock);

        service.issue("ORDER-123", "an@example.com");

        check(sender.calls == 1, "Phải gửi một lần");
        check("an@example.com".equals(sender.recipient),
                "Sai người nhận");
        check(sender.text.contains("ORDER-123"), "Thiếu mã đơn");
        check(sender.text.contains("2026-01-01T00:00:00Z"),
                "Thời gian không được cố định theo clock giả");
        check(audit.events.equals(List.of("RECEIPT_SENT:ORDER-123")),
                "Sai sự kiện audit");

        try {
            service.issue("invalid id", "an@example.com");
            throw new AssertionError("Phải từ chối orderId sai");
        } catch (IllegalArgumentException expected) {
            check(sender.calls == 1, "Không gửi với dữ liệu sai");
            check(audit.events.size() == 1, "Không audit dữ liệu sai");
        }

        System.out.println("Tất cả kiểm thử đều đạt.");
    }
}
~~~

Run:

~~~bash
javac ManualDiDecisionDemo.java ManualDiDecisionDemoTest.java
java ManualDiDecisionDemoTest
~~~

Two fakes record calls, while `Clock.fixed(...)` turns time into deterministic data. The test uses only the needed objects, so it is not coupled to a container lifecycle or I/O resources.

**Accurate interpretation:** a container can help build an **integration test** environment close to production configuration, yet **service unit tests do not have to boot a container**. Testability comes from declaring and supplying dependencies explicitly.

## 5. What Capabilities Does a Container Add as the Graph Grows?

A DI container reduces the effort of organizing an object graph through several mechanisms, depending on the product and configuration:

| Capability | Effect as Complexity Grows | What You Must Still Decide Yourself |
| --- | --- | --- |
| Bean/component registration and type resolution | No need to hand-write every object-wiring statement | Which contracts should be injected and where module boundaries sit |
| Qualifiers, registration names, and priority | Picks one among multiple matching implementations | Selection semantics and when to fail fast |
| Scopes such as singleton, request, prototype/transient | Reuses or creates fresh per policy | Whether thread-safe, whether captive dependencies exist |
| Factory methods, providers, and lazy resolution | Defers creation, supplies on demand, and manages some lifecycle cases | Product state, ownership, and error behavior |
| Initialization and destruction hooks | Calls callbacks/`close()` on managed beans | Shutdown order, whether requests are still in flight |
| Profile/environment-based configuration | Picks adapters per deployment mode | Which configurations are supported, how completeness is checked |
| Missing-bean and cycle diagnostics | Some wiring mistakes surface early at startup | Non-graph errors, runtime errors, and logic bugs still need handling |
| Integration with web, persistence, and messaging frameworks | Aligns component lifecycles with requests, transactions, or jobs | Transaction boundaries, retries, authorization, and consistency |

**No single mechanism applies identically across all containers.** Spring, CDI, Guice, and other containers differ in feature sets, default rules, and configuration styles. Do not assume a feature from one framework exists in every DI framework.

A container usually brings greater value when a team finds itself **reimplementing component selection rules, scopes, factories, lifecycles, and configuration repeatedly** across many modules. In that situation, a container standardizes infrastructure rather than each team writing its own small custom container.

## 6. Criteria for Choosing a Container: Evaluate by Real Maintenance Cost

Do not decide by a rigid threshold like "once you hit 20 classes you must use Spring." A graph with dozens of nodes that is stable, has few scopes, and few variants can be easier to maintain than a graph with just a handful of nodes depending on layers of request-scoped resources.

The evaluation table below uses **practical signals**:

| Criterion | Manual DI Is Usually Enough When... | A Container Is Worth Considering When... |
| --- | --- | --- |
| **Object graph complexity** | Wiring steps are centralized, short, and easy to read | Multiple graphs, many config branches, and frequent changes |
| **Rate of implementation change** | Few adapters; changes at the composition root are easy to control | Many variants per environment, tenant, feature, or plugin |
| **Scopes and lifecycles** | Mostly application-scoped or tasks with clear `try-with-resources` | Multi-layered request/session/job scopes must be managed uniformly |
| **Resource initialization** | Few resources, clear ownership, and simple cleanup | Many resources with complex init/shutdown order and callbacks |
| **Team/module organization** | One team can inspect and control wiring | Multiple teams/modules register components independently, needing shared conventions |
| **Framework in use** | Plain Java application or standalone library | Web/persistence framework already provides an integrated container and lifecycle |
| **Configuration error observability** | Wiring tests exist and errors are easy to pinpoint | Need consistent validation/diagnostics across many deployment configs |
| **Learning and operational cost** | Team knows constructors/factories well with minimal tooling dependencies | Automation benefits outweigh annotation, metadata, and debugging overhead |
| **Startup requirements** | Want minimal startup, small footprint, and static graph | Accept container initialization cost in exchange for managing complexity |

This is a **reference matrix**, not a mechanical scoring sheet. Two or three strong signals appearing together can be good reason to trial a container, yet verify against the actual configuration and problem.

### Signals to Investigate First

- The composition root bloats because it must manually coordinate **lots of variants**, not simply because there are many `new` calls.
- Each module ends up writing its own custom registry/service locator, selection mechanism, and lifecycle.
- Missing bindings, scope mismatches, or cleanup bugs recur across environments.
- Most new code is wiring glue without adding business rules.
- An existing framework already ships an official container, yet the team maintains a parallel hand-wired system with no clear benefit.

Conversely, if wiring fits in one short file, is understandable in a single read, unit tests need no context, and resources close cleanly, **the cost of migrating to a container may exceed the benefit right now**.

## 7. Three Comparative Scenarios

### Scenario A — One-Shot Command-Line Tool

A utility reads CSV, applies normalization rules, writes output, and exits. Each job opens source and destination and closes them via `try-with-resources`. There is no request scope, few configuration options, and all required components are known in `main()`.

**Usually sensible decision: manual DI.** Constructor injection for policies, a factory for streams if needed, a small composition root, and a clear cleanup path. Adding a container may increase configuration, startup time, and conceptual overhead without reducing much real code.

### Scenario B — Web Service With Many Adapters and Scopes

An application handles HTTP requests, event queues, repositories, caches, multiple payment gateways per environment, per-request transactions, shared clients, and coordinated shutdown. Some components depend on profiles or feature flags; multiple modules are developed independently.

**Decision: a container is worth evaluating.** It can standardize wiring, dependency resolution, scopes, and lifecycles. However, transaction boundaries, adapter selection, separating singletons from request state, and real shutdown still must be designed and tested. If the application uses a web framework with an integrated container, leveraging that mechanism usually avoids building a second lifecycle framework.

### Scenario C — Java Library Used Across Multiple Environments

A pricing or business-validation library needs only a few interfaces and classes, used in a CLI app, a Spring service, or another system. The library does not own an HTTP server or request lifecycle.

**Usually sensible decision: keep the core in plain Java constructor injection**, letting consuming applications choose how to wire it. A separate integration module can declare bean/container bindings if needed. That keeps the library usable in environments without a DI framework.

These three examples show that **application type and lifecycle responsibilities** usually matter more than class count.

## 8. Container Costs Are Also Part of the Decision

A container solves one set of problems while introducing costs that must be managed:

**Configuration complexity.** There may be multiple ways to register the same type: annotation scanning, factory methods, conditional bindings, profiles, and test overrides. Without clear conventions, implementation selection becomes harder to see than explicit `new` calls.

**Shifted error timing.** Containers can often catch many graph errors at startup, yet lazy configurations or providers can defer errors until first use. Do not equate "the context booted successfully" with "all features and external systems are ready."

**Object graph observability.** When wiring is inferred from annotations/metadata, reviewers must know how to trace dependencies, qualifiers, and scopes. Leverage diagnostic tools or intentional wiring tests.

**Performance and resources.** Scanning, reflection, proxies, bean initialization, and metadata can impact memory footprint or startup, depending on usage. The impact must be **measured in the real application**, not guessed merely from having a container.

**Framework coupling.** If business code directly needs an `ApplicationContext` or container API to run, the core becomes harder to reuse and test independently. Better to restrict container APIs to wiring boundaries, adapters, or integration components that genuinely need them.

**Subtle lifecycle rules.** A singleton holding a request-scoped session, an async task accessing a request proxy after the scope ends, or a bean failing to close properly can still happen. A container does not automatically deduce ownership and business semantics for every resource.

Adopt a container because it **reduces total operational and maintenance cost** of the graph, not out of a desire to eliminate every `new` statement from the program.

## 9. Scopes and Lifecycles: Where Wrong Decisions Happen Most Easily

Distinguish three kinds of relationships:

| Consumer | Dependency | Can This Be Valid? | Condition |
| --- | --- | --- | --- |
| Singleton/app-scoped service | App-scoped shared client/pool | Yes | Client is concurrency-safe and closed when app stops |
| Request-scoped handler | App-scoped shared client | Yes | Handler borrows client and does not close it when request ends |
| Singleton service holds a **real instance** of request context | Request-scoped state | Usually wrong | Context may expire while singleton keeps using it |
| Singleton service holds a factory/provider | Creates or resolves dependency per task/scope | Possible | Do not cache short-lived instances; resolve inside a valid scope |
| Background task holds an object belonging to an HTTP request | Request-scoped context | Risky | Must transfer needed data or create an independent job scope |

Dangerous example:

~~~java
// Sketch of wrong scoping, not a standalone file.
final class ReportService {
    private final RequestContext request; // Request 1 gets retained long-term.

    ReportService(RequestContext request) {
        this.request = request;
    }
}
~~~

Moving to a container while keeping this exact idea does not make it automatically safe. Some containers catch the scope mismatch, some use proxies or providers, and some let errors surface during usage. **Exact behavior depends on framework configuration.**

With manual DI, context can be passed as a method parameter:

~~~java
void generateReport(RequestContext request, String reportId) {
    // Use request within this call; do not store in a long-lived field.
}
~~~

When creating request-bound objects, the request boundary can use a factory:

~~~java
try (ReportSession session = sessionFactory.open(requestId)) {
    session.generateReport(reportId);
}
~~~

Both snippets only illustrate the API and assume application-defined types. The key point is that **usage boundaries and closing authority must be designed first**, regardless of container or manual DI.

### Shutdown Does Not Disappear When Using a Container

If the application is accepting requests or processing jobs, closing pools/clients prematurely still breaks running work. You must stop accepting new work, wait for or cancel tasks per policy, and then close resources in dependency order. A callback like `@PreDestroy` or a container-invoked `close()` method is merely the **execution point** for that lifecycle policy.

## 10. When Migrating to a Container, Keep Business Boundaries Intact

Suppose the application later adopts Spring. `ReceiptService` can keep its exact constructor accepting `MessageSender`, `AuditLog`, `ReceiptFormatter`, and `Clock`. We move wiring from the composition root into bean configuration.

The example below is **Spring integration illustrative code**, requiring Spring libraries and application configuration; it is not part of the plain Java program executed above:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ReceiptWiring {
    @Bean
    ManualDiDecisionDemo.MessageSender messageSender() {
        return new ManualDiDecisionDemo.ConsoleSender();
    }

    @Bean
    ManualDiDecisionDemo.ReceiptFormatter receiptFormatter() {
        return new ManualDiDecisionDemo.ReceiptFormatter();
    }

    @Bean
    Clock receiptClock() {
        return Clock.systemUTC();
    }

    @Bean(destroyMethod = "close")
    ManualDiDecisionDemo.FileAuditLog auditLog() throws IOException {
        return new ManualDiDecisionDemo.FileAuditLog(
                Path.of("receipt-audit.log"));
    }

    @Bean
    ManualDiDecisionDemo.ReceiptService receiptService(
            ManualDiDecisionDemo.MessageSender sender,
            ManualDiDecisionDemo.AuditLog audit,
            ManualDiDecisionDemo.ReceiptFormatter formatter,
            Clock clock) {
        return new ManualDiDecisionDemo.ReceiptService(
                sender, audit, formatter, clock);
    }
}
~~~

In this configuration, Spring can instantiate the beans, resolve dependencies by type, and invoke the configured close method when the application context shuts down. When multiple beans share a type, the right selection must be specified, such as via qualifiers. Creating the application context, scopes, and shutdown must be configured properly in a real Spring application.

**Point to preserve:** `ReceiptService` imports nothing from Spring, never calls `getBean()`, and has no idea how `FileAuditLog` is initialized. Switching wiring tools **does not require altering the business core**.

### Do Not Use the Container as a General Service Locator

An example worth reconsidering:

~~~java
// Sketch of hiding dependencies.
final class ReceiptService {
    private final ApplicationContext context;

    ReceiptService(ApplicationContext context) {
        this.context = context;
    }

    void issue() {
        MessageSender sender = context.getBean(MessageSender.class);
        // ...
    }
}
~~~

The types in the sketch require the corresponding framework imports/configuration. This snippet erases dependency visibility from the constructor. The service depends on the container instead of a real contract. If a sender must be chosen dynamically from runtime data, inject a **specialized factory, registry, or router** whose API expresses the business decision.

## 11. Migration Path When Manual DI Starts Getting Overloaded

You do not have to migrate an entire project at once. A risk-reducing path:

1. **Redraw the existing object graph.** Identify the composition root, contracts, adapters, singletons, per-request/job instances, factories, and resources needing disposal.
2. **Keep constructors clear.** Ensure services receive dependencies via constructors or method parameters; avoid creating adapters inside business logic and avoid global service locators.
3. **Pick repetitive wiring first.** For example, repository, client, and policy registrations, or environment-based adapter selection.
4. **Declare scopes and owners from the start.** Check carefully whether singletons hold request state, transactions, or borrowed connections.
5. **Use the container for the graph; keep business tests in plain Java.** Write a few integration tests booting the context and verifying wiring; unit tests continue instantiating services and fakes directly.
6. **Test configuration errors at startup.** Test missing beans, multiple candidates, circular dependencies, different profiles, and resource-creation failures.
7. **Test real lifecycles.** Close the context in tests/application and verify resources are closed; test shutdown with tasks still running.
8. **Remove superseded manual wiring paths.** Avoid keeping two component-selection mechanisms or two owners for the same resource.

~~~mermaid
flowchart LR
    A["Clear manual composition root"] --> B["Measure wiring and scope cost"]
    B --> C{"Does a container offer large enough benefits?"}
    C -->|"Not yet"| D["Keep manual DI, improve factories and tests"]
    C -->|"Yes"| E["Register graph in container"]
    E --> F["Verify qualifiers/scopes/lifecycles"]
    F --> G["Keep plain Java constructors and unit tests"]
~~~

Note: you do not need to eliminate every `new` call after adopting a container. Creating value objects, collections, commands, temporary objects, and certain factory products inside business code can remain appropriate. The goal is to **place dependency and lifecycle decisions where responsibility belongs**.

## 12. Decision Test Using Real-World Project Evidence

When considering a container for a project, answer with **evidence from the codebase**:

| Question | Signal Favoring Manual DI | Signal Favoring a Container |
| --- | --- | --- |
| Can the graph be reconstructed easily at one point? | One or a few short, clear composition roots | Many modules needing independent registration and graph linking |
| Do components have many environment-specific creation paths? | A few simple configuration branches | Many repeated conditions, qualifiers, and profiles |
| Where are scopes difficult? | Tasks with clear open/close boundaries, mostly sequential | Overlapping request/session/job scopes that must be managed uniformly |
| Are you building a custom registry? | None or just a small specialized registry | Gradually building a homegrown container/service locator |
| Do unit tests depend on wiring tools? | Constructor injection works directly | Many integration tests on complex graphs; container diagnostics help |
| What is the adoption cost? | Adding a heavy library and config relative to app size | Framework already includes a container and team operates it fluently |
| On production errors, can you trace the chosen component? | Explicit wiring, easy to trace | Container offers effective tools to inspect graph, scopes, and bean sources |

A practical experiment is **converting one representative use case** to a container on a test branch and comparing: lines of hard-to-follow config, debugging time for wrong bindings, clarity of scopes/ownership, startup time, and ease of writing unit tests. You do not have to propose a full migration merely because a sample looks like "fewer lines of code."

## 13. Common Misconceptions

| Misconception | More Accurate View |
| --- | --- |
| "DI means you must use Spring or CDI" | Constructor injection in plain Java is already DI |
| "With a container you don't need a composition root" | There is still a place deciding configuration, registrations, and graph startup; only its form changes |
| "A container automatically reduces system coupling" | Coupling depends on abstraction boundaries and architecture, not just bean creation |
| "More classes always require a container" | Scope complexity, variants, ownership, and rate of change matter more than class count |
| "Containers fix circular dependencies" | Some mechanisms can defer resolution, yet responsibility cycles still require redesign |
| "A singleton bean is definitely thread-safe" | Scope only describes instance sharing; thread safety must be designed separately |
| "Having lifecycle callbacks guarantees no leaks" | Owners, scopes, and shutdown must be configured properly; unmanaged resources still need closing |
| "With a container, unit tests must boot the context" | Constructor-injected services can still be tested with plain Java fakes |
| "Having interfaces ensures wiring works automatically" | Missing/duplicate bindings, qualifiers, and configs can still fail |
| "Lazy creation always improves startup and error behavior" | Lazy creation can push errors to the first request and increase first-call latency |

## 14. Exercises for Applying Decision Criteria

**Exercise 1 — Reading a composition root.** A CSV-processing tool has `CsvReader`, `Normalizer`, `Validator`, `CsvWriter`, and `JobRunner`. All are constructed in `main()`, used once, and closed. Draw the object graph, indicate construction/closing order, and explain why manual DI may be sufficient.

**Exercise 2 — Which part starts getting complex?** A reporting service has two repository types, three export channels, multiple configuration profiles, one shared client, and per-request transactions. Evaluate each criterion in section 6. Which parts can be solved with a specialized factory/registry? Which parts make sense to delegate to a container?

**Exercise 3 — Context-free testing.** Extend `ReceiptService` with a `ReceiptPolicy` limiting amount and time window. Inject the policy via constructor; use `Clock.fixed` and fake sender/audit implementations to write a test needing zero Spring dependencies.

**Exercise 4 — Scope mismatch.** A singleton `InvoiceService` retains a real `RequestContext`. Write two requests with different identities to expose the bug. Fix it via method injection or a factory, then describe how a container can help **manage** request scope without replacing the decision not to hold state across incompatible lifetimes.

**Exercise 5 — Migration.** Starting from `ApplicationGraph` in the example, sketch bean configuration for each node. Point out which bean needs a resource-closing hook, where qualifiers are needed if a second sender is added, and what integration test is needed to catch missing/duplicate configuration.

**Exercise 6 — Evidence-based decision.** For a project you are studying or building, list actual wiring/lifecycle bugs encountered and estimate the cost caused by manual DI. If none occurred yet, pick the most volatile part of the graph to simulate adding an implementation, changing scope, and running tests. Note what a container simplifies and what still has to be designed manually.

Three closing questions at the end of the lesson: **(1) Is manual wiring currently easy to see, modify, and test? (2) Do scopes, configurations, and lifecycles create repetitive complexity that a container handles better? (3) If using a container, do business classes still receive dependencies explicitly and operate independently of the framework?** Answering these three questions helps choose between manual DI and a DI container based on actual needs rather than habit.
