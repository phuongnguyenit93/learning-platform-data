# Assuming DI automatically makes a system comply with all design principles

A Java application may use `@Inject`, constructor injection, or a DI container to supply every dependency, yet still have **classes holding too many responsibilities**, **poor abstraction contracts**, **implementations that cannot substitute for one another**, **circular dependencies**, **resources held under the wrong lifecycle**, or **tests coupled to implementation details**. DI clarifies and changes **how collaborators are supplied**; it does not evaluate architectural quality or business correctness on its own.

The misconception to avoid in the **Design Errors** chapter is:

> "Once we use Dependency Injection, we automatically follow SOLID and good design principles."

That is **not true**. A system can apply DI proficiently while still violating the **Single Responsibility Principle (SRP)**, **Open/Closed Principle (OCP)**, **Liskov Substitution Principle (LSP)**, **Interface Segregation Principle (ISP)**, **Dependency Inversion Principle (DIP)**, or principles of state management, resource handling, and ownership.

This lesson belongs to the **DEPENDENCY_INJECTION** module: learning **DI and Inversion of Control (IoC)** to separate **using** dependencies from **creating and wiring** objects; practicing constructor injection, composition roots, scopes, lifecycles, and testing in **plain Java** before adopting a DI container. The focus here is **evaluating design independently**, rather than treating the presence of interfaces, annotations, or frameworks as a certificate of quality.

## 1. Learning outcomes

After this lesson, you will be able to:

- State accurately **what DI solves**, what DI **does not** guarantee, and how DI relates to IoC and DIP.
- Spot a class using syntactically valid constructor injection that still lacks cohesion, depends on the wrong abstraction, or manages state unsafely.
- Analyze SRP, OCP, LSP, ISP, and DIP individually on a DI-wired object graph.
- Explain why an interface is not automatically a **good contract**, and why two classes implementing the same interface may still **not be behaviorally substitutable**.
- Design a small use case with fitting ports, a clear composition root, and both **state-based** and **interaction-based** tests in plain Java.
- Identify additional required evidence: contract tests, wiring tests, integration tests, lifecycle checks, and failure handling.
- Use a review checklist to detect the **"injected means well-designed" misconception** in real systems.

## 2. DI is a wiring mechanism, not an architecture validator

**Dependency Injection (DI)** is the technique of supplying dependencies to an object from **the outside**, rather than letting the object create or look up those dependencies itself. In plain Java, constructor injection can be as simple as:

```java
final class EnrollmentService {
    private final EnrollmentRepository repository;

    EnrollmentService(EnrollmentRepository repository) {
        this.repository =
                java.util.Objects.requireNonNull(repository, "repository");
    }
}
```

A **composition root** creates implementations and wires them into consumers:

```java
// Structural illustration: remaining types are defined by the application.
EnrollmentRepository repository = new JdbcEnrollmentRepository(dataSource);
EnrollmentService service = new EnrollmentService(repository);
```

DI helps:

- **Expose required dependencies** in the constructor API, making the object graph easier to see.
- **Swap collaborators** in unit tests with fakes, stubs, or spies without starting full infrastructure.
- **Centralize implementation selection** at the composition root, avoiding business code reading config or calling `new` on adapters.
- **Manage sharing and lifecycles** at the wiring boundary when the root/host is designed properly.

Yet DI alone **cannot decide** how many responsibilities fit a class, which interfaces should be split, which policies belong to the domain, whether an adapter honors its contract, whether transactions are sound, or whether shutdown frees all resources properly.

### 2.1. Three layers of evaluation to keep distinct

| Evaluation layer | Question | Does DI answer it automatically? |
| --- | --- | --- |
| **Supplying dependencies** | Who creates `repository` and passes it to `service`? | **Can be** solved via constructor injection and a root |
| **Contract/responsibility design** | Is the service doing too much? Does the port express business needs? | **No**; requires analyzing SRP, ISP, DIP, and cohesion |
| **Behavior/operations** | Are two adapters equivalent? Are there race conditions, rollbacks, or resource leaks? | **No**; requires contracts, tests, and lifecycle policies |

Even when a container can detect **missing bindings**, **circular dependencies**, or **scope conflicts** in certain cases, it still does not prove the object graph satisfies all design principles. Detection capability also **depends on the framework, version, and configuration**.

### 2.2. Distinguishing DI, IoC, and DIP

- **DI**: supplying collaborators from outside; constructor injection is one example.
- **IoC**: the broader concept where control of instantiation or execution flow is shifted outside the object. DI is one technique to realize IoC for dependency management.
- **DIP**: the principle governing **source-code dependency direction**: high-level policies should not be forced to depend on low-level infrastructure details; both should depend on appropriate abstractions.

You can practice DI **without practicing good DIP**, for example:

```java
// Still constructor injection, yet the consumer knows the concrete JDBC class.
final class EnrollmentService {
    private final JdbcEnrollmentRepository repository;

    EnrollmentService(JdbcEnrollmentRepository repository) {
        this.repository = repository;
    }
}
```

This snippet is not automatically wrong in every context: a stable concrete class with no technology boundary can be a reasonable dependency. Yet if the goal is keeping the use case independent of JDBC for adapter swapping and unit testing, depending directly on `JdbcEnrollmentRepository` is **coupling** worth reviewing. **Injecting from outside** does not eliminate that coupling.

## 3. DI and SOLID principles: different questions

