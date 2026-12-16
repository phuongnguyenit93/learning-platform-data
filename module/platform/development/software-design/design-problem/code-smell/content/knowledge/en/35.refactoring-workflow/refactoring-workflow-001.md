# Identifying Observable Behavior and Contracts to Preserve

A team is preparing to refactor an order placement flow. The `placeOrder` function is nearly 300 lines long and handles cart validation, fee calculation, inventory reservation, payment gateway calls, order persistence, and event emission all in one place. The team wants to split the function into smaller steps so it is easier to test. One engineer suggests writing tests to "lock down all current outputs." Another points out that the system currently sends duplicate emails during certain retries, so not everything that currently happens should be treated as something to preserve.

Both touch on an important issue: **refactoring must preserve approved contracts, but it should not accidentally freeze every implementation detail or buggy behavior**. Before changing structure, the team needs to determine where the system is observed from, what users/consumers can rely on, which invariants must hold, and which parts are merely internal details.

**Observable behavior** is what can be seen when running the system: responses, persisted data, errors, events, side effects, state, and interaction order. **Contract to preserve** is the subset of behavior that the system has committed to providing to callers, users, historical data, or integrated systems. The two concepts are related but not identical. A behavior can be observable without ever having been committed to; a contract may be documented while the current implementation violates it.

This lesson belongs to the **Refactoring Workflow** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, spot responsibility and maintainability risks, verify with context, tests, and metrics, and then choose an appropriate refactoring. This lesson focuses on **how to identify observable behavior and contracts to preserve before refactoring**, so structural changes are well-grounded and do not break behavior that consumers rely on.

## Learning Objectives

After this lesson, you can:

1. Distinguish between implementation details, observable behavior, and approved contracts.
2. Identify the boundaries, actors, consumers, and observation paths of a use case.
3. Build an inventory of inputs, outputs, errors, state transitions, side effects, timing, and compatibility.
4. Distinguish committed behavior from accidental behavior or known defects.
5. Turn contracts into characterization, contract, integration, and regression tests.
6. Use decision tables, sequence diagrams, and invariants to describe behavior before extracting methods, classes, or modules.
7. Establish a baseline and compare before/after refactoring without locking down internal details.
8. Explicitly document what must be preserved, what is allowed to change, and what needs owner confirmation.

## 1. Three Layers to Distinguish Before Changing Code

### 1.1. Implementation detail

An **implementation detail** is how the system performs a behavior internally, rather than a commitment to consumers. Examples:

- Names of private methods or variables.
- Which helper a class calls first, as long as the external contract does not change.
- Using a loop versus `map/reduce`.
- Splitting one class into three classes or moving a function to another module.
- Using an internal cache if the cache does not alter semantics.
- Folder or file organization that is not exposed as a public API.

Do not write tests that force these details to remain unchanged if they are not part of the contract. If a test verifies a specific private method or the call order of internal helpers, it can block refactoring without protecting users.

### 1.2. Observable behavior

**Observable behavior** is what an observer can perceive from outside a chosen boundary:

- Return values, response bodies, status codes, and headers.
- Data created, updated, or deleted.
- Events/messages emitted and their payloads.
- Emails, notifications, payments, or requests sent to external systems.
- State before and after an operation.
- Errors, retries, timeouts, and idempotency.
- Ordering, pagination, precision, timezone, or formatting.
- Effective time if timing is part of the contract.

The boundary must be stated explicitly. For a unit test, the observer may be the caller of a class. For an API contract, the observer is the HTTP consumer. For an integration test, the observer may be the database or message broker. Something that is internal at one boundary can be observable at another boundary.

### 1.3. Approved contract

An **approved contract** is behavior that the system is responsible for providing or maintaining within a defined scope. A contract may be expressed in:

- Approved requirements and acceptance criteria.
- API schemas, SDKs, event schemas, and integration documentation.
- Domain invariants, policies, or domain owner decisions.
- Historical data and migration commitments.
- SLAs/SLOs, retry, ordering, or idempotency semantics.
- Compatibility windows and versioning policies.

A contract may be written down in documentation or exist implicitly through active consumers. If a consumer depends on undocumented behavior, investigate the level of commitment before changing it.

### 1.4. Comparison table

| Layer | Question | Example | Must preserve during refactoring? |
| --- | --- | --- | --- |
| Implementation detail | How does the code work internally? | Private helper names, number of internal classes | Usually no, unless there is an explicit internal contract |
| Observable behavior | What does an observer see? | Response, DB state, events, errors | Must be recorded and evaluated |
| Approved contract | What has been committed to? | Idempotency, response schema, order state | Yes, within the defined scope/version |
| Accidental behavior | What happens unintentionally? | Sending duplicate emails on retry | Do not preserve automatically; requires a decision |
| Confirmed defect | What behavior violates the contract? | Allowing double payment | Fix via an intentional behavior change |

**You cannot infer a contract solely from the implementation.** Nor can you conclude something is an implementation detail just by marking code as private; consumers might still access it via reflection, plugins, or internal imports.

