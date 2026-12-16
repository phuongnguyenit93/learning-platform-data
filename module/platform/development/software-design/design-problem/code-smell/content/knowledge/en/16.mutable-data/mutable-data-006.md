# Separating Data Queries from State-Mutating Operations

When a user opens the shopping cart screen, a call named `getCouponDiscount` might look harmless: it only needs to return the discount amount. Yet if this function simultaneously records "code used", a page reload, network retry, or preview action can consume the code. The flaw lies not just in the function name, but in **responsibility boundaries**: a question about current state has secretly become a state-changing command.

This is a representative scenario of the **Mutable Data** code smell. When multiple components can read and arbitrarily write state, behavior depends on call order, becoming hard to predict and test. The **Command–Query Separation (CQS)** principle clarifies this: a **query** operation exists to answer a question, whereas a **command** exists to change state according to verified conditions.

This lesson belongs to the **Mutable Data** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. We will identify issues from context, tests, and change evidence; distinguish queries with unintended side effects from genuine business commands; and choose suitable refactorings without turning a local improvement into an architectural rewrite. The analysis also connects to **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain CQS and distinguish a **query** from a **command** by contract and observable behavior.
- Locate hidden side effects such as updating stock, consuming vouchers, emitting events, changing status, or leaking mutable data references.
- Distinguish method/API-level CQS from **CQRS**, a broader architectural choice that is not mandatory.
- Separate **preview or eligibility checking** logic from **recording/redemption** logic without accidentally changing business rules.
- Recognize that pre-checking with a query **does not replace** atomic checks inside a command.
- Write tests protecting query outputs, absence of writes, error handling, retries, idempotency, and race conditions.
- Account for exceptions like caches, telemetry, audit logs, and external data mutability so CQS is not applied mechanically.
- Judge when to use immutable snapshots, domain operations, command handlers, transactions, or adapters rather than merely renaming functions.

## 2. Concept: Queries Answer, Commands Mutate

In a simple model:

| Operation Kind | Purpose | Examples | Key Expectation |
| --- | --- | --- | --- |
| **Query** | Provide information about state | `getOrderStatus`, `previewCoupon`, `calculateQuote` | Does not intentionally alter business state of the queried subject |
| **Command** | Request a state change | `placeOrder`, `redeemCoupon`, `reserveStock` | Clear postconditions, errors, authorization, and retry handling |
| **Pure calculation** | Compute result solely from inputs | `calculateDiscountVnd` | No I/O or external state mutation; same inputs give same result |
| **Read model query** | Query pre-aggregated data | `getCustomerOrderHistory` | Returns a data view; consistency guarantees must be documented |

**Not every query is a pure function.** A query often reads a database, clock, cache, or external service; source state may change between two calls, so results may also differ. CQS primarily states that **the act of asking a question** must not secretly cause a business mutation the caller does not expect.

**Not every command is forbidden from returning data.** Under strict CQS, commands should not be used like queries. In practical APIs, `placeOrder` can return `orderId`, execution status, or a receipt so the caller knows the outcome. What matters is that the API clearly expresses **this is an action with side effects**, not a harmless read.

### 2.1. "State Change" Refers to Which State?

Distinguish:

- **Business state:** coupon usage count, inventory quantity, order status, wallet balance, access permissions, notification queue.
- **Auxiliary technical effects:** logs, metrics, cache warming, trace spans.
- **Temporary local state:** local variables used to compute a result.
- **Display state:** UI tracking a page view, scroll, or input.

A query can write metrics in practice and still count as a query under its business contract. However, if "view count" becomes a condition for pricing, ranking, or entitlement, it has become a **business-meaningful state change**. At that point, model view recording explicitly and account for retries.

### 2.2. CQS Differs from CQRS

- **CQS:** the principle of separating an operation's role: asking for information or commanding a change.
- **CQRS (Command Query Responsibility Segregation):** an architectural organization that can separate write and read models/handlers, sometimes splitting storage or event pipelines too.

A system can follow CQS with a few simple functions in the same application and same database. You **do not need** event sourcing, a message broker, microservices, or two databases just to fix a query with side effects.

## 3. Main Example: Previewing a Coupon Consumes Uses

Suppose a store has a discount code `WELCOME`: deducts a fixed amount up to the cart total, expires at a timestamp, and has a remaining-use quota.

Product requirements:

- The cart screen can **preview** the discount any number of times without consuming the coupon.
- When the customer **confirms the order**, the system attempts to apply and **record** coupon usage.
- Two orders competing for the last use must obey coupon stock rules and never exceed valid usage counts.
- Retrying the same order confirmation request must not consume the coupon an extra time.

### 3.1. Smelly Design: Query Secretly Writes Data

~~~typescript
class CouponService {
  constructor(
    private readonly coupons: CouponRepository,
    private readonly events: EventPublisher
  ) {}

  async getDiscountVnd(
    code: string,
    customerId: string,
    cartTotalVnd: number
  ): Promise<number> {
    const coupon = await this.coupons.findByCode(code);
    if (!coupon || coupon.remainingUses <= 0) {
      return 0;
    }

    const discountVnd = Math.min(
      coupon.discountVnd,
      cartTotalVnd
    );

    // Side effect hard to predict from the name "get".
    await this.coupons.decrementRemainingUses(code);
    await this.events.publish({
      type: "CouponRedeemed",
      couponCode: code,
      customerId
    });

    return discountVnd;
  }
}
~~~

`CouponRepository`, `EventPublisher`, and the `coupon` structure are assumed interfaces. This snippet intentionally omits expiration checks, transaction handling, and concurrency protection to highlight the design issue.

A new caller might use the function like this:

~~~typescript
async function renderCartPreview(
  coupons: CouponService,
  code: string,
  customerId: string,
  totalVnd: number
): Promise<number> {
  return coupons.getDiscountVnd(code, customerId, totalVnd);
}
~~~

If the screen reloads three times, or a UI library re-invokes the operation to refresh data, three calls to `getDiscountVnd` can decrement coupon uses three times and emit three events. **The caller has reason to believe this is only a query**, while state has actually been altered.

### 3.2. Potential Consequences

| User / Infrastructure Action | Expectation from Query | Risk When Query Silently Writes |
| --- | --- | --- |
| Reloading the cart page | View current promotion | Every view consumes one use |
| Auto-refresh | Update UI | Continuous polling alters state |
| Retry after timeout | Retry fetching result | May write twice if prior request finished |
| Previewing multiple products | Compare quotes | Emits false "redeemed" events |
| Monitoring probing API | Check status | Health checks accidentally alter data |
| Cache/prefetch | Prepare data for UI | Prefetching creates business side effects |

**The smell signal is not having two `await` lines**, but **an operation observing a result carrying responsibility for recording a business change**. During review, investigate why the original code was structured that way and which callers already rely on the old behavior.

## 4. Verifying from the Contract, Not from the Function Name

Before refactoring, write down the operation's "promise":

| Question | Current `getDiscountVnd` | Desired Contract |
| --- | --- | --- |
| Inputs | Code, customer, cart total | Data sufficient to evaluate preview |
| Outputs | Discount amount | Estimated result and ineligibility reason |
| Writes business state? | Yes: decrements coupon uses | No |
| Emits business events? | Yes: `CouponRedeemed` | No |
| Safe to call again on retry? | Unsafe without idempotency | Query can be retried without consuming |
| Guaranteed applicable at checkout? | Not guaranteed | No; checkout must re-check |
| Rule owner | Mixes evaluation and recording | Separates reading from write commands |

Checking whether a coupon "appears usable" is information at **read time**, not a reservation guarantee. Separating query and command also requires specifying **when the decision is actually finalized**—at checkout or at order creation.

### 4.1. Accurate Naming Is Necessary but Insufficient

Renaming `getDiscountVnd` to `redeemCoupon` warns about side effects, yet the UI still needs **a non-writing preview path**. Conversely, renaming it to `previewCoupon` while keeping `decrementRemainingUses` makes the name even more misleading.

Refactoring must clarify **two distinct responsibilities**, not just edit words.

## 5. Redesigning the Contract: Separating Reader and Command

A minimal candidate design is:

- `CouponQueries.previewCoupon`: reads data and computes an **estimate** at call time.
- `CouponCommands.redeemCoupon`: attempts to record one use per business rules, re-checking and updating **atomically** in storage.
- `CouponRedemptionStore`: protects concurrency, command identity, consistency, and outbox writes if events exist.

### 5.1. Data Types and Narrow Reader

~~~typescript
type CouponRecord = Readonly<{
  code: string;
  discountVnd: number;
  remainingUses: number;
  expiresAtEpochMs: number;
}>;

interface CouponReader {
  findByCode(code: string): Promise<CouponRecord | null>;
}

type CouponPreview =
  | Readonly<{ eligible: true; discountVnd: number }>
  | Readonly<{
      eligible: false;
      discountVnd: 0;
      reason:
        | "NOT_FOUND"
        | "EXPIRED"
        | "EXHAUSTED"
        | "CART_NOT_ELIGIBLE";
    }>;
~~~

Using `CouponReader` keeps the query unaware of update methods. `CouponRecord` is declared `Readonly` to prevent TypeScript callers from reassigning properties directly, though that is **compile-time protection**, not proof that an adapter cannot write to the database. Write adapter contract tests when verifying side effects.

### 5.2. Query Reading and Computing Preview Result

~~~typescript
class CouponQueries {
  constructor(private readonly reader: CouponReader) {}

  async previewCoupon(
    code: string,
    cartTotalVnd: number,
    nowEpochMs: number
  ): Promise<CouponPreview> {
    if (cartTotalVnd <= 0) {
      return {
        eligible: false,
        discountVnd: 0,
        reason: "CART_NOT_ELIGIBLE"
      };
    }

    const coupon = await this.reader.findByCode(code);
    if (!coupon) {
      return {
        eligible: false,
        discountVnd: 0,
        reason: "NOT_FOUND"
      };
    }

    if (nowEpochMs >= coupon.expiresAtEpochMs) {
      return {
        eligible: false,
        discountVnd: 0,
        reason: "EXPIRED"
      };
    }

    if (coupon.remainingUses <= 0) {
      return {
        eligible: false,
        discountVnd: 0,
        reason: "EXHAUSTED"
      };
    }

    return {
      eligible: true,
      discountVnd: Math.min(
        coupon.discountVnd,
        cartTotalVnd
      )
    };
  }
}
~~~

To keep the example focused, we assume `cartTotalVnd`, `discountVnd`, and `expiresAtEpochMs` are already contract-validated: non-negative integer VND amounts and valid timestamps. Customer checks, product restrictions, market rules, or user segments can be added in a **domain eligibility policy** when business needs demand; do not treat this as a complete real-world coupon rule set.

Because `nowEpochMs` is passed in, calculation can be tested at expiration boundaries without altering the system clock. Reading from a database can still return different results across two calls if another request consumes the quota in between. **"Query does not mutate state"** differs from **"query returns time-invariant results"**.

### 5.3. Recording Command With an Explicit Contract

~~~typescript
type RedeemCouponCommand = Readonly<{
  couponCode: string;
  customerId: string;
  orderId: string;
  cartTotalVnd: number;
  requestedAtEpochMs: number;
}>;