| Principle | Evaluation question | Why is DI not enough? |
| --- | --- | --- |
| **SRP — Single Responsibility** | Does a module/class have a cohesive set of responsibilities tied to a clear actor/reason to change? | Injecting dependencies does not prevent a class from mixing pricing, permissions, reporting, email, and batching |
| **OCP — Open/Closed** | Can behavioral variants be added mainly via extensions at the right boundary without editing many consumers? | The root can pick implementations, yet a business service can still `switch` on concrete classes |
| **LSP — Liskov Substitution** | Does a replacement implementation preserve preconditions, postconditions, and behaviors consumers rely on? | Compilers/containers check only part of types; they do not verify semantics |
| **ISP — Interface Segregation** | Does a consumer depend only on the capabilities it actually uses? | Injecting a "giant" interface still forces consumers to know too much |
| **DIP — Dependency Inversion** | Do high-level policies depend on abstractions shaped by their own needs rather than external details? | Constructor injection can still pass concrete infrastructure classes or interfaces leaking SQL/SDKs |

These principles are **context-sensitive evaluation tools**, not mechanical rules. Using `new` to create a value object does not automatically violate DI/DIP; updating a root with a branch to select a newly added adapter does not automatically violate OCP; a class with several methods can still follow SRP if they serve one cohesive responsibility.

## 4. Counter-example: injecting all dependencies yet still a "God Service"

Consider a course-enrollment system. A service receives all components via its constructor, appearing "DI-compliant":

```java
// Architectural sketch, not a standalone program.
final class RegistrationManager {
    RegistrationManager(
            JdbcEnrollmentRepository repository,
            SmtpGateway smtp,
            PdfReportGenerator reports,
            DiscountTable discounts,
            RoleChecker roles,
            AuditClient audit,
            UsageMetrics metrics,
            CsvExporter exporter) {
        // Stores everything in fields...
    }

    void enroll(...) { /* validates, prices, saves, and sends notifications */ }
    void exportMonthlyCsv(...) { /* aggregates and exports reports */ }
    void regeneratePdf(...) { /* processes documents */ }
    void manageRoles(...) { /* manages user permissions */ }
    void recalculateDiscounts(...) { /* manages promotions */ }
}
```

In terms of **supplying dependencies**, this can be valid constructor injection. Yet the service has many independent reasons to change: enrollment policy, discount rules, CSV/PDF formats, access control, metrics, and email integration. A long constructor is a **signal worth investigating**, not standalone proof that SRP is violated; the substance of responsibilities must be evaluated.

Other problems also remain:

- **DIP:** the consumer depends directly on `JdbcEnrollmentRepository` and `SmtpGateway`, so swapping technology can force edits to the business class.
- **ISP:** if `AuditClient` or `CsvExporter` is a broad interface with many unused methods, the service is dragged along by unneeded contracts.
- **OCP:** if `enroll()` contains `if (gateway instanceof ...)` chains, adding a new provider still requires editing business logic.
- **LSP:** an `SmtpGateway` implementation might silently swallow errors even though callers rely on exceptions to detect failure.
- **Lifecycle:** a singleton manager might retain a per-request session, or close a shared client still needed by other services.

Adding `@Inject` to this constructor **fixes none** of the issues above. A DI container simply supplies configured objects; it does not draw responsibility boundaries for you.

### 4.1. Separating by true responsibility

One possible division of work:

| Component | Primary responsibility |
| --- | --- |
| `EnrollmentService` | Orchestrates creating a valid enrollment |
| `EligibilityPolicy` | Determines who is eligible to enroll per business rules |
| `EnrollmentRepository` | Persists enrollments under the application contract |
| `ConfirmationSender` | Requests confirmation delivery with agreed semantics |
| `EnrollmentReportService` | Aggregates reporting data |
| `ReportExporter` | Converts reports into concrete formats/outputs |
| `AuthorizationPolicy` | Decides access rights per applicable policy |

This is a **reference organization**, not a mandate to always create seven interfaces/classes. When logic is simple, over-splitting only increases complexity. Align responsibilities with **meaningful reasons to change**, then use DI to wire them together.

## 5. DIP does not mean "just add an interface"

Suppose a developer creates an `EnrollmentStorage` interface yet puts JDBC types straight into the contract:

```java
// Illustrative anti-pattern; declares dependency on JDBC API.
interface EnrollmentStorage {
    java.sql.ResultSet query(String sql)
            throws java.sql.SQLException;
}
```

Although the consumer receives an interface via its constructor, it still must understand SQL, `ResultSet`, JDBC exceptions, and closing infrastructure resources. This abstraction does not express the use case's needs; it merely **renames a wrapper around JDBC**.

A port closer to consumer needs:

```java
interface EnrollmentRepository {
    void saveNew(Enrollment enrollment);
}
```

`EnrollmentService` wants to **save a new enrollment**, not execute arbitrary SQL. A JDBC adapter can implement `saveNew(...)` with SQL, while an in-memory adapter uses a `Map`. The contract imposes no specific technology.

Still, a small interface needs **semantics**. For example, does `saveNew` reject duplicate IDs? Does it save synchronously or merely enqueue? Which errors are thrown? Left unspecified, two implementations can exhibit different behavior.

### 5.1. Abstractions should reflect the consumer's needs

A review approach:

1. Write operations the use case actually needs rather than starting from an SDK's method list.
2. Use domain/application types where appropriate instead of returning library connections, cursors, or HTTP responses.
3. State error rules and postconditions that consumers depend on.
4. Check whether an alternative adapter can fulfill the exact same contract.
5. Keep mapping, I/O, and resource ownership details inside the appropriate adapter/host.

