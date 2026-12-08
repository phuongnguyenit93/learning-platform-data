# Schema Migration, Data Transformation, and Reconciliation Verification

System migration is usually more than swapping databases or copying rows from old tables to new tables. When an organization moves from a legacy system to a model designed with Domain-Driven Design (DDD), data structures, business language, ownership, and data protection rules may all change.

A legacy table may contain concepts belonging to several different Bounded Contexts. A status column may carry multiple historical meanings. A foreign key may be purely a technical link rather than a domain relationship. Therefore, migration must preserve business meaning, not just record counts.

This lesson covers planning schema migrations, mapping and transforming data into the new model, loading data in phases, running reconciliation checks, switching write authority, and handling incidents during cutover. The goal is enabling controlled migration, preserving necessary history, and proving post-migration data still satisfies domain invariants.

## 1. What Does System Migration Include?

A migration typically encompasses at least three related yet distinct scopes:

- **Schema migration:** changing storage structure, such as creating tables, altering column types, adding indexes, splitting tables, or changing relationships.
- **Data migration:** moving existing data into the new structure, including cleansing, normalization, code conversion, and restructuring.
- **Application/domain migration:** changing how applications interpret and own data, including Aggregates, Value Objects, Bounded Contexts, use cases, and integration contracts.

For instance, a legacy sales system has a `CUSTOMER_ORDER` table containing customer info, addresses, prices, payment status, and shipping. The new model may split responsibilities across Order, Customer, Billing, and Shipping. Migration must then decide which data belongs to which context, which values are historical snapshots, which identities are preserved, and which invariants must be re-verified.

### Migration Is Not Copying a Database

A copy operation might move the exact row count while still corrupting data meaning:

- Status `PAID` might be mistakenly mapped to settled payment even though the legacy system only recorded authorization.
- Monetary prices stored as integers might be ambiguous between major units, cents, or the currency's minor unit.
- Transaction dates might be interpreted as UTC when the source stored local time.
- A `customer_name` column might be used as an identity instead of `CustomerId`.
- Orphaned rows might be skipped without a business decision.
- Completed orders might be migrated into active states without preserving snapshots and history.

Successful migration must preserve or intentionally transform both data and semantics.

## 2. Why Does Migration Need DDD Thinking?

In legacy systems, schemas often reflect the history of application growth, frameworks, or database optimization choices. They do not necessarily reflect current domain boundaries.

DDD prompts critical questions:

- Which business concepts are being stored?
- Which context owns the data and invariants?
- Does a word or status in the old system mean the same thing in the new system?
- Which data is a live reference and which is a transaction snapshot?
- Should one legacy table be split across multiple Aggregates or Bounded Contexts?
- Must original identities be preserved to reconcile with external systems?

### Do Not Map One Table to One Aggregate by Default

One legacy table may hold data for multiple Aggregates. Conversely, one new Aggregate may be built from multiple source tables.

Example:

| Legacy data | Possible target concept |
|---|---|
| Order header | `Order` Aggregate |
| Order lines | Child entities of `Order` |
| Customer name/address at purchase time | Historical snapshot inside `Order` |
| Current customer profile | Customer Management |
| Payment status and provider reference | Payment context |
| Shipment tracking | Shipping context |
| Product display name | Product Catalog or `Order` snapshot |

A mapping table is only a starting point. Domain experts must confirm semantics before implementing transformations.

## 3. Define Scope and Authoritative Sources

Before writing scripts, clearly establish:

- Source system and source schema version.
- Target system and target schema version.
- Which tables, files, streams, or APIs are in scope.
- Which data will be migrated, archived cold, discarded, or kept in the legacy system.
- Which Bounded Context receives ownership after migration.
- Who approves mappings and data exceptions.
- Cutover point, acceptable downtime, and rollback criteria.
- Applicable retention, privacy, and audit regulations.

### Define the Source of Truth per Phase

During transition, both old and new systems may coexist. You must define which system has official write authority in each phase.

Example:

| Phase | Official write target | Secondary read location |
|---|---|---|
| Pre-migration | Legacy | None |
| Initial backfill | Legacy | New system loading |
| Change synchronization | Legacy | New system receiving CDC/events |
| Post-cutover | New system | Legacy read-only or archived |
| Post-migration completion | New system | Legacy retired as planned |

Do not let two systems write the same business fact without an arbitration mechanism. If temporary dual writes exist, explicitly define their purpose, duration, and reconciliation method.

## 4. Survey and Profile Source Data

Data profiling reveals how much actual data differs from schemas or documentation.

