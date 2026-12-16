# Keeping Conditional Structures When Cases Are Few, Clear, and Stable

During a code review, a developer sees `switch (deliveryMode)` with three branches: `PICKUP`, `STANDARD`, and `EXPRESS`. They suggest replacing it with `DeliveryStrategy`, three subclasses, a factory, and dependency injection because they heard "many conditionals are a code smell." Yet those delivery options are stable, each branch only describes a few values, and all behavior sits neatly inside one readable function. Replacing the whole thing with a polymorphism system could force maintainers to open multiple files just to change a single fee.

That is why **Repeated Conditionals** must be diagnosed in context. An `if/else` or `switch` structure **is not inherently a problem**. Risk arises when **the same type/status decision repeats in multiple places, branches keep growing, rules scatter, or every variant requires editing dozens of files**. Conversely, with **few cases, high clarity, one location, and low churn**, keeping explicit conditionals can be the simplest and right design.

This lesson belongs to the **Repeated Conditionals** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module trains identifying **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verifying with **context, tests, and metrics** before choosing refactorings rather than making mechanical edits. This lesson focuses on **deciding when to keep conditional structures**, when simply centralizing a rule suffices, and when Strategy, State, or polymorphism are actually needed.

## Learning Objectives

After this lesson, you can:

1. Distinguish **a clear conditional** from **a repeated and scattered decision**.
2. Evaluate branch count, stability, ownership, co-change, and reading cost.
3. Write `if`/`switch` statements that are **explicit, exhaustive, and input-validated**, without silent fallbacks.
4. Keep a few-case policy in **one function or small lookup table** when that is the right design.
5. Use specification tests, boundary tests, change history, and maintenance evidence to **defend a decision not to refactor**.
6. Recognize signals to re-evaluate: multiple sites editing together, branches holding side effects, variants with independent lifecycles, or real extension points.

## 1. Conditionals Express Decisions, Not Design Flaws

`if` and `switch` are normal control constructs. They express a finite choice directly:

~~~typescript
function isEligibleForWelcomeGift(orderCount: number): boolean {
  return orderCount === 0;
}

function greetingForLocale(locale: "vi" | "en"): string {
  if (locale === "vi") return "Xin chào";
  return "Hello";
}
~~~

There is no obvious benefit in creating `GreetingStrategyFactory` and two classes just to return two strings. If the function's contract is two fixed languages and branches are easy to read, `if` reveals **intent and all options** right at the site.

At the same time, conditionals warrant investigation if their rules **are duplicated**:

~~~typescript
// One place determines the fee.
if (mode === "EXPRESS") feeVnd = 60_000;

// Another place checks mode on its own to infer the same fee.
if (mode === "EXPRESS") expectedFeeVnd = 60_000;

// Another job also keeps a copy of the fee schedule.
if (mode === "EXPRESS") reportFeeVnd = 60_000;
~~~

In this example, the question is not "are there three `if`s?", but: **do these three places implement the same fee schedule under the same effective version and must they change in sync?** If yes, the issue is **duplicated business knowledge and scattered responsibility**. The first fix may simply be **one shared fee function**, not polymorphism yet.

### 1.1. Distinguishing Three Commonly Confused Forms

| Situation | Observation | Core question |
| --- | --- | --- |
| **A local conditional** | One `if` or `switch` inside one operation | Can a reader understand the entire decision on the spot? |
| **Similar conditionals in multiple places** | Several `switch`es checking `mode`/`type` | Do they share **the same rule** or just classification data? |
| **Variants with independent behaviors** | Each branch has its own workflow, dependencies, and errors | Should those behaviors be isolated by type? |

There is no rule mandating turning **every `switch`** into Strategy. Nor is there a rule that **fewer than three branches** is always safe: two branches containing hundreds of lines and different transactions may still need responsibility splitting.

## 2. Criteria for Keeping `if`/`switch` Instead of Replacing with Abstraction

Keeping a conditional structure is an **intentional design decision** when these signals are confirmed:

| Criterion | Signals favoring **keeping conditionals** | Signals requiring **refactoring evaluation** |
| --- | --- | --- |
| **Case count** | Small, finite, well-defined, and easy to read | Variants grow rapidly or register dynamically |
| **Branch size** | Each branch is short with virtually no side effects | Long branches with distinct I/O steps/errors |
| **Rule ownership** | Same team and one clear contract | Types have different owners, release schedules, or dependencies |
| **Change frequency** | Rarely changes per history and known requirements | Branches added/edited every sprint |
| **Dispersion scope** | One place decides and others call it | Multiple modules must remember to edit the same `switch` |
| **Branch exhaustiveness** | Clear union/enum handling all cases | `if` chains using magic strings with unpredictable fallbacks |
| **Infrastructure boundaries** | Pure function or small decision inside a use case | Each type has its own gateway/transaction/handler |
| **Extension contract** | No plugins or external callers needing runtime selection | Plugin API exists with dynamically loaded implementations |
| **Navigation cost** | One file suffices to read the rule | Abstraction helps isolate genuinely large behavior blocks |

"Few, clear, stable" is **semantic**. "Few" means few enough for a reader to audit all cases in one spot. "Clear" means named cases with non-contradictory conditions. "Stable" means evidence about scope and reasons to change—**not a promise that business rules will never change**.

### 2.1. Three Quick Questions Before Review

1. If a new case is added, does the team edit **one predictable location** or search for multiple copies?
2. If keeping the `switch`, can tests easily prove **every branch and boundary condition**?
3. If replacing with Strategy/hierarchy, do we reduce any real risk, or merely add files, factories, and wiring?

