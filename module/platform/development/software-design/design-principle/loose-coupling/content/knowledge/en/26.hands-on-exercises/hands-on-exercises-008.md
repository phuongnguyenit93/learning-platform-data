# Removing Implicit Call-Order Requirements from an API

An API can force consumers to call multiple methods in a sequence known only to the implementation. For example, a consumer might have to call `setDestination()` before `open()`, `open()` before `write()`, and `close()` at the end. If a step is missed or reordered, the program fails at runtime even though each method looks valid in isolation. This is **temporal coupling**: the correctness of an operation depends on when or in what order other operations were executed.

In this hands-on exercise, you will refactor a report-writing API that currently forces consumers to remember an implicit call sequence. The goal is to turn required data and configuration into explicit inputs so a single public operation manages the entire internal sequence itself. For workflows that genuinely require multiple stages, the lesson also shows how to represent states and transitions explicitly so consumers cannot accidentally invoke an invalid step.

This exercise belongs to the loosely coupled component design module: reducing dependence on internal state, keeping collaboration contracts clear, controlling resource lifecycles, and testing independently across boundaries. Examples use plain Java; the same principles apply when using frameworks or DI containers.

## 1. Practice Objectives

Upon completion, you will be able to:

- Recognize APIs that impose implicit method call ordering.
- Distinguish business-mandated ordering from ordering caused purely by implementation details.
- Eliminate mutable configuration state retained across multiple calls.
- Design a single operation that self-manages the entire required internal sequence.
- Put required inputs, configuration, and dependencies into an explicit contract.
- Manage resources via their owner and `try-with-resources`.
- Test behavior when consumers call the API from a fresh state, across repeated calls, and during failures.
- Model multi-stage workflows with explicit states when they cannot be collapsed into one operation.

## 2. Scenario

An application exports end-of-day reports. The legacy API lets consumers instantiate `ReportWriter`, configure the destination path and format, open the file, write individual rows, and then close the writer. Consumers must remember the exact sequence. The API does not express this sequence completely in its method signatures.

Example of current usage:

```java
ReportWriter writer = new ReportWriter();
writer.setDestination(Path.of("out/daily-report.csv"));
writer.setFormat(ReportFormat.CSV);
writer.open();
writer.write(new ReportRow("ORD-101", 250_000));
writer.write(new ReportRow("ORD-102", 175_000));
writer.finish();
```

The code looks straightforward, yet correctness depends on rules that are not visibly enforced:

1. `destination` must be configured before `open()`.
2. `format` must be selected before `open()` because the header is written when opening the file.
3. `write()` may only be called after `open()`.
4. `write()` must not be called after `finish()`.
5. `finish()` must be called once the consumer finishes writing; otherwise, the file may remain unflushed or unclosed.
6. The writer cannot be reused for another report unless old state is reset.
7. If a `write()` call throws an exception, the consumer must know who is responsible for closing the resource.

The API turned call order into tribal knowledge every consumer must memorize. As new consumers are added, each one may implement the sequence slightly differently.

## 3. Initial Code: Stateful API Requiring Implicit Order

Here is a simplified implementation illustrating the problem:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

enum ReportFormat {
    CSV,
    TEXT
}

record ReportRow(String orderId, long amountMinorUnits) {}

final class ReportWriter {
    private Path destination;
    private ReportFormat format;
    private BufferedWriter writer;

    void setDestination(Path destination) {
        this.destination = destination;
    }

    void setFormat(ReportFormat format) {
        this.format = format;
    }

    void open() throws IOException {
        if (destination == null || format == null) {
            throw new IllegalStateException("Configure destination and format first");
        }
        writer = Files.newBufferedWriter(destination);
        writer.write(format == ReportFormat.CSV
            ? "order_id,amount_minor_units"
            : "Order ID | Amount");
        writer.newLine();
    }

    void write(ReportRow row) throws IOException {
        if (writer == null) {
            throw new IllegalStateException("Call open() before write()");
        }
        String line = format == ReportFormat.CSV
            ? row.orderId() + "," + row.amountMinorUnits()
            : row.orderId() + " | " + row.amountMinorUnits();
        writer.write(line);
        writer.newLine();
    }

