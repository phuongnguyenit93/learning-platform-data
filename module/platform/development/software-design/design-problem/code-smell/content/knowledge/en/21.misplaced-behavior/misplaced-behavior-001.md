# Recognizing Methods Overly Interested in Another Class's Data (Feature Envy)

In a loyalty points redemption flow, `RedemptionApplicationService` repeatedly reads `account.active`, `account.suspended`, `account.tier`, and `account.points`, and then directly reassigns `account.points`. Meanwhile, `LoyaltyAccount` only stores data and does not protect redemption. Every time the redemption rule changes, maintainers must search across services, batch jobs, and API handlers to ensure no flow omits a status check.

This is an example worth investigating for **Feature Envy**: a function appears **overly interested in the data or behavior of another object**, when the decision may belong to the object that holds that data and those invariants. However, the mere fact that a function reads many fields of another object is **not sufficient proof** that it is misplaced. A serializer must read data to build JSON, a discount policy may need information from both the customer and the campaign, and an application service is responsible for coordinating multiple collaborators. Moving all such functions into an entity simply because they "read many fields" can make the design worse.

This lesson belongs to the **Misplaced Behavior** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module trains recognition of **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery** to detect risks to responsibility and maintainability, verify them using **context, tests, and metrics**, and choose appropriate refactorings instead of mechanical edits. The focus of this lesson is **finding the rightful owner of behavior**: which function is asking too much about another class's data, why that is a problem, and what evidence justifies moving the method.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize the signs of Feature Envy through **field access chains, business conditions, and where state is mutated**.
2. Distinguish **the number of data accesses** from **ownership of decisions and invariants**; avoid concluding solely by counting getters.
3. Determine the appropriate home for behavior: **entity, value object, domain policy, application service, or adapter**.
4. Apply **Move Method**, **Extract Function**, **Encapsulate Field**, or extract a properly scoped policy, instead of cramming all logic into one class.
5. Preserve **behavior, exceptions, side effects, transactions, APIs, and persisted data** when moving behavior to its proper place.
6. Use **edge-case tests, change-history verification, and coupling observation** to justify a refactoring decision.

## 1. Feature Envy Is Not Just "Reading Many Properties"

A method exhibits **Feature Envy** when most of its logic focuses on exploiting data or making decisions inherently tied to another object, leaving the responsibility in a place with **less ownership**. Consequences can include scattered rules, data objects easily mutated into invalid states, and business changes rippling across many places.

~~~typescript
function hasEnoughPoints(
  account: LoyaltyAccount,
  requiredPoints: number
): boolean {
  return (
    account.active &&
    !account.suspended &&
    account.points >= requiredPoints
  );
}
~~~

This snippet is a **candidate for inspection**, not a verdict. If this is an invariant of `LoyaltyAccount` itself used in multiple places, leaving it outside can create Feature Envy. However, if the condition applies only to a marketing campaign and, beyond `active` and `points`, also depends on timing, sales channel, tenant, or campaign budget, the behavior may belong to a **campaign policy**. You cannot decide solely because you see three dot accesses.

### 1.1. Observable Signals

| Signal | Why Investigate? | What to Verify |
| --- | --- | --- |
| A function reads many fields/getters of an external object | It may know more about internal structure than necessary | Is the data serving an **object rule** or a boundary transformation? |
| A function calls a chain `order.customer.membership.points` in many places | Risk of coupling to deep data structure | Can the nearest object provide meaningful behavior instead? |
| An external function checks conditions and then assigns multiple entity fields | Invariants can easily be bypassed in other flows | Who owns the state transition and who is allowed to perform it? |
| The same group of fields is read across multiple services | Possibility of a duplicated rule or decision | Do the services share **the same contract**? |
| Changing another object's field forces multiple services to change | Behavior may live far from the data it belongs to | Would Move Method reduce coupling or merely shift dependencies? |
| A method uses more collaborator data than `this` | It may be in the wrong class | Does it have a valid **orchestrator, policy, or mapper** role? |

There is no threshold such as "reading more than three fields is a smell." A method accessing a single field while **rewriting an authorization rule** in the wrong place can be more dangerous than a serializer reading fifteen fields to satisfy an API contract.

### 1.2. The Root Question: With Whom Does the Behavior Change?

Ask:

> If the rules of object X change, **must** this function change with them? If it must, why does that decision not live close to where X protects its data?

This question helps locate the **reason to change** and **source of truth**. It is not a mandate to move every method into X. A policy may require data from **multiple objects** and be managed by a different team; in that case, a domain policy/service may be a more appropriate owner than any single entity.

## 2. Distinguishing "Asking" to Manipulate from "Telling" to Delegate Responsibility

Code suffering from Feature Envy often follows this flow:

1. Retrieve raw data from object A.
2. Use a chain of `if` statements to decide A's state.
3. Write back to A's fields.

~~~typescript
// Outside Account, deciding and writing state directly.
if (account.active && !account.suspended) {
  if (account.points >= pointsToRedeem) {
    account.points -= pointsToRedeem;
  }
}
~~~

An object-oriented design can give the state-owning object a **meaningful command**:

~~~typescript
// Idea after verifying the rule is owned by Account.
const remainingPoints = account.redeemPoints(pointsToRedeem);
~~~

This is the spirit of **Tell, Don't Ask**: instead of reading every detail and deciding externally, ask the object to perform the behavior it is responsible for. However, this principle **does not forbid all getters**. Reporting layers need to read data for display; HTTP adapters need to convert data to JSON; cross-domain policies need a set of facts as input. What matters is **who makes the decision about the invariant**, not dot syntax.

### 2.1. "Tell" Does Not Mean Hiding All Information

