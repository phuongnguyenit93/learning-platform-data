# Verifying Invariants, Update Timing, and Cross-Field Relationships

**Mutable Data** becomes a *code smell* when state can change from multiple places, at multiple times, without shared agreement on **what makes the data valid**. An individual field may look properly typed, yet combined with other fields it tells a false story: an email just changed yet remains marked verified, refunded amount exceeds captured amount, or the "last updated" timestamp moves backwards relative to an earlier change.

In the **Mutable Data** chapter of the Code Smell module, the goal is not deleting every assignment. We need to identify **which invariants must hold**, **which operations may modify multiple fields as a single unit**, **which timestamp governs decisions**, and **who owns that state**. This is evaluating code smells by context, tests, and maintenance evidence rather than mechanical refactoring. Mutable Data can also trigger Duplicate Code, Feature Envy, or Shotgun Surgery when multiple callers manually coordinate the same cluster of fields.

After this lesson, you will be able to:

- Distinguish **per-field validity** from **cross-field invariants**.
- Identify *event time*, *processing time*, *state revision*, and the semantics of asynchronous updates.
- Recognize partial updates, leaked mutable references, and overwrites caused by concurrent requests.
- Design business-named operations, snapshots, and conditional updates to reduce unsafe write paths.
- Write characterization tests for valid behavior, boundary values, failure ordering, and late-arriving events.

## 1. Why Can Individually Valid Fields Still Produce Invalid State?

Consider a customer's contact profile:

```ts
type EmailProfileRecord = {
  email: string;
  emailVerifiedAtMs: number | null;
  updatedAtMs: number;
  revision: number;
};
```

A record like the following has no type errors, yet has a **semantic** problem:

```ts
const profile: EmailProfileRecord = {
  email: "new@example.com",
  emailVerifiedAtMs: 1_700_000_000_000,
  updatedAtMs: 1_699_000_000_000,
  revision: 5,
};
```

`email` is a string; both timestamps are numbers; `revision` is also a number. Yet the verification timestamp is **after** the last update timestamp. More importantly, the verification mark may belong to **the old email address** before the user switched to `new@example.com`. This bug cannot be caught by validating each value in a separate setter.

To evaluate Mutable Data, ask three questions together:

1. **Invariants:** what must always hold in every committed state? Must changing an email clear verification status?
2. **Timing:** when does state take effect? If verification completes after the user changes email, may the old result be applied?
3. **Relationships:** which fields must be updated or checked **in the same operation**? Must `email`, `emailVerifiedAtMs`, `updatedAtMs`, and `revision` move together?

A class with mutable state is not automatically a bug. Loop counters, I/O buffers, caches with consistency policies, and aggregates with clear control APIs can all legitimately use mutable state. The code smell appears when **nobody knows who can mutate what, when, and which invalid transitions are blocked**.

## 2. Define the Contract First: Invariants, Operations, and Time Semantics

The walkthrough example uses TypeScript. Assume a profile with a primary email, verification mark, and revision. The following rules are **conventions for learning the technique**, not a full production email-verification policy:

1. Email is trimmed (`trim()`) and must not be empty. The example does not check RFC syntax, deliverability, or case sensitivity rules.
2. `createdAtMs` is the initial timestamp, a non-negative safe integer in milliseconds since Unix epoch. `updatedAtMs` cannot be less than `createdAtMs` and cannot **move backwards** across successful changes.
3. `emailVerifiedAtMs` is `null` if the current email is unverified. When present, it must be a valid timestamp, not before `createdAtMs` and not after `updatedAtMs`.
4. **Changing to a different email:** replace email, set `emailVerifiedAtMs = null`, record the operation's `updatedAtMs`, increment `revision` by exactly one.
5. **Changing to the same normalized email:** is a *no-op*, preserving verification and leaving timestamp and revision unchanged; however, the input timestamp must still be valid and non-decreasing.
6. **Verification:** requires email and revision matching a previously issued snapshot, email not yet verified, and event timestamp not before `updatedAtMs`. On success, set both `emailVerifiedAtMs` and `updatedAtMs` to **the same timestamp**, incrementing revision once.
7. All failed updates must leave state unchanged. Incrementing revision must not exceed the safe integer range.

`revision` detects operations acting on stale state; two operations can occur in the same millisecond, so **timestamps alone cannot determine ordering**. In real systems, email verification also requires time-limited codes/tokens, identity authentication, and replay protection in application services. Supplying `expectedEmail` and `expectedRevision` alone **is not** user authentication.

| Field / Group | Invariants to Consider | When Does It Change? |
| --- | --- | --- |
| `email` | Normalized string, non-empty | When the subject requests an email change |
| `emailVerifiedAtMs` | `null` or verification time of **the current email** | Reset alongside email on change; set to verification timestamp |
| `updatedAtMs` | Valid timestamp, monotonically non-decreasing | When an actual state change occurs |
| `revision` | Non-negative safe integer, increments per successful change | In the same operation as updated fields |
| `createdAtMs` | Valid timestamp, immutable | At profile creation |

