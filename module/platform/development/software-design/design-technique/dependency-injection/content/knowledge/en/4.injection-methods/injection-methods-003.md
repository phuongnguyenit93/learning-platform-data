# Method Parameter Injection

**Method parameter injection** (often referred to broadly as *method injection*) is a way for an object to receive the collaborator it needs **at the exact moment an operation is executed**, via a method parameter. The object uses that collaborator without instantiating or looking it up itself.

This is a **Dependency Injection (DI)** technique applied directly in plain Java. In the context of **Inversion of Control (IoC)**, the authority to choose and supply the collaborator is handed to the calling code. This technique is especially suitable when a dependency **varies across calls** or is only needed within **one specific operation**.

This lesson belongs to the **Injection Methods** section of the **Dependency Injection** module. The goal is to understand when to pass dependencies per call, when to prefer constructor injection, the implications for the composition root, scope, and lifecycle, and how to write tests without a DI container.

## 1. The problem: the same service needs a different collaborator on each call

Suppose an application generates reports from stored data. A `ReportService` needs:

- `ReportRepository` to load report content. This is a relatively stable dependency of the service.
- `ReportFormatter` to convert the report into HTML, plain text, or another format. The caller may choose **a different formatter for each export**.

If `ReportService` instantiates the formatter itself, it must know every implementation and how to choose among them:

```java
// Illustrating tight coupling: HtmlReportFormatter and
// TextReportFormatter are assumed to be defined classes.
final class ReportService {
    private final ReportRepository repository;

    ReportService(ReportRepository repository) {
        this.repository = repository;
    }

    String render(String reportId, boolean html) {
        Report report = repository.findById(reportId);
        ReportFormatter formatter = html
                ? new HtmlReportFormatter()
                : new TextReportFormatter();
        return formatter.format(report);
    }
}
```

The business class currently decides **how to create** the formatter, has to be modified whenever a new implementation is introduced, and makes it hard to force the formatter to trigger special error cases in unit tests. Replacing `boolean` with an `enum` may make the interface clearer, but if the logic still creates all formatters internally, wiring control stays inside it.

An alternative is to **pass the formatter into the method**:

```java
final class ReportService {
    private final ReportRepository repository;

    ReportService(ReportRepository repository) {
        this.repository = repository;
    }

    String render(String reportId, ReportFormatter formatter) {
        Report report = repository.findById(reportId);
        return formatter.format(report);
    }
}
```

Now `ReportService` knows **it must format the report**, but does not decide which implementation to use. The code calling `render` selects the formatter for the current operation:

```java
String html = service.render("Q1", htmlFormatter);
String text = service.render("Q1", textFormatter);
```

The key point is that **the dependency is supplied from outside right when the method is called**, without needing to be stored as a field of the service.

## 2. Mechanism and responsibility boundaries

A call using method injection involves three roles:

1. **Consumer:** the method has a parameter typed as the collaborator contract, such as `ReportFormatter`.
2. **Assembler or caller:** selects a concrete instance satisfying the contract and passes that instance in.
3. **Collaborator:** performs the operation requested by the consumer, such as `format(report)`.

```mermaid
sequenceDiagram
    participant Caller as Caller / composition root
    participant Service as ReportService
    participant Repo as ReportRepository
    participant Formatter as ReportFormatter
    Caller->>Service: render("Q1", htmlFormatter)
    Service->>Repo: findById("Q1")
    Repo-->>Service: Report
    Service->>Formatter: format(report)
    Formatter-->>Service: HTML
    Service-->>Caller: HTML
```

Note that method injection **does not reverse the entire direction of method calls**: `ReportService` still actively calls `repository.findById(...)` and then `formatter.format(...)`. The authority moved outward is **the choice of the concrete formatter for the current call**. This is an application of IoC regarding dependency provision.

A parameter is only considered a *dependency* when it acts as a **collaborator providing behavior or a service** needed by the method, not merely data being processed. In the example:

| Parameter | Role |
| --- | --- |
| `reportId` | Input data: identifies which report to generate |
| `formatter` | Dependency: collaborator providing formatting behavior |

Not every method accepting parameters is an example of DI. Passing a `String`, an `Order`, or a regular DTO into a method is normally just **passing data**. By contrast, passing a `Comparator`, `Clock`, `Validator`, `Formatter`, or `OutputSink` so they perform behavior can be dependency provision, depending on the actual responsibilities in the design.

## 3. Standalone Java 17 example: swapping the formatter per call

The code below uses plain Java, without any framework, mocking library, or external server. The program uses two types of injection:

- `ReportRepository` is provided **once via the constructor**, because the service uses it for every report generation.
- `ReportFormatter` is provided **on each call to `render`**, because the caller chooses the format per request.

