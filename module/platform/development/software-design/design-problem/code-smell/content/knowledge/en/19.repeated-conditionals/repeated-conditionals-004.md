# Identifying If-Else or Switch Chains Mixing Multiple Responsibilities

A long `if-else` chain or a `switch` with many `case` branches **is not automatically a code smell**. Branching is a fundamental tool for expressing decisions: an application may need to select a policy, classify data, or handle valid states. The problem starts when **the same conditional chain carries multiple responsibilities with independent reasons to change**: calculating fees, checking permissions, selecting a shipping partner, writing to the database, emitting events, and formatting notifications.

When that happens, a fee-change request may touch notification code; a partner integration bug forces developers to read unrelated discount rules. If the same discriminator also appears in other methods, the system may simultaneously suffer from **Repeated Switches**, **Long Method**, **Duplicate Code**, or **Shotgun Surgery**. Yet rushing to turn every branch into a subclass can create more dependencies and abstractions harder to understand than the original.

The lesson **"Identifying If-Else or Switch Chains Mixing Multiple Responsibilities"** belongs to the **Repeated Conditionals** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The goal is learning to **detect responsibility and maintainability risks using context, tests, and metrics**, then choose an evidence-based refactoring technique rather than "deleting every `if`".

## 1. Learning Outcomes

After this lesson, you can:

- Distinguish **the complexity of one decision** from **multiple decisions of unrelated responsibilities mixed into one branch**.
- Spot signs of a `switch` that simultaneously computes pricing, performs I/O, updates state, and sends notifications.
- Inspect **callers, change requests, side effects, tests, and PR history** to identify reasons to change.
- Distinguish harmful **Repeated Switches** from separate `switch` statements sharing a discriminator while serving different contracts.
- Choose **Extract Function**, **Decompose Conditional**, **Separate Phase**, **Replace Conditional with Polymorphism**, **Strategy**, lookup tables, or guard clauses based on evidence.
- Use **discriminated unions** and exhaustiveness checking in TypeScript to guard state branches.
- Refactor while controlling **operation order, transactions, idempotency, error handling, compatibility, and historical data**.
- Write unit/integration/contract tests strong enough to catch unintended changes while splitting branches.

## 2. The Problem Is Not the Keywords `if` or `switch`

Look at three code snippets:

~~~typescript
function shippingFeeVnd(mode: "PICKUP" | "STANDARD"): number {
  return mode === "PICKUP" ? 0 : 25_000;
}
~~~

~~~typescript
function classifyHttpStatus(status: number): string {
  if (status >= 500) return "SERVER_ERROR";
  if (status >= 400) return "CLIENT_ERROR";
  if (status >= 300) return "REDIRECT";
  return "OTHER";
}
~~~

~~~typescript
function describePaymentState(
  state: "PENDING" | "CAPTURED" | "FAILED"
): string {
  switch (state) {
    case "PENDING": return "Processing";
    case "CAPTURED": return "Paid";
    case "FAILED": return "Failed";
  }
}
~~~

These snippets contain conditionals, yet **each serves one clear responsibility**. Most inputs and outcomes can be read straight from the signature. There is no sign that editing notification formatting would cause shipping fee policy to change.

By contrast, a method like the following deserves investigation:

~~~typescript
async function processOrder(order: OrderInput): Promise<void> {
  if (order.deliveryMode === "PICKUP") {
    // Validate pickup location
    // Calculate fee
    // Reserve inventory
    // Schedule store pickup
    // Save order
    // Send store-pickup email
  } else if (order.deliveryMode === "STANDARD") {
    // Validate address
    // Calculate fee
    // Reserve inventory
    // Create standard shipment
    // Save order
    // Send email with shipping info
  } else {
    // Validate EXPRESS cutoff time
    // Calculate fee
    // Reserve inventory
    // Create EXPRESS partner request
    // Save order
    // Send EXPRESS message
  }
}
~~~

**One classification variable `deliveryMode` is deciding many different kinds of behavior.** Code sitting in the same branch does not mean all responsibilities are one. You must determine: does the condition choosing **fee policy** share the same owner and lifecycle as the condition choosing **shipping partner**, **notification recipient**, and **persistence**?

### 2.1. Two Measurements Easily Confused

| Signal | What it tells you | What it does **not** tell you |
| --- | --- | --- |
| Many `if` / `switch` branches | There are multiple decision paths | Every branch is a smell |
| High cyclomatic complexity | Many independent execution paths to reason about/test | Whether branches belong to multiple responsibilities or one valid algorithm |
| Long method | High reading cost and many operations | Whether all operations are unrelated |
| Checking the same enum repeatedly | Multiple sites interpret the same classification type | That all sites must be forced into one class |
| Multiple services change when adding a mode | Wide change scope | That it is definitely Shotgun Surgery; a new contract may legitimately span multiple parts |

Thus, the diagnostic question is: **which responsibility is decided where, owned by whom, and which change forces that place to be edited?**

## 3. Running Scenario: Checkout with Three Fulfillment Options

Suppose a commerce system supports:

- `PICKUP`: customer picks up in store; no shipping fee in the example.
- `STANDARD`: standard shipping; 25,000 VND fee.
- `EXPRESS`: express shipping; 60,000 VND fee, with service-area and cutoff-time conditions.

These amounts are **illustrative values only**, not a real-world fee schedule. Orders have a pre-fee `subtotalVnd` normalized to integer VND. The use case must create the order, reserve inventory, and emit details to execute fulfillment.

### 3.1. An Initial Version Mixing Everything Inside a Switch

~~~typescript
type DeliveryMode = "PICKUP" | "STANDARD" | "EXPRESS";

type CheckoutInput = Readonly<{
  orderId: string;
  customerId: string;
  deliveryMode: DeliveryMode;
  subtotalVnd: number;
  addressId: string | null;
  pickupStoreId: string | null;
}>;

type CheckoutReceipt = Readonly<{
  orderId: string;
  totalVnd: number;
  deliveryMode: DeliveryMode;
}>;

interface CheckoutDependencies {
  inventory: {
    reserve(orderId: string): Promise<void>;
  };
  pickup: {
    createPickup(orderId: string, storeId: string): Promise<void>;
  };
  shipping: {
    createShipment(
      orderId: string,
      addressId: string,
      priority: "NORMAL" | "FAST"
    ): Promise<void>;
  };
  orders: {
    save(receipt: CheckoutReceipt): Promise<void>;
  };
  notifications: {
    send(customerId: string, message: string): Promise<void>;
  };
}

