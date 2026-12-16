# Detecting Objects That Must Be Called in an Implicit Order to Work Correctly

> **Chapter:** API and Control Flow  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibility and maintainability; verify with context, tests, and metrics, then choose appropriate refactoring techniques instead of making mechanical fixes.

An object may expose several individual methods that look simple: `configure()`, `open()`, `write()`, `finish()`. However, if it only works when called in the exact order `configure → open → write* → finish`, and calling them out of order throws errors, loses data, or leaves unclosed resources, then **the object's real contract lies in the call sequence** rather than in each individual method.

This is a form of **Temporal Coupling** (time/call-order dependency): an operation is only valid after another operation, or certain operations must happen before/after one another for the object to work properly. If that order exists only in the API user's memory, scattered comments, or a README example, callers can easily misuse it.

For example, an exporter must be configured before opening a file; opened before writing; and finished writing before closing. Callers might call `writeRow()` before `open()`, forget `finish()` on an error branch, or call `finish()` twice. Happy-path tests stay green while a production error path leaves a half-written file behind.

This lesson focuses on **detecting implicit ordering and making it an explicit contract**. Approaches include:

- Designing stage-based APIs (*typestate*) so only valid operations are exposed in each state.
- Using a single orchestrating function/use case for the entire lifecycle when callers do not need step-by-step control.
- Modeling an explicit state machine when the object has a long lifecycle or many transitions.
- Guarding transitions at runtime, especially with async calls, I/O errors, and stale object references.
- Testing the happy-path sequence, out-of-order calls, repeated calls, mid-way failures, and concurrent operations.

Not every call order is a code smell. A protocol like transaction `begin → commit/rollback` or stream `open → read → close` inherently has a lifecycle. A smell appears when **the sequence matters, yet the API does not express, enforce, or protect it**, forcing callers to memorize the steps and every error path themselves.

After this lesson, you will be able to:

- Identify Temporal Coupling in multi-step APIs, lifecycles, builders, resources, and workflows.
- Distinguish intentional business ordering from implicit call ordering caused by poor API design.
- Spot signs such as `not initialized`, boolean flags, and methods only valid after `open` or `authenticate`.
- Design state-based APIs to prevent certain wrong-stage calls at compile time.
- Use an explicit state machine for complex lifecycles and validate transitions at runtime.
- Ensure cleanup, close, abort, retry, and idempotency when async operations fail.
- Write tests for valid call sequences, invalid transitions, mid-way failures, and concurrent calls.
- Choose between typestate, orchestrator, builder, state machine, or single-step API based on actual needs.
- Evaluate improvements by hidden state count, ordering errors, and contract clarity, not merely method count.

## 1. What is Temporal Coupling?

Temporal Coupling occurs when **the validity of a call depends on which calls occurred before it or will occur after it**.

```ts
const exporter = new CsvExporter();

exporter.setColumns(["id", "email"]);
await exporter.open("customers.csv");
await exporter.writeRow({ id: "C-1", email: "a@example.test" });
await exporter.finish();
```

This sequence may work, but the API leaves callers to remember many things on their own:

- Can `open()` be called before `setColumns()`?
- Can `writeRow()` be called multiple times?
- Can `finish()` be called before writing any rows?
- After `finish()`, can more rows be written?
- If `writeRow()` fails, should `finish()` or `abort()` be called?
- If `open()` partially fails, are resources already released?
- Can two `writeRow()` calls run concurrently?

If the answers exist only inside the implementation, callers must know **a hidden protocol**.

### 1.1. Call ordering is not always bad

| Case | Ordering required? | Assessment |
| --- | --- | --- |
| `builder.setName().setAddress().build()` | Yes | Valid if the builder checks required data |
| `transaction.begin() → commit()/rollback()` | Yes | Transaction lifecycle needs to be protected |
| `socket.connect() → send() → close()` | Yes | Resource lifecycle is inherent to the API |
| `client.initialize()` must be called manually before every other method | Yes | Temporal Coupling candidate if state is hidden |
| `setMode()` must be called before `start()` without guiding callers | Yes | Unclear contract |
| `writeRow()` only works after `open()`, wrong calls fail late | Yes | API could express state better |
| `foo()` then `bar()` per business requirement | Yes | May be an intentional workflow; needs clear orchestration |

An ordered protocol **is not automatically a smell**. The issue is whether the API lets callers discover and follow that protocol safely.

### 1.2. Distinguishing Temporal Coupling from State

An object having state does not mean bad design. An `Order` can transition from `DRAFT` to `SUBMITTED` and then `PAID`; state is part of the business model.

Temporal Coupling is concerning when:

- Required state is unobservable or undocumented in the contract.
- Public methods can be invoked at any time even though they are valid only in one phase.
- Callers must memorize a specific method sequence.
- Every caller repeats that sequence and easily misses cleanup.
- Failures surface only at a later step, making it hard to trace the call that created the invalid state.
- Flags like `initialized`, `opened`, and `configured` exist without a clear state machine.

**State is the object's data; temporal coupling is the sequential dependency between operations.** Good state modeling makes sequencing explicit and controllable.

## 2. Signs in code and operational failures

Several code patterns suggest an API relies on implicit ordering.

### 2.1. Methods checking an `initialized` flag

```ts
class ReportClient {
  private initialized = false;

  initialize(): void {
    this.initialized = true;
  }

  fetchReport(): void {
    if (!this.initialized) {
      throw new Error("Client is not initialized");
    }
    // ...
  }
}
```

Callers must remember to call `initialize()`. If forgotten, the error surfaces in another method and may occur only on one deployment path. Ask whether initialization can move into the constructor/factory or composition root.

### 2.2. Methods depending on configuration order

```ts
class CsvExporter {
  private columns?: string[];
  private opened = false;

  setColumns(columns: string[]): void {
    this.columns = columns;
  }

  open(): void {
    if (!this.columns) throw new Error("Columns are required");
    this.opened = true;
  }

  writeRow(row: Record<string, string>): void {
    if (!this.opened) throw new Error("Exporter is not open");
    // ...
  }
}
```

