# Evaluating Subclass Substitutability Against Caller Expectations

A service accepts `DocumentStore` and expects it can **save a document and immediately read it back**. Wanting to add a read-only archive store, a developer creates `ReadOnlyDocumentStore extends DocumentStore` and overrides `save()` to throw `"Read-only"`. TypeScript accepts the inheritance relationship, yet consumers still call `save()` per the parent contract and fail. If consumers must write `if (store instanceof ReadOnlyDocumentStore)` to avoid calling a method promised as usable, the subclass **cannot truly substitute for the parent class**.

That is a classic symptom of **Inappropriate Inheritance**. Code may use valid `extends` syntax, matching method names, and matching return types while still breaking expectations around **valid inputs, outputs, invariants, side effects, errors, and timing** that callers rely upon.

This lesson belongs to the **Inappropriate Inheritance** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to spot code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verify them via context, tests, and metrics, and choose suitable refactoring techniques rather than editing mechanically. The focus here is:

> **A subclass can substitute for a parent class in a specific context only if every behavior consumers are allowed to expect from the parent remains guaranteed when replaced by the subclass.** Matching method signatures is a necessary condition in many static type systems, yet **insufficient** to guarantee behavioral compatibility.

We will apply the **Liskov Substitution Principle (LSP)**, before–after TypeScript examples, caller-perspective contract tests, a design decision flow, and scenarios for keeping inheritance versus switching to interfaces, composition, or delegation.

## 1. What Does "Substitutable" Mean?

Consider a function accepting type `Base`:

~~~ts
function executeWithBase(value: Base): Result {
  // Uses behaviors promised by Base's contract.
  return value.perform();
}
~~~

`Base` and `Result` here are illustrative type names. If `Derived extends Base`, the language permits passing `Derived` to `executeWithBase`. Yet **valid behavioral substitution** requires:

- Consumers do not need to know whether the actual instance is `Base` or `Derived` to receive contract-compliant behavior.
- Inputs valid under `Base` are not rejected by `Derived` using arbitrary new conditions.
- Outputs, invariants, and side effects promised by `Base` are not weakened.
- Error semantics, states, and timing guarantees meaningful to consumers remain intact.
- Consumers do not need special-case branches like `instanceof Derived` to work around broken inheritance.

A subclass **can change how it is implemented** and remain substitutable: using a cache with proper invalidation, storing data in a database instead of RAM, or optimizing algorithms while preserving the contract. LSP does not require two implementations to share identical lines of code or internal details.

### 1.1. Consumer Expectations Are the Starting Point

For instance, a consumer states:

> "When I save a valid document and `save()` completes successfully, the next `findById()` call must return the content I just saved."

This is a testable expectation. It matters more than whether the subclass overrides `save` or whether the parent has a `protected Map`. A subclass returning stale data, throwing `UnsupportedOperation`, or confirming success before data is ready can all violate this expectation.

### 1.2. Not Every Trait of the Parent Class Is Part of the Contract

Consumers are entitled to rely on **published guarantees**: data types, method semantics, anticipated errors, state invariants, and timing consistency. They are not automatically entitled to demand the subclass use the same array layout, algorithm, or allocation count as the parent.

Clarify the contract before passing judgment. If the parent only promises *asynchronous writes under eventual consistency*, consumers cannot assume immediate reads see new values. If the parent promises **read-your-writes**, a subclass cannot silently switch to eventual consistency without changing the interface/contract.

## 2. Liskov Substitution Principle: Behavioral Compatibility, Not Just Syntax

LSP is often stated as: **if S is a subtype of T, a program using T must remain correct when T objects are replaced by S objects**, with respect to properties specified for T.

To apply this in reviews, split the contract into components:

| Contract Component | Parent Promises | Subclass Must Preserve |
| --- | --- | --- |
| **Preconditions** | Conditions allowing a caller to call | Must not **tighten** them and reject inputs the parent accepts |
| **Postconditions** | Guaranteed output/state after success | Must not **weaken** guarantees callers rely on |
| **Invariants** | State that must always remain valid | Must not break shared object invariants |
| **Exceptions and failure semantics** | When errors may occur and what they mean | Must not turn valid calls into unexpected out-of-contract errors |
| **Side effects** | Saving, updating, emitting events, not mutating input... | Must not unexpectedly add or drop significant side effects |
| **Timing and consistency** | When the Promise resolves, how available is data? | Preserve guarantees on result visibility, ordering, and lifecycle |
| **Usable capabilities** | Which capabilities may callers invoke? | Must not silently remove promised capabilities |

### 2.1. Preconditions: Subclasses Should Not Demand **More**

Suppose `DocumentStore.save` permits any document with a non-empty ID and string content. A new subclass accepts only content under 100 characters. If callers are permitted to save 500 characters under the parent contract, the subclass tightened the precondition and can break callers.

A subclass may **weaken** preconditions: supporting an extra valid format, provided previously valid calls remain unaffected. Yet extended support must not introduce anomalies affecting existing guarantees.

### 2.2. Postconditions: Subclasses Should Not Guarantee **Less**

If `save(document)` resolving means the document is already readable, a subclass that resolves immediately while queuing the write so it is not yet readable has weakened the postcondition. That can be a valid async write approach, yet it needs a **different contract** or restated consistency scope.

### 2.3. Invariants and State History

If an entity cannot transition from `cancelled` back to `confirmed` under the parent contract, a subclass should not allow that transition merely because it added a dedicated setter. Likewise, if a `DocumentStore` guarantees content stored per ID stays consistent, a subclass must not silently drop data or return another ID's data.

Some violations surface only across **sequences of calls**: `save(A)` → `save(A')` → `findById(A)`. Testing a single method in isolation is therefore often insufficient for evaluating substitutability.

### 2.4. LSP Does Not Require "Subclasses to Match Parents on Every Observable Detail"

A subclass may return extra metadata, run faster, write operational logs, or support extra features if doing so **does not break consumer promises**. Yet if the contract forbids side effects, demands deterministic output, bounds timeouts, or mandates idempotency, those differences matter.

Do not turn LSP into a rule of "never override"; turn it into **testable questions about contracts and callers**.

## 3. Why TypeScript Accepts Inheritance While the Program Still Fails

