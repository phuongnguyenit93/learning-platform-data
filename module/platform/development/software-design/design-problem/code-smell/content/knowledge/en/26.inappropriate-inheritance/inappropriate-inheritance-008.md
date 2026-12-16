# Assessing Impact on Public APIs and Existing Subclasses

**Inappropriate Inheritance** is a code smell that occurs when a class inherits from another primarily to reuse a few methods or implementation details, while the **"is-a"** relationship and substitution contract do not genuinely hold. The subclass may accidentally expose operations it should not support, have to override methods to throw errors, depend on `protected` details, or break from small parent edits.

A common refactoring approach is **Replace Inheritance with Delegation**: replacing `extends` with an owned component and intentional delegation. Yet when a class is already part of a **public API**, has subclasses in other applications, or is recognized by a framework via inheritance, dropping `extends` is not merely editing a few lines. Consumers relying on **inherited methods, `super`, `protected` hooks, constructors, `instanceof`, generic bounds**, or metadata can all be affected.

In the **Inappropriate Inheritance** chapter of the Code Smell module, this lesson focuses on the question: **after replacing an inheritance relationship, have we protected existing public contracts and extension points?** Like Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, a code smell is a signal to evaluate against context, tests, and maintenance costs—never delete inheritance blindly under the slogan "composition is always better than inheritance."

After this lesson, you can:

- Inventory **public APIs**, `protected` APIs, and runtime assumptions used by existing subclasses and callers.
- Distinguish **implementation reuse** from **subtype contracts** and identify Liskov Substitution Principle (LSP) violations.
- Predict the impact of removing `extends` on imports, constructors, method overrides, `super`, type checks, and external consumers.
- Design a core using **composition** while maintaining a temporary **compatibility adapter** when legacy subclasses must remain supported.
- Write characterization/contract tests covering parent call paths, existing subclasses, error paths, and substitutability.
- Plan migrations, deprecation, or breaking-change releases based on evidence rather than guesswork.

## 1. Inappropriate Inheritance: The Problem Is Not the `extends` Keyword

Consider a report-publishing class that needs to write content to storage. Wanting to reuse `upload`, a developer makes it extend `StorageClient`:

```ts
class StorageClient {
  upload(key: string, contents: string): void { /* write data */ }
  remove(key: string): void { /* delete data */ }
  exists(key: string): boolean { return false; }
}

class ReportPublisher extends StorageClient {
  publish(report: Report): string {
    const key = "reports/" + report.id + ".txt";
    this.upload(key, report.contents);
    return key;
  }
}
```

In business terms, **ReportPublisher publishes reports; it is not a general-purpose StorageClient**. Yet because of inheritance, any site holding a `ReportPublisher` can also call `remove`, `exists`, or pass it wherever `StorageClient` is accepted. The subclass's public API expands unintentionally.

This is suspicious because:

1. **Wrong role contract:** a report user could delete arbitrary keys via `publisher.remove(...)` even though the business need is solely publishing.
2. **Coupling to base class:** changing `StorageClient`'s signatures or write mechanism affects `ReportPublisher` and its subclasses even when reporting features stay unchanged.
3. **Misdirected reuse:** `ReportPublisher` needs **a save capability**, not to *become* all capabilities of a storage client.
4. **Hard to narrow API:** removing `extends` can break legacy callers and subclasses that rely on inherited methods or extension points.

Still, if in another system a "publisher" truly is **a specialized storage service** honoring the full storage contract, inheritance can make sense. Inspect behavior, consumers, invariants, and substitutability; class names or UML diagrams alone never prove a smell.

### First Questions When Inspecting a Hierarchy

| Question | Evidence to Look For | Risk If Ignored |
| --- | --- | --- |
| Does the subclass really support all parent behaviors? | Contracts, pre/postconditions, tests through base type | LSP violations, subclasses throwing `UNSUPPORTED` |
| Does inheritance exist only to use 1–2 helpers? | Called methods, reasons to change | Inherited API carries wrong responsibilities |
| Is the subclass already a public API? | Exports, packages, SDKs, downstream consumers | Removing `extends` becomes a breaking change |
| Are there subclasses outside the package? | Plugins, extension points, docs, Git history | Lost override hooks and `super` calls |
| Are `protected` members or base state used? | `protected` fields, overrides, dynamic dispatch | Must redesign extension contracts |
| Does a framework depend on the inheritance tree? | Decorators, DI, serialization, reflection, ORM | Runtime behavior shifts even when unit tests pass |

**Focus of this lesson:** before altering a hierarchy, inspect **the class's entire contract surface**, not just the smelly method.

## 2. Example Contract and Consumer Assumptions

We use TypeScript with a simulated storage gateway. A `ReportPublisher` receives text reports, normalizes IDs, and builds paths shaped `reports/<id>.txt`. To trace impact on subclasses, assume a partner wrote `AuditedReportPublisher`, customizing the path and recording a log on every upload.

Conventions **specific to this example**:

1. After `trim()`, `id` may contain only Latin letters, digits, underscores, and hyphens; non-empty. This rule prevents invalid keys and arbitrary path injection into storage.
2. `contents` is a non-empty string; this lesson omits PDF encoding, networking, write permissions, and size limits.
3. `publish` returns the key **actually used for upload**; when validation fails, no upload happens.
4. `StorageClient` supports `upload`, `remove`, and `exists`. That is a storage API, **not** a spec every new report publisher needs.
5. Existing `AuditedReportPublisher` is allowed to override `protected reportKey` and `upload`; publishing through its instance must invoke those hooks properly.
6. During a compatibility period, legacy callers may still invoke methods inherited from `StorageClient`. Only in the next major public API version may those methods be removed deliberately under a published migration.

This example does not advocate freely deletable storage APIs in production products. The gap between **desired business rules** and **legacy public surface** makes this migration scenario instructive.

Shared types and helpers:

```ts
type ReportInput = Readonly<{
  id: string;
  contents: string;
}>;

interface StorageGateway {
  upload(key: string, contents: string): void;
  remove(key: string): void;
  exists(key: string): boolean;
}

function normalizeReport(input: ReportInput): ReportInput {
  const id = input.id.trim();
  if (!/^[A-Za-z0-9_-]+$/.test(id)) {
    throw new Error("INVALID_REPORT_ID");
  }
  if (input.contents.length === 0) {
    throw new Error("EMPTY_REPORT");
  }
  return { id, contents: input.contents };
}

function defaultReportKey(id: string): string {
  return "reports/" + id + ".txt";
}
```

`normalizeReport` assumes inputs were type-checked at the TypeScript boundary. When receiving untrusted JSON, the application boundary must verify `id` and `contents` are strings before calling (TypeScript does not check runtime types). ID validation here **does not replace access permissions** or key scoping in real storage.

## 3. Before Refactoring: Inheriting Only to Use `upload()`

We add `StorageClient` calling `StorageGateway` so the example avoids database, network, or SDK dependencies:

```ts
class StorageClient {
  constructor(protected readonly storage: StorageGateway) {}

  upload(key: string, contents: string): void {
    this.storage.upload(key, contents);
  }

  remove(key: string): void {
    this.storage.remove(key);
  }

  exists(key: string): boolean {
    return this.storage.exists(key);
  }
}

class ReportPublisherBefore extends StorageClient {
  protected reportKey(id: string): string {
    return defaultReportKey(id);
  }

  publish(input: ReportInput): string {
    const report = normalizeReport(input);
    const key = this.reportKey(report.id);
    this.upload(key, report.contents);
    return key;
  }
}
```

Because `ReportPublisherBefore extends StorageClient`, callers can invoke methods unrelated to publishing:

```ts
declare const storage: StorageGateway;

const publisher = new ReportPublisherBefore(storage);
publisher.publish({ id: "week_01", contents: "Sales: 120" });

publisher.exists("reports/week_01.txt");  // Inherited behavior.
publisher.remove("reports/week_01.txt");  // Delete API exposed.

const client: StorageClient = publisher;    // Subtype relationship.
client.upload("other/notes.txt", "hello"); // Type-valid.
```

**The issue is not whether these calls definitely occur in production.** They show what the API currently *permits*. Before removing `extends`, investigate whether any consumer **actually relies on** those capabilities.

### Existing Subclasses Using `protected` and Method Overrides

A partner might write a subclass adding auditing and changing the directory:

```ts
class AuditedReportPublisherBefore extends ReportPublisherBefore {
  readonly uploadedKeys: string[] = [];

  protected override reportKey(id: string): string {
    return "audited/reports/" + id + ".txt";
  }

  override upload(key: string, contents: string): void {
    this.uploadedKeys.push(key);
    super.upload(key, contents);
  }
}

const audited = new AuditedReportPublisherBefore(storage);
audited.publish({ id: "week_01", contents: "Sales: 120" });
// Uploads to audited/reports/week_01.txt.
// audited.uploadedKeys holds one element with that key.
```

This creates **two real extension points**:

- `protected reportKey(id)` is a hook subclasses override to choose the key.
- `upload(key, contents)` is invoked via **dynamic dispatch**: inside `publish`, `this.upload` must execute `AuditedReportPublisherBefore`'s override, not bypass directly to the gateway.

If you switch the implementation to composition while ignoring these two points, normal report publishing might appear fine while **subclasses silently stop behaving as promised**.

### Shape of the Risk

```mermaid
flowchart TB
  subgraph Legacy["Before: inheritance relationship and API surface"]
    S["StorageClient: upload/remove/exists"] -->|"extends"| P["ReportPublisherBefore: publish/reportKey"]
    P -->|"extends"| A["AuditedReportPublisherBefore"]
    P --> G["StorageGateway"]
    A -->|"override reportKey + upload"| P
  end
```

The `extends` arrows reflect the described relationships, not strict UML notation. The key takeaway is that **subclasses receive the entire inherited API** and can depend on base method dispatch—a contract wider than `publish`'s own signature.

## 4. Counterexample: Dropping `extends` Immediately and Calling It Done

A short fix has the publisher hold storage directly:

```ts
class ReportPublisherDirect {
  constructor(private readonly storage: StorageGateway) {}

  publish(input: ReportInput): string {
    const report = normalizeReport(input);
    const key = defaultReportKey(report.id);
    this.storage.upload(key, report.contents);
    return key;
  }
}
```

For callers invoking only `publish` on valid reports, outputs may look identical. Yet treating `ReportPublisherDirect` as an **in-place** replacement for `ReportPublisherBefore` in a published library breaks other consumers:

```ts
// The cases below illustrate OLD code that will no longer compile
// if the public class changes directly from Before to Direct:
//
// publisher.remove("reports/week_01.txt");
// publisher.exists("reports/week_01.txt");
// const storageClient: StorageClient = publisher;
//
// class PartnerPublisher extends ReportPublisherDirect {
//   protected override reportKey(id: string) { ... }
//   override upload(key: string, contents: string) { ... }
// }
```

Beyond compile errors, JavaScript consumers using a new build may lack compile-time type checks. Calling `publisher.remove(...)` fails with missing method at runtime. Checking `publisher instanceof StorageClient` to choose a branch flips to `false`. Frameworks reading hierarchy metadata or plugins calling `super.upload` can also shift behavior.

**This is no reason to keep bad inheritance forever.** The long-term target can still be `ReportPublisherDirect` without storage APIs. Yet swapping the public class immediately is a **breaking change** if consumers rely on the inheritance contract. Distinguish:

- **Cleaner design target:** publisher exposes only `publish` and owns a writable component.
- **Safe transition mechanism:** preserve legacy call sites during the support window, mark deprecations, publish the new API, and schedule removal.

A quality refactoring is measured not only by "is `extends` gone?", but by **what real consumers observe and experience**.

## 5. Extracting a Composition Core While Keeping an Intentional Compatibility Adapter

We extract publishing into a core **not extending StorageClient**. The core accepts exactly the two capabilities it needs: key generation and uploading. Passing functions into its constructor lets an adapter preserve legacy subclass extension points.

```ts
type UploadReport = (key: string, contents: string) => void;
type ReportKeyFactory = (id: string) => string;

class ReportPublisherCore {
  constructor(
    private readonly uploadReport: UploadReport,
    private readonly reportKey: ReportKeyFactory = defaultReportKey
  ) {}

  publish(input: ReportInput): string {
    const report = normalizeReport(input);
    const key = this.reportKey(report.id);
    this.uploadReport(key, report.contents);
    return key;
  }
}
```

**The new core** has no `remove`, `exists`, `super`, or `StorageClient`. It knows only one write operation and one key builder. In team-owned new code, bootstrapping can use it directly:

```ts
function buildNewPublisher(storage: StorageGateway): ReportPublisherCore {
  return new ReportPublisherCore(
    (key, contents) => storage.upload(key, contents)
  );
}

const fresh = buildNewPublisher(storage);
fresh.publish({ id: "week_01", contents: "Sales: 120" });

// fresh.remove("..."); // Core API exposes no delete operation.
```

However, if `ReportPublisherBefore` is already a public class, we cannot switch every consumer to the new core in one compatible release. The interim solution is a **compatibility adapter** preserving the old contract while delegating publishing work to the new core:

```ts
class ReportPublisherCompat extends StorageClient {
  private readonly core: ReportPublisherCore;

  constructor(storage: StorageGateway) {
    super(storage);
    this.core = new ReportPublisherCore(
      (key, contents) => this.upload(key, contents),
      (id) => this.reportKey(id)
    );
  }

  protected reportKey(id: string): string {
    return defaultReportKey(id);
  }

  publish(input: ReportInput): string {
    return this.core.publish(input);
  }
}

class AuditedReportPublisherCompat extends ReportPublisherCompat {
  readonly uploadedKeys: string[] = [];

  protected override reportKey(id: string): string {
    return "audited/reports/" + id + ".txt";
  }

  override upload(key: string, contents: string): void {
    this.uploadedKeys.push(key);
    super.upload(key, contents);
  }
}
```

**The decisive detail lies in the adapter's two callbacks:**

```ts
// Inside ReportPublisherCompat's constructor:
// (key, contents) => this.upload(key, contents)
// (id) => this.reportKey(id)
```

Both lambdas invoke `this.upload` and `this.reportKey` **when `publish` executes**, rather than binding the parent's implementation at construction time. Subclass overrides continue to run. In this example the callbacks are never invoked during construction, so overrides never run before subclass initialization completes. If a real implementation invokes hooks **inside its constructor**, that introduces an initialization-order hazard needing separate verification.

`ReportPublisherCompat` **still extends StorageClient** and still exposes `remove` and `exists`. That is a **temporary compatibility cost**, not a claim that Inappropriate Inheritance has vanished from every API overnight. The win in this phase is that the new business core already uses composition while the legacy surface sits isolated in an adapter awaiting migration.

### Naming Considerations in a Real Library

The names `Before`, `Core`, and `Compat` are **lesson-presentation names** so both versions can appear side by side. When shipping a real library, if consumers import `ReportPublisher`, the compatibility adapter may need to remain exported **under the exact name `ReportPublisher`**; the new core can take a new name like `ReportPublication` or `ReportPublisherCore`. Renaming the export from `ReportPublisher` to `ReportPublisherCompat` immediately can also break consumers even if internal behavior is preserved.

