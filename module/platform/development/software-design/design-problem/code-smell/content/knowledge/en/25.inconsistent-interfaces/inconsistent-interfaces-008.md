# Avoiding Forcing Inherently Different Classes Into One Contract

A development team creates `RecordStore<T>` with three methods—`get()`, `save()`, and `delete()`—to "standardize all storage classes." The user profile repository supports updating and closing profiles. However, the audit log only allows **appending**, forbidding arbitrary overwrites or deletions. To satisfy the interface, a developer implements `AuditStore.delete()` by throwing `NotSupported`, while `save()` actually creates a new event rather than updating a record. The code compiles, yet any caller receiving `RecordStore<T>` can invoke operations that one implementation cannot meaningfully fulfill.

This is a dangerous kind of **Inconsistent Interfaces**: the inconsistency lies not in method names, but in **the contract's promise**. Two classes may both manipulate data yet differ in invariants, lifecycle, write permissions, error handling, and what "success" means. Forcing them into one broad interface does not make those differences vanish; it merely pushes them into exceptions, optional flags, or fake behavior.

In **"Avoiding Forcing Inherently Different Classes Into One Contract,"** we will learn how to preserve **genuine similarities**, separate **inherently different capabilities**, and avoid turning object-oriented design into a system of dishonest abstractions. This lesson belongs to the **Inconsistent Interfaces** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module: learning to recognize Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery, and risks to responsibility/maintainability; verifying them with context, tests, and metrics; and refactoring for sound reasons rather than mechanically.

## Learning Objectives

After this lesson, you can:

1. Distinguish **similar calling syntax** from **equivalence in behavior, invariants, and postconditions**.
2. Spot interfaces that force implementations to throw `NotSupported`, return fake values, or interpret the same method differently.
3. Apply **Liskov Substitution Principle (LSP)** thinking to verify whether callers can genuinely substitute implementations.
4. Apply the **Interface Segregation Principle (ISP)** and *capability-specific interfaces* instead of a "do-everything" contract.
5. Choose the right places for **Adapters**, **domain policies**, **application ports**, **composition**, or keeping two independent interfaces.
6. Build contract tests for shared behavior alongside separate tests for differing rules, paying attention to errors, concurrency, and compatibility.
7. Make justified keep/split/merge decisions based on **semantics, responsibility owners, and change history**, not merely naming similarity.

## 1. An Interface Is a Promise, Not Just a Method List

Consider the interface:

~~~typescript
interface RecordStore<T> {
  get(id: string): Promise<T | null>;
  save(record: T): Promise<void>;
  delete(id: string): Promise<void>;
}
~~~

A reader naturally assumes:

- `get(id)`: returns the record with that ID, or `null` if absent.
- `save(record)`: inserts or **updates the record** by ID.
- `delete(id)`: deletes the record per published policy.

Yet **TypeScript does not prove these semantics**. A class can implement every signature and still throw on `delete()`, or silently write a new copy when callers expect an overwrite. An interface is valid only when **every postcondition callers rely on is upheld by implementations**.

### 1.1. Four Levels of Consistency

| Level | Question | Example |
| --- | --- | --- |
| **Syntax** | Do names, parameters, and return types match? | Both have `save(record): Promise<void>` |
| **Meaning** | Does "save" have the same effect? | Updating a profile vs. appending an event |
| **Behavioral contract** | Are preconditions, postconditions, and errors consistent? | Successful `delete` vs. `throw NotSupported` |
| **Lifecycle/consistency** | Do operations share the same version, transaction, and permission model? | Mutable profile vs. append-only audit |

**Matching only at the syntax level is never enough** to design a shared interface. That is why interface refactoring must examine business semantics, not just automated rename tools or code generators.

### 1.2. When a Shared Interface Can Be Right

Two different file storage providers both support `readObject(key)` with the same promise: return **exact bytes for the key** or a not-found state under defined permission rules. A **read-only** port can be a sound shared abstraction even when implementations differ radically (local disk, object storage, in-memory fake).

Callers only need the read contract, while adapters hide access mechanics. The key requirement is that **every selected implementation can uphold the promise**. A cache returning stale data cannot automatically substitute for an authoritative repository when callers need the latest state, even if both expose `get()`.

## 2. Where Do Inherent Natures Differ? Six Dimensions to Check

When considering merging two classes, check whether they align on dimensions that matter to callers:

| Dimension | User Profile | Audit Log | Interface Consequence |
| --- | --- | --- | --- |
| **Nature of data** | Current state of an entity | Sequence of events that occurred | A current record differs from immutable history |
| **Write rights** | Updatable per rules and version | Append-only permitted events | `update` is not a shared capability |
| **Delete rights** | Closable/hidable/deletable per policy | Usually subject to retention/append-only rules | Cannot force arbitrary `delete` on both |
| **Identity** | Stable `profileId` across updates | Distinct `eventId` per event | "Save with same ID" means different things |
| **Concurrency** | Prevent lost updates | Prevent duplicate events and track order/correlation | May need version vs. idempotency key |
| **Reason to change** | Profile rules, privacy rules | Audit rules, traceability, retention | Different owners and change cadences |

In this lesson, we use a **hypothetical append-only audit log policy**. We do not claim every real audit system forbids deletion unconditionally: retention, privacy, and legal mandates may require *tombstoning*, redaction, or data destruction via dedicated workflows. What matters is **never treating arbitrary deletion as ordinary CRUD record deletion**.

### 2.1. "Shared Data Fields" Is Not Shared Responsibility

Both classes store objects with an `id`, making it tempting to create a `BaseRepository`. Yet **meaning determines behavior**, not object shape. Likewise:

- A paid order and a draft cart can share line-item shapes yet have different edit permissions.
- A tentative quote and a historical invoice both have totals yet differ in validity timing.
- A cache can evict entries for optimization, whereas a transaction ledger cannot arbitrarily alter history.
- `Clock` and `RandomGenerator` both return numbers, yet cannot substitute for one another under a `next()` method.

Ask: **can callers rely on the exact same guarantee without knowing the concrete type?**

## 3. Before Design: A CRUD Interface Forcing Implementations to Do the Impossible

Let us model the two data types in the example:

~~~typescript
type Profile = Readonly<{
  id: string;
  displayName: string;
  status: "ACTIVE" | "CLOSED";
  version: number;
}>;

type AuditEvent = Readonly<{
  id: string;
  profileId: string;
  action: "PROFILE_CREATED" | "PROFILE_CLOSED";
  actorId: string;
  occurredAtIso: string;
}>;

interface CrudStore<T extends { id: string }> {
  get(id: string): Promise<T | null>;
  put(record: T): Promise<void>;
  delete(id: string): Promise<void>;
}
~~~

