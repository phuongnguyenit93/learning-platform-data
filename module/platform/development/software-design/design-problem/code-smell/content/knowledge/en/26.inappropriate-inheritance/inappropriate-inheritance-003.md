# Distinguishing a Subtype Relationship From the Need to Reuse a Piece of Code

A development team creates an **EditableDocumentStore** class with two behaviors: reading documents and saving documents. To reuse the document ID validation logic and storage reading, they make **ReadOnlyArchive** inherit from EditableDocumentStore, then override the **save()** method to always throw **ARCHIVE_IS_READ_ONLY**. The code looks short, yet a use case receiving EditableDocumentStore may call **save()** because the contract allows it. When passed ReadOnlyArchive, the exact same use case suddenly fails on every valid document.

This is a classic candidate for **Inappropriate Inheritance**: one class is placed under another **primarily to reuse implementation**, while it **does not genuinely satisfy the behavioral contract of the parent type**. Common symptoms include overriding to throw errors, no-op methods, changing preconditions, weakening postconditions, or forcing callers to check the concrete subtype before calling.

However, **inheritance is not always wrong**. When subtypes can genuinely substitute for the parent type in committed contexts and shared implementation is also useful, inheritance can be a good choice. Conversely, **composition** is not automatically better if it merely moves an unclear dependency from **extends** into a pile of wrappers.

This lesson belongs to the **Inappropriate Inheritance** chapter of the Code Smell module, focusing on **distinguishing a subtype relationship from the need to reuse a piece of code**. We will examine what a subtype contract means, why **"is-a" by name alone** is insufficient, how to read suspicious overrides, alternatives via **role interfaces, composition, and pure functions**, as well as a test-backed refactoring process to avoid mechanical edits.

## Learning Objectives

After this lesson, you can:

1. Articulate the difference between **subtyping by behavioral contract** and **implementation inheritance to save a few lines**.
2. Use the **Liskov Substitution Principle (LSP)** as a behavioral test: will callers relying on the parent type continue to work properly with the child type?
3. Spot signs such as **overrides throwing UnsupportedOperation**, no-ops, stronger preconditions, weaker postconditions, reliance on **protected state**, or **instanceof** checks.
4. Pick the right model: **capability/role interfaces**, composition, delegation, pure-function modules, Value Objects, Template Method, or keeping valid inheritance.
5. Build **contract tests** for multiple implementations without forcing read-only types to satisfy write contracts.
6. Plan API/data-store migrations, preserve errors and side effects where needed, and evaluate **cost of change** before and after.

## 1. Two Very Different Goals: Substitution and Reuse

Two questions are frequently conflated:

**Question A — Subtype relationship:** "Can every object of type B be used wherever the system accepts A, under **all relevant promises** of A?"

**Question B — Code reuse:** "Does B need an algorithm, parser, validation, or helper currently written inside A?"

If the answer to B is **yes**, that **does not automatically make the answer to A yes**. Inheritance usually bundles both implementation sharing **and** a subtype relationship: callers can treat an instance of B as an instance of A.

### 1.1. Natural-Language "Is-a" Is Not Enough

We might say "A read-only archive is a kind of document store." Yet a **document store with editing capability** promises to allow writes. Thus a read-only store is **not** a behavioral subtype of a writable store if every valid write is rejected.

Meanwhile, both can be **document reading sources**. The right relationship may be:

~~~text
DocumentReader
   ↑        ↑
Archive   EditableStore

DocumentWriter
   ↑
EditableStore
~~~

**The set of capabilities** matters more than how two classes are named. Matching contracts determine substitutability—not sharing the same database, the same entity, or the same ID-lookup algorithm.

### 1.2. Two Quick Diagnostic Questions

- If **inheritance is removed**, what code is actually duplicated? Is it a local algorithm, a policy, or an indivisible domain contract?
- If **inheritance is kept**, must a caller written for the parent type know which exact subtype it received to avoid errors?

If only a few helpers need reuse while callers must inspect concrete types before calling, **the risk of wrong inheritance** outweighs the benefit of saving code.

## 2. What Makes a Subtype Substitutable?

The **Liskov Substitution Principle (LSP)** reminds us: if S is a subtype of T, replacing an object of type T with S wherever T's contract permits **must not break correctness properties that callers depend on**.

During code review, inspect three groups of promises:

| Aspect | Question for the Subclass |
| --- | --- |
| **Preconditions** | Does it demand **more** from callers than the parent contract requires? |
| **Postconditions** | After a valid call, does the subclass guarantee at least what the parent contract promises? |
| **Invariants** | Do properties the parent type must uphold remain true through subclass behavior? |

You must also examine **error semantics, side effects, ordering, and consistency** if they belong to the caller's contract.

### 2.1. Stronger Preconditions

Suppose the parent contract allows processing any **positive integer amountVnd**, while the subclass accepts only **amountVnd ≥ 100_000** without an appropriate published mechanism. A valid parent-typed caller might pass 50,000 and get unexpectedly rejected.

A subclass should not arbitrarily **narrow the valid input domain** promised by the parent type.

### 2.2. Weaker Postconditions

If the parent's **save(document)** promises that a valid document is written and readable afterward (barring contract-listed errors), a subclass that always throws **READ_ONLY** for every valid input **does not meet the same promise**.

If a write API promises only "may attempt to save, may report unsupported," then a read-only class might not violate **that** specific contract. Even so, an overly broad interface where every caller has to probe whether save is supported can still be poor design. **LSP depends on the real contract**, not just method names.

### 2.3. Broken Invariants

If the parent class guarantees a collection of documents always has **unique IDs and valid revisions**, a subclass must not skip validation and store invariant-breaking documents just to optimize. A subclass may add capabilities, not weaken guarantees callers rely on.

### 2.4. Errors Are Part of Behavior

Throwing an exception does not automatically violate LSP: I/O can time out, callers may lack permissions, or inputs may be invalid. What must be distinguished is:

- **Errors anticipated by the parent contract** that callers know to handle.
- **New errors caused by lacking a core capability** the parent guaranteed.
- **Errors possible in specific situations** versus **rejecting all valid inputs**.

A DocumentWriter implementation can fail due to network issues or version conflicts. That differs from a **ReadOnlyArchive** that has no write functionality at all yet is presented as a writer.

## 3. Signals of Inappropriate Inheritance

### 3.1. Overriding to Throw "Not Supported"

~~~typescript
class ReadOnlyArchive extends EditableDocumentStore {
  override async save(_document: Document): Promise<void> {
    throw new Error("ARCHIVE_IS_READ_ONLY");
  }
}
~~~

This is a strong signal if **save** is a promised behavior of EditableDocumentStore. The subclass fails to fulfill a capability it advertises via inheritance.