When a simple `switch` has one owner, one spec source, full tests, and no real extension points, keeping it is usually low-cost and transparent.

## 3. Running Example: Three Fixed Delivery Methods

Suppose a store has exactly three options in its current delivery contract:

- `PICKUP`: customer picks up; **0 VND** fee, no delivery days, no shipping address required.
- `STANDARD`: regular delivery; **30,000 VND** fee, estimated **3 days**, address required.
- `EXPRESS`: express delivery; **60,000 VND** fee, estimated **1 day**, address required.

This is an **illustrative lesson specification**, not a real product's rules. Fees belong to one **fixed policy version** in the example, independent of tenant, weight, region, or date. If a real app includes those factors, put them into the contract and data lookup rather than reusing this table verbatim.

### 3.1. Goal of the Model

The system needs one function supplying delivery option details so the quoting screen and order-creation step use **the same policy**. We do not need a carrier factory, plugins, or per-type instantiated objects. An explicit `switch` can suffice.

~~~typescript
type DeliveryMode = "PICKUP" | "STANDARD" | "EXPRESS";

type DeliveryTerms = Readonly<{
  feeVnd: number;
  estimatedDeliveryDays: number | null;
  requiresAddress: boolean;
}>;

function assertNever(value: never): never {
  throw new Error("Unsupported delivery mode: " + String(value));
}

function deliveryTermsFor(mode: DeliveryMode): DeliveryTerms {
  switch (mode) {
    case "PICKUP":
      return {
        feeVnd: 0,
        estimatedDeliveryDays: null,
        requiresAddress: false
      };
    case "STANDARD":
      return {
        feeVnd: 30_000,
        estimatedDeliveryDays: 3,
        requiresAddress: true
      };
    case "EXPRESS":
      return {
        feeVnd: 60_000,
        estimatedDeliveryDays: 1,
        requiresAddress: true
      };
    default:
      return assertNever(mode);
  }
}
~~~

This function has three **non-overlapping** branches, each returning a record of the same shape. Readers immediately see the policy table. `estimatedDeliveryDays: null` means **delivery days do not apply** for `PICKUP`, unlike 0 which could be misread as instant delivery. `requiresAddress` states another decision belonging to the delivery method itself.

### 3.2. Why Keeping Conditionals Here Makes Sense

- **Finite types:** three options declared via union.
- **Behavior is simple data/logic:** no three separate infrastructure workflows.
- **Single rule source:** fee, timeline, and address requirement for each `DeliveryMode` live in one clearly owned function.
- **No dynamically loaded variants:** no need for a registry looking up classes by name.
- **Uniform output:** all callers receive `DeliveryTerms`, without depending on a specific variant's implementation.
- **Easy to test:** one fixture per mode, plus boundary invalid-data tests.

A **typed lookup table** version can also fit a data-only policy; see Section 7. `switch` was chosen here because this lesson highlights **keeping conditional structures**.

### 3.3. Quoting Function Reusing the Single Policy Source

~~~typescript
type OrderQuote = Readonly<{
  subtotalVnd: number;
  deliveryFeeVnd: number;
  totalVnd: number;
  estimatedDeliveryDays: number | null;
  requiresAddress: boolean;
}>;

function quoteOrder(
  subtotalVnd: number,
  mode: DeliveryMode
): OrderQuote {
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new Error("Invalid subtotal in VND");
  }

  const terms = deliveryTermsFor(mode);
  const totalVnd = subtotalVnd + terms.feeVnd;
  if (!Number.isSafeInteger(totalVnd)) {
    throw new Error("Total exceeds safe integer range");
  }

  return {
    subtotalVnd,
    deliveryFeeVnd: terms.feeVnd,
    totalVnd,
    estimatedDeliveryDays: terms.estimatedDeliveryDays,
    requiresAddress: terms.requiresAddress
  };
}
~~~

`quoteOrder` does not open three branches to calculate fees itself. It **calls one verified policy function**. This function only sums subtotal and fee; it does not save orders, call carriers, or reserve inventory. Validating unit prices and quantities into `subtotalVnd` is another boundary; the example only checks the integer range passed in.

**What to verify in a real product:** are totals and fees snapshotted onto the order on creation, or is checkout allowed to recalculate against the current rate card? If policies are versioned with price-lock commitments, calling `deliveryTermsFor(mode)` at two different times is not enough to preserve quotes.

## 4. Exhaustive Switch: Clarity Does Not Mean Ignoring New Cases

Keeping conditionals does not mean using `default: return 0` so every strange input silently picks an option. For domain data with a finite case set, express **exhaustiveness**.

### 4.1. `never` Helps Detect Added Types in Source Code

In the example above, `assertNever(mode)` in `default` accepts a `never` parameter. Under proper TypeScript typechecking when the union has only three values, the compiler confirms all three cases are handled.

If the union expands:

~~~typescript
type DeliveryMode =
  | "PICKUP"
  | "STANDARD"
  | "EXPRESS"
  | "SAME_DAY";

// If deliveryTermsFor()'s switch still has only the three old cases,
// mode in default still has the possible value "SAME_DAY".
// Calling assertNever(mode) triggers a typecheck error.
~~~

That is an **intentional alarm**: when a new valid option is added, the editor is forced to review related logic. It neither auto-generates policy for `SAME_DAY` nor guarantees runtime inputs are valid.

### 4.2. API Inputs Are Untrusted Runtime Data

An HTTP request can send `"DRONE"` even if TypeScript omits it. `as DeliveryMode` is only a compile-time assertion, **not** JSON validation.

