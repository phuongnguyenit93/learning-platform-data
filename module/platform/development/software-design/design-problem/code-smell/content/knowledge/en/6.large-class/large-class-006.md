# Designing Collaboration Between the Old Class and the New Class

Extracting part of a **Large Class**'s responsibilities is only half the job. The other half is designing how **the old class and the new class collaborate to execute a use case**: who owns data, who makes decisions, who calls whom, how long the new object lives, and how existing call sites will change. If handled carelessly, one "large class" can turn into two classes calling back and forth, duplicating state, or creating even more places that need editing.

This lesson belongs to the **Large Class** chapter of the Code Smell course. We will identify signs of mixed responsibilities, verify with context and tests, and then design a maintainable collaboration relationship. This approach relates to *Large Class*, *Feature Envy*, *Duplicate Code*, and *Shotgun Surgery*, without using method counts or line counts as automatic criteria to refactor.

Learning objectives:

- Read a large class to identify **groups of data and behavior sharing a common reason to change**.
- Choose the appropriate relationship between the old class and the new class: ownership, delegation, orchestration, or using a policy service.
- Define boundaries for invariants, lifecycles, dependencies, and APIs to avoid scattered state.
- Write tests protecting before/after behavior, verifying that splitting the class delivers real value.

## 1. Do Not Start with Class Diagrams: Start with Reasons to Change

A sales application has `CustomerAccount` managing customer accounts. After several feature additions, the class simultaneously handles account status, reward points, email/phone numbers, and notification preferences.

Imagine two requests assigned in parallel:

1. The loyalty team changes point-earning conditions and reward point limits.
2. The communications team adds a new notification channel, validates contact details, and manages how customers toggle channels on/off.

If both teams frequently edit the same `CustomerAccount` class, this is **evidence of multiple reasons to change**. However, a class having 20 methods does not prove a code smell on its own; methods may jointly serve one unified invariant. Inspect change history, real bugs, duplicated checks, and callers before locking in a split direction.

To keep the example self-contained, we use simple business rules:

| Rule | Expected behavior |
| --- | --- |
| Account status | Newly created as `active`; calling `suspend()` transitions to `suspended` |
| Reward points | Only `active` accounts can add positive integer points; total must stay within the safe integer range |
| Contact info | Email and phone may be absent (`null`); strings are trimmed via `trim()`, whitespace-only strings are rejected |
| Notification preferences | Enable `email` only if email exists; enable `sms` only if phone exists |
| Removing contact info | Removing email automatically disables the email channel; removing phone automatically disables the SMS channel |
| Suspended account | Cannot change contact info, notification preferences, or add points; `canNotify` returns `false` |
| Retained values | `suspend()` does not erase email, phone, points, or preferences; suspended accounts merely **must not be sent notifications** |

These rules are the contract **for this example**, not a universal standard for every system. `normalizeContact` below only trims leading/trailing whitespace and rejects empty strings; validating email/phone formats, valid consent, or edit authorization must be defined at the appropriate boundary in a real application.

## 2. Before Splitting: `CustomerAccount` Carries Two Responsibility Groups

Shared types and helper functions used by both versions (TypeScript):

```ts
type AccountStatus = "active" | "suspended";
type NotificationChannel = "email" | "sms";

type CommunicationSnapshot = Readonly<{
  email: string | null;
  phone: string | null;
  emailEnabled: boolean;
  smsEnabled: boolean;
}>;

function normalizeContact(value: string | null): string | null {
  if (value === null) return null;

  const normalized = value.trim();
  if (normalized.length === 0) {
    throw new Error("EMPTY_CONTACT");
  }
  return normalized;
}
```

Version before splitting the class:

```ts
class CustomerAccountBefore {
  private status: AccountStatus = "active";
  private points = 0;

  private email: string | null;
  private phone: string | null;
  private emailEnabled = false;
  private smsEnabled = false;

  constructor(
    readonly id: string,
    email: string | null,
    phone: string | null
  ) {
    this.email = normalizeContact(email);
    this.phone = normalizeContact(phone);
  }

  getStatus(): AccountStatus {
    return this.status;
  }

  getPoints(): number {
    return this.points;
  }

  getCommunicationSnapshot(): CommunicationSnapshot {
    return {
      email: this.email,
      phone: this.phone,
      emailEnabled: this.emailEnabled,
      smsEnabled: this.smsEnabled,
    };
  }

  addPoints(amount: number): void {
    this.requireActive();
    if (
      !Number.isSafeInteger(amount) ||
      amount <= 0 ||
      !Number.isSafeInteger(this.points + amount)
    ) {
      throw new Error("INVALID_POINTS");
    }
    this.points += amount;
  }

  changeEmail(nextEmail: string | null): void {
    this.requireActive();
    this.email = normalizeContact(nextEmail);
    if (this.email === null) this.emailEnabled = false;
  }

  changePhone(nextPhone: string | null): void {
    this.requireActive();
    this.phone = normalizeContact(nextPhone);
    if (this.phone === null) this.smsEnabled = false;
  }

  setChannelEnabled(
    channel: NotificationChannel,
    enabled: boolean
  ): void {
    this.requireActive();
    if (channel === "email") {
      if (enabled && this.email === null) {
        throw new Error("EMAIL_REQUIRED");
      }
      this.emailEnabled = enabled;
      return;
    }
    if (enabled && this.phone === null) {
      throw new Error("PHONE_REQUIRED");
    }
    this.smsEnabled = enabled;
  }

  canNotify(channel: NotificationChannel): boolean {
    if (this.status !== "active") return false;
    if (channel === "email") {
      return this.emailEnabled && this.email !== null;
    }
    return this.smsEnabled && this.phone !== null;
  }

  suspend(): void {
    this.status = "suspended";
  }

  private requireActive(): void {
    if (this.status !== "active") {
      throw new Error("ACCOUNT_SUSPENDED");
    }
  }
}
```

This is illustrative code with input types checked by TypeScript at compile time. At an API receiving untrusted JSON, you must parse/validate `channel`, `enabled`, `email`, and other data types before calling the model. An object cannot rely on TypeScript's `private` keyword to replace full access control or database constraints.

In the old class, three element groups can be separated by **reason to change**:

| Group | Data | Behavior | Primary reason to change |
| --- | --- | --- | --- |
| Account lifecycle | `status` | `suspend`, `requireActive` | Account lock/unlock policy |
| Reward points | `points` | `addPoints`, `getPoints` | Loyalty rules |
| Customer communication | `email`, `phone`, `emailEnabled`, `smsEnabled` | `changeEmail`, `changePhone`, `setChannelEnabled`, delivery eligibility check | How contacts and channel preferences are stored |

The intersection between groups is **account status**: before changing a channel, the account must be verified as `active`; even if a channel was previously enabled, a `suspended` account must not receive notifications. This is a coordination rule to preserve when designing the new class. Moving all communication code while forgetting the `status` condition would alter behavior.

## 3. Designing the Relationship Before Writing the New Class

We choose the **Extract Class** technique to move the communication group to `CommunicationSettings`. Do not extract individual fields mechanically; move **both the data and the behaviors protecting it** into the same class.

Design decisions:

1. `CustomerAccount` **owns** a `CommunicationSettings`. When creating an account, it creates the child object; in the example, the child object is not shared across multiple accounts.
2. `CommunicationSettings` owns email, phone, and both channel toggle flags; it enforces the rules "enabling a channel requires the corresponding contact method" and "removing contact info disables the channel."
3. `CustomerAccount` continues to own `status`, `points`, and the rule that only active accounts may be modified. It acts as a **facade/orchestration point** for callers.
4. Calls flow in one direction: caller → `CustomerAccount` → `CommunicationSettings`. The child object **holds no back-reference** to the account.
5. Preserve existing public methods (`changeEmail`, `changePhone`, `setChannelEnabled`, `canNotify`, `getCommunicationSnapshot`). Class splitting occurs behind the API, limiting changes for callers.

Relationship diagram:

```mermaid
classDiagram
    class CustomerAccountAfter {
      -status: AccountStatus
      -points: number
      -communication: CommunicationSettings
      +changeEmail(email)
      +changePhone(phone)
      +setChannelEnabled(channel, enabled)
      +canNotify(channel)
      +addPoints(amount)
      +suspend()
    }
    class CommunicationSettings {
      -email: string|null
      -phone: string|null
      -emailEnabled: boolean
      -smsEnabled: boolean
      +changeEmail(email)
      +changePhone(phone)
      +setChannelEnabled(channel, enabled)
      +canNotify(channel)
      +snapshot()
    }
    CustomerAccountAfter "1" *-- "1" CommunicationSettings : owns
```