`account.redeemPoints()` makes sense when account owns the points balance and state transition. Conversely, creating `customer.buildEveryMarketingEmail()` solely to reduce how often a marketing service reads `customer.name` and `customer.locale` can pull **email formatting** into the customer model. The entity would then depend on templates, languages, and mail-sending workflows, easily turning into a **Large Class**.

A good design balances:

- **Encapsulating invariants and rules belonging to the entity.**
- **Keeping independent policies with their rightful owner.**
- **Letting the application service orchestrate use cases and I/O.**
- **Letting mappers/serializers manage boundary data contracts.**

## 3. Running Example: Points Redemption Controlled by an External Service

Suppose a loyalty system has the following illustrative rules:

- An account has `id`, a tier of `STANDARD` or `GOLD`, a non-negative integer `points` balance, and `active` and `suspended` flags.
- Only **active** and **non-suspended** accounts may redeem points.
- The points to redeem must be a **positive integer**, not exceeding available points.
- In this example, `STANDARD` accounts **cannot redeem more than 200 points in a single redemption**, whereas `GOLD` has no such cap.
- Upon successful redemption, remaining points equal old points minus redeemed points; on failure, points remain unchanged.

These rules are **illustrative specifications only**. They are assumed to be **domain invariants of the loyalty account**, managed alongside the `LoyaltyAccount` model. In a real system, if the 200-point limit belongs to a promotional program that varies by campaign, it might need to live in a standalone policy rather than the entity. We will compare both approaches in Section 7.

### 3.1. Before Refactoring: Account Is a Data Class, Service Manipulates Details

~~~typescript
type MembershipTier = "STANDARD" | "GOLD";

class LoyaltyAccount {
  constructor(
    readonly id: string,
    public tier: MembershipTier,
    public active: boolean,
    public suspended: boolean,
    public points: number
  ) {}
}

interface AccountsPort {
  load(accountId: string): Promise<LoyaltyAccount | null>;
  save(account: LoyaltyAccount): Promise<void>;
}

class RedemptionApplicationService {
  constructor(private readonly accounts: AccountsPort) {}

  async redeem(
    accountId: string,
    pointsToRedeem: number
  ): Promise<number> {
    const account = await this.accounts.load(accountId);
    if (account === null) {
      throw new Error("Account not found");
    }

    if (
      !Number.isSafeInteger(pointsToRedeem) ||
      pointsToRedeem <= 0
    ) {
      throw new Error("Invalid redemption points");
    }
    if (!account.active || account.suspended) {
      throw new Error("Account is not eligible to redeem");
    }
    if (
      account.tier === "STANDARD" &&
      pointsToRedeem > 200
    ) {
      throw new Error("Standard redemption limit exceeded");
    }
    if (account.points < pointsToRedeem) {
      throw new Error("Insufficient points");
    }

    account.points -= pointsToRedeem;
    await this.accounts.save(account);
    return account.points;
  }
}
~~~

Here, `RedemptionApplicationService` mixes **two kinds of responsibilities**:

1. **Use-case orchestration:** loading the account by ID, handling not-found, and requesting persistence.
2. **Account rules:** whether redemption points are valid, whether the account is eligible, tier limit checks, and updating the points balance.

The second part repeatedly reads/writes `LoyaltyAccount` state and may reappear in batch jobs or admin APIs. `LoyaltyAccount` does not protect its invariants; another caller can still set `account.points = -100` without going through `redeem()`.

This is a **strong Feature Envy suspect** because an external function reads multiple fields, decides invariants, and performs the state transition of another object.

### 3.2. Analyzing Ownership Step by Step

| Step in `redeem()` | Related Data | Appropriate Owner in Example | Rationale |
| --- | --- | --- | --- |
| `accounts.load(accountId)` | Repository/I/O | Application service | An entity should not look itself up in the database |
| Handle `Account not found` | Query result | Application service | This is a use-case orchestration error |
| Validate positive integer points | Redemption operation input | Entity or agreed validation/policy | Tightly tied to `redeemPoints` behavior |
| Check `active/suspended` | Account status | Entity | A redemption invariant in this example |
| STANDARD limit of 200 | Tier and redemption rule | Entity **if** it is an account invariant | Must verify business ownership |
| Check sufficient balance | `account.points` | Entity | The object holding the balance |
| Deduct points | `account.points` | Entity | State transition should be encapsulated |
| `accounts.save(account)` | Persistence/transaction | Application service and repository | I/O behavior does not belong to account itself |

**Do not move the entire `redeem()` method along with database calls into the account.** The right direction is moving **redemption rules** into the entity while keeping load/save/transactions in the application service.

## 4. After Refactoring: Account Owns Points Redemption

First, define an internal **snapshot** so the persistence adapter can restore state without requiring public setters:

~~~typescript
type LoyaltyAccountSnapshot = Readonly<{
  id: string;
  tier: MembershipTier;
  active: boolean;
  suspended: boolean;
  points: number;
}>;
~~~

### 4.1. Encapsulating Behavior in the Right Place

~~~typescript
class LoyaltyAccount {
  private constructor(
    readonly id: string,
    private _tier: MembershipTier,
    private _active: boolean,
    private _suspended: boolean,
    private _points: number
  ) {}

  static restore(snapshot: LoyaltyAccountSnapshot): LoyaltyAccount {
    if (snapshot.id.length === 0) {
      throw new Error("Account id is required");
    }
    if (
      snapshot.tier !== "STANDARD" &&
      snapshot.tier !== "GOLD"
    ) {
      throw new Error("Invalid membership tier");
    }
    if (
      typeof snapshot.active !== "boolean" ||
      typeof snapshot.suspended !== "boolean"
    ) {
      throw new Error("Invalid account status");
    }
    if (
      !Number.isSafeInteger(snapshot.points) ||
      snapshot.points < 0
    ) {
      throw new Error("Invalid account points");
    }
    return new LoyaltyAccount(
      snapshot.id,
      snapshot.tier,
      snapshot.active,
      snapshot.suspended,
      snapshot.points
    );
  }

