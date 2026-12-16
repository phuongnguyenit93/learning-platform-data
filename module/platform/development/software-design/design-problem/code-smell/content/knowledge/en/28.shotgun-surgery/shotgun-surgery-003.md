# Distinguishing Multi-Layer Edits from Dispersed Responsibility vs. Legitimate Coordination

**Shotgun Surgery** is a code smell that occurs when **a small change to the same rule or responsibility** forces developers to edit many scattered classes, modules, or methods. The problem is not that a pull request (PR) modifies multiple files, but that **knowledge that should have a clear owner has been copied or distributed across the wrong boundaries**. A single missed location may continue enforcing the old policy.

Conversely, a complete feature can **legitimately** require editing the API, application service, domain, persistence, UI, and tests at the same time. Those components hold **different responsibilities**: receiving requests, checking permissions, computing business decisions, committing data, and presenting results. Participating in the same feature does not by itself make them Shotgun Surgery.

In the **Shotgun Surgery** chapter of the Code Smell module, we examine **reasons to change**, **evidence from edit locations**, **tests**, and **responsibility boundaries** before choosing Move Method, Extract Class, Extract Function, domain policies, or composition. This topic connects with Duplicate Code, Feature Envy, Long Method, and Large Class: a misplaced business decision can create a wide ripple of edits, yet cramming everything into a "God Class" to reduce file count introduces a new code smell.

After this lesson, you will be able to:

- Distinguish **changing one rule in many places** from **changing multiple legitimate responsibilities of one use case**.
- Map **reason to change → owning module → coordinating callers** and find duplicated knowledge.
- Use a TypeScript before/after example to centralize a self-cancellation policy without turning a domain policy into a controller, repository, or UI.
- Protect outcomes, boundary conditions, final-check authority, and concurrency with characterization tests.
- Read change history, edit-site counts, missed-update bugs, and dependency spread as **signals**, without using PR file counts as a mechanical verdict.

## 1. Shotgun Surgery does not mean "one PR editing many files"

Suppose the product states: buyers may **self-cancel an order** while the order is still in `placed` status, fulfillment has not locked processing, and the elapsed time since order creation does not exceed 30 minutes.

Later, product extends the self-cancellation window from **30 minutes to 45 minutes**. We find three locations:

```ts
// In the order-details response builder:
const showCancelButton =
  order.status === "placed" &&
  !order.fulfillmentLocked &&
  nowMs - order.createdAtMs <= 30 * 60_000;

// In the customer-support screen:
const canGuideSelfCancel =
  order.status === "placed" &&
  !order.fulfillmentLocked &&
  nowMs - order.createdAtMs <= 30 * 60_000;

// In the application service executing the cancel command:
const canExecuteSelfCancel =
  order.status === "placed" &&
  !order.fulfillmentLocked &&
  nowMs - order.createdAtMs <= 30 * 60_000;
```

This is a **strong candidate** for Shotgun Surgery: all three places duplicate *a single decision*. Updating only the command condition while forgetting the UI response hides the cancel button even though the server allows it. Updating only the UI tells users they can cancel while the server rejects them. Giving three functions nice names solves nothing if all three still hold three copies of the policy.

By contrast, if a requirement asks that "upon successful cancellation, emit an event to release inventory," updating the orchestration flow, event model, inventory adapter, and integration tests can be **completely legitimate**. Each part performs a distinct task; they do not necessarily duplicate the same cancellation-eligibility decision.

| Observation in a change | Key question | Careful assessment |
| --- | --- | --- |
| The same 30-minute mark appears in three services | Do they share the same self-cancellation policy? | Candidate for Shotgun Surgery / dispersed knowledge |
| API, application, domain, and DB are all edited | Is each layer performing its own distinct responsibility? | Potentially legitimate coordination |
| Three layers all edit the same `if` on order status | Are there copies of the same invariant? | May need a shared rule owner |
| A schema change requires updating mappers and migrations | Are those different data-representation boundaries? | Do not judge by file count |
| One cancellation is for buyers, another for operations | Do both workflows share the same contract and permissions? | Do not merge hastily just because both read `order.status` |
| A PR updates many tests | Are tests guarding distinct contracts or duplicating implementation? | Many tests are not automatically a code smell |

**Key distinction:** one *reason to change* spread across many places is a hazard; multiple *distinct responsibilities* participating in one complete change is how a system works.

## 2. Why editing many layers can be either right or wrong

A use case usually crosses several boundaries:

```text
UI
  -> API controller / request parser
    -> Application service (orchestration)
      -> Domain policy / aggregate (rules)
      -> Repository (save + version check)
      -> Outbox / event / integration (side effects)
  <- Response / projection (user-facing info)
```

No layer should "do everything" just to reduce the number of edit sites. For example:

- **API/controller**: accepts the order ID, validates request shape, authenticates the user, and translates meaningful errors into HTTP codes.
- **Application service**: loads the order, reads the evaluation timestamp from an authoritative clock, asks the policy to decide, and coordinates persistence with concurrency control.
- **Domain policy or entity**: owns status, fulfillment-lock, and self-cancellation window conditions.
- **Repository**: ensures durable persistence, compares version/revision, and detects conflicts.
- **Projection/UI**: indicates whether the user can request self-cancellation; renders the result returned by the server.
- **Integration**: notifies or releases resources after a successful state transition under an appropriately reliable protocol.

When the window changes from 30 minutes to 45 minutes, **the rule** should have one owner, while API/UI can simply **display a provided decision**. Yet if a new business rule requires emitting an inventory-release event, updating the inventory adapter is a new responsibility, not necessarily a dispersed rule.

### Same file count, different nature

| Scenario | Edited locations | Assessment |
| --- | --- | --- |
| Change 30 minutes to 45 minutes | Three `if` copies in controller, support, and command | Duplicated knowledge; Shotgun Surgery risk |
| Change 30 minutes to 45 minutes | One policy plus corresponding tests/displays | Rule centralized; other places coordinate |
| Add a new cancellation-rejection reason | Policy, API mapping, UI translation strings | Potentially legitimate: decision, protocol, and presentation own distinct concerns |
| Change order storage structure | Migration, repository, mapper, integration tests | Cross-boundary data change; not automatically a smell |

This yields **two distinct metrics**: (1) **how many places know the same policy**, and (2) **how many legitimate layers must coordinate to complete a use case**. Mixing the two leads to "fixing" Shotgun Surgery by cramming everything into a single class.

## 3. Example contract: buyer self-cancels within 30 minutes

To keep comparisons unambiguous, the example uses **lesson-specific conventions**:

1. Order ID `id` is non-empty after `trim()`. `revision` and timestamps in **milliseconds** are non-negative safe integers.
2. `status` is one of `"placed" | "packed" | "shipped" | "cancelled"`. Only `placed` is eligible for **self-cancellation**.
3. `fulfillmentLocked === true` means fulfillment has locked processing, so self-cancellation is rejected even if status is still `placed`.
4. Buyers may self-cancel **up to and including the exact 30-minute mark**, i.e., `0 <= nowMs - createdAtMs <= 30 * 60_000`. Even 1 ms past this cutoff is rejected.
5. If timestamps or revision are invalid, the code throws an explicit error rather than treating bad data as an expired order. `nowMs` earlier than `createdAtMs` is treated as invalid time input.
6. The self-cancellation decision is structured: allowed, or rejected with reason `STATUS_NOT_PLACED`, `FULFILLMENT_LOCKED`, or `WINDOW_EXPIRED`.
7. The cancel command must **recheck on the server**. The UI and support tools only show a decision snapshot and lack authority to commit a cancellation.
8. When allowed, the repository updates only if `revision` still matches; a concurrent update causes a conflict instead of silently overwriting.