~~~typescript
function parseDeliveryMode(raw: unknown): DeliveryMode {
  if (
    raw === "PICKUP" ||
    raw === "STANDARD" ||
    raw === "EXPRESS"
  ) {
    return raw;
  }
  throw new Error("Invalid delivery mode");
}

const body: unknown = { delivery_mode: "EXPRESS" };
if (
  typeof body === "object" &&
  body !== null &&
  "delivery_mode" in body
) {
  const mode = parseDeliveryMode(body.delivery_mode);
  const quote = quoteOrder(200_000, mode);
  // quote.totalVnd === 260_000
}
~~~

The snippet only illustrates a parser; real HTTP handlers also need schema validation, authentication, error mapping, and explicit input types. If API V1 already commits to a specific error format, adding a parser must **preserve that contract's error shape** or follow an intentional versioning plan.

### 4.3. Do Not Abuse `default` in Business Logic

~~~typescript
function deliveryFeeUnsafe(mode: string): number {
  switch (mode) {
    case "STANDARD":
      return 30_000;
    case "EXPRESS":
      return 60_000;
    default:
      return 0; // A new mode or typo silently becomes free pickup.
  }
}
~~~

A silent `default` can turn invalid data into a wrong business decision. In the example, free `PICKUP` must be an **explicit case**, while unknown modes are handled per contract. Not every switch must throw: a fallback can be an **intentional policy** (such as a fallback UI language), yet it must be named, verified, and tested.

## 5. Clear Conditionals Also Need Correct Order and Precedence

With `if/else if`, branch order can carry meaning. If conditions **overlap**, writing `if`s without clarifying precedence easily causes misunderstandings.

~~~typescript
type Customer = Readonly<{
  active: boolean;
  tier: "STANDARD" | "GOLD";
  points: number;
}>;

function qualifiesForGoldBenefit(customer: Customer): boolean {
  return (
    customer.active &&
    customer.tier === "GOLD" &&
    customer.points >= 500
  );
}
~~~

Three conditions form **one eligibility concept**, not needing Strategy. A policy-named function shows callers its intent. Yet the name must be accurate: if there are also sales-channel or effective-date limits, `qualifiesForGoldBenefit` may be missing conditions and require checking the spec.

### 5.1. Guard Clauses Reduce Nesting

~~~typescript
function allowedDiscountPercent(customer: Customer): number {
  if (!customer.active) return 0;
  if (customer.tier !== "GOLD") return 0;
  if (customer.points < 500) return 0;
  return 10;
}
~~~

Guard clauses fit when all early-rejected branches share **the same contract outcome**. It can be easier to read than:

~~~typescript
function discountPercentNested(customer: Customer): number {
  if (customer.active) {
    if (customer.tier === "GOLD") {
      if (customer.points >= 500) {
        return 10;
      }
    }
  }
  return 0;
}
~~~

Both examples are equivalent under the **illustrative spec**. Yet if each rejection branch must return **a distinct error code** or write an audit log, collapsing them into `return 0` loses information. Changing conditional form must still preserve real contracts.

### 5.2. Do Not Turn Independent Branches into an Incorrect `else if`

~~~typescript
// Both effects can happen together; they are not mutually exclusive options.
if (order.requiresInvoice) {
  scheduleInvoice(order);
}
if (order.sendReceipt) {
  scheduleReceipt(order);
}
~~~

Changing the second `if` to `else if` to "have only one path" **alters behavior** whenever both flags are true. When keeping or simplifying conditionals, distinguish **mutually exclusive choices** from **independent conditions**.

## 6. When Do Repeated Conditionals Actually Pose a Risk?

Consider a system where three places **independently implement the same fee table**:

~~~typescript
function feeInPreview(mode: DeliveryMode): number {
  if (mode === "PICKUP") return 0;
  if (mode === "STANDARD") return 30_000;
  return 60_000;
}

function feeInCheckout(mode: DeliveryMode): number {
  switch (mode) {
    case "PICKUP": return 0;
    case "STANDARD": return 30_000;
    case "EXPRESS": return 60_000;
  }
}

function feeInReport(mode: DeliveryMode): number {
  return mode === "EXPRESS"
    ? 60_000
    : mode === "STANDARD" ? 30_000 : 0;
}
~~~

Each function is short and has only three cases. Yet if **all three express the same fee schedule for one effective period**, raising EXPRESS from 60,000 to 65,000 VND forces finding three places. Missing one causes preview, checkout, and reports to disagree.

The diagnosis here is **one duplicated rule**, not "all conditionals are bad". The smallest solution can be:

~~~typescript
function feeInPreview(mode: DeliveryMode): number {
  return deliveryTermsFor(mode).feeVnd;
}

function feeInCheckout(mode: DeliveryMode): number {
  return deliveryTermsFor(mode).feeVnd;
}

function feeInReport(mode: DeliveryMode): number {
  return deliveryTermsFor(mode).feeVnd;
}
~~~

If those wrappers are internal-only without separate contracts, callers can call `deliveryTermsFor()` directly and drop redundant forwarding layers. If the three names are stable APIs, keeping wrappers as adapters makes sense. **You do not need a subclass per mode** to fix a duplicated fee table.

### 6.1. When Do Three Similar Conditionals Not Share One Rule?

Another example:

~~~typescript
function grantsFreeShipping(subtotalVnd: number): boolean {
  return subtotalVnd >= 500_000;
}

function needsPurchaseApproval(amountVnd: number): boolean {
  return amountVnd >= 500_000;
}
~~~

