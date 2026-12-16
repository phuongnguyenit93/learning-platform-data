# Evaluating Coupling Caused by Shared Tables, Schemas, and Queries

**Chapter:** Data Dependencies  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Multiple modules may be split into separate packages or services yet remain tightly coupled through the database. A module reading tables owned by another module directly, a query joining multiple tables across different business domains, or multiple teams editing one schema can cause data changes to ripple widely. When column names, status meanings, foreign keys, or table layouts change, consumers have to update accordingly.

Sharing a database is not automatically bad design. A monolithic application can share a database and still maintain clear module boundaries if data ownership, access APIs, and change rules are well governed. Conversely, independently deployed services can still be tightly coupled if all of them query and write to each other's internal tables.

What needs to be evaluated is the degree of coupling that sharing creates: who owns the data, who is allowed to read or write, which assumptions sit inside queries, and how many consumers a schema change affects. This lesson helps identify those dependency forms, assess the risks of cross-module queries, and choose appropriate data boundaries to reduce cascading impact.

## 1. Forms of Coupling When Sharing Data

### 1.1. Table and Schema Structure Coupling

Consumers directly know how data is organized. For instance, the Billing module reads `orders.customer_id`, `orders.total_amount`, and `orders.status`; the Shipping module reads `orders.delivery_address` and `orders.fulfillment_status`. When the `orders` table is normalized into multiple tables or a column is renamed, all consumers may need edits.

Common signs:

- queries depend on column names, data types, nullability, or default values of internal tables;
- consumers use `SELECT *` and map entire rows into their own objects;
- business code directly accesses ORM entities or relationships managed by another module;
- multiple modules create migrations or alter indexes, constraints, and triggers on the same table;
- consumers assume a column is always present or always populated as soon as a record is created.

Structural coupling turns a storage decision into an implicit commitment to every place reading the data.

### 1.2. Data Semantics Coupling

Two modules can use the same column yet interpret its meaning differently. For example, `orders.status = 'completed'` might be understood by Billing as paid, while Shipping understands it as delivered. One shared value with multiple interpretations creates hard-to-spot business bugs.

Semantic coupling also appears when:

- `amount` does not specify currency unit or rounding rules;
- `created_at` is interpreted as local time in one module and UTC in another;
- `is_active` means an unlocked account in one place but an active contract in another;
- a `cancelled` status is shared even though cancellation rules for orders, payments, and shipments differ;
- a nullable column is interpreted differently across consumers as "unknown", "not applicable", or "unprocessed".

The schema can stay unchanged while behavior breaks if data meaning shifts. Therefore, data contracts must describe semantics, value domains, units, and state transition rules, not just column names.

### 1.3. Query and Access Pattern Coupling

Consumers can depend on query structures, joins, result ordering, SQL functions, views, or stored procedures. If a module directly joins another module's internal tables, it builds its own way of reading data that the owning module may not intend to maintain.

For example, a revenue report might join `orders`, `payments`, `refunds`, and `delivery_events`, and infer which orders count as completed. When revenue recognition rules change, the reporting query may not be updated simultaneously with business logic.

Queries become part of the data contract when consumers rely on:

- specific columns and joins;
- status filtering and deleted-record handling;
- result ordering, pagination, and determinism;
- transaction behavior and isolation levels;
- syntax or features specific to a database management system.

### 1.4. Write and Transaction Coordination Coupling

The risk is higher when multiple modules write to the same table. One module might update a status, another changes a balance, or a trigger automatically alters data. Each side can accidentally overwrite information or break invariants that the other side is responsible for maintaining.

For example, Billing updates `orders.status` to `paid`, while Shipping updates the same column to `shipped`. If two statuses belonging to different workflows are stored in the same field, the later operation can erase the earlier one's information. If both modules modify inventory, overselling prevention rules can become fragmented.

Multiple writers also create dependencies on transaction order, locks, isolation levels, and retry logic. A shared schema does not resolve who has authority to decide state transitions and who is responsible for protecting data.

### 1.5. Operational and Release Coupling

Modules sharing a database can depend on migration schedules, access permissions, backups, capacity, indexes, and maintenance windows. A migration locking a large table can affect all consumers even if only one module requested the change. If multiple services must release simultaneously for a new schema to work, independent deployability is constrained.

Therefore, when assessing data coupling, examine both runtime and change lifecycles. Schema ownership, migration processes, and compatibility between old/new application versions are all part of the boundary.

## 2. Example: Modules Querying the Orders Table Together

Suppose an e-commerce system has three modules:

- **Ordering** owns the order lifecycle and buyer details.
- **Billing** calculates amounts due, records payments, and handles refunds.
- **Shipping** organizes deliveries, shipping addresses, and transit statuses.

