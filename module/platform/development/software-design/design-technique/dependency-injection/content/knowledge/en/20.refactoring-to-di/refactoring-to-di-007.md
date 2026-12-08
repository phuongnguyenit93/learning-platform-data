# Splitting Classes with Too Many Dependencies Along Real Responsibilities

When adopting **Dependency Injection (DI)**, a class that previously instantiated dozens of collaborators via `new` must declare them in its constructor. This is progress because dependencies become explicit and replaceable in tests. Yet a long constructor also sometimes exposes an **existing design issue**: the class carries multiple responsibilities that do not genuinely belong to one cohesive unit.

For example, a `CustomerAdministrationService` registers customers, generates reports, deactivates accounts, sends emails, and records audits. After switching to constructor injection, it might take eight dependencies. The fix should not merely be packing eight dependencies into a `Dependencies` object or `ServiceLocator` so the constructor looks shorter. Instead, ask: **which behaviors change for the same reason, use the same group of collaborators, and belong together?**

The lesson **"Splitting Classes with Too Many Dependencies Along Real Responsibilities"** belongs to the **Refactoring to DI** chapter of the **DEPENDENCY_INJECTION** module. We will practice identifying responsibilities, splitting into use-case-aligned services, preserving contracts and behavior, wiring at the **composition root**, testing in plain Java, and only then considering a DI container.

## 1. Too many constructor dependencies is a signal, not a verdict

Suppose a constructor takes eight parameters:

```java
// Illustrative legacy API shape; not a standalone runnable example.
CustomerAdministrationService(
        CustomerCreator creator,
        CustomerReader reader,
        CustomerDeactivator deactivator,
        RegistrationPolicy registrationPolicy,
        WelcomeSender welcomeSender,
        AuditTrail auditTrail,
        ReportOutput reportOutput,
        java.time.Clock clock
) {
    // Assign dependencies to fields...
}
```

Clearly the code is **hard to read and instantiate**, yet we cannot conclude the class is wrong solely from the number eight. A composition root or a coordinator with a unified responsibility may legitimately need many collaborators. Conversely, a class taking only three dependencies can still violate design principles if it mixes three unrelated domains.

**Counting dependencies is a signal-finding step, not the sole criterion for splitting a class.**

Stronger warning signs:

- Methods **use nearly disjoint subsets of dependencies**.
- Behaviors change on different business requests or release schedules.
- Unit tests for a single method must construct many unrelated fakes.
- Changing a report output format forces editing or redeploying the registration class.
- Access permissions or scopes of dependencies differ sharply.
- The class orchestrates workflows while also building SQL, creating HTTP clients, formatting files, and managing resources.
- The constructor grows with every feature without a unified responsibility boundary to explain it.

### 1.1. What does "single responsibility" mean?

In practice, the **Single Responsibility Principle (SRP)** should be understood through **reasons to change** and **maintaining a cohesive behavior**, not "every class has only one method."

For example:

| Behavior group | Primary reason to change | Needed dependencies |
| --- | --- | --- |
| Customer registration | Registration policy, welcome notice, account persistence | `CustomerCreator`, `RegistrationPolicy`, `WelcomeSender`, `AuditTrail` |
| Customer reporting | Data export needs and report formatting | `CustomerReader`, `ReportOutput` |
| Account deactivation | Closure rules, timestamps, and auditing | `CustomerDeactivator`, `Clock`, `AuditTrail` |

From this table, the three groups have **relatively independent goals and change drivers**, even though all touch "customers." Sharing a storage object or writing to the same audit sink does not force them into one class.

### 1.2. Why does DI make the issue clearer?

Before DI, code could hide dependencies inside methods:

```java
void generateReport() {
    var repository = new JdbcCustomerRepository(...);
    var writer = new CsvReportWriter(...);
    // ...
}
```

After DI, the constructor forces `CustomerReader` and `ReportOutput` into view. That is a benefit of DI: **dependencies surface on the API**. When that list no longer reflects a cohesive responsibility, it is time to re-evaluate the design rather than concealing it.

## 2. Build a "behavior-to-dependency map" before editing code

A practical way to spot split boundaries is building a **method × dependency matrix**. A `✓` means the method directly needs that capability.

| Method in large class | Creator | Reader | Deactivator | Policy | Welcome | Audit | Report | Clock |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `register(id, email)` | ✓ | | | ✓ | ✓ | ✓ | | |
| `generateReport()` | | ✓ | | | | | ✓ | |
| `deactivate(id)` | | | ✓ | | | ✓ | | ✓ |

The matrix reveals three distinct clusters. This is helpful evidence for asking "should we split?", not an automatic algorithmic conclusion. You must also inspect **data invariants, transaction boundaries, resource ownership, and requirements that evolve together**.

Visualized as diagrams:

```mermaid
flowchart TD
    Big["CustomerAdministrationService<br/>8 dependencies"]
    Create["CustomerCreator"]
    Read["CustomerReader"]
    Deactivate["CustomerDeactivator"]
    Policy["RegistrationPolicy"]
    Mail["WelcomeSender"]
    Audit["AuditTrail"]
    Report["ReportOutput"]
    Clock["Clock"]
    Big --> Create
    Big --> Read
    Big --> Deactivate
    Big --> Policy
    Big --> Mail
    Big --> Audit
    Big --> Report
    Big --> Clock
```