TypeScript checks **type shapes and signatures** at compile time, yet cannot prove most business rules:

~~~ts
class BaseNotifier {
  async send(message: string): Promise<void> {
    if (!message.trim()) {
      throw new Error("Message required");
    }
  }
}

class RestrictedNotifier extends BaseNotifier {
  override async send(message: string): Promise<void> {
    if (message.length > 20) {
      throw new Error("Too long for this notifier");
    }
    await super.send(message);
  }
}
~~~

The compiler sees `send(message: string): Promise<void>` matches. Yet if `BaseNotifier`'s contract allows any non-empty string, `RestrictedNotifier` **additionally rejects** strings over 20 characters. If a valid caller sends a 50-character message, substituting `RestrictedNotifier` makes the program fail.

This purely illustrates a **strengthened precondition**. `BaseNotifier` here performs no real I/O; a production implementation must clearly specify `send` semantics, durability, and errors. The snippet's goal is proving that **type matching does not guarantee behavioral compliance**.

### 3.1. `override` Does Not Verify LSP

The `override` keyword lets the compiler verify a parent method exists to override; `noImplicitOverride` can even require `override`. This is a useful guard against accidental renames, **not proof of behavioral subtyping**.

Moreover, TypeScript's type system has many *structural* traits. Multiple classes can implement the same interface **without any `extends` relationship**, and still violate the same behavioral contract. Hence, LSP is a **contract design** issue broader than class inheritance.

## 4. Before Example: Read-Only Document Store Inherits Writable Store

Suppose a document storage module currently uses this contract:

- `save(document)` accepts a non-empty ID and string content (including empty strings).
- After `await save(document)` succeeds, `findById(document.id)` returns **the content just saved**.
- Saving the same ID a second time **replaces** previous content.
- For a valid nonexistent ID, `findById` returns `undefined`.
- No operation creates documents during reads.
- The illustrative example runs in single-process memory; databases, authorization, persistence across restarts, and concurrent transactions are out of scope here.

### 4.1. Parent Class With Both Reading and Writing

~~~ts
// document-before.ts
export type Document = Readonly<{
  id: string;
  content: string;
}>;

export class DocumentStore {
  private readonly records = new Map<string, string>();

  async save(document: Document): Promise<void> {
    if (
      !document ||
      typeof document.id !== "string" ||
      !document.id.trim() ||
      typeof document.content !== "string"
    ) {
      throw new Error("Invalid document");
    }
    this.records.set(document.id, document.content);
  }

  async findById(id: string): Promise<Document | undefined> {
    if (typeof id !== "string" || !id.trim()) {
      throw new Error("Invalid document id");
    }
    const content = this.records.get(id);
    return content === undefined
      ? undefined
      : { id, content };
  }
}
~~~

`DocumentStore` owns both capabilities: **reading** and **writing**. Under the example contract, a caller receiving `DocumentStore` may use both `save` and `findById`.

### 4.2. Read-Only Subclass: Valid Signature, Unsubstitutable Behavior

~~~ts
// Same file document-before.ts
export class ReadOnlyDocumentStore extends DocumentStore {
  override async save(document: Document): Promise<void> {
    void document;
    throw new Error("Read-only store cannot save");
  }
}
~~~

The subclass **compiles syntactically**, yet now **every valid `save` call fails**. The name "ReadOnly" signals intent to human readers, yet **callers through the parent type are not obligated to know and avoid this subclass**.

This violates **preconditions and executability**: for `save` not to fail, callers are forced to pass "an object that is not ReadOnlyDocumentStore"—an extra condition the parent contract never imposed.

### 4.3. Real Consumer Exposes the Failure

~~~ts
// document-consumer-before.ts
import {
  type Document,
  DocumentStore,
} from "./document-before";

export async function saveThenRead(
  store: DocumentStore,
  document: Document
): Promise<Document> {
  await store.save(document);
  const reloaded = await store.findById(document.id);
  if (!reloaded) {
    throw new Error("Saved document disappeared");
  }
  return reloaded;
}
~~~

`saveThenRead` has no idea which subclass is passed in. It makes only two calls permitted by **`DocumentStore`'s contract**. With `new DocumentStore()`, it succeeds. With `new ReadOnlyDocumentStore()`, `save` throws for a valid document.

### 4.4. Anti-Pattern: Caller Forced to Check Subclass Type

~~~ts
async function processStore(
  store: DocumentStore,
  document: Document
): Promise<void> {
  if (store instanceof ReadOnlyDocumentStore) {
    // Skip write step to avoid error.
    return;
  }
  await store.save(document);
}
~~~

Here `DocumentStore`, `Document`, and `ReadOnlyDocumentStore` come from `document-before.ts`. The `instanceof` branch does not repair the inheritance relationship; it **shifts the burden of patching onto callers**.

If `ArchivedStore`, `RemoteStore`, or `DraftStore` are added with new restrictions, every caller must learn about more subclasses. This breeds **Repeated Conditionals, Shotgun Surgery, and coupling to implementations**.

**Note:** not every `instanceof` is wrong; some protocols use type guards validly. The warning sign is consumers needing to identify subtypes **to dodge methods the parent type promised were usable**.

## 5. What Exactly Must Be Verified in Before–After Calls?

Each method should be described by an **observable contract**, not only a signature.

| Usage | Valid Input | Parent Expectation | Failure Subclass Can Cause |
| --- | --- | --- | --- |
| `save({id:"a", content:"hello"})` | Non-empty ID, string content | Succeeds | ReadOnly throws `UnsupportedOperation` |
| `save({id:"a", content:""})` | Empty content **is allowed** | Stores empty string | Subclass rejects empty content |
| `save` then `findById` | Two sequential operations | Reads back exact saved content | Stale cache or eventual write |
| `save` same ID twice | Same ID, new content | Overwrites old entry | Subclass is append-only, no overwrite |
| `findById("missing")` | Valid nonexistent ID | `undefined` | Subclass throws not-found error |
| `findById("a")` repeatedly | No intervening writes | Content stays unchanged | Subclass uses unstable underlying source |
| Validation errors | Invalid ID/type | Defined contract error | Subclass silently alters or swallows error |

A **contract test** must run **through the interface consumers know**, including call sequences. Testing only that `save` returns `Promise<void>` leaves unverified whether `findById` satisfies read-your-writes.

