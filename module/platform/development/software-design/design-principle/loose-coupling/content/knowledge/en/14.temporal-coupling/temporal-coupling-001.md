# Identifying APIs That Require Calling Steps in an Implicit Order

An API can look simple because it provides many small methods, yet the caller can only invoke it correctly by knowing that those methods must be called in a specific order. For example, configuration must happen before initialization, a connection must be opened before querying, a transaction must be started before writing, and resources must be closed when finished. If this order exists only in the API author's assumptions rather than being expressed in the contract, callers can easily invoke it incorrectly.

The phenomenon in which a component depends on the chronological order of different calls is called **temporal coupling**. Temporal coupling is not always wrong: many workflows have mandatory business ordering or resource lifecycles. The problem arises when the required order is hidden, unenforced, or unexpressed in the API. In that case, callers must memorize the sequence, errors surface only at runtime, and changing one step can break all remaining steps.

In loose-coupling design, a collaboration contract should make important sequencing explicit, checked, or encapsulated within a meaningful operation. This lesson helps you identify APIs with implicit call ordering, understand their risks, and improve them through atomic operations, explicit state, resource scoping, and boundary testing.

## 1. What Is Temporal Coupling?

Suppose a report-export API provides three methods:

~~~java
ReportExporter exporter = new ReportExporter();

exporter.setOutputPath(Path.of("reports/monthly.csv"));
exporter.setFormat(ReportFormat.CSV);
exporter.initialize();
exporter.write(report);
exporter.close();
~~~

The snippet looks readable, yet it encodes multiple ordering assumptions:

- The output path must be set before initialization.
- The format must be chosen before writing.
- `initialize()` must be called before `write()`.
- `write()` must not be called after `close()`.
- `close()` may need to be called regardless of whether writing succeeded or failed.

If the caller skips `initialize()`, calls `close()` too early, or changes the format after writing, the API may fail or produce incorrect output. These rules are part of the contract even though the method signatures do not yet express them.

An API with implicit temporal coupling typically has this trait: each individual call looks valid on its own, yet the meaning and validity of the next call depend on the history of prior calls.

Another example:

~~~java
connection.open();
connection.authenticate(credentials);
connection.beginTransaction();
connection.update(record);
connection.commit();
connection.close();
~~~

If `update()` is only valid after `beginTransaction()`, or `commit()` is only valid while a transaction is open, the object is maintaining a state machine. The caller must know both the current state and the allowed state transitions.

## 2. Signs of an API with Implicit Call Ordering

When reading an API or code that consumes an API, look for the following signs:

- **State-initializing methods:** names like `initialize()`, `start()`, `open()`, `connect()`, or `configure()` must be called before other operations.
- **Methods valid only after a prior step:** `write()` only runs after `begin()`, and `send()` only runs after `prepare()`.
- **Lifecycle-ending methods:** `close()`, `finish()`, `commit()`, or `dispose()` render subsequent operations invalid.
- **Setters affecting later call behavior:** configuration is stored in a mutable object and other methods read it implicitly.
- **Call-history-dependent errors:** the same call can succeed or fail depending on which method was called beforehand.
- **Comments that have to remind callers of the sequence:** documentation includes remarks like "remember to call A before B" or "do not call D after calling C".
- **Tests that always require multi-step setup:** to verify a simple operation, tests must initialize a context, configure settings, open resources, and establish prior state.
- **Calls scattered across multiple layers:** one component calls `prepare()`, another calls `execute()`, and a third is responsible for `close()`, yet no single place owns the entire workflow.

A practical review technique is to look for APIs with multiple methods that mutate state. Ask: "If the caller skips an earlier step, calls methods out of order, or calls one repeatedly, what does the contract specify?" If there is no clear answer, the API may be relying on a hidden temporal assumption.

## 3. Why Does Implicit Call Ordering Increase Coupling?

### Callers Must Know Internal State

Callers must understand what state the object is in to decide which method to invoke next. That ties callers to the provider's internal lifecycle and state transitions.

### Errors Surface Only at Runtime

The compiler may accept `write()` even though `initialize()` has not been called. Ordering mistakes are caught only at runtime, potentially after a request has already been accepted or data has already been modified.

### Workflows Become Fragmented

If multiple classes are responsible for different steps, it becomes hard to tell which layer ensures opening, committing, or closing always happens. An error branch can easily forget cleanup or rollback.

### Changing One Step Impacts Many Callers

If the provider adds a `validate()` step before `initialize()`, every call site may need to be updated. If the old ordering was not captured in the contract and tests, making changes becomes even riskier.