**Target boundaries after refactoring:**

```mermaid
flowchart TB
    Register["RegisterCustomer<br/>registration"]
    Reporter["CustomerReport<br/>reporting"]
    Deactivator["DeactivateCustomer<br/>deactivation"]
    Creator["CustomerCreator"]
    Reader["CustomerReader"]
    Status["CustomerDeactivator"]
    Policy["RegistrationPolicy"]
    Welcome["WelcomeSender"]
    Audit["Shared AuditTrail"]
    Output["ReportOutput"]
    Clock["Clock"]

    Register --> Creator
    Register --> Policy
    Register --> Welcome
    Register --> Audit
    Reporter --> Reader
    Reporter --> Output
    Deactivator --> Status
    Deactivator --> Clock
    Deactivator --> Audit
```

After splitting, **all three services can still share one data store adapter**, with each service seeing only a **narrow port** matching its needs. The composition root supplies the same adapter to the appropriate ports.

## 3. Questions to locate real responsibility boundaries

Before splitting a class, answer:

1. **Who requests changes to each feature?** The registration team, reporting team, or account operations?
2. **Which code usually changes together?** If changing report formatting never touches registration, that signals a split.
3. **Which invariants do methods maintain together?** If an atomic transactional invariant must hold, do not split carelessly and break the transaction boundary.
4. **Which dependencies serve only one behavior group?** Those are candidates for the new class's constructor.
5. **Which dependencies are genuinely shared resources?** For instance, a repository adapter or audit sink: the root can share one instance without forcing all use cases into one class.
6. **Do any objects hold per-request state?** Never turn a request session into a shared singleton just for injection convenience.
7. **Who calls the current public API?** Do we need a compatibility facade during transition?
8. **Which critical behaviors do existing tests protect?** Preserve characterization tests before moving code.

Mechanically splitting by tiny verbs (one class per method) can cause over-fragmentation. The right unit is usually a **use case with a clear goal**, a cohesive domain group, or a specialized technical collaborator, depending on context.

## 4. Before refactoring: a service accepting too many dependencies

A large class might look like this. To highlight the problem, this excerpt shows only the constructor and three behaviors; full types/ports are defined in the next example.

```java
// Simplified BEFORE model for analysis:
final class CustomerAdministrationService {
    private final CustomerCreator creator;
    private final CustomerReader reader;
    private final CustomerDeactivator deactivator;
    private final RegistrationPolicy policy;
    private final WelcomeSender welcome;
    private final AuditTrail audit;
    private final ReportOutput report;
    private final java.time.Clock clock;

    CustomerAdministrationService(
            CustomerCreator creator,
            CustomerReader reader,
            CustomerDeactivator deactivator,
            RegistrationPolicy policy,
            WelcomeSender welcome,
            AuditTrail audit,
            ReportOutput report,
            java.time.Clock clock) {
        this.creator = creator;
        this.reader = reader;
        this.deactivator = deactivator;
        this.policy = policy;
        this.welcome = welcome;
        this.audit = audit;
        this.report = report;
        this.clock = clock;
    }

    // register() only uses creator, policy, welcome, audit.
    // generateReport() only uses reader, report.
    // deactivate() only uses deactivator, audit, clock.
}
```

Drawbacks:

- A consumer needing only reporting must still build or obtain all eight dependencies to construct `CustomerAdministrationService`.
- Changing mail infrastructure can force report-test setups to adjust initialization even though reporting never sends mail.
- When the service lives in a long scope, it may retain dependencies needed only for shorter workflows.
- Boundaries between registration, reporting, and deactivation blur; reviewers struggle to answer "why did editing this method affect that other one?"

What has already been achieved is that **constructor injection exposed the problem**. The next step is not removing constructor injection, but **redefining each class's responsibilities**.

## 5. After refactoring: plain Java with three clear use cases

Create `RefactorResponsibilitiesDemo.java`. The example runs standalone on **JDK 11 or later**, needing no DI container, database, or external services.

To avoid creating separate storage classes per operation, `InMemoryCustomerStore` implements three narrow ports:

- `CustomerCreator`: persists new customers.
- `CustomerReader`: reads the list for reporting.
- `CustomerDeactivator`: deactivates a customer by ID.