Note: "unifying update timestamps" is part of **this example's** contract. A system may need to store `occurredAt` (when the event happened) and `recordedAt` (when the server received it) separately, or support late-arriving events via historical processing. Do not force every system onto a single timestamp without clarifying semantics.

## 3. Before Refactoring: Each Field Can Be Mutated Separately

A data-class style often leaves fields public and lets services coordinate manually:

```ts
type EmailProfileSnapshot = Readonly<{
  email: string;
  emailVerifiedAtMs: number | null;
  createdAtMs: number;
  updatedAtMs: number;
  revision: number;
}>;

function normalizeEmail(raw: string): string {
  const email = raw.trim();
  if (email.length === 0) {
    throw new Error("EMPTY_EMAIL");
  }
  return email;
}

function requireInitialTime(atMs: number): void {
  if (!Number.isSafeInteger(atMs) || atMs < 0) {
    throw new Error("INVALID_TIMESTAMP");
  }
}

function requireTransitionTime(atMs: number, previousMs: number): void {
  requireInitialTime(atMs);
  if (atMs < previousMs) {
    throw new Error("TIME_MOVED_BACKWARDS");
  }
}

function requireRevisionCapacity(revision: number): void {
  if (!Number.isSafeInteger(revision) || revision < 0 ||
      revision >= Number.MAX_SAFE_INTEGER) {
    throw new Error("REVISION_OVERFLOW");
  }
}
```

Before refactoring, the class still has a constructor creating valid initial data, yet its fields are externally mutable:

```ts
class EmailProfileBefore {
  email: string;
  emailVerifiedAtMs: number | null = null;
  updatedAtMs: number;
  revision = 0;

  constructor(
    rawEmail: string,
    readonly createdAtMs: number
  ) {
    this.email = normalizeEmail(rawEmail);
    requireInitialTime(createdAtMs);
    this.updatedAtMs = createdAtMs;
  }

  snapshot(): EmailProfileSnapshot {
    return {
      email: this.email,
      emailVerifiedAtMs: this.emailVerifiedAtMs,
      createdAtMs: this.createdAtMs,
      updatedAtMs: this.updatedAtMs,
      revision: this.revision,
    };
  }
}
```

Two services might write fairly sound transition functions yet **fail to lock down all write paths**:

```ts
function changeEmailBefore(
  profile: EmailProfileBefore,
  nextRawEmail: string,
  changedAtMs: number
): void {
  const nextEmail = normalizeEmail(nextRawEmail);
  requireTransitionTime(changedAtMs, profile.updatedAtMs);
  if (nextEmail === profile.email) return;
  requireRevisionCapacity(profile.revision);

  profile.email = nextEmail;
  profile.emailVerifiedAtMs = null;
  profile.updatedAtMs = changedAtMs;
  profile.revision += 1;
}

function verifyEmailBefore(
  profile: EmailProfileBefore,
  expectedEmail: string,
  expectedRevision: number,
  verifiedAtMs: number
): void {
  if (expectedEmail !== profile.email ||
      expectedRevision !== profile.revision) {
    throw new Error("STALE_VERIFICATION");
  }
  if (profile.emailVerifiedAtMs !== null) {
    throw new Error("ALREADY_VERIFIED");
  }
  requireTransitionTime(verifiedAtMs, profile.updatedAtMs);
  requireRevisionCapacity(profile.revision);

  profile.emailVerifiedAtMs = verifiedAtMs;
  profile.updatedAtMs = verifiedAtMs;
  profile.revision += 1;
}
```

The functions above check preconditions before updating, yet `EmailProfileBefore`'s API still lets callers bypass them completely:

```ts
const oldProfile = new EmailProfileBefore("a@example.com", 1000);
changeEmailBefore(oldProfile, "b@example.com", 2000);

// Another controller can bypass all rules:
oldProfile.email = "c@example.com";
oldProfile.emailVerifiedAtMs = 1500;
oldProfile.updatedAtMs = 1200; // Moves backwards relative to update at 2000.
// revision stays 1, failing to reflect the change that just occurred.
```

The issue is not merely "public fields are bad". When a change must **synchronize email, verification mark, timestamp, and revision**, exposing them to multiple callers makes partial updates very easy. Checks get duplicated across controllers, workers, and jobs. Changing the rule for resetting verification after email edits forces searching every write path, risking Shotgun Surgery.

## 4. After Refactoring: Encapsulating the Field Group and Meaningful Operations

One improvement is moving fields under **ownership of a single object**, exposing only intent-expressing actions: `changeEmail` and `verifyEmail`. Both actions validate all preconditions **before writing**, then update related fields within the same synchronous call. Callers receive only snapshots, never mutable references to internal state.