Useful profiling checks:

- Total record counts by table and time period.
- Counts of null, empty, and default values.
- Distributions of statuses and enums.
- Minimum, maximum, and outlier values.
- Duplicates by business key.
- Foreign keys without matching target records.
- Malformed or unnormalized strings.
- Dates outside valid ranges.
- Sums of monetary amounts, quantities, and balances by group.
- Records that cannot map into the new model.

For example, the `order_status` column might contain:

| Source value | Count | Question to verify |
|---|---:|---|
| NEW | 18,200 | Does this correspond to Draft? |
| CONFIRMED | 42,100 | Has stock been reserved and price locked? |
| PAID | 37,500 | Authorized, captured, or settled? |
| CLOSED | 11,300 | Delivered, cancelled, or merely archived? |
| NULL | 420 | Missing data or implicit default meaning? |
| UNKNOWN | 17 | Undocumented legacy code? |

Do not automatically map `CLOSED` to `Delivered` or `PAID` to `Captured` based on names alone. Inspect source logic, event history, accounting records, and confirm with domain experts.

### Store Profiling Results

Profiling queries should be re-runnable and comparable across runs. Record snapshot timestamps, filters, counts, exception groups, and query versions. This shows whether source data changed while preparing migration.

## 5. Build Mapping from Legacy Schema to the New Model

Mappings must describe each field's meaning, transformation rules, and invalid-case handling.

A mapping table may include:

| Source | Target | Rule | Exception handling |
|---|---|---|---|
| `order_id` | `OrderId` | Preserve or map via ID registry | Reject if duplicate |
| `customer_id` | `CustomerId` | Keep source identity in legacy reference | Quarantine if unresolvable |
| `total_amount` | `Money.amount` | Convert verified monetary unit | Never guess currency |
| `currency_code` | `Money.currency` | Map standard currency codes | Quarantine unsupported codes |
| `order_status` | `OrderStatus` | Semantic state transition table | Manual review for unclear statuses |
| `created_time` | `placedAt`/`recordedAt` | Convert timezone and timestamp semantics | Keep raw value for traceability |
| `shipping_address` | `AddressSnapshot` | Normalize and retain snapshot | Log missing fields |

### Mapping Must Capture Semantics

Do not list only source column and target column. Record:

- Units of measure and currency.
- Timezone and timestamp precision.
- Null, empty, unknown, and not applicable.
- Rounding rules.
- Enum mappings.
- Identity and relationships.
- Valid time and recorded time if needed.
- Evidence source or person approving the mapping.
- Version of the transformation rules.

This mapping serves as the contract among domain experts, data engineers, and developers.

## 6. Expand-Migrate-Contract for Schema Evolution

A safe way to evolve schemas while the system keeps running is splitting into three phases.

### Expand

Extend the schema so old code and new code can operate together:

- Add new tables or columns.
- Add indexes or constraints in a compatible way.
- Make new columns nullable or give safe defaults if required.
- Deploy code able to read the new schema while remaining compatible with old data.
- Do not delete or change meanings of old columns immediately.

### Migrate

Move data and traffic step by step:

- Backfill historical data.
- Synchronize changes occurring during backfill.
- Migrate consumers to the new schema/API.
- Run reconciliation and verify invariants.
- Switch read paths or write ownership according to plan.

### Contract

Once confirmed that no consumers depend on the old schema:

- Stop writing old columns.
- Remove temporary compatibility code.
- Drop old columns, tables, indexes, or endpoints.
- Remove adapters used solely during migration.
- Update operational documentation and ownership.

Do not contract too early. Maintain an observation window and an explicit decision that rollback paths no longer need the old schema.

### Column Evolution Example

Suppose legacy stores `full_name`, while the new model needs `first_name` and `last_name`.

1. Add both new columns.
2. Deploy code capable of reading old and new data.
3. Backfill `first_name`/`last_name` from `full_name` using an agreed rule.
4. Synchronize new changes during backfill.
5. Switch reads/writes to the two new fields.
6. Reconcile and monitor.
7. Once all consumers migrate, drop `full_name` if no retention obligation remains.

Name splitting may be ambiguous across cultures or legacy data. Establish policies for single-part names, multi-part names, and cases that cannot be split automatically.

## 7. Choose a Migration Strategy

No single strategy fits every system. Decisions depend on data volume, downtime tolerance, sync capability, business risk, and operational readiness.