### 5.1. Readable Does Not Imply Writable

A read-only archive store may serve consumers needing only **document lookup** perfectly well. What is wrong is making the archive claim it has **all capabilities of a writable store** via inheritance.

Put differently:

> **It is not `ReadOnlyDocumentStore` that is inherently wrong; `ReadOnlyDocumentStore extends DocumentStore` is suspicious if `DocumentStore` promised write capability.**

This is the basis for splitting contracts around **capabilities callers actually need**.

## 6. After Refactoring: Splitting Read and Write Interfaces by Capability

A suitable approach uses **Interface Segregation** and **Replace Inheritance with Delegation/Implementation** when needed. Define small contracts:

- `DocumentReader`: reads documents by ID.
- `DocumentWriter extends DocumentReader`: in addition to reading, promises saving and reading back saved content.

An archive store implements only `DocumentReader`. A writable store implements `DocumentWriter`. Read-only classes are not forced to inherit a class containing `save`.

### 6.1. TypeScript: Consumer-Side Contracts

~~~ts
// document-contract.ts
export type Document = Readonly<{
  id: string;
  content: string;
}>;

export interface DocumentReader {
  /**
   * Given a non-empty id, returns the document or undefined if missing.
   * No write side effects.
   */
  findById(id: string): Promise<Document | undefined>;
}

export interface DocumentWriter extends DocumentReader {
  /**
   * Given a non-empty id and string content:
   * saves/overwrites the document; when the Promise resolves successfully,
   * findById(id) must return the content just written.
   */
  save(document: Document): Promise<void>;
}
~~~

TypeScript does not enforce comment promises automatically; **tests and implementations** must uphold semantics. Having `DocumentWriter extends DocumentReader` here makes sense if in this domain **every writable store is also readable**. If the system has a **write-only command port**, it can be an independent interface without extending `DocumentReader`.

### 6.2. In-Memory Store With Both Read and Write

~~~ts
// in-memory-document-store.ts
import {
  type Document,
  type DocumentWriter,
} from "./document-contract";

function assertValidId(id: string): void {
  if (typeof id !== "string" || !id.trim()) {
    throw new Error("Invalid document id");
  }
}

export class InMemoryDocumentStore implements DocumentWriter {
  private readonly records = new Map<string, string>();

  async save(document: Document): Promise<void> {
    if (
      !document ||
      typeof document.content !== "string"
    ) {
      throw new Error("Invalid document");
    }
    assertValidId(document.id);
    this.records.set(document.id, document.content);
  }

  async findById(id: string): Promise<Document | undefined> {
    assertValidId(id);
    const content = this.records.get(id);
    return content === undefined
      ? undefined
      : { id, content };
  }
}
~~~

This class can be passed to any consumer accepting `DocumentReader` **or** `DocumentWriter`. Because all fields in the example are primitives, returning a new object ensures consumers hold no mutable alias into the internal `Map`.

### 6.3. Read-Only Archive No Longer Pretends to Have `save`

~~~ts
// archive-document-reader.ts
import {
  type Document,
  type DocumentReader,
} from "./document-contract";

export class ArchiveDocumentReader implements DocumentReader {
  private readonly records: ReadonlyMap<string, string>;

  constructor(seed: readonly Document[]) {
    this.records = new Map(
      seed.map((document) => [
        document.id,
        document.content,
      ] as const)
    );
  }

  async findById(id: string): Promise<Document | undefined> {
    if (typeof id !== "string" || !id.trim()) {
      throw new Error("Invalid document id");
    }
    const content = this.records.get(id);
    return content === undefined
      ? undefined
      : { id, content };
  }
}
~~~

`ArchiveDocumentReader` has no `save`; that is an **intentional absence of capability**, not an unexpected runtime exception. Because it satisfies `DocumentReader`, any read-only consumer can use it.

In this example, the constructor treats `seed` as **already validated data with unique IDs**. For external data, validate IDs, content, and duplicate-ID policy before building the Map. With duplicate IDs in `seed`, `Map` retains the last occurrence—a choice that may not suit a real archive contract.

`ReadonlyMap` prevents mutations only through references typed readonly; keeping the Map unexported and omitting write methods is the **key ownership boundary**. It is not proof that external storage data never changes.

### 6.4. Two Consumers With Two Kinds of Expectations

~~~ts
// document-consumers.ts
import {
  type Document,
  type DocumentReader,
  type DocumentWriter,
} from "./document-contract";

export async function readContent(
  reader: DocumentReader,
  id: string
): Promise<string | undefined> {
  return (await reader.findById(id))?.content;
}

export async function saveThenRead(
  writer: DocumentWriter,
  document: Document
): Promise<Document> {
  await writer.save(document);
  const saved = await writer.findById(document.id);
  if (!saved) {
    throw new Error("Saved document disappeared");
  }
  return saved;
}
~~~

`readContent` **does not care** whether it reads from RAM, archive, or database. `saveThenRead` explicitly declares that it **requires write capability**; the compiler rejects passing a properly typed `ArchiveDocumentReader` into a `DocumentWriter` parameter.

Instead of pushing error avoidance to runtime, the design expresses **capability differences in the contract**. This also cuts `instanceof` branches and reduces Shotgun Surgery when new store types arrive.

### 6.5. Relationships After the Change

~~~mermaid
flowchart TD
    A["Read-only consumer"] --> R["DocumentReader"]
    B["Consumer needing save + read-back"] --> W["DocumentWriter"]
    W -- "extends by contract" --> R
    C["ArchiveDocumentReader"] -. "implements" .-> R
    D["InMemoryDocumentStore"] -. "implements" .-> W
    B --> E["save then findById"]
~~~

**Interface inheritance** in the diagram is a contractual relationship: any `DocumentWriter` genuinely satisfies the `DocumentReader` capability. We removed semantically wrong class inheritance without **having to abandon every form of inheritance**.

## 7. Focused Testing: Testing From the Caller's Perspective

Evaluating substitutability requires testing **behavior consumers actually observe**, not merely newly overridden methods.

### 7.1. Reproducing the Violation in the Old Design

Vitest example running against the Section 4 code snippets:

~~~ts
// document-before.test.ts
import { describe, expect, it } from "vitest";
import {
  DocumentStore,
  ReadOnlyDocumentStore,
} from "./document-before";
import { saveThenRead } from "./document-consumer-before";

const sample = { id: "doc-1", content: "hello" };

describe("substitutability violation", () => {
  it("parent class satisfies consumer call", async () => {
    const result = await saveThenRead(
      new DocumentStore(),
      sample
    );
    expect(result).toEqual(sample);
  });

  it("subclass rejects a valid parent operation", async () => {
    await expect(saveThenRead(
      new ReadOnlyDocumentStore(),
      sample
    )).rejects.toThrow("Read-only store cannot save");
  });
});
~~~

The second test **actively demonstrates the current design flaw**: a valid parent-contract call fails on the subclass. It does not mean we want the product to keep this error. Once interfaces are split, a read-only archive **is no longer advertised** as a writer.

### 7.2. Shared Contract Tests for Writable Implementations

To avoid testing only a single class, write a test suite against **`DocumentWriter`** using a factory to construct implementations. New implementations intended to substitute for a writer can be added to the same list.

~~~ts
// document-writer.contract.test.ts
import { describe, expect, it } from "vitest";
import {
  type DocumentWriter,
} from "./document-contract";
import {
  InMemoryDocumentStore,
} from "./in-memory-document-store";

type WriterFactory = Readonly<{
  name: string;
  create: () => DocumentWriter;
}>;

const implementations: readonly WriterFactory[] = [
  {
    name: "InMemoryDocumentStore",
    create: () => new InMemoryDocumentStore(),
  },
  // Add database/adapter implementations after verifying
  // the same read-your-writes contract.
];

for (const implementation of implementations) {
  describe("DocumentWriter contract: " + implementation.name, () => {
    it("saves and immediately reads back new content", async () => {
      const store = implementation.create();
      await store.save({ id: "a", content: "first" });
      expect(await store.findById("a")).toEqual({
        id: "a",
        content: "first",
      });
    });

    it("allows overwriting the same ID", async () => {
      const store = implementation.create();
      await store.save({ id: "a", content: "first" });
      await store.save({ id: "a", content: "second" });
      expect(await store.findById("a")).toEqual({
        id: "a",
        content: "second",
      });
    });

    it("allows empty content", async () => {
      const store = implementation.create();
      await store.save({ id: "empty", content: "" });
      expect(await store.findById("empty")).toEqual({
        id: "empty",
        content: "",
      });
    });

    it("returns undefined for nonexistent ID", async () => {
      const store = implementation.create();
      expect(await store.findById("missing")).toBeUndefined();
    });

    it("rejects blank IDs", async () => {
      const store = implementation.create();
      await expect(store.save({
        id: " ",
        content: "x",
      })).rejects.toThrow();
      await expect(store.findById(" ")).rejects.toThrow();
    });
  });
}
~~~

If `DatabaseDocumentStore` is added later, do not blindly append it to the list just for coverage. First verify that it genuinely shares **the same overwrite semantics, empty-content handling, not-found output, and read-your-writes guarantee**. If the database provides only eventual consistency, design an appropriate contract rather than editing tests to ignore `DocumentWriter`'s promise.

### 7.3. Testing Read Consumers With Both Writer and Archive

~~~ts
// document-reader.contract.test.ts
import { describe, expect, it } from "vitest";
import {
  ArchiveDocumentReader,
} from "./archive-document-reader";
import {
  InMemoryDocumentStore,
} from "./in-memory-document-store";
import { readContent } from "./document-consumers";

describe("DocumentReader consumers", () => {
  it("archive serves read-only callers", async () => {
    const reader = new ArchiveDocumentReader([
      { id: "history", content: "snapshot" },
    ]);
    expect(await readContent(reader, "history"))
      .toBe("snapshot");
    expect(await readContent(reader, "missing"))
      .toBeUndefined();
  });

  it("writer also serves read-only callers", async () => {
    const writer = new InMemoryDocumentStore();
    await writer.save({
      id: "current",
      content: "latest",
    });
    expect(await readContent(writer, "current"))
      .toBe("latest");
  });
});
~~~

This demonstrates **proper substitutability per contract**: both archive and writable store are `DocumentReader`s; only the writable store is a `DocumentWriter`.

### 7.4. Check Both Compile Time and Runtime

TypeScript catches that `ArchiveDocumentReader` **lacks `save`** when a consumer asks for `DocumentWriter`:

~~~ts
import {
  ArchiveDocumentReader,
} from "./archive-document-reader";
import { saveThenRead } from "./document-consumers";

const archive = new ArchiveDocumentReader([]);
const sample = { id: "a", content: "x" };

// Illustrates compile-time error; DO NOT call at runtime:
// saveThenRead(archive, sample);
// Reason: ArchiveDocumentReader lacks save().
~~~

Do not assume the compiler can fully verify LSP. `InMemoryDocumentStore` and another class both implementing `DocumentWriter` can still **return stale data, drop writes, or throw on valid inputs**. Shared contract tests verify the promises types cannot express.

## 8. A Subtler Violation: Caching Alters Semantics Without Throwing

A subclass can keep every signature and always resolve Promises while still failing to substitute for its parent. Consider a store caching reads **without invalidating on writes**:

~~~ts
// stale-cache-before.ts
import {
  type Document,
  DocumentStore,
} from "./document-before";

export class StaleCachedDocumentStore extends DocumentStore {
  private readonly cached = new Map<
    string,
    Document | undefined
  >();

  override async findById(
    id: string
  ): Promise<Document | undefined> {
    if (this.cached.has(id)) {
      return this.cached.get(id);
    }
    const result = await super.findById(id);
    this.cached.set(id, result);
    return result;
  }
}
~~~

Even though `findById` matches the type, it returns **cached values**. Calls to inherited `save` do not clear the cache, so consumers can receive stale content after an overwrite.

### 8.1. State-Sequence Tests Expose Broken Postconditions

~~~ts
// stale-cache-before.test.ts
import { expect, it } from "vitest";
import {
  StaleCachedDocumentStore,
} from "./stale-cache-before";