### Hard to Test and Reuse

Tests must construct the exact call history required to put the object into the desired state. A component that only wants to use one small operation may end up depending on the entire initialization sequence.

Temporal coupling therefore increases the cost of understanding, testing, and changing code. It also frequently accompanies shared mutable state: the object stores state across calls and multiple callers can unintentionally interfere with one another.

## 4. Distinguishing Essential Business Ordering from Hidden Technical Ordering

Not every ordering constraint should be eliminated. An order must be confirmed before it is shipped; a transaction must be started before it can be committed; a stream must be opened before it is read. These are genuine workflow constraints.

What matters is making each constraint explicit at the component that owns it:

| Situation | Is the order justified? | How to make it explicit |
|---|---|---|
| Confirming an order before shipping | Yes, by business rules | State model and a `ship()` operation that checks preconditions |
| Calling `initialize()` before `write()` with the rule only in comments | The order is hidden | Single-call API or validated state |
| Opening a file before writing | Yes, by resource lifecycle | Return a handle scoped to `try-with-resources` |
| Calling `setFormat()` before `export()` | Avoidable | Pass the format inside an immutable request |
| Starting a transaction then committing/rolling back | Yes, by transactional semantics | Encapsulate the transaction in a boundary that manages its full lifecycle |
| Calling `prepare()` then `execute()` without callers knowing valid states | Risky | A high-level operation or explicit state types |

The goal is not to make every method callable in every possible order. The goal is to ensure required ordering is expressed in the contract, enforced in one place, and reports clear errors when violated.

## 5. Designing High-Level Operations Instead of Mandatory Call Chains

If a workflow almost always consists of a fixed sequence of steps, consider providing a high-level operation that executes the entire workflow.

Multi-step API:

~~~java
reportExporter.setOutputPath(path);
reportExporter.setFormat(format);
reportExporter.initialize();
reportExporter.write(report);
reportExporter.close();
~~~

Intent-expressing API:

~~~java
reportExporter.export(
        new ExportRequest(report, path, format));
~~~

An immutable request bundles the required inputs at the time of the call:

~~~java
record ExportRequest(
        Report report,
        Path outputPath,
        ReportFormat format) {
}
~~~

The implementation takes responsibility for validating inputs, opening the resource, writing the data, and closing the resource:

~~~java
class ReportExporter {
    void export(ExportRequest request) {
        validate(request);

        try (BufferedWriter writer =
                     Files.newBufferedWriter(request.outputPath())) {
            String content = format(
                    request.report(),
                    request.format());

            writer.write(content);
        } catch (IOException ex) {
            throw new ReportExportException(ex);
        }
    }
}
~~~

The caller simply expresses what needs to be done. The technical steps and their ordering are encapsulated in one place. When how files are opened, buffered, or formatted needs to change, callers do not need to know.

This approach fits when the workflow is a single unit of work with clear inputs and outputs. If the workflow genuinely requires multiple interactions or spans multiple requests, it should not be forced into a single synchronous method; an explicit stateful contract is needed instead.

## 6. When a Multi-Step Lifecycle Is Necessary, Represent State Explicitly

Some APIs require multiple steps because a resource must be opened, used, and closed. In such cases, keeping multiple operations is appropriate, provided the valid states and transitions are explicitly defined.

For example, a writer with three states:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Open: open()
    Open --> Open: write()
    Open --> Closed: close()
    Created --> Closed: close()
    Closed --> [*]
~~~

The contract should state clearly:

- `open()` may only be called once from the `Created` state.
- `write()` is only valid in the `Open` state.
- `close()` releases resources and transitions to `Closed`.
- After `Closed`, writing or reopening is rejected unless the API explicitly supports reuse.
- When opening or writing fails, the resulting state and cleanup responsibilities must be defined.

This can be implemented with a state enum and precondition checks:

~~~java
enum WriterState {
    CREATED,
    OPEN,
    CLOSED
}

final class ReportWriter implements AutoCloseable {
    private WriterState state = WriterState.CREATED;
    private BufferedWriter writer;

    public void open(Path path) throws IOException {
        requireState(WriterState.CREATED);
        writer = Files.newBufferedWriter(path);
        state = WriterState.OPEN;
    }

    public void write(String content) throws IOException {
        requireState(WriterState.OPEN);
        writer.write(content);
    }

    @Override
    public void close() throws IOException {
        if (state == WriterState.CLOSED) {
            return;
        }

        if (writer != null) {
            writer.close();
        }

        state = WriterState.CLOSED;
    }