This is **not** a complete refund, logistics, or legal contract. Cancelling an order in a real product may involve settled payments, inventory restoration, shipments, notifications, and idempotency; those responsibilities are analyzed separately so they are not conflated with identifying a dispersed policy.

### Shared data types throughout

```ts
type OrderStatus = "placed" | "packed" | "shipped" | "cancelled";
type CancellationReason =
  | "STATUS_NOT_PLACED"
  | "FULFILLMENT_LOCKED"
  | "WINDOW_EXPIRED";

type OrderSnapshot = Readonly<{
  id: string;
  status: OrderStatus;
  createdAtMs: number;
  fulfillmentLocked: boolean;
  revision: number;
}>;

type CancellationDecision =
  | Readonly<{ allowed: true; reason: null }>
  | Readonly<{ allowed: false; reason: CancellationReason }>;

const SELF_CANCEL_WINDOW_MS = 30 * 60_000;

function requireValidCancellationContext(
  order: OrderSnapshot,
  nowMs: number
): void {
  if (order.id.trim().length === 0) {
    throw new Error("EMPTY_ORDER_ID");
  }
  if (!Number.isSafeInteger(order.revision) || order.revision < 0) {
    throw new Error("INVALID_REVISION");
  }
  if (!Number.isSafeInteger(order.createdAtMs) ||
      order.createdAtMs < 0 ||
      !Number.isSafeInteger(nowMs) ||
      nowMs < order.createdAtMs) {
    throw new Error("INVALID_TIME");
  }
}

class CancellationRejected extends Error {
  constructor(readonly reason: CancellationReason) {
    super("CANCEL_NOT_ALLOWED:" + reason);
    this.name = "CancellationRejected";
  }
}
```

`OrderSnapshot` represents data already type-checked at an internal boundary; if arriving from JSON, legacy databases, or untrusted messages, a runtime parser is needed to validate shape, enums, and invariants. TypeScript's `Readonly` performs no runtime checking, nor does it replace version checks when concurrent requests operate on different snapshots.

## 4. Before refactoring: three places duplicate one decision

In the example, three independent modules re-implemented the check. To make the smell visible, we place them side by side; in a real project they may live in three separate directories.

### 4.1. Projection for the order-details page

```ts
function orderDetailsSelfCancelBefore(
  order: OrderSnapshot,
  nowMs: number
): CancellationDecision {
  requireValidCancellationContext(order, nowMs);

  if (order.status !== "placed") {
    return { allowed: false, reason: "STATUS_NOT_PLACED" };
  }
  if (order.fulfillmentLocked) {
    return { allowed: false, reason: "FULFILLMENT_LOCKED" };
  }
  if (nowMs - order.createdAtMs > 30 * 60_000) {
    return { allowed: false, reason: "WINDOW_EXPIRED" };
  }
  return { allowed: true, reason: null };
}
```

### 4.2. Customer-support tool

```ts
function supportSelfCancelPreviewBefore(
  order: OrderSnapshot,
  nowMs: number
): CancellationDecision {
  requireValidCancellationContext(order, nowMs);

  if (order.status !== "placed") {
    return { allowed: false, reason: "STATUS_NOT_PLACED" };
  }
  if (order.fulfillmentLocked) {
    return { allowed: false, reason: "FULFILLMENT_LOCKED" };
  }
  if (nowMs - order.createdAtMs > 30 * 60_000) {
    return { allowed: false, reason: "WINDOW_EXPIRED" };
  }
  return { allowed: true, reason: null };
}
```

### 4.3. Cancellation execution command in the application service

```ts
interface CancellationRepository {
  load(orderId: string): OrderSnapshot;
  cancelIfRevision(
    orderId: string,
    expectedRevision: number
  ): OrderSnapshot;
}

class CancelOrderBefore {
  constructor(private readonly repository: CancellationRepository) {}

  cancel(orderId: string, nowMs: number): OrderSnapshot {
    const order = this.repository.load(orderId);
    requireValidCancellationContext(order, nowMs);

    if (order.status !== "placed") {
      throw new CancellationRejected("STATUS_NOT_PLACED");
    }
    if (order.fulfillmentLocked) {
      throw new CancellationRejected("FULFILLMENT_LOCKED");
    }
    if (nowMs - order.createdAtMs > 30 * 60_000) {
      throw new CancellationRejected("WINDOW_EXPIRED");
    }

    return this.repository.cancelIfRevision(orderId, order.revision);
  }
}
```

**Diagnosis:** the order-details layer, support tool, and cancel command all **independently decide** self-cancellation eligibility. They have different outputs/side effects, yet all embed the condition `placed && !fulfillmentLocked && elapsed <= window`. Whenever one rule changes, all three places must be remembered and updated. That is precisely why changes become dispersed.

At the same time, they **should not be collapsed into a single class**: the projection serves UI queries, the support preview serves agent queries, and the command performs DB writes with concurrency control. What needs centralizing is **the decision logic**, not every workflow that uses it.

### 4.4. How rule drift happens easily

Suppose the product team extends the cancellation window to 45 minutes, yet a developer updates only `CancelOrderBefore`:

```ts
// Illustrating an inconsistent change, NOT target code.
const canCancelOnServer =
  nowMs - order.createdAtMs <= 45 * 60_000;

const showButtonOnUi =
  nowMs - order.createdAtMs <= 30 * 60_000;
```

At minute 40, the server would accept a valid command, yet the UI hides the button; users assume they cannot cancel. Conversely, if the UI is extended before the server, it displays the action only for the server to reject it. Both are consequences of having **two sources of truth** for the same rule.

Note that the illustration compares only the time condition to highlight the drift; status and fulfillment-lock checks still apply. Nor do we treat repeated variable names as sufficient proof: we must confirm those callers truly share **the same permissions, point in time, and definition of self-cancellation**.

## 5. Confirming the three branches truly share one reason to change

Before merging, verify **semantics**, not merely similar-looking lines.

| Verification question | In this example | If the answer differs |
| --- | --- | --- |
| Are all three evaluating **buyer self-cancellation**? | Yes | Admin forced cancellation may follow a different policy |
| Do all three use the same order status? | `placed` | A post-delivery refund flow is not self-cancellation |
| Same timestamp reference? | 30 minutes from `createdAtMs` | Payment-capture or packing timestamps may differ |
| Same meaning of fulfillment lock? | `fulfillmentLocked` | Warehouse hold vs. fraud hold may require separate logic |
| Same or different outcomes? | Same decision, different uses | Different side effects are each layer's responsibility |
| Who holds final authority to cancel? | Server command with recheck | UI only indicates availability at a snapshot |

Issue history can reveal whether these three paths **had the same bugs fixed together** in the past. For example, fixes like "allow cancelling at minute 30," "disallow after warehouse lock," and "update rejection reason codes" repeating across the same three modules indicate a shared cause. Yet **a single commit touching multiple modules is not enough** to conclude this: a PR may include tests and migrations or update an API as requested.

### When things look similar on the surface but should not be merged

Suppose support agents have a **forced cancellation** action after an order is packed, requiring separate permissions, recording a reason, and triggering a refund workflow. Both screens read `order.status` and `createdAtMs`, yet **conditions, authority, and consequences** may differ. Merging them into an overly generic `canCancel()` with dozens of booleans (`isAdmin`, `force`, `ignoreDeadline`) signals that distinct policies were improperly combined.

You can keep `SelfCancellationPolicy` for buyers and a separate `OperationalCancellationPolicy` for operations, with explicit rules and dedicated tests. Sharing an input-validity check between two policies allows sharing a **validation helper**, without requiring the business decisions to be merged.

## 6. After refactoring: one owner for the self-cancellation policy

We move pure decision logic into `SelfCancellationPolicy`. It knows nothing about HTTP, UI screens, repositories, logged-in accounts, or payment gateways. Those concerns remain at other boundaries.

