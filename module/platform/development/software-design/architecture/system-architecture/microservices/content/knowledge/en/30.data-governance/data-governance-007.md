# Migrating Data Between Services When Business Boundaries Change

When adopting microservices, each service typically owns a slice of data, business rules, and entity lifecycles. However, business models evolve. For instance, Account Service may initially manage both login credentials and customer addresses; later, the organization splits out Customer Profile Service to own profile details and addresses. At that point, merely copying tables from the old database to the new database **is not enough**.

**Migrating data between services when business boundaries change** is the process of transferring data ownership and business invariants from a source service to a target service while the system continues operating. You must ensure zero loss of committed records, prevent stale versions from overwriting newer state, avoid two concurrent writers, and never leak data across tenants.

A successful cutover must simultaneously address: post-migration source of truth, compatibility across old and new versions, historical data backfills, synchronization of ongoing mutations, correctness reconciliation, read/write path cutover, observability, and a rollback or roll-forward plan.

This lesson illustrates the workflow using Java/Spring Boot, PostgreSQL, a message broker, a transactional outbox, and Change Data Capture (CDC). The core principle is that **every canonical dataset has only one authoritative writer at any well-defined point in time**.

## 1. Why Do Data Boundaries Need to Change?

Common warning signs:

- One service carries unrelated responsibilities—for example, authenticating users while also billing, managing profiles, and storing addresses.
- A team owning one business rule must deploy alongside unrelated features.
- A subset of data has wildly different traffic, retention, backup, security, or growth cost profiles than the rest.
- Services share a database and schema changes break consumers.
- Multiple teams edit the same table with nobody owning its invariants.
- A concept that began as a simple attribute grows into a full business domain with its own state and workflows.
- Privacy, audit, or data residency mandates require separating processing paths.

Never split a service merely to inflate microservice counts. If entities must be updated atomically to preserve an invariant, splitting them across two services creates consistency problems. Prioritize business boundaries over mechanically slicing tables.

## 2. Bounded Contexts and Data Ownership

In Domain-Driven Design, a **bounded context** is the boundary within which a domain model and vocabulary maintain consistent meaning. The same word "Customer" can mean different things:

- Identity Context: login identity, password hashes, authentication permissions.
- Profile Context: display name, contact addresses, communication preferences.
- Order Context: purchaser and the address snapshot captured at order confirmation.
- Billing Context: invoicing and financial party.
- Support Context: minimal customer details exposed to authorized staff.

There is no need to cram all of this into a single `customer` table.

**Canonical data** has an explicit owner determining final state.

**Replicated read models** are copies serving fast queries; define their update source, allowed lag, and rebuild mechanism.

**Immutable snapshots** are finalized business facts—such as the shipping address of a completed order. They never mutate automatically when a customer updates their profile.

**Audit data** serves accountability with independent retention and integrity rules; never delete it simply because a source table changed owners.

A service genuinely takes ownership only when decision authority, write APIs, validation, and invariants move too; copying database rows is just one step.

## 3. Example: Splitting Addresses from Account to Profile

Before migration:

    Account Service
      account_db:
        accounts
        credentials
        profiles
        addresses
        preferences

    Order Service
      -> queries the addresses table directly in account_db
      -> retains an address snapshot on confirmed orders

    Support UI
      -> calls Account API to edit profiles

After migration:

    Identity Service
      identity_db:
        accounts, credentials

    Customer Profile Service
      profile_db:
        profiles, addresses, preferences
      Profile REST API
      AddressChanged events

    Order Service
      -> calls Profile API when confirming addresses
      -> saves order-level snapshot

    Analytics
      -> projections/ETL via data contracts

End goal: Profile Service handles create/update/delete address commands; Account stops writing to the addresses table; Order stops querying Profile's database directly and uses an API or governed read model instead.

Distinguish **current address** owned by Profile from **confirmed order address** owned by Order. Otherwise, migration can corrupt shipping history whenever customers edit profiles.

## 4. Inventory All Readers and Writers

Before writing migration code, map all dependencies:

- REST/gRPC endpoints.
- Mobile/Web clients still hitting legacy endpoints.
- Background jobs, cron tasks, ETLs, and reports.
- Direct SQL connections from other services.
- Search indexes, caches, and materialized views.
- Kafka/RabbitMQ publishers and consumers.
- BI dashboards and admin/support tools.
- Open transactions, retry queues, and DLQs.
- Audit logs, backups, and data access grants.

