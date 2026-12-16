# Encapsulating Validity Conditions and Clarifying Allowed States

An API may accept fields with valid data types yet still allow nonsensical business states. For example, an order completion command accepts `orderId`, `amount`, and `status` as strings/numbers, then accepts already-cancelled orders, unpaid orders, or already-completed orders. The code compiles, yet the contract never clarifies **when an action is allowed** and **which states are valid afterward**.

A good design encapsulates validity conditions where enough context exists to check them, gives explicit names to state transitions, and represents valid states with appropriate data types. Callers do not have to memorize a scattered list of conditions; implementations do not have to guess meanings from booleans, `null`, or arbitrary strings.

This lesson belongs to the **API and Control Flow** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module aims at identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verifying them with context, tests, and metrics, and choosing appropriate refactorings. This lesson focuses on how to encapsulate conditions and clarify states to reduce duplicated branches, inconsistent logic, and maintenance defects.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish input data validation from business conditions that govern whether an action is permitted.
- Place guard clauses at appropriate boundaries and keep domain invariants inside the object/policy that owns them.
- Model a state machine with explicit states and transitions.
- Use discriminated unions to prevent invalid field combinations.
- Distinguish business state, technical processing state, and asynchronous outcome state.
- Avoid ambiguous boolean flags, nullable fields, and string statuses when they hide distinct modes.
- Design command/query APIs with clear preconditions, postconditions, errors, and side effects.
- Check authorization, concurrency, idempotency, and retries beyond pure validation.
- Write tests for valid transitions, rejected transitions, boundary cases, and concurrency errors.
- Choose Extract Function, Move Method, Introduce Parameter Object, Replace Conditional with Polymorphism, or a state machine based on evidence.

## 2. Validity conditions exist across multiple layers

Not every condition belongs in the same place. Classify them:

| Condition kind | Question | Typical place to check |
| --- | --- | --- |
| **Structural / syntax** | Are types, formats, and required fields valid? | API boundary, parser, decoder |
| **Value range** | Is quantity positive, date valid, string within bounds? | Value object, input validator |
| **Business rule** | Can an order in this state be completed? | Domain entity/policy |
| **Access permission** | Is the current actor authorized to act? | Authorization boundary/policy |
| **Consistency** | Is the data still unchanged when writing? | Transaction, version check, constraint |
| **Execution capability** | Does the provider/warehouse support this right now? | Application service/adapter |
| **Idempotency** | Would repeating the same command duplicate side effects? | Command boundary, persistence/outbox |

A check can appear at multiple layers because each layer protects a different contract. For example, the API boundary validates that `orderId` is a non-empty string; the repository checks the order exists; the domain checks whether the state can transition; authorization checks whether the actor has permission; the transaction ensures state was not concurrently modified.

### 2.1. Syntactic validation does not replace business rules

Checking a request:

~~~typescript
type CompleteOrderRequest = Readonly<{
  orderId: string;
}>;

function parseCompleteOrderRequest(
  input: unknown
): CompleteOrderRequest {
  if (
    typeof input !== "object" ||
    input === null ||
    !("orderId" in input) ||
    typeof input.orderId !== "string" ||
    input.orderId.trim().length === 0
  ) {
    throw new Error("Invalid request");
  }

  return {
    orderId: input.orderId.trim()
  };
}
~~~

The parser only proves the request has a structurally valid `orderId`. It does not prove the order exists, the actor is allowed to complete it, or the order's state is eligible.

### 2.2. Business conditions require context

A validator taking only a string cannot decide whether an order can be completed without knowing:

- Current state.
- Whether payment has been confirmed.
- Whether a cancellation request is pending.
- Whether inventory has been reserved or shipped.
- Whether the actor has rights under tenant/ownership rules.
- Whether a prior completion command already succeeded.

Putting all conditions into a global function without sufficient context forces it to fetch data from many places or give unreliable answers.

## 3. Initial example: API using a status string and boolean flags

A service might be written like this:

~~~typescript
type OrderRecord = {
  id: string;
  status: string;
  paid: boolean;
  cancelled: boolean;
  completedAt?: number;
  refundId?: string;
};

class OrderServiceBefore {
  async updateOrder(
    order: OrderRecord,
    action: string,
    force: boolean,
    notify: boolean
  ): Promise<void> {
    if (action === "complete") {
      if (order.cancelled && !force) {
        throw new Error("Cannot complete cancelled order");
      }

      if (!order.paid && !force) {
        throw new Error("Order is not paid");
      }

      order.status = "COMPLETED";
      order.completedAt = Date.now();
    } else if (action === "cancel") {
      if (order.completedAt && !force) {
        throw new Error("Cannot cancel completed order");
      }

      order.cancelled = true;
      order.status = "CANCELLED";
    } else if (action === "refund") {
      if (!order.paid) {
        throw new Error("Cannot refund unpaid order");
      }

      order.status = "REFUNDED";
    } else {
      throw new Error("Unknown action");
    }

    if (notify) {
      // Send notification.
    }
  }
}
~~~

The problem is not one specific line. The API permits:

- Any arbitrary `status`, including typos.
- `paid` and `cancelled` both true simultaneously.
- `completedAt` present while `status` is `DRAFT`.
- `refundId` missing even when `status` is `REFUNDED`.
- `force` bypassing multiple distinct rules without clarifying reason or permission.
- `notify` mixing communication preferences into a business command.
- One method handling multiple actions and multiple transitions.

A call like `updateOrder(order, "complete", true, false)` is hard to read and test. Callers cannot tell which checks `force` skips, who is allowed to use it, or whether auditing is required.

### 3.1. Contradictory states