```ts
class SelfCancellationPolicy {
  decide(
    order: OrderSnapshot,
    nowMs: number
  ): CancellationDecision {
    requireValidCancellationContext(order, nowMs);

    if (order.status !== "placed") {
      return { allowed: false, reason: "STATUS_NOT_PLACED" };
    }
    if (order.fulfillmentLocked) {
      return { allowed: false, reason: "FULFILLMENT_LOCKED" };
    }
    if (nowMs - order.createdAtMs > SELF_CANCEL_WINDOW_MS) {
      return { allowed: false, reason: "WINDOW_EXPIRED" };
    }
    return { allowed: true, reason: null };
  }
}
```

Three different consumers now **share the decision**, while retaining their distinct responsibilities:

```ts
class OrderDetailsProjectionAfter {
  constructor(private readonly policy: SelfCancellationPolicy) {}

  cancellationAvailability(
    order: OrderSnapshot,
    nowMs: number
  ): CancellationDecision {
    return this.policy.decide(order, nowMs);
  }
}

class CustomerSupportPreviewAfter {
  constructor(private readonly policy: SelfCancellationPolicy) {}

  selfServiceCancellation(
    order: OrderSnapshot,
    nowMs: number
  ): CancellationDecision {
    return this.policy.decide(order, nowMs);
  }
}

class CancelOrderAfter {
  constructor(
    private readonly repository: CancellationRepository,
    private readonly policy: SelfCancellationPolicy
  ) {}

  cancel(orderId: string, nowMs: number): OrderSnapshot {
    const order = this.repository.load(orderId);
    const decision = this.policy.decide(order, nowMs);
    if (!decision.allowed) {
      throw new CancellationRejected(decision.reason);
    }
    return this.repository.cancelIfRevision(orderId, order.revision);
  }
}
```

**What was centralized:** the three branches for `status`, `fulfillmentLocked`, and the 30-minute window now live only in `SelfCancellationPolicy.decide`. If the policy changes to 45 minutes with **the same business meaning**, one responsible site for the time cutoff is updated alongside policy tests and affected public surfaces.

**What stays properly distributed:** the projection builds display data, the support tool surfaces agent guidance, and the command service coordinates DB writes. Do not move `repository.cancelIfRevision` into the policy just to "put everything in one file."

Architecturally, this is **centralizing knowledge, not centralizing all responsibilities**. If a projection class in practice merely forwards one method without any distinct presentation or API needs, that intermediate layer can be removed in production; the lesson keeps it to illustrate how distinct consumers can share one contract.

### Diagram distinguishing "one rule" from "many roles"

```mermaid
flowchart TB
    subgraph Before["Before: same rule duplicated"]
      B1["Order details: status/lock/30 min"]
      B2["Support preview: status/lock/30 min"]
      B3["Cancel command: status/lock/30 min"]
    end
    subgraph After["After: distinct roles, one policy"]
      A1["OrderDetailsProjection"]
      A2["CustomerSupportPreview"]
      A3["CancelOrderAfter"]
      P["SelfCancellationPolicy.decide"]
      R["CancellationRepository"]
      A1 --> P
      A2 --> P
      A3 --> P
      A3 --> R
    end
```

### Why not just extract a shared constant?

If all three modules import `SELF_CANCEL_WINDOW_MS`, changing 30 to 45 minutes edits fewer spots, yet each place still **independently checks status, fulfillment lock, and rejection-reason precedence**. When a new rule adds "cannot self-cancel after a shipping label is issued," the copies still risk drifting apart.

Centralizing the **complete decision** on the right owner is usually more valuable than centralizing only one number. However, if there is truly only one small configuration parameter and all callers have distinct contracts, there is no need to build an elaborate policy hierarchy.

## 7. Repository and concurrency: legitimate coordination does not replace the domain policy

After the policy permits cancellation, the command still must persist state. A UI preview call reflects a result **at a moment in time**; it cannot lock the order as eligible until the user clicks later. Likewise, between `load` and `cancelIfRevision`, a warehouse job could lock the order or bump its revision.

That is why the repository needs **revision-based compare-and-swap** or an equivalent transaction/conditional-update mechanism in a real system.

### 7.1. In-memory repository for examples and tests

```ts
class InMemoryCancellationRepository implements CancellationRepository {
  private readonly orders = new Map<string, OrderSnapshot>();

  constructor(initialOrders: ReadonlyArray<OrderSnapshot>) {
    for (const order of initialOrders) {
      this.orders.set(order.id, { ...order });
    }
  }

  load(orderId: string): OrderSnapshot {
    const order = this.orders.get(orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");
    return { ...order };
  }

  cancelIfRevision(
    orderId: string,
    expectedRevision: number
  ): OrderSnapshot {
    const current = this.orders.get(orderId);
    if (!current) throw new Error("ORDER_NOT_FOUND");
    if (
      current.revision !== expectedRevision ||
      current.status !== "placed" ||
      current.fulfillmentLocked
    ) {
      throw new Error("VERSION_CONFLICT");
    }
    if (current.revision === Number.MAX_SAFE_INTEGER) {
      throw new Error("REVISION_OVERFLOW");
    }

    const updated: OrderSnapshot = {
      ...current,
      status: "cancelled",
      revision: current.revision + 1,
    };
    this.orders.set(orderId, updated);
    return { ...updated };
  }
}
```

In this test repository, `cancelIfRevision` verifies exact revision and state at write time. If another request has modified the order and incremented its revision, the code throws `VERSION_CONFLICT` instead of overwriting. This guards **persistence**, rather than duplicating the **30-minute self-cancellation** decision.

In real SQL, a similar conditional update can be used:

```sql
UPDATE orders
SET status = 'cancelled', revision = revision + 1
WHERE id = :order_id
  AND revision = :expected_revision
  AND status = 'placed'
  AND fulfillment_locked = FALSE;
-- Must check affected row count: 0 means nothing was committed.
```

The SQL example **has no deadline condition in the DB**. Under this lesson's contract, eligibility is evaluated against the authoritative `nowMs` when the command runs, and the version check protects state against changes between read and write. If the business requires **committing only while the DB clock is still within the deadline**, you must add the time predicate to the atomic update and clarify clock/transaction semantics. Those two timing definitions can yield different outcomes right at the 30-minute boundary; do not assume they are equivalent.

### 7.2. Why not duplicate the 30-minute check in the repository as well?

If the repository also hardcodes `30 * 60_000` "just to be extra safe," we end up back with **two sources of truth** for the deadline: the policy and SQL. In a system that must enforce the deadline at commit time, the policy can compute the **deadline predicate/timestamp** or share a parameterized contract with the repository instead of copying the formula. Which checks belong in the DB must be verified against actual isolation levels, clocks, and atomicity.

On the other hand, having the repository check `expectedRevision`, `status = placed`, and `fulfillmentLocked = false` does not mean it is "stealing" domain rules. Those checks can act as **write-step safety guards** preventing cancellation of an order whose state changed. They serve data consistency, distinct from the owner deciding the business rejection reason returned to users.

### 7.3. Clock belongs at the application boundary

`CancelOrderAfter.cancel(orderId, nowMs)` takes the timestamp directly **for testability**. In a real application, do not treat a `nowMs` sent by the browser as authoritative. The application service should obtain time from a system-trusted clock and apply it consistently to a single decision.

```ts
interface Clock {
  nowMs(): number;
}

class CancelOrderUseCase {
  constructor(
    private readonly command: CancelOrderAfter,
    private readonly clock: Clock
  ) {}

  cancel(orderId: string): OrderSnapshot {
    return this.command.cancel(orderId, this.clock.nowMs());
  }
}
```

