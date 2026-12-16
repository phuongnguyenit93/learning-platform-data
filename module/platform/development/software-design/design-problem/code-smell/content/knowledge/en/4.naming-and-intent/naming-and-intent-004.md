# Detecting Function Names That Hide Side Effects or Actual Results

A function name is part of the interface readers use to predict what happens when the function is called. Seeing `calculateTotal()`, we normally expect it to compute a value. Seeing `reserveInventory()`, we expect inventory reservation to change system state. If `calculateTotal()` silently reserves stock, deducts loyalty points, or publishes an event, the function name hides a crucial part of its behavior.

In the **Naming and Intent** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, the goal is not merely choosing short, readable names. Learners need to recognize when **the name, return value, and side effects do not tell the same story**. This is a design signal that can lead callers to misuse an API, cause tests to miss cases, trigger errors on retries, or make refactoring unsafe.

A misleading name is a **code smell to verify through context**, not proof that the function is definitely buggy. Sometimes the API already has a clear contract, follows a system convention, or the side effect is an inconsequential internal detail. Read the implementation, callers, tests, and contract before deciding to rename, split the function, or change behavior.

## 1. What is a function name promising?

Callers typically infer at least four things from a function's name and signature:

| Aspect | Caller's question | Example expectations |
| --- | --- | --- |
| **Intent** | Does the function answer a question or perform an action? | `isEligible()` sounds like a check; `enroll()` sounds like registration. |
| **Result** | What does the function return, and with what meaning? | `findUser()` may find nothing; `calculateFee()` should yield a fee. |
| **Side effects** | Does calling it mutate state or trigger other systems? | `reserveSeat()` changes seat availability; `getSeatInfo()` usually only reads. |
| **Failure and timing** | Can it throw, return a failure state, wait on I/O, or run asynchronously? | `requireUser()` may throw when missing; a `Promise`-returning function needs `await` where appropriate. |

A good name lets users form expectations **accurate enough for safe usage**. It cannot and need not contain the full specification. For instance, `loadCustomer()` might query a database or hit a cache; that name does not necessarily promise a pure function. However, if it also creates a new customer when none is found, that business effect should be reflected in the name or contract.

### Distinguishing three kinds of "effects"

The term *side effect* is often used broadly, so evaluations should specify what is being examined:

1. **Business state changes:** updating an order, charging money, consuming a coupon, reserving stock, mutating fields on an object held by the caller. These effects are especially surprising when hidden under `get` or `check`.
2. **External interactions and operational effects:** network calls, logging, sending notifications, pushing messages, recording metrics. Some operations may not alter business state yet still carry cost, failure modes, latency, or observable output.
3. **Internal implementation state:** memoization, purely internal caches, optimization counters. Not every internal mutation needs to go into the name; clarify it only when it affects the contract, such as data freshness, thread safety, resources, or results.

A database read **is not a pure computation** because it involves I/O and can fail, yet it is also **not equivalent to a write operation**. When saying "the preview function has no business side effects", verify specifically that it does not reserve inventory, create transactions, or invalidate coupons.

## 2. Common name-behavior mismatches

| Misleading name/call | Hidden actual behavior | Why is it dangerous? | Options to consider |
| --- | --- | --- | --- |
| `getCustomer(id)` | Creates a new customer if missing | A lookup operation can generate data and emit events | Consider `findOrCreateCustomer()` or split `find` and `create`. |
| `isCouponValid(code)` | Marks the coupon as used | Callers intending only to check accidentally consume the coupon | Separate `checkCouponEligibility` from `redeemCoupon`. |
| `calculateInvoiceTotal()` | Writes invoice, finalizes amount, and emits event | Repeated calls for display can create duplicate records | Separate calculation from issuance, or use an action name. |
| `validateProfile(profile)` | Normalizes and mutates the input object in place | Callers assume the object stays untouched after validation | Separate `normalizeProfile` and `validateProfile`, or document mutation. |
| `findOrders()` | Returns only the first order | Plural name makes callers expect a collection | Rename to `findFirstOrder()` or return a list. |
| `isPaymentSuccessful(id)` | Returns string `"pending"`, `"paid"`, or `"failed"` | An `if (...)` check can misbehave since non-empty strings are always truthy | Name it `getPaymentStatus()`, use an explicit status type. |
| `deleteAccount(id)` | Only transitions account to a suspended state | Callers assume data was deleted | Use `deactivateAccount()` or `softDeleteAccount()` per contract. |
| `getFreshPrice()` | Returns a cached copy potentially minutes old | Result fails freshness expectations | Name it `getCachedPrice()` or define an explicit freshness policy. |