| `status` | `paid` | `cancelled` | `completedAt` | Note |
| --- | --- | --- | --- | --- |
| `DRAFT` | `false` | `false` | absent | Potentially valid |
| `PAID` | `true` | `false` | absent | Potentially valid |
| `CANCELLED` | `false` | `true` | absent | Potentially valid |
| `COMPLETED` | `true` | `false` | present | Potentially valid |
| `REFUNDED` | `true` | `false` | present/absent | Needs `refundId` and clear rules |
| `DRAFT` | `true` | `true` | present | Suspicious combination |
| `CANCELLED` | `true` | `false` | present | Fields contradict `status` |
| `REFUNDED` | `false` | `false` | absent | Cannot prove a refund occurred |

A standalone `status` enum does not automatically guarantee other fields remain consistent. Model design must ensure **state and accompanying data cannot easily contradict each other**.

## 4. Define the state machine before writing conditionals

First, list valid states and permitted transitions.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    DRAFT --> CANCELLED
    SUBMITTED --> PAID
    SUBMITTED --> CANCELLED
    PAID --> COMPLETED
    PAID --> REFUND_PENDING
    REFUND_PENDING --> REFUNDED
    REFUND_PENDING --> REFUND_FAILED
    REFUND_FAILED --> REFUND_PENDING
    COMPLETED --> [*]
    CANCELLED --> [*]
    REFUNDED --> [*]
~~~

This is only an illustrative model. A real system may allow cancellation after payment, partial shipments, partial refunds, payment failures, or disputes. Never treat a sample diagram as business policy without confirming with the domain owner.

### 4.1. Transitions are named actions

Instead of a generic `updateOrder(status, force)` API, publish explicit commands:

- `submitOrder`
- `confirmPayment`
- `completeOrder`
- `requestCancellation`
- `requestRefund`
- `confirmRefund`

Each command has its own preconditions and postconditions. Names express intent; types and results express required data.

### 4.2. Document preconditions and postconditions

| Command | Example precondition | Example postcondition |
| --- | --- | --- |
| Submit | Order in `DRAFT`, has valid line items | Order transitions to `SUBMITTED` |
| Confirm payment | Order `SUBMITTED`, valid payment event | Order transitions to `PAID` |
| Complete | Order `PAID`, fulfillment completed | Order transitions to `COMPLETED` |
| Request cancellation | Order in a cancellable state | Cancellation requested or rejected |
| Request refund | Payment captured, not yet fully refunded | Refund transitions to `PENDING` |
| Confirm refund | Provider confirms refund | Refund transitions to `SUCCEEDED` |

Preconditions are not mere `if` statements in code. They are part of the command's contract, requiring tests and enforcement before writing data.

## 5. Modeling states with discriminated unions

Instead of one object with many optional and boolean fields, represent each state as a variant:

~~~typescript
type OrderState =
  | Readonly<{
      kind: "DRAFT";
      createdAt: number;
    }>
  | Readonly<{
      kind: "SUBMITTED";
      submittedAt: number;
    }>
  | Readonly<{
      kind: "PAID";
      paidAt: number;
      paymentId: string;
    }>
  | Readonly<{
      kind: "COMPLETED";
      paidAt: number;
      paymentId: string;
      completedAt: number;
    }>
  | Readonly<{
      kind: "CANCELLED";
      cancelledAt: number;
      reason: string;
    }>
  | Readonly<{
      kind: "REFUND_PENDING";
      paymentId: string;
      refundRequestId: string;
    }>
  | Readonly<{
      kind: "REFUNDED";
      paymentId: string;
      refundId: string;
      refundedAt: number;
    }>;
~~~

Each variant holds only relevant fields. For example, `DRAFT` has no `paymentId`; `REFUNDED` requires `refundId`.

### 5.1. Types help prevent invalid field combinations

With this type, the compiler rejects creating a `REFUNDED` state missing `refundId` when code is properly type-checked. This improves on:

~~~typescript
type WeakOrderState = {
  status: string;
  paidAt?: number;
  paymentId?: string;
  completedAt?: number;
  refundId?: string;
  cancelledAt?: number;
};
~~~

The weak type allows nearly any field combination. Every consumer must re-verify the status and associated fields.

### 5.2. TypeScript does not validate runtime data

JSON read from a database or HTTP does not magically become an `OrderState` just from casting:

~~~typescript
const state = JSON.parse(raw) as OrderState;
~~~

Casts only satisfy the compiler; they do not validate payloads. A decoder/schema validator is needed at the boundary, handling unknown kinds and legacy versions.

### 5.3. Not all data belongs inside the state union

Immutable properties such as `orderId`, `customerId`, or `currency` can belong on the aggregate root. The state union holds data that changes across the lifecycle. Avoid duplicating the same fields everywhere when they do not depend on state; choose a structure balancing type safety and readability.

## 6. Encapsulating transitions inside the aggregate

An aggregate can own its state and expose named methods:

~~~typescript
type OrderId = string;

type OrderEvent =
  | Readonly<{
      type: "OrderSubmitted";
      orderId: OrderId;
      occurredAt: number;
    }>
  | Readonly<{
      type: "OrderPaid";
      orderId: OrderId;
      paymentId: string;
      occurredAt: number;
    }>
  | Readonly<{
      type: "OrderCompleted";
      orderId: OrderId;
      occurredAt: number;
    }>;

class Order {
  private constructor(
    public readonly id: OrderId,
    private currentState: OrderState
  ) {}

  static createDraft(
    id: OrderId,
    createdAt: number
  ): Order {
    return new Order(id, {
      kind: "DRAFT",
      createdAt
    });
  }

  get state(): OrderState {
    return this.currentState;
  }