The API has at least two states: unopened and opened. Yet configuration and lifecycle state are represented by separate optional/boolean fields, increasing possible combinations. For example, `columns` could be missing while `opened` is true if code has a bug; that state is invalid, yet the data types allow representing it.

### 2.3. Cleanup only on the happy path

```ts
const client = new DatabaseClient();
await client.connect();

const rows = await client.query("SELECT ...");
await client.close();
return rows;
```

If `query` throws an error, `close()` may never be called. This is not only call ordering, but also **resource management and exception safety**. It needs `try/finally`, a resource scope, or an API that manages its own lifecycle.

### 2.4. Other signs

- Comments saying "must call A before B" at multiple callers.
- A public method only valid after a callback.
- Test setup repeating the same sequence of methods before testing behavior.
- An object using multiple booleans like `isOpen`, `isConfigured`, `isCommitted`.
- A method changing meaning depending on whether another method has been called.
- Callers having to call `reset()` before reusing an object.
- Scattered `not connected`, `already started`, `already disposed` errors.
- Races when two async operations run concurrently on the same object.
- Cleanup called twice causing errors or double resource release.

Simply having `initialize()` or `close()` is not wrong. Check **whether the lifecycle is encapsulated and the contract is clear enough**.

## 3. Case study: CSV exporter with implicit call order

Suppose an application needs to export a customer list to CSV. A file has a header and data rows. The file-writing sink uses asynchronous I/O.

### 3.1. Contract of the example

- The exporter accepts a list of columns before starting.
- Valid columns are `id` and `email`; there must be at least one column, with no duplicates.
- On start, the exporter opens the sink and writes the header.
- Each row can only be written after the header has been written successfully.
- Calling `finish()` closes the sink and returns the count of successfully written rows.
- Writing after finish or finishing twice is invalid.
- If open/write/close fails, the exporter transitions to a failed state and attempts to abort resources.
- Each write operation must be awaited sequentially; two overlapping write/finish calls are not allowed.
- `abort()` is safe to call after an incomplete open or a failed operation; concrete adapters must uphold this contract.

The sink assumptions are stated explicitly so tests are meaningful. Real file adapters must verify behavior when the process is killed, the disk is full, permissions are revoked, or close fails.

### 3.2. Data types

```ts
type CsvColumn = "id" | "email";

type CsvRow = Readonly<{
  id: string;
  email: string;
}>;

type ExportReceipt = Readonly<{
  path: string;
  rowsWritten: number;
}>;

interface CsvSink {
  open(path: string): Promise<void>;
  writeLine(line: string): Promise<void>;
  close(): Promise<void>;
  abort(): Promise<void>;
}
```

`CsvSink` is a port used to focus on the exporter protocol. It does not represent a specific filesystem API. File adapters, object storage, or test fakes can implement the same contract.

## 4. Before refactoring: one object with many methods and hidden state

### 4.1. Old API

```ts
class CsvExporterBefore {
  private columns?: CsvColumn[];
  private opened = false;
  private finished = false;
  private rowsWritten = 0;

  constructor(private readonly sink: CsvSink) {}

  configure(columns: CsvColumn[]): void {
    if (this.opened) {
      throw new Error("Cannot configure after open");
    }
    if (columns.length === 0) {
      throw new Error("At least one column is required");
    }
    this.columns = [...columns];
  }

  async open(path: string): Promise<void> {
    if (!this.columns) {
      throw new Error("Configure columns first");
    }
    if (this.opened) {
      throw new Error("Exporter already opened");
    }

    await this.sink.open(path);
    await this.sink.writeLine(this.columns.join(","));
    this.opened = true;
  }

  async writeRow(row: CsvRow): Promise<void> {
    if (!this.opened || this.finished || !this.columns) {
      throw new Error("Exporter is not writable");
    }

    const line = this.columns
      .map(column => encodeCsvCell(row[column]))
      .join(",");

    await this.sink.writeLine(line);
    this.rowsWritten += 1;
  }

  async finish(): Promise<ExportReceipt> {
    if (!this.opened || this.finished) {
      throw new Error("Exporter cannot be finished");
    }

    await this.sink.close();
    this.finished = true;

    return {
      path: "unknown",
      rowsWritten: this.rowsWritten
    };
  }
}

function encodeCsvCell(value: string): string {
  return '"' + value.replaceAll('"', '""') + '"';
}
```

This example illustrates hidden states; several problems stand out:

1. Callers must know `configure → open → writeRow* → finish`.
2. Optional `columns`, `opened`, and `finished` are independent variables; the class permits multiple state combinations.
3. `finish()` returns a fake `"unknown"` path because the path was not stored properly; the contract lacks necessary data.
4. If `sink.open()` succeeds but writing the header fails, `opened` remains false with no abort; resources can leak.
5. If `writeLine()` fails, state does not transition to failed and callers may continue using the object in an indeterminate state.
6. Two async `writeRow()` calls can run concurrently; write order depends on the adapter.
7. After `finish()`, methods are blocked by runtime checks, yet the compiler still allows callers to invoke them.
8. There is no explicit `abort()` API for callers and no unified cleanup policy.

The design may work on the happy path, but **callers must know the protocol and the implementation must guard many transitions**.

### 4.2. Old caller

```ts
const exporter = new CsvExporterBefore(sink);

exporter.configure(["id", "email"]);
await exporter.open("customers.csv");
await exporter.writeRow({
  id: "C-001",
  email: "a@example.test"
});
const receipt = await exporter.finish();
```

If the caller forgets `configure`, the error only appears when `open` is called. If the caller returns early after a write error, it may forget cleanup. If another function holds a reference to the exporter and calls `finish`, the first caller may no longer know what state the object is in.

### 4.3. State and call matrix

