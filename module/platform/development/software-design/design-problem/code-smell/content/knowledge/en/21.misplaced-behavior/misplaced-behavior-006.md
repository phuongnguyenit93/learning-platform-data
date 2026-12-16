# Preserving Encapsulation and Limiting New Dependencies During a Move

A method inside **CheckoutService** fetches gift card (**GiftCard**) data, checks its status, compares its balance, deducts funds itself, and writes a new record. This method reads more fields belonging to GiftCard than data owned by CheckoutService. A reviewer suggests **Move Method**: move the balance deduction onto GiftCard so the object protects its own invariants.

That can be the right refactoring. However, if you move **the entire method** into GiftCard—including database calls, authorization checks, event publishing, and sending emails—GiftCard becomes coupled to repositories, notification SDKs, infrastructure, or out-of-scope policies. The class gains behavior while **encapsulation may worsen, dependency directions become tangled, and testability drops**.

This lesson belongs to the **Misplaced Behavior** chapter of the Code Smell module. The focus is **preserving encapsulation and limiting new dependencies while relocating behavior**: how to isolate the exact slice to move, avoid indiscriminately widening data interfaces, prevent circular dependencies, keep I/O out of domain classes, and verify changes using tests, history, and dependency diagrams. We use a TypeScript running example and then apply the same criteria to pricing, notifications, and presentation.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize **Misplaced Behavior** through where a method reads data, invariant ownership, reasons to change, and its relationship to **Feature Envy**.
2. Distinguish **intrinsic data behavior** from **use-case orchestration**, **context-dependent policies**, **mapping**, and **I/O**.
3. Apply Move Method / Extract Function while **keeping state private**, preserving invariants, and avoiding exposing setters or mutable objects.
4. Evaluate **new dependencies**, especially when moving behavior across domain–application–infrastructure boundaries.
5. Choose the right solution: a method on the object, a pure function in the domain module, a separate policy, a parameter object, or leaving the method where it is.
6. Test behavior, errors, balances, before–after states, concurrent updates, and compatibility before concluding a refactoring is safe.

## 1. "Misplaced" Is Defined by Responsibility, Not Syntactic Location

A method is a **Misplaced Behavior** candidate when it decides matters **belonging to another concept's responsibility**, making it hard to evolve or guard that concept's rules. A common symptom is **Feature Envy**: a method reads many fields of another object and uses them to execute logic.

For example, CheckoutService knows internally:

- GiftCard may only be used in **ACTIVE** status.
- Redemption amount must be a **positive integer**.
- Redemption amount cannot exceed **remainingVnd**.
- GiftCard version must increment when balance changes.

If those rules are also duplicated in admin screens and order-processing jobs, a card-policy change may require editing multiple places. **GiftCard's intrinsic rules lack one clear owner.**

Yet you must not mechanically conclude "a method reading many fields of X must move into X." A **serializer** reading fields to build JSON, a **presenter** reading data to render UI, or an **application service** coordinating multiple objects can legitimately live outside the data object.

### 1.1. Four Kinds of Behavior to Distinguish

| Behavior Type | Example | Potentially Suitable Owner |
| --- | --- | --- |
| **Intrinsic invariant / transformation** | Deducting GiftCard balance while forbidding negatives. | GiftCard or GiftCard's domain module. |
| **Use-case orchestration** | Loading card, checking permissions, deducting balance, saving data, returning result. | Application service / use case. |
| **Cross-concept policy** | Deciding which orders accept a GiftCard based on campaign and risk. | Domain policy/service with appropriate inputs or dependencies. |
| **Integration / presentation** | Mapping DB rows, calling payment SDK, serializing JSON, building emails. | Repository / adapter / presenter / application boundary. |

One method may **mix multiple kinds**. In that case, the answer is rarely "Move the whole method"; usually you **Extract the intrinsic part** first and move only that part to its rightful owner.

### 1.2. Diagnostic Questions Before Moving

1. **Who owns the data and invariants?** If data is mutated wrongly, which component must be able to block it?
2. **Who holds the reason to change?** Does the rule belong to the product, payment processor, API protocol, or external configuration?
3. **Which dependencies does the method need?** Only object values, or also repositories, clocks, user identity, network, and loggers?
4. **Is the target at the same abstraction layer?** Would domain behavior pull a database SDK into domain?
5. **Does moving expose private state?** Would you have to add setters, public arrays, or mutable references so existing code compiles?
6. **Is there evidence of maintainability gain?** Do rule duplication, regression bugs, edit sites, or test difficulty actually improve?

**Core principle:** move the slice sharing **responsibility and reason to change**, not the entire block simply because it invokes many getters.

## 2. What Does Encapsulation Actually Protect?

**Encapsulation** is not just slapping on the **`private`** keyword. It means other components **cannot arbitrarily mutate state in ways that violate invariants**, nor do they need to understand internal representations to work correctly.

A class is better encapsulated when:

- Important state changes only through **meaningful semantic operations**, not generic setters.
- Pre- and post-conditions are enforced in **one authoritative place**.
- The public API provides **what callers need to know**, without exposing the entire data graph for callers to decide externally.
- Every allowed transition preserves confirmed invariants.
- Changeable internals—storage layout, internal caches, or algorithms—do not force callers to change.

### 2.1. Getters Are Not Inherently Harmful; Arbitrary Mutation Is

~~~typescript
type GiftCardRecord = {
  cardId: string;
  status: "ACTIVE" | "BLOCKED";
  remainingVnd: number;
  version: number;
};

function redeemByMutatingRecord(
  record: GiftCardRecord,
  amountVnd: number
): void {
  record.remainingVnd -= amountVnd;
  record.version += 1;
}
~~~

This snippet fails to guard redemption amount, card status, non-negative balance, or safe versions. Any caller holding a mutable reference to `record` can set **`remainingVnd = -1000`**.

Conversely, a **`getRemainingVnd()`** or read-only snapshot for display is completely reasonable. Reading data for UI does not grant authority to decide whether balance can be deducted. Distinguish **observation rights** from **mutation rights**.

### 2.2. Move Method Trap: Adding Setters So Old Code Keeps Working

~~~typescript
// Never turn invariant protection into a public setter.
class GiftCardWithUnsafeSetter {
  constructor(public remainingVnd: number) {}

  setRemainingVnd(value: number): void {
    this.remainingVnd = value;
  }
}
~~~

If validation moves from CheckoutService to another helper while **`setRemainingVnd(-1000)`** remains valid, the behavior has "relocated" by file while **rules remain bypassable**.