Thus, use cases **depend strictly on the capabilities they need**, while the composition root still shares **one store instance**.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class RefactorResponsibilitiesDemo {

    // Immutable value object in this example.
    static final class Customer {
        private final String id;
        private final String email;
        private final boolean active;

        Customer(String id, String email) {
            this(id, email, true);
        }

        private Customer(String id, String email, boolean active) {
            this.id = Objects.requireNonNull(id, "id");
            this.email = Objects.requireNonNull(email, "email");
            this.active = active;
        }

        String id() {
            return id;
        }

        String email() {
            return email;
        }

        boolean isActive() {
            return active;
        }

        Customer deactivated() {
            return new Customer(id, email, false);
        }
    }

    // Ports split by the capabilities consumers need.
    interface CustomerCreator {
        void create(Customer customer);
    }

    interface CustomerReader {
        List<Customer> listAll();
    }

    interface CustomerDeactivator {
        void deactivate(String id);
    }

    interface RegistrationPolicy {
        void validate(String email);
    }

    interface WelcomeSender {
        void send(Customer customer);
    }

    interface AuditTrail {
        void append(String event);
    }

    interface ReportOutput {
        void write(List<Customer> customers);
    }

    // Data adapter: one instance can implement multiple ports.
    // This demo runs sequentially and is not safe for concurrent writes.
    static final class InMemoryCustomerStore
            implements CustomerCreator, CustomerReader, CustomerDeactivator {

        private final Map<String, Customer> customers =
                new LinkedHashMap<>();

        @Override
        public void create(Customer customer) {
            Objects.requireNonNull(customer, "customer");

            if (customers.putIfAbsent(customer.id(), customer) != null) {
                throw new IllegalArgumentException(
                        "Duplicate customer ID: " + customer.id());
            }
        }

        @Override
        public List<Customer> listAll() {
            return List.copyOf(customers.values());
        }

        @Override
        public void deactivate(String id) {
            Customer existing = customers.get(id);
            if (existing == null) {
                throw new IllegalArgumentException(
                        "Unknown customer: " + id);
            }
            customers.put(id, existing.deactivated());
        }
    }

    static final class SimpleRegistrationPolicy
            implements RegistrationPolicy {

        @Override
        public void validate(String email) {
            if (email == null || email.isBlank()
                    || !email.contains("@")) {
                throw new IllegalArgumentException(
                        "Invalid customer email");
            }
        }
    }

    // Adapters recording a trace for behavioral observation.
    static final class TraceWelcomeSender implements WelcomeSender {
        private final List<String> trace;

        TraceWelcomeSender(List<String> trace) {
            this.trace = Objects.requireNonNull(trace);
        }

        @Override
        public void send(Customer customer) {
            trace.add("welcome:" + customer.id());
        }
    }

    static final class TraceAuditTrail implements AuditTrail {
        private final List<String> trace;

        TraceAuditTrail(List<String> trace) {
            this.trace = Objects.requireNonNull(trace);
        }

        @Override
        public void append(String event) {
            trace.add("audit:" + event);
        }
    }

    static final class TraceReportOutput implements ReportOutput {
        private final List<String> trace;

        TraceReportOutput(List<String> trace) {
            this.trace = Objects.requireNonNull(trace);
        }

        @Override
        public void write(List<Customer> customers) {
            trace.add("report-count:" + customers.size());
        }
    }

    // Responsibility 1: customer registration.
    static final class RegisterCustomer {
        private final CustomerCreator creator;
        private final RegistrationPolicy policy;
        private final WelcomeSender welcome;
        private final AuditTrail audit;

        RegisterCustomer(
                CustomerCreator creator,
                RegistrationPolicy policy,
                WelcomeSender welcome,
                AuditTrail audit) {
            this.creator = Objects.requireNonNull(creator);
            this.policy = Objects.requireNonNull(policy);
            this.welcome = Objects.requireNonNull(welcome);
            this.audit = Objects.requireNonNull(audit);
        }

        Customer register(String id, String email) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Invalid customer ID");
            }

            policy.validate(email);
            Customer customer = new Customer(id, email);

            creator.create(customer);
            audit.append("REGISTERED:" + id);
            welcome.send(customer);

            return customer;
        }
    }

    // Responsibility 2: generating reports, unaware of registration or email.
    static final class CustomerReport {
        private final CustomerReader reader;
        private final ReportOutput output;

        CustomerReport(CustomerReader reader, ReportOutput output) {
            this.reader = Objects.requireNonNull(reader);
            this.output = Objects.requireNonNull(output);
        }

        int generate() {
            List<Customer> customers = reader.listAll();
            output.write(customers);
            return customers.size();
        }
    }

    // Responsibility 3: deactivation and timestamped audit.
    static final class DeactivateCustomer {
        private final CustomerDeactivator deactivator;
        private final AuditTrail audit;
        private final Clock clock;

        DeactivateCustomer(
                CustomerDeactivator deactivator,
                AuditTrail audit,
                Clock clock) {
            this.deactivator = Objects.requireNonNull(deactivator);
            this.audit = Objects.requireNonNull(audit);
            this.clock = Objects.requireNonNull(clock);
        }

        void deactivate(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Invalid customer ID");
            }

            deactivator.deactivate(id);
            audit.append(
                    "DEACTIVATED:" + id + ":" + clock.instant());
        }
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: create infrastructure, then wire use cases.
        List<String> trace = new ArrayList<>();
        InMemoryCustomerStore store = new InMemoryCustomerStore();
        AuditTrail audit = new TraceAuditTrail(trace);

        RegisterCustomer registration = new RegisterCustomer(
                store, new SimpleRegistrationPolicy(),
                new TraceWelcomeSender(trace), audit);

        CustomerReport reporting = new CustomerReport(
                store, new TraceReportOutput(trace));

        DeactivateCustomer deactivation = new DeactivateCustomer(
                store, audit,
                Clock.fixed(
                        Instant.parse("2024-01-01T00:00:00Z"),
                        ZoneOffset.UTC));

        // Use cases share data through the exact same store instance.
        registration.register("C-001", "reader@example.test");
        int count = reporting.generate();
        deactivation.deactivate("C-001");

        if (count != 1
                || store.listAll().get(0).isActive()) {
            throw new AssertionError("Incorrect customer state");
        }

        System.out.println(trace);
    }
}
```

Compile and run:

```bash
javac RefactorResponsibilitiesDemo.java
java RefactorResponsibilitiesDemo
```

Expected output:

```text
[audit:REGISTERED:C-001, welcome:C-001, report-count:1, audit:DEACTIVATED:C-001:2024-01-01T00:00:00Z]
```

### 5.1. What was actually separated?

**`RegisterCustomer`** knows registration policy, customer creation, auditing, and welcome notices. It knows nothing about report generation or deactivation timestamps.

**`CustomerReport`** knows how to read customer data and write to report output. It does not accept `WelcomeSender`, `RegistrationPolicy`, or `Clock`.

**`DeactivateCustomer`** knows how to update status and record timestamped events. It does not accept `ReportOutput` or `WelcomeSender`.

Each constructor now expresses **the exact capabilities its responsibility requires**. No dependency is passed merely because a broad "customer management" class happens to serve every feature.

### 5.2. Why can one store implement three interfaces?

`InMemoryCustomerStore` implements `CustomerCreator`, `CustomerReader`, and `CustomerDeactivator` because **one infrastructure implementation** needs operations over the same data. Yet each use case sees only a narrow interface matching its required permissions.

This reflects two principles:

- **Interface Segregation:** consumers are not forced to depend on methods they do not use.
- **Dependency Inversion:** use-case code depends on contracts, while concrete adapters implement those contracts.

An adapter implementing multiple ports does not automatically become a "God Object" if its operations belong to one cohesive infrastructure responsibility, such as customer data storage. Conversely, if an adapter grows to include sending emails, formatting reports, and processing payments, that deserves scrutiny.

### 5.3. Composition root guarantees sharing the exact same instance

```java
InMemoryCustomerStore store = new InMemoryCustomerStore();