```ts
class EmailProfile {
  #email: string;
  #emailVerifiedAtMs: number | null = null;
  #createdAtMs: number;
  #updatedAtMs: number;
  #revision = 0;

  constructor(rawEmail: string, createdAtMs: number) {
    const email = normalizeEmail(rawEmail);
    requireInitialTime(createdAtMs);
    this.#email = email;
    this.#createdAtMs = createdAtMs;
    this.#updatedAtMs = createdAtMs;
  }

  changeEmail(nextRawEmail: string, changedAtMs: number): void {
    const nextEmail = normalizeEmail(nextRawEmail);
    requireTransitionTime(changedAtMs, this.#updatedAtMs);
    if (nextEmail === this.#email) return;
    requireRevisionCapacity(this.#revision);

    this.#email = nextEmail;
    this.#emailVerifiedAtMs = null;
    this.#updatedAtMs = changedAtMs;
    this.#revision += 1;
  }

  verifyEmail(
    expectedEmail: string,
    expectedRevision: number,
    verifiedAtMs: number
  ): void {
    if (expectedEmail !== this.#email ||
        expectedRevision !== this.#revision) {
      throw new Error("STALE_VERIFICATION");
    }
    if (this.#emailVerifiedAtMs !== null) {
      throw new Error("ALREADY_VERIFIED");
    }
    requireTransitionTime(verifiedAtMs, this.#updatedAtMs);
    requireRevisionCapacity(this.#revision);

    this.#emailVerifiedAtMs = verifiedAtMs;
    this.#updatedAtMs = verifiedAtMs;
    this.#revision += 1;
  }

  snapshot(): EmailProfileSnapshot {
    return {
      email: this.#email,
      emailVerifiedAtMs: this.#emailVerifiedAtMs,
      createdAtMs: this.#createdAtMs,
      updatedAtMs: this.#updatedAtMs,
      revision: this.#revision,
    };
  }
}
```

The `#` symbols here are **true JavaScript private fields**; external code cannot alter them via `Object.assign` or ordinary string property access. Unlike TypeScript's `private` keyword, which is primarily checked at compile time, `#field` also provides a runtime barrier. Still, the object **retains valid mutable state** through its two methods: the goal is controlling change, not forbidding change.

`snapshot()` creates a new object containing only strings, numbers, or `null`, so mutating the snapshot does not alter internal state. Because the snapshot holds no arrays or nested objects, this copy suffices for the example's data; if mutable collections are added later, redesign copying and reference boundaries.

### Why Must Validation Precede Assignment?

Consider `changeEmail` with an invalid timestamp. If code writes the new email and resets verification **before** checking `changedAtMs`, an error thrown afterwards leaves half-mutated data behind. The design above validates email, timestamp, no-op, and revision capacity first before mutating.

Likewise, `verifyEmail` checks **email and revision match** before recording the verification timestamp. An old callback meant for address A cannot be applied to address B, even if it arrives late. Invalid outcomes are rejected without corrupting update timestamps or incrementing revision.

Because these methods are **synchronous**—containing no `await`, callbacks, or external object calls between assignments—other JavaScript tasks on the same thread cannot observe half-updated state between those statements under normal conditions. This does not prove **database** atomicity or safety across two processes, nor does it permit inserting an `await` between assignments later.

### Update Timeline

Suppose a profile is created at timestamp 1000:

| Event | Email | `emailVerifiedAtMs` | `updatedAtMs` | `revision` |
| --- | --- | ---: | ---: | ---: |
| Profile created | `a@example.com` | `null` | 1000 | 0 |
| Verify A at 1200 | `a@example.com` | 1200 | 1200 | 1 |
| Change to B at 2000 | `b@example.com` | `null` | 2000 | 2 |
| Verification callback for A arrives at 2100 | **Unchanged** | `null` | 2000 | 2 |
| Verify B with matching version at 2300 | `b@example.com` | 2300 | 2300 | 3 |
| Re-submit B at 2400 | **Unchanged** | 2300 | 2300 | 3 |

The verification callback for A carries the old snapshot `("a@example.com", 0)` and is rejected because it mismatches current state. If email changes from B back to A later, the **old** token for A is still rejected because revision increased: comparing email strings alone would fail to block an A → B → A cycle.

### Not Every Call Is a Mutation

`changeEmail(" b@example.com ", 2400)` when current email is already `b@example.com` is a **no-op**. Under this example's contract, it neither increments revision nor updates `updatedAtMs`, so resending the same value does not invalidate a pending verification challenge over a duplicate save click. We still validate the timestamp before the no-op check so invalid time inputs are never masked. A product wanting to log every edit **request** can record an audit log in the application service instead of turning state's `updatedAtMs` into last-click time.