The filled diamond represents **composition**: `CommunicationSettings` is an internal part of an account in this example model. When persisting data in a database, the physical representation can be the same table, a secondary table, or JSON; an in-memory relationship diagram does not dictate a specific table structure.

**Especially important responsibility boundary:** `CommunicationSettings` does not need to know whether the account is suspended; it only manages channel settings and contact info. `CustomerAccount` checks status before calling the child object, and combines status with preferences when answering `canNotify`. Thus the coordination rule stays in the orchestrating class, while internal rules stay in the class owning the data.

## 4. After Splitting: Two Classes Collaborating Through Meaningful Actions

### 4.1. The New Class Managing Communication Settings

```ts
class CommunicationSettings {
  private email: string | null;
  private phone: string | null;
  private emailEnabled = false;
  private smsEnabled = false;

  constructor(email: string | null, phone: string | null) {
    this.email = normalizeContact(email);
    this.phone = normalizeContact(phone);
  }

  changeEmail(nextEmail: string | null): void {
    const normalized = normalizeContact(nextEmail);
    this.email = normalized;
    if (normalized === null) {
      this.emailEnabled = false;
    }
  }

  changePhone(nextPhone: string | null): void {
    const normalized = normalizeContact(nextPhone);
    this.phone = normalized;
    if (normalized === null) {
      this.smsEnabled = false;
    }
  }

  setChannelEnabled(
    channel: NotificationChannel,
    enabled: boolean
  ): void {
    if (channel === "email") {
      if (enabled && this.email === null) {
        throw new Error("EMAIL_REQUIRED");
      }
      this.emailEnabled = enabled;
      return;
    }
    if (enabled && this.phone === null) {
      throw new Error("PHONE_REQUIRED");
    }
    this.smsEnabled = enabled;
  }

  canNotify(channel: NotificationChannel): boolean {
    if (channel === "email") {
      return this.emailEnabled && this.email !== null;
    }
    return this.smsEnabled && this.phone !== null;
  }

  snapshot(): CommunicationSnapshot {
    return {
      email: this.email,
      phone: this.phone,
      emailEnabled: this.emailEnabled,
      smsEnabled: this.smsEnabled,
    };
  }
}
```

This class knows about contacts and preferences, and nothing about reward points or account status. Its methods mutate related data together; when adding `push`, the team will examine the rules of `CommunicationSettings` itself. Avoid exposing public setters for individual fields, which could let callers bypass the constraint that removing a contact disables the channel.

`snapshot()` returns a new object containing only primitives or `null`, so callers cannot directly mutate internal state by modifying the snapshot. If snapshots later contain arrays, nested objects, or `Date`s, review copying/reference exposure; `Readonly` only protects at the TypeScript type level.

### 4.2. The Old Class Keeps the API and Delegates

```ts
class CustomerAccountAfter {
  private status: AccountStatus = "active";
  private points = 0;
  private readonly communication: CommunicationSettings;

  constructor(
    readonly id: string,
    email: string | null,
    phone: string | null
  ) {
    this.communication = new CommunicationSettings(email, phone);
  }

  getStatus(): AccountStatus {
    return this.status;
  }

  getPoints(): number {
    return this.points;
  }

  getCommunicationSnapshot(): CommunicationSnapshot {
    return this.communication.snapshot();
  }

  addPoints(amount: number): void {
    this.requireActive();
    if (
      !Number.isSafeInteger(amount) ||
      amount <= 0 ||
      !Number.isSafeInteger(this.points + amount)
    ) {
      throw new Error("INVALID_POINTS");
    }
    this.points += amount;
  }

  changeEmail(nextEmail: string | null): void {
    this.requireActive();
    this.communication.changeEmail(nextEmail);
  }

  changePhone(nextPhone: string | null): void {
    this.requireActive();
    this.communication.changePhone(nextPhone);
  }

  setChannelEnabled(
    channel: NotificationChannel,
    enabled: boolean
  ): void {
    this.requireActive();
    this.communication.setChannelEnabled(channel, enabled);
  }

  canNotify(channel: NotificationChannel): boolean {
    return (
      this.status === "active" &&
      this.communication.canNotify(channel)
    );
  }

  suspend(): void {
    this.status = "suspended";
  }

  private requireActive(): void {
    if (this.status !== "active") {
      throw new Error("ACCOUNT_SUSPENDED");
    }
  }
}
```