A meaningful method like **`redeem(amountVnd)`** must enforce business conditions and produce valid state. Do not publish generic setters for the balance property.

## 3. Running Case: Gift Card Redemption Rules

Example assumptions:

- **GiftCard** has identifier **`cardId`**, status **`ACTIVE`** or **`BLOCKED`**, balance **`remainingVnd`**, and **`version`**.
- **`remainingVnd`** is a non-negative safe integer in VND.
- Only **`ACTIVE`** cards can be redeemed.
- **`amountVnd`** must be a safe integer greater than 0, not exceeding the current balance.
- A successful redemption reduces balance and increments version by one.
- If conditions fail, the operation throws an error and **produces no new state**.
- User authorization, campaign checks, database persistence, and sending receipts belong to **other** responsibilities.

These rules are **learning assumptions**, not a specification for a production gift card product. The example intentionally uses integer VND to highlight invariants; multi-currency systems need Money types and dedicated rounding rules.

### 3.1. A Service Doing Too Much

In the before version, CheckoutService both orchestrates and knows how to update balances:

~~~typescript
type GiftCardStatus = "ACTIVE" | "BLOCKED";

type GiftCardSnapshot = Readonly<{
  cardId: string;
  status: GiftCardStatus;
  remainingVnd: number;
  version: number;
}>;

class CheckoutServiceBefore {
  redeemCardState(
    current: GiftCardSnapshot,
    amountVnd: number
  ): GiftCardSnapshot {
    if (!Number.isSafeInteger(amountVnd) ||
        amountVnd <= 0) {
      throw new RangeError("INVALID_REDEMPTION_AMOUNT");
    }

    if (current.status !== "ACTIVE") {
      throw new Error("GIFT_CARD_INACTIVE");
    }

    if (current.remainingVnd < amountVnd) {
      throw new Error("INSUFFICIENT_GIFT_CARD_BALANCE");
    }

    const nextVersion = current.version + 1;
    if (!Number.isSafeInteger(nextVersion)) {
      throw new RangeError("GIFT_CARD_VERSION_OVERFLOW");
    }

    return {
      ...current,
      remainingVnd: current.remainingVnd - amountVnd,
      version: nextVersion
    };
  }
}
~~~

This method performs a pure calculation and **does not directly mutate** `current`, yet it sits inside a checkout class enforcing a **GiftCard-specific invariant**. Other redemption paths outside checkout (customer support flows or partner orders) may end up duplicating these rules.

The reason to fix this **is not** that the service contains an **`if`** statement. The signal is that **the owner of balance-deduction behavior mismatches the owner of the data and invariants**.

### 3.2. Before–After Condition Table

| Scenario | Illustrative Contract Outcome | Balance / Version Changed? |
| --- | --- | --- |
| `amountVnd` is 0, negative, fractional, or NaN | RangeError: **INVALID_REDEMPTION_AMOUNT** | No |
| `BLOCKED` card with valid amount | Error: **GIFT_CARD_INACTIVE** | No |
| `ACTIVE` but amount exceeds `remainingVnd` | Error: **INSUFFICIENT_GIFT_CARD_BALANCE** | No |
| `ACTIVE`, balance 50,000, redeem 12,000, version 3 | New balance **38,000**, version **4** | Yes, on new state |
| `ACTIVE`, redeem exact balance | New balance **0**, version incremented by 1 | Yes |
| Version already at `Number.MAX_SAFE_INTEGER` | RangeError: **GIFT_CARD_VERSION_OVERFLOW** | No |

In a behavior-preserving refactoring, these results act as a **safety net**, including confirmed error precedence: invalid amounts are rejected before checking card status. If the previous system handled error order differently, document any change explicitly rather than dismissing it as trivial when part of a public contract.

## 4. Do Not Move the Whole Use Case: Extract the Intrinsic Slice First

Imagine a real CheckoutService also performs:

~~~text
1. Authorize that the caller may use the card.
2. Load GiftCard from repository.
3. Validate redemption amount and deduct balance.
4. Persist change with concurrency control.
5. Record audit log / create event.
6. Send notification or receipt.
~~~

Only **step 3** is clearly intrinsic behavior tied directly to GiftCard's balance and status. The remaining steps should not move wholesale into the `GiftCard` class.

When a service method mixes these steps, proceed in order:

1. **Extract Function/Method** for the pure balance transformation.
2. Move that transformation into **GiftCard** or a clearly owned domain module.
3. Keep the use case in the application layer to coordinate auth, repository, and side effects.
4. Protect durable writes and concurrency conditions in the repository/transaction layer.

This differs from cutting and pasting an entire method into another file. It clarifies **what shares a reason to change with data** versus **what changes with integration workflows**.

## 5. After Refactoring: GiftCard Guards Balance Transitions Itself

We use an immutable domain object: **`redeem(amountVnd)`** returns a new `GiftCard` without mutating the input instance. Choosing immutability illustrates preserving before–after snapshots cleanly; real systems can also use mutable objects with private fields and invariant-guarding methods when appropriate.

### 5.1. Types and State-Creation Boundaries

~~~typescript
class GiftCard {
  private constructor(
    private readonly data: GiftCardSnapshot
  ) {}

  static fromSnapshot(
    snapshot: GiftCardSnapshot
  ): GiftCard {
    if (
      typeof snapshot.cardId !== "string" ||
      snapshot.cardId.trim() === ""
    ) {
      throw new Error("INVALID_GIFT_CARD_ID");
    }

    if (
      snapshot.status !== "ACTIVE" &&
      snapshot.status !== "BLOCKED"
    ) {
      throw new Error("INVALID_GIFT_CARD_STATUS");
    }

    if (
      !Number.isSafeInteger(snapshot.remainingVnd) ||
      snapshot.remainingVnd < 0
    ) {
      throw new RangeError("INVALID_GIFT_CARD_BALANCE");
    }

    if (
      !Number.isSafeInteger(snapshot.version) ||
      snapshot.version < 0
    ) {
      throw new RangeError("INVALID_GIFT_CARD_VERSION");
    }

    // Copy to avoid retaining mutable references from caller.
    return new GiftCard(
      Object.freeze({ ...snapshot })
    );
  }

  get cardId(): string {
    return this.data.cardId;
  }

  get remainingVnd(): number {
    return this.data.remainingVnd;
  }

  get version(): number {
    return this.data.version;
  }