Names in this table are merely **prompts to ask questions**. A `getOrCreate()` API can be completely valid if the business requires that behavior and concurrency is handled properly. The problem occurs when **callers have no basis to know an important effect will happen**.

### Reading names by verb

- `get`, `find`, `list`, `read`, `preview`, `calculate`, `check`, and `is` typically create an expectation of observation/computation. Inspect carefully if the implementation contains `insert`, `update`, `delete`, `reserve`, `charge`, `publish`, or `send`.
- `create`, `save`, `update`, `reserve`, `redeem`, `charge`, `submit`, `send`, and `archive` usually express actions. The name alone is not enough to show what they **return**, whether they are idempotent, or what they do on failure.
- `process`, `handle`, `do`, `execute`, and `manage` are too generic when they do not show the kind of work. In a handler/controller context, `handle` can still fit; then the type, route, event, and contract must clarify the function.

Do not convict solely by prefix. For example, `getRemoteConfig()` legitimately makes a network call; what matters is whether **the external behavior falls within what callers understand and accept**.

## 3. Real-world case: "preview total" also reserves stock and consumes a coupon

Suppose an e-commerce app has a screen where buyers **preview the total** before placing an order. The assumed rule is: line-item subtotal equals `unitPriceVnd × quantity`; a coupon subtracts an amount in VND without making the final total negative. During preview, the system **must not reserve inventory or consume the coupon**.

Yet in the existing TypeScript code:

```ts
type CartItem = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

type Cart = Readonly<{
  id: string;
  items: readonly CartItem[];
}>;

interface Inventory {
  reserve(cartId: string, items: readonly CartItem[]): Promise<void>;
}

interface Coupons {
  redeem(code: string, cartId: string): Promise<number>;
}

async function getCartTotalVnd(
  cart: Cart,
  couponCode: string | undefined,
  inventory: Inventory,
  coupons: Coupons
): Promise<number> {
  await inventory.reserve(cart.id, cart.items); // Writes inventory state

  const subtotal = cart.items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity,
    0
  );
  const discount = couponCode
    ? await coupons.redeem(couponCode, cart.id) // Consumes coupon
    : 0;

  return Math.max(0, subtotal - discount);
}
```

The name `getCartTotalVnd` leads callers to believe this is a **price-reading** operation. In reality, the function:

1. Reserves inventory, potentially affecting other buyers' ability to order.
2. Consumes the coupon, potentially causing the next call to lose the discount.
3. Only then returns a number.

Imagine the UI calling this function whenever item quantities change or on page reload. A seemingly harmless action can repeatedly reserve stock or exhaust coupon uses. Furthermore, if `redeem` fails after `reserve` succeeds, the system may leave inventory reserved even though no total was returned.

**This is both a naming problem and potentially a responsibility-boundary and transaction problem.** Merely renaming it to `getAndReserveCartTotalVnd` is more honest, yet still fails the product need for a non-mutating preview operation.

### 3.1. Isolating side effects before fixing

A quick analysis method is to tabulate statements in execution order:

| Step | Read or write? | Affected target | What callers must know |
| --- | --- | --- | --- |
| `inventory.reserve(...)` | Write | Inventory / reservation | May lock resources; risks duplication or partial failure. |
| `items.reduce(...)` | Computation | In-place input data | Behavior can be preserved when extracted into a pure function. |
| `coupons.redeem(...)` | Write | Coupon state or usage count | Must not be called in preview if contract requires read-only. |
| `return Math.max(...)` | Return result | Caller | Final value depends on the two write operations performed. |

Further points to verify: do `reserve` and `redeem` actually write or only simulate? Are they idempotent? Does the system have timeouts, retries, transactions, or compensating actions? Answers must come from implementations, contract docs, and tests—not guesses from interface names.

### 3.2. Redesigning boundaries: price preview vs. order confirmation

One way to organize this is separating **pure calculation**, **discount eligibility lookup**, and **confirmation action**. Below is an illustrative core; actual order confirmation logic also requires transactions, consistency, and duplicate-submission protection.

