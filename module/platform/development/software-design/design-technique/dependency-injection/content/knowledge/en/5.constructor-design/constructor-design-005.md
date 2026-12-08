# Constructor Size as a Signal to Re-Examine Class Responsibilities

In **Dependency Injection (DI)**, the constructor is typically where an object publicly declares the dependencies required to operate. Consequently, when a constructor takes more and more parameters, we get an opportunity to see the class's complexity: how many components is it coordinating with, how many kinds of work is it doing, and how many reasons does it have to change?

However, **a long constructor is a signal to investigate, not automatic proof that the design is wrong**. An orchestration class may need several collaborators because a business workflow is genuinely complex. Conversely, a class with only two parameters can still hold too many responsibilities if it uses an object encompassing the whole system or relies on a global service locator.

This lesson belongs to the **Constructor Design** chapter in the **DEPENDENCY_INJECTION** module. We will use **plain Java** to read signals from constructors, evaluate responsibilities under the **Single Responsibility Principle (SRP)**, identify where classes should be split, keep **constructor injection** transparent, and wire objects at the **composition root** before extending to DI containers, scopes, and lifecycles.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain why a constructor's parameter list partially reflects a class's dependency footprint and responsibilities.
- Distinguish a constructor that is long due to **many collaborators** from one that is long due to **configuration data, business data, or object-creation arguments**.
- Identify groups of dependencies that change together and propose sensible responsibility boundaries.
- Refactor according to actual behavior using constructor injection and a composition root, without hiding dependencies inside a container or a "grab-bag" object.
- Verify in plain Java that external behavior is preserved, while recognizing the limits of a purely structural refactoring.

## 2. What Does a Long Constructor Tell Us?

Look at an example:

```java
final class PublishReportUseCase {
    PublishReportUseCase(
            ReportSource source,
            ReportValidator validator,
            ReportRenderer renderer,
            DocumentStore store,
            NotificationSender notifier,
            AuditLogger auditLogger,
            java.time.Clock clock) {
        // Assign dependencies to corresponding fields.
    }
}
```

This is a **constructor signature illustration**; collaborator types will be defined in a runnable Java example in a later section.

Seeing seven parameters at a glance is not enough to conclude the class violates SRP. Yet it prompts concrete questions:

- Is the class **loading**, **validating**, **rendering**, **storing**, **notifying**, and **recording audit logs** because all of them form one cohesive responsibility, or because multiple workflows were crammed into one place?
- Are the dependencies used together in a single behavior, or do they split into clear clusters across separate methods?
- Whenever report formatting, notification rules, or audit policies change, must this same class be edited repeatedly?
- Can report content creation rules be tested without instantiating a document store, notifier, and audit logger?
- Is any component passed in solely because the class performs extra work that could belong to another object?

Parameter count is a **starting indicator for reading code**, not the conclusion of an analysis. **There is no universal threshold** such as "more than four parameters definitely violates SRP." Teams can use internal thresholds as code-review prompts, yet decisions to refactor must rest on *cohesion*, dependency direction, cost of change, and class behavior.

### 2.1. Constructor Injection Exposes Dependencies

```java
final class InvoiceService {
    private final TaxPolicy taxPolicy;
    private final InvoiceStore invoiceStore;

    InvoiceService(TaxPolicy taxPolicy, InvoiceStore invoiceStore) {
        this.taxPolicy = java.util.Objects.requireNonNull(taxPolicy);
        this.invoiceStore = java.util.Objects.requireNonNull(invoiceStore);
    }
}
```

From the constructor signature, readers know `InvoiceService` requires `TaxPolicy` and `InvoiceStore`. The object does not have to hunt for those two components inside business code. If a dependency is missing from configuration, the error can be caught immediately upon object creation.

That transparency can make constructors look longer than field injection or a service locator. **Do not rush to treat length growth as design degradation**: sometimes the constructor is merely exposing dependency levels that already existed but were previously hidden.

### 2.2. Parameter Count Does Not Equal Responsibility Count

A class with seven injected services can still have one clear orchestration responsibility; a class receiving only `ApplicationContext` can arbitrarily pull dozens of services:

```java
// Conceptual code: ServiceLocator is not part of standard Java.
final class OrderService {
    private final ServiceLocator locator;

    OrderService(ServiceLocator locator) {
        this.locator = locator;
    }

    void placeOrder() {
        PaymentGateway payment = locator.get(PaymentGateway.class);
        // Many other hidden dependencies may also be fetched.
    }
}
```

