# Identifying Query Functions with Unexpected Side Effects

A screen calls `getOrder("ord-42")` to display order information. Inside the function, however, the system detects that the order is past due, automatically transitions its status to `expired`, releases inventory, and publishes an event. The caller thinks it is only **reading data**, while the actual call **changes business state**. If the browser reloads, a client retries, or a prefetch tool calls this endpoint, order expiration may occur at a time the operator did not anticipate.

This is a problem of **API and control flow**: the name and contract of the query function do not reflect the side effects it causes. A query may read from a database, call a read service, or update an internal cache; the concern is when it silently performs **business state changes, generates transactions, or causes external effects** without notifying the consumer.

This lesson belongs to the **API and Control Flow** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibility and maintainability; verify them using context, tests, and metrics; and choose appropriate refactoring techniques rather than making mechanical changes.

Key takeaway of this lesson:

> **A query call should tell the consumer what it is reading and what guarantees accompany it. If state needs to change, represent that change with a command that has an explicit name, input, result, error semantics, and retry policy.**

We will distinguish queries and commands according to **Command-Query Separation (CQS)**, identify hidden side effects in `get` functions, getters, and HTTP GET, separate querying from order expiration in TypeScript, and verify the behavior with consumer tests and error/concurrency scenarios.

## 1. Queries and commands differ in intent

An API may be called from a controller, UI, job, scheduler, or another module. Before designing a method, determine **whether the caller wants to know something or wants to change something**.

- A **Query** requests information. It returns data so the caller can make a decision or display it.
- A **Command** requests an action to be performed. It may change domain state, write data, send a request to an external system, or emit an event.

Examples:

| Intent | Suggested API name | Expected behavior |
| --- | --- | --- |
| View order details | `getOrderDetails(id)` | Read order data |
| Check whether an order is expired at a point in time | `isOrderExpired(id, asOf)` | Read and compute the result from data |
| Mark an order as expired | `expireOrder(id)` | Change status and release reservation according to the contract |
| Confirm an order | `confirmOrder(id)` | Perform a conditional state transition |
| Retrieve a list of orders | `listOrders(filter)` | Return matching items |
| Cancel an order | `cancelOrder(id, reason)` | Perform the cancellation action |

A name alone does not guarantee behavior. A function named `getOrder` can still write to a database; a function named `refreshOrder` might both read and update. **The actual contract and call flow** are the real evidence.

### 1.1. Command-Query Separation (CQS)

CQS is the principle of separating calls into two groups:

1. A **Command** changes the state of the system and should not be used as an arbitrary data query.
2. A **Query** returns data without changing business state that the caller did not ask to change.

In strict CQS, commands do not return queried data; in practical applications, a command often returns an **operation outcome** such as `confirmed`, `not_found`, `pending`, or a generated ID. What matters is that the caller understands this is **the outcome of an action**, and does not mistake it for an independent query.

Example:

~~~ts
// Query: read information.
const order = await getOrderDetails("ord-42");

// Command: request a state change.
const outcome = await expireOrder("ord-42");
~~~

Separating them this way helps readers see **which points can change data** and which points only provide information.

### 1.2. Queries do not have to be pure functions

A query can:

- Read from a database or call a read service;
- Perform joins, filtering, sorting, and compute projections;
- Read from a cache or populate an internal cache;
- Record technical metrics or access audit logs according to access policy;
- Use the current timestamp or a supplied snapshot.

Therefore, "a query has no side effects" in CQS primarily refers to **not changing business state that the consumer did not request**. Caching, metrics, and auditing can be valid technical side effects, but they must be managed so they do not unexpectedly alter semantics, consistency, or privacy.

A query that reads data over the network is still a query if the contract only promises to return data. Conversely, a pure computational function that mutates an input object still has a side effect even without I/O.

## 2. Which side effects can be surprising?

A side effect is an observable change outside the return value. Not every side effect is wrong; the problem is when **the consumer does not know about it or did not intend to request it**.

| Type of effect | Example | Risk when hidden in a query |
| --- | --- | --- |
| Writing domain state | Transitioning a pending order to expired | Reading data unexpectedly alters the workflow |
| Modifying inventory | Releasing a reservation or deducting stock | Retries may repeat operations or skew quantities |
| Financial transaction | Capturing, refunding, or authorizing payment | GET/prefetch could trigger monetary effects |
| Publishing events | `OrderExpired`, `PaymentCaptured` | Other consumers react even though the caller only wanted to read |
| Sending notifications | Email, SMS, webhook | Page reloads or retries send multiple times |
| Creating data | `findOrCreate` inserts if missing | Caller does not know reading can create records |
| Mutating input data | Calling `sort()` directly on the array passed by the caller | Other callers observe mutated state |
| Changing permissions | Extending a session or granting permissions on read | Hard to audit and locate the decision point |
| Write-capable lazy initialization | Getter creates a default row or file | Accessing a property creates data |
| Cache updates | Cache miss writes to cache | Can affect performance/consistency; usually a technical detail if controlled |

### 2.1. Distinguishing technical effects from business effects

A query may read from a database and write to a cache. If caching is an implementation detail that does not change the result, access rights, or consistency guarantees, the caller usually does not need to know. However, if caching makes data stale beyond the contract or a cache miss creates a business record, the effect becomes significant.

An endpoint that reads records may need to write an **access audit log** for security compliance. This is an intentional system effect and should be stated in the contract/architecture and tested. You should not remove auditing just to keep a query "pure."

### 2.2. Ask three questions before calling a function

1. **Does it change business state?** Does it write to an order, reservation, balance, permission, or payment status?
2. **What happens if it is called twice?** Is the result the same, are events/emails emitted twice, or is a resource released twice?
3. **Is it safe if the system calls it again automatically?** Can a browser refresh, retry middleware, scheduler, cache, prefetch, or another consumer invoke it again?

If the answers indicate a state change, consider an explicit command and an idempotency rule.

## 3. Signs that a query is hiding a command

The following names usually suggest a query:

- `get`, `find`, `load`, `list`, `search`;
- `read`, `fetch`, `lookup`;
- `is`, `has`, `can`, `count`;
- Getters such as `order.status`, `customer.profile`.