```ts
function calculateSubtotalVnd(items: readonly CartItem[]): number {
  return items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity,
    0
  );
}

// Grant read-only capability to the preview step.
interface CouponQuoteReader {
  previewDiscountVnd(code: string, cart: Cart): Promise<number>;
}

async function previewPayableTotalVnd(
  cart: Cart,
  couponCode: string | undefined,
  coupons: CouponQuoteReader
): Promise<number> {
  const subtotal = calculateSubtotalVnd(cart.items);
  const discount = couponCode
    ? await coupons.previewDiscountVnd(couponCode, cart)
    : 0;

  return Math.max(0, subtotal - discount);
}

interface InventoryReservation {
  reserve(cartId: string, items: readonly CartItem[]): Promise<void>;
}

interface CouponRedemption {
  redeem(code: string, cartId: string): Promise<void>;
}

// Part of the checkout flow, not a preview function.
async function reserveInventoryAndRedeemCoupon(
  cart: Cart,
  couponCode: string | undefined,
  inventory: InventoryReservation,
  coupons: CouponRedemption
): Promise<void> {
  await inventory.reserve(cart.id, cart.items);
  if (couponCode) {
    await coupons.redeem(couponCode, cart.id);
  }
}
```

The parameter types and names now communicate intent much better:

- `calculateSubtotalVnd` uses only input data to compute merchandise subtotal, touching no I/O.
- `previewPayableTotalVnd` may read coupon information from an external system, yet **is not granted capability to reserve inventory or consume coupons**. The word `preview` emphasizes provisional results and read-level usage.
- `reserveInventoryAndRedeemCoupon` clearly states both write operations; it does not pretend to be a price getter.

This is an API-level design example. **Do not copy a two-step write flow verbatim into production and assume it is safe.** If reserving succeeds and redeeming fails, consistency must be handled via appropriate transactions, idempotency keys, outbox/saga, or compensation depending on the architecture. Before finalizing the order, the system must **re-verify price, coupon validity, and inventory** because data at preview time may have changed.

### 3.3. Tests must catch mismatches between name and behavior

Testing the numeric result is necessary but **not sufficient**. A test asserting only that `getCartTotalVnd(...)` returns 350,000 VND can pass while the function silently reserves stock and consumes coupons.

With the separated API, we can test both the result and that **no write operations occurred**:

```ts
import { expect, it, vi } from "vitest";

it("preview does not reserve inventory or consume coupon", async () => {
  const cart: Cart = {
    id: "cart-42",
    items: [{ sku: "BOOK", unitPriceVnd: 200_000, quantity: 2 }],
  };

  const reserve = vi.fn();
  const redeem = vi.fn();
  const previewDiscountVnd = vi.fn().mockResolvedValue(50_000);

  const amount = await previewPayableTotalVnd(
    cart,
    "SAVE50",
    { previewDiscountVnd }
  );

  expect(amount).toBe(350_000);
  expect(previewDiscountVnd).toHaveBeenCalledWith("SAVE50", cart);
  expect(reserve).not.toHaveBeenCalled();
  expect(redeem).not.toHaveBeenCalled();
});
```

At the unit-test level, the two spies `reserve` and `redeem` are not even passed into `previewPayableTotalVnd`, illustrating **access restriction** via interfaces. In integration tests, you also need to verify **actual inventory and coupon state remain unchanged** after calling the preview endpoint; checking isolated spies alone does not prove the whole system lacks indirect write paths.

Additional cases to include: no coupon, invalid coupon, coupon reader service error, multiple line items, discount exceeding subtotal, reservation retries, and partial confirmation failures. Test selection must come from real business contracts.

## 4. Names that hide **results** even without mutating state

Some functions have no significant side effects, yet their names still mislead callers about **the type or meaning of the return value**.

### 4.1. Boolean name returning a multi-value status

Example:

```ts
type PaymentStatus = "pending" | "paid" | "failed";

function isPaymentSuccessful(orderId: string): PaymentStatus {
  // Read status from an available source, illustrative example.
  return paymentStatuses[orderId];
}

if (isPaymentSuccessful("order-1")) {
  // Wrong: "pending" and "failed" are non-empty strings, also truthy.
  releaseGoods();
}
```