An initial design might create one large table:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    status VARCHAR(30) NOT NULL,
    delivery_address TEXT,
    payment_reference VARCHAR(100),
    shipped_at TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL
);
```

Billing queries directly:

```sql
SELECT id, customer_id, total_amount, currency, status
FROM orders
WHERE status = 'confirmed';
```

Shipping also queries directly:

```sql
SELECT id, delivery_address, status
FROM orders
WHERE status = 'paid';
```

The queries look simple, yet they introduce several assumptions:

1. `status` holds order status, payment status, and shipping status combined.
2. Billing independently interprets `confirmed` as meaning the order is eligible for charging.
3. Shipping independently interprets `paid` as the point when a shipment batch can be created.
4. Both modules know `delivery_address` lives in the `orders` table.
5. A migration renaming or splitting the table can force both Billing and Shipping to change at the same time.

If Ordering changes the model into `orders`, `order_lines`, `order_addresses`, and `order_status_history`, consumers reading the old table will be affected. If `status` meaning is split into `order_status` and `payment_status`, old filter conditions may still run yet return wrong results.

This illustrates data coupling crossing ownership boundaries. The issue is not only the number of shared tables, but also consumers deciding business rules based on storage structure.

## 3. Evaluating Coupling Before Making Changes

Not every cross-module query carries the same level of risk. Map out data ownership and usage.

### 3.1. Build a Read, Write, and Ownership Matrix

| Component | Owned Data | Reads Other Module's Data | Writes Other Module's Data |
|---|---|---|---|
| Ordering | Orders, order lines, order addresses | Customer profile via contract | No |
| Billing | Receivables, payments, refunds | Confirmed order information | No |
| Shipping | Shipments, waybills, delivery status | Delivery address and items to ship | No |

This matrix is an example of assigning responsibility. In a real system, document which table, schema, API, or event is the authoritative data source, which module has write authority, and which consumers have read-only access.

A table with multiple readers can still be manageable if it has a stable contract and clear owner. A table with multiple writers usually requires closer scrutiny because decision authority and invariants may be fragmented.

### 3.2. Evaluate Across Dimensions

You can use these questions to estimate coupling levels:

| Dimension | Question | High-Risk Sign |
|---|---|---|
| Structure | How many consumers know internal columns and relationships? | Many consumers join internal tables or use `SELECT *` |
| Semantics | Who defines the meaning of statuses and values? | The same field is interpreted differently |
| Writes | Who is permitted to modify records? | Multiple modules update the same state or invariant |
| Queries | Who owns filtering, join, and aggregation logic? | Consumers reconstruct business rules from multiple tables |
| Timing | When do consumers need schema changes? | Modules are forced to release synchronously |
| Operations | Who is responsible for migrations and performance? | One team's migration disrupts other teams |

There is no need for complex scoring if the system is small. The goal is to find dependencies that could cause an internal change to ripple widely and identify who holds decision authority over the data contract.

### 3.3. Distinguish Data Sharing from Ownership Sharing

Multiple components needing to read the same information is normal. Risk increases when every consumer also has authority to alter the structure and meaning of that information.

A useful rule is to identify one owner responsible for writes and invariant maintenance per business data area. Other consumers can receive data via APIs, events, published views, or read models. The access method is chosen based on latency, consistency, volume, and operational capability requirements.

## 4. Design Options to Reduce Data Coupling

No single data-sharing approach fits every system. Balance latency, consistency, ownership, performance, and operational cost.

| Approach | When Suitable | Remaining Coupling and Trade-Offs |
|---|---|---|
| Shared access to internal tables | Simple applications where modules share lifecycles and clear ownership | Consumers depend on schemas, queries, and migrations |
| Published view or read schema | Need efficient read queries and want to stabilize a projection | Consumers still depend on the view's structure and semantics |
| API provided by the data-owning module | Need to protect business rules, validation, and write authority | Adds calls, latency, timeouts, and API version management |
| Domain events or messages | Consumers need to react to changes and can process asynchronously | Must manage ordering, duplicate delivery, event schemas, and eventual consistency |
| Read models or data replicas | Need local queries, reporting, or optimization for consumer needs | Introduces sync lag, update pipelines, and data reconciliation |

### 4.1. API of the Data Owner

If Billing needs to know whether an order can be paid, Ordering can publish an operation with business semantics:

```python
from typing import Protocol


class OrderQueryPort(Protocol):
    def get_payment_request(self, order_id: str) -> PaymentRequest:
        """Return minimal data for Billing to create a payment request."""
        ...
