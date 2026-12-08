# Building an Object Chain from Foundational Components to High-Level Services

In **manual Dependency Injection (DI)**, the programmer creates objects, chooses implementations, and passes them via constructors or methods. The challenge appears when a high-level service needs other services, and those services in turn need lower-level resources or adapters. At that point, the application must construct a **dependency chain from the bottom up** in an intentional order.

For example, a customer registration feature needs:

- A customer storage repository;
- An audit logger to record save operations;
- A component to send confirmation notifications;
- A business service coordinating the registration;
- A controller receiving requests and invoking the service.

Putting all object-creation statements inside each business class makes swapping implementations difficult, complicates testing, invites duplicate instances, and obscures where resources should be closed. This lesson uses **plain Java** to practice **constructor injection**, organize a **composition root**, manage **scope/lifecycle**, and verify assembly before scaling up to a DI container.

## 1. Understanding “building from the bottom up” via a dependency graph

Suppose the classes relate as follows:

- `RegistrationController` needs `RegistrationService`;
- `RegistrationService` needs `CustomerRepository` and `ConfirmationSender`;
- `AuditedCustomerRepository` implements `CustomerRepository`, needing an underlying storage repository and an `AuditSink`;
- `InMemoryCustomerRepository`, `ConsoleConfirmationSender`, and `FileAuditSink` are adapters that can be created directly.

A **consumer → dependency** graph looks like this:

```mermaid
flowchart TD
    Controller["RegistrationController<br/>high-level"]
    Service["RegistrationService<br/>business"]
    Audited["AuditedCustomerRepository<br/>decorator"]
    Sender["ConsoleConfirmationSender<br/>adapter"]
    Store["InMemoryCustomerRepository<br/>adapter"]
    Audit["FileAuditSink<br/>file resource"]

    Controller -->|"needs"| Service
    Service -->|"CustomerRepository"| Audited
    Service -->|"ConfirmationSender"| Sender
    Audited -->|"CustomerRepository"| Store
    Audited -->|"AuditSink"| Audit
```

Arrows in the diagram indicate that **the object at the tail of an arrow needs the object at the head of the arrow**. Therefore, when building the graph, the right creation order goes **from nodes needing no dependencies up toward the consumers above**:

| Stage | Objects created | Already needed |
| --- | --- | --- |
| 1. Foundation | `FileAuditSink`, `InMemoryCustomerRepository`, `ConsoleConfirmationSender` | Path configuration or initial data |
| 2. Composed adapter | `AuditedCustomerRepository` | Base repository and audit sink |
| 3. Business | `RegistrationService` | Audit-wrapped repository and sender |
| 4. Application entry point | `RegistrationController` | Registration service |

This is a **directed graph**; in typical constructor injection setups, object construction requires a valid order with no unresolved constructor dependency cycles. The “bottom → up” chain does not have to be a single straight line: multiple independent branches can be built first and then joined into one service.

**Creating foundational objects first** refers only to assembly order. **Runtime call flow** usually runs in the opposite direction, from the controller down to the service and then to adapters.

## 2. Distinguishing three roles before writing `new`

| Role | Responsibility | Should it know concrete infrastructure adapters? |
| --- | --- | --- |
| **Business consumer** | Uses storage, sending, and auditing capabilities | Usually no; accepts ports/interfaces |
| **Port/contract** | Describes operations the consumer requires | Does not need to know implementations |
| **Composition root** | Picks implementations, creates instances, wires dependencies, manages lifecycles | Yes; this is where concrete classes must be known |

In the example, `RegistrationService` only accepts:

```java
RegistrationService(CustomerRepository repository,
                    ConfirmationSender sender) {
    this.repository = java.util.Objects.requireNonNull(repository);
    this.sender = java.util.Objects.requireNonNull(sender);
}
```

This reveals **what capabilities the service needs** to operate. It does not need to know whether the repository stores data in RAM, a file, or a database. The wiring component decides which implementation to use.

The difference in mindset:

```java
// Tightly coupled approach: the service instantiates a concrete dependency itself.
final class CoupledRegistrationService {
    private final CustomerRepository repository =
            new InMemoryCustomerRepository();
}
```