RegisterCustomer registration =
        new RegisterCustomer(store, policy, welcome, audit);

CustomerReport reporting =
        new CustomerReport(store, reportOutput);

DeactivateCustomer deactivation =
        new DeactivateCustomer(store, audit, clock);
```

*This snippet illustrates wiring; `policy`, `welcome`, `audit`, `reportOutput`, and `clock` are prepared beforehand at the root.*

Three constructors accept **different interface types**, yet the root passes the **same store instance**. Java does not copy objects when passing them to constructors. Consequently, reporting sees customers saved by registration, and deactivation mutates the same dataset.

If the root accidentally created three separate `new InMemoryCustomerStore()` instances, the code would still compile, yet reporting would never see registered customers. That is a **wiring bug**, requiring dedicated verification after refactoring.

## 6. Comparing dependency graphs before and after splitting

Before refactoring, a consumer wanting only `generateReport` had to know or assemble every dependency of the monolithic class, even though only two participated.

After refactoring:

```mermaid
flowchart TB
    Root["Composition root"]
    Register["RegisterCustomer"]
    Report["CustomerReport"]
    Deactivate["DeactivateCustomer"]
    Store["InMemoryCustomerStore#1"]
    Policy["SimpleRegistrationPolicy"]
    Welcome["TraceWelcomeSender"]
    Audit["TraceAuditTrail#1"]
    Output["TraceReportOutput"]
    Clock["Clock.fixed"]

    Root -.->|"creates/wires"| Register
    Root -.->|"creates/wires"| Report
    Root -.->|"creates/wires"| Deactivate
    Register -->|"CustomerCreator"| Store
    Register --> Policy
    Register --> Welcome
    Register --> Audit
    Report -->|"CustomerReader"| Store
    Report --> Output
    Deactivate -->|"CustomerDeactivator"| Store
    Deactivate --> Audit
    Deactivate --> Clock
```

Dashed arrows show root instantiation/wiring; solid arrows show dependency relationships. `Store#1` and `Audit#1` are shared; that sharing was not lost simply because business responsibilities moved into distinct classes.

| Aspect | Before | After |
| --- | --- | --- |
| Logic-bearing classes | One class holding three business groups | Three focused use cases |
| Constructors | Eight dependencies | 4, 2, and 3 dependencies per actual need |
| Changing report format | Touches class also handling registration/deactivation | Scoped to `CustomerReport` and `ReportOutput` |
| Testing registration | Must set up unrelated dependencies | Fakes only registration ports |
| Data sharing | Could use one store | Still shares one store via three ports |
| Real/fake adapter choice | Could be scattered | Centralized at composition root |
| Resource lifecycles | Easily entangled with unrelated use cases | Root assigns owners per resource |

System-wide dependency counts **do not always shrink**: `AuditTrail` appears in two constructors, so total reference edges may even increase after refactoring. The goal is higher **cohesion** and fewer **unnecessary dependencies per responsibility**, not merely reducing line counts or total parameter counts.

## 7. Testing to prove refactoring preserved behavior

Refactoring means **improving structure without intentionally altering observable behavior**. Therefore, before moving code, capture **characterization tests** documenting important existing behaviors, including call order and error propagation. Afterward, new unit tests verify each use case in the split design.