    private void requireState(WriterState expected) {
        if (state != expected) {
            throw new IllegalStateException(
                    "Expected " + expected + " but was " + state);
        }
    }
}
~~~

This is a simplified illustration. A real implementation must handle failures in `open()`, exceptions thrown by `close()`, and ensure the state accurately reflects whether the resource has been released.

Explicit state makes ordering errors much easier to diagnose. Still, callers must know the sequence. Whenever possible, use resource scoping or a high-level API to reduce the sequencing callers have to manage.

## 7. Using Resource Scoping to Guarantee Closing Steps

For resources such as files, sockets, or transactions, bugs often happen when callers forget the closing step or omit it on exception paths. Scope-management constructs help guarantee cleanup.

Java example using `try-with-resources`:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(inputPath)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
~~~

Upon leaving the block, Java automatically calls `close()`, even if the body throws an exception. Callers do not have to remember to invoke `close()` along every branch.

For transactions, the begin/commit/rollback sequence can be encapsulated in an abstraction:

~~~java
interface TransactionRunner {
    <T> T execute(TransactionWork<T> work);
}

@FunctionalInterface
interface TransactionWork<T> {
    T run();
}
~~~

The caller only supplies the work to run:

~~~java
Order result = transactionRunner.execute(() -> {
    orders.save(order);
    inventory.reserve(order.lines());
    return order;
});
~~~

`TransactionRunner` is responsible for starting the transaction, committing if the work succeeds, and rolling back on error according to policy. The caller does not coordinate `begin()`, `commit()`, and `rollback()` manually.

Behavior regarding exceptions, checked exceptions, nested transactions, and failed outcomes must be clearly specified. A sound transaction abstraction must preserve the storage system's atomicity and failure guarantees.

## 8. Using Data Types to Constrain Valid Ordering

For some APIs, the type system can be used to make out-of-order calls harder to express. A staged builder is a classic example: before building, the caller must provide a source; only then can the caller pick a format and create the request.

A conceptual design:

~~~java
interface NeedsSource {
    NeedsFormat source(Path path);
}

interface NeedsFormat {
    ReadyToBuild format(ReportFormat format);
}

interface ReadyToBuild {
    ExportRequest build();
}
~~~

Each method returns a type representing the next stage. The caller cannot call `build()` on `NeedsSource` because that type does not expose a `build()` method.

This pattern is commonly called *typestate* or a staged builder. It is useful when sequencing is a stable part of the contract and can be verified at compile time.

However, typestate should not be used for every workflow. It can increase the number of types and API complexity, especially when there are many optional branches. For simple workflows, an immutable request validated once is usually easier to understand.

## 9. Fluent APIs Do Not Automatically Eliminate Temporal Coupling

A fluent API allows chaining multiple calls:

~~~java
client.configure(options)
      .authenticate(credentials)
      .connect()
      .send(message);
~~~

Method chaining can make a sequence more readable, yet it does not by itself enforce the contract. If every call returns the same mutable object and callers can still invoke methods in the wrong order, temporal coupling remains.

A fluent API genuinely constrains sequencing only when the return type or state of each step makes valid next operations explicit. Otherwise, it merely changes syntactic style.

Evaluate it using these questions:

- Can the caller skip a required step?
- Can an already-completed step be called again?
- Can an operation be called after closing?
- Does failure in one step leave the object in an undefined state?
- Does the compiler or runtime detect violations and report clear errors?

## 10. Temporal Coupling in Asynchronous and Distributed Systems

Ordering does not exist only in function calls. It also arises across events, messages, and services.

For instance, a consumer receives the following events:

~~~text
OrderCreated
PaymentAuthorized
OrderShipped
~~~

If `OrderShipped` is processed before `PaymentAuthorized`, business state can become invalid. The system must define where ordering is guaranteed and how consumers react when messages arrive late or duplicated.

Possible approaches include:

- Attaching a sequence number or version to the aggregate/event.
- Using a partition key so related events are processed in order within the same partition.
- Checking the current state before applying an event.
- Parking early-arriving events in a waiting queue or retrying according to policy.
- Designing idempotent consumers to handle duplicate messages safely.
- Using conditional state transitions instead of assuming events always arrive in order.

Do not assume a message broker guarantees global ordering if the contract only guarantees ordering within a partition or key group. Rely on the infrastructure's actual semantics and document that guarantee in the consumer contract.

## 11. Testing Call-Ordering Contracts