The following names usually suggest a command:

- `create`, `update`, `save`, `delete`;
- `confirm`, `cancel`, `expire`, `release`;
- `reserve`, `capture`, `refund`, `publish`;
- `send`, `approve`, `revoke`.

These are **heuristics**, not keyword-based rules. `getOrCreate` already states in its name that it may create data; `refreshCache` is a technical command; `canCancel` might only query eligibility or might place a hold if poorly designed.

### 3.1. Signs in the implementation

- A `get/find/list` method calls `save/update/delete` on a repository;
- A query calls `publish`, `sendEmail`, `capture`, or `releaseReservation`;
- A getter makes network calls or initializes a persisted object;
- An `isAvailable` function both checks and deducts inventory quantity;
- A `findOrCreate` function is used where callers expect read-only lookup;
- A query uses `Date.now()` and automatically transitions state;
- Retrying a query can create records, emit events, or repeat side effects;
- Query tests have to mock too many write collaborators;
- A controller uses HTTP GET while the underlying service mutates state.

Some cases may be intentional design, such as read-repair in distributed systems. In those cases, **naming, contracts, observability, and testing** are needed so consumers do not misunderstand.

## 4. Before refactoring: `getOrder` automatically expires orders

Suppose an order has the following statuses:

- `pending`: awaiting confirmation;
- `confirmed`: confirmed;
- `cancelled`: cancelled;
- `expired`: expired.

A `pending` order has `expiresAtMs`. When the current time is greater than or equal to the expiration time, the workflow must transition the status to `expired`, release the reservation, and record an event for other components to process.

### 4.1. Model and dependencies

~~~ts
// order-before.ts
export type OrderStatus =
  | "pending"
  | "confirmed"
  | "cancelled"
  | "expired";

export type OrderRecord = {
  id: string;
  status: OrderStatus;
  expiresAtMs: number;
  reservationId: string;
};

export interface OrderRepository {
  findById(id: string): Promise<OrderRecord | undefined>;
  save(order: OrderRecord): Promise<void>;
}

export interface InventoryReservations {
  release(reservationId: string): Promise<void>;
}

export interface EventPublisher {
  publish(event: {
    type: "OrderExpired";
    orderId: string;
  }): Promise<void>;
}
~~~

These interfaces are illustrative ports. They do not yet specify transactions, idempotency, or publishing guarantees; those will be clarified in the post-refactor command.

### 4.2. Query causing business side effects

~~~ts
// order-service-before.ts
import {
  type OrderRecord,
  type OrderRepository,
  type InventoryReservations,
  type EventPublisher,
} from "./order-before";

export class OrderServiceBefore {
  constructor(
    private readonly orders: OrderRepository,
    private readonly inventory: InventoryReservations,
    private readonly events: EventPublisher
  ) {}

  async getOrder(id: string): Promise<OrderRecord | undefined> {
    const order = await this.orders.findById(id);
    if (!order) return undefined;

    if (
      order.status === "pending" &&
      order.expiresAtMs <= Date.now()
    ) {
      order.status = "expired";
      await this.orders.save(order);
      await this.inventory.release(order.reservationId);
      await this.events.publish({
        type: "OrderExpired",
        orderId: order.id,
      });
    }

    return order;
  }
}
~~~

The name `getOrder` implies a query. Inside, however, it:

1. Reads the order;
2. Reads the system clock;
3. Changes the order status;
4. Saves the order;
5. Releases the reservation;
6. Publishes an event.

Callers cannot tell from the signature alone that viewing an order can trigger those effects.

### 4.3. Why is this dangerous?

**Reloading a page can trigger a workflow.** A client calling GET to display an order accidentally triggers expiration. A link prefetch tool or preview system can call the endpoint without intending to mutate data.

**Mid-way failures can leave partial state.** The code saves the order as expired before releasing the reservation. If `inventory.release` fails, subsequent calls see the order is already expired and skip that branch. The reservation may remain held indefinitely.

**Events may be missed or duplicated.** If release succeeds but publish fails, the system has no durable record to retry publishing. If the whole flow is retried in another way, duplicate events may be emitted.

**Uncontrolled timing.** `Date.now()` hidden inside the query makes results hard to reproduce and couples tests to the system clock.

**Hard-to-follow control flow.** One caller of `getOrder` might expect side effects, while another calling the same method for an email or report might accidentally trigger the workflow.

### 4.4. Before flow diagram

~~~mermaid
flowchart TD
    A["GET /orders/:id"] --> B["getOrder(id)"]
    B --> C["Read order"]
    C --> D{"Pending and past due?"}
    D -- "No" --> E["Return order"]
    D -- "Yes" --> F["Save status = expired"]
    F --> G["Release inventory reservation"]
    G --> H["Publish OrderExpired"]
    H --> E
~~~

A request that looks like a query actually executes an entire command workflow. **This is what must be clarified before refactoring.**

## 5. After refactoring: the query only reads, the command performs expiration

We separate the two intents:

- `GetOrderDetails`: reads the order and computes whether it has reached its expiration time, without writing state.
- `ExpireOrder`: performs the status transition, releases the reservation, and records the event through a controlled process.

The query can report `expiryState: "due"` while the stored status is still `pending`. That means **it is time for the command to process it**, not that the state has already been transitioned.

### 5.1. Query contract

~~~ts
// order-query.ts
export type StoredOrderStatus =
  | "pending"
  | "confirmed"
  | "cancelled"
  | "expired";

export type OrderDetails = Readonly<{
  id: string;
  storedStatus: StoredOrderStatus;
  expiresAtMs: number;
  expiryState: "not_applicable" | "not_due" | "due" | "expired";
}>;

export interface OrderReader {
  findDetails(id: string): Promise<Readonly<{
    id: string;
    status: StoredOrderStatus;
    expiresAtMs: number;
  }> | undefined>;
}

export class GetOrderDetails {
  constructor(private readonly orders: OrderReader) {}