## 2. Start from the Use Case and Boundary

Before reading line by line, identify the **use case** being refactored and its boundary.

Example use case: **Place an order with a confirmed price quote**.

Actors/consumers may include:

- Web/mobile client calling the order placement API.
- Order application service orchestrating the use case.
- Inventory module reserving or releasing stock.
- Payment provider capturing funds.
- Database persisting the order and snapshot.
- Message consumer receiving `OrderPlaced`.
- Notification service sending confirmation.
- Finance/Analytics reading order data.

### 2.1. Drawing observation boundaries

~~~mermaid
flowchart LR
  CLIENT["Web / Mobile"] --> API["Order API"]
  API --> APP["PlaceOrder use case"]
  APP --> INV["Inventory"]
  APP --> PAY["Payment provider"]
  APP --> DB["Order database"]
  DB --> OUTBOX["Outbox event"]
  OUTBOX --> BUS["Message broker"]
  BUS --> NOTIFY["Notification"]
  BUS --> ANALYTICS["Analytics"]
~~~

This diagram helps ask behavioral questions at each boundary:

- What response does the client receive when placement succeeds or fails?
- How long does Inventory hold stock and when is it released?
- Can Payment be called again?
- At what point in time does the database persist the price?
- Is the event emitted before or after the order commits?
- Does a notification failure cause the order to fail?
- Can Analytics receive duplicate or out-of-order events?

Not every detail has to be inside the refactoring scope. Mark which boundaries are in scope and which ones only need protection via contract tests.

### 2.2. Identifying observers for each contract

| Boundary | Observer | Behavior to record |
| --- | --- | --- |
| HTTP API | Client/SDK | Status, schema, error code, idempotency |
| Application use case | Internal caller | Result, domain error, state transition |
| Inventory port | Inventory adapter/module | Reserve/release semantics |
| Payment port | Provider/adapter | Amount, currency, idempotency key, result |
| Persistence | Repository/DB consumer | Order state, snapshot, uniqueness |
| Event contract | Broker consumer | Event name, version, payload, delivery semantics |
| Notification | Customer/notification consumer | Whether sent, when sent, duplicate policy |

One test may exercise multiple boundaries, but you should know which contract it is protecting.

## 3. Observable Behavior Inventory

A good inventory does not only list the happy path. Examine the use case across these dimensions:

1. **Input**: required fields, optional fields, defaults, normalization, and validation.
2. **Output**: data types, schema, status, ordering, precision, and empty states.
3. **Errors**: error types, codes, mapping, and retryability.
4. **State transition**: before/after states, invariants, and invalid transitions.
5. **Side effects**: DB, payment, email, events, audit, cache, and external calls.
6. **Time**: timeouts, deadlines, effective dates, timezones, and expiry.
7. **Concurrency**: duplicate requests, race conditions, locking, and optimistic conflicts.
8. **Security**: actors, permissions, tenant boundaries, and data exposure.
9. **Compatibility**: API versions, event versions, historical records, and legacy consumers.
10. **Observability**: logs, traces, metrics, and correlation/idempotency identifiers.

### 3.1. Inventory template

| Dimension | Question to answer | Example |
| --- | --- | --- |
| Input | Which fields are required? | `customerId`, `quoteId`, `idempotencyKey` |
| Validation | What is returned on invalid input? | `INVALID_QUOTE`, HTTP 422 |
| Output | What is returned on success? | `orderId`, `status`, `total` |
| Error | How is provider decline mapped? | `PAYMENT_DECLINED` |
| State | What state transition does the order make? | `PENDING_PAYMENT` → `CONFIRMED` |
| Side effect | Which external systems are called? | Reserve stock, capture payment |
| Time | When does a quote expire? | According to quote's `expiresAt` |
| Concurrency | What happens on retry with the same key? | Return the recorded result |
| Security | Who is allowed to place an order? | Valid account/tenant owner |
| Compatibility | Are old events still supported? | `OrderPlaced.v1` within support window |

If the answer is not yet known, record `UNKNOWN` or `NEEDS OWNER DECISION`. Do not fill in an assumption as a contract.

## 4. Running Example: Current Order Placement Flow

Suppose the legacy code has a service orchestrating multiple responsibilities:

~~~typescript
type PlaceOrderInput = Readonly<{
  customerId: string;
  quoteId: string;
  idempotencyKey: string;
}>;

type OrderStatus =
  | "PENDING_PAYMENT"
  | "CONFIRMED"
  | "PAYMENT_FAILED";

type PlaceOrderResult =
  | Readonly<{ kind: "CREATED"; orderId: string; status: OrderStatus }>
  | Readonly<{ kind: "EXISTING"; orderId: string; status: OrderStatus }>;

interface QuoteReader {
  findValid(quoteId: string, customerId: string): Promise<Quote | null>;
}

interface Inventory {
  reserve(orderId: string, items: readonly QuoteItem[]): Promise<boolean>;
  release(orderId: string): Promise<void>;
}