This wrapper coordinates **the time source** and the command without duplicating the policy. If `CancelOrderUseCase` exists solely to forward without needing separate injection or a distinct clock API in the product, clock lookup can be merged into the application service; there is no need to keep a new *Middle Man*.

## 8. Frontend, API, and support: coordinate via contracts instead of copying rules

Once the rule is centralized on the server, the frontend no longer needs to rewrite `now - createdAt <= 30 min` to decide **whether cancellation is actually allowed**. The order-details response can provide a snapshot:

```ts
type CancellationAvailabilityResponse = Readonly<{
  canSelfCancel: boolean;
  reason: CancellationReason | null;
  evaluatedAtMs: number;
}>;

function toCancellationAvailabilityResponse(
  decision: CancellationDecision,
  evaluatedAtMs: number
): CancellationAvailabilityResponse {
  return {
    canSelfCancel: decision.allowed,
    reason: decision.reason,
    evaluatedAtMs,
  };
}
```

The UI can toggle the button from `canSelfCancel` and explain using `reason`, while the support tool can display matching guidance. Both screens still have their own **presentation rules**, without re-owning the deadline or domain conditions.

**Distinguish a snapshot from the final decision:** the response was computed at `evaluatedAtMs`. By the time the user clicks "Cancel," the deadline may have passed or fulfillment may have locked. The server must still load fresh state and run the policy before writing. The UI can display stale information, yet **must never control final cancellation authority**.

A real API also needs user-level authorization: only the order owner or an authorized actor may call the self-cancel route. "Who is allowed to request cancellation" belongs to the authorization boundary, not "is the order currently eligible by status and time." Do not add `isAdmin` into `SelfCancellationPolicy` and mix two responsibilities.

### Adding a new rejection reason may still edit many layers — and is not a smell

If the domain adds a `PAYMENT_REVERSAL_PENDING` reason, we need:

1. Adding the new condition in the policy/domain owner.
2. Extending the response type/protocol or error mapping.
3. Adding translations and suitable icons/display states in the UI.
4. Adding tests for the decision, API contract, and presentation.

These are **different representations and responsibilities of one use case**. Shotgun Surgery only appears if **the same `paymentReversalPending` check** is rewritten inside each layer rather than decided by the domain and consumed via the reason.

So the question is not "how many files did the PR touch?" but "**how many places contain the business condition** and **does each edited place have a legitimate reason to change?**"

## 9. Legitimate coordination: changing one use case can span many layers

Suppose product adds a requirement: **when cancellation succeeds, release reserved inventory and send a notification email**. The following changes do not mean duplicating the same policy:

| Component | Legitimate change | Why it is not automatically Shotgun Surgery |
| --- | --- | --- |
| `SelfCancellationPolicy` | Keep unchanged, or adjust eligibility if business demands | Responsible for eligibility, not sending emails |
| `CancelOrderAfter`/application | Coordinate the cancel command, commit step, and event scheduling | Orchestrates workflow and side effects |
| `CancellationRepository` | Persist new status and revision safely | Responsible for durable data |
| `OrderCancelled` event schema | Include ID, timestamp, version needed by consumers | Event-transfer contract |
| Inventory consumer | Release reservation upon committed event | Responsible for inventory |
| Notification consumer | Notify the buyer of the outcome | Responsible for notification channels |
| API/UI | Display "cancelled" status and relevant details | Communicates outcome to users |

**These decisions are distinct.** `SelfCancellationPolicy` does not need to know email templates; the notification consumer should not recheck "still within 30 minutes" to decide whether to honor an `OrderCancelled` event. It simply processes an event emitted by the domain/application under a reliable contract.

A conceptual flow:

```mermaid
sequenceDiagram
    actor U as Buyer
    participant API as API / Auth
    participant APP as Cancel Application
    participant P as SelfCancellationPolicy
    participant DB as Repository / DB
    participant OB as Outbox / Event
    participant INV as Inventory Consumer
    participant MSG as Notification Consumer
    U->>API: Request order cancellation
    API->>APP: Valid actor + orderId
    APP->>DB: Load snapshot/revision
    DB-->>APP: Current order
    APP->>P: decide(order, now)
    P-->>APP: Decision
    alt Not eligible
        APP-->>API: Rejection reason
    else Eligible
        APP->>DB: Conditional update/commit
        DB-->>APP: Commit result
        APP-->>API: Cancelled or conflict
        Note over DB,OB: Reliable event tied to commit per actual design
        OB-->>INV: OrderCancelled
        OB-->>MSG: OrderCancelled
    end
```

The diagram **does not claim** every system already has a transactional outbox or event ordering guarantees. That is a mechanism often considered to avoid "DB updated successfully but message lost." Consumer idempotency and retries must also be handled. In a very small system, a simpler workflow may be chosen depending on reliability requirements.

### Checks to avoid merging the wrong responsibilities

- Does the **domain policy** need to import an email SDK or access the DB? If yes, re-examine boundaries.
- Does **notification** need to read the self-cancellation deadline to process an already-committed cancel event? If yes, rules may be duplicated or the protocol misunderstood.
- Must the **repository** know every rejection reason and generate UI copy? If yes, persistence and presentation are likely mixed.
- Is the **frontend** claiming the order is already cancelled before receiving a persisted write response? If yes, that is likely a UX/consistency bug needing tests, not merely Shotgun Surgery.

Valid boundaries increase class count while **reducing reasons to change per class** and preventing UI changes from editing business formulas.

## 10. Who should own the rule: entity, policy, or pure function?

In the example, `SelfCancellationPolicy` is the single place deciding self-cancellation eligibility. Yet **the class structure is not mandatory**; other options can be right depending on the model:

### 10.1. Aggregate method when the rule is purely intrinsic to the order

If `Order` is a behavior-rich aggregate holding status, lock, and creation time, a method like `order.selfCancellationDecision(nowMs)` can be the right home. Because the decision relies on **Order's own invariants**, that method keeps callers from reading fields and computing it themselves.

In that case, ensure the application-layer command does not **reconstruct** the condition. The aggregate or entity validates the state transition while the repository guards durable writes under concurrency.

### 10.2. Domain policy when conditions vary independently or span contexts

`SelfCancellationPolicy` fits well if the deadline, channel-specific self-cancellation rights, or exceptions belong to a policy needing separate testing/versioning, or used across multiple use cases as shown here. The policy class should be **pure**, receiving required data, returning a meaningful decision, and performing no I/O.

If the policy currently consists of one short predicate, a module function `decideSelfCancellation(order, nowMs)` can suffice. Do not create an interface, factory, strategy, and subclass for each `OrderStatus` just to eliminate one `if`.

### 10.3. Application service when it is orchestration, not an intrinsic rule

The application layer can authenticate actors, read the clock, load the order, call the policy, commit, and emit events. Letting the application layer hardcode "`placed`, unlocked, under 30 minutes" across multiple methods creates Shotgun Surgery risk.

If a **single** application service contains very simple logic with no other consumers, extracting a separate policy might not pay off yet. Only when the rule is needed across multiple places does the maintainability or testability benefit of extraction become clear. Do not invent abstractions merely because every predicate "must be a domain class."

### 10.4. Do not mix policies of different actors

| Use case | Who requests it? | Conditions/decision source | Should it merge into one `canCancel` Boolean? |
| --- | --- | --- | --- |
| Buyer self-cancellation | Authenticated order owner | Status, fulfillment lock, deadline | Has its own owner: `SelfCancellationPolicy` |
| Agent forced cancellation | Authorized operations staff | Permissions, reason, status, inventory/refund impact | Do not merge mechanically |
| System auto-closing expired orders | Background job | Payment deadline, status, version | Separate policy |
| Carrier reports delivery failure | Provider adapter + application | Carrier protocol and state transition | Do not treat as "self-cancellation" |

