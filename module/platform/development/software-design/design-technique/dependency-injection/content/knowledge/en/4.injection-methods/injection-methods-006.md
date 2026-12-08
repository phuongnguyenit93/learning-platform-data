# Comparing by Requiredness, Immutability, and Usage Timing

In the **Injection Methods** chapter of the **Dependency Injection** module, we do not merely ask "what injection methods exist?" — we need to know **why to choose each one**. A dependency may be required for an object to function, be an optional utility, or appear only during a single task execution. It may be held fixed throughout the object's lifecycle, allowed to be replaced after creation, or not need to be stored as a field at all.

**Dependency Injection (DI)** is a technique where a consuming component receives dependencies from the outside, thereby separating **usage** from **object creation and wiring**. This is one way of implementing **Inversion of Control (IoC)**. We will start with plain Java and **constructor injection**, wire objects manually at the *composition root*, examine **scope** and **lifecycle** issues, and then relate them to DI containers.

After this lesson, you will be able to:

- Choose among **constructor injection**, **setter injection**, **field injection**, and **method-parameter injection** according to concrete constraints.
- Explain why required dependencies should be present at initialization; distinguish `final` on a **reference** from immutability of the **referenced object**.
- Recognize the difference between a dependency whose lifetime matches the service and a dependency used only for individual operations.
- Wire and test a Java service manually without a DI container; know when a factory/provider is useful.

## 1. Three questions that determine the injection method

Imagine a report-export service with three components:

1. `ReportRepository` supplies the data: without it, the service cannot export reports.
2. `ExportObserver` receives completion notifications to display progress: the notification feature may be disabled.
3. `Writer` is the output destination: each export may write to a file, memory, or a different stream.

All three components can be **supplied from the outside**. However, the timing and responsibility of providing them may differ. Before choosing syntax, ask three questions:

| Decision axis | Question to answer | Design implication |
| --- | --- | --- |
| **Requiredness** | Without the dependency, does the object still remain in a valid state and perform its core job? | If **no**, require it right when constructing the object. If **yes**, default behavior or optional configuration can be used. |
| **Immutability** | Does the reference to the dependency need to change after initialization? | If not, prefer a `final` field assigned in the constructor. If there is a reason to change it, define a reconfiguration protocol and ensure consistency. |
| **Usage timing** | Is the dependency used across multiple calls or does it only exist for a single execution? | Stable dependencies belong in the constructor; per-operation dependencies fit method parameters better, or are created on demand via a factory/provider. |

A single class can apply **multiple injection methods at the same time**, because individual components have different constraints. There is no rule that everything must go into the constructor or that every dependency must become a bean in a container.

## 2. Comparison table of injection methods

| Injection method | When is it supplied? | Required dependency? | Preserves `final` reference? | Best suited for | Main risk |
| --- | --- | --- | --- | --- | --- |
| **Constructor injection** | During `new` object creation | **Yes**, especially suitable | **Yes** | Essential dependencies stable throughout the consumer's lifecycle | Long constructors can expose a class taking on too many responsibilities; hard to use directly for task-time-only resources |
| **Setter injection** | After creation; can be called again | Usually **no**; should be optional | **No**, if field is changed after creation | Enabling/disabling secondary features, intentional configuration swaps | Unconfigured state, changes mid-use, concurrency issues |
| **Field injection** | Framework/container assigns directly to field, typically after constructor | Not reliably expressed via constructor API | Normally **no** | Mostly for reading and maintaining legacy framework code | Hidden dependencies, hard to instantiate with `new`, risk of an unassigned-field phase |
| **Method-parameter injection** | When the caller invokes the operation | Can be required **for that operation** | No need to store a field | Output sinks, contexts, or collaborators that vary per call | Bloated API if callers are forced to pass stable services as well |
| **Injected factory/provider** | Factory/provider supplied upfront; needed object created/obtained later | Depends on the contract | Factory reference can be `final` | On-demand creation, selecting implementations from runtime data, handling lifecycle mismatches | Hiding creation cost, resource ownership, or accidentally creating objects per call |

**Note:** This table describes **design practices**, not absolute guarantees. For instance, a framework may still enforce calling a setter, yet Java itself does not guarantee it was called before the object is used. Or a constructor might accept `null` if it omits input validation; therefore, "required" must be turned into a class invariant through the API and proper checks.

## 3. Constructor injection: required and ready to use

This is usually the default choice for **essential dependencies with stable identity** throughout the consumer's lifetime.

