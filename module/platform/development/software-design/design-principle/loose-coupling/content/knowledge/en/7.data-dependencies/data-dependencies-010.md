# Identifying Data-Owning Components and Write Authority

When multiple modules read and write the same table, it is very hard to answer who is responsible if data becomes inconsistent. One module might update an order status while bypassing another module's rules; a job might modify inventory directly without recording a reservation; a report might rely on internal table structures and break when the schema changes. These issues usually stem from unclear data ownership.

In loose coupling design, a **data owner** is the component with authority over the meaning, valid states, and update rules of a piece of data. It is responsible for maintaining invariants and publishing how other components may request changes or read information. **Write authority** defines which component is permitted to make authoritative changes to that data.

Data ownership does not necessarily mean owning a physical database server, physical schema, or storage infrastructure. Multiple modules can share one physical database, yet each business data area still needs a logical owner and a controlled update path. When ownership is clear, consumers collaborate through contracts and do not need to know how internal data is stored or maintained.

## 1. Distinguishing Storage Location from Data Ownership

A database is a physical storage location. A data-owning component is where responsibility for data meaning and validity lives. The two concepts are related, yet not identical.

For example, a sales application shares a single PostgreSQL database with tables orders, inventory, and payments. Logical ownership can be organized as follows:

| Data Area | Owning Component | Primary Responsibilities |
|---|---|---|
| Orders | Order | Order status, line items, confirmation and cancellation conditions |
| Inventory | Inventory | Available quantity, reservations, releases, and stock issue |
| Payments | Payment | Transactions, refunds, reconciliation, and payment status |
| Customers | Customer | Customer profiles and profile update rules |

Modules may be deployed in the same process and connect to the same database. However, Order should not directly modify the inventory table to reserve stock, and Inventory should not directly alter payment status. Each component invokes capabilities published by the respective owner.

A simple diagram:

~~~text
Order module -------- reserve stock request --------> Inventory module
     |                                                   |
     |                                                   +--> owns inventory data
     |                                                   +--> decides reserve / release
     |
     +-------------- payment request ---------------> Payment module
                                                         |
                                                         +--> owns transaction data
                                                         +--> decides payment status
~~~

Logical ownership can still be enforced via package boundaries, internal APIs, dedicated repositories, database roles, or architectural rules. What matters is that other modules have no arbitrary write path that bypasses the owner's rules.

## 2. Identifying Which Component Truly Owns a Data Area

Table names or where an entity is declared are not enough to determine the owner. Look for the component that understands and enforces the rules making the data valid.

Use these questions:

- **Business meaning:** which component understands what the data represents and how fields are interpreted?
- **Invariants:** which component must ensure conditions always remain true after every change?
- **Decisions:** which component has authority to accept, reject, or transition states?
- **Lifecycle:** which component creates, updates, ends, or archives records?
- **Source of truth:** if differing replicas or caches exist, where is the authoritative source to resolve conflicts?
- **Access policy:** who may read, who may request changes, and which authorization checks must run?
- **Change responsibility:** when business rules change, which team must update and test that logic?

For example, Order may hold product codes and purchased quantities, while Inventory owns allocatable stock quantities. Order owns the meaning of line items in an order; Inventory owns stock status and decides whether more stock can be reserved. Referencing the same productId does not make two modules joint owners of one piece of data.

### Ownership by Business Concept

A concept can appear in multiple data areas with different meanings. Product price in Catalog may be the current list price; price in an order is the price locked at purchase time. Catalog owns list prices, while Order owns the price snapshot applied to an order. Order should not be forced to re-read current prices to interpret an old order.

Similarly, payment transaction status and order status are two different concepts. Payment can report a transaction as approved, pending, or declined; Order decides the business status of the order based on that outcome and other conditions. Avoid using a single shared status column interpreted differently by multiple modules.

## 3. Write Authority: Who Is Permitted to Write?

A helpful principle is that each business data area has one owner responsible for authoritative changes. Other components can request changes via specified APIs, commands, or messages, without writing directly to the owner's source data.

For example, instead of letting Checkout update the available_quantity column in the inventory table:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 'P-100';
~~~

Checkout sends a request to Inventory's contract:

~~~ts
type ReserveItemsCommand = {
  orderId: string;
  items: Array<{
    productId: string;
    quantity: number;
  }>;
};

type ReserveResult =
  | { accepted: true; reservationId: string }
  | { accepted: false; reason: "insufficient-stock" };