Two `if`s may share a threshold yet belong to **promotions** and **procurement approval** managed by different departments. They can change independently. Merging them into `isImportantAmount()` merely for matching expressions creates improper coupling.

Therefore, **do not merge every conditional that looks similar**. Check whether they share **specification source, purpose, version, and reason to change**.

## 7. Keep Switch or Use a Lookup Table?

For a small set of pure data cases, a **typed lookup table** can also be clear. Both approaches are peer choices, not a hierarchy where "tables are always cleaner than switches".

~~~typescript
const deliveryTermsByMode: Record<DeliveryMode, DeliveryTerms> = {
  PICKUP: {
    feeVnd: 0,
    estimatedDeliveryDays: null,
    requiresAddress: false
  },
  STANDARD: {
    feeVnd: 30_000,
    estimatedDeliveryDays: 3,
    requiresAddress: true
  },
  EXPRESS: {
    feeVnd: 60_000,
    estimatedDeliveryDays: 1,
    requiresAddress: true
  }
};

function deliveryTermsFromTable(
  mode: DeliveryMode
): DeliveryTerms {
  return deliveryTermsByMode[mode];
}
~~~

`Record<DeliveryMode, DeliveryTerms>` makes TypeScript require keys for the whole union at typecheck time. Still, the table above is a mutable runtime object if exposed carelessly; `Readonly` on `DeliveryTerms` values does not **deep-freeze** the structure. A real implementation can restrict exports, use `Object.freeze` when needed, or create appropriate snapshots.

### 7.1. Choosing Tools by the Nature of the Decision

| Form | Fits when | Watch out for |
| --- | --- | --- |
| **`if` / guard clauses** | A few direct conditions with priority or early exit | Overlapping conditions, side effects, order changes |
| **Exhaustive `switch`** | Classifying a finite union/enum with enumerable cases | Error-swallowing `default`, same switch copied across places |
| **Lookup table** | Each type maps to small values or configs of uniform shape | Mutable tables, missing keys, rules outgrowing pure data |
| **Named policy function** | Same rule shared across multiple flows | Overly generic names, merging two independent rules |
| **Strategy/State/polymorphism** | Variants have genuinely independent behaviors, dependencies, or lifecycles | Boilerplate for nonexistent variants; logic scattered across files |

For the delivery example, `deliveryTermsFor` using either a switch or a static table makes sense. Converting a switch to a map **does not solve a new code smell on its own** when both live in one clear, well-tested spot.

### 7.2. Do Not Turn Static Data into a Plugin System

~~~typescript
// Likely overkill for three fixed records:
interface DeliveryStrategy {
  calculateFeeVnd(): number;
  estimatedDays(): number | null;
}

// Then add three classes, a factory, a registry, and dependency injection...
~~~

Without runtime-swappable handlers or distinct workflows, the new abstraction only adds **navigation and wiring cost**. That can be **Speculative Generality/Premature Generalization**, not proof that code is "more OOP" and therefore better.

## 8. Evidence of Stability: Beyond Counting Today's Cases

Assessing "few, clear, stable" should rely on evidence from requirements and history. A three-branch `switch` whose policy changes weekly can be harder to maintain than an eight-branch switch unchanged for years.

### 8.1. Short Investigation Note

~~~text
Component: deliveryTermsFor(DeliveryMode)
Cases: PICKUP / STANDARD / EXPRESS

Rule source:
- Delivery rate card owned by one operations team
- Same version applies to quote and checkout per contract

Current state:
- 3 short branches, pure function, no I/O
- No plugins or dynamically registered variants
- Callers share one policy source

To verify:
- In the observed period, how often did rates change, and from what tickets?
- Are there cases depending on region, weight, or tenant?
- Does quote lock a snapshot or does checkout recalculate with new fees?
- Do external clients depend on the current response format?

Tentative decision:
- Keep exhaustive switch and test each mode
- Revisit if multiple workflows or scattered branches emerge
~~~

Do not turn such a note into an assertion without gathering real evidence. When data is incomplete, reviewers can note **"keep current structure; verify extension conditions before designing Strategy"** instead of prematurely declaring every variant stable.

### 8.2. Signals from Change History and Operations

| Evidence | Value during evaluation | Limitation |
| --- | --- | --- |
| Recent PRs on the same policy | Did changes often force editing multiple switches together? | Formatting or rename PRs do not prove rule churn |
| Bugs from missing a case | Strong sign of scattered edits | Zero logged bugs does not prove safety |
| Requests from domain owners | Are new methods planned or old types deprecated? | Uncommitted ideas do not justify a plugin framework |
| Variant expansion frequency | Does the real option set grow steadily? | Do not extrapolate from two rare additions |
| Callers and switch locations | Cost of changing a policy | Many callers of one shared function does not mean multiple rule sources |
| Branch length/complexity | Is behavior large enough to isolate? | Short branches can still be critical if handling auth/transactions |
| API or integration docs | Do variants form a public contract? | Searching one repo can miss external consumers |
| Branch and boundary test coverage | Are committed choices protected? | Passing tests do not prove two rules share ownership |

No fixed quantitative threshold is needed to allow a `switch`. Metrics are **investigation leads**, not a verdict.

## 9. When Are Multiple Branches a Reason to Re-Evaluate?

There are legitimate situations to transition from conditionals to another structure. What matters is basing it on **problems that have materialized**, not applying patterns blindly.

### 9.1. Each Type Starts Developing Its Own Workflow

Suppose notifications initially only chose a display string for `EMAIL` or `SMS`. One `if` sufficed. Later, `EMAIL` needs HTML rendering and provider-specific retries, `SMS` needs segmentation, quotas, and distinct error rules, and `PUSH` needs token lifecycles. Branches now have **distinct dependencies and side effects**.