```java
import java.util.Objects;

interface ReportRepository {
    String load(String reportId);
}

interface ReportFormatter {
    String format(String rawContent);
}

final class ReportService {
    private final ReportRepository repository;
    private final ReportFormatter formatter;

    ReportService(ReportRepository repository, ReportFormatter formatter) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.formatter = Objects.requireNonNull(formatter, "formatter");
    }

    String render(String reportId) {
        return formatter.format(repository.load(reportId));
    }
}
```

With this API, `new ReportService()` does not compile because two arguments are missing; passing `null` makes the constructor fail early. Every successfully created instance holds references to both required dependencies. Because both fields are `final`, code in `ReportService` cannot reassign them after the constructor.

However, distinguish carefully:

```java
private final ReportRepository repository;
```

`final` **only prevents reassigning the field**. It does not make the repository object immutable, does not make multi-threaded access automatically safe, and does not specify when connections/resources managed by the repository must be closed. A `final List<String>` can still have `add` or `remove` called on it if the list itself is mutable.

When using constructor injection, we guarantee an important part of object state: **required references are supplied before the object begins serving requests**. Configuration validation and the behavior of the dependencies themselves still need to be handled separately.

### When a constructor has too many parameters

Do not rush to switch to field injection just to make the constructor look shorter. Six or seven required dependencies may signal that a class is carrying too many responsibilities, though there is no single arithmetic threshold for every case. Ask: is there a group of behaviors that should move into a separate collaborator? Can a well-scoped configuration object replace multiple related primitives? Only introduce an abstraction when it reflects a genuine responsibility.

## 4. Setter injection: optional configuration and replaceability

Setters fit when the object can still operate meaningfully **even when the setter has not been called**. For example, notifying export progress is an optional utility.

```java
interface ExportObserver {
    void exported(String reportId);
}

final class ReportServiceWithObserver {
    private final ReportRepository repository;
    private ExportObserver observer = reportId -> { }; // default: do nothing

    ReportServiceWithObserver(ReportRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }

    void setObserver(ExportObserver observer) {
        this.observer = java.util.Objects.requireNonNull(observer);
    }

    String export(String reportId) {
        String raw = repository.load(reportId);
        observer.exported(reportId);
        return raw;
    }
}
```

Here, `observer` has a **no-op default implementation**, so there is no `null` state to check on every export. Callers can pass an optional observer via the setter. This is a design decision: the absence of an observer must not break core functionality.

If `ReportRepository` were instead provided via a setter, the code would have to handle the possibility of `export()` being called **before** the setter runs:

```java
// API prone to invalid state if repository is required:
final class FragileReportService {
    private ReportRepository repository;

    void setRepository(ReportRepository repository) {
        this.repository = repository;
    }

    String export(String id) {
        return repository.load(id); // possible NullPointerException
    }
}
```

That is why **you should not use setters as the default for required dependencies**. If a framework requires creating an object first and configuring it afterward, there must be a mechanism ensuring full configuration **before publishing or using** the object; never assume every caller will remember the operation order.

Setters also make fields mutable after creation. In a multi-threaded application, changing `observer` while the service is processing requests can produce unpredictable behavior and memory visibility issues. This example is only meant for initial configuration or single-threaded environments; if genuine dynamic reconfiguration is needed, you must define synchronization mechanisms, transition timing, and consistency guarantees. Adding `volatile` can partly resolve visibility of the new reference, yet **does not automatically solve** all requirements around state changes and resource lifecycles.

## 5. Field injection: concise syntax but less visible dependencies

Some frameworks allow writing code like this:

```java
// Illustrates the concept, not a standalone runnable plain Java snippet.
// @Inject is an annotation supported by a framework/library.
class FrameworkReportService {
    @Inject
    private ReportRepository repository;

    String export(String id) {
        return repository.load(id);
    }
}
```

The constructor does not show that `ReportRepository` is required. When calling `new FrameworkReportService()` outside a container, the `repository` field is unassigned and calling `export` may fail. Plain Java testing must also rely on the framework, reflection, or another mechanism to populate the field.

Compared to constructor injection, field injection generally makes the class's creation contract less clear and makes it hard to apply `final` in standard Java fashion. Some frameworks handle injection via reflection; this detail is **framework-dependent**, not a Java language feature. Therefore, when you have control over designing new classes, prefer constructors for required dependencies; when maintaining existing code that uses field injection, understand the framework's initialization lifecycle before making changes.