  async execute(
    id: string,
    asOfMs: number
  ): Promise<OrderDetails | undefined> {
    if (!Number.isFinite(asOfMs)) {
      throw new Error("Invalid asOfMs");
    }

    const order = await this.orders.findDetails(id);
    if (!order) return undefined;

    let expiryState: OrderDetails["expiryState"] =
      "not_applicable";

    if (order.status === "expired") {
      expiryState = "expired";
    } else if (order.status === "pending") {
      expiryState = order.expiresAtMs <= asOfMs
        ? "due"
        : "not_due";
    }

    return {
      id: order.id,
      storedStatus: order.status,
      expiresAtMs: order.expiresAtMs,
      expiryState,
    };
  }
}
~~~

The query receives `asOfMs` from the caller instead of reading `Date.now()` itself. This makes the result **deterministic for a given point in time**, easy to test, and easy to reason about. An API can obtain the time from a `Clock` at the application boundary and pass it into the query.

### 5.2. Command contract

~~~ts
// expire-order.ts
import {
  type OrderRecord,
} from "./order-before";

export interface TransactionRunner {
  run<T>(work: () => Promise<T>): Promise<T>;
}

export interface LockedOrderRepository {
  findByIdForUpdate(id: string): Promise<OrderRecord | undefined>;
  save(order: OrderRecord): Promise<void>;
}

export interface ReservationRepository {
  releaseForOrder(reservationId: string): Promise<void>;
}

export interface Outbox {
  append(event: {
    type: "OrderExpired";
    orderId: string;
  }): Promise<void>;
}

export interface Clock {
  nowMs(): number;
}

export type ExpireOrderResult =
  | { kind: "not_found" }
  | { kind: "not_due" }
  | { kind: "not_pending" }
  | { kind: "already_expired" }
  | { kind: "expired" };

export class ExpireOrder {
  constructor(
    private readonly transactions: TransactionRunner,
    private readonly orders: LockedOrderRepository,
    private readonly reservations: ReservationRepository,
    private readonly outbox: Outbox,
    private readonly clock: Clock
  ) {}

  async execute(id: string): Promise<ExpireOrderResult> {
    const nowMs = this.clock.nowMs();
    if (!Number.isFinite(nowMs)) {
      throw new Error("Invalid clock value");
    }

    return this.transactions.run(async () => {
      const order = await this.orders.findByIdForUpdate(id);
      if (!order) return { kind: "not_found" };
      if (order.status === "expired") {
        return { kind: "already_expired" };
      }
      if (order.status !== "pending") {
        return { kind: "not_pending" };
      }
      if (order.expiresAtMs > nowMs) {
        return { kind: "not_due" };
      }

      const expiredOrder: OrderRecord = {
        ...order,
        status: "expired",
      };

      await this.orders.save(expiredOrder);
      await this.reservations.releaseForOrder(
        order.reservationId
      );
      await this.outbox.append({
        type: "OrderExpired",
        orderId: order.id,
      });

      return { kind: "expired" };
    });
  }
}
~~~

This is a command with a clear name and result. It performs the action only when the order is still pending and due. It uses `findByIdForUpdate` to illustrate locking/reading the required state when multiple workers process the same order.

**Transaction assumption of the example:** `orders.save`, `reservations.releaseForOrder`, and `outbox.append` participate in a single local storage transaction managed by `TransactionRunner`. If reservations live in another service, this database transaction cannot span the network call; in that case, an outbox/saga or durable workflow is needed and the release operation must be idempotent.

### 5.3. Controllers and schedulers with clear intent

Read API:

~~~ts
// GET handler: only returns data.
async function getOrderHandler(
  id: string,
  query: GetOrderDetails
) {
  return query.execute(id, Date.now());
}
~~~

Expiration worker:

~~~ts
// Scheduled job: invokes the command to process due orders.
async function expireDueOrderHandler(
  id: string,
  command: ExpireOrder
) {
  return command.execute(id);
}
~~~

In production, time should be injected via a consistent `Clock`; the GET handler snippet above uses `Date.now()` solely to illustrate the boundary. A shared `Clock` can be created at the composition root.

An endpoint to proactively expire an order, if a public/internal API is truly needed, should be an access-controlled command operation, such as `POST /orders/{id}/expire`. Automatic expiration is normally triggered by a scheduler/worker calling the command rather than having GET do it.

### 5.4. After flow diagram

~~~mermaid
flowchart TD
    A["GET /orders/:id"] --> Q["GetOrderDetails"]
    Q --> R["Read order projection"]
    R --> S["Return stored status + expiryState"]
    W["Scheduler / authorized command"] --> C["ExpireOrder.execute"]
    C --> T["Transaction + lock"]
    T --> V{"Pending and due?"}
    V -- "No" --> N["Return not_due / not_pending"]
    V -- "Yes" --> U["Save expired + release reservation"]
    U --> O["Append outbox event"]
    O --> D["Commit"]
~~~

Queries and commands may use the same data source, but they **differ in intent, contract, and authority to mutate**.

## 6. What is still allowed inside a query?

A query does not need to be restricted to a pure function. Distinguish the effects:

| Activity in a query | Usually acceptable? | Condition |
| --- | --- | --- |
| Reading a database | Yes | Read-only per contract, with authorization |
| Joining/filtering/sorting a projection | Yes | Does not mutate input or domain state |
| Reading a cache | Yes | Cache does not violate promised semantics |
| Populating an internal cache | Possibly | Implementation detail with clear consistency/locking |
| Recording technical metrics | Possibly | Does not unexpectedly fail requests or leak data |
| Access audit logging | Possibly/Required | Documented in security policy and does not alter business rights |
| Updating order status | Should not be hidden | Separate into a command or explicitly declare a side-effecting operation |
| Deducting inventory | Should not be hidden | Command with conditions, concurrency, and idempotency |
| Capturing/refunding money | Should not be hidden | Explicit financial action |
| Sending emails/webhooks | Should not be hidden | Separate command/event consumer |
| Creating a default row if missing | Should not be called a pure query | Use `getOrCreate` or an explicit command |

### 6.1. Lazy loading and getters

Getters can hide I/O:

~~~ts
class Customer {
  get profile(): Promise<Profile> {
    // Illustrative anti-pattern: property access triggers I/O.
    return this.profileRepository.load(this.id);
  }
}
~~~

