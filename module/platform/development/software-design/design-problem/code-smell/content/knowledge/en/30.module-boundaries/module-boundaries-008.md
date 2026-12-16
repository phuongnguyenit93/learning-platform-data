# Verifying Dependency Direction and Change Scope After Refactoring

A refactoring is considered to have improved module boundaries when **dependency direction becomes clearer, public contracts are preserved, and future changes propagate only to components with a related reason to change**. Merely moving files into different folders or adding extra interfaces does not prove boundaries are sound. You must verify who imports whom, who owns each rule, which contracts callers depend on, and what must change when a policy changes.

A **module boundary** is the border between groups of code with relatively independent responsibilities and authority to change. In a modular monolith, modules can run inside the same process and deploy together while still keeping their APIs, dependency directions, and internal data separate. In multi-service systems, boundaries also involve networking, versioning, and communication reliability; do not assume every module needs to become a microservice.

Within the **Module Boundaries** chapter of the Code Smell module, this lesson focuses on **verifying dependency direction and change scope after adjustments**. It connects with Shotgun Surgery, Divergent Change, Feature Envy, Message Chains, and Inappropriate Inheritance: a module may know too much about another module's internal structure, depend backward on infrastructure, or force small changes to touch multiple modules together.

After this lesson, you will be able to:

- Distinguish **dependency direction**, **runtime call flow**, and **data/rule ownership**.
- Read dependency graphs to spot circular dependencies, inverted dependencies, and leaked internal APIs.
- Identify which module owns a contract, which module merely consumes it, and where concrete implementations may be wired.
- Use before/after TypeScript examples to decouple checkout orchestration from Order, Inventory, and Notification modules.
- Verify boundaries with static architecture tests, contract tests, integration tests, and change-impact analysis.
- Evaluate post-refactoring impact using change history, dependency graphs, and concrete change scenarios.

## 1. Module Boundaries Are Not Just Folder Structure

A folder named `orders/` does not guarantee a well-bounded module. If external code can import every file inside it, query tables directly, mutate state, or call internal classes, that folder is mostly **file organization**.

A module with verifiable boundaries typically has:

1. **Clear responsibilities and vocabulary:** the module owns a meaningful group of domain rules or capabilities.
2. **Intentional public API:** consumers know which operations and data types are supported; implementations can change internally.
3. **Data ownership:** the module governs how data within its scope is created, validated, and modified.
4. **Defined dependency direction:** which modules may import which, and how external dependencies cross ports/adapters.
5. **Testability:** public contracts, internal rules, and inter-module coordination can be verified appropriately.
6. **Explainable change scope:** when a policy changes, every module requiring edits has a related reason.

### Example of Superficial vs. Real Boundaries

```text
Folders only:
src/
  orders/
    Order.ts
    OrderService.ts
  inventory/
    Inventory.ts
    InventoryService.ts

Yet everywhere imports internal files:
orders/OrderService -> inventory/InventoryRepository
inventory/InventoryService -> orders/Order
api/OrderController -> orders/Order + inventory/InventoryTable

Real boundaries:
checkout/       -> Orders public contract
checkout/       -> Inventory public contract
notifications/  -> published event contract
bootstrap/      -> wires implementations and adapters
```

What must be verified is **whether modules can change internally without forcing consumers to know that internal structure**. Folder names, file counts, or class counts cannot answer that.

## 2. Three Graphs to Distinguish

When evaluating boundaries, do not collapse all arrows into one concept.

### 2.1. Source Dependency Graph

This graph shows which module imports types, functions, classes, or packages from which other module. It affects compilation, reuse, circular dependencies, and the edit scope when an API changes.

Example:

```text
checkout  ---> orders/public
checkout  ---> inventory/public
notifications ---> orders/events
bootstrap ---> checkout, orders, inventory, notifications, adapters
```

An arrow means **the module on the left needs contracts/types provided by the module on the right**. This graph does not necessarily describe runtime call order.

### 2.2. Runtime Call Graph

A use case might execute in this sequence:

```text
HTTP request
  -> Checkout.PlaceOrder
    -> Inventory.reserve
    -> Orders.create
    -> Outbox.append(OrderPlaced)
  -> HTTP response

Later:
Outbox dispatcher
  -> Notifications.consume(OrderPlaced)
```

Runtime flow shows **who calls whom and when**. It can pass through an interface whose source dependency points in the opposite direction via Dependency Inversion.

### 2.3. Data Ownership — Who Owns Data and Invariants?

Orders owns order status and its transition rules. Inventory owns available stock and reservations. Notifications owns turning events into notifications. Checkout orchestrates the use case yet should not directly edit those other modules' tables.

A module may call another module's API **without owning that other module's data**. This distinction is critical to avoid direct table access or sharing mutable entities across boundaries.

| Perspective | Question | Evidence |
| --- | --- | --- |
| Source dependency | Who imports whose modules/types? | Import graphs, package exports, build config |
| Runtime call | Who calls whom, in what order? | Traces, call stacks, integration tests |
| Data ownership | Who is allowed to create/mutate invariants? | Command APIs, repository owners, schemas/write paths |

A good refactoring must be **sound from all three perspectives**. A static graph cannot prove runtime flow works; a runtime trace cannot prove source dependencies are not inverted; a narrow API cannot guarantee data is not modified directly via SQL.

## 3. Dependency Direction: Consumers Need Contracts, Not Internal Details

A pragmatic principle of modular architecture is that **consuming modules depend only on public contracts provided by owning modules**. They should not import internal files or know how the other module stores data.

In our example:

- Checkout needs to know how to reserve stock and create orders.
- Checkout does not need to know which table Inventory stores stock in.
- Notifications needs to know the schema of order-created events.
- Notifications does not need to import the `Order` aggregate to read every internal field.
- Orders does not need to import Notifications to send emails directly.
- Bootstrap is allowed to know concrete implementations to wire them up.