## 5. Comparing Invariants and Behavior Over Time

| Aspect | Before: `EmailProfileBefore` | After: `EmailProfile` | Evidence to Verify |
| --- | --- | --- | --- |
| Email source of truth | Public field, any caller can assign | `#email` managed by object | No public write paths or bypasses remain |
| Verification mark | Can survive an email change | `changeEmail` always resets on actual change | Test verified email followed by email change |
| Timestamp relationship | Callers can edit `updatedAtMs` independently | Only actions validate time before write | Test backwards, equal, and non-integer timestamps |
| Revision | Can be forgotten when editing fields | Incremented inside same successful operation | Test increment counts and no-op |
| Late verification events | Fields can be assigned directly | `verifyEmail` requires matching email and revision | Test old A callback after changing to B |
| Snapshot | Can return current data while state stays exposed | Semantically read-only copy | Test mutating copy does not mutate object |
| Cross-request consistency | Not guaranteed by the class | **Still not** guaranteed by the class alone | Requires version checks on save |

The primary benefit of refactoring is **reducing the number of places that must understand an invariant**. Not every system needs stateful classes: pure reducers taking old state and returning a new immutable state work too. What matters is that every write path goes through the same verified transition boundary.

## 6. Verifying Time Semantics: Event Time, Processing Time, and Update Time

"Update time" can carry multiple meanings. Confusing them is an especially dangerous form of Mutable Data in asynchronous flows.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Event time** | When the event actually happened | User clicks verify at 10:00 |
| **Processing time** | When the service receives/handles the event | Worker receives callback at 10:02 |
| **Committed/recorded time** | When the change is durably recorded | DB transaction commits at 10:02:01 |
| **`updatedAtMs` here** | Timestamp chosen to represent an effective, monotonically non-decreasing state change | Application passes a validated timestamp into action |
| **`revision`** | Version sequence, not a clock | Two changes at 10:02 are still revisions 5 and 6 |

The example takes one `verifiedAtMs` parameter and writes it to both `emailVerifiedAtMs` and `updatedAtMs`. That matches **the bounded contract of the example**. In real systems, an email may be verified when the user clicks while the callback arrives late. To store both actual time *and* record time accurately, define two separate fields and late-event rules; never overwrite event time with processing time arbitrarily.

### One Update, One Timestamp

Common mistake:

```ts
// Avoid doing this when an action needs one consistent timestamp:
profile.emailVerifiedAtMs = Date.now();
profile.updatedAtMs = Date.now();
```

Two clock calls can return different values. In the verification action example, we take a single `verifiedAtMs` supplied from the application boundary and assign it to both fields. If an event-producing machine's clock is adjusted backwards or messages arrive out of order, `requireTransitionTime` catches timestamps earlier than the last update. **Timestamp monotonicity does not replace version ordering** and does not synchronize clocks across machines.

### Time-of-Check / Time-of-Use (TOCTOU)

A system might verify "email is still A" when sending a verification request, then receive the result after the user switched to B. The initial check is no longer sufficient; **re-check at commit time**:

```mermaid
sequenceDiagram
  participant UI as Client
  participant App as ApplicationService
  participant Store as Repository
  UI->>App: Start verification A (revision 0)
  App->>Store: Read snapshot A / revision 0
  Note over App: Send email / receive token outside example
  UI->>App: Change email to B
  App->>Store: Save B / revision 1
  Note over UI,App: Verification callback for A arrives late
  UI->>App: Verify A / revision 0
  App->>Store: Load latest state
  Store-->>App: B / revision 1
  App-->>UI: STALE_VERIFICATION
```

This diagram illustrates the idea: receiving callbacks and verifying **valid tokens, authorization, and persistence transactions** must be designed separately. Never trust email and revision from a client alone as proof of email verification.

## 7. Characterization Tests: Comparing Behavior and Catching Invalid Updates

To refactor with verification, run **the same valid behavior suite** on both the external-function version and the encapsulated version. For legacy code, the initial goal is recording guaranteed behavior; for new code, tests catch altered conditions, mismatched timestamps, or wrong revision increments.

Vitest example. Types and `EmailProfileBefore` / `EmailProfile` are declared above or imported in the test module:

```ts
import { describe, expect, it } from "vitest";

type ProfileActions = {
  snapshot(): EmailProfileSnapshot;
  changeEmail(nextEmail: string, changedAtMs: number): void;
  verifyEmail(
    expectedEmail: string,
    expectedRevision: number,
    verifiedAtMs: number
  ): void;
};

function beforeAdapter(email: string, atMs: number): ProfileActions {
  const data = new EmailProfileBefore(email, atMs);
  return {
    snapshot: () => data.snapshot(),
    changeEmail: (next, time) => changeEmailBefore(data, next, time),
    verifyEmail: (expected, revision, time) =>
      verifyEmailBefore(data, expected, revision, time),
  };
}

const variants: Array<{
  name: string;
  create: (email: string, atMs: number) => ProfileActions;
}> = [
  { name: "before: external functions on data", create: beforeAdapter },
  { name: "after: object owns changes", create: (e, t) => new EmailProfile(e, t) },
];

for (const variant of variants) {
  describe(variant.name, () => {
    it("initializes normalized unverified email", () => {
      const profile = variant.create(" a@example.com ", 1000);
      expect(profile.snapshot()).toEqual({
        email: "a@example.com",
        emailVerifiedAtMs: null,
        createdAtMs: 1000,
        updatedAtMs: 1000,
        revision: 0,
      });
    });

    it("verify updates both timestamps and revision", () => {
      const profile = variant.create("a@example.com", 1000);
      profile.verifyEmail("a@example.com", 0, 1200);
      expect(profile.snapshot()).toEqual({
        email: "a@example.com",
        emailVerifiedAtMs: 1200,
        createdAtMs: 1000,
        updatedAtMs: 1200,
        revision: 1,
      });
    });

    it("changeEmail resets verification and increments revision once", () => {
      const profile = variant.create("a@example.com", 1000);
      profile.verifyEmail("a@example.com", 0, 1200);
      profile.changeEmail(" b@example.com ", 1500);

      expect(profile.snapshot()).toMatchObject({
        email: "b@example.com",
        emailVerifiedAtMs: null,
        updatedAtMs: 1500,
        revision: 2,
      });
    });

    it("changing to same email is a no-op preserving verification", () => {
      const profile = variant.create("a@example.com", 1000);
      profile.verifyEmail("a@example.com", 0, 1200);
      const before = profile.snapshot();

      profile.changeEmail(" a@example.com ", 1300);
      expect(profile.snapshot()).toEqual(before);
    });

    it("stale verification callback cannot verify new email", () => {
      const profile = variant.create("a@example.com", 1000);
      const oldChallenge = profile.snapshot();
      profile.changeEmail("b@example.com", 1500);
      const before = profile.snapshot();

      expect(() => profile.verifyEmail(
        oldChallenge.email, oldChallenge.revision, 1600
      )).toThrow("STALE_VERIFICATION");
      expect(profile.snapshot()).toEqual(before);
    });

    it("A -> B -> A does not re-validate old token for A", () => {
      const profile = variant.create("a@example.com", 1000);
      profile.changeEmail("b@example.com", 1500);
      profile.changeEmail("a@example.com", 1600);
      const before = profile.snapshot();

      expect(() => profile.verifyEmail("a@example.com", 0, 1700))
        .toThrow("STALE_VERIFICATION");
      expect(profile.snapshot()).toEqual(before);
    });

    it("backwards or non-integer timestamps leave state unchanged", () => {
      const profile = variant.create("a@example.com", 1000);
      const before = profile.snapshot();

      expect(() => profile.changeEmail("b@example.com", 999))
        .toThrow("TIME_MOVED_BACKWARDS");
      expect(() => profile.changeEmail("b@example.com", Number.NaN))
        .toThrow("INVALID_TIMESTAMP");
      expect(() => profile.changeEmail("b@example.com", 1000.5))
        .toThrow("INVALID_TIMESTAMP");
      expect(profile.snapshot()).toEqual(before);
    });

    it("double verification on current version is rejected", () => {
      const profile = variant.create("a@example.com", 1000);
      profile.verifyEmail("a@example.com", 0, 1200);
      const before = profile.snapshot();

      expect(() => profile.verifyEmail("a@example.com", 1, 1300))
        .toThrow("ALREADY_VERIFIED");
      expect(profile.snapshot()).toEqual(before);
    });

    it("empty new email is rejected without partial writes", () => {
      const profile = variant.create("a@example.com", 1000);
      const before = profile.snapshot();
      expect(() => profile.changeEmail("   ", 1200))
        .toThrow("EMPTY_EMAIL");
      expect(profile.snapshot()).toEqual(before);
    });
  });
}
```

These tests cover **results**, **timestamps**, **revisions**, and **post-error state**. Explicit assertions (not only comparing before with after) matter because two implementations can share the same business bug. Additional tests can cover negative creation timestamps, oversized numbers, empty initial emails, same-millisecond verification, and boundary revisions where appropriate.

### Specifically Testing Write Paths That Refactoring Intentionally Blocks

Although `changeEmailBefore` and `verifyEmailBefore` uphold the contract, **old public fields remain unprotected**:

```ts
it("old class has write paths bypassing revision and verification reset", () => {
  const old = new EmailProfileBefore("a@example.com", 1000);
  verifyEmailBefore(old, "a@example.com", 0, 1200);

  old.email = "b@example.com";
  expect(old.emailVerifiedAtMs).toBe(1200); // Semantically wrong yet persists.
  expect(old.revision).toBe(1);
});

it("mutating new snapshot does not mutate private state", () => {
  const current = new EmailProfile("a@example.com", 1000);
  const external = current.snapshot();
  (external as { email: string }).email = "intruder@example.com";

  expect(current.snapshot().email).toBe("a@example.com");
  expect(current.snapshot().revision).toBe(0);
});
```

Making public fields private and forcing all callers through methods is an **intentional interface tightening**, not strictly equivalent to every legacy behavior if external code relied on direct assignments. Therefore locate callers and build a migration plan. In real environments, compilers, ORMs, and serialization frameworks may require alternative object-hydration approaches.

### What Unit Tests Cannot Prove

The tests above do not prove verification tokens truly belong to the email recipient, do not stop forged requests, do not prove clocks are trustworthy, and do not protect two profile copies processed concurrently across multiple servers. Those require appropriate **integration, authorization, and transaction boundary tests**. This lesson demonstrates how to structure state and check equivalence across defined call paths.

## 8. When Two Requests Edit Concurrently: Revision Must Be Checked at Storage

`EmailProfile.verifyEmail` checks revision on **the current instance**. Yet two requests can both load revision 7, each construct its own instance, and both advance to revision 8. If the repository writes unconditionally, the first update gets overwritten even though **each individual object was valid**.

```text
Database: email=A, revision=7

Request 1                         Request 2
  load A / revision 7               load A / revision 7
  change to B / revision 8          verify A / revision 8
  save succeeds                     saves later, overwrites B

The final state may reflect the stale operation, even though Request 1 reported success.
```

One option is **optimistic concurrency control**: the repository writes only if the database revision still matches the loaded revision. Assume `loadedRevision` is the initial revision and `next` is the post-action snapshot:

```sql
UPDATE customer_email_profiles
SET
  email = :next_email,
  email_verified_at_ms = :next_verified_at,
  updated_at_ms = :next_updated_at,
  revision = :next_revision
WHERE id = :profile_id
  AND revision = :loaded_revision;
```

The application must inspect **the updated row count**: 1 means the write succeeded; 0 means it was modified or deleted, requiring conflict handling per use case—typically reloading and deciding whether to retry or reject. The SQL above only illustrates the pattern: binding syntax, transactions, indexes, and distinguishing "not found" from "version mismatch" depend on the technology.

If retrying, **never replay an old verification operation onto a new state** without re-checking token, email, and revision. Retrying an outdated event could accidentally verify the wrong address. For email changes, conflict resolution must account for request order, user authorization, and UI feedback.

| Protection Level | What Does It Protect? | What Does It Not Solve Alone? |
| --- | --- | --- |
| `#private fields` | Blocks direct edits to internal state | Another request holding an object copy |
| Synchronous state transition | Prevents partial writes on one instance on validation error | Lost updates between two transactions |
| `revision` in object | Detects stale events relative to that instance's snapshot | Overwrites if repository ignores version |
| `WHERE revision = expected` on save | Prevents a class of lost updates | Token validity, permissions, off-DB side effects |
| Transactions / outbox / idempotency as needed | Coordinates related updates and events | Automatically deciding correct business rules |

When needing both DB updates and confirmation emails, do not report success or send before **persistence is committed**, otherwise a failed send or failed write leaves users misinformed. Real applications can use transactions and outboxes to tie data changes to emitted events, then handle retries/idempotency in workers.

## 9. Easily Missed Mutable Data Signals

### 9.1. Updating Multiple Fields via Separate Setters

A `setEmail` method does not know when to reset `emailVerifiedAtMs`; `setVerifiedAt` does not know whether the timestamp belongs to the current email. Using `changeEmail` and `verifyEmail` is not just nicer naming—it places **cross-field invariants** where data is owned.

### 9.2. Getters Returning Mutable References

Even when top-level fields are private, nested objects can still be mutated via getters:

```ts
type Preference = { channel: string; enabled: boolean };

class MutablePreferences {
  private settings: Preference[] = [
    { channel: "email", enabled: true },
  ];

  list(): ReadonlyArray<Preference> {
    return this.settings; // Still leaks reference to child objects.
  }
}

const settings = new MutablePreferences().list();
(settings[0] as Preference).enabled = false;
```

`ReadonlyArray` and `Readonly<T>` are typically TypeScript type-check promises, not runtime locks or nested protection. For collections, consider element-copied snapshots, immutable value objects, or APIs exposing only needed queries. Deep-copying everything also has cost and can lose needed identity, so understand the data structure before choosing.

### 9.3. Storing Unsynchronized Derived Data

For example, a profile storing a separate `isVerified` alongside `emailVerifiedAtMs`:

```ts
type WeakVerificationState = {
  emailVerifiedAtMs: number | null;
  isVerified: boolean;
};

const state: WeakVerificationState = {
  emailVerifiedAtMs: null,
  isVerified: true, // Two fields say opposite things.
};
```

If `isVerified` simply means `emailVerifiedAtMs !== null`, consider **computing it on read** instead of keeping two sources of truth. If `isVerified` instead represents an external authority's approval status, it is no longer synonymous with the timestamp; name and model constraints accurately.

### 9.4. Mutating Shared Data Outside Its Owner

Two services hold references to the same mutable object and edit it independently. Service A assumes the object is unverified while Service B just set the verification mark. Sharing references without state-management APIs, lifecycle control, and synchronization can make tests order-dependent.

In structures like UI state, caches, or game loops, mutable state can be a reasonable optimization. Yet update boundaries must be clear: immutable replacement, reducers, state machines, or validated commands help govern changes; not every edit has to be a class.

### 9.5. Confusing System Time With Business Ordering

`Date.now()` does not guarantee synchronized clocks across two machines, and two updates can happen in the same millisecond. An older event can arrive after a newer one. When correctness depends on ordering, look at `revision`, sequence numbers, DB versions, or source-side ordering mechanisms. Do not use timestamps as the sole version key unless contracts guarantee it.

### 9.6. Incrementing Revision Before Validation Completes

`revision += 1` is a **state change**. Incrementing revision before checking email/timestamp and throwing leaves a failed operation invalidating a currently valid token. Place all validation before the commit step and test that **revision stays unchanged on rejection**.

### 9.7. Leaving Unrestricted Write Access in Mappers/ORMs Without Checks

If an ORM or serializer reconstructs instances by freely writing fields while bypassing object-creation boundaries, it can restore an `emailVerifiedAtMs` greater than `updatedAtMs`. A new-profile constructor for `EmailProfile` is **insufficient** to restore verified profiles: provide a dedicated rehydration/factory path, validate invariants, and handle corrupted historical data according to an owner-approved decision.

### 9.8. Mixing Domain Rules With I/O Timing

Domain objects should know valid state transitions; application services typically know which user is allowed to change email, which token is verified, which clock is trusted, and which transaction is active. Putting `fetch()`, email sending, and DB queries straight inside an email-change method can leave state half-updated if an I/O step fails mid-way, while also complicating unit tests.

## 10. Evidence-Based Verification and Refactoring Process

A practical sequence for code with multiple mutable fields:

1. **Map the state.** List all editable fields, who edits them, where they are created, and where they are read. Watch for ORMs, reflection, jobs, event handlers, generated code, and external configuration paths.
2. **State invariants in business language.** What holds for each field? What holds between them? Does changing email clear verification? Does a no-op bump revision?
3. **Define time semantics.** Distinguish event/processing/commit time, timezone or units; specify how late events and backwards clocks are handled. These rules must come from confirmed business or architectural sources.
4. **Record existing state and call paths with tests.** Test valid paths, boundary values, rejected operations, post-error snapshots, and transitional states. If callers bypass setters, classify whether that is a bug to block or an active contract.
5. **Choose an owner and intent-revealing API.** Consolidate related field changes into one action, pure transition function, or reducer. Avoid generic `setData` names or classes full of open setters.
6. **Secure updates at instance level.** Validate before writing, never expose mutable references, never place `await` between dependent assignments. Use one consistent timestamp when an action shares a point in time.
7. **Secure updates at storage level.** With concurrent requests, choose suitable transactions/version checks/CAS, handling conflicts and idempotency. Coordinate related events or emails if DB writes fail.
8. **Migrate callers incrementally and reconcile.** Preserve public API compatibility where possible; update old write sites, mappers, and tests. Do not leave two sources of truth coexisting indefinitely.
9. **Evaluate impact.** When changing verification-reset rules or time handling, do you still have to edit many places? Are invalid-state bugs caught earlier? Have comprehension and testing costs dropped?

When only an immutable record is needed, choose a `Readonly` value object and create new snapshots per edit instead of a mutable class. When there is a rich set of state transitions and persistent identity, an encapsulated entity like `EmailProfile` can be easier to reason about. **Choose techniques by reasons to change and rules**, not by dogma like "everything must be immutable" or "everything must be a class".

### Signals to Prioritize Investigation, Not Draw Mechanical Conclusions

| Signal | May Suggest | Limitation |
| --- | --- | --- |
| Many places write `emailVerifiedAtMs` | Invariants may be scattered | Some write paths may be valid migrations |
| Frequent stale-email verification errors | May lack version and current-state checks | Must analyze root cause, tokens, and send flow |
| `updatedAtMs` decreases in logs | Clock/time or event-ordering issue | Timestamp might represent event time rather than commit time |
| Rising version conflicts or retries | Update contention or high traffic | Does not by itself prove the domain model is wrong |
| Changing one rule requires editing many controllers/jobs | Shotgun Surgery risk | Check whether input, domain, and DB boundaries have distinct responsibilities |
| High test coverage | Can guard many call paths | Does not prove critical invariants were tested |