### 3.2. Overriding to a No-Op

~~~typescript
class SilentNotifier extends NotificationService {
  override async notify(_message: string): Promise<void> {
    // Does nothing.
  }
}
~~~

**A no-op is not inherently wrong.** A **Null Object** can be a valid implementation if the contract permits skipping delivery, such as in testing or a defined dry-run mode. Yet if the parent contract promises **real notification delivery**, replacing it with a no-op that reports success breaks the postcondition.

Ask **what callers expect**, rather than judging an empty method in isolation.

### 3.3. Callers Forced to Ask the Concrete Type

~~~typescript
async function processStore(
  store: EditableDocumentStore,
  doc: Document
): Promise<void> {
  if (store instanceof ReadOnlyArchive) {
    return;
  }

  await store.save(doc);
}
~~~

If many callers must know the concrete subtype to avoid invoking base behavior, the abstraction has failed: **an object declared as EditableDocumentStore cannot be treated as one**.

Not every **instanceof** is a smell; it can be used in mappers, runtime boundaries, or logic dispatching on a valid variant. In the context above, it compensates for **mis-modeled capabilities**.

### 3.4. Inheriting Only to Use a Protected Helper

~~~typescript
abstract class ReportEngine {
  protected normalizeTitle(value: string): string {
    return value.trim().toUpperCase();
  }

  abstract export(): Promise<void>;
}

class TitlePreview extends ReportEngine {
  // Has no report export use case, yet is forced to implement it.
  async export(): Promise<void> {
    throw new Error("NOT_SUPPORTED");
  }

  preview(title: string): string {
    return this.normalizeTitle(title);
  }
}
~~~

**TitlePreview** needs a normalization function; it is not necessarily a ReportEngine. A pure function **normalizeTitle()** in an appropriate module enables reuse without declaring a false subtype.

### 3.5. Heavy Dependence on Protected State

If subclasses must read and write dozens of **protected** fields, changing the base's internal representation can force edits across all subclasses. Implementation inheritance creates **structural coupling to internals**.

### 3.6. A Hierarchy That Is "Is-a" on Paper but Fails at Runtime

Names like **FastPayment**, **LegacyPayment**, **ReadOnlyRepository**, **CsvOnlyReport**, and **SpecialOrder** can sound logical as a taxonomy. Yet if a subtype has to disable most of the base API, that tree reflects **code reuse**, not **a substitutable contract**.

## 4. Practical Case: Document Store With Read and Write Capabilities

Product assumptions:

- A **Document** has **id**, **content**, and **revision**.
- **id** is a non-blank string, normalized by **trim** in this example.
- **content** is a string; empty content is permitted.
- **revision** is a non-negative safe integer.
- A **writable** document store can save a valid Document through its injected storage contract.
- A **read-only archive** store may only look up snapshots; it **provides no write capability**.
- Network errors, storage errors, or revision conflicts may exist per gateway contract, but **we must not pretend a read-only archive supports save**.

This is an illustrative model, not a prescription that every document product needs revisions or accepts empty content. Real systems must verify versioning, permissions, data schemas, and transactions before refactoring.

### 4.1. Shared Input Types

~~~typescript
type Document = Readonly<{
  id: string;
  content: string;
  revision: number;
}>;

function normalizeDocumentId(value: unknown): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error("INVALID_DOCUMENT_ID");
  }

  return value.trim();
}

function normalizeDocument(document: Document): Document {
  const id = normalizeDocumentId(document.id);

  if (typeof document.content !== "string") {
    throw new Error("INVALID_DOCUMENT_CONTENT");
  }

  if (
    !Number.isSafeInteger(document.revision) ||
    document.revision < 0
  ) {
    throw new RangeError("INVALID_DOCUMENT_REVISION");
  }

  return Object.freeze({
    id,
    content: document.content,
    revision: document.revision
  });
}
~~~

In this example, **normalizeDocumentId** and **normalizeDocument** are **pure functions** reusable across multiple places. There is no need to place them on an abstract base class just because two implementations share validation.

**TypeScript/runtime note:** a parameter typed as **Document** does not prove incoming JSON is a valid object. If receiving values from HTTP/DB typed as **unknown**, use a parser to validate the object and fields before calling **normalizeDocument**. Do not use **as Document** to bypass boundary checks.

## 5. Design Before Refactoring: Inheritance Just to Reuse read()

Suppose the storage layer has a gateway supporting both reading and writing:

~~~typescript
interface MutableDocumentGateway {
  fetch(id: string): Promise<Document | null>;
  put(document: Document): Promise<void>;
}
~~~

The team creates a concrete class that both reads and writes:

~~~typescript
class EditableDocumentStore {
  constructor(
    protected readonly gateway: MutableDocumentGateway
  ) {}

  async read(id: string): Promise<Document | null> {
    return this.gateway.fetch(normalizeDocumentId(id));
  }

  async save(document: Document): Promise<void> {
    await this.gateway.put(normalizeDocument(document));
  }
}
~~~

This class is fine if every instance of it is expected to provide both **read** and **save**.

### 5.1. Read-Only Subclass Inherits "to Save Rewriting"

~~~typescript
class ReadOnlyArchive extends EditableDocumentStore {
  override async save(_document: Document): Promise<void> {
    throw new Error("ARCHIVE_IS_READ_ONLY");
  }
}
~~~

The practical motive for inheritance may just be: **ReadOnlyArchive wanted to reuse read()** and ID normalization. Yet by extending EditableDocumentStore, it also **declares itself to be an EditableDocumentStore**.

Two clear drawbacks:

1. **Behavior:** every valid **save** call fails due to object kind, not a contract-defined storage error.
2. **Dependencies:** the subclass constructor still demands a **MutableDocumentGateway** with **put()**, even though the archive only reads. Callers may have to pass a fake gateway or stub method that throws just to satisfy the compiler.

### 5.2. Valid Callers Are Surprised

~~~typescript
async function publishDocumentBefore(
  store: EditableDocumentStore,
  document: Document
): Promise<void> {
  // Current name/type contract implies save is supported.
  await store.save(document);
}

const draft: Document = {
  id: "DOC-101",
  content: "Draft",
  revision: 2
};

// Valid subtype according to TypeScript.
async function tryWithArchive(
  archive: ReadOnlyArchive
): Promise<void> {
  await publishDocumentBefore(archive, draft);
  // Runtime: ARCHIVE_IS_READ_ONLY.
}
~~~

TypeScript accepts **ReadOnlyArchive** in place of **EditableDocumentStore** because of `extends`. Yet **contract substitutability** fails if publishDocumentBefore is entitled to assume **save** works on valid documents.