Create `RefactorResponsibilitiesTest.java` in the same directory as `RefactorResponsibilitiesDemo.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public class RefactorResponsibilitiesTest {

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void testRegistrationOnlyUsesItsPorts() {
        List<String> calls = new ArrayList<>();

        RefactorResponsibilitiesDemo.CustomerCreator creator =
                customer -> calls.add("save:" + customer.id());

        RefactorResponsibilitiesDemo.RegistrationPolicy policy =
                email -> calls.add("validate:" + email);

        RefactorResponsibilitiesDemo.AuditTrail audit =
                event -> calls.add("audit:" + event);

        RefactorResponsibilitiesDemo.WelcomeSender welcome =
                customer -> calls.add("welcome:" + customer.id());

        var service = new RefactorResponsibilitiesDemo.RegisterCustomer(
                creator, policy, welcome, audit);

        var result = service.register("C-101", "test@example.test");

        check("C-101".equals(result.id()), "Wrong customer");
        check(calls.equals(List.of(
                        "validate:test@example.test",
                        "save:C-101",
                        "audit:REGISTERED:C-101",
                        "welcome:C-101")),
                "Wrong registration sequence: " + calls);
    }

    static void testNoWelcomeAfterSaveFailure() {
        List<String> calls = new ArrayList<>();

        RefactorResponsibilitiesDemo.CustomerCreator failingCreator =
                customer -> {
                    calls.add("save-failed");
                    throw new IllegalStateException("Storage failed");
                };

        var service = new RefactorResponsibilitiesDemo.RegisterCustomer(
                failingCreator,
                email -> calls.add("validate"),
                customer -> calls.add("unexpected-welcome"),
                event -> calls.add("unexpected-audit"));

        boolean failed = false;
        try {
            service.register("C-102", "test@example.test");
        } catch (IllegalStateException expected) {
            failed = true;
        }

        check(failed, "Expected save failure");
        check(calls.equals(List.of("validate", "save-failed")),
                "Later ports must not be called after save failure");
    }

    static void testReportHasOnlyReadAndOutputPorts() {
        List<String> calls = new ArrayList<>();

        RefactorResponsibilitiesDemo.CustomerReader reader = () -> {
            calls.add("read");
            return List.of(
                    new RefactorResponsibilitiesDemo.Customer(
                            "C-201", "reader@example.test"));
        };

        RefactorResponsibilitiesDemo.ReportOutput output =
                customers -> calls.add("write:" + customers.size());

        var service = new RefactorResponsibilitiesDemo.CustomerReport(
                reader, output);

        check(service.generate() == 1, "Wrong report count");
        check(calls.equals(List.of("read", "write:1")),
                "Wrong report sequence");
    }

    static void testDeactivationHasFixedTime() {
        List<String> calls = new ArrayList<>();

        RefactorResponsibilitiesDemo.CustomerDeactivator deactivator =
                id -> calls.add("deactivate:" + id);

        RefactorResponsibilitiesDemo.AuditTrail audit =
                event -> calls.add("audit:" + event);

        Clock clock = Clock.fixed(
                Instant.parse("2025-02-03T04:05:06Z"),
                ZoneOffset.UTC);

        var service = new RefactorResponsibilitiesDemo.DeactivateCustomer(
                deactivator, audit, clock);

        service.deactivate("C-301");

        check(calls.equals(List.of(
                        "deactivate:C-301",
                        "audit:DEACTIVATED:C-301:2025-02-03T04:05:06Z")),
                "Wrong deactivation sequence: " + calls);
    }

    static void testSharedStoreWiring() {
        var store = new RefactorResponsibilitiesDemo.InMemoryCustomerStore();
        List<String> trace = new ArrayList<>();

        var registration = new RefactorResponsibilitiesDemo.RegisterCustomer(
                store,
                new RefactorResponsibilitiesDemo.SimpleRegistrationPolicy(),
                new RefactorResponsibilitiesDemo.TraceWelcomeSender(trace),
                new RefactorResponsibilitiesDemo.TraceAuditTrail(trace));

        var reporting = new RefactorResponsibilitiesDemo.CustomerReport(
                store,
                new RefactorResponsibilitiesDemo.TraceReportOutput(trace));

        var deactivation = new RefactorResponsibilitiesDemo.DeactivateCustomer(
                store,
                new RefactorResponsibilitiesDemo.TraceAuditTrail(trace),
                Clock.fixed(
                        Instant.parse("2025-01-01T00:00:00Z"),
                        ZoneOffset.UTC));

        registration.register("C-401", "shared@example.test");
        check(reporting.generate() == 1,
                "Report must see the registered customer");
        deactivation.deactivate("C-401");

        check(!store.listAll().get(0).isActive(),
                "Deactivation must update the shared store");
        check(trace.contains("report-count:1"),
                "Report output not called");
    }

    public static void main(String[] args) {
        testRegistrationOnlyUsesItsPorts();
        testNoWelcomeAfterSaveFailure();
        testReportHasOnlyReadAndOutputPorts();
        testDeactivationHasFixedTime();
        testSharedStoreWiring();
        System.out.println("PASS: split responsibilities and wiring");
    }
}
```

Run:

```bash
javac RefactorResponsibilitiesDemo.java RefactorResponsibilitiesTest.java
java RefactorResponsibilitiesTest
```

Expected output:

```text
PASS: split responsibilities and wiring
```

### 7.1. Verifying exact responsibility boundaries

The tests demonstrate the new independence:

- Registration tests only fake `CustomerCreator`, `RegistrationPolicy`, `AuditTrail`, and `WelcomeSender`.
- Reporting tests only fake `CustomerReader` and `ReportOutput`.
- Deactivation tests inject `Clock.fixed` for deterministic outputs without real system time.
- Wiring tests pass the same `InMemoryCustomerStore` to all three ports, protecting shared-data behavior after splitting one class into multiple classes.