Save the entire example in a single file `Main.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record Report(String id, String title) {}

@FunctionalInterface
interface ReportRepository {
    Report findById(String id);
}

@FunctionalInterface
interface ReportFormatter {
    String format(Report report);
}

final class ReportService {
    private final ReportRepository repository;

    ReportService(ReportRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    String render(String reportId, ReportFormatter formatter) {
        Objects.requireNonNull(reportId, "reportId");
        Objects.requireNonNull(formatter, "formatter");

        Report report = repository.findById(reportId);
        return formatter.format(report);
    }
}

public class Main {
    public static void main(String[] args) {
        // The assembler chooses the test dependencies.
        List<String> calls = new ArrayList<>();
        ReportRepository repository = id -> {
            calls.add("load:" + id);
            return new Report(id, "Doanh thu");
        };

        ReportFormatter htmlFormatter = report -> {
            calls.add("format:html");
            return "<h1>" + report.title() + "</h1>";
        };

        ReportFormatter textFormatter = report -> {
            calls.add("format:text");
            return report.title();
        };

        ReportService service = new ReportService(repository);

        // Same service and repository; two calls pick two formatters.
        String html = service.render("R-01", htmlFormatter);
        String text = service.render("R-01", textFormatter);

        check(html.equals("<h1>Doanh thu</h1>"), "Incorrect HTML result");
        check(text.equals("Doanh thu"), "Incorrect text result");
        check(calls.equals(List.of(
                "load:R-01", "format:html",
                "load:R-01", "format:text")),
                "Incorrect collaborator call order");

        // Error scenario: if loading the report fails,
        // the formatter must not be called.
        List<String> formatCallsOnFailure = new ArrayList<>();
        ReportRepository failingRepository = id -> {
            throw new IllegalStateException("Cannot read report");
        };
        ReportFormatter recordingFormatter = report -> {
            formatCallsOnFailure.add(report.id());
            return report.title();
        };

        boolean failed = false;
        try {
            new ReportService(failingRepository)
                    .render("R-02", recordingFormatter);
        } catch (IllegalStateException expected) {
            failed = true;
        }

        check(failed, "Must receive error from repository");
        check(formatCallsOnFailure.isEmpty(),
                "Must not format when loading the report fails");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
PASS
```

What to observe: `ReportService` **does not store `ReportFormatter` in a field**, does not `new` the formatter itself, and does not mutate the service's state between calls. It is the caller that chooses how to process each operation. Test objects also let us observe **call order** and simulate a failure without needing a real database.

The example is kept intentionally simple: `ReportRepository` always returns a report when successful. Real applications need to clearly define how missing reports are handled (such as `Optional` or an agreed-upon exception), as well as write integration tests for real data-access adapters.

## 4. Comparing method, constructor, and setter injection

All three techniques can receive dependencies from outside, but the timing and storage location of the dependency differ.

| Criterion | Constructor injection | Method parameter injection | Setter injection |
| --- | --- | --- | --- |
| **Time of provision** | At object creation | Each time an operation needing the dependency is called | When external code calls the setter |
| **Typical storage location** | Object field (`final` if appropriate) | Parameter variable, usually used only during the call | Mutable object field |
| **Mandatory nature** | Can enforce provision right when creating the object | Required for each call having that parameter | Can create an unconfigured state if uncontrolled |
| **Best suited for** | Stable dependencies used across multiple methods | Per-request or single-operation dependencies | Reconfiguration or controlled provision of optional dependencies |
| **Watch out for** | Overly long constructors may signal too many responsibilities | Repeated API parameters if the dependency is actually stable | State mutation can affect concurrent calls |

Example showing three ways to express the same `ReportFormatter` role:

```java
// Constructor injection: one formatter tied to the instance.
final class ConstructorReportService {
    private final ReportFormatter formatter;

    ConstructorReportService(ReportFormatter formatter) {
        this.formatter = Objects.requireNonNull(formatter);
    }

    String render(Report report) {
        return formatter.format(report);
    }
}

// Method parameter injection: each call chooses a formatter.
final class MethodReportService {
    String render(Report report, ReportFormatter formatter) {
        return Objects.requireNonNull(formatter).format(report);
    }
}

// Setter injection: swaps the formatter held in object state.
final class SetterReportService {
    private ReportFormatter formatter;

    void setFormatter(ReportFormatter formatter) {
        this.formatter = Objects.requireNonNull(formatter);
    }

    String render(Report report) {
        if (formatter == null) {
            throw new IllegalStateException("Formatter is not configured");
        }
        return formatter.format(report);
    }
}
```

The `Report` and `ReportFormatter` types are understood as in the previous example; the snippet above is for **structural comparison**, not an independent complete file.