```

Billing uses that contract instead of joining `orders`, `order_lines`, and `order_addresses` itself. Ordering can change storage layout or split tables while still returning the same `PaymentRequest`.

The API should provide minimal data serving the consumer's purpose. Returning entire ORM entities or every table column can recreate schema coupling in another form.

For network communication, the contract must specify timeouts, business errors, transient failures, authentication, and safe repeatability. If Billing needs data inside Ordering's transaction, a remote API may not fit; revisit transaction boundaries and consistency requirements.

### 4.2. Published Views or Read Schemas

In some systems, direct read queries are necessary due to high volume or reporting needs. The data owner can provide a stable view:

Suppose after normalizing its internal model, Ordering split order status into `order_status` and stored confirmation time in `confirmed_at`. These two fields are details of Ordering's new internal schema.

```sql
CREATE VIEW published_order_payment_data AS
SELECT
    o.id AS order_id,
    o.customer_id,
    o.total_amount,
    o.currency,
    o.confirmed_at
FROM orders o
WHERE o.order_status = 'confirmed';
```

Billing reads only the published view instead of depending on all internal tables. Ordering can change underlying storage and update the view to maintain the contract.

A view is still a data contract. Column names and types, semantics, nullability, access permissions, and compatible evolution must be clearly defined. If consumers join backward from the view to internal tables, isolation benefits are diminished.

### 4.3. Domain Events and Read Models

Ordering can emit an `OrderConfirmed` event when an order is confirmed. Billing consumes the event and updates a read model or initiates payment collection per the event contract.

```json
{
  "event_type": "OrderConfirmed",
  "event_version": 1,
  "order_id": "ORD-1042",
  "customer_id": "CUS-203",
  "currency": "VND",
  "total_amount": "1250000.00",
  "occurred_at": "2026-12-11T09:00:00Z"
}
```

An event publishes a business occurrence that happened. It should not simply be a copy of an entire database row, because that couples consumers to storage structure. Include only fields needed for event meaning and define version, units, timestamps, and compatibility rules.

Consumers can store copies of data needed for their own queries. Read models prevent Billing from joining Ordering tables on every report, yet data may update with lag. Consumers must handle duplicate messages, event ordering, replay, and reconciliation when out of sync.

If event emission must be consistent with order writes, a transactional outbox can record events in the same transaction and forward them afterward. This mechanism addresses one failure mode between committing data and sending messages; it does not eliminate the need to design event schemas and handle duplicate delivery.

## 5. Cross-Module Queries and Hard-to-See Assumptions

A SQL query can carry more business rules than it appears to. Consider this example:

```sql
SELECT
    o.id,
    SUM(p.amount) AS paid_amount
FROM ordering.orders o
JOIN billing.payments p ON p.order_id = o.id
WHERE o.status = 'completed'
  AND p.status = 'settled'