~~~typescript
type Notification = {
  recipient: string;
  message: string;
};

type NotificationChannel = "EMAIL" | "SMS";

interface Sender {
  send(notification: Notification): Promise<void>;
}

type SenderByChannel = Readonly<{
  EMAIL: Sender;
  SMS: Sender;
}>;

class NotificationDispatcher {
  constructor(private readonly senders: SenderByChannel) {}

  send(
    channel: NotificationChannel,
    notification: Notification
  ): Promise<void> {
    return this.senders[channel].send(notification);
  }
}
~~~

Here there is **a real reason** to split implementations because senders have independent workflows. `NotificationDispatcher` still performs a short map lookup; the abstraction isolates **genuinely different behavior**, not a slogan of "delete all conditionals". Ensure sender initialization, error mapping, and retries preserve the contract.

### 9.2. Rules Scattered Across Systems

When pricing, reporting, and checkout each keep the same `switch`, rate adjustments can trigger **Shotgun Surgery**. Before building polymorphism, consider **centralizing the policy source or versioned configuration**. Moving the switch to one place may already solve the root cause.

### 9.3. Types Have Independent Release Lifecycles

If each type has its own owning team, external plugins, or deploys without touching core, a registry/port/interface can deliver real value. In that case, editing a core union and switch per added type **conflicts with extensibility requirements**. Yet this applies only when plugin contracts or independent deployment needs **already exist**.

### 9.4. Branch Details Obscure Intent

A three-case switch where each case holds many steps, nested ifs, and I/O calls can become a **Long Method**. You can use **Extract Function/Method** for each flow while keeping the orchestrating switch:

~~~typescript
async function fulfill(
  mode: DeliveryMode,
  order: Order
): Promise<void> {
  switch (mode) {
    case "PICKUP":
      return prepareStorePickup(order);
    case "STANDARD":
      return scheduleStandardDelivery(order);
    case "EXPRESS":
      return scheduleExpressDelivery(order);
    default:
      return assertNever(mode);
  }
}
~~~

This illustrative snippet assumes `Order` and the three handler functions already exist. They may differ in side effects, transactions, and errors; hence **extracting functions** alone does not prove they can become a uniform Strategy. Once split, if flows genuinely need separate injected handlers, evaluate the next abstraction level then.

### 9.5. When State Branches Violate Invariants

An entity with `DRAFT`, `ISSUED`, `CANCELLED` does not automatically need the State pattern. Yet if transition logic is scattered across services—allowing `CANCELLED → ISSUED` in one place and rejecting it elsewhere—the problem is **scattered state invariants**. You can place `invoice.issue()` on the entity, use a state-transition table, or adopt the State pattern when complex; pick the least complex option that protects the contract.

## 10. Distinguishing Repeated Conditionals from Other Code Smells

| Smell | Sign that may co-occur with conditionals | Separate diagnosis needed |
| --- | --- | --- |
| **Duplicate Code** | Multiple functions copy the same case table and fee values | Is the exact same policy/version duplicated? |
| **Shotgun Surgery** | Adding a type forces editing multiple controllers, workers, reports | Are there mandatory multi-site edits prone to omission? |
| **Long Method** | A switch has long cases containing multiple processing phases | Which steps should separate by intent and side effects? |
| **Large Class** | One class holds switches for unrelated responsibilities | Are there multiple reasons to change and low cohesion? |
| **Feature Envy** | A branch's logic continually reads another object's data | Should behavior live on the entity, policy, or application service? |
| **Primitive Obsession** | Conditionals use magic strings, unitless numbers | Are enums/unions/value objects needed to express invariants? |
| **Speculative Generality** | A simple `switch` replaced by hypothetical factories/registries/plugins | Is there real extension demand justifying the cost? |
| **Divergent Change** | One class changes for unrelated requirement groups | Are multiple responsibilities mixed even with few branches? |

Two phenomena can coexist without proving one another. A six-case `switch` can still be crystal clear, whereas two short `if`s checking permissions in multiple endpoints can cause severe bugs when one site is forgotten.

## 11. Tests Justify the Choice to Keep Conditionals

A decision to "keep a simple structure" is far more convincing when every case and critical invariant **is protected by expected behavior**.

### 11.1. Contract Tests for Three Delivery Methods

Vitest example; assumes `deliveryTermsFor`, `quoteOrder`, and types from Section 3 are imported from the app module:

~~~typescript
import { describe, expect, it } from "vitest";

describe("deliveryTermsFor", () => {
  it("PICKUP has no fee or delivery days", () => {
    expect(deliveryTermsFor("PICKUP")).toEqual({
      feeVnd: 0,
      estimatedDeliveryDays: null,
      requiresAddress: false
    });
  });

  it("STANDARD uses 30,000 fee and 3 days", () => {
    expect(deliveryTermsFor("STANDARD")).toEqual({
      feeVnd: 30_000,
      estimatedDeliveryDays: 3,
      requiresAddress: true
    });
  });

  it("EXPRESS uses 60,000 fee and 1 day", () => {
    expect(deliveryTermsFor("EXPRESS")).toEqual({
      feeVnd: 60_000,
      estimatedDeliveryDays: 1,
      requiresAddress: true
    });
  });
});
~~~

Three tests check **specified expectations** rather than comparing `deliveryTermsFor()` against another function calling it. Writing only `previewFee(mode) === checkoutFee(mode)` lets both stay wrong together.