| Strategy | How it works | Suitable when | Trade-offs |
|---|---|---|---|
| Big bang | Stop writes, migrate all, verify, open new system | Small data or acceptable downtime | Concentrated cutover risk |
| Phased migration | Migrate by data cohort or capability | Independent scopes can be separated | Must manage hybrid state |
| Strangler migration | Route use cases one by one to new system | Long-term legacy replacement | Needs clear routing and ownership |
| Snapshot + CDC | Load snapshot then replay changes | Short downtime required | Needs offsets, ordering, and idempotency |
| Parallel run | Both systems process to compare outputs | Need higher confidence before cutover | Higher cost and must block duplicate side effects |

### Big Bang

Big bang can be simple if the system is small, has few integrations, and has a clear downtime window. Still, it requires rehearsals, backups, stop criteria, and sufficient verification time. Do not pick big bang merely because the migration script looks short.

### Phased Migration

You can migrate by tenant, region, customer group, or capability. Ensure each group has consistent identity, ownership, and routing. Never let the same Aggregate be written to both systems depending on which endpoint is called.

### Strangler Migration

Individual use cases are routed to the new model. Legacy keeps handling unmigrated parts. This suits systems that cannot stop completely.

Avoid letting two implementations decide the same invariant. Gateways/adapters only route; data ownership must follow clear rules.

## 8. Snapshot and Initial Backfill

Backfill is the process of loading historical data into the target system.

A standard workflow includes:

1. Obtain a consistent snapshot of the source.
2. Record the checkpoint or log position.
3. Read data in bounded batches.
4. Transform using an approved mapping version.
5. Write to staging or target schema.
6. Record counts of succeeded, skipped, and failed records.
7. Commit checkpoint after the batch is safely stored.
8. Ensure re-runnability without creating duplicates.

### Snapshots Require a Consistent Point

If the source continues accepting writes during export, a naive snapshot may contain data from different points in time. Use database consistent snapshot mechanisms or record appropriate watermarks/log sequences.

When combining snapshots with CDC, clearly establish which offset corresponds to the snapshot. Consumers will replay changes after that offset. Otherwise, changes may be missed or applied twice.

Snapshot and log-position mechanics depend on the database or CDC platform, yet the general principle remains: establish an exact seam between initial data and subsequent changes.

## 9. Transform Data in Batches

Do not load millions of records in a single unbounded transaction. Small batches help control memory, locks, retries, and progress.

A batch processor typically has:

- Batch size tuned to system load.
- Stable cursor or keyset pagination.
- Checkpoints by source ID or offset.
- Transactions scoped to appropriate chunks.
- Idempotent upserts.
- Metrics and logs per batch.
- Bounded retries.
- Quarantine for unprocessable records.

Example pseudocode:

~~~java
for (SourceRecord record : source.readAfter(checkpoint, batchSize)) {
    try {
        TargetRecord target = mapper.transform(record, mappingVersion);
        targetRepository.upsertIfNewer(target);
        migrationLog.markSuccess(record.id());
    } catch (MappingException error) {
        quarantine.store(record.id(), error.code());
    }
}

checkpointStore.advanceAfterCommittedBatch();
~~~

This is illustrative pseudocode. In a real implementation, migration logs, target writes, and checkpoints need transactions or sufficiently safe resume semantics. Never advance a checkpoint before corresponding data has committed.

### Idempotency

A batch may be re-run after timeouts or process crashes. The same source record with the same mapping version must produce a deterministic result.

You can use a unique key combining source system, source ID, and migration version. Upserts must have clear semantics so stale results never overwrite newer versions.

If transformations depend on reference data, version the reference snapshot or store the reference data used so results remain reproducible.

## 10. Sync Changes Occurring During Backfill

If the source keeps receiving writes after the snapshot, the target must receive those changes.

Common approaches:

- Change Data Capture (CDC) from transaction logs.
- Transactional outbox in the source application.
- Published integration events.
- Watermark-based delta exports.
- Briefly pausing writes during a short window.

CDC captures changes at the database level, though you should avoid turning the database schema into a long-term domain contract. Adapters should translate changes into stable models or contracts before entering the target context.

### Ordering and Versions

For each source Aggregate or entity, determine how to detect stale updates:

- Monotonically increasing source version per entity.
- Sequence number or log offset.
- Event ID for duplicate detection.
- Timestamp only when semantics and precision are sufficiently clear.

Do not rely solely on timestamps if two changes can share the same timestamp or clocks across systems are unsynchronized.

With snapshot events, consumers can apply newer versions and ignore older ones. With delta events, detect gaps because skipping a delta can corrupt state.

## 11. Be Careful with Dual Writes