**Key point:** the bug is in the **capability model**, not the **throw** statement in general. Do not fix it by having every use case catch **ARCHIVE_IS_READ_ONLY** and treat that as normal, unless the contract deliberately defines that as an anticipated outcome.

## 6. Replacing With Capability-Oriented Interfaces

Instead of a base class forcing all subtypes to both read and write, separate the **DocumentReader** and **DocumentWriter** contracts.

~~~typescript
interface DocumentReader {
  read(id: string): Promise<Document | null>;
}

interface DocumentWriter {
  save(document: Document): Promise<void>;
}

interface DocumentRepository
  extends DocumentReader, DocumentWriter {}
~~~

These interfaces express **consumer capabilities**:

- Lookup screens need only **DocumentReader**.
- Draft-saving use cases need **DocumentWriter**.
- Only a workflow truly needing both reading and writing takes **DocumentRepository**.
- **ReadOnlyArchive** only needs to implement **DocumentReader**, leaving no reason to define **save()** and throw.

### 6.1. Storage Class With Both Capabilities

~~~typescript
class DatabaseDocumentRepository implements DocumentRepository {
  constructor(
    private readonly gateway: MutableDocumentGateway
  ) {}

  async read(id: string): Promise<Document | null> {
    const found = await this.gateway.fetch(
      normalizeDocumentId(id)
    );

    return found === null
      ? null
      : normalizeDocument(found);
  }

  async save(document: Document): Promise<void> {
    await this.gateway.put(normalizeDocument(document));
  }
}
~~~

**DatabaseDocumentRepository** explicitly declares both reading and writing and implements both. It keeps `gateway` in a **private** field so callers cannot invoke **put** bypassing validation.

**Limitation:** this is only an in-memory/port-layer example. If **save** must handle version conflicts, transactions, or access permissions, the real gateway/repository must implement that contract; switching from inheritance to interfaces **does not by itself prevent lost updates**.

### 6.2. Archive Class Providing Only Read Capability

~~~typescript
interface ArchiveGateway {
  getSnapshot(id: string): Promise<Document | null>;
}

class ArchiveDocumentReader implements DocumentReader {
  constructor(
    private readonly archive: ArchiveGateway
  ) {}

  async read(id: string): Promise<Document | null> {
    const found = await this.archive.getSnapshot(
      normalizeDocumentId(id)
    );

    return found === null
      ? null
      : normalizeDocument(found);
  }
}
~~~

In the new design:

- Archive **needs no** fake **put()** method.
- There is no **save()** override solely to reject.
- Both archive and database share **normalizeDocumentId** and **normalizeDocument** via **pure functions**.
- Read-only callers work with both; write callers accept only implementations with **save**.
- Objects have **different reasons to change**: ArchiveGateway changes with archive storage; MutableDocumentGateway changes with writable storage.

Here **code reuse still happens**, but via a **shared functional module** rather than an inaccurate subtype relationship.

### 6.3. Using Accurate Types at Callers

~~~typescript
async function showDocument(
  source: DocumentReader,
  id: string
): Promise<string> {
  const doc = await source.read(id);
  return doc === null
    ? "NOT_FOUND"
    : doc.content;
}

async function publishDocument(
  target: DocumentWriter,
  document: Document
): Promise<void> {
  await target.save(document);
}
~~~

**showDocument** works with **DatabaseDocumentRepository** or **ArchiveDocumentReader**. **publishDocument** requires only a writer, so it cannot accidentally receive a reader-only implementation through normal typed signatures.

~~~typescript
function exampleUsage(
  archive: ArchiveDocumentReader,
  database: DatabaseDocumentRepository,
  document: Document
): void {
  void showDocument(archive, document.id);
  void showDocument(database, document.id);

  void publishDocument(database, document);

  // Uncommenting the line below triggers a type error:
  // publishDocument(archive, document);
}
~~~

That is the **pre-execution benefit**: the API does not advertise a capability the implementation lacks. To test specific type constraints, use **@ts-expect-error** in a type-test file checked by CI rather than leaving commented-out calls in sample code.

## 7. Preserving Validation Without Creating Misowned Helpers

When splitting inheritance, a natural question arises: **where should shared code live?**

### 7.1. Pure Functions When Logic Needs No State

Document ID normalization depends on neither database, network, nor instance state. **normalizeDocumentId** belongs in a domain-owned or boundary-owned module, imported intentionally.

There is no need to create:

~~~typescript
abstract class AbstractDocumentValidatorBase {
  protected normalizeId(id: string): string {
    return id.trim();
  }
}
~~~

just so two classes can inherit a single method. A parent class imposes unnecessary type and lifecycle coupling.

### 7.2. Value Objects When Dedicated Invariants Matter Enough

If document IDs have complex formats, versions, prefixes, or comparison rules, consider **DocumentId** as a value object with a factory/validator. Both stores reuse that value object without sharing a parent class.

Do not over-engineer a value object solely for a clear, tested **trim**; weigh benefits against abstraction cost.

### 7.3. Composition for Collaborators With Dedicated Behavior and State

If both stores need a **DocumentCodec** with schema versioning, canonicalization, and serialization, they can accept the same interface:

~~~typescript
interface DocumentCodec {
  decode(raw: unknown): Document;
  encode(document: Document): unknown;
}
~~~

An adapter calls **codec.decode** when receiving data; a repository calls **codec.encode** before writing. **Composition** expresses "uses a collaborator" instead of declaring "is a subtype of the collaborator."

**Caution:** extract DocumentCodec only when genuinely needed. Creating an interface, factory, and registry for a tiny pure function can become **Premature Generalization**.

### 7.4. Identical Code Does Not Always Share the Same Semantics

Two stores both calling **trim()** on an ID do not necessarily share the same contract. If **archive ID** is a hash key that must preserve whitespace while **document ID** is a trimmable identifier, merging validation is a bug. Before applying DRY, check **reasons to change and semantics**, not just syntactic similarity.

## 8. How Reusing via Composition and Delegation Differs From Inheritance

Inheritance:

~~~text
ReadOnlyArchive IS-A EditableDocumentStore
              ↑
    carries the parent's full API and promises
~~~

Composition:

~~~text
DatabaseDocumentRepository HAS-A MutableDocumentGateway
ArchiveDocumentReader      HAS-A ArchiveGateway

Both USE normalizeDocumentId / normalizeDocument
~~~

**Composition** lets a class use another object to perform a responsibility without making the class a subtype of that object. Still, composition needs clear boundaries.

### 8.1. Valid Delegation

~~~typescript
class CachedDocumentReader implements DocumentReader {
  constructor(
    private readonly source: DocumentReader,
    private readonly cache: Map<string, Document>
  ) {}