In a later release once migration finishes, the public `ReportPublisher` can be designed **no longer extending StorageClient**. That is a separate version/contract change, not something to smuggle into a code-smell patch.

### Why Is a Compatibility Adapter Not a Pointless Middle Man?

During this phase, the adapter performs a clearly expressible responsibility: **preserving the public/protected contract for legacy consumers** while shifting publishing implementation to the new core. It may hold little code, yet it carries explicit compatibility obligations, override tests, and a support horizon.

An adapter kept **forever** once no consumers need it will eventually become a Middle Man/Speculative Generality candidate. Once deprecation completion is evidenced, retire it on schedule. A class's value depends on its actual job, not its line count.

## 6. Comparing Dependency Graphs, APIs, and Dispatch Behavior

```mermaid
flowchart TB
  subgraph Before["Before"]
    BC["StorageClient"] -->|"base of"| BP["ReportPublisherBefore"]
    BP -->|"base of"| BA["AuditedReportPublisherBefore"]
    BP --> BG["StorageGateway"]
  end
  subgraph Transitional["Transitional Phase"]
    TC["StorageClient"] -->|"base kept for compat"| TP["ReportPublisherCompat"]
    TP -->|"base of"| TA["AuditedReportPublisherCompat"]
    TP --> CORE["ReportPublisherCore: composition"]
    CORE -->|"upload/key callbacks"| TP
    TP --> TG["StorageGateway"]
  end
  subgraph Target["Target for New Clients"]
    NEW["New client"] --> C2["ReportPublisherCore"]
    C2 -->|"UploadReport"| G2["StorageGateway"]
  end
```

**New clients** depend on `ReportPublisherCore` or a meaningful publishing interface; code knows nothing about `StorageClient`. **Legacy clients** keep API and dynamic dispatch via the adapter to prevent regressions during support.

| Aspect | `ReportPublisherBefore` | `ReportPublisherCore` | `ReportPublisherCompat` |
| --- | --- | --- | --- |
| `publish(input)` | Yes | Yes | Yes |
| Public `upload/remove/exists` | Inherited | **Absent** | Preserved via inheritance |
| `protected reportKey` | Yes, subclass override | No class extension point | Preserved for old subclasses |
| `upload` override via `this.upload` | Invoked | Not applicable | Invoked via callback |
| `instanceof StorageClient` | `true` | `false` | `true` |
| Needs `StorageGateway` on creation | Yes | Needs only upload callback | Yes |
| Coupled to parent class | Yes | **No** | Yes, for compatibility |
| Suitability for new consumers | Carries extra API | Lean by capability | Primarily for migration |

**Read the table carefully:** `ReportPublisherCore` is not a **drop-in replacement** for every consumer of `ReportPublisherBefore`. It shares `publish`, **not the extension/subtype contract**. Being explicit about this avoids mislabeling a breaking change as a pure refactor.

## 7. Inventorying the Public API Before Changing a Hierarchy

In libraries or modules with external users, the **compatibility surface** extends beyond methods written directly in the class:

| Surface to Inventory | Example in This Lesson | What Can Break When Dropping `extends` |
| --- | --- | --- |
| **Inherited public methods** | `upload`, `remove`, `exists` | Legacy callers fail to compile or crash at runtime |
| **Own public methods** | `publish` | Signature, return value, errors, or validation order shift |
| **Protected hooks** | `reportKey` | Subclasses no longer override; hook stops running |
| **Protected state** | `storage` on `StorageClient` | Subclasses reading `this.storage` stop compiling |
| **Constructor contract** | `new ReportPublisher(storage)` | Parameters, overloads, or DI instantiation change |
| **`super` calls** | `super.upload(key, body)` | Base method disappears or ordering shifts |
| **Dynamic dispatch** | `this.upload` inside `publish` | Subclass overrides skipped if calling gateway directly |
| **Type relationships** | `ReportPublisher extends StorageClient` | No longer assignable where `StorageClient` is expected |
| **Runtime identity** | `instanceof StorageClient` | Branching, registries, or runtime type checks diverge |
| **Static members** | Static methods/constants on base (if any) | Inherited constructor-level statics vanish |
| **Metadata/frameworks** | Decorators, DI tokens, ORM/serialization | Framework fails to recognize class or changes scope |
| **Public exports** | Importing `ReportPublisher` | Renaming exports breaks consumer builds |
| **Generic constraints** | `T extends StorageClient` | Consumer type inference/overloads break |
| **Error behavior** | Upload throws, invalid key | Error types, timing, and side effects change |

**Do not scan only inside the repository** if the library has external plugins or SDK consumers. Read extension docs, supported version policies, entrypoints, extension examples, and published contracts. If you cannot verify whether external consumers exist, **record that evidence gap** rather than assuming "nobody uses it."

### Source Compatibility, Runtime Compatibility, and Binary Compatibility

"Compatibility" means several distinct things:

- **Source compatibility:** does existing TypeScript code still type-check and build against the new version? Dropping `upload` or `protected reportKey` breaks subclass source builds.
- **Runtime/behavior compatibility:** does compiled JavaScript or dynamic client code still invoke the right methods, see the same errors, dynamic dispatch, and `instanceof` behavior?
- **Binary/ABI compatibility:** on binary-linked platforms like Java/JVM or .NET, changing base classes, virtual methods, or constructors can break precompiled bytecode even without recompilation. Use the platform's binary API comparison tools rather than extrapolating from TypeScript examples.
- **Semantic compatibility:** do consumers get the same business meaning and side effects even when signatures stay unchanged? For example, `publish` skipping audit overrides is a **behavioral difference**.

TypeScript compiles to JavaScript, so **do not project JVM ABI rules onto this example**. Still, TypeScript/JavaScript differentiates compile-time checks from runtime JavaScript behavior. Systems with native addons, plugins, or runtime metadata can carry extra constraints.

### Hidden Assumptions Through `super` and Overrides

In `AuditedReportPublisherBefore`:

```ts
override upload(key: string, contents: string): void {
  this.uploadedKeys.push(key);
  super.upload(key, contents);
}
```

`super.upload` is not a call to "an independent function." It relies on **a method in the parent's prototype chain**. Changing the direct parent to a class without `upload` stops the subclass from compiling; another arrangement where `publish` calls `storage.upload` directly leaves the override unexecuted.

Therefore, when moving from inheritance to delegation, determine whether **the old hook is a contract to keep** or an unsupported detail. If kept during a compatibility window, the adapter in Section 5 shows one way to preserve dispatch. If intentionally removing the hook, treat it as a **planned API change** and communicate it to subclass authors.

## 8. Assessing Substitutability and Reasons to Change

The Liskov Substitution Principle (LSP) can be applied pragmatically: places relying on the base contract must continue working properly when given a subtype, without knowing it is a special subclass. **LSP does not require identical code across subclasses**, yet must not weaken promises valid clients rely on.

A very clear sign of Inappropriate Inheritance:

```ts
class ReadOnlyStorageClient extends StorageClient {
  override upload(_key: string, _contents: string): void {
    throw new Error("UPLOAD_NOT_SUPPORTED");
  }
}
```

If `StorageClient.upload` is published with the contract "succeeds when request is valid and backend is ready," a subtype always throwing `UPLOAD_NOT_SUPPORTED` **strengthened preconditions or weakened postconditions** compared to base. Code accepting `StorageClient` can issue a valid `upload` and be blindsided. That is a strong signal the hierarchy carries a capability invalid for all subtypes.