  get points(): number {
    return this._points;
  }

  redeemPoints(pointsToRedeem: number): number {
    if (
      !Number.isSafeInteger(pointsToRedeem) ||
      pointsToRedeem <= 0
    ) {
      throw new Error("Invalid redemption points");
    }
    if (!this._active || this._suspended) {
      throw new Error("Account is not eligible to redeem");
    }
    if (
      this._tier === "STANDARD" &&
      pointsToRedeem > 200
    ) {
      throw new Error("Standard redemption limit exceeded");
    }
    if (this._points < pointsToRedeem) {
      throw new Error("Insufficient points");
    }

    this._points -= pointsToRedeem;
    return this._points;
  }

  snapshot(): LoyaltyAccountSnapshot {
    return {
      id: this.id,
      tier: this._tier,
      active: this._active,
      suspended: this._suspended,
      points: this._points
    };
  }
}
~~~

`LoyaltyAccount` is now where the **points deduction invariant** is enforced. Sensitive fields no longer have public setters in the entity's TypeScript interface. `restore()` lets adapters construct the object from persisted data; `snapshot()` provides data for writing back without leaking SQL column names or JSON API contracts into the entity.

**Limitations of the example:** TypeScript `private`/type-checking does not replace runtime validation or access-control mechanisms. Restoring snapshots from storage must also account for legacy records, old enums, or previously allowed negative balances. Tightening invariants when historical data is invalid can be a behavioral change/migration that requires separate evaluation. This example focuses on Feature Envy, not a complete persistence pattern for every system.

### 4.2. Application Service Retains Orchestration

~~~typescript
interface AccountsPort {
  load(accountId: string): Promise<LoyaltyAccount | null>;
  save(account: LoyaltyAccount): Promise<void>;
}

class RedemptionApplicationService {
  constructor(private readonly accounts: AccountsPort) {}

  async redeem(
    accountId: string,
    pointsToRedeem: number
  ): Promise<number> {
    const account = await this.accounts.load(accountId);
    if (account === null) {
      throw new Error("Account not found");
    }

    const remainingPoints = account.redeemPoints(pointsToRedeem);
    await this.accounts.save(account);
    return remainingPoints;
  }
}
~~~

The public signature of `redeem(accountId, pointsToRedeem): Promise<number>`, the sequence `load → validate → update → save`, error messages, and return value are preserved per the example. Part of the responsibility has **moved** from the service to the entity, rather than merely splitting one long function across two files.

### 4.3. Responsibility Diagram Before and After

~~~mermaid
flowchart TB
  subgraph BEFORE["Before: business logic outside data"]
    B1["RedemptionApplicationService"] -->|"reads active, suspended, tier, points"| B2["LoyaltyAccount: public fields"]
    B1 -->|"writes points directly"| B2
    B1 --> B3["AccountsPort: load/save"]
  end
  subgraph AFTER["After: each layer keeps its own responsibility"]
    A1["RedemptionApplicationService: load/save"] -->|"redeemPoints(amount)"| A2["LoyaltyAccount: invariants & state"]
    A1 --> A3["AccountsPort: persistence"]
  end
~~~

In the new structure, the application service still depends on the domain entity—that is a meaningful dependency. It no longer **knows every validation step and how to update the entity's internal fields**.

## 5. Preserving Behavior: Test Before Concluding the Move Is Right

A good refactoring must be verified not only by whether the code "looks more OOP," but by maintaining **the same business and state contract**. For this example, tests should protect:

- Non-positive or non-integer redemption points are rejected.
- Inactive or suspended accounts cannot redeem points.
- STANDARD accounts redeem at most 200 points at a time.
- Balance must be sufficient for redemption.
- On failure, points **do not change** and the repository **does not save**.
- On success, remaining points are accurate and state is saved exactly once.

### 5.1. Unit Testing Entity Invariants Directly

Example using Vitest, assuming `LoyaltyAccount` is imported from the application module:

~~~typescript
import { describe, expect, it } from "vitest";

function accountWith(
  overrides: Partial<LoyaltyAccountSnapshot> = {}
): LoyaltyAccount {
  return LoyaltyAccount.restore({
    id: "acct-17",
    tier: "GOLD",
    active: true,
    suspended: false,
    points: 500,
    ...overrides
  });
}

describe("LoyaltyAccount.redeemPoints", () => {
  it("GOLD redeems 120 points and has 380 remaining", () => {
    const account = accountWith();

    expect(account.redeemPoints(120)).toBe(380);
    expect(account.points).toBe(380);
  });

  it("STANDARD can redeem up to 200 points", () => {
    const account = accountWith({
      tier: "STANDARD", points: 500
    });

    expect(account.redeemPoints(200)).toBe(300);
    expect(account.points).toBe(300);
  });

  it("STANDARD redeeming 201 points is rejected without losing points", () => {
    const account = accountWith({
      tier: "STANDARD", points: 500
    });

    expect(() => account.redeemPoints(201)).toThrow(
      "Standard redemption limit exceeded"
    );
    expect(account.points).toBe(500);
  });

  it("suspended account cannot redeem points", () => {
    const account = accountWith({ suspended: true });

    expect(() => account.redeemPoints(20)).toThrow(
      "Account is not eligible to redeem"
    );
    expect(account.points).toBe(500);
  });

  it("forbids negative balance or invalid redemption amounts", () => {
    const account = accountWith({ points: 50 });

    expect(() => account.redeemPoints(51)).toThrow(
      "Insufficient points"
    );
    expect(() => account.redeemPoints(0)).toThrow(
      "Invalid redemption points"
    );
    expect(() => account.redeemPoints(1.5)).toThrow(
      "Invalid redemption points"
    );
    expect(account.points).toBe(50);
  });
});
~~~