Two use cases may both check `order.status` without **sharing the same policy**. Merging them into one function accepting `skipWindow`, `ignoreLock`, `forceAdmin` flags can introduce subtle authorization bugs. Split by **reason to change**, not by whether `if` statements look similar.

## 11. Characterization tests: before and after must agree on the decision

Before deleting the three copies of the condition, record **the outcome contract** across boundaries. The Vitest example below runs the same suite against the pre-refactor queries and post-refactor projections with independent expectations from the specification:

```ts
import { describe, expect, it } from "vitest";

const CREATED_AT_MS = 1_000_000;
const AT_DEADLINE_MS = CREATED_AT_MS + 30 * 60_000;

const eligible: OrderSnapshot = {
  id: "order-21",
  status: "placed",
  createdAtMs: CREATED_AT_MS,
  fulfillmentLocked: false,
  revision: 4,
};

const policy = new SelfCancellationPolicy();
const details = new OrderDetailsProjectionAfter(policy);
const support = new CustomerSupportPreviewAfter(policy);

type EligibilityVariant = Readonly<{
  name: string;
  decide(order: OrderSnapshot, nowMs: number): CancellationDecision;
}>;

const eligibilityVariants: EligibilityVariant[] = [
  { name: "before: order details", decide: orderDetailsSelfCancelBefore },
  { name: "before: support", decide: supportSelfCancelPreviewBefore },
  { name: "after: domain policy", decide: (order, t) => policy.decide(order, t) },
  {
    name: "after: projection",
    decide: (order, t) => details.cancellationAvailability(order, t),
  },
  {
    name: "after: support",
    decide: (order, t) => support.selfServiceCancellation(order, t),
  },
];

const cases: Array<{
  name: string;
  order: OrderSnapshot;
  nowMs: number;
  expected: CancellationDecision;
}> = [
  {
    name: "immediately upon order creation",
    order: eligible,
    nowMs: CREATED_AT_MS,
    expected: { allowed: true, reason: null },
  },
  {
    name: "at exact 30-minute mark still allowed",
    order: eligible,
    nowMs: AT_DEADLINE_MS,
    expected: { allowed: true, reason: null },
  },
  {
    name: "one millisecond late",
    order: eligible,
    nowMs: AT_DEADLINE_MS + 1,
    expected: { allowed: false, reason: "WINDOW_EXPIRED" },
  },
  {
    name: "already packed",
    order: { ...eligible, status: "packed" },
    nowMs: CREATED_AT_MS + 1,
    expected: { allowed: false, reason: "STATUS_NOT_PLACED" },
  },
  {
    name: "already shipped",
    order: { ...eligible, status: "shipped" },
    nowMs: CREATED_AT_MS + 1,
    expected: { allowed: false, reason: "STATUS_NOT_PLACED" },
  },
  {
    name: "already cancelled",
    order: { ...eligible, status: "cancelled" },
    nowMs: CREATED_AT_MS + 1,
    expected: { allowed: false, reason: "STATUS_NOT_PLACED" },
  },
  {
    name: "fulfillment locked immediately after creation",
    order: { ...eligible, fulfillmentLocked: true },
    nowMs: CREATED_AT_MS + 1,
    expected: { allowed: false, reason: "FULFILLMENT_LOCKED" },
  },
  {
    name: "status takes precedence over lock",
    order: {
      ...eligible,
      status: "packed",
      fulfillmentLocked: true,
    },
    nowMs: AT_DEADLINE_MS + 1,
    expected: { allowed: false, reason: "STATUS_NOT_PLACED" },
  },
];

for (const variant of eligibilityVariants) {
  describe(variant.name, () => {
    for (const testCase of cases) {
      it(testCase.name, () => {
        expect(
          variant.decide(testCase.order, testCase.nowMs)
        ).toEqual(testCase.expected);
      });
    }

    it("rejects clock earlier than creation time", () => {
      expect(() => variant.decide(eligible, CREATED_AT_MS - 1))
        .toThrow("INVALID_TIME");
    });

    it("rejects invalid timestamp", () => {
      for (const nowMs of [-1, 1.5, NaN, Infinity]) {
        expect(() => variant.decide(eligible, nowMs))
          .toThrow("INVALID_TIME");
      }
    });

    it("rejects invalid revision", () => {
      expect(() => variant.decide(
        { ...eligible, revision: -1 },
        CREATED_AT_MS
      )).toThrow("INVALID_REVISION");
    });
  });
}
```

Expectations explicitly record **the exact boundary**: at 30 minutes it succeeds, one millisecond later it expires. This catches a refactor that accidentally changes `<=` to `<` while non-boundary tests still pass.

### What scope does this test suite prove?

- **Proves at the function level:** the three before/after consumers return the same decisions and reasons for the stated snapshots.
- **Does not prove at the system level:** that requests are properly authenticated, revisions are protected across processes, UI does not cache stale state, repositories persist reliably, or events are delivered reliably.
- **Does not prove the need to refactor:** the tests show behavior is preserved; evidence that **the policy was dispersed** comes from three prior functions owning the same logic and their change history.

If the policy later changes to 45 minutes, tests must be updated to match the new spec. Avoid using "old tests must stay green" to block an intentional business change. Separate **behavior-preserving refactoring** from **changing the cancellation deadline** into independently verifiable steps.

## 12. Testing command and repository: editing multiple layers is not a bug

The pure policy only returns a decision, whereas the command must cancel the right order and record the right revision. Therefore, test the command separately rather than assuming **policy tests make application/repository tests unnecessary**.

### 12.1. Shared contract test for both commands

```ts
type CommandVariant = Readonly<{
  name: string;
  create(repository: CancellationRepository): {
    cancel(orderId: string, nowMs: number): OrderSnapshot;
  };
}>;

const commandVariants: CommandVariant[] = [
  {
    name: "before: conditions in command",
    create: (repo) => new CancelOrderBefore(repo),
  },
  {
    name: "after: command uses domain policy",
    create: (repo) => new CancelOrderAfter(repo, new SelfCancellationPolicy()),
  },
];

for (const variant of commandVariants) {
  describe(variant.name, () => {
    it("cancels successfully and increments revision once", () => {
      const repo = new InMemoryCancellationRepository([eligible]);
      const result = variant.create(repo).cancel(
        eligible.id,
        AT_DEADLINE_MS
      );

      expect(result).toEqual({
        ...eligible,
        status: "cancelled",
        revision: 5,
      });
      expect(repo.load(eligible.id)).toEqual(result);
    });

    it("does not mutate state when window has expired", () => {
      const repo = new InMemoryCancellationRepository([eligible]);
      expect(() => variant.create(repo).cancel(
        eligible.id,
        AT_DEADLINE_MS + 1
      )).toThrow("CANCEL_NOT_ALLOWED:WINDOW_EXPIRED");

      expect(repo.load(eligible.id)).toEqual(eligible);
    });

    it("does not write when fulfillment is locked", () => {
      const locked = { ...eligible, fulfillmentLocked: true };
      const repo = new InMemoryCancellationRepository([locked]);
      expect(() => variant.create(repo).cancel(
        locked.id,
        CREATED_AT_MS + 1
      )).toThrow("CANCEL_NOT_ALLOWED:FULFILLMENT_LOCKED");
      expect(repo.load(locked.id)).toEqual(locked);
    });

    it("rejects cancellation when already packed", () => {
      const packed: OrderSnapshot = { ...eligible, status: "packed" };
      const repo = new InMemoryCancellationRepository([packed]);
      expect(() => variant.create(repo).cancel(
        packed.id,
        CREATED_AT_MS + 1
      )).toThrow("CANCEL_NOT_ALLOWED:STATUS_NOT_PLACED");
      expect(repo.load(packed.id)).toEqual(packed);
    });

    it("does not cancel an already cancelled order again", () => {
      const repo = new InMemoryCancellationRepository([eligible]);
      const service = variant.create(repo);
      service.cancel(eligible.id, CREATED_AT_MS + 1);
      expect(() => service.cancel(
        eligible.id,
        CREATED_AT_MS + 2
      )).toThrow("CANCEL_NOT_ALLOWED:STATUS_NOT_PLACED");
      expect(repo.load(eligible.id).revision).toBe(5);
    });

    it("reports clear error for missing order ID", () => {
      const repo = new InMemoryCancellationRepository([]);
      expect(() => variant.create(repo).cancel(
        "missing",
        CREATED_AT_MS
      )).toThrow("ORDER_NOT_FOUND");
    });
  });
}
```

