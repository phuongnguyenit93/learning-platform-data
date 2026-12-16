# Detecting Methods Disabled or Throwing Errors to Avoid the Parent Class Contract

> **Chapter:** Inappropriate Inheritance  
> **Focus:** A subclass inherits methods whose contract it **cannot fulfill properly**, then overrides them to **throw "not supported"**, **do nothing**, or **return a fake value**. This lesson trains you to read the **parent class's promises**, identify **Refused Bequest** and the risk of violating the **Liskov Substitution Principle (LSP)**, verify with behavioral tests, and choose capability splitting, composition, adapters, or revising inheritance boundaries. Do not conclude that every throw or every override is a code smell.

## Learning Objectives

After this lesson, you can:

1. Explain **Inappropriate Inheritance** and **Refused Bequest** when a subclass must disable part of the interface or behavior published by its parent class.
2. Distinguish **an operation unsupported by the subclass for all valid inputs** from **conditional domain errors** allowed by the shared contract, such as locked documents, missing permissions, or temporary backend disconnection.
3. Read contracts in terms of **preconditions, postconditions, invariants, errors, and side effects**; check whether a subclass can be used where the parent is expected while preserving valid expectations.
4. Spot overrides that **throw**, **no-op**, **return default null/false**, **hide errors**, **call super and undo the result**, or mutate wrong data just to evade an unsuitable obligation.
5. Choose a minimal change: **Extract Interface**, **Interface Segregation**, **Replace Inheritance with Delegation/Composition**, **Move Method**, **Adapter**, **State/Policy**, or keeping inheritance when the contract holds.
6. Protect behavior with **contract tests, regression tests, caller checks, error checks, state, concurrency, and public API checks**, rather than deleting a method and calling the refactor complete.

## 1. When a Subclass "Refuses" Part of Its Parent's Capabilities

An inheritance relationship usually means: **if a function accepts a parent-typed object, it can use a child-typed object through the parent's contract**.

~~~typescript
abstract class DocumentStore {
  abstract get(id: string): Promise<DocumentSnapshot | null>;
  abstract put(document: DocumentSnapshot): Promise<void>;
  abstract remove(id: string): Promise<void>;
}
~~~

If **DocumentStore** promises that a valid **put** saves content and a successful **remove** makes the document absent from the store, a **ReadOnlyDocumentStore** subclass has a problem when it must do the following:

~~~typescript
class ReadOnlyDocumentStore extends DocumentStore {
  async get(id: string): Promise<DocumentSnapshot | null> {
    // Read from storage...
    throw new Error("Example only");
  }

  async put(_document: DocumentSnapshot): Promise<void> {
    throw new Error("Unsupported operation");
  }

  async remove(_id: string): Promise<void> {
    // Does nothing, yet the Promise still resolves successfully!
  }
}
~~~

The snippet above is only to spot the design smell, not a complete implementation. To a consumer receiving **DocumentStore**, the method signatures state that **read, write, and delete** are all published capabilities. In reality, the subclass **has no write/delete capability**:

- **put** always refuses regardless of how valid the input is.
- **remove** reports completion without deleting, creating **false success**.
- Callers cannot deduce this from the **DocumentStore** type and may suffer runtime errors or data corruption.

This is a classic example of **Refused Bequest**: the subclass does not want or cannot accept part of its behavioral/interface "bequest" from the parent, yet remains bound by the inheritance relationship.

### 1.1. The Code Smell Lies in the Conflict Between Type and Contract

The **extends** keyword is not inherently wrong. The issue is **the subclass claiming membership in a group with a capability it cannot perform under the same rules**.

| Sign | Potential Harm | Why Verification Is Needed |
| --- | --- | --- |
| Override always **throws "NotSupported"** for valid inputs. | Parent-class clients hit unexpected failures when swapping implementations. | Does the parent method really promise to support the operation? |
| Empty override (**no-op**) for a command. | Callers believe state changed when nothing actually changed. | Is a no-op permitted by the contract? |
| Override returns **false/null/[]** instead of computing the real result. | Consumers interpret it as a valid business outcome. | Does the sentinel have official meaning, or is it hiding missing capability? |
| Override calls **super** and intentionally discards/reverses the effect. | Actual behavior diverges from parent contract with hidden side effects. | Is there a domain reason and test, or just avoiding an obligation? |
| Subclass must add **supported=false** flags for most methods. | One interface carries multiple capabilities that do not coexist. | Can it be split into smaller contracts? |
| Callers repeatedly check **instanceof** and skip calling methods. | Callers are compensating for broken substitutability. | Are responsibilities divided properly or not? |

### 1.2. Not Every Throwing Override Is a Violation

~~~typescript
class Account {
  withdraw(amountVnd: number): void {
    if (amountVnd <= 0) throw new Error("Invalid amount");
    if (!this.hasSufficientFunds(amountVnd)) {
      throw new Error("Insufficient funds");
    }
    // Update balance per contract.
  }
}
~~~

In this example, **Invalid amount** and **Insufficient funds** are conditional errors of a **supported withdraw** operation. If those cases **already belong to the contract** that callers know and handle, throwing is valid.

By contrast, a **ReadOnlyAccount** subclass that always throws **Unsupported withdrawal** for every positive amount, every valid state, and every authorized caller **fails to provide** the capability advertised by the parent type.

**The key question is not "does it throw?" but "can the object properly execute a valid call under the circumstances the parent contract promises?"**

## 2. Read the Parent Contract Before Calling an Override a Code Smell

A signature like **remove(id): Promise<void>** only expresses **call shape**, not full postconditions. To identify inappropriate inheritance, establish the **behavioral contract**.

### 2.1. Four Parts to Record

| Contract Component | Question | Example in DocumentStore |
| --- | --- | --- |
| **Precondition** | When is the caller allowed to execute? | Valid ID; caller has permission; document is in a deletable state. |
| **Postcondition** | If the call succeeds, what is true? | Once **remove(id)** completes, **get(id)** returns null in the example's store model. |
| **Invariant** | What must always hold? | Do not return snapshots exposing internal mutable references; document ID stays consistent. |
| **Errors/side effects** | Which errors are allowed? When does data change? | Permission, storage, and conflict errors handled per contract; never report success if not deleted. |

When a subclass overrides **remove** to a **no-op** while still resolving successfully, it **weakens the postcondition**: callers may find the document still present after an operation reported as complete.

When a subclass always refuses **put** because it is "read only," it **adds a global restriction** that the **DocumentStore** type never published as an optional capability.

### 2.2. Liskov Substitution Principle (LSP) in This Lesson's Context

Intuitively: **if code is correct when working with a parent-typed object through its contract, substituting a subclass must not break those valid expectations**.

Points to retain:

1. A subclass must not **require stronger preconditions** in ways not permitted by the parent contract.
2. A subclass must not **promise weaker postconditions** when reporting success.
3. A subclass must preserve the **shared invariants** that consumers of the parent class rely upon.
4. Error reporting and observable side effects must obey **the contract**, not merely compile cleanly.

This is a heuristic about **behavioral subtyping**, not a rule that all subclasses must implement the same algorithm or have identical performance. An **InMemoryDocumentStore** and a **DatabaseDocumentStore** can differ in storage, latency, and retries, while both executing **get/put/remove** faithfully under the defined contract for the supported scope.

### 2.3. TypeScript Does Not Verify Behavioral LSP

~~~typescript
class FakeSuccessStore extends DocumentStore {
  async get(_id: string) { return null; }
  async put(_document: DocumentSnapshot) {
    // Allowed by TypeScript: Promise<void> still resolves.
  }
  async remove(_id: string) {
    // A no-op also satisfies the signature, but breaks the postcondition.
  }
}
~~~

TypeScript checks types, overrides, and member shapes; it **cannot prove** that a save/delete method actually changes data. **override** (with matching compiler settings) verifies that a method overrides a parent method, not that the runtime contract holds.

Hence we need **shared contract tests**, tests of each implementation's real behavior, and dependency structure checks.

## 3. Distinguishing Valid Errors From "Refused Bequest" Behavior

