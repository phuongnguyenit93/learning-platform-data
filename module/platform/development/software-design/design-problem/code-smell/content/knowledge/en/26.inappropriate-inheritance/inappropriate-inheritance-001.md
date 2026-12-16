# Identifying Subclasses That Do Not Use or Refuse Inherited Behavior (Refused Bequest)

A document management application has a parent class **MutableDocumentStore** with three capabilities: reading, writing, and removing documents. The team implements **AuditArchiveStore** to let users view archived records while strictly forbidding modifications. Wanting to reuse the system's read method, the new class **extends MutableDocumentStore** and overrides **write()** and **remove()** to throw **READ_ONLY_ARCHIVE**. TypeScript still allows passing AuditArchiveStore everywhere MutableDocumentStore is expected. An autosave draft job, trusting that the object it receives supports writing, unexpectedly fails at runtime.

This is a classic case of **Refused Bequest**, a manifestation of **Inappropriate Inheritance**. A subclass receives a set of behaviors or responsibilities from its parent class but **does not need, cannot perform, or has to disable part of them**. The inheritance relationship then falsely asserts a critical guarantee: **"Every instance of the subclass can be used as the parent class under the contract the parent class publishes."**

In the **Inappropriate Inheritance** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, we practice identifying code smells using context, tests, and evidence of change cost; from there, we choose an appropriate refactoring instead of deleting every **extends** relationship. This lesson focuses on distinguishing **not using** from **refusing** inherited behavior, verifying substitutability, and choosing **splitting capabilities, switching to composition, narrowing the hierarchy, or keeping inheritance when the contract still holds**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **Refused Bequest** and distinguish it from a subclass **incidentally not calling** a method in a specific use case.
2. Identify subclasses that must **throw**, **no-op**, return fake values, set disabling flags, or call **super** in unusual ways to avoid inappropriate behavior.
3. Analyze inheritance contracts using the **Liskov Substitution Principle (LSP)**, preconditions/postconditions, state, and caller-observable behavior.
4. Refactor the TypeScript example from **AuditArchiveStore extends MutableDocumentStore** to the **DocumentReader**, **DocumentWriter**, and **EditableDocumentStore** contracts.
5. Choose among **Replace Inheritance with Delegation/Composition**, **Extract Superclass**, **Extract Interface**, **Push Down Method/Field**, and capability-based organization.
6. Write unit/contract tests to verify substitutability, valid errors, legacy data, and compatibility when changing APIs.
7. Distinguish legitimate inheritance from **over-extension**, **valid specialization subclasses**, and invariants that must be enforced at the database or another boundary.

## 2. What Does the "Bequest" in Inheritance Actually Include?

A subclass does not merely inherit reusable code. It also inherits **a usage expectation**. If an API accepts an object of type **MutableDocumentStore**, callers are entitled to rely on every capability promised by that type's contract.

The inherited bequest may include:

- **Public methods:** operations callers can perform.
- **Protected members:** state, helpers, and extension points subclasses are allowed to use.
- **Parent invariants:** conditions that must always hold true when a method finishes.
- **Preconditions and postconditions:** accepted inputs and guaranteed outputs or side effects.
- **Lifecycle protocols:** call ordering, error policies, retryability, or published thread-safety guarantees.
- **Substitutability via the parent type:** places expecting the base class can accept the subclass without special-case branching.

**Refused Bequest** occurs when the subclass conceptually **rejects part of that bequest**. For example, it must override an operation to **throw UnsupportedOperation**, forbid previously valid inputs, turn a method into a no-op, or inherit many APIs completely outside its role.

### 2.1. Two Groups of Signs Are Not the Same

| Group | Sign | Concern Level |
| --- | --- | --- |
| **Refusing behavior** | Overriding a method promised to work so that it always throws or silently ignores calls | Usually strong evidence of contract incompatibility |
| **Not using behavior** | Subclass does not need a large group of public/protected methods or fields | A signal worth inspecting; does not by itself prove an LSP violation |
| **Hiding behavior** | Using overrides, type checks, flags, or casts so callers cannot touch a capability | Can make the hierarchy complex and fragile |
| **Changing semantics** | Method still runs but breaks postconditions, returns inverted results, or alters side-effect ordering | Can violate the contract even without throwing |
| **Implementation coupling** | Subclass mutates protected state or overrides hooks to bypass parent logic | Fragile whenever the base class changes |

Do not count "methods the subclass has not called" and immediately conclude there is a smell. A subtype can **honor the full contract**, even if one business flow does not exercise every API method. The crucial evidence is **whether the behavior is appropriate and validly usable**, not per-method code coverage.

### 2.2. Refused Bequest Does Not Only Happen in OOP Classes

An overly broad interface forcing implementers to return **UNSUPPORTED**, an adapter forced to provide unimplementable methods, or a framework base class forcing every plugin to override dozens of hooks can all exhibit the same problem. The smell's name is tied to inheritance, but the deeper root cause is **a contract bundling too many capabilities that do not coexist across every variant**.

## 3. Mental Model: A Subtype Is a Promise

When you write:

~~~ts
class Child extends Parent {
  // ...
}
~~~

you are declaring a relationship of **type and behavior**. Wherever Parent's contract is relied upon, Child must preserve Parent's guarantees or strengthen them in a way that **does not surprise valid clients**.

This is the core intuition of the **Liskov Substitution Principle**: a child object can substitute for a parent object without **breaking correctness properties deduced from the parent's contract**.

### 3.1. Preconditions, Postconditions, and Invariants

One way to view the contract is:

| Contract Component | Example in a Writable Document Store | What Can a Subclass Do Wrong? |
| --- | --- | --- |
| **Precondition** | Can write a document with a valid ID and body | Secretly add a condition "not an archive record" when the caller was never informed |
| **Postcondition** | After a successful write, the next sequential read sees the written version | Return success without writing anything |
| **Invariant** | Stored documents never have an empty ID and do not expose mutable references | Subclass writes state that violates parent rules |
| **Error contract** | Invalid inputs or storage failures have clear error types | Throw **UNSUPPORTED** for every valid write even though the parent promised support |
| **History/temporal constraint** | After a valid remove operation, the next read no longer finds the document | Subclass skips deletion or keeps the old record without saying so |

In systems with concurrent updates, the condition "reads see the just-written version" must be scoped by the contract's **consistency model**. This lesson's example assumes an in-memory store with sequential operations to illustrate LSP; do not impose strong read-after-write obligations onto every distributed system.