  submit(now: number): OrderEvent {
    if (this.currentState.kind !== "DRAFT") {
      throw new Error("Only a draft order can be submitted");
    }

    this.currentState = {
      kind: "SUBMITTED",
      submittedAt: now
    };

    return {
      type: "OrderSubmitted",
      orderId: this.id,
      occurredAt: now
    };
  }

  confirmPayment(
    paymentId: string,
    now: number
  ): OrderEvent {
    if (this.currentState.kind !== "SUBMITTED") {
      throw new Error("Order is not awaiting payment");
    }

    if (paymentId.trim().length === 0) {
      throw new Error("Payment id is required");
    }

    this.currentState = {
      kind: "PAID",
      paymentId,
      paidAt: now
    };

    return {
      type: "OrderPaid",
      orderId: this.id,
      paymentId,
      occurredAt: now
    };
  }

  complete(now: number): OrderEvent {
    if (this.currentState.kind !== "PAID") {
      throw new Error("Only a paid order can be completed");
    }

    this.currentState = {
      kind: "COMPLETED",
      paymentId: this.currentState.paymentId,
      paidAt: this.currentState.paidAt,
      completedAt: now
    };

    return {
      type: "OrderCompleted",
      orderId: this.id,
      occurredAt: now
    };
  }
}
~~~

Methods guard transitions where state is owned. Consumers cannot assign `currentState` directly. To support cancellation or refunds, add dedicated commands/methods per confirmed policy.

### 6.1. Do not expose public setters that break invariants

Weak design:

~~~typescript
class WeakOrder {
  constructor(public status: string) {}

  setStatus(status: string): void {
    this.status = status;
  }
}
~~~

Any caller could jump directly from `DRAFT` to `COMPLETED`. A public setter cannot know which conditions to enforce without enough context. A `complete()` method expresses intent and protects invariants far better.

### 6.2. Do not turn aggregates into callers of every external system

`Order.complete()` should update state and produce events/domain results. It should not call payment providers, send emails, or write to databases directly if doing so couples the aggregate to infrastructure. Application services coordinate side effects through ports.

## 7. Guard clauses: clarify conditions upfront

A guard clause checks a condition that must hold before proceeding, and exits early when it fails.

Before:

~~~typescript
function calculateDiscount(
  customer: Customer | null,
  cart: Cart | null
): number {
  if (customer) {
    if (cart) {
      if (customer.isActive) {
        if (cart.totalVnd > 0) {
          return customer.discountRate * cart.totalVnd;
        }
      }
    }
  }

  return 0;
}
~~~

After:

~~~typescript
function calculateDiscount(
  customer: Customer | null,
  cart: Cart | null
): number {
  if (!customer) return 0;
  if (!cart) return 0;
  if (!customer.isActive) return 0;
  if (cart.totalVnd <= 0) return 0;

  return customer.discountRate * cart.totalVnd;
}
~~~

Guard clauses reduce nesting and highlight the success path. Still, this example raises a business question: **does `0` mean ineligible, or missing input?** If callers need to distinguish the two, returning `0` can mask errors.

### 7.1. Guard clauses do not replace result semantics

You can return an explicit result:

~~~typescript
type DiscountResult =
  | Readonly<{ eligible: true; amountVnd: number }>
  | Readonly<{
      eligible: false;
      reason: "NO_CUSTOMER" | "NO_CART" | "INACTIVE" | "EMPTY_CART";
    }>;
~~~

Callers can display the right message or emit telemetry. Not every helper needs a complex union; use it only when rejection reasons matter to consumers.

### 7.2. Guard ordering can matter

Checking permissions before checking whether a resource exists lets an API avoid leaking resource existence. If auditing is required, rejections may need logging. Do not reorder validation/authorization checks merely to shorten code if doing so affects security or error contracts.

## 8. Distinguishing validation, authorization, and concurrency

These three checks are often conflated:

1. **Validation:** Does the request contain valid data?
2. **Authorization:** Is the actor allowed to perform this action on this resource?
3. **Concurrency:** Is the state still as expected when writing?

Example:

- Non-empty `orderId` is validation.
- Actor belonging to the tenant owning the order is authorization.
- Order still being in `SUBMITTED` at commit time is a concurrency/invariant check.

Checking state only in memory does not protect against two concurrent requests.

### 8.1. Race condition illustration

~~~text
Request A reads SUBMITTED
Request B reads SUBMITTED
Request A confirms payment
Request B cancels order
Request A saves PAID
Request B saves CANCELLED
~~~

Without optimistic locking, transaction isolation, or atomic conditional updates, the final outcome can depend on write ordering and conflict with the payment provider.

### 8.2. Version check

An aggregate can carry a version:

~~~typescript
type StoredOrder = Readonly<{
  id: string;
  version: number;
  state: OrderState;
}>;
~~~

The repository can save conditionally on the version remaining unchanged. SQL example:

~~~sql
UPDATE orders
SET state_json = :next_state,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version;
~~~

If affected rows equal 0, either the state changed or the record does not exist. The application must reload and resolve the conflict. Never treat a version conflict as a normal validation error.

### 8.3. Atomic transition

Some conditions belong directly in the write statement:

~~~sql
UPDATE orders
SET status = 'COMPLETED'
WHERE id = :order_id
  AND status = 'PAID';
~~~

If the update affects zero rows, the transition did not apply. Database conditions guard concurrency at write time; the domain still defines the rules and error semantics.

## 9. Command APIs with explicit preconditions and outcomes

Replace the generic API:

~~~typescript
updateOrder(id, "complete", true, false)
~~~

with a specific command:

~~~typescript
type CompleteOrderCommand = Readonly<{
  orderId: string;
  actorId: string;
  expectedVersion: number;
  idempotencyKey: string;
}>;
~~~

The result can distinguish:

