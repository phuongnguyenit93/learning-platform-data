# Verifying Error Paths, Side Effects, and Test Isolation

An order submission use case often crosses several steps: reserving inventory, requesting payment authorization, saving the order, and notifying other modules. A test checking only "when everything succeeds, return an order ID" is not enough. If the payment gateway declines, does the system release the reserved stock? If the database fails after payment is authorized, does the system compensate or reconcile? If a test runs after another test, does leftover data change the outcome?

These are questions about **error paths, side effects, and test isolation**. A reliable test must verify both what the system does and what the system must not do when a step fails. It must also produce the same result when run alone, inside the full suite, or in parallel under supported conditions.

This lesson belongs to the **Testing and Diagnosis** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibility and maintainability; learners verify findings with context, tests, and metrics before choosing an appropriate refactoring. In this lesson, we use intentional failures to test failure behavior, side effects, compensation, idempotency, and isolation, locating where a use case mixes responsibilities or depends on uncontrolled state.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish happy paths, business rejections, and infrastructure failures.
2. List side effects that can occur before, during, and after each step of a use case.
3. Write tests verifying side effects that must occur and side effects that must not occur on failure.
4. Test compensation, idempotency, and retries when a workflow spans multiple systems.
5. Distinguish state verification from behavior verification while avoiding over-mocking.
6. Identify tests coupled to shared data, execution order, clocks, randomness, environment, or async tasks.
7. Isolate tests using per-test fixtures, stateful fakes, transaction cleanup, and injected dependencies.
8. Choose unit, component, integration, and end-to-end tests according to the failure class being detected.
9. Use failure matrices, targeted mutations, or fault injection to evaluate error-path coverage.
10. Diagnose flaky tests and link testability problems to Long Method, Large Class, Shotgun Surgery, and related smells.

## 2. Three Outcome Types That Should Not Be Lumped Together

When a processing step cannot continue, the cause falls into three groups:

| Category | Meaning | Example |
| --- | --- | --- |
| **Business rejection** | Request violates business rules | Out of stock, card declined, order already cancelled |
| **Infrastructure failure** | Operation cannot complete due to dependency or environment | Database timeout, provider unreachable |
| **Unexpected defect** | Code hits an unexpected state or bug | Invalid null, broken invariant, programming error |

These three groups can yield different responses, retry strategies, and side effects. Out-of-stock usually does not warrant immediate retries; timeouts may be retried if the operation is safe; unexpected bugs must be logged and handled as system errors.

### 2.1. Happy Path Is Only Part of the Contract

The happy path shows the successful flow. It does not prove the system:

- Avoids saving an order when payment is declined.
- Releases reservations if a subsequent step fails.
- Avoids emitting a success event when the transaction rolls back.
- Avoids double-charging when a request is retried.
- Avoids leaking global state across tests.

A suite with many happy-path tests but missing these checks can still miss severe bugs.

### 2.2. Error Paths Must Be Mapped Before Writing Tests

For each step, document:

1. Preconditions to start the step.
2. Side effects that may occur.
3. Failures that can happen.
4. State already mutated before the failure.
5. Compensating actions or recovery paths.
6. Final state callers are permitted to observe.

Without knowing which side effects a step already performed, writing meaningful failure tests for subsequent steps is hard.

## 3. What Are Side Effects and Why Test Them?

A side effect is an observable change or interaction beyond a pure computation:

- Writing or deleting data.
- Sending money, authorizing/capturing/voiding payments.
- Reserving or releasing inventory.
- Sending emails, SMS, webhooks, or messages.
- Writing files, caches, audit logs, or metrics.
- Mutating singleton state, environment variables, or fake clocks.

Not all side effects are bad. A use case often exists specifically to perform side effects. What must be verified is **the right side effects, at the right time, the right number of times, and absent when conditions forbid them**.

### 3.1. Distinguishing Return Values from Interactions

When testing a discount calculation, checking the output amount usually suffices. When testing a payment-collection use case, checking only a success response is insufficient; you must verify the gateway received the exact amount and idempotency key, and no second charge request occurred.

### 3.2. Absent Side Effects Are Also Assertions

When payment is declined:

- Do not save the order as confirmed.
- Do not write an `OrderConfirmed` event.
- Do not call the shipment provider.
- Release the inventory reservation if required.

These "must not be called" assertions protect critical invariants such as "never ship an unpaid order" or "never publish an unconfirmed order".

## 4. End-to-End Scenario: Multi-Step Order Submission

Suppose the `SubmitOrder` use case performs:

1. Check and reserve inventory.
2. Request authorization from the payment provider.
3. Confirm the order in `Orders`.
4. Write an outbox event in the same transaction as the confirmed order.
5. A separate publisher dispatches the event to consumers.

Modules have distinct owners:

| Component | Responsibility |
| --- | --- |
| **SubmitOrderUseCase** | Orchestrates the order submission workflow |
| **InventoryPort** | Reserves and releases stock |
| **PaymentPort** | Authorizes and voids payments |
| **OrderStore** | Persists orders and outbox atomically in a transaction |
| **OutboxPublisher** | Publishes committed events |
| **Billing/Customer Notification** | Reacts to events per separate contracts |

The example uses authorization rather than immediate capture. Real payment flows may vary and must follow provider and business rules. The goal is clarifying side effects and state when each step fails.

### 4.1. Failure Matrix Before Writing Tests

| Failure point | Side effects already performed | Behavior to verify |
| --- | --- | --- |
| Reserve fails | No payment authorization yet | Do not authorize, do not confirm, no outbox event |
| Payment declined | Inventory already reserved | Release reservation; do not confirm order |
| Payment timeout | Provider outcome may be unknown | Use idempotency/reconciliation; do not create duplicate authorization |
| Order save fails | Reservation and authorization exist | Void authorization, release reservation; no committed event |
| Outbox publisher errors | Order and outbox committed | Keep outbox for retry; do not roll back confirmed order |
| Consumer receives duplicate event | Event may already be processed | Idempotent consumer, no duplicate side effects |

A failure matrix ensures tests cover each failure point rather than writing a single "throws on error" test.

### 4.2. Flow and Failure Points Diagram

~~~mermaid
flowchart TD
    A["Submit order"] --> B["Reserve inventory"]
    B --> C{"Reserved?"}
    C -->|No| X["Return failure"]
    C -->|Yes| D["Authorize payment"]
    D --> E{"Authorized?"}
    E -->|No| F["Release reservation"]
    F --> X
    E -->|Yes| G["Commit order + outbox"]
    G --> H{"Commit success?"}
    H -->|No| I["Void payment + release stock"]
    I --> X
    H -->|Yes| J["Return accepted"]
    J --> K["Outbox publisher retries delivery"]
~~~

The outbox publisher runs post-commit. If the publisher fails transiently, the order remains confirmed; that is an event-delivery error, not a reason to delete the order or automatically void payment.

## 5. Defining Ports and Use Case Outcomes

Interfaces help control side effects in tests and clarify ownership of each behavior.

~~~ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type SubmitOrder = Readonly<{
  orderId: string;
  customerId: string;
  lines: readonly OrderLine[];
  amountCents: number;
  currency: "VND" | "USD";
  idempotencyKey: string;
}>;

type Reservation = Readonly<{ id: string }>;
type Authorization = Readonly<{ id: string }>;

type ConfirmedOrder = Readonly<{
  orderId: string;
  customerId: string;
  reservationId: string;
  authorizationId: string;
  amountCents: number;
  currency: "VND" | "USD";
}>;

interface InventoryPort {
  reserve(
    orderId: string,
    lines: readonly OrderLine[],
    idempotencyKey: string
  ): Promise<Reservation>;
  release(reservationId: string, idempotencyKey: string): Promise<void>;
}

interface PaymentPort {
  authorize(
    orderId: string,
    amountCents: number,
    currency: "VND" | "USD",
    idempotencyKey: string
  ): Promise<Authorization>;
  void(authorizationId: string, idempotencyKey: string): Promise<void>;
}

interface OrderStore {
  confirmAndAppendOutbox(order: ConfirmedOrder): Promise<void>;
}
~~~

In production, ports need authorization, tenant scoping, timeouts, tracing, and domain contracts. The example keeps interfaces small to highlight the side effects needing verification.

## 6. Use Case with Explicit Compensation

If `reserve` succeeds yet payment is declined, the reservation must be released. If payment `authorize` succeeds yet committing the order fails, the system must `void` authorization and release stock. Compensation is not an automatic distributed rollback; it consists of separate business actions that can themselves fail.

### 6.1. Preserving Both Original Error and Compensation Errors

~~~ts
class WorkflowFailure extends Error {
  constructor(
    readonly causeError: unknown,
    readonly compensationErrors: readonly unknown[]
  ) {
    super("SUBMIT_ORDER_FAILED");
  }
}

async function failWithCompensation(
  causeError: unknown,
  actions: readonly (() => Promise<void>)[]
): Promise<never> {
  const results = await Promise.allSettled(actions.map(action => action()));
  const compensationErrors = results
    .filter((result): result is PromiseRejectedResult => result.status === "rejected")
    .map(result => result.reason);

  throw new WorkflowFailure(causeError, compensationErrors);
}
~~~