A name starting with `is` makes readers expect a `boolean`, yet the function returns `PaymentStatus`. In JavaScript/TypeScript, non-empty strings are *truthy* if used directly in a condition. Type annotations catch some bugs when proper type checking and linting exist, yet they do not replace accurate naming.

How to improve it:

```ts
function getPaymentStatus(orderId: string): PaymentStatus {
  return paymentStatuses[orderId];
}

function isPaymentSuccessful(orderId: string): boolean {
  return getPaymentStatus(orderId) === "paid";
}

if (isPaymentSuccessful("order-1")) {
  releaseGoods();
}
```

The two names now correspond to two distinct return types: **getting status** and **answering true/false**. In a real system, `releaseGoods` also needs idempotency protection and transactional guards against duplicate payment callbacks.

### 4.2. "Find", "get", and not-found cases

Consider the function:

```ts
function findCustomer(id: string): Customer {
  const customer = customers.find((c) => c.id === id);
  if (!customer) throw new Error("Customer not found");
  return customer;
}
```

Under many conventions, `find` suggests a result may be absent, whereas throwing might fit `requireCustomer` or `getCustomerOrThrow` better. However, that is **not a universal rule**: a codebase can use `find` with exceptions as a documented contract. What matters is whether callers can accurately predict behavior from **name + types + docs + local convention**.

Two transparent choices:

```ts
function findCustomer(id: string): Customer | undefined {
  return customers.find((c) => c.id === id);
}

function requireCustomer(id: string): Customer {
  const customer = findCustomer(id);
  if (!customer) throw new Error("Customer not found");
  return customer;
}
```

Changing from "throw error" to "return `undefined`" is a **contract change** for callers. If compatibility must be preserved, keep the old behavior and rename/introduce the new API with a migration plan; do not treat all such edits as pure refactoring.

### 4.3. Plural names, units, and result scope

A `listOrders()` function returning only the first order, `calculatePrice()` returning **USD** while callers assume **VND**, or `getLatestReport()` returning yesterday's cached copy can all cause bugs even when internal logic is consistent.

Names like `findFirstOrder()`, `calculateTotalVnd()`, and `getCachedReport()` can help, yet stronger guarantees are sometimes needed: **unit-aware data types**, explicit freshness metadata, or modeling missing data explicitly. Names are one layer of defense; types and tests handle verification.

## 5. Why misleading names easily spread into other code smells

Misnaming rarely stands alone. It can mask an improper responsibility boundary:

| Related code smell | Relationship with misleading names | Diagnostic question |
| --- | --- | --- |
| **Long Method** | A long `calculate` function both computes and reads/writes multiple sources, making effects hard to notice. | Can pure computation and I/O operations be extracted with distinct names? |
| **Large Class** | A "manager" class holds read, write, and notification operations with generic method names. | Which responsibilities genuinely belong to this class, and which can move elsewhere? |
| **Duplicate Code** | Multiple `validate` functions repeat logic, yet some also normalize or mutate state. | Do they share the same contract or only look similar on the surface? |
| **Feature Envy** | `getFinalPrice` reads and modifies data across multiple other objects, signaling misplaced behavior. | Who owns the rules and invariants the function is changing? |
| **Shotgun Surgery** | An order-confirmation call triggers side effects across many classes; policy changes touch many files. | Can orchestration be centralized and command boundaries made explicit? |

The presence of a code smell **does not automatically mandate Extract Method or Move Method**. First determine contracts, data, and risk. Refactoring aims to improve responsibilities and maintainability **while preserving promised behavior**. If fixing buggy behavior or changing business rules, clearly separate *bug fix* from *requirement change* to write appropriate tests.

## 6. How to check whether a name hides side effects

When encountering a suspect name, run a small, evidence-based investigation:

**Step 1 — Write down expectations from the caller's perspective.** Looking only at the name, signature, and call sites, write a short sentence: "What does this function return? What state might it change? How do failures happen?" If two people interpret it differently, that signals a contract needing clarification.

**Step 2 — Trace the implementation and indirect calls.** Look for operations like `save`, `update`, `delete`, `reserve`, `redeem`, `charge`, `publish`, `send`, mutating passed-in objects, writing global state, using clocks/randomness, or calling external services. Check **helper methods too**: a helper named `normalize` might hide a database write.