interface Payment {
  capture(input: {
    orderId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<{ kind: "CAPTURED" } | { kind: "DECLINED" }>;
}

interface OrderStore {
  findByIdempotencyKey(key: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

interface EventOutbox {
  append(event: OrderPlacedEvent): Promise<void>;
}
~~~

These types only describe an illustrative contract. A real domain may require a currency value object, separate payment authorization/capture, reservation expiry, partial fulfillment, or multiple order types.

### 4.1. Behavior to identify before refactoring

Suppose the team identifies the following current behaviors:

- The quote must belong to the calling customer and must not be expired.
- Price and currency are taken from the confirmed quote.
- One idempotency key must not create two orders or charge twice.
- Stock must be reserved before capturing payment.
- If payment is declined, the reservation is released.
- An order enters `CONFIRMED` status only when payment succeeds.
- `OrderPlaced` is written in the same transaction as the order state so it can be reliably published.
- Notifications are processed asynchronously; email failures do not roll back a confirmed order.

These are **illustrative contract assumptions for this lesson**. A real project must confirm with owners—especially the reserve/payment order, payment provider semantics, and state on ambiguous timeouts.

### 4.2. Sequence diagram of the behavior

~~~mermaid
sequenceDiagram
  participant C as Client
  participant O as Order Use Case
  participant I as Inventory
  participant P as Payment
  participant D as Database
  participant B as Outbox Worker
  participant M as Message Consumers
  C->>O: PlaceOrder(input, idempotencyKey)
  O->>D: Find existing by key
  alt Existing order
    D-->>O: Existing order
    O-->>C: Existing result
  else New order
    O->>I: Reserve items
    I-->>O: Reserved
    O->>P: Capture(amount, currency, key)
    alt Payment declined
      P-->>O: Declined
      O->>I: Release reservation
      O-->>C: PAYMENT_DECLINED
    else Payment captured
      P-->>O: Captured
      O->>D: Save confirmed order + outbox event
      D-->>O: Commit
      O-->>C: CREATED / CONFIRMED
      B->>D: Read pending outbox
      B->>M: Publish OrderPlaced
    end
  end
~~~

This diagram is a **behavioral model to be confirmed**, not a default recommendation for every payment flow. A payment provider may have pending/unknown states; reserve and capture may require a saga or reconciliation. Use the sequence diagram to uncover questions, then confirm the actual semantics.

## 5. Distinguishing Contract from Implementation Order

A very common source of confusion: **the call order of private helpers** is not necessarily a contract, whereas the order of side effects can be a contract.

Examples:

- `validateQuote()` running before `calculateTotal()` may be an implementation detail if outputs/errors are identical and there are no side effects.
- Reserving inventory before capturing payment may be a business invariant if the system must not charge for stock it cannot hold.
- Writing the order and the outbox event in the same transaction may be a reliability contract.
- Calling `mapOrder()` before `buildResponse()` is usually an internal detail.

Ask:

1. Can consumers observe this order?
2. If the order changes, can state or side effects differ?
3. Does any invariant or policy require that order?
4. When a failure occurs between two steps, what partial state exists in the system?
5. Are any tests or monitoring relying on this behavior?

Do not test everything in its current execution order. Test **ordering that has business or consistency significance**.

## 6. Identifying Input Contracts

An input contract covers more than a TypeScript interface:

- Required vs. optional fields.
- Nullability and defaults.
- Format, range, units, and precision.
- Normalization (trimming, case folding, canonical form).
- Ownership: is the actor authorized to use the resource?
- Versioning and backward compatibility.
- Validation order if the first error is visible to consumers.

### 6.1. Valid and invalid inputs

| Input | Valid | Behavior to define |
| --- | --- | --- |
| `customerId` | ID exists and belongs to tenant | What if nonexistent or unauthorized |
| `quoteId` | Quote belongs to customer and is not expired | What if quote is expired or belongs to someone else |
| `idempotencyKey` | Valid format and scope | What if key is reused with a different payload |
| Quote items | Positive quantity, valid item | What if item is discontinued or out of stock |
| Currency | In supported currencies | What if currency is unsupported |
| Amount | Correct unit and range | What if overflow or negative |

### 6.2. Are defaults part of the contract?

An omitted field may:

- Receive a published default.
- Be treated as `null`.
- Be rejected by validation.
- Be inferred from actor/context.

Do not change a default merely because another option looks "cleaner." If older clients omit the field and rely on the default, changing it can break compatibility.

### 6.3. Units and semantics

`amount = 1000` could mean VND, minor units of another currency, or an internal unit. The contract must specify:

- Currency.
- Major/minor unit.
- Precision.
- Rounding.
- Sign convention for refunds/credits.

Refactoring should not switch `number` to a decimal or value object in a way that changes serialization without tests and a compatibility plan.

## 7. Identifying Output Contracts

An output contract may include:

- Result kind and schema.
- Status code, headers, and body.
- Ordering, pagination, and empty results.
- Null, omitted, or defaulted fields.
- Precision, timezone, and formatting.
- Correlation ID or resource location.

### 7.1. Success and failure outputs

| Scenario | Illustrative output | Contract to confirm |
| --- | --- | --- |
| New order succeeds | `CREATED`, `orderId`, `CONFIRMED` | Are ID and state stable? |
| Duplicate request with same key | `EXISTING`, same `orderId` | Is the previous response returned? |
| Invalid quote | `INVALID_QUOTE` | HTTP status and error schema |
| Payment declined | `PAYMENT_DECLINED` | Is the reservation released? |
| Payment timeout | `PAYMENT_UNKNOWN` or pending state | Can capture be retried? |
| Insufficient inventory | `OUT_OF_STOCK` | Have any payment side effects occurred? |

Do not conflate timeout with decline if the provider may have captured the payment while the response was lost. A transport error does not mean payment failed.

### 7.2. Error message or error code?

Display messages may be localized or changed. Consumers should rely on published error codes/schemas if that is the contract. However, if a legacy API committed to specific messages or an SDK parses messages, evaluate compatibility before changing them.

## 8. Identifying State Transitions and Invariants

A state contract answers:

- Which states exist?
- Which transitions are valid?
- Who is authorized to perform each transition?
- When an error happens mid-workflow, what state is persisted?
- Is a state terminal or retryable?

### 8.1. Illustrative state machine

~~~mermaid
stateDiagram-v2
  [*] --> PENDING_PAYMENT
  PENDING_PAYMENT --> CONFIRMED: payment captured
  PENDING_PAYMENT --> PAYMENT_FAILED: payment declined
  PENDING_PAYMENT --> PAYMENT_UNKNOWN: provider timeout
  PAYMENT_UNKNOWN --> CONFIRMED: reconciliation confirms capture
  PAYMENT_UNKNOWN --> PAYMENT_FAILED: reconciliation confirms decline
  PAYMENT_FAILED --> [*]
  CONFIRMED --> [*]
~~~

This state machine explicitly includes `PAYMENT_UNKNOWN` so timeouts are not treated as failures. Real systems may use `PENDING`, `AUTHORIZED`, `CAPTURED`, `CANCELLED`, or separate states for reservation. Confirm transitions and terminal states with the domain owner.

### 8.2. Invariants to state explicitly

Examples:

- One idempotency key within a customer/order scope does not create two orders.
- No order is `CONFIRMED` unless payment has been confirmed captured.
- No second payment capture occurs for the same order/key.
- Reservation is released if payment is confirmed declined.
- The order snapshot preserves the confirmed price/currency/discount.
- The `OrderPlaced` event only represents an order that has reached the contract-specified state.

Invariants are usually more important than class structure. Refactoring may change many classes, but must never invalidate invariants.

## 9. Identifying Side Effects and Failure Boundaries

Side effects are where the system mutates the outside world or durable state:

- Database writes.
- Payment authorization/capture/refund.
- Inventory reserve/release.
- Event publishing.
- Email/SMS/push notifications.
- Audit logs or external API calls.

For each side effect, record:

| Attribute | Question |
| --- | --- |
| Trigger | What condition triggers it? |
| Order | Does the side effect occur before or after which step? |
| Atomicity | Is it in the same transaction as other state? |
| Retry | Can it be re-executed? |
| Idempotency | Are duplicate requests/events safe? |
| Compensation | If a later step fails, is there a compensating action? |
| Visibility | Who sees the result and when? |

### 9.1. Transactions do not cover external side effects

A database transaction cannot automatically roll back a payment capture already confirmed by a provider. If payment succeeds but the DB save fails, the system needs reconciliation/compensation. If sending an email fails after the order commits, do not pretend the order was never created.

Before refactoring, document failure windows and current behavior. This is often where a Long Method is hiding a complex workflow or a class holds too many responsibilities.

### 9.2. Outbox is an operational contract once chosen

If orders and events are saved in the same transaction via an outbox, the contract should describe:

- Is the event published at least once or with another guarantee?
- Must consumers be idempotent?
- Is event ordering per order/customer guaranteed?
- Can events be re-sent after a restart?
- How long are payload/schema versions supported?

Do not claim "exactly once" if the infrastructure only guarantees at-least-once delivery and consumers must deduplicate.

## 10. Time, Concurrency, and Idempotency

A behavior may work for a single request yet fail under retries or concurrent requests.

### 10.1. Idempotency contract

If the same idempotency key is re-sent:

- Same payload: does it return the same order/result?
- Different payload: does it return a conflict or treat it as a new request?
- Is the key scoped by customer, tenant, or endpoint?
- How long is the key retained?
- If the first request is still pending, what response does the second request get?

### 10.2. Concurrency contract

Two concurrent requests buying the last item may result in:

- Only one request successfully reserving stock.
- Both requests entering pending and one being reconciled.
- One request succeeding and the other receiving out-of-stock/conflict.

Identify the designed behavior rather than inferring it from a single sequential test run.

### 10.3. Time contract

If a quote expires:

- Is it checked against server time or client time?
- Which clock source is trusted?
- Is expiry inclusive or exclusive?
- Which timezone applies?
- Is there a grace period?

In tests, inject a `Clock` or fixed timestamp instead of relying on an uncontrolled wall clock. Refactoring must not accidentally change date/time semantics by moving a helper to another module.

## 11. Security and Tenant Boundaries Are Also Contracts

Behavior to preserve includes permissions and data boundaries:

- Which actors are allowed to invoke the use case?
- Which tenants can a customer place orders for?
- Can a guessable ID expose another tenant's resource?
- Which side effects require authorization checks beforehand?
- How do audit records store actor and reason?
- Do error responses leak sensitive information?

A refactor that moves validation to a controller or a new helper can accidentally bypass authorization for another caller. Tests must cover **allowed and denied paths**, tenant isolation, and ensuring no side effects occur when denied.

## 12. Gathering Evidence Before Writing Characterization Tests

Do not start by writing assertions for everything the code currently does. Gather evidence first:

1. Read relevant requirements and acceptance criteria.
2. Inspect API/event schemas and consumer documentation.
3. Search for callers across the repository.
4. Check SDKs, plugins, or external consumers if any exist.
5. Read the domain model, state transitions, and policies.
6. Review existing tests and separate contract tests from implementation tests.
7. Check logs, traces, and incidents to understand production behavior.
8. Inspect PR/commit history for intentional changes.
9. Ask owners when semantics are unclear.
10. Document the protected scope and version.

### 12.1. Evidence matrix

| Behavior | Source of truth | Observed evidence | Owner | Confidence |
| --- | --- | --- | --- | --- |
| Idempotency | API contract | Duplicate request trace | Order API | High |
| Payment timeout | Payment provider contract | Incident/reconciliation log | Payments | Medium |
| Order event schema | Event schema v2 | Consumer contract tests | Order/Analytics | High |
| Notification retry | Notification policy | Worker logs | Notification | Medium |
| Quote expiry | Domain requirement | Unit tests and DB fields | Pricing | Low until confirmed |

This example uses hypothetical data. Confidence must be based on real project evidence; do not use the table to assign High without a backing source.

### 12.2. Distinguishing "long-used" from "committed"

A behavior may have existed for years because:

- Consumers came to rely on it and it became an implicit contract.
- Nobody ever noticed the behavior was wrong.
- Legacy data forces the system to keep reading the old format.
- A bug was never triggered by a particular input.
- A temporary workaround was created and never removed.

Code age is a **signal of change risk**, not proof of correctness or incorrectness.

## 13. Turning Contracts into Tests

Each test should have a clear purpose:

- **Characterization test**: records currently running behavior.
- **Contract test**: verifies committed behavior.
- **Regression test**: guards a fixed defect or an invariant.
- **Integration test**: checks multiple boundaries working together.
- **Compatibility test**: verifies older consumers/versions still work.
- **Concurrency test**: tests races, duplicates, and ordering.

A test can serve as both a regression test and a contract test once a defect is confirmed and expected behavior is approved. Clearly state its intent to avoid accidentally turning the status quo into a contract.

### 13.1. Characterization test for duplicate requests

~~~typescript
it("captures current duplicate-key response", async () => {
  const first = await placeOrder({
    customerId: "customer-1",
    quoteId: "quote-1",
    idempotencyKey: "request-123"
  });
  const second = await placeOrder({
    customerId: "customer-1",
    quoteId: "quote-1",
    idempotencyKey: "request-123"
  });

  expect(second.orderId).toBe(first.orderId);
});
~~~

This test records that the same key returns the same order ID. Before promoting it to a contract test, confirm key scope, payload matching, and behavior when the first request has not yet completed.

### 13.2. Contract test for idempotency

~~~typescript
it("does not create a second order for the same key and payload", async () => {
  const input = {
    customerId: "customer-1",
    quoteId: "quote-1",
    idempotencyKey: "request-123"
  };

  const first = await placeOrder(input);
  const second = await placeOrder(input);

  expect(second.orderId).toBe(first.orderId);
  expect(orderStore.countByKey("request-123")).toBe(1);
  expect(payment.capture).toHaveBeenCalledTimes(1);
});
~~~

This is an example contract test after the owner confirms semantics. In real tests, `orderStore` and `payment` should be observable test doubles or adapter fixtures; use integration tests when verifying a real database.

### 13.3. Contract test for different payload with the same key

~~~typescript
it("rejects reuse of an idempotency key with a different payload", async () => {
  await placeOrder({
    customerId: "customer-1",
    quoteId: "quote-1",
    idempotencyKey: "request-123"
  });

  await expect(placeOrder({
    customerId: "customer-1",
    quoteId: "quote-2",
    idempotencyKey: "request-123"
  })).rejects.toMatchObject({
    code: "IDEMPOTENCY_KEY_REUSED"
  });
});
~~~

Only expect this error if specified by the API/domain contract. If current behavior returns the old result for any payload, record it and request a decision before changing it.

### 13.4. Side-effect test when payment is declined

~~~typescript
it("releases inventory when payment is declined", async () => {
  payment.capture.mockResolvedValue({ kind: "DECLINED" });

  await expect(placeOrder(validInput)).rejects.toMatchObject({
    code: "PAYMENT_DECLINED"
  });

  expect(inventory.reserve).toHaveBeenCalledOnce();
  expect(inventory.release).toHaveBeenCalledOnce();
  expect(orderStore.saveConfirmed).not.toHaveBeenCalled();
});
~~~

This test protects side effects and state. If the implementation persists a `PAYMENT_FAILED` state, the expected result must reflect that contract rather than assuming no record is saved.

## 14. Using Decision Tables for Multi-Condition Behavior

Decision tables make combinations of inputs/states and the outcomes to protect clearly visible.

| Valid quote | Inventory | Payment | New request or retry | Expected outcome |
| --- | --- | --- | --- | --- |
| No | — | — | New | `INVALID_QUOTE`, no reserve/payment |
| Yes | Insufficient | — | New | `OUT_OF_STOCK`, no capture |
| Yes | Available | Declined | New | Release reservation, do not confirm |
| Yes | Available | Captured | New | Confirm order, record event |
| Yes | Available | Captured | Same key, same payload | Return same order, do not re-capture |
| Yes | Available | Unknown/timeout | New | Pending/reconciliation per policy |
| Yes | Available | Captured | Same key, different payload | Conflict if specified by contract |

The `—` dashes indicate that the step is not executed in that scenario. A decision table is a tool to clarify the contract; it does not replace confirmation with the domain owner.

### 14.1. From decision table to test cases

You do not need one giant test for the entire table. You can split by invariant:

- Invalid quote causes no side effects.
- Out-of-stock does not capture payment.
- Payment declined releases reservation.
- Payment captured creates confirmed order and event.
- Retry does not create duplicates.
- Timeout is not treated as decline if the provider has not determined the outcome.
- Invalid tenant/actor cannot reserve or charge.

## 15. Golden Master and Differential Testing

### 15.1. Golden master

Golden-master tests save baseline outputs and compare them against new outputs. Useful when:

- Outputs are large, complex, or hard to describe with small assertions.
- Dealing with legacy serializers or report generators.
- Comparing many cases before and after refactoring.

However, a golden master can freeze:

- Unstable timestamps.
- Random IDs.
- Internal non-contract fields.
- Uncommitted ordering.
- Known bugs.

Before accepting a snapshot, classify which fields belong to the contract and which fields need normalization or removal.

### 15.2. Differential testing

Run the old and new implementations on the same inputs and compare observable behavior:

~~~typescript
for (const scenario of orderScenarios) {
  const oldResult = await legacyPlaceOrder(scenario.input, oldHarness);
  const newResult = await refactoredPlaceOrder(scenario.input, newHarness);

  expect(projectObservableBehavior(newResult)).toEqual(
    projectObservableBehavior(oldResult)
  );
}
~~~

`projectObservableBehavior` should select responses, persisted state, and events that belong to the contract. Do not compare private call order or internal class names. Differential testing demonstrates equivalence between two versions on the executed scenarios; **if the old behavior is a bug, both versions can fail together and still pass the comparison**.

### 15.3. When not to use a golden master as the oracle

Do not treat old output as expected truth when:

- The old output is confirmed to violate the contract.
- Old data is erroneous or corrupted.
- Output contains unnormalized nondeterminism.
- Old behavior depends on an undefined race condition.
- Consumers have no right to rely on that internal field.

In these cases, use the approved contract as the oracle and document the old behavior separately in a reproduction or decision record.

## 16. Identifying What Is Allowed to Change

Refactoring does not mean every observable detail is strictly immutable. Some changes are allowed if they do not violate contracts or if approved:

- Internal logs and trace span names.
- Private class/method names.
- Call counts of pure helpers.
- Folder/module structure.
- Internal caching strategy if freshness semantics remain unchanged.
- Non-observable internal processing order.
- Execution time if still within SLA/SLO and timeout semantics are unchanged.

Some changes require an explicit decision:

- Response schema, status codes, or error codes.
- Event names, versions, or payloads.
- Ordering, pagination, and rounding.
- Retry, idempotency, and side-effect timing.
- Authorization and tenant isolation.
- Default values and normalization.
- Historical data and migrations.

### 16.1. Contract boundary matrix

| Component | Preserve during refactoring | Can change with explicit decision |
| --- | --- | --- |
| HTTP API | Published status/schema/error semantics | New version or migration |
| Domain | Invariants and state transitions | New policy approved by owner |
| Database | Committed data and field meaning | Controlled migration |
| Event | Schema/version/delivery contract | New event version |
| Payment | Amount, currency, idempotency, and reconciliation | Tested provider migration |
| Notification | Trigger/recipient/duplicate policy | Template/content if non-breaking |
| Internal code | No need to keep class/method layout | Free to split/rename within boundary |

## 17. Pre-Refactoring Execution Workflow

### Step 1 — Choose a small scope

Pick one use case, one module, or one describable flow. Avoid refactoring the entire system before having a behavior map.

### Step 2 — Identify boundaries and consumers

Record relevant actors, APIs, internal modules, databases, event consumers, and external providers.

### Step 3 — Read code and call sites

Find entrypoints, callers, dependencies, error mappings, and side effects. Do not infer behavior from method names.

### Step 4 — Build the observable behavior inventory

Record inputs, outputs, errors, state, side effects, time, concurrency, security, and compatibility.

### Step 5 — Find the source of truth

Cross-check requirements, API/event contracts, domain policies, production evidence, tests, and owners.

### Step 6 — Classify

Tag items as:

- **MUST PRESERVE**: confirmed contract/invariant.
- **OBSERVED, NOT YET CONTRACT**: visible behavior with unclear commitment.
- **KNOWN DEFECT**: confirmed incorrect behavior.
- **OUT OF SCOPE**: outside this refactoring.
- **ALLOWED TO CHANGE**: implementation detail or approved change.

### Step 7 — Write baseline tests

Select tests by boundary. Do not write tests for every private call. Test observable behavior and invariants.

### Step 8 — Record open questions

Assign owners and deadlines to semantic questions. Do not silently turn assumptions into contracts.

### Step 9 — Refactor in small steps

After each step, run relevant tests and compare behavior. If behavior changes unexpectedly, stop and investigate.

### Step 10 — Review and update contracts

Reviewers inspect both structural diffs and contract evidence. If a behavior change is approved, update tests, docs, versions, and migration plans.

## 18. Pitfalls When Identifying Behavior and Contracts

### Pitfall A — Preserving everything currently observed

This can freeze bugs, duplicate emails, or incorrect rounding. Classify observed behavior before turning it into permanent assertions.

### Pitfall B — Reading only the implementation

Implementation cannot prove policy on its own. Read requirements, callers, API/event schemas, data, and history.

### Pitfall C — Reading only the documentation

Documentation may be outdated while production behavior differs. Compare expected contracts against actual behavior and record discrepancies.

### Pitfall D — Testing private call order

Tests requiring helper A to be called before helper B can block refactoring even when external behavior is unchanged. Only test order when required by side effects or invariants.

### Pitfall E — Forgetting errors and side effects

Happy-path tests do not protect retries, timeouts, reservation releases, audits, events, or authorization.

### Pitfall F — Treating timeouts as definite failures

External providers may have processed the request while the response was lost. You must define unknown/pending/reconciliation semantics.

### Pitfall G — Forgetting out-of-repository consumers

SDKs, partners, scheduled jobs, and scripts may depend on APIs/events not visible in a single repo search.

### Pitfall H — Snapshotting entire outputs

Golden masters can capture nondeterminism and bugs. Project the observable contract before comparing.

### Pitfall I — Omitting version/effective date

Behavior may be right for v1 and no longer right for v2. Tests and contracts must specify scope/version.

### Pitfall J — Mixing refactoring with behavior changes

When output changes, reviewers cannot tell whether it is a regression or a bugfix. Separate commits/tests/decisions or clearly distinguish each part within the PR.

### Pitfall K — Treating type signatures as complete contracts

TypeScript `number` does not specify currency, range, precision, or rounding. `Promise<void>` does not describe side effects and retries. Supplement semantics with schemas, docs, and tests.

### Pitfall L — Testing only single-threaded execution

Race conditions and duplicate requests do not show up in sequential tests. Add appropriate concurrency or integration tests.

### Pitfall M — Asking owners only after refactoring

If semantics change, late decisions can force large rollbacks. Resolve domain questions before moving related logic.

### Pitfall N — Confusing compatibility with desired behavior

Legacy consumers may require support for a period even when a new contract is better. Versioning and deprecation are part of the workflow, not an afterthought.

## 19. Exercises on Identifying Contracts to Preserve

For each scenario, identify the **boundary, observed behavior, contract to verify, appropriate tests, and what is allowed to change**.

### Scenario A — API returns HTTP 200 on validation failure

Legacy clients read an `errorCode` field in the response body. The team wants to change this to HTTP 422.

**Hint:** Observed behavior is 200 + error body. Check API contracts and SDK usage; if clients rely on the old status, this is a compatibility concern. Preserve it during refactoring; change the status via versioning/migration if approved.

### Scenario B — Duplicate requests create one order

Two requests with the same idempotency key and payload return the same order ID with only one payment capture.

**Hint:** Likely a critical approved contract. Test the result, persisted state, and number of payment captures; also add a case for the same key with a different payload.

### Scenario C — Emails are sometimes sent twice

A worker restarts after sending an email but before marking the event as processed.

**Hint:** Duplication is observed behavior, not necessarily a contract. Check notification delivery policy, incidents, and consumer expectations. If it is a defect, fix idempotency separately; do not lock down duplicates with a golden master.

### Scenario D — Payment timeout

A request to the provider times out, yet the provider dashboard shows the transaction was captured.

**Hint:** Timeout does not equal decline. Define pending/unknown state, reconciliation, and idempotency; test that a second capture is not triggered when the outcome is unknown.

### Scenario E — Optional field defaults to empty string

A client omits `note`; the server saves `""`.

**Hint:** Clarify null/empty/omitted semantics and consumers. If unclear, mark unresolved; do not switch it to `null` during refactoring.

### Scenario F — Event emitted before DB commit

Consumers occasionally receive `OrderPlaced` but query the order and do not see it yet.

**Hint:** Likely a consistency defect. Check the event contract and outbox design; test that events are only published after commit or via an outbox.

### Scenario G — Undocumented sort order

A list API returns items in insertion order with no sort parameter.

**Hint:** Behavior is observed, but the contract is unclear. Check consumers; if ordering is required, explicitly publish it before changing.

### Scenario H — Quote expires right on the boundary

A quote whose `expiresAt` equals the current time is sometimes accepted and sometimes rejected.

**Hint:** Clarify inclusive/exclusive boundary, clock source, and timezone. Use a fixed clock to test before and after expiry.

### Scenario I — Another tenant can read an order

A caller can access an order using a guessable ID without a tenant check.

**Hint:** This is a security defect candidate. Verify the authorization contract, test the denied path, and ensure no side effects or data leaks occur.

### Scenario J — Internal helper is renamed

A private helper is renamed and extracted to another file; responses, state, errors, and side effects remain unchanged.

**Hint:** This is an implementation detail. No need to preserve helper names in tests; verify behavior at the appropriate boundary.

## 20. Behavior Map Template and Final Checklist

### 20.1. Behavior map

~~~text
Use case:
- Name:
- Scope/version:
- Owner:

Boundary and observers:
- Actor/client:
- Internal callers:
- External providers:
- Database:
- Event consumers:

Observable behavior:
- Inputs/defaults/validation:
- Outputs/schema/ordering:
- Errors/status/retry:
- State transitions/invariants:
- Side effects/order:
- Time/expiry/timezone:
- Concurrency/idempotency:
- Security/tenant:
- Compatibility/history:

Contract evidence:
- Requirement/acceptance criteria:
- API/event schema:
- Domain decision:
- Production trace/incident:
- Consumer usage:

Classification:
- MUST PRESERVE:
- OBSERVED, NOT YET CONTRACT:
- KNOWN DEFECT:
- OUT OF SCOPE:
- ALLOWED TO CHANGE:

Tests:
- Characterization:
- Contract:
- Regression:
- Integration:
- Compatibility/concurrency:

Open questions:
- Question:
- Owner:
- Decision date:

Refactor result:
- Behavior comparison:
- Changed contract (if approved):
- Migration/rollback:
~~~

### 20.2. Summary workflow

1. Pick a use case and define its boundary.
2. Identify actors, callers, consumers, and external dependencies.
3. Inventory inputs, outputs, errors, state, side effects, time, concurrency, and security.
4. Cross-check observed behavior against requirements, API/event contracts, and production evidence.
5. Classify what must be preserved, what is unclear, defects, out-of-scope items, and what may change.
6. Write tests at appropriate boundaries without locking down implementation details.
7. Refactor in small steps and compare behavior.
8. Handle behavior changes with separate decisions, tests, versions, and migrations.

### 20.3. Checklist

- [ ] Have I clearly identified the use case and boundary being refactored?
- [ ] Do I know who observes behavior at each boundary?
- [ ] Have inputs, outputs, errors, states, and side effects been inventoried?
- [ ] Have time, concurrency, idempotency, and retries been considered?
- [ ] Are authorization, tenant isolation, and auditing protected?
- [ ] Have I distinguished implementation details from observable behavior?
- [ ] Does observed behavior have concrete evidence sources and versions?
- [ ] Do approved contracts have clear sources/owners?
- [ ] Is unclear behavior marked unresolved rather than guessed?
- [ ] Are known defects separated from behavior to preserve?
- [ ] Do tests verify contracts rather than unnecessary private methods/call orders?
- [ ] Do golden-master/differential tests strip out non-contract details?
- [ ] Do integration tests protect persistence, external calls, and event delivery?
- [ ] Have compatibility and historical data been checked?
- [ ] Can the refactor demonstrate before/after behavioral equivalence within the approved scope?
- [ ] Does any behavior change have its own decision, tests, and migration plan?

**Key takeaway:** Before refactoring, determine **who observes what, at which boundary, and from which source that behavior is committed**. Record outputs, errors, state, side effects, timing, concurrency, and compatibility; then separate contracts from implementation details, accidental behavior, and defects. Tests should guard invariants and what consumers are entitled to rely on, not lock private call orders or legacy minutiae. When behavior is unclear, record questions and keep them outside structural changes until owners decide. This enables refactoring to reshape code organization decisively while faithfully preserving confirmed contracts.