Readers of `customer.profile` normally assume this accesses data already held in the object. When it calls a database, network errors and access control become hard to spot.

Represent it explicitly:

~~~ts
const profile = await profileReader.getProfile(customer.id);
~~~

Lazy loading can be a valid ORM feature within a controlled scope. However, do not let it leak into domain/application APIs where callers cannot tell **when property access will run a query**.

### 6.2. Queries that mutate input data

~~~ts
function sortOrdersByDate(orders: OrderSummary[]): OrderSummary[] {
  return orders.sort(
    (a, b) => a.createdAtMs - b.createdAtMs
  );
}
~~~

`Array.sort()` mutates the original array. Callers may be surprised to see the list order changed after calling a function simply named `sortOrdersByDate`.

If the contract requires not mutating input, use a copy:

~~~ts
function sortedOrdersByDate(
  orders: readonly OrderSummary[]
): OrderSummary[] {
  return [...orders].sort(
    (a, b) => a.createdAtMs - b.createdAtMs
  );
}
~~~

This is an in-memory side effect rather than a domain/database write, yet it can still make control flow hard to understand.

### 6.3. Queries that update a cache

A query reads the cache, and on a miss reads the database and writes to the cache. This is usually a technical optimization:

~~~text
getProduct(id)
  → cache hit: return cached projection
  → cache miss: read database
      → populate cache
      → return projection
~~~

It is acceptable if the cache is not the authoritative source and the contract specifies freshness. However, if a cache write failure causes the query to error even though data was read, or if the cache holds another tenant's data, the technical effect has impacted semantics/security and must be explicitly designed.

### 6.4. Queries with audit logging

Reading medical records, financial data, or sensitive resources may require auditing. When auditing is required, writing access logs is an intentional side effect. Clarify:

- Whether logs are written synchronously or through a pipeline;
- What happens if the audit store is unavailable;
- Whether the log must be persisted before returning data;
- Which fields are logged and which must never be exposed;
- Whether retries create duplicate records.

Not every log write violates CQS; what matters is that **its meaning and guarantees are owned and documented**.

## 7. HTTP GET and side effects

In HTTP, GET is designed for **safe** operations: the client requests a representation of a resource, not a state change on the resource. The server may still write access logs, metrics, or update caches; however, GET should not be used to cancel an order, deduct inventory, or capture payment.

Examples:

| HTTP API | Intent | Appropriate? |
| --- | --- | --- |
| `GET /orders/42` | Read order details | Yes |
| `GET /orders/42/expire` | Transition order to expired | No |
| `POST /orders/42/expire` | Request expiration command | Possible, if auth/contract fit |
| `GET /inventory/SKU-1/available` | Read available quantity | Yes, if it does not reserve/deduct stock |
| `GET /inventory/SKU-1/reserve` | Reserve inventory | No |
| `POST /inventory/reservations` | Create reservation | Possible |

### 7.1. Safe and idempotent are not the same concept

- **Safe** means the client does not request a state change on the resource via that method.
- **Idempotent** means executing the same request multiple times has the same intended effect as executing it once.

A query is usually easier to retry than a command, though a query may still write an audit log or update a cache. A command can be designed to be idempotent using an idempotency key or state checks, yet it remains a command because the caller requests a change.

### 7.2. Why GET with side effects is especially dangerous

GET can be triggered by:

- Browser prefetching;
- Link previewers/crawlers;
- Proxy/CDN caching or revalidation;
- Automatic client retries;
- Periodic monitoring/health checks;
- Users refreshing the page or opening multiple tabs.

If GET triggers a command, data-changing behavior can be executed by **an actor that had no intent to issue a command**. This is why query APIs must avoid hidden business writes.

### 7.3. Do not hide commands behind URL names or getters

`GET /account/balance?refresh=true` may sound like a query, but if it captures a payment or updates the ledger, the contract is wrong. Separate the endpoint/command clearly and enforce access control.

## 8. Retries, idempotency, and control flow

A query with side effects makes retries dangerous:

~~~text
Client calls getOrder()
  → server saves status expired
  → releases reservation
  → response is lost on the network
Client retries getOrder()
  → server does not know whether caller received the result
  → handling branch may re-run or miss unfinished work
~~~

With a command, the caller knows it is requesting an action and can send an **idempotency key** or receive an operation ID for lookup.

### 8.1. Command properties to define

- **Idempotency:** Does calling the same command again cause additional effects?
- **Concurrency:** Do two workers executing the command concurrently contend with each other?
- **Atomicity:** Which updates must commit together?
- **Failure semantics:** If a mid-step fails, what state has already occurred?
- **Retry policy:** Which errors are retryable and which require human intervention?
- **Observability:** Are there command IDs, correlation IDs, and operation statuses for investigation?

Not every command needs an idempotency key in a public API; however, for payments, reservations, and retryable workflows, an equivalent mechanism must be clearly defined.

### 8.2. Idempotency does not mean "no side effects"

`expireOrder(id)` can be designed so that:

- First call: transitions pending to expired, releases the reservation, and records an event;
- Subsequent calls: return `already_expired` without releasing or emitting an event again.

That is a command **with side effects that is safe to repeat**. It does not become a query.

### 8.3. Outbox when events must be reliable

If updating the order and writing the outbox event happen in the same database transaction, the system can ensure both commit or roll back together. A separate publisher reads the outbox and sends events to the broker; consumers must be idempotent because publishing/acknowledgment may be retried.

Do not call a message broker directly inside a transaction and assume the database and broker commit atomically. If the reservation lives in a remote service, a saga/compensation or durable workflow is required; a local transaction cannot span another system.

## 9. Naming APIs to reflect intent and guarantees

| Ambiguous name | Problem | Clearer name/contract |
| --- | --- | --- |
| `getOrder()` auto-expires | Query hides command | `getOrderDetails()` and `expireOrder()` |
| `checkInventory()` auto-reserves | "Check" leads caller to think read-only | `getAvailability()` and `reserveInventory()` |
| `findOrCreateUser()` | May insert when not found | `findUser()` and `createUser()`, or explicitly state upsert |
| `refreshPayment()` | Unclear whether querying status or retrying charge | `getPaymentStatus()` and `retryPaymentAuthorization()` |
| `isCouponValid()` marks as used | Query consumes coupon | `checkCouponEligibility()` and `redeemCoupon()` |
| `getReport()` writes file to storage | Name hides file-creation action | `renderReport()` and `storeReport()` |
| `loadProfile()` creates default profile | Load both reads and writes | `findProfile()` and `createDefaultProfile()` |