    Path finish() throws IOException {
        if (writer == null) {
            throw new IllegalStateException("No report is open");
        }
        writer.close();
        writer = null;
        return destination;
    }
}
```

The implementation checks a few invalid states and throws clearer exceptions than `NullPointerException`. Even so, the consumer still must know the object's protocol. Runtime checks merely detect some wrong sequences after the program runs; they do not remove temporal coupling.

## 4. Exercise A — List All Ordering Assumptions

Before editing code, document `ReportWriter`'s implicit contract.

| Method | Precondition Before Calling | State Effect | What Happens If Called Incorrectly? |
|---|---|---|---|
| `setDestination` | Writer not yet open | Changes `destination` | Can cause `destination` to mismatch the open file |
| `setFormat` | Writer not yet open | Changes `format` | Header and rows can end up using different formats |
| `open` | `destination` and `format` set | Creates file and writer | Fails if configuration is missing |
| `write` | Writer is open | Appends one line | Fails if not yet open or already closed |
| `finish` | Writer is open | Flushes/closes and finishes | Fails if not open; leaks resource if skipped |

Answer:

1. How much must the consumer know about `ReportWriter`'s internal state?
2. Which methods create state that other methods depend on?
3. Can configuration and data be placed into one immutable request?
4. Is there any business reason forcing the consumer to control `open`, `write`, and `finish` separately?
5. If writing fails mid-way, who is responsible for closing the writer?

**Expected outcome:** you recognize that most of the sequence is merely an implementation detail of exporting a report. The consumer only needs to ask "export this report to this destination in this format."

## 5. Distinguish Implicit Ordering from Genuinely Required Business Ordering

Not every sequence should be removed. There are two distinct situations:

| Situation | Example | Design Direction |
|---|---|---|
| Ordering is an implementation detail | Open file, write header, write rows, flush, close file | Collapse into one operation; implementation coordinates internally |
| Ordering is a business rule | Validate order before approval; reserve before capture | Model prerequisites and states explicitly |

If the consumer has no business reason to call `open()` before `write()`, do not force the consumer to manage file lifecycles. If a transaction must be authorized before capture, that sequence is part of the workflow and must be modeled rather than simply dropped.

Rule of thumb: **hide technical ordering, expose business ordering**. A good API never forces callers to know which internal step runs first, yet it clearly expresses prerequisites the caller truly owns.

## 6. Exercise B — Design the API Around One Complete Request

Instead of requiring consumers to configure and drive the writer, define a request containing all inputs needed for one report export:

```java
import java.nio.file.Path;
import java.util.List;
import java.util.Objects;

record ReportRequest(
    Path destination,
    ReportFormat format,
    List<ReportRow> rows
) {
    ReportRequest {
        Objects.requireNonNull(destination, "destination");
        Objects.requireNonNull(format, "format");
        rows = List.copyOf(Objects.requireNonNull(rows, "rows"));
    }
}
```

`List.copyOf` creates a snapshot that cannot be modified via the original list reference. Thus, the request does not change if the caller mutates its collection after creating the request.

The new API needs only one operation:

```java
import java.io.IOException;
import java.nio.file.Path;

public interface ReportGenerator {
    Path generate(ReportRequest request) throws IOException;
}
```

The consumer calls:

```java
ReportRequest request = new ReportRequest(
    Path.of("out/daily-report.csv"),
    ReportFormat.CSV,
    List.of(
        new ReportRow("ORD-101", 250_000),
        new ReportRow("ORD-102", 175_000)
    )
);

Path generatedFile = reportGenerator.generate(request);
```

The consumer does not need to call `open()`, `write()`, or `finish()`. The API accepts complete data for one execution and guarantees resource lifecycle management internally.

## 7. Exercise C — Separate Rendering from File Writing

To test report generation logic without depending on the filesystem, separate the two responsibilities with small contracts:

```java
import java.io.IOException;
import java.nio.file.Path;

public interface ReportRenderer {
    String render(ReportRequest request);
}

public interface ReportStore {
    void write(Path destination, String content) throws IOException;
}
```

`ReportRenderer` converts a request into content. `ReportStore` persists the content to the destination. `ReportGenerator` coordinates both collaborators:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.Objects;

public final class DefaultReportGenerator implements ReportGenerator {
    private final ReportRenderer renderer;
    private final ReportStore store;

    public DefaultReportGenerator(ReportRenderer renderer, ReportStore store) {
        this.renderer = Objects.requireNonNull(renderer);
        this.store = Objects.requireNonNull(store);
    }

    @Override
    public Path generate(ReportRequest request) throws IOException {
        Objects.requireNonNull(request, "request");
        String content = renderer.render(request);
        store.write(request.destination(), content);
        return request.destination();
    }
}
```

There is no `opened`, `configured`, or `finished` state in the service. Each `generate` call carries everything needed to execute independently. The service holds no state from previous requests, so it can be reused across reports if its collaborators satisfy appropriate thread-safety contracts.

## 8. Renderer Holds No Mutable Configuration Between Calls