A system with few assignments yet one wrong verification timestamp can suffer a severe bug; a high-performance data processor with millions of valid assignments may need no refactoring. **Evidence of defects and maintenance cost matters more than assignment counts.**

## 11. Scenario-Based Verification Exercises

**Scenario A — Late-arriving verification token.** A customer receives a verification email for A, changes to B, then clicks A's verification link. A worker still holds a reference to the old object containing A. Why is checking only `expectedEmail === profile.email` on the old object insufficient?

Hint: the old object does not reflect the latest database state. Re-check at commit time against current state and repository version; verify token/identity separately. If a request began before email changed, the callback can still arrive afterwards.

**Scenario B — Two updates in the same millisecond.** A user changes email from A to B, and then to C within the same millisecond. Can `updatedAtMs` serve as the sole version?

Hint: no, if two changes share a timestamp with different states. `revision` increments per effective change, and the repository uses version checks to prevent overwrites.

**Scenario C — No-op and timestamps.** A user re-saves the unchanged normalized email at 1500, while the profile was last updated at 1200. Should `emailVerifiedAtMs` be cleared and revision incremented?

Hint: under this lesson's contract, no. No real change occurred, so preserve verification, `updatedAtMs`, and revision; yet the input timestamp must still be valid. If the system wants to record UI interaction timestamps, add an audit log with distinct semantics.

**Scenario D — Changing multiple fields via setters.** A controller calls `setEmail(B)`, then `setVerifiedAt(null)`, then `setRevision(8)`. An error occurs midway through the three calls. How do you avoid partial state?

Hint: expose `changeEmail(B, atMs)` with upfront checks and one commit step inside the object. If saving multiple records, add transactions. Do not rely on assuming callers always invoke all three setters.

**Scenario E — Invalid historical data.** An old record has `verifiedAtMs=2200` yet `updatedAtMs=2000`. The new factory rejects it. Should you silently set `updatedAtMs=2200` to proceed?

Hint: not yet. Verify timestamp meanings, data sources, logs, and historical handling policies; a migration or different representation may be needed. Silent fixes can corrupt audits.

**Scenario F — Shared cache.** Two UI components hold the same profile object; component one directly mutates `profile.email`, while component two relies on `emailVerifiedAtMs`. What can happen?

Hint: component two can observe inconsistent field relationships; rendering may not even know the object changed. Switch to immutable snapshots, reducers, or a store with clear actions and change notifications fitting the framework used.

**Scenario G — Verification succeeded but DB write fails.** A service emits an "email verified" event before saving the profile record. The DB returns a conflict due to a changed revision. The customer receives a verified notification while state remains unverified. What approaches should be considered?

Hint: emit events after commit succeeds, or use a suitable transactional outbox with idempotent worker handling. Retries must re-check token and revision; never treat an in-memory instance method succeeding as a globally committed system transaction.

**Scenario H — Two concurrent email-change requests.** Both requests load revision 5 and switch to B and C respectively. Both domain objects advance to 6 and look valid. Why is `WHERE revision = 5` still necessary when writing?

Hint: on an unconditional write, the last save overwrites the earlier one even though both requests reported success. DB version checks prevent this class of lost updates; after a conflict, decide retry or user notification policy.

## 12. Checklist: Invariants, Timing, Relationships

- **Invariants:** have per-field conditions and cross-field conditions that move together been listed?
- **Operations:** do write commands express a single business intent and validate all preconditions before mutating?
- **Time:** do timestamps mean event, processing, or committed time? Do they share units and reference epochs?
- **Ordering:** when two changes share a millisecond or callbacks arrive late, do versions/sequences distinguish them?
- **Copies:** do getters or snapshots expose mutable references into internal data?
- **Errors:** do invalid inputs, stale events, or version overflows leave state intact without bumping revision?
- **No-op:** do non-mutating operations have clear rules for revision, updatedAt, and side effects?
- **Contention:** if two requests load the same version, does the repository detect conflict at save time?
- **Boundaries:** do token verification, authorization, runtime input validation, persistence, retries, and event emission live in the right responsible layers?
- **Compatibility:** were callers, ORMs, DTOs, historical data, and legacy write paths reviewed before narrowing the API?
- **Evidence:** do tests and bug history point to specific risks reduced by refactoring?

**Key takeaway:** For Mutable Data, validity is not just "every field has the right type". You must verify **whether fields stay valid together**, **which timestamp is used**, and **which state version an update is based on**. Encapsulating actions, intentional snapshots, and commit-time checks reduce partial updates, stale events, and drifted fields; while transactions, authorization, and integration tests continue protecting boundaries outside the object.