These tests use **expected values from the illustrative specification**, rather than calling the same function twice to derive the answer. The order of checks inside the method affects the **error message** when multiple conditions are invalid simultaneously; if the real contract specifies a different error precedence, preserve that order during Move Method.

### 5.2. Testing the Application Service: Saving Only on Success

~~~typescript
import { expect, it, vi } from "vitest";

it("service only orchestrates load, redeemPoints, and save", async () => {
  const account = accountWith({ points: 500 });
  const load = vi.fn(async (_id: string) => account);
  const save = vi.fn(async (_account: LoyaltyAccount) => {});
  const service = new RedemptionApplicationService({ load, save });

  const remaining = await service.redeem("acct-17", 120);

  expect(remaining).toBe(380);
  expect(load).toHaveBeenCalledWith("acct-17");
  expect(save).toHaveBeenCalledTimes(1);
  expect(save).toHaveBeenCalledWith(account);
  expect(account.snapshot().points).toBe(380);
});

it("service does not save when account rejects redemption", async () => {
  const account = accountWith({
    tier: "STANDARD", points: 500
  });
  const load = vi.fn(async (_id: string) => account);
  const save = vi.fn(async (_account: LoyaltyAccount) => {});
  const service = new RedemptionApplicationService({ load, save });

  await expect(service.redeem("acct-17", 201))
    .rejects.toThrow("Standard redemption limit exceeded");
  expect(save).not.toHaveBeenCalled();
  expect(account.points).toBe(500);
});
~~~

Here `AccountsPort` is an **infrastructure contract**: tests use a fake repository and do not need a DB to confirm basic orchestration. In a real system, integration tests for mapping and transactions are also required: updating an object via a domain method does not guarantee an ORM detects the change or that save is atomic.

### 5.3. An Important Limitation: Move Method Does Not Prevent Double-Spend

Suppose two requests concurrently read `points = 500`, each redeems 400 points on **two separate object instances**, and both write `points = 100` to the database. Both could return success even though 800 points were redeemed in total. Moving `redeemPoints()` into the entity **does not solve cross-transaction concurrency**.

You must verify mechanisms such as **optimistic locking with version numbers, conditional updates (`points >= amount`), proper transactions/locking, or event ledgers** according to system requirements. When points carry financial value, this is a separate safety requirement; a domain unit test alone is never sufficient.

## 6. Recognizing via "Data Envy" and "Behavior Envy"

Feature Envy can manifest in two related but non-identical forms.

### 6.1. Data Envy: Accessing Another Object's Data Too Deeply

~~~typescript
function shippingLabel(order: Order): string {
  const name = order.customer.profile.fullName;
  const street = order.customer.address.street;
  const city = order.customer.address.city;
  const postalCode = order.customer.address.postalCode;
  return name + "\n" + street + ", " + city + " " + postalCode;
}
~~~

This snippet traverses multiple structures inside `order.customer`. It creates **coupling to a deep data structure**; if `Address` changes how city or postal code is stored, label-printing code breaks. However, because the output is a **carrier shipping label**, moving all of `shippingLabel()` into `Customer` is not necessarily right.

Alternative boundaries can be chosen:

- `Address` provides a **domain-appropriate address representation** or clearly named snapshot.
- A **ShippingLabelFormatter** receives a normalized `RecipientAddress` and formats the string according to the carrier contract.
- `Order` or the application service selects the **order's delivery address** instead of forcing the formatter to navigate the entire `order.customer` graph.

Do not move the formatter into `Customer` if doing so makes the entity depend on label standards, locales, or third-party APIs. The smell here may be **Inappropriate Intimacy**, **Message Chains**, or an unclear DTO boundary, rather than a simple Move Method candidate.

### 6.2. Behavior Envy: Deciding and Mutating Another Object's Properties

~~~typescript
function closeTicket(ticket: SupportTicket): void {
  if (ticket.status !== "OPEN") {
    throw new Error("Cannot close this ticket");
  }
  ticket.status = "CLOSED";
  ticket.closedAt = new Date();
}
~~~

If closing a ticket is a **state transition of `SupportTicket` itself**, the external function may be usurping the entity's responsibility. It can be moved to `ticket.close(at)`, with the timestamp passed explicitly for easy testing; the service retains authorization checks, transactions, and persistence.

**Do not pull `new Date()` or database access into an entity just to reduce field reads.** If an entity needs a timestamp, have the application or a clock adapter supply a trusted timestamp per the contract.

## 7. Key Counterexample: Much Customer Data, Yet Behavior Belongs to a Policy

Suppose `MarketingPromotionPolicy` calculates a discount by examining `customer.tier`, `customer.points`, `customer.createdAt`, the sales channel, and the campaign budget. It reads many customer fields, yet **the marketing campaign itself** owns the reason to change.

~~~typescript
type CustomerFacts = Readonly<{
  tier: "STANDARD" | "GOLD";
  points: number;
  createdAt: Date;
}>;

type PromotionRules = Readonly<{
  minPoints: number;
  startAt: Date;
  endAt: Date;
  eligibleTier: "GOLD";
}>;

function isEligibleForPromotion(
  customer: CustomerFacts,
  rules: PromotionRules,
  at: Date
): boolean {
  return (
    customer.tier === rules.eligibleTier &&
    customer.points >= rules.minPoints &&
    customer.createdAt.getTime() <= at.getTime() &&
    rules.startAt.getTime() <= at.getTime() &&
    at.getTime() < rules.endAt.getTime()
  );
}
~~~

This is an example of a **pure policy** with explicit inputs. The rules regarding time windows and `minPoints` belong to the campaign; `Customer` merely supplies verified facts. Turning this into `customer.isEligibleForEveryPromotion(rules, at)` would force the customer entity to know campaign schedules, budgets, and constantly changing offers, risking turning it into a Large Class.