Dual write means the application writes the same change to two systems or two schemas.

Example:

1. Write `Order` to the legacy database.
2. Write `Order` to the new database.
3. If step two fails after step one succeeds, the two systems diverge.

Without distributed transactions or reliable coordination, dual writes easily cause partial success.

### Safer Alternatives

- One system holds official write authority; the other consumes CDC/events.
- Use a transactional outbox to record business changes and messages in the same local transaction.
- Consumers use inbox/idempotency and versions to apply events.
- Temporarily serialize or freeze writes during cutover if needed.
- Reconciliation detects discrepancies with an explicit repair workflow.

If dual write is mandatory for a phase, record status for every write, implement controlled retries, run reconciliation, and set an end date. Do not let dual writes become permanent.

## 12. Transform Data by Semantics

Data transformation typically covers multiple types of conversions.

### Enums and States

Never map enums by name similarity alone. Require a mapping table approved by domain experts.

Example:

| Legacy code | New concept | Condition |
|---|---|---|
| `NEW` | `Draft` | Not yet confirmed |
| `CONFIRMED` | `Confirmed` | Confirmation conditions satisfied |
| `PAID` | `PaymentRecorded` | Must verify whether captured or settled |
| `CANCEL` | `Cancelled` | Preserve reason and timestamp |
| `CLOSED` | `ReviewRequired` | If true state cannot be determined |

Unknown values must never be silently mapped to a default state. Quarantine them or require manual review.

### Currency and Precision

Verify:

- Currency code.
- Whether source unit is major or minor unit.
- Precision and scale.
- Rounding rules.
- Whether prices are tax-inclusive or exclusive.
- Exchange rates and conversion timestamps if applicable.

For example, `1250` could be 1,250 VND, 12.50 USD if stored in cents, or 1,250.00 if stored in major units under another convention. Never guess from the raw number.

### Dates, Times, and Timezones

Distinguish:

- `LocalDate`: calendar date without time.
- `LocalDateTime`: local date and time without timezone.
- `Instant`: absolute point in time.
- `OffsetDateTime`/`ZonedDateTime`: includes offset or zone.

Do not blindly attach UTC to every timestamp. Determine the source timezone, business timezone, and DST handling if applicable.

### Units of Measure and Reference Codes

If the old system stores weight in grams and the new system uses kilograms, convert accurately and define rounding. For country codes, units of measure, or product codes, use versioned reference catalogs rather than unmanaged hard-coded mappings.

### Null, Default, and Unknown

Null in legacy can mean several things: not entered, not applicable, unknown, or migration defect. Do not replace every null with an empty string, 0, or a default enum.

Classify semantics and document rules for every field.

## 13. Preserve Identity and Map Relationships

Identity is often tricky when moving from legacy to a new model.

Options:

- Keep source IDs if format and semantics fit.
- Generate new IDs and maintain a `source ID → target ID` mapping table.
- Retain the legacy ID as an external reference for reconciliation and integration support.
- Use composite keys if source identity is only unique per tenant or system.

Never use names, emails, or mutable fields as identity substitutes for business keys.

### ID Mapping Registry

A registry can store:

| Field | Meaning |
|---|---|
| `sourceSystem` | Source system |
| `sourceType` | Source entity type |
| `sourceId` | Source identity |
| `targetContext` | Target context |
| `targetType` | Target entity type |
| `targetId` | Target identity |
| `migrationVersion` | Migration version |
| `migratedAt` | Migration timestamp |

A unique constraint should protect `(sourceSystem, sourceType, sourceId)` within the appropriate scope.

### Unresolvable Relationships

If an `Order` references a `CustomerId` that does not exist in the Customer context, do not invent a dummy Customer just to satisfy a foreign key. Make a business decision: preserve an external reference, create a placeholder with clear semantics, quarantine the `Order`, or fix source data before cutover.

## 14. Reconstitute Aggregates from Legacy Data

The new schema should reflect Aggregate boundaries and invariants, not necessarily source tables.

For example, the `Order` Aggregate may contain:

- `OrderId`.
- `CustomerId`.
- `OrderLines`.
- `ShippingAddressSnapshot`.
- `PricingSnapshot`.
- `OrderStatus`.
- `PlacedAt`.

Migration must reconstitute the Aggregate following strict rules:

1. Group headers and lines by identity.
2. Convert fields into Value Objects.
3. Construct historical snapshots.
4. Map statuses and lifecycles.
5. Verify Aggregate invariants.
6. Persist the Aggregate or corresponding persistence structure.
7. Record provenance and mapping version for traceability.