interface Inventory {
  reserve(command: ReserveItemsCommand): Promise<ReserveResult>;
}
~~~

Inventory checks permissions, validates input, maintains invariants, and records the reservation in its own implementation. Checkout uses only the published outcome.

Write authority is not just SQL write privilege. It also includes authority to make business decisions. A module may technically have database access, yet should not use it to bypass the owner. Boundaries can be reinforced by:

- Keeping write repositories inside the owning module.
- Restricting database permissions by schema or table where appropriate.
- Not exporting directly mutable entities outside the module.
- Publishing commands or business methods instead of letting consumers call arbitrary field-update functions.
- Running architecture checks to detect cross-boundary imports or queries.
- Documenting owners and official update paths in module documentation.

## 4. Protecting Invariants at the Owner

An **invariant** is a condition that must hold true across all valid states. The data-owning component must ensure invariants are maintained whenever data changes.

For Inventory, examples include:

- Reserved quantity must not be negative.
- Total reserved quantity must not exceed allocatable quantity.
- A reservation can only be committed or released from valid states.
- Repeating the same request must not create duplicate reservations beyond idempotency guarantees.

If Order modifies inventory quantities itself, it must know all of Inventory's invariants. When Inventory adds rules about quarantined stock or warehouse allocation limits, Order could keep writing the old way and create invalid states.

An owner can expose semantically rich operations:

~~~ts
interface Inventory {
  reserve(command: ReserveItemsCommand): Promise<ReserveResult>;
  release(reservationId: string): Promise<void>;
  commit(reservationId: string): Promise<void>;
}
~~~

Operations express business intent. Consumers do not ask to "subtract the quantity column"; they ask to "reserve stock", letting Inventory apply current rules.

Encapsulating state and operations prevents consumers from producing states the owner cannot validate. When returning data to consumers, provide read-only views or DTOs rather than mutable objects directly tied to internal state.

## 5. One Authoritative Source and Replicas for Reading

In a system, the same information may be stored in multiple places for performance, availability, or query needs. Distinguish the **source of truth** from **replicas or read models**.

For example, Inventory owns stock counts. A search index or dashboard may store copies of quantities for searching and display. Those copies serve reads; they do not become the final decider on whether stock can be reserved.

| Data | Role | Write Authority |
|---|---|---|
| Stock state in Inventory | Source of truth | Inventory |
| Stock copy in search index | Read model | Consumer syncing from events or data streams |
| Available quantity cache | Temporary data for speed | Cache mechanism; not final decider |
| Inventory dashboard | Aggregated data for observation | Reporting pipeline |

Replicas can lag behind the source. If the UI displays 5 items left yet a reservation request is rejected because other orders just reserved them, that may be acceptable consistency lag. Contracts must state which data is informational only and which operations make authoritative decisions.

Do not use a read model as a write source and then try to sync back to the owner without a clear design. If multiple places can write the same concept, the system needs conflict resolution rules and final decision authority; otherwise, the source of truth exists in name only.

## 6. How to Read Another Module's Data

Not every cross-module query needs a synchronous call to the owner. The read approach should depend on freshness, consistency, access permission, and query volume requirements.

### Reading via API or Query Contract

The consumer requests data from the owner through a published API. This fits when fresh data is needed or when the owner must apply access permissions, filtering, and interpretation rules.

~~~ts
type InventorySummary = {
  productId: string;
  availableQuantity: number;
  observedAt: string;
};

interface InventoryQueries {
  getAvailability(productId: string): Promise<InventorySummary>;
}
~~~

The contract must clarify what point in time availableQuantity reflects, whether it can change immediately after being returned, and whether consumers may use it for reservation decisions or only for display.

### Reading from Read Models or Replicas

If querying multiple data areas is needed to build screens or reports, a read model can aggregate information from owners. It reduces call counts and enables query optimization without forcing owners to share write authority.

For example, an order screen can display Order info, Payment status, and delivery status from a consolidated view. Read models may update asynchronously, so clearly indicate the latest sync timestamp or how stale states are presented.

### Direct Queries on a Shared Database

In a modular monolith, modules sometimes need to query a shared physical database. This can be acceptable if reading only through published views or schemas, with access controls and without depending on volatile internal structures. Consumers should not modify the owner's tables directly.

If consumers need direct queries, clearly define:
- Which views or columns are supported read contracts.
- Where access control and tenant rules are enforced.
- Consistency levels and data lag.
- How schema changes are announced and kept compatible.
- Whether queries could impact transactional business load or locks.

