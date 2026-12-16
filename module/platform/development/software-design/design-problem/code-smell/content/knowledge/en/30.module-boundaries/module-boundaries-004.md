# Detecting Widely Shared Internal Data Causing Ripple Changes Across Components

An Orders module stores status, payment information, shipping address, risk-control flags, and database-oriented fields. The Billing, Inventory, Shipping, Reporting, and Customer Portal modules all directly import the `OrderRecord` type or query the shared `orders` table directly. Initially this feels convenient: no need to create APIs or DTOs, and modules can immediately grab whichever fields they need. Yet when the Orders team replaces `payment_state` with a new state machine, adds a status-history table, and changes how addresses are stored, many other modules break and require edits even though their business logic did not change.

This is a sign of **module boundaries leaking through internal data**. A component does not merely know the information it needs; it knows the representation, schema, intermediate states, or storage layout owned by another module. When internal data is widely shared, local changes can trigger **Shotgun Surgery**, **Inappropriate Intimacy**, **Divergent Change**, or **Inappropriate Coupling** at the architectural level.

This lesson belongs to the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to recognize Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibility and maintainability; learners verify with context, tests, and metrics before choosing an appropriate refactoring. The focus of this lesson is **detecting internal data shared across module boundaries, identifying data ownership, and replacing dependencies on private structures with intentional contracts**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain module boundaries and why data ownership must travel with the authority to change rules and representation.
2. Recognize signs of widely shared internal data: importing internal entities/ORM models, directly querying another module's tables, mutating collections or fields outside the owner, and relying on intermediate states.
3. Distinguish **necessary data sharing** from **leaking implementation details**, without treating every DTO or shared database as a smell.
4. Analyze before/after Order module examples using TypeScript, query ports, immutable DTOs, commands, and domain events.
5. Choose suitable communication mechanisms: in-process APIs, module facades, read models, events, database views, or schema contracts.
6. Evaluate trade-offs in consistency, versioning, latency, duplicated data, transactions, and operability.
7. Design tests protecting contracts, ownership, dependency direction, schema migrations, and consumer behavior.
8. Propose incremental refactorings grounded in change history, tests, and metrics rather than splitting modules on gut feeling.

## 2. What Is a Module Boundary?

A module is a unit of code organization and responsibility with **internal contents** and a **contract that the rest of the system is permitted to use**. In a modular monolith, modules can reside in the same process and database while still maintaining clear logical boundaries. In a distributed system, service boundaries also carry deployment, network, data, and operational boundaries.

A useful boundary answers:

- **Which module owns which data?** Who is the source of truth for that data's state and rules?
- **Which behaviors and information does the module publish?** What meaningful capability or result do consumers need?
- **What is allowed to change internally?** Which schemas, classes, ORMs, caches, collection structures, and algorithms can change without requiring consumer edits?
- **Who has write authority?** Can consumers request changes via commands, or can they directly update fields and tables?
- **How is the contract verified?** Which types, schemas, contract tests, versions, and deprecation policies protect consumers?

A boundary does not have to match a single folder or class. A module can contain multiple classes, sub-packages, adapters, and repositories; what matters is whether **ownership and dependency direction** are clear.

### 2.1. Which Module Owns the Data?

Suppose Orders owns order status. It decides:

- Which orders can be confirmed, cancelled, or shipped.
- Which preconditions permit state transitions.
- Which totals were finalized at order placement.
- What data must be stored to reconstruct the order lifecycle.
- Which events are emitted when a business transition succeeds.

Billing may need to know the **order ID, amount, currency, and payment readiness**. That does not mean Billing must know that Orders uses an ORM entity with a `payment_state` field, an `order_status_history` table, or an `internal_risk_flag`. It needs a contract reflecting the **business meaning** it consumes.

### 2.2. Ownership Does Not Mean Only One Module Can Read

Multiple modules may need to read the same information. Good boundaries do not forbid reading; they clarify:

- Who is the source of truth?
- Through which contract do consumers read?
- Is the data a point-in-time snapshot or the latest state?
- Are consumers permitted to update it?
- When the internal schema changes, who is responsible for translating?

A module can publish a read model for multiple consumers. That is different from every consumer importing internal entities and inferring field meanings on its own.

## 3. Signs of Widely Shared Internal Data

### 3.1. Other Modules Import Internal Entities or ORM Models

~~~ts
// Bad example: Billing depends directly on Order's representation.
import { OrderRecord } from "../orders/infrastructure/order-record";

function amountToCollect(order: OrderRecord): number {
  if (order.payment_state === "CAPTURED") return 0;
  return order.total_cents - order.refunded_cents;
}
~~~

Billing knows database field names, technical status codes, and how Order represents refunds. If Order changes its schema or extracts payment history, Billing may have to change. Worse, Billing is interpreting payment rules from internal data without knowing whether that interpretation is guaranteed by Order's contract.

### 3.2. Other Modules Directly Query the Owner's Tables

~~~sql
-- Billing directly reads Order's internal table.
SELECT id, payment_state, total_cents, refunded_cents
FROM orders
WHERE id = :order_id;
~~~

The query might run fast and accurately today. Yet if Order replaces a single `payment_state` column with a `PaymentAttempt` table, Billing's query breaks even though Billing's business logic did not change. Reading internal schemas directly creates **data-layer coupling**, sometimes harder to detect than source-code imports.

### 3.3. Consumers Update Another Module's Data Directly