| Current state | `configure` | `open` | `writeRow` | `finish` |
| --- | --- | --- | --- | --- |
| Unconfigured | Allowed | Error | Error | Error |
| Configured | Allowed before open | Allowed | Error | Error |
| Writing | Error | Error | Allowed sequentially | Allowed |
| Finished | Error | Error | Error | Error |
| Failed | Undefined in old API | Undefined | May be called wrongly again | May fail further |

This table shows the protocol already exists even though the API does not highlight it. When callers can see a single object at every stage, every method must check state and callers must know when it can be invoked.

## 5. How to detect implicit ordering in a project

### 5.1. Searching for clues in code

Look for the following keywords and patterns:

- `initialize`, `configure`, `connect`, `open`, `start`.
- `finish`, `commit`, `close`, `dispose`, `shutdown`.
- Boolean fields `initialized`, `configured`, `opened`, `committed`.
- Errors like `not initialized`, `must be opened`, `already closed`.
- Comments containing "before", "after", "must call", "only after".
- Constructors creating objects that cannot be used until a setup method is called.
- Test setups repeating the same method sequence.

Example search commands in a repository (Bash):

```bash
rg -n "initialize|configure|connect|open|finish|commit|close|dispose" src/
rg -n "not initialized|must be opened|already closed|call .* first" src/
rg -n "isInitialized|isConfigured|isOpen|isCommitted" src/
```

In PowerShell, you can run `rg` with similar patterns. Avoid searching dependency/vendor/generated directories if they add noise.

### 5.2. Read callers, not just implementations

A class with a clean internal state machine can still have a confusing API. Find all callers:

- Which callers invoke setup?
- Do any callers forget setup or call setup twice?
- Do any callers invoke methods in a different order?
- Do any exception or early-return paths skip cleanup?
- Are any objects shared across multiple requests/tasks?
- Do any async operations run concurrently on the same instance?
- Do any tests pass only when executed in a specific suite order?

Callers reveal **whether the protocol is being duplicated and memorized manually**.

### 5.3. Use Git history to find ordering bugs

```bash
git log --oneline --all --grep="not initialized"
git log -G "already open|already closed|must call|not writable" -- src/
git blame -L 20,90 -- src/export/csv-exporter.ts
```

History can reveal bug fixes that added guards, added flags, or reordered calls. However, do not conclude solely from commit messages; read diffs, tests, and issues to see whether **the order is a contract or a workaround for another bug**.

### 5.4. Signals from tests and production

- Tests pass in isolation but fail in the full suite due to a shared instance.
- Production logs show "not connected" or "already finished" errors.
- Resource leaks increase after an exception path.
- Two requests share a singleton and operate on the same lifecycle object.
- Event ordering changes when adding `await` or retries.
- An API has many instructional comments on call order without runtime/type guards.

These signals help narrow down candidates; you must still identify **valid state transitions and the lifecycle owner** before refactoring.

## 6. Stage-based API design (Typestate)

One way to reduce Temporal Coupling is to **represent each stage with a distinct type**. Callers receive the object for the next stage only after the previous step completes.

For example:

- Configuring columns produces `ConfiguredCsvExport`.
- Starting the export produces `WritingCsvExport`.
- Finishing and closing returns `ExportReceipt`.
- Only the writing stage exposes `writeRow` and `finish`.

This is the **typestate** idea: object state is represented in types/APIs, helping the compiler prevent some wrong-stage calls.

### 6.1. Stage-based contract

```ts
interface ConfiguredCsvExport {
  start(sink: CsvSink, path: string): Promise<WritingCsvExport>;
}

interface WritingCsvExport {
  writeRow(row: CsvRow): Promise<void>;
  finish(): Promise<ExportReceipt>;
  abort(): Promise<void>;
}

function configureCsvExport(
  columns: ReadonlyArray<CsvColumn>
): ConfiguredCsvExport {
  // Implementation follows in the next section.
  throw new Error("Implementation follows");
}
```

Callers cannot call `writeRow` on `ConfiguredCsvExport` because that method does not exist on the interface. To write, callers must wait for `start()` to return `WritingCsvExport`.

### 6.2. Implementing the typestate API

```ts
function configureCsvExport(
  columns: ReadonlyArray<CsvColumn>
): ConfiguredCsvExport {
  if (columns.length === 0) {
    throw new Error("At least one column is required");
  }

  const allowedColumns = new Set<string>(["id", "email"]);
  if (!columns.every(column => allowedColumns.has(column))) {
    throw new Error("Unsupported column");
  }

  if (new Set(columns).size !== columns.length) {
    throw new Error("Columns must be unique");
  }

  const configuredColumns = Object.freeze([...columns]);

  return {
    async start(
      sink: CsvSink,
      path: string
    ): Promise<WritingCsvExport> {
      if (!path.trim()) {
        throw new Error("Export path is required");
      }

      try {
        await sink.open(path);
        await sink.writeLine(configuredColumns.join(","));
      } catch (error) {
        try {
          await sink.abort();
        } catch {
          // Preserve original error; adapter must record cleanup failure.
        }
        throw error;
      }

      let state: "writing" | "finished" | "failed" | "aborted" = "writing";
      let busy = false;
      let rowsWritten = 0;

      function assertWritable(): void {
        if (state !== "writing") {
          throw new Error("Export is not writable");
        }
        if (busy) {
          throw new Error("Previous export operation is still running");
        }
      }

      async function abortAfterFailure(): Promise<void> {
        state = "failed";
        try {
          await sink.abort();
        } catch {
          // Do not mask the original write/close error.
        }
      }

      return {
        async writeRow(row: CsvRow): Promise<void> {
          assertWritable();

          const line = configuredColumns
            .map(column => encodeCsvCell(row[column]))
            .join(",");

          busy = true;
          try {
            await sink.writeLine(line);
            rowsWritten += 1;
          } catch (error) {
            await abortAfterFailure();
            throw error;
          } finally {
            busy = false;
          }
        },

        async finish(): Promise<ExportReceipt> {
          assertWritable();

          busy = true;
          try {
            await sink.close();
            state = "finished";

            return Object.freeze({
              path,
              rowsWritten
            });
          } catch (error) {
            await abortAfterFailure();
            throw error;
          } finally {
            busy = false;
          }
        },

        async abort(): Promise<void> {
          if (state === "finished" || state === "failed" || state === "aborted") {
            return;
          }
          if (busy) {
            throw new Error("Previous export operation is still running");
          }

          state = "aborted";
          try {
            await sink.abort();
          } catch (error) {
            state = "failed";
            throw error;
          }
        }
      };
    }
  };
}

function encodeCsvCell(value: string): string {
  return '"' + value.replaceAll('"', '""') + '"';
}
```