Do not invoke behaviors that produce business side effects like sending emails, reserving stock, or capturing payments merely because you are reconstituting a historical Aggregate. Data migration must distinguish restoring past state from executing a new action.

### Migration Factories or Reconstitution

You may provide a dedicated factory for reconstituting existing state with appropriate validation. This factory must not become a backdoor for normal application flows to bypass invariants. If legacy data violates new invariants, establish an explicit policy: clean up, quarantine, keep a marked legacy status, or open a review case.

## 15. Invalid Data and Quarantine

Not every record can migrate automatically. Classify errors:

- **Fatal:** cannot safely continue migration, e.g., duplicate identities where uniqueness is mandatory.
- **Record-level:** one record fails while other records can proceed.
- **Recoverable:** error fixable via deterministic rules or reference data.
- **Manual review:** requires a domain expert decision.
- **Out of scope:** data no longer in migration scope, requiring an explicit archival decision.

Quarantine records should store:

- Source identity.
- Migration run and mapping version.
- Error code.
- Violated field or rule.
- Timestamp.
- Proposed resolution.
- Review status and decision maker.

Do not merely write text logs and skip records. At cutover, you need exact counts and business values of unhandled records.

### Do Not Silently Auto-Fix Data

For example, if a postal code is missing, do not fill in the most common code. If currency is unclear, do not assign a default currency. If status `CLOSED` is ambiguous, do not guess `Delivered`.

A default is only valid when business policy explicitly specifies it, it is traceable, and it is approved.

## 16. Preserve History and Time

Migration may need to preserve multiple timestamps:

- `occurredAt`: when the event actually happened.
- `effectiveAt`: when the fact took effect.
- `recordedAt`: when the source system recorded it.
- `migratedAt`: when the record was moved to the new system.

Do not replace source `recordedAt` with `migratedAt`. The two timestamps answer different questions.

For completed transactions, preserve snapshots and historical records. For example, a placed `Order` may need product names, prices, currencies, and addresses as of order placement, even if current master data has changed.

If the new system supports bitemporal data, define how valid time and transaction time are populated. Do not fabricate history by setting `migratedAt` as `effectiveAt`.

### Event History and Audit

If legacy has audit logs or event history, decide:

- Migrate all events or only the current snapshot?
- Do events have sufficient identity and ordering?
- Can they be replayed safely?
- Are some events purely technical logs rather than domain events?
- Does sensitive historical data have distinct retention rules?

Do not convert every database row change into a Domain Event. Only facts with business meaning belong in the event model.

## 17. What Is Reconciliation and Why Is It Needed?

Reconciliation is the process of cross-checking source and target data to confirm migration preserved information and meaning accurately.

Checking row counts alone is insufficient. Two systems can have identical record counts while differing in identities, amounts, statuses, or relationships.

A thorough reconciliation suite checks multiple layers:

1. **Completeness:** are all in-scope records present in the target?
2. **Uniqueness:** are there duplicates or identity collisions?
3. **Referential integrity:** do all references resolve properly?
4. **Semantic correctness:** do transformed values preserve meaning?
5. **Aggregate invariants:** are new states valid?
6. **Financial/business totals:** do monetary totals, quantities, and balances match according to rules?
7. **Temporal correctness:** are timestamps and effective periods preserved accurately?
8. **Operational readiness:** can consumers read and process the new data properly?

### Multi-Level Reconciliation

| Level | Example check |
|---|---|
| Dataset | Total source/target record counts |
| Partition | Record counts by date, tenant, or status |
| Aggregate | Total amount and line count of each `Order` |
| Field | Value-by-value comparison after normalization |
| Relationship | `CustomerId`, `ProductId`, and other references |
| Business invariant | No refunded payment exceeds captured amount |
| Event stream | No missing sequences or required versions |

## 18. Reconciliation Using Counts, Sums, and Checksums

Aggregate reconciliation checks catch discrepancies quickly:

- `COUNT(*)` by group.
- `SUM(amount)` by currency and period.
- `SUM(quantity)` by warehouse/product.
- `MIN`/`MAX` timestamps.
- Counts of null or unknown statuses.
- Counts of duplicate keys.
- Checksums/hashes over canonicalized data.

For example, monetary totals must be grouped by currency. Adding 100 USD and 100 EUR into 200 without conversion is wrong in business terms.

Checksums are only useful when both sides apply identical canonicalization, ordering, and field sets. Matching hashes do not prove every domain invariant holds; mismatched hashes still require drilling down to locate offending records.