Still, checking LSP depends on the **real contract**. If the base is explicitly defined to allow unsupported operations and requires clients to perform capability checks, the diagnosis changes. Never conclude a violation solely from seeing `throw` before inspecting preconditions, error contracts, and published limits.

### Subtype Contract Assessment Table

| Aspect | What Must Hold When Swapping Subtypes | Risk Example |
| --- | --- | --- |
| Preconditions | Subtype demands no stronger conditions than base promised | Base accepts any valid key; subtype accepts only keys with a special prefix |
| Postconditions | Subtype guarantees at least what base promised | Base persists data; subtype only logs without writing |
| Invariants | Object and base contract invariants remain intact | Subclass mutates field into invalid base state |
| Error semantics | Errors match contract and caller expectations | Replacing meaningful error with `UNSUPPORTED` for a mandatory operation |
| Side effects | Contract-relied side effects are not skipped | Audit override stops executing after refactor |
| Lifecycle | Init, cleanup, close/dispose obey contract | Subclass tries to use a resource already closed by base |

With `ReportPublisherBefore`, the main issue is **exposing a contract wider than the publisher role**. A subclass might fulfill everything base requires, yet appearing as a `StorageClient` causes the public API to expose capabilities misaligned with business rules. Avoid inferring "misassigned inheritance automatically means every subclass violates LSP"; verify severity against contracts and consumers.

### Alternative Direction: Capabilities Instead of Inheriting a Whole API

If a publisher only needs write capability, use a narrow interface:

```ts
interface UploadCapability {
  upload(key: string, contents: string): void;
}

class CapabilityReportPublisher {
  constructor(private readonly writer: UploadCapability) {}

  publish(input: ReportInput): string {
    const report = normalizeReport(input);
    const key = defaultReportKey(report.id);
    this.writer.upload(key, report.contents);
    return key;
  }
}
```

This contract is clearer than `StorageClient` when new consumers do not need `remove` or `exists`. Existing `StorageGateway` instances can be passed directly because they have matching `upload` methods—TypeScript supports **structural typing** on interfaces. Yet for an SDK with a published base class, changing constructor signatures and subtype relationships still requires migration planning. New interfaces clean up **the forward-looking API** without erasing compatibility duties for the old API.

## 9. Characterization Tests for Current Publishing Behavior

Before modifying a hierarchy, protect **legitimate existing behavior**, not only the new structure. This Vitest example uses a fake storage observing uploads, removals, and existence checks. TypeScript declarations from earlier sections are assumed in the same module or properly imported.

```ts
import { describe, expect, it } from "vitest";

class InMemoryStorage implements StorageGateway {
  readonly objects = new Map<string, string>();
  readonly uploads: Array<Readonly<{
    key: string;
    contents: string;
  }>> = [];
  readonly removals: string[] = [];

  upload(key: string, contents: string): void {
    this.uploads.push({ key, contents });
    this.objects.set(key, contents);
  }

  remove(key: string): void {
    this.removals.push(key);
    this.objects.delete(key);
  }

  exists(key: string): boolean {
    return this.objects.has(key);
  }
}

type LegacyPublisherContract = StorageClient & {
  publish(input: ReportInput): string;
};

const legacyVariants: Array<{
  name: string;
  create(storage: StorageGateway): LegacyPublisherContract;
}> = [
  {
    name: "before: ReportPublisherBefore",
    create: (storage) => new ReportPublisherBefore(storage),
  },
  {
    name: "compat: ReportPublisherCompat",
    create: (storage) => new ReportPublisherCompat(storage),
  },
];

for (const variant of legacyVariants) {
  describe(variant.name, () => {
    it("publishes exact key and contents once", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      const key = publisher.publish({
        id: " week_01 ",
        contents: "Sales: 120",
      });

      expect(key).toBe("reports/week_01.txt");
      expect(store.uploads).toEqual([{
        key: "reports/week_01.txt",
        contents: "Sales: 120",
      }]);
      expect(store.objects.get(key)).toBe("Sales: 120");
    });

    it("remains a StorageClient during compat phase", () => {
      const publisher = variant.create(new InMemoryStorage());
      expect(publisher).toBeInstanceOf(StorageClient);
    });

    it("retains inherited public methods", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      publisher.upload("reports/extra.txt", "Extra");
      expect(publisher.exists("reports/extra.txt")).toBe(true);
      publisher.remove("reports/extra.txt");
      expect(publisher.exists("reports/extra.txt")).toBe(false);
      expect(store.removals).toEqual(["reports/extra.txt"]);
    });

    it("invalid ID does not trigger upload", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      for (const id of ["", "  ", "../secret", "bad/name"]) {
        expect(() => publisher.publish({ id, contents: "ok" }))
          .toThrow("INVALID_REPORT_ID");
      }
      expect(store.uploads).toEqual([]);
    });

    it("empty contents are rejected before writing", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      expect(() => publisher.publish({ id: "valid", contents: "" }))
        .toThrow("EMPTY_REPORT");
      expect(store.uploads).toEqual([]);
    });

    it("storage errors propagate intact", () => {
      const failed = new Error("STORAGE_UNAVAILABLE");
      const store: StorageGateway = {
        upload() { throw failed; },
        remove() {},
        exists() { return false; },
      };
      const publisher = variant.create(store);

      let caught: unknown;
      try {
        publisher.publish({ id: "valid", contents: "ok" });
      } catch (error) {
        caught = error;
      }
      expect(caught).toBe(failed);
    });
  });
}
```

**Meaning of this test group:** a compatibility adapter may retain an **undesirably wide contract** during transition, yet must maintain it while it remains a promised public API. The `upload/remove/exists` cases do not endorse keeping deletion on new publishers; they are **regression tests for legacy clients** until retired by version.

### Dedicated Tests for the New Core

`ReportPublisherCore` has no storage methods beyond publishing. Tests verify only its promised capability:

```ts
describe("ReportPublisherCore", () => {
  it("uses only the required upload capability", () => {
    const store = new InMemoryStorage();
    const core = new ReportPublisherCore(
      (key, contents) => store.upload(key, contents)
    );

    expect(core.publish({
      id: "weekly",
      contents: "Report body",
    })).toBe("reports/weekly.txt");
    expect(store.uploads).toEqual([{
      key: "reports/weekly.txt",
      contents: "Report body",
    }]);
    expect(core).not.toBeInstanceOf(StorageClient);
    expect("remove" in core).toBe(false);
    expect("exists" in core).toBe(false);
  });

  it("does not invoke writer when validation fails", () => {
    let writes = 0;
    const core = new ReportPublisherCore(() => {
      writes += 1;
    });
    expect(() => core.publish({
      id: "invalid/path",
      contents: "body",
    })).toThrow("INVALID_REPORT_ID");
    expect(writes).toBe(0);
  });

  it("writer failure does not return a success key", () => {
    const error = new Error("WRITE_FAILED");
    const core = new ReportPublisherCore(() => {
      throw error;
    });
    let caught: unknown;
    try {
      core.publish({ id: "valid", contents: "body" });
    } catch (value) {
      caught = value;
    }
    expect(caught).toBe(error);
  });
});
```

For new consumers, `core` lacking `remove` is an **intentional API improvement**. For legacy consumers, losing `remove` before the migration date is a breaking change. The exact same fact—"no delete method"—can be an asset or a regression depending on boundary and timing.

## 10. Testing Existing Subclasses: Overrides and `super`

This test group is often skipped when someone cares only about the class being edited. A subclass might receive the right key from `publish` yet **drop auditing**, or run auditing twice if the adapter wires callbacks wrongly.

We run the same contract across both subclasses:

```ts
type AuditedPublisherContract = LegacyPublisherContract & {
  readonly uploadedKeys: string[];
};

const auditedVariants: Array<{
  name: string;
  create(storage: StorageGateway): AuditedPublisherContract;
}> = [
  {
    name: "legacy subclass",
    create: (storage) => new AuditedReportPublisherBefore(storage),
  },
  {
    name: "subclass via compatibility adapter",
    create: (storage) => new AuditedReportPublisherCompat(storage),
  },
];

for (const variant of auditedVariants) {
  describe(variant.name, () => {
    it("preserves protected reportKey and upload override", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      const key = publisher.publish({
        id: "monthly",
        contents: "Month report",
      });

      expect(key).toBe("audited/reports/monthly.txt");
      expect(publisher.uploadedKeys).toEqual([key]);
      expect(store.uploads).toEqual([{
        key,
        contents: "Month report",
      }]);
      expect(store.exists(key)).toBe(true);
    });

    it("two publishes invoke override once each", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      publisher.publish({ id: "a", contents: "A" });
      publisher.publish({ id: "b", contents: "B" });

      expect(publisher.uploadedKeys).toEqual([
        "audited/reports/a.txt",
        "audited/reports/b.txt",
      ]);
      expect(store.uploads).toHaveLength(2);
    });

    it("validation errors do not reach upload override", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      expect(() =>
        publisher.publish({ id: "../bad", contents: "body" })
      ).toThrow("INVALID_REPORT_ID");
      expect(publisher.uploadedKeys).toEqual([]);
      expect(store.uploads).toEqual([]);
    });

    it("inherited methods remain callable", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      publisher.upload("reports/other.txt", "other");
      expect(publisher.uploadedKeys).toEqual(["reports/other.txt"]);
      expect(publisher.exists("reports/other.txt")).toBe(true);
      publisher.remove("reports/other.txt");
      expect(publisher.exists("reports/other.txt")).toBe(false);
    });
  });
}
```

These tests verify the **actual extension points**, not only `publish` output:

- The subclass's `reportKey` runs: keys get the `audited/` prefix.
- The `upload` override runs **once** per `publish` call.
- Overrides can still call `super.upload` and write through the gateway.
- Validation precedes writing and auditing.
- Inherited methods remain intact for legacy consumers.

A subtle pitfall: if the refactor used `new ReportPublisherCore(storage.upload.bind(storage))` inside the compatibility class, it would **bypass `this.upload`** and every subclass `upload` override. Happy-path tests on the base class miss this; subclass tests catch it.

### Auditing in the Example Records *Intent*, Not Confirmed Success

The current subclass records the key **before** `super.upload`. If storage throws, `uploadedKeys` may still contain the attempted key. Because that is legacy behavior, the adapter preserves the order. If real business rules require auditing **only after a successful write**, update the subclass or redesign auditing under a new contract and test separately; that is a semantic change and must not be slipped into a pure refactoring.

## 11. Subtle Breaking Changes Missed by Happy-Path Tests

### 11.1. Changing `instanceof` and Subtype Relationships

Suppose a plugin registry accepts `StorageClient` and checks:

```ts
function isStorageClient(value: unknown): value is StorageClient {
  return value instanceof StorageClient;
}

const store = new InMemoryStorage();

isStorageClient(new ReportPublisherBefore(store)); // true
isStorageClient(buildNewPublisher(store));         // false
isStorageClient(new ReportPublisherCompat(store)); // true
```

This is a **runtime change**, not just a TypeScript warning. If the legacy system branches on `instanceof` for permissions, plugins, or routing, changing the base class alters execution paths. That may be a design dependency worth removing long term, yet it must be **inventoried and replaced explicitly**; do not dismiss a condition flipping from true to false as minor.

One migration option lets plugins register a **capability interface/explicit token** rather than inferring behavior from prototype chains. Remember TypeScript interfaces do not exist at runtime for direct use with `instanceof`. For runtime identification, use tokens/registries, protocol-based type guards, or tested framework mechanisms.

### 11.2. Changing Constructors and Initialization Order

If `ReportPublisher` takes `StorageGateway` and subclasses call `super(storage)`, changing the constructor to take two callbacks causes:

```ts
// Illustrates legacy consumer relying on existing constructor:
class PartnerPublisher extends ReportPublisherBefore {
  constructor(
    storage: StorageGateway,
    private readonly tenantId: string
  ) {
    super(storage);
  }
}
```

to stop compiling when `extends` switches to a class with a different constructor. If supporting multiple overloads, verify signatures and `super` call ordering. In JavaScript, calling overridden methods from a base constructor can observe **uninitialized subclass fields**—a risk to inspect closely whenever wiring new callbacks or lifecycle hooks.

In Section 5's adapter, callbacks execute only during `publish`, never inside `super(storage)` or `core` creation, avoiding that specific hazard. **Do not overgeneralize** this to every adapter: if a new constructor registers callbacks that an external system invokes immediately, check re-entrancy and initialization order.

### 11.3. `protected` Is Not "Internal" If External Subclasses Use It

In TypeScript, `protected storage` and `protected reportKey` are not in the public API for arbitrary callers. Yet **subclasses have typed access**, and if the library encourages subclassing, they are **extension surface**.

For instance, a plugin might write:

```ts
class BackupReportPublisher extends ReportPublisherBefore {
  protected override reportKey(id: string): string {
    return "backup/reports/" + id + ".txt";
  }

  uploadBackup(key: string, contents: string): void {
    // Subclass relies on storage provided by base.
    this.storage.upload(key, contents);
  }
}
```

Switching the public base to `ReportPublisherCore` drops both `reportKey` and `storage`, even though `publish` remains. A compatibility adapter must preserve promised hooks or offer a **new extension API** with a migration path. Renaming a `protected` field can break source compilation for external subclasses.

### 11.4. Matching Method Shapes Do Not Replace Nominal Inheritance

TypeScript checks shapes structurally, yet classes with `private`/`protected` members impose stricter compatibility rules. A new object with `upload/remove/exists` methods of matching names may not satisfy `StorageClient` in every type context, especially when the base has `protected storage`.

Even if a cast silences the compiler, `instanceof` and `super` resolution still differ. **Do not use `as unknown as StorageClient` to mask an incompatible migration.**

### 11.5. Overrides With Side Effects or Extra Conditions

An external subclass might override `publish`, `upload`, or `reportKey` to:

- record audits, metrics, or traces;
- prepend a tenant prefix to keys;
- apply encryption or permission checks before upload;
- cache, retry, or wrap backend errors;
- generate versioned or region-scoped keys.

You cannot learn these solely by testing the base class. If the old structure intentionally allowed overrides, check documented extension points and protected contracts. Calling `storage.upload` directly can bypass auditing or tenant isolation, creating **security and data-integrity defects** rather than mere log differences.

### 11.6. Metadata, DI, and Serialization

A framework may register providers by class name, decorator, base type, or constructor injection. When hierarchies change, you may:

- lose DI bindings or tokens;
- lose inherited interceptors, transaction wrappers, or permission decorators;
- alter serialization, hydration, or metadata lookup;
- shift lifecycle/scope and disposal ordering;
- fail to load plugins discovered via runtime reflection.

These points **do not assert every framework behaves this way**. They are questions to verify against the **real framework's** documentation and integration tests. This lesson assumes no specific framework and invents no metadata annotations.

### 11.7. Removing Inherited Methods Can Improve Security Yet Still Break Callers

A new publisher lacking `remove` is good if the business role should not delete files. Still, if legacy callers invoke `publisher.remove`, removing the method breaks them. You may need to:

1. Keep the legacy adapter for unmigrated consumers.
2. Provide `StorageAdminService` or a properly authorized delete capability for **authorized** consumers.
3. Migrate legitimate consumers to the new API.
4. Block unauthorized consumers at real security boundaries, not merely by omitting a TypeScript method.

**Hiding a method in types is not reliable authorization.** If the backend still lets credentials delete arbitrary keys, enforce permissions in the gateway/API/service. Removing inheritance makes APIs safer against misuse, not a substitute for permission checks.

## 12. Release Strategy: Internal Change or Breaking Public API?

Before picking a patch, minor, or major version, verify the **published contract and project compatibility policy**. Practical rules of thumb:

| Situation | Common Safe Approach | Why |
| --- | --- | --- |
| Internal class only; all callers in same repo | Switch directly to composition in one PR | Can compile and test all callers together |
| Public class, though subclassing not actively promoted | Still inspect inherited methods, runtime, and exports | Callers may use public APIs even if discouraged by docs |
| Public class with documented `protected` extension hooks | Compatibility adapter + migration | External subclasses may rely on overrides and `super` |
| Unmanaged external plugins with unknown users | Audit telemetry/community and announce changes | Insufficient evidence to assume safety |
| Removing inherited methods from official API | Usually requires a breaking version per versioning policy | Legacy consumers may fail to build or run |
| Supporting both styles for a transition period | Mark legacy/deprecated, introduce new API | Gives users time to migrate |
| Java/.NET runtime/ABI contract | Run platform-appropriate binary compatibility tools | Source rebuilds may not protect precompiled binaries |

**SemVer** can guide release policy without answering everything: pre-1.0 projects, lockstep internal SDKs, or binary-compatible libraries carry different obligations. What matters is **assessing actual impact** and applying the project's versioning policy—neither bumping major reflexively nor sneaking breaking changes into patches.

### Sample Migration Table per Consumer Group

| Consumer | Legacy Path | New Path | Timing/Work |
| --- | --- | --- | --- |
| Report-publishing-only service | `new ReportPublisher(storage).publish(...)` | `ReportPublisherCore` or narrow publisher API | Migrate early, keep output contract |
| Plugin overriding `reportKey` | Subclass `ReportPublisher` | Pass `ReportKeyFactory` or key config | Test keys, collisions, tenant isolation |
| Plugin overriding `upload` | `super.upload` and audit | Pass `UploadReport`/upload decorator | Preserve audit ordering and errors |
| Consumer using `remove/exists` | Inherited methods on publisher | Use authorized storage capability/service | Verify permissions and replacement paths |
| Framework resolving by base type | `instanceof StorageClient`/DI token | Explicit publisher contract or new token | Integration tests, update registrations |
| SDK client using old export name | Import `ReportPublisher` | Legacy adapter or published new name | Deprecation, docs, and version policy |

Map rows in this table to **actual consumers** during rollout. Not every system has all these plugin types; skip any category after verifying it does not exist.

### Deprecation Does Not Mean Already Discontinued

Adding `@deprecated` or doc notes only informs users to migrate; it **does not guarantee** all consumers have moved. If an external subclass rebuilds after hooks are deleted, it will still fail. Establish an explicit support window, announcement channels, new API examples, and release-gate checks.

## 13. Phased Roadmap Without Dropping Contracts

A feasible roadmap for this example:

**Phase 0 — Survey and document contracts.** Before editing, list public/protected APIs, constructors, `instanceof`, subclasses/overrides, exports, DI, and errors; write characterization tests for the base class and subclasses. Distinguish **supported capabilities** from callers accidentally relying on unpromised behavior.

**Phase 1 — Extract the non-inheriting core.** Move publishing logic into `ReportPublisherCore` taking small capabilities. Leave legacy consumer paths untouched. Test the core with a fake upload; preserve valid outputs and validation errors.

**Phase 2 — Compatibility wrapper.** The legacy public class (possibly keeping the same export name) delegates `publish` to the core via callbacks **invoking `this.upload` and `this.reportKey`**. Protect full subclass contracts with tests and runtime checks; do not drop inherited methods yet.

**Phase 3 — Migrate new and controllable consumers.** Update apps to the core/capability API; migrate legacy subclasses to composition/decorators or new hooks. Update docs, examples, DI, plugin manifests, and public types. If compliant telemetry exists, monitor legacy API usage without logging sensitive data.

**Phase 4 — Verify release compatibility.** Test-build representative consumers, run contract tests across supported versions, and inspect `instanceof`, dynamic configs, loaders, import graphs, and end-to-end side effects. If unmigrated external consumers appear, make an explicit support decision instead of guessing.

**Phase 5 — Remove in an appropriate release.** When deprecation policy permits, drop the adapter and inherited API from the public contract and move remaining consumers to new capabilities. Document breaking changes, migration examples, blast radius, and rollback/fix-forward plans realistically.

A small project does not require five separate releases. These are **phases of responsibility** that can happen inside one internal PR if all consumers are controlled. For SDKs with external users, phases can span release cycles.

### Acceptance Criteria per Phase

| Step | Concrete Criteria |
| --- | --- |
| Before edits | Documented inventory of public/protected APIs, subclasses, and callers |
| New core | `publish`/validation/key/upload tests pass with fake writer |
| Compatibility adapter | Inherited methods, `instanceof`, overrides, and `super` tests pass |
| Migration | New consumers do not depend on `StorageClient`; legacy ones still build/run |
| Release check | Contract/DI/serialization tests within real scope; clear docs and notices |
| Adapter removal | Zero legacy support obligations under policy, verified breaking scope |

A PR whose tests pass only for the new core while **skipping legacy subclass tests** is insufficient for an API with extension points.

## 14. Choosing Refactoring Techniques by Responsibility, Not Slogan

**Replace Inheritance with Delegation** is strong when a subclass mainly reuses a few base actions without fulfilling the base's full role. It is not the only option:

| Option | Suitable When | Risks to Verify |
| --- | --- | --- |
| **Keep inheritance** | True is-a relationship, stable base contract, substitutable subtypes | Fragile base class, unclear overrides, bloated hierarchy |
| **Replace Inheritance with Delegation** | Only want to reuse one capability without inheriting full API | Altered public/protected surface, lost `super`/dispatch |
| **Extract Interface/Capability** | Consumers need only a small contract | Interfaces do not protect runtime identity or old public ABI |
| **Strategy/composition** | Behaviors like upload, key formatting, auditing vary independently | Too many classes/strategies for simple behavior |
| **Decorator** | Wrapping auditing, telemetry, retries around one capability | Side-effect order, retry/idempotency, error handling |
| **Compatibility adapter** | Need to keep legacy API/hooks while extracting core | Extra layer lives forever without a retirement plan |
| **Pull Up/Push Down Method** | Hierarchy is valid yet a method sits on the wrong class | Breaking base contract or duplicating logic |
| **Flatten Hierarchy** | Subclasses have no real differences and all callers are controlled | Breaking public subclass/constructor/generic assumptions |

Code can exhibit both **Inappropriate Inheritance** and **Refused Bequest** (subclasses rejecting unwanted base methods). Yet do not label every shallow hierarchy bad code. For example, an `AbstractSyntaxTreeNode` interface/base whose subtypes share general behaviors and clear invariants can suit inheritance well; the value of subtyping lies in **the contract**, not shared line count.

### Composition Can Express Legacy Subclass Needs

`AuditedReportPublisherBefore` inherited solely to customize `upload` and keys. With the new API, those two variations can be expressed via **callbacks or decorators** instead of subclassing the publisher:

```ts
function makeAuditedPublisher(
  storage: StorageGateway,
  uploadedKeys: string[]
): ReportPublisherCore {
  return new ReportPublisherCore(
    (key, contents) => {
      // Preserves old semantics: record attempt before upload.
      uploadedKeys.push(key);
      storage.upload(key, contents);
    },
    (id) => "audited/reports/" + id + ".txt"
  );
}

const storeForNewClient = new InMemoryStorage();
const loggedKeys: string[] = [];
const auditedCore = makeAuditedPublisher(
  storeForNewClient,
  loggedKeys
);

auditedCore.publish({ id: "weekly", contents: "Sales" });
// loggedKeys = ["audited/reports/weekly.txt"]
```

This **migrates subclass behavior to composition**: key factory and upload action are passed into the core rather than overriding base methods. However, it does not keep `auditedCore instanceof StorageClient` or `auditedCore.remove()`, so use it only for **consumers opting into the new API**. If audit semantics change to "log only after successful upload," adjust ordering and test separately; never change policy silently during migration.

Systems with many audit/formatting modes can promote callbacks to `UploadCapability`, decorators, or policy modules. Avoid creating `AbstractAuditedPublisherFactoryStrategy` and dozens of classes just to pass two small functions without evidence of benefit.

### When to Continue Using Inheritance

Keeping inheritance can be right if all subtypes honor **the full** base contract; the base does not expose state coupled to override ordering; pre/postconditions are documented; extension hooks share tests; and base changes legitimately apply to all subtypes.

For instance, if a framework defines all `DocumentNode`s as AST nodes sharing `accept(visitor)`, `span`, and structural invariants, subtypes express real variants. Removing that hierarchy solely to obey "favor composition over inheritance" can break visitors, exhaustiveness checks, or plugin ecosystems without solving any observed maintenance problem.

## 15. Anti-Patterns and Mistakes When "Fixing" Inappropriate Inheritance

### 15.1. Replacing `extends` With a Field Holding the Base

`class NewPublisher { private storage = new StorageClient(...); }` removes extra public methods, yet if every method merely forwards or exposes `getStorageClient()` so callers reach inside, inheritance misuse becomes **Middle Man / Message Chains**. Decide which capability to expose and do not pass around a full storage client when only publishing is needed.

### 15.2. Swapping Classes Directly in a Patch Claimed "Behavior-Preserving"

Removing `upload/remove/exists`, `protected reportKey`, and `instanceof` relationships is an **API change** for legacy consumers. Those may be great goals for a new version, yet should not be labeled an equivalent refactoring patch without verifying consumer scope.

### 15.3. Bypassing Overrides by Calling Collaborators Directly

Before: `this.upload(key, contents)` invoked subclass overrides. After: `this.storage.upload(key, contents)` skips overrides. Output values may look identical while auditing, encryption, or tenant partitioning stop running. Subclass tests must check **call counts and ordering**.

### 15.4. Building an Adapter That Invokes Hooks Too Early

If an adapter constructor calls `this.reportKey(...)` before the subclass initializes its fields or connections, outputs break. This lesson's design saves callbacks and invokes them on `publish`, though that is not automatic in all code. When changing constructors/lifecycles, test real initialization paths.

### 15.5. Changing `protected` to `private` and Calling It Non-Breaking

`protected` grants subclass access in TypeScript. Turning a hook `private` breaks external subclass compilation; switching to `#private` also alters runtime visibility. Documented extension points must be treated as **extension contracts** with proper migration.

### 15.6. Hiding TypeScript Errors With Type Casts

`as unknown as StorageClient` does not make `instanceof StorageClient` true, recreate a prototype chain, or conjure `super.upload`. It only blinds the compiler. Fix caller contracts or provide a real compatibility layer.

### 15.7. Assuming Unused Inherited Methods Are Safe to Delete

A base method might be a plugin entrypoint, lifecycle hook, or annotation target. Even with zero static call sites, frameworks may invoke it via reflection or dynamic registries. Check DI, serialization, public docs, and external consumers rather than trusting "Find References = 0."

### 15.8. Keeping a Compatibility Adapter Forever Without Tracking Usage

If after several releases no legacy consumers remain, the adapter keeps pulling `StorageClient` and risky capabilities into the API, reintroducing the coupling you meant to remove. Set deprecation/review checkpoints under versioning policy and evidence, while avoiding premature deletion.

### 15.9. Mistaking Type Compatibility for Access Control

A new publisher lacking `remove` makes accidental misuse harder, yet if storage credentials allow deleting any key and another endpoint accepts delete calls, that is not **access control**. Backend authorization and permissions still need independent verification.

### 15.10. Testing Only the Parent Class, Not Real Variants

Tests on `ReportPublisherBefore` do not prove `AuditedReportPublisherBefore`'s overrides still execute. Verify **representative subclasses**, including error paths, `super`, and subclass state. For external plugins, consider contract test kits or compatibility suites across supported plugin versions.

### 15.11. Pushing Every Policy Into the Base Class

If a base class accumulates `instanceof` branches checking subclass names and tweaking policy for each child, it knows too many variants. Rather than adding endless hooks, consider composition around genuinely distinct capabilities, or a cleanly bounded data/strategy model.

### 15.12. Mixing Hierarchy Refactors With Persistent Data Changes

An ORM using inheritance mapping or discriminator columns can alter schemas when hierarchies change. Never delete entity inheritance thinking it is code-only: check data migration, historical serialization, API versions, and subtype hydration. **The publisher example has no persistence mapping**, so no DB migration logic is assumed here.

### 15.13. Treating "Removed N Classes" as the Sole Success Metric

Fewer classes can improve navigability, yet if every consumer now juggles low-level infrastructure objects, dependency direction or edit fan-out can worsen. Judge by **protected contracts, maintenance cost, tests, and real coupling**, not LOC or hierarchy depth.

### 15.14. Using Composition While Bloating the New API Like the Old Base

If `ReportPublisherCore` adds `upload/remove/exists/list/rename` just to reach "parity" with `StorageClient`, the new model fails to solve the **role problem**. Keep inherited APIs in the adapter **for legacy callers**, while giving the new core only the capabilities needed.

### 15.15. Forgetting Semantic Versioning and Change Communication

Libraries with external users need migration guides, new-style subclass examples, compatibility levels, and proper communication channels. Changing exports and breaking external builds while internal tests pass is a **release-process** regression, not just a code issue.

## 16. Case Exercises: Evaluating APIs and Existing Subclasses

### Case A — Subclass Cannot Use Base Method

A `ReadOnlyDocumentStore` extends `DocumentStore` just to use `get`, always throwing `WRITE_NOT_SUPPORTED` when clients call `put`. Under `DocumentStore`'s contract, every valid store supports writes.

**Question:** Why is this strong evidence of inappropriate inheritance? What can replace it?

Hint: the subtype weakens the base contract valid clients depend on. Split `ReadableStore` and `WritableStore`, use composition to receive needed capabilities, or design two meaningful interfaces. Yet if `DocumentStore` is a public SDK with consumers and plugins, changing types requires migration and tests, not just renaming classes.

### Case B — Inherited Public Method Lost

A consumer called `publisher.exists(key)` to check files after `publish`. The team swaps `ReportPublisher extends StorageClient` for `ReportPublisherCore` with the same `publish` method and calls it non-breaking.

**Question:** Which contracts changed?

Hint: `exists` is gone and the `StorageClient` subtype relationship is lost; consumers may fail to compile/run or see `instanceof` flip. If supporting old versions, a compatibility adapter is an option. Long term, clients should depend on an explicit storage-read capability rather than hijacking the publisher.

### Case C — Subclass Logs Audits, Then Logs Disappear After Refactor