async function checkoutBefore(
  input: CheckoutInput,
  deps: CheckoutDependencies
): Promise<CheckoutReceipt> {
  // Example intentionally mixes responsibilities without transactional guarantees.
  switch (input.deliveryMode) {
    case "PICKUP": {
      if (!input.pickupStoreId) {
        throw new Error("Pickup store required");
      }

      const receipt: CheckoutReceipt = {
        orderId: input.orderId,
        deliveryMode: "PICKUP",
        totalVnd: input.subtotalVnd
      };
      await deps.inventory.reserve(input.orderId);
      await deps.pickup.createPickup(
        input.orderId,
        input.pickupStoreId
      );
      await deps.orders.save(receipt);
      await deps.notifications.send(
        input.customerId,
        "Order is ready for store pickup workflow"
      );
      return receipt;
    }

    case "STANDARD": {
      if (!input.addressId) {
        throw new Error("Delivery address required");
      }

      const receipt: CheckoutReceipt = {
        orderId: input.orderId,
        deliveryMode: "STANDARD",
        totalVnd: input.subtotalVnd + 25_000
      };
      await deps.inventory.reserve(input.orderId);
      await deps.shipping.createShipment(
        input.orderId,
        input.addressId,
        "NORMAL"
      );
      await deps.orders.save(receipt);
      await deps.notifications.send(
        input.customerId,
        "Order is being prepared for standard delivery"
      );
      return receipt;
    }

    case "EXPRESS": {
      if (!input.addressId) {
        throw new Error("Express delivery address required");
      }

      const receipt: CheckoutReceipt = {
        orderId: input.orderId,
        deliveryMode: "EXPRESS",
        totalVnd: input.subtotalVnd + 60_000
      };
      await deps.inventory.reserve(input.orderId);
      await deps.shipping.createShipment(
        input.orderId,
        input.addressId,
        "FAST"
      );
      await deps.orders.save(receipt);
      await deps.notifications.send(
        input.customerId,
        "Order is being prepared for express delivery"
      );
      return receipt;
    }
  }
}
~~~

This snippet compiles against the assumed interfaces, yet **is not a safe production payment/order design**. Calls to reserve inventory, create shipments, save orders, and send notifications span multiple systems without a shared transaction. If `createShipment` succeeds while `orders.save` fails, an orphaned shipment can occur. That defect must be tracked as a distinct risk during refactoring.

### 3.2. Overlapping Responsibilities

| Responsibility | Inside each `case` branch | Who might request a change? |
| --- | --- | --- |
| Input validation | `addressId`, `pickupStoreId` | Product, operational policy |
| Fee calculation | 0 / 25,000 / 60,000 VND | Pricing, promotions |
| Inventory reservation | `inventory.reserve` | Inventory, transaction reliability |
| Fulfillment decision | Pickup vs. shipment; NORMAL/FAST | Fulfillment, logistics |
| Data persistence | `orders.save` | Persistence, schema contract |
| Notification sending | Message templates by delivery method | Customer communication |
| Error handling | Currently scattered/missing | Reliability, operations |

The problem is not just three `case` branches. **A price change**, **a carrier change**, and **an email copy change** all require editing the same `checkoutBefore` method. That makes code review and testing hard to isolate.

### 3.3. Current Responsibility Placement

~~~mermaid
flowchart TD
    I["CheckoutInput"] --> S{"switch deliveryMode"}
    S --> P["PICKUP<br/>validate + fee + reserve + pickup + save + notify"]
    S --> N["STANDARD<br/>validate + fee + reserve + ship + save + notify"]
    S --> X["EXPRESS<br/>validate + fee + reserve + ship + save + notify"]
    P --> O["Multiple external side effects"]
    N --> O
    X --> O
~~~

Stronger evidence than "the function is long" is that **the branches repeat the same I/O sequence and must change for multiple unrelated policies**.

## 4. Distinguishing "One Complex Decision" from "Multiple Mixed Decisions"

Looking at `deliveryMode`, you can ask four questions:

1. **What is the delivery fee?** This is a pricing decision.
2. **What information is needed to receive the order?** This is a validation contract.
3. **What fulfillment action must be created?** This is fulfillment planning.
4. **After recording the order, what should be notified?** This is notification.

All four may use `deliveryMode`, yet **they do not have to live in the same branch block**. Conversely, a fee-calculation algorithm with several conditions on order value, member tier, and delivery mode can still be **one responsibility** if it solely returns the fee.

### 4.1. The Question: "If This Rule Changes, What Must Change Together?"

Hypothetical example:

| Ticket | Pricing | Validation | Fulfillment | Notification |
| --- | --- | --- | --- | --- |
| EXPRESS fee rises from 60,000 to 65,000 VND | **Changes** | No | No | Usually no |
| PICKUP requires a valid store code | No | **Changes** | May check integration | No |
| EXPRESS partner renames service code from FAST to PRIORITY | No | No | **Changes** | No |
| Standard delivery email changes wording | No | No | No | **Changes** |
| Add a new delivery method | Possibly | Possibly | Possibly | Possibly |

When a ticket for **one column** forces you to edit code interleaved with the other three columns, that is a sign of **change coupling**. Yet the last row matters too: adding a delivery mode **genuinely** may require updating related contracts. Multiple files changing does not by itself prove bad design.

### 4.2. Classifying Conditionals by Cause

- **Guard conditionals:** is the input valid, is the caller authorized?
- **Policy selection conditionals:** which fee rate, tax, or discount applies?
- **State transition conditionals:** which state can the current order transition into?
- **Dispatch conditionals:** which adapter/integration gateway to call?
- **Presentation conditionals:** how should labels, emails, or UI be formatted?
- **Technical conditionals:** retries, timeouts, caches, feature flags, versions.

When a single `switch` spans all of these groups, it is well worth investigating **stacked responsibilities**. When it only selects one clear policy, it may still be a sound structure.

## 5. "Repeated Conditionals" Takes Many Forms

### 5.1. The Same Switch Appearing in Multiple Places

Example:

~~~typescript
function feeFor(mode: DeliveryMode): number {
  switch (mode) {
    case "PICKUP": return 0;
    case "STANDARD": return 25_000;
    case "EXPRESS": return 60_000;
  }
}

function isAddressRequired(mode: DeliveryMode): boolean {
  switch (mode) {
    case "PICKUP": return false;
    case "STANDARD": return true;
    case "EXPRESS": return true;
  }
}

function deliveryLabel(mode: DeliveryMode): string {
  switch (mode) {
    case "PICKUP": return "Store pickup";
    case "STANDARD": return "Standard delivery";
    case "EXPRESS": return "Express delivery";
  }
}
~~~

The same enum appears in three places. This is **not necessarily a smell**: fees, validation, and labels have separate reasons to change. Sometimes this expresses responsibilities **better** than one general function doing everything.

Only when a single policy is copied across three modules (such as the exact same fee formula) does it become a **Duplicate Code** candidate worth centralizing.

### 5.2. Repeated Conditionals Inside the Same Function

~~~typescript
function calculateReceipt(
  mode: DeliveryMode,
  subtotalVnd: number
): string {
  const feeVnd = feeFor(mode);
  const totalVnd = subtotalVnd + feeVnd;

  const label = deliveryLabel(mode);
  return label + ": " + totalVnd + " VND";
}
~~~

This is a beneficial split if `feeFor` and `deliveryLabel` have separate contracts. But if helpers are scattered across modules and every change forces maintainers through unnecessary layers, re-examine the organization. **The number of enum checks is not the sole quality metric**.