To make the mistake visible, `CrudStore` assumes `put` has **upsert** semantics and `delete` is a **supported deletion** operation. Neither assumption is enforced by the type system, yet consumers seeing `CrudStore` will naturally rely on them.

### 3.1. Mutable Profiles Satisfy Part of the Contract

~~~typescript
class InMemoryProfileStore implements CrudStore<Profile> {
  private readonly items = new Map<string, Profile>();

  async get(id: string): Promise<Profile | null> {
    return this.items.get(id) ?? null;
  }

  async put(record: Profile): Promise<void> {
    this.items.set(record.id, { ...record });
  }

  async delete(id: string): Promise<void> {
    this.items.delete(id);
  }
}
~~~

This is an **illustrative fake**, lacking optimistic locking, authorization, or retention policies. It upholds internal upsert/delete expectations for `Profile`, which does not mean it should be used directly in production.

### 3.2. Append-Only Audit Cannot Uphold the Same Postconditions

~~~typescript
class UnsafeAuditCrudStore implements CrudStore<AuditEvent> {
  private readonly events = new Map<string, AuditEvent>();

  async get(id: string): Promise<AuditEvent | null> {
    return this.events.get(id) ?? null;
  }

  async put(event: AuditEvent): Promise<void> {
    if (this.events.has(event.id)) {
      // Cannot upsert/overwrite an audit event.
      throw new Error("Audit events are append-only");
    }
    this.events.set(event.id, { ...event });
  }

  async delete(_id: string): Promise<void> {
    // Satisfies the signature yet violates the CRUD promise.
    throw new Error("Deleting audit events is not supported");
  }
}
~~~

The class **implements** `CrudStore<AuditEvent>` according to TypeScript. Yet:

1. `put` cannot be called again for an existing ID, contradicting **upsert**.
2. `delete` always fails, despite the interface advertising it as available.
3. Consumers must secretly know **"if it is an AuditStore, do not call delete"**.

This is a **dishonest abstraction**. Never "fix" it by making `delete()` a no-op returning `void`: callers will believe data was deleted, causing wrong audit or privacy outcomes.

### 3.3. When Callers Trust the Interface, Where Does Behavior Break?

~~~typescript
async function replaceThenRemove<T extends { id: string }>(
  store: CrudStore<T>,
  original: T,
  replacement: T
): Promise<void> {
  await store.put(original);
  await store.put(replacement);

  const found = await store.get(original.id);
  if (found === null) {
    throw new Error("Replacement was not stored");
  }
  await store.delete(original.id);
}
~~~

This function is not a sensible audit use case; it describes **behavior a CRUD caller is entitled to expect**: overwriting data under an ID and then deleting it. With `InMemoryProfileStore`, this works as assumed. With `UnsafeAuditCrudStore`, it fails immediately at `put(replacement)` for the same ID.

**You cannot fix this by adding `if (store instanceof UnsafeAuditCrudStore)` in every caller.** When callers must check concrete types before acting, the shared interface no longer provides independent substitutability.

## 4. LSP: "Assignable to the Same Type" Differs from "Substitutable"

The **Liskov Substitution Principle (LSP)** requires that implementations be usable wherever the abstract contract is expected without breaking promised behavioral properties. In practice, examine **preconditions, postconditions, invariants, and error semantics**.

### 4.1. Contract Verification Framework

| Contract Part | Question When Swapping Implementations |
| --- | --- |
| **Preconditions** | Does the new implementation require *more* than callers were promised? |
| **Postconditions** | After the method succeeds, do results/states still match the promise? |
| **Invariants** | Does it break safety rules relied upon by callers and the domain? |
| **Errors** | Does it introduce "unsupported" errors for operations the interface claims to support? |
| **Side effects** | Does "save" overwrite, append, emit events, or create a new resource? |
| **Timing** | Is the result ready when the Promise resolves, or merely accepted? |

In this example, audit `put`'s **precondition** is narrower: it only accepts non-existent IDs. Audit `delete`'s **postcondition** cannot be kept: it cannot delete in the CRUD sense. This is a contract design flaw, not insufficient TypeScript strictness.

### 4.2. Common Symptom of Broken Substitutability

~~~typescript
class ReadOnlyStore<T extends { id: string }>
  implements CrudStore<T> {
  async get(_id: string): Promise<T | null> {
    return null;
  }

  async put(_record: T): Promise<void> {
    throw new Error("NotSupported");
  }

  async delete(_id: string): Promise<void> {
    throw new Error("NotSupported");
  }
}
~~~

This compiles, yet **is an anti-example**. A read-only class must not be forced to implement a write interface. Instead of "everything is a Store," identify **genuinely shared capabilities**.

### 4.3. Symptoms Subtler Than Exceptions

LSP can also break **without throwing**:

- `save()` updates data in one class, while in another it only logs without persisting.
- `delete()` deletes immediately in one class, while in another it returns success after queuing an approval request; callers assume deletion completed.
- `get()` always returns latest data in one class, while in another it returns stale cache silently.
- `reserve()` actually locks stock in one class, while in another it only records a reservation request; checkout proceeds anyway.

Diagnosis should focus on **outputs and side effects observable to callers**, not merely method shapes.

## 5. After Design: Split Contracts by Capability and Responsibility

For profiles and audits, we do not need a universal `CrudStore<T>`. Each use case depends on **the capability it genuinely requires**.

~~~typescript
interface ProfileRepository {
  findById(profileId: string): Promise<Profile | null>;

  // Persists new state if the current version matches.
  save(
    profile: Profile,
    expectedVersion: number
  ): Promise<void>;
}

interface AuditEventAppender {
  // Appends new events only; enforces eventId deduplication policy.
  append(event: AuditEvent): Promise<void>;
}

interface AuditEventReader {
  // Reads history for a profile; does not promise editing or deleting events.
  listForProfile(profileId: string): Promise<readonly AuditEvent[]>;
}
~~~

`ProfileRepository` states the intent of **saving current state by version**. `AuditEventAppender` states **appending events**. `AuditEventReader` serves consumers that only view history without gaining write access.

These interfaces are **role-based ports**, and do not require one class per method:

- One audit adapter can implement both `AuditEventAppender` and `AuditEventReader` when they share a fitting model/lifecycle.
- Event-writing use cases depend on **Appender**, without needing read/delete capabilities.
- Reporting use cases depend on **Reader**, without being injected a port capable of mutating audit history.
- The profile repository can add `create`, `markClosed`, or `deleteAccordingToPolicy` if actually needed with clear contracts, without forcing parity with audits.

### 5.1. Why Does `save(profile, expectedVersion)` Make Sense?

In multi-request systems, two users might read the same `version = 7`. If both edit and `save()` overwrites unconditionally, one update is lost. `expectedVersion` expresses **optimistic concurrency control**: update only if the record is still at the expected version, otherwise fail with a conflict error. TypeScript signatures do not enforce this; **adapters and tests must implement it accurately**.