`AuditedReportPublisherBefore` overrides `upload` to log, then calls `super.upload`. Moving to composition, the team calls `storage.upload` directly from `publish`. Files still upload cleanly.

**Question:** Why are passing publish tests insufficient?

Hint: dynamic dispatch of `this.upload` was bypassed; the audit hook stopped running. Test subclasses for logs and call counts, or move audit logic into an explicitly contracted decorator/callback. If intentionally removing audits, approve it as a separate behavioral change.

### Case D — `protected` Hook Vanishes

A library documents overriding `protected reportKey` to set tenant prefixes. A new version removes the hook while `publish` keeps the same signature.

**Question:** Is this an internal or external change?

Hint: for supported subclasses, `protected` is an extension contract. Removing it breaks plugin source and changes upload paths; for compatibility, an adapter can continue calling the old hook. New APIs can accept `ReportKeyFactory` with migration guidance—especially critical if tenant isolation is a security requirement.

### Case E — A Plugin Calls `super.publish`

A subclass overrides `publish` to record metrics then calls `super.publish`. The team rewrites the publisher and renames the new API method from `publish` to `sendReport`.

**Question:** What must be verified beyond upload results?

Hint: base method names and `super.publish` call paths are part of the extension contract; removing the method breaks subclass code. If adopting the new API name, keep a legacy-named bridge in a compatibility class, test metrics before/after, and publish a migration path.

### Case F — Two `instanceof` Branches in Plugin Loader

A plugin loader detects `StorageClient` objects via `instanceof StorageClient`. After moving publisher to composition, plugins are no longer discovered. The refactor author suggests `as StorageClient` as a "fix."

**Question:** Is that fix valid?

Hint: no. TypeScript casts do not change runtime prototypes. Define the **capability the loader actually needs**, use explicit registries/tokens or suitable runtime contracts, and keep an adapter for unmigrated plugins if needed. Test loaders and registrations in realistic configs.

### Case G — Framework Relies on Hierarchy

An ORM uses a discriminator column to persist subtypes in shared tables. The team drops `extends` for code smell reasons without inspecting data migration.

**Question:** What remains unproven?

Hint: how the ORM hydrates legacy subtypes, discriminator mappings, historical data, and serialization may all depend on the hierarchy. Check framework configuration, data, and integration tests. Absence of `extends` in code does not prove persistence contracts hold.

### Case H — Only One Implementation; Is an Interface Needed?

After removing `StorageClient` from publisher, the system has one internal `UploadCapability` implementation and no plugins or external I/O. A reviewer wants a factory, strategy, and three classes "for extensibility."

**Question:** What factors govern abstraction level?

Hint: assess real substitutability, dependency boundaries, testability, lifecycles, and comprehension cost. A callback or pure function may suffice; avoid Speculative Generality for hypothetical future providers. Yet if a capability isolates a vendor or security boundary, an interface still pays off with one implementation.

### Case I — Binary Compatibility in a Java Library

A Java SDK exposes `class ReportPublisher extends StorageClient`. The author removes inheritance while keeping `publish` and recompiles the SDK, while partner plugins remain compiled against the old version.

**Question:** Can you conclude plugins will run simply because `publish` kept its name?

Hint: no. Check **binary/ABI compatibility**, virtual dispatch, constructors, and class hierarchy using Java/JVM tools alongside contract tests and source checks. Never use TypeScript checks from this lesson as binary compatibility evidence for Java.

### Case J — Compatibility Adapter Lives Too Long

After three releases, all team-controlled clients use the new core. `ReportPublisherCompat` remains, still exposing `remove`; a maintainer wants to delete it immediately.

**Question:** Can "no consumers left" be confirmed solely by searching references in one repository?

Hint: not if external clients or plugins exist. Check exports, version support windows, deprecation notices, and usage evidence. If compatibility obligations ended, removing the adapter in a suitable release eliminates Middle Man; if obligations remain, document retention and a review milestone transparently.

### Case K — Changing Audit and Upload Order

The legacy subclass records keys in `uploadedKeys` **before** uploading to storage, even if storage later throws. In the new core, the team logs after upload, so storage errors stop creating audit entries.

**Question:** Is this change part of Replace Inheritance with Delegation?

Hint: this changes **audit semantics**. It may be desirable if audits should record only successes, yet contracts and tests must be updated deliberately before applying. Never bundle behavioral changes inside structural refactors because it obscures regression causes.

### Case L — Security Risk Not Solved by Types

After dropping `remove` from the new publisher, the team claims "the system can no longer delete reports." Yet app storage credentials still permit deleting any key and an old endpoint still handles delete requests.

**Question:** Which boundaries still need verification?

Hint: backend/storage permissions, API authorization, legacy endpoints, auditing, and key scoping. Narrow APIs reduce misuse in normal code yet **cannot block** alternative call paths from performing dangerous operations.

## 17. Review Checklist Before Replacing Inheritance With Composition

### A. Understand Hierarchy and Contracts

- Does inheritance express a genuine **is-a** relationship, or was it used merely to reuse a few methods?
- Must any subtype throw `UNSUPPORTED` for mandatory base operations? How does the base contract define limits?
- Have you documented shared base invariants, pre/postconditions, and error contracts?
- Who owns each method's reason to change: base, subclass, or an independent collaborator?

### B. Inventory the Public Surface

- Have you listed all **inherited public methods**, protected hooks/state, constructors, static members, and export names?
- Do any consumers rely on `super.method`, `instanceof`, generic bounds, or base-typed DI tokens?
- Are there out-of-package subclasses, plugins, frameworks, or runtime consumers outside the repo?
- Have you distinguished **source compatibility**, **runtime/semantic compatibility**, and **binary compatibility** for your platform?
- Have you checked reflection, metadata, serialization, ORMs, and lifecycles if the real system uses them?

### C. Design the New API

- Does the new component accept only **needed capabilities**, rather than bundling the whole base class with unrelated methods?
- If a compatibility adapter is needed, does it keep the exact export names, method signatures, and constructors legacy clients used?
- Do adapter calls preserve **dynamic dispatch of overrides** and supported `protected` hooks?
- Could any subclass hook be called before subclass initialization completes?
- Does the new API avoid exposing delete paths, permissions, or data outside the publisher's responsibility?

### D. Tests and Evidence

- Do characterization tests cover the original class, valid/invalid inputs, storage failures, keys, and upload counts?
- Are existing subclasses, `super`, auditing, and side-effect ordering tested?
- Do tests or dependency/DI analyzers verify wiring and runtime identity?
- Does the new contract avoid forcing services to import concrete SDKs/implementations when architecture requires a port?
- Are tests **preserving legacy contracts** clearly separated from tests **defining the future API**?

### E. Release and Migration

- Have you confirmed whether this is strictly internal or **breaking to a public API**?
- Do you have a consumer inventory and per-group migration plan, especially for subclasses using hooks or inherited methods?
- Are deprecation docs, migration examples, version policies, and notices sufficient for your support scope?
- Have you verified no consumers still need the compatibility adapter before deleting it?
- Are rollback/fix-forward plans and post-release monitoring matched to the product?

**Key takeaway:** Fixing **Inappropriate Inheritance** does not stop at swapping `extends` for a collaborator. Once a hierarchy is public API, **inherited methods, `protected` hooks, `super`, runtime identity, and existing subclasses can all be contracts needing evaluation**. A prudent approach uses composition for the core, keeps a compatibility adapter for legacy consumers, and retires excess APIs along a verified roadmap. Success is measured by **clearer responsibility boundaries and protected consumer behavior**, not merely deleting the `extends` keyword.
