# Identifying Repeated Selection Conditionals (Repeated Switches / Switch Statements)

> **Chapter:** Repeated Conditionals  
> **Focus:** Recognize when the same classification decision is implemented via multiple scattered **switch** chains, **if/else** chains, ternary operators, or type-code lookup tables. Verify the **decision owner**, genuine variants, knowledge duplication, and the impact of adding a case, then choose a sufficiently simple organization. Do not assume every **switch** is a code smell or must be replaced with polymorphism.

## Learning Objectives

After this lesson, you can:

1. Explain **Repeated Switches** and distinguish **branches checking the same data type in multiple places** from multiple independent, valid **switch** statements.
2. Find the shared decision point: the **discriminator** (type-identifying field), set of valid values, behavior per type, and where the rule is owned.
3. Assess the risks when adding a new type requires editing multiple places, missing handling branches, **default** swallowing errors, conflicting business rules, or out-of-sync integration branches.
4. Choose among **keeping a clear switch**, **Extract Function**, **Move Method**, **lookup tables**, **Replace Conditional with Polymorphism**, **Strategy**, or **state machines** based on evidence.
5. Protect changes with per-type tests, invalid-value handling, boundary conditions, side-effect ordering, API contracts, and counter-evidence before refactoring.

## 1. What Are Repeated Switches Really?

A **switch** statement is a normal control-flow tool. It can be the most concise way to map a value to an outcome:

~~~typescript
type TrafficLight = "RED" | "YELLOW" | "GREEN";

function lightLabel(light: TrafficLight): string {
  switch (light) {
    case "RED": return "Stop";
    case "YELLOW": return "Caution";
    case "GREEN": return "Go";
  }
}
~~~

Just because this function has a **switch** does not mean it needs a Strategy, subclasses, or a factory. If there are three fixed values, one decision point, and easy-to-understand branches, **a switch may be the right design**.

**Repeated Switches** becomes a code smell candidate when **the same selection by type** is expressed in multiple places, often with the same set of **case** branches and the same reason to change, causing the team to update multiple different conditional chains whenever a type is added or modified.

For example, a delivery system decides based on **deliveryMode**:

~~~typescript
// Place 1: fee calculation
if (mode === "EXPRESS") feeVnd = 60_000;

// Place 2: time estimation
if (mode === "EXPRESS") etaDays = 1;

// Place 3: notification
if (mode === "EXPRESS") label = "Express delivery";
~~~

If the three places describe **the same delivery option package**, they may form scattered knowledge: adding **SAME_DAY** will force edits in all three, making it easy to miss a branch. However, if the three places belong to **completely independent policies**, merging them just because the string **"EXPRESS"** appears in all three can create wrong coupling.

### 1.1. It Does Not Have to Be Written with the **switch** Keyword

All of the following can be manifestations of **the same branching system**:

~~~typescript
switch (paymentMethod) {
  case "CARD": /* ... */ break;
  case "WALLET": /* ... */ break;
}

if (paymentMethod === "CARD") {
  // ...
} else if (paymentMethod === "WALLET") {
  // ...
}

const icon = paymentMethod === "CARD" ? "card" : "wallet";

const handler = handlers[paymentMethod];
~~~

What to look for is **multiple places knowing the list of types and branching by type on their own**, not the number of occurrences of the characters **switch**. A handler map can also be a "distributed switch" if each module maintains its own map with inconsistent values.

### 1.2. Relationship to Other Code Smells

| Code smell | Relationship | Distinction to note |
| --- | --- | --- |
| **Repeated Switches** | Selections on the same discriminator repeat in multiple places. | A single clear switch is not a smell yet. |
| **Duplicate Code** | Multiple places copy type-based rules. | Two syntactically similar switches can still belong to two independent decisions. |
| **Shotgun Surgery** | Adding one type requires editing multiple modules/consumers. | Adding a new type can be valid when each system has its own contract to update. |
| **Primitive Obsession** | Types are represented as free-form strings/numbers, risking typos. | Enums/union types prevent some type errors but do not centralize rules. |
| **Large Class** | One class contains many switches for multiple responsibilities. | Putting all switches into a God Class is not a good direction. |
| **Feature Envy** | A method in class A branches on B's type field to decide B's behavior. | Reading a type for display or integration does not by itself prove Feature Envy. |
| **Long Method** | Many conditional branches increase nesting and cognitive complexity. | A long function from a unified algorithm does not necessarily have repeated decisions. |
| **Speculative Generality** | Rushing to replace two branches with a Strategy/registry framework for nonexistent variants. | A good solution must be proportional to actual variants and callers. |

## 2. Signs to Suspect Repeated Selection Conditionals

### 2.1. The Same Type-Identifying Field Appears in Multiple **switch** Statements

~~~typescript
switch (order.deliveryMode) {
  case "STANDARD": /* calculate fee */ break;
  case "EXPRESS": /* calculate fee */ break;
  case "PICKUP": /* calculate fee */ break;
}

switch (order.deliveryMode) {
  case "STANDARD": /* estimated delivery */ break;
  case "EXPRESS": /* estimated delivery */ break;
  case "PICKUP": /* estimated delivery */ break;
}
~~~

Fields such as **deliveryMode**, **paymentMethod**, **documentType**, **orderStatus**, and **notificationChannel** are often discriminators. Look for them across functions/modules, but also ask: **are these switches describing the same concept or separate contracts?**

### 2.2. Whenever a New Type Is Added, the Same Requirement Touches Many Places

For example, a request to add **SAME_DAY** entails editing:

1. The fee calculation function.
2. The delivery days estimation function.
3. The option list in the UI.
4. The delivery label.
5. The confirmation email.
6. The payload sent to partners.

This list is only an **impact map**. Some parts may be legitimately independent: the UI, email, and partner adapter have separate contracts. But if all three **fee/ETA/internal-label** functions copy the same service package table, that may be **a single duplicated source of knowledge**.

Do not measure smell severity solely by the number of modified files. Look at which places **independently decide the same rule**, and which places **merely consume the result of a decision**.

### 2.3. Out-of-Sync Case Lists

~~~typescript
function label(method: string): string {
  switch (method) {
    case "CARD": return "Card";
    case "BANK_TRANSFER": return "Bank transfer";
    default: return "Other";
  }
}

function canRefund(method: string): boolean {
  switch (method) {
    case "CARD": return true;
    // BANK_TRANSFER was missed: default returns false.
    default: return false;
  }
}
~~~

