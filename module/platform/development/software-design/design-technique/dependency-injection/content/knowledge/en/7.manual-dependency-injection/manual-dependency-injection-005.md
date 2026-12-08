# Separating Business Classes from Assembly Configuration Classes

A Java application has two different jobs: **executing business logic** (registering, calculating prices, issuing invoices...) and **deciding which concrete objects will be created, connected, and used**. If a business class both processes pricing rules and creates storage connections, reads environment variables, and selects an email service itself, that class becomes tightly coupled to how the application is deployed. Infrastructure changes easily drag business logic along; testing a small rule forces setting up the rest of the system.

In **manual Dependency Injection (DI)**, we pass required dependencies into the consuming class's constructor and centralize creating, choosing, and wiring objects at the **composition root**. This is how **Inversion of Control (IoC)** is practiced in plain Java: business classes are supplied with collaborators instead of controlling how they are looked up and instantiated.

This lesson belongs to the **Manual DI** chapter of the **DEPENDENCY_INJECTION** module. The focus is **separating business classes from assembly configuration classes**, while establishing the foundation for constructor injection, object graphs, scope/lifecycle management, and testing prior to using a DI container.

## 1. Learning outcomes

After this lesson, you will be able to:

- Point out which parts are **business rules** and which parts are **configuration/assembly decisions** in a Java codebase.
- Explain the harm when a service picks adapters itself, accesses environment configuration, or looks up dependencies from a global container.
- Design **contracts (ports)** around the consumer's needs, inject them via constructors, and wire implementations at the composition root.
- Build an object graph in plain Java, deliberately deciding which instances are shared, which must be created fresh, and who closes resources.
- Test services without booting the application, opening real connections, or using a DI container.
- Know the limits of layer separation: DI clarifies structure, though it does not by itself guarantee business correctness, transactions, or lifecycles.

## 2. Two kinds of decisions to distinguish

Imagine an invoice-issuing use case given a goods subtotal:

| Decision | Example | Where responsibility usually belongs |
| --- | --- | --- |
| **Business rules** | Reject negative subtotals; compute tax; determine total due | Business classes and business policies |
| **Required collaborations** | Need a place to save invoices and a way to send notifications | Declared by business classes via contracts and constructors |
| **Implementation selection** | Use an in-memory store or a database adapter; send notifications to console or an external service | Composition root / assembly configuration class |
| **Operational parameters** | Endpoints, credentials, timeouts, test mode | Configuration layer and adapter initialization |
| **Object lifecycle** | Share a repository across services or create a dedicated client per job | Object graph owner, factories, and scope mechanisms |
| **Use case orchestration** | Compute totals, save the invoice, then notify | Business class / application service using selected contracts |

**Subtle distinction:** a business class *is allowed* to decide **when to call** `InvoiceRepository.save(...)` and **when to send** `ReceiptSender.send(...)`. What needs to be separated is the decision of **which repository, which sender, how to create them, and where they connect**.

Nor should the composition root become the place holding all tax rules, discount policies, or invoice-issuing conditions. It **selects and connects the components** that enforce those rules, while the content of the rules belongs to business logic.

## 3. Before separation: business logic assembling itself

Consider the following illustrative code; `JdbcInvoiceRepository` and `SmtpReceiptSender` represent hypothetical infrastructure adapters:

```java
final class InvoiceService {
    private final InvoiceRepository repository;
    private final ReceiptSender sender;

    InvoiceService() {
        // Service reads configuration and picks implementations itself.
        String dbUrl = System.getenv("INVOICE_DB_URL");
        String smtpHost = System.getenv("SMTP_HOST");
        this.repository = new JdbcInvoiceRepository(dbUrl);
        this.sender = new SmtpReceiptSender(smtpHost);
    }

    Invoice issue(String id, long subtotalCents, String email) {
        // Business rules for issuing an invoice...
        // repository.save(invoice);
        // sender.send(email, invoice);
        throw new UnsupportedOperationException("design illustration");
    }
}
```

This is **sketch code for architectural analysis**, not a standalone compilable example. The problem is not calling `new` in general, but **the kind of objects created and where the decision is made**:

1. `InvoiceService` must know the JDBC and SMTP adapter names. Changing storage or delivery can force editing the business class.
2. The service reads environment variables directly, tying initialization policy to the execution environment. A unit test may have to configure environment variables or stand up a fake database and SMTP server.
3. Calling `new InvoiceService()` gives callers no choice of dependencies; business processing responsibility and infrastructure setup responsibility are mixed together.
4. Each service creation may open new resources with no clear owner managing and closing them, especially if adapters initialize long-lived connections.

Let's bring **usage** back to the service, and move **creation, selection, and assembly** out to an application startup point.

## 4. Design after separation: contracts on the business side

Suppose the use case requires three capabilities:

- `TaxPolicy` calculates tax according to a well-defined rule.
- `InvoiceRepository` saves and looks up invoices.
- `ReceiptSender` requests sending a notification to a recipient.

The service accepts those three contracts via its constructor:

```java
final class InvoiceService {
    private final TaxPolicy taxPolicy;
    private final InvoiceRepository repository;
    private final ReceiptSender sender;

    InvoiceService(
            TaxPolicy taxPolicy,
            InvoiceRepository repository,
            ReceiptSender sender) {
        this.taxPolicy = java.util.Objects.requireNonNull(taxPolicy);
        this.repository = java.util.Objects.requireNonNull(repository);
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    // issue(...) uses the supplied contracts.
}
```

Every **required** dependency is declared right in the constructor. No annotations or container are needed to inject an object; a call like `new InvoiceService(policy, repository, sender)` is already **constructor injection**.

Diagram distinguishing the two directions:

```mermaid
flowchart TB
    Root["Composition root: Main / Bootstrap"]
    Service["InvoiceService (business)"]
    Policy["TaxPolicy"]
    Repo["InvoiceRepository"]
    Sender["ReceiptSender"]
    TaxImpl["StandardTaxPolicy"]
    RepoImpl["InMemoryInvoiceRepository"]
    SenderImpl["ConsoleReceiptSender"]

    Root -->|"creates and injects"| Service
    Root -->|"creates"| TaxImpl
    Root -->|"creates"| RepoImpl
    Root -->|"creates"| SenderImpl
    Service -->|"depends on contract"| Policy
    Service -->|"depends on contract"| Repo
    Service -->|"depends on contract"| Sender
    TaxImpl -.->|"implements"| Policy
    RepoImpl -.->|"implements"| Repo
    SenderImpl -.->|"implements"| Sender
```

The arrows from `InvoiceService` to the contracts describe **source-code dependencies**. The composition root knows both contracts and implementations to decide the **actual objects** running in the application. Using interfaces helps decouple details, though it is only helpful when the contract truly describes the service's needs and behavioral guarantees.

## 5. Complete plain Java example

This example issues invoices using an illustrative 10% tax policy. It saves invoices **in memory** and offers two notification options: printing to console or producing no notification. **No database, no real emails, and no DI container are used.**

All code resides in a single file `Main.java`. Nested classes simply keep the practice example self-contained; a later section explains how to split files and packages in a real application.