### Dependency Direction Does Not Equal Call Order

Suppose `Checkout` calls `Inventory.reserve()`. `Checkout`'s source code imports `Inventory/public`, so the dependency points from Checkout to Inventory. At runtime it also calls Inventory. However, if Inventory needs to emit an event, it does not need to import Checkout or Notifications; it can publish an event contract owned by Inventory itself or via an outbox.

In another system, a port might sit on the consumer side. For example, `Orders` defines an `OrderRepository` port, and a database adapter implements it. The adapter's source dependency points toward the port, whereas runtime calls from Orders invoke the injected implementation. **Dependency direction and runtime call direction can differ.**

### Dependency Inversion Does Not Mean Creating an Interface for Every Class

A port is valuable when it represents **a boundary with an independent reason to change**: a database, message broker, payment provider, or another module. An interface with only one stable internal implementation, providing no clear dependency-control or testability benefit, may simply add ceremony.

Do not create an interface for every method just to make diagrams look "inverted." Start by asking: **what contract does the consumer need, and who should own that contract?**

## 4. Example Contracts: Checkout Placing Orders and Reserving Stock

We use a commerce modular monolith with four modules:

- **Checkout:** owns the order-placement use case and coordinates stock reservation and order creation.
- **Inventory:** owns available stock, reservations, and hold expirations.
- **Orders:** owns the order aggregate, statuses, and order data.
- **Notifications:** consumes events to send notifications to customers.

A composition root in `bootstrap` wires implementations together. Modules can run in the same process and share a physical database in this example, yet **only the owning module may write its own data**.

Conventions **for this example only**:

1. Order IDs and SKUs are non-empty after `trim()`.
2. Ordered quantity is a positive safe integer.
3. Inventory reserves only when available stock suffices; reservations have an ID and expiration.
4. Orders creates an order only after obtaining a valid reservation.
5. If order creation fails after reserving stock, Checkout asks Inventory to release the reservation per contract.
6. `OrderPlaced` is published via outbox after the order commits; Notifications consumes the event idempotently.
7. Checkout never reads Inventory/Orders tables directly and never updates stock counts itself.
8. The example does not fully model distributed sagas, payments, shipping, taxes, or exactly-once guarantees. Across multiple processes/databases, explicitly define consistency, timeouts, retries, idempotency, and compensation.

### Contract Data Types

```ts
type PlaceOrderInput = Readonly<{
  customerId: string;
  sku: string;
  quantity: number;
}>;

type Reservation = Readonly<{
  reservationId: string;
  sku: string;
  quantity: number;
  expiresAtMs: number;
}>;

type OrderReceipt = Readonly<{
  orderId: string;
  customerId: string;
  reservationId: string;
  status: "placed";
}>;

type OrderPlacedEvent = Readonly<{
  eventId: string;
  orderId: string;
  customerId: string;
  occurredAtMs: number;
  schemaVersion: 1;
}>;

function validatePlaceOrderInput(input: PlaceOrderInput): void {
  if (!input.customerId.trim()) {
    throw new Error("EMPTY_CUSTOMER_ID");
  }
  if (!input.sku.trim()) {
    throw new Error("EMPTY_SKU");
  }
  if (!Number.isSafeInteger(input.quantity) || input.quantity <= 0) {
    throw new Error("INVALID_QUANTITY");
  }
}
```

These types are **example contracts**. Real products need runtime parsers for external inputs, explicit IDs/versions, time handling, units, and security checks. TypeScript's `Readonly` is a compile-time constraint only; it does not replace validation or data ownership.

## 5. Before Adjustment: Modules Import Each Other's Internals

In the initial design, the team moved fast by letting the Order service call Inventory's repository directly and send emails. Later, Inventory also imported the Order repository to read order status before releasing reservations. Notifications imported the `Order` aggregate to construct email bodies.

```text
orders/OrderService.ts
  -> inventory/internal/InventoryRepository
  -> notifications/internal/EmailSender

inventory/InventoryService.ts
  -> orders/internal/OrderRepository

notifications/OrderEmailHandler.ts
  -> orders/internal/OrderEntity

api/OrderController.ts
  -> orders/internal/OrderEntity
  -> inventory/internal/InventoryTable
```

These arrows show consumers knowing **files, classes, and internal data** of other modules. In particular, Orders and Inventory depend on each other; this is a source-code circular dependency.

### 5.1. An Illustrative Code Version

```ts
// orders/internal/OrderServiceBefore.ts
import { InventoryRepository } from
  "../../inventory/internal/InventoryRepository";
import { EmailSender } from
  "../../notifications/internal/EmailSender";

class OrderServiceBefore {
  constructor(
    private readonly inventory: InventoryRepository,
    private readonly email: EmailSender
  ) {}

  async place(input: PlaceOrderInput): Promise<OrderReceipt> {
    validatePlaceOrderInput(input);

    const reservation = await this.inventory.reserve(
      input.sku,
      input.quantity
    );
    const order = await this.createOrderRecord(input, reservation.reservationId);
    await this.email.send(
      input.customerId,
      "Order placed: " + order.id
    );
    return order;
  }

  private async createOrderRecord(
    input: PlaceOrderInput,
    reservationId: string
  ): Promise<OrderReceipt> {
    // Write Order to internal repository.
    return {
      orderId: "order-1",
      customerId: input.customerId,
      reservationId,
      status: "placed",
    };
  }
}
```

`OrderServiceBefore` knows:

- Inventory uses a concrete `InventoryRepository` instead of a business reservation contract.
- Notifications has an `EmailSender` and direct sending mechanism.
- The order of reserving, writing the order, and sending email is tied to concrete implementations of those modules.

This is not only a testing problem. When Inventory changes schemas or reservation storage, Orders may have to edit imports and repository calls. When Notifications switches from email to a queue, Orders must learn the new adapter.

### 5.2. The Orders ↔ Inventory Dependency Cycle