**Step 3 — List observable effects.** Distinguish business state changes, external interactions, and internal caches; note operation order, error handling, and repeatability. An HTTP retrieval function performs I/O yet is not automatically a command.

**Step 4 — Inspect callers and contracts.** Find places where the function is called repeatedly for display, condition checks, retries, cron jobs, callbacks, or transactions. Confirm what callers rely on, including `null/undefined`, exceptions, currency units, and async state.

**Step 5 — Gather evidence via tests and metrics.** Unit tests verify results and interactions; integration tests check record counts, reservations, events, or charge counts. Logs/traces and metrics can detect repeated calls or growing records triggered by a "preview" screen.

**Step 6 — Pick the smallest change that resolves the misunderstanding.** Sometimes only a rename and contract update are needed. Sometimes splitting query/command or changing return types is needed, requiring clear tests, migration, and review scope.

### Reading diffs and tests to spot hidden side effects

Do not draw conclusions solely from line counts or static-analysis thresholds. Ask:

- Does the test assert only the returned amount, or does it also verify **database, queues, inventory, and coupons** stayed unchanged during preview?
- If the same call executes **twice**, is the state after the second call different? Is that difference allowed by the contract?
- If the call fails **midway**, which side effects already occurred and how are they recovered?
- If the caller omits `await` or only inspects truthiness, does the operation still execute or get misinterpreted?
- Can a reviewer spot key behavior by reading **names, types, and a caller snippet** without digging through many layers?

In particular, **a "produces no side effects" test is a business assertion**: explicitly specify which states must remain untouched. Avoid over-tightly testing trivial implementation details like call counts on a pure internal helper.

## 7. Choosing the right refactoring direction

Not every inaccurate name should be solved with a single technique.

| Situation after investigation | Improvement direction | What to preserve/verify |
| --- | --- | --- |
| Behavior is right, name misrepresents result or effect | **Rename Function/Method** and update API description | Preserve results, side effects, errors, and caller compatibility. |
| Function both computes and writes data; callers need two separate purposes | **Extract Function**, split query/command with clear access limits | Promised business cases and side effects remain intact; add tests for new API. |
| Function returns overly generic type like `string` or `number` causing unit/state confusion | Clarify return type, enum/value object, or unit-suffixed name | Controlled contract transition if public types change. |
| Side effects belong to another object/service | Consider **Move Method**, centralize orchestration under rightful owner | Invariants, transactions, concurrency, and cross-boundary call costs. |
| Same check written in many places, each with different extra effects | Separate pure logic before extracting common parts | Do not accidentally merge two different policies or effect types. |
| Public API already used by many clients under the old name | Add clear new API, mark old as deprecated, migrate callers gradually | Compatibility, migration docs, and rollback capability. |

### When is renaming enough?

If `updateLastSeenAt()` genuinely only updates the last-seen timestamp, renaming from `checkActiveUser()` to a name stating the effect may suffice **if callers were already supposed to perform that update**. Confirm with tests and update all call sites.

If the requirement is "only check whether the user is active", then renaming a state-writing function **does not solve the problem**; design a safe read path instead. Distinguish "name misdescribes right behavior" from "behavior does not fit the need" before editing.

### Command–Query Separation is a guideline, not an absolute decree

A useful design rule is separating **queries** (returning information without mutating business state) from **commands** (performing changes). This helps predict effects and write tests.

However, commands **can validly return results**, such as `reserveSeat()` returning `reservationId` or `createOrder()` returning the new order. Name both the **action** and the **meaning of the return value** clearly instead of forcing every command to return `void`. Also, method-level Command–Query Separation **differs** from architectural CQRS; you do not need to build separate read/write systems just to fix a function name.

## 8. Edge cases requiring judgment

**Getters with lazy loading or caching.** `getSettings()` might initialize a cache on first call. If it is purely a stable internal detail and does not change business behavior, `getSettings` can still be appropriate. If caching causes stale results, thread-safety issues, or expensive network calls, clarify the policy and verify.

**Checking functions that write logs.** `isEligible()` writing logs or metrics is not automatically a smell worth fixing; operational logging can be acceptable. Yet if it sends notifications, writes mandatory audit records, or alters approval state, it cannot be treated as a harmless check.