### 11.2. Testing Quote Logic, Units, and Boundaries

~~~typescript
describe("quoteOrder", () => {
  it("adds STANDARD fee exactly once", () => {
    expect(quoteOrder(200_000, "STANDARD")).toEqual({
      subtotalVnd: 200_000,
      deliveryFeeVnd: 30_000,
      totalVnd: 230_000,
      estimatedDeliveryDays: 3,
      requiresAddress: true
    });
  });

  it("PICKUP keeps subtotal unchanged", () => {
    expect(quoteOrder(200_000, "PICKUP").totalVnd)
      .toBe(200_000);
  });

  it("rejects invalid subtotal", () => {
    expect(() => quoteOrder(-1, "EXPRESS")).toThrow();
    expect(() => quoteOrder(Number.NaN, "EXPRESS")).toThrow();
    expect(() => quoteOrder(1.5, "EXPRESS")).toThrow();
    expect(() => quoteOrder(
      Number.MAX_SAFE_INTEGER, "EXPRESS"
    )).toThrow();
  });
});
~~~

The `Number.MAX_SAFE_INTEGER` case catches overflow when adding the fee. `0` is not "fee missing" but a **valid value** for `PICKUP`. For monetary amounts exceeding safe integers, real systems may need decimal strings, `bigint`, or a dedicated money library; changing representation is a separate contract change.

### 11.3. Testing the Parser at Runtime Boundaries

~~~typescript
describe("parseDeliveryMode", () => {
  it("accepts every published value", () => {
    expect(parseDeliveryMode("PICKUP")).toBe("PICKUP");
    expect(parseDeliveryMode("STANDARD")).toBe("STANDARD");
    expect(parseDeliveryMode("EXPRESS")).toBe("EXPRESS");
  });

  it("does not mistake unknown values for PICKUP", () => {
    expect(() => parseDeliveryMode("DRONE")).toThrow(
      "Invalid delivery mode"
    );
    expect(() => parseDeliveryMode(null)).toThrow();
    expect(() => parseDeliveryMode(1)).toThrow();
  });
});
~~~

If a public API commits to specific error codes, HTTP contract tests should verify status codes and response bodies rather than relying on the example's `Error`. Also protect the data type of `delivery_mode` and fallback rules if the product intentionally supports fallbacks.

### 11.4. When Editing a Branch, What to Test First?

| Change type | Tests/checks to have | Risk if missing |
| --- | --- | --- |
| Change a fee rate | Fixture for that mode, quote, and price snapshot if applicable | Quote, checkout, and invoices diverge |
| Add a mode | Parser, exhaustive switch, API schema, and all consumers | New mode falls back or is skipped elsewhere |
| Change discount condition | Just below / at / above threshold, active/inactive | `>` and `>=` swapped |
| Extract case into helper | Return value, errors, and side-effect ordering | Evaluation timing shifts or `await` dropped |
| Convert to Strategy | Correct handler routing, errors, DI scope, and contracts | Wrong selection, behavior drift across variants |
| Remove duplicate code | Test shared policy version across relevant callers | Moving shared logic breaks a valid exception |

Typechecks and tests are valuable, yet **cannot prove business rules are right** if expected fixtures were derived from the implementation. Cross-check with requirements and the policy owner.

## 12. Verifying Maintainability Instead of Chasing Line Counts

Compare two designs:

| Aspect | Keep small switch | Convert to Strategy/hierarchy |
| --- | --- | --- |
| Where all cases are read | One function | Interface + classes + factory/registration |
| Adding one case | Add case, update union/validator/tests | Add implementation, register handler, update contracts/tests |
| Changing one fee | Edit one case and policy fixture | Edit one class and fixture, possibly wiring |
| Each type needs own dependencies | Switch path may bloat | Isolating dependencies per handler can help |
| External plugins/consumers | Often requires changing core code | Registry allows extending without editing core if contract is real |
| Cognitive cost today | Low if few branches and pure data | Higher if abstraction lacks real demand |

This table is a **qualitative comparison**, not measurements from a specific project. Its goal is clarifying **trade-offs**. Increasing or decreasing line count does not determine better design. A readable `switch` that violates authorization is still wrong; an interface with one implementation protecting a real payment provider can still be right.

### 12.1. A Simple Cost Model

You can think along two sides:

\[
C_{\text{keep conditionals}} =
C_{\text{read cases}} +
C_{\text{edit cases}} +
C_{\text{dispersion risk}} +
C_{\text{test}}
\]

\[
C_{\text{polymorphism}} =
C_{\text{navigation}} +
C_{\text{wiring}} +
C_{\text{contract change}} +
C_{\text{variant tests}}
\]

When real plugins or per-type dependencies exist, polymorphism also brings a **behavior isolation benefit** to weigh. Do not assign arbitrary weights or scores to claim a mathematical verdict. Use the model to force the team to state **cost sources and evidence**.

### 12.2. Context-Aware Measurements

- **Edit sites for a real ticket:** did one PR update one policy or five copies of a `switch`?
- **Steps to locate behavior:** can a newcomer find the formula in one clear spot?
- **Branches with substantively different behavior:** do all return records, or does each have separate transactions/I/O?
- **Bugs from missed cases or out-of-sync updates:** is there history showing real risk?
- **Independent plugins or consumers:** is adding variants without editing core actually required?
- **Fixtures/contracts to maintain:** does the new Strategy make tests more independent, or just multiply mocks and wiring?

Never impose a threshold like "three or more branches require Strategy". A good review argues from **responsibility, change, and tests**, not an arbitrary number.

