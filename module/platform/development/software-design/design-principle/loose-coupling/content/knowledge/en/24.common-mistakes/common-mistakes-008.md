# Splitting Services While Sharing Databases and Release Schedules

A system can be split into multiple services—each with its own codebase, process, and owning team—yet still remain difficult to change independently. This typically happens when services read and write directly to the same database tables while releasing on a single shared schedule. Deployment boundaries have been separated, while data and operational boundaries remain tightly entangled.

In **loosely coupled component design**, the goal is to reduce ripple effects when implementations change while preserving clear collaboration contracts. Therefore, independence should be evaluated through data ownership, how components communicate, and whether they can release separately—not merely by counting services or repositories.

## Signs of Incomplete Service Separation

Suppose an e-commerce system has an `Order Service` handling orders and an `Inventory Service` managing stock. Both run as separate applications yet access tables in one shared database:

- `Order Service` reads the `inventory` table directly to check stock levels.
- `Inventory Service` updates the `orders` table directly to mark orders as stock-reserved.
- One team changing a column name or data rule must notify the other team before deploying.
- The release process requires stopping both services, running a joint migration, or executing full-system testing before promoting to production.

These signs indicate that codebases were split while data ownership and release cadence remained shared. An internal change in one service can break the other without modifying any published communication contract.

## Why Shared Databases Create Tight Coupling

When multiple services operate directly on a shared data schema, that schema becomes an implicit contract. Query authors must know table names, column names, relationships, nullability rules, statuses, and business meanings managed by another service. These details are rarely versioned or governed like an API.

| Coupling Type | Example | Consequence |
| --- | --- | --- |
| Schema coupling | `Order Service` assumes `inventory.available` always exists | Table changes can break the other service at runtime |
| Business-rule coupling | Two services interpret the `RESERVED` status differently | Data valid for one service may be invalid for the other |
| Transaction coupling | One business flow updates both services' tables in one transaction | Hard to split ownership and recover when one service fails |
| Release coupling | Migration is safe only when all services upgrade simultaneously | Teams must coordinate schedules, testing, and rollbacks |

Shared release schedules compound the issue. If Service A only works with the new database schema while Service B only works with the old schema, teams must deploy in an exact sequence or within a single maintenance window. The two services remain bound to a shared lifecycle.

## Illustration: Changing the Inventory Schema

Initially, both services access the inventory table. `Order Service` queries sellable stock directly; `Inventory Service` updates quantities after restocking, reservations, or returns.

```mermaid
flowchart TD
    O[Order Service] --> DB[(Shared Database)]
    I[Inventory Service] --> DB
    DB --> O
    DB --> I
    O -. "shared release schedule" .-> R[Coordinated Release]
    I -. "shared release schedule" .-> R
```

The inventory team wants to rename `available` to `available_quantity` for clarity. Because `Order Service` still queries the old column, dropping it breaks ordering. The inventory team must wait for the orders team to update, or both teams must release together. A supposedly internal change to `Inventory Service` has spilled into another service.

## How to Improve Data and Release Boundaries

Do not start by physically moving every table onto separate database servers. First clarify ownership and collaboration contracts; then pick a deployment topology suited to load, reliability, and operational cost.

### 1. Identify the Service Owning Each Data Group

Every group of business data needs one authoritative owner responsible for writes and maintaining invariants. In the example above, `Inventory Service` owns inventory data. Other services neither update inventory tables directly nor interpret internal table statuses on their own.

Ownership must be enforced both in design and in practice: database permissions, data modules, migration pipelines, and change ownership. Simply labeling a service as the owner in documentation while letting every service write directly creates no boundary.

### 2. Expose Contracts via APIs or Events

If `Order Service` needs to know whether stock can be held, it can invoke a business operation exposed by `Inventory Service`, such as `reserveStock`. The contract specifies inputs, outcomes, and possible business rejections without exposing table names or storage layouts.