However, putting `version` on **every** storage interface is not the goal. Append-only audits usually need **idempotency and event ordering** rather than updating the same record. Do not force a shared `version: number` onto genuinely different mechanisms just to make code look uniform.

### 5.2. Distinguishing `append` from `upsert`

| Operation | Meaning | Duplicate ID | After Success |
| --- | --- | --- | --- |
| `ProfileRepository.save()` | Saves new snapshot when version matches | Existing profile ID is normal | New profile state stored, version increments |
| `AuditEventAppender.append()` | Writes a new event, never mutates old ones | Requires explicit idempotency/duplicate rule | History gains a valid event |
| `AuditEventReader.listForProfile()` | Reads permitted events | Unrelated to overwriting | Returns collection per defined ordering |

Some audit stores handle duplicate event IDs by "succeeding when the payload is identical" to support retries; others throw a duplicate conflict. **Pick and document the contract** rather than guessing from the name `append`. For the tests below, we choose **same event ID and identical payload can retry without duplicating; same ID with differing payload is rejected**.

## 6. TypeScript: Implementing Ports with Explicit Invariants

### 6.1. Versioned In-Memory `ProfileRepository`

~~~typescript
class VersionConflictError extends Error {
  constructor() {
    super("Profile version conflict");
    this.name = "VersionConflictError";
  }
}

class InMemoryProfileRepository implements ProfileRepository {
  private readonly items = new Map<string, Profile>();

  seed(profile: Profile): void {
    this.items.set(profile.id, { ...profile });
  }

  async findById(id: string): Promise<Profile | null> {
    const profile = this.items.get(id);
    return profile ? { ...profile } : null;
  }

  async save(
    profile: Profile,
    expectedVersion: number
  ): Promise<void> {
    const current = this.items.get(profile.id);
    if (
      current === undefined ||
      current.version !== expectedVersion ||
      profile.version !== expectedVersion + 1
    ) {
      throw new VersionConflictError();
    }
    this.items.set(profile.id, { ...profile });
  }
}
~~~

Here `seed()` is a **test fixture helper**, not part of the `ProfileRepository` public contract. `findById()` returns a copy so callers cannot mutate the Map via aliasing; in this example `Profile` contains only primitives, so a shallow copy suffices. If nested arrays or objects exist, deeper snapshotting or immutability is needed.

The fake's `save()` checks versions sequentially within a single event loop. **It is not a multi-process database concurrency solution**; real implementations must perform conditional updates atomically (e.g., version predicates in SQL) and verify affected row counts.

### 6.2. Idempotency-Keyed In-Memory `AuditEventAppender`

~~~typescript
class DuplicateAuditEventError extends Error {
  constructor() {
    super("Conflicting event id");
    this.name = "DuplicateAuditEventError";
  }
}

class InMemoryAuditLog
  implements AuditEventAppender, AuditEventReader {
  private readonly events = new Map<string, AuditEvent>();

  async append(event: AuditEvent): Promise<void> {
    const existing = this.events.get(event.id);
    if (existing !== undefined) {
      const same =
        existing.profileId === event.profileId &&
        existing.action === event.action &&
        existing.actorId === event.actorId &&
        existing.occurredAtIso === event.occurredAtIso;
      if (same) return; // Retry of identical event; do not duplicate.
      throw new DuplicateAuditEventError();
    }
    this.events.set(event.id, { ...event });
  }

  async listForProfile(
    profileId: string
  ): Promise<readonly AuditEvent[]> {
    return Array.from(this.events.values())
      .filter(event => event.profileId === profileId)
      .map(event => ({ ...event }));
  }
}
~~~

This fake **intentionally omits `delete()` and `upsert()`**. It also does not handle retention, read permissions, tamper-evident signing, or strong ordering across multiple writers. An in-process `Map` is solely a learning tool for contract testing.

The illustrative `listForProfile()` contract returns events in **Map insertion order**, without promising timestamp sorting. If a use case needs reproducible chronological order, the contract must specify ordering, tie-breakers, and pagination, and real adapters must implement them accurately.

### 6.3. Capability-Split Diagram

~~~mermaid
flowchart TD
  A["Profile update use case"] --> P["ProfileRepository: findById/save"]
  B["Audit logging use case"] --> W["AuditEventAppender: append"]
  C["Audit screen"] --> R["AuditEventReader: listForProfile"]
  P --> DB1["Profile database adapter"]
  W --> DB2["Append-only audit adapter"]
  R --> DB2
~~~

The essential point is that **each use case sees only operations valid for it**. The diagram does not forbid sharing one physical database; it expresses **responsibility and contract boundaries**, without requiring microservices or separate databases.

## 7. When One Use Case Needs Both Capabilities

Suppose closing a profile requires:

1. Checking that the requester has permission.
2. Reading the profile and applying invariants.
3. Transitioning state `ACTIVE → CLOSED`.
4. Recording an audit event describing the closure.

That is an **orchestration workflow**, not a reason to merge `ProfileRepository` and `AuditEventAppender` into `UniversalStore`. An application service can receive **two distinct meaningful ports**.

~~~typescript
type CloseProfileCommand = Readonly<{
  profileId: string;
  actorId: string;
  eventId: string;
  occurredAtIso: string;
}>;

type CloseProfileResult = "CLOSED" | "ALREADY_CLOSED";

interface ProfileAuthorizer {
  assertCanClose(
    actorId: string,
    profileId: string
  ): Promise<void>;
}

class CloseProfileService {
  constructor(
    private readonly auth: ProfileAuthorizer,
    private readonly profiles: ProfileRepository,
    private readonly audit: AuditEventAppender
  ) {}

  async execute(
    command: CloseProfileCommand
  ): Promise<CloseProfileResult> {
    await this.auth.assertCanClose(
      command.actorId, command.profileId
    );
    const profile = await this.profiles.findById(
      command.profileId
    );
    if (profile === null) throw new Error("Profile not found");
    if (profile.status === "CLOSED") return "ALREADY_CLOSED";

    await this.profiles.save({
      ...profile,
      status: "CLOSED",
      version: profile.version + 1
    }, profile.version);

    await this.audit.append({
      id: command.eventId,
      profileId: command.profileId,
      action: "PROFILE_CLOSED",
      actorId: command.actorId,
      occurredAtIso: command.occurredAtIso
    });
    return "CLOSED";
  }
}
~~~

**This is an illustrative version showing separate ports**, not a production-safe implementation. `profiles.save()` could succeed while `audit.append()` fails; on retry, the profile is already `CLOSED` and the code returns `ALREADY_CLOSED` before writing the audit event, causing **a mandatory audit event to be lost**. Do not solve this by wrapping both calls in `try/catch` and returning `CLOSED`.