Sometimes **no interface is needed**: a pure, immutable, stable collaborator with no infrastructure coupling can be injected as a concrete class. DIP does not mean "every class gets an identically named interface."

## 6. SRP is not proven by constructor count or interface count

**SRP** is better understood through **responsibilities and reasons to change**, not by counting methods. For instance, an application service may need a repository, a policy, and a sender to carry out **one use case**; three dependencies do not turn it into a "God Service."

Conversely, a class taking **one** `ApplicationFacade` dependency that exposes access to the entire database, email, reporting, and admin subsystems can still hide a responsibility issue. Packing dependencies into a `DependenciesBag` just to shorten the constructor **does not improve** cohesion.

### 6.1. SRP questions worth asking

- When **enrollment eligibility rules** change, which class changes?
- When switching from JDBC to another storage API, must the use case change?
- When changing email templates, must the student eligibility policy change?
- When exporting a new report format, must the enrollment workflow change?
- Does a test failing due to a technology change force editing many business tests?

If independent actors/reasons to change keep touching the same class, consider splitting responsibilities. Yet if checks and persistence steps all serve the same use case, do not split solely for "one line of code per class."

## 7. OCP does not mean never editing the composition root

The **Open/Closed Principle** aims to extend behavior at appropriate variation points while minimizing edits to stable logic.

A DI-using design can still have weak OCP:

```java
// Sketch: the service still knows every concrete implementation.
void sendConfirmation(ConfirmationSender sender, Enrollment e) {
    if (sender instanceof SmtpConfirmationSender) {
        // SMTP-specific handling...
    } else if (sender instanceof ApiConfirmationSender) {
        // HTTP API-specific handling...
    }
}
```

Injecting an interface achieves no decoupling of variants if the consumer keeps branching on **concrete types**.

A better approach has every adapter honor the same contract:

```java
interface ConfirmationSender {
    void requestConfirmation(Enrollment enrollment);
}
```

The service simply calls `sender.requestConfirmation(enrollment)`. Adding an adapter can just require:

1. Writing a new implementation honoring the contract.
2. Configuring/registering it at the composition root.
3. Adding contract, wiring, and integration tests.

**Updating the composition root** to pick a new adapter is usually an **intentional change at the variation point**, not a sign that OCP failed. There is no need to build a complex plugin engine or reflection machinery just to avoid editing a clear configuration branch.

**Note:** decisions about student discounts, permissions, or course status can be dynamic business policies rather than bootstrap implementation choices. The root wires policies/strategies; per-request selection logic belongs where business rules are owned.

## 8. LSP: two classes implementing the same interface may still not be substitutable

Suppose the contract of `EnrollmentRepository.saveNew` is:

> If the ID does not exist, save a new enrollment; if the ID already exists, report an error and do not overwrite existing data.

An in-memory adapter uses `putIfAbsent`, while a JDBC adapter relies on a unique constraint and translates the error appropriately. Both preserve the contract.

Another implementation might do:

```java
// Sketch violating the stated semantics.
final class OverwritingEnrollmentRepository
        implements EnrollmentRepository {
    public void saveNew(Enrollment e) {
        // UPSERT: overwrites even an existing record with the same ID.
        // Same signature, yet violates the "save NEW" contract.
    }
}
```

The Java compiler accepts the method. The DI container injects the object cleanly. Yet the use case relies on **duplicate IDs being rejected**, and the new implementation breaks that guarantee.

Another example: `ConfirmationSender` has the contract "throw an error when unable to accept a delivery request"; an adapter that silently logs and returns success when skipped misleads callers about the outcome.

**LSP is about behavioral substitutability**, not merely `implements` syntax. When designing a port, consider:

- **Preconditions:** implementations must not impose stricter requirements absent from the contract.
- **Postconditions:** return values, state, and side effects match what the port promises.
- **Invariants:** data never enters a state contradicting rules consumers trust.
- **Error semantics:** exceptions, outcomes, or retryability remain consistent across implementations.

Test doubles must also adhere to the parts of the contract tests rely on. An overly permissive fake does not prove the real adapter behaves properly.

## 9. ISP: injecting a bloated interface still creates needless coupling

An omnibus interface might look like this:

```java
// Conceptual code: too many unrelated needs.
interface SchoolPlatformGateway {
    void saveEnrollment(Enrollment enrollment);
    void sendEmail(String address, String message);
    byte[] exportPdf(String courseCode);
    void revokeUserRole(String userId);
    void updateBilling(String accountId);
}
```

If `EnrollmentService` needs only `saveEnrollment` and `sendEmail`, receiving the whole `SchoolPlatformGateway` exposes it to an overly broad abstraction, adds extra reasons to change, and complicates writing concise test doubles.

Consider splitting by consumer capabilities:

```java
interface EnrollmentRepository {
    void saveNew(Enrollment enrollment);
}

interface ConfirmationSender {
    void requestConfirmation(Enrollment enrollment);
}
```

**ISP does not force every single method into its own interface.** A port with several operations sharing one responsibility—such as `findById`, `saveNew`, and `updateStatus`—can be completely reasonable. The criterion is **not forcing consumers to depend on capabilities they do not use**, paired with healthy cohesion.

## 10. Plain Java example: proper DI, principles verified individually

Let us implement a **course enrollment** use case. The application service must construct a valid enrollment, check age eligibility, save the enrollment, and request a confirmation.

Responsibilities are divided into:

- `Enrollment`: enrollment data and basic structural invariants.
- `EligibilityPolicy`: eligibility rule, swappable per product.
- `EnrollmentRepository`: contract to save a new enrollment, rejecting duplicate IDs.
- `ConfirmationSender`: contract to request confirmation, leaking no email/SDK details.
- `EnrollmentService`: orchestrates **one use case**.
- `compose()`: selects and wires the graph from concrete implementations.

**Boundaries of the example:** adapters run **in memory or on console**, send no real emails, connect to no database, guarantee no cross-system transactions, and are single-threaded. The age rule **18** is purely a teaching assumption, not a real admissions policy.

### 10.1. Complete `Main.java` program

Save all of the following code into **`Main.java`**:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class Main {
    // Use-case command; contains no HTTP or JDBC types.
    static final class EnrollmentRequest {
        final String id;
        final String learner;
        final int age;
        final String courseCode;

        EnrollmentRequest(
                String id, String learner, int age, String courseCode) {
            this.id = id;
            this.learner = learner;
            this.age = age;
            this.courseCode = courseCode;
        }
    }

    // Domain value: enforces structural validity.
    static final class Enrollment {
        final String id;
        final String learner;
        final int age;
        final String courseCode;

        Enrollment(EnrollmentRequest request) {
            Objects.requireNonNull(request, "request");
            this.id = requireText(request.id, "id");
            this.learner = requireText(request.learner, "learner");
            this.courseCode =
                    requireText(request.courseCode, "courseCode");
            if (request.age < 0) {
                throw new IllegalArgumentException("age cannot be negative");
            }
            this.age = request.age;
        }

        private static String requireText(String value, String name) {
            if (value == null || value.isBlank()) {
                throw new IllegalArgumentException(name + " is required");
            }
            return value;
        }
    }

    // Dedicated policy; use case does not choose implementation itself.
    interface EligibilityPolicy {
        void ensureEligible(Enrollment enrollment);
    }

    static final class AdultEligibilityPolicy
            implements EligibilityPolicy {
        @Override
        public void ensureEligible(Enrollment enrollment) {
            if (enrollment.age < 18) {
                throw new IllegalArgumentException(
                        "learner must be at least 18");
            }
        }
    }

    // Outbound ports: express needs without leaking JDBC/SMTP.
    interface EnrollmentRepository {
        // Records with duplicate IDs must be rejected, not overwritten.
        void saveNew(Enrollment enrollment);
    }

    interface ConfirmationSender {
        // Requests confirmation; does not promise a real email was sent.
        void requestConfirmation(Enrollment enrollment);
    }

    // Application service orchestrating one use case.
    static final class EnrollmentService {
        private final EligibilityPolicy eligibility;
        private final EnrollmentRepository repository;
        private final ConfirmationSender confirmations;

        EnrollmentService(
                EligibilityPolicy eligibility,
                EnrollmentRepository repository,
                ConfirmationSender confirmations) {
            this.eligibility =
                    Objects.requireNonNull(eligibility, "eligibility");
            this.repository =
                    Objects.requireNonNull(repository, "repository");
            this.confirmations =
                    Objects.requireNonNull(confirmations, "confirmations");
        }

        String enroll(EnrollmentRequest request) {
            Enrollment enrollment = new Enrollment(request);
            eligibility.ensureEligible(enrollment);
            repository.saveNew(enrollment);
            confirmations.requestConfirmation(enrollment);
            return enrollment.id;
        }
    }

    // Fake: stateful and enforces the duplicate-ID rule.
    static final class InMemoryEnrollmentRepository
            implements EnrollmentRepository {
        private final Map<String, Enrollment> records =
                new LinkedHashMap<>();

        @Override
        public void saveNew(Enrollment enrollment) {
            Objects.requireNonNull(enrollment, "enrollment");
            if (records.putIfAbsent(enrollment.id, enrollment) != null) {
                throw new IllegalArgumentException(
                        "duplicate enrollment ID");
            }
        }

        Optional<Enrollment> find(String id) {
            return Optional.ofNullable(records.get(id));
        }

        int count() {
            return records.size();
        }
    }

    // Console adapter for illustration: sends no real email.
    static final class ConsoleConfirmationSender
            implements ConfirmationSender {
        @Override
        public void requestConfirmation(Enrollment enrollment) {
            System.out.println(
                    "Confirmation requested for " + enrollment.id);
        }
    }

    // Spy: records requests with no side effects outside tests.
    static final class RecordingConfirmationSender
            implements ConfirmationSender {
        final List<String> requestedIds = new ArrayList<>();

        @Override
        public void requestConfirmation(Enrollment enrollment) {
            requestedIds.add(enrollment.id);
        }
    }

    // Concrete object graph for the demo application.
    static final class Application {
        final EnrollmentService enrollments;
        final InMemoryEnrollmentRepository repository;

        Application(
                EnrollmentService enrollments,
                InMemoryEnrollmentRepository repository) {
            this.enrollments =
                    Objects.requireNonNull(enrollments, "enrollments");
            this.repository =
                    Objects.requireNonNull(repository, "repository");
        }
    }

    // COMPOSITION ROOT: knows concrete classes and chooses dependencies.
    static Application compose() {
        EligibilityPolicy policy = new AdultEligibilityPolicy();
        InMemoryEnrollmentRepository repository =
                new InMemoryEnrollmentRepository();
        ConfirmationSender sender = new ConsoleConfirmationSender();

        EnrollmentService service = new EnrollmentService(
                policy, repository, sender);
        return new Application(service, repository);
    }

    // Plain Java checks, independent of the application graph.
    static void runChecks() {
        InMemoryEnrollmentRepository fake =
                new InMemoryEnrollmentRepository();
        RecordingConfirmationSender spy =
                new RecordingConfirmationSender();
        EnrollmentService sut = new EnrollmentService(
                new AdultEligibilityPolicy(), fake, spy);

        // Happy path: return value, persisted state, and output port.
        String id = sut.enroll(new EnrollmentRequest(
                "TEST-1", "Minh", 20, "JAVA-101"));
        if (!"TEST-1".equals(id)
                || fake.find("TEST-1").isEmpty()
                || !spy.requestedIds.equals(List.of("TEST-1"))) {
            throw new AssertionError("incorrect enrollment behavior");
        }

        // Age policy: reject BEFORE saving and notifying.
        boolean minorRejected = false;
        try {
            sut.enroll(new EnrollmentRequest(
                    "TEST-YOUNG", "Binh", 17, "JAVA-101"));
        } catch (IllegalArgumentException expected) {
            minorRejected = true;
        }
        if (!minorRejected
                || fake.count() != 1
                || spy.requestedIds.size() != 1) {
            throw new AssertionError("ineligible request reached adapters");
        }

        // Repository contract: never overwrite duplicate IDs.
        boolean duplicateRejected = false;
        try {
            sut.enroll(new EnrollmentRequest(
                    "TEST-1", "Other", 24, "JAVA-101"));
        } catch (IllegalArgumentException expected) {
            duplicateRejected = true;
        }
        if (!duplicateRejected
                || fake.count() != 1
                || spy.requestedIds.size() != 1
                || !"Minh".equals(fake.find("TEST-1").get().learner)) {
            throw new AssertionError("duplicate handling violated contract");
        }

        // Dependency failure during save: must not send confirmation.
        EnrollmentRepository failingStore = enrollment -> {
            throw new IllegalStateException("storage unavailable");
        };
        RecordingConfirmationSender afterFailure =
                new RecordingConfirmationSender();
        EnrollmentService failingSut = new EnrollmentService(
                new AdultEligibilityPolicy(),
                failingStore,
                afterFailure);
        boolean saveFailed = false;
        try {
            failingSut.enroll(new EnrollmentRequest(
                    "TEST-2", "Hoa", 21, "JAVA-101"));
        } catch (IllegalStateException expected) {
            saveFailed = true;
        }
        if (!saveFailed || !afterFailure.requestedIds.isEmpty()) {
            throw new AssertionError("confirmation after save failure");
        }
    }

    public static void main(String[] args) {
        Application app = compose();
        String id = app.enrollments.enroll(
                new EnrollmentRequest(
                        "REG-1", "Lan", 20, "JAVA-101"));
        if (app.repository.find(id).isEmpty()) {
            throw new AssertionError("enrollment was not saved");
        }
        System.out.println("Enrollment accepted: " + id);

        runChecks();
        System.out.println("Plain Java checks: PASS");
    }
}
```

### 10.2. Compile and run

With **JDK 11 or later**:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Confirmation requested for REG-1
Enrollment accepted: REG-1
Plain Java checks: PASS
```