The new API provides several guarantees:

- Column configuration is validated **before** starting is possible.
- Only an object that started successfully exposes write methods.
- The header is written inside `start`; callers cannot forget a separate setup step.
- Writes and `finish` cannot overlap on the same writer.
- When write/close fails, state transitions to failed and attempts abort.
- Callers can proactively abort; repeated aborts after a terminal state cause no additional side effects.
- After `finish`, runtime guards reject further operations on the old writer.
- The path and actual number of rows written are preserved in the receipt.

### 6.3. Typestate does not replace all runtime guards

TypeScript checks types at compile time, yet an object can still be held through multiple aliases:

```ts
const writer = await configureCsvExport(["id"]).start(sink, "x.csv");
const sameWriter = writer;

await writer.finish();

// sameWriter still has type WritingCsvExport at compile time.
await sameWriter.writeRow({ id: "C-2", email: "b@example.test" });
```

Therefore, the example retains **runtime state guards** to block use-after-finish, I/O failures, and concurrent calls. Typestate helps prevent certain mistakes early; runtime guards protect existing references and transitions that cannot be fully expressed in types.

In languages with ownership/linear types or APIs that consume the old value, compile-time protection can be stronger. Do not claim that TypeScript interfaces automatically invalidate all aliases.

### 6.4. New caller

```ts
const configured = configureCsvExport(["id", "email"]);
const writer = await configured.start(sink, "customers.csv");

await writer.writeRow({
  id: "C-001",
  email: "a@example.test"
});

await writer.writeRow({
  id: "C-002",
  email: "b@example.test"
});

const receipt = await writer.finish();
```

A call sequence still exists, because file export genuinely has a lifecycle. However, **each stage has its own API**, and callers do not manually invoke configure/open/header in fragmented steps.

## 7. When should you use an orchestrating function instead of a multi-step API?

If a caller only wants to "export these rows into a file," it does not need to hold a writer after the function returns. You can provide a **single-step** API encapsulating the whole lifecycle:

```ts
async function exportCsv(
  sink: CsvSink,
  path: string,
  columns: ReadonlyArray<CsvColumn>,
  rows: ReadonlyArray<CsvRow>
): Promise<ExportReceipt> {
  const configured = configureCsvExport(columns);
  const writer = await configured.start(sink, path);

  try {
    for (const row of rows) {
      await writer.writeRow(row);
    }
    return await writer.finish();
  } catch (error) {
    try {
      await writer.abort();
    } catch {
      // Log cleanup error in adapter; preserve original export error.
    }
    throw error;
  }
}
```

This shape fits when **callers do not need step-by-step control**. If the loop or data source throws, `catch` calls `writer.abort()` to release the sink. If `write` already moved the writer to failed and performed a best-effort abort, the subsequent `abort` call is a no-op under the example's contract. Real adapters must log cleanup failures without masking the original error.

### 7.1. Choosing an API based on caller needs

| Need | Suitable design |
| --- | --- |
| Perform one complete operation | Single-step function/use case |
| Configure then start, caller does not intervene between stages | Factory returning a configured object |
| Stream large data row by row | Typestate writer or stream abstraction with explicit lifecycle |
| Many states and business transitions | Explicit state machine |
| Configure many optional parameters before building | Builder, provided `build` validates |
| Lexical-scope resource management | `try/finally` or runtime-appropriate resource scope |

Do not choose typestate just because it is novel. If a short function can encapsulate the entire sequence, a single-step API is usually easier to understand.

## 8. Explicit state machines when lifecycles are complex

Typestate fits relatively linear stages. If an object has many transitions, retries, pause/resume, cancellation, or recovery, model an explicit **state machine**.

For example, an export job has states:

```text
CREATED
  -> CONFIGURED
      -> RUNNING
          -> COMPLETED
          -> FAILED
          -> CANCELLED

FAILED -> RETRY_PENDING (if policy allows)
CANCELLED -> terminal
COMPLETED -> terminal
```

Not every transition is valid. For example, `COMPLETED -> RUNNING` is disallowed; `FAILED -> RETRY_PENDING` is only valid when the error is retryable and attempts remain within budget.

### 8.1. Declaring states and events

```ts
type ExportJobState =
  | "CREATED"
  | "CONFIGURED"
  | "RUNNING"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";

type ExportJobEvent =
  | { type: "CONFIGURE" }
  | { type: "START" }
  | { type: "COMPLETE" }
  | { type: "FAIL" }
  | { type: "CANCEL" };

function transition(
  state: ExportJobState,
  event: ExportJobEvent
): ExportJobState {
  const transitions: Record<
    ExportJobState,
    Partial<Record<ExportJobEvent["type"], ExportJobState>>
  > = {
    CREATED: { CONFIGURE: "CONFIGURED", CANCEL: "CANCELLED" },
    CONFIGURED: { START: "RUNNING", CANCEL: "CANCELLED" },
    RUNNING: {
      COMPLETE: "COMPLETED",
      FAIL: "FAILED",
      CANCEL: "CANCELLED"
    },
    COMPLETED: {},
    FAILED: {},
    CANCELLED: {}
  };

  const next = transitions[state][event.type];
  if (!next) {
    throw new Error(
      "Invalid transition: " + state + " -> " + event.type
    );
  }
  return next;
}
```