  async read(id: string): Promise<Document | null> {
    const key = normalizeDocumentId(id);

    const cached = this.cache.get(key);
    if (cached !== undefined) return cached;

    const found = await this.source.read(key);
    if (found !== null) this.cache.set(key, found);
    return found;
  }
}
~~~

This illustrates a **caching Decorator/Proxy**: it remains a DocumentReader and adds caching behavior. However, the code is valid only if the system has an appropriate **freshness/invalidation policy**; for frequently updated documents, returning stale data indefinitely is a bug. This lesson does not recommend caching mutable data without verifying the policy.

### 8.2. Avoid Creating a New Middle Man

~~~typescript
class ReaderManager implements DocumentReader {
  constructor(private readonly reader: DocumentReader) {}

  read(id: string): Promise<Document | null> {
    return this.reader.read(id);
  }
}
~~~

If **ReaderManager** only forwards calls without protecting a public API, boundary, or contract, it may be a **Middle Man**. Replacing wrong inheritance with a valueless wrapper can merely rename the smell.

**Principle:** Composition reduces subtype coupling when it reflects **valid roles and real responsibilities**, not when it merely adds a forwarding layer.

## 9. A Capability-Accurate Relationship Diagram

~~~mermaid
flowchart TD
  UI["Viewer / Search Use Case"] --> READ["DocumentReader port"]
  PUB["Publish Draft Use Case"] --> WRITE["DocumentWriter port"]
  DB["DatabaseDocumentRepository"] -. implements .-> READ
  DB -. implements .-> WRITE
  ARCH["ArchiveDocumentReader"] -. implements .-> READ
  DB --> GW["MutableDocumentGateway"]
  ARCH --> AG["ArchiveGateway"]
  DB --> NORMALIZE["Document normalization"]
  ARCH --> NORMALIZE
~~~

The diagram shows **clients depending on the capabilities they actually need**. It does not place **ArchiveDocumentReader** under **DatabaseDocumentRepository** simply because both read documents.

### 9.1. Before–After Dependency Comparison

| Issue | Before: Inappropriate Inheritance | After: Capability + Composition |
| --- | --- | --- |
| Is reader-only forced to provide save? | Yes, must override to throw. | No; only implements DocumentReader. |
| Does archive need a fake put()? | Possibly yes due to base constructor. | No; depends on ArchiveGateway. |
| Reusing ID normalization | Via base's read(). | Via owned pure functions/module. |
| Can callers mistake reader for writer? | Yes, due to extends relationship. | Blocked by typecheck in normal APIs. |
| Changing archive storage | Can touch shared base/gateway. | Usually isolated to ArchiveGateway/adapter. |
| Adding shared read algorithm | May edit base and affect subclasses. | Can edit helper/codec with clear contract. |
| Testing write behavior | Can accidentally run against archive. | Runs writer contract only on writable implementations. |

**These are design tendencies in the example**, not a guarantee every project will have fewer files or lines of code. New abstractions, compatibility, and deployment requirements must all be weighed.

## 10. Contract Tests: Subtypes Must Pass the Same Contract

An important way to separate valid subtyping from improper reuse is to write a **test suite against the interface/parent contract** and run it on implementations declared compatible.

### 10.1. Read Contract Tests for Both Types

Suppose each implementation is seeded with document **DOC-101**:

~~~typescript
type ReaderFactory = () => Promise<DocumentReader>;

function documentReaderContract(
  label: string,
  create: ReaderFactory
): void {
  describe("DocumentReader: " + label, () => {
    it("loads a known document by ID", async () => {
      const reader = await create();
      const doc = await reader.read("DOC-101");

      expect(doc).toEqual({
        id: "DOC-101",
        content: "Hello",
        revision: 1
      });
    });

    it("returns null for a missing document", async () => {
      const reader = await create();
      expect(await reader.read("MISSING")).toBeNull();
    });

    it("normalizes surrounding ID whitespace", async () => {
      const reader = await create();
      const doc = await reader.read("  DOC-101  ");
      expect(doc?.id).toBe("DOC-101");
    });

    it("rejects a blank ID", async () => {
      const reader = await create();

      await expect(reader.read(" "))
        .rejects.toThrow("INVALID_DOCUMENT_ID");
    });
  });
}
~~~

This suite illustrates the **verified promises** of DocumentReader: finding matching documents, returning null when missing, normalizing IDs, and rejecting blank IDs.

If the real contract forbids trimming, do not include the trim test in the contract. **Tests must come from the specification**, not invent rules just because the current helper does it.

### 10.2. Building Fixtures for Both Implementations

~~~typescript
const seed: Document = {
  id: "DOC-101",
  content: "Hello",
  revision: 1
};

documentReaderContract("database", async () => {
  const documents = new Map<string, Document>([
    [seed.id, seed]
  ]);

  const gateway: MutableDocumentGateway = {
    fetch: async id => documents.get(id) ?? null,
    put: async doc => {
      documents.set(doc.id, doc);
    }
  };

  return new DatabaseDocumentRepository(gateway);
});

documentReaderContract("archive", async () => {
  const snapshots = new Map<string, Document>([
    [seed.id, seed]
  ]);

  const archive: ArchiveGateway = {
    getSnapshot: async id => snapshots.get(id) ?? null
  };

  return new ArchiveDocumentReader(archive);
});
~~~

Both implementations **satisfy the same DocumentReader**, so sharing the test suite is sound. There is no need to force ArchiveDocumentReader through **save** tests to prove it is not a writer.

### 10.3. Dedicated Tests for Write Capability

~~~typescript
it("stores an eligible document through DocumentWriter", async () => {
  const writes: Document[] = [];

  const gateway: MutableDocumentGateway = {
    fetch: async () => null,
    put: async document => {
      writes.push(document);
    }
  };

  const store = new DatabaseDocumentRepository(gateway);

  await publishDocument(store, {
    id: " DOC-202 ",
    content: "A new draft",
    revision: 0
  });

  expect(writes).toEqual([{
    id: "DOC-202",
    content: "A new draft",
    revision: 0
  }]);
});
~~~

This test verifies **output at the write boundary** and **validation/normalization**. It does not care whether the class uses inheritance or composition.

### 10.4. A Negative Type Test

In a type-test file with strict TypeScript and appropriate CI setup, you can verify:

~~~typescript
declare const archiveReader: ArchiveDocumentReader;
declare const writableDocument: Document;

// @ts-expect-error: ArchiveDocumentReader has no save().
publishDocument(archiveReader, writableDocument);
~~~

**@ts-expect-error** is purely for static type tests: when the compiler reports the expected error, the directive passes. Do not run this as a real data-sending command; it proves the signature rejects **reader-only** objects.