it("broken cache weakens read-your-writes", async () => {
  const store = new StaleCachedDocumentStore();
  await store.save({ id: "a", content: "v1" });
  expect(await store.findById("a")).toEqual({
    id: "a",
    content: "v1",
  });

  await store.save({ id: "a", content: "v2" });

  // Characterization: actual output violates contract.
  expect(await store.findById("a")).toEqual({
    id: "a",
    content: "v1",
  });
});
~~~

This test **records a bug**, not desired acceptance criteria. The `DocumentWriter` contract test expects `"v2"` after the second save and fails if this broken cached implementation is added to the factory list.

### 8.2. Fix via Composition or Override?

If caching has real value, use a **decorator** implementing `DocumentWriter`, wrapping an inner `DocumentWriter` and invalidating on write. You could also fix the subclass by overriding `save` to honor the contract, though you must examine state, transactions, races, and ownership. **Composition usually clarifies that caching is a policy wrapping reads/writes**, not "a fundamentally different kind" of document store.

You do not have to discard inheritance in every case. What matters is testing all valid consumer call sequences. With concurrent requests, fixing caching must account for **in-flight reads, locking, versions, or conditional invalidation**; simply deleting a cache key after `save` may not guarantee read-your-writes across interleaved operations.

### 8.3. No Free "Eventual Consistency" Just Because the Backend Differs

An adapter querying an asynchronous replica can be valid for a read API with an **eventual consistency** contract. Yet it must not claim to be this example's `DocumentWriter` if it breaks read-your-writes after `save`. To support it, you can:

- Read back from primary after writes;
- Return a version token and provide a read-after-version API;
- Extract an interface with different consistency guarantees;
- Or wait until data is applied before resolving `save`, if cost and contract allow.

What must be preserved is **the semantics consumers are allowed to depend on**, rather than locking into a fixed database mechanism.

## 9. Subtler Forms of Substitutability Violations

### 9.1. Tightening Preconditions With Hidden Limits

`BaseExporter.export(report)` promises to export any schema-valid report, yet `CsvExporter` accepts only reports under 1,000 rows and throws on larger data. If that limit is absent from the shared contract, it is a **new precondition**.

The solution does not necessarily require CSV to support infinite rows. You can:

- State **promised limits** explicitly on the interface;
- Separate distinct capabilities;
- Stream data appropriately;
- Or supply the bounded exporter only to consumers accepting that limit rather than claiming general exporter substitutability.

### 9.2. Weakening Postconditions With Premature Results

The parent `PaymentProcessor.capture()` promises returning `captured` after confirming the transaction; a subclass returns `captured` as soon as the request is queued. The return type is identical, yet the **business state** differs.

Renaming to `captureAsync` or `submitCapture` is only part of the fix: define `pending`, `captured`, errors, idempotency, and confirmation timing in the contract.

### 9.3. Changing Error Behavior

The parent returns `undefined` when not found; the subclass throws `NotFoundError`. Callers may treat missing data as normal without `try/catch`. That change can let unhandled errors escape requests.

Yet if the parent contract permits both behaviors and requires consumers to handle them, it does not necessarily violate LSP. **Read the published promises.**

### 9.4. Adding Unexpected Side Effects

A parent `QuoteCalculator` is treated as a pure calculation; a subclass automatically writes to a database or sends email on every calculation. Callers may invoke it repeatedly for previews and accidentally trigger duplicate transactions. The numeric return signature still matches, yet side effects break a pure-call contract.

### 9.5. Altering Stability of Returned Data

The parent returns **independent copies**; the subclass returns references to an internal mutable collection. Callers can mutate results and corrupt store state. That is an ownership/aliasing bug even if fields are typed `readonly` in TypeScript.

### 9.6. Altering Ordering or Consistency

The parent promises `listEvents()` sorted chronologically ascending; the subclass returns database rows without `ORDER BY`. Consumers can produce wrong reports even when every individual event is valid.

For async streams, a subclass **replaying, dropping, or reordering events** can break the contract even though both return `AsyncIterable<Event>`.

## 10. "Is-a" Alone Is Insufficient to Conclude Inheritance Is Suitable

In everyday language, **"an archive is also a kind of document store"** sounds reasonable. Yet API semantics decide substitutability: `DocumentStore` in the example means *a store capable of reading and writing*, while archive is read-only. To call both stores, name the shared concept **`DocumentReader`** or `DocumentSource`, and split out write capability.

A real-world taxonomic relationship is not automatically a **substitutability relationship under software contracts**.

### 10.1. Classic Example: Square and Mutable Rectangle With Setters

If `Rectangle` permits changing width **without changing height**, a `Square` enforcing equal sides violates this:

~~~ts
class Rectangle {
  constructor(
    public width: number,
    public height: number
  ) {}

  setWidth(value: number): void {
    this.width = value;
  }
}

class Square extends Rectangle {
  override setWidth(value: number): void {
    this.width = value;
    this.height = value;
  }
}

function resizeWidthOnly(rectangle: Rectangle): void {
  const oldHeight = rectangle.height;
  rectangle.setWidth(10);
  if (rectangle.height !== oldHeight) {
    throw new Error("Height unexpectedly changed");
  }
}
~~~

`resizeWidthOnly(new Rectangle(4, 4))` meets expectations; `resizeWidthOnly(new Square(4, 4))` throws. Geometrically, a square is a rectangle. Yet in a **mutable API with independent setters**, square behavior cannot substitute for the promised rectangle behavior.

This example has another issue: because `width` and `height` are public, callers can assign directly and break `Square`'s equal-sides invariant. A real design should encapsulate state or use **immutable value objects** sharing read-only interfaces like `Shape.area()` under a shared contract.

Takeaway: **real-world set inclusion does not prove a mutable inheritance relationship is valid**.

### 10.2. Why Getter-Only Can Change the Story

If consumers only need `area()` or `getWidth(), getHeight()` and are never promised independent resizing of two dimensions, `Square` can satisfy a smaller interface. **The published set of operations determines** whether a subclass can substitute.

Therefore, adjusting the abstraction **to match actual capabilities** works far better than adding `if (instanceof Square)` everywhere.

## 11. When Should Inheritance Be Kept?

Not every hierarchy is a code smell. Inheritance can fit when:

- Subclasses genuinely uphold the **same observable contract** as the parent.
- The parent provides a meaningful, protected **shared algorithm or shared invariants**.
- Extension points are clearly designed: subclasses customize one step without breaking ordering or overall postconditions.
- Consumers can use subclasses without knowing their concrete type.
- **Shared contract tests** or equivalent evidence cover substitutable implementations.
- The hierarchy is reasonably stable and does not force subclasses to override most methods to throw `NotSupported`.

### 11.1. A Legitimate Inheritance Case

Suppose `AbstractPriceFormatter` clearly publishes that `format(amountMinor)` always returns a non-empty string for any safe integer without side effects. A subclass varying locale separators while keeping the contract can be a valid extension.

Still, in many projects, an injected function or strategy is much simpler than an abstract class. Evaluate **the value of shared implementation and change boundaries**, rather than choosing inheritance at any cost to reuse a few lines.

### 11.2. Template Method Does Not Grant License to Break Invariants

In Template Method, the parent controls sequence and subclasses override specific steps. If a subclass skips validation or alters postconditions so the shared algorithm breaks, that is still a substitutability violation.

Hooks should have **their own contracts**; tests must check **outputs on the parent's public methods**, not just hooks. Use `final` in languages that support it, or wrap the algorithm via composition to prevent dangerous overrides; TypeScript lacks built-in `final` unlike some other languages.

### 11.3. Composition Must Also Honor Contracts

Switching from inheritance to decorator/composition does not automatically satisfy LSP. A `CachedDocumentWriter` implementing `DocumentWriter` that returns stale data still breaks the contract. **Inheritance relationships** are a design signal; **substitutable behavior** is the substantive test.

## 12. Choosing Refactoring by Root Cause

| Confirmed Problem | Technique to Consider | Benefit | Risk to Guard Against |
| --- | --- | --- | --- |
| Subclass does not support several parent methods | **Extract Interface / Interface Segregation** | Reveals real capabilities | Avoid broad interfaces containing fake methods |
| Inheritance used solely for code reuse | **Replace Inheritance with Delegation/Composition** | Separates implementation reuse from "is-a" | Wrapper must still uphold contracts when implementing interfaces |
| Method valid only for some subclasses | **Push Down Method** or separate interface | Stops promising capabilities to unsupported classes | Check consumers of the legacy API |
| Shared attributes/logic genuinely share semantics | Verified **Pull Up Method / Extract Superclass** | Reduces Duplicate Code | Do not merge policies with different reasons to change |
| Subclass needs different input limits | **Named policy/capability** or separate contract | Callers know limits early | Do not obscure errors via casts or type flags |
| Subclass returns results differing in certainty | **Discriminated Union / Result type** | Protects business distinctions | Callers must handle variants properly |
| Invariants tied to a concrete class | **Encapsulate Field / Move Method** | Protects state in the right place | Avoid pulling external I/O or policy into entities |
| Callers use `instanceof` on many subtypes | **Revisit abstraction** | Cuts Repeated Conditionals and Shotgun Surgery | Some type switches on public unions can be valid |
| Eventual backend while parent promises read-your-writes | **Separate consistency contract** or adjust adapter | Stops making false guarantees | Verify transactions and concurrency |

**There is no mandatory refactoring formula.** If two implementations genuinely share a contract, simply fix the buggy subclass. If the parent abstraction promised wrong capabilities to everyone, splitting contracts may be necessary. If `extends` only shared a helper, composition or pure functions may be clearer.

## 13. Consumer-Driven Evaluation Process

~~~mermaid
flowchart TD
    A["Suspect Inappropriate Inheritance"] --> B["List consumers of the parent type"]
    B --> C["Write down expectations: inputs, outputs, errors, side effects"]
    C --> D["Map valid call sequences"]
    D --> E["Run contract tests on parent and subclasses"]
    E --> F{"Does subclass keep all parent promises?"}
    F -- "Yes" --> G["Keep inheritance if it adds real value"]
    F -- "No" --> H{"Implementation bug or intentional capability difference?"}
    H -- "Implementation bug" --> I["Fix subclass, cache, invariant, or error mapping"]
    H -- "Capability difference" --> J["Split interface / composition / policy"]
    I --> K["Regression and contract tests"]
    J --> L["Migrate consumers by capability"]
    L --> K
    G --> M["Assess coupling and inheritance cost"]
    K --> M
    M --> N["Track changes, bugs, and edit scope"]
~~~

### Step 1 — List Consumers of the Parent Class

Do not read only the subclass. Inspect controllers, application services, batch jobs, plugins, UI adapters, and tests using the parent class **as a contract**. Record the call sequences they perform.

### Step 2 — Break the Contract Into Testable Claims

For `save`:

1. Non-empty ID and string content are valid inputs;
2. Empty content is accepted;
3. After `save` succeeds, reads return the written data;
4. Writing the same ID overwrites;
5. Reading a nonexistent ID returns `undefined`;
6. Failure of one call does not silently alter data for another ID.

Confirm these promises **truly belong to the module's contract**, rather than inferring them from a single existing implementation.

### Step 3 — Classify Subclasses

For each subclass:

- Does it **not support** a published method?
- Does it demand tighter inputs?
- Does it return weaker results or stale data?
- Does it change error scope, ordering, side effects, or lifecycle?
- Does it hold shared state allowing consumer A to affect consumer B?

An override throwing `NotSupported` is easy to spot. An override reading from a stale cache, using another timezone, or swallowing payment errors is harder to notice.

### Step 4 — Ask "Is This Difference a Bug?"

If a cache simply lacks invalidation, fix the implementation to preserve the contract. If an archive **lacks write privilege by design**, trying to fix `save` by faking success makes things worse. In that case, **fix the abstraction** instead of the archive behavior.

### Step 5 — Choose Minimal Contracts

For read-only consumers, use `DocumentReader`. For write-and-verify consumers, use `DocumentWriter`. Avoid passing an all-capability base class just for easy DI registration.

### Step 6 — Protect Public APIs and Migration

If `DocumentStore` is already used by external packages, you cannot drop the class or change `save` immediately without assessing compatibility. Introduce new interfaces, migrate internal code first, keep adapters at legacy entry points during a controlled period, and deprecate on schedule.

### Step 7 — Test and Measure After Refactoring

Run shared contract tests per implementation, consumer unit tests, DB/cache integration tests, and API/DI tests as appropriate. For distributed systems, add **read-after-write, concurrent writes, retries, and network failure** tests matching explicit guarantees.