~~~typescript
type CompleteOrderResult =
  | Readonly<{
      ok: true;
      orderId: string;
      newVersion: number;
      state: "COMPLETED";
    }>
  | Readonly<{
      ok: false;
      reason:
        | "NOT_FOUND"
        | "FORBIDDEN"
        | "INVALID_TRANSITION"
        | "VERSION_CONFLICT"
        | "ALREADY_COMPLETED";
    }>;
~~~

The API clarifies:

- The action is completion.
- Who requested it.
- Which version the caller observed.
- Which key prevents duplicate processing.
- What state/version success returns.
- Why a rejection occurred.

### 9.1. Error vs. expected rejection

An invalid transition can be an expected business outcome rather than a system exception. For instance, `ALREADY_COMPLETED` can be returned as a result. Meanwhile, database unavailability or invariant bugs can be exceptions. Define the contract so callers handle them appropriately.

### 9.2. Do not leak too much through errors

In a multi-tenant API, `NOT_FOUND` and `FORBIDDEN` may be merged into one response to prevent resource probing. That decision belongs to the security contract. Internal types can still distinguish them for auditing while public responses obey the threat model.

## 10. Boolean flags often hide distinct modes

A method such as:

~~~typescript
processOrder(order, true, false, true)
~~~

does not reveal which boolean means `force`, `notify`, or `skipValidation`. Adding parameters makes argument order hard to remember and gives the method multiple execution paths.

Instead of booleans, use named options or commands:

~~~typescript
type ProcessOrderOptions = Readonly<{
  notification: "SEND" | "SUPPRESS";
  validation: "STRICT";
}>;

function processOrder(
  order: Order,
  options: ProcessOrderOptions
): void {
  // Behavior is described with named fields.
}
~~~

However, if `SUPPRESS` could skip legal or audit obligations, callers should not choose it arbitrarily. Consider splitting into two use cases or requiring explicit capability/permission.

### 10.1. Do not replace booleans with an enum if only renaming

If the method still has too many unrelated modes, a large enum merely hides conditionals. You may need to:

- Split commands by action.
- Split policies by genuine mode.
- Use a discriminated union for distinct payloads.
- Keep an option when it is solely a valid presentation choice.

### 10.2. Parameter objects need invariants

An options object can allow nonsensical combinations:

~~~typescript
type WeakRefundOptions = {
  force: boolean;
  reason?: string;
  supervisorId?: string;
  notifyCustomer: boolean;
};
~~~

If a forced refund requires `reason` and `supervisorId`, this type still allows `force: true` without those two fields. Use a union:

~~~typescript
type RefundMode =
  | Readonly<{
      kind: "STANDARD";
    }>
  | Readonly<{
      kind: "SUPERVISED_OVERRIDE";
      reason: string;
      supervisorId: string;
      approvalId: string;
    }>;
~~~

Runtime boundaries must still validate strings and permissions; types simply prevent already-checked code from creating a mode missing required fields.

## 11. Technical processing state is not business state

A payment workflow can involve:

- Payment business state: `PENDING`, `CAPTURED`, `REFUNDED`.
- Request processing state: `RECEIVED`, `PROCESSING`, `RETRY_WAIT`.
- Provider connectivity state: `AVAILABLE`, `DEGRADED`, `UNAVAILABLE`.

Do not mix them into a single `status` enum. For instance, a provider timeout does not mean payment failed; the outcome may simply be unknown because the provider processed it while the response was lost.

### 11.1. Unknown outcome

When a capture request times out:

- Maybe the provider never received it.
- Maybe the provider received it but has not processed it yet.
- Maybe it captured and the response was lost.

Never set payment to `FAILED` solely on an HTTP timeout without reconciling. You may need `OUTCOME_UNKNOWN` in processing state and query the provider using an idempotency/reference key.

### 11.2. Multi-dimensional state machines

When a domain has multiple independent states, model them separately:

~~~typescript
type PaymentState =
  | { kind: "PENDING" }
  | { kind: "CAPTURED"; transactionId: string }
  | { kind: "REFUND_PENDING"; refundRequestId: string }
  | { kind: "REFUNDED"; refundId: string };

type ProcessingState =
  | { kind: "IDLE" }
  | { kind: "IN_FLIGHT"; attempt: number }
  | { kind: "RETRY_WAIT"; nextAttemptAt: number }
  | { kind: "OUTCOME_UNKNOWN"; reference: string };
~~~

An aggregate can hold two state machines if they are genuinely independent and explicitly coordinated. Do not build a Cartesian product of every state combination into dozens of enum values; define the invariants linking them.

## 12. Encapsulating conditions in the right place

| Condition | Appropriate place | Reason |
| --- | --- | --- |
| Request JSON has fields of right types | HTTP/API decoder | External data is untrusted |
| Email has acceptable format | Value object/input validation | Structural rule checkable independently |
| Order completes only from `PAID` | Aggregate/domain policy | Core order lifecycle invariant |
| Actor permitted to complete order | Authorization policy/application boundary | Depends on identity, tenant, and permissions |
| Version unchanged | Repository/transaction | Must be checked atomically on write |
| Provider supports currency | Adapter/capability policy | Depends on current integration |
| Command not processed twice | Idempotency boundary/persistence | Must survive retries/crashes |

Do not put everything in the controller, which turns it into a Long Method; nor put everything in the entity, which forces the entity to know HTTP, databases, and providers.

### 12.1. Domain methods guard core invariants

For example, `Order.complete()` checks state. This is the right place because no caller should bypass this rule.

### 12.2. Application services coordinate external conditions

The application service loads the order, checks permissions, calls the domain transition, saves with version, and emits events. It does not rewrite transition logic in another conditional.