### 5.1. Contracts, business logic, and adapters

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class Main {
    // CONTRACTS REQUIRED BY BUSINESS LOGIC
    interface TaxPolicy {
        long taxCents(long subtotalCents);
    }

    interface InvoiceRepository {
        void saveNew(Invoice invoice);
        Optional<Invoice> find(String id);
    }

    interface ReceiptSender {
        void send(String email, Invoice invoice);
    }

    // BUSINESS VALUE: immutable invoice state.
    static final class Invoice {
        final String id;
        final long subtotalCents;
        final long taxCents;
        final long totalCents;

        Invoice(String id, long subtotalCents, long taxCents) {
            this.id = Objects.requireNonNull(id, "id");
            if (id.isBlank() || subtotalCents < 0 || taxCents < 0) {
                throw new IllegalArgumentException("invalid invoice");
            }
            this.subtotalCents = subtotalCents;
            this.taxCents = taxCents;
            this.totalCents = Math.addExact(subtotalCents, taxCents);
        }
    }

    // BUSINESS POLICY: 10% tax example, rounded down to cents.
    static final class StandardTaxPolicy implements TaxPolicy {
        @Override
        public long taxCents(long subtotalCents) {
            if (subtotalCents < 0) {
                throw new IllegalArgumentException("negative subtotal");
            }
            return Math.multiplyExact(subtotalCents, 10) / 100;
        }
    }

    // BUSINESS SERVICE: only uses injected contracts.
    static final class InvoiceService {
        private final TaxPolicy taxPolicy;
        private final InvoiceRepository repository;
        private final ReceiptSender sender;

        InvoiceService(
                TaxPolicy taxPolicy,
                InvoiceRepository repository,
                ReceiptSender sender) {
            this.taxPolicy = Objects.requireNonNull(taxPolicy, "taxPolicy");
            this.repository = Objects.requireNonNull(repository, "repository");
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        Invoice issue(String id, long subtotalCents, String email) {
            Objects.requireNonNull(email, "email");
            if (email.isBlank()) {
                throw new IllegalArgumentException("email is blank");
            }
            if (subtotalCents < 0) {
                throw new IllegalArgumentException("negative subtotal");
            }

            long tax = taxPolicy.taxCents(subtotalCents);
            Invoice invoice = new Invoice(id, subtotalCents, tax);
            repository.saveNew(invoice);
            sender.send(email, invoice);
            return invoice;
        }
    }

    // Another service using the SAME wired repository.
    static final class InvoiceQueryService {
        private final InvoiceRepository repository;

        InvoiceQueryService(InvoiceRepository repository) {
            this.repository = Objects.requireNonNull(repository);
        }

        Optional<Invoice> findById(String id) {
            return repository.find(id);
        }
    }

    // INFRASTRUCTURE ADAPTERS: in-memory store for demonstration.
    static final class InMemoryInvoiceRepository implements InvoiceRepository {
        private final Map<String, Invoice> invoices = new LinkedHashMap<>();

        @Override
        public void saveNew(Invoice invoice) {
            Objects.requireNonNull(invoice, "invoice");
            if (invoices.putIfAbsent(invoice.id, invoice) != null) {
                throw new IllegalArgumentException("duplicate invoice id");
            }
        }

        @Override
        public Optional<Invoice> find(String id) {
            return Optional.ofNullable(invoices.get(id));
        }
    }

    static final class ConsoleReceiptSender implements ReceiptSender {
        @Override
        public void send(String email, Invoice invoice) {
            System.out.println("Receipt requested for " + email);
        }
    }

    static final class SilentReceiptSender implements ReceiptSender {
        @Override
        public void send(String email, Invoice invoice) {
            // Practice example: intentionally causes no external side effects.
        }
    }

    // Test double recording calls, decoupled from real delivery.
    static final class RecordingReceiptSender implements ReceiptSender {
        final List<String> calls = new ArrayList<>();

        @Override
        public void send(String email, Invoice invoice) {
            calls.add(email + ":" + invoice.id);
        }
    }

    // ASSEMBLY RESULT: groups entry points sharing the same object graph.
    static final class Application {
        final InvoiceService invoices;
        final InvoiceQueryService queries;

        Application(InvoiceService invoices, InvoiceQueryService queries) {
            this.invoices = Objects.requireNonNull(invoices);
            this.queries = Objects.requireNonNull(queries);
        }
    }

    // COMPOSITION ROOT: single place choosing adapters from startup mode.
    static Application compose(String[] args) {
        if (args.length > 1 ||
                (args.length == 1 && !"--silent".equals(args[0]))) {
            throw new IllegalArgumentException("Usage: java Main [--silent]");
        }
        boolean silent = args.length == 1;

        InvoiceRepository repository = new InMemoryInvoiceRepository();
        TaxPolicy taxPolicy = new StandardTaxPolicy();
        ReceiptSender sender = silent
                ? new SilentReceiptSender()
                : new ConsoleReceiptSender();

        // Share the exact same repository instance between both services.
        InvoiceService invoices = new InvoiceService(
                taxPolicy, repository, sender);
        InvoiceQueryService queries = new InvoiceQueryService(repository);
        return new Application(invoices, queries);
    }

    public static void main(String[] args) {
        Application app = compose(args);
        Invoice issued = app.invoices.issue(
                "INV-001", 12_000, "lan@example.com");
        boolean stored = app.queries.findById(issued.id).isPresent();

        System.out.println("Invoice: " + issued.id
                + ", total=" + issued.totalCents + " cents");
        System.out.println("Shared repository works: " + stored);

        // Test the service with replacement dependencies, without booting the app.
        InMemoryInvoiceRepository testRepository =
                new InMemoryInvoiceRepository();
        RecordingReceiptSender recorder = new RecordingReceiptSender();
        InvoiceService underTest = new InvoiceService(
                new StandardTaxPolicy(), testRepository, recorder);

        Invoice tested = underTest.issue(
                "T-001", 10_000, "test@example.com");
        if (tested.totalCents != 11_000
                || testRepository.find("T-001").isEmpty()
                || !recorder.calls.equals(List.of("test@example.com:T-001"))) {
            throw new AssertionError("incorrect invoice behavior");
        }
        System.out.println("Plain Java verification: PASS");
    }
}
```

The example uses features from **JDK 11 or later**, such as `String.isBlank()` and `Optional.isEmpty()`. Put the code in `Main.java` and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output in default mode:

```text
Receipt requested for lan@example.com
Invoice: INV-001, total=13200 cents
Shared repository works: true
Plain Java verification: PASS
```

To swap the notification adapter without editing `InvoiceService`:

```bash
java Main --silent
```

Output:

```text
Invoice: INV-001, total=13200 cents
Shared repository works: true
Plain Java verification: PASS
```

**What to observe:**

1. `InvoiceService` has no `new InMemoryInvoiceRepository()`, no `new ConsoleReceiptSender()`, and does not read `args`; it knows three contracts, creates the `Invoice` value object for business purposes, and runs the issuing sequence.
2. `compose(args)` is where **operational choices are read**, adapters are selected, services are created, and dependencies are linked. Simply changing `ConsoleReceiptSender` to `SilentReceiptSender` here changes the notification effect.
3. Both services receive the **exact same `repository` instance**. As a result, data saved by `InvoiceService` can be queried by `InvoiceQueryService`. If each service created its own in-memory repository, data would end up in two separate stores.
4. The unit test instantiates the service directly with `RecordingReceiptSender`; it does not need to run `compose`, set environment variables, or start a framework.
5. `StandardTaxPolicy` defines tax calculation as an **illustrative business rule**. The composition root selects an instance of that policy; it does not contain the tax formula.

The example is deliberately small: `ConsoleReceiptSender` only prints a line, `SilentReceiptSender` sends nothing, and `InMemoryInvoiceRepository` uses `LinkedHashMap` and **is not designed for concurrent access**. Do not assume these adapters are suitable for production. They exist solely to show the boundary between business logic and wiring.

## 6. How should files and packages be separated?

In a real project, the concepts from the example can be organized into:

```text
src/main/java/example/invoicing/
  domain/
    Invoice.java
    TaxPolicy.java
    StandardTaxPolicy.java
  application/
    InvoiceService.java
    InvoiceQueryService.java
    InvoiceRepository.java
    ReceiptSender.java
  infrastructure/
    persistence/
      InMemoryInvoiceRepository.java
      JdbcInvoiceRepository.java
    messaging/
      ConsoleReceiptSender.java
      SmtpReceiptSender.java
  bootstrap/
    Main.java
    Application.java
```

This is **one reference arrangement**, not a mandatory Java structure. Contracts are placed near **whoever needs that capability**; in the example, `InvoiceRepository` is a need of the application service, while adapters sit in infrastructure. A small system might use fewer packages; a large system might have separate Java modules for boundaries.

Rules on dependency direction:

- `InvoiceService` may import `InvoiceRepository`, `ReceiptSender`, `Invoice`, and `TaxPolicy`.
- The adapter `JdbcInvoiceRepository` may implement `InvoiceRepository` and use JDBC/SDKs.
- `Main` knows both services and adapters in order to connect them.
- **Business classes do not need to import `JdbcInvoiceRepository`, `SmtpReceiptSender`, or container APIs** just to issue an invoice.

Note that boundaries are not just about folder placement. If `InvoiceRepository` returns a type specific to a JDBC driver, the business class remains coupled to infrastructure even if the interface sits in the `application` package. Contracts must describe data and behavior suited to the consumer.

## 7. What is a composition root and where does it live?

The **composition root** is the point near application entry where most of the object graph is **created and wired**. In a plain Java console program, it usually lives in `main` or a function called by `main`, like `compose(args)`. In a web application, the composition root may live in bootstrap/configuration code that the framework runs at startup.

Its jobs are to:

- Read and validate **operational configuration** needed for startup.
- Pick suitable implementations, create dependencies, and pass them via constructors.
- Reuse or create fresh objects according to the **desired lifecycle**.
- Centralize closing resources that need cleanup or register shutdown mechanisms when required.
- Return properly assembled **application entry points** (use case handlers, controllers, or application facades).

### 7.1. Why is the root allowed to know concrete classes?

An application must ultimately choose **at least one real implementation** for each contract it uses. If you place this responsibility inside each service, the same decision gets scattered across the system. The composition root centralizes them in one place so services can keep stable contracts.

The root *does not* need to avoid `new`. On the contrary, direct instantiation is the root's normal job:

```java
InvoiceRepository repository = new InMemoryInvoiceRepository();
ReceiptSender sender = new ConsoleReceiptSender();
InvoiceService service = new InvoiceService(
        new StandardTaxPolicy(), repository, sender);
```

**Domain value** objects like `Invoice` can still be instantiated inside business logic. The principle to preserve is that *the consumer of a dependency does not decide and own how that infrastructure dependency is created*; there is no ban on every `new` keyword in business code.

### 7.2. Configuration selection is not the same as business policy selection

In the example, the `--silent` flag only picks the notification adapter; `InvoiceService` knows nothing about that flag. If a business has tax policies that vary by country, product category, or date, selecting the rule can be a **runtime business policy**. Do not shove all that logic into an `if` statement in `Main` simply because it is labeled “configuration.”

The composition root can supply `TaxPolicy` to the service; the policy itself can use invoice data and domain rules to compute tax. Distinguishing **choosing objects at startup** from **making business decisions per request** keeps the boundary accurate.

### 7.3. Must there be a single physical root for every program?

An application can have multiple entry points: a web server, a batch job, a command-line tool, or a worker. Each **startup path** can have its own composition root or call a shared bootstrap function. What matters is that **each startup path has one place responsible for building the graph**, not forcing the entire ecosystem into one `Main.java` file.

## 8. Lifecycle, scope, and resource ownership in manual wiring

Manual DI makes object-sharing decisions **explicit through the creation and passing statements**. For example:

```java
InvoiceRepository shared = new InMemoryInvoiceRepository();
InvoiceService invoices = new InvoiceService(policy, shared, sender);
InvoiceQueryService queries = new InvoiceQueryService(shared);
```

Both services use the same `shared`. If the application wants a new repository per request, the wiring point or a factory must intentionally create a new instance. No magic automatically decides **singleton**, **per-request**, **transient**, or object lifecycles.

| Usage | Plain Java behavior | What to watch out for |
| --- | --- | --- |
| Share one instance | Root creates once, passes to many places | Thread-safety, mutable state, lifetime |
| Create per operation | Factory creates dependency on each call | Creation cost, who closes and handles errors |
| Hold long-lived resource | Root creates client/pool and shares it | Shutdown, timeouts, leaked connections |
| Dependency shorter-lived than consumer | Use a factory/provider or redesign supply flow | Do not retain expired references, do not mix data across requests |

**Resource ownership example:** if the root creates an adapter implementing `AutoCloseable` (for example, a client managing its own sockets), the root needs a mechanism to close it when the application stops. Not every adapter or `DataSource` shares the same closing API by default; use the specific library's lifecycle contract. With `try-with-resources`, the resource is closed on exiting the block:

```java
// Conceptual code: MyCloseableClient is an AutoCloseable type of our choice.
try (MyCloseableClient client = new MyCloseableClient(config)) {
    // Root wires adapters built on client and runs the work.
}
```

In a long-running application, the scope must match actual shutdown timing, rather than ending immediately after creating the graph. Later on, a DI container can help with scopes and lifecycle hooks, yet **sharing policy and ownership** remain architectural decisions to examine.

## 9. Testability: testing business logic without booting the system

Because the service only needs contracts via its constructor, it can be tested independently of bootstrap code:

```java
// Classes below come from the Main.java example in section 5.
Main.RecordingReceiptSender recorder = new Main.RecordingReceiptSender();
Main.InMemoryInvoiceRepository repository =
        new Main.InMemoryInvoiceRepository();
Main.InvoiceService service = new Main.InvoiceService(
        new Main.StandardTaxPolicy(), repository, recorder);

Main.Invoice invoice =
        service.issue("TEST-123", 20_000, "test@example.com");

if (invoice.totalCents != 22_000) {
    throw new AssertionError("wrong amount");
}
if (!recorder.calls.equals(java.util.List.of(
        "test@example.com:TEST-123"))) {
    throw new AssertionError("receipt not requested");
}
```

Here, we test calculations and receipt-sending interactions **without** SMTP, a database, or a container. If you want to test `InvoiceService` without relying on the in-memory adapter's behavior, you can also use a fake repository that merely records saved objects.

However, a fake may not preserve every property of a real adapter (transactions, data contention, network errors...). Therefore:

- **Unit tests** focus on verifying rules and interactions of the business class.
- **Contract tests** (when there are multiple adapters) verify each adapter follows the same rules, e.g., `saveNew` throws on duplicate IDs.
- **Integration tests** confirm connections, mappings, transactions, and operational behavior of real adapters when needed.

Pay special attention to the failure path: `issue` saves the invoice **before** calling `sender.send`. If the sender throws an exception, the invoice may already exist even though the caller receives an error. DI separates responsibilities; it **does not automatically create a transaction across a database and a notification system**. Real applications need to decide state, retries, outbox, or an appropriate handling strategy per requirements.

## 10. Wiring practices that easily erode boundaries

| Practice | Why it causes problems | Design direction |
| --- | --- | --- |
| Service calls `new JdbcInvoiceRepository(...)` | Business logic must know adapters and config | Root creates adapter and injects `InvoiceRepository` |
| Service calls `System.getenv(...)` to choose SMTP or console | Environment logic leaks into use case | Root reads config and creates appropriate sender |
| Service calls `GlobalContainer.get(ReceiptSender.class)` | Real dependencies are hidden; tests must configure global state | Declare sender in the constructor |
| Cramming all dependencies into `AppDependencies` just to keep one constructor parameter | Service still has broad access; responsibility boundaries unchanged | Inject only the contracts actually needed |
| Root contains per-order tax/discount calculation logic | Business policies mistakenly moved into bootstrap | Root selects `TaxPolicy`, while the policy handles the rules |
| Creating separate repositories for two services that must share state | Data is unintentionally split into two stores | Root shares the instance as required |
| Holding per-request data in a mutable singleton | Different requests can read/write each other's state | Pass data per call or pick an appropriate scope |
| Using test doubles absent from the production graph yet treating them as complete testing | Misses bugs in real adapters and real wiring | Add startup/configuration tests and integration tests where needed |

### How does a service locator differ from a composition root?

Both may know how to find or create objects, yet **where they are used** differs. A composition root supplies all dependencies when constructing the service. A service locator is called **from inside business code** while the service is executing, so the constructor signature no longer reflects everything the service needs.

```java
// Anti-pattern illustration; GlobalContainer is not part of the standard Java library.
void issue(...) {
    ReceiptSender sender = GlobalContainer.get(ReceiptSender.class);
    // ...
}
```

Having a registry to serve bootstrap does not automatically cause trouble; the problem arises when **business classes depend on a global lookup mechanism** instead of being explicitly given collaborators.

### Should framework annotations be placed on services?

Some frameworks recognize `@Inject`, `@Autowired`, or equivalents to build the graph. Those are **metadata/runtime mechanisms**, not a prerequisite for good DI. When using a container, you still must decide contracts, adapters, scopes, and configuration points. Annotation-free constructor injection in plain Java is the foundation for understanding those decisions before handing assembly off to a framework.

## 11. Migrating an application that creates its own dependencies to manual DI

You can migrate incrementally, one use case at a time:

1. **Isolate a business class coupled to infrastructure.** Mark adapter `new` calls, environment variable reads, config file reads, and service locator calls.
2. **Identify the consumer's needs.** Instead of copying every SDK method, define contracts tailored to business logic, with clear inputs, outputs, and error rules.
3. **Move implementation selection outward.** Create a composition root for the current startup path. The root reads config and instantiates adapters.
4. **Replace internal creation with constructor injection.** The service accepts required dependencies and checks `null`/invariants on creation.
5. **Wire the graph from dependencies up to consumers.** Create repositories/senders/policies first, then create services and handlers using them. Avoid exposing partially constructed objects externally before they are valid.
6. **Clarify sharing and lifecycle.** Which instances are shared, which are per-request, which resources need closing? Record the decisions in bootstrap or an appropriate factory.
7. **Retest business logic with fakes.** Exercise success paths, invalid data rejection, and dependency failure cases separately.
8. **Verify the real startup path.** Confirm bootstrap supplies all dependencies, picks the right adapter per environment, and fails fast with clear diagnostics on bad config.
9. **Migrate to a DI container only if truly needed.** When the graph is large, a container can cut repetitive wiring code. The contracts and boundaries you designed retain their value.

During migration, **you do not need to ban every `new` call in business code**: creating entities or value objects is normal. Prioritize extracting dependencies that connect to infrastructure, hold long-lived state, or need swapping for tests.

## 12. Self-check

**Scenario A.** `OrderService` accepts `OrderRepository` via its constructor, yet inside `placeOrder` it calls `new SmtpNotifier(System.getenv("SMTP_HOST"))`. Has this class completely separated assembly?

**Hint:** No. The repository is injected, while the notifier is still selected and created inside the service. Define an appropriate notification contract, inject it via the constructor, and instantiate the SMTP adapter at the root.

**Scenario B.** Both `InvoiceService` and `InvoiceQueryService` accept `InvoiceRepository`. The root creates **two** different `InMemoryInvoiceRepository` instances and passes one to each. A newly issued invoice cannot be found via the query service. Where is the bug?

**Hint:** Each repository has its own internal data map. If both services must share state, the root needs to create one instance and pass that exact instance to both. Contrast this with repositories pointing to the **same real database**, where using two different adapter objects does not necessarily create two separate data sources.

**Scenario C.** A team moves the tax calculation formula into `Main` so `InvoiceService` only has to call the repository. Is this the right way to separate business logic from configuration?

**Hint:** No. Tax formulas and policies are business decisions. The root can choose or create a `TaxPolicy` from valid configuration, while the content of the rule belongs in the appropriate business component.

**Scenario D.** A component has no annotations, receives all collaborators through its constructor, and `Main` wires them with `new`. Is this DI?

**Hint:** Yes. This is **manual DI**, with no container needed. You can evaluate it by how contracts are designed, where implementations are chosen, and whether dependencies are made explicit.

**Scenario E.** `issue` saves the invoice and then sends a receipt; sending the receipt fails. Does moving the sender to the composition root eliminate inconsistencies?

**Hint:** No. That is a consistency problem for a process with multiple side effects. You need an appropriate error policy, state tracking, and delivery mechanism; DI does not automatically perform rollback or retries.

## 13. Key Takeaways

- **Business classes decide what to do and by which rules; the composition root decides which objects to use and how to create/wire them.**
- **Constructor injection** reveals required collaborators, allows swapping adapters without modifying business code, and supports testing in plain Java.
- **Good contracts** describe the consumer's needs and behavioral rules; interfaces are merely the Java tool to express them.
- **The composition root is allowed to know concrete classes and call `new`.** What matters is that infrastructure selection decisions are not scattered across services.
- **How objects are created and shared is a lifecycle decision.** Scope, thread-safety, per-request state, and resource ownership must be explicitly defined.
- **A DI container automates assembly; it does not replace design.** Mastering manual DI helps you understand and diagnose containers later.

Whenever you add a new dependency, ask yourself: **“Is this a capability the business class needs to use, or a decision about how the application initializes and provides that capability?”** Being able to answer that question is the first step toward keeping the boundary between business logic and assembly configuration clear.