Just reading the code does not tell whether **bank transfer is refundable**. The missing branch could be a bug or an intentional business rule. What is worth investigating is: **is the set of valid types defined in one place, and does each decision handle every type according to the right policy?**

A catch-all **default** can prevent the compiler from warning about a new type. Still, having a **default** is not always wrong: at an external data boundary, default may be needed to **explicitly reject unsupported types**.

### 2.4. Type Values and Policies Are Mixed Together

~~~typescript
if (order.status === "PAID") {
  // Can issue an invoice.
}

if (order.status === "PAID") {
  // Can ship if warehouse and address are ready.
}
~~~

Both places check **"PAID"**, yet the conditions for **issuing an invoice** and **shipping** are not identical. Do not merge them into a single **isPaid()** function and treat the two business operations as equivalent. They may share **the status type and a domain invariant**, while each use case's policy still needs its own name and tests.

### 2.5. Loose Data Types Allow Missing Branches Without Errors

~~~typescript
function iconForChannel(channel: string): string {
  if (channel === "EMAIL") return "mail";
  if (channel === "SMS") return "message";
  return "unknown";
}
~~~

With **string**, adding **PUSH** in one place might not affect compilation elsewhere. However, switching to a union type **"EMAIL" | "SMS" | "PUSH"** only improves type checking; it does not automatically decide what label the application should display or what error it should handle.

## 3. Distinguishing Syntactic Repetition from Decision Repetition

Before refactoring, distinguish **same discriminator**, **same set of types**, and **same source of knowledge**. These three are related but not equivalent.

| Conditional pair | Should they share one owner? | Reason |
| --- | --- | --- |
| Two functions both independently compute **EXPRESS delivery fee = 60,000 VND**. | Usually worth considering. | Likely the same fee policy is duplicated. |
| Pricing calculates fee; UI picks an icon by deliveryMode. | Not necessarily. | Same type, but different reasons to change and contracts. |
| Two different adapters map **PAID** to vendor codes. | Not necessarily. | Each vendor has an independent contract and upgrade schedule. |
| Two places both check the **DRAFT → PAID** state transition. | Strongly worth considering. | State transition rules should have an owner to preserve invariants. |
| One switch on **orderStatus**, one on **deliveryMode**. | Not a repeated switch on the same discriminator. | Two independent classification domains. |
| An API mapper and a storage serializer handle the same union type. | Need exhaustive case protection, not necessarily merging. | External contract and storage schema can differ. |
| Three components each build **STANDARD/EXPRESS/PICKUP** package labels with the same text. | Can share label data or localization. | Same display-name source if product confirms. |

**Core question:** if one case changes, **which places must change together due to *the same business decision*?** Those places are centralization candidates; systems with different reasons to change should keep their boundaries.

## 4. Running Example: Three **switch** Statements for the Same Delivery Choice

Suppose an e-learning merchandise platform offers three delivery methods with an **illustrative** contract:

| DeliveryMode | Fee (VND) | Estimated time (days) | Display label |
| --- | ---: | ---: | --- |
| **STANDARD** | 30,000 | 3 | Standard delivery |
| **EXPRESS** | 60,000 | 1 | Express delivery |
| **PICKUP** | 0 | 0 | Store pickup |

For accurate comparison, assume:

- Input data has already been validated to belong to exactly these three modes; TypeScript checks internal codes, while JSON from APIs must be parsed separately.
- The table above is **a single service package catalog** owned by the same team; the three attributes—fee, ETA, and label—are published together per option.
- **PICKUP = 0 days** in the example means immediate pickup is possible; if pickup locations actually require preparation time, ETA must be modeled differently.
- Functions only return estimated data, **not** calculating taxes, discounts, distance, delay risks, or calling carrier APIs.
- Fee values are integer VND; do not infer a real-world fee schedule from the example.

### 4.1. Initial Code: The Same Type Is Decided in Three Places

~~~typescript
type DeliveryMode = "STANDARD" | "EXPRESS" | "PICKUP";

function assertNever(mode: never): never {
  throw new Error("Unsupported delivery mode: " + String(mode));
}

function feeVndBefore(mode: DeliveryMode): number {
  switch (mode) {
    case "STANDARD": return 30_000;
    case "EXPRESS": return 60_000;
    case "PICKUP": return 0;
    default: return assertNever(mode);
  }
}

function etaDaysBefore(mode: DeliveryMode): number {
  switch (mode) {
    case "STANDARD": return 3;
    case "EXPRESS": return 1;
    case "PICKUP": return 0;
    default: return assertNever(mode);
  }
}

function labelBefore(mode: DeliveryMode): string {
  switch (mode) {
    case "STANDARD": return "Standard delivery";
    case "EXPRESS": return "Express delivery";
    case "PICKUP": return "Store pickup";
    default: return assertNever(mode);
  }
}

type DeliveryOffer = Readonly<{
  feeVnd: number;
  etaDays: number;
  label: string;
}>;

function describeDeliveryBefore(mode: DeliveryMode): DeliveryOffer {
  return {
    feeVnd: feeVndBefore(mode),
    etaDays: etaDaysBefore(mode),
    label: labelBefore(mode)
  };
}
~~~

Advantage of the initial version: each **switch** has all three branches; **assertNever** produces a compile error if the union is extended and a function misses a case. Thus, the code is not necessarily buggy.

However, if **fee**, **ETA**, and **label** are three attributes of **the same service package** under the example contract, to see the full definition of **EXPRESS**, a reader must inspect three functions. Adding a new mode requires editing three places for the same requirement.

### 4.2. Build a Decision Table Before Editing Code

Instead of refactoring on a hunch of "there are three switches", write the state table as in Section 4 and verify these questions:

1. Are there exactly **three valid modes** in the current contract?
2. Does each mode have **one fee, one ETA, and one label** specified together?
3. Is **PICKUP** genuinely free, and what does ETA **0** mean?
4. When the fee policy changes, must ETA/label change with it? If not, does a single catalog containing all three attributes still make sense?
5. Are there surcharges by location, time slot, or provider absent from the example?
6. Which clients call **feeVndBefore**, **etaDaysBefore**, and **labelBefore** separately, and do their signatures need backward compatibility?

**Lesson hypothesis:** a **DeliveryOffer** represents the method package published to users, and a lookup table keyed by mode is the smallest structure sufficient to express it.