**What to check:** `CustomerFacts` should be snapshotted into the call under trusted rules; do not let the policy read a mutable singleton `currentCustomer` or `currentPromotion` across requests. This example function does not handle business-date timezones or all real campaign conditions, so it should not be used verbatim for a real policy without specification.

### 7.1. Evidence for Choosing Entity vs. Policy

| Question | Leans Toward Entity / Value Object | Leans Toward Domain Policy / Service |
| --- | --- | --- |
| Who owns the rule? | Owner of account/order/address | Owner of campaign, pricing, tax, or external limits |
| Must the rule hold across all operations on the entity? | Yes, it is an invariant of the entity itself | Only holds for a specific use case or campaign |
| How many objects' data are needed? | Primarily the state of one entity/value object | Multiple entities, versions, price tables, or external dependencies |
| What changes when the policy changes? | Internal concept/behavior of the entity | Independent policy in its corresponding module |
| Does adding the method make the entity aware of infrastructure? | No; pure method with clear parameters | Risks pulling DB, HTTP, templates, or vendors into the entity |
| Who should test the decision? | The entity's invariant/domain test suite | Policy contract tests and coordinating use-case tests |

These are **guiding signals**, not rigid laws. A domain service is sometimes the right place for a rule spanning **multiple aggregates**; a small value object can own calculations over its own attributes. Base decisions on the domain model rather than applying a blanket "all logic must live in the class holding the fields" rule.

## 8. Another Counterexample: Mappers and Serializers Are Allowed to Read Many Fields

A V1 API requires this payload:

~~~json
{
  "account_id": "acct-17",
  "tier": "GOLD",
  "points": 380
}
~~~

The adapter may need to read `id`, `tier`, and `points` from the snapshot:

~~~typescript
type LoyaltyResponseV1 = Readonly<{
  account_id: string;
  tier: MembershipTier;
  points: number;
}>;

function toLoyaltyResponseV1(
  account: LoyaltyAccount
): LoyaltyResponseV1 {
  const snapshot = account.snapshot();
  return {
    account_id: snapshot.id,
    tier: snapshot.tier,
    points: snapshot.points
  };
}
~~~

This is **not automatically Feature Envy**. The function's goal is **converting an internal representation into an API contract**, not deciding how accounts redeem points. Moving `toLoyaltyResponseV1` into the entity would make the domain depend on HTTP field names like `account_id` and API versioning schedules.

Similarly:

- An ORM mapper reading many fields to write a SQL row is reasonable when it belongs to the **persistence layer**.
- A read-model query joining Customer and Invoice for a report does not necessarily belong to either entity.
- A formatter reading multiple fields to produce text per a contract can live in **presentation/adapter**.
- An application service calling multiple collaborators to execute a use case can be a valid **orchestrator**, not Feature Envy.

**Data crossing a boundary** is different from **a business rule placed across the wrong boundary**. Separate the two phenomena.

## 9. Move Method: A Process for Choosing the Right Place Instead of Counting Getters

**Move Method** is useful when a method uses another object's data and behavior more than the responsibilities of its current host, and the new location has natural ownership.

### Step 1 — Describe the Responsibility in Domain Language

Do not frame the issue as "this method has seven `account.` references." Write: "This method performs **point redemption on a loyalty account**, protects account status, and updates the account balance." That description guides owner selection.

### Step 2 — List Inputs, Outputs, Side Effects, and Errors

Before moving, document:

- Inputs: account ID, points to redeem, authenticated caller.
- Output: remaining points.
- Domain mutation: deduct points on success.
- I/O: `load`, `save` via repository.
- Errors: not found, invalid points, ineligible account, limit exceeded, insufficient points.
- Concurrency: other requests may update the same account concurrently.

Separate **logic that can belong to the entity** from **I/O and authorization belonging to the use case/boundary**.

### Step 3 — Move One Decision with Clear Ownership

Create `LoyaltyAccount.redeemPoints()`, keeping validation and balance deduction **in the same operation**. Then the application service simply loads, invokes the method, and saves.

### Step 4 — Protect Restoration and Persistence

If an ORM previously assigned `account.points` directly, making the field private will affect hydration/dirty tracking. Use `snapshot()` and `restore()` via a mapper, or configure ORM mapping properly. **Do not expose uncontrolled public setters to "fix" ORM errors**, undoing the invariants just added.

### Step 5 — Migrate All Call Sites and Tests

Find every redemption path: web API, batch jobs, admin tools, event consumers, scheduled jobs. If one path still executes `account.points -= n`, invariants can still be bypassed. Test every path against its contract, not just the entity.

### Step 6 — Review the Outcome

Does the moved method help **rule maintainers know where to edit**? Or has the receiving class become a dumping ground for email templates, taxes, shipping, and billing? If new coupling appears, extract a policy or orchestrator instead of pushing all logic into one entity.

## 10. When to Use Techniques Other Than Move Method

| Situation | Technique to Consider | Why? |
| --- | --- | --- |
| Function duplicates an invariant check of the same entity | **Move Method**, **Encapsulate Field** | Bring conditions and state mutations to the owner |
| External function mixes I/O with pure entity logic | **Extract Function** pure part, then **Move Method** | Keep application service orchestrating I/O |
| Related fields form a distinct domain concept | **Extract Class / Value Object** | Centralize invariants into a true data type |
| Rule belongs to an independent campaign/tax/pricing policy | **Domain Policy / Service** or pure function taking facts | Avoid pulling independently changing policies into entities |
| Chain `a.b.c.d` exists solely for formatting | **Hide Delegate**, snapshot/DTO, or mapper | Reduce structural coupling while keeping formatting in adapters |
| Function only copies fields to JSON/SQL row | Keep **mapper/serializer** with explicit contract | Accessing many fields is the nature of a boundary |
| One class contains many unrelated rules | **Extract Class**, split responsibilities | Avoid creating a Large Class via Move Method |
| Multiple places copy the same policy | Centralize **a single source of truth**, pick owner after verification | Reduce Duplicate Code / Shotgun Surgery |
| Interface has one implementation acting as a real port | May **keep as is** | A dependency boundary has value even when small |

