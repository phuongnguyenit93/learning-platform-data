# Checking the Model Before Schema and Legacy Data Changes

A change in the domain model often entails changes in how data is persisted. We might split a Value Object into multiple attributes, change an Aggregate's states, add a relationship, revise how money is represented, or remove an obsolete field. However, the database holds data created by multiple past application versions and business rules. Modifying Java classes or ORM mappings does not automatically make existing data valid under the new model.

Before changing a schema or migrating legacy data, check three things simultaneously: **what the domain model intends to express, what the current storage structure guarantees, and whether actual data satisfies the new assumptions**. Simply editing an entity and letting the ORM auto-update the schema can cause data loss, long table locks, misread values, or deployment failures when old and new versions run concurrently.

This article presents how to assess impact before migration, profile legacy data quality, design schema evolution compatible with multiple application versions, migrate data in stages, and verify results. Examples use Java/JPA and illustrative SQL; exact migration syntax must be adapted to the target database.

In `DOMAIN_DRIVEN_DESIGN`, persistence and ORM are mechanisms for saving and restoring Aggregates and Value Objects. The schema serves persistence; it must support the domain model and invariants without dictating Aggregate boundaries or business language. Every significant migration must be tested with use cases and domain rules, not merely by checking whether the application boots successfully.

## 1. Distinguishing Domain Model Changes from Schema Changes

### 1.1. The Domain Model expresses business meaning

The Domain Model describes Entities, Value Objects, Aggregates, behaviors, and invariants. For instance, `Money` has an amount and currency; `Order` has status and order lines; `Customer` has an identifier and contact details.

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}
```

This domain type represents a meaningful concept. It does not mandate that the database must have a `money` table. Persistence can store two columns `amount` and `currency_code`, an embedded object, a JSON document, or another suitable structure.

### 1.2. The Persistence Model describes storage and reconstitution

The Persistence Model comprises tables, columns, keys, indexes, constraints, relationships, and ORM mappings. It may differ from the Domain Model to meet query requirements, legacy data compatibility, or database characteristics.

```text
Domain Model                 Persistence Model
------------                 ------------------
Order                        orders
  OrderId                      id
  CustomerId                   customer_id
  Money total                  total_amount
                               currency_code
  OrderStatus                  status_code
  List<OrderLine>              order_lines
