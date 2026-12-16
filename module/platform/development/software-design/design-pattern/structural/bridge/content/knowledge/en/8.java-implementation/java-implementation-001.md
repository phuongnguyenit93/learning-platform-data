# Building a minimal Bridge example with an Implementor interface and two concrete implementations

To implement Bridge in Java, create an **Implementor** interface describing the primitive operations, write at least two **ConcreteImplementors** fulfilling the same contract, and have the **Abstraction** hold a reference to that interface through composition. The Abstraction receives the implementation via its constructor and delegates work when the client invokes high-level behavior.

The example below uses reports and output channels. `Report` describes the report publishing behavior; `OutputChannel` is the Implementor; `ConsoleChannel` and `MemoryChannel` are two ConcreteImplementors. Report types such as `DailyReport` and `IncidentReport` are variants on the abstraction side. Each report type can be used with both channels.

## 1. Identify the Bridge components

| Role | Java class or interface | Responsibility |
|---|---|---|
| Client | `BridgeDemo` | Instantiates objects and chooses how to wire them |
| Abstraction | `Report` | Holds `OutputChannel`, provides the `publish()` operation |
| RefinedAbstraction | `DailyReport`, `IncidentReport` | Formats content according to each report type |
| Implementor | `OutputChannel` | Declares the text output operation |
| ConcreteImplementor | `ConsoleChannel`, `MemoryChannel` | Outputs text to the console or memory |

The two independent dimensions of change are **report type** and **report output destination**. If each pair were encoded as a subclass, we might have to create `ConsoleDailyReport`, `MemoryDailyReport`, `ConsoleIncidentReport`, `MemoryIncidentReport`, and continue multiplying the number of classes whenever a new report type or output channel is added. Bridge keeps the two groups separate and connects them with an interface reference.

## 2. Write the Implementor contract

The contract declares only the operation that the Abstraction needs: writing a piece of text. It does not mention `Report`, `DailyReport`, or how content is formatted.

```java
interface OutputChannel {
    void write(String content);
}
```

A small interface allows implementations to be substituted for one another. `Report` only needs to know that content can be written via `write()`; it does not need to know whether the data will appear on screen or be kept in memory.

## 3. Create two ConcreteImplementors

`ConsoleChannel` writes content to the console. `MemoryChannel` stores content in a `StringBuilder`, which is useful when you want to retain the result for further processing or testing.

```java
final class ConsoleChannel implements OutputChannel {
    @Override
    public void write(String content) {
        System.out.println(content);
    }
}

final class MemoryChannel implements OutputChannel {
    private final StringBuilder buffer = new StringBuilder();

    @Override
    public void write(String content) {
        buffer.append(content).append(System.lineSeparator());
    }

    public String content() {
        return buffer.toString();
    }
}
```

Both classes implement `OutputChannel`, but their execution differs. If later you need to output to a file, an HTTP response, or a storage service, a new ConcreteImplementor can be added without modifying the report classes, as long as the new implementation adheres to the `write()` contract.

## 4. Create the Abstraction and RefinedAbstractions

`Report` holds the `OutputChannel` reference in a `final` field. Its constructor receives the dependency via a parameter and checks for null. The `publish()` method orchestrates the workflow: formatting the content using subclass behavior, then delegating output to the Implementor.

```java
import java.util.Objects;

abstract class Report {
    private final OutputChannel output;

    protected Report(OutputChannel output) {
        this.output = Objects.requireNonNull(output, "output");
    }

    protected abstract String format(String title, String body);

    public final void publish(String title, String body) {
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(body, "body");
        output.write(format(title, body));
    }
}

final class DailyReport extends Report {
    DailyReport(OutputChannel output) {
        super(output);
    }

    @Override
    protected String format(String title, String body) {
        return "[DAILY REPORT] " + title
                + System.lineSeparator() + body;
    }
}

final class IncidentReport extends Report {
    IncidentReport(OutputChannel output) {
        super(output);
    }

    @Override
    protected String format(String title, String body) {
        return "[INCIDENT] " + title
                + System.lineSeparator() + "Severity: action required"
                + System.lineSeparator() + body;
    }
}
```