If you still have to update an email-sending fake every time reporting tests change, responsibility splitting has not yet succeeded.

### 7.2. Failure tests must protect ordering and side effects

`testNoWelcomeAfterSaveFailure` verifies that if saving the customer fails, the system neither audits nor sends a welcome message. That matters because refactoring can accidentally reorder calls.

However, that test **does not** prove atomicity in all cases. In the example, after `creator.create(customer)` succeeds, if `audit.append` or `welcome.send` throws an exception, the customer is already saved while subsequent steps may not complete. That is a limitation of the sample workflow, **not automatically fixed by DI**.

In real systems, examine transaction boundaries, idempotency, retries, outboxes, or compensating policies; refactoring must preserve or intentionally improve consistency via a separately verified business change.

## 8. Safe refactoring in small steps

An eight-step process to avoid a "big-bang rewrite":

### Step 1 — Capture current behavior

Write characterization tests for:

- Success outcomes of each use case.
- Expected domain errors and infrastructure exceptions.
- Call ordering that produces side effects.
- Data shared across execution paths.
- Resource scopes and lifecycles if already present in the old class.

If current code has bugs, distinguish **existing behavior** from **desired behavior**. Not every legacy bug belongs forever, yet business changes should be tracked explicitly rather than slipped unnoticed into a refactoring.

### Step 2 — Build the method × dependency matrix

Do not merely count constructor parameters. Inspect which capabilities each method needs and their respective reasons to change. Choose clusters with high cohesion and minimal cross-talk that represent clear use cases or specialized collaborators.

### Step 3 — Define narrow contracts/ports

For instance, split `CustomerCreator`, `CustomerReader`, and `CustomerDeactivator`. You do not always need three new interfaces: if a consumer genuinely needs the full contract and splitting adds pointless complexity, keep the existing interface.

The goal is **consumers knowing only the capabilities they need**, not inflating interface count at all costs.

### Step 4 — Extract one responsibility first

Start with `CustomerReport` since it uses only two dependencies and interacts minimally with write workflows. Move report generation logic and its tests to the new class while keeping other responsibilities in the old class. Only afterward migrate registration and deactivation.

In large projects, base the exact sequence on risk, coupling, and test coverage. Prioritize parts verifiable independently.

### Step 5 — Keep the old API temporarily if needed

If many callers already depend on `CustomerAdministrationService`, introduce a **transition facade**:

```java
// Compatibility API, illustrative; new classes are wired at composition root.
final class CustomerAdministrationFacade {
    private final RegisterCustomer registration;
    private final CustomerReport reporting;
    private final DeactivateCustomer deactivation;

    CustomerAdministrationFacade(
            RegisterCustomer registration,
            CustomerReport reporting,
            DeactivateCustomer deactivation) {
        this.registration = java.util.Objects.requireNonNull(registration);
        this.reporting = java.util.Objects.requireNonNull(reporting);
        this.deactivation = java.util.Objects.requireNonNull(deactivation);
    }

    Customer register(String id, String email) {
        return registration.register(id, email);
    }

    int generateReport() {
        return reporting.generate();
    }

    void deactivate(String id) {
        deactivation.deactivate(id);
    }
}
```

*This facade uses type names from the standalone runnable example; in a real project, declare/import them in proper packages or place the snippet inside the enclosing class.*

This facade **does not directly retain eight adapters** nor decide new business flows; it simply forwards the old API to the new services. Treat it as a **compatibility tool scheduled for removal**, not an excuse to keep a "God Service" forever. If the facade accumulates complex business logic or arbitrary dependency lookups, intervene immediately.

### Step 6 — Update the composition root to the new graph

The root constructs underlying adapters, supplies ports to each service, and determines which instances are shared. Keep new use cases from calling `new` on database clients or reaching into containers.

### Step 7 — Run layered tests

Run characterization tests, per-use-case unit tests, composition-root wiring tests, and real-adapter integration tests where applicable. Catch scope bugs or invalid configurations that fake-based unit tests miss.

### Step 8 — Migrate callers and retire the legacy path

Move callers needing only reports to `CustomerReport` and callers registering customers to `RegisterCustomer`. Only once no callers depend on the old facade should you delete the forwarding layer. Ensure a rollback path or behavioral comparison exists for large changes.

**Key point:** refactoring proceeds **in test-protected functional slices**, rather than moving all code at once and discovering the system no longer works.

## 9. Ways to "reduce dependency counts" that do not fix the problem

### 9.1. Dependency bag / parameter object merely hiding the constructor

```java
final class Dependencies {
    CustomerCreator creator;
    CustomerReader reader;
    CustomerDeactivator deactivator;
    RegistrationPolicy policy;
    WelcomeSender welcome;
    AuditTrail audit;
    ReportOutput report;
    java.time.Clock clock;
}

final class CustomerAdministrationService {
    CustomerAdministrationService(Dependencies all) {
        // Keeps every responsibility; only changes the API appearance.
    }
}
```

Parameter count drops from eight to one, yet the service still depends on eight capabilities. Worse, `Dependencies` easily becomes a "grab bag" where each method pulls whatever it wants, hiding dependencies behind one oversized object.