Do not pick a pattern first and hunt for symptoms to justify it. **Refactoring is the outcome of responsibility diagnosis**, not a cosmetic goal.

## 11. Distinguishing Feature Envy from Related Smells

| Smell | Co-occurring Signals | Distinguishing Question |
| --- | --- | --- |
| **Data Class** | Entity only has fields/getters while its logic lives in services | Does the object have invariants to protect, or is it a pure DTO/read model? |
| **Inappropriate Intimacy** | Two classes know too much about each other's internals | Is there bidirectional dependency or exposure of private details? |
| **Message Chains** | Repeated accesses like `order.customer.address.city` | Is object-graph structure leaking even without a misplaced rule? |
| **Long Method** | Method handles I/O while checking many fields of another object | Can the entity's actual responsibility be extracted and moved? |
| **Large Class** | A service holds rules for multiple different entities | Are there multiple reasons to change inside the same class? |
| **Duplicate Code** | Multiple callers duplicate the same entity status checks | Do the snippets share the same rule or just similar syntax? |
| **Shotgun Surgery** | Changing an invariant requires editing API, batch, job, and service | Is there historical evidence of synchronized edits across locations? |
| **Primitive Obsession** | Service manipulates `points: number`, `tier: string` without validation | Should a value object/union and clear invariants be used? |
| **Middle Man** | After Move Method, service only delegates to one entity method | Does the service still orchestrate load, auth, transactions, and save? |

A function can suffer from both **Feature Envy** and **Long Method**, yet shrinking it from 100 lines to 20 lines does not prove it is in the right place. Conversely, a 10-line service can still violate an important invariant if it mutates entity state directly. Each smell requires **its own evidence** rather than assuming one implies another just because they co-occur.

### 11.1. Do Not Use "Dots" as the Sole Metric

~~~typescript
// A boundary mapper; accessing many fields is its job.
const response = {
  id: invoice.id,
  issuedAt: invoice.issuedAt,
  totalVnd: invoice.totalVnd
};

// A scattered domain decision; few dots can still be misplaced.
if (invoice.status === "DRAFT") {
  invoice.status = "ISSUED";
}
~~~

The second snippet touches only one field, `status`, yet it can break invariants if an invoice also requires `issuedAt` and issuance checks. **Decision quality** matters more than data-read count.

## 12. Using Metrics and Change History to Prioritize Investigation

Static analysis tools can count accesses to `this` fields versus collaborator fields, or detect long getter chains. These are **review prioritization signals**, not final proof.

| Evidence Source | What Can Be Observed? | Limitations |
| --- | --- | --- |
| Count of external class field/getter accesses | Method relies heavily on external data | Mappers and orchestrators legitimately access many fields |
| Access chain depth | Coupling to object graph structure | One-off DTO reads or formatters may need nested data |
| Number of external state write points | Entity may be mutated bypassing invariants | ORM/mappers may have controlled hydration paths |
| Co-change in PR history | Rules and related fields often change together across files | Formatting/migration commits do not prove a shared rule |
| Bugs from missed validation | Real cost of keeping rules in multiple places | Absence of incidents does not mean safety |
| Where unit tests live | Invariant tests live in services with heavy I/O mocks | May indicate the rule should be tested more purely |
| Dependency direction | Is the entity depending on UI, DB, or vendors? | A wrong Move Method can cause inverted coupling |
| Number of public consumers | Cost of changing public getters/methods during a move | Local search may miss external plugins/SDKs |

There is no formula "foreign accesses > self accesses ⇒ Move Method." A method may **intentionally consume data from multiple entities**, such as computing fees across order, customer, and tax tables; the right home may be a domain service/policy. Metrics locate hotspots to inspect, while decisions rest on **concepts and rule lifecycles**.

### 12.1. Which Evidence Is Stronger?

An observation like "Method has 12 calls to `account.getX()`" reflects structure only. Stronger evidence is:

1. The specification states **points redemption belongs to LoyaltyAccount** and invariants must hold together.
2. Both the web API and batch job **duplicate redemption conditions**.
3. A limit change updated the web API but missed the job, corrupting data.
4. Tests cannot easily guarantee no path assigns points directly.

With such evidence, moving the rule into `LoyaltyAccount.redeemPoints()` has **maintainability and correctness justification**, not merely adherence to a style metric.

## 13. Feature Envy Refactoring Traps

### Trap A — Moving Every Entity-Reading Function into the Entity

Serializers, formatters, report projections, controller mappings, and cross-domain policies regularly **need to read data**. Moving all of them into the entity makes the class depend on transport, templates, and every business team. Keep boundaries with distinct contracts intact.

### Trap B — Pushing I/O into the Entity

`account.redeemPoints()` does not need to connect to a database or send emails. The application service still handles load/save, transactions, authorization, and side effects. Dumping I/O into entities complicates unit tests and introduces infrastructure coupling.

### Trap C — Moving Part of the Conditions While Leaving Public Setters

If `account.redeemPoints()` is added yet callers can still execute `account.points = -5`, the invariant is not fully protected. Apply **Encapsulate Field** and audit all creation/restoration paths.

### Trap D — Turning a Campaign Policy into a Permanent Invariant

The 200-point cap in the example belongs in `LoyaltyAccount` only if it is truly an account rule. If the limit varies by campaign, tenant, or time, it should live in a versioned/specified policy. Adding a `marketingCampaign` field to an account can indicate the wrong abstraction.

### Trap E — Changing Behavior During Move Method