| Situation | Necessarily Inappropriate Inheritance? | Analysis |
| --- | --- | --- |
| **put** rejects a document with a blank ID per parent validation. | No. | Shared precondition is not met. |
| **remove** is rejected when the caller lacks permission, and the parent published permission requirements. | Not automatically a smell. | Error belongs to security contract; operation is still supported when authorized. |
| **get** throws when the database loses connection. | Not automatically a smell. | Infrastructure errors can happen in any implementation and need contract handling. |
| ReadOnlyStore's **put** always throws for all valid documents and valid permissions. | Very strong suspect. | Subclass lacks the write capability the parent type promises. |
| ReadOnlyStore's **remove** resolves while the document remains. | Violation if parent postcondition promises deletion. | False success causes more dangerous consequences than a clear throw. |
| **remove** on a non-existent document is a no-op returning success. | Can be valid. | An **idempotent** delete contract may permit the already-absent state. |
| NullNotifier's **send** sends nothing, and its contract only requires "no side effects." | Can be valid. | No-op is published and consumers are not promised actual delivery. |
| A subclass returns null when data is missing and the parent permits null. | Can be valid. | Null is a domain result, not escaping computation. |
| A parser subclass does not support a grammar that the base parser promises to support for all valid inputs. | Suspicious. | Narrowed the parser's input domain in ways consumers cannot predict. |

### 3.1. Is "Read-Only" a State or a Different Capability?

The same phrase **read-only** can mean very different things:

- A locked document: **the store still has write capability**, but current policy forbids editing that document.
- A storage connection that lost write permissions: **the store supports writing per contract**, but an infrastructure permission failure causes the call to fail.
- An archive **designed read-only from the start**: it cannot and does not intend to provide **put/remove**.

Only the third case is an appropriate example for **not inheriting an interface containing full write/delete operations**. The first two need proper state/error/authorization modeling rather than creating a subtype solely to refuse calls.

### 3.2. A Valid No-Op Must Not Promise What It Does Not Perform

A default event handler doing nothing can be valid if the contract states **"optional hook when the event occurs."** A **remove** method, however, can mean **delete and confirm**. Identical empty method bodies can carry completely different design meanings.

If the contract permits doing nothing while staying correct (for instance, deleting an ID that is already absent), test by **final state**, not by how many commands executed.

## 4. Running Example: Read-Only Document Store Forced to Inherit Write Privileges

Suppose a learning platform has document stores consisting of:

- **Editable internal store:** reads, saves, and deletes documents.
- **Read-only archive store:** reads historical document snapshots; does not allow writes or deletes.

These are two **intentionally distinct capabilities**. The problem arises when both must inherit from a base class promising **read, write, and delete**.

### 4.1. Illustrative Contract to Preserve During Refactoring

1. A document has **id**, **body**, and **version**; assume inputs are already validated for ID, version, and body size.
2. **get(id)** returns a **copy** of the document or null if nonexistent.
3. **put(document)** on a writable store saves the snapshot; after successful completion, **get(id)** returns the same saved fields.
4. **remove(id)** on a deletable store makes the document absent upon completion. Deleting an already-absent ID may succeed under the example's **idempotent** semantics.
5. **The archive store** supports only **get**, preserving source data; it has no write/delete operations.
6. This lesson uses single-process in-memory stores for illustration; it does not model database transactions, cross-process concurrency, eventual consistency, authorization, or network errors.
7. With real storage, success postconditions and consistency levels **must be verified against the API**; do not assume every remote store provides immediate read-after-write.

These assumptions form a **concrete pedagogical contract**, not a description of every real storage system.

### 4.2. Data Types

~~~typescript
type DocumentSnapshot = Readonly<{
  id: string;
  body: string;
  version: number;
}>;

const seedDocument: DocumentSnapshot = {
  id: "lesson-42",
  body: "# Lesson",
  version: 1
};
~~~

**Readonly<T>** in TypeScript prevents certain assignments through a reference of that type; it **does not automatically clone or freeze objects at runtime**. Both stores below copy data on write and read to prevent callers from mutating stored values via aliases.

### 4.3. Before Refactoring: Base Class Promises Too Much

~~~typescript
abstract class DocumentStoreBefore {
  abstract get(id: string): Promise<DocumentSnapshot | null>;
  abstract put(document: DocumentSnapshot): Promise<void>;
  abstract remove(id: string): Promise<void>;
}

class MutableDocumentStoreBefore extends DocumentStoreBefore {
  private readonly data = new Map<string, DocumentSnapshot>();

  async get(id: string): Promise<DocumentSnapshot | null> {
    const doc = this.data.get(id);
    return doc ? { ...doc } : null;
  }

  async put(doc: DocumentSnapshot): Promise<void> {
    this.data.set(doc.id, { ...doc });
  }

  async remove(id: string): Promise<void> {
    this.data.delete(id);
  }
}

class ArchivedDocumentStoreBefore extends DocumentStoreBefore {
  constructor(
    private readonly data: ReadonlyMap<string, DocumentSnapshot>
  ) {
    super();
  }

  async get(id: string): Promise<DocumentSnapshot | null> {
    const doc = this.data.get(id);
    return doc ? { ...doc } : null;
  }

  async put(_doc: DocumentSnapshot): Promise<void> {
    throw new Error("Unsupported operation: archive is read-only");
  }

  async remove(_id: string): Promise<void> {
    // Disabled to fit the requirement "archive cannot be deleted."
    // Yet the method still resolves as if it deleted.
  }
}
~~~

**Both subtypes compile** because both provide the parent's method signatures. Yet only MutableDocumentStoreBefore fulfills the full contract. ArchivedDocumentStoreBefore is essentially just a **DocumentReader**, not a read/write/delete **DocumentStore**.

### 4.4. Failures Exposed in Consumers of the Parent Class

~~~typescript
async function replaceDocumentBefore(
  store: DocumentStoreBefore,
  document: DocumentSnapshot
): Promise<void> {
  await store.put(document);
  // Consumer expects that if put succeeds, the document is saved.
}

async function deleteDocumentBefore(
  store: DocumentStoreBefore,
  id: string
): Promise<void> {
  await store.remove(id);
  // Consumer expects id to be absent.
}
~~~

If MutableDocumentStoreBefore is passed, both use cases match assumptions. If ArchivedDocumentStoreBefore is passed:

- **replaceDocumentBefore** receives an **Unsupported operation** rejection even for valid documents.
- **deleteDocumentBefore** finishes **without error**, yet the archived document still exists.

The method types and parent class name led callers to believe both implementations share the same capabilities. Before fixing, double-check **the parent class's promise**: if the real contract states "put/remove may be unsupported; check capability first," that is a different API and the LSP judgment changes accordingly. In this lesson, the contract is assumed to **promise all three operations**.

### 4.5. Risk Diagram

~~~mermaid
flowchart TD
  A["DocumentStoreBefore\nget + put + remove"] --> B["MutableDocumentStoreBefore"]
  A --> C["ArchivedDocumentStoreBefore"]
  B --> D["get / put / remove honor contract"]
  C --> E["get works"]
  C --> F["put always throws"]
  C --> G["remove no-op reports false success"]
  H["Caller accepting DocumentStoreBefore"] --> A
  G --> I["Data remains after a successful delete call"]
~~~

The core issue is not the number of methods in the subclass, but **the parent type advertising capabilities absent in the subclass**.

## 5. Writing Tests to Expose the Bug Before Changing Structure

### 5.1. Tests Proving the Incompatibility

~~~typescript
// Jest/Vitest. Tests based on the classes in Section 4.
describe("inheritance that refuses write/delete behavior", () => {
  it("allows mutable store to fulfill the parent contract", async () => {
    const store: DocumentStoreBefore =
      new MutableDocumentStoreBefore();

    await store.put(seedDocument);
    expect(await store.get(seedDocument.id))
      .toEqual(seedDocument);

    await store.remove(seedDocument.id);
    expect(await store.get(seedDocument.id)).toBeNull();
  });

  it("archive rejects a valid put from a parent-typed caller", async () => {
    const archive: DocumentStoreBefore =
      new ArchivedDocumentStoreBefore(new Map());

    await expect(archive.put(seedDocument))
      .rejects.toThrow("Unsupported operation");
  });

  it("archive silently ignores remove although caller sees success", async () => {
    const archive: DocumentStoreBefore =
      new ArchivedDocumentStoreBefore(
        new Map([[seedDocument.id, seedDocument]])
      );

    await archive.remove(seedDocument.id);

    // Should be null under DocumentStoreBefore's contract,
    // yet archive still returns the document.
    expect(await archive.get(seedDocument.id))
      .toEqual(seedDocument);
  });
});
~~~