type CouponRedemptionResult =
  | Readonly<{ accepted: true; discountVnd: number }>
  | Readonly<{
      accepted: false;
      reason: "NOT_ELIGIBLE" | "ORDER_CONFLICT";
    }>;

interface CouponRedemptionStore {
  redeemIfEligible(
    command: RedeemCouponCommand
  ): Promise<CouponRedemptionResult>;
}

class CouponCommands {
  constructor(private readonly store: CouponRedemptionStore) {}

  redeemCoupon(
    command: RedeemCouponCommand
  ): Promise<CouponRedemptionResult> {
    return this.store.redeemIfEligible(command);
  }
}
~~~

This is a **contract**, not a complete transaction implementation. `redeemIfEligible` must verify conditions **at write time**, never relying on preview results as certainty. A real version may also need order details, customer eligibility, transactions, and per-coupon usage quotas omitted here.

The name `redeemCoupon` signals to callers that the call can alter data. Returning `accepted` and the applied discount is sensible in practical command APIs; there is no need to run a second query just to fetch the outcome of the command just executed.

## 6. Flow Diagram After Separation

~~~mermaid
flowchart TB
    UI["Cart<br/>preview coupon"] --> Q["CouponQueries.previewCoupon"]
    Q --> R["CouponReader<br/>read-only"]
    R --> DB[("Coupon data")]
    UI2["Confirm order"] --> C["CouponCommands.redeemCoupon"]
    C --> S["CouponRedemptionStore<br/>transaction & idempotency"]
    S --> DB
    S --> O[("Transactional outbox")]
    O --> P["Publisher"]
    P --> E["CouponRedeemed event"]
~~~

The diagram shows an **outbox** as one option when an application emits events after database updates. If there is no event requirement, do not add an outbox just to apply CQS. If events require high reliability, do not simply write to the DB and then publish over the network assuming both always succeed together.

**Never use a preview result to deduct coupon quota later.** Two users can both see one remaining use. Only a state-changing command with atomic checks has authority to decide who receives it.

## 7. The TOCTOU Pitfall: Check-Then-Write Is Not Safe Enough

**TOCTOU (time-of-check to time-of-use)** happens when state changes between checking and acting on the check's result.

Suppose a coupon has only one use left:

~~~text
T0: Order A preview → 1 use left, eligible.
T1: Order B preview → 1 use left, eligible.
T2: Order A redeem → consumes the last use.
T3: Order B redeem → must be rejected or handled per exhausted policy.
~~~

If code only checks `remainingUses > 0` in an earlier query and later decrements without an atomic check, both commands may assume they are valid.

### 7.1. Commands Must Re-Check Inside the Write Boundary

Pseudocode illustrating the idea:

~~~text
redeemCoupon(orderId, couponCode, customerId, totalVnd):
  BEGIN TRANSACTION

  if exists committed redemption for this same command/order:
      return recorded result according to idempotency contract

  coupon = load coupon with suitable locking / concurrency control
  validate expiry, eligibility, order state, quota and amount

  if not eligible:
      record or return a defined rejection result
      finish transaction according to policy

  decrement coupon quota exactly once
  insert redemption with UNIQUE(orderId, couponCode)
  if event is required:
      write outbox event in the same transaction

  COMMIT
  return accepted result
~~~

This is **not runnable SQL**. In a real implementation, locking, unique constraints, isolation levels, deadlock handling, retries, and idempotency must be designed for the database. With distributed storage, you cannot assume every step shares a transaction across systems; use orchestration, outboxes, or suitable compensation.

### 7.2. CQS Does Not Replace Transactions

Separating queries and commands clarifies contracts, yet **does not create atomicity automatically**. A command can still race if it reads–checks–writes across unprotected steps. Do not treat passing pure unit tests as proof that concurrency is safe.

### 7.3. Idempotency Does Not Mean a Command Never Changes State

A command can be designed so retrying the same `orderId`/idempotency key returns the same result **without consuming extra quota**. On the first execution, it is still a write command. Conversely, a read query that does not mutate business state still does not guarantee identical results across reads because others may modify data.

Distinguish:

- **Read-only:** call does not intentionally make business changes.
- **Idempotent:** repeating the same action yields the same final effect per contract.
- **Atomic:** critical checks and changes happen as one consistent unit.
- **Deterministic:** same inputs and same reference state produce the same result.
- **Pure:** no externally dependent side effects.

These five properties are related yet not interchangeable.

## 8. Mutable Data Can Also Leak Through Query Results

A query that never writes to a database can still return a **reference to an object's mutable data**. Callers can then edit the result and accidentally mutate the source state.

### 8.1. Example: Getter Exposing Internal Array

~~~typescript
type CartLine = {
  sku: string;
  quantity: number;
};

class CartBefore {
  constructor(private readonly lines: CartLine[]) {}

  getLines(): CartLine[] {
    return this.lines;
  }
}

const cart = new CartBefore([
  { sku: "P-01", quantity: 2 }
]);

const lines = cart.getLines();
lines[0].quantity = 999;
// Internal state of cart is also changed by reference.
~~~

The name `getLines` suggests a read, yet the return value hands callers a write path bypassing business operations. If the cart requires positive quantities, stock limits, or other invariants, callers can bypass all of them.

### 8.2. Return Snapshots, Mutate Through Meaningful Operations

~~~typescript
class Cart {
  private readonly lines: CartLine[];

  constructor(initialLines: ReadonlyArray<Readonly<CartLine>>) {
    this.lines = initialLines.map(line => ({ ...line }));
  }