Changing `>` to `>=`, altering validation order, or recalculating points with a different formula can alter exceptions or return values. In a behavior-preserving refactor, **keep the old order and expressions** first, then modify business rules in a separate tested change.

### Trap F — Breaking Public APIs and Databases Simultaneously

Previously, an ORM may have assigned `account.points` directly or a JSON serializer read public fields. After encapsulation, ensure **persistence mappers** and **response serializers** preserve existing schemas. Do not return the new domain object directly assuming clients read the same format.

### Trap G — Assuming Concurrency Is Solved

A domain method prevents an object from deducting points wrongly in **a single operation**, but it does not protect two transactions loading the same snapshot and overwriting each other. Proper transactions, optimistic locking, or conditional updates with dedicated tests are required.

### Trap H — Moving to a Host Without Ownership

If a policy depends on rate tables, addresses, carrier contracts, and effective dates, moving it into `Address` merely because it reads many address fields forces the entity to know unrelated domains.

### Trap I — Creating Too Many Classes/Strategies for a Simple Condition

A check like `account.points >= cost` can live inside `redeemPoints()` or a clearly named function. Do not introduce factories, plugin registries, and hierarchies without real variants or extension contracts.

### Trap J — Neglecting Access Control and Authentication

Moving `redeemPoints()` into the entity does not replace checking **who is authorized to redeem from which account**, anti-fraud checks, rate limits, and idempotency. Those responsibilities must be verified at the appropriate boundary or use case.

## 14. Review Questions to Find the Right Owner

Instead of a generic comment like "this function envies another object," ask:

1. **What does the function decide?** Formatting data, orchestrating a task, or protecting business state?
2. **Whose data does it read and mutate?** One entity, multiple aggregates, or a transport contract?
3. **Who is responsible when the rule changes?** The entity owner or an independent policy?
4. **Does changing a field of X force multiple other classes to change?** Is there historical evidence?
5. **If moved into X, must X import DB, HTTP, vendor SDKs, or marketing policies?**
6. **Can callers bypass the new method through public setters?**
7. **Does the move make the receiving class bloated and harder to maintain?**
8. **Which tests prove identical outputs, exceptions, state mutations, and I/O order?**
9. **Do historical data and serializers support the new model?**
10. **Should we Move Method, extract a policy, introduce a value object, or keep the mapper as is?**

### 14.1. Diagnostic Record Template

~~~text
Candidate:
- RedemptionApplicationService.redeem(accountId, points)
- LoyaltyAccount (points, tier, and status data)

Observations:
- Service reads account.active, suspended, tier, points.
- Service subtracts account.points directly and calls save.
- Account does not enforce points invariants.

Hypothesis:
- Redemption rules belong to LoyaltyAccount,
  while the service should only orchestrate load/save.

To Verify:
- Is the 200-point STANDARD cap an account invariant?
- Do batch/import/admin flows have separate redemption paths?
- Do APIs/ORM rely on public setters?
- Does the system have transactions preventing double-spend?

Plan:
- Move redemption logic into LoyaltyAccount.redeemPoints().
- Encapsulate points/status; keep repository in application service.
- Use snapshot/mapper for persistence compatibility.

Verification:
- Test GOLD and STANDARD, 200/201 boundaries, insufficient points.
- Test failures do not modify points or call save.
- Integration tests for ORM/DB, locking, and API contracts if applicable.
~~~

This template helps reviewers separate **initial suspicion** from **verified conclusion**. If the redemption cap belongs to an independent campaign, the decision can shift to "keep the rule in LoyaltyPolicy; do not move everything into account."

## 15. Practice Classifying Misplaced Behavior

For each scenario, answer: **(1)** is there a sign of Feature Envy, **(2)** who owns the data and invariants, **(3)** what technique fits, and **(4)** what must be tested?

### Scenario A — Issuing an Invoice

`BillingService` checks `invoice.status === "DRAFT"`, then sets `invoice.status = "ISSUED"` and `invoice.issuedAt = now`. Another job sets `status` while forgetting the timestamp.

**Hint:** There is evidence of an `Invoice` invariant living outside the entity. Candidate for **Feature Envy + Data Class / Duplicate Code**. Consider `invoice.issue(now)` encapsulating the transition; the application service retains authorization, repository, and transactions. Test DRAFT/ISSUED, issuance date, and all write paths.

### Scenario B — Serializer Returning API V1

`AccountResponseMapper` reads ten getters of `LoyaltyAccount` to produce JSON per the V1 schema without deciding whether points can be redeemed.

**Hint:** Insufficient evidence of Feature Envy. This is likely a **valid mapper at the API boundary**. Keep mapping per contract, testing field names, types, null/optional handling, and compatibility. Do not put HTTP snake_case into the entity just to reduce getter calls.

### Scenario C — Promotional Policy

`PromotionPolicy` checks tier, points, join date, campaign budget, and validity window to determine a discount code. These conditions change per campaign.

**Hint:** Reads many Customer fields, yet **the policy has an independent owner**. Keep the policy or extract pure functions with explicit inputs; do not push into Customer. Test versions, timestamps, and campaign rules.

### Scenario D — Redeeming Points Directly from Multiple Controllers

Both the web API and admin batch compute `points = points - amount` and check `active` before saving; one path forgot to check `suspended`.

**Hint:** Evident Feature Envy and **duplicated invariants**. Centralize redemption in one owner, remove public setters, and test callers and persistence concurrency. Verify whether admin has a separately specified business exception.

### Scenario E — Creating a Shipping Label

`ShippingLabelFormatter` reads `order.shippingAddress` and renders name, street, and postal code according to the carrier's format without modifying Order/Address.

**Hint:** Accesses external data structures, yet **carrier protocol formatting** rightfully belongs to a formatter/adapter. Consider a `RecipientAddress` snapshot to reduce coupling; do not reflexively Move Method to Address.