The third test is a **symptom reproduction test**, not a test confirming a good contract: it records what is **currently wrong** in the old code. After refactoring, archives are no longer passed to **consumers requiring remove**, so there is no need to keep "no-op delete" as a valid requirement.

### 5.2. Reading Final State Instead of Only Testing for No Throw

~~~typescript
// Weak check:
await expect(store.remove(id)).resolves.toBeUndefined();

// Postcondition check for the example's synchronous store:
await store.remove(id);
expect(await store.get(id)).toBeNull();
~~~

The weak test proves only that the Promise resolves; a no-op passes it. The second test verifies **the promised outcome**. With an eventually consistent backend, define the observable state and test against the real consistency policy rather than blindly enforcing read-after-write.

### 5.3. Distinguishing Valid Error Tests From Missing-Capability Tests

A writable store can throw for **invalid document**, **no permission**, **version conflict**, or **storage unavailable**. If an error is part of the contract, that path should be tested—not used as a reason to exclude the store from the shared type.

In contrast, an archive **incapable of providing put/remove under any valid condition** reveals that the capability was misdeclared.

## 6. Diagnosing From Code and Caller Behavior

### 6.1. Override Patterns Worth Reading Carefully

~~~typescript
override put(_doc: DocumentSnapshot): Promise<void> {
  throw new Error("Not implemented");
}

override remove(_id: string): Promise<void> {
  return Promise.resolve(); // no-op
}

override canUpdate(_id: string): boolean {
  return false; // could be a real rule, or hiding missing capability
}
~~~

**Do not conclude automatically from a pattern.** For each method, check:

1. What does the parent **promise** in comments/tests/API?
2. Is **false** a legitimate query result, or does the subclass always return false to avoid handling it?
3. Is **Not implemented** temporary in unfinished code, or a permanent read-only design?
4. Do any consumers assume a successful call means state changed?
5. Are there **permission or state** constraints belonging to the shared contract?

### 6.2. Caller Code Forced to Check the Subclass Type

~~~typescript
async function maybeDelete(
  store: DocumentStoreBefore,
  id: string
): Promise<void> {
  if (store instanceof ArchivedDocumentStoreBefore) {
    return; // Caller knows the subclass and avoids the parent method.
  }
  await store.remove(id);
}
~~~

**instanceof** is not inherently wrong: at a boundary dispatching between implementations, it can make sense. Yet if many use cases accept **DocumentStoreBefore** and each must guard against archive before calling **remove**, the parent type no longer expresses the capability the use cases need.

A similar sign is **try/catch** solely to swallow **UnsupportedOperationError**:

~~~typescript
try {
  await store.put(document);
} catch (error) {
  if (isUnsupportedOperation(error)) {
    // Ignore and continue as if saved successfully.
  } else {
    throw error;
  }
}
~~~

The snippet above is a **counterexample sketch**: **isUnsupportedOperation** would need to be defined in a real system. The problem is the caller **using errors as capability probes** and **treating a skipped save as a success**, which can corrupt the use case. If an operation is optional under the contract, define an explicit policy for unsupported outcomes and subsequent behavior.

### 6.3. Behavior Discarded Rather Than a Method Missing

A subclass might not omit a method override, yet call the inherited method and intentionally invert the result, restore state afterward, or return an inaccurate "success" object. That can still be Refused Bequest if **the shared contract is broken**, even without any **NotSupported** text.

### 6.4. Number of Overrides Is Only a Clue

A subclass overriding many methods **to swap algorithms** while preserving the contract can be completely sound. A subclass overriding **one** critical method to a no-op can be dangerous if that method is **confirmPayment**, **deletePersonalData**, **releaseLock**, or **auditEvent**.

Judge by **the criticality of the postcondition**, not the override count.

## 7. Refactoring Approach: Splitting the Promised Capabilities

For a read-only archive, an all-powerful **DocumentStore** inheritance relationship is the wrong abstraction. Real consumers need small capabilities:

~~~typescript
interface DocumentReader {
  get(id: string): Promise<DocumentSnapshot | null>;
}

interface DocumentWriter {
  put(document: DocumentSnapshot): Promise<void>;
}

interface DocumentRemover {
  remove(id: string): Promise<void>;
}
~~~

Splitting **Reader/Writer/Remover** is chosen here because **read**, **save**, and **delete** use cases operate independently. Not every application needs to split into three interfaces: if writing and deleting always form one unified capability, a **MutableDocumentStore** or **DocumentCommands** may fit better. Boundaries must follow **real substitutability needs**.

### 7.1. Mutable Store Supports All Three Capabilities

~~~typescript
class InMemoryDocumentStore
  implements DocumentReader, DocumentWriter, DocumentRemover {
  private readonly data = new Map<string, DocumentSnapshot>();

  async get(id: string): Promise<DocumentSnapshot | null> {
    const doc = this.data.get(id);
    return doc ? { ...doc } : null;
  }

  async put(document: DocumentSnapshot): Promise<void> {
    this.data.set(document.id, { ...document });
  }

  async remove(id: string): Promise<void> {
    this.data.delete(id);
  }
}
~~~

This class **has all three capabilities**, so consumers can use it wherever reading, writing, or deleting is required. If a real DB with transactions is used, add consistency, versioning, authorization, and errors per contract; do not infer from an in-memory example that every backend automatically handles those correctly.

### 7.2. Archive Store Supports Only Reading

~~~typescript
class ArchivedDocumentReader implements DocumentReader {
  private readonly data: ReadonlyMap<string, DocumentSnapshot>;

  constructor(source: ReadonlyMap<string, DocumentSnapshot>) {
    // Snapshot on creation: do not retain mutable arrays/maps/objects from caller.
    this.data = new Map(
      [...source].map(([id, doc]) => [id, { ...doc }])
    );
  }

  async get(id: string): Promise<DocumentSnapshot | null> {
    const doc = this.data.get(id);
    return doc ? { ...doc } : null;
  }
}
~~~

This store **has no put/remove**. It does not have to override methods to throw or no-op; it simply implements the accurately designed capability.

**This is a key risk-reduction step:** a function needing deletion cannot accept **ArchivedDocumentReader** as a **DocumentRemover** under normal type checking, rather than discovering the failure only at runtime.

### 7.3. Use Cases Require the Exact Capability

~~~typescript
async function loadDocument(
  reader: DocumentReader,
  id: string
): Promise<DocumentSnapshot | null> {
  return reader.get(id);
}

async function saveDocument(
  writer: DocumentWriter,
  document: DocumentSnapshot
): Promise<void> {
  await writer.put(document);
}

async function deleteDocument(
  remover: DocumentRemover,
  id: string
): Promise<void> {
  await remover.remove(id);
}
~~~

**loadDocument** works with InMemoryDocumentStore **or** ArchivedDocumentReader. **saveDocument** and **deleteDocument** accept only objects **satisfying the corresponding capability**.

A query function needing only reads does not have to depend on an interface that includes deletion. A use case needing both save and verification can accept **DocumentReader & DocumentWriter**; there is no need to pass an all-powerful class everywhere for convenience.

### 7.4. Capability Diagram After Refactoring

~~~mermaid
flowchart TD
  R["DocumentReader\nget"] --> M["InMemoryDocumentStore"]
  R --> A["ArchivedDocumentReader"]
  W["DocumentWriter\nput"] --> M
  D["DocumentRemover\nremove"] --> M
  Q["LoadDocument"] --> R
  S["SaveDocument"] --> W
  X["DeleteDocument"] --> D
  A --> C["No fake put/remove methods"]
~~~

This graph expresses **the capabilities each implementation actually provides**, instead of forcing every class under a base class with unusable methods.

### 7.5. TypeScript Blocks Wrong Capabilities at Compile Time, but Does Not Prove Semantics

~~~typescript
const archiveReader: DocumentReader =
  new ArchivedDocumentReader(new Map());

await loadDocument(archiveReader, "lesson-42");