## 13. Counter-Example: Few Cases, Yet Do Not Keep One Big Conditional Block

Suppose there are only `CARD` and `BANK_TRANSFER`, yet the two payment methods have **different workflows and failures**:

~~~typescript
async function pay(
  method: "CARD" | "BANK_TRANSFER",
  order: Order
): Promise<PaymentResult> {
  if (method === "CARD") {
    // Many steps calling PSP, verifying results, and handling idempotency.
    return processCardPayment(order);
  }

  // Bank transfer flow and asynchronous reconciliation.
  return initiateBankTransfer(order);
}
~~~

This illustrative snippet assumes `Order`, `PaymentResult`, and the handlers are defined. Despite **only two branches**, the value of separating `processCardPayment` and `initiateBankTransfer` is isolating **infrastructure responsibilities and dependencies**. Keeping a short dispatching `if` can still make sense. If payment methods are loaded dynamically, implemented by independent teams, or have many consumers, a registry/port/strategy may be worth considering.

**Key point:** Separating large behaviors out of branches does not necessarily mean deleting the dispatching branch. Nor should two payment workflows be crammed into one giant function just because both "return `PaymentResult`".

## 14. Pitfalls When Trying to "Fix" Repeated Conditionals

### Pitfall A — "A Switch Exists, Therefore Use Polymorphism"

A three-branch pure-data switch can be easier to understand than three classes and a factory. Pick abstraction after finding **genuinely varying behavior**, not out of fondness for a pattern.

### Pitfall B — Keeping Multiple Copies Because Each Is Short

Three functions implementing the fee table can cause **Duplicate Code** and **Shotgun Surgery** even if each is three lines long. Centralize **the shared rule source** if callers must share the same version.

### Pitfall C — Merging Two Policies Just Because Formulas Match

Free shipping threshold and procurement approval limit may both be 500,000 VND yet change independently. Extracting an inappropriate shared helper can let marketing alter finance's approval limit.

### Pitfall D — Default Silently Accepting New Types

`default: return 0` for unknown modes can produce wrong fees. Unions, exhaustive checks, and runtime parsers separate **published types** from **invalid input**. Use fallbacks only when intentionally required by contract.

### Pitfall E — Hiding Conditionals Behind Vague Function Names

`handleCase()` or `processMode()` hides intent. Name functions after policies—`deliveryTermsFor()`, `qualifiesForGoldBenefit()`—or specific operations, keeping code inside readable.

### Pitfall F — Stuffing Every Branch into a "God Service"

Centralizing a fee table does not mean putting payment, tax, shipping, email, and reporting into one class. That can create **Large Class** and **Feature Envy**. Keep policies in the modules that own them.

### Pitfall G — Replacing Code with Unneeded Dynamic Config

Putting three static cases into a complex config registry can allow untested combinations at runtime. Only invest in dynamic configuration when there are **real operational needs and contracts**.

### Pitfall H — Changing Business Rules While Refactoring

When extracting a switch into helpers, do not simultaneously alter fees, rounding, timestamps, or error handling without tests and approval. A refactoring step should prioritize **preserving behavior**, leaving business changes separate.

### Pitfall I — Testing Only the Common Mode

Rarely used branches can still be critical for access control, payments, or historical orders. Tests must protect **all committed modes**, including missing/invalid boundaries.

### Pitfall J — Treating Zero Bugs as Proof of Stability

A clean incident history is insufficient proof of safety. Look at **who owns the rules, change requests, integration paths, and test coverage**. A newly launched feature may have zero bugs simply because it has low traffic.

## 15. Decision Practice: Keep, Merge, or Split?

For each scenario, answer three questions: **(1)** are the cases clear and stable, **(2)** is logic duplicated or are dependencies independent, **(3)** what smallest change reduces real risk?

### Scenario A — Two Languages in the UI

`greetingForLocale()` uses `if (locale === "vi")`, otherwise `"en"`; the product currently supports only two locales, and tests have fixtures for both.

**Hint:** Keeping the conditional is reasonable. If runtime input can bring unknown locales, define fallback behavior per contract rather than silently accepting arbitrary strings. Strategy is unnecessary for two fixed strings.

### Scenario B — Three Fee Rates in One Switch

`deliveryTermsFor()` has three cases returning fee/estimated days/requirements, one policy owner, and full tests.

**Hint:** You can **keep the exhaustive switch**. Switching to a data table works too, though not mandatory. Re-evaluate only if the policy gains multiple dimensions or modes acquire separate workflows.

### Scenario C — Identical Fee Table in Four Modules

Preview, checkout, email, and reports each inspect `mode` to calculate the same fee. When the EXPRESS fee changed, one module was once missed.

**Hint:** Evidence of **rule duplication** and **Shotgun Surgery** risk. Centralize the policy source, keeping snapshots/versions if the business requires them; Strategy is not needed yet just because there were multiple `switch`es.

### Scenario D — Two Payment Types with Different External APIs

Two branches `CARD` and `BANK_TRANSFER` are each dozens of lines long with separate retries, reconciliation, transactions, and errors.

**Hint:** Even with two cases, there is reason to extract handlers to reduce **Long Method** and isolate dependencies. A short dispatching conditional can remain; consider an interface/strategy if swapping providers or independent implementation becomes real.

### Scenario E — Matching Syntax, Different Policies

Marketing uses `amount >= 500_000` for free shipping; procurement uses the same threshold for approval, owned independently.

**Hint:** Do not merge business rules into a shared `isOverThreshold()` solely for code similarity. Keep two policy names and separate tests; pure technical money types or validation can be shared when contracts match.