`addPoints`, `suspend`, `getPoints`, and `getStatus` remain on the old class. Contact methods have been slimmed down to delegating calls, while `CustomerAccountAfter` still enforces the status-based policy. There is no need to create an "AccountManager" class just to forward every call: here `CustomerAccountAfter` holds a real coordination rule.

### 4.3. Reading a Call Flow After Splitting

When the UI requests enabling email notifications:

```mermaid
sequenceDiagram
    participant UI as Caller
    participant A as CustomerAccountAfter
    participant C as CommunicationSettings
    UI->>A: setChannelEnabled("email", true)
    A->>A: requireActive()
    alt account is suspended
        A-->>UI: throw ACCOUNT_SUSPENDED
    else account is active
        A->>C: setChannelEnabled("email", true)
        C->>C: check email exists
        alt missing email
            C-->>A: throw EMAIL_REQUIRED
            A-->>UI: throw EMAIL_REQUIRED
        else has email
            C->>C: emailEnabled = true
            C-->>A: void
            A-->>UI: void
        end
    end
```

Assuming no email exists, both before and after versions throw `EMAIL_REQUIRED` and **do not enable the channel**. If the account is suspended, `ACCOUNT_SUSPENDED` is thrown before checking the email. This ordering is also part of the behavior that may need to be preserved when refactoring legacy code.

For `canNotify("email")`, the old class checks account status and only asks the child object when `active`. The child object only evaluates channel settings. That separates **account-level policy** from **communication-settings invariants** without creating circular references.

## 5. Verifying Before/After Contracts with the Same Test Suite

Refactoring preserves behavior only when both **outputs** and **state-transition paths** are preserved. Calling `setChannelEnabled` may throw; `changeEmail(null)` must disable email; `suspend()` stops delivery without erasing preferences. Comparing only `void` return values easily misses differences.

For legacy code lacking tests, write characterization tests before splitting. Below is a Vitest example. It assumes the types, `CustomerAccountBefore`, and `CustomerAccountAfter` from earlier sections are declared in the same test module or properly imported.

```ts
import { describe, expect, it } from "vitest";

for (const Account of [CustomerAccountBefore, CustomerAccountAfter]) {
  describe(Account.name, () => {
    it("enables email and keeps normalized contact values", () => {
      const account = new Account("cust-1", "  a@example.com  ", null);
      account.setChannelEnabled("email", true);

      expect(account.canNotify("email")).toBe(true);
      expect(account.canNotify("sms")).toBe(false);
      expect(account.getCommunicationSnapshot()).toEqual({
        email: "a@example.com",
        phone: null,
        emailEnabled: true,
        smsEnabled: false,
      });
    });

    it("does not enable SMS when phone is missing", () => {
      const account = new Account("cust-2", null, null);
      expect(() => account.setChannelEnabled("sms", true))
        .toThrow("PHONE_REQUIRED");
      expect(account.getCommunicationSnapshot().smsEnabled).toBe(false);

      account.changePhone(" 0901234567 ");
      account.setChannelEnabled("sms", true);
      expect(account.canNotify("sms")).toBe(true);
      expect(account.getCommunicationSnapshot().phone).toBe("0901234567");
    });

    it("clearing email also disables the email channel", () => {
      const account = new Account("cust-3", "a@example.com", null);
      account.setChannelEnabled("email", true);
      account.changeEmail(null);

      expect(account.canNotify("email")).toBe(false);
      expect(account.getCommunicationSnapshot()).toMatchObject({
        email: null,
        emailEnabled: false,
      });
    });

    it("invalid contact input does not lose existing data", () => {
      const account = new Account("cust-4", "a@example.com", null);
      expect(() => account.changeEmail("   ")).toThrow("EMPTY_CONTACT");
      expect(account.getCommunicationSnapshot().email)
        .toBe("a@example.com");
    });

    it("suspension blocks edits and sending while keeping preferences", () => {
      const account = new Account("cust-5", "a@example.com", null);
      account.setChannelEnabled("email", true);
      account.addPoints(7);
      account.suspend();

      expect(account.getStatus()).toBe("suspended");
      expect(account.getPoints()).toBe(7);
      expect(account.canNotify("email")).toBe(false);
      expect(account.getCommunicationSnapshot().emailEnabled).toBe(true);
      expect(() => account.changeEmail("new@example.com"))
        .toThrow("ACCOUNT_SUSPENDED");
      expect(() => account.setChannelEnabled("email", false))
        .toThrow("ACCOUNT_SUSPENDED");
      expect(() => account.addPoints(1)).toThrow("ACCOUNT_SUSPENDED");
    });

    it("rejects invalid points or exceeding safe integer range", () => {
      const account = new Account("cust-6", null, null);
      expect(() => account.addPoints(0)).toThrow("INVALID_POINTS");
      account.addPoints(Number.MAX_SAFE_INTEGER);
      expect(() => account.addPoints(1)).toThrow("INVALID_POINTS");
      expect(account.getPoints()).toBe(Number.MAX_SAFE_INTEGER);
    });

    it("snapshot does not allow mutating internal state", () => {
      const account = new Account("cust-7", "a@example.com", null);
      const snapshot = account.getCommunicationSnapshot();
      (snapshot as { email: string | null }).email = "other@example.com";

      expect(account.getCommunicationSnapshot().email)
        .toBe("a@example.com");
    });
  });
}
```