### 7.1. Durable Boundary: Transactional Outbox or a Command Port

If profiles and an outbox live in the same transactional database, an application port can commit **the state transition and the intent to emit an audit event atomically**:

~~~typescript
interface CloseProfileTransaction {
  closeAndQueueAudit(
    command: CloseProfileCommand
  ): Promise<CloseProfileResult>;
}

class CloseProfileUseCase {
  constructor(
    private readonly auth: ProfileAuthorizer,
    private readonly transaction: CloseProfileTransaction
  ) {}

  async execute(
    command: CloseProfileCommand
  ): Promise<CloseProfileResult> {
    await this.auth.assertCanClose(
      command.actorId, command.profileId
    );
    return this.transaction.closeAndQueueAudit(command);
  }
}
~~~

`CloseProfileTransaction` is **not a shared interface for two inherently different data stores**. It is a **dedicated business operation contract**: saving the closed profile and outbox record together atomically; a worker reads the outbox and dispatches the audit event with retries/idempotency. If the audit store lives in an external system, a single SQL transaction cannot roll back an external dispatch. Design **outbox, reconciliation, or durable workflows** per real requirements.

### 7.2. Do Not Merge Responsibilities Just Because "They Are Always Called Together"

Two ports may routinely appear in the same use case while **still having distinct responsibilities**. Changing the profile schema should not force changes to the audit-append API; changing audit retention should not break profile updates. Coordinating through an application operation **differs from forcing two adapters to implement one CRUD interface**.

## 8. Testing to Prove a Shared Interface Is Genuinely Substitutable

An LSP test does not just ask whether a class implements an interface—it asks **whether every implementation preserves the behavior callers depend on**.

### 8.1. Diagnostic Test for the Forced CRUD Interface

This tests the old design, deliberately stating shared expectations and **failing for the audit implementation**:

~~~typescript
import { expect, it } from "vitest";

async function crudReplacementContract<T extends { id: string }>(
  store: CrudStore<T>,
  first: T,
  changed: T
) {
  await store.put(first);
  await store.put(changed); // Per contract: overwrite same ID.
  expect(await store.get(first.id)).toEqual(changed);
  await store.delete(first.id);
  expect(await store.get(first.id)).toBeNull();
}

it("ProfileStore satisfies CRUD contract", async () => {
  const store = new InMemoryProfileStore();
  await crudReplacementContract(
    store,
    { id: "p-1", displayName: "An",
      status: "ACTIVE", version: 1 },
    { id: "p-1", displayName: "An Nguyen",
      status: "ACTIVE", version: 2 }
  );
});

it("AuditStore does NOT satisfy CRUD contract", async () => {
  const store = new UnsafeAuditCrudStore();
  await crudReplacementContract(
    store,
    { id: "evt-1", profileId: "p-1",
      action: "PROFILE_CREATED", actorId: "admin-1",
      occurredAtIso: "2026-12-01T00:00:00.000Z" },
    { id: "evt-1", profileId: "p-1",
      action: "PROFILE_CLOSED", actorId: "admin-1",
      occurredAtIso: "2026-12-02T00:00:00.000Z" }
  );
});
~~~

The second test is **expected to fail**, because the second `put` is rejected. That does not prove the audit store "misimplemented" its append-only invariant; it proves **`CrudStore` is the wrong abstraction** to hold both. Never "fix" the audit store to make the CRUD test pass by allowing history overwrites.

### 8.2. `ProfileRepository` Contract Test with Optimistic Versioning

~~~typescript
import { describe, expect, it } from "vitest";

describe("ProfileRepository", () => {
  it("saves the next version", async () => {
    const repo = new InMemoryProfileRepository();
    repo.seed({
      id: "p-1", displayName: "An",
      status: "ACTIVE", version: 7
    });
    const old = await repo.findById("p-1");
    expect(old).not.toBeNull();

    await repo.save({
      id: "p-1", displayName: "An",
      status: "CLOSED", version: 8
    }, 7);

    expect(await repo.findById("p-1")).toEqual({
      id: "p-1", displayName: "An",
      status: "CLOSED", version: 8
    });
  });

  it("rejects stale writes", async () => {
    const repo = new InMemoryProfileRepository();
    repo.seed({
      id: "p-1", displayName: "An",
      status: "ACTIVE", version: 7
    });
    await expect(repo.save({
      id: "p-1", displayName: "Outdated",
      status: "CLOSED", version: 8
    }, 6)).rejects.toThrow(VersionConflictError);
  });
});
~~~

In production, DB adapters must test **atomic compare-and-swap** across two real concurrent transactions/workers. Unit-level fakes only verify contract semantics, not distributed lost-update prevention.

### 8.3. `AuditEventAppender` Contract Test

~~~typescript
describe("AuditEventAppender", () => {
  const first: AuditEvent = {
    id: "evt-1",
    profileId: "p-1",
    action: "PROFILE_CREATED",
    actorId: "admin-1",
    occurredAtIso: "2026-12-01T00:00:00.000Z"
  };

  it("appends an event and reads it back by profile", async () => {
    const log = new InMemoryAuditLog();
    await log.append(first);
    expect(await log.listForProfile("p-1")).toEqual([first]);
  });

  it("retrying same eventId and payload does not duplicate", async () => {
    const log = new InMemoryAuditLog();
    await log.append(first);
    await log.append({ ...first });
    expect(await log.listForProfile("p-1")).toHaveLength(1);
  });

  it("same ID with differing payload is rejected", async () => {
    const log = new InMemoryAuditLog();
    await log.append(first);
    await expect(log.append({
      ...first, action: "PROFILE_CLOSED"
    })).rejects.toThrow(DuplicateAuditEventError);
    expect(await log.listForProfile("p-1")).toEqual([first]);
  });
});
~~~

The tests target **two independent contracts**: neither asks `AuditAppender` to `delete()`, nor asks `ProfileRepository` to append audit events. Sound tests **protect differences that must stay**, rather than forcing every implementation to behave identically.

### 8.4. Reusable Contract Tests When Multiple Implementations Are Truly Equivalent

~~~typescript
type ProfileRepoFactory =
  () => Promise<InMemoryProfileRepository>;

function profileRepositoryContract(
  name: string,
  factory: ProfileRepoFactory
) {
  describe(name, () => {
    it("findById returns null when missing", async () => {
      const repo = await factory();
      expect(await repo.findById("missing")).toBeNull();
    });

    it("stale version is rejected", async () => {
      const repo = await factory();
      repo.seed({
        id: "p-1", displayName: "An",
        status: "ACTIVE", version: 1
      });
      await expect(repo.save({
        id: "p-1", displayName: "An",
        status: "CLOSED", version: 2
      }, 0)).rejects.toThrow(VersionConflictError);
    });
  });
}