A notable difference is that **method injection does not need to update state stored inside the service**. If multiple requests use a single `ReportService` concurrently, each call has its own formatter parameter; the risk of one request accidentally replacing another request's formatter is lower than using a setter to mutate a shared field. Still, thread safety depends on the state of the repository, formatter, and other collaborators: passing via parameter alone does not guarantee every object is safe under concurrent use.

## 5. When should you choose method injection?

Method parameter injection is useful when one or more of the following characteristics apply:

1. **The dependency depends on the current request.** For example, `render(report, formatter)` uses a formatter selected from the export format requested by the user.
2. **The dependency is only needed for a single operation.** For example, `write(document, OutputStream destination)` takes an output destination opened by the caller for the current export; the service does not need to keep the destination for subsequent calls.
3. **The caller owns or controls the lifecycle of the dependency.** The caller creates a per-request object, passes it in, and takes responsibility for closing it if the contract requires.
4. **You want to swap collaborators directly in tests.** A test passes a fake formatter, a call recorder, or a throwing implementation without touching the service's internals.

However, if a dependency is used across multiple methods and rarely changes between calls, consider **constructor injection**. For example, instead of forcing every `create`, `update`, and `delete` method to repeatedly take `UserRepository`, a `UserService` is usually clearer when receiving the repository in its constructor.

### Example of properly combining responsibilities

```java
// Repository is a stable collaborator of the service.
ReportService service = new ReportService(reportRepository);

// Formatter is chosen individually for each report export operation.
String html = service.render("R-01", htmlFormatter);
String text = service.render("R-01", textFormatter);
```

This is an example combining **constructor injection** and **method parameter injection**; both can be coordinated at the **composition root**, or by a calling component supplied with the needed objects by the composition root. The direct caller does not necessarily `new` the formatter itself: it can also receive or retrieve the formatter from a well-designed higher-level assembler.

### How does method injection differ from ordinary control parameters?

Suppose the API only needs to support two formats and choosing the format is purely an internal detail of the feature. `render(id, OutputFormat.HTML)` might be a cleaner design for API consumers than `render(id, formatter)`. Do not create an interface and add DI merely because there is an `if` branch.

The evaluation should be based on whether the formatter is truly a **collaborator that needs to be selected or substituted**: whether there are multiple independent algorithms, varying configurations, different lifecycles, separate testing needs, or extensibility via new implementations. If it is just simple input data, passing data is usually easier to understand.

## 6. Scope and lifecycle of method-injected dependencies

Because the service receives the dependency at call time, code readers need to know **who creates, who is allowed to retain, and who closes** that dependency. Method injection does not define lifecycle rules on its own.

```mermaid
flowchart TD
    Caller["Caller / coordinator code"] -->|"creates or obtains resource"| Sink["OutputStream / Writer"]
    Caller -->|"passes resource"| Service["Report export method"]
    Service -->|"uses during the call"| Sink
    Caller -->|"closes when finished if owned"| Sink
```

For example, if the caller opens a file to write a report:

```java
// Illustration: exporter.write(...) has a contract NOT to close the stream.
try (java.io.OutputStream output =
             java.nio.file.Files.newOutputStream(targetPath)) {
    exporter.write(report, output);
}
```

In this case, **the caller owns the stream** and `try-with-resources` ensures the stream is closed after the operation, even if `write` throws an error. If an API specifies that the method takes ownership and closes the resource itself, the contract must state that explicitly; there is no default rule that applies to every API.

Three points to consider:

- **Do not arbitrarily store per-request dependencies in long-lived fields.** If a singleton service retains a reference to a stream or request object, the risk of resource leaks and scope mismatches increases.
- **Do not close externally provided dependencies by default.** Clearly agree upon ownership and closing conditions; sometimes the caller continues using the dependency after the call returns.
- **Do not infer thread safety from the injection method.** A stateless formatter can be shared; a formatter with mutable state may need to be created separately or synchronized. Method parameter injection only clarifies per-call boundaries.

## 7. Common design mistakes

### 7.1. Creating the dependency inside the method and calling it method injection

```java
String render(String id) {
    ReportFormatter formatter = new HtmlReportFormatter();
    return formatter.format(repository.findById(id));
}
```

This is **not** injecting a dependency via parameter. The consumer still actively creates the implementation; the power of choice has not been moved outside.

### 7.2. Using a Service Locator inside the method body

```java
String render(String id) {
    ReportFormatter formatter = GlobalServices.get(ReportFormatter.class);
    return formatter.format(repository.findById(id));
}
```