  redeem(amountVnd: number): GiftCard {
    if (
      !Number.isSafeInteger(amountVnd) ||
      amountVnd <= 0
    ) {
      throw new RangeError("INVALID_REDEMPTION_AMOUNT");
    }

    if (this.data.status !== "ACTIVE") {
      throw new Error("GIFT_CARD_INACTIVE");
    }

    if (this.data.remainingVnd < amountVnd) {
      throw new Error("INSUFFICIENT_GIFT_CARD_BALANCE");
    }

    const nextVersion = this.data.version + 1;
    if (!Number.isSafeInteger(nextVersion)) {
      throw new RangeError("GIFT_CARD_VERSION_OVERFLOW");
    }

    return GiftCard.fromSnapshot({
      cardId: this.data.cardId,
      status: this.data.status,
      remainingVnd: this.data.remainingVnd - amountVnd,
      version: nextVersion
    });
  }

  toSnapshot(): GiftCardSnapshot {
    return Object.freeze({ ...this.data });
  }
}
~~~

**How is encapsulation preserved?**

- The constructor is **`private`** in TypeScript, so type-checked callers cannot instantiate `GiftCard` directly bypassing validation.
- **`fromSnapshot`** centralizes state validation when reconstructing an object from well-shaped data.
- Data is **copied and frozen**; the example holds only primitive fields, avoiding nested arrays or objects prone to hidden mutation.
- Only **`redeem`** reduces balance; there is no **`setRemainingVnd`** or public mutable record.
- **`toSnapshot`** exports a **copy** for persistence or presentation without exposing internal object references.
- **`redeem`** knows nothing of databases, HTTP clients, transactions, caller identity, or email mechanisms.

**Limitations:** **`private`** and **`Readonly`** enforce checks at TypeScript compile time; runtime JavaScript or unsafe casts still require boundary validation. **`Object.freeze`** protects this object directly because all fields are primitives, yet it is not a deep freeze for arbitrary structures. When hydrating from **`unknown`**, use a structural parser before calling `fromSnapshot`.

### 5.2. Intention-Revealing API Instead of Field Manipulation

~~~typescript
const card = GiftCard.fromSnapshot({
  cardId: "GC-101",
  status: "ACTIVE",
  remainingVnd: 50_000,
  version: 3
});

const updated = card.redeem(12_000);

console.log(card.remainingVnd);    // 50000
console.log(card.version);         // 3
console.log(updated.remainingVnd); // 38000
console.log(updated.version);      // 4
~~~

Callers no longer remember "check ACTIVE, check positive amount, check sufficient balance, subtract funds, increment version." **GiftCard's intrinsic rules** live in one place.

Never replace this with an API like **`card.update({remainingVnd: 38000, version: 4})`** leaving callers to compute values themselves. That merely brings misplaced logic back outside under a different name.

## 6. Dependency Diagram: Move Behavior, Not Infrastructure

After extracting the intrinsic part, the desired structure:

~~~mermaid
flowchart TD
  API["API / Worker / UI adapter"] --> APP["RedeemGiftCard use case"]
  APP --> DOM["GiftCard domain"]
  APP --> REPO["GiftCardRepository port"]
  REPO -. "implemented by" .-> INFRA["Repository adapter / Database"]
  APP --> OUT["Outbox or notification mechanism"]
~~~

Arrows express **conceptual usage relationships**, not necessarily every import statement in a specific framework. Repository implementations are wired with appropriate dependency inversion so the domain layer **does not import** databases or SDKs.

### 6.1. Responsibility Assignment

| Component | Responsibility | Should Not Absorb |
| --- | --- | --- |
| **GiftCard** | Balance, status, redeem guards, object-level version. | DB connections, sending emails, HTTP auth, reading user session. |
| **Use case** | Contextual permission check, load object, invoke redeem, coordinate write, return result. | Duplicating balance subtraction formulas and internal guards. |
| **Repository port/adapter** | Query/save data, mapping, and committed consistency guarantees. | Deciding how much an ACTIVE card may deduct per domain rules. |
| **Outbox/Notifier** | Dispatch events or notifications under proper transactional guarantees. | Mutating GiftCard balance as a hidden side effect. |
| **API mapper/presenter** | Translate requests and responses per external contracts. | Directly assigning balance and bypassing redemption rules. |

**Sign of bad design:** after Move Method, `GiftCard` must import **`DatabaseClient`**, **`EmailSender`**, **`RequestContext`**, or a higher-level service to execute balance deduction. That means the moved method crossed responsibility boundaries.

### 6.2. Do Not Create Circular Dependencies to Avoid Updating Call Sites

A common misstep:

~~~text
CheckoutService → GiftCard → CheckoutService
~~~

If `GiftCard` calls back into `CheckoutService` to fetch inputs or send notifications, layering becomes circular. Initialization errors, isolated testing difficulties, or edits coupling both modules follow.

**Fix:** pass needed stable facts as method parameters, or keep infrastructure-dependent decisions in the external use case/policy. Never use dependency injection to mask a conceptual dependency cycle.

## 7. New Use Case: Keep Orchestration Outside GiftCard

A repository illustrating the persistence contract:

~~~typescript
interface GiftCardRepository {
  findById(
    cardId: string
  ): Promise<GiftCardSnapshot | null>;

  replaceIfVersion(
    cardId: string,
    expectedVersion: number,
    next: GiftCardSnapshot
  ): Promise<boolean>;
}
~~~

**`replaceIfVersion`** is assumed to be an **atomic compare-and-swap** operation in the data store: only one writer can replace the record at the expected version. The interface itself **does not guarantee** atomicity; the concrete adapter must enforce it via transactions, conditional updates, or equivalent mechanisms.

### 7.1. Application Invokes Domain Behavior Without Subtracting Balance Itself

~~~typescript
async function redeemGiftCard(
  repo: GiftCardRepository,
  cardId: string,
  amountVnd: number
): Promise<GiftCardSnapshot> {
  const loaded = await repo.findById(cardId);

  if (loaded === null) {
    throw new Error("GIFT_CARD_NOT_FOUND");
  }

  const card = GiftCard.fromSnapshot(loaded);
  const next = card.redeem(amountVnd);

  const saved = await repo.replaceIfVersion(
    card.cardId,
    card.version,
    next.toSnapshot()
  );

  if (!saved) {
    throw new Error("GIFT_CARD_WRITE_CONFLICT");
  }

  return next.toSnapshot();
}
~~~