profileRepositoryContract("in-memory profile adapter", async () => {
  return new InMemoryProfileRepository();
});
~~~

This is an **illustrative contract-test factory for a fake**; to share across in-memory and DB adapters, change the factory return type to `Promise<ProfileRepository>` and manage **fixture setup/reset separately** (never expose `seed()` on the public port). Contract tests are reusable only when **implementations genuinely commit to identical semantics**. Never reuse CRUD tests for audits merely because both store records.

## 9. Do Not Abuse Inheritance: "is-a" Must Hold Behaviorally

A common way to force a contract is creating a base class:

~~~typescript
abstract class BaseStore<T> {
  abstract save(item: T): Promise<void>;
  abstract delete(id: string): Promise<void>;
}

class AuditStore extends BaseStore<AuditEvent> {
  async save(_event: AuditEvent): Promise<void> {
    // Append under audit rules...
  }

  async delete(_id: string): Promise<void> {
    throw new Error("Audit does not support delete");
  }
}
~~~

This suffers from the same flaw as a broad interface plus a false inheritance relationship. `AuditStore` **is not** a deletable store. Being able to override a method in a subclass does not make its postcondition valid.

### 9.1. When Is an Abstract Class Valuable?

An abstract class can be reasonable when multiple implementations genuinely share **invariants and an algorithm skeleton**. Sharing a few `save()/delete()` lines is not enough. Inheritance couples subclasses to base types, lifecycles, protected state, and extension hooks. When only **a pure algorithm** is shared, composition or well-named helpers are usually simpler.

### 9.2. "Shared Interface" Does Not Mean "Same Data Model"

`RecordStore<T>` looks wonderfully general, yet specifies no semantics for `save`. Generic types reduce signature boilerplate; **they do not create business abstractions automatically**. A specific port like `ProfileRepository` is easier to understand and test than a generic `Repository<T, Key, Filter, Mode, Strategy>` parameterized with many type arguments that still obscure policy.

## 10. ISP: Split by Consumer Need, Not by Every Existing Method

The **Interface Segregation Principle (ISP)** emphasizes that clients should not depend on capabilities they do not need. `CrudStore<T>` exposes `delete()` to audit consumers even when business rules forbid it.

### 10.1. Before: An "Everything" Interface

~~~typescript
interface EverythingRepository<T> {
  findById(id: string): Promise<T | null>;
  list(): Promise<readonly T[]>;
  create(item: T): Promise<void>;
  update(item: T): Promise<void>;
  delete(id: string): Promise<void>;
  append(item: T): Promise<void>;
  archive(id: string): Promise<void>;
}
~~~

A read-only provider or append-only log must implement multiple `NotSupported` methods. That commonly pushes callers into branching chains:

~~~typescript
// Anti-example: capability-selection logic leaks into call sites.
if (store.kind === "AUDIT") {
  await store.append(record);
} else {
  await store.update(record);
}
~~~

If such branches appear across controllers, jobs, and services, adding a new type causes **Repeated Conditionals and Shotgun Surgery**. The root cause is **one contract forcing clients to understand differing capabilities**.

### 10.2. After: Ports by Use Case

~~~typescript
interface ProfileLookup {
  findById(id: string): Promise<Profile | null>;
}

interface ProfileWriter {
  save(
    profile: Profile,
    expectedVersion: number
  ): Promise<void>;
}

interface AuditAppender {
  append(event: AuditEvent): Promise<void>;
}
~~~

This **splits roles by need**. You do not have to split `ProfileLookup` and `ProfileWriter` everywhere if together they form one cohesive repository with a shared lifecycle. The real principle: **callers depend only on operations they need and can expect them to be genuinely supported**.

### 10.3. Optional Methods Are Not Always the Solution

~~~typescript
interface MaybeStore<T> {
  get?(id: string): Promise<T | null>;
  put?(record: T): Promise<void>;
  delete?(id: string): Promise<void>;
}
~~~

This expresses capability via `undefined`, forcing callers to write `if (store.put)`, handle missing-method cases everywhere, and push business mistakes to runtime. Optional capabilities **can be valid** when an application genuinely supports dynamic feature discovery. If a use case requires writing profiles, injecting a mandatory **ProfileWriter** beats `MaybeStore`.

## 11. Adapters Can Hide Syntactic Differences, Not Fabricate Capabilities

An adapter is the right place to translate **method names, formats, or units** when two implementations genuinely possess **the same capability**.

~~~typescript
interface RawProfileClient {
  fetch_profile(id: string): Promise<{
    profile_id: string;
    display_name: string;
    state: "active" | "closed";
    rev: number;
  } | null>;
}

class RemoteProfileLookup implements ProfileLookup {
  constructor(private readonly raw: RawProfileClient) {}

  async findById(id: string): Promise<Profile | null> {
    const data = await this.raw.fetch_profile(id);
    if (data === null) return null;
    if (
      data.profile_id !== id ||
      !Number.isSafeInteger(data.rev) ||
      data.rev < 0
    ) {
      throw new Error("Invalid profile provider response");
    }
    return {
      id: data.profile_id,
      displayName: data.display_name,
      status: data.state === "active" ? "ACTIVE" : "CLOSED",
      version: data.rev
    };
  }
}
~~~

This adapter translates **fields/schemas** without turning one operation into another. In production, treat remote data as `unknown` and **validate the full shape at runtime** before use; the example uses a typed SDK to focus on translation semantics. If the vendor adds a new state like `DELETED` and the adapter defaults it to `CLOSED`, re-examine the contract instead of failing silently.

### 11.1. A "Fake Delete" Adapter Is Invalid

~~~typescript
// Anti-example: cannot be used to turn an audit log into CRUD.
async function fakeDeleteAudit(_eventId: string): Promise<void> {
  return; // Claims success while actually deleting nothing.
}
~~~

This **violates postconditions**, not a proper Adapter. If the application needs to mask audit data, define a dedicated capability/command such as `redactSensitiveFields`, `applyRetentionPolicy`, or an authorized workflow per the real contract. Do not pretend it is equivalent to generic `delete()` when observable consequences differ.

### 11.2. What Value Does an Anti-Corruption Layer Bring?

When external systems use words like `record`, `ledger`, or `archive` differently from the internal domain, an **Anti-Corruption Layer** separates terminology, states, versions, and errors. This layer adds value even when its code is thin. Still, it must never **change meaning** or mask an absent capability so core believes the vendor is fully equivalent.

## 12. A Minimal Shared Interface: When Is It Useful?

The answer is not always **two completely separate interfaces**. If both audit and profile share an identical read capability at a valid level of abstraction, a **read-only** contract with clear semantics can be built.

~~~typescript
interface FindById<T> {
  findById(id: string): Promise<T | null>;
}
~~~

Yet ask yourself:

- Does `id` have the same type and partition scope across both domains?
- Does `null` carry the same meaning ("nonexistent or unauthorized") or differ?
- Does one return stale or redacted data under a different policy?
- Is there a genuine generic caller needing only `findById` across both?

If **there is no real generic consumer**, creating `FindById<T>` solely to DRY signatures can be **Speculative Generality**. Two specific interfaces both containing a similar method **are not automatically Duplicate Code needing fixing**: they can express two distinct contracts.

### 12.1. Comparing Reasonable vs. Unreasonable Shared Abstractions

| Proposal | When Reasonable | When Unreasonable |
| --- | --- | --- |
| Shared `Clock.now()` | All consumers need the same injected time semantics | One needs business wall-clock time; another needs monotonic time for timeouts |
| `FindById<T>` | Generic read-only consumer with matching not-found/consistency contracts | IDs, permissions, and freshness differ |
| `Writable<T>` | Both providers support identical write semantics | One overwrites; one is append-only |
| `Delete<T>` | Both delete under the same commitable policy | One forbids arbitrary deletion |
| `Iterable<T>` | All implementations share compatible iteration semantics | One is a finite snapshot; one is an unbounded stream |

**Smaller sharing is not automatically better.** A contract must have **a real consumer, meaningful name, and useful promise**. Not every duplicated method name warrants a generic base interface.

## 13. Right Polymorphism: Options That Genuinely Substitute for One Another

Polymorphism is valuable when multiple classes provide **the same behavior without callers needing to know concrete types**, such as two implementations sending messages under the same specified format and delivery guarantee.

~~~typescript
interface TaxCalculator {
  calculateTaxVnd(input: Readonly<{
    taxableAmountVnd: number;
    jurisdiction: string;
  }>): Promise<number>;
}
~~~

If two implementations (e.g., local rules and a remote policy engine) compute under **the same rule/specification version** with identical rounding and error contracts, they can substitute after testing. However, if one returns an **unconfirmed estimate** while the other returns **final payable tax**, sharing `Promise<number>` is insufficient.

### 13.1. Decision Rule

~~~text
Is there a consumer needing one shared behavior?
|
+-- No --> Keep interfaces aligned with specific responsibilities; do not merge over matching names.
|
+-- Yes --> Do implementations promise the same postconditions?
             |
             +-- Yes --> Shared interface + contract tests can fit.
             |
             +-- No --> Is the difference purely representational?
                         |
                         +-- Yes --> Normalize with an Adapter and test mappings.
                         |
                         +-- No --> Split capabilities or outcomes/states;
                                     never fabricate results.
~~~

This is a **reasoning framework**, not a substitute for domain understanding. Sometimes the spec itself must be amended to align real behavior; that is an **approved business change**, not an "interface rename" refactoring.

## 14. Maintenance Cost: How Forced Abstractions Cause Shotgun Surgery

Suppose `CrudStore<T>` adds a `force` parameter so caches can be evicted without deleting audits:

~~~typescript
interface UniversalStore<T> {
  delete(id: string, force?: boolean): Promise<void>;
}
~~~

Now every repository must know about `force` despite differing semantics; controllers must know store kinds and valid flags. A change to **cache eviction** forces **audit** and **profile** modules to update interfaces, builds, and tests—a clear sign of bad coupling.

A good abstraction keeps changes **localized to the responsible owner**, instead of forcing edits across unrelated classes for a feature relevant to only a few.

### 14.1. Metrics That Help Spot Forced Abstractions

| Signal | What Is It Useful to Measure? | Limitation |
| --- | --- | --- |
| Count of `throw NotSupported` methods | Interface includes capabilities not universally supported | May be valid explicit feature discovery in a dynamic API |
| Count of `instanceof`/`kind` checks before calls | Consumers must know concrete types | Pattern matching can be valid when outcome is a union |
| Boolean/nullable parameters unused across variants | Contract encodes invalid combinations | May reflect missing value objects/states |
| Sites edited together when adding a capability | Change propagation / Shotgun Surgery | Verify whether edits share an owner |
| Bugs caused by "fake success" | Postcondition violations | Must verify root causes |
| Tests skipped per implementation | Contract is not truly shared | Could also be environment setup errors |
| Domain dependencies on specific SDKs | Leaking adapter boundaries | Small codebases may intentionally choose simpler layering |
| Time for reviewers to understand what `save()` means | Cognitive load from vague contracts | Hard to measure via simple line counts |

There is no rule like "more than two `NotSupported` methods requires splitting," yet even **one** `NotSupported` on a core method warrants reviewing semantics—especially if callers are not warned upfront.

### 14.2. A Better Practical Measure

Take a real requirement, such as "add audit retention per new policy." Ask:

- Must `ProfileRepository` or profile-only callers be edited?
- Must an `isAudit` flag be added to `UniversalStore`?
- Can changes stay isolated within the audit adapter, policy, and contract tests?
- Are schema migrations or public API changes required?

If an audit-specific change repeatedly forces edits to profiles, **the abstraction boundary is likely misplaced**.

## 15. Migration: Splitting Contracts Without Breaking APIs

In a live codebase, splitting `CrudStore<T>` into smaller ports can affect SDKs, plugins, DI containers, serialization, and storage systems.

### 15.1. Expand Before Contracting

1. **Survey all implementations and legitimate consumers** within accessible scope: who calls `put/delete` and what outcomes do they expect?
2. **Specify existing behavior**, including places returning fake values or throwing unsupported.
3. **Introduce new ports**—`ProfileRepository`, `AuditEventAppender`, `AuditEventReader`—alongside existing ones.
4. **Build contract-compliant adapters/implementations** with role-specific unit/contract tests.
5. **Migrate one use case at a time** to the port it needs; avoid big-bang swaps when external consumers exist.
6. **Keep temporary compatibility facades** for published APIs when honest semantics hold; if V1 was actively misleading, use clear versioning/remediation rather than continuing to produce wrong results.
7. **Remove the legacy interface** once consumers have migrated and data/DI wiring is verified.

### 15.2. Observable Differences to Watch

| Change | Can It Be Internal Refactoring Only? | What Must Be Guarded |
| --- | --- | --- |
| Rename private method inside adapter | Usually yes | Build and mapping tests |
| Move internal caller from generic CRUD to specific port | Possibly | Inputs/outputs, errors, transactions |
| Change `delete()` from throwing to no-op | **No** | Invalid postcondition; never do this |
| Change upsert to append-only | Usually **a semantic change** | Correctness, historical data, errors |
| Add optimistic locking | May alter error/concurrency paths | API contract, retries, user experience |
| Remove public SDK interface | Breaking change | Consumer migration, semver |
| Move event append to outbox | Changes event-emission timing | Idempotency, eventual consistency, observer contracts |

Never cite "removing a code smell" to justify altering **retention, access permissions, or stored data** without an approved specification and plan.