// This example is only to illustrate a type error; do not execute:
// @ts-expect-error DocumentReader does not have put()
await saveDocument(archiveReader, seedDocument);
~~~

When running the type checker, the **@ts-expect-error** line is flagged because **DocumentReader** does not satisfy **DocumentWriter**. If adapting for pure documentation, do not copy the invalid call into production programs.

**Important limitation:** TypeScript uses structural typing and does not know whether **put** actually writes. A class with matching method signatures that performs a no-op **can still pass**. Thus **contract tests** and reviews remain necessary.

## 8. Tests After Refactoring: Capabilities Match Behavior

### 8.1. Use-Case Tests

~~~typescript
describe("document capabilities after inheritance refactoring", () => {
  it("supports read, save and delete in mutable storage", async () => {
    const store = new InMemoryDocumentStore();

    await saveDocument(store, seedDocument);
    expect(await loadDocument(store, seedDocument.id))
      .toEqual(seedDocument);

    await deleteDocument(store, seedDocument.id);
    expect(await loadDocument(store, seedDocument.id))
      .toBeNull();
  });

  it("supports archived reads without advertising writes", async () => {
    const archive = new ArchivedDocumentReader(
      new Map([[seedDocument.id, seedDocument]])
    );

    expect(await loadDocument(archive, seedDocument.id))
      .toEqual(seedDocument);
    expect(await loadDocument(archive, "unknown")).toBeNull();
  });

  it("does not expose a mutable alias to archived input", async () => {
    const source = new Map<string, DocumentSnapshot>([
      [seedDocument.id, seedDocument]
    ]);
    const archive = new ArchivedDocumentReader(source);

    source.set(seedDocument.id, {
      id: seedDocument.id,
      body: "changed outside",
      version: 2
    });

    expect(await archive.get(seedDocument.id))
      .toEqual(seedDocument);
  });

  it("returns a fresh document snapshot", async () => {
    const store = new InMemoryDocumentStore();
    await store.put(seedDocument);

    const first = await store.get(seedDocument.id);
    const second = await store.get(seedDocument.id);

    expect(first).toEqual(second);
    expect(first).not.toBe(second);
  });
});
~~~

Post-refactoring tests confirm:

- Mutable store satisfies **get/put/remove**.
- Archive satisfies **get** and makes no false promises about writing or deleting.
- Input values and read results do not leak internal mutable references for the example's flat **DocumentSnapshot** structure.

For multi-level nested objects, copying with **{...doc}** is only a **shallow copy**; change ownership strategy if the domain permits nested mutable values.

### 8.2. Writing Shared Contract Tests for the Right Capability

A **DocumentReader** test suite can run against **both store types** to verify accurate reads and returning null when missing. A **DocumentWriter/DocumentRemover** test suite runs only against implementations declaring write/delete support.

Do not apply **all write/delete tests** to the archive and add an exception "archive is allowed to throw." Doing so turns a contract promising unfulfillable behavior into an **ambiguous contract**.

### 8.3. Test State, Not Just Promise Resolution

~~~typescript
// Wrong for a contract test: a no-op still passes.
await expect(store.remove(id)).resolves.toBeUndefined();

// Under the in-memory contract: after reporting success, id is gone.
await store.remove(id);
expect(await store.get(id)).toBeNull();
~~~

For real side effects like writing to a database, emitting events, or releasing locks, test the **commit point**, repeatability, and failure paths. Never treat a resolved **Promise<void>** as proof that an action actually completed.

### 8.4. Do Not Use "Inheritance" Tests to Force All Classes to Support All Operations

A test like **for (const store of everyStore) { await store.put(doc) }** is already wrong if `everyStore` includes read-only archives. First classify implementations by **the capabilities they advertise**, then test their true promises.

This is not **skipping hard tests**, but fixing **the abstraction type** so tests express the design accurately.

## 9. Other Refactoring Approaches: No Single Mandatory Pattern

| Situation | Potentially Suitable Solution | Why | Risk to Avoid |
| --- | --- | --- | --- |
| Base class has too many methods; subclasses do not support all. | **Extract Interface / Interface Segregation**. | Each consumer requires only the capabilities it needs. | Creating 20 single-method interfaces with no real consumers. |
| Subclass only wants to reuse some parent helpers/algorithms. | **Replace Inheritance with Delegation/Composition**. | Reuse implementation without inheriting API promises. | Moving all logic into a hard-to-test service locator. |
| A module falsely inherits just to use an internal helper. | **Extract Function / Utility / Policy** with clear ownership. | Avoids creating a fake is-a relationship. | Utility becomes a God Module exposing internals. |
| Behavior depends on real state or policy. | **State pattern / Domain operation / Policy**. | Expresses conditions permitting operations clearly. | Using subtypes to model rapidly changing runtime state. |
| Unmodifiable SDK concrete class. | **Adapter** to a port/capability. | Hides external API and normalizes errors. | Adapter claiming capabilities the SDK does not support. |
| Parent class has methods defaulting to **throw NotSupported**. | **Extract optional capability**, sometimes making required ones abstract. | Removes rejecting defaults that mislead callers. | Forcing subclasses to implement throwing stubs just to compile. |
| Subclass intentionally overrides a method to a no-op. | **Revisit contract** or semantically valid Null Object. | Distinguishes valid no-op from false success. | Swallowing errors or dropping audits/payments/deletes. |
| Two classes share identical behavior, invariants, and responsibilities. | **Keep verified inheritance**, or composition if more flexible. | Inheritance can still be reasonable. | Replacing everything with interfaces just for a slogan. |

### 9.1. Composition to Reuse Without Inheriting Capabilities

Suppose both the archive and the mutable store need ID normalization. Previously someone wanted the archive to **extend WritableStore** just to reuse the helper:

~~~typescript
class DocumentIdRules {
  normalize(raw: string): string {
    return raw.trim();
  }
}

class ArchiveQueryService {
  constructor(
    private readonly reader: DocumentReader,
    private readonly ids: DocumentIdRules
  ) {}

  async load(rawId: string): Promise<DocumentSnapshot | null> {
    return this.reader.get(this.ids.normalize(rawId));
  }
}
~~~

This is **a small example of composition**. **DocumentIdRules** holds only the genuinely shared rule; ArchiveQueryService does not have to inherit put/remove methods. If **normalize** is a single line used in one place, use a pure function instead of creating a new class.

### 9.2. Why Not Just Rename to **ReadOnlyDocumentStore**?

The name "ReadOnly" alerts readers to the restriction, yet while the object is still passed under **DocumentStoreBefore**, parent-typed consumers can still call **put/remove**. **A class name cannot fix a contract.**

### 9.3. Why Not Add **isReadOnly()** to Every Store?

~~~typescript
if (!store.isReadOnly()) {
  await store.remove(id);
}
~~~

This can be valid if the system needs **dynamic capability negotiation** (permissions changing per connection or runtime plugin) and the contract defines what happens when unsupported. Yet if an archive is **always read-only**, placing it inside a type promising full writes and forcing every caller to check a flag complicates the API.

Furthermore, between **isReadOnly()** and **remove()**, actual access permissions might change. **Check-then-act** does not replace authorization/transactions at execution time.

### 9.4. Why **try/catch Unsupported** Is Not the Default Design

If **saveDocument** truly requires saving, catching and ignoring Unsupported leaves the next step believing data was saved. Either fail properly or **ensure the writer has the capability** at the dependency level. Use **try/catch** to drive a fallback only when that is a **confirmed policy**, with its own postconditions, its own tests, and without equating "not saved" with "saved successfully."

## 10. Distinguishing Forms of "Disabling" by Consequence

When reviewing a subclass, do not look only for **throw new Error("Not supported")**. The same idea of "avoiding the parent's work" takes several forms:

### 10.1. Throwing on Every Call

~~~typescript
override put(_document: DocumentSnapshot): Promise<void> {
  return Promise.reject(new Error("Archive is read-only"));
}
~~~

Its sole advantage over a no-op is that **callers can see the refusal**. Yet if callers are entitled to use **DocumentStore** and expect every implementation to write under valid conditions, this error still signals an overly broad contract.

**Do not patch it by catching everything** and continuing as if saved. Better not to supply a read-only dependency to a use case requiring a writer.