The use case knows the **workflow**: load card, invoke the proper behavior, attempt versioned save, handle conflict, and return data. It never reads **`remainingVnd`** to subtract manually. Meanwhile, `GiftCard` knows nothing about whether the repository is SQL, NoSQL, or an external API.

**Distinguish two changes:**

1. **Moving redeem responsibility into GiftCard** can be a structural refactoring preserving input/balance rules.
2. **Adding versioned compare-and-set** is a write-consistency improvement. If old code overwrote unconditionally, this **changes conflict-handling behavior**; evaluate, test, and deploy it deliberately rather than calling both pure refactoring.

### 7.2. Authorization Does Not Automatically Become a GiftCard Method

If the rule "which customer may use which card" needs account ownership, security policies, campaigns, or external transaction state, the use case must verify it at an authoritative boundary.

Do not pass **`UserSession`** or **`HttpRequest`** into **`GiftCard.redeem`** just so the class "decides everything itself." You can pass a **verified authorization fact** or build a clearly named policy, checking the actual threat model and responsibilities before moving anything.

### 7.3. Side Effects Cannot Simply "Tag Along" with a Pure Method

After a successful save, the system may need to emit a **`GiftCardRedeemed`** event and send a receipt. Sending emails inside `GiftCard.redeem` causes:

- Balance-invariant tests must mock email.
- Network errors can occur between in-memory mutation and DB persistence.
- Domain becomes coupled to notification SDKs.
- Retry and transactional logic end up in the wrong place.

Better yet, the use case and infrastructure coordinate an **outbox/transaction** or reliable notification flow. Merely sending after a confirmed save does not prevent lost events if the process crashes between commit and send; reliable delivery requires durability and idempotency mechanisms.

## 8. "Preserving Encapsulation" Does Not Mean Hiding All Data

A domain object still needs to expose information to other parts of the system. The issue is **what is exposed and under what contract**.

### 8.1. Reading State Differs from Granting Mutation Rights

The getters **`cardId`**, **`remainingVnd`**, and **`version`** on `GiftCard` are meaningful observations. They do not allow callers to write negative numbers or bypass `redeem`.

Conversely, returning an internal mutable object and telling callers "please don't mutate it" makes encapsulation rely on caller discipline.

~~~typescript
// Avoid this pattern if state could be mutated by callers.
class UnsafeCardContainer {
  constructor(
    private readonly state: {
      remainingVnd: number;
    }
  ) {}

  getState() {
    return this.state; // Leaks internal reference.
  }
}
~~~

Callers can run **`getState().remainingVnd = -1`**. Even though **`state`** is marked private, the returned reference leaks write access outside.

### 8.2. Do Not Expose Getters Only for Callers to Rewrite Domain Decisions

A "cosmetically encapsulated" design:

~~~typescript
function redeemOutside(card: GiftCard, amountVnd: number): void {
  if (card.remainingVnd >= amountVnd) {
    // Still missing status check and persistence result.
  }
}
~~~

If multiple callers check **`remainingVnd`** manually to decide whether deduction is permitted, Feature Envy can reappear. **Observing for display** and **deciding in place of `redeem`** are two different things.

### 8.3. Snapshots Are Data Contracts, Not Licenses to Update

**`toSnapshot()`** serves persistence, mapping, or reporting. It returns a validated **copy**. Even if a caller somehow bypasses `Readonly`/freeze on the copy, the `GiftCard` owning the data remains untouched.

Still, do not expose **`toSnapshot`** everywhere if only one adapter needs it. Limit module exports or use focused mappers so other layers do not couple directly to persistence representations.

## 9. Limiting New Dependencies Using a Decision Table

Before moving a method, list what it currently uses and what it will need afterward.

| Behavior Dependency | Should It Enter GiftCard? | Explanation |
| --- | --- | --- |
| **`remainingVnd`**, **`status`**, **`version`** | Yes | Internal data needed to guard invariants. |
| **`amountVnd`** | Yes, as a parameter | Fact of the redeem action, no temporary field needed. |
| **User identity from HTTP session** | Usually no | Authorization belongs at application/security boundaries. |
| **`GiftCardRepository`** | No, not for balance transformation | Persistence is a use-case and adapter responsibility. |
| **`DatabaseClient`** | No | Domain should not depend on a storage technology. |
| **`EmailSender`** | No | Notifications are use-case or workflow side effects. |
| **`Clock` / `Date.now`** | Only if intrinsic time rules and clean input design exist | Prefer passing a validated timestamp over pulling a runtime clock into domain. |
| **`Pricing/CampaignPolicy`** | Depends on responsibility | If decision relies on policies outside GiftCard, keep as separate policy. |
| **Logger/metrics** | Usually at orchestration boundary | Avoid forcing domain to know observability infrastructure. |
| **Money / value object** | Possibly | Valid when protecting units, arithmetic, and domain invariants. |

Aiming to **limit new dependencies** does not mean a moved method may never take parameters. It means **never forcing a data-owning class to depend on higher layers or details with different change cycles**.

### 9.1. A Dependency-Direction Litmus Test

After refactoring, ask:

- Can `GiftCard` be imported and tested in an environment **without DB or network**?
- Does changing the email SDK force edits to `GiftCard`?
- Can a second redemption use case call **`redeem`** without instantiating `CheckoutService`?
- Is there an import cycle `domain → application → domain`?
- Did any private fields have to become public so legacy code keeps working?
- Are callers still manually checking `ACTIVE`/`remaining` across multiple files?

If the first few answers are **yes**, domain has pulled in unnecessary dependencies; if the latter show up, encapsulation may not have improved despite moving code.

## 10. Cases Where Behavior Should Not Move into the Read Object

### 10.1. Formatting Belongs to Presentation

~~~typescript
type CardSummary = Readonly<{
  cardId: string;
  remainingVnd: number;
}>;

function formatCardSummary(
  card: CardSummary,
  locale: string
): string {
  return new Intl.NumberFormat(locale).format(
    card.remainingVnd
  ) + " VND";
}
~~~

This function reads all fields of `CardSummary`, yet its purpose is **locale-aware formatting**. It should not automatically become a method on `GiftCard` if doing so couples domain to UI and i18n rules. **Reading many fields** does not imply misplaced behavior.

### 10.2. External Contract Mapping Belongs to Adapters

If a payment partner sends **`remaining_amount`** and **`card_state`**, an adapter reads multiple fields to produce a **`GiftCardSnapshot`**. Putting partner-specific JSON version mapping into domain leaks external protocols.

### 10.3. Decisions Relying on Multiple Data Sources