**Distinguishing from setter injection:** both can be performed after the constructor runs, but a setter is a public/controlled method API, whereas field injection lets the container write directly to a field. Even when marked with an annotation, a dependency is not automatically "safe" if the framework has not executed the injection phase yet.

## 6. Method-parameter injection: supplying right at usage time

There are dependencies that **only make sense for a single call**. For instance, each report export request has its own `Writer`: the first writes to memory, the second writes to a file. Passing `Writer` into the constructor of a reusable service would bind it to one request's output destination; that is usually the wrong scope.

```java
import java.io.IOException;
import java.io.Writer;

final class ReportExporter {
    private final ReportRepository repository;

    ReportExporter(ReportRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }

    void export(String reportId, Writer destination) throws IOException {
        java.util.Objects.requireNonNull(destination, "destination");
        destination.write(repository.load(reportId));
    }
}
```

Here:

- `repository` is a stable collaborator of `ReportExporter`: constructor injection.
- `destination` is a collaborator **for the specific export**: passed via the `export` parameter.
- The caller creates and **owns** the `Writer`, so the caller decides when to close it. If it is a `FileWriter` or a writer holding OS resources, use `try-with-resources` where it is created.

An example usage:

```java
ReportRepository repository = id -> "Bao cao " + id;
ReportExporter exporter = new ReportExporter(repository);

java.io.StringWriter output = new java.io.StringWriter();
exporter.export("R-01", output);
System.out.println(output); // Bao cao R-01
```

**Terminology note:** "method injection" can be used in two senses. In plain Java, we usually say **method-parameter injection** when the caller passes a collaborator into a business method on each call. In some DI framework documentation, "method injection" instead means the container **invokes a configuration method** to supply dependencies, similar to setter injection, or supplies a fresh instance when a method is called. When reading documentation, determine **who calls the method, when, and which object is supplied**.

Furthermore, not **every method parameter** is considered dependency injection in the design sense. `reportId`, `pageSize`, or a search string are **input data**. `Writer` is a collaborating object providing write behavior, so passing it per call expresses the idea of injecting a dependency at usage time. If a collaborator is always used in every call and never changes, passing it repeatedly through every method can make the API verbose; in that case, a constructor makes more sense.

## 7. Complete example: combining three timings in plain Java

The following example shows how a realistic service can combine constructor injection, setter injection, and method-parameter injection. Save the code in `InjectionMethodsDemo.java` (Java 11 or later):

```java
import java.io.IOException;
import java.io.StringWriter;
import java.io.Writer;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class InjectionMethodsDemo {
    @FunctionalInterface
    interface ReportRepository {
        String load(String reportId);
    }

    @FunctionalInterface
    interface ReportFormatter {
        String format(String raw);
    }

    @FunctionalInterface
    interface ExportObserver {
        void exported(String reportId);
    }

    static final class ReportService {
        // Required, stable: constructor injection.
        private final ReportRepository repository;
        private final ReportFormatter formatter;

        // Optional, configured before use: setter injection.
        private ExportObserver observer = reportId -> { };

        ReportService(ReportRepository repository, ReportFormatter formatter) {
            this.repository = Objects.requireNonNull(repository, "repository");
            this.formatter = Objects.requireNonNull(formatter, "formatter");
        }

        void setObserver(ExportObserver observer) {
            this.observer = Objects.requireNonNull(observer, "observer");
        }

        // Per export: method-parameter injection.
        void export(String reportId, Writer destination) throws IOException {
            if (reportId == null || reportId.isBlank()) {
                throw new IllegalArgumentException("reportId must not be blank");
            }
            Objects.requireNonNull(destination, "destination");

            String raw = repository.load(reportId);
            String formatted = formatter.format(raw);
            destination.write(formatted);
            observer.exported(reportId);
        }
    }

    public static void main(String[] args) throws IOException {
        // Composition root: create and wire stable dependencies.
        ReportRepository repository = id -> "Noi dung " + id;
        ReportFormatter formatter = raw -> "[" + raw + "]";
        ReportService service = new ReportService(repository, formatter);

        // Optional feature: set up before using the service.
        List<String> completed = new ArrayList<>();
        service.setObserver(completed::add);

        // Each call has a different output destination.
        StringWriter first = new StringWriter();
        StringWriter second = new StringWriter();
        service.export("R-01", first);
        service.export("R-02", second);

        // Minimal test in plain Java, no container needed.
        if (!first.toString().equals("[Noi dung R-01]")) {
            throw new AssertionError("First export is incorrect");
        }
        if (!second.toString().equals("[Noi dung R-02]")) {
            throw new AssertionError("Second export is incorrect");
        }
        if (!completed.equals(List.of("R-01", "R-02"))) {
            throw new AssertionError("Observer was not called correctly");
        }
        System.out.println("PASS: " + completed);
    }
}
```