The transition table is a source that can be reviewed and tested. In production, state may be stored in a database or workflow engine; in that case, atomic transitions/version checks are needed so two workers do not transition concurrently from a stale snapshot.

### 8.2. When is a state machine worth using?

- Multiple success/failure/cancel/retry branches exist.
- State persists across multiple requests or processes.
- Events can arrive out of order.
- Concurrency or multiple workers process the same job.
- Audits must know which transitions occurred and why.
- Terminal states must block all subsequent operations.

For a short-lived exporter, a full state machine may be too heavy. For payment, order, or provisioning workflows, a state machine can make **contracts and transitions much clearer** than scattered boolean flags.

## 9. Testing the call-order contract

Tests should not verify only the final output. They must verify **the operation sequence**, invalid transitions, and failure behavior.

### 9.1. Fake sink recording a trace

```ts
import { describe, expect, it } from "vitest";

function createFakeSink(options?: {
  failOnWriteNumber?: number;
  failOnOpen?: boolean;
}) {
  const trace: string[] = [];
  const lines: string[] = [];
  let writeNumber = 0;

  const sink: CsvSink = {
    async open(path) {
      trace.push("open:" + path);
      if (options?.failOnOpen) {
        throw new Error("Disk open failed");
      }
    },

    async writeLine(line) {
      writeNumber += 1;
      trace.push("write:" + line);

      if (writeNumber === options?.failOnWriteNumber) {
        throw new Error("Disk write failed");
      }

      lines.push(line);
    },

    async close() {
      trace.push("close");
    },

    async abort() {
      trace.push("abort");
    }
  };

  return { sink, trace, lines };
}
```

The trace allows checking actual operation ordering, not just results. This fake does not simulate buffering, partial writes, or durability; filesystem adapters need separate tests.

### 9.2. Testing the success path

```ts
describe("configured CSV export", () => {
  it("opens, writes header, writes rows sequentially, then closes", async () => {
    const fake = createFakeSink();
    const configured = configureCsvExport(["id", "email"]);
    const writer = await configured.start(
      fake.sink,
      "customers.csv"
    );

    await writer.writeRow({
      id: "C-1",
      email: "a@example.test"
    });
    await writer.writeRow({
      id: "C-2",
      email: "b@example.test"
    });

    const receipt = await writer.finish();

    expect(fake.trace).toEqual([
      "open:customers.csv",
      'write:"id","email"',
      'write:"C-1","a@example.test"',
      'write:"C-2","b@example.test"',
      "close"
    ]);

    expect(fake.lines).toEqual([
      '"id","email"',
      '"C-1","a@example.test"',
      '"C-2","b@example.test"'
    ]);

    expect(receipt).toEqual({
      path: "customers.csv",
      rowsWritten: 2
    });
  });
});
```

The test verifies that the header is written during `start`, data follows in order, and `close` happens after the rows. If row ordering matters, sequential `await` is part of the contract.

### 9.3. Testing invalid configuration before I/O

```ts
it("rejects empty or duplicate columns before opening the sink", async () => {
  const fake = createFakeSink();

  expect(() => configureCsvExport([]))
    .toThrow("At least one column is required");

  expect(() => configureCsvExport(["id", "id"]))
    .toThrow("Columns must be unique");

  expect(fake.trace).toEqual([]);
});
```

Factory validation prevents creating an invalid configuration. Do not wait until `writeRow` to discover a bad header.

### 9.4. Testing write after finish and double finish

```ts
it("disallows writing or finishing again after completion", async () => {
  const fake = createFakeSink();
  const writer = await configureCsvExport(["id"])
    .start(fake.sink, "one.csv");

  await writer.finish();

  await expect(writer.writeRow({
    id: "C-1",
    email: "a@example.test"
  })).rejects.toThrow("Export is not writable");

  await expect(writer.finish())
    .rejects.toThrow("Export is not writable");

  expect(fake.trace).toEqual([
    "open:one.csv",
    'write:"id"',
    "close"
  ]);
});
```

Even though the type system does not invalidate old aliases, runtime guards still protect the object after a terminal transition.

### 9.5. Testing write failure aborts and transitions to failed

```ts
it("aborts when writing a row fails and disallows further writes", async () => {
  const fake = createFakeSink({ failOnWriteNumber: 2 });
  const writer = await configureCsvExport(["id"])
    .start(fake.sink, "broken.csv");

  await expect(writer.writeRow({
    id: "C-1",
    email: "a@example.test"
  })).rejects.toThrow("Disk write failed");

  expect(fake.trace).toEqual([
    "open:broken.csv",
    'write:"id"',
    'write:"C-1"',
    "abort"
  ]);

  await expect(writer.writeRow({
    id: "C-2",
    email: "b@example.test"
  })).rejects.toThrow("Export is not writable");
});
```

Do not increment `rowsWritten` when a write fails. If an adapter can write a partial row before throwing, the file may contain incomplete data; `abort` must delete/quarantine the file or mark it failed per the storage contract.

### 9.6. Testing proactive caller cancellation

```ts
it("aborts when caller stops the export and disallows further writes", async () => {
  const fake = createFakeSink();
  const writer = await configureCsvExport(["id"])
    .start(fake.sink, "cancelled.csv");

  await writer.abort();
  await writer.abort();

  expect(fake.trace).toEqual([
    "open:cancelled.csv",
    'write:"id"',
    "abort"
  ]);

  await expect(writer.writeRow({
    id: "C-1",
    email: "a@example.test"
  })).rejects.toThrow("Export is not writable");
});
```

Proactive `abort` is idempotent in the example's contract: repeated calls after already aborting cause no extra side effects. Real adapters must define whether `abort` after `close` or after an error is allowed.

### 9.7. Testing start failure cleanup