```ts
// inventory/internal/InventoryServiceBefore.ts
import { OrderRepository } from
  "../../orders/internal/OrderRepository";

class InventoryServiceBefore {
  constructor(private readonly orders: OrderRepository) {}

  async releaseIfOrderCancelled(orderId: string): Promise<void> {
    const order = await this.orders.findById(orderId);
    if (order?.status === "cancelled") {
      // Update reservation inside the Inventory module.
    }
  }
}
```

Now Orders imports Inventory to reserve stock, and Inventory imports Orders to read status. The two modules are hard to compile, test, or change independently. **Circular dependencies often blur boundaries**: which module owns the workflow, who decides on cancellation, and which module is allowed to update reservations?

### 5.3. Internal Data Leaking to Notifications

```ts
// notifications/internal/OrderEmailHandlerBefore.ts
import { OrderEntity } from "../../orders/internal/OrderEntity";

function buildOrderEmail(order: OrderEntity): string {
  return [
    "Order: " + order.id,
    "Internal status: " + order.status,
    "Reservation key: " + order.inventoryReservation.internalKey,
  ].join("\n");
}
```

Notifications knows too much about the aggregate's structure, even down to an internal reservation field. When Orders changes storage or renames a property, Notification breaks even though the notification contract never changed. This manifests **cross-module coupling** and can co-occur with Message Chains/Feature Envy.

## 6. After Adjustment: Modules Publish APIs and Retain Ownership

We place boundaries as follows:

| Module | Owns | Publishes to Consumers |
| --- | --- | --- |
| Checkout | Order-placement orchestration use case | `PlaceOrderUseCase` or command API |
| Inventory | Stock, reservations, hold expirations | `InventoryReservationApi` |
| Orders | Aggregate, statuses, and order creation | `OrdersApi`, event contracts |
| Notifications | Templates/channels and idempotent handling | Internal consumer; no need for Orders to call it |
| Bootstrap | Configuration and implementation wiring | Startup entry point |

**A module's public API does not have to be an HTTP API.** In a modular monolith, it can be package exports, TypeScript interfaces, or controlled facades. What matters is that consumers never import `internal/` or read another module's tables directly.

### 6.1. Inventory Publishes Stock Reserve/Release Capabilities

```ts
// inventory/public.ts
export type ReserveStockInput = Readonly<{
  sku: string;
  quantity: number;
}>;

export type ReservationReceipt = Readonly<{
  reservationId: string;
  sku: string;
  quantity: number;
  expiresAtMs: number;
}>;

export interface InventoryReservationApi {
  reserve(input: ReserveStockInput): Promise<ReservationReceipt>;
  release(reservationId: string): Promise<void>;
}
```

The contract states only **what consumers need to do**. It hides `InventoryRepository`, stock tables, locking strategies, and warehouse-selection algorithms. Inventory can change how reservations are stored while preserving the contract and semantics.

### 6.2. Orders Publishes Order-Creation API and Event Contracts

```ts
// orders/public.ts
export type CreateOrderInput = Readonly<{
  customerId: string;
  sku: string;
  quantity: number;
  reservationId: string;
}>;

export type OrderReceipt = Readonly<{
  orderId: string;
  customerId: string;
  reservationId: string;
  status: "placed";
}>;

export interface OrdersApi {
  create(input: CreateOrderInput): Promise<OrderReceipt>;
}

// orders/events.ts
export type OrderPlacedEvent = Readonly<{
  eventId: string;
  orderId: string;
  customerId: string;
  occurredAtMs: number;
  schemaVersion: 1;
}>;
```

Orders retains authority over creating the aggregate and emitting `OrderPlaced` under a versioned contract. It does not need to import Notifications or know which email provider sends messages.

### 6.3. Checkout Coordinates Through Public Contracts

```ts
// checkout/PlaceOrderUseCase.ts
import type {
  InventoryReservationApi,
} from "../inventory/public";
import type {
  OrdersApi,
  OrderReceipt,
} from "../orders/public";

class PlaceOrderUseCase {
  constructor(
    private readonly inventory: InventoryReservationApi,
    private readonly orders: OrdersApi
  ) {}

  async execute(input: PlaceOrderInput): Promise<OrderReceipt> {
    validatePlaceOrderInput(input);

    const reservation = await this.inventory.reserve({
      sku: input.sku,
      quantity: input.quantity,
    });

    try {
      return await this.orders.create({
        customerId: input.customerId,
        sku: input.sku,
        quantity: input.quantity,
        reservationId: reservation.reservationId,
      });
    } catch (error) {
      await this.inventory.release(reservation.reservationId);
      throw error;
    }
  }
}
```

Checkout owns **orchestration order**: reserve stock first, create the order second, and if creating the order fails, request releasing the reservation. It needs no knowledge of how Inventory updates stock or how Orders persists aggregates.

This snippet is a sequential example to illustrate boundaries. In systems spanning multiple databases/services, `reserve`, `create`, and `release` do not share one ACID transaction. Real implementations need idempotency keys, timeouts, retries, workflow/saga state, compensation-failure handling, and reconciliation. Also handle `release` failures explicitly; never let a compensation error silently overwrite the original error without logging/enqueuing for retry.

### 6.4. Notifications Consumes Events Instead of Reading `OrderEntity`

```ts
// notifications/OrderPlacedHandler.ts
import type { OrderPlacedEvent } from "../orders/events";

interface NotificationSender {
  sendOrderPlaced(
    customerId: string,
    orderId: string
  ): Promise<void>;
}

class OrderPlacedHandler {
  constructor(private readonly sender: NotificationSender) {}

  async handle(event: OrderPlacedEvent): Promise<void> {
    await this.sender.sendOrderPlaced(
      event.customerId,
      event.orderId
    );
  }
}
```

Notifications receives the exact data it needs for its job. If customer names or locales are needed, extend the event contract or call an appropriate customer-facing API; do not import the `Order` aggregate and dig into internal state.