Never swallow the original failure when compensation also fails. Operations need to know both which primary operation failed and which compensating actions remain incomplete for reconciliation or manual intervention.

### 6.2. Orchestrating Reserve, Authorize, and Commit

~~~ts
class SubmitOrderUseCase {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly payments: PaymentPort,
    private readonly orders: OrderStore
  ) {}

  async execute(command: SubmitOrder): Promise<{ orderId: string }> {
    const reservation = await this.inventory.reserve(
      command.orderId,
      command.lines,
      command.idempotencyKey + ":reserve"
    );

    let authorization: Authorization;
    try {
      authorization = await this.payments.authorize(
        command.orderId,
        command.amountCents,
        command.currency,
        command.idempotencyKey + ":authorize"
      );
    } catch (error) {
      return failWithCompensation(error, [
        () => this.inventory.release(
          reservation.id,
          command.idempotencyKey + ":release"
        )
      ]);
    }

    try {
      await this.orders.confirmAndAppendOutbox({
        orderId: command.orderId,
        customerId: command.customerId,
        reservationId: reservation.id,
        authorizationId: authorization.id,
        amountCents: command.amountCents,
        currency: command.currency
      });
    } catch (error) {
      return failWithCompensation(error, [
        () => this.payments.void(
          authorization.id,
          command.idempotencyKey + ":void"
        ),
        () => this.inventory.release(
          reservation.id,
          command.idempotencyKey + ":release"
        )
      ]);
    }

    return { orderId: command.orderId };
  }
}
~~~

This illustrates a compensating workflow. It assumes `reserve`, `authorize`, `release`, and `void` accept idempotency keys. In real systems, if a provider times out after performing the side effect while the response is lost, the caller does not know whether the authorization exists. Querying status by idempotency key or running reconciliation is required; never assume a timeout means the operation did not occur.

### 6.3. Order Commit and Outbox Must Share a Transaction

`OrderStore.confirmAndAppendOutbox` must persist both the confirmed status and the outbox record in the same database transaction. If the commit fails, neither a confirmed order nor an outbox event exists. A separate publisher reads committed outbox records and dispatches events with retries.

Do not publish messages directly mid-transaction before committing. If publishing succeeds and the database rolls back, consumers receive events for a nonexistent order. If the database commits and the process crashes before publishing, the outbox ensures later delivery.

## 7. Verifying Side Effects with Fakes and Spies

A stateful fake lets tests observe outcomes and call counts. A spy records meaningful interactions. Use mocks only for behaviors that the contract requires verifying.

### 7.1. Fake Inventory and Payment

~~~ts
class FakeInventory implements InventoryPort {
  readonly reserved: string[] = [];
  readonly released: string[] = [];
  failReserve = false;

  async reserve(
    orderId: string,
    _lines: readonly OrderLine[],
    _key: string
  ): Promise<Reservation> {
    if (this.failReserve) throw new Error("OUT_OF_STOCK");
    const id = "RES-" + orderId;
    this.reserved.push(id);
    return { id };
  }

  async release(id: string, _key: string): Promise<void> {
    this.released.push(id);
  }
}

class FakePayments implements PaymentPort {
  readonly authorized: string[] = [];
  readonly voided: string[] = [];
  failAuthorize = false;

  async authorize(
    orderId: string,
    _amount: number,
    _currency: "VND" | "USD",
    _key: string
  ): Promise<Authorization> {
    if (this.failAuthorize) throw new Error("PAYMENT_DECLINED");
    const id = "AUTH-" + orderId;
    this.authorized.push(id);
    return { id };
  }

  async void(id: string, _key: string): Promise<void> {
    this.voided.push(id);
  }
}
~~~

These fakes simulate only the contract needed for unit/component tests. They do not prove that real providers handle idempotency, timeouts, or voiding properly; those require separate contract/integration tests.

### 7.2. Fake OrderStore

~~~ts
class FakeOrderStore implements OrderStore {
  readonly confirmed: ConfirmedOrder[] = [];
  failCommit = false;

  async confirmAndAppendOutbox(order: ConfirmedOrder): Promise<void> {
    if (this.failCommit) throw new Error("DATABASE_COMMIT_FAILED");
    this.confirmed.push(order);
  }
}
~~~

Here `confirmed` represents a successful commit including its outbox record. A richer fake might store two separate collections to verify the invariant "order and outbox commit together or neither commits".

### 7.3. Factory Building Use Case per Test

