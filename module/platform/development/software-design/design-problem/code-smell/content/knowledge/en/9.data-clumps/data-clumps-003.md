# Distinguishing Coincidental Co-Occurrence from a Missing Concept

> **Chapter:** Data Clumps  
> **Topic:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — identifying code smells through context, tests, and metrics; choosing refactorings based on responsibility and maintainability.

In a project, you might see the trio `startAt`, `endAt`, and `timeZone` passed through multiple functions, or `latitude` and `longitude` always sitting side by side in APIs, databases, and domain classes. Such groups suggest **Data Clumps**: related values that may be represented piecemeal while the system lacks a named concept with its own rules and responsibility boundaries.

However, **appearing together is not enough to become an object**. `customerId`, `couponCode`, and `sendEmail` may sit next to each other on a checkout screen simply because the user enters all three when placing an order. That does not prove they share a lifecycle, invariants, or reason to change. Arbitrarily bundling them into `CheckoutData` and passing it everywhere can create a bigger "parameter bag" that hides **Long Parameter List**, increases coupling, and makes business rules harder to locate.

This lesson trains a core design skill: **distinguishing coincidental co-occurrence from semantic cohesion**. That skill helps spot Long Parameter List, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, while deciding when to use **Introduce Parameter Object**, **Extract Class**, **Value Object**, or keep values separate.

After this lesson, you can:

- Identify Data Clumps in parameter lists, fields across multiple classes, DTOs, events, and call chains.
- Ask questions about **definition, invariants, lifecycle, usage, and rule ownership** to verify a missing concept.
- Distinguish a domain Value Object from a request DTO meant solely for data transport.
- Extract a meaningful data clump, move related behavior, and protect caller contracts.
- Write tests for boundary conditions, old/new behavior, mappings, and invalid data.
- Explain when **not** to merge values even if they are frequently passed together.

## 1. What Are Data Clumps?

**Data Clumps** is a code smell that occurs when a related group of values repeatedly appears as independent fields or parameters, especially if the group carries **shared meaning and rules** that have not yet been expressed as an explicit concept.

Common manifestations:

| Location | Symptom | Hypothesis to Verify |
| --- | --- | --- |
| **Function signatures** | `schedule(startMs, endMs, ...)`; `cancel(startMs, endMs, ...)` | Is there a "time interval" concept with shared validity conditions? |
| **Data fields** | Multiple classes share `street`, `city`, `postalCode` | Do they share an Address meaning and validation rules? |
| **DTOs / events** | Messages all contain `amountMinorUnits` and `currency` | Do the two fields represent a unified monetary value? |
| **Repeated validation logic** | Multiple places check `start < end` | Is an invariant scattered? |
| **Caller chains** | A passes multiple values to B, and B forwards the whole set to C | Does the data group need an explicit named contract? |

Not every pair of values traveling together is a smell. A short, clear, locally used `move(x, y)` function can be completely fine. Conversely, `amount` missing its currency unit, `currency` living in another layer, and conversion rules copied across places are strong signals of an inadequately modeled **Money** concept.

### Two Competing Hypotheses

When spotting a group of data, proactively test **both** possibilities:

1. **A missing concept:** the values together describe an entity/value, share validity conditions or behavior, and usually change for the same reason.
2. **Coincidental co-location:** the values are grouped because of one screen, one call, one report, or one orchestration step; each value has its own origin and ownership.

The goal is not to label every clump a defect. The goal is to recognize which groups deserve their own **name, type, and boundary** because doing so makes the code more accurate and easier to change.

## 2. The Meaning Test: Same Concept or Mere Co-Occurrence?

Before creating a class or object, answer these questions:

| Question | Sign of a **Shared Concept** | Sign of **Coincidental Grouping** |
| --- | --- | --- |
| **Definition** | Can name the whole group with a clear domain noun | Can only give generic names like `data`, `info`, `options` |
| **Invariants** | Cross-value constraints exist: `start < end` | Each value is valid independently with no shared rule |
| **Behavior** | Natural calculations/checks require the whole group: `contains`, `duration` | Behavior merely forwards raw data to multiple systems |
| **Lifecycle** | Values are created/finalized/changed together | One value changes for business rule A, another for rule B |
| **Ownership** | One team/policy decides the meaning of the whole group | Values belong to different policies or bounded contexts |
| **Substitutability** | The group can be passed to multiple operations with the same semantics | Features happen to take the same data due to UI design |
| **Boundary conditions** | Every place agrees on error, empty, unit, and bound handling | Different rules apply even though fields look alike |
| **Change impact** | Changing one rule forces editing multiple places operating on the group | When one value changes, the others are unaffected |

**Strong candidate example:** `startAtMs` and `endAtMs` describe the same **delivery window**, must be valid millisecond integers, satisfy `startAtMs < endAtMs`, follow the half-open interval convention `[start, end)`, and have operations `durationMs()`, `contains()`. Those rules can belong to a `DeliveryWindow`.

**Weak candidate example:** `customerEmail`, `discountCode`, and `shouldPrintReceipt` appear together in a checkout form. Email belongs to communication, discount code to promotions, and receipt printing to output options. They can sit together in a use-case request DTO **without forming a domain Value Object with shared invariants**.

### Try Dropping One Element

A practical question: **"If we remove one value from the group, does what remains keep its full meaning?"** A `start` without an `end` usually cannot describe a *complete delivery window*; a longitude alone cannot describe a geographic coordinate. In contrast, a contact email remains meaningful without a discount code.

This is only a **heuristic**, not a formal proof. Valid concepts can have optional fields; conversely, some pairs are always passed together because an external protocol requires it, even though they should not become a domain object.

## 3. Pairs That Look Similar but Should Not Be Merged Blindly

### 3.1. Two Time Ranges May Belong to Different Policies

`campaignStartAt` and `campaignEndAt` describe a **campaign's effective period**; `deliveryStartAt` and `deliveryEndAt` describe a **delivery window promised to a customer**. Both have start/end, yet they may differ:

- Campaigns use dates in the market's local time zone and allow future schedules.
- Deliveries use UTC instants and may enforce minimum/maximum durations and capacity checks.
- Owners and change lifecycles differ.

They could share a **general time-interval type** if both truly follow the same foundational rules, then wrap it in separate domain concepts. Do not force both into a single `DateRange` class crammed with marketing and logistics rules. Sharing technical operations does not imply sharing **business meaning**.

### 3.2. Same Data Type Does Not Mean Same Role

`buyerId`, `recipientId`, and `payerId` may all be UUID strings; sometimes all three point to the same person. They remain three distinct **roles**. Putting them into a generic `PersonIds` manages no invariant if the group only appears together on an invoice.

### 3.3. A DTO Can Validly Group Data Without Being a Domain Model

Example:

```ts
type CheckoutRequest = {
  customerId: string;
  couponCode?: string;
  sendEmail: boolean;
};
```

`CheckoutRequest` is a reasonable data group **for receiving a checkout command**. Yet it does not have to be a domain object responsible for validating coupons, managing emails, and owning customer state. A Request/DTO represents a communication boundary; a domain object or value object represents **responsibilities and rules**. Both have their place, with different levels of encapsulation.

## 4. Case Study: Timestamp Pair of a Delivery Window

A logistics service uses `slotStartAtMs` and `slotEndAtMs` in two tasks:

1. **Delivery fee quote:** needs the delivery window length to pick a fee tier.
2. **Slot reservation:** needs the same two timestamps to create a reservation at a gateway.

Suppose both tasks use the **same definition of a valid delivery window**: timestamps are non-negative integer milliseconds since epoch, with start before end; the interval is **half-open** `[start, end)`. Example pricing logic: windows under one hour have a base fee of `1500` cents, one hour or more cost `2500` cents; priority service adds `700` cents. These are **illustrative rules**, not real pricing/shipping policies.