### 12.3. Infrastructure guards technical boundaries

Repositories check version atomically; adapters validate provider responses; decoders verify schemas. They do not alter domain policies outside the contract.

## 13. Avoiding duplicate conditionals and scattered state transitions

A codebase might check the same condition in multiple places:

~~~typescript
if (order.status === "PAID") {
  // complete
}
~~~

~~~typescript
if (order.status !== "CANCELLED" && order.status !== "DRAFT") {
  // refund
}
~~~

~~~typescript
if (order.status === "PAID" && order.completedAt == null) {
  // generate invoice
}
~~~

If each consumer defines part of the state machine itself, rules drift over time. Identify the **authoritative owner of transitions** and expose suitable queries/results for consumers.

### 13.1. You do not need to put every conditional in one file

Different policies can own their own conditions: order lifecycle, refund eligibility, shipment eligibility. The goal is avoiding multiple copies of **the same rule**, not creating a giant `AllConditionsService`.

### 13.2. Move Method based on ownership

If `canCancel()` reads mostly `Order` fields and guards `Order` invariants, it can belong on `Order`/`OrderPolicy`. If a method checks actor roles, tenants, and IAM permissions, it belongs in an authorization policy. Do not move every method onto the object with the most fields just because of Feature Envy.

## 14. Explicit state machine via transition function

For simpler systems, a pure function can describe transitions:

~~~typescript
type OrderCommand =
  | Readonly<{ type: "SUBMIT"; now: number }>
  | Readonly<{
      type: "CONFIRM_PAYMENT";
      paymentId: string;
      now: number;
    }>
  | Readonly<{ type: "COMPLETE"; now: number }>;

type TransitionResult =
  | Readonly<{ ok: true; state: OrderState }>
  | Readonly<{
      ok: false;
      reason: "INVALID_TRANSITION";
      from: OrderState["kind"];
      command: OrderCommand["type"];
    }>;

function transition(
  state: OrderState,
  command: OrderCommand
): TransitionResult {
  switch (command.type) {
    case "SUBMIT":
      if (state.kind !== "DRAFT") {
        return {
          ok: false,
          reason: "INVALID_TRANSITION",
          from: state.kind,
          command: command.type
        };
      }
      return {
        ok: true,
        state: {
          kind: "SUBMITTED",
          submittedAt: command.now
        }
      };

    case "CONFIRM_PAYMENT":
      if (state.kind !== "SUBMITTED") {
        return {
          ok: false,
          reason: "INVALID_TRANSITION",
          from: state.kind,
          command: command.type
        };
      }
      return {
        ok: true,
        state: {
          kind: "PAID",
          paymentId: command.paymentId,
          paidAt: command.now
        }
      };

    case "COMPLETE":
      if (state.kind !== "PAID") {
        return {
          ok: false,
          reason: "INVALID_TRANSITION",
          from: state.kind,
          command: command.type
        };
      }
      return {
        ok: true,
        state: {
          kind: "COMPLETED",
          paymentId: state.paymentId,
          paidAt: state.paidAt,
          completedAt: command.now
        }
      };
  }
}
~~~

A pure function writes no database, calls no providers, and makes testing the full transition table easy. For large commands or complex state machines, domain objects or the State pattern can be used. Pick the abstraction level matching transition count and extensibility needs.

### 14.1. Exhaustive checking

When adding a new command to the union, the compiler can help find unhandled places using `never`:

~~~typescript
function assertNever(value: never): never {
  throw new Error("Unhandled value: " + String(value));
}
~~~

Place `default: return assertNever(command)` in switches where code structure requires exhaustiveness. Do not use a `default` returning `state` to silently ignore an unsupported command.

### 14.2. Pure transitions do not replace persistence concurrency

Two requests can compute transitions from the same stale state. Repositories still need version checks/atomic updates. Pure functions ensure consistent logic; they do not prevent concurrent overwrites.

## 15. Table-driven tests for state transitions

A state machine should have a clear test table:

| Current state | Command | Expected outcome |
| --- | --- | --- |
| `DRAFT` | `SUBMIT` | `SUBMITTED` |
| `DRAFT` | `COMPLETE` | `INVALID_TRANSITION` |
| `SUBMITTED` | `CONFIRM_PAYMENT` | `PAID` |
| `SUBMITTED` | `COMPLETE` | `INVALID_TRANSITION` |
| `PAID` | `COMPLETE` | `COMPLETED` |
| `COMPLETED` | `COMPLETE` | `INVALID_TRANSITION` |
| `CANCELLED` | `CONFIRM_PAYMENT` | `INVALID_TRANSITION` |

Table-driven test:

~~~typescript
describe("order transition", () => {
  it.each([
    ["DRAFT", "SUBMIT", true],
    ["DRAFT", "COMPLETE", false],
    ["SUBMITTED", "CONFIRM_PAYMENT", true],
    ["SUBMITTED", "COMPLETE", false],
    ["PAID", "COMPLETE", true],
    ["COMPLETED", "COMPLETE", false],
    ["CANCELLED", "CONFIRM_PAYMENT", false]
  ])(
    "%s + %s => allowed=%s",
    (stateKind, commandType, allowed) => {
      const state = stateFixture(stateKind);
      const command = commandFixture(commandType);
      const result = transition(state, command);

      expect(result.ok).toBe(allowed);
    }
  );
});
~~~

`stateFixture` and `commandFixture` are illustrative helpers to implement per actual types; the example focuses on organizing the test table. Do not cast types with `as any` in production tests if doing so bypasses invariants under verification.

### 15.1. Testing state-associated data

Do not assert only `ok === true`. When transitioning to `PAID`, verify `paymentId` and `paidAt` are stored; when transitioning to `COMPLETED`, verify required fields are preserved. When a transition fails, verify the input state was not mutated.