The program illustrates four separate checks rather than seeing constructor injection and concluding the design is flawless:

1. **DI:** `EnrollmentService` receives three collaborators via constructor; it does not create adapters itself.
2. **SRP/cohesion:** the service orchestrates **one use case**; age eligibility sits in `EligibilityPolicy`; persistence and notification are separate ports.
3. **DIP/ISP:** the use case depends on small abstractions tied to its own needs, importing no JDBC, SMTP, or unrelated omnibus interfaces.
4. **LSP/contracts:** the fake repository rejects duplicate IDs rather than silently overwriting them; this is a **tested invariant**, not something inferred by the compiler.

**Important:** the example models only a simplified scenario. There are no real transactions, permissions, real email delivery, or distributed consistency; these tests passing **does not prove** all production requirements are met.

### 10.3. Reading the object graph

```mermaid
flowchart TD
    Root["Composition root: compose()"]
    Svc["EnrollmentService<br/>application use case"]
    Policy["EligibilityPolicy"]
    Repo["EnrollmentRepository"]
    Sender["ConfirmationSender"]
    Adult["AdultEligibilityPolicy"]
    Memory["InMemoryEnrollmentRepository"]
    Console["ConsoleConfirmationSender"]
    Root -->|"creates and injects"| Svc
    Root -->|"creates"| Adult
    Root -->|"creates"| Memory
    Root -->|"creates"| Console
    Svc -->|"uses"| Policy
    Svc -->|"uses"| Repo
    Svc -->|"uses"| Sender
    Adult -.->|"implements"| Policy
    Memory -.->|"implements"| Repo
    Console -.->|"implements"| Sender
```

A clean graph proves only structural relationships. To prove classes have sound responsibilities and adapters honor contracts, you must **read semantics and test critical behaviors**. Constructor injection makes this easier, without replacing analysis.

## 11. Easy-to-write tests do not guarantee a sound design

A class taking everything via its constructor may be very easy to pass mocks into, yet if every test must configure ten mocks and verify dozens of internal calls, that can signal:

- A class carrying overly broad responsibilities.
- Overly granular or chatty contracts between classes.
- Tests coupled to **implementation details** rather than business outcomes.
- Collaborators actually belonging to the same use case or bounded context not yet organized clearly.