### 3.2. Not Every Method Override Is Wrong

A **PdfReportFormatter** and a **CsvReportFormatter** can override **format()** differently, provided both fulfill the output formatting contract of the parent type. One implementation might optimize caching or use a different storage structure without callers needing to know.

LSP does not mean "byte output must match the parent class" or "a subclass cannot have additional behavior." It requires **substitutability with respect to published semantics and guarantees**, not identical algorithms.

## 4. Signals You Can Spot Immediately in Code

### 4.1. Overriding a Method Only to Refuse It

~~~ts
// Method snippet from a subclass: this code is not a complete class.
override async write(_document: DocumentRecord): Promise<void> {
  throw new Error("READ_ONLY_ARCHIVE");
}
~~~

This is a **method excerpt**; the full definitions of **MutableDocumentStore** and **AuditArchiveStore** appear in Section 6. The name **ReadOnly** describes a capability opposite to **Mutable**. If the parent class guarantees writing valid documents, this is a strong signal that the subtype relationship is **incorrect**.

### 4.2. No-Op Overrides That Cause Wrong Results Silently

~~~ts
// Method excerpt, not a complete class or recommended code.
// If remove() promises to delete the document, a no-op violates the postcondition.
override async remove(_id: string): Promise<void> {
  return;
}
~~~

A no-op can be more dangerous than throwing: the caller receives a resolved Promise and believes the data was deleted. However, **a no-op is not always wrong**. If the contract specifies **remove(id)** is idempotent and the document does not exist, a no-op is valid; it is suspicious only when **intentionally failing to fulfill a promised postcondition**.

### 4.3. Type Checks to Avoid a Specific Subtype

~~~ts
async function saveIfAllowed(
  store: MutableDocumentStore,
  document: DocumentRecord
): Promise<void> {
  if (store instanceof AuditArchiveStore) {
    throw new Error("CANNOT_SAVE_TO_ARCHIVE");
  }
  await store.write(document);
}
~~~

When callers must know a **subclass name to avoid calling the base class API**, that signals the subtype relationship promises too much. Scattering **instanceof** branches across callers does not fix the model; it spreads knowledge of exceptions and increases change cost.

### 4.4. Inheriting Only to Reuse a Helper

~~~ts
class LegacyJobBase {
  protected normalizeId(id: string): string {
    return id.trim().toUpperCase();
  }

  async schedule(): Promise<void> {
    // Scheduler logic using a database or queue.
  }

  async cancel(): Promise<void> {
    // Job cancellation logic.
  }
}

class PreviewOnlyJob extends LegacyJobBase {
  preview(rawId: string): string {
    return this.normalizeId(rawId);
  }
}
~~~

If **PreviewOnlyJob** is not a job that can be scheduled or canceled, and only wants to reuse **normalizeId()**, inheritance may misrepresent its capabilities. Extracting a **pure function** or using a **collaborator** is clearer. Verify the real contract first: if PreviewOnlyJob truly is a job that merely rarely uses scheduling in one scenario, do not conclude a smell from the snippet alone.

## 5. Running Scenario: A Read-Only Archive Inheriting From a Mutable Store

A document management system has two source types:

1. **Working store:** staff can read, overwrite, and remove documents according to permissions.
2. **Audit archive:** authorized users can only read historical documents; documents must not be modified through this API.

The two sources **share read capability**, but **do not share write and remove capabilities**. A parent class named **MutableDocumentStore** describes the **read + write + remove** capability set. Forcing the audit archive to be its subclass is a choice that must be tested.

To avoid ambiguity in the example, assume the contract:

- **DocumentRecord** consists of a non-empty ID and a string body.
- **write(record)** is an upsert operation on a mutable store; for valid input, once the call completes successfully, the next sequential read returns the new version.
- **remove(id)** removes the record if present; removing a non-existent ID is also considered a valid completion.
- **read(id)** returns a value copy or **null**.
- All in-memory examples omit real authorization, real auditing, persistence, or database concurrent-write protection.

This is a lesson contract, **not a universal guarantee of every repository**. In real products, determine consistency, user permissions, transactions, and audit requirements.

## 6. Before Refactoring: Parent Type Promises Capabilities the Subclass Refuses

### 6.1. Parent Class and a Read-Only Implementation

~~~ts
type DocumentRecord = Readonly<{
  id: string;
  body: string;
}>;

abstract class MutableDocumentStore {
  abstract read(id: string): Promise<DocumentRecord | null>;
  abstract write(document: DocumentRecord): Promise<void>;
  abstract remove(id: string): Promise<void>;
}

class AuditArchiveStore extends MutableDocumentStore {
  constructor(
    private readonly archive: ReadonlyMap<string, DocumentRecord>
  ) {
    super();
  }

  override async read(id: string): Promise<DocumentRecord | null> {
    const record = this.archive.get(id);
    return record ? { ...record } : null;
  }

  override async write(_document: DocumentRecord): Promise<void> {
    throw new Error("READ_ONLY_ARCHIVE");
  }

  override async remove(_id: string): Promise<void> {
    throw new Error("READ_ONLY_ARCHIVE");
  }
}
~~~

The **AuditArchiveStore** class does its job of **reading the archive** properly. Yet the parent type forces it to advertise **write/remove** as capabilities of a mutable store. It must throw for every valid write, regardless of ID or content.

**What is wrong is not protecting the archive from writes.** That is a valid invariant. What is wrong is **modeling a read-only source as a writable source**, causing clients to rely on an inappropriate promise.

### 6.2. A Valid Parent-Typed Client Fails at Runtime

~~~ts
class AutosaveDraft {
  constructor(private readonly store: MutableDocumentStore) {}

  async save(id: string, body: string): Promise<void> {
    await this.store.write({ id, body });
  }
}

const archivedRecords = new Map<string, DocumentRecord>([
  ["DOC-1", { id: "DOC-1", body: "Audit record" }]
]);

const archive = new AuditArchiveStore(archivedRecords);
const autosave = new AutosaveDraft(archive); // Accepted by TypeScript.

// This throws READ_ONLY_ARCHIVE even though AutosaveDraft uses the exact
// write() capability advertised by MutableDocumentStore.
await autosave.save("DOC-2", "New draft");
~~~

This snippet **intentionally fails** to illustrate the problem. If run as a standalone test, catch the rejection rather than leaving an unhandled Promise rejection.

### 6.3. Signals at Call Sites

If every site receiving **MutableDocumentStore** must add a conditional:

~~~ts
if (store instanceof AuditArchiveStore) {
  // Skip autosave or switch to another store.
} else {
  await store.write({ id: "DOC-2", body: "Draft" });
}
~~~

then the parent type no longer provides useful substitutability. Consumers are forced to know **a list of special-case subtypes** instead of depending on a clearly contracted capability.

## 7. Proving the Issue With a Contract Test Before Fixing

Do not rely solely on noticing that code **throws**. State **MutableDocumentStore's promise** and test implementations against that promise.

~~~ts
import assert from "node:assert/strict";

async function assertWriteContract(
  store: MutableDocumentStore
): Promise<void> {
  const document: DocumentRecord = {
    id: "DOC-TEST",
    body: "New content"
  };

  await store.write(document);
  assert.deepEqual(await store.read(document.id), document);
}
~~~

This is a test **for an empty store or isolated fixture**, not shared with production data. An implementation that truly supports writing must satisfy the defined contract. In the Archive case:

~~~ts
await assert.rejects(
  () => assertWriteContract(
    new AuditArchiveStore(new Map<string, DocumentRecord>())
  ),
  /READ_ONLY_ARCHIVE/
);
~~~

This assertion **characterizes the subtype's broken behavior relative to the parent contract**. It is not the desired expectation for every implementation. After refactoring, we will no longer attempt to run the write contract on the archive, because **the archive never advertises write capability in the first place**.

### 7.1. Why Does Type-Checking Still Pass?

TypeScript checks **method structure and type signatures**; it cannot prove all preconditions and postconditions of a call. A method declared as **Promise<void>** that always throws still conforms to that signature in the type system. Enforcing behavioral contracts belongs to design and tests.

Note: TypeScript has specific rules for **private/protected**, variance, and structural typing. Therefore, do not reduce LSP to "if TypeScript allows assignment, it must be valid"; conversely, not every subtype bug can be caught by the compiler.

### 7.2. Distinguishing Valid Errors From Refusing a Capability

If **write()** can fail due to insufficient actor permissions, invalid data, exhausted storage, or version conflicts **under the published contract**, a subclass throwing under those conditions **does not automatically violate LSP**. Here, however, **AuditArchiveStore** cannot write **any valid record** because it is read-only by nature. Forcing it to carry a mutable type is a stronger signal than the exception itself.

## 8. Identifying the Real Shared Capability Instead of an Overly Broad Parent Class

Both store types can read documents. They do not share write/remove permissions. We can split the contract by **capability**:

~~~ts
interface DocumentReader {
  read(id: string): Promise<DocumentRecord | null>;
}

interface DocumentWriter {
  write(document: DocumentRecord): Promise<void>;
}

interface DocumentRemover {
  remove(id: string): Promise<void>;
}

interface EditableDocumentStore
  extends DocumentReader, DocumentWriter, DocumentRemover {}
~~~

Interface names and sizes should reflect how consumers **actually consume them**:

- An audit screen only needs **DocumentReader**.
- A draft-saving task may only need **DocumentWriter**.
- A full editing feature may need **EditableDocumentStore**.
- Audit sources are not forced to implement methods they do not support.

This applies the **Interface Segregation Principle (ISP)**: clients do not depend on methods they do not need, and implementations do not declare capabilities they cannot validly fulfill.

### 8.1. Do Not Split Interfaces Into One-Method Pieces Reflexively

Splitting into three interfaces here is justified because the system has **capabilities that exist independently**. If all clients and all implementations always need a cohesive group of operations together, splitting into dozens of single-method interfaces can cause **Speculative Generality**. Base the split on **real variants and use cases**, not a slogan that "smaller interfaces are always better."

### 8.2. A Capability Is a Contract, Not Just a Label

**DocumentWriter** must clearly specify **write** semantics: create, overwrite, or upsert; when it resolves, when it rejects; what happens with retries and contention. An interface that merely declares method names without a behavioral contract can still mislead at runtime.

## 9. After Refactoring: Archive Only Advertises Read Behavior

### 9.1. Reader for the Archive

~~~ts
class AuditArchiveReader implements DocumentReader {
  private readonly records: ReadonlyMap<string, DocumentRecord>;

  constructor(source: ReadonlyMap<string, DocumentRecord>) {
    this.records = new Map<string, DocumentRecord>(
      Array.from(
        source,
        ([id, document]): [string, DocumentRecord] =>
          [id, { ...document }]
      )
    );
  }

  async read(id: string): Promise<DocumentRecord | null> {
    const document = this.records.get(id);
    return document ? { ...document } : null;
  }
}
~~~

This implementation **has no write/remove**. It copies data on construction and on return, so callers cannot mutate the reader's stored records by mutating a returned reference. Since **DocumentRecord** contains only primitive strings, shallow copying is sufficient in the example; for nested data, use an immutable model or appropriate copying.

**ReadonlyMap** in TypeScript restricts the API at the type level; it does not mean the real underlying data cannot change at runtime. Copying in the constructor illustrates internal ownership, not durable audit storage. Write permissions on a database or file system must be enforced at the infrastructure layer.

### 9.2. Store That Allows Editing

~~~ts
function assertValidDocument(document: DocumentRecord): void {
  if (
    typeof document.id !== "string" ||
    !/^[A-Z0-9-]{1,32}$/.test(document.id) ||
    typeof document.body !== "string"
  ) {
    throw new Error("INVALID_DOCUMENT");
  }
}

class InMemoryEditableDocumentStore implements EditableDocumentStore {
  private readonly documents = new Map<string, DocumentRecord>();

  async read(id: string): Promise<DocumentRecord | null> {
    const found = this.documents.get(id);
    return found ? { ...found } : null;
  }

  async write(document: DocumentRecord): Promise<void> {
    assertValidDocument(document);
    this.documents.set(document.id, { ...document });
  }

  async remove(id: string): Promise<void> {
    this.documents.delete(id);
  }
}
~~~

The **EditableDocumentStore** contract is fully implemented. A read-only task does not need to know whether the implementation can write; a write task cannot accidentally receive an archive through the same type.

### 9.3. Clients Receive Exactly the Capability They Actually Need

~~~ts
class DocumentViewer {
  constructor(private readonly reader: DocumentReader) {}

  async view(id: string): Promise<DocumentRecord | null> {
    return this.reader.read(id);
  }
}

class DocumentSaver {
  constructor(private readonly writer: DocumentWriter) {}

  async save(id: string, body: string): Promise<void> {
    await this.writer.write({ id, body });
  }
}