### 4.3. Diagram of Changing Decision Ownership

~~~mermaid
flowchart TD
  A["DeliveryMode"] --> B["feeVndBefore(): switch"]
  A --> C["etaDaysBefore(): switch"]
  A --> D["labelBefore(): switch"]
  B --> E["DeliveryOffer"]
  C --> E
  D --> E
  F["Service package definition\nsingle data source"] --> G["definitionFor(mode)"]
  G --> H["DeliveryOffer with fee, ETA, label"]
~~~

The top half shows **three independent places determining attributes for the same mode**. The bottom half shows **one place declaring the package definition**, from which consumers take the fields they need.

## 5. Just-Enough Solution: Typed Lookup Table with a Clear Contract

When branches only return **fixed data**, a lookup table is often easier to read than a class hierarchy.

~~~typescript
type DeliveryDefinition = Readonly<{
  feeVnd: number;
  etaDays: number;
  label: string;
}>;

const DELIVERY_DEFINITIONS: Readonly<
  Record<DeliveryMode, DeliveryDefinition>
> = Object.freeze({
  STANDARD: Object.freeze({
    feeVnd: 30_000,
    etaDays: 3,
    label: "Standard delivery"
  }),
  EXPRESS: Object.freeze({
    feeVnd: 60_000,
    etaDays: 1,
    label: "Express delivery"
  }),
  PICKUP: Object.freeze({
    feeVnd: 0,
    etaDays: 0,
    label: "Store pickup"
  })
});

function definitionFor(mode: DeliveryMode): DeliveryDefinition {
  // Check own property so even mistyped runtime data,
  // such as "toString", does not slip through the prototype chain.
  if (!Object.prototype.hasOwnProperty.call(DELIVERY_DEFINITIONS, mode)) {
    throw new Error("Unsupported delivery mode: " + String(mode));
  }
  return DELIVERY_DEFINITIONS[mode];
}

function describeDelivery(mode: DeliveryMode): DeliveryOffer {
  const definition = definitionFor(mode);
  return {
    feeVnd: definition.feeVnd,
    etaDays: definition.etaDays,
    label: definition.label
  };
}
~~~

In TypeScript, **Record<DeliveryMode, DeliveryDefinition>** requires all union keys at compile time when declaring the object literal. The table above uses **Object.freeze** on both the outer object and each mode object to restrict runtime mutation within the scope of these primitive fields. If the data contains nested objects, shallow freezing is not enough.

**Do not put the table in a global mutable registry** just to eliminate switches. The table is module-scoped constant data, while the decision is clearly expressed in **definitionFor**. If policies genuinely differ by market/date, data should be selected by context/version rather than using a single fixed table everywhere.

### 5.1. Keeping Legacy APIs for Migration When Needed

If many callers invoke separate functions and cannot all be migrated in one step, you can keep thin adapters:

~~~typescript
function feeVnd(mode: DeliveryMode): number {
  return definitionFor(mode).feeVnd;
}

function etaDays(mode: DeliveryMode): number {
  return definitionFor(mode).etaDays;
}

function label(mode: DeliveryMode): string {
  return definitionFor(mode).label;
}
~~~

These are three **read points** into the same table, no longer three sources defining modes. A short wrapper function **can have compatibility value** if its signature is used by other modules. Only remove adapters once callers/contracts have been verified.

### 5.2. Why Not Share the Returned Object with Every Consumer?

**DeliveryOffer** is a small object with a clear contract, but you do not need to pass the whole object into every function. A function that only calculates fees can call **definitionFor(mode).feeVnd**; a label component may only accept **label** or a localization ID.

The centralization point is **the package definition per mode**, not forcing all consumers to depend simultaneously on fee, ETA, and UI.

### 5.3. Signs That a Data Table Is **Not Enough**

If ETA depends on delivery zone, holiday schedules, and warehouse load, or if fees are calculated by weight, a record holding fixed numbers may no longer describe the policy accurately. Confirm the actual inputs and outputs:

~~~typescript
type DeliveryQuoteInput = Readonly<{
  mode: DeliveryMode;
  destinationZone: string;
  weightGrams: number;
  orderedAt: Date;
}>;
~~~

This example only illustrates **possible dimensions of variation**; it does not mean you must add them to the current API. When real requirements appear, you can use a **policy function** taking context or different strategies by behavior. Do not design a rule engine based only on imagined possibilities.

## 6. Behavior-Preserving Tests and Detecting Missing Branches

For the three functions **feeVndBefore/etaDaysBefore/labelBefore**, tests should not only compare **before = after**, because both versions could share the same rule bug. Use **independent expectations** from the illustrative contract.

### 6.1. Per-Type Regression Table

| Mode | Expected fee | Expected ETA | Expected label | Notes |
| --- | ---: | ---: | --- | --- |
| STANDARD | 30,000 | 3 | Standard delivery | Regular shipping. |
| EXPRESS | 60,000 | 1 | Express delivery | Do not accidentally use STANDARD fee. |
| PICKUP | 0 | 0 | Store pickup | **0** must be preserved, without truthy fallback. |
| Outside union | Throws controlled error. | Throws error. | Throws error. | External data must be parsed first. |

### 6.2. Jest/Vitest Test Example

This test snippet assumes the types/functions in Sections 4 and 5 have been defined or imported. In a real codebase, both **before/after** snapshots can coexist during migration, after which the old version is removed.

~~~typescript
describe("delivery mode refactoring", () => {
  const cases: Array<{
    mode: DeliveryMode;
    expected: DeliveryOffer;
  }> = [
    {
      mode: "STANDARD",
      expected: {
        feeVnd: 30_000,
        etaDays: 3,
        label: "Standard delivery"
      }
    },
    {
      mode: "EXPRESS",
      expected: {
        feeVnd: 60_000,
        etaDays: 1,
        label: "Express delivery"
      }
    },
    {
      mode: "PICKUP",
      expected: {
        feeVnd: 0,
        etaDays: 0,
        label: "Store pickup"
      }
    }
  ];

  it.each(cases)("keeps offer for $mode", ({ mode, expected }) => {
    expect(describeDeliveryBefore(mode)).toEqual(expected);
    expect(describeDelivery(mode)).toEqual(expected);
  });

  it("rejects unsupported data even when bypassing TS types", () => {
    const invalid = "DRONE" as DeliveryMode;
    expect(() => describeDeliveryBefore(invalid))
      .toThrow("Unsupported delivery mode");
    expect(() => describeDelivery(invalid))
      .toThrow("Unsupported delivery mode");
  });

  it("does not treat prototype properties as delivery modes", () => {
    const invalid = "toString" as DeliveryMode;
    expect(() => describeDelivery(invalid))
      .toThrow("Unsupported delivery mode");
  });
});
~~~