### Scenario F — Calculating Subtotal from Line Items

`OrderService` iterates `order.lines` to sum `unitPriceVnd × quantity`, and three other services independently compute subtotal over the same unit-price snapshot.

**Hint:** If subtotal is an intrinsic rule of Order, consider `order.subtotalVnd()` or a pure function in the Order module. If prices are fetched from an effective-date pricing system, distinguish **selecting unit prices** from **summing locked prices**. Test formula, units, rounding, and snapshots.

### Scenario G — Application Service Coordinating Multiple Collaborators

`CheckoutService` calls `inventory.reserve()`, `orders.save()`, and `receipts.send()` in order without inspecting collaborators' internals.

**Hint:** This is likely **valid orchestration**, not Feature Envy merely because the service calls multiple objects. Test side-effect ordering, errors, and transactions/compensation. Do not move the entire workflow into the Order entity.

### Scenario H — Helper Reading Multiple Value Object Fields

`GeoUtils` computes distance using `pointA.lat`, `pointA.long`, `pointB.lat`, `pointB.long`; several places currently duplicate the same formula.

**Hint:** Consider moving the calculation to `GeoPoint.distanceTo(other)` or a shared geometry module if this is a stable responsibility of the value object. Test units, coordinate systems, boundary distances, and precision; do not attach the method to an object that does not own coordinates.

### Scenario I — Cross-Aggregate Rule

To transfer credit between accounts A and B, a service must check limits on both accounts and a transaction policy, then commit atomically. Many fields of both A and B are read.

**Hint:** You cannot move the entire flow into **one** account just by counting getters. Keep a **cross-aggregate domain/application service**, letting each account own its own invariants while repository/transactions maintain atomicity. Test races, rollbacks, and authorization.

### Scenario J — Field Change Triggers a Wave of PRs

Whenever the concept of `membershipStatus` changes, point-accrual, redemption, and tier-upgrade services must each update separate conditions; bugs occur from missed spots.

**Hint:** Evidence of **scattered changes** reinforces Feature Envy, Duplicate Code, and Shotgun Surgery suspicions. Find the policy/owner source, unify decisions sharing the same invariant, and avoid merging rules with independent reasons to change.

## 16. Safe Refactoring Workflow in Real Projects

A path from detection to verification:

1. **Scope the suspect function.** Record its hosting class, which collaborators are read/written, what data is used, and the function's business purpose.
2. **Map owners.** Distinguish domain entity, value object, policy, application service, DTO, and adapter; do not rely on names like `Manager` or getter counts.
3. **Check specs and change history.** Is the condition a shared invariant, duplicated across flows, or owned independently?
4. **Define the contract.** Inputs/outputs, exceptions, state mutations, I/O ordering, authorization, persistence schema, public API, and failure cases.
5. **Write tests before changing code.** Valid cases, invalid cases, boundaries, before/after states, and caller contracts.
6. **Extract behavior with a clear owner.** Use Extract Function if needed, then Move Method / Encapsulate Field; do not pull cross-layer I/O into entities.
7. **Migrate callers and adapters.** Preserve HTTP/DB schemas via mappers, replace verified direct writes, and keep compatibility layers if needed.
8. **Run appropriate tests/typechecks/integration checks.** Verify ORM dirty tracking, transactions, optimistic locks, and side effects within the change scope.
9. **Re-check dependency direction.** Does the target entity import SDKs, databases, or formatters? Did it create a Large Class, cyclic dependency, or bloated shared module?
10. **Evaluate maintainability gains.** When a new invariant requirement arrives, do maintainers know exactly where to edit? Have bypass paths been eliminated or controlled?

If two rules currently differ and one contains a bug, determine the **correct specification** before merging them. A Move Method that picks "whichever version looks cleaner" can break intentional behavior in another flow. Separate refactoring from bug fixing whenever scope permits.

## 17. Feature Envy Recognition Checklist

- [ ] Have I described the function's **behavior and business rule** instead of just counting getters?
- [ ] Does the function read many fields of another object **to make decisions about that object itself**, or for mapping/display/orchestration?
- [ ] Are there **state writes to another object** bypassing invariants?
- [ ] Does the accessed object have **natural ownership** of this decision?
- [ ] If the method is moved, will the entity become coupled to DB, HTTP, vendors, or independent policies?
- [ ] Is a rule currently outside the entity truly an **invariant**, or a campaign/price/tax policy with its own lifecycle?
- [ ] Are multiple places copying the same decision, causing **Duplicate Code** or **Shotgun Surgery**?
- [ ] Is there PR/incident evidence that changing a field forces synchronized edits across multiple services?
- [ ] After Move Method, have I applied **Encapsulate Field** and controlled state-mutation paths?
- [ ] Does the application service retain responsibility for **authorization, load/save, and transactions**?
- [ ] Do tests protect **boundary values, exceptions, failure states, and success states**?
- [ ] Do ORMs/serializers/API V1 depend on modified fields or getters?
- [ ] Have **concurrency, lost updates, and idempotency** been evaluated at persistence rather than assuming the entity solves them?
- [ ] Did the move create a Large Class, cyclic dependency, or hide a cross-domain policy inside an entity?
- [ ] Does the new structure reduce **the cost of understanding and changing code**, not just the number of dots?

**Key takeaway:** Feature Envy is **a sign that behavior may live far from the data and invariants it belongs to**. Reading many fields of another class is only a starting point; decisions must rest on **business meaning, reasons to change, ownership, and contracts**. When a service checks and mutates an entity's state directly, Move Method and Encapsulate Field can centralize rules and reduce missed checks. When behavior belongs to a **cross-domain policy, orchestrator, or adapter**, reading external data can be completely legitimate. Verify with tests and context, then move **the right slice of responsibility**—do not move all logic merely to make code look "less coupled."