```

One Aggregate can span multiple tables. Some persistence fields—such as versions, audit timestamps, or discriminators—may not be domain concepts. Conversely, a Value Object may map to one or more columns without having its own table.

### 1.3. ORM mapping does not replace controlled migrations

An ORM can generate schemas during development, yet auto-updating schemas in production is rarely enough to control risky changes. Changing column types, adding `NOT NULL`, renaming, or dropping columns can require backfilling, data checks, and coordinating application versions.

For environments with critical data, schema migrations should be managed with explicit versioning tools such as Flyway, Liquibase, or an internal migration workflow. ORM mappings must match the post-migration schema; never treat `ddl-auto=update` as a production data-migration plan.

## 2. Start from Business Meaning and Invariants

### 2.1. Identify the reason for change

Before writing a migration, describe the change in domain language:

- Which concepts are changing?
- Which use cases require the new behavior?
- Which invariants are being added, removed, or altered?
- Which historical meanings must be preserved?
- Which bounded contexts or consumers rely on this data?

For example, turning `Order.status` from an unconstrained string into a controlled domain status set is more than changing a `VARCHAR` column to `SMALLINT`. You need to know what old values such as `NEW`, `PENDING`, `WAITING_PAYMENT`, and `DONE` represent and whether any values were misused.

### 2.2. Define the new invariants

Suppose the new model requires every placed order to have at least one line and an explicit currency code. Write out the invariants first:

- An `Order` in `PLACED` state must have at least one `OrderLine`.
- Every order line must have a positive quantity.
- Order total and order lines must share the same currency per order policy.
- Old orders with indeterminable currency must not be arbitrarily assigned a currency.

These conditions identify what data must be audited and define backfill rules. If legacy data violates invariants, a business decision is required on whether to fix, preserve as an exception status, or quarantine records.

### 2.3. Distinguish new invariants from physical constraints

Not every invariant can be expressed as a simple database constraint. `NOT NULL`, `CHECK`, `UNIQUE`, and foreign keys are great for local data conditions. Yet a rule like "the approver must not be the requester and must belong to a valid department at approval time" may span multiple sources and domain behaviors.

Database constraints are an extra safety layer, not a replacement for Aggregates and domain policies. Conversely, Java-side checks do not replace unique constraints or concurrency control when multiple transactions write simultaneously.

## 3. Survey the Current Schema Before Changing Anything

### 3.1. List affected objects

For each affected table/column, document:

- Data type, length, precision, and scale.
- Nullability, defaults, and constraints.
- Primary keys, foreign keys, and unique keys.
- Indexes, partitions, and triggers.
- Views, stored procedures, jobs, and reports using the column.
- ORM mappings, converters, and custom queries.
- APIs, event payloads, or consumers depending on the data field.

A column may be consumed outside the main application: BI, exports, data warehouses, sync jobs, accounting systems, or operational scripts. Searching only the application codebase will not necessarily uncover all consumers.

### 3.2. Discover how data was actually written

The current schema does not tell the full story of how data was created. Determine:

- Which application versions wrote records.
- Whether manual imports or old migrations ever ran.
- Whether external systems write directly to the database.
- Whether rows exist from before constraints were added.
- Whether database defaults differ from Java defaults.

For example, Java may treat `status = null` as `PENDING`, while the database has default `NEW`. Legacy rows may contain both values. Migrations must reflect true meaning rather than inferring solely from current enum names.

### 3.3. Check dependencies and access paths

Renaming a column can impact:

- JPQL, Criteria API, native SQL.
- Indexes and constraints referencing the old column name.
- Views or triggers.
- ETL, CDC, and data warehouses.
- APIs returning data directly from entities.
- Integration Events published to consumers.

Prepare an impact table before making changes:

| Component | Questions to Check | Risk if Missed |
|---|---|---|
| Domain Model | Which invariants and behaviors change? | New model becomes inconsistent |
| ORM Mapping | Do fields, converters, fetches, and cascades change? | Runtime mapping errors or faulty hydration |
| Database Schema | Which columns, keys, indexes, and constraints change? | DDL failures or table locks |
| Legacy Data | Do old records satisfy the new rules? | Wrong backfills or unreadable records |
| API/Events | Can old consumers understand new representations? | Rolling deployments break |
| Reports/Jobs | Do queries or exports depend on the schema? | Broken reports or jobs |

## 4. Profiling Legacy Data

Never write a migration assuming production data is clean. Before adding constraints or changing types, run profiling queries on an appropriate data copy and tally anomalies.

### 4.1. Check NULL and blank values

```sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN status IS NULL THEN 1 ELSE 0 END) AS null_status,
    SUM(CASE WHEN TRIM(status) = '' THEN 1 ELSE 0 END) AS blank_status
FROM orders;
```

The results indicate whether `NOT NULL` can be added immediately or backfilling is needed. `TRIM` syntax and empty-string handling may vary across database engines.

### 4.2. Tally unexpected distinct values

```sql
SELECT status, COUNT(*) AS row_count
FROM orders
GROUP BY status
ORDER BY row_count DESC;
```

Compare every actual value against the status set the new domain model recognizes. Do not check only values listed in the Java enum; watch for legacy values, typos, casing differences, and codes written by external systems.

### 4.3. Find duplicate business keys

```sql
SELECT tenant_id, external_order_number, COUNT(*) AS duplicate_count
FROM orders
GROUP BY tenant_id, external_order_number
HAVING COUNT(*) > 1;
```

Before adding a unique constraint, decide which record is authoritative and which must be merged or flagged as an exception. Never auto-delete duplicates without knowing what relationships, payments, or events originated from each record.

### 4.4. Find orphaned rows

```sql
SELECT line.id, line.order_id
FROM order_lines line
LEFT JOIN orders ord ON ord.id = line.order_id
WHERE ord.id IS NULL;
```

If orphan rows exist, adding a foreign key can fail. Determine whether they are corrupted data, rows kept for auditing, or valid cases under an old policy.

### 4.5. Check value ranges and precision

```sql
SELECT COUNT(*) AS invalid_amounts
FROM orders
WHERE total_amount < 0
   OR total_amount > 999999999999.99;