The test suite above asserts identical expectations for both code organizations. It tests representative scenarios: present/missing contact methods, changing contacts, errors before updating, edit permissions when suspended, and reward point state. For real existing classes, add cases covering public APIs, serialization/deserialization, asynchronous tasks, and affected callers.

**Verification limitations:** This suite does not prove equivalence across arbitrary JavaScript values or all integration scenarios. These tests do not check permissions, concurrent requests, and legacy data. Those are boundaries to evaluate when deploying in a real system; do not expand functionality when the goal is solely Extract Class.

### Comparing Across Three Axes

| Axis | Before | After | How to verify |
| --- | --- | --- | --- |
| **Responsibility** | `CustomerAccountBefore` holds points, account, and communication rules | `CommunicationSettings` holds contact/channel rules; `CustomerAccountAfter` orchestrates status and points | Inspect which field and method groups tend to change together |
| **Dependencies** | All callers depend on one class holding many details | Callers still use `CustomerAccountAfter`; it calls `CommunicationSettings` one-way | Check dependency graph, public API, and import sites |
| **State** | Email, phone, flags, and account status together in one class | Communication data lives in child object; account holds status | Test snapshots, invariants, and mutability |
| **Behavior** | Suspension blocks edits and notifications, preserves flags | Unchanged | Run the same characterization tests |
| **Errors** | `ACCOUNT_SUSPENDED`, `EMAIL_REQUIRED`, `PHONE_REQUIRED`, `EMPTY_CONTACT` | Unchanged for valid-contract inputs | Test negative paths and check ordering |

## 6. Six Key Design Decisions When Splitting a Class

### 6.1. Who Owns the Data?

In the approach above, `CommunicationSettings` is the **single source of truth** for email, phone, and both flags. `CustomerAccountAfter` does not keep a duplicate `emailEnabled` copy for "fast access." If the same flag is stored in both classes, every operation must synchronize two data sources. Failing to update one place creates inconsistent state, easily leading to Shotgun Surgery when adding channels.

Boundaries are determined by **data-protection rules**: because clearing an email entails disabling the email channel, those two parts belong close together. Conversely, `status` is owned by the account because it affects not only communication but also reward points, login eligibility, or other account use cases.

### 6.2. What Dependency Direction Makes Sense?

`CustomerAccountAfter` calls `CommunicationSettings`; the child object does not call back to `account.getStatus()`. If two classes constantly need each other's internal data, that may signal poorly drawn boundaries or misplaced coordination rules.