`DailyReport` and `IncidentReport` only decide how content is represented according to domain meaning. They do not know whether the output channel is the console or memory. Conversely, `ConsoleChannel` and `MemoryChannel` do not know which type of report it is; they only receive formatted text.

## 5. Wire objects using the constructor

The Client creates ConcreteImplementors and passes them into the constructors of the RefinedAbstractions. The following `main()` snippet demonstrates two different pairings:

```java
public class BridgeDemo {
    public static void main(String[] args) {
        OutputChannel console = new ConsoleChannel();
        MemoryChannel memory = new MemoryChannel();

        Report incidentOnConsole = new IncidentReport(console);
        Report dailyInMemory = new DailyReport(memory);

        incidentOnConsole.publish(
                "API not responding",
                "Operations team is investigating the service.");

        dailyInMemory.publish(
                "System status",
                "All services are operating normally.");

        System.out.println("--- Content stored in memory ---");
        System.out.print(memory.content());
    }
}
```

Example output:

```text
[INCIDENT] API not responding
Severity: action required
Operations team is investigating the service.
--- Content stored in memory ---
[DAILY REPORT] System status
All services are operating normally.
```

`incidentOnConsole` pairs `IncidentReport` with `ConsoleChannel`; `dailyInMemory` pairs `DailyReport` with `MemoryChannel`. If you want to store an incident report in memory, just instantiate `new IncidentReport(memory)`. There is no need to add a `MemoryIncidentReport` class.

## 6. Complete Java code in a single file

To run the example standalone, place all the components above in a single file named `BridgeDemo.java`. Below is the complete version with declarations and constructors assembled:

```java
import java.util.Objects;

interface OutputChannel {
    void write(String content);
}

final class ConsoleChannel implements OutputChannel {
    @Override
    public void write(String content) {
        System.out.println(content);
    }
}

final class MemoryChannel implements OutputChannel {
    private final StringBuilder buffer = new StringBuilder();

    @Override
    public void write(String content) {
        buffer.append(content).append(System.lineSeparator());
    }

    public String content() {
        return buffer.toString();
    }
}

abstract class Report {
    private final OutputChannel output;

    protected Report(OutputChannel output) {
        this.output = Objects.requireNonNull(output, "output");
    }

    protected abstract String format(String title, String body);

    public final void publish(String title, String body) {
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(body, "body");
        output.write(format(title, body));
    }
}

final class DailyReport extends Report {
    DailyReport(OutputChannel output) {
        super(output);
    }

    @Override
    protected String format(String title, String body) {
        return "[DAILY REPORT] " + title
                + System.lineSeparator() + body;
    }
}

final class IncidentReport extends Report {
    IncidentReport(OutputChannel output) {
        super(output);
    }

    @Override
    protected String format(String title, String body) {
        return "[INCIDENT] " + title
                + System.lineSeparator() + "Severity: action required"
                + System.lineSeparator() + body;
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        OutputChannel console = new ConsoleChannel();
        MemoryChannel memory = new MemoryChannel();

        Report incidentOnConsole = new IncidentReport(console);
        Report dailyInMemory = new DailyReport(memory);

        incidentOnConsole.publish(
                "API not responding",
                "Operations team is investigating the service.");

        dailyInMemory.publish(
                "System status",
                "All services are operating normally.");

        System.out.println("--- Content stored in memory ---");
        System.out.print(memory.content());
    }
}
```

With a JDK installed, save the file, then compile and run:

```bash
javac -encoding UTF-8 BridgeDemo.java
java BridgeDemo
```

The example uses basic Java features and can compile on Java 8 or newer. All auxiliary classes are not declared `public`, so they can reside in the same file as `BridgeDemo`.

## 7. Reading the call flow and understanding composition

When the client calls `incidentOnConsole.publish(...)`, the execution flow is:

```text
Client
  -> IncidentReport.publish(...)
       -> IncidentReport.format(...)
       -> OutputChannel.write(...)
            -> ConsoleChannel.write(...)
```

`Report` orchestrates the high-level behavior. `IncidentReport` provides its specific formatting. The `output` reference has type `OutputChannel`, so the `write()` call is polymorphically dispatched to the actual ConcreteImplementor passed into the constructor.