```

Cross-check real bounds against the new type. When changing `DECIMAL(p,s)`, verify whether values could be rounded, overflow, or lose scale. For timestamps, check timezones, millisecond/microsecond precision, and sentinel values such as `1970-01-01` or `9999-12-31`.

### 4.6. Compile a data quality report

Each check should record:

- The query and script version executed.
- The snapshot timestamp.
- Total rows inspected and anomalous row count.
- Error classification and approved remediation rules.
- Number of rows backfilled, fixed, quarantined, or skipped.
- The stakeholder who verified the business outcome.

Do not log raw sensitive data in migration logs. Use IDs, counts, and error codes sufficient for authorized investigation.

## 5. Classifying Risk Levels of Schema Changes

### 5.1. Usually compatible changes (additive)

Examples:

- Adding a nullable column.
- Adding a new table not yet used by old versions.
- Adding an index in a way that does not block writes for long.
- Adding an enum value that old consumers can safely ignore.

Even additive changes require checking storage capacity, DDL duration, locks, and ORM behavior. Adding a `NOT NULL` column without a default to a large table can be incompatible or very expensive depending on the database.

### 5.2. Compatibility-breaking changes (breaking)

Examples:

- Dropping or renaming a column currently read by old application versions.
- Narrowing length or precision.
- Adding `NOT NULL` when existing rows contain NULL.
- Changing data types without guaranteed lossless conversion.
- Changing status codes or the meaning of an existing value.
- Changing message structures that old consumers cannot parse.

These changes normally require multiple releases, a compatibility phase, and a separate contraction point.

### 5.3. Semantic changes can be riskier than structural changes

A column remaining `VARCHAR(20)` where `CLOSED` previously meant "completed" and is now interpreted as "cancelled" is a severe semantic change. Schema validation may still pass while business behavior breaks.

Distinguish:

- **Structural migration:** alters storage structure.
- **Data migration:** converts stored values.
- **Semantic migration:** alters how data is interpreted under domain rules.

A single change may involve all three. Testing must verify business outcomes, not just column types.

## 6. Expand-and-Contract Strategy

In systems using rolling deployments, old and new application instances can run concurrently. Never alter the schema in a way that immediately breaks old versions' reads or writes. The **Expand-and-Contract** strategy splits migration into a compatible expansion phase and a cleanup phase after all consumers have moved.

### 6.1. Expand phase

Add the new structure while keeping the old structure intact:

- Add new columns or tables in a state compatible with legacy data.
- Keep old columns so legacy application versions keep working.
- Create new indexes/constraints in a database- and table-size-appropriate way.
- Do not drop or redefine columns still used by old versions.

For example, adding a nullable `currency_code` alongside `total_amount`:

```sql
ALTER TABLE orders
ADD COLUMN currency_code VARCHAR(3);
```

Old applications continue writing `total_amount`; new applications can read the new field once backfilled. This is only the expansion step, not the completed migration.

### 6.2. Deploy compatible version

Release an application version able to operate on both old and new schemas. Depending on the situation, the application can:

- Read the new column if present, falling back to the old column during transition.
- Write both columns within the same database transaction.
- Read the old column while beginning to populate the new column.
- Write a new representation to a new table while keeping old consumers working.
- Use temporary triggers or a compatibility layer to cover old writers when needed and when the conversion is deterministic.

Application-level dual-write must be designed carefully. Both values must be written atomically inside the same transaction; across independent storage systems, another durable synchronization mechanism is needed. Avoid dual write paths that can create out-of-sync sources of truth.

Note for rolling deployments: old instances aware only of `total_amount` will continue inserting or updating rows without populating `currency_code`. Hence, dual-write in the new version alone is insufficient to guarantee the new column stays complete while old writers remain active. Before switching the entire read path to the new column, use one of these patterns: deploy a bridge version so all writers populate both columns and wait until old writers are gone; use a temporary database trigger/compatibility layer if the derivation rule is completely deterministic; or keep fallback reads on the old column, run catch-up backfills, and reconcile until zero old writers remain. Never use triggers/defaults to fabricate business values lacking a source of truth.

### 6.3. Backfill legacy data

Convert existing data to the new representation in batches. Backfills must be:

- Idempotent: re-running does not corrupt or duplicate data.
- Checkpointed: tracks progress made so far.
- Bounded in batch size and time/lock duration.
- Equipped with retries and error classification.
- Pausable, resumable, and reconcilable.
- Guarded against overwriting newer updates written by the application during backfill.

For large tables, avoid one massive transaction updating millions of rows. Split batches by a stable key or ID range while monitoring replication lag and database load.

### 6.4. Verify and switch reads to the new structure

After backfilling, verify:

- Converted row counts and remaining row counts.
- Whether new values match conversion rules.
- Zero unexpected NULLs or out-of-domain values.
- Whether totals, checksums, or reconciliation metrics align.
- That the new application reads and writes the new representation stably.
- That related reports, jobs, and consumers are compatible.

After verification, switch the read path to the new column. Use feature flags or controlled rollouts if canarying and short-term rollback to the old read path are needed.

### 6.5. Contract phase

Only after every instance, job, and consumer has stopped using the old structure:

- Stop writing the old column.
- Confirm no queries or consumers still read the old column.
- Remove fallback code and dual-writes.
- Drop old columns/indexes/constraints in a separate migration.
- Monitor after contracting to catch missed dependencies.

Do not combine expand, backfill, read switch, and column drop into a single deployment when using rolling deployments or handling large datasets.

### 6.6. Stage diagram

```mermaid
flowchart TD
    A[Old schema and old application] --> B[Expand: add new structure]
    B --> C[Deploy compatible application]
    C --> D[Backfill legacy data in batches]
    D --> E[Reconcile and verify]
    E --> F[Switch read path to new model]
    F --> G[Stop writing and reading old structure]
    G --> H[Contract: drop old structure]