Illustrative matrix:

| Consumer | Current | Post-Migration | Consistency |
| --- | --- | --- | --- |
| Profile UI | Account API | Profile API | Read-your-writes |
| Checkout | Direct Account DB | Profile API at confirmation | Accurate at confirmation time |
| Shipping | Order snapshot | Keep Order snapshot | Immutable |
| Analytics | SQL on legacy tables | New events/ETL | Eventual |
| Support | Account API | Scoped Profile API | Read-your-writes |
| Legacy export | Direct SQL | Governed pipeline | Batch |

Never drop legacy tables just because primary user flows switched cleanly. Monthly reports or batch jobs may still depend on the old schema.

## 5. Establish the Target Data Contract

Before backfilling, align on:

| Attribute | Illustrative Value |
| --- | --- |
| Entity | Current Customer Address |
| New owner | Customer Profile Service |
| Canonical key | `tenant_id + customer_id + address_id` |
| Writer post-cutover | Profile Service exclusively |
| Write API | `PUT /customers/{id}/addresses/{addressId}` |
| Read API | `GET /customers/{id}/addresses` |
| Event types | `AddressCreated`, `AddressUpdated`, `AddressDeleted` |
| Event ID | UUID per committed mutation |
| Business version | Monotonically increasing `data_version` per aggregate |
| Consumer model | Eventual projection or immutable snapshot |
| Access control | Tenant membership and action permissions |
| Deletion policy | Tombstone/version + compliant retention |
| Rollback boundary | Depends on whether target has accepted writes |

Endpoint names are illustrative. What matters is defining ownership, keys, validation rules, exception semantics, and consistency levels.

## 6. Classify Data to Migrate

Never lift-and-shift an entire database without analysis:

| Data Category | Examples | Handling |
| --- | --- | --- |
| Canonical | Current contact address | Transfer ownership |
| Snapshot | Address locked on orders | Keep with Order |
| Projection | Customer search index | Rebuild from new owner |
| Cache | Profile cache | Invalidate/rewarm |
| Audit | Who edited, when | Preserve retention and integrity |
| PII | Email, phone number | Data minimization, encryption, deletion |
| Objects | Avatars, attachments | Copy metadata/objects, checksums, ACLs |
| Integration state | Event offsets, idempotency keys | Retain for safe replay |
| Mapping | Legacy customer ID → new ID | Use durable mapping |

A single table can mix multiple categories. Transfer ownership based on field semantics, transactions, and invariants rather than assuming tables always move whole.

## 7. Identify Business Invariants and Consistency

Example invariants:

- An address belongs strictly to a valid tenant/customer.
- A customer has at most one default address per type, if required by business rules.
- Deleted records cannot be resurrected by stale events.
- Version 10 updates must never overwrite version 11.
- Confirmed orders preserve valid address snapshots.
- User A never accesses Tenant B's data.
- When the API confirms an update, reading from the owner reflects that write per contract.

Distinguish:

**Strong / read-your-writes:** Profile API guarantees committed updates are visible per contract.

**Eventual:** Search/Analytics read models tolerate lag; measure lag and support rebuilds.

**Immutable:** Order snapshots do not change upon subsequent profile edits.

Splitting services turns local transactions into distributed workflows, potentially affecting consistency. Before splitting, decide which invariants must stay inside one aggregate and which can rely on workflows/reconciliation.

## 8. The Expand – Backfill – Catch Up – Cutover – Contract Method

    DISCOVER
      Bounded contexts, consumers, business invariants
        |
        v
    EXPAND
      New schema, API, events, compatibility
        |
        v
    BACKFILL
      Copy historical snapshot in batches
        |
        v
    CATCH UP
      Apply ongoing changes through CDC/outbox
        |
        v
    RECONCILE
      Compare keys, values, versions and deletions
        |
        v
    CUTOVER
      Drain/fence old writer, transfer routing
        |
        v
    STABILIZE
      Observe business SLO, mismatches and failures
        |
        v
    CONTRACT
      Remove legacy contract/schema after safe window

**Finishing backfill does not mean the new system has caught up with live mutations.** **Read APIs working does not prove the new write owner is correct.** Therefore, define explicit state-transition gates and avoid bundling everything into one destructive deploy.

## 9. Expand: Prepare the Target Database