This constructor has only **one parameter**, yet the real dependencies still exist—now buried inside method bodies. Therefore, the goal is not to force parameter count down at all costs; the goal is to **tighten responsibilities and keep necessary dependencies explicitly visible**.

## 3. Classify Parameters Before Evaluating

Constructors grow long for different reasons. Counting every parameter as a "dependency" easily leads to misguided refactoring.

| Parameter kind | Examples | Questions to consider |
| --- | --- | --- |
| Injected **collaborators** | `PaymentGateway`, `OrderRepository`, `Clock` | Is the class collaborating across too many distinct responsibilities? |
| **Configuration data** | `timeout`, `baseUrl`, `retryLimit` | Do they form a stable configuration group with invariants to check? |
| **Domain values** | `customerId`, `currency`, `address` | Is this object state or an argument to a single operation? |
| **Multi-attribute objects** | `ReportSettings`, `PostalAddress` | Does the data group have independent meaning, or was it bundled merely to hide parameter count? |
| **Optional dependencies** | `MetricsSink`, `FeaturePolicy` | Is it truly optional? If absent, what behavior is guaranteed? |
| **Factories or providers** | `ConnectionFactory`, `Supplier<Client>` | Is there a need for per-call creation, deferred creation, or scope management? |

For instance, a `PostalAddress` value object with six address fields can be completely reasonable if those fields form **one coherent concept** and are validated together. Creating `PostalAddress` does not mean you should hide six unrelated services inside a `Dependencies` object just so a constructor has one parameter.

For a long-lived service, data that varies per request should generally arrive via **method parameters**, not be kept as shared state in the constructor. For example, `CheckoutService` typically receives `PaymentGateway` via its constructor, whereas each payment's `orderId` is a parameter to `checkout(orderId)`. This boundary also affects **scope and thread safety**.

## 4. Stronger Signals Than Counting Parameters

### 4.1. Multiple Reasons to Change

**SRP** does not mean "every class has exactly one method." A practical interpretation is that each class should have **one cohesive group of reasons to change tied to a single responsibility**. If changes to report formatting, storage providers, and notification policies all regularly force edits to the same class, that signals the class carries multiple distinct policies.

Look at **change history and anticipated change scenarios** when available. Do not automatically split classes solely because dependency names differ.

### 4.2. Dependencies Form Clusters

Suppose in `PublishReportUseCase`:

- `source`, `validator`, and `renderer` participate solely in **creating report content**.
- `store` and `notifier` participate in **distributing the report**.
- `auditLogger` and `clock` serve the rules for **recording publication**.

These clusters suggest distinct behavioral objects to consider: `ReportComposer`, `ReportDistributor`, and `PublicationAudit`. However, simply wrapping three parameters into an intermediate class when the new class owns no rules or meaningful boundary may just shift complexity from one place to another.

### 4.3. Having to Stand Up the Entire System to Test One Small Rule

If testing content validation forces instantiating an SMTP client, document repository, and audit system, the class under test may hold multiple responsibilities. Reasonable boundaries allow testing report composition independently with only the collaborators needed for that part, and testing the publishing workflow using test doubles for the sub-tasks.

Do not use "unit test setup line count" as a standalone metric: complex domain data sometimes naturally requires substantial setup. Examine *why* those dependencies appear in the test.

### 4.4. Many Dependencies Used Only in Separate Branches

If a constructor takes ten parameters yet each method uses only a small subset, the class may be a **bundle of multiple use cases** rather than a unified abstraction. For instance, a `UserService` handling registration, account locking, marketing emails, and personal data export likely needs splitting by use case. A class using several collaborators within one **orchestration** can remain reasonable when the orchestration duty has clear boundaries.

## 5. Before Refactoring: An Orchestrator Doing Too Much

Suppose a "publish report" feature must generate content, distribute it, and record the publication event. The initial version takes all collaborators directly:

```java
// Illustrates pre-refactoring design only; interfaces are defined in section 6.
final class PublishReportUseCase {
    private final ReportSource source;
    private final ReportValidator validator;
    private final ReportRenderer renderer;
    private final DocumentStore store;
    private final NotificationSender notifier;
    private final AuditLogger auditLogger;
    private final java.time.Clock clock;

    PublishReportUseCase(
            ReportSource source,
            ReportValidator validator,
            ReportRenderer renderer,
            DocumentStore store,
            NotificationSender notifier,
            AuditLogger auditLogger,
            java.time.Clock clock) {
        this.source = source;
        this.validator = validator;
        this.renderer = renderer;
        this.store = store;
        this.notifier = notifier;
        this.auditLogger = auditLogger;
        this.clock = clock;
    }

    String publish(String reportId, String recipient) {
        String content = source.load(reportId);
        validator.check(content);
        byte[] document = renderer.render(content);
        String link = store.save(reportId, document);
        notifier.notifyRecipient(recipient, link);
        auditLogger.record(clock.instant() + " published: " + reportId);
        return link;
    }
}
```

This is a **clear sequential flow**, yet the orchestrator itself knows the details of each step. When content creation rules change, we must edit or re-test this class; when distribution changes, we must open this class too. Responsibilities can be separated into named groups that own behavior:

1. **Report composition**: load, validate, and render content.
2. **Report distribution**: save the rendered artifact and send link notification.
3. **Publication audit**: build the audit event using standard time.
4. **Use-case orchestration**: invoke the steps in order for the publishing workflow.

Crucially, step 4 must still exist. Refactoring does not aim to eliminate coordination, but rather to keep **the coordinator from owning the detailed rules of every step**.

## 6. Plain Java: Refactoring into Meaningful Responsibilities

The code below is a **self-contained** program; save it all into `Main.java`. The example turns text into UTF-8 bytes to represent the "render" step; **it creates no real PDFs, sends no emails, and writes no files to disk**. The adapters used in `main` are in-memory implementations for observing behavior.

```java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class Main {
    interface ReportSource {
        String load(String reportId);
    }

    interface ReportValidator {
        void check(String content);
    }

    interface ReportRenderer {
        byte[] render(String content);
    }

    interface DocumentStore {
        String save(String reportId, byte[] document);
    }

    interface NotificationSender {
        void notifyRecipient(String recipient, String link);
    }

    interface AuditLogger {
        void record(String event);
    }

    // Responsibility: produce a valid report document as bytes.
    static final class ReportComposer {
        private final ReportSource source;
        private final ReportValidator validator;
        private final ReportRenderer renderer;

        ReportComposer(
                ReportSource source,
                ReportValidator validator,
                ReportRenderer renderer) {
            this.source = Objects.requireNonNull(source, "source");
            this.validator = Objects.requireNonNull(validator, "validator");
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        byte[] compose(String reportId) {
            String content = source.load(reportId);
            validator.check(content);
            return renderer.render(content);
        }
    }

    // Responsibility: store a document and send access notification.
    static final class ReportDistributor {
        private final DocumentStore store;
        private final NotificationSender notifier;

        ReportDistributor(DocumentStore store, NotificationSender notifier) {
            this.store = Objects.requireNonNull(store, "store");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
        }

        String distribute(String reportId, byte[] document, String recipient) {
            String link = store.save(reportId, document);
            notifier.notifyRecipient(recipient, link);
            return link;
        }
    }

    // Responsibility: timestamp and record the publication event.
    static final class PublicationAudit {
        private final AuditLogger logger;
        private final Clock clock;

        PublicationAudit(AuditLogger logger, Clock clock) {
            this.logger = Objects.requireNonNull(logger, "logger");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        void published(String reportId, String link) {
            logger.record(
                    clock.instant() + " published " + reportId + " at " + link);
        }
    }

    // Responsibility: orchestrate the report publishing sequence.
    static final class PublishReportUseCase {
        private final ReportComposer composer;
        private final ReportDistributor distributor;
        private final PublicationAudit audit;

        PublishReportUseCase(
                ReportComposer composer,
                ReportDistributor distributor,
                PublicationAudit audit) {
            this.composer = Objects.requireNonNull(composer, "composer");
            this.distributor = Objects.requireNonNull(distributor, "distributor");
            this.audit = Objects.requireNonNull(audit, "audit");
        }

        String publish(String reportId, String recipient) {
            byte[] document = composer.compose(reportId);
            String link = distributor.distribute(reportId, document, recipient);
            audit.published(reportId, link);
            return link;
        }
    }

    public static void main(String[] args) {
        // Composition root: create, select, and wire dependencies.
        ReportSource source = id -> "Report " + id;
        ReportValidator validator = content -> {
            if (content == null || content.isBlank()) {
                throw new IllegalArgumentException("report content is blank");
            }
        };
        ReportRenderer renderer =
                text -> text.getBytes(StandardCharsets.UTF_8);

        DocumentStore store = (reportId, bytes) ->
                "memory://reports/" + reportId;

        List<String> notifications = new ArrayList<>();
        NotificationSender notifier = (recipient, link) ->
                notifications.add(recipient + " -> " + link);

        List<String> auditEvents = new ArrayList<>();
        AuditLogger logger = auditEvents::add;
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC);

        ReportComposer composer =
                new ReportComposer(source, validator, renderer);
        ReportDistributor distributor =
                new ReportDistributor(store, notifier);
        PublicationAudit audit = new PublicationAudit(logger, clock);
        PublishReportUseCase useCase =
                new PublishReportUseCase(composer, distributor, audit);

        String link = useCase.publish("q4", "team@example.com");

        if (!link.equals("memory://reports/q4")
                || !notifications.equals(List.of(
                        "team@example.com -> memory://reports/q4"))
                || auditEvents.size() != 1
                || !auditEvents.get(0).contains("published q4")) {
            throw new AssertionError("unexpected publication behavior");
        }

        System.out.println("Published: " + link);
        System.out.println("Notifications: " + notifications.size());
        System.out.println("Audit events: " + auditEvents.size());
        System.out.println("Plain Java check: PASS");
    }
}
```