**When does a parameter object make sense?** When values form **one cohesive domain concept** (such as `RetryPolicy` bundling max attempts, backoff, and timeout) and are used together. Never bundle unrelated services just to make a constructor signature pretty.

### 9.2. Passing a service locator or container everywhere

```java
final class CoupledService {
    private final Container container;

    CoupledService(Container container) {
        this.container = container;
    }

    void generateReport() {
        CustomerReader reader =
                container.get(CustomerReader.class);
        // ...
    }
}
```

This shifts dependencies from the constructor to **runtime lookup**. `CoupledService(Container)` no longer reveals that it needs `CustomerReader`, making test setup and missing-binding detection harder.

You do not have to ban every provider/factory: if business logic **genuinely needs per-operation object creation**, inject a specifically contracted `ReportSessionFactory`. That differs completely from a generic locator authorized to pull anything from the container.

### 9.3. A facade that merely renames the God Service

A `CustomerFacade` holding all registration, reporting, and deactivation rules and feeding thin wrappers **has not separated responsibilities**. Behavior and reasons to change remain concentrated in one place.

A facade helps when:

- It acts as a **stable entry point** at the system boundary;
- It **delegates** to use cases owning real responsibilities;
- It holds no unnecessary infrastructure adapters itself;
- There is a verification mechanism and a plan to phase down its forwarding role.

### 9.4. Aimless "one class per method" splitting

If three methods jointly enforce a tightly coupled business invariant, splitting them across three classes can scatter the invariant and weaken control. Never chase the lowest possible dependency count by multiplying classes endlessly.

Split boundaries should reflect **real behaviors and reasons to change**, not raw method counts.

### 9.5. Merging all infrastructure into one overly wide interface

```java
interface CustomerEverything {
    void create(Customer customer);
    java.util.List<Customer> listAll();
    void deactivate(String id);
    void sendWelcome(Customer customer);
    void exportReport();
    void writeAudit(String event);
}
```

An overly broad port grants consumers more power and coupling than necessary. Worse, its implementations are forced to handle persistence, email, and reporting—recreating the original problem at the interface layer.

## 10. Preserving transaction boundaries and invariants when splitting services

This is the hardest challenge in real systems: **responsibility boundaries do not always align with transaction boundaries**.

In our example:

```text
RegisterCustomer.register
    → policy.validate
    → creator.create
    → audit.append
    → welcome.send
```

If `creator.create` completes yet `welcome.send` fails, the customer is persisted without receiving the welcome email. Even when everything sat inside one giant class, that issue already existed; splitting code into three services does not solve it automatically.

To preserve invariants:

- Clearly identify which operations must be **atomic**.
- Never split steps belonging to the same transaction without designing a transaction coordinator.
- For external notifications, consider a transactional outbox or idempotent retry workflow instead of assuming email participates in a database transaction.
- When moving code, preserve call order and errors per current contracts; policy changes need dedicated tests and business approval.
- If a new class exists solely to **coordinate one unified use case**, accepting multiple collaborators is completely reasonable.

For example, `RegisterCustomer` having four dependencies does not mean refactoring failed. Those four capabilities serve **one registration workflow**. Only if its scope expands to include report generation, payment reconciliation, or unrelated batch maintenance should it be split further.

## 11. Scope and lifecycle can shift when splitting classes

The legacy monolithic class may have been a singleton. After splitting, you may find:

- `RegisterCustomer` and `CustomerReport` are shared stateless services holding no request state.
- `CustomerReader` may be a shared read adapter backed by a connection pool.
- A specific transaction/session is used for one operation and closed immediately.
- `AuditTrail` is a shared client; the root closes it once all consumers stop.
- Test fakes should be created fresh per test so state does not leak across cases.

Responsibility diagram:

```mermaid
flowchart LR
    Root["Composition root / owner"]
    Register["RegisterCustomer"]
    Report["CustomerReport"]
    Deactivate["DeactivateCustomer"]
    Pool["Shared DataSource / client"]
    Repository["Adapter implementing multiple ports"]
    Audit["Shared AuditTrail"]
    Root -->|"creates/configures"| Repository
    Root -->|"creates/manages lifecycle"| Pool
    Root -->|"creates/manages lifecycle"| Audit
    Root -->|"injects"| Register
    Root -->|"injects"| Report
    Root -->|"injects"| Deactivate
    Repository -->|"uses"| Pool
    Register -->|"CustomerCreator"| Repository
    Report -->|"CustomerReader"| Repository
    Deactivate -->|"CustomerDeactivator"| Repository
    Register --> Audit
    Deactivate --> Audit
```

**Refactoring must never silently transfer resource ownership** from the root to consumers. Passing the same adapter to three use cases does not allow one use case to call `close()`, leaving the other two holding references to a closed resource.

In the plain Java example, `InMemoryCustomerStore` holds no closeable resources. Moving to JDBC requires designing `DataSource`/connection pool and transaction scopes to clear contracts. Never let a singleton service retain a session valid only for one request (**captive dependency**).

Likewise, the demo adapter's `LinkedHashMap` is not thread-safe; never deploy it directly in a multithreaded server as a shared singleton. Under parallel requests, choose appropriate thread-safe implementations and synchronization.

## 12. What to test when constructors shrink?