### 5.3. Conditionals Nested Along Multiple Axes

~~~typescript
if (order.deliveryMode === "EXPRESS") {
  if (order.paymentMethod === "COD") {
    if (order.region === "REMOTE") {
      // ...
    }
  }
}
~~~

A branch may mix **delivery mode**, **payment method**, and **region**, leading to combinations that are hard to test and maintain. Determine whether the axes vary independently or belong to one real policy. You may want **a policy with explicit inputs**, without necessarily creating a subclass per combination.

### 5.4. Conditionals by Version and History

~~~typescript
if (order.pricingVersion === "v1") {
  // Historical rules.
} else {
  // Current rules.
}
~~~

A version branch is not necessarily redundant. Finalized orders or legacy event data may require reading under **the effective version**. Do not delete `v1` just to reduce switch count if replays, refunds, or reconciliation still depend on it.

## 6. Responsibility Map Before Refactoring

Tag each section in `checkoutBefore` by function:

~~~mermaid
flowchart LR
    A["Validated input"] --> B["Delivery pricing<br/>pure quote"]
    A --> C["Delivery requirements<br/>validation"]
    A --> D["Fulfillment planning<br/>create intent"]
    B --> E["Checkout orchestration"]
    C --> E
    D --> E
    E --> F["Atomic order state + outbox"]
    F --> G["Fulfillment worker"]
    F --> H["Notification worker"]
~~~

This is a **candidate architecture**, not a mandate that every product must have workers or an outbox. The diagram highlights:

- **Decisions** can be computed/checked without immediately performing I/O.
- **Orchestration** defines valid ordering and commit boundaries.
- **External side effects** need error-handling and idempotency strategies.
- Components must **not** receive every dependency merely because they share `deliveryMode`.

### 6.1. Why Is Separating "Decision" from "Execution" Useful?

If fee calculation is needed in both preview and checkout, a pure `quoteDelivery` function can be reused. You should never call `createShipment` just to let a customer view a price.

If carrier selection varies by region, a fulfillment planner can return a **plan** that orchestration executes or records. That lets you test decisions without networking while preventing UI previews from creating shipments.

### 6.2. When Not to Split Too Many Layers

For a small application, functions `validateDeliveryInput`, `calculateDeliveryFee`, and `planFulfillment` in **one module** are enough. There is no need to create pricing, fulfillment, and notification microservices. The goal is **responsibility boundaries**, not maximizing file or class counts.

## 7. Small-Scale Refactoring: Extract Function and Guard Clauses

If branches share repeated validation, you can start with **Extract Function**:

~~~typescript
function validateDeliveryInput(input: CheckoutInput): void {
  if (!Number.isSafeInteger(input.subtotalVnd) ||
      input.subtotalVnd < 0) {
    throw new Error("Invalid subtotal");
  }

  if (input.deliveryMode === "PICKUP") {
    if (!input.pickupStoreId) {
      throw new Error("Pickup store required");
    }
    return;
  }

  if (!input.addressId) {
    throw new Error("Delivery address required");
  }
}
~~~

`validateDeliveryInput` checks only the conditions of this example. In a real system, checking customer permissions, address/store existence, and service coverage may require adapters/domain services; do not cram I/O into a pure validation function if that obscures the contract.

### 7.1. Guard Clauses Reduce Nesting, Not Responsibility Mixing

~~~typescript
function validateSubtotal(subtotalVnd: number): void {
  if (!Number.isSafeInteger(subtotalVnd)) {
    throw new Error("Subtotal must be an integer");
  }
  if (subtotalVnd < 0) {
    throw new Error("Subtotal cannot be negative");
  }
}
~~~

Turning deep `if-else` nesting into guard clauses improves readability, yet if the method still holds pricing, shipment, persistence, and email, **Long Method and mixed responsibilities remain**. This can be a good preparatory step, not the final solution.

### 7.2. Do Not Move Logic into Meaningless Helpers

Names like `handleCase1` or `doProcessing` merely hide code blocks in another file. Pick business-meaningful names with clear contracts: `calculateDeliveryFeeVnd`, `validateFulfillmentFacts`, `planFulfillment`, or `scheduleNotification`.

## 8. Extracting Fee Calculation into a Pure Decision

A fee function can use `switch` while holding **only one responsibility**:

~~~typescript
function calculateDeliveryFeeVnd(mode: DeliveryMode): number {
  switch (mode) {
    case "PICKUP":
      return 0;
    case "STANDARD":
      return 25_000;
    case "EXPRESS":
      return 60_000;
  }
}
~~~

This is a reasonable case to **keep the switch**. There is no need to create three subclasses when each case is just a number and there is no evidence of complex, independent fee-policy lifecycles.

### 8.1. Lookup Tables When Data Is Truly Data

~~~typescript
const baseFeeVndByMode: Readonly<Record<DeliveryMode, number>> = {
  PICKUP: 0,
  STANDARD: 25_000,
  EXPRESS: 60_000
};

function calculateBaseFeeVnd(mode: DeliveryMode): number {
  return baseFeeVndByMode[mode];
}
~~~

Tables help for fixed mappings. However:

- If fees depend on tenant, time, region, or promotions, a simple constant table is insufficient.
- `Readonly<Record<...>>` aids type checking; it does not freeze objects at runtime.
- If data comes from JSON or partners, an unknown string can still arrive at runtime. Validate inputs at the boundary.
- Do not stuff email/shipping logic into callback fields of a "giant table" just to avoid the word `switch`.

### 8.2. Checking Arithmetic and Currency

Simplifying the example does not mean ignoring money types. `subtotalVnd + deliveryFeeVnd` can overflow the safe integer range on huge inputs. In production, you may need `Money` with currency/minor units and explicit rounding rules. Add Value Objects when risk is significant; do not mix money-policy changes into the same branch-refactoring PR unless requested.

## 9. Separating Fulfillment Selection into Its Own Decision

Fulfillment can be modeled as a **discriminated union** carrying the exact data needed for each option.

~~~typescript
type FulfillmentPlan =
  | Readonly<{
      kind: "STORE_PICKUP";
      orderId: string;
      pickupStoreId: string;
    }>
  | Readonly<{
      kind: "SHIP";
      orderId: string;
      addressId: string;
      priority: "NORMAL" | "FAST";
    }>;

function planFulfillment(input: CheckoutInput): FulfillmentPlan {
  switch (input.deliveryMode) {
    case "PICKUP": {
      if (!input.pickupStoreId) {
        throw new Error("Pickup store required");
      }
      return {
        kind: "STORE_PICKUP",
        orderId: input.orderId,
        pickupStoreId: input.pickupStoreId
      };
    }

    case "STANDARD": {
      if (!input.addressId) {
        throw new Error("Delivery address required");
      }
      return {
        kind: "SHIP",
        orderId: input.orderId,
        addressId: input.addressId,
        priority: "NORMAL"
      };
    }

    case "EXPRESS": {
      if (!input.addressId) {
        throw new Error("Delivery address required");
      }
      return {
        kind: "SHIP",
        orderId: input.orderId,
        addressId: input.addressId,
        priority: "FAST"
      };
    }
  }
}
~~~