### Key-Based Comparison

When discrepancies appear, compare by business identity or mapping registry:

- Records only in source.
- Records only in target.
- Records in both with differing fields.
- Records with unresolved references.
- Quarantined records.

A reconciliation report must provide counts and identity lists so investigations can proceed.

## 19. Reconciliation by Business Invariants

Domain checks are often more important than structural checks.

Examples:

- Every Confirmed `Order` must have at least one `OrderLine`.
- Sum of line amounts plus discounts/taxes must match total under the rounding policy.
- Refunded payment must not exceed captured amount.
- Reservations must not exceed on-hand inventory.
- An `Invoice` belongs to only one `Order` per domain rules.
- Every shipment must reference a valid `Order`.
- An Aggregate cannot contain two children with the same identity if prohibited by rules.

Invariants must be expressed in the language of the owning context. Do not cram every check into a single generic SQL query if it cannot express semantics.

If historical data violates invariants, decide whether records are repaired, quarantined, kept as legacy exceptions, or require a business adjustment. Never ignore violations simply because the data is old.

## 20. Reconciling Changes During Migration

The initial snapshot excludes changes occurring after the snapshot point. Therefore, deltas must also be reconciled.

One approach:

1. Take a consistent snapshot and record source offset/watermark.
2. Backfill the snapshot to target.
3. Consume CDC/events starting from the matching offset.
4. Apply changes by version or sequence.
5. Measure consumer lag.
6. Wait for target to catch up with source.
7. Compare delta counts and states by partition.
8. Lock the final watermark before cutover.

Handle duplicates and out-of-order delivery. If a consumer receives version 12 and then version 11, a snapshot projection can discard version 11. For delta events, gaps must be detected and replayed or refreshed from a snapshot.

### Watermarks Are More Than Timestamps

Watermarks should use a marker with clear semantics such as a log sequence number, offset, or version. Timestamps can collide or suffer clock skew, making them insufficient on their own to pinpoint exact change boundaries.

## 21. Cutover: Shifting Write Authority to the New System

Cutover is the point when traffic or ownership transitions from the old system to the new system.

A cutover checklist typically includes:

1. Verify backups and restores have been tested.
2. Confirm mapping versions and migration artifacts are locked.
3. Confirm backfill is complete.
4. Confirm CDC/event lag is within tolerance.
5. Announce and open maintenance/read-only windows if needed.
6. Pause or hold write commands at the source as planned.
7. Drain queues and record the final watermark.
8. Apply final deltas.
9. Run final reconciliation.
10. Verify invariants and smoke tests on the new system.
11. Switch routing and write authority to the new owner.
12. Monitor metrics and errors during hypercare.
13. Contract the old schema only when exit conditions are met.

### Cutover by Tenant or Cohort

If migrating in groups, ensure clear routing by tenant/customer/order partition. Each identity must consistently route to the system holding write authority.

Avoid scenarios where some requests for the same customer write to legacy and others write to the new system due to caching or inconsistent routing.

### Go/No-Go Criteria

Before cutover, establish agreed quantitative thresholds:

- Percentage of migrated records.
- Count and business value of quarantined records.
- Remaining reconciliation mismatches.
- CDC lag.
- Error rates and latency.
- Smoke test results.
- Restore/forward-recovery readiness.
- Who holds Go/No-Go decision authority.

Never decide based solely on a gut feeling that migration is nearly done.

## 22. Rollback and Forward Recovery

Application rollback and data rollback are two different things.

If the new system has not accepted writes or produced side effects, switching routing back to legacy is relatively simple. Once the new system accepts transactions, reverting to legacy can lose new data or create two sources of truth.

### Before Cutover

You can cancel the migration run, fix mappings, and re-run from a checkpoint or fresh snapshot if target data has not been exposed.

### After Cutover but Before New Writes

You can revert routing to the source if schemas and data remain synced and you verify no requests are in flight.

### After the New System Has Accepted Writes

A clear strategy is needed:

- Controlled reverse replication if the models allow it.
- Export new changes back to legacy via tested reverse mappings.
- Maintain a write freeze while resolving discrepancies.
- Forward recovery by fixing bugs in the new system.
- Compensation for external side effects already executed.
- Manual reconciliation if automatic reversal is impossible.

Reverse mappings do not always exist. If the new model is semantically richer than legacy, changes may not be fully representable in the old schema.

### Prefer Forward Recovery When Rollback Is Unsafe