Testing **"toString"** is a reminder that a plain JavaScript object inherits properties from its prototype; if you look up via **DELIVERY_DEFINITIONS[mode]** and only check truthiness, an invalid mode key could still be accepted. For untrusted input, validation is necessary even when code uses a union type.

### 6.3. External Input Paths Must Be Runtime-Validated

~~~typescript
function parseDeliveryMode(raw: unknown): DeliveryMode {
  if (raw === "STANDARD" || raw === "EXPRESS" || raw === "PICKUP") {
    return raw;
  }
  throw new Error("Unsupported delivery mode");
}

const mode = parseDeliveryMode(requestBody.mode);
const offer = describeDelivery(mode);
~~~

In the example above, **requestBody** is JSON data provided by the caller and is not yet trusted. **as DeliveryMode** does not perform runtime checks; the parser is what actually validates the value. In a real application, errors must be handled according to the HTTP/API contract, distinguishing unsupported types from missing or malformed payloads if required.

### 6.4. A Single Return Value Does Not Prove All Behavior Is Preserved

If the old switch also called SDKs, wrote logs, updated the DB, or emitted events, a table holding only fee/ETA/label **cannot preserve those side effects**. You must inventory side-effect paths and test:

- Ordering of steps before/after calling the provider.
- Behavior on provider error or timeout.
- Retries, idempotency, and persisted state.
- Mapping of SDK errors to domain errors.
- Differences in default branches, unsupported branches, and legacy data.

This lesson's example uses **pure read-only data functions**, so refactoring to a table is relatively simple. Do not generalize that conclusion to every switch.

## 7. Detecting Missing Cases with Types and Tests

A common reason repeated switches are risky is that **when adding a new type, the author does not know all the other places that must be updated**.

### 7.1. Using Union Types and Exhaustiveness Checks

~~~typescript
type PaymentKind = "CARD" | "BANK_TRANSFER";

function assertUnreachable(x: never): never {
  throw new Error("Unexpected payment kind: " + String(x));
}

function paymentLabel(kind: PaymentKind): string {
  switch (kind) {
    case "CARD": return "Card";
    case "BANK_TRANSFER": return "Bank transfer";
    default: return assertUnreachable(kind);
  }
}
~~~

If **PaymentKind** is changed to **"CARD" | "BANK_TRANSFER" | "WALLET"** without adding a branch, the variable **kind** in **default** will no longer be **never**, producing a TypeScript compile-time type error. This is the benefit of an **exhaustive switch**.

**Limitation:** TypeScript only checks values in type-checked code; invalid/unsupported JSON data can still enter at runtime if not parsed. Additionally, a **default: return "Other"** branch prevents the compiler from reminding the author about the new case.

### 7.2. Record Also Helps Verify the Type List

~~~typescript
type CurrencyCode = "VND" | "USD";

const currencySymbol: Record<CurrencyCode, string> = {
  VND: "₫",
  USD: "$"
};
~~~

When adding **EUR**, an object literal typed as **Record<CurrencyCode, string>** missing the **EUR** key will fail compilation. However, a data table does not guarantee **every consumer** uses that table: old conditional branches may still exist in other modules.

After refactoring, search for the **discriminator** again to check whether old decision paths have been migrated or have an independent reason to exist.

### 7.3. Test the Value Set, Not Just Common Cases

For **DeliveryMode**, test all three modes, unsupported values, and the 0 boundary. For an order lifecycle, test **every state and every allowed/forbidden transition**; missing a case is usually more severe when it affects money, access permissions, or payment status.

**Line/branch coverage** helps find untested paths but does not by itself prove **the policy is right**. Independent expected results from the business contract are required.

## 8. When Should You Keep a **switch** Instead of Creating a Table?

A **switch** is a good choice if:

- There is only **one place** deciding the behavior, without multiple copies of the knowledge.
- The number of branches is small and the branches have clear meaning.
- Each case consists of a few simple steps without complex side effects.
- The type set is stable; the compiler/tests can catch new cases.
- A lookup table would not make the code clearer because branches need logic rather than just data.

Example:

~~~typescript
type UserRole = "VIEWER" | "EDITOR" | "ADMIN";

function canEdit(role: UserRole): boolean {
  switch (role) {
    case "VIEWER": return false;
    case "EDITOR": return true;
    case "ADMIN": return true;
    default: return assertNever(role);
  }
}
~~~

This function has a clear responsibility. There is no evidence justifying creating three classes **ViewerRoleStrategy**, **EditorRoleStrategy**, **AdminRoleStrategy**. But if permissions are actually complex by resource, role, and context, a simple **canEdit** check may be insufficient; a confirmed domain policy is needed.

### 8.1. When a Lookup Table Can **Harm the Architecture**

A global table:

~~~typescript
const MODE_RULES = {
  STANDARD: { shippingFeeVnd: 30_000, marketingBanner: "A" },
  EXPRESS: { shippingFeeVnd: 60_000, marketingBanner: "B" }
};
~~~

couples **shipping fee rules** with **marketing campaigns** just because both use the mode. If two teams change those fields independently, a shared table increases coupling and release coordination. You can share the **DeliveryMode** type, while shipping manages the fee table and UI/marketing manages marketing content.

**One decision should have one source; multiple decisions with different reasons to change do not need a fake single owner.**

### 8.2. "Adding a Type Requires Editing Multiple Places" Is Sometimes Right

Adding a new payment method may genuinely require:

1. Integrating a different SDK.
2. Different reconciliation and refund rules.
3. A different authentication UI flow.
4. A reporting schema for accounting.
5. Dedicated security and integration tests.

Putting everything into **PaymentMethodGodFactory** just to change one file is wrong. Changes across different responsibilities may require coordination without being a mergeable repeated switch. The goal is that **places sharing one decision do not drift**, not deleting every intentional touchpoint.

## 9. When to Use Strategy or Polymorphism?

When branches do not just return data but execute **different algorithms**, with separate state or dependencies, Strategy/polymorphism may fit. The condition is having **genuine behavioral variation**, not "what if there are 20 more types later".