Here, `planFulfillment` **does not call shipping, save orders, or send emails**. It only translates a customer choice into a meaningful plan.

If `SAME_DAY` mode is added, the team decides its corresponding plan. That change truly belongs to **fulfillment planning**. There is no reason pricing or notification logic should be shoved into this function.

### 9.1. A Switch in the Planner Is Completely Reasonable

We still use `switch` inside `planFulfillment`. If the criterion were "zero occurrences of `switch`", this refactoring would fail that criterion; in reality, **responsibilities are clearer and side effects are separated**. That is a verifiable improvement.

### 9.2. When Express Eligibility Checks Are Needed

If EXPRESS also depends on serviceable zones and cutoff times, the planner may need a `DeliveryEligibilityPolicy` or a serviceability snapshot passed from the application layer. Do not let a pure function secretly call partner APIs without expressing the dependency.

Complex policies can use decision tables, strategies, or domain services. Do not dump optional fields onto every plan just to force all modes into one shape.

## 10. Discriminated Types and Exhaustiveness in TypeScript

One risk when extending an enum/discriminated union is forgetting to handle the new case. With a closed union type, TypeScript can help detect omissions at compile time.

~~~typescript
type PaymentStatus = "PENDING" | "CAPTURED" | "FAILED";

function assertNever(value: never): never {
  throw new Error("Unexpected case: " + String(value));
}

function describePaymentStatus(status: PaymentStatus): string {
  switch (status) {
    case "PENDING": return "Processing";
    case "CAPTURED": return "Captured";
    case "FAILED": return "Failed";
    default: return assertNever(status);
  }
}
~~~

When adding a new literal to `PaymentStatus` without a corresponding case, the compiler reports an error at `assertNever(status)`. This is especially useful for closed branches.

However, JSON from APIs, queues, or databases can contain invalid strings at **runtime**, regardless of TypeScript declarations. Validate at the boundary before treating raw data as `PaymentStatus`. `assertNever` protects **type-checked code**; it does not replace input validation.

### 10.1. Do Not Abuse "Silent" Defaults

~~~typescript
function badFeeFor(mode: string): number {
  switch (mode) {
    case "PICKUP": return 0;
    case "STANDARD": return 25_000;
    default: return 60_000;
  }
}
~~~

On a new mode or invalid input, `default` silently applies the EXPRESS fee. That can cause business bugs. Choose fallback handling **per contract**, and if invalid modes must be rejected, reject them explicitly instead of returning a "convenient" value.

## 11. Separating Orchestration from Decisions and Side Effects

One post-refactoring organization: the application computes a plan, then commits an execution intent. The example below uses a **port** for the write boundary, without assuming all systems share a single database transaction.

~~~typescript
type CheckoutPlan = Readonly<{
  receipt: CheckoutReceipt;
  fulfillment: FulfillmentPlan;
  notificationKind: "PICKUP" | "STANDARD" | "EXPRESS";
}>;

function planCheckout(input: CheckoutInput): CheckoutPlan {
  validateDeliveryInput(input);

  const deliveryFeeVnd =
    calculateDeliveryFeeVnd(input.deliveryMode);

  const receipt: CheckoutReceipt = {
    orderId: input.orderId,
    deliveryMode: input.deliveryMode,
    totalVnd: input.subtotalVnd + deliveryFeeVnd
  };

  return {
    receipt,
    fulfillment: planFulfillment(input),
    notificationKind: input.deliveryMode
  };
}
~~~

`planCheckout` only builds the plan. Although it uses both pricing and fulfillment, its role is **combining pure outcomes for a single request**, without emitting side effects. This level of orchestration is acceptable while it stays short, clear, and free of tangled policy logic.

A write port:

~~~typescript
interface CheckoutCommitPort {
  commitCheckoutPlan(plan: CheckoutPlan): Promise<void>;
}

class CheckoutUseCase {
  constructor(private readonly commits: CheckoutCommitPort) {}

  async execute(input: CheckoutInput): Promise<CheckoutReceipt> {
    const plan = planCheckout(input);
    await this.commits.commitCheckoutPlan(plan);
    return plan.receipt;
  }
}
~~~

### 11.1. What the Write Port Must Actually Guarantee

The name `commitCheckoutPlan` **does not create a transaction by itself**. The implementing adapter must specify:

- Checking order state and proper authorization.
- Reserving inventory under the consistency guarantees the product requires.
- Persisting fee/policy snapshots and fulfillment intent.
- Preventing duplicate orders or duplicate side effects on retry.
- If events exist, ensuring consistency between DB state and outbox.
- Ensuring failures do not leave unrecoverable intermediate states.

If inventory, shipping, and payment live in separate systems, a single database transaction cannot span all of them. You may need **sagas, outboxes, idempotency, or compensation**. The lesson here is separating **branch decisions** from **reliable execution**, not claiming function extraction solves distributed transactions.

### 11.2. Post-Refactoring Workflow

~~~mermaid
flowchart TD
    I["CheckoutInput"] --> V["Validate input"]
    V --> PR["DeliveryPricing<br/>feeVnd"]
    V --> FP["FulfillmentPlanner<br/>plan"]
    PR --> CP["CheckoutPlan"]
    FP --> CP
    CP --> UC["CheckoutUseCase"]
    UC --> CO["CommitPort<br/>state + intent/outbox"]
    CO --> W["Workers/adapters<br/>execute & retry"]
    W --> N["Notification"]
~~~

This pattern fits when tasks require reliable side effects. For a small application without queues, you still separate decision from execution, though **you do not necessarily** implement an outbox/worker.

## 12. Notification Can Use the Same Discriminator Without Sharing Responsibility

A notification mapper:

~~~typescript
function notificationTemplateFor(
  mode: DeliveryMode
): "PICKUP_READY" | "STANDARD_PREPARING" | "EXPRESS_PREPARING" {
  switch (mode) {
    case "PICKUP": return "PICKUP_READY";
    case "STANDARD": return "STANDARD_PREPARING";
    case "EXPRESS": return "EXPRESS_PREPARING";
  }
}
~~~

This is a separate conditional serving **notification**. If email content changes, we do not need to touch `calculateDeliveryFeeVnd`. If the EXPRESS fee changes, we do not need to touch templates.

Having two `switch` statements on `mode` in **two different policies** can be **proper separation of responsibilities**. Do not "merge them into a `DeliveryEverythingStrategy` class" just to leave only one switch.

### 12.1. When Duplication Is Real

If three places compute the same `deliveryFeeVnd` using the same formula and version, changing the EXPRESS fee requires updating all three. That is **the same knowledge duplicated**. Extracting one fee policy or sharing a contract across flows reduces risk.

### 12.2. When Syntax Matches but Meaning Differs

Quoting a new order and refunding a historical order may both inspect `deliveryMode` yet use **different policy versions**. Merging them into one current-only function can miscalculate finalized amounts. Consider versions, snapshots, and effective times.