A rule "GiftCard is valid only during promotional campaigns at open branches" may need `CampaignPolicy`, `StoreSchedule`, and current time. Do not inject all those repositories/services into `GiftCard` just because the final output determines redemption.

A **domain policy** or **application service** can own the contextual decision and then call **`GiftCard.redeem`** to execute the intrinsic state change once conditions hold.

### 10.4. Behavior Belonging to a Relationship, Not a Single Object

Transferring funds between two wallets involves a **total-balance invariant**, two balances, and atomicity. Do not arbitrarily move the entire transfer logic into the **source wallet** just because the method reads more fields from it. Examine **aggregate boundaries**, transactions, and application responsibilities. Intrinsic balance operations belong on each wallet; coordinating between two wallets belongs to a consistent use case.

## 11. Alternative: Pure Functions in a Domain Module

Not every intrinsic behavior must be a class method. In a **functional core** architecture, a pure function can take a snapshot and return a new state inside the **GiftCard domain module**.

~~~typescript
function redeemGiftCardSnapshot(
  current: GiftCardSnapshot,
  amountVnd: number
): GiftCardSnapshot {
  // Validation remains centralized under the GiftCard.redeem contract.
  const card = GiftCard.fromSnapshot(current);
  return card.redeem(amountVnd).toSnapshot();
}
~~~

This is a **functional facade** reusing the class's rules rather than maintaining two independent formulas. A full functional design might omit classes altogether in favor of a factory and module-level domain functions; this example uses a class because it clearly illustrates data ownership and intention-revealing APIs.

Evaluate:

1. **Is there a single place enforcing invariants?**
2. **Do all valid state creation/modification paths pass through it?**
3. **Is the domain module independent of orchestration and infrastructure?**
4. **Is the code easy to test, read, and change?**

If the answers are positive, functional design is not Misplaced Behavior just because functions live outside a class. **Concept ownership matters more than dot syntax.**

## 12. Before–After Testing to Protect Behavior

When moving logic out of `CheckoutService`, tests must verify **GiftCard invariants**, **error rules**, **before–after snapshots**, and **orchestration contracts**. Do not merely assert that the new method was called.

### 12.1. Independent Expected-Results Table

| ID | Initial State | `amountVnd` | Expected Outcome |
| --- | --- | ---: | --- |
| A | ACTIVE, 50,000 VND, version 3 | 12,000 | 38,000 VND, version 4 |
| B | ACTIVE, 50,000 VND, version 3 | 50,000 | 0 VND, version 4 |
| C | ACTIVE, 50,000 VND | 0 | INVALID_REDEMPTION_AMOUNT |
| D | ACTIVE, 50,000 VND | 12.5 | INVALID_REDEMPTION_AMOUNT |
| E | BLOCKED, 50,000 VND | 12,000 | GIFT_CARD_INACTIVE |
| F | ACTIVE, 5,000 VND | 6,000 | INSUFFICIENT_GIFT_CARD_BALANCE |
| G | ACTIVE, 50,000 VND, version MAX_SAFE_INTEGER | 1 | GIFT_CARD_VERSION_OVERFLOW |

These values are computed from the **illustrative specification**, not generated by calling the new implementation. Cases A/B distinguish partial subtraction from draining exact balance; C/D/E/F/G guard preconditions and boundaries.

### 12.2. Testing Domain Methods and Immutability of Old Snapshots

~~~typescript
describe("GiftCard.redeem", () => {
  const initial: GiftCardSnapshot = {
    cardId: "GC-101",
    status: "ACTIVE",
    remainingVnd: 50_000,
    version: 3
  };

  it("returns a valid new snapshot without changing the old", () => {
    const card = GiftCard.fromSnapshot(initial);
    const updated = card.redeem(12_000);

    expect(card.remainingVnd).toBe(50_000);
    expect(card.version).toBe(3);
    expect(updated.remainingVnd).toBe(38_000);
    expect(updated.version).toBe(4);

    expect(initial.remainingVnd).toBe(50_000);
    expect(updated.toSnapshot()).toEqual({
      cardId: "GC-101",
      status: "ACTIVE",
      remainingVnd: 38_000,
      version: 4
    });
  });

  it("can redeem exactly the remaining balance", () => {
    const card = GiftCard.fromSnapshot(initial);
    expect(card.redeem(50_000).remainingVnd).toBe(0);
  });
});
~~~

Written in Jest/Vitest syntax, these tests check **results and invariants** without coupling to which file hosts a method or how many internal helpers are called.

### 12.3. Testing Errors and Validation Order

~~~typescript
describe("GiftCard rejection rules", () => {
  const active = GiftCard.fromSnapshot({
    cardId: "GC-1",
    status: "ACTIVE",
    remainingVnd: 5_000,
    version: 1
  });

  it("rejects invalid amounts", () => {
    expect(() => active.redeem(0))
      .toThrow("INVALID_REDEMPTION_AMOUNT");

    expect(() => active.redeem(-1))
      .toThrow("INVALID_REDEMPTION_AMOUNT");

    expect(() => active.redeem(1.5))
      .toThrow("INVALID_REDEMPTION_AMOUNT");

    expect(() => active.redeem(Number.NaN))
      .toThrow("INVALID_REDEMPTION_AMOUNT");
  });

  it("rejects an inactive card", () => {
    const blocked = GiftCard.fromSnapshot({
      cardId: "GC-2",
      status: "BLOCKED",
      remainingVnd: 5_000,
      version: 1
    });

    expect(() => blocked.redeem(1_000))
      .toThrow("GIFT_CARD_INACTIVE");
  });

  it("rejects overspending", () => {
    expect(() => active.redeem(6_000))
      .toThrow("INSUFFICIENT_GIFT_CARD_BALANCE");
  });

  it("rejects a version overflow", () => {
    const lastVersion = GiftCard.fromSnapshot({
      cardId: "GC-3",
      status: "ACTIVE",
      remainingVnd: 5_000,
      version: Number.MAX_SAFE_INTEGER
    });

    expect(() => lastVersion.redeem(1))
      .toThrow("GIFT_CARD_VERSION_OVERFLOW");
  });
});
~~~

If the **`RangeError`** error type, exact error code string, or check ordering is part of a contract callers rely on, add assertions for those as well. The snippet focuses on error codes to make intent clear.

### 12.4. Differential Test Against Legacy Version