In plain JavaScript, via **any**, or via casts, typechecking can still be bypassed. Runtime inputs and the composition root must be checked at appropriate boundaries.

## 11. Tests Exposing the LSP Violation in the Old Design

A contract test for **EditableDocumentStore** might require a **save(valid document)** call to delegate to storage when no special error occurs.

With ReadOnlyArchive:

~~~typescript
it("shows why a read-only subtype cannot honor the writer contract", async () => {
  const storage: MutableDocumentGateway = {
    fetch: async () => null,
    put: async () => {
      throw new Error("PUT_SHOULD_NOT_BE_CALLED");
    }
  };

  const archive = new ReadOnlyArchive(storage);

  await expect(archive.save({
    id: "DOC-303",
    content: "Sample",
    revision: 1
  })).rejects.toThrow("ARCHIVE_IS_READ_ONLY");
});
~~~

This test is **not one to keep to validate a good subtype**. It *demonstrates the incompatibility*: a consumer entitled to use the base's save is permanently rejected. After moving to **ArchiveDocumentReader**, **archive.save** no longer exists in typechecked APIs.

### 11.1. Contract Tests Differ From Subclass-Specific Tests

- **Reader contract tests** verify what **every Reader** promises.
- **Writer contract tests** verify what **every Writer** promises.
- **Archive-specific tests** verify snapshot policies, archive invariants, archive errors, and access times.
- **Database-specific tests** verify transactions, version/conflicts, serialization, and adapter errors.

Do not write a "mega contract" forcing every implementation to support every operation if the real domain has **multiple distinct capabilities**.

### 11.2. Aspects Often Overlooked

A subtype can keep return values intact while altering **event ordering**, **side-effect counts**, **retry handling**, **cache freshness**, or **error recovery**. If callers rely on those obligations, contract tests must protect them.

LSP is not just "methods share the same name and return type." Yet do not invent performance, exception, or ordering rules absent from the real contract merely to make subtyping harder to pass.

## 12. When Is Inheritance Still a Reasonable Choice?

Inheritance can be right when there is **a meaningful abstraction, a stable contract, and variants that satisfy it**.

### 12.1. Implementations Sharing the Same Read Contract

~~~typescript
abstract class BaseDocumentReader implements DocumentReader {
  async read(id: string): Promise<Document | null> {
    return this.loadNormalized(
      normalizeDocumentId(id)
    );
  }

  protected abstract loadNormalized(
    normalizedId: string
  ): Promise<Document | null>;
}
~~~

A database reader and an archive reader **can** inherit from BaseDocumentReader if:

- Both uphold the **DocumentReader** contract.
- ID normalization and the shared read flow are genuinely stable.
- **loadNormalized** is a meaningful extension point with contract tests.
- Neither must override `read` to refuse or unexpectedly alter ID handling.
- The value of sharing implementation outweighs base-subclass coupling.

If shared code is only a few lines, direct implementation or composition may be simpler. **Correct subtyping** does not mean **mandatory implementation inheritance**.

### 12.2. Template Method When an Algorithm Skeleton Is a Shared Contract

A **Template Method** can help when implementations share the same sequence:

1. Validate input.
2. Normalize ID.
3. Call a defined retrieval hook.
4. Process result under the same rules.

Subclasses replace only clearly designed hooks. When using this technique, protect the **hook contract** and keep subclasses from altering whole-process invariants.

Avoid Template Method if every variant starts asking to skip validation, invoke hooks out of order, or override nearly the entire template. At that point, the abstraction is no longer genuinely shared.

### 12.3. Subtyping Does Not Require Inheriting a Concrete Class

In TypeScript, a class can **implements DocumentReader** without **extends** on any base class. That is **fulfilling an abstract contract** without coupling to a parent implementation.

In some languages, interfaces, protocols, or traits have distinct mechanisms. Distinguish **subtyping via interface/protocol** from **state/implementation inheritance** when comparing designs.

### 12.4. Do Not Confuse Every "Is-a" With Equal Capabilities

"An archive is a kind of storage" may be true for **object classification**, yet insufficient to conclude **an archive is a writable storage**. Base class names should accurately express the **guaranteed capability set**.

## 13. What Are the Costs of Inheritance for Code Reuse?

| Cost | Mechanism Creating Risk |
| --- | --- |
| **Implementation coupling** | Subclasses depend on protected methods/state and execution order in base. |
| **Fragile Base Class** | Changing base can break subclasses even when the public API is unchanged. |
| **Overly broad contract** | Subclasses forced to provide meaningless methods. |
| **"Patch-up" exceptions/no-ops** | Callers must inspect subtype or accept unexpected failures. |
| **Unneeded constructors/dependencies** | Subclasses must supply objects they never use. |
| **Hard to isolate in tests** | Testing subclasses requires setting up base side effects or state. |
| **Subtype branching** | Callers revert to if/instanceof, causing Repeated Conditionals. |
| **Spreading change history** | Editing a shared formula affects variants that have different policies. |

These costs are signals, not a verdict that all base classes are bad. A small hierarchy with clear invariants, contract tests, and stable change history can be sensible.

### 13.1. Protected Is Not "Good Enough Private"

In inheritance, **protected** allows subclasses to depend on state details. That can be an intentional extension API, yet it is also an implicit contract to maintain. If every subclass insists on writing many protected fields, re-examine **who truly owns the invariants**.

### 13.2. Same Code Does Not Mean Same Reason to Change

Two **formatAmount** methods may be character-for-character identical today while one belongs to tax invoicing and the other to shopping cart display. Merging them into a base class purely for syntactic similarity creates **false cohesion** when their rounding policies diverge.

Do not turn DRY into "every identical snippet must live in a superclass."

## 14. Five Questions When Reviewing an extends Relationship

1. **Contract:** What behaviors, states, and errors does the base promise?
2. **Substitution:** Are there real use cases accepting the base that work properly across every subclass?
3. **Overrides:** Does any subclass throw/no-op/tighten preconditions or drop postconditions?
4. **Reuse:** Is the shared part real domain behavior or just a utility function?
5. **Resilience:** If the base implementation changes, must subclasses change because protected details shifted?

If only question 4 explains the inheritance, try **composition or extraction** before deciding to keep it.

## 15. Common Alternatives