## 16. Common Traps When Merging or Splitting Interfaces

### Trap A — Same Method Name Means Same Behavior

`save()` can mean upsert, append, submit-for-approval, or save a draft. Always **document postconditions** instead of guessing from names.

### Trap B — Allowing `NotSupported` to Keep a Wide Interface

If consumers of `CrudStore` are entitled to call `delete` yet an implementation throws "unsupported," the abstraction is wrong. Split capabilities; use an unsupported state only when it is **part of a declared contract and consumers handle it validly**.

### Trap C — Returning Fake Success to Turn Tests Green

A no-op `delete()` whose `Promise<void>` resolves misleads callers into believing audit data was deleted. That is **broken semantics**, not an Adapter.

### Trap D — Creating a Giant Generic Base Class

`BaseRepository<T, Mode, Policy, Flags, Adapter>` can be harder to understand than two plain ports. Generics reuse syntax; they do not prove domains share invariants.

### Trap E — Splitting Every Method Into Its Own Interface Without Consumers

ISP does not demand `GetByIdPort`, `GetByIdV2Port`, `GetByIdManager` when no consumer needs that split. Draw boundaries around **capabilities and owners**, avoiding extra Middle Men.

### Trap F — Merging Independent Policies Over a Coincidental Number

Free-shipping threshold and procurement approval threshold might both be 500,000 VND today while owned by different teams. Sharing one policy causes changes to bleed into the wrong domain.

### Trap G — Letting Domain Know Infrastructure Types

`if (store instanceof SqlAuditStore)` inside an entity couples domain to concrete infrastructure. Select capabilities at the composition/application layer and inject meaningful ports.

### Trap H — Using Exceptions to Hide State Machines

"Pending approval" is not equivalent to "completed"; "unsupported" is not equivalent to a transient failure. Use **explicit outcomes/commands** when callers must tell them apart.

### Trap I — Ignoring Historical Data and Retention

Changing audit models can affect traceability, personal-data deletion rules, and compliance workflows. Never assume append-only means "keep all data forever," nor use arbitrary CRUD deletes to handle privacy requests.

### Trap J — Assuming TypeScript `implements` Guarantees LSP

The compiler mainly checks **shape**. LSP requires verifying **preconditions, postconditions, errors, and side effects** via contracts, docs, and tests.

### Trap K — Changing Contracts and Optimizing Databases in One PR

Changing upsert, transactions, interface splits, and schemas in a single PR makes root-causing failures hard. Where possible, separate signature refactors from semantic changes and migrations.

### Trap L — Ignoring Runtime Consumers

TypeScript interfaces are erased at runtime, yet plugins, DI registrations, JSON schemas, and SDK imports can still break. Check **object instantiation paths and public APIs**, not just direct source usages.

### Trap M — Deleting Valuable Thin Adapters

A 10-line adapter mapping vendor schemas or preserving API compatibility can be worth keeping. Never fix Inconsistent Interfaces by pulling external details into the domain.

### Trap N — Testing Two Implementations with One Wrong Test

If an append-only audit store rejects overwrites, forcing it through a CRUD contract test is **a test proving the abstraction is wrong**, not a mandate to make the audit store pass CRUD. Write tests for **each capability's true contract**.

## 17. Relationship to Other Code Smells in the Module

| Smell | Relationship to Forced Interfaces | What Evidence to Examine? |
| --- | --- | --- |
| **Duplicate Code** | Two specific interfaces share the same method signature | Do they share **knowledge/postconditions** or merely syntax? |
| **Shotgun Surgery** | Changing audit retention forces edits across profile adapters | Is there change history spreading across unrelated modules? |
| **Feature Envy** | Callers inspect `store.kind` and handle internals manually | Does behavior belong elsewhere, or is the abstraction wrong? |
| **Long Method** | A generic service contains `if` branches per store type | Should use cases be split by capability? |
| **Large Class** | `EverythingRepository` combines CRUD, append, archive, search, and export | Are there multiple independent reasons to change or owners? |
| **Middle Man** | New interface/adapter only forwards without its own contract | Does it protect a real boundary or compatibility? |
| **Inappropriate Intimacy** | Entities know audit DB/SQL because of a shared generic store | Can infrastructure ports and domain invariants be separated? |
| **Repeated Conditionals** | Every caller switches on `kind === "AUDIT"` before writing/deleting | Should the right port be wired at the composition root? |
| **Speculative Generality** | Base interface built for "all future storage" | Do real consumers/implementations require shared semantics? |
| **Primitive Obsession** | ID, version, and event correlation are all plain `string` | Would value objects prevent mixing identities? |

A flawed shared abstraction can trigger several smells simultaneously, yet **diagnose the root cause**. For example, two specific ports both having `findById` does not automatically constitute Duplicate Code: contracts and owners may still differ.

## 18. Decision Practice: Merge, Split, or Use an Adapter?

For each scenario, identify **(1)** each class's real capabilities, **(2)** postconditions callers expect, **(3)** whether an honest shared abstraction exists, and **(4)** which tests prove it.

### Scenario A — Mutable Profiles vs. Append-Only Audit

`CrudStore<T>` has `put/delete`. Profiles allow updates; audits only append. The team implements `AuditStore.delete()` with `NotSupported`.

**Hint:** Shared interface is too broad and breaks substitutability. Split `ProfileRepository` and `AuditEventAppender/Reader`; test versioning vs. idempotency separately.

### Scenario B — Two Object Stores Promising Identical Data Reads

An S3-like provider and a local filesystem both support reading objects by key with the same not-found and byte-return contract. Consumers only need `readObject()`.

**Hint:** A shared read-only port **can be right**, with adapters mapping errors and transport. Verify visibility, authorization, freshness, and consistency before treating them as substitutable.

### Scenario C — Stale Cache vs. Authoritative Source

Both classes expose `getBalance(accountId)`; the cache can lag by minutes, while the DB returns balances used to authorize payments.

**Hint:** Never substitute the cache into a contract demanding authoritative balances. Consider `BalancePreview` tolerating staleness and `AuthoritativeBalance` for transactions; test freshness, consistency, and expiry.

### Scenario D — Two Data Export Modes

`SnapshotExporter.export()` produces a finished file; `LiveEventStream` emits events continuously with no fixed end. The team forces both into `export(): Promise<Blob>`.

**Hint:** Different lifecycles. Split `SnapshotExporter` and `EventSubscriber`, or model explicit outcomes/states when a use case truly selects between them. Never emit an empty blob to "complete" a stream.

### Scenario E — Adapters Translating Only Field Names

Two SDKs return saved profiles: one uses `display_name`, the other `displayName`, with matching revision semantics.

**Hint:** One core port and two Adapters can fit if null/version/error rules match. Test runtime mappings and revisions.