PostgreSQL example:

    create table customer_addresses (
      tenant_id uuid not null,
      customer_id uuid not null,
      address_id uuid not null,
      recipient_name varchar(200) not null,
      street_text text not null,
      city_code varchar(40) not null,
      status varchar(30) not null,
      data_version bigint not null,
      updated_at timestamptz not null,
      primary key (tenant_id, customer_id, address_id)
    );

    create index address_by_customer
      on customer_addresses
      (tenant_id, customer_id, updated_at);

This schema is illustrative and must be adapted to your domain. Preparation tasks:

- Run Flyway/Liquibase migrations on a clean target DB.
- Verify NOT NULL, UNIQUE, FKs, indexes, and query plans.
- Define mappings for legacy fields and enums.
- Enforce idempotency constraints and versions.
- Provision backups, secrets, encryption, and DB roles.
- Validate API/event versions for old and new consumers.
- Provision source/target quotas and resource monitoring.
- Ensure the target supports concurrent schema compatibility across rollout versions.

Never drop legacy tables or columns during the expand phase.

## 10. ID Mapping and Anti-Corruption Layer

You may retain canonical business IDs or mint new IDs if semantics and lifecycles shift. Mapping table:

    create table profile_id_mapping (
      tenant_id uuid not null,
      legacy_customer_id uuid not null,
      profile_id uuid not null,
      migrated_at timestamptz not null,
      primary key (tenant_id, legacy_customer_id),
      unique (tenant_id, profile_id)
    );

An **anti-corruption layer** translates legacy types, enums, codes, and vocabulary into the new domain model so the target does not inherit legacy semantics forever.

Notes:

- Mappings must be unique and never mix tenants.
- Source records may merge or split per new domain rules.
- Version transformation logic and test edge cases.
- Never turn cross-database references into physical cross-service FKs.
- If an invariant mandates atomic updates, revisit aggregate boundaries rather than reaching for cross-DB FKs.

## 11. Normalizing Legacy Data

Legacy data frequently contains:

- NULLs in fields required by the new schema.
- Deprecated enums.
- Inconsistent addresses or region codes.
- Closed or merged customer accounts.
- Duplicate keys where old schemas lacked constraints.
- Timestamps with mixed timezones or precision.
- Dangling references to deleted entities.

Three handling options:

**Preserve with status:** retain data without losing information, flagging records needing remediation.

**Deterministic transform:** explicit, versioned conversion rules yielding identical output for identical input.

**Quarantine:** records that cannot be safely resolved route to an exception workflow.

Never invent dummy values just to pass validation, especially for financial or identity data. Failed records need keys, reasons, statuses, and assigned owners—without printing raw PII into logs.

## 12. Checkpointed Batched Backfill

Backfills copy historical snapshots along stable keys:

    Source DB
      |
      +--> consistent snapshot
      |         |
      |         v
      |     keyset reader
      |         |
      |         v
      |     validate / transform
      |         |
      |         v
      |     idempotent target upsert
      |
      +--> delta stream from checkpoint
                |
                v
           target consumer

Principles:

1. Capture a snapshot checkpoint aligned with transaction logs/CDC.
2. Page using keysets or shards to avoid unstable large OFFSETs.
3. Cap batch sizes and concurrency to protect production load.
4. Upsert by unique key and version so reruns stay safe.
5. Commit the target transaction **before saving the checkpoint**.
6. Route invalid rows to quarantine with remediation workflows.
7. Support pause/resume if source or target DBs saturate.
8. Expose progress, throughput, and ETA metrics.
9. Continuously apply ongoing mutations via delta streams until cutover.

Keyset SQL:

    select tenant_id, customer_id, address_id,
           recipient_name, street_text, city_code,
           status, data_version, updated_at
      from legacy_customer_addresses
     where (tenant_id, customer_id, address_id)
           > (:last_tenant, :last_customer, :last_address)
     order by tenant_id, customer_id, address_id
     limit :batch_size;

Tuple comparisons require DB and type support. Keysets prevent offset drift, yet do not by themselves guarantee snapshot isolation while records mutate concurrently.

## 13. Capturing Deltas: CDC, Outbox, Freeze Writes, and Dual-Write

Data keeps changing while backfill runs.