## 7. Dependency Graph After Adjustment

### 7.1. Source Dependencies

```text
checkout
  ├──> inventory/public
  └──> orders/public

notifications
  └──> orders/events

orders
  └──> own domain + own persistence/outbox ports

inventory
  └──> own domain + own persistence ports

bootstrap
  ├──> checkout
  ├──> orders
  ├──> inventory
  ├──> notifications
  └──> infrastructure adapters

Absent:
orders -> inventory/internal
inventory -> orders/internal
orders -> notifications/internal
```

This is the desired dependency direction for the example. `Checkout` is an orchestration module, so it is allowed to know the public contracts of Orders and Inventory. Orders and Inventory do not import each other's internals. Notifications depends only on the event contract it consumes.

### 7.2. Runtime Flow Can Still Traverse Multiple Modules

```mermaid
flowchart TB
  U["API / caller"] --> C["Checkout: PlaceOrderUseCase"]
  C --> I["Inventory public API"]
  C --> O["Orders public API"]
  O --> OB["Orders outbox"]
  OB --> D["Event dispatcher"]
  D --> N["Notifications handler"]
  N --> S["Notification sender"]
  B["Bootstrap"] -. "wires" .-> C
  B -. "wires" .-> I
  B -. "wires" .-> O
  B -. "wires" .-> N
```

Having Checkout call two different modules **is not a circular dependency**. The source graph points unidirectionally from Checkout to public contracts. Runtime flow has multiple steps because the use case coordinates them. Notifications runs afterward via the event dispatcher.

### 7.3. Who Is Allowed to Import What?

| Consumer | Allowed to Import | Should Not Import |
| --- | --- | --- |
| Checkout | `inventory/public`, `orders/public` | `inventory/internal/*`, `orders/internal/*` |
| Inventory | Inventory internals, Inventory-owned infrastructure ports | `orders/internal/*`, `checkout/*` |
| Orders | Orders internals, persistence/outbox ports | `inventory/internal/*`, `notifications/internal/*` |
| Notifications | Event contracts, sender port, and Notifications internals | `orders/internal/OrderEntity` |
| API controller | Public use cases/APIs | Internal repositories/tables |
| Bootstrap | Public entrypoints and adapters needing wiring | Business rules placed inside the composition root |

Bootstrap is an intentional exception: it may know multiple implementations to configure the system, yet should not become a home for business logic.

## 8. Verifying Dependency Direction with Static Tools

Hand-drawn diagrams align intent, yet after refactoring you need ways to **stop new code from re-violating boundaries**. Static checks catch unauthorized imports, dependency cycles, and internal file access.

### 8.1. Conceptual Import Rules

With the example folder layout, you can define:

```text
ALLOW:
  checkout -> inventory/public
  checkout -> orders/public
  notifications -> orders/events
  orders -> orders/internal
  inventory -> inventory/internal
  bootstrap -> public module entrypoints + adapters

DENY:
  orders -> inventory/*
  orders -> notifications/*
  inventory -> orders/internal/*
  checkout -> inventory/internal/*
  checkout -> orders/internal/*
  notifications -> orders/internal/*
  any business module -> bootstrap/*
```

This list must reflect the **chosen architecture of your project**. Do not copy it mechanically into another system with different module ownership and use-case flows.

### 8.2. ESLint `no-restricted-imports`

An illustrative partial config to block certain internal imports:

```js
// eslint.config.js — illustrative config; adjust aliases as needed.
export default [
  {
    files: ["src/checkout/**/*.ts"],
    rules: {
      "no-restricted-imports": ["error", {
        patterns: [
          {
            group: [
              "../inventory/internal/**",
              "../../inventory/internal/**",
              "../orders/internal/**",
              "../../orders/internal/**",
            ],
            message: "Checkout must use module public contracts only.",
          },
        ],
      }],
    },
  },
  {
    files: ["src/orders/**/*.ts"],
    rules: {
      "no-restricted-imports": ["error", {
        patterns: [
          {
            group: [
              "../inventory/**",
              "../../inventory/**",
              "../notifications/**",
              "../../notifications/**",
            ],
            message: "Orders must not depend on other modules' internals.",
          },
        ],
      }],
    },
  },
];
```

This is only **one layer of defense**. Configuration must account for path aliases, multi-level relative imports, package names, barrel files, and other import styles in the real repository. A rule whose paths do not match actual imports creates a false sense of safety.

### 8.3. Dependency Graphs and Cycle Detection

Dependency-graph tools can enumerate module imports and detect cycles. An illustrative simplified `dependency-cruiser` config:

```js
// .dependency-cruiser.cjs — simplified illustration.
module.exports = {
  forbidden: [
    {
      name: "no-circular",
      severity: "error",
      from: {},
      to: { circular: true },
    },
    {
      name: "checkout-no-internals",
      severity: "error",
      from: { path: "^src/checkout" },
      to: { path: "^src/(orders|inventory)/internal" },
    },
    {
      name: "orders-no-inventory",
      severity: "error",
      from: { path: "^src/orders" },
      to: { path: "^src/inventory" },
    },
  ],
};
```

Rule names, matcher syntax, and paths must be verified against your **tool version** and repository layout. Illustrative configs do not count as having been executed or proving the current architecture passes.

### 8.4. Package Exports Help Restrict APIs

If each module is an internal package, package metadata can export only public entrypoints:

```json
{
  "name": "@app/orders",
  "exports": {
    ".": "./dist/public.js",
    "./events": "./dist/events.js"
  }
}
```

Consumers can then import `@app/orders` or `@app/orders/events`, while internal files are not exposed as package APIs. Check how your project's bundler, TypeScript resolution, and runtime loader actually resolve `exports`; tsconfig aliases or relative paths can still reach internal files unless structure is protected consistently.

### 8.5. Checking Type Imports and Dynamic Dependencies