### 10.2. Resolving Successfully Without Performing the Action

~~~typescript
override remove(_id: string): Promise<void> {
  return Promise.resolve();
}
~~~

With **remove** promising the document is absent after success, this is **false success**. It can skew UI, audits, or downstream actions. If it involves erasing personal data under legal mandate, the consequences are even graver.

To catch it, **test postconditions and side effects**, not just that the method does not throw.

### 10.3. Returning Default Values to Hide Missing Support

~~~typescript
override listVersions(_id: string): readonly number[] {
  return []; // Does not support history, yet pretends "no versions exist."
}
~~~

If **[]** by contract means **checked and found zero versions**, using it to represent **never queried** loses information. Extract a **VersionHistoryReader** capability, or explicitly publish an unsupported state if the contract requires negotiation.

### 10.4. Returning Null/False as an Ambiguous Error Label

~~~typescript
override canDelete(_id: string): boolean {
  return false;
}
~~~

A **canDelete** function can be valid if it literally queries **"is deletion currently allowed?"**, and for an archive the true answer is false. Yet if a subclass returns false to **skip implementing the permission and state rules** the parent promises, investigate.

In particular, never use the same **false** value for all three states—**unauthorized**, **document already deleted**, and **capability nonexistent**—if use cases need to distinguish them.

### 10.5. Undoing the Parent Method's Effect

~~~typescript
class MockedStoreWithRollback extends MutableDocumentStoreBefore {
  override async put(doc: DocumentSnapshot): Promise<void> {
    await super.put(doc);
    await super.remove(doc.id); // Intentionally deletes right after writing.
  }
}
~~~

This method still calls **super.put**, yet the postcondition **put succeeds → get returns document** is broken. An override does not have to say **NotSupported** to be a violation.

### 10.6. Using a "Special" Condition to Skip Doing Work

~~~typescript
override async put(doc: DocumentSnapshot): Promise<void> {
  if (this.archiveMode) return;
  await super.put(doc);
}
~~~

If **archiveMode** is a permanent capability difference, the class advertises write capability while having a mode that reports false success. If the flag genuinely represents a temporary security state, the method must reflect the published error policy and never silently turn **saved** into **not saved**.

## 11. When the Base Class Has Methods That **Throw** by Default

A common variation sits not in a subclass, but in the **design of the parent class**:

~~~typescript
abstract class FileExporterBase {
  abstract export(): string;

  preview(): string {
    throw new Error("Preview is not supported");
  }

  upload(): Promise<void> {
    return Promise.reject(new Error("Upload is not supported"));
  }
}
~~~

All subclasses inherit **preview/upload** regardless of whether they have any practical obligation or support for them. If consumers are encouraged to treat every **FileExporterBase** as previewable and uploadable, the design easily breeds **Refused Bequest**.

### 11.1. Should the Methods Be Made **abstract**?

If **every implementation of this type must perform preview**, an **abstract preview()** method makes that obligation explicit. The compiler forces subclasses to provide the signature.

Yet if CSV **inherently has no preview** or upload belongs to another layer, forcing subclasses to write **preview() { throw ... }** merely moves the failure site. Adjust the boundary instead:

~~~typescript
interface FileExporter {
  export(): string;
}

interface PreviewableExporter {
  preview(): string;
}

interface UploadableExporter {
  upload(): Promise<void>;
}
~~~

The interfaces above illustrate **Interface Segregation**; not every project needs to split every capability into a one-method interface. Split only where real consumer or implementation differences exist.

### 11.2. Optional Hooks With a **Default No-Op** Can Be Valid

~~~typescript
abstract class Job {
  abstract execute(): Promise<void>;

  protected onProgress(_percent: number): void {
    // Per contract: progress observation hook is optional.
  }
}
~~~

If **onProgress** is clearly an optional hook requiring no side effects, a no-op is a valid implementation. Do not apply the rule "an empty method is always a smell."

The difference from **remove** in our main example is the **postcondition**: Job does not promise mandatory event emission from the hook, whereas DocumentRemover promises deletion on success.

### 11.3. "Inheriting to Reuse Code" Methods Also Warrant Inspection

If an archive **extends** mutable storage solely because it needs **normalizeId** and a logger, it receives unwanted write/delete methods. You can turn **normalizeId** into a pure function, value object, or composed helper so **"uses a function"** is not misrepresented as **"is a type with the same capabilities."**

## 12. Two Counterexamples: Same Throw, Different Design

### 12.1. A Player Without Seek Capability

~~~typescript
abstract class MediaPlayer {
  abstract play(): Promise<void>;
  abstract pause(): Promise<void>;
  abstract seekTo(seconds: number): Promise<void>;
}

class LiveAudioPlayer extends MediaPlayer {
  async play(): Promise<void> { /* start stream */ }
  async pause(): Promise<void> { /* pause stream */ }

  async seekTo(_seconds: number): Promise<void> {
    throw new Error("Live stream cannot seek");
  }
}
~~~

**Example assumption:** this stream **has no seek capability**, not even DVR. If **MediaPlayer** promises every player can seek to a valid timestamp, LiveAudioPlayer is not substitutable for the **seek** capability.

You can split:

~~~typescript
interface Playable {
  play(): Promise<void>;
  pause(): Promise<void>;
}

interface Seekable {
  seekTo(seconds: number): Promise<void>;
}
~~~

On-demand video players can provide **Playable & Seekable**, while live streams provide only **Playable**. Do not add a fake **seekTo** and ask the UI to catch Unsupported if the live stream inherently cannot seek and the UI knows capabilities from the contract.

**Exception to remember:** some live streams support time-shift/DVR. Do not infer from the word "live" that no live player can seek; verify the product and API.

### 12.2. A Temporarily Locked Document

Conversely, a document in a writable store may **temporarily disallow put** due to a lock, version conflict, or user permissions:

~~~typescript
async function updateWhenAllowed(
  writer: DocumentWriter,
  document: DocumentSnapshot
): Promise<void> {
  // Real implementation checks permissions, version, and lock.
  await writer.put(document);
}
~~~

If the **DocumentWriter** contract permits **PermissionDenied/Conflict** when save conditions are unmet, a **put call rejected in certain states** is valid. Do not turn that into an always-throwing **ReadOnlyWriter** subclass.

**Crucial distinction:** **"not allowed right now"** (state/permission) differs from **"does not possess this capability by design"** (capability).

## 13. When a Dynamic Capability Model Is Needed

Capabilities are not always fixed at compile time:

- Plugins may be loaded or disabled at runtime.
- Users may purchase a license for a feature.
- A device may or may not be connected.
- A provider may advertise capabilities by version.
- Active permissions may change during execution.

In those cases, **capability negotiation** may be part of the API:

~~~typescript
type StoreCapabilities = Readonly<{
  canRead: boolean;
  canWrite: boolean;
  canDelete: boolean;
}>;

interface CapabilityAwareStore {
  capabilities(): StoreCapabilities;
}
~~~

Even so, **canWrite** at check time **does not guarantee** the next operation succeeds. Callers must still handle permission, version, network, and concurrency errors at execution time.

If capabilities differ **statically across internal implementations**, the typed Reader/Writer/Remover model in Section 7 usually expresses capabilities more clearly and spares every consumer from checking flags manually.

### 13.1. Do Not Conclude Every **UnsupportedOperation** Is Wrong

An open framework may **transparently publish** that a method is permitted only when its capability is advertised, defining **Unsupported** as an official outcome. If all callers obey that contract, there is not necessarily an LSP violation because **the parent contract never promised unconditional support**.

Still, this can remain a **cumbersome interface** if most callers need one fixed capability. Consider splitting ports to reduce branches and runtime errors.

### 13.2. Do Not Use **instanceof** Instead of Contracts Across the Codebase

If an API must support dynamic plugins, checking **capabilities()** in one boundary location to pick an adapter can be fine. Yet if controllers, services, and jobs all write **if (x instanceof ArchiveStore) return**, type structure is leaking everywhere.

**Centralize selection at the responsible boundary**, so ordinary use cases receive the right capability without knowing subclass names.

## 14. Distinguishing True Subtyping From Inheritance for Reuse

Inheritance can serve different purposes:

| Intent | Is **extends** Necessarily Needed? | Key Question |
| --- | --- | --- |
| Define a subtype substitutable under the parent contract. | Can be reasonable. | Does the subclass uphold all postconditions and allowed errors? |
| Reuse a helper/algorithm from the parent class. | Composition or pure functions often suffice. | Are unsupported capabilities accidentally inherited? |
| Add optional features via overrides. | Separate hooks/capabilities may fit. | Are default no-ops permitted by the contract? |
| Customize an algorithm with shared invariants. | **Template Method** may fit. | Are hooks meaningful and do subclasses preserve invariants? |
| Represent an object's current state. | Not always suitable. | Does runtime state change, making subtype switching awkward? |
| Group classes with similar names into one tree. | Insufficient basis. | Is there a shared behavioral promise or merely syntactic similarity? |

### 14.1. "Is-a" Must Tie to Meaningful Capabilities

**An archive document source is a document reader**: true in the example.

**An archive document source is a document writer/remover**: false if it does not provide those operations.

**A mutable store is a reader, writer, and remover**: true per the example's contract and tests.

This is not a dogma that every stateful class must be split into interfaces. It is a way to make **a type's promise match what consumers can legitimately request**.

### 14.2. Composition Does Not Automatically Erase All Code Smells

If you create a **DocumentStoreFacade** with put/remove methods that internally still return Unsupported/no-op for archives, you merely moved the inconsistency from inheritance to delegation.

**The fix lies in the capability contract**, not in using the **implements** keyword instead of **extends**.

### 14.3. Do Not Create Subclasses Just to Change a State Flag

An order can be in **DRAFT**, **PAID**, or **CANCELLED**. You do not necessarily need three subclasses swapped around just to alter one entity's guards. You can use **state + domain operations** or a state machine if transitions really require them.

If a subtype has **confirmPayment** yet always throws in CANCELLED state, check: **is that a valid state error belonging to the state-transition contract**, or is the hierarchy forcing a nonexistent capability onto the object?

## 15. Connections to Other Code Smells

| Smell | Relationship to Inappropriate Inheritance | What to Distinguish |
| --- | --- | --- |
| **Refused Bequest** | Subclass refuses part of the inherited interface/behavior. | A default no-op method for an optional hook contract may be valid. |
| **Alternative Classes with Different Interfaces** | Classes actually offering different capabilities may be crammed into an overly broad interface. | Classes with the same capability under different names may need unification without dropping inheritance. |
| **Speculative Generality** | Creating an abstract base class for 10 future features; current subclasses must throw. | Small interfaces serving real use cases can be justified. |
| **Middle Man** | Replacing inheritance with forwarding wrappers that still hold false promises. | Adapters performing genuine contract translation add value. |
| **Large Class** | Base class holds too many responsibilities or optional methods. | An aggregate with many invariant-related behaviors can be valid. |
| **Shotgun Surgery** | Changing base contract forces updating many subclasses and all callers. | Public API evolution can legitimately require migration. |
| **Duplicate Code** | Multiple subclasses override the same method to throw/no-op or repeat validation. | Identical contract-compliant errors should not necessarily be merged. |
| **Repeated Switches** | Callers switch on subclass before each operation to avoid NotSupported. | One capability dispatch point at a boundary can be valid. |
| **Inappropriate Intimacy** | Subclass relies on complex protected/private state to undo parent method effects. | A protected hook with a stable contract is not inherently wrong. |
| **Mutable Data** | No-op or rollback overrides make state hard to reason about. | A well-scoped private accumulator is not a smell. |
| **Global Data** | Configuring subclass behavior in a global mutable registry to alter capabilities. | Process-scoped immutable config can be a sound technical choice. |

### 15.1. One Symptom Can Have Multiple Root Causes

Suppose **ReportExporterBase** has **12 subclasses**, and 8 override **preview** to throw:

- There is **Refused Bequest** because most subclasses do not accept the parent's method.
- There may be **Speculative Generality** if preview is not yet a needed capability for those exporters.
- There may be **Large Class** in the base if it bundles upload, templates, preview, and email.
- If many callers switch by subclass name before previewing, **Repeated Switches** is also present.

You do not need four separate patterns for four smell names. One clear **capability/port** design can address the shared root cause.

## 16. Metrics and Evidence During Review

| Metric/Evidence | Usefulness | Limitations |
| --- | --- | --- |
| **Count of always-throwing overrides** | Isolates subclasses not meeting parent capabilities. | Throws can be valid for state/validation or published optional contracts. |
| **Count of no-op overrides** | Finds false success or unclear hooks. | No-ops can be valid for idempotent deletes or optional hooks. |
| **Subclasses supporting each method** | Detects overly wide bases/interfaces. | Multiple subtypes supporting a capability do not guarantee identical semantics. |
| **Callers with instanceof/try-catch Unsupported** | Shows where concrete types are forced to be known. | One dispatch point at a boundary can be valid. |
| **Postcondition differences** | Finds real contract violations. | Requires understanding the contract, not guessing from method names. |
| **Churn when editing base methods** | Measures abstraction blast radius. | A changing public API may legitimately require updating consumers. |
| **Contract test failures per implementation** | Strong evidence when a subclass breaks behavior. | A flawed contract test can lead to false conclusions. |
| **Bugs from false success** | High priority for delete, payment, permissions, and audit. | Does not by itself specify the optimal refactor. |
| **Dependency/import graph** | Reveals a base pulling in unneeded dependencies. | Misses plugins, reflection, or semantic bugs. |
| **Compile-time calls rejected after splitting** | Shows capabilities are expressed more accurately. | Structural typing still does not prove runtime correctness. |

There is no automatic threshold like **"three throwing overrides means drop inheritance."** Prioritize by **the gap between promised and actual behavior**, along with its consequences.

### 16.1. High-Priority Cases

- A **confirmPayment/capture** method reporting success without changing state.
- A **deletePersonalData** no-op leaving personal data undeleted.
- A **releaseLock** no-op leaving other processes stuck or in an invalid state.
- An **auditEvent** no-op while the system trusts an audit log was recorded.
- A permission check returning a **default true/false** to bypass controls.

These examples can be standalone business or security defects. Fixing inheritance **does not replace** reviewing authorization, transactions, or reliable persistence.

## 17. Safe Refactoring Process

### Step 1 — State a Testable Hypothesis

For example: "ArchivedDocumentStoreBefore is forced to implement put/remove; put always throws and remove no-ops; therefore a use case taking DocumentStoreBefore may think a document was deleted when it still exists."

This is a more concrete hypothesis than "the inheritance tree smells."

### Step 2 — Read the Contract at the Caller Level

Document **preconditions, postconditions, errors, side effects, consistency, and permissions** of the base. If the real contract includes optional capabilities, document the negotiation rules explicitly.

### Step 3 — Inventory Implementations and Inheritance Paths

Locate subclasses, overrides, unoverridden inherited methods, protected helpers, and callers using the parent type. Look specifically for:

- **throw Unsupported/NotImplemented**;
- empty methods or default return values;
- **instanceof** and subtype switches;
- **try/catch** ignoring Unsupported;
- tests mocking subclasses only to dodge parent methods;
- plugins/DI/factories returning subclasses under the parent type;
- public APIs and generated code.

### Step 4 — Classify the Reasons for Refusal

Label each refused method under one of these categories:

1. **Lacks capability by design**.
2. **Temporarily disallowed** due to state/permission/lock.
3. **Infrastructure failure** inside a real capability.
4. **Optional method** under a published contract.
5. **Incomplete implementation** to be handled as a product quality defect.

Only group 1 usually leads directly to **changing subtype boundaries**. Other groups require tailored policies rather than removing inheritance whenever a throw appears.

### Step 5 — Protect Behavior Before Modifying

Write base-level tests for implementations that genuinely satisfy the base; write characterization tests demonstrating unsuitable subtypes; establish required errors and post-success state.

If you uncover a false-success no-op, tests must show the broken postcondition. Do not enshrine "fake delete success" as a permanent specification.

### Step 6 — Design Capabilities Close to Use Cases

From real consumers, pick **DocumentReader**, **DocumentWriter**, **DocumentRemover**, or a smaller combination if capabilities always travel together. Do not invent complex permission/registry machinery when you only have two fixed implementations.