~~~ts
// Bad example: Fulfillment mutates Order state outside the owner.
order.status = "shipped";
order.shipped_at = new Date();
await sharedOrderRepository.save(order);
~~~

Fulfillment might bypass payment checks, inventory validation, or shipment recording. If the `shipped` status requires an invariant, Orders must own the state-transition command or expose a controlled operation.

### 3.4. Consumers Depend on Intermediate States

Another module inspects:

- `status = CONFIRMED_V2`.
- `internal_retry_count = 0`.
- `processing_stage = 4`.
- `risk_review_flag = false`.

These fields may be implementation details or internal states with no stable meaning for consumers. If consumers base decisions on them, the owner cannot freely alter its state machine or retry strategy.

### 3.5. A Schema Change Forces Multiple Modules to Edit

If renaming a field, splitting a table, adding a status, or moving from an enum to an event log forces dozens of consumers to modify code, that is evidence data boundaries may be leaking. However, if a **public contract** genuinely changes, updating consumers is reasonable. Distinguish internal changes from business/API commitment changes.

## 4. Running Scenario: Order, Billing, and Fulfillment

Consider a commerce modular monolith. Modules:

| Module | Responsibilities |
| --- | --- |
| **Orders** | Order lifecycle, confirmation/cancellation, finalized totals |
| **Billing** | Captures, refunds, reconciliation with payment gateways |
| **Fulfillment** | Stock reservation, packing, shipping |
| **CustomerPortal** | Displaying order details to customers |
| **Reporting** | Aggregating metrics and generating reports |

In this example, Orders owns order data and status transitions. Billing owns payment transactions. Fulfillment owns warehouse and shipment workflows. The modules must collaborate, yet none should directly modify another module's internal tables.

### 4.1. A Minimal Business Contract

Billing as a consumer needs to know:

- `orderId`.
- `tenantId` or customer scope per contract.
- Amount to collect.
- `currency`.
- Business eligibility state permitting collection to start.

Consumers do not need to know:

- The ORM entity class.
- Orders' internal `payment_state` if Orders does not publish it.
- Database column names.
- Status-history table layout.
- Internal risk flags.
- How Orders caches or computes totals.

### 4.2. Dependency Map Before

~~~mermaid
flowchart TD
    O["Orders: entity + ORM + schema"] --> B["Billing reads fields and queries table"]
    O --> F["Fulfillment mutates status directly"]
    O --> C["CustomerPortal imports OrderRecord"]
    O --> R["Reporting joins internal tables"]
    B --> DB["Shared database"]
    F --> DB
    C --> DB
    R --> DB
~~~

The arrows show consumers knowing Orders' internal representation. A shared database by itself is not the problem; the problem is modules **depending on schemas and write paths outside their responsibility**.

## 5. Before Refactoring: Sharing `OrderRecord` Across Modules

### 5.1. Internal Type Broadly Exported

~~~ts
// orders/infrastructure/order-record.ts
export type OrderRecord = {
  id: string;
  tenant_id: string;
  customer_id: string;
  status: "DRAFT" | "CONFIRMED" | "SHIPPED" | "CANCELLED";
  payment_state: "UNPAID" | "CAPTURED" | "PARTIALLY_REFUNDED";
  total_cents: number;
  refunded_cents: number;
  internal_risk_flag: boolean;
  processing_stage: number;
  version: number;
};
~~~

The naming and structure of this type reflect storage layout. Exporting it from infrastructure makes it easy for other modules to import, even though they should not depend on every field.

### 5.2. Billing Interprets Order State Itself

~~~ts
import { OrderRecord } from "../orders/infrastructure/order-record";

function amountToCollect(order: OrderRecord): number {
  if (order.payment_state === "CAPTURED") return 0;
  if (order.status !== "CONFIRMED") {
    throw new Error("ORDER_NOT_READY_FOR_PAYMENT");
  }
  return order.total_cents - order.refunded_cents;
}
~~~

This code ties Billing to Orders' status names and refund representation. If Billing truly owns payment transactions, it should receive a **valid collection request** or a contract specifying the amount due; it should not guess Order's internal state machine.

### 5.3. Fulfillment Mutates State Directly

~~~ts
import { OrderRecord } from "../orders/infrastructure/order-record";

async function markShipped(order: OrderRecord): Promise<void> {
  order.status = "SHIPPED";
  order.processing_stage = 4;
  await saveOrderRecord(order);
}
~~~

Fulfillment is modifying state owned by Orders. If Order must check captured payment, shipment authorization, or prevent duplicate state transitions, those rules are bypassed.

### 5.4. CustomerPortal Depends on Schema Just to Render

~~~ts
function orderCardTitle(order: OrderRecord): string {
  return order.status === "SHIPPED"
    ? "Order is on the way"
    : "Order " + order.id;
}
~~~

Even the UI knows internal enum values. If Orders switches to another workflow, the UI must learn the new implementation. A screen-focused read model can expose stable display statuses without leaking the state machine.

## 6. Why Does This Kind of Sharing Create Change Cost?

### 6.1. Internal Schemas Become Unmanaged APIs

When consumers directly use columns, classes, or enums, those details turn into an implicit contract. Yet implicit contracts usually lack:

- An accountable owner.
- Versioning rules.
- Documentation of semantics and units.
- Backward-compatibility policies.
- Contract tests.
- A deprecation process.