| Option | Pros | Risks |
| --- | --- | --- |
| Freeze writes then copy | Simple consistency | Causes downtime |
| CDC via transaction log | Captures committed mutations | Offsets, schema drift, lag, deletes |
| Transactional outbox | Event intent shares business transaction | Replays and idempotency |
| Poll on `updated_at` | Simple for low-churn data | Misses deletes, unreliable timestamps |
| App dual-write | Quick to wire initially | Partial failures across two DBs |

### CDC

CDC tails WAL/transaction logs and emits INSERT/UPDATE/DELETE events. Ensure:

- Snapshot checkpoints and log streams stitch with zero gaps.
- CDC offsets and recovery checkpoints persist durably.
- Log retention accommodates connector pauses.
- DDL schema changes are version-handled.
- Tombstones/deletes are never dropped.
- Duplicates and out-of-order events obey policy.
- Pipelines enforce least privilege and PII protection.

Raw row changes are not full domain events; consumers need clear semantics, mappings, and invariants.

### Transactional outbox

Business records and outbox events commit atomically:

    BEGIN
      UPDATE customer_addresses ...
      INSERT INTO outbox_events (
        event_id, aggregate_id, data_version, payload
      )
    COMMIT

    Outbox publisher -> Broker -> Target consumer

If the publisher crashes after sending and before marking sent, events redeliver—requiring idempotent consumers. Outboxes prevent lost intent post-commit; they do not automatically provide cross-system exactly-once side effects.

### Non-atomic dual-write

    Write source DB: SUCCESS
    Write target DB: TIMEOUT
    Client retry: ambiguous state

Swapping write order does not fix this. If temporary dual-write is unavoidable, designate one canonical owner, add reconciliation, idempotency, retry budgets, and an explicit sunset date. Never let both sides independently mutate canonical state.

## 14. Data Versions and Blocking Stale Overwrites

Events can arrive out of order:

    v10: address = A
    v11: address = B

    Target receives v11 first.
    Target receives v10 later via retry.
    Unchecked update -> ends at A (wrong).

Attach a monotonic `data_version` per aggregate and upsert conditionally only when newer:

    insert into customer_addresses (
      tenant_id, customer_id, address_id,
      recipient_name, street_text, city_code,
      status, data_version, updated_at
    )
    values (
      :tenant, :customer, :address,
      :recipient, :street, :city,
      :status, :version, :updated_at
    )
    on conflict (tenant_id, customer_id, address_id)
    do update set
      recipient_name = excluded.recipient_name,
      street_text = excluded.street_text,
      city_code = excluded.city_code,
      status = excluded.status,
      data_version = excluded.data_version,
      updated_at = excluded.updated_at
    where customer_addresses.data_version
          < excluded.data_version;

Never rely purely on `updated_at` due to clock skew, coarse precision, and concurrent updates. If every intermediate transition matters, consumers must handle version gaps/replays rather than keeping only the latest state.

**Schema version** describes payload structure; **data version** orders mutations on an aggregate. The two serve distinct roles and cannot replace each other.

## 15. Idempotency and Inbox

Message brokers may redeliver after retries, restarts, or failed acknowledgments.

    create table processed_events (
      consumer_name varchar(100) not null,
      event_id uuid not null,
      handled_at timestamptz not null default now(),
      primary key (consumer_name, event_id)
    );

Consumers can insert into `processed_events` and update state inside the same local transaction so duplicate deliveries trigger no extra business side effects. For external APIs like payments, rely on provider-supported idempotency keys or transaction reconciliation; a local inbox alone cannot atomically guard external side effects.

Migration batches also need idempotency: crashing before saving a checkpoint must not insert duplicate rows or resend emails on restart.

## 16. DELETEs and Tombstones

If a user deletes an address mid-migration, an older backfill snapshot can arrive afterward:

    t0: Address v7 = ACTIVE.
    t1: User deletes -> v8 = DELETED.
    t2: Target processes tombstone v8.
    t3: Backfill snapshot v7 arrives late.
    t4: Target rejects v7 due to lower version.

Hard-deleting at the target without recording the deleted version lets snapshot v7 resurrect the row. Use tombstones or delete journals with appropriate TTL/retention and anti-resurrection guards.

Factor in GDPR/privacy and relevant regulations where applicable: erasure/anonymization must reach projections, caches, and backups within policy bounds. Audit records often carry separate legal retention mandates; neither delete them arbitrarily nor keep them forever.