~~~ts
function makeSubmitOrderTestRig() {
  const inventory = new FakeInventory();
  const payments = new FakePayments();
  const orders = new FakeOrderStore();
  const useCase = new SubmitOrderUseCase(inventory, payments, orders);

  return { inventory, payments, orders, useCase };
}

function makeSubmitCommand(
  overrides: Partial<SubmitOrder> = {}
): SubmitOrder {
  return {
    orderId: "ORD-TEST-1",
    customerId: "CUS-TEST-1",
    lines: [{ sku: "SKU-1", quantity: 2 }],
    amountCents: 150_000,
    currency: "VND",
    idempotencyKey: "REQ-TEST-1",
    ...overrides
  };
}
~~~

Each test receives a fresh rig. Never share mutable fakes across tests, as `reserved`, `authorized`, and `confirmed` arrays would retain state from prior runs.

## 8. Testing the Happy Path and Expected Side Effects

~~~ts
import assert from "node:assert/strict";

const successRig = makeSubmitOrderTestRig();
const success = await successRig.useCase.execute(makeSubmitCommand());

assert.deepEqual(success, { orderId: "ORD-TEST-1" });
assert.deepEqual(successRig.inventory.reserved, ["RES-ORD-TEST-1"]);
assert.deepEqual(successRig.inventory.released, []);
assert.deepEqual(successRig.payments.authorized, ["AUTH-ORD-TEST-1"]);
assert.deepEqual(successRig.payments.voided, []);
assert.equal(successRig.orders.confirmed.length, 1);
~~~

The test does more than verify the return value. It confirms reservation, authorization, and commit each happened once, with no `release` or `void` in the success path.

## 9. Testing Error Path: Reserve Fails

If stock cannot be reserved, payment and order commit must not be called.

~~~ts
const reserveFailureRig = makeSubmitOrderTestRig();
reserveFailureRig.inventory.failReserve = true;

await assert.rejects(
  () => reserveFailureRig.useCase.execute(makeSubmitCommand()),
  /OUT_OF_STOCK/
);

assert.deepEqual(reserveFailureRig.inventory.reserved, []);
assert.deepEqual(reserveFailureRig.inventory.released, []);
assert.deepEqual(reserveFailureRig.payments.authorized, []);
assert.deepEqual(reserveFailureRig.payments.voided, []);
assert.equal(reserveFailureRig.orders.confirmed.length, 0);
~~~

This checks negative side effects: no authorization, no saved order, and no release of a reservation that was never created.

## 10. Testing Error Path: Payment Declined

A reservation already existed before payment failed, so it must be released.

~~~ts
const paymentFailureRig = makeSubmitOrderTestRig();
paymentFailureRig.payments.failAuthorize = true;

await assert.rejects(
  () => paymentFailureRig.useCase.execute(makeSubmitCommand()),
  /SUBMIT_ORDER_FAILED/
);

assert.deepEqual(
  paymentFailureRig.inventory.reserved,
  ["RES-ORD-TEST-1"]
);
assert.deepEqual(
  paymentFailureRig.inventory.released,
  ["RES-ORD-TEST-1"]
);
assert.deepEqual(paymentFailureRig.payments.authorized, []);
assert.equal(paymentFailureRig.orders.confirmed.length, 0);
~~~

If `release` fails, `WorkflowFailure` must retain both the original payment error and the compensation error. Tests should verify the system records a state requiring reconciliation rather than merely asserting that the promise rejects.

## 11. Testing Error Path: Order Commit Fails After Authorization

This branch has multiple side effects requiring compensation:

~~~ts
const commitFailureRig = makeSubmitOrderTestRig();
commitFailureRig.orders.failCommit = true;

await assert.rejects(
  () => commitFailureRig.useCase.execute(makeSubmitCommand()),
  /SUBMIT_ORDER_FAILED/
);

assert.deepEqual(
  commitFailureRig.payments.authorized,
  ["AUTH-ORD-TEST-1"]
);
assert.deepEqual(
  commitFailureRig.payments.voided,
  ["AUTH-ORD-TEST-1"]
);
assert.deepEqual(
  commitFailureRig.inventory.released,
  ["RES-ORD-TEST-1"]
);
assert.equal(commitFailureRig.orders.confirmed.length, 0);
~~~

This test verifies that a late-stage failure does not leave an active authorization and reservation hanging as if the workflow succeeded. In real systems, `void` may be pending or rejected; pending compensation state must be persisted and retried rather than relying on a single call.

## 12. Testing Side-Effect Ordering When Order Is Part of the Contract

Sometimes call counts alone are not enough. For example, payment must not be authorized before inventory reservation succeeds. A spy can record the sequence:

~~~ts
type Step = "reserve" | "authorize" | "confirm" | "release" | "void";

const steps: Step[] = [];

const inventorySpy: InventoryPort = {
  async reserve() {
    steps.push("reserve");
    return { id: "RES-1" };
  },
  async release() {
    steps.push("release");
  }
};

const paymentSpy: PaymentPort = {
  async authorize() {
    steps.push("authorize");
    return { id: "AUTH-1" };
  },
  async void() {
    steps.push("void");
  }
};

const orderSpy: OrderStore = {
  async confirmAndAppendOutbox() {
    steps.push("confirm");
  }
};

const sequenceUseCase = new SubmitOrderUseCase(
  inventorySpy,
  paymentSpy,
  orderSpy
);
await sequenceUseCase.execute(makeSubmitCommand());
assert.deepEqual(steps, ["reserve", "authorize", "confirm"]);
~~~

In real tests, use a complete union covering all steps; casts or condensed forms here keep the example brief. Do not assert sequence for every internal call. Verify ordering only when it protects a meaningful invariant or side effect.

## 13. Idempotency and Retries: One Request Must Not Duplicate Side Effects

Requests may be resent due to client timeouts, gateway retries, or at-least-once message delivery. Without idempotency, a single order could reserve stock or authorize payment multiple times.

### 13.1. Idempotency Key as a Side-Effect Contract

A side-effecting operation should accept a stable key tied to business intent. If the same command is retried, the provider/repository should return the prior outcome or ensure the operation does not repeat. Keys must derive from the request/business command and stay stable across retries; never generate a fresh UUID on every attempt.

### 13.2. Testing with the Same Key

A simple fake can simulate idempotent behavior:

~~~ts
class IdempotentFakePayment implements PaymentPort {
  private readonly byKey = new Map<string, Authorization>();
  readonly authorizeCalls: string[] = [];
  readonly voidCalls: string[] = [];

  async authorize(
    orderId: string,
    _amount: number,
    _currency: "VND" | "USD",
    key: string
  ): Promise<Authorization> {
    this.authorizeCalls.push(key);
    const existing = this.byKey.get(key);
    if (existing) return existing;

    const created = { id: "AUTH-" + orderId };
    this.byKey.set(key, created);
    return created;
  }

  async void(id: string, key: string): Promise<void> {
    this.voidCalls.push(id + ":" + key);
  }
}
~~~

This is only a fake matching the expected contract. Tests against the real provider must verify idempotency key semantics, key retention TTL, responses when payloads differ, and status queries after timeouts.

### 13.3. Timeout After Side Effect Is an Indeterminate State

A payment provider may have authorized successfully while the network response was lost. The client sees a timeout, yet cannot conclude the authorization does not exist. Retrying with a new key can create a second authorization. Retrying with the same key or querying by key resolves the state.

Tests should simulate:

- Provider records authorization then throws a timeout.
- Retrying with the same key returns the existing authorization.
- The use case does not create an additional authorization.
- If the outcome remains indeterminate, the workflow marks pending/reconciliation instead of reporting a definitive failure.

## 14. Outbox and Consumers: Verifying Post-Commit Side Effects

A use case may persist the order and outbox inside a transaction, while a publisher dispatches events later. Two layers have distinct responsibilities:

- **OrderStore:** guarantees order and outbox commit together or roll back together.
- **OutboxPublisher:** retries sending events until acknowledged according to policy.
- **Consumer:** handles events idempotently, creating no duplicate side effects on redelivery.

### 14.1. Testing Transaction Boundaries

Integration tests with a real database or equivalent environment must verify:

1. On successful confirm, both the confirmed order and outbox record exist.
2. On transaction failure, neither exists.
3. No event is published prior to commit.

A fake `OrderStore` verifies that the use case calls a contract, yet does not prove database transactions work.

### 14.2. Testing Duplicate Delivery

Consumers can store processed `eventId` values or enforce unique constraints on business keys. Tests send the same event twice and verify business side effects occur only once.

Never assume a broker guarantees end-to-end exactly-once delivery. Systems must generally be designed for at-least-once delivery and consumer idempotency.

## 15. Independence Between Tests

A test is independent when its outcome does not depend on prior tests, leftover data, wall-clock time, or non-contract scheduler ordering. Independence does not mean every test must run in a separate process; it means **each test controls the state and resources it needs**.

### 15.1. Signs Tests Depend on Each Other

- Test B passes only after Test A creates a record.
- Tests fail when run in parallel yet pass when run sequentially.
- Tests reuse fixed emails, order IDs, or unique keys in a shared database.
- Tests mutate environment variables without restoring them.
- Tests use `Date.now()` and fail near day rollovers.
- Tests register timers/event listeners without cleanup.
- Tests rely on element ordering in collections with no ordering guarantee.
- Tests rely on a singleton cache warmed by a previous test.