**`validate` functions that both normalize and check.** If the API intentionally returns a **new normalized copy**, `parseAndValidate` or `normalizeAndValidate` with a clear return type can suffice. If it mutates the input object in place without callers knowing, consider a pure function returning a new instance or explicitly document the mutating contract.

**Functions with retries.** A read query with retries is usually fairly safe, whereas operations like `chargePayment()` or `redeemCoupon()` require idempotency and timeout-resolution mechanisms. Naming something accurately as "charge" does not automatically guarantee business safety on retry.

**Framework-dictated names.** A handler `handle(event)` may not describe every effect if viewed out of context, yet inside `PaymentCapturedHandler` or a clearly named route, context can suffice. Avoid renaming against framework conventions just to follow a rigid naming rule.

**Changing behavior during a rename.** Changing `getUser()` from "create if missing" to "return `undefined`" is a contract change, not merely Rename Method. Write tests demonstrating the intended difference and plan caller updates.

## 9. Scenario exercises

### Scenario A — "check inventory"

```ts
async function isItemAvailable(sku: string): Promise<boolean> {
  const item = await inventory.findBySku(sku);
  if (!item || item.availableQuantity < 1) return false;

  await inventory.decreaseAvailable(sku, 1);
  return true;
}
```

**Questions:** What does the name suggest? What additional side effect does the function perform? What could happen if two callers check before rendering a "Buy" button? If the business needs to both check and reserve one item, how should the API be named and bounded?

**Hint:** `isItemAvailable` suggests a question returning a `boolean`. In reality it also decrements `availableQuantity`, potentially depleting stock just from viewing or repeated checks. For the read path, use `checkAvailability` or `getAvailability` without writing state. For ordering, use `tryReserveItem` with a clear result contract and atomic reservation mechanics; **do not split check then decrease into two unsynchronized operations under concurrency**.

### Scenario B — "save profile"

```ts
async function saveProfile(profile: Profile): Promise<boolean> {
  await database.updateProfile(profile);
  await email.sendWelcomeMessage(profile.email);
  return true;
}
```

**Questions:** Is `saveProfile` descriptive enough? What effect is likely to surprise callers? Does merely renaming it to `saveProfileAndSendWelcome` solve every problem?

**Hint:** Sending a welcome email on profile save can be surprising, especially on repeated profile updates. Renaming clarifies it, yet you still need to verify policy (send only on creation or every update), handle email failure after database commit, and guard against duplicate sends on retry. Responsibilities can be separated and events emitted per business rules, using outbox/idempotency where appropriate. Do not arbitrarily remove the email if it belongs to the current contract.

### Scenario C — "actual result"

```ts
function isActiveAccount(account: Account): string {
  return account.status; // "active" | "suspended" | "closed"
}
```

**Question:** What problem exists even though the function writes no data?

**Hint:** `isActiveAccount` implies a boolean yet returns a string status. Choose `getAccountStatus` if the status enum is needed, or return `account.status === "active"` with type `boolean` if a predicate is needed. Tests must cover `suspended` and `closed` to prevent truthiness bugs.

## 10. Checklist for reviewing function names and side effects

When reading a method or PR involving naming, check in order:

1. **Does the name reflect true intent?** Can callers tell whether it observes, computes, or executes a command?
2. **Does the return value match the name?** Are boolean, collection, single record, optional, status, currency unit, or timestamp clear?
3. **Are there unmentioned side effects?** Database writes, stock reservation, charges, emails/events, input mutation, or global state changes?
4. **Are there indirect effects?** Have inner helpers/services and mid-execution failure paths been checked?
5. **Do callers rely on wrong assumptions?** Are there calls for previewing, re-rendering/retrying, ignoring results, or treating strings as booleans?
6. **Do tests protect the right contract?** Are both return values and external state, edge cases, failures, and retries tested?
7. **Is the improvement scope right?** Renaming, separating query/command, changing types, or fixing behavior should be categorized, tested, and reviewed distinctly.
8. **Have context and cost been weighed?** Do not mechanically split every getter or rename everything by a prefix list; prioritize real confusion and maintenance risk.

**Key takeaway:** A function can return the exact right value and still be a source of bugs because **its name hides what it changes**. Conversely, a non-mutating function can still be dangerous if its name promises one kind of result while returning another. Accurately spotting gaps between **name, contract, result, and side effects** is the first step toward small, test-backed, responsibility-aligned refactorings without mechanical edits.