A design with bidirectional references `account.communication.account` can complicate object lifecycles, testing, serialization, and call-order control. Bidirectional references are not always wrong, but they require a concrete reason. In this example, enforcing status checks in the old class is simpler.

### 6.3. Should Callers Call the New Class Directly?

The example API **does not expose** the `CommunicationSettings` object publicly. Consequently, callers cannot invoke `settings.setChannelEnabled()` to bypass `requireActive`. In exchange, the old class keeps a few short delegating methods; these methods exist to enforce account-level conditions and preserve the old contract.

If a use case is completely independent of the account and permitted to modify communication outside the account boundary, a separate service or aggregate may be needed. That goes beyond internal Extract Class: permissions, business constraints, transactions, and persistence contracts must be reconsidered.

### 6.4. What Is the Lifecycle of the New Class?

Here each `CustomerAccountAfter` creates exactly one `CommunicationSettings`. The child object lives with the account. Do not use a singleton or share one instance across multiple customers, as this is **per-customer data**. When restoring from the DB, reconstruct the right settings per account, including enabled/disabled flags.

If the extracted part contains only **stateless rules** (e.g., `LoyaltyPointsPolicy.calculateBonus()`), the main object can use a shared policy. The 1–1 composition in this example is not a mandatory pattern for every Extract Class.

### 6.5. Which Rules Stay in the Orchestrating Class, Which Move to the New Class?

Ask "Whose data does this rule need to know?":

- "Cannot enable SMS without a phone number" needs data owned by `CommunicationSettings`, so it belongs there.
- "Suspended accounts cannot change settings" needs `status` owned by `CustomerAccountAfter`, so the account checks before delegating.
- "Should an email actually be sent right now?" needs both, so `CustomerAccountAfter.canNotify` coordinates both conditions.

If future requirements depend on consent history, legal priorities, timezones, and campaigns, assess whether to create a dedicated policy. Do not pile every new rule onto whatever class happens to be handy.

### 6.6. Who Handles Persistence and External Integrations?

In the example, both classes are in-memory models. Neither directly calls a database, SMS gateway, or email provider. An application service can load the account, invoke business actions, and persist state via a repository.

If the system currently stores email, phone, and flags in one flat record, Extract Class **does not require changing the schema immediately**. An adapter/repository can map from the flat record into `CustomerAccountAfter` and `CommunicationSettings`; schema changes are a separate decision. Do not add persistence into `CommunicationSettings` merely because fields moved to a new class.

## 7. Other Collaboration Patterns: When Not to Use Composition

**Extract Class does not mean every case becomes a composition relationship.** Choose the form based on responsibility, ownership, and lifecycle:

| Situation | Possible relationship | Questions to decide |
| --- | --- | --- |
| Contact info is an intrinsic part of one account | **Composition**: account owns communication | Can instances be shared? Who controls edits and creation/destruction? |
| Calculating bonuses via a shared policy table without per-account data | **Dependency on policy/service**: account or application service calls policy | Are rules shared, independently swappable, and stateless? |
| New object must be queried and updated independently by other workflows | **Association or separate aggregate** | Does it have independent identity, transactions, permissions, and lifecycle? |
| Changing settings requires calling email/SMS gateways or sync integrations | **Application service/adapter orchestration** | Should I/O and retries live in the business class or orchestrating layer? |
| Merely bundling a few fields passed between functions without mutation rules | **Value object/DTO** | Does the data need behavior, or does an immutable value suffice? |

A common mistake is using **inheritance** to split a Large Class: making `CustomerAccount extends CommunicationSettings`. The relationship "an account **is a type of** communication settings" makes no conceptual sense. In this case, composition expresses "an account **has** communication settings" much better. Only choose inheritance when a valid substitutable (is-a) contractual relationship exists and the hierarchy provides value.

### Ways Class Splitting Easily Fails

**1. Moving data while leaving rules in the old class.** For example, moving `emailEnabled` to `CommunicationSettings` while `CustomerAccountAfter` still reads the email and flag to decide toggling. The new class becomes little more than a bag of getters/setters; invariant knowledge remains in the old class, increasing call hops without solving the problem.

**2. Keeping the same state in two places.** Both account and communication hold `phone`; when a user changes numbers, only one class updates. This creates "two sources of truth" and can send notifications to the wrong destination.