Compile and run with **JDK 11 or later**:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Published: memory://reports/q4
Notifications: 1
Audit events: 1
Plain Java check: PASS
```

**Notes when reading the example:**

- `PublishReportUseCase` now takes three collaborators representing **three meaningful capabilities**. It describes the publishing flow, while each component manages the rules for its step.
- `ReportComposer` still has three dependencies, not because three is a "nice" number, but because all three serve the single responsibility of composing a report.
- `PublicationAudit` takes `Clock` via its constructor so time can be controlled in tests; it does not call `Instant.now()` directly and needs no container.
- `Main` knows every concrete class and wires them into an object graph. **Many instantiation calls in the composition root are normal**: its very job is choosing and connecting dependencies.
- The lambdas in `main` act as demonstration adapters/test doubles. The current check verifies only the demo's happy path, not the behavior of a real notification or storage system.

The diagram shows how boundaries shifted:

```mermaid
flowchart TD
    Root["Composition root: Main"] --> Workflow["PublishReportUseCase"]
    Root --> Composer["ReportComposer"]
    Root --> Delivery["ReportDistributor"]
    Root --> Audit["PublicationAudit"]
    Workflow --> Composer
    Workflow --> Delivery
    Workflow --> Audit
    Composer --> BuildPorts["Source / Validator / Renderer"]
    Delivery --> DistributionPorts["DocumentStore / NotificationSender"]
    Audit --> AuditPorts["AuditLogger / Clock"]
```

Splitting classes helps when each group has **its own reasons to change and set of rules**. If `ReportDistributor` merely forwards the exact four methods of the old class while external callers still have to understand `DocumentStore` and `NotificationSender`, it can become an unnecessary wrapper. Check whether **the new API reduces the knowledge callers must have**, not only how much shorter the constructor became.

## 7. Do Not Confuse Refactoring with Guaranteeing Workflow Integrity

The demonstration program performs sequentially:

1. Compose report.
2. Save document.
3. Notify recipient.
4. Write audit log.

If saving succeeds yet notification fails, the application can leave behind an un-notified document. If audit fails after notification, retrying the entire workflow can send duplicates. **Splitting responsibilities does not automatically create transactions, safe retries, idempotency, or comprehensive error handling**. Those are business and operational rules that must be designed separately.

Good class boundaries help place error policies where the context lives. For instance, `ReportDistributor` can own notification retry strategy, while `PublishReportUseCase` decides the completion status of the use case. Real systems may require an outbox, queues, processing state, or compensation mechanisms; do not add such mechanisms solely to fix a long constructor.

## 8. Misleading Ways to "Shorten Constructors"

### 8.1. Grouping All Dependencies into a Service Container Object

```java
final class Dependencies {
    ReportSource source;
    ReportValidator validator;
    ReportRenderer renderer;
    DocumentStore store;
    NotificationSender notifier;
    AuditLogger auditLogger;
}