## 17. Java/Spring Boot: Transactional Outbox

Source service code example:

    import java.util.UUID;
    import org.springframework.stereotype.Service;
    import org.springframework.transaction.annotation.Transactional;

    @Service
    public class AddressCommandService {
        private final AddressRepository addresses;
        private final OutboxRepository outbox;

        public AddressCommandService(
            AddressRepository addresses,
            OutboxRepository outbox
        ) {
            this.addresses = addresses;
            this.outbox = outbox;
        }

        @Transactional
        public void changeAddress(
            UUID tenantId,
            UUID customerId,
            UUID addressId,
            AddressChange change
        ) {
            AddressEntity address = addresses.findForUpdate(
                tenantId, customerId, addressId
            ).orElseThrow();

            address.apply(change);
            long version = address.incrementVersion();

            addresses.save(address);
            outbox.save(OutboxEvent.of(
                UUID.randomUUID(),
                "AddressUpdated",
                tenantId, customerId, addressId,
                version, address.toSafePayload()
            ));
        }
    }

`AddressRepository`, `AddressChange`, `AddressEntity`, and `OutboxEvent` are hypothetical domain types, not built-in Spring Boot classes. The pattern highlights that record mutation and event intent commit or roll back together. Publishers emit post-transaction and may retry/replay, requiring idempotent consumers.

Never put credentials, tokens, or unneeded sensitive data into events. If payloads carry PII, enforce broker ACLs, retention, encryption, and DLQ policies.

## 18. Java/Spring Boot: Version-Guarded Target Upsert

JDBC repository example:

    import java.util.UUID;
    import org.springframework.jdbc.core.JdbcTemplate;
    import org.springframework.stereotype.Repository;

    record AddressChanged(
        UUID eventId, UUID tenantId,
        UUID customerId, UUID addressId,
        long version, String recipient,
        String street, String city, String status
    ) {}

    @Repository
    public class AddressProjectionRepository {
        private final JdbcTemplate jdbc;

        public AddressProjectionRepository(JdbcTemplate jdbc) {
            this.jdbc = jdbc;
        }

        public int upsertIfNewer(AddressChanged event) {
            return jdbc.update(
                """
                insert into customer_addresses (
                  tenant_id, customer_id, address_id,
                  recipient_name, street_text, city_code,
                  status, data_version, updated_at
                )
                values (?, ?, ?, ?, ?, ?, ?, ?, now())
                on conflict (tenant_id, customer_id, address_id)
                do update set
                  recipient_name = excluded.recipient_name,
                  street_text = excluded.street_text,
                  city_code = excluded.city_code,
                  status = excluded.status,
                  data_version = excluded.data_version,
                  updated_at = excluded.updated_at
                where customer_addresses.data_version
                      < excluded.data_version
                """,
                event.tenantId(), event.customerId(),
                event.addressId(), event.recipient(),
                event.street(), event.city(),
                event.status(), event.version()
            );
        }
    }

This illustrates projection maintenance while the source remains canonical, omitting full validation, deletes, inbox tracking, and authorization. Once the target becomes owner, it must enforce its own business commands and invariants rather than staying a passive raw-event replica.

## 19. Checkpoints and Resumability

A migration worker should persist state:

    migration_run:
      run_id
      source_owner
      target_owner
      entity_type
      phase
      snapshot_checkpoint
      last_backfill_key
      last_applied_delta_checkpoint
      read_count
      applied_count
      failed_count
      quarantine_count
      started_at
      updated_at

Rules:

- Commit target batches before persisting cursors.
- If saving the cursor fails, rerunning the batch must remain safe.
- Multiple workers coordinate via shards/leases to avoid unintended overlap.
- Enforce bounded retries, timeouts, and pause/resume.
- Separate transient errors from data errors needing quarantine.
- If CDC logs expire past retention, never skip forward and claim caught up; trigger a resnapshot/repair.

Pseudocode:

    while (hasMore) {
        batch = source.readAfter(cursor, limit);
        target.beginTransaction();
        for (row in batch) {
            target.upsertIfNewer(transform(row));
        }
        target.commitTransaction();
        storeCheckpoint(batch.lastKey);
        throttleBasedOnDatabaseLoad();
    }

Correctness comes not from expecting a flawless single run, but from safely resuming and recovering without losing data.

## 20. Pre-Cutover Reconciliation

Reconciliation goes beyond comparing row counts:

**Coverage:** keysets per tenant/shard, missing or extra records.

**Content:** compare fields post-normalization (timezone, Unicode, enums, addresses).

**Versions:** no target records lagging behind the required checkpoint.

**Deletions:** deleted records have not resurrected.

**Invariants:** every customer satisfies valid state and relationship constraints.

**Audit/security:** zero tenant mixing; complete access grants and histories.

**Pipeline:** CDC lag/offsets, DLQs, pending events, quarantine queues.

**Performance:** target meets throughput, indexing, and connection budgets.

Chunked checksums help spot mismatches, provided serialization and normalization match (two equivalent JSON objects can differ in key order). Once a mismatching chunk is flagged, drill down to exact records.

Any material data mismatch or cross-tenant leak is a hard stop—never relax acceptance criteria just to push rollout forward.

## 21. Cutover: Transferring Write Ownership with Fencing

Procedure:

1. Select a stable tenant/cohort.
2. Pause or route incoming writes into a bounded holding path.
3. Drain in-flight source transactions.
4. Capture the final source commit checkpoint.
5. Wait for the target to apply deltas up to that checkpoint.
6. Reconcile keys, versions, deletes, and invariants at that exact point.
7. **Fence:** block the source from committing further writes for the cohort.
8. Switch owner routing to the target.
9. Release held writes to the target with idempotency.
10. Verify live business operations and monitor SLOs/mismatches.
11. Expand cohorts only after all exit criteria pass.

Fencing is a concrete technical mechanism: DB privileges, write gates, leases/epochs, owner registries, and protocol checks. A feature flag at the API Gateway is insufficient if legacy cron jobs still hold DB write privileges.

### In-flight transactions

    10:00:00  Request X begins writing at source.
    10:00:01  Router flips new commands to target.
    10:00:02  Request Y writes the same address at target.
    10:00:03  X commits at source.

This is a split-writer race. Drain/fence properly or enforce strong ownership epochs—never randomly split requests for the same aggregate across two writers.

## 22. Migrating Per Tenant Instead of Big Bang

Systems with thousands of tenants can use an owner registry:

    tenant_A -> SOURCE
    tenant_B -> TARGET
    tenant_C -> SOURCE

And a state machine:

    NOT_STARTED
      -> BACKFILLING
      -> CATCHING_UP
      -> READY_FOR_CUTOVER
      -> CUTOVER_IN_PROGRESS
      -> TARGET_OWNED
      -> STABILIZING
      -> COMPLETED

Every transition enforces preconditions, audits, and authorization. Never flip a raw boolean skipping checkpoints. Keep routing pinned per tenant/aggregate; for long-running workflows, specify how in-flight operations resolve.

Small canary cohorts surface bugs early before broad rollout; still monitor shared DB/broker pools, as a single heavy cohort can saturate shared infrastructure.

## 23. Read Paths After Ownership Transfer

Three options:

**Owner API:** when fresh data is needed, such as Profile UI or Checkout selecting addresses. Measure latency, timeouts, and dependency blast radius.

**Projection:** consume events to maintain Search/Analytics read models. Carries eventual consistency, lag, and rebuild paths.

**Immutable snapshot:** Order and Shipping retain locked addresses; never query Profile retroactively to alter order history.

A compatibility adapter in Account Service can proxy legacy APIs to Profile during transition, **never writing to the old source DB**. Attach sunset dates and metrics to track remaining legacy callers.

## 24. Shadow Reads and Pre-Release Comparison

    Request
       |
       +--> Source -> Primary response
       |
       +--> Target -> Normalize/compare
                          |
                          v
                     Mismatch metrics

Use shadow reads strictly for side-effect-free operations. Cap traffic, enforce permissions/PII rules, and avoid doubling production load uncontrollably. Separate benign eventual-consistency lag from transform bugs or missing rows.

Shadow reads validate read paths and data parity; they do not prove the new write owner or transactional logic is correct.

## 25. Rollback vs. Roll-Forward

**Pre-cutover:** source remains canonical; pause backfill/deltas, fix bugs, and rerun.

**Immediately post-fencing before target writes:** routing can revert to source if no divergence occurred and write privileges transfer safely.

**After target accepts writes:** flipping a flag back to source loses new writes. Execute reverse migration/reconciliation or roll forward on the target.