```

## 7. Example: Converting Total Amount to a `Money` Value Object

### 7.1. Legacy model

The legacy application stores:

```text
orders
  id
  total_amount DECIMAL(18,2)
```

`total_amount` lacks a currency code. Perhaps the system previously served only one market, or currency was inferred from tenant configuration. Before adding currency, identify the source of truth for currency on each historical record.

### 7.2. New model

The Domain Model wants to express:

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}
```

Persistence can use two columns:

```text
orders
  id
  total_amount DECIMAL(18,2)
  currency_code VARCHAR(3)
```

### 7.3. Expand

```sql
ALTER TABLE orders
ADD COLUMN currency_code VARCHAR(3) NULL;
```

The new application must read safely while `currency_code` is still null. Do not fabricate `Money` with a fake currency just to satisfy the constructor; use a transitional path or explicitly model the legacy data state at the persistence boundary.

### 7.4. Determine the currency source for legacy data

Possible cases:

- Currency is definitively determined by the tenant and never changed historically.
- Currency is determined from a saved account/order snapshot.
- Currency changed over time, so current tenant settings cannot reliably determine past currency.
- No reliable data exists to determine currency.

Only the first or second case allows automatic backfilling when backed by valid evidence. Indeterminable cases must be quarantined, reconciled, or handled via a business decision; never default to `VND` just because the application currently runs in Vietnam.

### 7.5. Controlled backfill

Example in PostgreSQL syntax illustrating the confirmed case where each tenant has one stable historical currency:

```sql
UPDATE orders ord
SET currency_code = tenant.default_currency
FROM tenants tenant
WHERE ord.tenant_id = tenant.id
  AND ord.currency_code IS NULL;
```

This query is valid only if `default_currency` is the true historical source for all old orders. If a tenant ever changed currency, an effective-dated history table or order snapshot is needed. Never run a simplistic query when its underlying business assumption is false.

### 7.6. Verify before enforcing `NOT NULL`

```sql
SELECT COUNT(*) AS missing_currency
FROM orders
WHERE currency_code IS NULL;
```

Also verify currency codes belong to the supported set, amounts have valid scale, and totals were not altered outside policy. Once all rows are processed and old application versions no longer write null, the constraint can be added:

```sql
ALTER TABLE orders
ALTER COLUMN currency_code SET NOT NULL;
```

The syntax above is a PostgreSQL example; other databases have different syntax and locking behavior. On large tables, evaluate the least disruptive way to add the constraint.

## 8. Handling Invalid Legacy Data

### 8.1. Do not assume every record can be converted

When the new model is stricter, legacy data may fail to conform:

- Unsupported enum values.
- Null required fields.
- Orphaned foreign keys.
- Duplicates under a new business key.
- Monetary amounts exceeding precision or having abnormal scale.
- Timestamps lacking timezones or using sentinel dates.
- Legacy statuses not mapping one-to-one to new statuses.

Classify data into: automatically convertible; requiring business rule confirmation; needing manual repair; needing quarantine; or disallowed from continued use.

### 8.2. Do not use fake defaults to hide missing data

Assigning `UNKNOWN`, empty strings, default IDs, or zeros may allow a migration to finish while distorting data meaning. Use defaults only when the domain defines their meaning explicitly.

For example, `UNKNOWN_CURRENCY` might serve as an internal migration status to isolate rows, yet should never silently become a valid `Money` usable in calculations.

### 8.3. Quarantine tables or exception reports

For records that cannot be converted automatically, store their IDs and reason codes in a quarantine table or generate an exception report. Original records must remain intact until a remediation decision is made.

Quarantine records should capture:

- Source ID and source table.
- Conversion error code.
- Detection timestamp and migration version.
- Processing status.
- Approver or review workflow.
- Final conversion outcome and traceability.