const archiveReader: DocumentReader = new AuditArchiveReader(
  new Map([["DOC-1", { id: "DOC-1", body: "Finalized record" }]])
);

const editableStore = new InMemoryEditableDocumentStore();

const viewer = new DocumentViewer(archiveReader);
const saver = new DocumentSaver(editableStore);

await saver.save("DOC-2", "Draft");
const draft = await new DocumentViewer(editableStore).view("DOC-2");
const archived = await viewer.view("DOC-1");
~~~

**DocumentViewer** collaborates through the read capability; **DocumentSaver** collaborates through the write capability. Neither class has to check **instanceof AuditArchiveStore**. Attempting to pass **DocumentReader** where **DocumentWriter** is required is rejected by TypeScript because the read contract has no **write** method; that prevents a class of errors at compile time.

### 9.4. What the New Design Solves, and What It Does Not

The new design clarifies **capabilities and responsibilities**. It **does not by itself solve**:

- Authenticating which user is permitted to call DocumentSaver.
- Whether concurrent writes to the same ID across processes need transactions or versioning.
- Immutable audit persistence at the file/database layer or tamper resistance for history.
- Recovery when network or persistence fails.
- Archive versioning policies and retention periods.

Those concerns belong to other boundaries and require appropriate tests. Do not use **capability typing** alone to claim the entire system is safe.

## 10. Tests After Refactoring: Contracts Selected by Capability

### 10.1. Contract Test for Write Capability

~~~ts
async function assertEditableContract(
  makeStore: () => EditableDocumentStore
): Promise<void> {
  const store = makeStore();
  const first: DocumentRecord = { id: "DOC-1", body: "One" };
  const replacement: DocumentRecord = { id: "DOC-1", body: "Two" };

  await store.write(first);
  assert.deepEqual(await store.read("DOC-1"), first);

  await store.write(replacement);
  assert.deepEqual(await store.read("DOC-1"), replacement);

  await store.remove("DOC-1");
  assert.equal(await store.read("DOC-1"), null);
}

await assertEditableContract(
  () => new InMemoryEditableDocumentStore()
);
~~~

This is a **contract test for implementations promising write/remove support**, run on an isolated fixture. Do not put **AuditArchiveReader** into the list of EditableDocumentStore implementations. With a real database, also test rollback, concurrency, and deletion across valid states.

### 10.2. Contract Test for Read Capability

~~~ts
const sample: DocumentRecord = { id: "DOC-1", body: "Record" };
const archiveForTest = new AuditArchiveReader(
  new Map([["DOC-1", sample]])
);

assert.deepEqual(await archiveForTest.read("DOC-1"), sample);
assert.equal(await archiveForTest.read("DOC-NOT-FOUND"), null);

const readCopy = await archiveForTest.read("DOC-1");
assert.notEqual(readCopy, sample);
~~~

Reader tests only require behaviors that **the reader actually publishes**. If an adapter reads from a search index with synchronization lag, document that in the contract; tests should not assume read-after-write if the source only provides eventual consistency.

### 10.3. Tests From the Consumer Side

~~~ts
const writePort: DocumentWriter = new InMemoryEditableDocumentStore();
const readPort: DocumentReader = archiveForTest;

await new DocumentSaver(writePort).save("DOC-3", "Data");
assert.deepEqual(
  await new DocumentViewer(readPort).view("DOC-1"),
  sample
);
~~~

What matters is not the number of classes, but that consumers **do not need to know the subtype to adjust their behavior**. A read-only component can accept multiple reader implementations; a save component has a clear contract and cannot mistakenly receive a read-only source.

## 11. Using Composition When a Subclass Only Wants to Reuse Part of the Code

In many cases, a subclass inherits solely to reuse a **validate**, **normalize**, **format**, or **retry** helper, accidentally inheriting unrelated lifecycle methods. Instead of **extends**, you can use:

- A **pure function** if the helper carries no state.
- A **value object** owning a transformation with invariants.
- An injected **collaborator** if it has its own policy or resources.
- A **decorator** if you want to add behavior around a meaningful interface.

### 11.1. Example: Extracting the ID Helper From JobBase

~~~ts
function normalizeJobId(raw: string): string {
  const normalized = raw.trim().toUpperCase();
  if (!/^[A-Z0-9-]+$/.test(normalized)) {
    throw new Error("INVALID_JOB_ID");
  }
  return normalized;
}

class PreviewJob {
  previewId(raw: string): string {
    return normalizeJobId(raw);
  }
}

class ScheduledJob {
  constructor(private readonly scheduler: JobScheduler) {}

  async schedule(rawId: string): Promise<void> {
    await this.scheduler.enqueue(normalizeJobId(rawId));
  }
}

interface JobScheduler {
  enqueue(id: string): Promise<void>;
}
~~~

In this version, **PreviewJob does not mistakenly inherit schedule/cancel capabilities**. The classes share only the normalization rule that is genuinely common. If two job types have different ID policies, do not merge helpers for DRY just because the code looks identical today.

### 11.2. Composition Can Still Be Overused

A **DocumentManager** class that injects five collaborators yet forwards every method without a real boundary becomes a **Middle Man**. Composition is an **organization mechanism**; it does not guarantee sound responsibilities. Check whether the remaining class has a real contract and reason to change.

### 11.3. Prefer Capability Over Concrete Type

Instead of a constructor taking a large class and hoping it only calls two methods, accept a **small interface expressing current needs**. This also lets unit tests mock only relevant behavior instead of stubbing meaningless methods.

## 12. Extract Interface and Extract Superclass Are Not Identical

**Extract Interface** publishes a contract supported by multiple implementations, usually without concrete code or state. **Extract Superclass** creates a new parent class for shared parts that can genuinely **reuse code and invariants**. The two techniques solve different problems.

| Question | Extract Interface | Extract Superclass |
| --- | --- | --- |
| Need to publish the same capability to consumers? | Suitable | Possible, but easily couples to implementation |
| Need to share stateful algorithms/invariants? | Interfaces do not do that | Reasonable if every subtype honors the contract |
| Entity types lack a strong is-a relationship? | Often convenient | Easily creates wrong inheritance |
| Multiple implementations from different sources/infrastructure? | Suitable for adapters/ports | Inheriting concrete infrastructure is hard to change |
| Subclass has to drop several methods? | Should split capabilities | Check whether the superclass bundled too broadly |

In the audit archive example, **DocumentReader** is the natural shared interface. There is no need to build **BaseDocumentStore** just to hold a single read method with no reusable logic, unless there is genuinely a shared algorithm and shared invariants.