`import type` still creates a **source dependency** even if erased from JavaScript runtime output. It still couples consumers to exported types and must obey module boundaries. Conversely, dynamic imports, string DI tokens, reflection, or registries can create runtime dependencies that static import scanners miss.

Therefore, combine:

- Static import rules for static dependencies.
- Build/package checks for API exports and type resolution.
- DI/container tests to verify actual wiring.
- Integration tests or traces to verify critical runtime paths.
- Code review for dynamic loading, plugin registries, and configured module names.

## 9. Testing Module Boundaries at Multiple Levels

No single kind of test proves every aspect of a boundary. Choose tests according to the contract being protected.

### 9.1. Unit Tests for Module Internals

Inventory can test reservation and release without initializing Orders or Notifications. Orders can test aggregate creation and statuses without a real database. This verifies **rules belonging to the owner**.

### 9.2. Contract Tests for Public APIs

Consumers should test against public APIs rather than importing internal repositories to build fixtures. Example contract test for `InventoryReservationApi`:

```ts
import { describe, expect, it } from "vitest";

function inventoryContract(
  createApi: () => InventoryReservationApi
): void {
  describe("InventoryReservationApi contract", () => {
    it("reserve returns a receipt for valid quantity", async () => {
      const api = createApi();
      const result = await api.reserve({
        sku: "SKU-1",
        quantity: 2,
      });
      expect(result.sku).toBe("SKU-1");
      expect(result.quantity).toBe(2);
      expect(result.reservationId.length).toBeGreaterThan(0);
    });

    it("release accepts a valid reservation", async () => {
      const api = createApi();
      const reservation = await api.reserve({
        sku: "SKU-1",
        quantity: 1,
      });
      await expect(
        api.release(reservation.reservationId)
      ).resolves.toBeUndefined();
    });
  });
}
```

`inventoryContract` can run against both an in-memory implementation and a persistence adapter. In a real project, the contract must also cover insufficient stock errors, expired reservations, repeated releases, concurrency, and idempotency per API commitments. This short example **does not fully specify** those cases.

### 9.3. Integration Tests for the Checkout Use Case

Use case tests should verify reservation order, order creation, and compensation on failure. Fake public APIs can be used:

```ts
describe("PlaceOrderUseCase", () => {
  it("reserves stock then creates order using reservation id", async () => {
    const calls: string[] = [];
    const inventory: InventoryReservationApi = {
      async reserve(input) {
        calls.push("reserve:" + input.sku);
        return {
          reservationId: "reservation-7",
          sku: input.sku,
          quantity: input.quantity,
          expiresAtMs: 10_000,
        };
      },
      async release(id) {
        calls.push("release:" + id);
      },
    };
    const orders: OrdersApi = {
      async create(input) {
        calls.push("create:" + input.reservationId);
        return {
          orderId: "order-7",
          customerId: input.customerId,
          reservationId: input.reservationId,
          status: "placed",
        };
      },
    };

    const result = await new PlaceOrderUseCase(
      inventory,
      orders
    ).execute({
      customerId: "customer-1",
      sku: "SKU-1",
      quantity: 2,
    });

    expect(result.orderId).toBe("order-7");
    expect(calls).toEqual([
      "reserve:SKU-1",
      "create:reservation-7",
    ]);
  });

  it("requests reservation release when order creation fails", async () => {
    const calls: string[] = [];
    const inventory: InventoryReservationApi = {
      async reserve() {
        calls.push("reserve");
        return {
          reservationId: "reservation-8",
          sku: "SKU-1",
          quantity: 1,
          expiresAtMs: 10_000,
        };
      },
      async release(id) {
        calls.push("release:" + id);
      },
    };
    const orders: OrdersApi = {
      async create() {
        calls.push("create");
        throw new Error("ORDER_WRITE_FAILED");
      },
    };

    await expect(new PlaceOrderUseCase(inventory, orders).execute({
      customerId: "customer-1",
      sku: "SKU-1",
      quantity: 1,
    })).rejects.toThrow("ORDER_WRITE_FAILED");
    expect(calls).toEqual([
      "reserve",
      "create",
      "release:reservation-8",
    ]);
  });
});
```

This test verifies Checkout's **orchestration contract**, not how Inventory persists data. Additional integration tests with a real database must confirm reservations and orders commit/compensate properly, especially across process crashes or network timeouts.

### 9.4. Testing Event Contracts and Consumers

Notifications should be tested with a specific version of `OrderPlacedEvent`, without constructing an internal `OrderEntity`. Contract tests can verify:

- Required fields and `schemaVersion`.
- Meaning of `occurredAtMs` and time units.
- Consumer deduplicating duplicate events by `eventId`.
- Whether newer event versions maintain backward compatibility or have migrations/adapters.
- Notification send failures retrying/dead-lettering under Notifications' policy.

Events are contracts between publishing and consuming modules. Schema changes may legitimately require updating consumers; what to avoid is consumers importing internal aggregates to bypass an under-designed event contract.

### 9.5. Architecture Tests for Import Rules

Alongside unit/contract/integration tests, CI should run static dependency rules. When a developer imports `inventory/internal/InventoryRepository` from Checkout, CI must fail even if unit tests pass. This is a **boundary test**, not a business test.

## 10. Verifying Change Scope After Adjustments

After modifying boundaries, answer: **does a new requirement still ripple into unrelated modules?** Do not merely compare file counts before/after. Select representative change scenarios to predict and check impact scope.

### 10.1. Change-Impact Matrix for the Example