These cases guard vital guarantees that pure predicate tests do not check: **no state mutation on rejection**, incrementing revision once on success, and preventing a second cancellation on an already cancelled order in the same repository.

### 12.2. UI may show stale info; server must never trust stale info

```ts
it("UI may show 'cancellable' and command later arrives past deadline", () => {
  const repo = new InMemoryCancellationRepository([eligible]);
  const policy = new SelfCancellationPolicy();
  const projection = new OrderDetailsProjectionAfter(policy);

  expect(projection.cancellationAvailability(
    repo.load(eligible.id),
    CREATED_AT_MS + 10 * 60_000
  )).toEqual({ allowed: true, reason: null });

  const service = new CancelOrderAfter(repo, policy);
  expect(() => service.cancel(
    eligible.id,
    AT_DEADLINE_MS + 1
  )).toThrow("CANCEL_NOT_ALLOWED:WINDOW_EXPIRED");

  expect(repo.load(eligible.id).status).toBe("placed");
});
```

UI results and command results **do not have to match across all points in time**: they are two evaluations at two different time snapshots. What must match is **the same policy** applied at each point in time. This is an important example preventing "avoid Shotgun Surgery" from turning into "forbid two layers from ever returning different results."

### 12.3. Verifying version conflicts under interleaved updates

```ts
it("does not overwrite another cancellation that already bumped revision", () => {
  const underlying = new InMemoryCancellationRepository([eligible]);

  const racingRepository: CancellationRepository = {
    load(orderId) {
      const stale = underlying.load(orderId);
      // Simulate another actor committing after the current request read.
      underlying.cancelIfRevision(orderId, stale.revision);
      return stale;
    },
    cancelIfRevision(orderId, expectedRevision) {
      return underlying.cancelIfRevision(orderId, expectedRevision);
    },
  };

  const service = new CancelOrderAfter(
    racingRepository,
    new SelfCancellationPolicy()
  );

  expect(() => service.cancel(
    eligible.id,
    CREATED_AT_MS + 1
  )).toThrow("VERSION_CONFLICT");
  expect(underlying.load(eligible.id)).toMatchObject({
    status: "cancelled",
    revision: 5,
  });
});
```

Here the repository simulates another actor committing between `load` and `cancelIfRevision`. The policy still permits cancellation based on the stale snapshot, yet **the write step** detects the revision mismatch. That is not a reason to duplicate the entire policy inside the repository. A real database system must verify atomicity of the conditional update, isolation levels, and whether other write paths increment revision consistently.

### 12.4. Distinguishing domain, integration, and authorization tests

| Test type | Question answered | What it does not prove |
| --- | --- | --- |
| Policy unit test | Right status, lock, window, reason? | Does DB commit atomically? |
| Command unit test with fake repo | Does command reject/save along the right flow? | Do multiple processes on real DB race? |
| Repository integration test | Does `UPDATE WHERE revision = ...` actually guard conflicts? | Is the actor authorized to request cancellation? |
| API/authorization test | Can owner/agent call the right route? | Is the domain decision right at every timestamp? |
| UI contract test | Does client render the reason response properly? | Is the order still eligible when clicked? |
| End-to-end/outbox test | Are state writes and events reliable under real configuration? | Are all rare network/provider failures handled? |

Needing **multiple test types** is legitimate coordination. Do not delete tests across layers just so a rule is "tested once"; tests at each layer protect **distinct contracts**.

## 13. Measuring dispersion with evidence, not file counts

To evaluate Shotgun Surgery in an evolving codebase, build a **change-impact matrix**: each row is a *reason to change*, each column is an affected responsibility or module. Fill it only with evidence from issues, PRs, incidents, or product requirements.

### Illustrative change matrix

| Reason to change | Policy | Projection/UI | Command | Repository | Integration | Verdict |
| --- | :---: | :---: | :---: | :---: | :---: | --- |
| Change 30 min to 45 min when rule is copied | Three condition copies across three layers | Edit condition | Edit condition | — | — | One duplicated decision |
| Change 30 min to 45 min after refactor | Edit one place | Consume result, update text only if needed | Call policy | — | — | Rule centralized |
| Add `revision` column and CAS to all updates | Not necessarily | — | Pass version | Migration + conditional update | Concurrency tests | Layers have distinct responsibilities |
| Add reliable `OrderCancelled` event | Not necessarily | Display status | Coordinate commit | Outbox/transaction | Inventory/email consumers | Legitimate use-case coordination |
| Support admin forced-cancel | Separate policy | Admin-permission screen | Separate command/explicit branch | Conditional update | Audit/refund | Distinct actor policies |

This table is an **analytical example**, not measurements from any specific repository. From the matrix, we aim to reduce **how many places define one policy**, rather than trying to make every row touch only one column.

### Signals worth prioritizing for investigation

1. **Change dispersion:** the same small reason appears across many commits and modules; one rule must be edited in layers that do not own it.
2. **Semantic duplication:** predicates/formulas with the same *meaning* appear in many places despite different syntax.
3. **Missed cases:** bugs like "UI allowed it but server rejected," "support uses old threshold," "batch worker ignores new status."
4. **Hard-to-explain coupling:** changing an internal field on Order forces edits across many callers simply because they read deeply into its structure.
5. **Testing friction:** testing one rule requires booting multiple adapters, DBs, and HTTP controllers because no standalone decision function exists.
6. **Unclear ownership:** nobody knows who approves changes to the condition; multiple teams each keep their own copy of the policy.

Signals that are **insufficient** on their own:

- A PR touches many files or includes many unit tests.
- An API change requires editing request DTOs, schemas, and clients.
- Multiple layers process an event, each with its own contract.
- Adding a new enum value causes compiler exhaustiveness errors in multiple places — this may be **intentional exhaustiveness protection**.
- A migration updates multiple queries/mappers because the data structure genuinely changed.

### Distinguishing from related code smells

| Code smell | What to watch for | Relation to this lesson |
| --- | --- | --- |
| **Shotgun Surgery** | One reason to change, many places edited | Self-cancellation rule copied into three modules |
| **Divergent Change** | One class changes for many unrelated reasons | A "God Checkout Service" computes pricing, sends emails, and manages inventory |
| **Duplicate Code** | Repeated logic/syntax | A frequent cause of Shotgun Surgery |
| **Feature Envy** | Method operates primarily on another object's data | Can cause Order invariants to be written in many external places |
| **Large Class** | One class carries too many responsibilities | Risk when fixing Shotgun Surgery by merging all workflows into one class |
| **Message Chains** | Callers know too much about traversal paths | Changing data structure causes dispersed edits |

**Correlation is not identity.** A duplicated snippet may never have changed, so there is no actual Shotgun Surgery cost yet; a frequently changing policy can cause dispersed edits even when copies differ syntactically. Always read business context and change history.

### A small experiment to test the hypothesis

Suppose a requirement extends the deadline to 45 minutes. **Before editing**, simulate the change on paper or in an authorized scratch branch: which methods need updates to **the condition**, excluding tests/translations/API wiring? If multiple places must change the same predicate, the Shotgun Surgery hypothesis grows stronger.