A simple renderer can branch on the request's format:

```java
public final class DefaultReportRenderer implements ReportRenderer {
    @Override
    public String render(ReportRequest request) {
        StringBuilder result = new StringBuilder();
        if (request.format() == ReportFormat.CSV) {
            result.append("order_id,amount_minor_units\n");
            for (ReportRow row : request.rows()) {
                result.append(row.orderId())
                    .append(',')
                    .append(row.amountMinorUnits())
                    .append('\n');
            }
        } else {
            result.append("Order ID | Amount\n");
            for (ReportRow row : request.rows()) {
                result.append(row.orderId())
                    .append(" | ")
                    .append(row.amountMinorUnits())
                    .append('\n');
            }
        }
        return result.toString();
    }
}
```

The renderer has no setter to change format. Two requests can use different formats without calling `setFormat()` beforehand. This illustrates moving configuration out of multi-method state into an operation input.

In a real system, commas, quotes, and newlines must be escaped according to CSV standards; this exercise focuses on APIs and call order. Add a proper CSV encoder if implementing this as a production feature.

## 9. Store Owns the File Lifecycle

The file-writing implementation should open and close the writer within the same operation:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class FileReportStore implements ReportStore {
    @Override
    public void write(Path destination, String content) throws IOException {
        Path absolute = destination.toAbsolutePath();
        Path parent = absolute.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        try (BufferedWriter writer = Files.newBufferedWriter(
            absolute,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE
        )) {
            writer.write(content);
        }
    }
}
```

`try-with-resources` guarantees the writer is closed both on successful writes and when exceptions occur. Consumers never have to remember to call `close()`. The store owns the writer because the store creates and uses it inside one operation.

If an application needs to stream large files to avoid holding all content in memory, it can still preserve a single public operation. For example, the store can accept a `ContentWriter` callback and open/close the stream internally while invoking the callback. The callback contract must specify that the callback is valid only during the call and must not retain the writer for later use.

## 10. Exercise D — Test Without Call-Order Dependencies

First, create a fake store to observe results without touching the filesystem:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryReportStore implements ReportStore {
    private final Map<Path, String> files = new HashMap<>();

    @Override
    public void write(Path destination, String content) {
        files.put(destination, content);
    }

    String contentAt(Path destination) {
        return files.get(destination);
    }
}
```

Tests can instantiate the generator with interchangeable renderer and store implementations:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void generatesReportFromOneCompleteRequest() throws IOException {
    InMemoryReportStore store = new InMemoryReportStore();
    ReportGenerator generator = new DefaultReportGenerator(
        new DefaultReportRenderer(),
        store
    );
    Path destination = Path.of("reports/daily.csv");
    ReportRequest request = new ReportRequest(
        destination,
        ReportFormat.CSV,
        List.of(new ReportRow("ORD-1", 1200))
    );

    Path result = generator.generate(request);

    assertEquals(destination, result);
    assertEquals(
        "order_id,amount_minor_units\nORD-1,1200\n",
        store.contentAt(destination)
    );
}
```

The test does not call `open()` or `finish()`. It supplies one complete request and verifies the observable outcome.

### 10.1. Consecutive calls with different configurations

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void sameGeneratorCanHandleDifferentFormatsWithoutReset() throws IOException {
    InMemoryReportStore store = new InMemoryReportStore();
    ReportGenerator generator = new DefaultReportGenerator(
        new DefaultReportRenderer(), store
    );

    ReportRequest csv = new ReportRequest(
        Path.of("reports/a.csv"), ReportFormat.CSV,
        List.of(new ReportRow("A-1", 100))
    );
    ReportRequest text = new ReportRequest(
        Path.of("reports/b.txt"), ReportFormat.TEXT,
        List.of(new ReportRow("B-1", 200))
    );

    generator.generate(csv);
    generator.generate(text);

    assertTrue(store.contentAt(csv.destination()).startsWith("order_id,"));
    assertTrue(store.contentAt(text.destination()).startsWith("Order ID |"));
}
```

No `reset()` call is needed between invocations. Configuration belongs to each request, not mutable state on the generator.

### 10.2. Request stays unchanged after creation

```java
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void requestCopiesTheRowsList() {
    List<ReportRow> source = new ArrayList<>();
    source.add(new ReportRow("ORD-1", 100));

    ReportRequest request = new ReportRequest(
        Path.of("report.csv"), ReportFormat.CSV, source
    );
    source.add(new ReportRow("ORD-2", 200));

    assertEquals(1, request.rows().size());
}
```

The test verifies that the input snapshot does not change when the caller mutates the original collection.

## 11. Verify Failures and Ensure No Half-Finished State Remains