Do not copy entire sensitive payloads into quarantine tables if only IDs and minimal metadata are needed.

### 8.4. Mapping legacy statuses to new statuses

For instance, the legacy system has `NEW`, `WAITING`, `DONE`, `CANCEL`. The new model has `DRAFT`, `PLACED`, `CONFIRMED`, `FULFILLED`, `CANCELLED`. You cannot blindly assume `DONE` always means `FULFILLED`; it might have represented both completed delivery and completed payment.

Build a mapping table verified by domain experts:

| Legacy value | Verified Meaning | New representation | Handling |
|---|---|---|---|
| `NEW` | Unsubmitted draft | `DRAFT` | Auto-convert if data conforms |
| `WAITING` | Awaiting payment or reservation? | Undetermined | Analyze related records further |
| `DONE` | Completed under old definition | `FULFILLED` or other state | Map only after verification |
| `CANCEL` | Cancelled | `CANCELLED` | Check timestamp and reason if needed |

Do not force an ambiguous value into a new status merely to silence migration errors. When meaning is unclear, preserve the original data and route it to exception handling.

## 9. Migrations Must Be Rerunnable and Batched

### 9.1. Idempotency

A migration or backfill may be interrupted mid-run by deployments, timeouts, or database incidents. When re-run, it must not corrupt already-converted records.

For example, updating only rows where `currency_code IS NULL` is safer than overwriting all rows with a currency derived from current configuration. Still, even that condition is safe only once the currency source and backfill rule are confirmed.

### 9.2. Batching and checkpoints

For large tables, process by ID range or keyset pagination:

```text
lastProcessedId = checkpoint

while more rows:
    load next batch where id > lastProcessedId
    transform only rows that still need migration
    write batch in a bounded transaction
    verify batch result
    persist checkpoint
```

Avoid offset pagination on large tables when data changes continuously and offsets grow costly. Pick a stable indexed key and ensure no rows are skipped.

### 9.3. Avoid overwriting newer data

While a backfill runs, the new application may update the same row. Backfills need conditional updates to convert only rows still in the old state, or use `version`/`updated_at` to detect concurrent updates.

Conceptual example:

```sql
UPDATE orders
SET currency_code = :derivedCurrency
WHERE id = :id
  AND currency_code IS NULL
  AND version = :observedVersion;
```

If affected rows equal 0, the record may have changed; re-read and decide whether reprocessing is needed.

### 9.4. Monitor load and locks

Migrations on large tables can cause large transaction logs, replication lag, lock contention, or slow business queries. Limit batch sizes, add pauses, set lock timeouts, and bound execution windows; monitor CPU, I/O, deadlocks, replication lag, and connection pools.

Adding indexes on large tables may require database-specific online/concurrent strategies. Never assume `CREATE INDEX` is always non-blocking for writes.

## 10. Compatibility Across Multiple Application Versions

### 10.1. Backward compatibility and forward compatibility

During rolling deployments, old versions run alongside new versions. Verify:

- Can the old version read the schema after expand?
- Can the new version read legacy data not yet backfilled?
- Can old consumers understand new event/API representations?
- Are there fields the old version might accidentally overwrite or blank out?

Backward-compatible changes allow new code to read old data. Forward-compatible changes allow old code to ignore or continue functioning upon encountering new data, per contract. Not every enum, JSON field, or message schema is automatically compatible.

### 10.2. Enum persistence

JPA `@Enumerated(EnumType.STRING)` is more readable than ordinal, yet renaming an enum constant can prevent deserializing old rows. `EnumType.ORDINAL` is even riskier because reordering constants changes the meaning of stored integers.

You can use a converter with stable persistence codes:

```java
public enum OrderStatus {
    DRAFT("D"),
    PLACED("P"),
    CONFIRMED("C"),
    CANCELLED("X");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

```java
@Converter(autoApply = true)
public class OrderStatusConverter
        implements AttributeConverter<OrderStatus, String> {

    @Override
    public String convertToDatabaseColumn(OrderStatus status) {
        return status == null ? null : status.code();
    }

    @Override
    public OrderStatus convertToEntityAttribute(String code) {
        if (code == null) return null;
        return Arrays.stream(OrderStatus.values())
            .filter(status -> status.code().equals(code))
            .findFirst()
            .orElseThrow(() -> new UnknownOrderStatusCode(code));
    }
}
```

When adding or changing codes, data migrations and converters capable of reading transitional representations are needed. Never use ordinals as long-term storage contracts.

Set `autoApply = true` only when every `OrderStatus` property in the persistence unit uses the exact same code table. If some fields use different persistence conventions, set `autoApply = false` and apply explicit `@Convert` where needed.

### 10.3. Changing JSON or Integration Events

When storing Value Objects as JSON or publishing Integration Events, adding fields is generally easier to keep compatible than removing or changing field types. Consumers must handle unknown fields per contract; producers need clear default policies when reading old payloads.

When evolving event schemas, consider explicit versioning or upcasters/adapters. Do not let internal domain classes accidentally become wire-format contracts.

### 10.4. Do not drop columns while old versions remain

During rolling deployments, an old instance may keep writing to an old column even after new instances switch to the new column. Contract only after confirming all instances, workers, scheduled jobs, consumers, and scripts have migrated.

## 11. ORM Mapping and Domain Model Boundaries

### 11.1. Embedded Value Objects

A Value Object like `Money` can map to columns on the owning table:

```java
@Embeddable
public class MoneyEmbeddable {
    @Column(name = "amount", precision = 18, scale = 2)
    private BigDecimal amount;

    @Column(name = "currency_code", length = 3)
    private String currencyCode;

    protected MoneyEmbeddable() {
        // For ORM if required by provider.
    }

    public Money toDomain() {
        return new Money(
            amount,
            Currency.getInstance(currencyCode)
        );
    }
}
```

This is a persistence mapping example. If the domain model uses records or immutable constructors, constructor mapping/converters or a separate persistence model can be used. There is no need to force public setters onto domain Value Objects solely for ORM hydration.

### 11.2. Entities and Aggregates are not synonymous with tables

An `OrderLine` can be a child entity inside the `Order` Aggregate stored in its own table. That does not mean it needs its own public Repository. The `Order` Repository loads and saves the root along with internal components.

Conversely, two independent Aggregates may share a foreign key relationship in the database. In the domain, typically reference other Aggregates by ID instead of unbounded bidirectional object references.

### 11.3. Cascades must reflect lifecycle ownership

ORM cascades like `PERSIST`, `MERGE`, and `REMOVE` are persistence mechanisms, not Aggregate definitions. Configure cascades only when component lifecycles genuinely belong to the root and the behavior aligns with domain rules.

Never use `CascadeType.REMOVE` for another Aggregate merely because an object relationship exists. Deleting an `Order` should not automatically delete `Customer`, `Product`, or `Payment` Aggregates.

### 11.4. Lazy/Eager and fetch plans

Fetch strategies must support Aggregate behavior without loading the entire system. Internal collections needed for invariants must be loaded when the Repository returns an Aggregate for a write use case. Relationships outside the Aggregate should be queried separately by ID or projection.

Changing `LAZY` to `EAGER` can increase query counts or load excessive data. Changing `EAGER` to `LAZY` can cause errors when sessions close. Test actual query plans and behavior rather than treating annotations as harmless optimizations.

## 12. Adding Constraints and Indexes After Data Is Clean

### 12.1. Adding `NOT NULL`

A safe sequence is usually:

1. Add a nullable column.
2. Deploy code writing the new value.
3. Backfill legacy data.
4. Verify zero nulls remain.
5. Add the `NOT NULL` constraint using a strategy suited to the database.

Adding `NOT NULL` before new code writes values will break inserts from old versions.

### 12.2. Adding `UNIQUE`

Before adding a unique constraint, profile duplicates by exact business key and tenant scope. If the unique key is `(tenant_id, external_id)`, checking `external_id` globally makes no sense when different tenants may share the same external ID.

While cleaning duplicates, prevent new writes from creating more duplicates. You can deploy application validation first, then add the unique constraint so the database protects atomicity against concurrent writes. Java-side checks alone suffer from race conditions.

### 12.3. Adding Foreign Keys

Before adding foreign keys, locate orphan rows and establish a remediation policy. On large tables, consider adding constraints in phased validation modes or low-lock strategies supported by your database.

### 12.4. Adding Indexes

Indexes should be grounded in real queries and execution plans. New indexes add write overhead, storage cost, and migration duration. On large tables, evaluate online/concurrent index creation, locks, and replication lag for the specific database.

## 13. Rollback, Roll-Forward, and Recovery

### 13.1. Not every migration can roll back safely

If a migration only adds a nullable column, rollback may be simple. However, once records are merged, statuses normalized, or old columns dropped, reconstructing the original data is not always possible.

Having a `down` script does not guarantee data can be restored accurately. Identify what data would be lost, whether snapshots/backups exist, and whether rolling back would discard new writes made after deployment.

### 13.2. Prefer roll-forward for recorded data changes

Once a migration has run in production, a safer approach may be issuing a corrective forward migration (roll-forward) instead of trying to reverse every change. Retain migration logs, checkpoints, processed counts, and compensation rules.

### 13.3. Backups do not replace rehearsals

Backups are useful only if they can be restored within acceptable recovery times. Rehearse restores, define RPO/RTO, verify disk capacity, and check permissions. For major changes, rehearse migrations against a realistic data copy and measure duration/locks before touching production.

### 13.4. Stop and fallback plan

Before running, define:

- Start conditions and abort conditions for the migration.
- Acceptable error thresholds, runtimes, and lock levels.
- How to pause/resume batches.
- How to detect corrupted data.
- How to switch the application back to the old read path if needed.
- When a backup restore is required and who holds authority to decide.
- How to protect new data written after the backup point.

## 14. Testing Migrations and the Post-Migration Model

### 14.1. Testing migrations on representative data

Create fixtures or anonymized copies representing:

- Normal records.
- Null/blank values.
- Rare legacy values.
- Duplicate or orphaned rows.
- Boundary values for length, precision, and timestamps.
- Records with complex relationships or long histories.

Run migrations starting from the old schema version and verify the new schema/data are accurate. Never test migrations solely on an empty database, because empty databases cannot test historical data.

### 14.2. Round-trip tests through Repositories

Post-migration, create or load Aggregates through Repositories and verify Value Objects, child Entities, states, and invariants. Save and reload to confirm bidirectional mapping.

### 14.3. Two-version compatibility testing

With rolling deployments, test:

- Old version running against the expanded schema.
- New version reading data before and after backfill.
- Old and new versions writing concurrently during transition.
- Old consumers processing new messages or ignoring new fields per contract.
- Contract running only after old versions are completely retired.

### 14.4. Business correctness testing

Verify critical use cases after migration:

- Creating new Aggregates.
- Reading historical Aggregates.
- Modifying and saving Aggregates.
- Computing totals, taxes, or quantities.
- Searching by business keys.
- Processing events or reports built on the new data.

A migration can complete cleanly with zero ORM mapping errors and still alter business outcomes. Compare before/after outputs using verified data.

### 14.5. Performance and operational testing

Measure DDL/backfill duration, query latency, lock waits, deadlocks, replication lag, transaction log growth, and connection pool impact. Test pausing/resuming and retrying to confirm operational readiness.

## 15. Pre-Schema-Change Verification Process

```mermaid
flowchart TD
    A[Define model changes and invariants] --> B[List affected tables/columns/mappings/consumers]
    B --> C[Profile schema and legacy data]
    C --> D{Does data satisfy new assumptions?}
    D -->|No| E[Classify: backfill, fix, quarantine, or business decision]
    D -->|Yes| F[Design migration]
    E --> F
    F --> G[Assess compatibility, locks, and rollout]
    G --> H[Rehearse on representative data]
    H --> I[Expand and deploy compatible code]
    I --> J[Batch backfill and verify]
    J --> K[Switch read/write paths]
    K --> L[Monitor and confirm zero old consumers]
    L --> M[Contract and clean up old structures]