## 13. When to Use Strategy or Replace Conditional with Polymorphism?

If each delivery mode has **a cohesive set of behaviors** and genuinely different variants appear frequently, a `switch` may start bloating. Then **Strategy** or **Replace Conditional with Polymorphism** is a candidate.

Example of a contract **for pricing only**, not swallowing notification and storage:

~~~typescript
interface DeliveryFeePolicy {
  readonly mode: DeliveryMode;
  feeVnd(subtotalVnd: number): number;
}

class PickupFeePolicy implements DeliveryFeePolicy {
  readonly mode = "PICKUP" as const;

  feeVnd(_subtotalVnd: number): number {
    return 0;
  }
}

class StandardFeePolicy implements DeliveryFeePolicy {
  readonly mode = "STANDARD" as const;

  feeVnd(_subtotalVnd: number): number {
    return 25_000;
  }
}

class ExpressFeePolicy implements DeliveryFeePolicy {
  readonly mode = "EXPRESS" as const;

  feeVnd(subtotalVnd: number): number {
    // Illustrative policy: flat fee in the example.
    void subtotalVnd;
    return 60_000;
  }
}

class DeliveryFeeRegistry {
  constructor(
    private readonly policies:
      ReadonlyMap<DeliveryMode, DeliveryFeePolicy>
  ) {}

  feeVnd(mode: DeliveryMode, subtotalVnd: number): number {
    const policy = this.policies.get(mode);
    if (!policy) {
      throw new Error("Unsupported delivery mode");
    }
    return policy.feeVnd(subtotalVnd);
  }
}
~~~

This pattern can make sense when each policy has many rules, configuration sources, or its own lifecycle. For the example returning just 0/25,000/60,000 VND, **three classes + a registry are more complex than a `switch` or lookup table**. That is the key point: **a pattern is only worth using when it proves its value**.

### 13.1. Signs Favoring Strategy

- Multiple variants of **the same responsibility** have significantly different algorithms.
- Each variant has its own tests and dependencies.
- Adding a new variant should not require editing a large `if-else` block containing detailed logic of other variants.
- The application needs to select implementations via configuration or dependency injection.
- A stable interface can accurately describe input/output invariants.

### 13.2. Signs Not to Use Strategy Yet

- Just three constants or a simple mapping.
- Branches rarely change, are clear, and are easy to test.
- The conditionals span **different responsibilities**: merging into one generic strategy only increases coupling.
- "Adding a new mode" is rare, whereas each policy tweak requires editing both the registry and multiple classes.
- You still must add a branch at integration boundaries, yet the pattern tricks the team into thinking all risk is gone.

### 13.3. Do Not Create a Giant Strategy

An interface like the following is suspect:

~~~typescript
interface EverythingDeliveryStrategy {
  calculateFee(): number;
  validateAddress(): Promise<void>;
  reserveInventory(): Promise<void>;
  chargePayment(): Promise<void>;
  createShipment(): Promise<void>;
  saveOrder(): Promise<void>;
  sendNotification(): Promise<void>;
}
~~~

The interface bundles **pricing, validation, inventory, payment, fulfillment, persistence, and communication**. It may merely turn a big `switch` into **three big classes** with multiple reasons to change. If responsibilities differ, split contracts along proper boundaries.

## 14. Decision Table for Multiple Conditional Axes

If a rule depends on multiple variables (member tier, delivery mode, subtotal, delivery zone), multi-level nested `if`s make it hard to see all combinations.

Illustrative assumption: free `STANDARD` delivery for `GOLD` when subtotal meets the threshold; `PICKUP` is always free; `EXPRESS` always charges a fee.

| Delivery mode | Member tier | Subtotal after discount | Fee in example |
| --- | --- | --- | --- |
| `PICKUP` | Any | Any | 0 |
| `STANDARD` | `GOLD` | From 500,000 VND | 0 |
| `STANDARD` | Other | Any | 25,000 |
| `STANDARD` | `GOLD` | Below 500,000 VND | 25,000 |
| `EXPRESS` | Any | Any | 60,000 |

Tables help inspect **exclusions, precedence, and missing regions**, especially when logic has repeated condition groups.

A single-responsibility function:

~~~typescript
type MemberTier = "REGULAR" | "GOLD";

type DeliveryPriceFacts = Readonly<{
  mode: DeliveryMode;
  tier: MemberTier;
  afterDiscountVnd: number;
}>;

function quoteDeliveryFeeVnd(facts: DeliveryPriceFacts): number {
  if (facts.mode === "PICKUP") {
    return 0;
  }
  if (facts.mode === "EXPRESS") {
    return 60_000;
  }

  const eligibleForFreeStandard =
    facts.tier === "GOLD" &&
    facts.afterDiscountVnd >= 500_000;

  return eligibleForFreeStandard ? 0 : 25_000;
}
~~~

Here there are `if`s and a ternary operator, yet every branch answers **one question: what is the delivery fee?** That can be a better design than a complex strategy system.

### 14.1. Avoid Table-Driven Abstractions That Cannot Express Rules Clearly

If policies depend on exchange-rate sources, regional legal conditions, or effective date ranges, an array of objects with `predicate` and `action` fields may simply hide hard-to-read logic. Only use a data table when it expresses rules more clearly, has deterministic precedence, and covers cases with tests.

## 15. Diagnosing Repeated Conditionals Across Layers

Suppose these files/methods all contain `switch (order.deliveryMode)`:

| Component | Decision | Same responsibility as pricing? |
| --- | --- | --- |
| `DeliveryFeePolicy` | Delivery fees and promotions | Itself |
| `FulfillmentPlanner` | Pickup vs. shipping | **No** |
| `NotificationPresenter` | Notification templates | **No** |
| `CheckoutController` | DTO validation | Possibly different boundary |
| `OrderHistoryReport` | Labels and legacy transaction snapshots | **No**; may depend on version |
| `CheckoutService` | Recomputes fee with its own formula | **Possible knowledge duplication** |

Do not apply one blanket answer to the whole table. Clone detection can find identical chains yet cannot tell **one rule from multiple responsibilities**.

### 15.1. Choosing Appropriate Evidence

- **Caller:** is the function called during preview, checkout, cancellation, or reporting?
- **Input:** same data and meaning? Does one place use pre-discount total while another uses post-discount total?
- **Output:** fee, shipment plan, label, or event?
- **Side effects:** persistence, messaging, inventory reservation, or payment?
- **Effective time:** current policy or historical?
- **Reason to change:** which tickets edit it, and who is the owner?
- **Contract:** are there external consumers or versioning?
- **Tests:** when one rule changes, which assertions must change together?

A **good diagnosis** pinpoints which conditional mixes **two or more reasons to change**, rather than merely noting "many switches".

## 16. Change History and Change Coupling

Use Git/tickets as **supporting signals**:

| Illustrative PR/ticket | Component that genuinely changes | Meaning |
| --- | --- | --- |
| Increase EXPRESS fee | Pricing | If notification must be edited, they may be tangled |
| Switch NORMAL shipping carrier | Fulfillment adapter | Pricing usually does not need to change |
| Update PICKUP email template | Notification | Fee/fulfillment logic does not need to change |
| Add PICKUP feature | Pricing, validation, fulfillment, notification | Different contracts **genuinely** gained a new case |
| Fix duplicate shipment on retry | Orchestration/idempotency | Not a reason to change fees |

If the same method is edited for all five tickets, that signals **multiple responsibilities living in one place**. Yet if a new delivery mode touches four modules, do not jump to Shotgun Surgery; four contracts may legitimately need to represent the new mode.

### 16.1. Helpful Metrics That Do Not Replace Judgment

| Metric | Question it prompts | Limitation |
| --- | --- | --- |
| Cyclomatic complexity | How many control paths must be understood/tested? | Does not distinguish policy from I/O |
| Branches on same discriminator | Does the mode have many interpretation sites? | Separate policies can still be valid |
| LOC/method length | Is the method hard to grasp? | A single-responsibility algorithm can be long |
| Side effects inside a branch | Are multiple writes/integrations mixed? | A valid command may orchestrate multiple side effects |
| Reasons to change | Does one method have multiple owners/tickets? | Requires reading history and real scope |
| Change coupling | Which files co-change in the same ticket? | Intentional contract changes can span many files |
| Branch/condition coverage | Have all branches been tested? | Coverage does not prove assertions are right |
| Default/fallback count | Are cases silently swallowed? | A fallback can be a valid requirement |
| Per-mode bug regressions | Were there missed-branch bugs when adding a mode? | Requires root-cause analysis, not blaming `switch` |

There is no universal threshold like "more than five `if`s requires Strategy". Judge by **responsibility, modifiability, and defect impact**.

## 17. Writing Protective Tests Before Splitting Branches

### 17.1. Simple Fee Unit Tests

~~~typescript
describe("calculateDeliveryFeeVnd", () => {
  it.each([
    ["PICKUP", 0],
    ["STANDARD", 25_000],
    ["EXPRESS", 60_000]
  ] as const)("quotes %s as %i VND", (mode, expected) => {
    expect(calculateDeliveryFeeVnd(mode)).toBe(expected);
  });
});
~~~

This test protects the pricing result of the **illustrative version**; it does not assert that all of checkout ran properly. If EXPRESS policy changes, pricing tests are where criteria update.

### 17.2. Unit Tests for the Planner's Own Behavior

~~~typescript
describe("planFulfillment", () => {
  const base: CheckoutInput = {
    orderId: "order-1",
    customerId: "customer-1",
    deliveryMode: "STANDARD",
    subtotalVnd: 100_000,
    addressId: "addr-1",
    pickupStoreId: null
  };

  it("plans pickup without a shipment", () => {
    expect(planFulfillment({
      ...base,
      deliveryMode: "PICKUP",
      addressId: null,
      pickupStoreId: "store-1"
    })).toEqual({
      kind: "STORE_PICKUP",
      orderId: "order-1",
      pickupStoreId: "store-1"
    });
  });

  it("plans express shipment with FAST priority", () => {
    expect(planFulfillment({
      ...base,
      deliveryMode: "EXPRESS"
    })).toEqual({
      kind: "SHIP",
      orderId: "order-1",
      addressId: "addr-1",
      priority: "FAST"
    });
  });

  it("rejects standard shipping without an address", () => {
    expect(() => planFulfillment({
      ...base,
      addressId: null
    })).toThrow("Delivery address required");
  });
});
~~~

Planner tests need no mocks for email, database, or inventory. This shows the responsibility has been separated from I/O. If `planFulfillment` later calls a gateway or persists data, tests will have to change, prompting a check on whether a new responsibility boundary was broken.

### 17.3. Testing Plan Composition

~~~typescript
describe("planCheckout", () => {
  it("combines one quote and one fulfillment plan", () => {
    const input: CheckoutInput = {
      orderId: "order-2",
      customerId: "customer-2",
      deliveryMode: "EXPRESS",
      subtotalVnd: 100_000,
      addressId: "addr-2",
      pickupStoreId: null
    };

    const plan = planCheckout(input);

    expect(plan.receipt.totalVnd).toBe(160_000);
    expect(plan.fulfillment).toEqual({
      kind: "SHIP",
      orderId: "order-2",
      addressId: "addr-2",
      priority: "FAST"
    });
    expect(plan.notificationKind).toBe("EXPRESS");
  });
});
~~~

This tests **decision data**, not transactions. It catches refactorings that accidentally apply mismatched modes between pricing and fulfillment.

## 18. Testing Side Effects, Ordering, and Failure Modes

A `switch` mixing multiple I/O operations may hide that **execution order is part of the contract**. When splitting, do not test only return values.

### 18.1. Testing the Write Port at the Application Boundary

~~~typescript
describe("CheckoutUseCase", () => {
  it("commits one plan and returns its receipt", async () => {
    const commitCheckoutPlan = jest.fn().mockResolvedValue(undefined);
    const useCase = new CheckoutUseCase({
      commitCheckoutPlan
    });

    const input: CheckoutInput = {
      orderId: "order-3",
      customerId: "customer-3",
      deliveryMode: "STANDARD",
      subtotalVnd: 100_000,
      addressId: "addr-3",
      pickupStoreId: null
    };

    const receipt = await useCase.execute(input);

    expect(receipt.totalVnd).toBe(125_000);
    expect(commitCheckoutPlan).toHaveBeenCalledTimes(1);

    const plan = commitCheckoutPlan.mock.calls[0][0] as CheckoutPlan;
    expect(plan.fulfillment).toEqual({
      kind: "SHIP",
      orderId: "order-3",
      addressId: "addr-3",
      priority: "NORMAL"
    });
  });
});
~~~

This test ensures **the application use case passes a valid plan to the port**. It does not prove the port executes an atomic transaction; verifying that requires adapter/DB/worker integration tests.

### 18.2. Integration Test Matrix

| Scenario | Invariant to protect | Test type |
| --- | --- | --- |
| Valid Standard | Correct total, NORMAL plan | Use case + integration |
| Valid Pickup | No shipment created; pickup plan exists | Integration |
| Valid EXPRESS | FAST priority per contract | Integration |
| Missing address | No unintended order write / inventory lock | Boundary + integration |
| Out of stock | No shipment/notification as if succeeded | Failure integration |
| DB commit fails | Side-effect intents are not mistakenly emitted | Transaction/outbox |
| Duplicate worker run | Does not create two shipments for one order | Idempotency |
| Checkout retry after timeout | Single order recorded per idempotency contract | Workflow |
| New mode added | Key policies handle or explicitly reject | Typecheck + contract |
| Historical order | Locked fee is not recalculated by new policy | Persistence/reporting |

Without integration tests for critical boundaries, **there is insufficient evidence to claim a refactoring preserves all behavior**.

### 18.3. Do Not Reorder Side Effects Arbitrarily