### 12.1. Why Not Just Push Write/Remove Down to a Subclass?

If **MutableDocumentStore** is already the parent of several read-only sources, you can introduce **DocumentReader** as a common superinterface and **push write/remove down to an editable branch**. This is equivalent to restructuring the hierarchy by capability. The decisive point is that **the type received by consumers no longer promises nonexistent capabilities**.

### 12.2. Avoid Inheritance Just to Reuse a Constructor

If two adapters both need a **logger**, **clock**, or similar connection config, a stateful superclass can couple their structure and lifecycles. Inject the shared collaborators instead; use a base class only when there is **a genuine abstraction and genuinely shared behavior**.

## 13. When Is Inheritance Still a Good Choice?

Not every **extends** relationship deserves deletion. Inheritance can be appropriate when:

1. The subclass **truly is a kind of** the base in business terms, not merely sharing a few fields.
2. All public methods of the base **make sense and are valid** for every subtype.
3. Overrides preserve the base's preconditions/postconditions, invariants, and error contract.
4. The base carries **stable shared rules**, and subclasses replace only well-designed extension points.
5. Clients can use subtypes without **checking for special subtypes**.
6. Dependency direction and coupling to protected state remain controlled.

### 13.1. A Template Method With a Valid Contract

~~~ts
type Report = Readonly<{ title: string; lines: readonly string[] }>;

abstract class ReportFormatter {
  format(report: Report): string {
    if (!report.title.trim()) throw new Error("INVALID_TITLE");
    return this.formatBody(report);
  }

  protected abstract formatBody(report: Report): string;
}

class PlainTextReportFormatter extends ReportFormatter {
  protected override formatBody(report: Report): string {
    return [report.title, ...report.lines].join("\n");
  }
}