## 14. Temporal Consistency and Side Effects: Limits of Unit Tests

In the RAM example, `await save()` then `findById()` works immediately. Yet stores backed by databases, replicas, or distributed caches face different choices:

| Situation | Contract to Clarify | Appropriate Test |
| --- | --- | --- |
| Write to primary, read from replica | Is read-your-writes guaranteed? | Post-write integration test, version tokens if needed |
| Two requests write the same ID | Last-write-wins, optimistic lock, or conflict rejection? | Ordering, version, and concurrency tests |
| Eventual write queue | Does `save()` resolving mean queued or stored? | State and completion-timing tests |
| Cache storing lookup results | Is cache invalidated on write/overwrite? | `save → read → overwrite → read`, stale cache tests |
| Write fails mid-way | Partial state possible? Transactions or retries? | Failure injection and rollback/consistency tests |
| Permission checks | Is `findById` allowed to read every document? | Boundary authorization/integration tests |
| Provider timeout | Uncertain whether write succeeded or failed? | Idempotency and post-timeout state checks |

**Unit tests using `Map` do not prove production database behavior.** If the parent contract demands durability, authorization, and cross-process consistency, verify at the real boundaries. Never lower the contract just because a new implementation struggles to meet it; or publish a new interface with distinct guarantees.

### 14.1. Do Not Conflate "Unsupported" With "Transient Failure"

An archive disallowing writes is an **intentional lack of capability**. A writer unable to write because the database is unavailable is a **failure within a supported capability**. The two are not equivalent.

If a writer is allowed to throw `StorageUnavailable` when the backend fails, a subclass throwing it during a network outage **does not violate LSP**. Yet a class always throwing `UnsupportedOperation` for every valid input because it **lacks write capability** cannot substitute for a writer promising that capability.

### 14.2. A Contract Does Not Promise Zero Errors

All real I/O can fail. An interface cannot promise "never throws" when external systems are unstable. What must be defined is **the set of failure scenarios and representations** consumers can reasonably handle.

A subclass must not invent out-of-contract business restrictions, while contract-permitted failure modes remain valid. Distinguish **functional limits** from **operational failures** to evaluate accurately.

## 15. When Wrong Substitution Breeds Other Code Smells

| Code Smell | How It Can Arise | Direction to Address |
| --- | --- | --- |
| **Repeated Conditionals** | Callers keep writing `if (instanceof ReadOnlyStore)` | Split capability interfaces by use case |
| **Shotgun Surgery** | Adding a subclass forces edits across many callers | Set accurate contracts, reduce type switches |
| **Long Method** | One method collects branches for special subclasses | Move differences into policies or suitable result types |
| **Large Class** | Base class bundles read, write, delete, archive, audit, import/export | Interface Segregation and responsibility separation |
| **Feature Envy** | Callers inspect deep subclass state to decide whether to call a method | Encapsulate capabilities, avoid leaking internals |
| **Duplicate Code** | Subclasses copy validation or caching with differing semantics | Share math/validation that truly matches; do not merge distinct rules |
| **Middle Man** | Creating forwarding-only subclasses just to reuse base | Consider composition or small functions |
| **Inconsistent Interfaces** | Subclasses return inconsistent errors/nulls/results | Define clear contracts and mapping adapters |
| **Mutable Data / Global Data** | Subclasses share `currentTenant` or unpartitioned mutable caches | Isolate state and ownership to the right scope |

Wrong inheritance rarely stays a local flaw. It leaks "what concrete kind is this object?" into consumers, undermining substitutability—the very benefit polymorphism aims to provide.

## 16. Evidence and Metrics When Evaluating a Hierarchy

| Evidence/Metric | Investigation Clue | Limitation |
| --- | --- | --- |
| **Number of overrides throwing `NotSupported`** | Does the base class carry too many capabilities? | Conditional support APIs need clear definitions |
| **Number of `instanceof` checks in callers** | Must callers know implementation details to avoid failures? | Type guards on public unions can sometimes be right |
| **Share of subclasses overriding parent methods** | Is inheritance used only to grab partial code? | Many overrides do not automatically violate LSP |
| **Shared contract test failures** | Which postconditions or preconditions are broken? | Tests cover only written cases |
| **Ripple edits when adding a subtype** | Does polymorphism actually ease extension? | Public requirement changes can legitimately touch callers |
| **Co-change between base and subclasses** | Do base edits frequently force child edits? | Shared algorithms may legitimately evolve together |
| **Bugs from stale caches, timeouts, invalidation** | Are timing/consistency guarantees violated? | Needs root-cause and storage semantics analysis |
| **Test/fixture complexity** | Must consumer tests construct special subclasses? | Integration tests still require real resources |
| **Width of the base public API** | Are there methods not belonging to every subclass? | Wide public APIs can still fit homogeneous domains |
| **Runtime overhead after switching to composition** | Are there excessive wrappers/allocations? | Do not judge design quality from microbenchmarks alone |

There is no formula such as "more than three inheritance levels is bad" or "over 50% overrides means delete." Use indicators to **pick where to verify**, then decide based on consumers and contracts.

### 16.1. Before/After on the Document Store Example

| Aspect | Before Refactor | After Refactor |
| --- | --- | --- |
| Archive treated as writer | Yes, because `extends DocumentStore` | No, only `implements DocumentReader` |
| Read-only callers | Receive large class with `save` | Receive small `DocumentReader` |
| Write callers | Could receive read-only and fail at runtime | Require `DocumentWriter` |
| Contract of `save` | Could be overridden to throw unsupported | Only implementations promising writes accept the interface |
| Shared tests | Easy to test only the concrete class | Have `DocumentWriter` contract tests |
| Adding another read-only store | Risk of adding subtype branches | Implement `DocumentReader` |
| Real database guarantees | Not yet present | **Still absent**; requires integration tests |

The example proves **contracts align with capabilities** and reduces cases where callers must avoid subtypes, rather than proving a production system achieves distributed consistency.

## 17. Self-Assessment Scenarios

### Scenario A — Archive Store Inherits Store With `save`

`ArchiveStore extends WritableStore`, overriding `save` to throw `ReadOnly`. A controller accepts `WritableStore` and sometimes needs to save user updates.