| Change | Modules Expected to Change | Modules Normally Untouched | Reason |
| --- | --- | --- | --- |
| Change how Inventory picks stock locations | Inventory + Inventory tests/adapters | Orders, Notifications, Checkout if contract holds | Stock mechanics belong to Inventory |
| Change Order persistence structure | Orders + migrations/repository tests | Inventory, Notifications if public contract/events hold | Orders owns its aggregate and persistence |
| Update email template | Notifications | Orders, Inventory, Checkout | Notifications owns copy/channels |
| Change order of reserving and creating order | Checkout | Inventory/Orders internals | Workflow belongs to Checkout |
| Add a field to `OrderPlacedEvent` | Orders event contract and affected consumers | Internal repositories not necessarily affected | Event is a public contract |
| Change reservation expiration algorithm | Inventory; consumers only if semantics/APIs change | Orders if unaware of internal policy | Reservation policy belongs to Inventory |

This is a **prediction based on the designed boundaries**, not a guarantee of exact file counts. If a change requires editing another module, ask whether it is a valid consumer of a changed contract or an unnecessary internal dependency.

### 10.2. Legitimate Change Propagation Is Normal

If `OrderPlacedEvent` adds a required field, producer and consumers may need to coordinate versions. If `OrdersApi.create()` changes semantics, Checkout must adapt. That is **intentional contract coupling**. Good boundaries do not mean modules can alter APIs without affecting anyone; they make impacts **visible, controlled, and proportional** to the changed contract.

### 10.3. Abnormal Change Scope

Signals worth investigating:

- Renaming an internal Order field forces edits in Notifications, Checkout, and Inventory even though public contracts did not change.
- Altering an Inventory table forces Orders to import a new repository.
- Adding an email template forces Orders to alter order-creation logic.
- Editing a private helper breaks compilation across multiple other modules.
- A module cannot be tested without booting implementations of other modules.

These cases may reflect **leaky abstractions, Message Chains, Shotgun Surgery, or wrong dependency direction**.

## 11. Do Not Use a Shared Kernel to Hide Weak Boundaries

Some data types can be shared intentionally—for example, primitive IDs, currency, or event envelopes. Yet if a `shared` package accumulates every entity, repository, enum, and helper used by multiple modules, it easily becomes a **shared module with no clear owner**.

### When a Shared Kernel Can Make Sense

- A small set of types with stable meanings understood identically across modules.
- Clear owners, versioning, and change processes.
- No internal implementations or mutable state modified by multiple modules.
- Consumers accept identical semantics; no module silently interprets things differently.

### When a Shared Kernel Becomes a Coupling Hub

- Every change in a module requires editing `shared`.
- `shared` imports business modules back to build helpers.
- `Order`/`Inventory` entities are moved into `shared` to avoid designing contracts.
- Status enums from every bounded context are merged despite differing meanings.
- Nobody owns compatibility or change reviews.

For example, Notifications needs `orderId` and `customerId` in the event; it does not need to import `OrderEntity`. A primitive string may suffice, or the event contract can declare dedicated ID types if helpful. Do not share whole aggregates just to save a few lines of mapping.

### Do Not Abuse a `Common`/`Utils` Module

`common`, `shared`, or `utils` must have a specific scope and owner. If every module can dump anything there, real boundaries vanish. Before placing a type in `shared`, ask:

1. Do consumers share the same interpretation and lifecycle for the type?
2. Who decides when the contract changes?
3. Will changing this type force all modules to release together?
4. Can the owning module keep its own type and publish a narrower DTO/contract?

## 12. Module Boundaries Are Not Microservice Boundaries

Modular monoliths and microservices solve different deployment constraints. A module can have strong boundaries inside one process without splitting deployments.

| Aspect | Modular Monolith | Microservices |
| --- | --- | --- |
| Communication | Internal functions/APIs, in-process events or outbox | Network, broker, RPC/HTTP |
| Failure modes | Exceptions, process crashes, shared transactions if designed | Timeouts, partial failures, retries, network partitions |
| Data | Can share physical DB while keeping ownership distinct | Usually separate database ownership |
| Contracts | Package types/APIs and event schemas | API schemas, message schemas, version compatibility |
| Testing | In-process unit, architecture, contract, integration tests | Contract, component, integration, deployment/operational tests |
| Simultaneous changes | Can build/deploy together | Must manage independent versioning and rollouts |

**Do not extract a microservice just because an import graph has an arrow.** Splitting deployments incurs operational, observability, networking, distributed-data, and failure-handling costs. Clarify logical boundaries first; split processes only when scaling, ownership, release cadence, fault isolation, or organizational needs strongly justify it.

### When Modules Share a Database

A modular monolith can share one physical database while still enforcing:

- Which tables or schemas each module owns.
- Which views/projections/APIs other modules may read through.
- Whether other modules may write directly (typically no).
- Who manages migrations and rollbacks.
- Whether cross-module queries use read models or controlled joins.

If Orders writes directly to Inventory's reservation table, ownership is broken even if source imports are cycle-free. The **database access graph** is also part of a dependency/ownership audit.

### When Moving to Distributed Services

A synchronous internal method can turn into an asynchronous network call, introducing:

- Timeouts and uncertain states.
- Retries and idempotency keys.
- Sagas/compensation or durable workflows.
- Event versioning and consumer compatibility.
- Observability via correlation/trace IDs.
- Service-to-service security and data access controls.

Turning `inventory.reserve()` into an HTTP POST cannot be treated as a pure behavior-preserving refactor. It is an architectural and failure-model change requiring its own acceptance criteria.

## 13. Anti-Patterns When Adjusting Module Boundaries

### 13.1. Moving Files to `public` While Still Exporting Internals

A barrel file re-exporting every internal class leaves consumers coupled to implementation. Public entrypoints must **intentionally select contracts**.

### 13.2. Creating a New Cycle Through `Shared`

Moving interfaces into `shared` while `shared` imports Orders and Inventory to build factories can introduce a new cycle. Contracts belong with clear owners, while `bootstrap` wires implementations.

### 13.3. Creating Interfaces for Every Dependency

Interfaces do not create boundaries if they merely mirror internal classes without explicit contracts or consumer restrictions. Use abstractions when they protect a real reason to change or substitution seam.

### 13.4. Eliminating All Direct Dependencies by Turning Every Call into an Event