### 9.1. Example: Notification Channels with Different I/O

Suppose the application actually supports **EMAIL**, **SMS**, and **PUSH**. Each channel uses a different provider and has its own error handling, rate limits, and templates.

~~~typescript
type NotificationChannel = "EMAIL" | "SMS" | "PUSH";

type NotificationMessage = Readonly<{
  recipientId: string;
  content: string;
}>;

interface NotificationSender {
  send(message: NotificationMessage): Promise<void>;
}

class NotificationDispatcher {
  constructor(
    private readonly senders:
      Readonly<Record<NotificationChannel, NotificationSender>>
  ) {}

  async send(
    channel: NotificationChannel,
    message: NotificationMessage
  ): Promise<void> {
    const sender = this.senders[channel];
    if (!sender) throw new Error("Unsupported notification channel");
    await sender.send(message);
  }
}
~~~

Here the differences live in **the implementations** of **NotificationSender**, while the dispatcher only selects the channel. **Record<NotificationChannel, NotificationSender>** ensures the dispatcher is constructed with all senders in type-checked TypeScript code. At external input boundaries, the channel must still be validated.

In a real codebase, instead of every module writing **switch(channel) → call email/sms/push**, callers use the same dispatcher with clear responsibilities. DI can provide real senders or fakes.

### 9.2. When Strategy Causes Overengineering

If three branches only return:

~~~typescript
switch (mode) {
  case "STANDARD": return 30_000;
  case "EXPRESS": return 60_000;
  case "PICKUP": return 0;
}
~~~

creating **StandardFeeStrategy**, **ExpressFeeStrategy**, **PickupFeeStrategy**, **FeeStrategyFactory**, and **FeeRegistry** adds more concepts than value. A **Record/Map** can be enough, and even a switch remains appropriate if used in only one place.

**The optimal choice is not always polymorphism.** Choose based on behavioral differences, ownership, confirmed extensibility, and testing cost.

### 9.3. Polymorphism Does Not Have to Be a Class Hierarchy

In TypeScript, you can select functions sharing the same signature:

~~~typescript
type FeeRule = (subtotalVnd: number) => number;

const feeRules: Readonly<Record<"STANDARD" | "EXPRESS", FeeRule>> = {
  STANDARD: () => 30_000,
  EXPRESS: () => 60_000
};
~~~

Function types fit pure algorithms without complex lifecycle or dependencies. For I/O providers needing configuration, timeouts, retries, and test doubles, an object with an interface or adapter can be easier to manage.

What matters is **having a contract for selecting behavior**, not necessarily OOP inheritance.

## 10. When Multiple Conditionals Represent State, Consider a State Machine

Repeated Switches often appear around **state lifecycles**:

~~~typescript
switch (order.status) {
  case "DRAFT": /* pay button */ break;
  case "PAID": /* ship button */ break;
  case "SHIPPED": /* confirm button */ break;
}

switch (order.status) {
  case "DRAFT": /* allowed action */ break;
  case "PAID": /* allowed action */ break;
  case "SHIPPED": /* allowed action */ break;
}
~~~

If places only need **display** or **formatting**, a label table may suffice. But if the problem is **who can transition which state to which next state**, a transition table or entity method may be more accurate.

### 10.1. Distinguish States and Events

Suppose:

| Current state | Action | Next state |
| --- | --- | --- |
| DRAFT | pay | PAID |
| PAID | ship | SHIPPED |
| SHIPPED | confirmDelivery | COMPLETED |

A transition table can expose **disallowed** pairs. However, reality may also include refunds, cancellations, disputes, or inventory conditions; do not infer from this minimal table that every transaction is strictly linear.

### 10.2. State Transition Rules Should Have an Owner

~~~typescript
type OrderStatus = "DRAFT" | "PAID" | "SHIPPED" | "COMPLETED";

function nextStatus(
  current: OrderStatus,
  action: "pay" | "ship" | "confirmDelivery"
): OrderStatus {
  if (current === "DRAFT" && action === "pay") return "PAID";
  if (current === "PAID" && action === "ship") return "SHIPPED";
  if (current === "SHIPPED" && action === "confirmDelivery") {
    return "COMPLETED";
  }
  throw new Error("Invalid order transition");
}
~~~

This is a simple function sufficient to express the illustrative transitions. If multiple modules independently check the same transition, centralizing **nextStatus** or a domain method on the right owner reduces rule-drift risk. When states or guards become complex, consider a state machine model with tested tables/guards/actions.

**Do not assume a pure function replaces a transaction:** persisting state updates still needs access checks, version checks, and consistency under concurrent requests.

## 11. Risks That Easily Alter Behavior When Refactoring **switch**

### 11.1. **Fall-through** Is Execution Behavior

In JavaScript, a **switch** does not automatically stop at the end of a **case** without **break/return/throw**:

~~~typescript
let result = "";

switch (level) {
  case "GOLD":
    result += "priority;";
    // Intentional fall-through?
  case "SILVER":
    result += "support;";
    break;
  default:
    result += "basic;";
}
~~~

If **level = "GOLD"**, the result is **"priority;support;"**. When converting to a table or Strategy, selecting only one case can lose the fall-through effect. Verify whether fall-through is a policy or a bug, then test the required behavior; do not "tidy it up" and silently change the output.

### 11.2. Condition Order Can Affect Outcomes

~~~typescript
if (customer.isVip) return "VIP";
if (customer.isEmployee) return "EMPLOYEE";
return "REGULAR";
~~~

A customer can be both VIP and an employee. Swapping the two lines changes precedence. When moving to a **table/dispatch**, **precedence** must be specified. A table keyed by one discriminator only fits if every case has a **clear, independent selection key**; overlapping conditions may need an ordered policy or confirmed priority rules.

### 11.3. **default** Can Hide New Cases

~~~typescript
switch (status) {
  case "PAID": return "paid";
  case "CANCELLED": return "cancelled";
  default: return "pending";
}
~~~

If **REFUNDED** is added, it silently becomes **pending**. That can be wrong for the business. Separate **valid unhandled states** from **unsupported external data**: exhaustive checks in internal code and a parser/error boundary at input.

### 11.4. Lookup with **||** Loses Valid Falsy Values

~~~typescript
const fee = feeByMode[mode] || 30_000;
~~~

With **PICKUP = 0**, **||** treats 0 as falsy and returns **30_000**. If fallback is needed for possibly missing data, use **??** which only handles null/undefined and validate the key at the boundary:

~~~typescript
const fee = feeByMode[mode] ?? (() => {
  throw new Error("Unsupported delivery mode");
})();
~~~

Yet **??** still does not validate that the string **mode** belongs to the valid union if the table has a prototype or unexpected getters. For external data, a parser and an **own property** lookup or **Map** are clearer.

### 11.5. Computed Results and Side Effects Are Not Automatically Preserved

A branch might:

1. Write state to the DB.
2. Send a request to a provider.
3. Emit an event.
4. Return a result.

When moving logic into strategy classes, call order, error mapping, retries, and idempotency can shift. Separate **the decision to select a strategy** from **the transaction orchestration responsibility**, and have integration tests for failure paths.

### 11.6. Condition Values May Belong to External Contracts

Strings like **"CARD"**, **"BANK_TRANSFER"**, and **"PAID"** may appear in JSON/API/DB. Renaming them in code or enums can be a **breaking change** for external consumers. You can rename internally and use a mapping adapter, or perform migration/versioning. **Internal refactoring does not implicitly authorize changing wire codes.**

## 12. Choosing the Right Refactoring Technique

| Verified problem | Potentially fitting solution | Benefits | What to avoid |
| --- | --- | --- | --- |
| Only one simple, exhaustive switch. | **Keep the switch**; give types/functions clear names. | Few layers, readable, exhaustive. | Creating a class hierarchy just to remove a switch. |
| Multiple switches returning fixed attributes of the same catalog. | Typed **Record/Map** and a single lookup function. | One data source per type; new types stand out. | Merging independent policies into a God Table. |
| One conditional chain with vague logic inside the same function. | **Extract Function / Introduce Explaining Variable**. | Clear intent without changing architecture. | Moving side effects or breaking ordering. |
| Multiple modules independently make the same domain decision. | **Move Method** to the owner or **Extract Policy Function**. | Single decision source; reduces drift bugs. | Duplicating logic inside new adapters. |
| Variants have genuinely different algorithms/dependencies in use. | **Strategy** or **Replace Conditional with Polymorphism**. | Isolates per-variant behavior, independent tests. | Speculative Generality for one simple calculation. |
| Scattered state transitions. | **State machine / transition table** or domain method. | Protects valid transitions and guard order. | Treating label display as the same responsibility as transition. |
| Wrong/missing type code strings happen often. | **Union/enum**, runtime parser, exhaustiveness. | Catches typos and missing cases. | Trusting **as** or type checks to validate JSON. |
| External systems have different codes or update schedules. | Dedicated **adapter/anti-corruption layer**. | Preserves each party's contract, isolates change. | A global table forcing two vendors into shared semantics. |
| Many branches from nested boolean flags. | Name policies, model states/decision table if needed. | Clarifies precedence and combinations. | Replacing every flag combination with a class without evidence. |

## 13. Evidence-Based Diagnostic Workflow

### Step 1 — Search for the **Discriminator**, Not Just the **switch** Keyword

Find places reading **order.status**, **payment.kind**, **delivery.mode**, **channel**, or similar fields in **switch, if/else, ternary, object lookup**. Note the module, function name, and output/side effects of each site.

**Do not search only for the string "EXPRESS":** the same literal can appear in logs, docs, tests, API mappings, or an unrelated policy. Look for meaning and value origin.

### Step 2 — Draw a Table of Decisions by Type

Example:

| Location | Discriminator | Output | Changed by which requirement? |
| --- | --- | --- | --- |
| Pricing | deliveryMode | feeVnd | Delivery fee policy. |
| Delivery estimate | deliveryMode | etaDays | Delivery time commitment. |
| Display | deliveryMode | label | UI copy / localization. |
| Provider adapter | deliveryMode | providerServiceCode | Carrier contract. |

Then ask: do these four outputs truly belong to the same **service package catalog**, or do they just share the type across four different owners? Only group decisions that truly share the same reason to change.

### Step 3 — Record Hypotheses and Counter-Evidence

| Hypothesis | Evidence to look for | Counter-evidence |
| --- | --- | --- |
| Same policy is duplicated. | A rule change requires editing multiple switches; past bugs from missed branches. | Branches belong to separate contracts and change independently. |
| Adding a new type is easily missed. | Default swallows new types, missing tests, runtime bugs on deploy. | Union + exhaustive switch in relevant places and full contract tests. |
| Should replace with a data table. | Each branch only associates a type with fixed constants/descriptions. | Branches have different algorithms, side effects, lifecycles, and dependencies. |
| Should use Strategy/polymorphism. | Multiple genuinely different behaviors, existing variants, clean interface testing. | Only one real mode in use; registry/factory is speculative. |
| Need to move rules to entity/domain. | Multiple callers independently enforce the same transition invariants. | Places only format or map data in adapters. |

### Step 4 — Check Callers and Boundaries

Who calls the old function? Are there plugins registering extra types, configs selecting strategies, DI tokens, or consumers outside the repo? Which branches handle legacy data? A class or switch that looks internal may sit behind a framework hook.

**Seeing no callers in the repo does not prove there are no consumers.** Changing exports/APIs requires migration or deprecation under the supported contract.

### Step 5 — Write Tests for Each Case and Tricky Conditions

For delivery modes: test **STANDARD/EXPRESS/PICKUP**, value 0, and runtime unknowns; if there are fee thresholds, test right at the threshold. For state machines: test valid/forbidden transitions and precedence. For I/O: test errors, retries, ordering, and idempotency.

Test both **expected outputs** and **before/after equivalence** for preserved behavior. If a real bug is discovered, fix it as an intentional behavior change.

### Step 6 — Choose the Smallest Refactoring Scope

Perhaps you only need **Extract Function** on a switch, **a small table** for fixed data, or moving a method to its owner. Only when there are genuinely multiple independently changing algorithms and dependencies should you consider Strategy. Keep it simple without scattering the decision.

### Step 7 — Migrate Consumers and Remove Duplicates

Move callers one by one to the new decision source, keeping temporary compatibility adapters if needed. Verify there are no remaining **switches** redefining the centralized policy. Any remaining switches must have a **separate reason** such as UI or integration adapters.

### Step 8 — Measure with a New Requirement

Simulate "add SAME_DAY" or "change EXPRESS ETA". How many places must be touched? Do components change **for the same policy** or for separate contracts? When adding a mode, do TypeScript/tests flag missing branches? Did it introduce a God Object, excessive registry/DI, or circular dependencies?