### 15.2. Property-based testing

For state machines with many transitions, you can generate command sequences and assert invariants after each step:

- `COMPLETED` always has `paymentId` and `completedAt`.
- `REFUNDED` always has `refundId` and `refundedAt`.
- No undeclared state ever appears.
- Rejected commands do not alter state.
- Timestamps never violate business ordering if required by contract.

Property-based testing helps when paths are numerous, provided meaningful invariants are written; random generation alone does not guarantee good tests.

## 16. Testing guard clauses and validation boundaries

Tests should cover:

- Input missing fields.
- Wrong types or empty strings.
- Out-of-range values.
- Current state disallowing the command.
- Unauthorized actor.
- Resource not found.
- Version conflict.
- Duplicate idempotency key.
- Dependency unavailable.
- Unknown enum/state version.

Parser test example:

~~~typescript
describe("parseCompleteOrderRequest", () => {
  it("trims a valid order id", () => {
    expect(parseCompleteOrderRequest({
      orderId: " order-1 "
    })).toEqual({
      orderId: "order-1"
    });
  });

  it.each([
    null,
    {},
    { orderId: "" },
    { orderId: "   " },
    { orderId: 42 }
  ])("rejects malformed request", input => {
    expect(() => parseCompleteOrderRequest(input))
      .toThrow("Invalid request");
  });
});
~~~

Parser tests do not replace authorization/domain tests. Each layer must verify the contract it owns.

## 17. Authorization is not a `force` boolean

A weak API:

~~~typescript
completeOrder(orderId, force = false)
~~~

`force` does not tell who can force, why, or which rules are skipped. You can design a dedicated command for overrides:

~~~typescript
type CompleteOrderRequest =
  | Readonly<{
      mode: "STANDARD";
      orderId: string;
      actorId: string;
    }>
  | Readonly<{
      mode: "SUPERVISED_OVERRIDE";
      orderId: string;
      actorId: string;
      approvalId: string;
      reason: string;
    }>;
~~~

The boundary checks that the actor has override permission and the approval is valid. Domain policy decides which invariants an override may bypass; non-negotiable invariants like consistency or auditing must never be bypassed.

### 17.1. Do not trust `actorId` from the request body

In public APIs, actor identity usually comes from an authenticated principal/token, not a client-supplied field. The command includes `actorId` to illustrate application context data; real implementations must read it from a trusted security context.

### 17.2. Auditing overrides

An override may need to record actor, approval, reason, timestamp, and before/after states. Setting `force = true` loses evidence of who authorized it and why.

## 18. Idempotency and retries are part of command contracts

A `completeOrder` request may be resent due to a client timeout. If the first attempt committed yet the response was lost, the second attempt must not duplicate side effects.

The contract must define:

- Who generates the idempotency key and its scope?
- Is the key bound to actor/tenant and command payload?
- Does the same key with the same payload return the previous result or report already processed?
- How is the same key with a different payload rejected?
- How long are keys retained?
- Do external side effects use the same correlation/idempotency reference?

### 18.1. Idempotent results

An API can return `ALREADY_COMPLETED` or replay the prior completion result. Choose semantics based on consumer needs. Do not assume a retry is automatically an error or should re-execute every step.

### 18.2. Do not infer idempotency from a simple state check

Reading `status === COMPLETED` and returning is insufficient if two requests run concurrently or a side effect was not durably recorded. Atomic state transitions, idempotency records, or corresponding workflows/outboxes are required.

## 19. API compatibility when clarifying states

A legacy API may return:

~~~json
{
  "status": "DONE",
  "paid": true,
  "completed": true
}
~~~

The new API may return:

~~~json
{
  "state": {
    "kind": "COMPLETED",
    "paymentId": "pay-123",
    "paidAt": 1730000000,
    "completedAt": 1730000300
  }
}
~~~

This is a contract change. Before changing it:

- Inventory consumers and versions.
- Check whether `DONE` previously included fulfilled/refunded.
- Identify whether booleans could contradict `status`.
- Keep compatibility adapters if legacy consumers remain supported.
- Version responses/events if needed.
- Check logs, analytics, replays, and historical data.

### 19.1. Do not rename statuses without understanding old meanings

A `DONE` enum may have been used for completed, cancelled, or archived. Renaming to `COMPLETED` is only valid if semantics match. Use migrations/decoders for old records; never map every unknown value to a default state.

### 19.2. State snapshots and event history

If the system uses event sourcing, transitions emit versioned events and history. If only snapshots are persisted, you still need schema evolution and valid state guarantees for old records. Event sourcing is not required just to model a state machine; choose persistence based on audit/replay needs.

## 20. Measuring API and state model clarity

| Signal | What it may indicate | Limitation |
| --- | --- | --- |
| Number of boolean flags in commands | Multiple hidden modes | Some booleans are genuinely simple |
| Number of state-dependent optional fields | Possible invalid combinations | Optional fields can be valid per business rules |
| Places checking the same transition | Rules may be duplicated | Some boundaries need defense-in-depth checks |
| Arbitrary string statuses | Undisciplined state model | External providers may have open code sets |
| Untested transitions | Unverified risk | Coverage does not measure assertion quality |
| Production invalid-transition errors | Contract/caller misuse | Could be expected client behavior |
| Version conflict rate | Concurrency contention | May reflect natural workload |
| Duplicate command rate | Retries/client behavior | Not every duplicate is a bug |
| Number of branches | Control-flow complexity | Does not measure semantics or ownership |
| Test change coupling | Conditions are scattered | Tests might be locking implementation details |

There is no universal threshold like "more than two booleans is a smell." Inspect actual commands, callers, and state transitions before refactoring.