Names do not replace contracts. `redeemCoupon` must specify whether the coupon is consumed, usage limits, concurrency, and expiration errors. `getPaymentStatus` may call an external provider to read, but must not capture payment if the caller only wants to check status.

## 10. Queries and commands in application flows

A use case may combine both queries and commands; CQS does not force an entire request to be only one kind. What must be clear is **which points read and which points mutate**.

Order placement example:

~~~text
Command: PlaceOrder
  1. Query: load draft and authoritative pricing data
  2. Query: fetch tax quote
  3. Command: authorize payment
  4. Command: confirm order under valid state
  5. Command: write snapshot and outbox
  6. Consumer: send email after commit
~~~

In practice, a tax query may call an external service; a payment command may return `pending`. What matters is that the caller understands **what each step affects and when it is considered complete**.

### 10.1. CQRS is a different level of organization

**Command-Query Separation** is a principle for distinguishing the intent of a call. **Command Query Responsibility Segregation (CQRS)** is an architectural pattern that can separate the command-handling model from the query-serving model, sometimes using a separate read store.

You do not need to deploy CQRS or two databases just to fix a `get` function that mutates state. A query handler and a command handler in the same application/database can be sufficient.

### 10.2. Query projections can differ from domain aggregates

A query can return an `OrderDetailsView` with joined display data; it does not need to return the full aggregate with state-mutating methods. Projections prevent consumers from mutating internal objects.

However, if a projection reads from an eventually consistent read replica, the contract must state the lag. Do not let callers assume newly written data is immediately visible if the system does not guarantee it.

## 11. Testing that a query is truly read-only

Tests should not only verify that a query returns the right data. They must also verify that **write collaborators are not called**.

The **Vitest** snippets below are illustrative testing examples; they have not been executed against this codebase. When applying them, use your project's exact library versions, implementations, and fixtures.

### 11.1. Testing that a query does not write, release, or publish

~~~ts
// get-order-details.test.ts
import { describe, expect, it, vi } from "vitest";
import {
  GetOrderDetails,
  type OrderReader,
} from "./order-query";

describe("GetOrderDetails", () => {
  it("returns data and marks due without mutating state", async () => {
    const findDetails = vi.fn(async () => ({
      id: "ord-42",
      status: "pending" as const,
      expiresAtMs: 1_000,
    }));
    const reader: OrderReader = { findDetails };
    const query = new GetOrderDetails(reader);

    const result = await query.execute("ord-42", 1_000);

    expect(result).toEqual({
      id: "ord-42",
      storedStatus: "pending",
      expiresAtMs: 1_000,
      expiryState: "due",
    });
    expect(findDetails).toHaveBeenCalledOnce();
  });

  it("returns undefined when not found", async () => {
    const reader: OrderReader = {
      async findDetails() { return undefined; },
    };
    const query = new GetOrderDetails(reader);
    expect(await query.execute("missing", 2_000))
      .toBeUndefined();
  });

  it("rejects invalid timestamp", async () => {
    const reader: OrderReader = {
      async findDetails() {
        throw new Error("Should not be called");
      },
    };
    const query = new GetOrderDetails(reader);
    await expect(query.execute("ord-42", Number.NaN))
      .rejects.toThrow("Invalid asOfMs");
  });
});
~~~

The query only accepts `OrderReader`, with no dependency on write repositories, inventory, or an event publisher. This is a **compile-time capability restriction**; tests also verify point-in-time results. If a reader implementation secretly writes to the database inside, the adapter's contract test should catch it.

### 11.2. Testing conditional order expiration in the command

~~~ts
// expire-order.test.ts
import { describe, expect, it, vi } from "vitest";
import {
  ExpireOrder,
  type TransactionRunner,
  type LockedOrderRepository,
  type ReservationRepository,
  type Outbox,
  type Clock,
} from "./expire-order";

const pendingOrder = {
  id: "ord-42",
  status: "pending" as const,
  expiresAtMs: 1_000,
  reservationId: "res-42",
};

function makeCommand(nowMs: number) {
  const findByIdForUpdate = vi.fn(async () => pendingOrder);
  const save = vi.fn(async () => {});
  const releaseForOrder = vi.fn(async () => {});
  const append = vi.fn(async () => {});

  const transactions: TransactionRunner = {
    async run<T>(work: () => Promise<T>): Promise<T> {
      return work();
    },
  };
  const orders: LockedOrderRepository = {
    findByIdForUpdate,
    save,
  };
  const reservations: ReservationRepository = {
    releaseForOrder,
  };
  const outbox: Outbox = { append };
  const clock: Clock = { nowMs: () => nowMs };

  return {
    command: new ExpireOrder(
      transactions,
      orders,
      reservations,
      outbox,
      clock
    ),
    findByIdForUpdate,
    save,
    releaseForOrder,
    append,
  };
}

describe("ExpireOrder command", () => {
  it("expires a pending order when due", async () => {
    const test = makeCommand(1_000);
    await expect(test.command.execute("ord-42"))
      .resolves.toEqual({ kind: "expired" });

    expect(test.save).toHaveBeenCalledWith({
      ...pendingOrder,
      status: "expired",
    });
    expect(test.releaseForOrder).toHaveBeenCalledWith("res-42");
    expect(test.append).toHaveBeenCalledWith({
      type: "OrderExpired",
      orderId: "ord-42",
    });
  });

  it("does not mutate an order before expiration time", async () => {
    const test = makeCommand(999);
    await expect(test.command.execute("ord-42"))
      .resolves.toEqual({ kind: "not_due" });
    expect(test.save).not.toHaveBeenCalled();
    expect(test.releaseForOrder).not.toHaveBeenCalled();
    expect(test.append).not.toHaveBeenCalled();
  });
});
~~~