An API with implicit ordering often leaves partial state behind if an intermediate step fails. With the new API, each operation must define its outcome and side effects on failure.

Test at least these cases:

- Null requests or missing required data are rejected before writing files.
- If the renderer fails, the store is not called.
- If the store fails, the exception propagates or translates into a meaningful error.
- The writer is still closed when `write()` throws an exception.
- Subsequent calls do not inherit partial state from a prior failed call.
- The destination file is created or overwritten according to published semantics.

A fake renderer can verify internal orchestration order inside the service:

```java
final class FailingReportRenderer implements ReportRenderer {
    @Override
    public String render(ReportRequest request) {
        throw new IllegalStateException("Rendering failed");
    }
}
```

A recording store helps verify coordination order:

```java
final class RecordingReportStore implements ReportStore {
    private int writes;

    @Override
    public void write(Path destination, String content) {
        writes++;
    }

    int writes() {
        return writes;
    }
}
```

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void storeIsNotCalledWhenRenderingFails() {
    RecordingReportStore store = new RecordingReportStore();
    ReportGenerator generator = new DefaultReportGenerator(
        new FailingReportRenderer(), store
    );
    ReportRequest request = new ReportRequest(
        Path.of("reports/fail.csv"), ReportFormat.CSV,
        List.of(new ReportRow("ORD-9", 900))
    );

    assertThrows(IllegalStateException.class, () -> generator.generate(request));
    assertEquals(0, store.writes());
}
```

The test verifies the store receives no call when rendering fails. Consumers should never have to invoke a separate `cleanup()` protocol after a failed operation; the operation owning the resource must clean up what it created.

## 12. When a Multi-Step Workflow Is Genuinely Needed

Some business processes truly have multiple stages where callers must observe or make decisions between steps. For example, a money transfer may need request creation, validation, approval wait, and execution. Do not collapse steps into a single method if a user or external system must decide in between.

In those cases, do not represent state via ambiguous setters and booleans:

```java
transfer.setValidated(true);
transfer.setApproved(true);
transfer.execute();
```

Represent state using distinct types or objects:

```java
public record TransferDraft(
    AccountId source,
    AccountId destination,
    Money amount
) {}

public record ValidatedTransfer(TransferDraft draft, ValidationToken token) {}

public record ApprovedTransfer(ValidatedTransfer transfer, ApprovalId approvalId) {}