Composition has two practical implications here:

- The Abstraction holds an object implementing the Implementor contract, allowing it to delegate work.
- The Client or composition root decides which objects are wired together, so backend selection is not hidden inside the domain class.

The `output` field is `final`, so the renderer or output channel is fixed for each `Report` instance after creation. If a report object needs to switch channels at runtime, design an explicit replacement API or create a new report object with a different channel. Do not add a setter just because you can; changing an implementation requires clear justification and lifecycle rules.

## 8. Extending each dimension independently

**Adding a ConcreteImplementor:** create a new class implementing `OutputChannel`, such as `FileOutputChannel` or `HttpChannel`. The `DailyReport` and `IncidentReport` classes continue to work if the new implementation satisfies the contract. Selecting the new class stays at the instantiation site.

**Adding a RefinedAbstraction:** create a new report class extending `Report`, for example `ComplianceReport`, and implement `format()`. The new class can use `ConsoleChannel`, `MemoryChannel`, or another implementation without creating a dedicated combined class.

**Adding an operation to the Implementor:** if every report genuinely needs a new capability, `OutputChannel` can be extended, though all ConcreteImplementors must be updated and callers checked for impact. If the operation only applies to a subset of backends, consider a separate capability interface instead of forcing every implementation to stub out unsupported functionality.

## 9. Testing substitutability

You can test the Abstraction with a fake implementation that merely records the sent content:

```java
final class RecordingChannel implements OutputChannel {
    private String lastContent;

    @Override
    public void write(String content) {
        lastContent = content;
    }

    String lastContent() {
        return lastContent;
    }
}

// In a test:
RecordingChannel fake = new RecordingChannel();
Report report = new IncidentReport(fake);
report.publish("Database down", "Primary database is unavailable.");

if (!fake.lastContent().contains("[INCIDENT] Database down")) {
    throw new AssertionError("Report did not delegate formatted content");
}
```

This test does not need access to the console or file system. It verifies that `IncidentReport` formats the content and delegates through the contract. Separate tests for `ConsoleChannel` and `MemoryChannel` verify each ConcreteImplementor's writing behavior. In a larger system, a shared contract test can be created to check that all implementations conform to the same `write()` behavior.

## 10. Common mistakes when building Bridge in Java

| Mistake | Consequence | Fix |
|---|---|---|
| Abstraction instantiates `new ConsoleChannel()` itself | Abstraction is locked to a single backend | Receive `OutputChannel` via constructor |
| Field typed as `ConsoleChannel` instead of `OutputChannel` | Cannot swap with another implementation | Declare the field using the Implementor interface |
| ConcreteImplementor accepts `Report` | Implementation depends back on the abstraction | Pass only the necessary data through the contract |
| Abstraction contains `if/else` per backend | Every new backend forces modifying the abstraction | Use polymorphism via the Implementor interface |
| Creating subclasses for every pair of report and channel | Class count grows as the product of both dimensions | Keep the two variant groups separate and wire via composition |
| Overly broad interface with backend operations not supported everywhere | Implementations must fake behavior or throw unclear errors | Narrow the contract or split out capability interfaces |

## 11. Implementation checklist

- [ ] There is an Implementor interface expressing the primitive operations needed by the Abstraction.
- [ ] There are at least two ConcreteImplementors fulfilling the same contract.
- [ ] The Abstraction holds a field typed as the interface, not a concrete type.
- [ ] The constructor receives and validates required dependencies.
- [ ] The Abstraction delegates through the interface instead of checking backend types.
- [ ] RefinedAbstractions only add high-level behavior and have no knowledge of ConcreteImplementor details.
- [ ] The Client or composition root is responsible for creating and wiring the objects.
- [ ] Tests exist using a fake implementation or contract tests for ConcreteImplementors.

Bridge in Java is formed from an Implementor interface, ConcreteImplementors, an Abstraction, and composition. Constructor injection makes it clear where the implementation object is chosen; polymorphism lets the Abstraction invoke the right implementation at runtime. When the two dimensions of variation are kept independent, you can add report types or output channels without creating a new class for every combination.