```java
// Decoupled approach: the dependency is supplied from outside.
final class RegistrationService {
    private final CustomerRepository repository;

    RegistrationService(CustomerRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }
}
```

*The two snippets above illustrate constructor organization and are not a complete program; the standalone compilable example is in section 3.*

Even with manual DI, `new` is still needed somewhere. The **composition root** is precisely where `new` is intentionally called and instances are passed in, leaving business classes focused on their own behavior.

## 3. Plain Java example: building the adapter → service → controller chain

Problem: receive a customer registration request, save data, record an audit event, and send a confirmation. We write everything in one file so it runs standalone. The system uses an in-memory repository to avoid database setup; the audit sink writes to a file to clearly illustrate **resource ownership and closing**.

Create `ManualObjectChainDemo.java`:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class ManualObjectChainDemo {

    // Business data type.
    static final class Customer {
        private final String id;
        private final String email;

        Customer(String id, String email) {
            if (id == null || id.isBlank()
                    || email == null || email.isBlank()) {
                throw new IllegalArgumentException(
                        "id and email must not be blank");
            }
            this.id = id;
            this.email = email;
        }

        String id() {
            return id;
        }

        String email() {
            return email;
        }
    }

    // Contracts required by the consuming layer.
    interface CustomerRepository {
        void save(Customer customer);
    }

    interface AuditSink {
        void append(String event);
    }

    interface ConfirmationSender {
        void sendWelcome(Customer customer);
    }

    // Foundation layer 1: in-memory storage adapter.
    static final class InMemoryCustomerRepository
            implements CustomerRepository {
        private final Map<String, Customer> customers = new HashMap<>();

        @Override
        public void save(Customer customer) {
            Objects.requireNonNull(customer, "customer");
            if (customers.putIfAbsent(customer.id(), customer) != null) {
                throw new IllegalArgumentException(
                        "Customer ID already exists: " + customer.id());
            }
        }

        int count() {
            return customers.size();
        }
    }

    // Foundation layer 2: file-writing audit adapter.
    static final class FileAuditSink implements AuditSink, AutoCloseable {
        private final BufferedWriter writer;

        FileAuditSink(Path path) throws IOException {
            writer = Files.newBufferedWriter(
                    path,
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND);
        }

        @Override
        public void append(String event) {
            try {
                writer.write(event);
                writer.newLine();
                writer.flush();
            } catch (IOException error) {
                throw new UncheckedIOException(error);
            }
        }

        @Override
        public void close() throws IOException {
            writer.close();
        }
    }

    // Foundation layer 3: notification adapter.
    static final class ConsoleConfirmationSender
            implements ConfirmationSender {
        @Override
        public void sendWelcome(Customer customer) {
            System.out.println(
                    "Send confirmation to " + customer.email());
        }
    }

    // Middle layer: decorator built on two existing dependencies.
    static final class AuditedCustomerRepository
            implements CustomerRepository {
        private final CustomerRepository delegate;
        private final AuditSink audit;

        AuditedCustomerRepository(CustomerRepository delegate,
                                  AuditSink audit) {
            this.delegate =
                    Objects.requireNonNull(delegate, "delegate");
            this.audit = Objects.requireNonNull(audit, "audit");
        }

        @Override
        public void save(Customer customer) {
            delegate.save(customer);
            audit.append("CUSTOMER_CREATED " + customer.id());
        }
    }

    // Business layer uses only ports; unaware of file/console/HashMap.
    static final class RegistrationService {
        private final CustomerRepository repository;
        private final ConfirmationSender sender;

        RegistrationService(CustomerRepository repository,
                            ConfirmationSender sender) {
            this.repository =
                    Objects.requireNonNull(repository, "repository");
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        Customer register(String id, String email) {
            Customer customer = new Customer(id, email);
            repository.save(customer);
            sender.sendWelcome(customer);
            return customer;
        }
    }

    // High-level layer receiving a request via method arguments in this example.
    static final class RegistrationController {
        private final RegistrationService registration;

        RegistrationController(RegistrationService registration) {
            this.registration =
                    Objects.requireNonNull(registration, "registration");
        }

        String handle(String id, String email) {
            Customer customer = registration.register(id, email);
            return "CREATED:" + customer.id();
        }
    }

    public static void main(String[] args) throws IOException {
        // COMPOSITION ROOT: configure and create dependencies from bottom up.
        Path auditPath = Path.of("registration-audit.log");

        // Root owns the sink and closes it when no consumers remain active.
        try (FileAuditSink auditSink = new FileAuditSink(auditPath)) {
            CustomerRepository baseRepository =
                    new InMemoryCustomerRepository();

            ConfirmationSender sender =
                    new ConsoleConfirmationSender();

            CustomerRepository auditedRepository =
                    new AuditedCustomerRepository(
                            baseRepository, auditSink);

            RegistrationService service =
                    new RegistrationService(auditedRepository, sender);

            RegistrationController controller =
                    new RegistrationController(service);

            System.out.println(
                    controller.handle("C-001", "learner@example.test"));
        }
    }
}
```

Run with **JDK 11 or later**:

```bash
javac ManualObjectChainDemo.java
java ManualObjectChainDemo
```

Console output:

```text
Send confirmation to learner@example.test
CREATED:C-001
```

The file `registration-audit.log` gains the following line in the current directory:

```text
CUSTOMER_CREATED C-001
```

The example uses `StandardOpenOption.APPEND`, so multiple runs append more audit lines. `InMemoryCustomerRepository` lives only for a single program run; customer data **is not persisted durably**.

### 3.1. Reading each step in the composition root

The five groups of operations in `main` are, in order:

1. **Prepare configuration:** determine `auditPath`.
2. **Create foundational adapters:** open `FileAuditSink`, create `InMemoryCustomerRepository` and `ConsoleConfirmationSender`.
3. **Create composed component:** pass the base repository and audit sink to `AuditedCustomerRepository`.
4. **Create business service:** pass the wrapped repository and sender to `RegistrationService`.
5. **Create high-level entry point:** pass the service to `RegistrationController`; only then handle the request.

No constructor has to “go find” dependencies through global variables or a service locator. Each constructor receives the exact objects that the wiring code **already created**.

### 3.2. One object can be referenced through multiple types

In `main`:

```java
CustomerRepository baseRepository =
        new InMemoryCustomerRepository();

CustomerRepository auditedRepository =
        new AuditedCustomerRepository(baseRepository, auditSink);
```

`baseRepository` and `auditedRepository` both have the declared type `CustomerRepository`, yet they are **two different instances**. The repository passed into `RegistrationService` is the **decorator**, while inside the decorator lies a reference to the base repository.

This construction does not create a “copy” of the base repository when passing it into the constructor. Java copies the **reference value**, connecting the objects into a clear graph.

Instance graph after assembly:

```mermaid
flowchart TD
    Root["main / composition root"]
    Controller["controller#1"]
    Service["service#1"]
    Decorator["auditedRepository#1"]
    Base["baseRepository#1"]
    Audit["auditSink#1"]
    Sender["sender#1"]

    Root -.->|"creates"| Audit
    Root -.->|"creates"| Base
    Root -.->|"creates"| Sender
    Root -.->|"creates"| Decorator
    Root -.->|"creates"| Service
    Root -.->|"creates"| Controller
    Controller -->|"registration"| Service
    Service -->|"repository"| Decorator
    Service -->|"sender"| Sender
    Decorator -->|"delegate"| Base
    Decorator -->|"audit"| Audit
```

**Distinguishing the two edge types in the diagram:** dashed lines from the root denote **creation/wiring responsibility**; solid lines between objects denote **references held in fields**. The root does not have to be a separate heap object holding fields pointing to every dependency; in the example, it is the `main` code block holding local variables.

## 4. Why does graph construction order matter?

Java requires a local variable to be definitely assigned before it is used. That catches simple ordering errors easily:

```java
// Example DOES NOT COMPILE because service is not yet declared.
RegistrationController controller =
        new RegistrationController(service);

RegistrationService service = /* created later */;
```

More subtle wiring bugs, however, often **still compile**. For example:

```java
// Type-valid Java, yet accidentally bypasses the audit decorator.
CustomerRepository baseRepository =
        new InMemoryCustomerRepository();
CustomerRepository auditedRepository =
        new AuditedCustomerRepository(baseRepository, auditSink);

// WRONG per business requirements: passes base instead of audited.
RegistrationService service =
        new RegistrationService(baseRepository, sender);
```

This illustration uses `auditSink` and `sender` variables already in scope. The constructor accepts `CustomerRepository`, so both `baseRepository` and `auditedRepository` are valid by type. The compiler cannot know the business requirement that **every save operation must pass through the audit decorator**.

That is why after building an object chain, you must check all three:

- **Graph structure:** whether the right instance was passed to the right consumer.
- **Behavior:** whether operations pass through all required adapters.
- **Lifecycle:** whether objects remain valid while consumers use them.

## 5. A composition root is not a DI container

Manual DI can be just a few `new` lines in `main`. For larger applications, the root can consist of small initialization methods or factories to keep `main` readable:

```java
// Conceptual example of organizing bootstrap; not part of the runnable file in section 3.
static RegistrationController buildController(
        CustomerRepository repository,
        ConfirmationSender sender) {

    RegistrationService service =
            new RegistrationService(repository, sender);

    return new RegistrationController(service);
}
```

This function merely **assembles high-level classes** from already-prepared dependencies. It requires no framework, annotations, or auto-configuration.

**IoC** in this context means: `RegistrationService` does not control choosing and creating the repository/sender itself; that authority resides at the root. **DI** is the act of supplying those objects through the constructor.

Later on, a DI container can automatically:

- Resolve constructor dependencies;
- Select bindings between interfaces and implementations;
- Instantiate objects according to scope;
- Track resources suited to its lifecycle management mechanism.

However, a container cannot fix **wrong contracts, wrong scopes, or choosing the wrong implementation**. Understanding manual DI helps you read and verify those decisions when using a framework.

## 6. Building from independent branches—don't mistake a graph for a flat list

The example's composition root has multiple branches:

```text
FileAuditSink ───────┐
                     v
InMemoryRepository -> AuditedRepository ──┐
                                         v
ConsoleConfirmationSender ─────────────> RegistrationService
                                         |
                                         v
                                RegistrationController
```

`InMemoryCustomerRepository` and `ConsoleConfirmationSender` can be instantiated in either order because they **do not depend on each other**. `AuditedCustomerRepository` must wait for both the base repository and the audit sink, while `RegistrationService` must wait for the decorator and the sender.

In graph theory, a valid initialization order corresponds to a **topological order** of a directed acyclic dependency graph. You do not need to implement a sorting algorithm when writing a handful of manual `new` lines; just follow the rule: **create dependencies before their consumers**.

If a graph has a constructor cycle:

```text
A needs B to be constructed
B needs A to be constructed
```

you cannot simply finish creating A before B while simultaneously finishing B before A. This is typically a signal to revisit responsibility boundaries, extract a third interface, emit events, or change how they collaborate. Some frameworks offer lazy/provider techniques for specific cases, yet **hiding a cycle behind deferred creation does not by itself prove a good design**.

## 7. Deciding whether to share or create fresh: scope lives in the graph

Compare two ways of wiring the same type:

```java
CustomerRepository shared = new InMemoryCustomerRepository();

RegistrationService first =
        new RegistrationService(shared, sender);
RegistrationService second =
        new RegistrationService(shared, sender);
```

Both services **hold the exact same repository instance**: `firstRepository == secondRepository` is `true` if you could inspect both fields. If you create a `new InMemoryCustomerRepository()` for each constructor, they are **different instances**, and data saved in one does not automatically appear in the other.

| Construction approach | Characteristic | Consequence |
| --- | --- | --- |
| Create one instance, inject into multiple consumers | Shared | Shares state, resources, and initialization cost |
| Each consumer receives a distinct `new` | Isolated | Isolates state, though increases instance count |
| Create per request/operation | Short scope | Requires explicit scope creation and termination points |
| Root creates a long-lived service holding a short-lived dependency | Risks becoming a **captive dependency** | Consumer may retain an expired resource |

“Singleton” in a container context usually means a single instance shared **within a defined management scope of the container**; it does not automatically guarantee thread safety. `InMemoryCustomerRepository` in this lesson uses `HashMap` and **is not designed for concurrent writes from multiple threads**. Moving into a web server handling parallel requests requires an appropriate adapter or synchronization mechanism.

In manual DI, **the author of the composition root defines scope through where objects are created and reused**.

## 8. Ownership and resource closing order

In the example, `FileAuditSink` owns `BufferedWriter` and implements `AutoCloseable`. Higher layers only see the `AuditSink.append` contract and therefore have neither reason nor API to close the writer themselves.

```java
try (FileAuditSink auditSink =
        new FileAuditSink(Path.of("registration-audit.log"))) {

    CustomerRepository base = new InMemoryCustomerRepository();
    CustomerRepository audited =
            new AuditedCustomerRepository(base, auditSink);

    RegistrationService service =
            new RegistrationService(
                    audited, new ConsoleConfirmationSender());

    service.register("C-002", "reader@example.test");
} // Root closes auditSink after consumers finish using it.
```

A good convention is: **a component receiving a dependency to use does not implicitly become the owner of that resource**. For shared adapters, the root or a scope owner must control when closing occurs.

`try-with-resources` is especially useful when bootstrap fails partway through: if `auditSink` opened successfully but a subsequent constructor or operation throws an exception inside the block, Java still attempts to close `auditSink` on exit.

When the root owns **multiple resources** that need closing, you can declare multiple resources in the same `try-with-resources`; Java closes them in **reverse order of declaration**:

```java
try (ResourceA first = openA();
     ResourceB second = openB(first)) {
    // Use both.
} // second.close() then first.close().
```

*`ResourceA`, `ResourceB`, and `openA/openB` are illustrative symbols; define them in a real application.* Reverse order usually suits cases where a higher-level resource depends on a foundational one, though you must still verify each adapter's closing contract.

**Note on multi-step failures:** in the example, saving to memory completes before writing the audit and sending the notification. If auditing or sending fails, the operation does not automatically roll back `save`. In real systems with consistency requirements, design transactions, retries, idempotency, or an outbox explicitly. DI solves **how collaborators are wired**, not business atomicity.

## 9. Testing the object chain with plain Java

Because `RegistrationService` receives `CustomerRepository` and `ConfirmationSender` through its constructor, tests can assemble a **small graph** with contract-compliant fakes. There is no need to initialize file or console adapters.

Create `ManualObjectChainTest.java` in the same directory as `ManualObjectChainDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class ManualObjectChainTest {

    static final class RecordingRepository
            implements ManualObjectChainDemo.CustomerRepository {

        private final List<String> calls;
        private final boolean fail;

        RecordingRepository(List<String> calls, boolean fail) {
            this.calls = calls;
            this.fail = fail;
        }

        @Override
        public void save(ManualObjectChainDemo.Customer customer) {
            calls.add("save:" + customer.id());
            if (fail) {
                throw new IllegalStateException("Simulated save failure");
            }
        }
    }

    static final class RecordingSender
            implements ManualObjectChainDemo.ConfirmationSender {

        private final List<String> calls;

        RecordingSender(List<String> calls) {
            this.calls = calls;
        }

        @Override
        public void sendWelcome(ManualObjectChainDemo.Customer customer) {
            calls.add("notify:" + customer.id());
        }
    }

    public static void main(String[] args) {
        List<String> calls = new ArrayList<>();

        // Build a graph dedicated to the test.
        var repository = new RecordingRepository(calls, false);
        var sender = new RecordingSender(calls);
        var service = new ManualObjectChainDemo.RegistrationService(
                repository, sender);
        var controller = new ManualObjectChainDemo.RegistrationController(
                service);

        String result = controller.handle("C-101", "test@example.test");

        if (!"CREATED:C-101".equals(result)
                || !List.of("save:C-101", "notify:C-101").equals(calls)) {
            throw new AssertionError("Unexpected registration behavior");
        }

        // If saving fails, sender must not be called.
        List<String> failureCalls = new ArrayList<>();
        var failingService = new ManualObjectChainDemo.RegistrationService(
                new RecordingRepository(failureCalls, true),
                new RecordingSender(failureCalls));
        var failingController =
                new ManualObjectChainDemo.RegistrationController(
                        failingService);

        boolean failed = false;
        try {
            failingController.handle("C-102", "test@example.test");
        } catch (IllegalStateException expected) {
            failed = true;
        }

        if (!failed
                || !List.of("save:C-102").equals(failureCalls)) {
            throw new AssertionError(
                    "Notification must not run after save failure");
        }

        System.out.println("PASS");
    }
}
```

Run with JDK 11 or later:

```bash
javac ManualObjectChainDemo.java ManualObjectChainTest.java
java ManualObjectChainTest
```

Expected output:

```text
PASS
```

This test checks **call ordering** and the **failure path** through the service/controller. It opens no files because the test graph does not use `FileAuditSink`. This is the payoff of separating business logic from adapter selection at the composition root.

To test **wiring of the actual graph** (distinct from unit testing the service), you can check right inside a bootstrap method that `RegistrationService` receives `AuditedCustomerRepository` instead of the base repository. When fields are kept `private`, prefer keeping references at bootstrap and using fakes/spies to observe behavior; do not expose all internal state of a service solely for one test.

### 9.1. How to verify the right graph rather than just the right type

One way to integration-check with a simulated audit is:

```java
// Illustrative code: uses interfaces/classes from the main example.
List<String> events = new ArrayList<>();

AuditSink fakeAudit = events::add;
CustomerRepository base = new InMemoryCustomerRepository();
CustomerRepository audited =
        new AuditedCustomerRepository(base, fakeAudit);

RegistrationService service = new RegistrationService(
        audited, customer -> { /* do not send real notifications */ });

service.register("C-201", "test@example.test");

if (!events.equals(List.of("CUSTOMER_CREATED C-201"))) {
    throw new AssertionError("Audit decorator was bypassed");
}
```

*This snippet assumes a context that can access the nested types of `ManualObjectChainDemo` (or qualifies their names), with `java.util.List` and `java.util.ArrayList` imported.* Checking the audit catches wiring mistakes that bypass the decorator even though the constructor still receives a valid `CustomerRepository` type.

The two test layers complement each other:

- **Business unit tests** use fake ports to test logic against contracts.
- **Wiring/integration tests** check how the root selects adapters, wrappers, and call ordering in the assembled real graph.

## 10. Moving from a fixed chain to configuration-driven selection

When there are multiple environments, the composition root can select adapters based on configuration; the business class continues receiving the **same port**:

```java
// Illustrative bootstrap pattern; JDBC class and config are not yet defined.
CustomerRepository baseRepository;

if (config.useInMemory()) {
    baseRepository = new InMemoryCustomerRepository();
} else {
    baseRepository = new JdbcCustomerRepository(config.dataSource());
}

CustomerRepository auditedRepository =
        new AuditedCustomerRepository(baseRepository, auditSink);

RegistrationService service =
        new RegistrationService(auditedRepository, sender);
```

Things to preserve as you scale:

1. **Every configuration branch produces a valid dependency** and satisfies the same contract.
2. **Every resource has a clear owner**; especially data sources, HTTP clients, or connection pools.
3. **Do not leak environment conditionals into business services.** A service does not need to check `useInMemory()` to know how to save.
4. **Do not omit required decorators/policies** on one configuration branch.
5. **Initialization failures must report clearly** at bootstrap; do not keep running with unconfigured or `null` dependencies.

Splitting bootstrap into small factories can keep the composition root shorter. Yet if each factory quietly pulls dependencies from static variables or a global registry, dependency relationships become hidden again. Pass required dependencies explicitly via constructors/parameters.

## 11. Common pitfalls when building chains manually

| Symptom | Practical problem | Resolution |
| --- | --- | --- |
| Every consumer calls `new` on a repository | Unintended multiple instances, isolated state | Root creates and injects with the right scope |
| Service calls `GlobalRegistry.get(...)` | Dependencies and configuration are hidden | Constructor injection |
| Passing base repository instead of decorator | Audit/policy bypassed despite matching type | Check graph and behavior |
| Creating service before its dependencies | Wrong wiring order | Build bottom-up from foundation to high level |
| Constructor A needs B, B needs A | Dependency cycle | Revisit responsibilities and contracts |
| Closing a client/file inside a borrowing consumer | Resource closed prematurely | Only the owner/scope closes |
| Root forgets to close resource | Resources held after use finishes | `try-with-resources` or explicit shutdown mechanism |
| Singleton holds a per-request dependency | Captive dependency, stale state used | Create per scope or inject a factory |
| Testing only with fakes without checking adapters | Data conversion or error handling may differ in real execution | Contract tests and integration tests |
| Same adapter used concurrently without thread safety | Race conditions, corrupted data | Pick suitable scope or implementation |

A sign of an overly complex graph is when the composition root has to know too many details and constantly fight dependency cycles. This may be a chance to review **responsibility boundaries between components**, not necessarily a reason to switch immediately to a container.

## 12. Practical workflow for a new dependency chain

When adding a feature to a Java project:

1. **List the high-level components that need to work.** Such as controllers, application services, or scheduled jobs.
2. **Trace dependencies downward.** For each constructor, ask which ports it requires and which adapters implement those ports.
3. **Sketch the consumer → dependency graph.** Identify foundational resources, shared components, decorators, and request-specific scopes.
4. **Identify owners and lifecycles.** Which component closes files/clients/pools; which objects are shared; are any short-lived dependencies retained too long?
5. **Create bottom-up from leaves to root at the composition root.** Build foundation first, then decorators, services, and entry points.
6. **Verify implementation selection and wiring edges.** Use fakes/spies to detect passing the wrong object of the same interface.
7. **Test with plain Java.** Verify behavior, errors, and key invariants. Then add integration tests for real infrastructure.
8. **Adopt a DI container only when there is clear value.** A container can reduce wiring work, yet decisions on contracts, scopes, and ownership must still be sound.

### Exercises

**Exercise 1 — Draw the graph.** Redraw the `RegistrationController → RegistrationService → AuditedCustomerRepository` diagram, along with the `InMemoryCustomerRepository` and `FileAuditSink` branches. Mark which component holds references and which owns the file resource.

**Exercise 2 — Bypassing a decorator.** Change the first argument of `RegistrationService` to `baseRepository` instead of `auditedRepository`. Predict how the console and audit file outputs change. Propose a test that prevents this mistake.

**Exercise 3 — Scope and state.** Create two `RegistrationService` instances with two different `InMemoryCustomerRepository` instances. Register the same ID in each service. Compare the behavior with the case where both services use the same repository.

**Exercise 4 — Add a foundational dependency.** Create a `ClockPort` interface with `Instant now()`; inject it into `RegistrationService` to record the registration timestamp. At which stage must the composition root create the extra object? During tests, how do you supply a fixed timestamp?

**Exercise 5 — Lifecycle.** Replace `FileAuditSink` with a fake `AutoCloseable` that counts how many times it is closed. Verify the owner closes it after the service finishes using it and does not close it twice. Trigger an error inside the `try-with-resources` block and determine when `close` is called.

## 13. Key Takeaways

**Manual DI is the process of building an object graph using explicit Java code.** Starting from configuration and foundational adapters, you create composed components, then pass them up to services and entry points via constructor injection. Creation order must respect dependency edges, while creating fresh versus sharing determines each instance's scope and state.

**The composition root** retains implementation selection and manages the resources it owns. **Inversion of Control** lets business classes focus on using contracts rather than creating, looking up, or closing external dependencies themselves. Once you can test an object chain in plain Java, moving to a DI container later mainly changes how assembly is automated, while the principles of dependency direction, lifecycle, and behavior remain the same.