### 15.2. Each Test Must Prepare and Clean Up Its Own Data

Each test should build its own fixtures, use unique IDs or dedicated namespaces, and clean up resources upon completion. If tests use transaction rollback, verify whether the transaction covers all connections/workers used by the code under test.

## 16. Isolating Databases and Test Data

### 16.1. Do Not Use Hardcoded IDs on a Shared Database

~~~ts
// Prone to collisions when running in parallel or repeatedly.
await repository.insert({
  id: "ORDER-1",
  customerId: "CUSTOMER-1"
});
~~~

If two tests insert `ORDER-1`, one hits a unique constraint violation. If another test deletes that record during cleanup, it may delete data the other test relies on.

### 16.2. Generate Per-Test IDs

~~~ts
function testId(prefix: string): string {
  return prefix + "-" + crypto.randomUUID();
}

const orderId = testId("ORDER");
const customerId = testId("CUSTOMER");
~~~

Where reproducibility is needed, derive IDs from test names/worker IDs or a fixed-seed generator instead of randomness. What matters is **no collisions across tests** and traceability on failure.

### 16.3. Limits of Transaction Rollback

Per-test transactions work when every operation uses the same connection/transaction context. They cannot roll back:

- Workers running on separate connections.
- Messages already published to a broker.
- Emails or webhooks already sent.
- Files written outside the transaction.
- Still-running background jobs.

External side effects require fakes, separate namespaces, explicit cleanup, or isolated test environments.

### 16.4. Cleanup Must Be Safe When Tests Fail

Use `afterEach`/`finally` to clean up resources even when assertions fail. Cleanup should never delete using an overly broad filter like "delete all test orders"; delete only the exact IDs/namespaces owned by that test. If cleanup fails, surface the error to prevent silent data leaks.

## 17. Clock, Randomness, Environment, and Global State

### 17.1. Clocks Must Be Controllable

Do not let domain policies scatter `Date.now()` calls when time drives decisions. Inject `Clock` or pass instants into functions:

~~~ts
interface Clock {
  now(): Date;
}

class FixedClock implements Clock {
  constructor(private readonly instant: Date) {}
  now(): Date {
    return new Date(this.instant);
  }
}
~~~

Returning a fresh `Date` prevents callers from mutating a shared instant object. Tests can verify coupon expiration, deadlines, or retry windows at fixed timestamps.

### 17.2. Randomness and ID Generators

If code calls `Math.random()` for retry jitter or tokens, tests become unstable. Inject `RandomSource`/`IdGenerator` or seed generators in tests. Never share mutable seeds across parallel tests.

### 17.3. Environment Variables

Tests mutating `process.env` must save prior values and restore them in `finally`/`afterEach`. If multiple tests run concurrently in the same process, mutating global env causes races. Prefer parsing env into config at the composition root and passing immutable config objects into components.

### 17.4. Singletons, Caches, and Module State

Singleton caches can feed data from a first test into a second test. Create fresh instances per test, provide controlled resets, or namespace cache keys. Never rely on the test runner accidentally executing files in a fixed order.

## 18. Asynchronous Tasks and Race Conditions in Tests

### 18.1. Do Not Drop Promises

~~~ts
// Unsafe: the assertion may run before the async task finishes.
publisher.publish(event);
assert.equal(outbox.sent.length, 1);
~~~

Always `await` tasks or wait on an explicit synchronization condition. If a test fails to await a promise, errors can surface after the test finishes or be silently dropped by the runner.

### 18.2. Avoid Arbitrary Sleeps

~~~ts
// Fragile: slow machines may need longer, fast machines wait needlessly.
await new Promise(resolve => setTimeout(resolve, 500));
~~~

Replace sleeps with awaited promises, fake schedulers, or polling with a timeout and an observable condition. Never treat a fixed sleep as proof that a message was processed.

### 18.3. Clean Up Timers and Listeners

Tests registering event listeners or intervals must remove listeners/clear timers upon completion. Otherwise, subsequent tests receive stale events, processes hang instead of exiting, or late side effects fire.

### 18.4. Testing Races Requires Explicit Ordering Control

To verify two concurrent requests updating the same version, use a barrier/latch in tests so both read the version before either commits. Never rely on random timing to "hope" a race triggers.

## 19. Choosing Test Types by Side Effect