When the owner changes implementation, consumers discover it via compile errors, broken queries, or wrong runtime data. There is no clear place to see **which changes are allowed**.

### 6.2. One Field Can Carry Multiple Meanings

For instance, `status = CONFIRMED` might be read by Billing as eligible for capture, by Fulfillment as eligible to reserve stock, and by CustomerPortal as order confirmed. Those meanings are not necessarily identical. If Orders changes its workflow, consumers may interpret the same enum differently.

### 6.3. Scattered Write Authority Makes Invariants Unenforceable

If multiple modules write to the `orders` table, Orders cannot guarantee every change passes through its business logic. Syntactically valid SQL can still create invalid states. With multiple write paths, testing a single `Order` method is insufficient to prove system-wide invariants.

### 6.4. Broad Change Propagation Increases Coordination

An internal refactoring that should only touch Orders ends up requiring edits in Billing, Fulfillment, UI, Reporting, and their migrations. Teams have to coordinate releases, synchronize schemas, and handle older consumers. This is **Shotgun Surgery at the module level**.

### 6.5. Exposing Internal Data Can Also Be a Security Risk

Fields like `internal_risk_flag`, `fraud_review_reason`, or personally identifiable details should not be exposed to every consumer merely because an entity is shared. Contract boundaries help **expose only necessary data**, though runtime authorization, tenant isolation, and permission checks are still required.

## 7. Not Every Data Sharing Pattern Is a Smell

Before refactoring, distinguish valid cases:

| Case | Can Be Reasonable When | What Must Be Clarified |
| --- | --- | --- |
| Multiple modules read the same DTO | The DTO is a stable read-only contract | Version, exposed fields, and freshness |
| Same database | Clear schema ownership, write rights, and contracts | No arbitrary access to internal tables |
| Shared value object | Stable concept with minimal domain-specific coupling | Avoid turning shared-kernel into a dumping ground |
| Event integration | Consumers need to react to business events | Schema version, idempotency, ordering |
| Reporting projection | Reports need efficient aggregated queries | Projection is derived data, not a write source |
| Shared library | Stable API genuinely needed by many consumers | Avoid dragging heavy dependencies into every module |

### 7.1. Sharing Contracts Differs from Sharing Implementation

A small type like **`Money { amount, currency }`** can be a shared contract if units, rounding, and invariants are stably defined. Conversely, an ORM model with lazy relations, internal statuses, persistence metadata, and a `save` method should not become a contract just because several modules need a few fields.

### 7.2. Read-Only Does Not Mean Zero Coupling

Read-only consumers can still be broken when schemas change. Read-only access prevents bad writes, but does not solve representation coupling by itself. Distinguish:

- **Public read model:** designed for consumers, with schema/versioning and semantics.
- **Internal entity:** serves the owner's invariants and persistence.
- **Snapshot:** data finalized at a point in time, not necessarily the latest state.
- **Projection:** derived data for queries/reporting, potentially lagging behind.

## 8. Design After Refactoring: Orders Publishes Meaningful Contracts

The goal is not to forbid Billing from reading Order data. The goal is for Orders to decide **which data and behaviors are published**.

### 8.1. Creating Focused Read Models

~~~ts
export type OrderPaymentSummary = Readonly<{
  orderId: string;
  tenantId: string;
  paymentEligibility: "ready" | "not_ready" | "settled";
  amountDueCents: number;
  currency: "VND" | "USD";
  version: number;
}>;

export type CustomerOrderSummary = Readonly<{
  orderId: string;
  displayStatus:
    | "awaiting_confirmation"
    | "preparing"
    | "shipping"
    | "completed"
    | "cancelled";
  totalCents: number;
  currency: "VND" | "USD";
}>;
~~~

The two read models serve two distinct needs:

- Billing receives payment eligibility and amount due.
- CustomerPortal receives display status and total amount.

They do not expose `internal_risk_flag`, `processing_stage`, or ORM structure. Public statuses are contract vocabulary; Orders maps its internal state machine onto those statuses.

### 8.2. Exposing Ports in the Module's Public API

~~~ts
export interface OrderQueries {
  paymentSummary(
    orderId: string,
    tenantId: string
  ): Promise<OrderPaymentSummary | null>;

  customerSummary(
    orderId: string,
    tenantId: string
  ): Promise<CustomerOrderSummary | null>;
}

export interface OrderCommands {
  confirm(
    orderId: string,
    tenantId: string,
    expectedVersion: number
  ): Promise<void>;

  recordShipment(
    orderId: string,
    tenantId: string,
    trackingNumber: string,
    expectedVersion: number
  ): Promise<void>;
}
~~~

The contract separates **queries** and **commands**. Consumers can ask for information or request an action; they cannot submit a mutated entity for Orders to persist arbitrarily. `expectedVersion` illustrates concurrency control; real implementations must define conflict errors and retries.

### 8.3. Implementation Maps from Internal Data

~~~ts
type InternalOrderRecord = {
  id: string;
  tenant_id: string;
  status: "DRAFT" | "CONFIRMED" | "PACKING" | "SHIPPED" | "CANCELLED";
  payment_state: "UNPAID" | "CAPTURED" | "PARTIALLY_REFUNDED";
  total_cents: number;
  refunded_cents: number;
  internal_risk_flag: boolean;
  processing_stage: number;
  version: number;
};