### Step 7 — Migrate Implementations

Have the mutable store implement the capabilities it actually possesses; have the archive implement only Reader. If only a few base helpers were reused, move those helpers to composition/functions with a clear owner.

### Step 8 — Migrate Consumers and Verify Errors

Read use cases accept only Reader; write use cases accept only Writer; delete accepts only Remover. Preserve transactions, authorization, and error reporting per the confirmed contract. Avoid ignoring every Unsupported just to turn tests green.

### Step 9 — Manage Public APIs and Migration

If **DocumentStoreBefore** is a published SDK type, do not delete it immediately simply because internal code has migrated. You can keep a **compatibility adapter**, add deprecation notices, version it, and document a migration plan. However, **the adapter must not claim correctness for an old contradictory contract**. Isolate legacy usage and publish limitations when necessary.

### Step 10 — Re-verify Contracts, Performance, and Data Flow

Run unit/contract/integration tests within scope during the project's QA phase. Inspect remaining `instanceof` callers, runtime errors, dependency types, and change time/cost for new features.

In this lesson-authoring task, code and tests serve as knowledge illustrations; **tests are not executed in the workspace** per STEP 4 NEW scope.

### Step 11 — Test a Hypothetical Change

Suppose a requirement adds **archive snapshot streaming** without adding write permissions. With capability APIs, we can add **StreamReadable** as truly needed without forcing writers and removers to change. If we had merely added **stream()** to an all-purpose base class where many subclasses throw, the design smell would resurface.

## 18. Code Review Comparison Scenarios

### Scenario A — Archive Always Throws on Write

**Observation:** ArchivedStore extends WritableStore; **put()** always throws for every valid document.

**Diagnosis:** Strong Refused Bequest candidate. An archive should not be supplied as a writer if it lacks write capability by design. Split Reader and Writer, then test that use cases receive the proper dependency.

### Scenario B — Delete Is a No-Op Reported as Success

**Observation:** ReadOnlyStore.remove(id) returns a resolved Promise while the document remains.

**Diagnosis:** Dangerous if the parent contract promises the data will be absent. Test postconditions and fix the abstraction, rather than just logging "ignored."

### Scenario C — Deleting an Already Absent ID

**Observation:** MutableStore.remove("unknown") leaves the Map unchanged and does not throw.

**Diagnosis:** Can be valid if the idempotent delete contract allows the absent state. A no-op in **one valid scenario** differs from a no-op for **every call** due to a missing capability.

### Scenario D — Access Permission Error

**Observation:** DocumentWriter.put returns PermissionDenied when the user has not been granted access.

**Diagnosis:** If the base contract promises operation only for authorized users, the error is valid. Enforce authorization at execution time rather than creating a ReadOnlyUserStore subtype.

### Scenario E — Live Player Cannot Seek

**Observation:** LivePlayer extends SeekablePlayer; seekTo always throws. The product does not support time-shift.

**Diagnosis:** Consider separating Playable and Seekable. If the product actually supports DVR, re-evaluate seek capability before deciding.

### Scenario F — Optional Hook With a No-Op

**Observation:** A Job base class has an empty default **onProgress**, and subclasses do not override it.

**Diagnosis:** If the contract marks the observation hook optional, a no-op is valid. Do not fix it by forcing every job to emit fake events.

### Scenario G — Fake Payment Gateway Returns Success

**Observation:** A gateway subclass overrides **capture()** to return a resolved Promise without charging money; the caller marks the order PAID.

**Diagnosis:** Severe postcondition violation. If a test double is needed, the fake must have an explicit contract for simulating success or returning results from a verifiable state model. Never deploy a null implementation to production under a type promising capture.

### Scenario H — Base Parser Supports Multiple Formats

**Observation:** AbstractParser has parseJson/parseXml/parseYaml, while JsonParser uses only parseJson and throws on the other two.

**Diagnosis:** Likely missing capability boundaries; a **parse(input, format)** interface fits if parsers choose formats, or **JsonParser.parseJson** standalone if responsibilities are not interchangeable. Choose based on use cases and real input domains, not similar naming.

### Scenario I — 20 Subclasses All Throw on a New Method

**Observation:** BaseStore adds **restoreHistory()**, and 19 of 20 subclasses override it to throw.

**Diagnosis:** Sign that the base is too wide or a specialized feature sits in the wrong place. Consider a separate **HistoryRestorer**; test implementations that genuinely support it.

### Scenario J — Wrapper Does Not Reduce Errors

**Observation:** The team replaces **ArchiveStore extends WritableStore** with **ArchiveStoreAdapter implements WritableStore**, yet adapter.put still throws and adapter.remove still no-ops.

**Diagnosis:** Only the technique changed from inheritance to composition; **the contract is still wrong**. Change the advertised capabilities, not just the class diagram.

### Scenario K — Repository Accepts an Object With Optional Features

**Observation:** A plugin discovery API exposes **capabilities()** and allows calling write only when supported. A read-only plugin reports capabilities accurately.

**Diagnosis:** Not automatically a violation if the contract explicitly states optional capabilities and callers handle Unsupported properly. Still, for fixed use cases needing a writer, a dedicated writer port is clearer and safer.

### Scenario L — Public SDK Uses the Old Parent Class

**Observation:** DocumentStoreBefore is publicly exported and has external consumers outside the repository.

**Diagnosis:** Removing types or changing signatures can be a breaking change; you need a versioning/deprecation path, proper adapters, and contract tests. Do not assume QA is done simply because an internal repo search shows zero usages.

### Scenario M — A Subclass Only Changes Validation

**Observation:** Base permits any positive amount; PremiumAccount subclass only accepts amounts of at least 100,000 without any shared rule for that threshold.

**Diagnosis:** Likely **strengthened the precondition**, surprising base callers. Promote the threshold into a shared published rule, policy, or domain-specific interface rather than just catching another exception.

### Scenario N — A Subclass Extends Without Breaking Semantics

**Observation:** DatabaseStore subclass adds caching, logging, and compression, while get/put/remove preserve the contract, including post-success results.

**Diagnosis:** An override with plenty of code is not automatically Refused Bequest. Test latency, data integrity, and errors; do not drop inheritance merely because a subclass overrides many methods.

## 19. Self-Check Exercises and Answer Hints

### Exercise 1 — Identifying the Strongest Signal

**Problem:** ReadOnlyStore extends DocumentStore; put always throws Unsupported, while get works.

**Question:** Could this be Refused Bequest, and what needs confirmation?

**Hint:** High probability if DocumentStore promises put for valid inputs. Read the parent contract first; if write is a published optional capability, adjust the conclusion.

### Exercise 2 — Which No-Op Is Dangerous?

**Problem:** A subclass's remove(id) does not change state yet resolves successfully.

**Question:** What test is needed?

**Hint:** Verify **get(id) returns null after successful remove** under the example's immediate-consistency store contract. A test checking only `resolves.toBeUndefined` misses false success.

### Exercise 3 — Valid State Error

**Problem:** DocumentWriter.put throws Conflict when the document's version is stale.

**Question:** Is this inappropriate inheritance?

**Hint:** Not necessarily; if the contract permits optimistic concurrency conflicts, conditional rejection is valid. Do not lump it together with capability-wide Unsupported.

### Exercise 4 — Designing Small Interfaces

**Problem:** Search page only reads from archive; editor must write and delete in mutable store.

**Question:** What should the respective dependencies be?

**Hint:** Search accepts **DocumentReader**; editor accepts **DocumentWriter/DocumentRemover** and possibly Reader if comparative reads are needed. Do not force archive to accept write/delete.

### Exercise 5 — Must All Three Interfaces Be Split?

**Problem:** In one system, writing and deleting always travel together and only one use case needs both.

**Question:** Must every method become its own interface?

**Hint:** There is no rigid rule. A **DocumentCommands** interface fits better if they genuinely form one co-used capability with the same owner. Split according to consumers and behavior.

### Exercise 6 — What Does Null Mean?

**Problem:** VersionHistoryStore.listVersions() on one subclass always returns [] because history is unimplemented.

**Question:** Why can this be wrong?

**Hint:** [] may mean **searched and no versions exist**, rather than **history unsupported**. Use a separate capability or a contract-compliant Unsupported outcome.