An Extract Function can accidentally change:

~~~text
Before: validate → reserve → create shipment → save → notify
After:  save → notify → reserve → create shipment
~~~

The two flows are **not equivalent** when any step fails or times out. Switching to persisting intents and executing asynchronously can also change when customers receive notifications or order status updates. That is an **architectural/behavioral change** needing separate acceptance criteria and rollout, not merely "cleaning up a `switch`".

If the goal is strictly behavior-preserving refactoring, extract **pure decisions and validation** first, then alter transaction boundaries in a step with its own tests and design. If legacy code already had transactional bugs, fixing them is reasonable but must be stated explicitly.

## 19. When Is Decompose Conditional Needed?

Sometimes an `if` does not repeat, yet a complex condition obscures intent.

~~~typescript
if (
  customer.tier === "GOLD" &&
  deliveryMode === "STANDARD" &&
  subtotalAfterDiscountVnd >= 500_000 &&
  !coupon.isShippingOnly
) {
  // free standard shipping
}
~~~

A clearer form:

~~~typescript
type FreeShippingFacts = Readonly<{
  isGoldMember: boolean;
  mode: DeliveryMode;
  subtotalAfterDiscountVnd: number;
  couponIsShippingOnly: boolean;
}>;

function qualifiesForFreeStandardShipping(
  facts: FreeShippingFacts
): boolean {
  return facts.isGoldMember &&
    facts.mode === "STANDARD" &&
    facts.subtotalAfterDiscountVnd >= 500_000 &&
    !facts.couponIsShippingOnly;
}
~~~

The named function states **the decision condition**. Strategy is unnecessary when all inputs belong to one rule. Still, verify whether `couponIsShippingOnly` truly belongs to that policy; do not assume from legacy code that every existing clause is business-correct.

### 19.1. Conditionals with Side Effects Require Extra Care

~~~typescript
if (await inventory.reserve(orderId) && hasValidAddress(order)) {
  // ...
}
~~~

If `reserve` mutates inventory, extracting and reordering operands can change results due to **short-circuit evaluation**. Inspect contracts and side effects before "cleaning up" conditions. Separating read-only validation from the reserve command is usually better; changing the order may be a business bug fix requiring tests and clear description.

## 20. When Is a Large Switch Still Reasonable?

Cases that can stay as-is or only be lightly refined:

1. **Parser/compiler:** One switch over many token types sharing the single responsibility of parsing, with full tests and clear structure.
2. **State machine with strict contracts:** Selecting transitions by state and event may belong in one place to protect the whole transition graph.
3. **Protocol mapper:** Translating status codes from an external standard to domain values with exhaustive mapping.
4. **Simple flat fee tiers:** A table or switch with several cases is easier to read than a subclass tree.
5. **A closed enum with uniform cases:** Cases differ only in data, change rarely, and have sufficient tests.

Questions to verify before removing one:

- Does the switch answer **one clear question**?
- Do all branches share the same output shape, errors, and valid side effects?
- Are multiple independent policies crammed into one case?
- Is there bug/churn evidence caused by this method holding too many responsibilities?
- Does the replacement pattern genuinely lower maintainer complexity?

Do not use "number of branches" as the sole reason.

## 21. Refactoring Approaches to Avoid

### 21.1. Creating One Class per Case When Only a Constant Differs

Three classes returning three flat fees add more boilerplate than a small table. Without independent reasons to change or distinct algorithms, the new abstraction may lack value.

### 21.2. Pushing Every Case into One Giant Strategy

A Strategy containing payment, email, inventory, shipment, and persistence is just **Long Method/Large Class multiplied into several versions**. Split by responsibility first, then see which variants merit Strategy.

### 21.3. Using a Central Context Holding Every Dependency

~~~typescript
function processDelivery(
  context: EverythingContext,
  mode: DeliveryMode
) {
  // Now every branch can access DB, mailer, secrets...
}
~~~

Replacing multiple dependencies with `EverythingContext` does not fix mixed responsibilities; it can also create **Global Data or a disguised service locator** if the object is shared, mutable, or passed everywhere. Use narrow interfaces per use case.

### 21.4. Copying the Same Rule into Multiple Policies

When separating pricing and checkout, if both need the latest fee, do not copy the same pricing `switch` into both. Verify **same knowledge source**, and properly share the policy when needed.

### 21.5. Splitting Too Far Apart So the Flow Becomes Unreadable

If a simple algorithm is shattered into too many vaguely named helpers, readers must open many files to understand one calculation. Prefer **structure where responsibilities are easy to locate** over minimizing line count per function.

### 21.6. Adding a Default That Hides Every Unknown Mode

A `default: return 0` can give free shipping on malformed data. Only add fallbacks when the contract is explicit and tested.

### 21.7. Ignoring Versioning

Historical orders carry fee snapshots and older shipping contracts. Replacing every `switch` with the latest unversioned policy can corrupt document reproduction. Read records and contracts before deleting legacy code.

### 21.8. Bundling Bug Fixes and Refactoring Without Saying So

If you simultaneously change the free-shipping threshold and split cases, reviewers cannot tell whether differing outputs are bugs or features. Separate behavior-preserving changes from business requirement changes whenever possible.

## 22. Relationship to Other Code Smells in the Module

| Code smell | Can co-occur with responsibility-mixing switches | Verify before fixing |
| --- | --- | --- |
| **Long Method** | Cases contain validation, pricing, database, email, error handling | How many independent decisions and side effects exist? |
| **Large Class** | `CheckoutService` owns all pricing, inventory, shipping, notifications | Do the parts have independent reasons to change? |
| **Duplicate Code** | Same fee formula repeated in preview, checkout, reporting | Do those sites genuinely share policy/version? |
| **Feature Envy** | Cases read deeply into shipping/provider/customer data and decide for another domain | Which object/policy owns the rule? |
| **Shotgun Surgery** | Adding a new mode forces editing multiple copies of fee logic, check branches, events | Which site is the true shared source, and which are independent contracts? |
| **Repeated Conditionals** | Same discriminator interpreted across multiple features | Should rules be shared or responsibilities separated? |

### 22.1. "One Switch for Everything" Does Not Solve Shotgun Surgery

You could make adding a mode touch only **one file** by putting every policy into `DeliveryGodService`. Yet then every ticket about fees, notifications, or addresses hits that same file. Such a design converts scattering cost into **over-centralization**, without reducing risk.

### 22.2. "Multiple Switches" Does Not Automatically Mean Duplicate Code

A switch choosing fees and a switch choosing email copy use the same enum yet represent different knowledge. Merging them just to cut down on `switch` keywords can be the wrong abstraction. The goal is **avoiding duplication of rules that must stay consistent**, not avoiding identical syntactic forms.

### 22.3. Feature Envy Requires Checking What Information a Method Reads

If each case repeatedly digs into `provider.contract.zoneRules` and `provider.rateTable` to calculate fees itself, the policy may belong in `ShippingRatePolicy` or the partner adapter. Yet a controller reading a DTO to pick a use case is not Feature Envy if it is only orchestrating.