### 4.1. Before Refactoring: Data and Validation Duplicated in Two Places

```ts
type Priority = "NORMAL" | "PRIORITY";
type Reservation = { reservationId: string };

interface CourierGateway {
  reserve(input: {
    orderId: string;
    slotStartAtMs: number;
    slotEndAtMs: number;
  }): Promise<Reservation>;
}

function quoteDeliveryFeeCents(
  slotStartAtMs: number,
  slotEndAtMs: number,
  priority: Priority
): number {
  if (!Number.isSafeInteger(slotStartAtMs)
      || !Number.isSafeInteger(slotEndAtMs)
      || slotStartAtMs < 0 || slotEndAtMs <= slotStartAtMs) {
    throw new Error("Invalid delivery window");
  }
  const durationMs = slotEndAtMs - slotStartAtMs;
  const baseCents = durationMs < 3_600_000 ? 1500 : 2500;
  return baseCents + (priority === "PRIORITY" ? 700 : 0);
}

async function reserveDeliverySlot(
  orderId: string,
  slotStartAtMs: number,
  slotEndAtMs: number,
  gateway: CourierGateway
): Promise<Reservation> {
  if (!Number.isSafeInteger(slotStartAtMs)
      || !Number.isSafeInteger(slotEndAtMs)
      || slotStartAtMs < 0 || slotEndAtMs <= slotStartAtMs) {
    throw new Error("Invalid delivery window");
  }
  return gateway.reserve({ orderId, slotStartAtMs, slotEndAtMs });
}
```

Both functions duplicate the same check for **two related values**. If the team changes boundary rules for delivery windows, they must update both quoting and reserving; updating only one side can cause **Shotgun Surgery** and inconsistent behavior. This is stronger evidence than merely seeing two parameters side by side.

Even so, `priority` only affects the **fee**; `orderId` and `gateway` are only needed for **reservation**. There is no reason to stuff them into `DeliveryWindow`. Set boundaries around the shared `start/end` rules, keeping separate responsibilities in their appropriate classes/functions.

### 4.2. Modeling the Missing Concept: `DeliveryWindow`

A clearly named Value Object can hold **data along with its invariants and related behavior**:

```ts
class DeliveryWindow {
  private constructor(
    readonly startAtMs: number,
    readonly endAtMs: number
  ) {
    Object.freeze(this);
  }

  static create(startAtMs: number, endAtMs: number): DeliveryWindow {
    if (!Number.isSafeInteger(startAtMs)
        || !Number.isSafeInteger(endAtMs)
        || startAtMs < 0 || endAtMs <= startAtMs) {
      throw new Error("Invalid delivery window");
    }
    return new DeliveryWindow(startAtMs, endAtMs);
  }

  durationMs(): number {
    return this.endAtMs - this.startAtMs;
  }

  contains(atMs: number): boolean {
    return this.startAtMs <= atMs && atMs < this.endAtMs;
  }
}
```

Design decisions in this example:

- `create()` is a **validated construction point**, ensuring TypeScript code using the factory operates on a valid window.
- `durationMs()` is natural behavior of both timestamps; callers no longer repeat the formula.
- `contains()` illustrates the `[start, end)` convention: **inclusive start, exclusive end**.
- `Object.freeze(this)` prevents reassigning instance properties at runtime in this primitive-fields-only example. `readonly` and `private constructor` are primarily compile-time constraints; untrusted data from JavaScript/JSON still needs validation upon entering the system.
- `DeliveryWindow` does **not** own priority selection, order ID, fee policy, or reservation execution: those responsibilities have different reasons to change.

In a complex domain, you might need duration limits, time zones, holidays, or timestamp normalization. Such rules **do not automatically belong** just because a Value Object is created; confirm them with business stakeholders and tests before changing behavior.

### 4.3. Moving Behavior That Uses the Pair to the Named Type

The following two core functions form the new API. They replace the business logic of the old code:

```ts
function quoteFeeForWindowCents(
  window: DeliveryWindow,
  priority: Priority
): number {
  const baseCents = window.durationMs() < 3_600_000 ? 1500 : 2500;
  return baseCents + (priority === "PRIORITY" ? 700 : 0);
}

function reserveWindow(
  orderId: string,
  window: DeliveryWindow,
  gateway: CourierGateway
): Promise<Reservation> {
  return gateway.reserve({
    orderId,
    slotStartAtMs: window.startAtMs,
    slotEndAtMs: window.endAtMs
  });
}
```

If legacy callers need a transition period, you can keep **adapters** with the original positional signatures:

```ts
// Replace the old implementations with these adapters in the same module.
function quoteDeliveryFeeCents(
  slotStartAtMs: number,
  slotEndAtMs: number,
  priority: Priority
): number {
  const window = DeliveryWindow.create(slotStartAtMs, slotEndAtMs);
  return quoteFeeForWindowCents(window, priority);
}

async function reserveDeliverySlot(
  orderId: string,
  slotStartAtMs: number,
  slotEndAtMs: number,
  gateway: CourierGateway
): Promise<Reservation> {
  const window = DeliveryWindow.create(slotStartAtMs, slotEndAtMs);
  return reserveWindow(orderId, window, gateway);
}
```

**Code-reading note:** the "before" and "after" snippets describe alternative versions, not simultaneous declarations of two `quoteDeliveryFeeCents` or `reserveDeliverySlot` functions in the same file. Types, classes, and core functions are reused from earlier snippets.

The quoting adapter **still throws synchronously** when the window is invalid. The reservation adapter is **`async`**, so errors from `DeliveryWindow.create()` become Promise rejections as before. The gateway function is still called only once for valid cases, and never called for invalid cases. These are **behavioral commitments** to test, not assumptions to infer from naming alone.

### 4.4. Data Boundaries Flowing Through Layers

```mermaid
flowchart LR
    A["UI/API: startAtMs, endAtMs"] --> B["Adapter + validation"]
    B --> C["DeliveryWindow"]
    C --> D["Quote: durationMs"]
    C --> E["Reserve: read both timestamps"]
    D --> F["Pricing policy"]
    E --> G["CourierGateway: flat payload"]
```

External APIs and gateways may require two separate fields; **there is no need to change the JSON schema** just because the domain model uses `DeliveryWindow`. Adapters build the domain object at the ingress boundary and flatten it into payloads at the egress boundary. If a public API needs a schema change, that is a contract change requiring separate versioning and testing.

## 5. Verifying via Tests: Invariants, Behavior, and Compatibility

Before extracting, write down observable behaviors and boundary conditions. Do not alter logic by "upgrading validation" when the goal is merely to group data.

| Scenario | Example Outcome | What Must Be Preserved |
| --- | --- | --- |
| `start=0`, `end=1_800_000`, `NORMAL` | Fee `1500` cents | Identical calculation before/after |
| `start=0`, `end=3_600_000`, `PRIORITY` | Fee `3200` cents | **Exact one-hour** boundary and priority surcharge |
| `start=end` | Error `Invalid delivery window` | Do not allow empty window |
| `end<start` | Error `Invalid delivery window` | Do not silently swap timestamps |
| `start` or `end` not a safe integer | Error `Invalid delivery window` | Do not silently round |
| Valid reserve | Payload has `orderId`, `slotStartAtMs`, `slotEndAtMs` | Single gateway call, exact field names |
| Invalid reserve | Promise rejection | Gateway is not called |
| `contains(start)` and `contains(end)` | `true` and `false` | Half-open interval convention |

### 5.1. Unit Tests for the Value Object

The following snippets use **Vitest** and the TypeScript definitions from the example:

```ts
import { describe, expect, it, vi } from "vitest";

describe("DeliveryWindow", () => {
  it("protects boundaries and calculates duration", () => {
    const window = DeliveryWindow.create(1_000, 4_000);
    expect(window.durationMs()).toBe(3_000);
    expect(window.contains(1_000)).toBe(true);
    expect(window.contains(3_999)).toBe(true);
    expect(window.contains(4_000)).toBe(false);
  });

  it.each([
    [0, 0],
    [10, 9],
    [-1, 10],
    [0.5, 10],
    [0, Number.POSITIVE_INFINITY]
  ])("rejects invalid timestamp pair: %s, %s", (start, end) => {
    expect(() => DeliveryWindow.create(start, end))
      .toThrow("Invalid delivery window");
  });
});
```

`contains()` in the example assumes valid finite numeric timestamps; if this is a public API receiving untrusted input, confirm the policy for non-integer inputs and add corresponding checks/tests.

### 5.2. Comparing Old and New APIs

```ts
describe("DeliveryWindow migration", () => {
  it("quotes the same fee via legacy signature and new object", () => {
    const startAtMs = 0;
    const endAtMs = 3_600_000;
    const window = DeliveryWindow.create(startAtMs, endAtMs);

    expect(quoteDeliveryFeeCents(startAtMs, endAtMs, "PRIORITY"))
      .toBe(3200);
    expect(quoteFeeForWindowCents(window, "PRIORITY"))
      .toBe(3200);
  });

  it("reserves with identical payload from both call styles", async () => {
    const reserve = vi.fn(async () => ({ reservationId: "RSV-1" }));
    const gateway: CourierGateway = { reserve };
    const window = DeliveryWindow.create(1_000, 4_000);

    const oldResult = await reserveDeliverySlot(
      "O-1", 1_000, 4_000, gateway
    );
    const newResult = await reserveWindow("O-1", window, gateway);

    expect(oldResult).toEqual({ reservationId: "RSV-1" });
    expect(newResult).toEqual(oldResult);
    expect(reserve).toHaveBeenCalledTimes(2);
    expect(reserve).toHaveBeenNthCalledWith(1, {
      orderId: "O-1",
      slotStartAtMs: 1_000,
      slotEndAtMs: 4_000
    });
    expect(reserve).toHaveBeenNthCalledWith(2, {
      orderId: "O-1",
      slotStartAtMs: 1_000,
      slotEndAtMs: 4_000
    });
  });

  it("does not call gateway when window is invalid", async () => {
    const reserve = vi.fn(async () => ({ reservationId: "RSV-2" }));
    await expect(
      reserveDeliverySlot("O-1", 8_000, 8_000, { reserve })
    ).rejects.toThrow("Invalid delivery window");
    expect(reserve).not.toHaveBeenCalled();
  });
});
```

**Do not call both old and new APIs against a real shipping gateway to "compare"**: two requests may create two reservations. The example uses a **fake gateway** recording calls to avoid real side effects. For external APIs, use contract/integration tests in an isolated environment with appropriate idempotency conditions.

### 5.3. Tests Verify Hypotheses, Not Just Implementation

Tests after grouping are valuable only if they reflect **confirmed business rules**. Questions before sharing `DeliveryWindow`:

- Do both flows follow the `[start, end)` convention, or does one flow use an inclusive end boundary?
- Do both flows share millisecond units, or does one accept seconds?
- Does any flow accept empty windows, open schedules, or unknown values?
- Is pricing data finalized at the same point in time, or is a different snapshot needed?
- Does the new domain object change error types, validation timing, or serialization?

If an answer differs, consider sharing only a **pure calculation** or a base type rather than forcing every flow to use an object with rigid invariants.

## 6. Decision Process: Should You Introduce a Parameter Object / Value Object?

```mermaid
flowchart TD
    A["Observe repeated data group"] --> B["List occurrences and callers"]
    B --> C["Identify meaning, units, lifecycle, owner"]
    C --> D["Find shared invariants and behavior"]
    D --> E{"Truly the same concept?"}
    E -- "No" --> F["Keep separate or use-case DTO"]
    E -- "Unclear" --> G["Read code, PRs, bugs, tests; ask domain experts"]
    G --> C
    E -- "Yes" --> H["Choose object name and boundary"]
    H --> I["Protect behavior with characterization tests"]
    I --> J["Migrate callers incrementally via adapter"]
    J --> K["Test invariants, payloads, errors, persistence"]
    K --> L{"Easier to change design?"}
    L -- "Not yet" --> M["Revisit boundary or keep old approach"]
    L -- "Yes" --> N["Document decision and remove expired aliases"]
```