```ts
type ReserveStockRequest = {
  orderId: string;
  productId: string;
  quantity: number;
};

type ReserveStockResult =
  | { accepted: true; reservationId: string }
  | { accepted: false; reason: "INSUFFICIENT_STOCK" };

interface InventoryPort {
  reserveStock(request: ReserveStockRequest): Promise<ReserveStockResult>;
}
```

For information needed by multiple parties, `Inventory Service` can publish events like `StockReserved` or `StockReleased`. Events should describe what happened using stable identifiers, data, and versioned contracts where needed. Consumers update their own read models to serve queries without touching the publisher's internal tables.

Synchronous APIs fit when an immediate answer is needed in the processing flow. Events and local read models fit when consumers can tolerate bounded staleness. Both approaches require handling timeouts, retries, duplicate messages, and partial failures.

### 3. Decouple Schema Changes

When changing data structures, apply a backward-compatible phased migration:

1. **Expand:** add new columns or structures while keeping existing behavior working; do not drop old structures yet.
2. **Migrate:** the owning service writes and reads using the new structure. Backfill legacy data in a controlled manner and verify results.
3. **Transition consumers:** update services consuming public contracts or separate read models. Monitor to confirm nothing still depends on the legacy structure.
4. **Contract:** only after all consumers have migrated and telemetry confirms zero usage, deprecate and remove the old structure in a later release.

For APIs, add new fields first, preserve legacy fields during a transition window, and announce deprecation timelines. For events, maintain compatibility for consumers running older versions or provide a clear migration path.

### 4. Reduce Dependence on Shared Release Schedules

A service can deploy independently when its contracts remain compatible with running versions of collaborating services. Favor additive changes, preserve legacy behavior during transition periods, and retire old contracts only after consumers migrate.

Teams should agree on API/event versioning rules, compatibility windows, and breaking-change notices. Each service's pipeline should run contract tests with its collaborators. Full-system integration tests remain useful, yet should not be the sole gate blocking every minor release.

```mermaid
flowchart TD
    O[Order Service] -->|API / Events| I[Inventory Service]
    I --> DBI[(Inventory-Owned Data)]
    O --> DBO[(Order-Owned Data)]
    I -.-> RI[Release on compatible contracts]
    O -.-> RO[Release on compatible contracts]
```

This diagram illustrates logical ownership. Two services may still share a physical database cluster or infrastructure early on, provided write privileges, schemas, and data rules are strictly isolated by boundary. Physical database separation can follow later if scaling, security, availability, or operational requirements demand it.

## Common Misconceptions

- **"Having two processes means we have two independent services."** Process count does not reveal who owns data or whether one side can change without breaking the other.
- **"Giving each service its own database eliminates coupling."** Separate databases do not automatically create good contracts. Services remain tightly coupled if they rely on unstable APIs, share business rules, or must deploy together.
- **"Every query must use a synchronous API call."** Doing so can build fragile call chains and increase runtime coupling. For suitable read needs, events and local read models reduce coupling.
- **"Sharing a database server is always wrong."** Shared physical infrastructure can be reasonable. What to avoid is multiple services co-owning and arbitrarily modifying each other's business data.
- **"Independent releases mean zero coordination."** Teams still coordinate on contracts and change announcements. The goal is coordinating at published boundaries rather than synchronizing every implementation detail.

## How to Self-Check Your Design

Before concluding that services are properly separated, ask:

1. Which service holds ultimate responsibility for writing and protecting each group of business data?
2. Can a service change internal tables or storage layout without forcing other services to rewrite queries?
3. Do collaborators interact through well-documented APIs or events with explicit compatibility rules?
4. Can a new version deploy while collaborating services remain on their previous version?
5. When a deployment or rollback fails in one service, do remaining services continue operating within acceptable business limits?
6. Can tests verify boundary contracts without depending on the entire system's internal schema?

If several answers are "no," the system may look like separate services on paper while operating like a single monolith in practice. Prioritize establishing clear data ownership, defining collaboration contracts, and rolling out compatible changes incrementally. Implementation changes in one service will then cause far fewer ripple effects while services continue collaborating reliably through explicit commitments.