| Goal | Appropriate test | Easily missed bug |
| --- | --- | --- |
| **Proper responsibility split** | Dependency matrix and per-use-case tests | New service still accepts unused ports |
| **Preserved behavior** | Characterization tests and call-order traces | Reordered email/persistence steps |
| **No hidden dependencies** | Audit for service locators and infrastructure `new` inside use cases | Short constructor hiding buried lookups |
| **Accurate wiring** | Build graph from root; inspect adapters/instances | Accidentally creating multiple isolated stores |
| **Valid scopes** | Test shared and request-scoped resources | Using closed resources or cross-request state leaks |
| **Preserved failure handling** | Failing fake asserts subsequent steps do not run | Swallowed save error leading to spurious emails |
| **Real adapters honor ports** | Contract/integration tests | Fakes pass while JDBC mapping fails |
| **Framework-free testability** | Plain Java unit tests supplying fakes directly | Tests requiring full-system bootstrap |
| **Transition API compatibility** | Tests on facade and existing callers | Overlooked endpoint/job still using old class |

### How to measure post-refactoring quality?

Look beyond parameter counts. Ask:

- Can you read the class name and understand its **business goal**?
- Does a reporting change still force edits to registration tests?
- Can unit tests construct the target service **without supplying dummy dependencies**?
- Do infrastructure ports speak the domain's language?
- Can a reader of the composition root identify adapters and resource ownership?
- Are production/test configuration variants tested separately?
- Are outputs, interaction order, errors, and business consistency preserved?

If the answers improve after refactoring, that is far stronger evidence of success than "dropping from 8 parameters to 2."

## 13. Practice exercises

**Exercise 1 — Analyzing a constructor.** An `OrderService` accepts `PaymentGateway`, `OrderRepository`, `InventoryPort`, `EmailSender`, `ReportExporter`, `Clock`, and `AuditSink`. Build a table showing which ports `placeOrder`, `generateMonthlyReport`, and `cancelOrder` actually need. Propose responsibility groups before creating new classes.

**Exercise 2 — Spotting fake refactoring.** A developer creates `AllDependencies` holding eight fields and changes the constructor to `CustomerAdministrationService(AllDependencies deps)`. Why does this reduce parameter count without reducing responsibility coupling? When is a parameter object valid?

**Exercise 3 — Interface-level access boundaries.** In `RefactorResponsibilitiesDemo`, replace `CustomerReport`'s `CustomerReader` with `CustomerCreator`. Which capability does reporting lose? Explain the benefit of consumers receiving narrow ports.

**Exercise 4 — Wiring bug.** Change the composition root so each use case receives its own `new InMemoryCustomerStore()`. Which test fails? Explain why sharing the same interface types does not mean sharing state.

**Exercise 5 — Testing failures.** Make `WelcomeSender` throw `IllegalStateException` after `creator.create` succeeds. Observe store state and propose retry/idempotency or an outbox policy. Identify which steps are **structural refactoring** and which are **business changes**.

**Exercise 6 — Transition facade.** Write a class exposing the three legacy public methods while only delegating to `RegisterCustomer`, `CustomerReport`, and `DeactivateCustomer`. Write tests ensuring legacy callers receive the same results as before, then plan how to migrate callers incrementally to the use cases directly.

**Exercise 7 — Scope.** Suppose the new `CustomerReader` uses a JDBC connection living only for one request. Should it be injected directly into a singleton `CustomerReport`? Propose a factory/provider or transaction/request-scope design, and identify who closes the connection.

**Exercise 8 — Challenging a split.** A dedicated class executing solely the `placeOrder` workflow genuinely requires six ports participating in one transaction. Should it be split into six classes just to make constructors shorter? Analyze based on reasons to change and transaction boundaries rather than parameter count.

## 14. Pre-completion refactoring checklist

Before considering a class split complete, verify:

- [ ] A method–dependency matrix and clear reasons to change exist.
- [ ] Every new service has an easily understood goal/use case.
- [ ] Dependencies are not hidden behind a service locator or broad dependency bag.
- [ ] Narrow ports reflect consumer needs without leaking infrastructure APIs.
- [ ] The composition root wires the right adapters, shares intended instances, and defines ownership.
- [ ] Characterization tests preserve behavior and side-effect ordering.
- [ ] Each use case's unit tests need only fakes belonging to that responsibility.
- [ ] Wiring tests catch accidental creation of multiple stores/clients.
- [ ] Transaction boundaries, failures, and idempotency are evaluated before moving side effects.
- [ ] Resource scopes and lifecycles did not shift unintentionally.
- [ ] Legacy APIs retain temporary compatibility or have a caller migration plan.
- [ ] Real-adapter tests are added when swapping infrastructure.

This checklist serves as a review guide, not a mandate to invent frameworks or extra abstraction layers for every line of code.

## 15. Key takeaways

**A class with many dependencies is not automatically bad design; the real issue is whether those dependencies serve a single cohesive responsibility.** Constructor injection makes dependencies visible, while a method–dependency matrix and **reason-to-change** analysis uncover practical refactoring boundaries.

When splitting a class, turn behaviors into clear use cases, supply the needed ports via constructors, and let the **composition root** manage adapters, scopes, and lifecycles. Never merely hide a long constructor behind a parameter object, facade, or service locator. Above all, verify the refactoring in **plain Java** using characterization tests, unit tests, and wiring tests while upholding data, failure, and transaction invariants. A **DI container** can automate wiring later, yet it cannot substitute for defining responsibilities and preserving behavior.