### 11.1. Choosing the right kind of test double

| Need | Suitable double | What to observe |
| --- | --- | --- |
| Collaborator unused on error path | **Dummy** with guard if invoked | No side effects after invalid input |
| Stubbing a data source to return fixed values | **Stub** | SUT outcome under controlled inputs |
| Simple repository storing/reading in memory | **Fake** | State after operation |
| Recording confirmation requests | **Spy** | Which confirmations were requested |
| Verifying a required expected interaction | **Mock** | Call count, arguments, or ordering when required by contract |

In the example, the fake repository and spy sender verify both **state** and **meaningful interactions**. Still, unit tests do not replace verifying real implementations via **contract tests** and **integration tests**.

### 11.2. Additional test layers

| Test type | What it proves | Example |
| --- | --- | --- |
| **Domain/policy test** | Business rules hold at data boundaries | Age 17 rejected, age 18 allowed |
| **Use case unit test** | Valid enrollments are persisted and confirmation requested | Fake repository, spy sender |
| **Adapter contract test** | Every repository preserves duplicate-ID and error semantics | Run the same suite against in-memory and JDBC adapters |
| **Wiring/composition test** | Root picks the right implementation and creates the right instance counts | Production profile selects the right adapter |
| **Integration test** | Connections, SQL mapping, transactions, network, auth | Adapter works with controlled external systems |
| **Lifecycle test** | No closed resources used, safe shutdown order | Server/listener/pool created and stopped cleanly |

Never measure **test count** or coverage alone to conclude SOLID compliance. Good tests reflect **contracts and real operational risks**.

## 12. DI does not automatically solve scope, state, and ownership

An especially subtle bug is a **captive dependency**: a long-lived object holding a dependency valid only over a shorter span.

```java
// Illustrates a lifetime issue, not a standalone program.
final class SharedEnrollmentService {
    private final RequestSession session;

    SharedEnrollmentService(RequestSession session) {
        this.session = session;
    }

    void enroll(...) {
        session.save(...);
    }
}
```

If `SharedEnrollmentService` is shared across the application lifetime while `RequestSession` is valid only for the first request, **constructor injection is still syntactically valid**, yet the service can end up using a closed session or retaining previous request data.

Other risks:

| Risk | Why DI does not protect automatically | What to examine |
| --- | --- | --- |
| Singleton with per-user mutable state | Container may share one instance across threads | Stateless design or appropriate scope; check thread safety |
| Using `Transaction` after request closes | `final` field still holds an expired reference | Create resource per unit of work; never retain past lifetime |
| Service closes shared HTTP client after each call | Being injected does not grant **ownership** to close | Root/host manages shared resources |
| Factory opens a connection yet nobody closes it | Constructor injection does not reclaim resources automatically | Ownership contract, `try-with-resources`, or explicit lifecycle |
| Constructor activates listener prematurely | Creating objects can cause side effects before graph is ready | Separate construction from activation/start where appropriate |
| Two adapters mutate shared state unsafely | Implementing the same interface does not make code thread-safe | Thread-safe APIs, synchronization, or avoid shared mutable state |
| Partial startup failure | Container does not understand every external rollback/cleanup | Stop/close in order; handle mid-startup errors |

### 12.1. Plain Java for short-lived resources

A design can inject a factory into a handler to create a session per unit of work:

```java
// Sketch: UnitOfWorkFactory/UnitOfWork defined by the application.
void handle(EnrollmentRequest request) {
    try (UnitOfWork unit = unitFactory.open()) {
        enrollmentWorkflow.process(request, unit);
        unit.commit();
    }
}
```

Here you must know the **actual contract** of `commit`, `close`, and rollback rather than assuming every `AutoCloseable` rolls back transactions automatically. For asynchronous work, never retain a request's session in a callback running after the request ends; pass appropriate data and allocate resources for the task's lifetime.

### 12.2. DI container does not equal "ready"

A bean constructed/injected successfully may not have opened connections or registered listeners yet. Conversely, if a constructor opens sockets immediately, the graph may be incomplete while traffic begins. Distinguish:

```text
Configuration validated
  -> Object graph constructed
  -> Required resources activated
  -> Readiness checked
  -> Requests accepted
  -> Graceful shutdown
  -> Resources closed by owners
```

This is a **mental sequence**, not a mandatory API for every framework. A simple batch program may need no listeners or readiness endpoints; a long-running server must have fitting operational policies.

## 13. DI also does not handle transactional consistency automatically

In `EnrollmentService.enroll(...)`:

```text
1. Validate data and learner eligibility
2. repository.saveNew(enrollment)
3. confirmations.requestConfirmation(enrollment)
4. Return ID
```

If step 2 succeeds yet step 3 throws, the data may **already be saved** while the caller receives an exception. Simply having the service depend on two separate interfaces **does not create a transaction spanning the database and the notification system**.

Depending on requirements, options can include:

- Writing an **outbox** record in the same transaction as creating the enrollment, with a worker sending confirmation afterward.
- Returning a **saved, pending confirmation** state rather than pretending every step completed.
- Retrying with an **idempotency key** and rules for handling duplicate notifications.
- Designing **compensation** or recovery workflows when external steps cannot participate in an atomic transaction.

These are reliability and business decisions; **DI merely clarifies where dependencies and side-effect boundaries sit**, without defining a consistency strategy itself.

## 14. Using a DI container: annotations are not design proof

In a framework, developers can annotate constructors with `@Inject` or equivalents, or let the container infer the constructor. This can:

- Reduce manual wiring code.
- Choose implementations by configuration/qualifier.
- Manage certain scopes and lifecycles.
- Catch some graph configuration errors at startup.

Yet it does not guarantee:

1. **SRP:** the container will happily inject an eight-dependency, multi-responsibility "God Service."
2. **ISP/DIP:** the container will happily inject an interface leaking JDBC or a concrete SDK client.
3. **LSP:** the container does not prove two implementations share the same behavior or data invariants.
4. **OCP:** classes can still branch on concrete adapter types on every request.
5. **Lifecycle:** a singleton can hold a stale request context if configs/proxies/providers are misused.
6. **Concurrency safety:** shared instances can still suffer race conditions.
7. **Operational readiness:** connections, readiness, timeouts, transactions, and graceful shutdown must be designed and tested separately.

**No single rule applies across every container.** Some frameworks reject invalid scope wiring or supply scoped proxies; others permit resolution and expect developer care. Read the exact docs for your framework version and test against real configuration.

### 14.1. Do not use the container as a service locator in business logic

```java
// Anti-pattern: assumes Container is an external API.
final class EnrollmentService {
    void enroll(EnrollmentRequest request) {
        EnrollmentRepository repo =
                GlobalContainer.get(EnrollmentRepository.class);
        // ...
    }
}
```

This **hides dependencies**: the constructor does not reveal the service needs a repository; unit tests must control the global container; resource scopes become hard to track.

Better, let the root/container inject the contract:

```java
final class EnrollmentService {
    private final EnrollmentRepository repository;

    EnrollmentService(EnrollmentRepository repository) {
        this.repository =
                java.util.Objects.requireNonNull(repository);
    }
}
```

Injecting a **provider/factory** to create resources at the right time differs from a global service locator: the factory must have a **narrow contract** with defined scope and ownership, never becoming a "backdoor to the entire container."

## 15. Evaluation checklist for systems already using DI

When reviewing an object graph, inspect along independent dimensions rather than just looking for annotations:

| Dimension | Review question | Warning sign to investigate |
| --- | --- | --- |
| **Responsibility boundaries** | Does the service hold one cohesive group of responsibilities? | One class handles enrollments, reports, roles, exports, and emails |
| **Dependency direction** | Does the use case import JDBC, SMTP, or HTTP SDKs? | Port returns `ResultSet` or consumer needs a concrete adapter |
| **Interface cohesion** | Does the consumer receive only the capabilities it needs? | System-wide interface with dozens of methods |
| **Substitutability** | Do implementations honor the same contract? | Adapter A rejects duplicates while adapter B overwrites |
| **Extension points** | Does adding an adapter edit many business services? | `instanceof` or `switch` on classes inside consumers |
| **Composition root** | Are implementation/config choices centralized? | `System.getenv()` and `new` adapters inside use cases |
| **Configuration** | Are defaults safe, errors fail-fast, secrets protected? | Invalid config falls back silently to no-op in production |
| **Scope/lifetime** | Does a long-lived object hold a request/task resource? | Singleton retains a transaction or request context |
| **Ownership** | Who creates, starts, stops, and closes resources? | Consumer closes a shared pool or forgets to close a lease |
| **Concurrency** | Are shared objects thread-safe? | Mutable per-request state inside a singleton |
| **Contracts/tests** | Are real behaviors and adapters tested? | Only checking whether beans inject |
| **Failure semantics** | What if saving succeeds yet sending fails? | Assuming DI automatically rolls back or retries safely |

A productive exercise is **drawing source-dependency edges** separately from **runtime call paths**. That reveals cases where an application service calls through an interface yet still imports an SDK elsewhere, or where a singleton indirectly retains a short-lived resource behind a facade.

## 16. Roadmap for improvement without turning DI into an end in itself

If code already uses DI yet remains hard to change, follow these steps:

1. **Isolate one use case** and lock down behavior to preserve, including failure paths, with characterization tests as needed.
2. **Locate independent reasons to change** packed into one class; prioritize splitting responsibilities with real impact.
3. **Define ports at the consumer side**, expressing domain/application needs rather than copying SDKs.
4. **Refactor constructor injection** to reveal needed dependencies; avoid service locators or system-wide bags.
5. **Move implementation selection to the composition root**; type and validate configuration before wiring the graph.
6. **Check LSP** via contract tests across substitutable adapters.
7. **Audit scope/ownership** when moving instantiation sites; avoid accidentally turning short-lived resources into singletons.
8. **Write behavioral unit tests** with fitting fakes/stubs/spies; avoid mocking every internal call.
9. **Add integration and lifecycle tests** for databases, networks, transactions, and startup/shutdown as needed.
10. **Re-evaluate after refactoring:** have reasons to edit business services when swapping infrastructure dropped, and have unintended regressions decreased?

Not everything has to happen at once. In large codebases, break changes into reviewable, reversible steps; preserve production execution paths while adjusting selection, scope, or ownership unless intentionally changing behavior.

### 16.1. When are extra abstractions unnecessary?

If an immutable value object, simple pure strategy, or local calculation carries no technology dependencies, creating an extra interface just to "complete SOLID" adds noise. Base the decision on:

- Genuine need for substitution or faking.
- Stable boundary between business logic and infrastructure.
- Readability, testability, and responsibility clarity.
- Cost of maintaining the abstraction versus its benefit.

Good design is not measured by **annotation count, interface count, or class count**. Those tools help only when they serve a clear boundary.