Querying internal tables directly without a contract typically creates coupling to column names, relationships, and normalization layouts. Schema refactoring by the owner can break consumers even when business APIs remain unchanged.

## 7. Writing and Coordinating Changes Across Multiple Owners

A business workflow may need to update data belonging to multiple components. That does not mean one component should write directly into everyone's data.

For example, placing an order may require:
1. Creating the order.
2. Reserving stock in Inventory.
3. Requesting Payment to execute a transaction.
4. Confirming the order when business conditions are met.

Order may coordinate the workflow, yet Inventory still decides and records reservations; Payment still decides and records transactions. Each owner protects its own data.

Within a single database and transaction, an application service can coordinate multiple operations in the same transaction if modules share a consistency boundary and the design permits it. However, avoid letting the transaction coordinator directly update internal tables on behalf of owners. Rules should still execute through the authoritative component's behavior.

In distributed systems, a single local transaction cannot be assumed to span remote services. Workflows may use sagas or compensating steps. For example, if stock was reserved but payment was declined, the workflow asks Inventory to release the reservation. If payment outcome is undetermined, the system must query or reconcile before deciding on compensation.

~~~text
PlaceOrder
   |
   +--> Order: create pending order
   |
   +--> Inventory: reserve
   |       |
   |       +--> rejected: terminate per rules
   |
   +--> Payment: charge
           |
           +--> rejected: ask Inventory to release
           |
           +--> accepted: ask Order to confirm
~~~

The diagram shows the high-level coordination flow. Intermediate states, timeouts, retries, idempotency, and compensating actions must be defined in each owner's contract. Do not assume calling a compensating action always succeeds immediately; real workflows need resilience, reconciliation, and handling for compensation failures.

## 8. Write Authorization and Boundary Protection

Data ownership also relates to security. A consumer may be authorized to request an operation, yet not authorized to update every record or every field.

For example, a support agent may request cancelling an order through a workflow, yet should not be granted SQL permissions to arbitrarily modify payment status. Payment must authenticate identity and permissions in a trusted context, then apply its own business rules.

Several principles:

- Authenticate identity and permissions at the authoritative boundary; do not trust client-supplied booleans like isAdmin.
- Check tenant or data scope on every relevant request.
- Separate read permissions from write permissions when needs differ.
- Use least-privilege database accounts per module or service when feasible.
- Record audit logs for critical changes: who requested, what changed, when, and via which contract.
- Avoid sharing broad write-privileged credentials across all components.
- Control jobs, migrations, operational scripts, and admin tools because they can also write to source data.

Migrations and emergency data-fix operations are special cases. They may require higher privileges than normal application flows, yet must have controlled processes, invariant checks, and accountability logging. Admin privileges should not be used as a routine business update path.

## 9. Organizing Ownership Across Architectural Styles

### Modular Monolith

Modules run in the same process and may share a database. Boundaries are enforced via packages, interfaces, internal APIs, and access rules. Each module owns its logical data; other modules call APIs or read published views.

The advantage is coordinating in-process and occasionally sharing transactions. The risk is that sharing a database tempts developers to access another module's tables. Clearly designate the single write location and check dependencies with architecture tools or reviews.

### Microservices

Each service typically owns its own data and publishes APIs or events. Consumers do not access another service's database directly. This makes ownership clearer yet introduces distributed concerns such as latency, network errors, retries, eventual consistency, and compensation workflows.

A service can expose data via APIs or emit events for consumers to build read models. Events must have clear schemas and semantics; consumers must not treat an event as a record they can arbitrarily edit back at the source.

### Legacy Systems Sharing a Long-Standing Database

An older system may have multiple applications writing to a shared schema. It is not always possible to split immediately. You can start by inventorying tables and consumers, designating owners per data area, creating supported APIs or views, and gradually migrating write paths back to owners. During transition, measure and restrict legacy write paths to prevent two authoritative sources from coexisting.

## 10. Process for Identifying and Establishing Ownership

When designing a new module or cleaning up a system sharing data, follow these steps:

1. **List business data areas:** group data by meaning and lifecycle, not solely by tables or entities.
2. **Identify invariants:** document which conditions must hold true and which operations can change them.
3. **Select owners:** identify the component that understands the rules and holds authority over valid states.
4. **Define write authority:** specify which APIs, commands, or flows are permitted to make authoritative changes.
5. **Design read contracts:** choose APIs, query contracts, or read models based on freshness and performance needs.
6. **Separate replicas from sources:** clearly note whether caches, search indexes, reports, and projections are read-only or authoritative sources.
7. **Establish controls:** restrict database permissions, check dependencies, audit, and enforce migration processes.
8. **Plan coordination:** define transactions, events, sagas, retries, and compensating actions when workflows touch multiple owners.
9. **Test and observe:** test invariants, permissions, consistency, write paths, and affected consumers when contracts change.

A minimal ownership record might include:

| Field | Content |
|---|---|
| Data area | Business data area |
| Owner | Responsible component |
| Source of truth | Final authoritative location |
| Write interface | Permitted contract for updates |
| Read interfaces | Published APIs or views |
| Invariants | Conditions that must be maintained |
| Consumers | Components reading or requesting changes |
| Access policy | Authentication and authorization rules |
| Consistency | Commitments on freshness and effective timing |
| Evidence | Documentation, source code, or tests confirming |

## 11. Testing and Detecting Ownership Violations

Data ownership boundaries should be protected by multiple kinds of tests and architectural checks.

**Owner unit tests** verify business rules and invariants. For instance, Inventory prevents reserving beyond available stock; Order prevents out-of-workflow state transitions.

**Contract tests** verify that APIs or commands preserve the meanings, outputs, errors, and update semantics relied upon by consumers.

**Integration tests** verify that writes actually persist, transactions or optimistic locking work, and reads reflect published consistency levels.

**Authorization tests** verify that consumers cannot update data areas or records outside their permitted scope, even when calling APIs directly.

**Architecture checks** can detect cross-boundary imports, exported repositories, SQL queries accessing internal tables, or cyclic module dependencies.

Useful inspection questions:

- Does more than one component write directly to the same source data area?
- Can consumers bypass the owner using SQL, ORMs, or scripts?
- Does the owner check invariants on all update paths, including jobs and admin operations?
- Are read models or caches mistakenly used as decision sources?
- Do consumers rely on internal schemas or unpublished update orders?
- When changing a contract, can affected consumers and access rights be identified?

If a write path outside the owner is discovered, treat it as a dependency to resolve. Move the write path to an API, create an adapter, restrict permissions, or plan a data migration. Do not merely add a convention in documentation with no way to detect violations.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating the database or ops team as the business owner | Unclear who is responsible for rules and states | Document owners per data area and invariant |
| Multiple modules writing directly | Rules bypassed, states easily conflict | Designate one write authority and publish update APIs |
| Sharing mutable entities across modules | Consumers can mutate state without going through the owner | Use read-only DTOs/read models and business operations |
| Treating caches or replicas as authoritative sources | Decisions made on stale or wrong data | Distinguish sources of truth from projections |
| Assuming sharing a database is wrong in every case | Creates unnecessary infrastructure complexity | Keep a shared physical database while protecting logical boundaries |
| Enforcing permissions only in the UI | Clients can call directly or spoof permissions | Authenticate and authorize on the authoritative side |
| Forgetting jobs and operational scripts | Out-of-app write paths corrupt invariants | Bring batches, migrations, and admin tools under control |
| Merging all related data into a single owner | One module grows too broad with too many reasons to change | Split by concept, lifecycle, and business decisions |

## 13. Data Ownership Review Checklist

Before publishing a module or changing a data update path, verify:

- [ ] Are business data areas defined by meaning and lifecycle?
- [ ] Does each area have a clear logical owner and authoritative source?
- [ ] Are invariants and update decisions enforced at the owner?
- [ ] Do consumers request changes through published contracts?
- [ ] Do any SQL queries, ORMs, jobs, or scripts write outside the owner?
- [ ] Are read data, caches, search indexes, and projections distinguished from authoritative sources?
- [ ] Are consistency levels and read lag published when needed?
- [ ] Are authentication, tenant scope, auditing, and database permissions controlled?
- [ ] Do multi-owner update workflows handle timeouts, retries, and compensation?
- [ ] Are there tests protecting invariants, contracts, and write authority?

## Conclusion

Identifying data-owning components means identifying where authority over meaning, valid states, and update rules resides for a data area. Write authority should be centralized at the owner through clear business contracts; consumers read via appropriate APIs or read models without writing directly to internal structures. A physical database can be shared, yet logical ownership, authoritative sources, invariants, and write paths must be demarcated. Combining encapsulation, access control, contract testing, and monitoring of update paths reduces implicit data dependencies and limits impact when implementations change.