### Exercise 7 — An Empty Hook

**Problem:** Job.onProgress() defaults to empty, and docs state the hook is optional.

**Question:** Is this a no-op violating LSP?

**Hint:** No, if the contract requires no side effects. Inspect the promise, not just the method body.

### Exercise 8 — Making a Method Abstract

**Problem:** A team changes base.preview from a default throw to abstract preview, and CSV classes implement it by throwing.

**Question:** Has the code smell been fixed?

**Hint:** No. The compiler forces the method to exist, not to support the behavior. If preview does not belong to CSV capabilities, extract Previewable instead of forcing stubs.

### Exercise 9 — Using instanceof Everywhere

**Problem:** Eight services all check whether store is ArchiveStore before deleting.

**Question:** What does this suggest?

**Hint:** The use cases likely accept too broad a type and must manually dodge an unsupported subtype. Pick dependencies by capability or centralize dispatch at the boundary rather than repeating branches.

### Exercise 10 — Switching to Composition Yet Still Throwing

**Problem:** ArchivedAdapter implements DocumentWriter and its put still always throws.

**Question:** Why is this still wrong?

**Hint:** The extends keyword disappeared, yet the adapter still advertises a false promise. Provide an adapter offering only Reader, or an explicitly contracted optional capability model.

### Exercise 11 — Permissions Differ From Capabilities

**Problem:** MutableStore has a real put, yet user A lacks write permission.

**Question:** Should a ReadOnlyMutableStore subclass be created for user A?

**Hint:** Not by default. Authorization is usually a runtime execution condition that can vary per request. Inspect contracts, policies, and concurrency; do not use an inheritance hierarchy to replace permission policies.

### Exercise 12 — How Far Does TypeScript Help?

**Problem:** FakeWriter implements DocumentWriter, yet put returns a resolved Promise without saving.

**Question:** Why does the compiler report no error?

**Hint:** Structural typing checks signatures, not postconditions. You need contract tests and checks on real results/side effects.

### Exercise 13 — No-Op Event Logger

**Problem:** NullLogger.info() no-ops, whereas auditLogger.writeAudit() must record mandatory evidence.

**Question:** Can they be merged into a Logger interface with an empty default audit method?

**Hint:** Risky if auditing is a mandatory obligation. Ordinary no-op logging can be valid under contract; auditing has a stronger postcondition and needs a separate capability/boundary.

### Exercise 14 — Restricting Input in a Subclass

**Problem:** BaseExporter promises to export any report up to 10,000 rows; RemoteExporter subclass accepts at most 1,000 and always throws for 1,001–10,000.

**Question:** What might this violate?

**Hint:** The subclass strengthens the precondition relative to the base. You need a published limit contract/separate capability, or an adapter/strategy handling the right data size.

### Exercise 15 — Changing a Public API

**Problem:** BaseStore is published for external plugins; the team wants to replace it with Reader/Writer/Remover.

**Question:** Can the old class be deleted immediately?

**Hint:** Not if compatibility commitments remain. You need versioning, deprecation, migration, contract tests, and removal only after supported consumers migrate.

### Exercise 16 — Dangerous Payment Scenario

**Problem:** FakePaymentGateway.capture() in production resolves successfully without collecting funds, and callers mark orders PAID.

**Question:** Is a type-only refactor enough?

**Hint:** No. You must ensure contract commit points, idempotency/transactions, DI configuration checks, integration tests, and error handling. A wrong subtype is only part of the risk.

### Exercise 17 — When to Keep Inheritance?

**Problem:** InMemoryStore and DatabaseStore both fully support get/put/remove, share common tests, and produce contract-compliant errors.

**Question:** Must extends be removed?

**Hint:** No. Inheritance can fit if there is a stable shared algorithm/contract without unnecessary coupling; composition is also an option if implementation reuse works better.

### Exercise 18 — Evaluating by Real Change

**Problem:** After splitting capabilities, adding a new archive source only requires implementing get; the delete use case stays untouched. However, the team creates 15 extra interfaces with no consumers.

**Question:** What succeeded, and what went too far?

**Hint:** Success because the archive is not forced to support write/delete and the delete use case takes only Remover. Overkill in speculative abstractions with no demand; evaluate alongside coupling, tests, and added complexity.

## 20. Inappropriate Inheritance Diagnostic Note Template

| Item | Question to Record During Code Review |
| --- | --- |
| **Parent type & subclass** | Which base/interface promises what capabilities? Which subclass refuses? |
| **Suspicious method(s)** | Which overrides throw, no-op, return defaults, undo side effects, or misuse super? |
| **Parent contract** | What are the concrete preconditions, postconditions, invariants, errors, and side effects? |
| **Error scope** | Does it refuse **all valid inputs**, or only unmet state/permission conditions? |
| **Caller evidence** | Who uses the subclass under the parent type? Are there `instanceof`/try-catch Unsupported checks? |
| **Impact** | False success, unsaved/undeleted data, wrong payments, lost audits, runtime crashes? |
| **Counterevidence** | Optional hook, idempotent no-op, permission conflict, or valid capability negotiation? |
| **Capability owner** | Do we need Reader, Writer, Remover, Seekable, Previewable, or separate policy/state? |
| **Minimal fix** | Interface Segregation, composition, delegation, Adapter, state/policy, or keep inheritance? |
| **Consumers/public API** | DI, plugins, generated code, SDK, serialized data, or out-of-repo consumers? |
| **Existing tests** | Do tests check post-success output/state, valid errors, and contracts across implementations? |
| **Migration** | Need shim/deprecation/semver, which callers move first, when to drop the old base? |
| **Success criteria** | Callers receive only real capabilities, no fake success remains, contract tests pass, no useless layers added. |

### 20.1. Pre-Approval PR Checklist

- [ ] Confirmed **what the parent method actually promises**, rather than looking only at signatures?
- [ ] Separated **global Unsupported** from conditional permission/state/infrastructure errors?
- [ ] Checked whether **no-op/sentinel values** are permitted postconditions?
- [ ] Consumers depend only on **the capability they need**, not a fake all-in-one type?
- [ ] No new adapter **implements** a capability just to always throw/no-op?
- [ ] Tests verify **post-success state/side effects**, not just absence of exceptions?
- [ ] Input/output data and aliases are protected per contract?
- [ ] No public API/plugin/ORM is broken outside the migration plan?
- [ ] Retry, concurrency, and authorization handling exist when operations genuinely write or delete?
- [ ] Refactoring fixes the root cause without creating a God Object, registry, or dozens of unneeded interfaces?

## Key Takeaways

- **Inappropriate Inheritance** typically surfaces when a **subclass must reject part of its parent contract** via **throw Unsupported**, **no-op**, or **fake return values**.
- **Do not judge solely by the word throw**: state, validation, permission, and infrastructure errors can be part of a valid contract. Inspect the promise and valid call scope.
- **No-ops can be more dangerous than exceptions** if callers believe an operation succeeded. Verify postconditions via state/side effects, not merely Promise resolution.
- **LSP is about behavioral substitutability**, not just signatures. TypeScript **extends/implements/override** do not prove a class does the right thing.
- **Split capabilities around real consumers**: archive stores need only Reader, while mutable stores can provide Reader/Writer/Remover. Never force classes to carry methods they cannot perform.
- **Composition/Adapters do not automatically fix a false promise**. An adapter that still throws or no-ops on a method it claims to support merely changes the form of the same defect.
- **Do not introduce inheritance just to reuse helpers**; consider pure functions, delegation, or composition when an is-a relationship does not fit.
- **Do not turn every state into a subtype**: permanent read-only is a capability difference; locks and permission conflicts belong to runtime policy.
- **Refactor with evidence and tests**: inventory callers, contracts, errors/side effects, public APIs, and the impact of real changes; avoid editing mechanically by override counts.

Whenever you see a subclass override a method solely to **throw an error or do nothing**, ask three questions: **"What did the parent class promise when the method succeeds?"**, **"Is the subclass unable to support that capability, or is it encountering a valid error condition?"**, and **"Can the use case require the exact capability needed rather than accepting an overly broad parent type?"**. Answering with contracts, tests, and ownership is how you detect Refused Bequest without breaking inheritance hierarchies that are working properly.