Events do not replace every function call. If a use case needs a synchronous result to continue, async events alter semantics, ordering, and failure handling. Choose commands/queries/events by requirements and contracts.

### 13.5. Letting Bootstrap Hold Business Rules

The composition root is allowed to know implementations, yet should not decide pricing, order states, or reservation policies. If business rules leak into bootstrap, the wiring layer turns into a module with multiple reasons to change.

### 13.6. Exposing Full Entities to Avoid Mapping

Exporting `OrderEntity` to Notifications saves writing a DTO, yet creates coupling to internal state and structure. Public events/DTOs should carry only the data consumers need.

### 13.7. Creating an Overly Wide Facade

A `CommerceFacade` with hundreds of methods forwarding to Orders, Inventory, Billing, and Notifications becomes a giant catch-all API. Split public contracts by capability/use case; do not trade an import cycle for a monolithic facade.

### 13.8. Placing Ports in the Wrong Owner Module

If `Inventory` defines an interface containing all of Checkout's business rules, Inventory becomes an inappropriate owner. Contracts belong in the capability owner or on the consumer side when ports express use-case needs; weigh domain vocabulary and reasons to change.

### 13.9. Using Type-Only Imports to Dodge Architecture Rules

`import type` still creates a source dependency. If one module must know another module's internal types, boundaries still leak even if JavaScript output removes the runtime import.

### 13.10. Checking Only the Static Graph

Dynamic DI, reflection, direct database access, and message routing can violate ownership invisibly to import graphs. Test wiring, query/write access, and runtime paths.

### 13.11. Checking Only Runtime Paths

Integration tests can pass even when source modules import internal files directly. One implementation refactor can still cause widespread compile failures. Static dependency checks guard a different dimension.

### 13.12. Forbidding All Cross-Module Dependencies

An architecture where no module can use any other module leads to duplicated logic or convoluted communication. The goal is **directed dependencies through explicit, owned contracts**, not zero arrows.

### 13.13. Sharing a Database Without Ownership

If every module writes to every table, API boundaries are merely cosmetic. Audit migrations, repositories, and database permissions, not imports alone.

### 13.14. Splitting Microservices to Hide Coupling

Turning a circular dependency into two HTTP services turns a compile-time cycle into a runtime call cycle with timeouts and distributed failures. Clarify ownership and contracts before splitting processes.

## 14. Verification Workflow After Adjusting Boundaries

A workflow usable in code reviews or when extracting modules:

1. **Record the goal of the change.** Identify which modules depend incorrectly, which data/rules leaked, and which future changes propagate too far. Avoid vague goals like "make the architecture cleaner."
2. **Identify owners.** For every entity, policy, repository, and event, establish the owning module and create/edit authority. Do not start by moving files.
3. **Map three perspectives.** Source dependency graph, runtime call flow, and data ownership. Mark cycles, internal imports, write paths, and intentional exceptions.
4. **Lock down public contracts.** Define commands/queries/events/ports to publish; include only types and operations consumers truly need. Define versions and semantics.
5. **Design dependency direction.** Consumers import public contracts; implementations stay inside owning modules or adapters; bootstrap wires them. Check no new cycles form.
6. **Write characterization tests.** Protect results, errors, call ordering, side effects, and existing contracts before switching implementations.
7. **Migrate one use-case path.** Replace internal imports with public APIs while preserving data ownership. Avoid simultaneously altering semantics, storage schemas, and protocols unless necessary.
8. **Add architecture rules.** Forbid internal imports and cycles per repo structure; test rules with fixtures proving they catch sample violations.
9. **Check runtime wiring.** Test DI, event dispatch, database write ownership, and error paths. Static graphs do not replace this step.
10. **Build a change-impact matrix.** Pick representative changes and predict affected modules; verify against subsequent PRs/history when available.
11. **Evaluate new costs.** Inspect forwarding layers, DTO mapping, event versioning, latency, retries, and operational complexity. New boundaries should reduce overall coupling, not just import counts.
12. **Document exceptions.** If a module is permitted to depend on another module through a specific contract, record the reason and owner. Avoid open-ended, unchecked exceptions.

### Completion Criteria

| Check | Expected Result |
| --- | --- |
| Source dependencies | No forbidden cycles; consumers do not import internal files |
| Public APIs | Contracts have clear names, semantics, versions, and owners |
| Data ownership | Only owning modules mutate invariants and write their data |
| Runtime flow | Use-case order, errors, and compensation are tested |
| Integration | DI/events/adapters are configured properly |
| Change impact | Internal changes do not ripple to consumers when contracts hold |
| Compatibility | Public contract changes have migration/version plans |
| Observability | Necessary traces/logs/metrics remain at appropriate boundaries |

Not every project needs a rigid 12-step ceremony. For a small internal module, verification can happen in one PR; for public modules or many consumers, tighter version and compatibility control is needed.

## 15. Case Exercises: Reading Dependency Direction and Change Scope

### Scenario A — Module Imports an Internal Repository

Checkout calls `InventoryRepository.reserveStock()` directly and passes an internal database entity into Orders.

**Question:** Which boundaries are leaking, and what should replace them?

Hint: Checkout depends on Inventory's storage implementation and schema. Publish `InventoryReservationApi` with capability-focused input/output, and `OrdersApi` taking contract data. Never pass database entities across modules.

### Scenario B — Dependency Cycle

Orders imports Inventory to reserve stock. Inventory imports Orders to read order status when releasing reservations.

**Question:** Can we just switch one import to `import type` to remove the cycle?

Hint: `import type` may eliminate the runtime import, yet the source dependency remains. You must determine who orchestrates the workflow and owns reservations/orders. A checkout/application module can coordinate; events or appropriate contracts can eliminate reverse dependencies. Do not rely on import syntax tricks alone.

### Scenario C — Changing Inventory Tables Breaks Orders