function toPaymentSummary(
  row: InternalOrderRecord
): OrderPaymentSummary {
  const paymentEligibility =
    row.status !== "CONFIRMED"
      ? "not_ready"
      : row.payment_state === "CAPTURED"
        ? "settled"
        : "ready";

  return {
    orderId: row.id,
    tenantId: row.tenant_id,
    paymentEligibility,
    amountDueCents: Math.max(0, row.total_cents - row.refunded_cents),
    currency: "VND",
    version: row.version
  };
}
~~~

This is an illustrative mapper, not a complete payment model. In a real system, the remaining amount due cannot always be derived as `total - refunded`; there may be multiple captures, partial authorizations, fees, adjustments, and multiple currencies. What matters here is that **mapping logic and contract meaning belong to Orders**, while Billing receives an explicit read model.

### 8.4. Billing Depends Only on the Contract

~~~ts
class BillingUseCase {
  constructor(private readonly orders: OrderQueries) {}

  async prepareCollection(
    orderId: string,
    tenantId: string
  ): Promise<{ amountCents: number; currency: "VND" | "USD" }> {
    const summary = await this.orders.paymentSummary(orderId, tenantId);
    if (!summary) throw new Error("ORDER_NOT_FOUND");
    if (summary.paymentEligibility === "not_ready") {
      throw new Error("ORDER_NOT_READY_FOR_PAYMENT");
    }
    if (summary.paymentEligibility === "settled") {
      return { amountCents: 0, currency: summary.currency };
    }

    return {
      amountCents: summary.amountDueCents,
      currency: summary.currency
    };
  }
}
~~~

Billing knows the **meaning of `paymentEligibility`**, without knowing which enum Order uses internally or how many tables it has. Still, Billing continues to own its own rules for payment authorization, capture idempotency, and reconciliation; a read model does not turn Orders into the owner of all payments.

## 9. Write Behavior: Asking the Owner to Change State

### 9.1. Before: External Module Mutates Entity

~~~ts
async function fulfillOrder(
  order: InternalOrderRecord,
  save: (row: InternalOrderRecord) => Promise<void>
): Promise<void> {
  if (order.payment_state !== "CAPTURED") {
    throw new Error("PAYMENT_NOT_CAPTURED");
  }
  order.status = "SHIPPED";
  order.processing_stage = 4;
  await save(order);
}
~~~

Fulfillment knows internal fields and executes a state transition belonging to Orders. Even if it checks `payment_state` accurately, it can miss other conditions such as whether a shipment was already recorded, whether the order was cancelled, or whether the version changed.

### 9.2. After: Orders Publishes a Command

~~~ts
class FulfillmentUseCase {
  constructor(
    private readonly orders: OrderCommands,
    private readonly shipmentProvider: ShipmentProvider
  ) {}

  async ship(
    orderId: string,
    tenantId: string,
    expectedVersion: number
  ): Promise<void> {
    const label = await this.shipmentProvider.createLabel(orderId);
    await this.orders.recordShipment(
      orderId,
      tenantId,
      label.trackingNumber,
      expectedVersion
    );
  }
}
~~~

Fulfillment coordinates with the shipping provider and then asks Orders to record the shipment via command. Orders validates status, tenant, tracking number, and version before updating. The snippet illustrates boundaries only; real systems must handle cases where the provider creates a label successfully but the command fails—for example, idempotency, cancelling the label, or saga/compensation.

### 9.3. A Command Is Not Arbitrary Edit Access

An API like `updateOrder(fields)` letting consumers pass arbitrary statuses, payment states, and internal flags still leaks write authority. Commands should express **business intent** and accept only the data needed. The owner decides whether that intent is valid.

## 10. Choosing Inter-Module Communication

No single communication style fits every need. Choose based on **data freshness, coordination needs, latency, ownership, and consistency**.

| Communication Style | Fits When | Risks / Management Needed |
| --- | --- | --- |
| In-process API/port | Modular monolith, synchronous result needed | Dependency direction, contract stability |
| Module facade | Need a single entry point for queries/commands | Avoid facade merely forwarding every internal detail |
| Read model/DTO | Consumer needs a meaningful subset of fields | Schema version, freshness, access control |
| Domain/integration event | Consumer reacts after a business change | Eventual consistency, duplicates, ordering, versioning |
| Owner-controlled database view | Reports need stable SQL queries | DB permissions, semantics, migrations, and query coupling |
| Network API | Independently deployed services | Timeouts, retries, auth, schema evolution, observability |
| Shared library | Stable concept/contract used broadly | Versioning, dependency bloat, release coordination |

### 10.1. Modular Monoliths Still Need Boundaries

Two modules in the same process can call each other through interfaces and objects directly. You do not need HTTP APIs just to feel decoupled. A **public module API** and import rules can suffice, provided consumers do not import internal implementations.

### 10.2. Microservices Do Not Automatically Have Good Boundaries

Splitting services while sharing a database, joining internal tables, and relying on each other's enums can merely shift coupling from compile time to deployment/runtime. A network boundary does not create data ownership by itself. Services still need explicit contracts, versioning, and write ownership.

## 11. Shared Databases: Sharing Infrastructure or Sharing Ownership?

An organization may run one physical database for multiple modules to lower operational cost. That does not mean every module can read/write every table.

### 11.1. One Database, Multiple Schemas or Ownership Zones

For example:

- Schema `orders` belongs to the Orders module.
- Schema `billing` belongs to the Billing module.
- Schema `fulfillment` belongs to the Fulfillment module.
- Billing's DB role only has permission to read granted views/contracts and write Billing tables.
- Fulfillment's DB role cannot directly `UPDATE orders.status`.

Database permission boundaries complement source-code import rules. They help catch unauthorized access even if a developer accidentally writes a direct query.

### 11.2. Database Views Can Serve as Read Contracts

~~~sql
-- View intentionally published by Orders for Billing.
CREATE VIEW orders_public.payment_summary AS
SELECT
  id AS order_id,
  tenant_id,
  CASE
    WHEN status <> 'CONFIRMED' THEN 'not_ready'
    WHEN payment_state = 'CAPTURED' THEN 'settled'
    ELSE 'ready'
  END AS payment_eligibility,
  GREATEST(total_cents - refunded_cents, 0) AS amount_due_cents,
  version
FROM orders_private.order_record;
~~~

A view can reduce field leakage and let Orders evolve internal tables. However, the view still needs a **schema contract**, SELECT permissions, versioning, and a migration process. If Billing relies on private fields or treats the view as writable, boundaries remain unclear.

### 11.3. Avoid Letting Consumers Join Private Tables Directly

~~~sql
-- Example implementation coupling: Billing joins Orders' private tables.
SELECT o.id, s.payment_state, r.refunded_cents
FROM orders_private.order_record o
JOIN orders_private.payment_state_history s ON s.order_id = o.id
JOIN orders_private.refunds r ON r.order_id = o.id
WHERE o.id = :order_id;
~~~

Even if the query runs fast, the consumer now depends on how Orders splits history and refunds. When cross-module queries are needed for reporting, consider a **data warehouse/projection**, an owner-published view, or a sync pipeline with its own schema.

### 11.4. Write Authority Must Be Stricter Than Read Authority

A consumer reading a projection might tolerate data a few seconds stale. A consumer writing Order state can break invariants immediately. Therefore, enforce a clear **single writer/owner** for business data. You can have multiple read copies; you should not have multiple places deciding canonical state.

## 12. Domain Events and Read Projections

When Billing needs to react to an Order being confirmed, Orders can emit an integration event instead of letting Billing continually read internal fields.

### 12.1. Events Publish Business Occurrences

~~~ts
type OrderConfirmedV1 = Readonly<{
  eventType: "orders.order-confirmed.v1";
  eventId: string;
  orderId: string;
  tenantId: string;
  totalCents: number;
  currency: "VND" | "USD";
  occurredAt: string;
}>;
~~~

The event publishes what consumers need to react. It should not contain the full `OrderRecord`, ORM metadata, `internal_risk_flag`, or every field just because the producer happens to have them. An event is an **integration contract**, not an entity dump.

### 12.2. Consumers Build Their Own Projections

Billing can receive `OrderConfirmedV1` and create a pending-collection record in Billing's own data model. Orders does not need to know how Billing stores payment attempts. If the event is redelivered, the consumer must be idempotent by `eventId` or a defined business key.

### 12.3. Eventual Consistency Is an Intentional Trade-Off

After Order emits the event, Billing may not update its projection instantaneously. During that window, a Billing query might not see the new order yet. The design must specify:

- Does the consumer need fresh data immediately or tolerate delay?
- Does the API return a pending state or wait for processing?
- Is there a synchronous lookup when immediate confirmation is needed?
- How are retries and dead-letter queues handled?
- How does the consumer rebuild its projection?

Do not use events merely because "the architecture feels cleaner" if the use case needs a synchronous result and the modules share a process. A query port may be simpler.

### 12.4. Transactional Outbox and Failures Between Writes and Event Publishing

If Orders commits to the database and crashes before publishing the event, Billing may never receive the update. If it publishes before commit and the transaction rolls back, consumers receive an event that never happened. **Transactional outbox** is one option: persist the Order change and an outbox record in the same transaction, then let a publisher dispatch with retries. Consumers must still be idempotent.

This is an integration consistency problem; creating DTOs or interfaces alone does not solve it.

## 13. Snapshots, Projections, and Sources of Truth

### 13.1. A Snapshot Is Data Finalized at a Point in Time

An invoice may store:

- `totalCents`.
- `currency`.
- `shippingFeeCents`.
- `taxCents`.
- `policyVersion`.
- `issuedAt`.

When re-reading the invoice, the system uses the issued snapshot rather than recalculating with current fee schedules. This is **meaningful historical data**, not accidental duplication of the Orders table.

### 13.2. A Projection Is Derived Data for Reading

CustomerPortal can maintain a projection holding `orderId`, `displayStatus`, `totalCents`, and `updatedAt`. The projection is updated from events or queries. It can lag and can be rebuilt from the source of truth or event log if designed to support it.

### 13.3. Do Not Write Projections Back into the Owner

If CustomerPortal edits `displayStatus` in its projection and writes it back to `orders.status`, it turns derived data into a write source. Keep one clear direction: the owner mutates canonical state; projections update per contract.

## 14. Schema Evolution and Contract Compatibility

A module publishing DTOs/events must also manage change. Boundaries do not mean contracts never change; they mean **changes are recognized and managed**.

### 14.1. Changes That Tend to Be Compatible

- Adding an optional field with clear default/semantics.
- Adding an enum value if consumers are designed to handle unknown values safely.
- Adding new endpoints/queries without breaking existing ones.
- Publishing a new event version alongside older consumers during migration.