Once the new system has become the official source of live transactions, fixing issues forward can be safer than pushing data back into the old model. This decision must be prepared before cutover, not improvised during an incident.

## 23. Example: Migrating Orders from Legacy Schema to a New Aggregate

Suppose legacy has two tables:

~~~sql
CREATE TABLE legacy_order (
    order_no VARCHAR(40) PRIMARY KEY,
    customer_no VARCHAR(40),
    status VARCHAR(20),
    total_amount BIGINT,
    currency_code CHAR(3),
    created_at TIMESTAMP,
    ship_to TEXT
);

CREATE TABLE legacy_order_line (
    order_no VARCHAR(40),
    line_no INTEGER,
    product_no VARCHAR(40),
    quantity INTEGER,
    unit_price BIGINT
);
~~~

The new model may consist of an `Order` Aggregate, `OrderLine`, and Value Objects. Legacy tables do not directly dictate Aggregate structure.

Mappings to clarify:

| Legacy field | New concept | What to verify |
|---|---|---|
| `order_no` | `OrderId` or legacy reference | Is identity globally unique? |
| `customer_no` | `CustomerId` | Does it map to the Customer context? |
| `status` | `OrderStatus` | What are the semantics of each status? |
| `total_amount` | `Money` | Minor or major unit? |
| `currency_code` | `Currency` | Are there unsupported codes? |
| `created_at` | `placedAt` or `recordedAt` | Which timezone applies to timestamps? |
| `ship_to` | `AddressSnapshot` | Can it be parsed while keeping raw value? |
| `quantity` | `Quantity` | Are there zero/negative values? |
| `unit_price` | `Money` snapshot | Are precision and currency consistent? |

A transformation can be expressed as:

~~~java
Order migrate(LegacyOrder source, List<LegacyOrderLine> lines) {
    OrderId orderId = orderIdMapper.map(source.orderNo());
    CustomerId customerId = customerIdMapper.resolve(source.customerNo());

    Currency currency = currencyMapper.map(source.currencyCode());
    Money total = moneyMapper.fromLegacy(
            source.totalAmount(),
            currency
    );

    List<OrderLine> orderLines = lines.stream()
            .map(line -> new OrderLine(
                    productIdMapper.map(line.productNo()),
                    new Quantity(line.quantity()),
                    moneyMapper.fromLegacy(line.unitPrice(), currency)
            ))
            .toList();

    return Order.reconstitute(
            orderId,
            customerId,
            orderLines,
            total,
            addressMapper.toSnapshot(source.shipTo()),
            orderStatusMapper.map(source.status()),
            timestampMapper.toInstant(source.createdAt())
    );
}
~~~

This is a conceptual example. A real implementation must handle mapping errors, nulls, duplicates, versions, snapshots, and invariants. `reconstitute` is a factory rebuilding existing data, not automatically emitting side effects like confirming orders or reserving stock.

### Post-Migration Checks

For each `Order`:

- Line count matches source.
- Each line has a valid product reference or recorded exception state.
- Quantities are positive.
- Currencies are consistent per policy.
- Total amount matches line sums under rounding rules.
- Status mapping is valid.
- Timestamps preserve accurate semantics.
- Customer reference traces back to source ID.

## 24. Testing Migration Before Running in Production

Migration must be tested like software with inputs, transforms, states, and failure modes.

Test categories:

| Test type | Goal |
|---|---|
| Mapping unit tests | Fields transform with accurate semantics |
| Boundary tests | Null, empty, max, negative, boundary timestamps |
| Golden dataset tests | Sample dataset with verified target outcomes |
| Property tests | General transformation invariants |
| Idempotency tests | Re-running creates no duplicates or state corruption |
| Resume tests | Restarting from checkpoint drops nothing |
| Reconciliation tests | Mismatch reporting works accurately |
| Volume/performance tests | Batch processing meets throughput and lock budgets |
| CDC ordering tests | Duplicates, out-of-order events, and gaps are handled |
| Cutover rehearsal | Full runbook executed in an equivalent environment |
| Recovery tests | Restore, rollback, or forward recovery works |

### Golden Dataset

Create a representative set of records covering both normal and difficult cases:

- Multi-line orders.
- Orders missing customer references.
- Different currencies.
- Timestamps across different timezones.
- Deprecated legacy statuses.
- Duplicate identities.
- Records missing required fields.
- Completed transactions with historical snapshots.
- Records with audits/corrections.

Domain experts confirm expected target outputs of the golden dataset. Whenever mappings change, re-run to detect regressions.

## 25. Security, Privacy, and Audit in Migration