~~~typescript
it("preserves the legacy domain calculation for valid input", () => {
  const initial: GiftCardSnapshot = {
    cardId: "GC-4",
    status: "ACTIVE",
    remainingVnd: 50_000,
    version: 3
  };

  const old = new CheckoutServiceBefore()
    .redeemCardState(initial, 12_000);

  const current = GiftCard.fromSnapshot(initial)
    .redeem(12_000)
    .toSnapshot();

  expect(old).toEqual(current);
  expect(current.remainingVnd).toBe(38_000);
});
~~~

**Comparing before and after** guards equivalence on tested inputs, yet does not prove legacy code matched specifications. Always maintain **independent expected values** like the table in Section 12.1. If legacy code contains a bug, separate the bug fix from relocating the method.

## 13. Testing Across New Dependency Boundaries

When the new method is pure, `GiftCard` can be tested **without mocking a database**. Use-case tests check orchestration through a fake repository without forcing the domain to know about the fake.

### 13.1. Fake Repository Verifying Version in the Example

~~~typescript
class FakeGiftCardRepository implements GiftCardRepository {
  private current: GiftCardSnapshot;

  constructor(initial: GiftCardSnapshot) {
    this.current = { ...initial };
  }

  async findById(
    cardId: string
  ): Promise<GiftCardSnapshot | null> {
    return cardId === this.current.cardId
      ? { ...this.current }
      : null;
  }

  async replaceIfVersion(
    cardId: string,
    expectedVersion: number,
    next: GiftCardSnapshot
  ): Promise<boolean> {
    if (
      cardId !== this.current.cardId ||
      this.current.version !== expectedVersion
    ) {
      return false;
    }

    this.current = { ...next };
    return true;
  }
}
~~~

This fake suffices to illustrate the **version-matching** contract in one process under sequential operations. It **does not prove** a real database adapter executes atomic updates across multiple processes or concurrent transactions.

### 13.2. Testing Orchestration and Persisted Result

~~~typescript
it("orchestrates redeem through the repository port", async () => {
  const repo = new FakeGiftCardRepository({
    cardId: "GC-5",
    status: "ACTIVE",
    remainingVnd: 20_000,
    version: 2
  });

  const result = await redeemGiftCard(
    repo,
    "GC-5",
    7_000
  );

  expect(result.remainingVnd).toBe(13_000);
  expect(result.version).toBe(3);

  const saved = await repo.findById("GC-5");
  expect(saved?.remainingVnd).toBe(13_000);
});
~~~

Add cases for **card not found** and **version conflict** when the adapter reports a failed write. Avoid "mocking to assert call order of every private helper," which makes tests brittle to structural edits without adding business protection.

### 13.3. Concurrency Tests Belong at the Integration Layer

When two requests concurrently redeem from the same version, an **atomic compare-and-set** repository must prevent lost updates. Against the real database, test two writers racing on the same record with the same **`expectedVersion`** and verify only one write succeeds per contract.

An in-memory `FakeGiftCardRepository` cannot prove real SQL or transaction safety. For multi-system operations—payment, inventory, or outbox—verify full transactional integrity and idempotency at system level.

## 14. Common Traps During Move Method

### 14.1. Pulling Repository into Domain Object

~~~typescript
// Avoid doing this just to rationalize "putting all behavior inside GiftCard."
class GiftCardWithDatabase {
  async redeemAndPersist(
    amountVnd: number,
    db: { saveBalance: (value: number) => Promise<void> }
  ): Promise<void> {
    // Domain is now forced to know persistence mechanics.
  }
}
~~~

Injecting a dependency via an interface does not automatically make a boundary right. If domain must manage storage workflows, versioning, and sending emails just to deduct balance, it carries unrelated responsibilities. Interfaces reduce technical coupling, not **conceptual misplacement**.

### 14.2. Making Private Fields Public to Avoid Updating Callers

A moved method needs to write **`card.remainingVnd`**, so the team flips the field to public, letting any caller deduct funds without validation.

**How to avoid:** move the **invariant-enforcing operation** to the state owner while keeping fields private; callers invoke named operations. For reads, expose minimal observations or safe snapshots.

### 14.3. Adding Dozens of Getters and Repeating Calculations Externally

If after Move Method the use case still checks **`card.status === "ACTIVE" && card.remainingVnd >= amount`** to decide before calling `redeem`, rules are duplicated. Reading balance for display is valid, yet callers should not rebuild domain decisions when **`redeem`** owns the guard.

### 14.4. Moving a Method Due to Getters While Ignoring Mapper Roles

A JSON serializer reads all of `GiftCard` to build an API response. Moving it into `GiftCard` teaches the domain API-versioned field names and couples it to external protocol changes.

**How to avoid:** keep mapping in adapters/presenters; move only intrinsic behavior into domain.

### 14.5. Pushing Multi-Source Logic into One Entity

If discount eligibility needs `CampaignRepository`, `CustomerProfile`, and active schedules, do not inject all those dependencies into a single entity. Use a clearly named policy/service, passing resolved decisions or facts to intrinsic operations if needed.

### 14.6. Creating Circular Dependencies or Inverted Imports

A domain class imports an application class to call a helper, while application imports domain. Even if code compiles, changes in both layers interlock.

**How to avoid:** keep dependency graphs unidirectional, separate ports/adapters, and inspect actual imports after moving.

### 14.7. Breaking API Compatibility by Deleting Legacy Methods

**`CheckoutService.redeemCardState`** may be called by other modules or external libraries. Deleting it immediately after adding `GiftCard.redeem` breaks signatures.

**How to avoid:** audit callers; keep a **time-bounded forwarding wrapper** during migration preserving legacy errors and outputs. Do not leave wrappers forever once worthless, yet never silently break committed contracts.

### 14.8. Mixing Bug Fixes with Behavior Relocation

If legacy code allowed negative balances or skipped `BLOCKED` checks, adding guards is a bug/policy fix, not just Move Method. Obtain separate expected outputs and sign-off if consumer-visible behavior changes.

### 14.9. Turning a Domain Object into a "God Object"

Wanting every behavior "in the right place," a team stuffs fee calculations, promo codes, authorization, persistence, auditing, and currency formatting into `GiftCard`. The class turns into a **Large Class** with many reasons to change.

**How to avoid:** assign responsibilities via invariants and ownership, not by counting methods that read `GiftCard` fields.

### 14.10. Assuming a Private Constructor Secures External Data

A TypeScript `private` constructor does not replace JSON parsers, nor does it guarantee runtime shapes returned by repositories. Validate values and numeric bounds at boundaries, avoiding **`as GiftCardSnapshot`** casts on untrusted data.