### Step 1 — Find the Clump and Its Usages

Find field groups appearing across multiple functions, classes, events, or queries. Use **Find References**, call graphs, and text search to gather candidates. Avoid inferring a pair solely from similar names: `startAt` in a promotional campaign and `startAt` in delivery may not belong to the same model.

Keep a brief table:

| Data Group | Where Used | Shared Conditions? | Reason to Change |
| --- | --- | --- | --- |
| `slotStartAtMs`, `slotEndAtMs` | Fee quote, reserve, schedule check | Both form one valid window; `start < end` | Delivery window policy |
| `customerEmail`, `couponCode`, `sendEmail` | Checkout form and DTO | No shared invariant found | Contact, promotion, output option |
| `amountMinorUnits`, `currency` | Payment, refund | Monetary amount must match currency unit | Money and payment policy |

### Step 2 — Name It and State a Falsifiable Hypothesis

For example: "Three places independently check `startAtMs < endAtMs` for delivery windows; they may be missing `DeliveryWindow`. If place A allows end equal to start while place B does not, we must not force shared validation."

Useful names reflect the domain: `DeliveryWindow`, `Money`, `GeoCoordinate`. Names like `Params`, `Payload`, `MiscData` may fit technical DTOs, but usually obscure the **domain rules** we want to encapsulate.

### Step 3 — Gather Evidence from Multiple Sources

| Evidence | Significance | Limitation |
| --- | --- | --- |
| Identical validation conditions | May indicate a duplicated invariant | May be syntactically similar while differing at boundaries |
| Many callers pass the full group of fields | May indicate an unnamed concept | A single use case also often passes unrelated data |
| PR history modifies fields together | May share a reason to change | Large commits easily bundle unrelated tasks |
| Unit/contract tests describing identical behavior | Can confirm meaning and equivalence | Lack of tests does not prove absence of a shared concept |
| Signature length, repetition count, LCOM/coupling | Scopes areas for review | No fixed threshold automatically proves Data Clumps |
| Discussion with domain experts | Clarifies ownership and conventions | Must cross-check against actual behavior and released contracts |

### Step 4 — Choose the Right Representation

| Option | Use When | Watch Out For |
| --- | --- | --- |
| **Value Object** | Has definition, invariants, operations, and value-based identity | Do not cram out-of-context policies; enforce clear immutability |
| **Parameter Object / Request DTO** | Need to clarify signatures or package one use case's data | Do not treat every DTO field as a domain concept |
| **Extract Class / Entity** | Data group has state and behavior changing along a lifecycle | Protect invariants and identity; avoid two sources of truth |
| **Shared pure function** | Only one calculation is identical while domain concepts differ | Do not create heavy classes/abstractions before shared responsibility exists |
| **Keep as-is** | Group co-occurs by coincidence; migration cost exceeds benefit | Can improve parameter names and tests instead of restructuring |

### Step 5 — Refactor Small and Protect Callers

If the new object replaces positional signatures, add an adapter preserving the old API and migrate callers in batches. Watch **expression evaluation order**, defaults, `null`/`undefined`, synchronous errors vs. Promise rejections, and data sent to external services. For persistence, preserve old JSON/DB mappings until schema changes are approved.

### Step 6 — Measure Outcomes and Keep Boundaries Right

Ask after extraction: in how many places is a rule now edited? Do readers understand why the fields belong together? Can tests run more independently? Does the API suffer fewer unit-swapping mistakes? Did it introduce getter/setter-only classes, circular dependencies, or duplicated state? If things did not improve, reconsider the boundary.

## 7. Common Mistakes When "Fixing" Data Clumps