Not every change in this list is always safe; check code generators, validation schemas, and consumer exhaustiveness checks.

### 14.2. Changes That Can Break Consumers

- Renaming or removing a required field.
- Changing units from cents to dollars under the same field name.
- Changing the meaning of a status.
- Changing nullability.
- Changing snapshot timing or consistency guarantees.
- Deleting an event version while old consumers still exist.

### 14.3. Version Semantics, Not Just Field Names

A field `amountCents` needs clear specification of:

- Currency.
- Whether taxes/fees are included.
- Whether it is an estimate or finalized price.
- When the value was calculated.
- Whether negative values are allowed.

Having the right field name is insufficient if semantics are ambiguous. A consumer can compile cleanly yet compute wrong results because it interpreted the meaning differently.

### 14.4. Deprecation Process

1. Publish the new contract and rationale for the change.
2. Support both versions in parallel for the required window.
3. Migrate consumers and monitor usage of the old contract.
4. Run contract tests against supported consumer versions.
5. Remove the old contract once no consumers remain and versioning policy permits.

Do not edit a public field directly and hope every consumer deploys simultaneously.

## 15. Step-by-Step Refactoring Process for Widely Shared Internal Data

### Step 1. Map Owners and Consumers

List entities, tables, events, DTOs, package imports, queries, and write paths. Record which module is owner, which reads, and which writes or infers rules itself.

### Step 2. Pick a Real Change to Trace

For example, changing how payment state is stored. Trace every file, module, query, test, and migration touched. Classify each edit:

- Consumer must change because a public contract genuinely changed.
- Consumer changes because it imports internal implementation.
- Consumer changes because it duplicated the owner's rules.
- Tests/configs/schemas need legitimate updates.

### Step 3. Identify Minimal Data Consumers Need

Do not export the whole entity. Determine which fields each consumer needs, for which decision, at what freshness, under which tenant scope, and with which permissions.

### Step 4. Create Named Contracts with Semantics

Choose query DTOs, commands, events, or views. Document units, statuses, errors, versions, consistency, and permission scope. Do not merely rename `OrderRecord` to `OrderDto` while keeping every internal field.

### Step 5. Put Mapping on the Owner Side

The owner maps from schema/ORM to public contracts. Consumers must not join or interpret internal tables themselves. Verify mappers do not accidentally leak sensitive fields.

### Step 6. Migrate One Consumer First

Migrate Billing or CustomerPortal first, add contract tests, and observe results. Keep compatibility adapters if multiple consumers cannot migrate at once.

### Step 7. Restrict Imports and DB Permissions

Hide internal exports, enforce package boundaries, lint rules, or architecture tests. If using a shared database, grant roles and views by owner and revoke invalid direct write permissions.

### Step 8. Route Writes Through the Owner

Replace direct entity/table updates with meaningful commands. Enforce authorization, tenant isolation, invariants, idempotency, and optimistic concurrency.

### Step 9. Remove Old Access Paths

Delete internal type exports, old queries, and database grants only after confirming no consumers remain. Do not delete supported public APIs without migration.

### Step 10. Re-Measure Change Cost

Use a simulated internal schema change or the next real ticket to test: do consumers still need edits? Did the number of coordinating modules drop? Did the new contract complicate testing or add unacceptable latency?

## 16. Testing Module Boundaries

### 16.1. Contract Test for Queries

~~~ts
import assert from "node:assert/strict";

const expected: OrderPaymentSummary = {
  orderId: "ORD-A1B2C3",
  tenantId: "TENANT-1",
  paymentEligibility: "ready",
  amountDueCents: 125_000,
  currency: "VND",
  version: 7
};

const fakeOrders: OrderQueries = {
  async paymentSummary(orderId, tenantId) {
    if (orderId !== expected.orderId || tenantId !== expected.tenantId) {
      return null;
    }
    return expected;
  },
  async customerSummary() {
    return null;
  }
};

const billing = new BillingUseCase(fakeOrders);
assert.deepEqual(
  await billing.prepareCollection("ORD-A1B2C3", "TENANT-1"),
  { amountCents: 125_000, currency: "VND" }
);

await assert.rejects(
  () => billing.prepareCollection("ORD-A1B2C3", "TENANT-OTHER"),
  /ORDER_NOT_FOUND/
);
~~~

This test confirms the consumer uses the contract and passes tenant scope. It does not prove the real implementation queries accurately or enforces tenant isolation in the database; an integration test with the adapter is needed.

### 16.2. Testing That Consumers Do Not Import Internals

Architecture tests or lint rules can forbid:

- Billing importing paths under `orders/infrastructure`.
- Fulfillment importing `OrderRecord` or internal repositories.
- CustomerPortal accessing the `orders_private` schema.
- External modules writing to tables owned by Orders.

Rules should reflect the actual repository layout and include approved exceptions for adapters/migrations. Do not ban all cross-module dependencies; consumers still need public APIs.

### 16.3. Testing Commands Protect Invariants

For the `recordShipment` command, test cases including:

- Order does not exist.
- Tenant mismatch.
- Payment has not met preconditions.
- Order already cancelled or shipped.
- Invalid tracking number.
- Stale `expectedVersion` triggers conflict.
- Retrying the same command does not duplicate shipments if the contract requires idempotency.

Tests should go through the public command API rather than mutating internal fields directly to construct invalid fixtures.