**Question:** Is this a valid substitutable subtype?

**Hint:** No, if `WritableStore` promises saving valid data. Split `Reader` and `Writer` or fitting capabilities. Do not force the controller to check `instanceof ArchiveStore`.

### Scenario B — Unpublished Size Limit

`BaseFileExporter` accepts valid reports of any size within system limits. `MobileFileExporter` supports at most 1 MB and throws on 2 MB. The API remains `export(report): Promise<Url>`.

**Question:** What happens here?

**Hint:** The subclass tightened the precondition if the base promised 2 MB support. Define limits in a distinct capability/contract, stream data, or pass it only to consumers accepting that constraint. Renaming the class does not fix LSP.

### Scenario C — Cache Returns Stale Data

`CachedDocumentStore` extends `DocumentStore`, overrides `findById`, yet omits invalidation after `save`. Tests calling `save` once all pass.

**Hint:** A sequence test `save(v1) → read → save(v2) → read` catches it. Fix invalidation, inspect concurrency, or use a contracted decorator; identical signatures are not enough.

### Scenario D — Payment Authorize and Capture

`AuthorizationOnlyPayment` extends `PaymentProcessor`, where the parent's `capture()` promises to settle the transaction. The subclass returns `success` when it only authorized.

**Hint:** Weakened postcondition and wrong state. Separate `authorize` and `capture` by capability and clearly define `authorized` and `captured` states. Test idempotency and real failures.

### Scenario E — Square Inherits Mutable Rectangle

`Rectangle.setWidth` promises unchanged height; `Square.setWidth` forces height equal to width to preserve equal sides.

**Hint:** Violates rectangle consumer promises. Use an area interface, immutable value objects, or a hierarchy without independent setters; do not fix by forcing callers to check `instanceof Square`.

### Scenario F — Repositories Differ in Representing Not Found

`Reader.findById` specifies returning `undefined` when missing. The SQL adapter returns `undefined`; an external API adapter throws `Http404`.

**Hint:** The API adapter should map legitimate 404s to `undefined` if semantically equivalent and allowed by security policy. Do not map 403 or timeouts to "not found" just for uniformity.

### Scenario G — Subclass Only Adds Telemetry

`MeasuredWriter` only records timing metrics then calls parent `save`. The writer contract requires no metrics and permits best-effort telemetry.

**Hint:** Substitutable if telemetry does not alter outcomes, errors, or critical ordering. If a metric exporter throws and fails the save call **after the write already succeeded**, that can break the contract; define and test the telemetry failure policy.

### Scenario H — Eventual Consistency Hidden Behind the Same Type

Parent `DocumentWriter` promises immediate read-back after `save`. A subclass uses a message queue; `save` resolves when queued while data appears seconds later.

**Hint:** Matching `Promise<void>` does not make postconditions equivalent. You may need `SubmitDocumentCommand`, returning a job/version token, or waiting for application before resolving if keeping the contract.

### Scenario I — Parent Does Not Mutate Input; What About Subclass?

`BaseNormalizer.normalize(input)` promises not to mutate the source object. A subclass optimizes by sorting `input.items` in place to save allocations.

**Hint:** If non-mutation of inputs is part of the contract, the subclass violates it even with identical outputs. Test input snapshots and consumer aliases; copy or use another algorithm when needed.

### Scenario J — Subclass Supports More

`InMemoryDocumentStore` additionally offers `count()` beyond `DocumentWriter`'s `findById` and `save`. Consumers taking `DocumentWriter` never call `count`.

**Hint:** Supporting extra methods does **not** by itself break LSP, provided `DocumentWriter`'s published behaviors remain intact. Avoid turning `count` into an implicit expectation for all writers.

### Scenario K — Overly Wide Parent Where Every Subclass "Has All Methods"

`BaseProvider` has `getQuote`, `reserve`, `cancel`, `track`, `refund`. Every subclass implements all methods, yet some throw `UnsupportedOperation`.

**Hint:** The compiler is satisfied, yet the interface is overly broad. Separate real capabilities rather than merging everything under "provider." Design from callers before introducing shared interfaces.

## 18. Checklist Before Keeping or Changing an Inheritance Relationship

- [ ] Identified **real consumers using the parent class** and the calls they are allowed to make.
- [ ] Written down **contracts for valid inputs, outputs, states, exceptions, and timing** for key methods.
- [ ] Checked whether the subclass **tightens preconditions** beyond the parent contract.
- [ ] Checked whether the subclass **weakens postconditions** or read-your-writes.
- [ ] Verified **invariants and state sequences** across multiple calls.
- [ ] Checked whether the subclass introduces new errors for **valid inputs** or swallows critical errors.
- [ ] Checked **mutation, aliasing, ordering, side effects, async, and concurrency** if part of the contract.
- [ ] Looked for overrides throwing `NotSupported`, capability flags, and caller `instanceof` checks.
- [ ] Distinguished **implementation bugs** from **intentional capability differences**.
- [ ] Considered consumer-focused small interfaces, composition/delegation, or policies before building a wider base class.
- [ ] Built shared contract tests executed through **consumer types/interfaces**, not just subclass-only tests.
- [ ] Verified real boundaries with integration tests when guarantees involve DBs, caches, queues, or external APIs.
- [ ] Checked whether `extends` carries **genuine shared invariants/algorithms** or exists solely for code reuse.
- [ ] Protected public APIs/DI and migration plans if removing or altering the hierarchy.
- [ ] Evaluated consequences for co-change, fixture cost, special branches, and extensibility.
- [ ] Avoided concluding solely from type names, inheritance depth, or compiler results.

### Key Takeaways

**A subclass cannot substitute for a parent class merely because it declares `extends` and compiles cleanly.** Substitutability must be evaluated from **what consumers are permitted to expect**: valid inputs, outputs, invariants, exceptions, side effects, and observable timing. When a subclass lacks a capability promised by the parent, consider **splitting interfaces by capability** instead of throwing `NotSupported`. When a subclass is simply mis-implemented, fix the behavior and guard it with **contract tests**. Keep inheritance where behavioral relationships hold firm; use composition or delegation when only implementation reuse is needed. **Good design is one where consumers never have to know the subtype to avoid errors.**