Inventory splits one reservation table into two tables per warehouse. Public APIs stay unchanged, yet Orders must rewrite queries.

**Question:** What does this signal?

Hint: Orders is accessing internal storage instead of the public API. If contracts stayed unchanged, schema changes belong to Inventory and should not force Orders edits. Inspect SQL, ORM mappings, and repository injections, not just import graphs.

### Scenario D — Adding an Event Field

Orders adds `warehouseId` to `OrderPlacedEvent`; Notifications uses the new field to select regional templates.

**Question:** Does Notifications having to change prove a weak boundary?

Hint: Not necessarily. Notifications is a legitimate consumer of the event contract; when a contract expands for a real need, producer and consumer coordinate. Ensure clear versioning, semantics, and backward compatibility without importing internal `OrderEntity`.

### Scenario E — Event Consumer Needs Customer Name

Notifications imports `OrderEntity` to read `customer.name` and `customer.locale`.

**Question:** What options could be better?

Hint: The event can carry a snapshot of data needed for notification, or Notifications can call an appropriate Customer public API/read model. Choose by consistency and freshness needs. Avoid exposing the entire aggregate just to grab two fields.

### Scenario F — Shared Package Holding Every Entity

The team moves `OrderEntity`, `InventoryItem`, `ReservationRepository`, and enums into `shared` to remove circular imports.

**Question:** Why might this merely mask the problem?

Hint: `shared` becomes something every module depends on and can lose clear ownership. Split small contracts by capability/event; keep internal data and repositories inside owning modules. A shared kernel is only justified for small type sets with shared semantics and clear governance.

### Scenario G — Many Files Edited in One Use Case

Adding a stock-reservation step requires editing Checkout, Inventory API, Orders contract, and integration tests. No module imports internal files of another module.

**Question:** Is this Shotgun Surgery?

Hint: Not automatically. It can be valid coordination across public contracts. Check whether the same policy is duplicated or unnecessary internal dependencies exist; file count alone is inconclusive.

### Scenario H — A Tiny Change Breaks Many Modules

Renaming a private field in `Order` causes compile errors in 14 modules because all of them import `OrderEntity`.

**Question:** What needs adjustment?

Hint: Other modules depend on implementation. Orders must publish suitable contracts/read models/events; consumers depend only on needed data. Then add architecture rules blocking imports of `orders/internal`.

### Scenario I — Bootstrap Contains Business Rules

The composition root checks stock, decides Order status, and sends emails directly before creating controllers.

**Question:** Why is bootstrap unsuitable for this?

Hint: Bootstrap is authorized to wire implementations, not own business policies. Move orchestration into Checkout use cases and policies into owning modules; bootstrap only configures dependencies.

### Scenario J — Static Rules Pass Yet Runtime Fails

Internal imports are gone, yet the DI container resolves `InventoryReservationApi` to a fake adapter in production due to a misconfigured token.

**Question:** Which kind of verification was missing?

Hint: Container/wiring tests under production-like config, smoke/integration tests, and observability. Static graphs check only source dependencies; they do not prove runtime instances are wired accurately.

### Scenario K — Modules Call Each Other via Events for Everything

Checkout needs the reservation outcome immediately to continue, yet the team turns `reserve()` into an asynchronous event with no response correlation.

**Question:** Is this a better boundary?

Hint: Not necessarily. The use case needs to know whether reservation succeeded or failed before creating the Order. A synchronous command/response or durable workflow with correlation may be needed; events suit announcing things that happened, not replacing every query/command.

### Scenario L — Moving to Microservices

After creating logical boundaries, the team wants to extract Inventory into a separate service. One internal call is currently a function call inside a shared transaction.

**Question:** What must be redesigned?

Hint: Timeouts, partial failures, idempotency, reservation leases, retries, compensation, events/versioning, observability, service authentication, and database ownership. Splitting processes changes the failure model, not just import paths.

## 16. Review Checklist: Are Dependency Direction and Change Scope Right?

### A. Module Ownership

- Does each module have clear responsibilities and vocabulary?
- Who owns data, invariants, repositories, and event contracts?
- Is any module directly writing another module's internal data?
- Is any shared kernel genuinely a small set of stable types with owners and versions?

### B. Source Dependencies

- Do consumers import only needed public APIs/contracts?
- Are there cycles or inverted dependencies from domain/business to infrastructure/bootstrap?
- Have type imports, aliases, barrel files, dynamic imports, and reflection been accounted for?
- Do package exports or architecture rules actually block internal imports?
- Are there interfaces adding ceremony without protecting real boundaries?

### C. Runtime and Integration

- Does runtime call flow follow the right order and error contract?
- Does DI/composition root resolve the right implementations per environment?
- Are event schemas, versions, idempotency, and consumer behaviors tested?
- Do database access, transactions, reservations, and compensation match their owners?
- Are logging/tracing/metrics and access controls intact at appropriate boundaries?

### D. Change Impact

- Do internal module changes leave consumers untouched when public contracts hold?
- When contracts change, are affected consumers legitimate consumers?
- Has the number of places defining the same business rule dropped?
- Did we avoid creating an overly broad facade/shared module or unnecessary event chains?
- Were predictions verified against issue/PR history and change scenarios?

### E. Test Strategy

- Do unit tests verify each owner's rules?
- Do contract tests protect public APIs/events?
- Do integration tests protect use cases and runtime wiring?
- Do architecture tests catch internal imports/cycles?
- Are failures, timeouts, retries, duplicate events, and compensation tested at appropriate levels?

**Key point:** Good boundaries do not forbid modules from depending on one another; they specify **who may depend on which contracts, who owns which data, and which changes are allowed to propagate**. After refactoring, verify the source graph, runtime flow, and data ownership separately; use architecture tests, contract tests, and change-impact scenarios to prove boundaries genuinely hold. The goal is not minimizing arrows or modified files, but ensuring every dependency and every change has **a clear reason, an owner, and tests**.