final class PublishReportUseCase {
    PublishReportUseCase(Dependencies dependencies) {
        // Constructor has one parameter, yet the class still knows every service above.
    }
}
```

This is an **anti-pattern illustration**, not a complete design. If `Dependencies` is merely a public "bag" of services that do not share a responsibility, parameter count drops from six to one while **fan-out, coupling, and consumer responsibilities remain unchanged**. It also increases risks of optional/null fields, misconfiguration, and missing components at runtime.

**Key distinction:** grouping *data values* into `MailSettings(host, port, timeout)` can make sense because they form a configuration concept with shared invariants. Grouping *unrelated services* into `Dependencies` solely to dodge constructor-length warnings usually does not carry the same meaning.

### 8.2. Switching to Field Injection or a Service Locator

```java
// Framework illustration syntax, does not run standalone in plain Java.
final class PublishReportUseCase {
    @Inject ReportSource source;
    @Inject ReportRenderer renderer;
    @Inject DocumentStore store;
    @Inject NotificationSender notifier;
}
```

Field injection does not reduce a class's dependencies; it simply keeps the constructor signature from revealing them. Similarly, `GlobalContainer.get(...)` inside business methods hides dependency lookup elsewhere. Neither addresses the root cause of a long constructor.

Annotations like `@Inject` are useful when a DI container understands them, yet **constructor injection works completely in plain Java**. Dependency structure should be evaluated independently of the container's injection mechanism.

### 8.3. Creating a Facade Just to Lower the Count

A `BigFacade` receiving seven dependencies and exposing seven pass-through methods does not necessarily reduce system coupling. Add a facade or sub-service only when it **encapsulates a meaningful task**, has a clear contract, and reduces what the caller needs to know.

### 8.4. Creating an Interface per Class Without Boundaries

Renaming `EmailSender` to `IEmailSender` can leave every coupling detail intact if the contract still leaks provider-specific types. The **Dependency Inversion Principle (DIP)** calls for consumers to depend on abstractions tailored to their needs, not just adding an interface.

### 8.5. Over-Splitting

A class doing nothing beyond one forwarding call with no rules or distinct purpose can inflate object counts, file counts, and flow-tracing difficulty. Refactoring counts as helpful only when it **lowers change cost, raises cohesion, or clarifies policy**, even if class count increases.

## 9. Scope, Lifecycle, and Resource Considerations

A long constructor can arise when a class receives multiple dependencies with **different lifecycles**. That is another reason to inspect, though not automatically a bug:

- A `ReportComposer` holding no per-request state can be shared if its collaborators are safe under that sharing model.
- `Clock` can usually be shared; a data reader or network client may require configuration, synchronization, or timely closing.
- A singleton should not hold per-request-only data directly in mutable fields. Injecting a shorter-scoped object into a long-lived object must be resolved via container semantics or by redesigning where data is fetched.
- If an object owns an `AutoCloseable` or expensive connection, clarify **who creates, who uses, and who closes**. Adding `Closeable` to a constructor does not solve ownership automatically.

Before introducing a container, the **composition root** is the right place to decide instantiation, sharing, and teardown of dependencies. When moving to a DI container, verify each component's scope configuration. A container helps enforce lifecycle strategies; it does not decide whether a strategy fits business rules.

## 10. A Controlled Review and Refactoring Process

When encountering a long constructor in a Java project, you can follow this sequence:

1. **Record observable behavior.** What do public methods do, return, and produce as side effects? Identify guarantees that must remain intact during edits.
2. **Classify parameters.** Separate collaborators, state data, configuration, and factories/providers; check whether per-request data was accidentally placed in the constructor.
3. **Map dependency usage.** Note which methods call which dependencies, which steps they serve, and which dependencies always change together.
4. **Find reasons to change.** Base this on business requirements, past bugs, change history, or adapter swap scenarios; avoid splitting by arbitrary numbers.
5. **Propose named boundaries with clear contracts.** For instance, `ReportComposer` is responsible for composing reports; `ReportDistributor` distributes composed reports. Avoid vague names like `Helper` just to lower parameter counts.
6. **Move behavior into the objects that own it.** The coordinator invokes high-level capabilities; it no longer needs to know detailed sub-rules.
7. **Keep required dependencies in constructors.** Use `Objects.requireNonNull` or appropriate invariant checks, keeping implementation selection at the composition root.
8. **Re-test happy and failure paths.** Unit tests per responsibility, ordering/coordination tests where relevant, and integration tests for real adapters if present.
9. **Evaluate post-refactoring cost.** Did responsibilities, APIs, dependencies per class, and blast radius of changes genuinely improve? If you only added indirection, consider reverting.

Preserving behavior is mandatory: when splitting a multi-side-effect flow across multiple services, the ordering of persistence, notifications, auditing, and exception handling can determine correctness. **Do not silently alter error policies or transaction boundaries just because you are refactoring structure.**

## 11. When a Long Constructor Can Still Be Reasonable

There are cases where forcing a reduction is unwise:

| Scenario | Why it can be acceptable | What should still be verified |
| --- | --- | --- |
| **Composition root** or application config class | Its job is precisely knowing implementations and wiring the object graph | Resource ownership, initialization order, scope, and config |
| **Application orchestrator** for a complex use case | One workflow may require coordinating many distinct capabilities | Is the class implementing detailed rules that belong to sub-steps? |
| **Value object with many required fields** | Values describe a single unified domain concept | Are invariants clear; would builders or value objects improve API ergonomics? |
| **Configuration validated together** | A group of configuration parameters genuinely belongs to one shared concept | Are you avoiding a grab-bag of unrelated parameters? |
| **Legacy system gradually migrating to constructor injection** | Parameter count rose because hidden dependencies were surfaced | Once transparent, do clearer boundaries emerge for further improvement? |

For example, a **builder** helps when an object has many configuration options, yet a builder does not fix a service carrying too many responsibilities. For required service dependencies, a constructor usually exposes omissions more clearly than a chain of setters not guaranteed to be called completely.

## 12. Self-Check

**Scenario A.** `OrderService` has a constructor taking `PaymentGateway`, `InvoiceGenerator`, `EmailSender`, `InventoryService`, `AuditLogger`, and `Clock`. The team moves all of them into `ServiceDependencies` so the constructor has one parameter. Is the problem solved?

**Hint:** No evidence of that yet. The dependencies and responsibilities still exist. Examine which behavior clusters genuinely belong to the same use case, which steps carry independent policies, and whether change scope and test setup shrink after splitting.

**Scenario B.** A constructor takes six parameters describing an immutable `PostalAddress`; all are required values validated inside the constructor. Should it be split into three classes to hit "at most two parameters"?

**Hint:** No. This is primarily a question of data representation, not six collaborators. Evaluate address cohesion, invariants, and API usability.

**Scenario C.** After replacing field injection with constructor injection, a service exposes eight dependencies and unit test setup grows longer. Should you revert to field injection?

**Hint:** Not merely because the signature grew long. The constructor is displaying dependencies that already existed. Inspect responsibilities and usage clusters to refactor the root cause, while keeping construction valid and testable.

**Scenario D.** `PublishReportUseCase` drops to three dependencies after refactoring, yet when notification fails the report was already saved. Does a short constructor prove the design is complete?

**Hint:** No. Responsibility boundaries are clearer, yet error policies, retries, idempotency, and publication state still need specification and tests. That is a different requirement from splitting classes.

**Scenario E.** An orchestrator needs five collaborators, all participating in handling one request and each representing a distinct capability with a clean contract. Must you add a facade just to reduce to three parameters?

**Hint:** No. If the class has one clear responsibility, the dependency footprint stems genuinely from the use case, and there is no meaningful sub-behavior cluster to extract, adding a facade may only add an extra indirection layer.

## 13. Takeaways

- **Constructor size is a design signal**, useful because constructor injection surfaces required dependencies; it is not a direct measure of responsibility count.
- **Counting parameters is only the first step.** Accurate assessment requires checking parameter kinds, dependency clusters, reasons to change, cohesion, and class behavior.
- **Refactor by responsibility and contract**, not merely to shrink parameter counts. Extracted objects must own meaningful behavior and clarify change boundaries.
- **Do not hide dependencies** with field injection, service locators, or service-bag objects to dodge long constructors.
- **A composition root may legitimately know many dependencies** because it is responsible for creating and wiring the object graph. Introducing a DI container later does not replace designing scopes, lifecycles, and correct behavior.
- **A short constructor does not guarantee a correct workflow**: error handling, consistency, and side effects must be designed and verified separately.

When you see a long constructor, ask: **"Which responsibility does each dependency serve, which responsibilities truly belong to this class, and where will changing one part of behavior propagate?"** Answering those questions carries far greater design value than a fixed parameter-count limit.