class CsvReportFormatter extends ReportFormatter {
  protected override formatBody(report: Report): string {
    const rows = [report.title, ...report.lines];
    return rows
      .map(row => '"' + row.replace(/"/g, '""') + '"')
      .join("\n");
  }
}
~~~

This is a minimal example of **Template Method**. Both subclasses implement **format(report)**, share title validation, and return a string in their respective formats. Neither subclass is forced to refuse formatting. In practice, CSV rules, encoding, and CSV injection prevention must be defined by the output contract; the snippet only illustrates the inheritance boundary.

### 13.2. Overrides Returning Different Outputs Can Still Be Right

**PlainTextReportFormatter** and **CsvReportFormatter** return different content because that is the purpose of the subtypes. Here the base contract **does not promise the same format**, but promises formatted report text from valid input. If a caller specifically requires CSV, depend on that specific capability/format rather than assuming every formatter returns CSV.

### 13.3. Inheritance in a Framework With Explicit Extension Points

A framework with an **onRequest()** abstract hook that is documented and contract-tested can be valid inheritance. A subclass not using every optional hook is not necessarily a smell. Check which hooks are **mandatory**, which have default no-ops designed not to break postconditions, and what guarantees the framework makes on upgrades.

## 14. Not Every Exception or No-Op Is Refused Bequest

When analyzing an override, inspect the **original contract**, not just the syntax.

| Situation | Likely Refused Bequest? | Reason |
| --- | --- | --- |
| Parent promises writing any valid document; subclass always throws **UNSUPPORTED** | **Yes, strongly** | Subclass refuses a promised capability |
| Parent permits denial when actor lacks permission; subclass reports **FORBIDDEN** per policy | Not necessarily | Error matches the security contract |
| **remove(id)** on a non-existent ID returns success | Not necessarily | May be defined idempotent delete |
| Subclass overrides a method to produce CSV instead of other text, still honoring format contract | No | Different implementation while preserving guarantees |
| Base method is an optional hook whose default no-op is published | Not necessarily | No-op may be the hook's semantics |
| Subclass must override ten methods as no-ops because its task lacks those phases | **Suspicious** | Hierarchy may be overly broad or misclassified |
| Subclass inherits a method not called in this use case, yet it works validly | Insufficient evidence | No contract refusal |

If the base contract **explicitly** permits **READ_ONLY** as a state and requires all clients to handle **UnsupportedOperation** as a valid outcome, a read-only subtype might **not technically violate the contract**. Still, that API can be overly broad and force clients to handle nonexistent capabilities. In such cases **ISP/capability design** may be better, though you should not label it a "definite LSP violation" without reading the contract.

## 15. Design Smells That Often Accompany Refused Bequest

### 15.1. Flags Disabling Base Behavior

~~~ts
abstract class BaseProcess {
  constructor(protected readonly canRetry: boolean) {}

  async retry(): Promise<void> {
    if (!this.canRetry) throw new Error("RETRY_NOT_SUPPORTED");
  }
}
~~~

A flag can be reasonable if it is **a documented state**. But if every read-only subclass must pass false, every batch subclass must pass true, and clients constantly check the flag before calling, the base may be bundling independent capabilities that should be separated.

### 15.2. Subclasses Modifying Protected State to Disable Base Logic

If **ReadOnlyArchiveStore** inherits **protected dirtyFlag**, **protected commandQueue**, and must continually clear the queue to prevent writes, it is tightly coupled to the parent's implementation. Every time the base changes its storage mechanism, the subclass risks breaking. This intersects with **Inappropriate Intimacy**, not just an API issue.

### 15.3. Hiding Methods With Casts and instanceof Checks

Code like **(store as EditableDocumentStore).write(...)** does not turn a reader into a writer. If the system relies on casts, **instanceof**, and comments saying "do not call this on subclass X," the types fail to reflect actual capabilities and the boundaries need revision.

### 15.4. Overriding Too Many Methods to "Do Nothing"

A **CsvPreviewExporter** inheriting **FullPublishingWorkflow** and overriding **publish**, **rollback**, and **schedule** as no-ops usually indicates it is not a full publishing workflow. You can separate the **preview renderer** from the **publishing use case**, keeping shared formatting only if they genuinely share policy.

## 16. Step-by-Step Refactoring Process

### Step 1. State the Refused Behavior With a Concrete Scenario

For example: "Autosave receives AuditArchiveStore as MutableDocumentStore, calls valid write(), and receives READ_ONLY_ARCHIVE." This shows **which client expectation** is broken, rather than just saying "an override throws."

### Step 2. Write Down the Parent Type's Contract

List operations, valid inputs, postconditions, errors, and allowed states. Check whether they are stated in interfaces, docs, tests, or only assumed. If the contract is ambiguous, verify with the domain owner first.

### Step 3. Map Subclasses and Callers

Find which subtypes refuse methods, which only need a subset, which callers accept the base class, where **instanceof/type guards** are used, where dependency injection constructs objects, and which package APIs are exported.

### Step 4. Protect Accepted Behavior With Tests

Create characterization tests for legacy code, contract tests for capabilities to keep, and tests for read-only/write business behavior. If legacy code has bugs, document the cause and write separate target tests; do not cement bugs as valid behavior.

### Step 5. Choose the Smallest Abstraction Representing Real Capability

If both sources share **read**, use **DocumentReader**. If only one source supports **write**, have only that one implement **DocumentWriter**. If there is a stateful shared algorithm valid for all subtypes, consider a narrower superclass. If only a helper is needed, switch to a function/composition.

### Step 6. Migrate Clients From the Broad Parent Type to the Needed Capability

Change **DocumentViewer**'s constructor to **DocumentReader**, and **DocumentSaver**'s to **DocumentWriter**. Avoid changing the entire system at once when there are many consumers, especially external package consumers or DI container bindings.

### Step 7. Remove the Old Hierarchy Only Once Compatibility Is Protected

If **MutableDocumentStore** is a public API, plan deprecation/versioning or a scoped adapter. Do not rename or drop a class directly and break dependents. Check serializers, ORMs, mocking frameworks, and reflection if relevant.

### Step 8. Check Invariants Outside the Type System

Database writes require versioning, transactions, authorization, or business idempotency. Read-only in the type system is not a runtime access control policy. Check integration tests and real storage backends when migrating adapters.

### Step 9. Re-measure Maintainability

Does a new audit-read-only use case have to create fake implementations for write/remove? Does a write-policy change force modifying the archive? Are there fewer special-case subtype branches? These questions are better metrics than simply reducing line count.

## 17. How Should Refactoring Techniques Be Chosen?

| Technique | When to Use | Caution |
| --- | --- | --- |
| **Replace Inheritance with Delegation/Composition** | Subclass mainly wants to reuse part of parent's helpers/behavior | Do not create collaborators that only forward pointlessly |
| **Extract Interface** | There is a genuine shared capability like DocumentReader | Interface must have a clear contract, not just signatures |
| **Extract Superclass** | Multiple subtypes truly share invariants or a template algorithm | Do not put operations not supported by all subtypes on the parent |
| **Push Down Method/Field** | A method/field makes sense only for one branch | Check public callers and substitutability |
| **Collapse Hierarchy** | Hierarchy no longer carries an independent abstraction | Watch out for framework extension points and public APIs |
| **Move Method/Function** | Behavior belongs to another object/policy | Do not pull DB/HTTP into the domain just to avoid inheritance |
| **Introduce Parameter Object/Value Object** | Data has its own semantics, e.g., Money/DocumentId | Do not wrap every primitive if there are no rules |
| **Keep inheritance** | Subtypes truly substitute for the base and a shared template adds value | Check contracts, overrides, and protected coupling |

There is no formula to "always use composition." The best approach is when **the type's capabilities advertise exactly what clients need, while implementations can change without forcing clients to change for unjustified reasons**.

### 17.1. Beware of Moving Responsibilities to the Wrong Place

If you extract **DocumentReader** and then move authorization, auditing, HTTP retries, and SQL into a domain entity, you may fix Refused Bequest while creating a **Large Class** or **Misplaced Behavior**. Domain/application capabilities should be implemented by adapters with matching responsibilities; layer boundaries still need protection.

## 18. API Compatibility and Data Migration

Removing a subclass or changing a base class can affect:

- **Package public API:** other modules importing **MutableDocumentStore**.
- **Dependency injection:** legacy bindings injecting an archive where a mutable store is expected.
- **Serialization/ORM:** discriminators, class metadata, or how objects hydrate from a database.
- **Database records:** legacy data storing a storage type in a **storeType** column.
- **Reflection/plugins:** external extensions relying on old class names or constructors.
- **Test fixtures:** mocks typed against the broad base class may need splitting.

### 18.1. A Safe Path for Public APIs

1. Publish **DocumentReader** and **DocumentWriter** with concrete contracts.
2. Migrate new APIs to use these capabilities instead of accepting the broad base class.
3. Keep an **adapter/deprecation layer** for legacy consumers as long as needed, without falsely claiming the archive supports writes.
4. Track real consumers and provide a migration guide covering signatures, errors, and DI configuration.
5. Remove the wrong inheritance relationship in a version allowing breaking changes, or sooner if there are no public consumers and tests are sufficient.

A compatibility wrapper may only forward calls and still have genuine **compatibility** value. Do not apply the **Middle Man** smell mechanically when a wrapper upholds a real API obligation.

### 18.2. Adapters Must Not Hide Contract Violations

Keeping **LegacyMutableArchiveAdapter** and silently ignoring writes so it both type-checks and avoids throwing **is not a safe migration**: callers can believe writes succeeded. If you must support a legacy API, document the unsupported behavior clearly, limit consumers, plan removal, and prioritize preventing archives from being injected where writes are required.

### 18.3. Legacy Data Does Not Automatically Become Valid When Classes Change

Switching from inheritance to interfaces does not fix records saved in an invalid state or missing versions. If an ORM uses discriminators, verify mapping/restoration. That is separate persistence work and must avoid unintended business changes within the same refactor.

## 19. Notes on Concurrency, Invariants, and Access Control

The **InMemoryEditableDocumentStore** example uses an internal Map and yields correct results across sequential calls. However, if **two instances** load the same record from a database and both write from stale snapshots, they can cause a **lost update**. Splitting **DocumentReader/Writer** does not provide concurrency control.

### 19.1. Write Permissions at the Runtime Boundary

A TypeScript variable typed as **DocumentReader** has no **write** method at compile time. Yet the real runtime implementation might still support writes if accessed through another reference. Users forbidden from modifying the archive must be protected by proper **authorization, database permissions, and auditing**, not by an interface name.

### 19.2. When Optimistic Locking Is Needed

A real repository may offer **write(document, expectedVersion)** with clear conflict semantics, or use transactions. Do not add an **isReadOnly** flag and use it in place of transactions/versions; those are two separate concerns.

### 19.3. Audit Archives Often Have Special Responsibilities

An audit store may need to guarantee **append-only behavior, retention, checksums, access control, integrity, or tamper resistance**. It might have a dedicated **appendAuditEvent()** API, which does not make it a **DocumentWriter** allowing arbitrary upserts. Name capabilities after exact permissions and invariants rather than misusing **write**.

### 19.4. Type Design Is One Layer of Defense, Not Everything

Small contracts help **prevent mis-injection at build time**. Correct and consistent writes still require validation, authorization, and database transactions when the business demands them. Evaluating Refused Bequest focuses on **capability modeling and substitutability**, not solving every operational risk.

## 20. Observations and Metrics for Evaluation

| Signal | What Question Does It Raise? | Limitation |
| --- | --- | --- |
| Number of overrides that only throw/no-op | Are subtypes forced to accept inappropriate methods? | Exceptions/no-ops can be valid if the contract allows them |
| Number of base methods meaningless to a subclass | Is the parent too broad? | Non-use in one use case is not sufficient proof |
| Number of **instanceof/type guards** at callers | Must clients dodge special subtypes? | Some type guards are valid business classification |
| Number of **supportsX**, **isReadOnly** flags/params | Is the system compensating for wrong types with flags? | Dynamic capabilities can be a real requirement |
| Number of subclass edits when base changes | Is there coupling via inheritance? | Valid base contract changes may require updates |
| Number of tests stubbing unused operations | Is the interface/abstract class too wide? | Test doubles may be built for framework convenience |
| Number of UnsupportedOperation incidents in production | Are callers relying on a false contract? | Errors can also stem from permissions or invalid data |
| Onboarding time to understand the hierarchy | Can newcomers find an object's real capabilities? | Depends on IDE and team experience |
| Contract test pass rate per capability | Do subtypes keep their promises? | Tests cannot cover every execution schedule |

There is no threshold such as "more than two unused methods means Refused Bequest" or "every subclass with a throw is wrong." Measurement is a tool to **prioritize investigation**, not a substitute for semantic analysis.

### 20.1. Check Change History Before Deleting Inheritance

If **AuditArchiveStore** always needs edits whenever **MutableDocumentStore** adds a new write method, while archive business rules have not changed, that is concrete evidence of bad coupling. If subclasses change together due to a genuinely shared invariant, co-change may be completely justified.

### 20.2. A Small Design Experiment

Try adding a read-only **PreviewDocument** use case. With the old hierarchy, is the author forced to accept MutableDocumentStore and understand write/remove? With the new capabilities, can the use case take **DocumentReader** immediately and be tested with a read-only fake? This is a practical test of contract clarity.

## 21. Connections to Other Code Smells in the Module

| Code Smell | Connection to Refused Bequest | Verify Before Fixing |
| --- | --- | --- |
| **Long Method** | Base has a long workflow with branches used by only some subtypes | Can responsibilities or mandatory/optional steps be separated cleanly under contract? |
| **Large Class** | Superclass bundles unrelated capabilities; subclasses use only a small subset | Are there independent reasons to change needing capability separation? |
| **Duplicate Code** | Subclasses copy logic to work around unsuitable parent behavior | Which parts truly share business knowledge and invariants? |
| **Feature Envy** | Subclass reads extensive parent protected state and adjusts logic | Is it depending on internals instead of a meaningful contract? |
| **Shotgun Surgery** | Adding a method to base forces many subclasses to override with throw/no-op | Should the operation be pushed down to the branch that truly has the capability? |

Refused Bequest also relates to **Inappropriate Intimacy**, **Speculative Generality**, **Middle Man**, and **Data Class**. Still, do not fix one smell by spawning a new **UniversalRepositoryManager** class that only forwards operations or moves code outside an object's responsibility.

### 21.1. Distinguishing Syntactic Duplication From Shared Responsibility

Two subclasses might share an ID normalization snippet while their business policies are independent. Do not force them into a base class full of unrelated methods just to enforce **DRY**. If there really is a shared ID standard owned by the same owner, a small shared function or value object can be used.

### 21.2. Refused Bequest Is Not Every Problem in Inheritance

A hierarchy can satisfy LSP yet still be hard to maintain due to excessive depth, many overrides, or protected state. Those risks must be examined separately. Conversely, a subclass that always throws on an important method is a strong signal even in a single-level hierarchy.

## 22. Common Misconceptions

**"A subclass not calling all parent methods is Refused Bequest."** False. A class may not exercise every capability in one flow yet still substitute completely for the parent when callers need it.

**"An override that throws is definitely an LSP violation."** Not always. If the base contract allows that error under current conditions, throwing can be valid. Compare valid inputs, postconditions, and the error contract.

**"Inheritance is always bad, composition is always good."** False. Inheritance is valuable when subtypes truly obey the same contract and share meaningful invariants/templates. Composition can also create Middle Man or unclear coupling.

**"Just rename MutableDocumentStore to DocumentStore."** Insufficient. If the new type still promises **write/remove** and the archive always refuses, the semantic issue remains unchanged.

**"Adding supportsWrite() fixes the design."** Not necessarily. If every client still has to check a flag before calling, the broad contract remains. Flags can fit dynamic capabilities, so check whether separating interfaces expresses capabilities more clearly.

**"Throwing UNSUPPORTED for unused methods is safe."** Insufficient. Callers receiving the parent type may rely on that method; no-ops and unexpected exceptions can both break business flows.

**"TypeScript accepting the subtype guarantees substitutability."** No. Static types do not prove all runtime preconditions, postconditions, and side effects.

**"Once interfaces are split, the archive cannot be modified."** Not automatically. Runtime permissions, databases, file systems, and adapters must still guard writes.

**"Removing the superclass automatically fixes concurrency."** No. Two workers writing the same document still need optimistic locking, transactions, and retry policies when data is contended.

**"Every interface may only have one method."** No such rule exists. Interface scope should match capabilities genuinely required by consumers and deliverable by implementations.

## 23. Case Exercises and Analysis Guide

### Exercise 1. Subclass Refuses Inherited Operations

An **ArchiveRepository extends CRUDRepository**, but overrides **create**, **update**, and **delete** to all throw **READ_ONLY**. Reporting software only needs **findById**.

**Hint:** This is a strong Refused Bequest candidate. Separate **ReadRepository** for reporting and write capabilities for editable repositories; keep only methods supported under contract by all subtypes. Check public APIs and actual access permissions.

### Exercise 2. Overriding a Method to a No-Op

The parent class promises **remove(id)** makes the document unretrievable once the command completes. The subclass overrides it to return success while doing nothing.

**Hint:** A no-op weakens the postcondition; callers may believe data was deleted. If deletion is disallowed, do not advertise deletion through this parent type. Distinguish this from deleting an already absent ID when deletion is idempotent.

### Exercise 3. Subclass Does Not Use One Parent Method

**CsvReportFormatter** inherits **format(report)** and **formatHeader(report)**, while one use case calls only **format()**. Both methods still work according to contract.

**Hint:** Insufficient evidence of Refused Bequest. A caller not using the entire API does not mean the subtype refuses behavior. Verify method meaning and substitutability before changing anything.

### Exercise 4. Inheriting Only to Use a Helper

**PreviewOnlyJob** needs **normalizeId()** from **LegacyJobBase** but is not a job that can be scheduled or canceled.

**Hint:** Extract the helper into a pure function or value object/collaborator, and remove the extends relationship if there is no genuine is-a relationship. Write tests for the normalization rule; do not make PreviewOnlyJob advertise scheduling just to reuse a helper.

### Exercise 5. Base Contract Permits Valid Refusal

A document management API has a **write** method permitted to return **FORBIDDEN** if the actor lacks permission. A subclass refuses writes only for unauthorized actors, while writing properly for valid actors.

**Hint:** Returning an error allowed by the contract does not by itself violate LSP. Verify that for authorized actors, the subclass satisfies postconditions. If the subclass **cannot write for any actor**, reconsider whether it is truly a mutable store.

### Exercise 6. Capabilities Instead of instanceof

~~~ts
async function saveMaybe(
  store: MutableDocumentStore,
  document: DocumentRecord
): Promise<void> {
  if (!(store instanceof AuditArchiveStore)) {
    await store.write(document);
  }
}
~~~

**Hint:** The caller must know the special subtype and may silently skip an important operation. A save use case should accept **DocumentWriter**; a preview use case should accept **DocumentReader**. Check the list of real implementations and design source selection at the orchestration layer.

### Exercise 7. Is Splitting Interfaces Always Better?

A team creates **IRead**, **IWrite**, **IFlush**, **ICommit**, **IRollback**, **IConnect**, and **IDisconnect** for a driver whose consumers always need to use them together.

**Hint:** Splitting per method can fragment the API and permit invalid combined states. Identify which capabilities **genuinely exist independently** and which operations belong to an owned transaction protocol. ISP does not mean one interface per method.

### Exercise 8. Changing the Superclass Breaks DI

After changing AuditArchiveStore to **DocumentReader**, a provider in the DI container still binds it to the **DocumentWriter** token. Isolated class unit tests stay green, but production autosave fails.

**Hint:** Check DI wiring and startup/integration tests, not just per-module compilation. Any provider not supporting writes must be excluded from DocumentWriter injection paths; test real behavior at entry points.

### Exercise 9. A System With Historical Data

**LegacyArchiveRow** stores **storeType = "mutable"** even though the actual records must not be modified. The team deletes the old hierarchy and changes ORM mappings in the same PR.

**Hint:** Examine serialization/discriminators, data migration, entity restoration, and backward compatibility. Changing type design does not fix historical data; perform verified migrations rather than arbitrarily marking legacy records valid.

### Exercise 10. Two Workers Edit the Same Document Concurrently

After splitting interfaces, both workers receive a valid **DocumentWriter**, both load version 7 of a document, and both write new versions. Ultimately, one change is lost.

**Hint:** This is a **lost update** bug at persistence, not Refused Bequest. You need versioning/CAS, transactions, or an appropriate merge policy. Proper interfaces clarify capabilities; they do not replace concurrency control.

### Exercise 11. When to Keep Template Method?

An abstract **ReportFormatter** validates input and then calls **formatBody()**; HTML, CSV, and plain-text subclasses all produce output conforming to the published formatting contract.

**Hint:** There is no behavior refusal; inheritance can be very reasonable. Verify that protected extension points are stable and subtypes do not have to override many methods with no-ops. Do not delete inheritance merely because "composition is preferred."

## 24. Review Checklist Before Changing an Inheritance Relationship

1. **What capabilities does the parent promise?** Is there an explicit contract for inputs, outputs, and errors?
2. **Can the subclass actually perform all of those capabilities?** Does it throw/no-op/return fake values on valid input?
3. **Must clients check instanceof, flags, or casts** to avoid a special subclass?
4. **Which behaviors does the subclass not use?** Are they merely uncalled in the current use case, or genuinely meaningless?
5. **Does the is-a relationship hold?** Or is it just helper or constructor reuse?
6. **Which invariants are truly shared?** Is the common part a contract or an implementation detail?
7. **Can read/write/delete or corresponding capabilities be split** without breaking a unified business protocol?
8. **Is the subclass too deeply coupled to protected state** such that changing the base breaks it?
9. **Do public APIs, DI, serializers/ORMs, and external consumers** need a migration path?
10. **Which contract tests prove subtypes keep their promises?** Are tests for errors, postconditions, and legacy data sufficient?
11. **Are runtime mechanisms** such as authorization, transactions, concurrency, and auditing still needed?
12. **Does the design after changes** clarify responsibilities, or just add intermediate interfaces/classes?

A good answer does not necessarily lead to "delete extends." When the base is truly a shared abstraction and every subtype honors the contract, **keeping inheritance** is a sound choice. When a subtype holds only part of the capabilities and must fight its inherited legacy, redesign **contracts and behavior ownership**, rather than just renaming classes.

## 25. Summary

**Refused Bequest occurs when a subclass receives parent behaviors or expectations that it cannot or should not fulfill under the published contract.** Strong signals include overriding methods to **throw/no-op**, callers having to avoid special subtypes, or a subclass only wanting a helper while dragging along an entire unrelated API. However, **an unused method is not automatically a smell**, and an exception permitted by the contract does not automatically violate LSP.

In the document example, **AuditArchiveStore** has **read** capability, not **write/remove** capabilities. Making it inherit from **MutableDocumentStore** causes the type system to advertise false capabilities. Separating **DocumentReader**, **DocumentWriter**, and **EditableDocumentStore**, so consumers receive the exact capability they need, avoids **instanceof** branches and clarifies contracts. When only helper reuse is needed, **composition or pure functions** may fit better than inheritance.

The goal of refactoring is not to eliminate every superclass, but so that **every inheritance relationship expresses a truthful promise, every subtype can substitute for its base under a reasonable contract, and every published capability has a clear owner and verification mechanism**. Judging by context, contract tests, and cost of change is more reliable than mechanically following a "prefer composition" formula.