In the helper above, the fake transaction only executes the callback; it **does not simulate real rollbacks or row locks**. Unit tests verify the decision flow and calls. Atomicity, concurrency, and the outbox require integration tests against real storage/transaction implementations.

### 11.3. Testing command idempotency via state transitions

~~~ts
// expire-order-idempotency.test.ts
import { expect, it, vi } from "vitest";
import { type OrderRecord } from "./order-before";
import {
  ExpireOrder,
  type TransactionRunner,
  type LockedOrderRepository,
  type ReservationRepository,
  type Outbox,
  type Clock,
} from "./expire-order";

it("repeating the command does not release or emit an event a second time", async () => {
  let current: OrderRecord = {
    id: "ord-42",
    status: "pending",
    expiresAtMs: 1_000,
    reservationId: "res-42",
  };

  const transactions: TransactionRunner = {
    async run<T>(work: () => Promise<T>): Promise<T> {
      return work();
    },
  };
  const orders: LockedOrderRepository = {
    async findByIdForUpdate() { return current; },
    async save(order) {
      current = order;
    },
  };
  const reservations: ReservationRepository = {
    releaseForOrder: vi.fn(async () => {}),
  };
  const outbox: Outbox = {
    append: vi.fn(async () => {}),
  };
  const clock: Clock = { nowMs: () => 2_000 };
  const command = new ExpireOrder(
    transactions,
    orders,
    reservations,
    outbox,
    clock
  );

  await expect(command.execute("ord-42"))
    .resolves.toEqual({ kind: "expired" });
  await expect(command.execute("ord-42"))
    .resolves.toEqual({ kind: "already_expired" });

  expect(reservations.releaseForOrder).toHaveBeenCalledTimes(1);
  expect(outbox.append).toHaveBeenCalledTimes(1);
});
~~~

This is a test with a sequential fake repository. It does not prove protection against two concurrent workers. To guard concurrency, the implementation needs row locks/optimistic versioning or an appropriate claim mechanism; integration tests must run two competing commands and verify that only **one transition takes effect**.

### 11.4. Testing that the GET handler does not trigger a command

At the HTTP layer, you can verify that the query handler only calls the query service:

~~~ts
import { expect, it, vi } from "vitest";

it("GET handler only calls the query, not the expire command", async () => {
  const executeQuery = vi.fn(async () => ({
    id: "ord-42",
    storedStatus: "pending",
    expiresAtMs: 1_000,
    expiryState: "due",
  }));
  const query = { execute: executeQuery };

  const response = await query.execute("ord-42", 2_000);

  expect(response?.expiryState).toBe("due");
  expect(executeQuery).toHaveBeenCalledOnce();
});
~~~

This is a simple query-logic test. Real router/controller tests should verify that the GET route does not inject or call `ExpireOrder`, and does not trigger business side effects inside middleware/serializers.

## 12. Testing beyond the unit level

### 12.1. Contract tests for reader adapters

Every `OrderReader` implementation should uphold these properties:

- Reading an existing order returns the expected projection;
- A non-existent ID returns `undefined` or a not-found result per contract;
- Sensitive fields outside the projection are not returned;
- Orders, reservations, and statuses are not modified;
- Tenant scope/authorization is properly enforced;
- If reading from a replica/cache, freshness is documented.

A test can snapshot database state before and after the query to verify no business rows were modified. If audit logging is required, verify the audit log explicitly rather than asserting the database had zero writes of any kind.

### 12.2. Integration tests for commands

Test with a real database/outbox or appropriate test container:

- Transaction rolls back when releasing the reservation or appending to the outbox fails;
- With two concurrent workers, only one transitions the state;
- The outbox event is committed together with the order change;
- Publisher retries do not cause consumers to process duplicates;
- Reservation release is idempotent;
- Confirmed/cancelled orders are not expired.

### 12.3. Failure injection

A command flow can fail after performing part of the work. Test:

| Failure point | What must be verified |
| --- | --- |
| Reading order fails | No side effects |
| Saving order fails | Transaction rolls back or workflow records a state requiring handling |
| Releasing reservation fails | Order is not left expired with reservation held without retry/reconciliation |
| Appending outbox fails | Order and outbox roll back together if in the same transaction |
| Broker publish fails | Outbox record remains for retry |
| Client times out after commit | Retrying the same command does not repeat side effects |

You do not need to test every failure in one unit test. Choose boundaries with real risk and use corresponding integration/contract tests.

## 13. When can a query repair data?

Some architectures intentionally use **read repair**, **lazy initialization**, or **materialized view refresh**. They should not be banned outright, but must be distinguished:

### 13.1. Read repair in distributed systems

A query detects a stale replica and updates the copy to synchronize it. If this is an internal mechanism:

- The query contract must still return accurate results within its freshness guarantee;
- Repair must not alter authoritative business truth;
- Retries and concurrency must be safe;
- Metrics/logs for repairs must be observable;
- Callers should not rely on every query triggering a business workflow.

If repair can change an order or payment status, it is no longer a harmless read optimization.

### 13.2. Lazy initialization

A getter may create an internal cache object or initialize an internal data structure on access. If it is solely an implementation detail that does not affect domain data, it may be acceptable. However, if the getter inserts rows, allocates IDs, sends events, or creates files, consider an explicit command/initializer.

### 13.3. Materialized view refresh

A query reading a materialized view may need scheduled or command-driven refreshes. If read requests simultaneously refresh the entire dataset, it can cause locks, latency, and operational shifts. Separate:

- A query reading the view with documented freshness;
- A command/job refreshing the view;
- Metrics observing staleness/lag.

### 13.4. Auditing when reading sensitive resources

Recording audit trails can be a mandatory requirement. Specify whether auditing is synchronous or asynchronous, and whether access is blocked if auditing fails. This is an **intentional side effect**, not a license to hide other domain mutations inside queries.

## 14. Queries and commands with caching, retries, and concurrency

### 14.1. Caching can make queries non-trivial

If a query reads from cache and database:

~~~text
Query
  → cache hit
      → return snapshot
  → cache miss
      → database read
      → populate cache
      → return snapshot
~~~

Clarify:

- Does the cache key include tenant/permission scope?
- What is the TTL/freshness?
- When a command updates an order, where is the cache invalidated?
- If writing to the cache fails, can the query still return the database result?
- Can the cache return an expired state or outdated payment status?

Do not force callers to know whether a query hit the cache. Data return and freshness contracts must be stable.

### 14.2. Query retries

Pure read queries can usually be retried on transient errors, with bounded attempts and timeouts. If a query performs hidden business writes, retries can:

- Send duplicate emails;
- Create duplicate rows;
- Capture payments multiple times;
- Release reservations multiple times;
- Emit duplicate events.

That is strong evidence that **command intent is being hidden**.

### 14.3. Commands need concurrency control

Two workers might both read `pending`, both see that it is due, and both release the reservation. Use one of:

- Appropriate row locks/transactions;
- Optimistic concurrency with version numbers;
- Unique constraints/idempotency records;
- Time-bounded command claims/leases;
- Outbox and idempotent consumers.

Choose based on your actual storage and workflow. Do not simply add `if (status === "pending")` in application code and assume concurrency is handled.

## 15. Relationship to other code smells

| Code smell | Connection to queries with side effects | How to inspect |
| --- | --- | --- |
| **Long Method** | A `get` reads, checks expiration, updates, emits events, and renders | Separate query/command by intent and responsibility |
| **Large Class** | One service holds reader, writer, scheduler, and notifier | Analyze reasons to change and capabilities |
| **Duplicate Code** | Multiple queries auto-expire or release reservations under similar conditions | Move command/policy to a shared owner |
| **Feature Envy** | Query handler reads extensive internal state and mutates the aggregate itself | Consider a domain method/command on the proper owner |
| **Shotgun Surgery** | Expiration conditions duplicated across API, jobs, and UI | Centralize the decision and let callers consume the result |
| **Divergent Change** | One `getOrder` changes for queries, expiry workflow, inventory, and events | Split boundaries by reason to change |
| **Inappropriate Intimacy** | Caller reads deep entity internals and mutates private fields | Define query projections and command contracts |
| **Middle Man** | A query layer only forwards calls while its name implies side effects | Clarify the contract or remove valueless indirection |

Not every side effect requires creating a new service. If a domain aggregate owns an invariant, a command can invoke a method on the aggregate while the application service coordinates persistence/outbox. The goal is to **place effects in the right place and make them clear to callers**.

## 16. Workflow for refactoring a query with side effects

~~~mermaid
flowchart TD
    A["Detect get/find/is writing or calling services"] --> B["Trace call graph and side effects"]
    B --> C["Identify what callers think they are reading"]
    C --> D["Document current contract and failure modes"]
    D --> E{"Does it change business state?"}
    E -- "No" --> F["Keep query, clarify cache/audit/freshness if needed"]
    E -- "Yes" --> G["Separate query projection and named command"]
    G --> H["Define transaction, idempotency, concurrency"]
    H --> I["Write unit/contract/integration tests"]
    I --> J["Migrate GET/read callers to query"]
    J --> K["Migrate scheduler/action callers to command"]
    K --> L["Monitor errors, retries, and side effects post-migration"]
    F --> L
~~~

### Step 1 — Find all side effects

Trace the call graph from the API/getter to repositories, event buses, payment providers, email, inventory, file systems, and caches. Do not read only the method body; side effects can live in ORM hooks, decorators, interceptors, or lazy-loading proxies.

### Step 2 — Ask what callers actually need

Does the UI need order status? Does the scheduler need to expire orders? Does email need a snapshot? Three callers might be using the same `getOrder` while having **different intents**. Do not force them all into one method out of convenience.

### Step 3 — Define contracts and failure modes

Document outputs, timestamps, freshness, errors, access rights, and side effects. For commands, specify pre/post-conditions, retries, idempotency, and concurrency.

### Step 4 — Separate query and command

The query reads the necessary projection and can compute derived state from a supplied timestamp. The command mutates the aggregate, updates related sources, and creates outbox/events within the appropriate transaction/workflow.

### Step 5 — Migrate callers

- GET handlers, UI read models, and reports use the query;
- Schedulers, admin actions, or workflows use the command;
- Email history uses finalized snapshots instead of re-running current commands/queries.

### Step 6 — Test at the right boundaries

Unit test decisions; contract test readers/commands; integration test locks, transactions, outbox, and providers. Test retries/concurrency when effects can repeat.

### Step 7 — Observe after migration

Measure command counts, retry counts, duplicate reservation releases, duplicate events, transaction errors, and query latency. If a query still causes business writes, keep inspecting the call graph.

## 17. Metrics and evidence to examine

| Evidence/metric | Question | Limitation |
| --- | --- | --- |
| **Number of write operations in query call graph** | Does the query write domain/persistence state? | Cache/audit may be valid technical effects |
| **Number of events emitted from GET/read paths** | Do reads trigger workflows? | Audit events may be required |
| **Number of `get/find/list` methods invoking commands** | Does API intent match implementation? | Name alone is insufficient proof |
| **Retry count and duplicate side effects** | Is the query safe to call repeatedly? | Must distinguish client vs. provider retries |
| **Number of tests mocking writers when testing queries** | Does the query depend on write capabilities? | Queries may still need explicit cache/audit ports |
| **Reservation release/payment action counts** | Are effects repeating? | Needs correlation/command IDs to count accurately |
| **Rate of GETs causing domain writes** | Are HTTP safe semantics violated? | Audit/security logs must be classified separately |
| **Transaction rollbacks/partial failures** | Does the command ensure appropriate atomicity? | Local transactions do not span remote systems |
| **Outbox backlog/duplicate deliveries** | Are events emitted and handled reliably? | Eventual delivery requires idempotent consumers |
| **Read freshness/replica lag/cache hits** | Does the query return data as fresh as promised? | Do not force strong consistency on every query |
| **Co-change between queries and workflows** | Does a status change force query/report edits? | Might reflect a genuine contract change |

### 17.1. Before/after comparison of the order expiration example