| Test type | Appropriate side effects to test | Cannot prove on its own |
| --- | --- | --- |
| Unit | Pure rules, error branches, invariants | SQL, transactions, real providers |
| Component | Use case coordinating ports/fakes, compensation called | Real DB/provider behavior |
| Integration | Transactions, schemas, adapters, serialization | Full end-to-end user flow |
| Contract | Request/response/event compatibility | End-to-end operations |
| End-to-end | Flows across multiple real boundaries | Exhaustive rare error combinations |

A good suite uses complementary layers. There is no need to push every permutation through E2E; cover most logic branches at unit/component level, contracts at boundaries, and key flows with integration/E2E tests.

## 20. Measuring Verification Quality and Diagnosing Flaky Tests

| Metric/Evidence | What it may indicate | How to use |
| --- | --- | --- |
| Share of failures simulated from failure matrix | Coverage of known failure points | Cross-check with business risk |
| Assertions on absent side effects | Whether negative invariants are protected | Add only meaningful assertions |
| Passes alone yet fails in suite | State leakage or order dependence | Re-run with seed/order and inspect global state |
| Fails under parallel execution | Resource collisions or races | Namespace data, isolate connections |
| Retry/fallback counts in tests | Whether resilience policies are verified | Distinguish legitimate retries from error masking |
| Per-test flaky rate | Instability level | Prioritize high-failure-rate tests |
| Cleanup duration and leaked resources | Weak isolation/cleanup | Monitor records, listeners, timers, containers |
| Mutation score on critical branches | Whether tests catch logic changes | Inspect surviving mutants on error branches |
| Production incidents from duplicate side effects | Insufficient idempotency/retries | Trace keys, eventIds, and providers |

No coverage percentage proves error paths are thoroughly checked. A branch can execute without assertions checking side effects; high coverage still lets bugs escape.

### 20.1. Mutation Testing Can Expose Weak Assertions

Try intentionally removing the `release` reservation call or dropping the payment state check. If tests stay green, the suite fails to protect that invariant. Focus mutation testing on risky logic; there is no need to mutate every file if cost is too high.

### 20.2. Re-running Is Not a Fix for Flaky Tests

Automatic test retries may push CI through, yet using them to mask random failures erodes trust. Collect seeds, run orders, worker IDs, timestamps, side-effect logs, and shared resources to locate the root cause.

## 21. Relating to Code Smells in This Module

| Code smell | Connection to error paths and test isolation | Signals to inspect |
| --- | --- | --- |
| **Long Method** | One method mixes many steps and compensations | Tests must trigger unrelated branches |
| **Large Class** | One class owns many dependencies/side effects | Fixtures must construct many collaborators for one behavior |
| **Divergent Change** | Multiple error policies modify one class | Does each error category have its own owner or policy? |
| **Shotgun Surgery** | One side-effect policy change edits many consumers | Are retry, event, or cleanup rules duplicated? |
| **Duplicate Code** | Tests write inconsistent cleanup or fake helpers | Are there shared test utilities aligned to contracts? |
| **Feature Envy** | Service reads internal state to decide behavior | Does the decision belong to the aggregate/owner? |
| **Inappropriate Intimacy** | Tests must mutate private state of other objects | Does the public API express the behavior under test? |

Smells are initial hypotheses. A multi-step orchestrating use case is not automatically a Long Method; an integration test requiring several adapters is not automatically a Large Class. Inspect responsibilities, dependencies, and change paths before refactoring.

## 22. Workflow for Writing Error-Path and Isolation Tests

1. **Write the happy path first:** specify expected results and required side effects.
2. **Draw a failure matrix:** mark every step that can fail and previously mutated state.
3. **Identify invariants:** e.g., never confirm an order if payment is unauthorized; never publish events pre-commit.
4. **Pick failure points:** simulate business rejections, timeouts, database failures, and compensation errors.
5. **Verify positive and negative side effects:** exact call counts, payloads, and forbidden actions.
6. **Test idempotency:** retries with the same key, duplicate events, and timeout responses must not duplicate side effects.
7. **Isolate fixtures:** each test owns its own data, fakes, clock, IDs, and resources.
8. **Control async work:** await promises, clean up timers/listeners, synchronize messages via observable conditions instead of sleeps.
9. **Choose test layers:** unit/component for logic branches; integration for transactions/adapters; E2E for a few critical flows.
10. **Run standalone, full-suite, and parallel:** compare outcomes, collect seeds, and expose state leakage.
11. **Evaluate whether tests catch bugs:** try small mutations in error branches and side effects.
12. **Refactor from evidence:** extract policies/ports/compensation where responsibilities are clear; never remove assertions or side effects just to simplify tests.

## 23. Practice Scenarios and Solution Hints