**3. Two classes calling each other in circles.** `CommunicationSettings` needs `account.isActive()`, while account calls `settings.setChannelEnabled()`. A simple coordination rule gets split across two classes, becoming hard to test and obscuring error ordering. In the example, the account enforces the status condition before delegating the sub-responsibility.

**4. Letting callers bypass the facade.** If `account.getCommunicationSettings()` returns the internal object with mutating methods, callers can directly enable SMS while the account is suspended. Splitting the class broke the status-guarding rule of the old class.

**5. Getting swept up in line counts.** Extracting a 20-line method from a 400-line class may not resolve reasons to change if the remainder still needs to understand all rules. Conversely, a 300-line class focused on managing one large invariant can still have good cohesion.

**6. Changing both policy and integration in the same edit.** Switching from synchronous notifications to async events, altering DB schemas, and extracting `CommunicationSettings` simultaneously makes it very hard to tell refactoring bugs apart from behavioral changes. Split into independently verifiable steps whenever possible.

## 8. Safe Migration Workflow in a Running System

Here is a suggested sequence for an Extract Class with many callers:

1. **Bound the old behavior.** Document public methods, errors, invariants, state after failed operations, persisted data, and all call paths. For untested code, write characterization tests for representative cases first.
2. **Group by reasons to change.** Mark fields and methods directly related to communication, identifying where `status` must be known. Check real historical changes to confirm this is a meaningful responsibility group.
3. **Sketch ownership and call diagram.** Choose one owner per field, lifecycle for the new object, APIs to preserve, dependency direction, and where intersecting conditions are checked.
4. **Create the new class internally.** Move data and data-protecting behavior incrementally to `CommunicationSettings`. Keep errors, conditions, check ordering, defaults, and normalization identical.
5. **Turn old methods into delegation points.** Replace `changeEmail`, `changePhone`, and `setChannelEnabled` with calls to the new class while keeping `requireActive` on the account. For `canNotify`, the account still combines the `status` check.
6. **Remove replaced state and code paths.** Leave no duplicate flag copies on the account or dead helpers without callers. Check imports and all read/write paths; avoid dual ownership of data.
7. **Run verification within change scope.** Run unit tests and permissible integration tests; compare snapshots and error behavior. Verify serialization, repository mapping, logs/events, and affected callers; do not claim full-system equivalence from a handful of unit tests.
8. **Evaluate improvement.** Count edit locations when adding a channel, see which modules must know contact details, check test cost, dependency complexity, and review outcomes. If circular dependencies or back-and-forth data passing appear, revisit boundaries.

Example of **mapping from a flat record** (illustrative description, not part of the implementation above):

```text
Stored record:
  customer_id
  status
  points
  email
  phone
  email_enabled
  sms_enabled

Repository mapper:
  Record -> CustomerAccountAfter
          -> CommunicationSettings (internal component)

When saving:
  CustomerAccountAfter -> appropriate snapshot
                       -> current flat record
```

The three-parameter constructor in the example defaults both flags to `false`. Therefore, you **cannot** reuse that constructor as-is to rehydrate an account from the database that already has `emailEnabled = true`: doing so would alter behavior. A real system needs an internal rehydration/factory mechanism that validates historical data, or maps state via a dedicated constructor/method. Also be careful when restoring a `suspended` account: do not call public methods requiring `active` to reassemble old data. Designing the rehydration lifecycle is part of the persistence contract and must have its own tests.

If historical data contains invalid state (e.g., `smsEnabled=true` while `phone=null`), do not silently fix it during Extract Class. Confirm the policy with the business owner: one-time data remediation, rejecting on load, or a temporary compatibility mechanism; then write tests for that decision.

### Distinguishing Code Structure from Transactions

In the example, `changeEmail(null)` simultaneously clears the email and disables the email flag in memory. If an account is read/written concurrently by multiple requests, adding a new class **does not** automatically solve lost updates, locking, or commit timing. If `canNotify` is called right before another request suspends the account, re-checking at send time or an appropriate business consistency workflow may be required. These issues belong to transactions, application services, and external integrations, and cannot be solved simply by increasing class counts.

## 9. Evaluating with Evidence Instead of Class Metrics

Some metrics can help guide investigation:

| Signal | Sensible interpretation | Limitations |
| --- | --- | --- |
| Rapidly growing field/method count | Multiple responsibility groups may be emerging | No line/method threshold fits all projects |
| Commit history often edits both points and communication | May indicate coupling between responsibilities or shared product requests | Must read commit context; do not infer solely from files |
| Recurring bugs from missing email/SMS checks across places | Notable evidence of scattered rules | Verify root cause before concluding |
| LCOM/cohesion shows methods sharing few fields | Suggests method groups that could be separated | Metrics do not understand business semantics or orchestration |
| Many places import `CommunicationSettings` after splitting | Dependency scope may have widened unintentionally | If child object has a valid independent API, this is not necessarily wrong |
| Adding a new channel touches many different classes | Possible Shotgun Surgery or poorly split responsibilities | A valid multi-layer use case still edits multiple places |

A **successful refactoring** is not defined as reducing `CustomerAccount` line count the most. More valuable signals are that channel policies are modified/tested within a clear scope, invariants are no longer duplicated, classes have no circular dependencies, and changes have predictable impact.

## 10. Design and Discussion Exercises

**Scenario A — New channel.** Product adds in-app notifications (`push`) and requires validating a device token before enabling. Where do you place the token field and channel-enabling rules? How should `CustomerAccountAfter` change?

Hint: the token and channel-internal rules belong to the communication cluster; the account still keeps `status`-based blocking and orchestration APIs. Check whether adding the channel requires changing public contracts, storage, and external notification testing. Do not automatically create a subclass per channel if there are only a few branches and extensibility offers no benefit yet.

**Scenario B — Calling the new class directly.** A developer wants to expose `account.communication` publicly so controllers can call `setChannelEnabled` without going through the account. What could go wrong?

Hint: controllers could bypass `requireActive`, breaking suspension policy. If a direct API is desired, redesign ownership and condition-enforcement mechanisms rather than merely exposing the field.

**Scenario C — Upgrading the data model.** After splitting the class, the persisted record stays flat. The mapper author instantiates `CustomerAccountAfter` using only `id`, `email`, and `phone`, ignoring old flags. What happens to accounts that previously had email enabled?

Hint: flags get reset to `false`. This is a severe behavioral regression even though unit tests for new accounts may pass. State must be rehydrated properly and tested against historical records.

**Scenario D — Two teams changing at once.** Marketing wants "suspended accounts still receive mandatory legal emails." Should `CommunicationSettings.canNotify` or `CustomerAccountAfter.canNotify` be modified?

Hint: this is a policy change combining **notification type** and **account status**. Clarify the difference between marketing and mandatory notifications before editing. A separate policy or use-case parameter in the orchestrating layer may be needed; do not make `CommunicationSettings` silently understand all legal rules or drop the suspension check for all notification types.

**Scenario E — No split needed.** An `OrderTotal` class has 15 small methods handling rounding and currency invariants together, has no I/O, and always changes together. Is it a Large Class?

Hint: you cannot decide by method count. If a unified responsibility is well protected and splitting would force back-and-forth data passing, there is not yet strong enough evidence to refactor.

## 11. Collaboration Review Checklist

- Do moved fields have **a single owner** protected by appropriate behaviors?
- Are rules requiring state from **both classes** placed in one easy-to-find orchestration spot?
- Is the call direction clear, without introducing back-references or circular dependencies?
- Is the new class's lifecycle composition, shared service, or independent object? Does that choice fit data semantics?
- Are callers still using legacy APIs that must be preserved? Can anyone bypass checks by grabbing a mutable object directly?
- Have error behavior, check ordering, return values, and post-failure state been cross-checked by tests?
- Have persistence, mappers, migrations, and concurrent updates been examined at the proper scope?
- Does splitting the class reduce reasons to edit the same spot, reduce test costs, and isolate domain knowledge?

**Point to remember:** After splitting a Large Class, do not just check "we have a new class now." Read the **collaboration relationship**: what role does the old class retain, what data and rules does the new class own, in which direction do the two depend on each other, and who is responsible for conditions involving both. Only when the answers are clear, tests protect behavior, and the new structure reduces editing burden based on real evidence does Extract Class deliver maintainability value.