### Scenario F — Published Reporting Plugins

Core currently has only `CSV`, yet external customers already write exporters against an interface and register them at runtime. The team wants to remove the registry because "there aren't many cases in the repo yet".

**Hint:** A real **extension point** exists. You cannot replace it with an internal switch without addressing public APIs and consumer migration. Keep the plugin boundary or establish a versioning path.

### Scenario G — Extending an Enum Causes a Silent Fallback Bug

The team adds `SAME_DAY`, yet a fee function has `default: return 0`, accidentally making same-day free.

**Hint:** Needs exhaustive union/enum checks, runtime parser, tests for the new mode, and monetary contracts. Polymorphism is not strictly required; a correct `switch` beats a large framework with a broken fallback.

### Scenario H — A Switch with Many Cases That Rarely Changes

An internal parser has eight fixed token types, each case returning one code with full tests and no extension points.

**Hint:** Eight cases is not automatically a smell. If the switch is short, clear, and stable, keep it. Measure comprehension and change cost; only convert to a table/polymorphism if it adds concrete value.

### Scenario I — Two Independent Conditionals Converted to Else-If

An order needs both an invoice and a receipt. A refactor turns two `if`s into `if...else if` to look like "fewer branches".

**Hint:** Wrong semantics. Both actions can happen together. Test the case where both flags are `true`; never alter business meaning for superficial neatness.

### Scenario J — Switch Repeated Due to Different Business Versions

Quoting uses policy `2026-12` while historical invoices use policy `2025-01`; both use `switch (mode)` with potentially different fees.

**Hint:** Do not merge into a function always reading "current prices". Use a **policy snapshot/version** and a shared version-aware calculation if the model truly matches. Keep historical results true to contract; verify whether the two rules vary independently over time.

## 16. Workflow for Reviewing a Suspect Switch

A verifiable process that avoids unnecessary refactoring:

1. **Scope the decision:** what value does the switch/if check, which domain is it in, what are its cases?
2. **Read specs and call sites:** which cases are valid, are there external callers or historical values?
3. **Classify branches:** small data, pure calculation, or workflow with side effects?
4. **Search for duplicates of the same rule:** find equivalent decisions, distinguishing policies that merely look alike.
5. **Check change evidence:** PRs, bugs, extension requests, consumers, owners, policy versions.
6. **Compare costs both ways:** is keeping conditionals easier to read/test; does a new abstraction isolate real variation or just add wiring?
7. **Pick the smallest change:** keep switch with exhaustiveness/tests; or Extract Function, centralize policy, or extract handlers when needed.
8. **Protect behavior and contracts:** test cases, boundaries, errors, side effects, APIs/schemas, and history within scope.
9. **Note re-evaluation triggers:** if new variants arrive, branches bloat, or multiple places start co-changing, re-evaluate.

### 16.1. Applicable Review Template

~~~text
Subject: deliveryTermsFor(DeliveryMode)

Observations:
- Three modes: PICKUP, STANDARD, EXPRESS.
- Each case only returns a record; no I/O or separate workflows.
- Callers share one fee source for the effective period.

Evidence/assumptions:
- No plugins or runtime provider selection yet.
- Policy owner confirmed the current mode set.
- Tests cover all three cases and invalid input.

Decision:
- Keep exhaustive switch.
- Do not create DeliveryStrategyFactory at this time.

Remaining risks:
- Adding SAME_DAY requires editing union, parser, and policy.
- If quotes lock prices, snapshots/versions are needed instead of recalculation.

Re-evaluation triggers:
- Branches develop per-mode I/O or dependencies.
- Policy is copied across multiple services.
- Plugins or independent variant deployments are requested.
~~~

Deciding to **keep as-is** is a valid review outcome when backed by rationale and scope. Never force a refactor just so a PR "has changes" or meets a line-count ratio.

## 17. Checklist When Deciding to Keep Conditional Structures

- [ ] Have I identified **the specification source, owner, and version** of the cases?
- [ ] Are cases **few, clear, finite, and stable per available evidence**?
- [ ] Can a reader understand the whole decision in **one place**?
- [ ] Are conditions **mutually exclusive** or allowed to be true simultaneously? Is priority clear?
- [ ] Is any `default` silently hiding bad input or new types?
- [ ] In TypeScript, do unions/enums have `assertNever` or equivalent exhaustiveness checks?
- [ ] Is incoming HTTP/DB/event data properly **runtime-validated**?
- [ ] Is logic **copied in multiple places that must stay in sync**? If so, does a single shared policy function suffice?
- [ ] Do two similar conditionals share **the same reason to change** or belong to independent rules?
- [ ] Does each branch only compute/look up simple data, or have separate workflows and dependencies?
- [ ] Is there a confirmed need for **plugins, runtime providers, or external consumers**?
- [ ] Do tests have expected values from **the spec**, covering boundaries, unknown inputs, and every mode?
- [ ] When adding a new case, do compiler/tests help locate places to review?
- [ ] If refactoring, are formulas, rounding, errors, side effects, and external contracts preserved?
- [ ] Does the chosen option lower real **comprehension and change cost**, rather than just reducing `if` counts?

**Key takeaway:** **Repeated Conditionals** warrants investigation when type- or status-based decisions are **duplicated, scattered, or outgrowing maintainability**. Yet **a small, explicit, exhaustive, stable `if` or `switch`** can be a better design than an unneeded Strategy system. Keep conditional structures when they let readers see the full rule clearly, centralize duplicated knowledge when needed, and pay the cost of larger abstractions only when backed by **varying behavior, clear boundaries, and real change evidence**.