  linesSnapshot(): ReadonlyArray<Readonly<CartLine>> {
    return this.lines.map(line => ({ ...line }));
  }

  changeQuantity(sku: string, newQuantity: number): void {
    if (!Number.isSafeInteger(newQuantity) || newQuantity <= 0) {
      throw new Error("Invalid quantity");
    }

    const line = this.lines.find(item => item.sku === sku);
    if (!line) {
      throw new Error("Item not found");
    }

    line.quantity = newQuantity;
  }
}
~~~

Here, the constructor copies input so callers hold no reference to internal arrays/lines; `linesSnapshot` returns a shallow copy sufficient for simple `CartLine` structures containing only primitives. `ReadonlyArray<Readonly<CartLine>>` aids compile-time checks for TypeScript callers.

If lines contain nested data like `options: { ... }`, shallow copying **does not block all aliases**. Design immutable records, controlled deep copies, or return appropriate read-only DTOs. Do not assume single-level `Readonly` or `Object.freeze` protects the whole object graph.

### 8.3. Losing Track of Mutations When Returning Referenced Objects

A getter `getSettings()` returning a global mutable object directly suffers the same problem. Places intending only to read can edit a nested field and alter behavior for other requests. **Separating queries and commands** is not just splitting database-access methods; it also governs **write authority through references**.

## 9. Commands Do Not Have to Be Entity Methods

Several valid designs exist:

| Style | Query | Command |
| --- | --- | --- |
| OOP | `order.statusSnapshot()` | `order.markPaid(...)` |
| Pure function + immutable data | `getOrderStatus(snapshot)` | `markOrderPaid(snapshot, command)` returns new snapshot, then application persists |
| Application service | `CouponQueries.previewCoupon` | `CouponCommands.redeemCoupon` |
| HTTP API | `GET /orders/{id}` | `POST /orders/{id}/cancel` |
| CQRS with separate read model | Query handler reads projection | Command handler writes aggregate and emits event |

In a pure functional style, `markOrderPaid` **returns a new object** without mutating input. It still represents a **domain-level business state transition decision**; persistence can be performed by an application service. Thus "command" does not require every command function to mutate a global variable directly inside the call.

Example pure transition:

~~~typescript
type OrderSnapshot = Readonly<{
  id: string;
  status: "PENDING" | "PAID";
  paidAtIso: string | null;
}>;

function markOrderPaid(
  order: OrderSnapshot,
  paidAtIso: string
): OrderSnapshot {
  if (order.status !== "PENDING") {
    throw new Error("Order is not pending");
  }

  return {
    ...order,
    status: "PAID",
    paidAtIso
  };
}
~~~

The function writes nothing to a database and does not mutate the original `order`. The application service still decides **when** to save the new snapshot, control concurrency, and avoid duplicate events. `paidAtIso` here is assumed already format/offset-validated at the boundary.

One benefit of separating responsibilities is testing **state-transition rules** independently of persistence.

## 10. HTTP, Retries, and Safety of Read Operations

In web APIs, **GET** is designed with retrieval semantics and should not cause intentional business state changes. Proxies, browsers, and monitoring systems may retry, cache, or prefetch read requests.

Suspicious design:

~~~http
GET /coupons/WELCOME/apply?orderId=O-123
~~~

If the endpoint decrements coupon uses and emits an event, using "GET" hides side effects. A separated contract can look like:

~~~http
GET /coupons/WELCOME/preview?cartTotalVnd=200000
POST /orders/O-123/coupon-redemptions
~~~

These are only route examples; production designs also need authentication, authorization, CSRF protection where appropriate, input validation, quotas, and idempotency. Do not assume changing GET to POST automatically prevents retries or races.

### 10.1. Do Not Equate "Safe" with "Zero Technical Side Effects"

A GET request can write access logs, metrics, or warm internal caches. What matters is that callers **do not use GET to intentionally create business state changes**. If view counts affect coupon eligibility, billing, or permissions, review the design: that effect has become business state.

### 10.2. Commands Can Still Be Retried

POST is not idempotent by default. Over unreliable networks, clients may retry after missing a response without knowing whether the earlier command finished. Command contracts should include an idempotency key or deduplication strategy when business rules require, such as a unique key on `orderId` and `couponCode`.

## 11. When Queries Have Caches, Audits, or Logs

Do not turn CQS into a rigid rule that "a query cannot write a single byte". Evaluate **observability** and **business impact**.

| Effect Inside Query | Acceptable? | Important Questions |
| --- | --- | --- |
| Writing debug logs or traces | Usually yes | Does it leak sensitive data, add cost, or drive business decisions? |
| Incrementing technical metrics | Yes | Are metrics used for quotas or billing? |
| Warming a cache | Yes | Does caching alter results or introduce out-of-contract staleness? |
| ORM lazy-loading relations | Technically yes | Does it trigger unexpected costs/errors that need documentation? |
| Writing sensitive-data read audits | May be a security obligation | Requires contract specification, compliance, and dedicated tests |
| Consuming a coupon | **No** for preview | Usage quota is business state |
| Decrementing stock / placing holds | **No** for stock lookup | That is a reserve command |
| Emitting `OrderPaid` event | **No** for status query | Events assert a state change occurred |
| Recording "customer confirmed" | **No** for eligibility check | That is a confirmation command |

If a query audits data reads and the audit log is a mandatory record, writing that log does not invalidate the read API's role, yet still requires **reliability and access-control design**. "Auxiliary technical" effects must not be ignored merely because pragmatic CQS permits them.

## 12. How to Spot Hidden Mutations in a Codebase

Start from a **usage flow and change requirement**, rather than only scanning functions starting with `get`.