```ts
it("aborts if writing the header fails", async () => {
  const fake = createFakeSink({ failOnWriteNumber: 1 });

  await expect(
    configureCsvExport(["id"]).start(fake.sink, "header.csv")
  ).rejects.toThrow("Disk write failed");

  expect(fake.trace).toEqual([
    "open:header.csv",
    'write:"id"',
    "abort"
  ]);
});
```

```ts
it("aborts if open partially fails", async () => {
  const fake = createFakeSink({ failOnOpen: true });

  await expect(
    configureCsvExport(["id"]).start(fake.sink, "open-failed.csv")
  ).rejects.toThrow("Disk open failed");

  expect(fake.trace).toEqual([
    "open:open-failed.csv",
    "abort"
  ]);
});
```

If `open` fails, the implementation still calls `abort`; the `CsvSink.abort` contract must allow safe cleanup even when `open` only partially completed. If an adapter cannot guarantee this, explicitly define the open-failed state and how resources are released.

### 9.8. Testing that two async operations do not overlap

```ts
it("rejects a second write while the previous write is still running", async () => {
  let releaseFirstWrite: () => void = () => {};
  let firstRowStarted = false;

  const gate = new Promise<void>(resolve => {
    releaseFirstWrite = resolve;
  });

  const sink: CsvSink = {
    async open() {},
    async writeLine(line) {
      if (line.startsWith('"C-1"')) {
        firstRowStarted = true;
        await gate;
      }
    },
    async close() {},
    async abort() {}
  };

  const writer = await configureCsvExport(["id"])
    .start(sink, "sequential.csv");

  const first = writer.writeRow({
    id: "C-1",
    email: "a@example.test"
  });

  expect(firstRowStarted).toBe(true);

  await expect(writer.writeRow({
    id: "C-2",
    email: "b@example.test"
  })).rejects.toThrow("Previous export operation is still running");

  releaseFirstWrite();
  await first;
  await writer.finish();
});
```

This is a design choice of the example: the writer rejects concurrent calls to protect ordering. Another API might serialize operations in a queue instead of rejecting; in that case, queue ordering, backpressure, and partial failures need separate contracts/tests.

## 10. Distinguishing call ordering from neighboring problems

### 10.1. Temporal Coupling and Long Method

A long method may coordinate the right order, and callers do not need to remember individual steps if the whole flow is encapsulated. Conversely, an API of very short methods can still have temporal coupling if the order is implicit.

### 10.2. Temporal Coupling and Shotgun Surgery

If every caller manually calls `initialize → configure → open → close`, a protocol change may force edits across many callers — combining temporal coupling with Shotgun Surgery risk. An orchestrator/typestate API can centralize the protocol.

### 10.3. Temporal Coupling and Global State

A singleton requiring `initialize()` before any module uses it creates global temporal coupling. Bootstrap order becomes a hidden application-wide dependency. Passing configuration via constructor or composition root is usually clearer.

### 10.4. Temporal Coupling and race conditions

Two state-dependent async operations can interleave: `writeRow` and `finish` running concurrently. Without serialization/locks/state guards, the sink may close before a write finishes. This is a concurrency issue arising from lifecycle and ordering.

### 10.5. Temporal Coupling and transaction semantics

`begin → mutate → commit/rollback` is an intentional sequence. However, if callers can forget rollback or hold a transaction too long, use a transaction scope/callback so the lifecycle is managed in one place. Do not remove business ordering; **encapsulate and protect it**.

## 11. API improvement techniques

| Technique | When suitable | What to avoid |
| --- | --- | --- |
| **Constructor/factory validation** | Object needs full configuration to operate | Constructors performing long I/O or hard-to-handle errors |
| **Typestate** | Linear lifecycle, clear number of stages | Too many types for every optional combination |
| **State machine** | Multiple transitions, retries, cancellation, terminal states | Scattered booleans without a transition table |
| **Single operation/orchestrator** | Callers do not need step-by-step control | A giant function bundling unrelated responsibilities |
| **Builder** | Configuring many options before building | Builder allowing invalid configurations to build |
| **Resource scope / try-finally** | Files, sockets, transactions, locks | Cleanup only on the happy path |
| **Idempotent operation** | Retries/repeated calls may occur | Repeated calls causing duplicate side effects |
| **Command queue** | Multiple operations need serialization | Queue without backpressure/cancel/error contracts |

### 11.1. Put required configuration in the constructor/factory

If an object cannot validly exist without columns, create it via `configureCsvExport(columns)` and return only a configured object. There is no need for an unconfigured object with methods that throw on every call.

### 11.2. Use typestate for linear lifecycles

Stages can be modeled using distinct interfaces. Callers receive `WritingCsvExport` only after `start` succeeds. Useful for builders, parsers, request signing, connection setup, or stream writers.

### 11.3. Use state machines for non-linear lifecycles

If pause/resume/retry/cancel are present, use union states and an explicit transition function. State can be persisted in a database with version/compare-and-swap checks to protect concurrency.

### 11.4. Use orchestrators when callers only need the result

An `exportCsv(...)`, `processPayment(...)`, or `createInvoice(...)` can encapsulate multiple steps. Callers pass input and receive a result; the sequence is not duplicated everywhere. The orchestrator must still respect transactions and failures.

### 11.5. Use scopes for resources

For resources requiring close, place acquisition and release inside a scope. `try/finally` is a common choice; languages/runtimes with resource management syntax may provide dedicated constructs. What matters is that cleanup runs on every exit path.

### 11.6. Idempotency for repeatable operations

Not every method can be safely repeated. `finish()` in the example is terminal and a second call is rejected. A payment capture command may need an idempotency key so retries do not capture twice. Pick a clear contract: reject repeated calls, return a cached result, or be idempotent by key; do not leave behavior to implementation accidents.

## 12. Common refactoring pitfalls

### 12.1. Renaming methods while keeping implicit ordering

Renaming `open()` to `start()` does not inform callers that `configure` is required beforehand or cleanup afterwards. The API must express transitions or encapsulate the protocol.