## 23. Diagnostic Method Using a Real Ticket

Suppose a ticket arrives:

> "Add `SAME_DAY` delivery for two cities. Fee rates and eligibility rules are owned by the logistics team. The system must not create a shipment without an address; sending email may happen after the order is confirmed."

Before coding, build a table:

| Question | Evidence to gather |
| --- | --- |
| Where is `deliveryMode` used? | Callers, queries, switches in pricing, fulfillment, notification |
| How does `SAME_DAY` differ from EXPRESS? | SLA, cutoff time, zones, carrier, fee |
| Which contracts must change? | Request DTO, UI choice, pricing, fulfillment, email, events |
| Are historical policy versions stored? | Order snapshots, API/schema versions |
| Which side effects are irreversible? | Saving order, reserving inventory, creating shipment, sending notification |
| What if the provider times out? | Retries/idempotency, pending state, compensation |
| Which tests protect this? | Policy boundaries, missing address, early cutoff, duplicate requests |
| What is still unclear? | Effective date, supported zones, cutoff, cancellation rights |

From there, you can conclude:

- `DeliveryPricePolicy` needs a rule for `SAME_DAY`.
- `FulfillmentPlanner` needs a valid plan option; execution adapters may change.
- `NotificationPresenter` needs a new template if product requires it.
- `CheckoutUseCase` should not rewrite every policy; it only combines results and orchestrates commits.
- Changes across multiple policies may be **right by responsibility**, whereas a fee change forcing notification edits signals a potential problem.

**That is evidence-based diagnosis**, not "there are four switches so create four subclasses".

## 24. Practice Exercises

### Exercise A — Is a Long Switch a Smell?

`parseToken` has 18 `case` branches for 18 token types, only returning AST nodes per a thoroughly tested grammar.

**Hint:** Many cases do not prove mixed responsibilities. If the function truly only parses and is readable/testable, keeping the switch can be sensible. Inspect real complexity and parser invariants.

### Exercise B — One Case Doing Everything

`checkout` has three cases `PICKUP`, `STANDARD`, and `EXPRESS`; each calculates fees, reserves inventory, creates shipments, saves the order, and sends email.

**Hint:** Multiple reasons to change live inside the same branch. Investigate separating pricing, fulfillment planning, orchestration, and notification; preserve ordering/transactions with tests.

### Exercise C — Two Switches on the Same Enum with Different Meanings

One switch computes fees; another displays labels. A reviewer asks to "merge due to duplicate discriminator".

**Hint:** Insufficient evidence. Verify whether they share **the same knowledge** or merely the same classification. Keeping two separate switches allows each responsibility to change independently.

### Exercise D — Three Copies of the Same Fee Policy

Pricing in preview, checkout, and worker all share the same EXPRESS formula. When the fee changed, one place was missed.

**Hint:** This signals Duplicate Code of the same knowledge and potential Shotgun Surgery. Consider sharing the policy under the proper version/contract.

### Exercise E — Adding a New Mode

TypeScript adds `"SAME_DAY"` to `DeliveryMode`, yet a `switch` has `default: return 0`. The system automatically makes the new mode free.

**Hint:** Fallback masks unsupported input. Use union types and exhaustiveness checks, boundary validation, and per-mode contract tests.

### Exercise F — Strategy Doing Too Much

Each `DeliveryStrategy` implementation is expected to calculate fees, call the gateway, reserve inventory, save the order, and send email.

**Hint:** Likely the wrong abstraction. Responsibilities have different owners and reasons to change. A strategy should encapsulate **one stable kind of variation**, not become a God Object.

### Exercise G — Refactoring Changes Order

Before extracting functions: `reserve → createShipment → save → notify`. After refactoring: `save → notify → reserve → createShipment`.

**Hint:** This is not an obviously behavior-preserving transformation; failures at intermediate steps leave different states. Test failure modes, transactions, retries, and business criteria.

### Exercise H — Historical Data

`shippingFeeV1` and `shippingFeeV2` both switch on mode with different thresholds. The team wants to keep only v2 to reduce code.

**Hint:** Check fee snapshots, effective times, replays/refunds/reconciliation. Deleting an old version while historical obligations remain can corrupt results.

### Exercise I — Complex Conditionals, Single Responsibility

`quoteDeliveryFeeVnd` checks mode, tier, order value, and promotions; it makes no database calls and emits no events.

**Hint:** This can be a valid single fee policy. Decompose Conditional, decision tables, and unit tests may help more than polymorphism.

### Exercise J — When to Use Strategy?

Each delivery mode has a different pricing algorithm; some call partner quoting APIs, have separate contracts, and change frequently.

**Hint:** Consider Strategy scoped to **pricing** with a clear interface; guard timeouts, caching, policy versions, and currency. Do not pull notification, persistence, or payment into the same strategy.

## 25. Pre-Completion Checklist

- [ ] I identified **which business question each conditional answers**.
- [ ] I distinguished the complexity of one policy from multiple mixed responsibilities.
- [ ] I inspected callers, tickets, data sources, side effects, and change history.
- [ ] I identified groups: **validation, pricing, fulfillment, persistence, notification, error handling**.
- [ ] I did not conclude a smell solely from case count, LOC, or cyclomatic complexity.
- [ ] I know which sites repeat **business knowledge** and which merely share a discriminator.
- [ ] I considered `Extract Function` or decision tables before building complex class hierarchies.
- [ ] I used Strategy/polymorphism only when there is an extensible **group of variants sharing one responsibility**.
- [ ] I verified policies were not stuffed into an `EverythingStrategy` or `EverythingContext`.
- [ ] I validated runtime input and handled invalid modes explicitly, not relying solely on TypeScript.
- [ ] I used exhaustive switches/unions when the contract has a closed set of cases.
- [ ] I did not accidentally alter side-effect order, transactions, retries, or idempotency.
- [ ] I protected pricing and fulfillment outputs with unit tests.
- [ ] I protected order persistence, inventory, shipment, and notification with integration/contract tests where applicable.
- [ ] I checked historical data and policy versions before replacing shared functions.
- [ ] I separated behavior-preserving refactoring from bug fixes or new policy changes.
- [ ] After refactoring, ticket authors know **exactly where the rule is owned**.
- [ ] Benefits are evaluated by fewer missed-case bugs, review cost, and change scope—not solely fewer `switch` keywords.

## 26. Summary

**An `if-else` or `switch` chain becomes a design signal worth investigating when it couples multiple independent responsibilities to the same edit point.** The issue is not branching itself, but having fee changes, carrier changes, and notification changes all pass through one big method or be copied across poorly bounded places.

A sound approach starts from **usage flows, decisions made, rule owners, side effects, and tests**. Sometimes guard clauses, Extract Function, or a lookup table suffice; sometimes policy should be separated from orchestration; sometimes Strategy or polymorphism genuinely helps. Most importantly, **keep responsibilities clear, verify behavior, and reduce unnecessary edit points**, rather than eliminating every conditional by formula.