Example ticket:

> "When a customer opens the cart and tries multiple codes, coupon uses must not be consumed. Only after confirming a valid order should usage be recorded."

Trace the execution path:

1. Which endpoint does the UI call on render?
2. Which application service or repository does that endpoint call?
3. Does the call graph contain `save`, `update`, `delete`, `decrement`, `publish`, `reserve`, or business cache writes?
4. Are there indirect invocations via hooks, observers, event listeners, or ORM callbacks?
5. Do query outputs contain mutable references to shared state?
6. Is other state modified before the query throws or times out?
7. Do existing callers rely on the old side effect?

### 12.1. Evidence Sheet

| Field | Coupon Example |
| --- | --- |
| Entry point | Cart displaying preview |
| Current API name | `getDiscountVnd` |
| Expectation | Read and estimate discount |
| Observed behavior | Decrements `remainingUses`, emits `CouponRedeemed` |
| Potential harm | Reloads/retries consume quota |
| Verification sources | UI callers, repository writes, events, tests, logs |
| Responsibilities to split | Preview eligibility vs. redeem at checkout |
| Invariants to protect | Non-negative quota, one order cannot redeem twice |
| Unknowns | Rollback rules, eligible customers, locked prices |
| Candidate refactoring | Query service + atomic command store |
| Key tests | Preview writes nothing, idempotent redeem, concurrency |

### 12.2. Signals from Change History

Tickets like "UI refresh loses coupons", "network retries increased", and "wrong quota under concurrent checkout" all touching `getDiscountVnd` suggest read/write responsibilities are mixed. Yet high churn or many commits alone does not prove a smell; inspect the **true causes** of those changes.

## 13. Choosing the Right Refactoring Technique

| Verified Problem | Candidate Technique | What Must Be Protected |
| --- | --- | --- |
| Query both reads and writes | **Separate Query from Modifier** | Preserve read contract, control state-mutation sites |
| One method does steps with different reasons to change | **Extract Function / Extract Class** | Do not split transactions incorrectly |
| Callers mutate object fields via getter | **Encapsulate Field**, immutable snapshots, named operations | Invariants and compatibility |
| Multiple places copy eligibility rules | Shared domain policy if semantics truly match | Avoid preview/redeem divergence |
| Read model needs different speed or shape | Query projection or CQRS when justified | Eventual consistency and sync lag |
| Command writes using stale check results | Atomic check-and-update, locking / unique constraints | Prevent over-redemption, idempotency |
| Query calls have infra effects | Clarify contracts and isolate telemetry/cache when needed | Reliability, privacy, observability |
| Data Class exposes mutable arrays | Defensive copies or immutable representations | Do not leak internal references |

**Separate Query from Modifier** is the direct refactoring for this lesson. Other options should be added only when evidence shows they solve related root causes.

### 13.1. Do Not Upgrade Everything to System-Wide CQRS Automatically

Separating reads and writes may require only two methods in the same service. Introducing an event bus, two databases, projections, and eventual consistency can create unnecessary complexity. Only when a system genuinely needs multiple read models, transactional writes, and heavy read loads should CQRS be evaluated architecturally.

## 14. Step-by-Step Refactoring Process

### Step 1 — Capture the Legacy Contract

Record inputs, outputs, side effects, errors, and all call sites of `getDiscountVnd`. Identify which callers **want to read** and which **actually need to redeem**. Do not turn the old function into a read-only query immediately if checkout depends on its side effect; doing so could stop new orders from deducting coupons.

### Step 2 — Write Characterization Tests

Test existing behavior across both paths: preview and confirmation. If preview currently consumes coupons erroneously, explicitly document this as a **bug fix** under acceptance criteria rather than labeling the entire change behavior-preserving refactoring.

### Step 3 — Extract Evaluation Logic

Place eligibility and discount calculation into a function/domain policy with a clear contract. Queries use the policy to show estimates; commands must re-apply the policy inside the write boundary so they never trust stale data.

### Step 4 — Create a Query Without Business Write Authority

Restrict `CouponQueries` dependencies to `CouponReader`. Return DTOs/immutable snapshots so callers cannot mutate repository-returned objects. If the reader caches or logs, document the contract and test per risk.

### Step 5 — Create a Command With Explicit Write Authority

`CouponCommands.redeemCoupon` accepts an order ID or idempotency key. At the storage/domain layer, check eligibility and update quota inside an appropriate transaction, storing the redemption and outbox/event if needed.

### Step 6 — Migrate Callers by Intent

- Cart screens and **preview** flows → query.
- Order confirmation and **executing** business flows → command.
- Historical reporting → read recorded state/snapshot, never re-invoke commands.
- Retry jobs → respect idempotency and contract versions.

### Step 7 — Protect API Boundaries

Changing a public endpoint may require backward compatibility for legacy clients. If `getDiscountVnd` is currently invoked as a write command over GET, plan API versioning, consumer tests, and a deprecation period; do not silently alter side effects for all clients.

### Step 8 — Run Layered Tests and Inspect the Diff

Verify unit, integration, contract, and error paths. Read the diff to confirm no unintended changes to discount formulas, expiration rules, currencies, or write timing outside scope. Separate business bug fixes where applicable.

### Step 9 — Measure Outcomes Through Behavior

A good result must demonstrate: **preview never consumes**, **commands never double-consume**, **quotas hold under concurrency**, and **callers express intent more clearly**. Reducing line counts or adding services is not sufficient proof.

## 15. Testing Queries: Output and Unchanged State

### 15.1. Preview Unit Test With a Fake Reader

Jest example for `CouponQueries` above:

~~~typescript
describe("CouponQueries.previewCoupon", () => {
  const coupon: CouponRecord = {
    code: "WELCOME",
    discountVnd: 25_000,
    remainingUses: 1,
    expiresAtEpochMs: 2_000_000_000_000
  };

  it("provides the same preview for the same snapshot", async () => {
    const reader: CouponReader = {
      findByCode: jest.fn().mockResolvedValue(coupon)
    };
    const queries = new CouponQueries(reader);

    const first = await queries.previewCoupon(
      "WELCOME",
      100_000,
      1_900_000_000_000
    );
    const second = await queries.previewCoupon(
      "WELCOME",
      100_000,
      1_900_000_000_000
    );

    expect(first).toEqual({
      eligible: true,
      discountVnd: 25_000
    });
    expect(second).toEqual(first);
    expect(reader.findByCode).toHaveBeenCalledTimes(2);
  });

  it("reports expiration at the boundary", async () => {
    const reader: CouponReader = {
      findByCode: jest.fn().mockResolvedValue(coupon)
    };
    const queries = new CouponQueries(reader);

    await expect(
      queries.previewCoupon(
        "WELCOME",
        100_000,
        coupon.expiresAtEpochMs
      )
    ).resolves.toEqual({
      eligible: false,
      discountVnd: 0,
      reason: "EXPIRED"
    });
  });
});
~~~

This test protects **class-level read rules**, without proving the real adapter is read-only: a `findByCode` implementation could still write data behind the scenes. With a real database, write integration tests capturing `remainingUses` and redemption counts before/after preview to verify **no business mutation**.

### 15.2. Non-Consuming Integration Test

A required scenario:

~~~text
Given coupon WELCOME has remainingUses = 1
And no redemption exists for the new order
When preview WELCOME is called twice
Then both responses describe the discount per read data
And remainingUses still equals 1
And CouponRedeemed is not emitted
And no new redemption record exists
~~~

This is a test specification, not standalone Jest code. If the system emits technical traces/metrics, tests should assert **business state**, rather than failing merely due to valid logging.

### 15.3. Checking Mutable References

For `Cart` earlier:

~~~typescript
describe("Cart snapshot", () => {
  it("does not expose mutable internal line objects", () => {
    const cart = new Cart([
      { sku: "P-01", quantity: 2 }
    ]);

    const snapshot = cart.linesSnapshot();
    const changedLocalCopy = snapshot.map(line => ({
      ...line,
      quantity: 999
    }));

    expect(changedLocalCopy[0].quantity).toBe(999);
    expect(cart.linesSnapshot()[0].quantity).toBe(2);
  });

  it("changes quantities only through the operation", () => {
    const cart = new Cart([
      { sku: "P-01", quantity: 2 }
    ]);

    cart.changeQuantity("P-01", 3);
    expect(cart.linesSnapshot()[0].quantity).toBe(3);
    expect(() => cart.changeQuantity("P-01", 0)).toThrow();
  });
});
~~~

This suite confirms snapshot independence across transformations via copies. To test deeper runtime resistance against callers deliberately mutating returned objects, write tests matching your promised guarantee level; do not treat `Readonly` as proof of complete runtime immutability.

## 16. Testing Commands: Write Once and Handle Errors

Unit tests for a command handler typically verify calling the right dependency; transaction and contention tests must run at a layer capable of providing atomicity.

### 16.1. Testing the Command Contract

~~~typescript
describe("CouponCommands.redeemCoupon", () => {
  it("delegates a redemption request to the write boundary", async () => {
    const store: CouponRedemptionStore = {
      redeemIfEligible: jest.fn().mockResolvedValue({
        accepted: true,
        discountVnd: 25_000
      })
    };
    const commands = new CouponCommands(store);

    const request: RedeemCouponCommand = {
      couponCode: "WELCOME",
      customerId: "customer-1",
      orderId: "order-1",
      cartTotalVnd: 100_000,
      requestedAtEpochMs: 1_900_000_000_000
    };

    await expect(commands.redeemCoupon(request))
      .resolves.toEqual({
        accepted: true,
        discountVnd: 25_000
      });

    expect(store.redeemIfEligible)
      .toHaveBeenCalledWith(request);
  });
});
~~~

This only tests wiring of a thin handler. It **does not prove** the store protects quotas. Never substitute spy/mock tests for executing commands against a real database.

### 16.2. Key Test Matrix for the Write Boundary

| Scenario | Expected Outcome in Example | Test Type |
| --- | --- | --- |
| Coupon has quota, valid order | Redeemed once and accurate discount recorded | Integration/transaction |
| Expired at write time | Not consumed, returns ineligibility reason | Boundary/domain |
| Two concurrent orders compete for last use | At most one order consumes the last use | Concurrency/integration |
| Retry with same `orderId` | Quota not decremented twice; returns result per idempotency contract | Integration |
| `orderId` reused with different payload | Do not silently write twice; report conflict or per contract | Integration |
| Redemption saved but event publish fails | State and events stay consistent per outbox/chosen design | Failure integration |
| Storage times out after commit | Retry succeeds safely via key and saved data | Failure integration |
| Order cancelled mid-redemption | Consistent contract per transaction/orchestration | Workflow integration |

In particular, concurrency tests must not rely only on an in-memory fake with no real concurrency. Some fakes accidentally execute sequentially, ensuring race conditions never surface. Test with persistence and isolation matching production.

## 17. Historical Data, Schemas, and Multi-Version Consumers

Suppose the legacy system emitted `CouponRedeemed` whenever a customer previewed. After the fix, the event is emitted only at checkout. That is a **business behavior change**, even if class names and signatures change by only a few lines.

Consumers must be checked:

- Does analytics treat each `CouponRedeemed` as an actual redemption or a view?
- Do historical reports mix invalid events from the prior version?
- Does any system deduct quotas from events rather than inside transactions?
- Do legacy API/SDK callers invoke `getDiscountVnd` intending **redemption**?
- Does historical data need migration/reconciliation to repair wrongly decremented quotas?

If historical data was written with wrong semantics, **refactoring does not fix past data automatically**. A separate audited adjustment process with clear criteria may be needed. Do not alter an old event and assume every report becomes right.

### 17.1. Compatibility Contracts

When splitting an API:

- The new phase can expose clear `previewCoupon` and `redeemCoupon`.
- Legacy callers are grouped: read-intent callers move to query; write-intent callers move to command.
- If the old API is public with support commitments, a time-limited wrapper/versioning layer may be needed.
- Never keep a `getDiscountVnd` wrapper that continues consuming silently without clear notes; that ambiguity must be managed through a deprecation plan.
- Mark when the old name/behavior can be removed based on consumer migration.

A compatibility wrapper is solely a **contract-lifecycle management** tool, not a replacement for fixing wrong semantics.

## 18. Relationship to Other Code Smells in the Module

| Code Smell | Relation to Queries Mixed with Mutation | What to Verify |
| --- | --- | --- |
| **Long Method** | One function reads data, computes discount, records usage, emits events, and formats response | Do steps have different responsibilities, or does a valid command orchestrate them? |
| **Large Class** | `CouponService` handles preview, policy, quota, audit, and integrations together | Are there multiple independent reasons to change? |
| **Duplicate Code** | Preview and command both repeat eligibility checks | Is there **one** shared policy to reuse without skipping write-time checks? |
| **Feature Envy** | Service deeply reads `coupon.remainingUses`, `coupon.policy` and mutates arbitrarily | Do rules belong in coupon aggregate, policy, or transaction store? |
| **Shotgun Surgery** | Changing quota rules forces edits in UI, API, services, and jobs because write logic is scattered | Are business conditions centralized at the write boundary? |
| **Mutable Data** | Callers can mutate state through queries or returned references | Clarify read/write authority and invariants |

### 18.1. "Splitting" Does Not Necessarily Eliminate Long Method

A `placeOrder` command may coordinate multiple steps for a single use case. It is not a query, and having side effects is normal. Do not split every write into independent services if doing so breaks transaction boundaries or consistency.

### 18.2. Share Policy, Never Share Decision Timing

Eligibility can live in a domain policy shared by preview and redeem. Yet preview reads a **snapshot** to estimate, while command runs the policy **inside the write boundary** on the latest state. Splitting two paths does not require duplicating all rules; sharing rules does not mean trusting stale query results as write commands.

### 18.3. Do Not Turn Queries into God Queries

A `GetEverythingService` returning all order, customer, inventory, exchange-rate, and coupon data just to avoid extra calls can create a new **Large Class/coupling** issue. Design queries around use-case needs and data contracts, not a goal of "one read endpoint for everything".

## 19. Signals and Metrics to Prioritize Investigation

There is no rule like "one write statement in a getter is always wrong" if it is intentional caching/telemetry. Evaluate these signals in context:

| Signal | What It Suggests | Limitation |
| --- | --- | --- |
| Query contains writes to business tables | Hidden side effects may be dangerous | Need to know what that write does and its contract |
| GET API emits state-changing events | May violate safe-read expectations | Events could be telemetry/audit only; check semantics |
| Returned data changes after caller edits it | Mutable reference leak | May be an intentional mutable API; check contract |
| Query tests require many write dependencies | Read/write responsibilities mixed | Some adapters legitimately log or cache |
| Bug rate on retry/refresh | Read operation may be unsafe to repeat | Could also be separate transaction/idempotency issues |
| Method churn | Both read and write requirements edit one place | Churn alone does not prove a smell |
| Change coupling across UI/read/write | Rules modified in scattered places | Could be valid contract updates |
| Duplicate events or negative quotas | Unprotected invariants | Could stem from concurrency; find root cause |

Prioritize by **query call frequency, state sensitivity, bug impact, fix cost, and testing difficulty**, not just method names.

## 20. Common Mistakes

### Mistake 1 — Merely Renaming `get` to `process`

The new name may be less misleading, yet it fails to provide a read-only query path for callers needing previews. Truly split the responsibilities.

### Mistake 2 — Treating Every Log or Cache Write as a Severe CQS Violation

Distinguish business side effects from auxiliary infrastructure. Even when logging is allowed, check cost, privacy, and reliability.

### Mistake 3 — Treating Preview as a Reservation Hold

A query returning "eligible" does not guarantee applicability at checkout. The command must re-check under proper concurrency control.

### Mistake 4 — Splitting Two Functions While Leaving the Write Non-Atomic

CQS improves contracts; it does not automatically solve TOCTOU, races, or double spending. Place conditions and writes inside a boundary capable of protecting invariants.

### Mistake 5 — Returning Raw Mutable Objects from Queries

Even if the query method calls no setters, callers can mutate the returned reference. Consider snapshots, immutable records, appropriate clones, or read-only views.

### Mistake 6 — Putting State Changes Inside Getters to "Auto-Sync"

A `getBalance` getter that deducts fees or resets state makes behavior unpredictable. Separate `calculatePendingFee`, `chargeFee`, or corresponding domain operations.

### Mistake 7 — Turning CQS into a Requirement for Two Databases

Separating read and write methods does not require system-wide CQRS. More complex architecture needs evidence from load, domain model, and cost.

### Mistake 8 — Forbidding Commands from Returning Any Result