## 21. Evidence-based refactoring

### Step 1 — Pick a confusing command

For example, `updateOrder(order, action, force, notify)` with many branches and callers passing opaque booleans. Find tickets/bugs/tests showing invalid states or inconsistent behavior.

### Step 2 — List real states and transitions

Gather current states from domain owners and production/test data (with privacy protected). Identify valid transitions, forbidden transitions, and approved exceptions.

### Step 3 — Classify conditions

Separate syntax, domain invariants, authorization, concurrency, provider capabilities, and idempotency. Record the owner of each condition.

### Step 4 — Write characterization tests

Protect current behavior, including errors/results and side effects. If bugs exist, document the intended new behavior; do not disguise bug fixes as behavior-preserving refactoring.

### Step 5 — Design named commands and results

Split actions into dedicated commands or discriminated unions. Name rejection reasons; do not use boolean flags for distinct modes.

### Step 6 — Encapsulate transitions

Place core invariants in aggregates/domain policies or pure transition functions. Consumers call named actions instead of assigning `status` directly.

### Step 7 — Add runtime decoders

Data from HTTP/databases/events must be parsed/validated, handling unknown enums and versions. Do not trust TypeScript casts.

### Step 8 — Protect concurrency and side effects

Add version/atomic updates, idempotency, and outbox/retries where needed. Test two competing commands and timeout/replay cases.

### Step 9 — Migrate callers/APIs

Move consumers incrementally, keeping compatibility adapters/versions for public contracts. Monitor legacy callers and avoid silently changing status meanings.

### Step 10 — Re-measure

Check duplicated conditionals, contradictory states, invalid transitions, and how many callers must know internals. Stop once the contract is clear enough; do not keep adding abstractions merely to eliminate every `if`.

## 22. Relationship to the module's code smells

| Code smell | Related symptom | How to verify |
| --- | --- | --- |
| **Long Method** | One method parses, authorizes, validates state, writes DB, and notifies | Are there multiple abstraction levels and side effects? |
| **Large Class** | One service holds many transitions, flags, policies, and integrations | Do groups of behaviors have distinct reasons to change? |
| **Duplicate Code** | Multiple consumers copy `status === ...` conditions | Is there an authoritative transition/policy? |
| **Feature Envy** | Controller reads many `Order` fields to decide transitions itself | Does the invariant belong on `Order` or application policy? |
| **Shotgun Surgery** | Changing one state forces edits across controllers/workers/reports | Are state semantics duplicated or leaked? |
| **Divergent Change** | One class changes for workflow, authorization, and notifications | Are these axes of change independent? |
| **Repeated Conditionals** | Same guard sequence in multiple places | Should the transition/policy be encapsulated? |
| **Primitive Obsession** | `status`, `action`, `reason` are free-form strings | Is a value object/union appropriate? |
| **Data Class** | Object exposes only setters; consumers manipulate state | Who should own invariants? |

### 22.1. Do not turn every conditional into polymorphism

A `switch` over state can be the clearest representation for a small, self-contained state machine. Strategy/State objects shine when state-specific behavior is complex, evolves independently, or carries its own dependencies. Do not create classes per state if they merely return a constant.

### 22.2. Do not use the State pattern to mask a weak contract

If an API accepts `action: string` and an overly wide state object, adding `CompleteState` and `CancelState` classes while still allowing callers to send bad combinations leaves the boundary unsolved. Clarify input/result contracts and runtime validation first.

## 23. Common mistakes

### Mistake 1 — Checking input only, ignoring state

A valid `orderId` does not mean the order can be completed. Validate domain transitions.

### Mistake 2 — One public setter for all states

Callers can bypass invariants. Expose action-named methods and keep state mutations inside the owner.

### Mistake 3 — Boolean `force` bypassing all rules

`force` can mask authorization, rationale, and auditing. Use an explicit override command with approval, bypassing only allowed conditions.

### Mistake 4 — Overloading `null` with many meanings

`null` could mean unknown, absent, not applicable, unloaded, or error. Choose distinguishing types/results when consumers need different handling.

### Mistake 5 — One status string across multiple state machines

Payment, Order, and Processing have distinct lifecycles. Do not merge them into one enum merely because they share words like `PENDING`/`DONE`.

### Mistake 6 — Casting JSON to a type and assuming it is validated

TypeScript performs no runtime checks. Use decoders/schema validators at boundaries.

### Mistake 7 — Guard clauses returning defaults that mask errors

Returning `0` for missing data can be mistaken for free. Distinguish invalid input, ineligible, and zero value.

### Mistake 8 — Checking state then writing without race handling

Two requests can pass the guard simultaneously. Use atomic updates/versions/transactions.

### Mistake 9 — Throwing exceptions for every rejection outcome

Invalid transitions can be expected outcomes. Distinguish business rejections, technical failures, and bugs.

### Mistake 10 — Mixing authorization into domain state

Whether an actor has permission is security context; state transitions are domain invariants. Coordinate at the application boundary while keeping responsibilities clear.

### Mistake 11 — Putting all conditions in controllers

Controllers become Long Methods and endpoints duplicate logic. Parsers/authorization/application/domain each guard their own contract.

### Mistake 12 — Putting all conditions in entities

An entity knowing HTTP, tenant services, ORMs, or providers becomes a Large Class with inverted dependencies. Keep only domain invariants there.

### Mistake 13 — Skipping idempotency because a status check exists

Race conditions and timeouts can repeat side effects. Use durable mechanisms per command.

### Mistake 14 — Failing to distinguish unknown outcomes from failed

A provider timeout does not prove the command did not succeed. Reconcile using reference/idempotency keys.

### Mistake 15 — Changing API statuses without versioning