### 16.4. Testing Schema and Event Compatibility

For integration events:

- Producer emits the right schema version.
- Consumer handles older events during the compatibility window.
- Unknown optional fields do not break consumers unexpectedly.
- Unknown event types are handled per policy.
- Duplicate events do not cause duplicate side effects.
- Projections can be rebuilt or reconciled when needed.

### 16.5. Testing Database Permissions

When using separate schemas, integration tests or deployment checks confirm:

- The Billing role can read published views.
- The Billing role cannot read unnecessary private tables.
- The Fulfillment role cannot update `orders.status` directly.
- The Orders role has write permissions for canonical state.

Source-code boundaries and database permissions reinforce each other. A lint rule cannot stop ad-hoc queries run outside the app; DB permissions cannot stop code from importing wrong types if grants remain broad.

## 17. Measurement and Evidence

| Observation | What It May Indicate | Limitations |
| --- | --- | --- |
| Modules importing owner's internal entities | Implementation leakage | Some stable shared kernels/types may be valid |
| Consumers querying private tables | Schema coupling | Reporting may use published views |
| Modules with write access to canonical tables | Multiple writers, hard-to-protect invariants | Controlled migration/admin roles may exist |
| Files/modules edited per internal schema change | Change propagation | Legitimate public contract changes still require consumer updates |
| Fan-out from an entity/schema | Broad dependency scope | Multiple read-only consumers are not inherently bad |
| Co-change frequency | Modules may share a reason to change | Correlation does not prove bad coupling |
| Bugs caused by inconsistent state | Evidence of distributed write paths | Needs root-cause and transaction analysis |
| Duplicated rule copies in consumers | Scattered business knowledge | May represent different versions or snapshots |
| Release coordination time | Change boundaries not yet independent | Also depends on organizational process |
| Contract test failures | Consumers impacted by contract changes | Can catch breaking changes early |
| Projection lag/freshness | Cost of read models/events | Must be weighed against business requirements |

There is no universal threshold such as "more than three modules reading an entity is a smell." Look at **which fields consumers know, what they use them for, whether they have write access, and how internal changes propagate**.

## 18. Distinguishing from Related Code Smells

| Code Smell | Relationship to Module Boundaries | Diagnostic Question |
| --- | --- | --- |
| **Shotgun Surgery** | One internal change forces many consumers to edit | Do consumers depend on schemas/logic not belonging to them? |
| **Divergent Change** | One owner module changes for multiple independent reasons | Is the owner bundling disparate policies together? |
| **Inappropriate Intimacy** | Other modules know owner's private fields, states, or collections | Are consumers digging too deeply into representation? |
| **Feature Envy** | One module uses another's data to make its own decisions | Does the rule belong to the data's owner? |
| **Duplicate Code** | Multiple modules compute the same rule themselves | Is there a single policy with stable semantics? |
| **Large Class** | Owner can accumulate too many responsibilities if absorbing all logic | Should internal policies be separated without creating a giant module? |
| **Middle Man** | A facade may only forward without adding a contract | Does the facade actually hide data or merely pass through every field? |

These smells can co-occur without replacing one another. A module with a public DTO read by multiple consumers is not automatically Inappropriate Intimacy. A module with many consumers is not automatically Shotgun Surgery if the contract is stable and changes are intentional.

## 19. Common Pitfalls

**"Just renaming an entity to DTO gives us a boundary."** No. If the DTO still exposes every internal field and consumers keep relying on the state machine/ORM, coupling remains.

**"Never share a database."** False. One physical database can serve multiple modules when schema ownership, access rights, and contracts are controlled.

**"Everything must go through HTTP APIs."** No. A modular monolith can use in-process interfaces or module facades. Adding unnecessary network boundaries increases latency and operational cost.

**"Events are always better than queries."** No. If a consumer needs a synchronous result, a query port can be clearer and simpler. Events fit asynchronous reactions where eventual consistency is acceptable.

**"Read-only has no coupling."** False. Consumers can still depend on schemas and semantics. Read-only primarily restricts writes; it does not automatically stabilize representation.

**"A shared kernel solves all sharing."** No. If a shared kernel holds entities, ORMs, enums, and policies from multiple domains, it can become a heavily coupled central module.

**"Owning data means owning every related piece of logic."** No. Billing still owns capture/refund; Fulfillment still owns shipment. Orders owns order state and publishes the information consumers need.

**"Duplicating data is always wrong."** No. Projections, caches, and snapshots can be necessary for scaling, fast reads, or historical accuracy. Define the canonical owner, freshness, rebuild mechanism, and write rights.

**"Splitting folders finishes the job."** No. If modules still import each other's implementations or join private tables, boundaries exist only on diagrams.

**"Typed contracts mean no runtime validation is needed."** False. JSON, event brokers, databases, and plugins carry runtime data; parse, validate, and version-check them.

## 20. Case-Based Exercises and Reference Solutions

### Exercise 1. Consumer Imports ORM Entity

Billing imports `OrderRecord` from `orders/infrastructure` and reads `payment_state`, `total_cents`, and `refunded_cents` to compute the amount to collect.

**Hint:** This is representation coupling and likely Feature Envy/Inappropriate Intimacy. Determine what amount and business state Billing needs; have Orders publish `OrderPaymentSummary` or a clear command/query. Billing should not infer internal state machines.

### Exercise 2. One Database for Multiple Modules