### 7.1. Creating One Giant Object for All Parameters

```ts
type EverythingContext = {
  customerId: string;
  couponCode?: string;
  email: string;
  slotStartAtMs: number;
  slotEndAtMs: number;
  databaseConnection: unknown;
  sendReceipt: boolean;
};
```

The name `EverythingContext` obscures responsibility; places only needing a delivery window now know about the DB connection and email. If groups change independently, this object can turn into a **Large Class / object-level Long Parameter List**. Split by **actual contracts and ownership**, not by a desire to pass "a single parameter".

### 7.2. Merging Two Concepts Just Because Their Shapes Match

A single shared `DateRange` used for promotion schedules, delivery windows, accounting periods, and work sessions soon accumulates flags like `isCampaign`, `includeEnd`, `allowEmpty`. If rules genuinely differ, those flags reveal that the shared class is trying to hold multiple responsibilities. You can keep a shared underlying data type and build **context-specific wrappers**, or keep them completely separate if simpler and clearer.

### 7.3. Moving Fields While Leaving Validation Duplicated

```ts
type DeliveryWindowData = { startAtMs: number; endAtMs: number };

function quote(window: DeliveryWindowData) {
  if (window.startAtMs >= window.endAtMs) throw new Error("Invalid");
}

function reserve(window: DeliveryWindowData) {
  if (window.startAtMs >= window.endAtMs) throw new Error("Invalid");
}
```

This trimmed example still has **two owners of validation**. If the goal is encapsulating invariants, you need a single shared creation/validation point, or a separate validation contract suited for DTOs/system boundaries. Still, do not conclude "DTOs must hold business methods"; keeping wire formats flat and validating at domain boundaries is often right.

### 7.4. Moving Data While Changing Units or Semantics

An old API uses milliseconds while the new class uses seconds; both fields are still named `start`/`end`, yet their values differ. Or the old API allowed an inclusive end while the new class is half-open. That is a **business/contract change**, requiring explicit conversion and tests. Do not label it a "behavior-preserving" refactoring.

### 7.5. Exposing Objects That Can Be Mutated Externally

A Value Object should protect its rules at creation and throughout its lifetime. If a getter returns a mutable array or a method allows updating individual fields independently, callers can break invariants: setting `end` smaller than `start` without validation. For datasets with nested references, shallow `Readonly<T>` and `Object.freeze` do not provide deep immutability; consider defensive copies or truly immutable structures.

### 7.6. Ignoring Temporal Variants, Nulls, and Incomplete States

A form may save `startAt` before the user selects `endAt`. If the domain object requires both, do not fabricate a fake `DeliveryWindow` with `0` just to "pass validation". Keep a separate **draft DTO** holding incomplete input, and construct the Value Object only once inputs are complete and valid. This distinction clearly marks the transition from **data being entered** to a **confirmed concept**.

### 7.7. Changing Storage Structures Unnecessarily

Creating `DeliveryWindow` in code does not require converting a `deliveries(start_ms, end_ms)` table into a JSON column. You can keep the old schema and map to the Value Object in the repository. If an actual schema/event/API change is made, you need a compatibility plan, migrations, contract tests, and verification of historical data.

## 8. How Do Data Clumps Relate to Other Code Smells?

| Code Smell | Connection to Data Clumps | How to Verify |
| --- | --- | --- |
| **Long Parameter List** | Same field set appears in multiple long signatures | Does a named Parameter Object clarify the API? |
| **Duplicate Code** | Invariants/formulas operating on the same field set are repeated | Do places follow the **exact same rule**, including edge cases? |
| **Large Class** | A class holds multiple unrelated field groups and methods | Do the groups have independent reasons to change and different owners? |
| **Feature Envy** | Functions elsewhere repeatedly read `a.start`, `a.end` to derive behavior | Does the calculation belong in the Value Object / appropriate policy? |
| **Shotgun Surgery** | One conceptual change forces editing multiple callers and validators | Is there one shared invariant to centralize, or multiple distinct contracts? |
| **Long Method** | A long flow manipulates/reconstructs the same clump across steps | Can intermediate data be named and pure functions extracted? |