## 17. Practical exercise: evaluate an "everything is injected" architecture

Suppose a team has this structure:

```text
RegistrationController (singleton)
  -> RegistrationManager (singleton)
       -> SchoolPlatformGateway (broad interface)
            -> JdbcAndSmtpGateway (implementation)
       -> RequestSession (valid only within one request)
       -> GlobalConfig (mutable)
```

`RegistrationManager` handles enrollments, PDF exports, email reports, and user role changes. `JdbcAndSmtpGateway` sometimes silently overwrites duplicate enrollment IDs. `RequestSession` is injected into the manager at startup, and the manager reuses it on later requests.

**Tasks:**

1. Point out where **DI is present** yet does not prove **DIP** is sound.
2. Identify independent responsibility groups to review under **SRP**.
3. Explain the **ISP** problem with `SchoolPlatformGateway`.
4. Identify an **LSP** violation in enrollment persistence behavior.
5. Analyze the **captive dependency** and ownership of `RequestSession`.
6. Propose a revised object graph and the role of the composition root.
7. Outline at least one unit test, one contract test, and one lifecycle test proving the improvement works.

**Hints:** separate enrollment and reporting use cases; define consumer-driven ports such as `EnrollmentRepository`, `ConfirmationSender`, and `ReportExporter`. The root wires concrete adapters; a request handler/factory manages per-request sessions. Contract tests verify duplicate IDs are not overwritten; lifecycle tests confirm no calls hit a session after closing. No new interfaces are needed for simple value objects.

## 18. Self-check

**Scenario A.** A service accepts `JdbcInvoiceRepository` via its constructor. It never calls `new` itself. Is this DI, and is DIP already good?

**Hint:** It is constructor injection; however, the service still depends directly on JDBC details. If the goal is separating business logic from infrastructure, design a business-need port and inject that port instead.

**Scenario B.** Every class has an interface of the same name, yet `OrderRepository` returns a `ResultSet` and throws `SQLException`. Can we conclude the design follows DIP?

**Hint:** No. The interface still leaks JDBC details into the consumer. Abstractions should reflect consumer needs with clean contracts.

**Scenario C.** `EnrollmentService` receives three collaborators: policy, repository, and sender. Do three constructor parameters violate SRP?

**Hint:** Not automatically. If all three serve one use case and logic remains cohesive, that can be a good design. Look at reasons to change and responsibilities rather than counting parameters.

**Scenario D.** Two repositories implement `EnrollmentRepository`, yet one adapter overwrites duplicate IDs while the other rejects them. Both the compiler and container accept them. What is the issue?

**Hint:** The implementations do not uphold the same behavioral contract; this is an LSP risk. Define and test the duplicate-ID rule explicitly.

**Scenario E.** A developer adds a new confirmation adapter and must edit 12 service classes to branch on `instanceof`. What is this a symptom of?

**Hint:** Poor substitution boundaries, leaving OCP poorly supported. Move adapter selection to the composition root so services call a port with a shared contract.

**Scenario F.** A container creates a singleton service holding the first request's session. Since the object was injected with the right type, can it be shared safely?

**Hint:** No. This can be a captive dependency causing use-after-close or request-state leakage. Scope and ownership must be controlled properly.

**Scenario G.** All unit tests with fakes pass, yet production fails during concurrent database writes. Did DI fail?

**Hint:** DI may still be supplying dependencies accurately. Fakes do not simulate full real-world concurrency, constraints, or transactions; integration/contract tests and concurrency design are needed.

**Scenario H.** A service injects a single large interface, using only two out of twenty methods. Does injecting just one dependency prove ISP compliance?

**Hint:** No. ISP examines **which capabilities a consumer is forced to depend on**, not the number of injected instances. Split contracts along cohesive needs.

**Scenario I.** The root must add a configuration branch to select a new adapter. Does that immediately violate OCP?

**Hint:** No. The root is the composition decision point designed to change when new implementations arrive. What matters is that stable business services are not forced to change for adapter details.

**Scenario J.** Simply seeing `@Inject` and a few interfaces means you can skip reviewing contracts, scopes, and operational failure handling—right?

**Hint:** No. Review each design dimension and verify with appropriate unit, contract, wiring, integration, and lifecycle tests.

## 19. Takeaways

- **DI supplies dependencies from outside; it does not certify design quality.**
- **DIP differs from DI:** depending on business-aligned abstractions differs from merely injecting a concrete class or placing any interface in between.
- **SRP, OCP, LSP, and ISP must be evaluated independently** based on responsibilities, extensibility, behavioral substitutability, and contract breadth.
- **Implementing the same interface is not enough for substitutability**: preconditions, postconditions, error behavior, and key invariants must hold.
- **Constructor injection makes dependencies visible**, yet does not automatically resolve shared state, scopes, captive dependencies, ownership, or resource cleanup.
- **A DI container does not provide transactions, thread safety, or readiness automatically.** A framework can help manage some mechanics, yet contracts and operations still require design.
- **Testing only that injection succeeds is insufficient**: write unit, contract, wiring, integration, and lifecycle tests aligned with risks.
- **The purpose is improving boundaries and behavior**, not maximizing interfaces, classes, or annotations.

When you see a system "already using DI," ask next: **"Are responsibilities cohesive? Do dependencies point toward the right contracts? Can implementations be swapped while preserving behavior? Do resources have the right scopes and owners?"** Only when those questions can be answered and verified is there solid ground to say the design is moving closer to the intended principles.