Success means **rules have clear owners and changes are less error-prone**, not that the **switch** count reaches 0.

## 14. Metrics and Evidence for Prioritization

| Evidence/metric | Useful for | Limitations |
| --- | --- | --- |
| **Branch sites on the same discriminator** | Identifying areas to read together. | Multiple branch sites do not prove the same policy. |
| **Case count and similarity across case sets** | Spotting where a new type might be missing. | The same case list can represent multiple valid responsibilities. |
| **Cyclomatic/cognitive complexity** | Highlighting hard-to-follow functions and nested conditions. | Reducing complexity in one file can increase system-wide coupling. |
| **Churn/co-change of a type** | Seeing where adding a type required edits and where it was missed. | One large release editing many files is not necessarily a smell. |
| **Bug/incident history** | Finding inconsistent results, wrong defaults, missed cases, mapping errors. | One bug does not prove Strategy is required. |
| **Coverage/branch tests** | Finding untested branches and skipped new cases. | High coverage does not verify business correctness. |
| **Dependency/call graph** | Seeing where decisions concentrate and impact on consumers. | Misses dynamic dispatch, plugins, configs, or external APIs. |
| **Cost of adding a real type** | Measuring touchpoints and verification time before/after. | File count does not fully reflect risk and differing responsibilities. |

Give high priority to selections **involving money, transaction state, access control, or critical integrations**, where missing a case can cause silent incorrect behavior.

## 15. Practical Comparison Scenarios

### Scenario A — A Single Switch for Labels

The function **labelForStatus(status)** has four branches, is used in one place, and is thoroughly tested.

**Diagnosis:** no sign of repeated switches yet. Keep the switch with exhaustive checking. Use a label/localization table if the product needs multiple languages or multiple consumers, but do not build Strategy just to eliminate the `switch` keyword.

### Scenario B — Same Refund Rule in Controller and Job

Both a controller and a background job check:

~~~typescript
if (order.status === "PAID" && order.refundedAmountVnd === 0) {
  // Eligible for refund review.
}
~~~

**Diagnosis:** if both independently enforce **the same refund eligibility policy**, there is Duplicate Code/Shotgun Surgery risk. Verify partial refunds, time limits, access permissions, and other statuses; then centralize the policy at the proper owner. Do not just create an **isPaid** and treat it as the entire condition.

### Scenario C — Two Vendor Adapters with Similar Switches

Adapter A and Adapter B both switch on **paymentMethod**, but map to different partner codes.

**Diagnosis:** same discriminator, **independent vendor contracts**. They can share the internal **PaymentMethod** type and validation, while keeping mappings in each adapter to avoid wrong coupling. Only consider sharing if both parties commit to the same code table.

### Scenario D — A **default** Swallows a New Type

The system adds **REFUNDED** to order statuses. One place has **default: return "PENDING"**, causing reports to display wrong data.

**Diagnosis:** lacks exhaustive handling or a clear parser/contract. Switch to a union type, add **assertNever** in internal handlers, and test all statuses including legacy data paths. Default at the API boundary should report unsupported per contract rather than silently treating it as pending.

### Scenario E — A Lookup Table Holding Fees, Icons, and Permissions

A shared object **MODE_EVERYTHING** defines fee, icon, access permissions, brand color, and analytics event per deliveryMode.

**Diagnosis:** likely a **God Table**: fields belong to different teams with different change schedules. Split to appropriate owners, sharing the type and genuinely shared data; consumers do not need to read the whole table.

### Scenario F — Branches with Different Side Effects

EMAIL sends via SMTP, SMS via an external provider, PUSH via a gateway; each flow has its own retries, templates, and error codes.

**Diagnosis:** this is real behavioral variation. A **NotificationSender** interface and dispatcher/Strategy can make I/O boundaries, fake testing, and error mapping clearer than switches copied across callers. Idempotency and per-provider contracts still need tests.

### Scenario G — Adding a New Mode Breaks an Old Policy

**PICKUP** is added to delivery methods; a fee function has **fee || 30_000**, charging PICKUP 30,000 instead of 0.

**Diagnosis:** falsy fallback bug, not just repeated switches. Test 0 and unsupported values; use proper parsing/lookup or explicit conditional logic. A data table alone does not guarantee callers use the result properly.

### Scenario H — Two Places Check the Same Status for Different Purposes

Warehouse needs to know **allowed to ship**; accounting needs to know **allowed to issue invoice**. Both check **PAID** along with other conditions.

**Diagnosis:** do not merge into a vague **canProcessPaidOrder**. Define two policies with separate responsibilities, sharing **OrderStatus** and genuinely shared invariants.

### Scenario I — Premature Polymorphism

Only two labels **STANDARD/EXPRESS** come from a table. The team creates two subclasses, two factories, a registry, and multiple DI bindings.

**Diagnosis:** Speculative Generality risk. Without independently changing behavior or dependencies, a switch/table suffices. Measure the cost of a real change before adding abstraction.

### Scenario J — Multiple Cases Because State Needs Transitions

Services independently check **DRAFT/PAID/SHIPPED/COMPLETED** to permit state transitions. One service skips a guard on retry.

**Diagnosis:** centralize valid state transitions with one owner, checking versions/transactions on persistent updates. A label table cannot protect business invariants; a state machine or meaningful entity API may be needed.

## 16. Self-Check Exercises

### Exercise 1 — Is One Switch a Code Smell?

A function **statusLabel** has one switch covering all four cases, used in one place, with **assertNever** and full tests.

**Question:** Does it need to be replaced with a class hierarchy?

**Hint:** No evidence for it. A clear switch may be best. Only create new structures if there are real variants/consumers or maintenance goals.

### Exercise 2 — Same Discriminator, Different Responsibilities

Pricing, UI, and carrier adapter all switch on **DeliveryMode**.

**Question:** Should all three be merged into **DeliveryModeService**?

**Hint:** Not necessarily. Pricing owns the fee policy, UI owns display, adapter owns the provider contract. They can share the type and confirmed service-package source, while avoiding one class knowing all details.

### Exercise 3 — Two Switches Truly Sharing the Same Rule

Email and checkout page both independently compute **free shipping eligibility** via **if/else** chains; one place forgot the domestic condition.

**Question:** How should this be refactored?