When an API has state or required sequencing, tests must verify both valid paths and how invalid ordering is handled.

Important test categories include:

1. **Happy path:** call in the valid sequence and verify the outcome.
2. **Skipped step:** invoke an operation when its precondition has not been met.
3. **Repeated calls:** call `initialize()`, `commit()`, or `close()` twice and verify the documented behavior.
4. **Post-termination calls:** attempt `write()` after `close()`.
5. **Mid-workflow failure:** trigger an exception after opening a resource or starting a transaction and verify cleanup/rollback.
6. **Concurrent execution:** verify multiple callers do not interleave or corrupt each other's state.
7. **Message ordering:** handle duplicate, delayed, or out-of-order events according to policy.

Example:

~~~java
@Test
void writeBeforeOpenIsRejected() {
    ReportWriter writer = new ReportWriter();

    assertThrows(
            IllegalStateException.class,
            () -> writer.write("monthly report"));
}

@Test
void writeAfterCloseIsRejected() throws IOException {
    ReportWriter writer = new ReportWriter();
    writer.open(tempPath);
    writer.close();

    assertThrows(
            IllegalStateException.class,
            () -> writer.write("monthly report"));
}
~~~

These tests verify state and contract behavior. If the API is redesigned into a high-level operation or resource scope, tests should focus on ensuring resources are always closed and business outcomes are accurate rather than checking every internal step.

## 12. Process for Reviewing and Refactoring Implicit-Order APIs

When you discover an API that forces callers to remember multiple steps, follow this sequence:

1. **List the calls:** find state-mutating methods and their call sites across the codebase.
2. **Document preconditions:** identify which steps must happen first and which are valid only after a given state.
3. **Identify the workflow owner:** determine which component should coordinate the entire sequence rather than scattering it across callers.
4. **Separate business order from technical detail:** keep genuinely required rules and encapsulate implementation steps.
5. **Choose how to make the contract explicit:** high-level operation, immutable request, resource scope, state machine, or typestate.
6. **Define errors and states:** specify behavior for out-of-order calls, mid-flight failures, repeated calls, and calls after termination.
7. **Write characterization tests:** capture the outputs and side effects that existing callers rely on.
8. **Refactor callers incrementally:** migrate to the new API, optionally keeping a compatibility facade during the transition.
9. **Test boundaries:** verify happy path, invalid order, cleanup, retry, and concurrency.
10. **Remove the old API when safe:** delete it only once no callers depend on it and compatibility timelines are met.

## 13. Common Mistakes

- **Documenting order only in comments:** callers can still call methods in the wrong order and the compiler provides no help.
- **Using many setters to configure a mutable object:** later calls depend on configuration history.
- **Letting multiple classes share lifecycle management:** it becomes hard to guarantee cleanup or commit always runs.
- **Checking invalid order only with a generic exception:** error messages fail to explain expected versus actual state.
- **Overusing complex typestate:** excessive types and builder branches can make the API harder to learn.
- **Assuming fluent chains are safe:** chaining does not enforce valid order if steps still rely on mutable state.
- **Trying to eliminate every ordering constraint:** some sequences are genuine business rules or resource constraints that must be preserved.
- **Ignoring mid-flight failures:** an API may work on the happy path while leaking resources or leaving transactions in an undefined state on error.
- **Assuming events always arrive in order:** distributed systems need versioning, retries, idempotency, and late-message handling policies.

## 14. API Evaluation Checklist

- [ ] Required steps and preconditions are clearly defined.
- [ ] Callers do not have to infer internal state from call history.
- [ ] A high-level operation exists when the workflow is a clear unit of work.
- [ ] Configuration inputs are passed explicitly instead of stored in a shared mutable object.
- [ ] Resource lifecycles have clear scope and cleanup ownership.
- [ ] Valid states and state transitions are checked.
- [ ] Repeated calls, out-of-order calls, and post-termination calls have documented behavior.
- [ ] Mid-workflow failures do not leak resources or leave data inconsistent.
- [ ] Asynchronous contracts specify ordering, versioning, retries, and duplicate/late message handling when needed.
- [ ] Tests cover happy path, invalid order, mid-flight failures, and relevant concurrency.

Identifying APIs that require calling steps in an implicit order exposes a commonly overlooked form of coupling: the consumer must know the provider's operation history and internal state. When workflows are encapsulated into meaningful operations, states are represented explicitly, or lifecycles are bounded within a scope, contracts become easier to understand and test. This reduces unnecessary temporal coupling while keeping genuinely mandatory business and technical ordering in the right place of responsibility.