| Situation | Worth Trying | What to Avoid |
| --- | --- | --- |
| Only reusing a few validation/formatting functions. | Owned pure functions, suitable value objects. | A base class solely to hold static/protected helpers. |
| Need a shared stateful collaborator. | Composition via a clear interface. | Forwarding wrappers with no obligations. |
| Subclass lacks a capability of the base. | Split capability interfaces; move methods to the right interface. | Overriding to throw/no-op and forcing callers to instanceof. |
| Implementations truly share the same contract. | Interface/protocol; consider abstract base/Template Method. | Deep coupling to protected state. |
| Behavior changes dynamically at runtime. | Strategy or named policies, proper DI. | Subclass hierarchy for every flag combination. |
| Variants are independent combinations. | Composition along axes of variation. | Classes for every Cartesian product. |
| An external SDK needs contract translation. | Adapter at integration boundary. | Having domain classes inherit SDK classes to call a few helpers. |
| An object only has read capability. | DocumentReader or small read interface. | Advertising DocumentWriter then rejecting all writes. |

Simply replacing **extends** with **implements** is not enough: an overly broad interface or a concrete class full of throwing methods can still violate the contract.

## 16. Multiple Axes of Variation: Avoiding "Subclass Explosion"

Suppose a report export system has these axes:

- Format: **CSV**, **JSON**.
- Data source: **DB**, **file**.
- Mode: **compressed**, **plain**.

Creating a class for every combination:

~~~text
CsvDbCompressedExporter
CsvDbPlainExporter
CsvFileCompressedExporter
CsvFilePlainExporter
JsonDbCompressedExporter
...
~~~

The number of variants can become the product of choices across each axis, even though format, data source, and compression vary independently.

A composition design can express:

~~~typescript
interface ReportSource {
  load(): Promise<ReadonlyArray<Record<string, unknown>>>;
}

interface ReportFormatter {
  format(
    rows: ReadonlyArray<Record<string, unknown>>
  ): string;
}

interface Compressor {
  compress(text: string): Promise<Uint8Array>;
}
~~~

An application service can coordinate formatter, source, and optional compressor under explicit contracts. This exemplifies **separating independent axes of variation**.

However, do not create three interfaces solely because three flags have never been used independently. Base it on **confirmed variants and change needs**, avoiding Premature Generalization.

## 17. An Easily Misjudged Case: Overrides Adding Domain Conditions

Suppose **BasePaymentMethod.pay(amount)** promises to handle any positive integer amount within system limits. A **HighValueOnlyPaymentMethod** subclass rejects every amount below 1 million.

If callers use the base to pay 50,000, this subtype cannot substitute under the stated contract. You can address this via:

- **Eligibility policy** checked in the use case and compatible payment types.
- Extracting a more specific interface contract for high-value payments.
- Moving transaction limits into the **shared contract** if all implementations are allowed to reject under the same kind of rule.

Do not conclude "all different limits violate LSP." A **PaymentMethod** contract may state that **pay() returns a Declined result with a reason** for out-of-range transactions; multiple subtypes can then still comply. What decides is **the contract consumers are entitled to rely on**, not the syntax of throwing an exception.

## 18. Null Object, No-Op Overrides, and Dry Run: Do Not Judge Mechanically

A **NoopLogger** can validly implement a Logger interface, because logger contracts usually require only accepting log calls without promising durable storage of every message. By contrast, a **NoopPaymentProcessor** returning "success" without executing a financial transaction can be dangerous.

Similarly, **DryRunPublisher** can be valid if **its interface** represents anticipated outcomes and publishes dry-run semantics. It cannot automatically count as an implementation of a **Publisher** promising real event dispatch.

Evaluate **contract name, meaning of result, usage scenario, and consumers** together. A no-op is valid only when **empty behavior is inside the contract**, not because it is easy to mock.

## 19. Watch Out in TypeScript: extends, implements, and Structural Typing

TypeScript has traits worth noting when refactoring hierarchies.

### 19.1. extends Creates Class Inheritance

~~~typescript
class Base {
  greet(): string {
    return "hello";
  }
}

class Derived extends Base {}

const asBase: Base = new Derived();
~~~

The **extends** keyword enables **implementation reuse** and creates class inheritance. Callers see Derived as having Base's inherited members; the compiler does not verify **semantic promises** beyond types.

### 19.2. implements Checks Only Static Contract Shape

~~~typescript
interface Greeter {
  greet(): string;
}

class FriendlyGreeter implements Greeter {
  greet(): string {
    return "hello";
  }
}
~~~

**implements** does not force implementation inheritance. An implementation can still return semantically wrong strings even when typechecking succeeds. Contract tests remain necessary.

### 19.3. Structural Typing and Casts

TypeScript normally evaluates compatibility by **member structure**. A class not declaring `implements` can still match an interface if its methods match; conversely, **any** and assertions can bypass static checks.

Therefore:

- Define small capability-based interfaces so callers do not see unneeded methods.
- Run typecheck in CI with strict checking enabled.
- Do not use **as DocumentWriter** to force ArchiveDocumentReader into a writer.
- Validate runtime data at boundaries; interfaces do not validate JSON, DB records, or external plugins.
- Write contract tests for **semantics**, rather than relying solely on compile errors.

### 19.4. Override Is a Review Signal, Not Proof

The **override** keyword clarifies that a subclass method overrides a base member and helps the compiler catch some typos. Yet TypeScript cannot deduce that an override throws for every input and thus breaks LSP.

When using inheritance, review each override for **preconditions, postconditions, invariants, and side effects**.

## 20. Process for Refactoring a Suspicious Hierarchy

### Step 1 — Rewrite the Contract at the Behavioral Level

Do not start with a new UML diagram. Ask what callers of **EditableDocumentStore** are entitled to expect from **read/save**, valid data, errors, and write durability. Record which parts ReadOnlyArchive can actually satisfy.

### Step 2 — Build a Capability Matrix

| Type | Read | Save | Real Shared Needs |
| --- | --- | --- | --- |
| DatabaseDocumentRepository | Yes | Yes | Normalize ID/document; read/write via gateway |
| ArchiveDocumentReader | Yes | No | Normalize ID/document; read snapshots |
| SearchIndexReader (if any) | Yes under specific contract | No | May share only ID normalization |

Do not automatically assume every "storage" implementation must save. For a search index, confirm whether **read returns the same DocumentReader semantics**; if it returns only partial documents, a different interface may be needed.

### Step 3 — Find Abnormal Override Behavior

Check overrides that throw/no-op, methods returning fake defaults, code relying on protected members, constructors demanding unused dependencies, and `instanceof` checks. Record **concrete evidence**, not just line counts.

### Step 4 — Write Characterization and Contract Tests

Test valid base calls, error cases, boundary data, and side effects. If legacy code has bugs, classify **bug fixes** separately; do not lock every broken behavior into a permanent contract.

### Step 5 — Split Capabilities by Use Case

Create **DocumentReader** and **DocumentWriter** when each has real consumers; use cases take only the capabilities they need. Avoid creating dozens of one-method interfaces lacking clear boundaries or reasons to change.