**Hint:** Define a named policy with a clear result, and have email/UI use **the quote or finalized result** instead of reapplying the formula. Test thresholds, markets, and methods.

### Exercise 4 — Adding a Type with **default**

Union **PaymentKind** gets **WALLET** added. One function has **default: return false**, so it still compiles without a WALLET branch.

**Question:** How do you detect the missing case?

**Hint:** Exhaustive checking with **never** in default or a **Record<PaymentKind, ...>** table; add tests for WALLET and handle unknowns at runtime boundaries.

### Exercise 5 — Table Containing Zero

~~~typescript
const fees = { STANDARD: 30_000, PICKUP: 0 };
const fee = fees[mode] || 30_000;
~~~

**Question:** What fee does PICKUP get? Why?

**Hint:** It gets 30,000 because **0** is falsy. Use validated lookup and do not fall back with **||** for data where 0 is valid.

### Exercise 6 — Should Strategy Be Used?

Three payment methods **CARD**, **BANK_TRANSFER**, and **WALLET** have different providers, error codes, retries, and refund timelines. Each controller switches and calls an SDK.

**Question:** What is a more suitable choice than a constant table?

**Hint:** Consider ports/adapters and a per-method dispatcher/Strategy, with separate contracts and tests. Do not put the entire transaction in isolated classes while forgetting orchestration, idempotency, and authorization.

### Exercise 7 — A Switch with Fall-Through

In Section 11.1's example, **GOLD** appends **priority** and falls through to **SILVER** to append **support**.

**Question:** Does converting to a map selecting a single branch preserve behavior?

**Hint:** No, if fall-through is intentional. Confirm the rule, test that GOLD receives both privileges/behaviors, and design data/strategy to reflect exact semantics.

### Exercise 8 — Two Conditions Can Be True Simultaneously

A customer is both **VIP** and an employee. Code prioritizes VIP first.

**Question:** Why can you not simply convert to a map keyed by a single boolean?

**Hint:** The two conditions are not mutually exclusive; you must define precedence or a combination policy. Reordering can change behavior. Test overlapping cases.

### Exercise 9 — Impact Map When Adding a New Type

Adding **SAME_DAY** requires editing UI labels, pricing, ETA, vendor mapping, and analytics. A reviewer concludes that editing five files means Shotgun Surgery.

**Question:** Is that conclusion sufficient?

**Hint:** Not yet. Verify which parts hold **one duplicated decision**, and which are separate contracts needing updates. Evaluate by knowledge source and ownership rather than file count.

### Exercise 10 — Does an Enum Guarantee API Data?

TypeScript defines **type DeliveryMode = "STANDARD" | "EXPRESS"**. An HTTP handler writes **req.body.mode as DeliveryMode**.

**Question:** Does this guarantee **"DRONE"** will not be accepted?

**Hint:** No. **as** does not validate at runtime. Use a parser/schema validation, define unsupported errors, and test out-of-type requests.

### Exercise 11 — A Package Table Alongside Policy Versions

The current EXPRESS fee is 60,000, but a quote finalized last month had a fee of 50,000. After refactoring, emails re-render from the current table.

**Question:** Why is there still a bug despite having no repeated switches?

**Hint:** The current table does not replace a transaction snapshot. If finalized quotes must be preserved, store fee/version/effective terms per contract and render from historical data.

### Exercise 12 — Measuring Success After Removing Switches

The team reduced 12 switches into a 40-class registry. Unit tests pass, yet adding a new type requires editing DI, registry, factory, and three adapters; there are no real plugins yet.

**Question:** Is the new design guaranteed to be better?

**Hint:** No. Evaluate comprehension cost, requirement change cost, coupling, runtime testing, and real variants. A table or policy function might fit better. Fewer switches is not the sole metric of success.

## 17. Repeated Switches Diagnostic Notes Template in Code Review

| Field | Evidence to record |
| --- | --- |
| **Discriminator** | Which field or type is checked: mode, status, kind, role, channel? |
| **Case list** | Valid values, source of definition, and unknown/runtime handling path? |
| **Branch sites** | Which switch/if/ternary/lookups, in which modules and callers? |
| **Outputs/side effects** | Does each site return data, mutate state, call SDKs, or emit events? |
| **Same decision?** | Is there evidence of the same policy/contract and same reason to change? |
| **Owner** | Domain policy, entity, UI, adapter, config, or vendor contract? |
| **Symptoms** | Missed edits when adding cases, drifted case lists, error-swallowing defaults, or real bugs? |
| **Counter-evidence** | Could the switches be independent responsibilities, external mappings, or a single appropriate switch? |
| **Minimal choice** | Keep switch, data table, Extract Function/Policy, Strategy, or state machine? |
| **Callers and API** | Are there consumers via DI, plugins, config, generated code, or public APIs? |
| **Behavior preservation** | Value 0, condition order, fall-through, unknowns, errors, side effects, and snapshots? |
| **Testing** | Per-mode tests, overlapping cases, external contracts, exhaustive/static typing, and integration? |
| **Success criteria** | One decision has one clear source, new cases are harder to miss, no unnecessary abstraction/coupling added. |

## Key Takeaways

- **Repeated Switches is not synonymous with "has a switch".** Look for multiple places **classifying the same discriminator** and expressing **one piece of knowledge or decision** prone to drifting on change.
- **Syntactic repetition differs from business repetition.** Two modules checking **"PAID"** do not necessarily share a responsibility; inspect decision sources and reasons to change.
- **A single switch can be the best solution.** With a few clear, exhaustive, tested branches, do not create a Strategy/registry just to delete a keyword.
- **Lookup tables suit fixed data; Strategy suits genuine behavioral variation.** State machines may be needed when branches control state transitions and invariants.
- **Protect all behavior:** value **0**, **default**, **fall-through**, precedence order, runtime errors, side effects, external contracts, and finalized data.
- **TypeScript unions/Records help catch missing cases at compile time**, while JSON/API still needs runtime validation; do not use type assertions to assume valid data.
- **Verify with real change scenarios**, bug history, tests, and maintenance cost; do not measure quality by the number of switches removed.

When you see the same **status**, **mode**, or **type** checked in multiple places, ask three questions: **"Are these places making the same decision or independent decisions?", "When a new case arrives, who is responsible for ensuring every place is right?", "What is the smallest organization that preserves behavior and keeps us from missing cases?"** Answer with context, evidence, and tests before replacing a **switch** with a larger abstraction.