**After dropping legacy schemas:** rapid rollback may no longer exist; rely on backups/PITR and dedicated recovery plans.

Never preserve dual-write indefinitely just "for easy rollback." If reverse sync is chosen temporarily, explicitly define the source of truth, conflict resolution, and a hard expiration date.

## 26. Consistency Across Multi-Service Business Flows

Post-split, what used to be one local DB transaction can become a distributed workflow.

Ask:

- Which invariants genuinely require atomicity?
- Can one service decide locally and emit events to others?
- Where are pending/retry states persisted?
- When downstream fails, is compensation needed or simple retry?
- Which snapshots must stay immutable?
- Could event replays trigger double side effects?

Sagas fit multi-step workflows needing explicit compensation; not every Profile edit needs a Saga. Often, having Profile own writes, Order persist snapshots, and Analytics update projections suffices.

## 27. Integration Testing and Failure Scenarios

Test SQL, transaction, and event semantics against real PostgreSQL and broker engines in isolated test environments.

Test categories:

- Flyway/Liquibase schemas and constraints verified on real PostgreSQL.
- Full backfill; rerunning batches produces zero duplicates.
- Crashes before and after target commits and checkpoints.
- Deltas arriving ahead of snapshots; older snapshots never overwrite newer versions.
- Deletes/tombstones and stale events never resurrect data.
- CDC lag/gaps or expired WAL retention properly detected.
- Duplicate messages, out-of-order arrivals, retries/DLQ.
- Cutover and fencing legacy writers, including cron jobs.
- Legacy clients calling via adapters never write to source.
- Tenant isolation, ID mappings, and authorization.
- Order snapshots remain unchanged when Profile updates addresses.
- Recovery after temporary target/broker outages.
- Zero unauthorized PII written to logs.

For async assertions, poll for final state with timeouts (e.g., Awaitility) instead of fixed sleeps. Assert **committed state and business invariants**, not just mocked method invocations.

## 28. Migration Observability

| Metric | Meaning |
| --- | --- |
| `migration_rows_read_total` | Rows read from source |
| `migration_rows_applied_total` | Rows applied to target |
| `migration_rows_skipped_total` | Duplicate or stale rows skipped |
| `migration_rows_failed_total` | Transform or write failures |
| `migration_backfill_cursor` | Progress per shard/cohort |
| `migration_delta_lag_seconds` | CDC/outbox lag |
| `migration_reconcile_mismatches` | Unresolved mismatches |
| `migration_quarantine_size` | Errored records awaiting triage |
| `migration_legacy_write_attempts` | Legacy write attempts detected post-cutover |
| `migration_target_p95` | Target API/DB latency |
| `migration_source_db_load` | Production load impact on source |
| `migration_target_db_load` | Target DB load |

Metrics are illustrative. Avoid high-cardinality `tenant_id` labels across millions of series; aggregate by shard/tier and drill down via access-controlled logs/traces.

Alert on rising mismatches, CDC gaps, lag breaches, target DB overload, or source writes occurring after fencing.

## 29. Security, Privacy, and Operations

Data migrations are sensitive operations:

- Migration workers run under dedicated least-privilege identities.
- Enforce TLS, DB encryption, and key management per policy.
- Never log tokens, phone numbers, addresses, or unnecessary PII in debug logs.
- Protect DLQs and quarantine stores at production security tiers.
- Audit all owner-registry changes, write-privilege shifts, and cutovers.
- Preserve data residency, retention, and deletion rights per policy.
- Derive `tenantId` from verified identities, never arbitrary headers.
- Tightly restrict access to checkpoints, mappings, backups, and object copies.
- Maintain runbooks and designated operators empowered to pause/restart migrations.

If Tenant A's data is ever misattributed to Tenant B, halt immediately and treat it as a security/data-integrity incident rather than waiting for the batch to finish.

## 30. Cutover Runbook

An executable runbook specifies goals, tenant scope, owners, preconditions, timing, checkpoints, fencing, rollback boundaries, actions, and evidence.

    PREPARE
      Verify target schema and API.
      Record snapshot/CDC checkpoints.
      Reconcile data and approve cohort.
      Ensure backups and recovery options.

    CUTOVER
      Hold new writes in bounded path.
      Drain source transactions.
      Record final source checkpoint.
      Wait target catch-up.
      Verify business invariants.
      Fence source writers.
      Switch canonical owner routing.
      Release held writes to target.

    VERIFY
      Authorized test write/read on target.
      Order snapshot still correct.
      Legacy successful writes = zero.
      Monitor p95, errors, lag, mismatches.

    STABILIZE
      Expand cohort gradually.
      Preserve source read-only temporarily.
      Remove legacy contracts after sign-off.