### Step 6 — Extract Shared Code

Move validation/normalization into **pure functions, value objects, or collaborators** as scope warrants. Avoid making a subclass inherit a writable gateway solely to use a read function.

### Step 7 — Implement Types Under the New Contracts

DatabaseDocumentRepository has read/save; ArchiveDocumentReader has only read. Do not let an implementation declare DocumentWriter and always throw UnsupportedOperation for valid inputs.

### Step 8 — Migrate Callers and Handle Compatibility

Switch read-only sites to DocumentReader, and write sites to DocumentWriter. If EditableDocumentStore is a published public API, evaluate temporary adapters/wrappers, deprecation, or versioning. Never remove old class names before assessing external consumers.

### Step 9 — Verify Persistence and Concurrency

If save uses revisions, verify gateway optimistic locking/transactions. Refactoring types and inheritance relationships **does not guarantee** atomic updates across multiple writers.

### Step 10 — Measure Maintenance Benefits

Confirm the archive no longer carries a fake gateway or throwing overrides; write callers cannot receive an archive through type-safe APIs; normalization has one clear owner; changing archive reads no longer touches DB writes. If composition only makes code harder to trace, reassess the abstraction level.

## 21. Compatibility Notes When Moving Away From Inheritance

### 21.1. APIs and Assignability Are Part of the Contract

If external libraries declare:

~~~typescript
function processStore(
  store: EditableDocumentStore
): Promise<void> {
  // ...
  return Promise.resolve();
}
~~~

removing the parent class or switching to small interfaces can keep external code from **compiling**, even when internal behavior is cleaner. Plan versioning and consumer support.

### 21.2. Serialization/Deserialization May Be Affected

Some systems persist **class names**, type discriminators, or base/subclass state in data. Changing hierarchies can necessitate storage migrations or message contract updates. Do not assume every **extends → implements** change is strictly internal.

### 21.3. Reflection, DI, and Plugins

Frameworks may use constructors, decorators, metadata, registration, or reflection to discover subclasses. When splitting inheritance, inspect the **composition root and plugin contracts**. A subclass with few methods may still be an active extension point with real consumers.

### 21.4. Do Not Mix Architectural Changes With Business Policy Changes

If ReadOnlyArchive previously received special handling on save, the new decision is **not exposing save**. That improves types/capabilities yet can change public signatures. If you also alter error messages, permissions, or revision logic, document those changes separately with distinct tests.

## 22. Pitfalls When "Favoring Composition"

### 22.1. Forwarding-Only Wrappers

~~~typescript
class DocumentRepositoryManager {
  constructor(private readonly repository: DocumentRepository) {}

  read(id: string) {
    return this.repository.read(id);
  }

  save(document: Document) {
    return this.repository.save(document);
  }
}
~~~

If the manager protects no contract, policy, or boundary of its own, it may just be a **Middle Man**. Removing bad inheritance is no reason to add a new wrapper.

### 22.2. Service Locator Instead of Explicit Constructor Dependencies

~~~typescript
// Discouraged concept example:
class ArchiveConsumer {
  read(id: string) {
    // Implicitly pulls dependency from a global service locator.
  }
}
~~~

If a design drops **extends** only to pull services from a global service locator, coupling remains—just harder to see. Composition helps when dependencies are **explicitly declared, controlled, and clearly owned**.

### 22.3. Creating Interfaces for Every One-Line Helper

A stable pure function often needs no interface, class, registry, factory, or strategy. Create abstractions only when there is a contract, multiple implementations, or real testing/lifecycle needs.

### 22.4. Splitting Capabilities While Use Cases Still Take the Concrete Type

If a read-only use case still takes **DatabaseDocumentRepository** even after DocumentReader exists, dependencies have not improved. Renaming interfaces is not enough; **consumer signatures** must reflect the minimal capability genuinely needed.

### 22.5. Dumping All Behavior Into a "Utility Class"

A **DocumentUtils** file holding serialization, network retries, permissions, validation, and logging can become a **Large Class** with multiple reasons to change. Place shared code by **responsibility**, not in one bucket just because the base class is gone.

## 23. Distinguishing Related Code Smells

| Code Smell | Relationship |
| --- | --- |
| **Refused Bequest** | Subclass does not want or cannot provide inherited members/contracts. Often a direct symptom of inappropriate inheritance. |
| **Duplicate Code** | Pressure to deduplicate can motivate creating the wrong superclass. Merge only logic sharing semantics and reason to change. |
| **Speculative Generality** | Creating base classes/hooks for variants lacking real consumers or needs. |
| **Middle Man** | Switching from inheritance to composition while adding forwarding-only wrappers. |
| **Feature Envy** | Callers read deep into protected/public fields to apply rules belonging to another class. |
| **Large Class** | Base class accumulates enough behavior to serve every subclass, gaining many reasons to change. |
| **Repeated Conditionals** | Callers repeatedly use instanceof to dodge unsupported methods. |
| **Shotgun Surgery** | Changing the base implementation forces edits across many subclasses. |
| **Primitive Obsession** | A hierarchy passes around raw strings/numbers lacking invariants; value objects sometimes solve this better than superclasses. |
| **Misplaced Behavior** | Behavior placed in a base class solely for subclass reuse despite belonging to a different domain owner. |

Do not try to fix every smell simultaneously. Trace **the path from evidence to risk**, then choose the smallest change backed by tests.

## 24. Case Exercises

### Case A — Read-Only Archive Inherits From Writable Store

Archive inherits EditableDocumentStore to reuse read(), while save() always throws.

**Analysis guide:** Inspect the parent contract. If save is a promised capability, Archive cannot substitute. Split DocumentReader and DocumentWriter; reuse normalization via pure functions or collaborators. Test reader jointly, writer separately.

### Case B — Two Reports Share a Formatter

CsvReport and HtmlPreview both need **normalizeTitle**. The team creates **BaseExportJob** with export() and lets HtmlPreview override export() to throw.

**Analysis guide:** Only a helper needs reuse; there is no true subtype. Extract a formatter/value object instead of making preview inherit export job.

### Case C — Logger Writes Nothing

NoopLogger implements log() without persisting messages. A reviewer concludes it always violates LSP.

**Analysis guide:** Insufficient evidence. If Logger only promises accepting calls and the system allows a discard sink, a no-op is valid. If durable auditing is promised, a no-op is inadequate. Check the concrete contract.

### Case D — Base Payment Permits Any Positive Amount

A subclass accepts only transactions of 1 million or more, yet gets passed to callers legitimately sending 50,000.

**Analysis guide:** Stronger precondition violating the assumed contract. Extract an eligibility policy, use a dedicated contract type, or verify that refusal is already an outcome allowed by the base.