Run:

```bash
javac InjectionMethodsDemo.java
java InjectionMethodsDemo
```

Expected output:

```text
PASS: [R-01, R-02]
```

In the example, `ReportService` **does not create** the repository, formatter, observer, or writer itself. The code in `main` performs the wiring, and the caller of `export` supplies the destination for each operation. Without a DI container, we still have DI and IoC: the consuming code does not hold responsibility for choosing implementations and creating those dependencies.

### Timeline of wiring and usage

```mermaid
sequenceDiagram
    participant Root as main / composition root
    participant Service as ReportService
    participant Caller as Caller
    Root->>Service: new ReportService(repository, formatter)
    Note over Service: Both required references are kept final
    Root->>Service: setObserver(observer) [optional]
    Note over Service: Configure observer before use
    Caller->>Service: export("R-01", writer1)
    Service-->>Caller: Write result to writer1
    Caller->>Service: export("R-02", writer2)
    Service-->>Caller: Write result to writer2
```

Both exports can share `repository` and `formatter`, yet **do not share the same `Writer`**. That way, the service does not hold a long-lived reference to a resource belonging to a short-lived operation.

The example is kept intentionally simple and runs sequentially. If a `ReportService` is used concurrently, consider the thread safety of `repository`, `formatter`, `observer`, and the `Writer` passed by each caller. Setters should only be called during the configuration phase before putting the service into use unless an explicit dynamic-change protocol is designed.

## 8. Immutability, scope, and lifecycle: three distinct concepts

A common reasoning mistake is "if it is injected via constructor and stored as `final`, it is safe to share everywhere." In reality, there are three independent layers of decisions:

| Aspect | Description | Example |
| --- | --- | --- |
| **Reference stability** | Can the field be reassigned? | `final ReportRepository repository` cannot be reassigned to another repository after the constructor. |
| **Object immutability / safety** | Can the collaborator's internal state change, and can multiple threads use it safely? | An `InMemoryRepository` holding an `ArrayList` still has mutable state and is not automatically thread-safe. |
| **Scope / lifecycle** | Who creates, who reuses, who closes the object, and how long does it exist? | A per-export `Writer` is managed by the caller; a repository may be shared application-wide if designed appropriately. |

**Constructor injection does not determine scope.** Two `ReportService` instances can receive the same repository or two separate repositories. Likewise, a DI container can supply a singleton, a per-request instance, or a fresh instance depending on container configuration. Scope and lifecycle must match the actual state, resources, and usage; no injection style fixes a wrong scope choice by itself.

In plain Java, the place that creates and owns a resource should clearly specify who closes it:

```java
// At the report-export call layer, not inside an application-shared service:
// try (Writer writer = Files.newBufferedWriter(path)) {
//     service.export("R-01", writer);
// }
```

Here `Files.newBufferedWriter` creates a `Writer` that must be closed with `try-with-resources`; `service.export(...)` uses the writer within the scope of the call without claiming ownership or closing it. For a pool or client holding long-lived resources, the composition root or corresponding lifecycle-management component usually needs to handle initialization and closing when the application shuts down.

## 9. Factory/provider: when a dependency is only available later

Some scenarios need to **create a new collaborator during processing**, without letting the consumer know the constructor of a concrete implementation. In that case, you can inject a **factory** or **provider** via the constructor, then ask it to supply the object right when needed.

```java
import java.util.Objects;
import java.util.function.Supplier;

interface RenderSession extends AutoCloseable {
    String render(String raw);
    @Override void close();
}

final class RenderJob {
    private final Supplier<RenderSession> sessionFactory;

    RenderJob(Supplier<RenderSession> sessionFactory) {
        this.sessionFactory = Objects.requireNonNull(sessionFactory);
    }

    String execute(String raw) {
        try (RenderSession session = sessionFactory.get()) {
            return session.render(raw);
        }
    }
}
```

Here, the reference to the factory is stable (`final`), while `RenderSession` is only **obtained when `execute` runs**, used, and closed. Yet the name `Supplier` itself **does not guarantee** that every `get()` returns a fresh object; a factory could return a reused instance. The factory's contract must explicitly state creation rules, ownership, and error handling.