An order-creation command may need to return `orderId`, transaction reference, or accepted/rejected status. What matters is declaring it publicly as a **command**, never disguised as a query.

### Mistake 9 — Testing With Sequential Fakes and Concluding Races Are Solved

In-memory fakes do not verify real transaction isolation. Run integration tests with actual storage and matching unique/idempotency constraints.

### Mistake 10 — Mixing Coupon-Consumption Bug Fixes With Discount Policy Changes

If a refactoring simultaneously splits query/command and changes discount thresholds or per-customer limits, test failures become hard to diagnose. Separate focused changes whenever possible.

### Mistake 11 — Forgetting Legacy Consumers Relying on Old Side Effects

A `getDiscountVnd` API may have been misused as a redeem command by an old client. Inventory consumers and plan migration instead of changing implementation and expecting clients to notice.

### Mistake 12 — Keeping One "Write Service" Knowing Every Domain Detail

Splitting reads and writes yet dumping payments, inventory, coupons, email, and reporting into one `CommandManager` creates a Large Class. Organize by responsibility/use case, not just read–write labels.

## 21. Scenario Exercises

### Exercise A — Name Says "get", Behavior Is "redeem"

`getCouponDiscount` returns a discount amount and decrements one coupon use. The UI calls it when rendering the cart.

**Hint:** This is a query with a hidden business mutation. Provide a read-only preview path and a redeem command, with tests confirming preview never deducts quota.

### Exercise B — Preview Sees One Remaining Use

Two orders A and B both preview and receive `eligible: true` when quota is 1. Both then check out concurrently.

**Hint:** Queries do not hold quota or guarantee future conditions. The command must re-check and atomically update quota; at most one order may consume the last use per contract.

### Exercise C — GET Only Warms Cache

`GET /products/123` reads the database, updates cache, and records metrics. It does not change stock, prices, purchase counts, or user permissions.

**Hint:** Do not rush to call this a business-level CQS violation. Verify cache/metrics do not become unintended business effects, and test accurate reads.

### Exercise D — Getter Returns Reference

`cart.getLines()` returns the internal mutable array. A caller edits `lines[0].quantity`.

**Hint:** This is a write path bypassing invariant-checking operations. Return an appropriate snapshot/immutable view and mutate through validated `changeQuantity`.

### Exercise E — Command Returns a Receipt

`placeOrder(command)` records an order and returns `orderId` plus finalized total. Does this violate CQS enough to drop the return value?

**Hint:** Not necessarily. In practical APIs, commands can return confirmations or data needed by callers. What matters is clearly distinguishing it as a state-changing operation.

### Exercise F — Two Paths Computing Eligibility

Preview and redeem both check expiration date and quota. One uses `now > expiry`, the other `now >= expiry`.

**Hint:** There is Duplicate Code risk on the same rule. Consider one shared policy, while the command still reads and re-checks state inside the write boundary.

### Exercise G — No State Mutation Yet Query Results Differ

Two calls to `previewCoupon` seconds apart return different results because another order just consumed the last use. Did the first query violate CQS?

**Hint:** No, provided the query itself wrote nothing. CQS does not guarantee source data stays unchanged between reads.

### Exercise H — Unit Tests Pass, Production Double-Deducts

Unit tests for `CouponCommands` mock `redeemIfEligible` returning accepted; in production two requests both decrement quota.

**Hint:** Mock tests only prove wiring. You need tests for transactions, unique constraints, idempotency, races, and timeouts on real storage or equivalent mechanisms.

### Exercise I — Balance Lookup Deducts Maintenance Fee

`getWalletBalance` deducts a maintenance fee on every call. Customers open the screen repeatedly and see their balance drop.

**Hint:** Separate balance inquiry from fee-recording commands, clarify fee timing/scope, idempotency, and transaction history. Do not invent fee policies solely during refactoring.

## 22. Completion Checklist

- [ ] I clarified whether the **use case** asks for information or intends to change state.
- [ ] I read **callers** and existing contracts rather than trusting function-name prefixes.
- [ ] I found all direct mutations, indirect mutations via repositories/events, and returned references.
- [ ] Queries do not intentionally write business state; auxiliary effects are understood and controlled.
- [ ] Commands have clear names, inputs, postconditions, errors, and return values.
- [ ] Previews are not treated as final decisions under concurrent contention.
- [ ] Command conditions and updates are protected by appropriate transactions/concurrency control.
- [ ] Retries have an idempotency strategy where business rules require.
- [ ] Internal state cannot be bypassed via snapshots or read results.
- [ ] I know which parts are pure calculations, read adapters, domain policies, commands, and orchestration.
- [ ] I **did not introduce heavy CQRS** where local query/command separation suffices.
- [ ] I have unit query tests, non-writing integration tests, command failure/concurrency tests, and contract tests.
- [ ] I distinguished behavior-preserving refactoring from bug fixes or business-rule changes.
- [ ] I reviewed APIs, events, reports, historical data, and multi-version consumers.
- [ ] After refactoring, rule ownership and change impact scope are clearer.

## 23. Conclusion

**Separating data queries from state-mutating operations clarifies API promises and write authority.** Queries let callers observe or estimate; commands express intent to act on the system and must take responsibility for invariants, contention, errors, and idempotency.

For coupons, `previewCoupon` should never consume uses; `redeemCoupon` must re-evaluate eligibility and record exactly once inside a boundary capable of protecting quotas. For in-memory objects, getters must likewise avoid accidentally granting write permission through a mutable reference. This separation does not demand complex CQRS architecture: start from **usage flows, side-effect evidence, tests, and contracts**, then choose the smallest refactoring step that genuinely addresses the risk.