### Exercise 1. Payment Declined After Reserving Stock

Inventory `reserve` succeeds; payment provider returns `PAYMENT_DECLINED`. Existing test asserts only that the promise rejects.

**Hint:** Add assertions that reservation is released once, payment authorize is called once, order is not confirmed, and no outbox event exists. If `release` fails, verify the compensation error is preserved.

### Exercise 2. Database Fails After Authorization

Payment `authorize` succeeds; `OrderStore` commit fails.

**Hint:** Test voiding authorization and releasing reservation. Add a case where `void` or `release` fails to ensure the workflow records a state needing reconciliation. With real providers, verify idempotency keys.

### Exercise 3. Timeout with Unknown Outcome

The payment provider created an authorization yet the response was lost. The client retries the request.

**Hint:** Retry with the same idempotency key or query status by key; never create a new key. Test a fake provider that performs the side effect before timing out and returns the prior authorization on retry.

### Exercise 4. Test Passes Alone Yet Fails in Suite

Two tests share order ID `ORDER-1` and one cleanup deletes all data prefixed `ORDER`.

**Hint:** Give each test its own namespace/ID; cleanup must delete only resources owned by that test. Inspect parallel execution and transaction connection scoping.

### Exercise 5. Event Delivered Twice

The outbox publisher resends an event because an ACK was lost; the consumer triggers two shipment notifications.

**Hint:** Consumers need idempotency by `eventId` or business key. Test duplicate delivery and assert the side effect occurs only once.

### Exercise 6. Test Depends on Real Time

A coupon expires at midnight; tests occasionally fail when run near day rollover.

**Hint:** Inject `Clock` or pass an instant into the policy. Test boundaries before, at, and after expiration; never call `Date.now()` directly inside logic under test.

### Exercise 7. Async Test Uses Sleep

A test publishes an event and sleeps 500 ms before asserting on the consumer.

**Hint:** Await a promise/ack or poll an observable condition with a timeout; clean up listeners and background tasks. Fixed sleeps never guarantee message processing finished.

### Exercise 8. High Coverage Yet Unpaid Order Shipped

Every branch in `SubmitOrderUseCase` executes, yet tests never assert that `Fulfillment` is not called when payment fails.

**Hint:** Add negative side-effect assertions or mutation tests removing the payment guard. Coverage does not replace invariant assertions.

### Exercise 9. Compensation Fails

Payment declines and `Inventory.release` also times out.

**Hint:** Retain both the original error and compensation error; persist pending cleanup/reconciliation state, metrics, and idempotent retries. Never assume the workflow rolled back cleanly.

### Exercise 10. Test Uses Fake Database

The fake repository throws errors as expected, yet production transactions still commit half the data.

**Hint:** Fakes verify only use case logic. Add integration tests with a real database or equivalent environment to verify transaction and outbox atomicity.

## 24. Review Checklist

Before accepting tests for a side-effecting use case, ask:

1. Does the happy path verify both outputs and required side effects?
2. Does every failure point have tests matching the failure category?
3. On error, which side effects already occurred and which must not occur?
4. Is compensation invoked properly, and are compensation failures preserved?
5. Do retries use stable idempotency keys and clear limits?
6. Are timeouts handled as indeterminate outcomes after potential side effects?
7. Does the outbox emit events only post-commit, and do consumers tolerate duplicate delivery?
8. Does each test have isolated fixtures, IDs, fakes, and resources?
9. Are clocks, randomness, environment variables, singletons, and caches controlled?
10. Are promises, timers, listeners, and background tasks awaited and cleaned up?
11. Do tests pass standalone, in the full suite, and in parallel?
12. Do test doubles uphold contracts, and do integration tests protect real adapters/transactions?
13. Do assertions protect invariants rather than merely checking method calls?
14. Can small mutations confirm that tests catch critical errors?

## 25. Summary

Reliable testing must protect **success paths, error paths, and side effects**. When a step fails, tests must prove the system neither creates wrong state nor emits invalid notifications, while executing compensation or reconciliation per contract. Retries, outboxes, and consumers need idempotency because timeouts and duplicate deliveries do not guarantee side effects never happened or happened only once.

Test independence demands that each test control its own data, clocks, randomness, environment, singletons, and asynchronous tasks. Running tests alone, in a suite, and in parallel offers distinct views; stability in just one mode is insufficient.

Start with a failure matrix and invariants, then select test doubles or real environments according to the side effect being verified. A good test does not merely report "the command failed"; it proves **what occurred, what must never occur, which state requires recovery, and why subsequent tests remain unaffected**. This provides practical evidence for diagnosing responsibilities, dependencies, and system maintainability.