Legacy consumers may depend on enums/booleans. Inventory, migrate, and plan compatibility.

### Mistake 16 — Over-engineering state machines

A class with two simple states does not need a state-machine framework. Use a model just sufficient to remove ambiguity and test transitions.

## 24. Practice exercises

### Exercise A — API with three booleans

`updateOrder(id, force, notify, skipValidation)` is called from controllers and batch jobs.

**Hint:** Determine whether each mode is a separate use case. Use named commands, results, and authorization; do not merely reorder booleans into an options object.

### Exercise B — Order in contradictory state

A record has `status = DRAFT`, `paid = true`, and non-null `completedAt`.

**Hint:** Identify the source of truth and how historical records are handled. Decoders should reject/quarantine or migrate per policy; never guess the status.

### Exercise C — Transition copied across four modules

Checkout, worker, admin, and reports each check `status === PAID` before completing.

**Hint:** Find the transition owner. The aggregate/policy exposes the command; consumers use queries/results rather than assigning state themselves.

### Exercise D — Guard returns 0 when cart is `null`

A helper returns 0 discount if `cart` is `null` and the UI displays "0 VND discount applied."

**Hint:** A `null` cart and a valid 0 discount mean different things. Return a result with a reason or reject the input per contract.

### Exercise E — Force completion

Admins can force-complete an unpaid order via a boolean.

**Hint:** Determine whether a real business override exists, who has permission, what approval/audit is needed, and which invariants cannot be bypassed. Create a dedicated command if permitted.

### Exercise F — Two concurrent requests

Two requests simultaneously complete an order in `PAID`; both load the same version and emit events.

**Hint:** Domain guards are insufficient. Use optimistic locking/atomic transitions, idempotency keys, and an outbox to prevent duplicate side effects.

### Exercise G — Payment timeout

A capture request times out, yet the provider captured the funds.

**Hint:** Processing outcome is unknown; do not immediately set `FAILED`. Query the provider by reference, reconcile, and represent state explicitly.

### Exercise H — Shared status

Payment, Order, and Notification share a `COMPLETED` enum.

**Hint:** Sharing a name does not mean sharing a lifecycle. Separate state by context and map explicitly when an aggregate display is needed.

### Exercise I — State union and JSON

The database stores state as JSON, and code casts directly to `OrderState`.

**Hint:** Type assertions do not validate at runtime. Write a decoder checking schema version, unknown kinds, and required fields.

### Exercise J — `null` meaning unloaded vs. non-existent

`getOrder()` returns `null` for both not yet loaded and not found.

**Hint:** Separate UI/client loading states from query outcomes. Use Promises/results or distinct types so meanings are not conflated.

### Exercise K — State pattern for two states

An object has only `ACTIVE`/`INACTIVE` with no state-specific behavior.

**Hint:** A simple enum/union suffices. Do not create a class hierarchy just to eliminate a small switch.

### Exercise L — Partial refunds

Orders can be partially refunded multiple times, yet the model only has a `REFUNDED` boolean.

**Hint:** A boolean cannot represent remaining amounts, multiple refunds, or pending states. Model refund transactions/aggregates and total-amount invariants.

### Exercise M — Authorization inside an entity

`Order.complete(actor)` calls an IAM HTTP service inside the domain method.

**Hint:** The domain should not depend on network/security adapters. Application checks authorization via policy, then domain guards the transition; concurrency is still enforced on commit.

### Exercise N — Unknown legacy status

A record has status `ARCHIVED_V1`, unknown to the new union.

**Hint:** Decoders need explicit versioning/compatibility policies. Do not fall back to `DRAFT` or `COMPLETED`; quarantine, migrate, or support legacy states as required.

## 25. API and state design checklist

- [ ] Requests are parsed/validated at runtime boundaries.
- [ ] Syntactic validation is separated from domain invariants.
- [ ] Authorization is checked using trusted identity and appropriate scope.
- [ ] Transitions are named with clear preconditions/postconditions.
- [ ] The state model forbids contradictory field combinations.
- [ ] TypeScript unions are not mistaken for runtime validation.
- [ ] Callers cannot overwrite internal state through public setters.
- [ ] Boolean flags do not hide multiple use cases or override permissions.
- [ ] Errors/results distinguish expected rejections from technical failures.
- [ ] Versioning/concurrency is protected at write time.
- [ ] Idempotency/retries are designed for side effects and timeouts.
- [ ] Unknown providers/states/versions have explicit handling without unsafe fallbacks.
- [ ] Every valid and rejected transition is tested.
- [ ] Parsers, authorization, concurrency, and duplicate commands are tested at appropriate boundaries.
- [ ] State machines do not mix business state with processing/provider state.
- [ ] API compatibility and historical data are reviewed before changing enums/schemas.
- [ ] Duplicated conditionals are centralized in the proper owner without creating an `AllConditionsService`.
- [ ] Refactoring is verified with callers, tests, tickets, and change metrics.
- [ ] No state framework or class hierarchy is introduced that is more complex than the problem.

## 26. Conclusion

**Encapsulating validity conditions and clarifying allowed states enables an API to express which actions can occur, under what circumstances, and with what outcomes.** Syntactic validation, domain invariants, authorization, concurrency, and idempotency are distinct responsibilities; placing them at the right boundaries reduces duplicated conditionals, ambiguous booleans, and inconsistent states.

Start from the state machine and command contracts, use guard clauses to clarify paths, discriminated unions to eliminate invalid data combinations, and protect transitions with domain methods and atomic persistence. Test happy paths, rejections, dependency failures, retries, and race conditions. Good refactoring does not delete every `if`; it ensures **conditions have clear owners, states carry real meaning, and consumers cannot accidentally request an invalid action**.