### Case E — Two Readers Sharing the Same Contract

Both DB reader and archive reader look up by ID, return Document or null, and have no save. Both want to share ID normalization.

**Analysis guide:** Both are valid subtypes of DocumentReader. They can implement the interface independently and call a shared function; an abstract BaseDocumentReader/Template Method can also work if the sequence and hooks are truly stable. Using `extends` is not mandatory.

### Case F — Subclass Writes Directly to Protected Field

BaseAccount checks non-negative balances in withdraw(), while VipAccount writes directly to **protected balance = -100** to grant credit.

**Analysis guide:** The base invariant is broken. If VIP allows negative balances within a limit, model credit explicitly or establish a broader verified base contract; do not expose protected fields to bypass guards.

### Case G — Multiple Feature Flags Create a Class Tree

An exporter has two formats, three data sources, and two compression modes; the team creates 12 combination subclasses.

**Analysis guide:** Axes may be independent; consider composing strategies around real responsibilities. Yet do not build a dynamic framework if variants are few, fixed, and clear with simple configuration.

### Case H — Save Error From Network

DatabaseDocumentRepository implements save(), occasionally rejecting with **NETWORK_TIMEOUT**. A reviewer claims it cannot be a DocumentWriter because it throws.

**Analysis guide:** Incorrect if I/O failures lie within DocumentWriter's contract. Distinguish anticipated errors from an implementation that fails to provide write capability altogether.

### Case I — Interface Changes While External Plugins Use It

An SDK exposes abstract class StoragePlugin; dozens of external plugins extend it. The team wants to delete the base immediately because many subclasses do not need a helper.

**Analysis guide:** Check contracts/versions and external consumers. Design new interfaces, forwarding adapters, and a deprecation plan; do not break public APIs based solely on the current repository.

### Case J — Duplicate Code With Different Policies

Two invoice types both have **formatAmount()**, currently written identically, yet one obeys tax rules while the other displays in UI.

**Analysis guide:** Verify whether they share a reason to change. Merging into a superclass for syntactic similarity can couple two future-independent policies.

### Case K — Subclass Overrides Every Method

Class **BatchReadOnlyClient** inherits **FullStorageClient**, overriding nearly the entire write API to no-op or throw, keeping only fetch.

**Analysis guide:** Strong **Refused Bequest** signal. Split capabilities, supply a reader interface, and drop write dependencies from its constructor if unneeded.

### Case L — Read-Only Case Explicitly Covered by Parent Contract

Interface **StorageSession** specifies **tryWrite()** returns a Result with **Unsupported** as a valid outcome handled by all callers. A read-only implementation always returns Unsupported.

**Analysis guide:** May comply with LSP **under that contract**. Still check whether the interface is too wide and forces callers into unnecessary branches. Do not apply a blanket heuristic "Unsupported means bad subtype" when the real contract differs.

### Case M — Composition With a Middle Man

After dropping extends, the team adds **ArchiveManager → ArchiveReader → ArchiveGateway**, where the first two merely forward calls without validation, policy, or contract.

**Analysis guide:** Remove the valueless wrapper and inject DocumentReader at the right boundary. Composition does not exempt a design from coupling and responsibility checks.

### Case N — Static Types Allow It, Runtime Breaks

A class implements DocumentWriter with save() returning Promise.resolve() without saving anything. TypeScript accepts it.

**Analysis guide:** Valid syntax does not guarantee postconditions. Write contract tests using storage fakes/integration tests to protect caller expectations.

## 25. Checklist When Reviewing Inheritance

Before approving an **extends** relationship, check:

- **Contract:** What capabilities and states does the base actually promise?
- **Subtyping:** Can every subclass be used wherever the base is accepted under those promises?
- **Preconditions:** Does the subclass reject additional inputs that the base accepts?
- **Postconditions:** Does the subclass weaken results or drop promised side effects?
- **Invariants:** Is there a path mutating protected fields that bypasses base validation?
- **Errors:** Are errors from missing capability distinguished from contract-valid errors?
- **Purpose of extends:** Is it sharing a genuine abstraction or just reusing a few helpers?
- **Coupling:** Would changing the base's protected implementation force edits across many subclasses?
- **Consumers:** Are there `instanceof`/casts dodging subtypes that lack a method?
- **Alternatives:** Would capability interfaces, pure functions, value objects, or composition suffice?
- **Template Method:** If keeping inheritance, is there a truly shared flow and stable hooks?
- **Tests:** Are there contract tests across implementations plus boundary, error, and side-effect tests?
- **Compatibility:** Will changing this affect public APIs, serialization, DI, and external plugins?
- **Effectiveness:** Does the change reduce invalid paths, reduce coupling, and clarify responsibilities?

A refactoring proposal might read:

> **Signal:** ReadOnlyArchive extends EditableDocumentStore just to reuse read()/normalizeId(), while overriding save() to always throw ARCHIVE_IS_READ_ONLY.  
> **Affected contract:** Callers receiving EditableDocumentStore are entitled to save valid documents. ReadOnlyArchive does not provide that capability.  
> **Plan:** Split DocumentReader and DocumentWriter. DatabaseDocumentRepository implements both; ArchiveDocumentReader implements only DocumentReader. Place normalizeDocumentId/normalizeDocument in an owned module.  
> **Verification:** Run DocumentReader contract on both database and archive; run DocumentWriter contract on database; verify invalid inputs, whitespace IDs, read outputs, written data, and errors.  
> **Dependencies:** Archive no longer needs a fake MutableDocumentGateway.put or a throwing save override.  
> **Compatibility:** Audit legacy class consumers, public SDK/DI/serialization, and keep adapters if necessary.  
> **Criteria:** Read-only callers work with both; write callers cannot be passed an archive as a writer in typechecked code; no useless intermediate wrappers added.

## Conclusion

**Inappropriate Inheritance** appears when an **extends** relationship is chosen purely for convenient **implementation reuse**, while the subclass cannot uphold the parent's behavioral promises. Signs like throwing overrides, no-ops, **instanceof** checks, or fake write dependencies inside a read-only class usually indicate a **flawed capability model**, not simply a missing helper.

Keep the distinction crisp: **subtyping** concerns **contractual substitutability**, whereas **code reuse** can be solved with pure functions, value objects, composition, delegates, or a proper abstract base. Inheritance still belongs where subclasses share a stable contract, honor LSP, and gain real value from a shared template.

**The goal of refactoring is not to erase every inheritance relationship, but to ensure every type advertises accurate capabilities, every caller can rely on its contract, and shared code creates no unnecessary dependencies, exceptions, or invalid states.**