Do not address this smell by automatically applying one pattern. **Data Clumps point out where to ask modeling questions**, rather than dictating a pre-made answer of class, record, tuple, DTO, or service.

## 9. Applied Exercises

### Exercise A — UI Co-Occurrence

A registration screen has `fullName`, `email`, and `marketingConsent`. These fields are sent together in one request. Should you create `PersonalIdentity` with all three fields and a `subscribeMarketing()` method?

**Hint:** Insufficient evidence. Email and name may belong to personal identity, whereas consent has its own lifecycle and audit requirements. A Request DTO makes sense for the screen, while domain boundaries should follow ownership and change rules.

### Exercise B — Two Timestamps

Three functions `quoteSlot(start, end)`, `reserveSlot(start, end)`, and `isWithinSlot(start, end, at)` all check `start < end` in milliseconds using the `[start, end)` convention. What concept would you create, what behavior would you move, and how would you test it?

**Hint:** `DeliveryWindow` or a domain-named interval; encapsulate the timestamp-pair validation, `duration`, and `contains` if semantics match. Test start/end boundaries, invalid numbers, gateway payloads, and legacy signature compatibility.

### Exercise C — Two Date Ranges with Matching Shapes

`DiscountCampaign` has `startDate` and `endDate` in local calendar days; `DeliveryReservation` uses `startAtUtc` and `endAtUtc` in UTC. The team wants to reuse one `DateRange` because both have two timestamps. Do you agree?

**Hint:** Verify units, time zones, boundary conditions, open/empty intervals, and rule ownership first. Technical operations can be shared after normalization, but domain semantics and names should stay distinct; do not force similarity based on a two-field structure alone.

### Exercise D — Inconsistent Validation

After creating `Money(amountMinorUnits, currency)`, one service still checks for non-negative amounts while another allows negative amounts to represent refunds. How do you reconcile them?

**Hint:** Distinguish **monetary value** from **use-case rules**. Negative values may be valid for a general monetary type yet invalid for a specific payment request. Do not bake "non-negative" into `Money` if it unintentionally forbids valid business cases; use `PositiveAmount` or validation at the payment boundary.

### Exercise E — Metrics for Refactoring Decisions

A tool flags 18 repeated field pairs; only one pair has a history of missed updates when rules changed, while the others belong to stable reporting DTOs. Which pair do you prioritize and why?

**Hint:** Prioritize the case with a clear concept, missed-update defects, and testable contracts. Repetition count is a screening signal, not a guaranteed ranking of benefit.

### Note-Taking Template for Distinguishing Data Clumps

```text
Suspect group:        slotStartAtMs + slotEndAtMs
Context:              Delivery slot reservation
Occurrences:          Fee quote, reserve, availability check
Concept name:         DeliveryWindow
Units:                Epoch milliseconds, safe integers
Invariants:           0 <= start < end; interval [start, end)
Shared behavior:      durationMs, contains
Rule owner:           Delivery window policy
Counter-evidence:     Flows accepting different bounds or incomplete drafts
Excluded from group:  orderId, priority, notificationEmail, gateway
Candidate refactor:   Value Object + legacy signature adapter
Protective tests:     Boundaries, invalid values, fees, payloads, Promise rejection
Success criteria:     Single invariant owner, clear callers, no extra coupling
```

## Key Takeaways

**Data Clumps are worth addressing when values that travel together genuinely form a concept with shared meaning, invariants, or behavior.** Seek evidence from usages, reasons to change, validation rules, tests, and history; proactively look for counter-examples to avoid bundling data that merely co-occurs in a single use case. Only once boundaries are clear should you pick a **Parameter Object, Value Object, Extract Class, or pure function**, move related data and behavior together, and verify before/after contracts. The aim is to help readers see **which values belong together and why**, while reducing rule drift and maintenance risk without adding a meaningless data-bag object.