```

Steps to follow:

1. Describe the business meaning of the change and new invariants.
2. Identify affected domain models, persistence mappings, schemas, and consumers.
3. Profile real data for nulls, duplicates, orphans, and out-of-domain values.
4. Establish verified transformation rules; quarantine ambiguous records.
5. Classify additive, breaking, and semantic aspects of the migration.
6. Design Expand-and-Contract if multiple versions run concurrently.
7. Write idempotent, batched, checkpointed migrations/backfills.
8. Rehearse on a data copy close to production.
9. Deploy, backfill, reconcile, and switch read paths in controlled stages.
10. Contract only after all applications, jobs, and consumers have transitioned.
11. Monitor and maintain appropriate roll-forward/restore plans.

## 16. Common Mistakes

**Editing entities and letting the ORM auto-alter the production schema.** Mappings do not know how to interpret legacy data or when dropping columns is safe. Manage versioned, controlled migrations separately.

**Checking only the schema without profiling data.** New constraints can fail or legacy data can be misinterpreted. Run profiling queries upfront.

**Adding `NOT NULL` before backfilling and compatible deployment.** Old versions may fail to populate the new column. Use expand, backfill, and contract phases.

**Renaming or dropping a column in a single deploy.** Old instances, jobs, or consumers may still rely on it. Wait until all dependencies clear before contracting.

**Assigning arbitrary defaults to missing data.** Default values can falsify history and calculations. Backfill only with a verified source of truth and business rules.

**Using enum ordinals in the database.** Reordering enum constants changes data meaning. Use stable codes and controlled converters.

**Backfilling in one massive transaction.** Causes long locks, huge logs, and painful restarts. Use batches, checkpoints, and idempotent updates.

**Non-atomic dual-writes.** Two representations can drift apart. Within one database, write in the same transaction; across separate systems, use durable synchronization.

**Believing a rollback script can always restore data.** Lossy conversions or post-migration writes may be irreversible. Prepare roll-forward plans, backups, and rehearsals.

**Testing only on an empty database.** Misses legacy values, duplicates, orphans, and nulls. Use representative anonymized data.

**Confusing a valid schema with a valid domain model.** The database can store type-valid values that carry wrong business meaning. Test invariants and use cases after migration.

## 17. Checklist

Before deploying schema or data changes, verify:

- [ ] Model changes and new invariants are clearly described.
- [ ] Domain Model and Persistence Model are distinguished.
- [ ] Affected tables, columns, constraints, indexes, triggers, queries, and consumers are listed.
- [ ] Application versions that previously wrote data are identified.
- [ ] NULLs, blanks, duplicates, orphans, enums, ranges, and precision have been profiled.
- [ ] Legacy data transformation rules are approved by domain experts.
- [ ] Ambiguous records are quarantined/reconciled instead of given fake defaults.
- [ ] Migrations are versioned, reviewed, and rehearsable.
- [ ] Expand-and-Contract fits rolling deployment requirements.
- [ ] Backfills are idempotent, batched, checkpointed, and guard against overwriting newer writes.
- [ ] Indexes/constraints are added using database-appropriate strategies.
- [ ] ORM mappings, converters, cascades, and fetch plans are verified.
- [ ] Old/new application and consumer compatibility is tested.
- [ ] Row-count/checksum reconciliation and post-migration use-case tests are in place.
- [ ] Monitoring covers locks, lag, errors, and backlogs.
- [ ] Rollback/roll-forward, backups, and restore rehearsals are established.
- [ ] Contraction runs only after no consumers remain on old structures.

## 18. Self-Check Questions

1. Why does changing the Domain Model not mean changing the schema to mirror the exact class structure?
2. Before adding `NOT NULL`, what data must be inspected?
3. Why is adding a nullable column generally safer than immediately renaming a column during a rolling deployment?
4. What stages make up Expand-and-Contract?
5. What properties must a backfill have so it can rerun safely after an incident?
6. When is automatically assigning defaults to legacy data disallowed?
7. Why can `EnumType.ORDINAL` cause stored data to change meaning?
8. How do you prevent a backfill from overwriting fresh data updated by the application?
9. Why can a migration with a `down` script still fail to roll back safely?
10. What must be tested beyond confirming the application boots after migration?

**Answer hints:**

- Question 1: The Domain Model expresses meaning and behavior; the schema is storage structure. One Value Object may map to multiple columns, or multiple classes may share a storage structure.
- Question 2: NULLs, blanks, legacy values, rows written by old versions, and any consumers not yet writing the new column; backfill and verify before adding the constraint.
- Question 3: A new nullable column lets old versions keep reading/writing the old schema during transition; immediate renaming breaks old versions.
- Question 4: Expand schema, deploy compatible code, backfill, verify, switch read/write paths, stop using old structures, then contract/remove old structures.
- Question 5: Idempotent, batched, checkpointed, retryable, conditional to avoid overwriting new data, and reporting outcomes.
- Question 6: When no source of truth determines the true value or defaults alter historical meaning; quarantine or seek a business decision instead.
- Question 7: Ordinals store enum position; adding or reordering constants shifts integers to different statuses.
- Question 8: Update only when values remain in the old state, use `version`/`updated_at` or checkpoints, and re-read concurrently modified rows.
- Question 9: Data may have been merged/deleted or newly written post-migration; reversing DDL cannot recreate original values.
- Question 10: Test migrations on representative data, Repository round-trips, invariants, use cases, dual-version compatibility, concurrency, and performance/operations.

## Conclusion

Safe schema evolution begins with understanding domain meaning and actual data. Define new invariants, survey all consumers, profile legacy data, and classify both structural and semantic risks before writing migrations. For live systems, Expand-and-Contract, idempotent batched backfills, reconciliation, and staged cutovers let old and new versions coexist during rollout. The ORM is merely a mapping layer; Repositories and Aggregates must still reconstitute and protect true domain state. Testing on representative data, operational monitoring, and roll-forward/restore plans are integral parts of migration design, not an afterthought.