| Item | Before | After |
| --- | --- | --- |
| Does `getOrder` write orders | Yes | No |
| Does `getOrder` release inventory | Yes | No |
| Does `getOrder` publish events | Yes | No |
| Current time | Hidden `Date.now()` | Explicit `asOfMs`/Clock |
| Expiration command | Hidden inside query | `ExpireOrder.execute` |
| Retries | Unpredictable due to partial effects | Clear outcome and idempotency to verify |
| Concurrency | No mechanism in old example | Lock/transaction expressed in command contract |
| Real atomicity | Not guaranteed | Depends on transaction/outbox implementation; needs integration tests |

This is a structural comparison of the example, not production measurements. After refactoring, verify that the real implementation enforces locks, transactions, and outbox as promised by the contract.

## 18. Practice scenarios

### Scenario A — `isAvailable` deducts inventory

An `isAvailable(sku, quantity)` function checks inventory and decreases the quantity to hold stock. The UI calls it when a user opens a product page.

**Hint:** Separate the `getAvailability` query from the `reserveInventory` command. Reservations need expiry, idempotency, concurrency, and clear outcomes; do not use GET to hold stock.

### Scenario B — `getCoupon` marks a coupon as used

An endpoint retrieving coupon details updates `usedAt` to prevent reuse. The coupon preview page calls this endpoint multiple times.

**Hint:** A `getCouponEligibility` query reads status; a `redeemCoupon` command consumes it atomically. If a temporary hold is needed, use a reservation command with expiry.

### Scenario C — Getter calls an external API

`customer.profile` is a getter that performs an HTTP request to fetch the profile. Templates access it multiple times.

**Hint:** Use an explicit query/service with contracted caching/freshness, avoiding hidden I/O in property access. Test call counts and network failures.

### Scenario D — `findOrCreate` in a read API

A dashboard page calls `findOrCreateSettings(userId)`, creating settings if they do not exist. Simply opening the page adds database rows.

**Hint:** Determine whether creating defaults is a business requirement or just convenience. You can return a non-persisted default projection, or use an explicit `createDefaultSettings` command. Do not let `find` hide an insert.

### Scenario E — GET sends email

A `GET /invoices/:id/send` endpoint renders an invoice and sends an email. Browser refreshes resend it.

**Hint:** Separate the invoice query, content renderer, and a `sendInvoice` command with clear status/idempotency. GET only reads.

### Scenario F — Query with mandatory audit log

Reading sensitive records must write an audit log. The team wants to remove the log because queries should have "no side effects."

**Hint:** Auditing is an intentional side effect under security policy. Keep it and clarify its guarantees, failure behavior, and data minimization; keep it separate from unrelated domain state mutations.

### Scenario G — Query populates cache

On a cache miss, `getProduct` reads the database and writes to the cache. The team wants to split it into a command because they see a write.

**Hint:** Do not be mechanical. If caching is an implementation detail, does not alter business state, and has clear freshness/consistency, keeping it as a query is fine. Test cache isolation, tenant keys, and cache write failure behavior.

### Scenario H — Scheduler calls a query to expire orders

A job runs every minute calling `getOrder` on every order to trigger expiration. After switching to a pure query, the job no longer expires orders.

**Hint:** The scheduler must call the `ExpireOrder` command or a bounded, idempotent batch command. A query can find due orders; the command performs the state transition.

### Scenario I — Timeout after the command already ran

A client calls `expireOrder`, the server commits, but the response is lost. The client retries and sees `already_expired`.

**Hint:** That can be a valid idempotent outcome. If the client needs to know whether its first attempt succeeded, return a queryable command ID/result or store an idempotency record. Do not re-run release/event emission.

### Scenario J — Query returns derived status

An order has stored status `pending`, but its expiration timestamp has passed. The UI needs to display "Past due, pending processing."

**Hint:** The query can return `storedStatus: pending` and `expiryState: due` without altering persisted status. A command/worker later expires it per workflow. Distinguish stored state from derived state.

### Scenario K — Read repair in a distributed system

A query detects a stale replica and updates the copy to sync. The team does not want to drop this mechanism.

**Hint:** Read repair can be kept as an infrastructure mechanism with clear contracts, consistency, and observability. Do not let it execute business actions like charging, cancelling, or emailing. Test concurrency, retries, and return values.

### Scenario L — Sort function mutates caller's array

`sortedOrders(orders)` calls `orders.sort()`; another component holding the same array sees the order change.

**Hint:** Use a copy, or explicitly document mutation if callers actually require it. For pure queries/transforms, do not mutate inputs.

## 19. API and control-flow review checklist

- [ ] Method names reflect **read vs. mutate intent**.
- [ ] Call graph traced through repositories, event buses, payments, inventory, email, caches, and ORM hooks.
- [ ] Queries do not silently change business state.
- [ ] Getters/properties do not hide I/O or create data unbeknownst to callers.
- [ ] Queries do not mutate inputs or shared objects outside the contract.
- [ ] If caching is used, freshness, tenant scope, and failure behavior are defined.
- [ ] Mandatory audit logging is preserved and documented as an intentional side effect.
- [ ] Commands have clear names, inputs, outputs/statuses, and failure semantics.
- [ ] Retries, idempotency, concurrency, and transactions are considered according to impact.
- [ ] GET is not used to request resource mutations.
- [ ] Queries accept deterministic timestamps/snapshots when deterministic results are needed.
- [ ] Commands and queries have separate contract tests.
- [ ] Integration tests verify locks, transactions, outbox, and providers when needed.
- [ ] Historical snapshots are not accidentally recomputed using current state/policies.
- [ ] Callers do not need to know implementation details to avoid hidden side effects.
- [ ] Metrics for retries, duplicate events, writes from read paths, and freshness are properly observed.

### Key takeaways

**A query function may read a database, call a read service, or update an internal cache, but it must not silently perform a business state change that the caller thinks it did not request.** Distinguish queries and commands by intent, trace side effects across the entire call graph, and clarify results, errors, timing, retries, and concurrency. In the order example, `GetOrderDetails` only returns stored status and whether it is due; `ExpireOrder` transitions the state, releases the reservation, and writes to the outbox under the appropriate transaction/workflow. Verify with tests confirming the query never invokes writers, the command behaves idempotently, and integration tests protect atomicity/concurrency. **Good APIs let callers understand what can change simply by reading the name and contract.**