After refactoring, repeat the test: change the deadline in **the single policy owner**, then run unit/contract tests. If the UI needs copy updates because product wants to write "45 minutes," that is a separate **presentation wording** change; it does not invalidate the conclusion that **approval logic** is centralized.

## 14. Evidence-based refactoring workflow

A workflow to apply when reviewing a multi-file PR or fixing a policy-drift bug:

1. **Pin down the atomic requirement.** Write one sentence for the *reason to change*, e.g., "buyers may self-cancel up to 30 minutes" or "extend to 45 minutes." Separate it from accompanying API/UX/DB changes.
2. **Locate all implementations of the same knowledge.** Search by constants, enums, predicates, similarly named tests, logs/issues, and call paths. Include batch/workers, support tools, mobile/web clients, and SQL when evidenced, without assuming every `if status` means the same thing.
3. **Draw responsibility boundaries.** Who owns the decision, who only renders, who checks permissions, who writes DB, and who emits events? Spot where the decision is *redefined* rather than merely *consumed*.
4. **Verify identical semantics.** Are actors, time references, statuses, and intents identical? Avoid merging self-cancel with forced-cancel merely because both say "cancel."
5. **Write characterization tests.** Cover deadlines, statuses, locks, reason precedence, invalid data, and post-error state. Clearly mark which tests reflect legacy behavior vs. desired specification.
6. **Choose the smallest sufficient owner.** Entity method, pure policy, or clearly named function; avoid hierarchies/managers unless needed. Move only the dispersed decision.
7. **Migrate consumers incrementally.** Projection, support, and command call the decision API; do not leave old and new formulas running in parallel for long. Define compatibility layers if external clients exist.
8. **Guard command/repository independently.** Keep authorization, clocks, version/transactions, and side effects at their responsible boundaries. Never remove CAS just because the domain policy already checks status.
9. **Verify integration and feedback.** API returns reasons, frontend displays decisions by snapshot; concurrency conflicts fail meaningfully, and events/outbox are not lost on commit per system design.
10. **Measure post-edit impact.** Does a rule change still have copies? Did missed-module bugs decrease? Does each class have a clearer reason to change? Did a new Large Class, Middle Man, or unnecessary coupling appear?

### The "do not fix mechanically" rule

Seeing two identical conditions does not automatically call for a shared Extract Function. They may share syntax **while differing in actor/authority**. Seeing a ten-file PR is not automatically Shotgun Surgery. It may be **a complete new use case with tests, API, and persistence**. Conversely, a PR touching **just one file** can still leave stale rule copies behind in other modules.

**Ultimate goal:** maintainers know **where to change a decision**, while still knowing **which layers must participate to execute that decision safely**.

## 15. Ways of "reducing file count" that make things worse

### 15.1. Dumping the entire use case into one large class

An `OrderCancellationManager` holding HTTP parsing, permissions, the 30-minute rule, SQL, email sending, and carrier calls can make a change edit "one class." Yet this class changes for **too many unrelated reasons** and is hard to unit test without mocking every dependency. That risks Large Class / Divergent Change, not a sustainable cure for Shotgun Surgery.

Instead of merging everything, move **just the self-cancellation decision** to its owner, while application and integration layers do their parts.

### 15.2. Sharing only a constant while copying the rest of the logic

A shared `CANCEL_WINDOW_MINUTES` fixes editing the number, yet fails to fix three places all checking `status` and `fulfillmentLocked`. When policy changes regarding statuses or rejection reasons, the copies still diverge. A complete decision API bounds where **business knowledge** changes, not merely config values.

### 15.3. Creating a base class for UI, support, and command

Three consumers may need **the same decision**, yet play different runtime roles: one returns display data, one advises, one mutates state. Inheriting all three from `AbstractCancellationHandler` just to share `canCancel` creates a mismatched hierarchy and forces services to know projection lifecycles. Composition with a policy or pure function is usually cleaner.

### 15.4. Sharing policies across different actors

`canCancel(order, isAdmin, ignoreWindow, ignoreLock)` with many flags lets callers bypass checks dangerously. **Self-cancellation** and **forced cancellation** deserve explicit contracts and authority; reuse pure helpers where appropriate, rather than merging simply because conditions read the same fields.

### 15.5. Treating a "cancellable" API as a permanent guarantee

The UI receives `canSelfCancel: true` at 10:00, yet by 10:31 the window has expired. If the command trusts a boolean sent by the client without reloading state and running the policy, it can cancel illegally. A **presentation snapshot** is not perpetual approval.

### 15.6. Removing version checks because domain logic was centralized

A pure policy decides on a snapshot; it does not stop another worker from changing state between read and write. Dropping `WHERE revision = ...` just because `SelfCancellationPolicy` already checked status increases **lost update** risk. Keep CAS/transactions in the repository even after centralizing domain rules.

### 15.7. Copying predicates directly from TypeScript to the frontend

The browser may need responsive UX, yet treating a frontend logic copy as the source of truth causes drift across staggered deploys or skewed clocks. Prefer server-returned decisions and re-verify on command. If an offline system **must** share a logic package, it still must handle versioning, clocks, authority, and server re-verification; "sharing source" does not turn the browser into an authority.

### 15.8. Putting all conditions in SQL without a domain API

An `UPDATE ... WHERE status='placed' AND ...` statement protects atomic writes well, yet if projections/support need rejection reasons and must duplicate the formula in application code, the policy is scattered again. Policy and command can share one contract, splitting domain decision explanation from **atomically enforced DB guards**.

### 15.9. Keeping both the new policy and old copies "just in case"

After adding `SelfCancellationPolicy`, if the controller still re-evaluates the condition "to be sure," the number of truth sources has not dropped. Only keep checks at another layer when they serve a **genuinely different purpose** (authorization, data integrity, CAS, schema validation) with their own names and contracts.

### 15.10. Adding an intermediary forwarding service

If every caller goes through `CancellationService.canSelfCancel` which simply calls `SelfCancellationPolicy.decide`, that intermediary may help preserve API compatibility or wire dependencies; yet if it owns no contract of its own, it becomes a **Middle Man**. Do not add extra layers just to preserve the illusion of "one shared entry point."

### 15.11. Centralizing rules while leaking Order internals

If the policy forces controllers to pass `order.getFulfillment().getWarehouse().getLockFlag()`, callers still must understand the object graph to call one method. Consider a meaningful snapshot or domain API providing the required facts. Reducing Shotgun Surgery should not create **Message Chains** or Feature Envy elsewhere.

### 15.12. Mixing business changes into refactoring without separating tests

If the same PR moves logic into a policy, changes 30 to 45 minutes, and allows cancelling `packed` orders, a failing test obscures whether the regression came from restructuring or the new policy. Use separate commits, or at least separate test suites clearly: **preserving existing behavior** vs. **newly approved requirements**.

### 15.13. Diagnosing solely by "files changed" in Git

A 15-file PR containing migrations, code, types, tests, and docs can be deeply responsible. A 1-file PR containing multiple duplicated conditions can still warrant investigation. Look at **how many definitions of one decision changed**, not a hard threshold like "over five files is a smell."

### 15.14. Making event consumers re-evaluate cancellation eligibility

A consumer receiving a committed `OrderCancelled` event that runs `canSelfCancel` with **current time** may skip releasing inventory because the 30-minute window has passed. The event consumer is executing side effects of a past fact, not approving a new cancellation request. Maintain explicit event contracts, idempotency, and business timestamps.

### 15.15. Turning "one policy" into a dumping ground for every cancellation type

A `CancellationPolicy` class with dozens of branches for orders, shipments, subscriptions, user accounts, and multiple actors will change for too many reasons. Centralize **the exact policy scope**, not by matching vocabulary ("cancel"). When concepts have different owners, keep separate modules.