Routing switches and DB fencing are not automatically atomic just because they sit in one script; enforce a proper ownership-handoff protocol.

## 31. Practice Exercise

A SaaS platform has Account Service managing 10 million addresses across 50,000 tenants. Order Service queries Account DB directly; Shipping uses snapshots; Analytics runs batch SQL. Goal: migrate profiles and addresses to Profile Service with zero checkout downtime.

**Requirements:**

1. Diagram new bounded contexts and designate owners per dataset.
2. Inventory all direct readers and writers.
3. Design Profile DB schema and ID mapping.
4. Pick CDC or outbox; explain stitching snapshots and deltas with zero gaps.
5. Design keyset-based backfills checkpointed post-commit.
6. Handle `AddressUpdated` v12 arriving ahead of snapshot v11.
7. Handle delete v13 so snapshot v11 cannot resurrect the record.
8. Distinguish canonical Profile data from Order snapshots and Analytics projections.
9. Design per-tenant owner routing and fencing for legacy writers.
10. Propose metrics and transition gates for `READY → TARGET_OWNED`.
11. Test duplicate events, crashes, malformed data, and tenant isolation.
12. Support legacy clients via adapters without keeping dual writers.
13. Describe rollback after the target has already accepted writes.
14. Apply privacy, audit, data residency, and retention controls.
15. Define when legacy tables, DB grants, and old APIs can be safely dropped.

**Solution guidance:** Account serves as canonical writer initially, emitting CDC/outbox deltas; Profile backfills idempotently with version guards; Order preserves immutable snapshots; cut over tenant by tenant after reconciliation and fencing; adapters forward legacy writes to Profile; contract the source only after all consumers migrate and recovery plans are in place.

## 32. Common Mistakes

**"Copying the same row count means the service migrated."** Ownership, write APIs, events, and invariants have not moved yet.

**"Dual-writing both databases makes rollback easy."** Non-atomic dual-writes quickly diverge.

**"`updated_at` alone captures all deltas."** Fails on hard deletes, clock skew, and concurrent transactions.

**"Brokers preserve order so versions aren't needed."** Retries, replays, and topology shifts reorder events.

**"Flipping a feature flag rolls everything back."** Target writes may be absent from the old source.

**"Switch the API and drop old tables right away."** Batch jobs, legacy clients, and replays may still depend on them.

**"One table equals one service."** Bounded contexts follow business boundaries, not table counts.

**"Every cross-service transaction needs a Saga."** Often one canonical owner plus read models suffices.

**"Backfill as fast as possible."** Can starve production sources of CPU/I/O and cause outages.

**"Only active rows matter."** Tombstones, history, and audits are vital for integrity and privacy.

**"A tenant ID header proves access."** Tenant context must be authenticated and authorized.

## 33. Completion Checklist

- Bounded contexts and new owners approved by the business?
- Canonical records, projections, snapshots, and audits clearly separated?
- All readers, writers, and ETLs inventoried?
- Target schemas, APIs, and event contracts compatible across rollout?
- Key mappings and tenant constraints explicit?
- Backfills use snapshot checkpoints, batching, idempotency, and quarantine?
- Deltas have zero gaps, with version/delete semantics and retention?
- Reconciliation passes key, value, version, and invariant criteria?
- Integration/failure tests executed against real engines?
- Cutover enforces draining, fencing, and stable routing?
- Zero legacy source writers remain post-ownership transfer?
- Rollback boundaries honestly documented without promising flag-based data undo?
- SLOs, lag, mismatches, and source/target load monitored?
- Privacy, auditing, authorization, and retention protected?
- Legacy contracts retired only after all dependencies cease?

---

**Core takeaway:** Migrating data when business boundaries change means **transferring ownership and preserving business meaning**, not just copying bytes. It demands explicit contracts, gap-free snapshots/backfills and deltas, idempotency/versions/tombstones, reconciliation, fenced single-writer cutovers, and realistic rollback or roll-forward plans. Success is achieved only when the new system upholds invariants and serves users reliably throughout the transition.