public interface TransferWorkflow {
    ValidatedTransfer validate(TransferDraft draft);
    ApprovedTransfer approve(ValidatedTransfer transfer, ApprovalId approvalId);
    TransferReceipt execute(ApprovedTransfer transfer);
}
```

Consumers cannot pass a `TransferDraft` directly into `execute()` because the method requires `ApprovedTransfer`. States and prerequisites are expressed in the type system, enabling the compiler to catch misuse.

For workflows spanning multiple requests or processes, these records may need to be persisted and reconstructed from a state store. In-memory type-state protects usage at compile time; it does not replace runtime authorization, validity checks, or persistent state verification.

## 13. Comparing Three API Design Approaches

| Design Approach | Example | When Appropriate | Risks |
|---|---|---|---|
| Stateful API with implicit order | `setConfig()`, `open()`, `write()`, `finish()` | Rarely suitable for general consumers | Caller must remember protocol and cleanup |
| Single operation accepting complete request | `generate(ReportRequest)` | One execution can be orchestrated internally | Request can grow too large if combining multiple responsibilities |
| Multi-stage API with explicit states | `validate(Draft) -> approve(Validated) -> execute(Approved)` | Workflow has real business decisions or stages | More types; requires state management across processes if long-lived |

No single API shape fits every situation. Choose the shape that expresses actual responsibilities and prerequisites. Never force consumers to manage technical lifecycles the implementation can handle itself; never hide a business step the caller must decide.

## 14. Refactoring Approaches Prone to Mistakes

| Approach | Why It Is Insufficient | Better Improvement |
|---|---|---|
| Renaming `open()` to `start()` while still requiring it before `write()` | Only renames methods; protocol stays implicit | Collapse technical sequence into one operation |
| Adding lots of `if (state == ...)` in every method | Consumers still hit runtime state errors | Hide state machine or use explicit state types |
| Using a singleton writer shared everywhere | Callers' state and order still interfere with each other | Make operations stateless or per-request instances |
| Adding `reset()` after every use | Callers still must remember an extra step | Each request carries its own inputs, holding no state across calls |
| Putting all steps in one giant method | Mixes responsibilities and becomes hard to test | Split internal collaborators while keeping one clear use-case API |
| Creating an interface per method | Increases indirection without clarifying contracts | Create ports by real responsibility and consumer needs |
| Testing only the happy path | Misses resource leaks or partial state | Test errors at each step and subsequent calls |
| Using type-state for every operation | Unnecessarily complicates simple APIs | Use only when stages carry clear business meaning |

## 15. Exercise E — Perform the Refactoring

Complete the following tasks on the initial code:

1. Document the method call protocol and states held by `ReportWriter`.
2. Create an immutable `ReportRequest` containing `destination`, `format`, and row list.
3. Define `ReportGenerator.generate(request)` as the single public operation for one report export.
4. Separate `ReportRenderer` and `ReportStore` along their distinct responsibilities.
5. Move opening, writing, flushing, and closing files into `FileReportStore`.
6. Use `try-with-resources` to guarantee cleanup on exceptions.
7. Write a fake store to test without the filesystem.
8. Write a test showing two requests with different formats handled consecutively without reset.
9. Write a test verifying the store is not called when the renderer fails.
10. Write a test verifying the input list is snapshotted so the request cannot be mutated by the caller after creation.
11. If your problem genuinely has a multi-stage workflow, model prerequisites with state types or explicitly validated state.

## 16. Completion Criteria

| Criterion | Required Evidence |
|---|---|
| Consumers need not remember technical order | Only `generate(request)` is called for one export |
| Request holds complete inputs | Destination, format, and data are supplied together |
| No state retained across requests | Two requests with different formats execute consecutively and accurately |
| Resource has an owner | Store opens and closes the writer within the same operation |
| Safe cleanup on failure | Tests or inspection confirm writer closes when writing fails |
| Consumer independent of filesystem | Use-case tests run with a fake store |
| Clear contract | Nullability, exceptions, and overwrite behavior are defined |
| Truly multi-stage workflows stay safe | States/prerequisites are modeled explicitly rather than via booleans or implicit order |

## 17. Step-by-Step Implementation Hints

If unsure where to start, follow this sequence:

1. Create the request object first, keeping the old API temporarily.
2. Write a pure renderer taking a request and returning content.
3. Write a store owning the file writer and cleanup.
4. Create `ReportGenerator` accepting renderer and store via constructor.
5. Write tests for the new API before migrating consumers.
6. Migrate one consumer to `generate(request)` and verify equivalent output.
7. Migrate remaining consumers.
8. Remove legacy setters and lifecycle methods once no callers remain.
9. Re-run use case tests and file store integration tests in the project pipeline.

Do not keep two APIs in parallel longer than necessary. If legacy consumers must be supported during transition, mark the old API deprecated, note a removal timeline, and avoid letting the new implementation continue depending on the old protocol.

## 18. Self-Assessment Questions

1. What gives `ReportWriter` temporal coupling even though each method has a clear name?
2. Why does renaming `open()` to `start()` not solve the problem?
3. Which inputs belong in `ReportRequest` rather than mutable service fields?
4. Why should `ReportStore` own `BufferedWriter`?
5. If the renderer fails, should the store be called? Why?
6. How do you ensure a request is unaffected if the caller mutates the list after creation?
7. When should multiple steps be collapsed into one operation versus modeled as separate state transitions?
8. What does type-state help with, and what can it not guarantee when a workflow spans multiple processes?
9. Which tests prove the API no longer depends on implicit call order?
10. When does adding abstractions increase complexity without reducing coupling?

## 19. Pre-Completion API Review Checklist

- Does the API require calling `initialize`, `configure`, `open`, `start`, or `reset` before another method?
- Must callers remember to call `close`, `finish`, `commit`, or `cleanup` to avoid resource leaks?
- Can all required inputs be accepted through a single immutable request?
- Can internal state be confined inside a single operation?
- If multiple steps are genuine business rules, are prerequisites expressed explicitly?
- Does calling the operation twice produce independent results or clear idempotent semantics?
- Does one failed request affect the next invocation?
- Is the resource created and closed by the same owner?
- Can tests invoke the API from a fresh state without running a setup protocol?
- Do tests cover mid-operation failures and cleanup?
- Must consumers know internal implementation details or state transitions?

## Conclusion

A loosely coupled API does not force consumers to memorize a technical sequence hidden inside the implementation. For an operation that can complete within a single request, accept full inputs via a request object and let the implementation orchestrate steps, manage resources, and clean up internally. When ordering is a genuine business rule, express prerequisites through explicit contracts and states so invalid usage is caught easily. Testing consecutive requests, failure branches, and collaborator replaceability will show whether the API actually reduced temporal coupling or merely moved the protocol somewhere else.