## 16. Case exercises: spotting real signals and avoiding mechanical fixes

### Scenario A — Three identical condition copies

The controller returning the cancel button, support console, and command service all write `status === "placed" && elapsed <= 30 minutes`. Product wants to extend this to 45 minutes.

**Question:** Is this Shotgun Surgery, and what should be centralized?

Hint: strong candidate because the same **self-cancellation decision** is duplicated. Centralize the entire status/lock/deadline policy in one owner, then let consumers use the result. Do not put UI, auth, and repository into that class.

### Scenario B — Adding an inventory-restoration step

On successful cancellation, the system must emit an event, release the inventory reservation, send an email, and update order history. The PR edits command, outbox, inventory worker, notification worker, and tests.

**Question:** Does the number of modified layers automatically prove Shotgun Surgery?

Hint: no. This can be **coordinating one use case across distinct responsibilities**. Check whether any place duplicates cancellation eligibility; worker event handling and idempotency are separate concerns.

### Scenario C — Self-cancellation vs. forced-cancellation policy

Support can force-cancel packed orders, whereas self-service only cancels `placed` orders. Someone proposes `canCancel(order, true)` to skip the time limit for admins.

**Question:** Why can this merge be dangerous?

Hint: actor permissions and business consequences differ. Create separate policies/commands with explicit authority contracts; only share genuinely common helpers, never use a boolean to silently bypass security checks.

### Scenario D — UI shows cancellable yet command rejects

The UI gets snapshot `canSelfCancel=true` at minute 29. The user clicks at minute 31; the server returns `WINDOW_EXPIRED`.

**Question:** Do two different results prove the rule is dispersed?

Hint: no. They were evaluated at **two different points in time**. If both rely on one policy and the command rechecks, that behavior can be correct. The UI should display the explanation and refresh state rather than approving on behalf of the server.

### Scenario E — Two requests both read revision 5

Two requests load `placed, revision=5` and both see `canSelfCancel=true`. Request A cancels successfully, incrementing revision to 6. Request B proceeds to write.

**Question:** Can we delete CAS since the policy lives in one place?

Hint: no. The policy checks **snapshot validity**, whereas the repository must block writes **based on stale state**. Conditional updates or equivalent concurrency mechanisms are an independent responsibility, not duplication of a domain predicate.

### Scenario F — A new enum value causes compile errors in many places

Adding `"return-requested"` status causes several exhaustiveness `switch` statements in state machine, serializer, and UI to fail compilation.

**Question:** Is this definitely Shotgun Surgery?

Hint: no. The compiler may be verifying that **distinct contracts** all recognize the new status. Check whether those places are *deciding the same thing* or representing state across boundaries. Exhaustive checks can be a valuable safety mechanism worth keeping.

### Scenario G — Quote screen and invoice both calculate tax

Checkout and the historical invoice service both compute tax at the same rate, yet invoices must preserve **the tax rate applied at issuance**, while checkout needs the current rate.

**Question:** Should both call `taxRateNow()`?

Hint: not by default. They may share syntax while differing in **evaluation timing and source of truth**. A current pricing policy and persisted tax snapshots for historical invoices can fit better. Wrongful centralization can silently alter old invoices when current rates change.

### Scenario H — Database schema change

Adding a `fulfillmentLocked` field requires a migration, repository mapper, API DTO, projection, and tests. A reviewer concludes "too many files, merge everything into OrderService."

**Question:** What is missing in that reasoning?

Hint: distinguish **data representations** from legitimate responsibilities. Migrations protect durable data, mappers translate schemas, and the policy decides from the lock; they do not belong in one class. It can be a valid multi-file change.

### Scenario I — Deadline constant shared, predicates still scattered

Three modules share `SELF_CANCEL_WINDOW_MS`, yet each checks `status`, `fulfillmentLocked`, and computes reasons differently. After adding a new fulfillment status, one module misses the update.

**Question:** Why is Extract Constant alone insufficient?

Hint: because **decision knowledge** still lives in three places. Centralize the predicate/decision and let consumers format or act on the outcome. A constant only addresses part of Duplicate Code, not necessarily Shotgun Surgery.

### Scenario J — An oversized policy class

`GlobalPolicyManager` was added to avoid editing multiple files, yet holds order cancellation, withdrawals, account provisioning, and shipping checks.

**Question:** What smell may emerge?

Hint: one class with multiple reasons to change (**Divergent Change/Large Class**) and coupling risk across unrelated domains. Split policies by bounded context / use case rather than chasing "all policies in one file."

### Scenario K — Worker receives event yet re-evaluates eligibility

The inventory worker receives `OrderCancelled` 40 minutes after order creation. It runs `canSelfCancel(nowMs)` and ignores the event as expired.

**Question:** What boundary bug might this be?

Hint: the worker is **re-approving an already-committed command** instead of processing an event. Validate event authenticity, idempotency, versions, and inventory state rather than checking the self-cancellation deadline at worker execution time. Verifying current order state if needed is a separate consistency check.

### Scenario L — Many files edited without duplicated rules

Cancellation requires a new rejection reason; domain adds `PAYMENT_REVERSAL_PENDING`, API maps error codes, frontend translates copy, QA adds tests, and docs update.

**Question:** Should success be judged by fewer files edited or something else?

Hint: verify **one place decides the reason**, API/UI only map/render, and behavior/end-to-end tests stay consistent. File count is a consequence of coordinating contracts, not the sole quality metric.

## 17. Review checklist: dispersed change or legitimate coordination?

### A. Before concluding Shotgun Surgery

- Have you identified **one specific reason to change** rather than merely looking at a multi-file PR?
- Are there copies of the same predicate/formula/rule across different modules?
- Do those copies share the same actor, point in time, permissions, invariants, and meaning?
- Is there evidence from bugs, issues, PRs, or change history that copies must be edited together?
- Do edited files perform **distinct responsibilities** within the same use case?

### B. Identifying owners and boundaries

- Who owns the business decision, and who only needs the result to display or advise?
- Can logic move to an entity, policy, or pure function without pulling I/O/HTTP/DB into the domain?
- Does merging logic accidentally combine different actor policies, such as self-cancel and forced-cancel?
- Do API/DTO, repository, integration workers, and UI keep their own proper responsibilities?
- Does it introduce a new God Class, Middle Man, Message Chains, or pointless abstraction?

### C. Preserving behavior and consistency

- Do unit tests cover statuses, locks, exact 30-minute mark, 1 ms overdue, rejection reasons, and invalid inputs?
- Does the command **recheck** upon receiving the request rather than trusting a stale UI decision?
- Does the repository protect revision/transactions and detect concurrent writes?
- Does the clock have an authoritative source and clear evaluation/commit timing semantics?
- Are user permissions, idempotency, outbox, and event consumers assigned to the right layers?
- Do tests separate behavior-preserving refactoring from new policy changes?

### D. Post-refactoring evaluation

- When the cancellation window changes, does only **one owner** need to update the decision rule?
- Do consumers still need to understand detailed conditions, or do they simply consume named results and explicit reasons?
- Are UI/integration behavior additions still implemented at the right layers?
- Have bugs caused by one module using a stale policy dropped; are tests easier to write and read?
- Are success criteria based on **centralized knowledge and clear responsibilities** rather than reduced file count or LOC?

**Key takeaway:** Shotgun Surgery is not "editing multiple layers is wrong." It is the situation where **one business decision or reason to change is dispersed**, forcing edits in places that should not own that decision. A feature can rightly require many components collaborating cleanly: domain decides, application orchestrates, repository commits data, integration runs side effects, UI presents. Centralize **duplicated knowledge**, keep **legitimate responsibilities at proper boundaries**, and prove the design with context, tests, and change evidence.