### 12.2. Adding booleans instead of modeling states

Adding `isReady`, `isStarted`, and `isDone` creates many invalid combinations. Use a discriminated union/state machine or clear stage objects.

### 12.3. Performing async I/O in constructors

Constructors cannot `await`. If initialization needs network/DB calls, use an async static factory returning a ready object or inject an already-bootstrapped adapter. Do not create a "half-initialized" object that forces callers to remember `initialize`.

### 12.4. Fake typestate that still exposes all methods

If every type still exposes `open`, `write`, and `finish` and relies only on runtime throws, typestate gives the compiler no help. Each stage needs the right API surface; runtime guards remain necessary for aliases and casts.

### 12.5. Forgetting cleanup when a callback or data source fails

A writer may abort when `sink.write` fails, yet the caller might fail while reading the row source before the next write. A scope must manage the entire lifecycle; do not make cleanup depend on the caller remembering a final call.

### 12.6. Swallowing cleanup errors or masking the root error

If `write` fails and `abort` also fails, do not replace the initial write error with the abort error unintentionally. Keep the original error and log/attach the cleanup failure; the contract should specify this.

### 12.7. Allowing concurrent async operations without defining semantics

If the sink does not support concurrent writes, the API must serialize or reject them. If it does, define ordering, cancellation, backpressure, and error semantics. Do not let outcomes depend on random timing.

### 12.8. Overusing state machines

An object with two fixed steps may only need a factory and a single method. A 20-state machine for a pure helper increases comprehension cost. Match complexity to the actual lifecycle.

### 12.9. Testing only the happy path

Success tests will not catch write-after-close, double finish, open/header failures, abort failures, or concurrent calls. Testing invalid transitions is an essential part of the contract.

### 12.10. Trusting compile-time types as a security boundary

Typestate helps type-checked TypeScript code, but casts, JavaScript callers, and stale aliases can still make wrong calls. Runtime checks and authorization remain necessary when sensitive data/side effects are involved.

## 13. Evaluating with tests, history, and metrics

Do not use method count or state count as the sole criterion. Track evidence showing whether the protocol is clearer and ordering errors have decreased.

| Signal | What it may indicate | Limitation |
| --- | --- | --- |
| Count of `not initialized` / `already closed` errors | Callers violating lifecycle | May be under-logged or mis-mapped |
| Number of callers repeating setup calls | Protocol is scattered | Setup may be a legitimate step |
| Number of states represented by booleans | Hidden state complexity | A single boolean is not always bad |
| Number of defined/tested transitions | State machine coverage | Tests might omit side-effect checks |
| Number of error paths lacking cleanup | Resource leak risk | Requires integration/fault injection |
| Concurrent operations on the same object | Race hazard | API may intentionally support concurrency |
| Callers manually coordinating the same sequence | Shotgun Surgery if protocol changes | Callers might have different workflows |
| Repeated calls to terminal methods | Unclear idempotency contract | Retries can be valid if designed idempotently |
| Test setup time | API makes valid states hard to construct | Complex fixtures can reflect real domain complexity |
| Variety of transition errors | Clearer state contract | Do not optimize merely to reduce logged error counts |

### 13.1. Using Git history to find frequently patched protocols

```bash
git log --oneline --all --grep="not initialized"
git log -G "already open|already closed|must call|not writable" -- src/
git log -G "isOpen|isReady|isCommitted|isInitialized" -- src/
```

Read diffs to see whether bugs stemmed from **callers invoking out of order**, implementations missing error handling, or missing contracts. A commit adding a guard may be a valid improvement rather than proof of bad design.

### 13.2. Verifying every transition with a table

| From | Event | To | Valid? | Side effect |
| --- | --- | --- | --- | --- |
| Configured | Start | Writing | Yes | Open sink, write header |
| Writing | WriteRow | Writing | Yes | Append one row |
| Writing | Finish | Finished | Yes | Close sink |
| Writing | Write failure | Failed | Yes | Best-effort abort |
| Finished | WriteRow | — | No | No I/O |
| Finished | Finish | — | No | No I/O |
| Failed | WriteRow | — | No | No I/O |
| Configured | Finish | — | No | Do not open sink |

If retries or cancellation exist, add corresponding transitions and conditions. The table must reflect the **real contract**, not every imagined transition.

## 14. Refactoring workflow

```mermaid
flowchart TD
    A["Find objects with setup/lifecycle methods"] --> B["Read all callers and error branches"]
    B --> C["List states and valid order"]
    C --> D{"Must callers memorize a protocol?"}
    D -- "No" --> E["Keep API, clarify contract if needed"]
    D -- "Yes" --> F["Choose API matching caller needs"]
    F --> G{"Linear lifecycle?"}
    G -- "Yes" --> H["Factory + typestate"]
    G -- "No" --> I["Explicit state machine"]
    H --> J["Encapsulate cleanup and async errors"]
    I --> J
    J --> K["Test success, invalid transitions, failures, concurrency"]
    K --> L{"Are all transitions and side effects protected?"}
    L -- "No" --> M["Fix contract/state/ownership"]
    M --> F
    L -- "Yes" --> N["Migrate callers and remove old protocol"]
```

### Step 1 — Find objects with lifecycles

Look for setup/open/start/connect/commit/close/dispose and state flags. Inspect callers rather than refactoring from method names alone.

### Step 2 — List the current sequence

Write out the happy path, every error branch, early returns, retries, and cancellations. Identify which operations have side effects and which resources need cleanup.

### Step 3 — Document valid states and transitions

Name states using domain/technical language. Define terminal states, idempotent transitions, and forbidden transitions.

### Step 4 — Choose the right abstraction

- Constructor/factory if prior configuration is needed.
- Typestate if stages are sequential with few branches.
- State machine if there are many transitions.
- Single-step orchestrator if callers do not need lifecycle control.
- Resource scope if there is acquire/release.

### Step 5 — Move preconditions into the API