## 15. Move Method vs. Extract Function, Extract Class, or Introduce Parameter Object?

| Confirmed Situation | Potentially Suitable Choice | Encapsulation / Dependency Note |
| --- | --- | --- |
| Transformation depends only on internal state and action arguments. | **Move Method** into entity/value object. | Keep setters closed; preserve invariants. |
| Logic works cleanly as a pure function in the domain module. | **Extract Function** into responsible module. | Ensure callers cannot bypass validation. |
| Group of fields travel together with shared invariants. | **Extract Class / Value Object**. | Create only for real concepts, not generic data bags. |
| Multiple parameters describe one action. | **Introduce Parameter Object**. | Do not hide I/O or external services inside context. |
| Rule combines multiple objects and needs external data. | **Domain Policy / Application Service**. | Do not assign whole workflows to one entity just for being heavily read. |
| Logic only formats, serializes, or maps data. | **Keep in Presenter/Adapter**. | Keep API and UI details out of domain. |
| Pure forwarding method with no distinct boundary. | **Inline Method / Remove Middle Man**. | Do not delete wrappers serving as public contracts or valid ports. |
| A policy change forces edits across many callers comparing fields. | Centralize predicate/behavior at owner. | Do not merge two policies merely sharing syntax. |

Do not attempt every move at once. One small, well-tested change with stable dependencies is safer than a massive class/rename sweep that obscures regression causes.

## 16. Architectural Cost of Moving to the Wrong Place

Not all new dependencies carry equal risk. A domain method accepting **`Money`** or **`DiscountRate`** can be sound design when those are domain concepts. Importing an **HTTP client** or **`DatabaseSession`**, however, injects elements with different lifecycles into domain.

### 16.1. Classifying Coupling

| Coupling Kind | Example | Assessment |
| --- | --- | --- |
| **Intentional domain coupling** | `GiftCard` uses `Money` to represent balance. | Often good when concepts share domain responsibility. |
| **Controlled data coupling** | `redeem` takes `amountVnd` as an argument. | Reasonable because it is an action input. |
| **Multi-source policy coupling** | `GiftCard` queries loyalty campaigns from DB. | Re-examine ownership and orchestration layer. |
| **Infrastructure coupling** | `GiftCard` imports `SQLClient` or `EmailSDK`. | Usually a sign of moving too far. |
| **Presentation coupling** | `GiftCard` renders localized HTML receipts. | Generally belongs in presenter/templates. |
| **Circular dependency** | `GiftCard` ↔ `CheckoutService`. | High architectural and change-propagation risk. |

### 16.2. Inspecting the Dependency Graph After Refactoring

During review, check **actual imports**, **constructor parameters**, **injected dependencies**, **type references**, and **runtime call paths**. A project can avoid direct file imports yet smuggle a cycle through a service locator or generic context.

A method is genuinely simpler when **responsibilities are clearer and fewer dependencies must be understood**—not merely when its host file becomes shorter.

### 16.3. Useful Metrics

- **Modules edited when redemption rules change:** drops when invariants have one owner.
- **Places capable of writing `remainingVnd`:** should narrow to valid APIs.
- **Infrastructure dependencies in `GiftCard` module:** should be zero if domain is designed independently.
- **Import cycles:** any increase after refactoring warrants investigation.
- **Testability:** `GiftCard` unit tests run without DB/network.
- **Places checking `ACTIVE`/`remaining`:** drops when intrinsic decisions are centralized.
- **Mapping/serialization overhead:** does not grow excessively from needless wrappers.

There is no mechanical rule such as "3 getters read ⇒ Move Method." Use metrics to **ask questions and compare outcomes**, combined with change history and real bug data.

## 17. End-to-End Safe Behavior Relocation Workflow

### Step 1 — Identify the Behavior and Reason for Suspicion

Specify which method is misplaced and why: **CheckoutService manually guards GiftCard balance**. Record target improvements such as preventing invalid balance writes, removing Duplicate Code, and consolidating invariant boundaries.

### Step 2 — Map Data Reads/Writes and Dependencies

List fields read, fields mutated, dependencies used, and side effects. Tag what belongs to the **domain object**, **cross-domain policy**, **use case**, and **infrastructure**.

### Step 3 — Confirm the Contract Before Editing Code

List boundary values, states, error codes, error precedence, repository failure behavior, and side effects. For money, confirm units and numeric types; for concurrency, confirm versioning/transaction ownership.

### Step 4 — Write Tests Protecting Existing Behavior

Write characterization tests if legacy code lacks docs; write independent spec tests for confirmed rules. Take care not to cement old bugs as permanent requirements.

### Step 5 — Extract the Intrinsic Slice Before Moving

Separate balance transformation from repositories, email, HTTP, and campaign math. If you cannot extract it without pulling in many new dependencies, the behavior **likely does not belong to a single entity**.

### Step 6 — Pick the Right Owner

Move invariants into `GiftCard` or the `GiftCard` domain module. Ensure an intention-revealing API like **`redeem(amount)`**, keep **`setRemaining()`** closed, and never leak mutable references.

### Step 7 — Add Only Truly Necessary Dependencies

Audit constructors, parameters, module imports, and dependency graphs. Keep clocks, policies, and I/O in their proper layers; when external facts are needed, pass validated values or create a dedicated policy.

### Step 8 — Keep the Use Case Orchestrating

Let the use case load data, check authorization, call `GiftCard.redeem`, perform conditional saves, and notify via the proper mechanism. Adding optimistic locking or outbox must be treated as an explicit consistency change if absent before.

### Step 9 — Migrate Callers Step by Step and Preserve Compatibility

Audit call sites of the old method. Keep temporary wrappers if needed, removing them after consumers migrate. Do not alter persisted schemas or public APIs without a migration path.

### Step 10 — Verify and Re-Evaluate Responsibilities

Run business, failure, and appropriate integration/concurrency tests; confirm domain has zero infrastructure dependencies, state is not leaked, and redemption rule changes no longer touch multiple places. Conclude success only when **encapsulation and maintainability genuinely improved**.

## 18. Self-Assessment Exercises

### Exercise A — Service Deducting Card Balance Directly

CheckoutService reads **`status`** and **`remainingVnd`**, subtracts manually, and updates version. A partner-processing job contains the exact same check.

**Analysis direction:** Evidence that intrinsic `GiftCard` behavior is scattered. Extract **`redeem`** into `GiftCard` or a domain module while keeping persistence and orchestration in the application service. Test conditions, balances, versions, and errors before–after.