GROUP BY o.id;
```

This query assumes:

- `ordering.orders.status = 'completed'` is the right condition for reporting;
- `billing.payments.status = 'settled'` means the same across all payment types;
- an order can have multiple payments and `SUM` does not double-count;
- data in both schemas is updated synchronously enough for reporting;
- `order_id` keys and monetary types are compatible.

If refund rules change, the query may keep running yet report wrong numbers. If Billing changes payment structure, the reporting query breaks. This is semantic and structural coupling at the same time.

### 5.1. Signs of Tightly Coupled Queries

- Joining internal tables across different modules to reconstruct business rules independently.
- Using internal statuses or codes without public definitions.
- Relying on columns added temporarily for a migration.
- Using triggers or stored procedures edited by multiple modules.
- Relying on physical order, `SELECT *`, implicit casts, or database-specific quirks without documentation.
- A critical report having no owner responsible for verifying result semantics.

Cross-module queries do not necessarily have to be eliminated. Analytical reports may need to combine data from multiple domains. In such cases, create a governed data warehouse, data mart, or analytical read model instead of letting ad-hoc queries in transactional flows become an implicit contract.

### 5.2. Reducing Coupling in Read Queries

Several practices reduce risk:

1. Select columns explicitly instead of `SELECT *` to limit the dependency surface.
2. Query through views or read models published by the owner.
3. Keep status interpretation and business rules where they are owned.
4. Document units, timezones, nullability, ordering, and pagination rules.
5. Separate heavy analytical queries from transactional workloads when load profiles differ.
6. Test queries with representative data and verify result semantics with the business owner.

Listing columns explicitly makes queries readable and reduces impact when tables gain columns, yet does not eliminate dependencies on column names and semantics by itself. True decoupling requires a stable contract at the access boundary.

## 6. Changing Schemas Without Forcing Simultaneous Releases

When multiple consumers share a schema, migrations must remain compatible with running application versions. A common process is **expand-and-contract**: expand the schema, migrate consumers and writers, and only then remove old parts.

Suppose Ordering needs to rename `customer_name` to `recipient_name`.

### Phase 1: Expand

Add the new column without dropping the old column yet:

```sql
ALTER TABLE orders ADD COLUMN recipient_name VARCHAR(200) NULL;
```

Old applications continue using `customer_name`. New applications can start reading `recipient_name` once data is backfilled. If writes occur during transition, designate an authoritative writer and a consistent sync strategy.

### Phase 2: Migrate Consumers

- Backfill old data to the new column in trackable, safely repeatable batches.
- Deploy consumers able to read the new format while still handling old data during transition if necessary.
- Switch the primary writer to the new column and confirm all consumers have migrated.
- Monitor counts of records missing new data and divergence between the two fields if temporary synchronization is active.

Dual-writes should not be added casually. Two writes can partially fail or diverge if not inside the same transaction and backed by reconciliation. Limit the transition period and clearly designate the authoritative source.

### Phase 3: Contract

Once no consumers read the old column and writers have fully switched, drop the old column in a separate migration:

```sql
ALTER TABLE orders DROP COLUMN customer_name;
```

Perform this step only after verifying that running application versions, reports, background jobs, and operational tools no longer use the old column. Separating breaking migrations into their own step makes tracking easier; rolling back after dropping a column may require restoring from backup or running reverse migrations and cannot automatically recover lost data.

The same workflow applies to changing data types, splitting tables, changing keys, or altering event structures. However, expand-and-contract only manages the transition; it does not replace defining ownership and data contracts.

## 7. Ownership, Access Rights, and Change Responsibility

Clear data boundaries need owners. Useful organizational principles include:

- Each business data area has one module responsible for maintaining invariants and migrations.
- Consumers receive read access only to published data or views; they do not get default write access to internal tables.
- Database permissions can reinforce boundaries: Billing's database account does not need `UPDATE` privileges on Ordering's tables if it only needs to read payment details.
- Migrations of an owned schema must be reviewed by the data-owning team and announced to affected consumers.
- Internal table and column names should not be treated as public APIs unless consumers are intentionally supported.
- Sensitive data must have access, retention, audit, and sharing rules appropriate for its purpose.

Database permissions are a helpful safeguard, yet do not replace contracts. A read-only consumer can still become tightly coupled to table structure and semantics. Conversely, authenticated APIs still require permission and invariant checks where data is owned.

## 8. Testing Schema and Query Dependencies

When changing schemas or queries, include tests matched to the risks:

1. **Schema migration tests:** apply migrations from supported data versions, check constraints, indexes, backfilled data, and rollback capability per policy.
2. **Query integration tests:** run queries against a compatible database engine to catch syntax, data type, join, and transaction issues that mocks cannot find.
3. **Contract tests for views or data APIs:** confirm published columns, types, semantics, and errors uphold commitments.
4. **Consumer tests:** confirm consuming modules still read data and handle statuses properly across the published boundary.
5. **Permission tests:** confirm each module has only required read/write rights and cannot modify data owned by other modules.
6. **Performance tests:** verify query plans, indexes, response times, and load when these attributes matter to consumers.

Mock repositories are useful for testing caller business logic, yet do not prove real SQL is correct. Tests using SQLite while production runs PostgreSQL can also miss differences in types, transactions, functions, and locking. For critical queries, test on the same engine or a closely compatible environment.

## 9. Checklist for Evaluating a Data Dependency

Before allowing a module to read or write another module's schema, review:

- Who is the business and technical owner of the table or data?
- Which data does the consumer need and why? Can a smaller projection be provided?
- Is the consumer interpreting statuses or business rules itself?
- Are there multiple writers? If so, who is responsible for protecting invariants and coordinating transactions?
- Which consumers are affected by changes to column names, types, constraints, or storage layout?
- Can an API, event, view, or read model publish a more stable contract?
- Can data update with lag? Does the consumer need immediate consistency or accept eventual consistency?
- Are migrations compatible with running versions and background jobs?
- Are there appropriate tests for schemas, queries, consumers, permissions, and performance?

If many answers are unclear, that is a sign the data dependency lacks an owner or contract. Prioritize addressing items that could cause business discrepancies, overwrite data, or force multiple teams to release together.

## 10. Conclusion

Sharing tables, schemas, and queries can create structural, semantic, write, temporal, and operational coupling. Risk depends not only on how many modules access the database, but also on who owns the data, which details consumers rely on, and how changes are coordinated.

Identify owners for business data, restrict write authority, publish appropriate read contracts, and prevent consumers from reconstructing another module's rules through cross-table queries. When sharing is needed, choose APIs, views, events, or read models based on real consistency, latency, and performance needs. Combine compatible migrations with schema and consumer testing so internal changes can happen without unnecessary cascading impact.