Do not expose public methods before the object is ready. Return the type/interface of the next stage; retain runtime guards for aliases, casts, and real state.

### Step 6 — Encapsulate cleanup and failures

Determine who calls abort/close, when it happens, which error is preserved if cleanup fails, whether retries are allowed, and whether the object remains usable after errors.

### Step 7 — Test transitions and side effects

Test valid order, invalid order, repeated calls, failure at each step, concurrent calls, and resource cleanup. Use fakes for unit tests and real adapters for integration tests.

### Step 8 — Migrate callers incrementally

Migrate one caller at a time, maintain compatibility contracts as needed, find all legacy references, and remove old setup APIs once no consumers remain.

### Step 9 — Re-evaluate complexity

If the new API introduces too many types/interfaces or forces callers through extra layers, re-examine it. The goal is **a clearer protocol**, not more abstractions.

## 15. Practice exercises

### Exercise A — Client initialization

A class has `initialize()`, `fetch()`, and `close()`. Some callers forget `initialize`; some fail to `close` when `fetch` errors. How would you redesign the API?

*Hint:* Check if initialization can happen via an async factory or composition root; use a scope/`try-finally` for `close`. If the client is long-lived and reconnects, a state machine may fit.

### Exercise B — Builder missing configuration

`EmailBuilder` allows calling `send()` even without a recipient or subject. Should you add two booleans `hasRecipient` and `hasSubject`?

*Hint:* Use a factory/typestate or validate in `build()` so only valid messages are created. If subject can be optional per contract, do not require it unreasonably.

### Exercise C — Transaction committed twice

A transaction object lets `commit()` be called twice; the second call returns a fake success. What should the contract be?

*Hint:* Decide whether `commit` is idempotent or terminally rejected. If a database transaction can commit only once, add a state machine/runtime guard and test double commit.

### Exercise D — Concurrent stream writes

Two callers simultaneously invoke `write()` on a stream. Should it queue or reject?

*Hint:* Follow the stream contract, ordering, backpressure, and concurrency rules. If queuing, test ordering and queue errors; if rejecting, return a clear error and test overlap.

### Exercise E — Failure between open and header

`open()` succeeds, but writing the header fails. How should resources be handled?

*Hint:* Best-effort abort/close per the sink contract, preserve the original error, log cleanup failure. Test the exact trace and terminal state.

### Exercise F — Does typestate prevent every mistake?

A finished writer still has an old reference typed as `WritingCsvExport`. Why does the compiler still allow calling `writeRow`?

*Hint:* Aliases retain the old type; TypeScript does not consume object references. Runtime guards are still needed, or stronger ownership/linear type models where supported by the language.

### Exercise G — Single-step API or state machine?

A file upload function always performs open → stream → close without caller intervention. Should it expose three methods?

*Hint:* A single-step use case/orchestrator is usually simpler, with internal cleanup. Only expose lifecycle steps if callers truly need streaming/step-by-step control.

### Exercise H — Workers and persisted state

Two workers both read a `RUNNING` job; one finishes while the other retries. Is an in-memory state machine sufficient?

*Hint:* No. You need atomic transitions/version checks or locks in storage/workflow engine, plus idempotency and concurrency tests.

### Exercise I — "Not initialized" errors only in production

Tests call `initialize` in `beforeEach`, while another production code path omits it. What does this evidence tell you?

*Hint:* Test setup is masking the protocol. Find real callers, move initialization to a factory/composition root or typestate, and add tests for each entry point.

### Exercise J — Boolean state explosion

An object has `isOpen`, `isConfigured`, `isClosed`, and `hasFailed`. How many combinations can it represent and how do you reduce them?

*Hint:* Four booleans yield 16 combinations, many of them nonsensical. Use a discriminated union/state machine or stage-based objects so only valid states are representable.

### Exercise K — Close fails and retry

`finish()` calls `close`, and `close` fails. Should calling `finish` again be allowed?

*Hint:* Depends on the resource contract. Some adapters allow retrying close, others do not. Define a `FAILED`/close-pending state and test it; do not assume the object is still `WRITING`.

### Exercise L — Calling finish inside finally

A caller writes `try { write } finally { finish }`. If `write` fails, `finish` might close the file as completed and produce partial output. What should be used instead?

*Hint:* Distinguish successful `finish` from failure `abort`; use a scope that selects the terminal action based on outcome. Do not reuse the same cleanup method for both completion and cancellation if their semantics differ.

### Temporal Coupling review sheet

```text
Object/API:                 CsvExporter
Order caller must remember: configure -> open -> write* -> finish
Current states:             Configured, Writing, Finished, Failed
Methods valid only when:    writeRow/finish in Writing
Out-of-order errors:        Not configured, Not writable, Already finished
Side effects:               Open sink, write header/rows, close/abort
Async risks:                Concurrent write/finish, partial write failures
New API:                    configure -> ConfiguredExport.start -> Writer
Compile-time guard:         Only WritingExport exposes writeRow/finish
Runtime guard:              Terminal state, busy flag, failed state
Cleanup owner:              Writer/start scope, best-effort abort
Tests:                      Success trace, invalid order, failure, overlap
Do not do:                  Do not add separate booleans for every step
Success criteria:           Clear protocol, callers do not manage hidden order
```

## Key takeaways

**Detect objects that must be called in an implicit order to work correctly by examining callers, states, lifecycle methods, and error branches.** An ordered protocol can be completely valid, but it should not force callers to memorize hidden steps like `configure → open → write → finish`. Represent stages with **typestate** when the lifecycle is linear, use a **state machine** when there are many transitions, or encapsulate the entire process in a **single use case/scope** when callers do not need step-by-step control. Protect both compile time and runtime, especially for aliases, async calls, I/O errors, cleanup, and concurrent calls. Test the happy path, invalid transitions, repeated calls, mid-way failures, and side-effect ordering. A good result is **a clear protocol, properly managed resources, and callers unable to accidentally use an object in the wrong stage**.