### Exercise B — Proposal to Move Repository into GiftCard

After Move Method, someone proposes **`card.redeemAndSave(amount, databaseClient)`** so callers need only one line.

**Analysis direction:** Candidate for moving too much responsibility. `GiftCard` should protect intrinsic transformations; application/repository protect persistence. Fewer lines at the call site do not automatically yield good design.

### Exercise C — Presenter Reading Multiple Entity Fields

A presenter reads `cardId`, `remainingVnd`, and status to render a localized gift card UI. A reviewer flags Feature Envy and asks for **`card.renderHtml(locale)`**.

**Analysis direction:** Evaluate reasons to change. UI formatting belongs to presenters, not domain. Reading many fields for display is insufficient proof of misplaced behavior.

### Exercise D — Getter Returning a Mutable Array

An `Order` has private `lines`, yet `getLines()` returns the internal array directly. Callers can call `push` and mutate prices.

**Analysis direction:** Encapsulation is broken via aliasing despite the `private` modifier. Return copied read-only snapshots or expose behavioral APIs like `addLine` with validation. Never assume `readonly` on one reference secures all aliases.

### Exercise E — Moving a Method Creates an Import Cycle

Class A calls B's method; after Move Method, B must import A to read a config. Both modules form **`A ↔ B`**.

**Analysis direction:** Pass needed facts as parameters, reconsider policy ownership, or place shared behavior in a third responsible module. Never use a service locator to hide circular dependencies.

### Exercise F — Rule Spanning Two Aggregates

Transferring balance between two wallets requires debiting the source, crediting the destination, and committing in one transaction. An engineer wants to move everything into the source wallet.

**Analysis direction:** Intrinsic balance adjustments belong to each wallet, while coordinating across two aggregates and transactions belongs to a use-case/transaction boundary. Avoid injecting the destination wallet's repository into the source wallet just to keep "everything in one class."

### Exercise G — Tests Pass Yet Public API Broke

Legacy public method **`CheckoutService.redeemCardState`** was deleted; internal tests using `GiftCard.redeem` pass, yet a partner library still calls the old signature.

**Analysis direction:** Compatibility change. Audit consumers, provide a forwarding wrapper/deprecation notice or clear versioning plan. Unit tests do not verify public contract preservation.

### Exercise H — Concurrent Updates on the Same Version

Two requests concurrently load `GiftCard` version 4; each redeems a valid amount against the initial balance and attempts to write version 5.

**Analysis direction:** `GiftCard.redeem` guards invariants per snapshot, **not against lost updates**. The repository requires atomic conditional updates or proper transactions; integration tests must test contention.

### Exercise I — Campaign Behavior Pushed into GiftCard

GiftCard must determine whether a customer belongs to a VIP campaign by date and whether a store is open. The team proposes injecting `CustomerRepository`, `CampaignApi`, and `Clock` into the entity.

**Analysis direction:** Contextual eligibility belongs to a domain policy or use case. `GiftCard` should not become an orchestrator over external sources; pass verified outcomes or create a properly scoped policy.

### Exercise J — Functional Design Equated with Feature Envy

A pure functional `GiftCard` module defines **`createGiftCard`**, **`redeemGiftCard`**, and invariant tests over immutable records. A reviewer demands turning all functions into class methods simply because they accept records.

**Analysis direction:** Insufficient reason to rewrite. If domain functions have one clear owner, guarded validation, and clean dependencies, a functional core can be sound design. Decide by invariants and reasons to change, not syntax.

## 19. Code Review Checklist for Moving Behavior

- **Root cause:** Which concept's decision is the method making? Is there evidence of maintenance risk or scattered invariants?
- **Owner:** Does the behavior truly belong to the data object, a domain policy, an application service, or an adapter?
- **Encapsulation:** After Move Method, do key fields stay private with no setters bypassing invariants?
- **Intention-revealing API:** Do callers invoke actions like `redeem` instead of assigning raw values?
- **Aliasing:** Are mutable references or internal objects leaked?
- **Dependencies:** Must the target class import repositories, HTTP, UI, SDKs, loggers, or higher-layer services?
- **Circularity:** Does the dependency graph introduce import cycles or service locators hiding cycles?
- **Purity and side effects:** Can domain transformations be tested without I/O, and who coordinates persistence?
- **Concurrency:** With multiple writers, are save/version/transaction contracts protected?
- **Compatibility:** Were legacy callers, public APIs, events, and persisted records considered?
- **Tests:** Are there expected-value tables, failure tests, before–after checks, and boundary-matched integration tests?
- **Maintenance outcome:** Does adding a new GiftCard rule require fewer edits without introducing bad cross-layer coupling?

A clear pull request description might state:

> **Signal:** CheckoutService directly reads GiftCard status/balance to validate and deduct funds. Rules risk duplication across other flows.  
> **Scope moved:** Move valid amount, ACTIVE, sufficient balance, and version increment rules into GiftCard.redeem; object returns new snapshot without exposing setters.  
> **Scope retained:** Use case remains responsible for authorization, repository, transactions, and event publishing.  
> **Dependencies:** GiftCard imports no database, email, HTTP, or CheckoutService; no import cycles introduced.  
> **Verification:** Tested balance 50,000 → 38,000, draining full balance, BLOCKED, invalid amounts, insufficient balance, version overflow; differential test against legacy; repository conflict test.  
> **Compatibility:** Checked legacy callers and wrapper needs; CAS/outbox changes managed as separate consistency decisions.  
> **Criteria:** Balance invariant has one owner, orchestrators no longer deduct funds manually, dependency graph is clean, and tests remain simple.

## Conclusion

**Misplaced Behavior** needs fixing when a component makes decisions on behalf of the true owner of data or policies, making **invariants hard to protect, duplicating logic, and spreading edits**. Yet moving an entire method into whichever object it reads most can create new design flaws: **leaked state, open setters, infrastructure coupling, import cycles, or overloaded domain classes**.

The safe path is isolating the **intrinsic behavioral slice**, separating it from orchestration and I/O, placing it in the rightly owned domain object or module, keeping intention-revealing APIs, using safe snapshots, and guarding all write paths with tests. Multi-source policies, integration data, and side effects can stay outside entities without being code smells.

**The destination of Move Method is not "fewer methods on services" or "more methods on entities," but a design that preserves encapsulation, limits new dependencies, clarifies ownership, and stays safe to evolve without breaking verified contracts.**