Migration data may contain personal information, payment references, or sensitive records. Apply minimization principles:

- Read and migrate only in-scope data.
- Encrypt data in transit and in staging storage.
- Restrict access by role.
- Never write sensitive payloads to logs.
- Enforce retention limits on staging, export files, and quarantine stores.
- Audit who ran migration, when, and with which mapping version.
- Enforce deletion or masking policies.
- Verify backups and restores against data protection requirements.

Never leave CSV files containing customer data sitting indefinitely on a migration runner machine.

## 26. Observability and Runbooks for Migration

A migration needs an operational dashboard or report:

| Metric | Meaning |
|---|---|
| Source records scanned | Number of source records read |
| Target records written | Number of target records persisted |
| Transform success/failure | Transformation outcomes |
| Quarantine count | Records needing review |
| Batch throughput | Records processed per second/minute |
| Checkpoint position | Resumable progress |
| CDC lag | Change synchronization delay |
| Duplicate/old event count | Duplicate or stale events |
| Reconciliation mismatch | Drift between source and target |
| Cutover readiness | Status against Go/No-Go criteria |

Runbooks should specify:

- Who has authority to start/stop migration.
- How to identify a migration run and checkpoint.
- When to retry a batch.
- When to quarantine or halt completely.
- How to run reconciliation.
- How to resolve exception records.
- Who decides cutover.
- Conditions for rollback or forward recovery.
- How to contact owners of each Bounded Context.

Do not re-run the entire job just because one batch failed if checkpoints and idempotency support safe resume.

## 27. Phased Migration Workflow

A workflow can be organized as follows:

1. **Discovery:** identify source systems, target systems, data owners, and scope.
2. **Profiling:** examine data quality, distributions, and exceptions.
3. **Domain mapping:** agree on semantics, identities, invariants, and history.
4. **Schema expand:** create new structures compatible with the running system.
5. **Migration tooling:** build transforms, checkpoints, quarantine, and audits.
6. **Dry run:** run against a representative snapshot and measure throughput.
7. **Initial backfill:** load historical data.
8. **Change capture:** sync post-snapshot deltas.
9. **Reconciliation:** verify completeness, semantics, and invariants.
10. **Cutover rehearsal:** rehearse routing, write freezes, and recovery.
11. **Cutover:** switch write authority and traffic by cohort or whole system.
12. **Hypercare:** monitor errors, latency, mismatches, and workflows.
13. **Contract:** remove legacy schemas and adapters once safe.
14. **Closure:** archive reports, mapping versions, audits, and exception decisions.

Each phase needs clear exit criteria. Do not advance to the next phase merely because a script finished running.

## 28. Schema and Data Migration Checklist

Before cutover, verify:

- Are source and target schemas versioned?
- Is ownership of each business fact clear?
- Do mappings describe semantics rather than just column names?
- Do identities and the mapping registry have unique constraints?
- Are currency, units, timezones, and precision verified?
- Are policies clear for null, empty, unknown, and defaults?
- Are enum mappings approved by domain experts?
- Are Aggregates reconstituted according to new invariants?
- Are historical snapshots and audits preserved properly?
- Does backfill have consistent snapshots and checkpoints?
- Does CDC/delta handling support offsets, ordering, versions, and idempotency?
- Are dual writes avoided, or bounded with timelines and reconciliation?
- Does quarantine record source identities and reason codes?
- Does reconciliation verify counts, sums, references, and invariants?
- Does cutover have a clear final watermark and write ownership?
- Have rollback/forward recovery procedures been rehearsed?
- Have backup/restore been tested in an equivalent environment?
- Are privacy, encryption, and retention enforced?
- Are dashboards and runbooks ready?
- Are Go/No-Go criteria and approvers defined?
- Is legacy schema contracted only after all consumers have migrated?

## 29. Conclusion

Schema and data migration in a DDD system is a process of transforming both structure and business meaning. A migration that merely copies matching record counts does not prove the new system is correct. Establish ownership, mapping semantics, identities, timestamps, snapshots, and invariants; then backfill and synchronize changes through checkpointed, idempotent, resumable workflows.

Reconciliation must verify multiple layers: completeness, uniqueness, relationships, business totals, temporal correctness, and Aggregate invariants. Cutover requires watermarks, Go/No-Go criteria, clear write authority, and recovery plans. Only once the new system stabilizes should legacy schemas and integration paths be removed.

When migration is designed as an observable, verifiable, and traceable business process, teams can transition piece by piece while preserving data correctness and clear ownership across Bounded Contexts.