This snippet moves instance storage to a registry, yet the service still **looks up** the dependency itself. The dependency does not appear in the method or constructor signature, so it is easily hidden from callers and harder to understand in tests. A Service Locator may have reasons to exist at special boundaries, but it is not equivalent to method parameter injection.

### 7.3. Passing too many dependencies on every call

```java
// A sign to review the design if most dependencies are always the same.
void checkout(Order order, Repository repo, Validator validator,
              TaxCalculator tax, AuditLogger audit, Clock clock);
```

When most collaborators are stable and serve multiple operations together, forcing callers to pass them repeatedly makes the API cumbersome, increases the chance of passing the wrong instance, and scatters wiring responsibility. Move stable dependencies to the constructor; reserve method parameters for collaborators that genuinely vary per call.

### 7.4. Using a setter to swap dependencies per request

```java
// Unsuitable if the same service is used by multiple requests concurrently.
sharedService.setFormatter(htmlFormatter);
String html = sharedService.render(report);
```

Another request could call `setFormatter(textFormatter)` between those two statements. If the formatter should be decided per operation, `sharedService.render(report, htmlFormatter)` is more direct and avoids relying on mutable shared configuration state.

### 7.5. Not defining null handling or violating the contract

Required dependency parameters should be checked early, such as `Objects.requireNonNull(formatter, "formatter")`. `Objects.requireNonNull(...)` can be used in the constructor for stable dependencies. If omitting a dependency is allowed, express optionality explicitly via overloads or a meaningful contract; avoid using `null` to implicitly enable an undocumented mode.

### 7.6. Confusing it with framework method injection

Some framework documentation uses the name *method injection* for other mechanisms, such as the container invoking a setter or configuration method to supply a dependency, or the container overriding a method to look up a bean. This lesson uses the clearer meaning where **the dependency appears as a parameter of a business operation and is supplied by the caller at call time**. When reading framework documentation, verify which exact mechanism is being discussed; do not assume every mechanism called "method injection" has the same lifecycle or usage.

## 8. Practice exercises

**Exercise 1 — Refactor.** Given `InvoiceService` with a method `export(String id)` that creates `new CsvFormatter()` itself and calls `format(invoice)`. Change the API to `export(String id, InvoiceFormatter formatter)`; keep the stable repository in the constructor, create `CsvFormatter` at the call site, and pass it in on each export.

**Exercise 2 — Testing.** Write a fake formatter that returns a fixed string and records received data. Verify that the service passes the correct `Invoice` object to the formatter, and that when the repository throws an exception, the formatter is not called.

**Exercise 3 — Choosing the technique.** For the following three dependencies, choose a reasonable provision point and explain why:

| Dependency | Initial option to consider | Reason |
| --- | --- | --- |
| `UserRepository` used across all `UserService` operations | Constructor injection | Stable throughout the service's lifecycle |
| `OutputStream` opened separately for each download | Method parameter injection | Specific to the operation; lifecycle is typically managed by the caller |
| `ReportFormatter` selected individually per export format | Method parameter injection | Can vary per request |

These options are design suggestions, not absolute laws. For example, if a `ReportService` instance exclusively generates HTML, constructor injection for the formatter may make more sense.

## 9. Self-check questions

**Question 1.** Is `service.render("R-01", htmlFormatter)` DI? **Yes**, if `htmlFormatter` is a collaborator providing formatting behavior, chosen from the outside and merely used by the service.

**Question 2.** Should `ReportRepository` be passed on every `render` call? **You could**, but if the repository is a required dependency that does not change between calls, constructor injection generally keeps the API cleaner and clearer.

**Question 3.** Why is `setFormatter` followed by `render` usually a poor fit for per-request format selection? **Because** the setter mutates shared object state, which can cause concurrent calls to interfere with each other. Passing the formatter directly into `render` explicitly expresses the choice for that request.

**Question 4.** Does method parameter injection require a DI container? **No.** Callers can instantiate or obtain instances in plain Java and pass them into the method.

**Question 5.** If `render(report, formatter)` succeeds, can we conclude the formatter is thread-safe? **No.** You must examine whether the formatter has shared state and whether it is accessed concurrently by multiple threads.

## Takeaways

- **Method parameter injection** supplies collaborators via parameters **on each method call**. It hands dependency selection to the caller and is a way to practice DI/IoC in plain Java.
- Distinguish **dependencies** (providing behavior or services) from **input data** for an operation; not every parameter is a dependency.
- **Constructor injection** generally fits required, stable dependencies; **method injection** fits dependencies needed only for a single operation or varying per request.
- Passing parameters **does not automatically determine scope, ownership, resource closing timing, or thread safety**; these rules must be designed explicitly.
- The composition root and callers can wire objects with `new` in plain Java; a DI container is only an extension to assist wiring as the system grows.