Orders and Billing share a PostgreSQL cluster. Each module has its own schema; Billing reads only the `payment_summary` view published by Orders.

**Hint:** This can be a valid boundary. Verify the view has a contract/version, semantics, SELECT grants, and a clear owner; Billing does not write Orders tables or join private tables. There is no need to split physical databases just to follow a formalistic rule.

### Exercise 3. CustomerPortal Stores a Projection

CustomerPortal keeps `orderId`, `displayStatus`, and `totalCents`, updated from `OrderConfirmed` and `ShipmentRecorded` events.

**Hint:** A projection can be reasonable if it is a derived read model with rules for duplicates/out-of-order events, acceptable lag, and a rebuild path. Do not allow the projection to become a canonical status write source.

### Exercise 4. Internal Schema Change Breaks Multiple Modules

Orders changes `status` from an enum to a state-history table. Billing, Reporting, and Fulfillment all have to update queries.

**Hint:** If consumers query private tables, this is evidence of schema leakage. Create public contracts/views/query ports, migrate consumers, and manage migrations. If public status APIs genuinely changed semantics, consumer updates are legitimate and need versioning.

### Exercise 5. Two Modules Both Write Order

Fulfillment writes `shipped`, while Orders writes `cancelled`. Two concurrent requests race and the final status depends on commit order.

**Hint:** Multiple writers exist for canonical state. Route state transitions through Orders via commands with `expectedVersion`/transactions; Fulfillment orchestrates shipment without mutating fields directly. Test races and idempotency.

### Exercise 6. A DTO with Many Fields

Orders publishes `OrderSummary` containing `id`, `displayStatus`, `total`, `currency`, `customerName`, `riskFlag`, `paymentState`, `internalRetryCount`, and `persistenceVersion` for every consumer.

**Hint:** The DTO mixes needs across consumers and exposes sensitive/internal fields. Create use-case read models such as `CustomerOrderSummary` and `OrderPaymentSummary`; enforce authorization, tenant scope, and semantics. Do not fracture into tiny DTOs when consumers genuinely share one contract.

### Exercise 7. Duplicate Event Delivery

Billing receives `OrderConfirmed` twice and creates two `PaymentAttempt` records.

**Hint:** Event contracts need `eventId`/correlation and consumer idempotency on an appropriate key. Outbox prevents losing events between commit and publish, but does not guarantee single delivery by the broker. Consumers must tolerate duplicates.

### Exercise 8. Invoices Must Preserve Historical Pricing

`ShippingPolicy` increases from 20,000 to 25,000 cents. Reopening an old invoice must still display the fee at issuance time.

**Hint:** Persist a snapshot of fees and `policyVersion` at issuance. Do not query current policy to recompute old invoices. Snapshots are historically meaningful data, not arbitrary internal sharing.

### Exercise 9. Shared Library Holds `OrderRecord`

A `common-types` package exports `OrderRecord`, status enums, and ORM decorators used by five modules.

**Hint:** The shared library has become a channel for implementation leakage. Separate minimal public contracts from persistence models; plan versioning and consumer migration. Avoid stuffing everything into a giant shared kernel.

### Exercise 10. Direct Queries Are Faster Than APIs

Reporting needs to aggregate millions of orders. Calling Orders API per `OrderSummary` makes reports slow.

**Hint:** You do not have to call an API row-by-row. Build a warehouse, CDC pipeline, or owner-published read projection/view. Reporting data can lag, yet still requires schema contracts, lineage, access control, and a rebuild mechanism. Performance does not justify uncontrolled reads of private tables.

## 21. Data Boundary Review Checklist

Before approving a cross-module change, ask:

1. Which module is the **canonical owner** of the data and invariants?
2. Which data/behavior does the consumer need to complete its use case?
3. Does the contract expose internal fields, technical enums, ORMs, or intermediate states?
4. Is the consumer allowed to write, or should it request the owner to run a command?
5. Is the read model a snapshot, projection, or latest state? What is the freshness guarantee?
6. Are tenant scope, authorization, and sensitivity classification explicit?
7. Do schemas/events/APIs have versioning, semantics, errors, and deprecation policies?
8. If the owner changes its internal schema while keeping the contract, must consumers change?
9. If the consumer needs cross-module transactions, which consistency mechanism guarantees them?
10. Which tests verify contracts, dependency direction, DB permissions, and consumer behavior?
11. Can legacy internal access paths be removed after migration?
12. Does the refactoring create an empty facade or a central shared library?

## 22. Summary

Internal data becomes widely shared when consumers depend on **entities, ORMs, schemas, status fields, or write paths** belonging to another module. This causes local changes to ripple widely, hinders the owner from protecting invariants, and produces smells like Shotgun Surgery, Inappropriate Intimacy, Duplicate Code, or Feature Envy.

The solution is neither forbidding all sharing nor forcing every module onto HTTP APIs. Identify the **canonical owner**, publish queries/commands/read models/events with clear semantics, restrict write access, and manage versioning/consistency. A physical database can be shared; a projection can be replicated; an event can communicate asynchronously—as long as **the source of truth, ownership, and contracts** are well defined.

Good refactoring lets the owner evolve internal representations without dragging consumers along, while ensuring consumers receive the exact data and behaviors they need. The goal is to **reduce coupling to implementation details, protect data and invariants in the right place, and ensure every cross-boundary change propagates intentionally, tested, and governable**.