Consider a factory/provider when a dependency needs arguments only known at runtime, has a shorter lifecycle than the consumer, or is expensive to create. Conversely, if a stable collaborator is needed from creation time with no special requirements, direct constructor injection is simpler.

## 10. Choosing the injection method by scenario

| Scenario | Approach to consider | Reason |
| --- | --- | --- |
| Service cannot operate without a repository | **Constructor** | Required dependency; errors are caught at object creation. |
| A pricing strategy chosen at startup and kept fixed | **Constructor** | Implementation selection sits at the composition root; reference can be `final`. |
| Progress listener enabled only in certain environments | **Setter** or constructor with a no-op default | Can be designed as an optional feature; configured before sharing the instance. |
| A `Writer` or `RequestContext` that differs per request | **Method parameter** | Used in a single operation; avoids keeping request state on a singleton. Note that `RequestContext` is mainly input data, not necessarily a service dependency. |
| Connection client or processing session that must be created and closed per job | **Factory/provider** or method parameter | Controls creation timing and resource ownership. |
| A framework currently uses `@Inject` directly on fields | **Understand the existing lifecycle**, consider refactoring to constructor | Field injection relies on framework mechanics; creation contract and plain Java testing are less clear. |

If you remember only one practical rule, use: **constructor for stable, required requirements; method parameters for per-operation collaborators; setters when optional configuration or controlled replacement is genuinely needed; factories when dependencies must be created/retrieved on demand**.

## 11. Common selection mistakes

1. **Using a setter for a core dependency without a valid default state.** The consumer can be called before configuration finishes. Use a constructor or build a controlled two-phase initialization mechanism if forced to do so.
2. **Treating `final` as full immutability.** `final` prevents reassigning the reference, not mutating the object inside. Check thread safety and scope separately.
3. **Using method parameters for every stable service.** Callers must pass multiple collaborators repeatedly on every call; the API becomes awkward and composition root boundaries scatter.
4. **Storing request data in fields of a shared service.** Easily causes state leaks and concurrency bugs. Move request data to parameters or a request-scoped object.
5. **Calling the container/service locator directly inside business logic.** For example, `container.get(ReportRepository.class)` inside `ReportService` hides dependencies and forces the consumer to know the lookup mechanism. Request dependencies through an explicit API.
6. **Choosing field injection just for fewer lines of code.** Constructors state precisely what the consumer needs and support plain Java testing. Syntactic brevity is not a sufficient reason to obscure the contract.
7. **Injecting a resource with an incompatible lifecycle.** For example, a singleton holding a single request's `Writer` or a closed connection session. Determine ownership and usage timing before wiring.

## 12. Practice exercises and self-check questions

Work through `InjectionMethodsDemo.java`:

1. **Required:** Try `new ReportService(null, raw -> raw)` and observe the error appearing in the **constructor**. Explain why failing early is more helpful than failing inside `export`.
2. **Optional:** Remove the `service.setObserver(...)` line, adjust the observer assertions, and rerun the program. Verify that report export still succeeds with the no-op observer.
3. **Per call:** Create another `StringWriter third` and export `R-03`. Verify that the content is written only to that turn's writer without affecting `first` or `second`.
4. **API design:** Suppose each job has its own `Locale` and `ZoneId`. Would you pass them via the shared constructor, via parameters to `export`, or bundle them into an `ExportRequest`? Explain based on scope.
5. **Lifecycle:** Replace `StringWriter` with `Files.newBufferedWriter(...)` inside `try-with-resources` at the caller. Explain who creates it, who closes it, and why `ReportService` should not close the passed `Writer` itself when the contract states the caller owns it.

Answer these questions to yourself before learning about DI containers:

- Why shouldn't a "required" dependency exist merely in a field assigned after the constructor without a mechanism guaranteeing complete configuration?
- Why doesn't `private final Repository repository` prove that the repository is immutable or thread-safe?
- When is passing via a method parameter better than storing a dependency in a field?
- Why does a DI container only **perform wiring according to configuration**, rather than automatically deciding which business state needs per-request isolation?

Once you can explain **which dependencies must be present immediately**, **which references need to be fixed**, and **which dependencies should only appear right when used**, you will pick the right injection method directly in plain Java. That is also the foundation for configuring constructor injection, scope, lifecycle, and factories/providers accurately when an application grows to need a DI container.