### Scenario F — Refundable vs. Non-Refundable Payments

Both payment methods have `charge()`, yet one cannot refund; the interface requires `refund()`, and that implementation returns success without transferring money.

**Hint:** Severe postcondition violation. Split **RefundCapability** or handle refund policies per verified provider rules; never report fake "refunded" success. Test settlement, states, and idempotency per provider.

### Scenario G — Draft Cart vs. Finalized Order

Both have `lines`. The team introduces `MutableOrderLike` with `addLine/removeLine` for paid orders too.

**Hint:** Different lifecycle natures. Never expose cart-style editing on finalized orders; separate domain states, types, and commands. Test the invariant "finalized orders cannot mutate line items arbitrarily."

### Scenario H — Multi-Method Interface Belonging to One Unit of Work

A transaction object has `begin`, `commit`, and `rollback`; every transaction caller must follow the sequence and resource lifecycle.

**Hint:** Do not force splitting each method into its own port. Together they can form one cohesive contract with shared invariants; test lifecycle, rollback, and scope.

### Scenario I — Inherently Different Time Sources

`SystemClock.now()` returns wall-clock time; `ElapsedClock.now()` returns monotonic ticks for measuring timeouts. The team forces both into a shared `now(): number`.

**Hint:** Same numeric type does not mean same semantics. Split `WallClock` and `MonotonicClock` or use distinct value types; test that wall-time jumps do not break timeouts.

### Scenario J — Public Interface Already Used by Plugins

External plugins implement `StoragePortV1`. Internal developers want to split it into two new ports and delete V1 immediately.

**Hint:** Needs migration/versioning, compatibility adapters where honest contracts hold, consumer tests, and a deprecation plan. Never break APIs solely to tidy interfaces.

### Scenario K — Shared Interface Requiring `archive()`

Profiles and reports support archiving meaning "hide from UI"; audit logs follow retention policies and have no arbitrary archiving.

**Hint:** Do not force `archive` as a universal capability. Same word, different permissions and postconditions. Separate use cases/policies and verify permissions and historical data.

### Scenario L — Two Methods Calling the Same Database

`CreateProfileService` and `AppendAuditEventService` both call `database.execute()`. A reviewer wants to merge them because "both write to the DB."

**Hint:** Sharing connection mechanics does not mean sharing responsibility. Keep separate business ports/contracts; infrastructure like transactions/outboxes can be shared appropriately in adapters.

## 19. Review Template and Refactoring Workflow

### 19.1. Record Evidence Instead of Making Style-Only Comments

~~~text
Subject:
- CrudStore<T> implemented by ProfileStore and AuditStore

Observations:
- ProfileStore.put() upserts; AuditStore only inserts
- AuditStore.delete() always throws NotSupported
- Callers check store.kind before operating

Risks:
- Violates postconditions implied by CrudStore
- Changing audit capabilities forces edits on profiles
- Generic tests cannot share the same expected behavior for both

Hypothesis:
- Both classes differ in invariants, lifecycle, and ownership
- No generic use case genuinely needs CRUD across both

Proposed decision:
- ProfileRepository: findById/save(expectedVersion)
- AuditEventAppender: append(event), explicit idempotency
- AuditEventReader: listForProfile(...)

Verification:
- Contract tests for profile versioning and concurrent updates
- Contract tests for audit append/retry/conflicting ID
- Application services inject role-specific ports
- If atomicity with audit is required: transaction + outbox

Boundaries:
- Do not silently alter retention or privacy policies
- Do not remove public SDK V1 prior to migration
~~~

### 19.2. Decision Workflow

1. **Capture existing contracts.** List methods, preconditions, postconditions, errors, side effects, and visibility.
2. **Build a per-implementation capability table.** Which methods can genuinely be fulfilled? What extra conditions apply?
3. **Locate genuine generic callers.** Does any code actually substitute implementations without inspecting concrete types?
4. **Classify similarities and differences.** Syntactic differences can be mapped; semantic differences need separate ports or workflows.
5. **Document invariants and owners.** Profile versioned updates differ from audit idempotent appends/retention.
6. **Write contract tests.** Use policy-accurate fixtures instead of forcing one wrong test onto every type.
7. **Pick the smallest refactoring.** Keep the interface if promises align; use Adapters if representations differ; split ports if capabilities differ.
8. **Migrate consumers deliberately.** Maintain compatibility for external APIs/plugins when honest semantics hold.
9. **Check errors and concurrency.** Databases, events/outbox, transactions, and caller-observable states.
10. **Evaluate after refactoring.** Did `NotSupported`, type checks, change propagation, and wrong behavior decrease? Did you avoid adding pointless abstractions?

If external-consumer or retention-policy details are missing, the right conclusion may be **insufficient evidence to delete the public interface**; you can still introduce new ports for internal code and document next steps.

## 20. End-of-Lesson Checklist

- [ ] Do the classes considered for merging share **a business responsibility**, or merely data types and method names?
- [ ] Have I explicitly written **preconditions, postconditions, errors, and side effects** for each operation?
- [ ] Can a caller holding the shared interface **swap implementations without checking concrete types**?
- [ ] Is any method forced to **`throw NotSupported`**, return `null`, or fake success to satisfy the interface?
- [ ] Are there differences in **append, upsert, delete, archive, retention, or immutability** that must stay?
- [ ] Do implementations share **freshness, transaction, idempotency, and versioning** requirements?
- [ ] If only naming/schema differs, can an Adapter isolate it **without altering semantics**?
- [ ] If capabilities genuinely differ, can **role/use-case ports** replace an "everything" interface?
- [ ] Is ISP being misread as "every method must have its own interface"?
- [ ] Is there an actual generic consumer needing a base interface or abstract class?
- [ ] Has LSP been verified via **contract tests**, not just `implements` compilation?
- [ ] Did I avoid leaking **infrastructure types, ORMs, SDKs, or vendor flags** into the domain?
- [ ] When two ports participate in one workflow, are **transactions/outbox and failure recovery** handled properly?
- [ ] Does editing audit or profile still force edits on the other due to a generic abstraction?
- [ ] Are public APIs, plugins, DI registrations, and historical data kept compatible or clearly migrated?
- [ ] Is the new design simpler in **responsibilities and cost of change**, not merely line or interface count?

**Remember:** **A shared interface is justified only when implementations genuinely uphold the same promise to callers.** Classes can share method names, data types, or database connections while differing deeply in **invariants, permissions, lifecycles, states, and postconditions**. Never use `NotSupported`, ambiguous `null`, or fake success to force them into "uniformity." Keep what is genuinely shared, isolate syntactic differences with Adapters, and **separate inherently different capabilities with specific contracts**. That is how you avoid an interface that looks tidy on paper yet causes bugs and Shotgun Surgery in practice.
