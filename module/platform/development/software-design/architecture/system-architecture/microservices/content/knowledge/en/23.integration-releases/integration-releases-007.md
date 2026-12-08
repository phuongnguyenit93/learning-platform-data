# Database Schema Changes via Expand–Contract in Microservices

## Objectives

After this lesson, learners will be able to explain why modifying a database schema directly often causes outages during rolling/canary microservice deployments; design an **expand → data and application transition → contract** sequence without disrupting active versions; recognize compatibility requirements, backfills, dual-writes, and rollback constraints; and build a measurable release plan to evolve database tables safely.

## 1. The Problem: Application Code and Schemas Do Not Change Simultaneously

In microservices, each service typically owns its own database and deploys independently. Even for a single service, rolling deployments cause **old and new versions to run concurrently for a period of time**. Beyond HTTP instances, there are queue workers, schedulers, event consumers, batch jobs, admin tools, and rollback processes.

For example, Order Service v1 reads the **customer_name** column. If a migration renames the column to **buyer_name** before deploying v2, unreplaced v1 instances still query the deleted/renamed column and fail. Reversing the order—deploying v2 before the migration—causes v2 to fail because the new column does not exist yet.

~~~text
Time T0: Old DB + App v1
Time T1: Expanded DB + App v1 and v2 coexist
Time T2: Expanded DB + App v2 exclusively
Time T3: Contracted DB + App v2 or newer compatible version
~~~

An application deployment is not an atomic transaction spanning every pod, database, message consumer, and external connection simultaneously. The practical goal is ensuring **every intermediate state operates correctly**, remains observable, and has recovery paths on failure.

**Expand–Contract** is a strategy to execute ultimately breaking changes through temporarily compatible incremental steps:

1. **Expand:** add new structures without breaking what older versions depend on.
2. **Migrate/transition:** update read/write paths, backfill data, verify integrity, and gradually shift the authoritative data source.
3. **Contract:** remove legacy structures once no process or contract still depends on them.

The aim is altering schemas safely while serving normal traffic. This pattern is also known as *parallel change* or *expand–migrate–contract*. It does not automatically guarantee zero downtime: safety still depends on DDL lock durations, table sizes, business rules, compatibility, and execution discipline.

## 2. Foundational Design Principles

**Preserve compatibility with old versions:** After expanding, legacy code must still be able to read and write existing columns/types. Never drop or rename an actively used field in the initial step.

**Maintain an unambiguous source of truth at every moment:** When old and new columns coexist, define which column is authoritative, which application version writes what, and when authority shifts to the new column. Letting two columns receive uncoordinated writes causes data drift.

**Make transitions verifiable:** Predefine gate criteria for advancing each step—for example, zero legacy instances running, remaining backfill rows equal to zero, both columns matching, and zero increase in SQL error rates.

**Separate schema migrations from data migrations:** Adding columns belongs in versioned migrations; large backfills should run as dedicated jobs that can pause, resume, rate-limit, and report progress.

**Contraction comes last:** Dropping legacy columns can prevent rolling back to prior versions. Execute it only after the rollback window closes and all related consumers have migrated.

**Respect data ownership:** Each microservice should own its schema. Other services must not query internal tables directly as an integration contract; if such dependencies exist, inventory them and migrate them to managed APIs/events before contracting.

## 3. Running Example: Renaming the Email Column in User Service

Suppose User Service uses PostgreSQL with table **app_user** and column **email**. A new requirement asks to transition the column name to **email_address** for a new data model without service downtime. All values remain email strings; this is a semantic-preserving rename well suited to illustrate the process.

Initial state:

~~~sql
CREATE TABLE app_user (
    id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL
);
~~~

The old version (v1) reads and writes only **email**. We want a new version using **email_address** while keeping v1 runnable against the same DB for a transition window.

Do not run immediately:

~~~sql
-- Unsafe while v1 is still running:
ALTER TABLE app_user RENAME COLUMN email TO email_address;
-- Or: ALTER TABLE app_user DROP COLUMN email;
~~~

Both operations break v1's SQL contract the instant the migration executes.

### Phase A — Expand Schema, Keep v1 Running

The first migration only adds the new column as nullable:

~~~sql
ALTER TABLE app_user
    ADD COLUMN email_address VARCHAR(320);
~~~

Result:

~~~text
app_user(id, email, email_address, created_at)
             ^          ^
             |          +-- new, initially nullable
             +------------- v1 continues reading/writing as before
~~~

**Do not** enforce NOT NULL on the new column yet, because v1 instances still INSERT using only **email**. Do not drop/rename the old column or move the unique constraint yet if doing so breaks writes from older versions.

Evaluate every DDL statement against the exact DB engine and version in production. Adding a column without a default is lightweight in many PostgreSQL versions, yet still requires a brief metadata lock that can queue behind long-running transactions. Never generalize that every `ALTER TABLE` is instantaneous.

### Phase B — Bridge Application: Read Old, Dual-Write

Deploy intermediate version v1.5. On email changes, this version updates both **email** and **email_address** within the same transaction in the same database, while **still reading email** as long as v1 instances remain active.

~~~java
@Service
public class UserEmailService {
    private final JdbcTemplate jdbc;

    public UserEmailService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void changeEmail(long userId, String newEmail) {
        int updated = jdbc.update(
            "UPDATE app_user SET email = ?, email_address = ? WHERE id = ?",
            newEmail, newEmail, userId
        );
        if (updated != 1) {
            throw new IllegalArgumentException("User not found: " + userId);
        }
    }
}
~~~

When creating new users, v1.5 also populates both columns. Read queries during this phase still treat **email** as authoritative. This allows v1 instances to keep running and updating emails without causing users to observe stale values written to a different column.

**Common pitfall:** During rolling deployments, v1 still writes only **email**. Thus **email_address** may stay NULL or become stale on certain rows. If v1.5 preferentially reads the new column via `COALESCE(email_address, email)`, a non-NULL yet stale `email_address` could be returned. **Never treat the new column as authoritative before all old writers have drained and a final data sync has completed.**

In systems with writers that cannot upgrade simultaneously, temporary DB sync triggers, managed CDC pipelines, or custom anti-drift mechanisms may be used. Triggers must be evaluated for update ordering, write conflicts, performance impact, and removal timing; never add triggers casually merely to avoid controlling application versions.

### Phase C — Batched, Rerunnable Data Backfill

Once v1.5 is live, migrate historical records into the new column. Example in PostgreSQL using 1,000-row batches:

~~~sql
WITH batch AS (
    SELECT id
    FROM app_user
    WHERE email_address IS DISTINCT FROM email
    ORDER BY id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
UPDATE app_user AS u
SET email_address = u.email
FROM batch
WHERE u.id = batch.id;
~~~

Repeat in batches until zero differing rows remain. This pattern illustrates an idempotent backfill against current data; **never** run it inside one giant transaction. Depending on workload, throttle execution and monitor locks, transaction logs/WAL, replication lag, CPU, and request latency.

While v1 instances still update the old column, new drift can appear right after a batch passes. Therefore, perform a **final reconciliation pass after all old-only writers have stopped**, before switching the authoritative read path.

Check progress:

~~~sql
SELECT COUNT(*) AS remaining
FROM app_user
WHERE email_address IS DISTINCT FROM email;
~~~

Even on a table where `email` is `NOT NULL`, **IS DISTINCT FROM** safely handles NULL comparisons. Reaching `remaining = 0` at one instant is necessary, yet insufficient to advance phases if legacy writers can still modify rows.

For large datasets, backfills require checkpoints, appropriate batch sizes, resume logic, and an emergency stop switch. If the migration involves type conversions, define explicit rules for invalid values, precision loss, NULLs, and unconvertible rows prior to production execution.

### Phase D — Switch Reads, Verify Invariants

Once all v1 writers are drained from traffic, the final backfill/reconciliation is complete, and no side processes write solely to the legacy column, deploy v2 reading **email_address**. For a period, v2 continues **writing both columns** to preserve rollback safety to v1.5 and keep un-migrated consumers fed with current legacy values.

~~~text
v1:    READ(email)         WRITE(email)
v1.5:  READ(email)         WRITE(email, email_address)
v2:    READ(email_address) WRITE(email, email_address)
v3:    READ(email_address) WRITE(email_address)
~~~

Moving from v2 to v3 is safe only when no v1/v1.5 instance or consumer still expects the legacy column to stay updated. This chart depicts conceptual application read/write behavior; in real environments, also inventory background jobs, stored procedures, CDC streams, reports, SQL grants, and rollback targets.

Invariants to preserve throughout the transition:

- A single email change produces a single logical outcome; updating both columns succeeds or rolls back together.
- Both columns represent identical semantics; at read cutover, zero divergent rows or invalid NULLs exist.
- All readers consuming the new column support its type, length limits, collation, and uniqueness rules.
- All write paths—including INSERTs, UPDATEs, batch APIs, imports, and event consumers—follow the active write rules.
- API read outputs do not flicker unexpectedly across coexisting application versions serving users.

### Phase E — Tighten Constraints and Contract

Only after legacy versions using the old column are retired and all dependents have migrated should you tighten constraints and drop old structures.

In PostgreSQL, a `NOT NULL` constraint can be staged incrementally:

~~~sql
-- Run once no old writers can insert NULL email_address:
ALTER TABLE app_user
    ADD CONSTRAINT app_user_email_address_required
    CHECK (email_address IS NOT NULL) NOT VALID;

ALTER TABLE app_user
    VALIDATE CONSTRAINT app_user_email_address_required;
~~~

Using `CHECK ... NOT VALID` followed by `VALIDATE CONSTRAINT` splits the work on large tables; exact costs and locks depend on the PostgreSQL version. If the column requires a formal `NOT NULL` attribute, schedule **SET NOT NULL** in a separate step after verifying your DB version's locking behavior.

A UNIQUE constraint on `email_address` is also required if emails must remain unique; PostgreSQL supports building indexes `CONCURRENTLY` to avoid blocking writes in many scenarios, though it cannot run inside a transaction block and must be configured appropriately in your migration tool:

~~~sql
CREATE UNIQUE INDEX CONCURRENTLY
    idx_app_user_email_address_unique
ON app_user (email_address);
~~~

This example requires verifying uniqueness beforehand and matching real index/constraint semantics. Never assume a migration tool automatically skips wrapping SQL files in transactions; configure it explicitly, such as enabling non-transactional migrations in Flyway for this script.

Once contract preconditions are satisfied:

~~~sql
ALTER TABLE app_user
    DROP COLUMN email;
~~~

Never execute this `DROP` merely because "v2 deployed cleanly." Inventory live versions, late-running connections/tasks, ad-hoc SQL queries, operational tools, the rollback window, and recovery options. After dropping, rolling back directly to v1/v1.5 is likely impossible; recovery usually demands a **forward fix** or planned restoration rather than assuming a code rollback button suffices.

## 4. Compatibility Matrix During Rolling Deployments

| Scenario | Expected Outcome | Condition |
| --- | --- | --- |
| v1 + old schema | Works | Initial state |
| v1 + expanded schema | Works | `email` preserved and new column is nullable |
| v1.5 + expanded schema | Works | Dual-write in one transaction, reads old column |
| v2 + expanded schema | Works | v1 writers drained, backfill/reconciliation complete |
| v3 + expanded schema | Works | No consumers require legacy `email` updates |
| v3 + contracted schema | Works | Code completely independent of legacy `email` |
| v1 or v1.5 + contracted schema | Fails | Still references dropped column |
| v2 + unexpanded old schema | Fails | `email_address` does not exist yet |

This matrix demonstrates that **release ordering** matters just as much as migration SQL itself. Never assume "schema migration then app deploy" always suffices when apps and workers coexist across versions for extended periods. Gate phase transitions automatically wherever possible.

## 5. Change Types Suited to Expand–Contract

### 5.1 Renaming a Column or Table

Add the new column/table, maintain compatible write paths, backfill, switch readers, then drop the old structure. Direct renames break older code and fit only controlled maintenance windows where all readers/writers cut over atomically.

### 5.2 Changing a Data Type

For example, moving from integer to UUID or from string to a structured schema. Add a new column of the target type, design the transformation, migrate data, and verify no semantic loss. Address referenced IDs, indexes, foreign keys, events, and URLs using the old type. Some conversions are lossy; rollback plans must account for potential data loss.

### 5.3 Splitting a Large Table Into Multiple Tables

Create target tables, migrate rows by primary key, route new writes via compatible sync logic, gradually migrate queries, and finally retire legacy structures. Multi-table operations must consider consistency, locking, and isolation. Splitting data into **another service's database** also alters business boundaries; dual-writing across two separate databases is not atomic and typically requires outboxes, events, idempotency, and reconciliation workflows.

### 5.4 Adding Constraints or Dropping Unused Columns

An unpopulated column cannot immediately take `NOT NULL` while older binaries insert rows omitting it. Stage `NOT NULL`, `UNIQUE`, foreign keys, and `CHECK` constraints after validating data. A seemingly "unused" column may still feed reporting jobs, delayed readers, migrations, scripts, or external consumers.

## 6. Dual-Write Pitfalls and Data Consistency

Writing two columns within **the same row/same database transaction** preserves atomicity for our rename example. Calling **two different microservices or two different databases** provides no such atomicity.

For instance, User Service writes to MySQL and syncs to Search Service via messaging. If the DB commit succeeds while event publishing fails, the two stores diverge. In those scenarios, evaluate transactional outboxes, idempotent consumers, backed-off retries, dead-letter queues, lag metrics, and reconciliation. Never treat "two sequential API calls" as safe dual-writing.

Even inside a single database, dual-writing fails if any code path is missed. Build a write-path coverage table:

| Write Path | V1 | V1.5/V2 |
| --- | --- | --- |
| User creation API | Writes `email` | Writes `email` and `email_address` |
| Email update API | Writes `email` | Writes both |
| Batch data import | Writes `email` | Writes both |
| Background jobs | Writes `email` if applicable | Writes both if applicable |
| Admin scripts | Inventory separately | Update per transition rules |

Switch the read source only after **every writer** is accounted for. One forgotten nightly cron job can corrupt a migration that looked clean all day.

## 7. Making Schema Migrations Operationally Safe

Logically valid migrations can still cause outages from prolonged locks or database overload. Before running on large tables:

1. **Measure scale:** row counts, table/index sizes, write throughput, replication lag, backup duration, and long-running queries.
2. **Inspect exact SQL:** `ADD COLUMN`, backfill `UPDATE`, `CREATE INDEX`, `ALTER TYPE`, `SET NOT NULL`, and `DROP COLUMN` carry distinct lock profiles.
3. **Isolate heavy jobs:** execute backfills in batches off the request path, throttle TPS, and halt if latency or lag crosses thresholds.
4. **Run rehearsals:** test against a production-scale clone, observing locks, WAL growth, index builds, and rollback behavior.
5. **Bound lock wait times:** in PostgreSQL, configure `lock_timeout` and `statement_timeout` per migration so a blocked migration never piles up production traffic behind it.
6. **Monitor after every phase:** SQL errors, HTTP 5xx, queue lag, throughput, CPU, connection pool saturation, replication lag, and divergent row counts.

There is no universal DDL trick across PostgreSQL, MySQL, and managed databases. Optimizations like online DDL, concurrent index creation, instant `ADD COLUMN`, and transactional DDL depend on the engine, version, table layout, and migration runner.

## 8. Organizing Migrations with Flyway or Liquibase

In Java/Spring Boot ecosystems, Flyway and Liquibase commonly track schema history. Each change is versioned, applied sequentially, and recorded. Never edit a migration script already applied to another environment to "rewrite" history: add a new forward migration instead.

Illustrative Flyway layout:

~~~text
db/migration/
  V101__expand_add_email_address.sql
  V102__add_email_address_constraint.sql
  V103__contract_drop_legacy_email.sql

jobs/
  BackfillEmailAddressJob.java
~~~

Suggested rollout flow:

~~~text
M1: Apply V101 (expand)
    -> Verify app v1 continues operating
R1: Deploy v1.5 (dual write, old read)
    -> Drain all old-only v1 writers
D1: Run backfill + reconciliation
    -> Verify zero divergence
R2: Deploy v2 (new read, dual write)
    -> Soak/observe and keep rollback window open
R3: Deploy v3 (new read, new write)
    -> Verify zero dependencies on old column
M2: Apply appropriate constraints/indexes and V103 contract
~~~

This is an **illustrative sequence**; real version numbers will vary. Timing V102 is critical: enforcing `NOT NULL` prematurely breaks legacy writers still inserting without the new column. Each deployment step may span hours or days depending on observation requirements.

Do not let multiple service instances race to execute heavy schema migrations concurrently as if each owned the schema alone. Designate a single migration runner and block incompatible new application pods until expansion finishes.

In Spring Boot, settings like Hibernate `ddl-auto=update` are no substitute for controlled migration planning. In production, manage DDL explicitly via versioned migrations and configure Hibernate strictly for project-appropriate schema validation.

## 9. Progressive Rollouts via Feature Flags and Canaries

To lower risk further, separate read/write transitions behind feature flags:

- Enable dual-writing once the expanded schema is present.
- Enable reading the new column only after legacy writers stop, backfill finishes, and verification checks pass.
- Watch canary error rates and data divergence before expanding traffic.
- Separate data-transition flags from UI flags; never let individual pods choose differing sources of truth arbitrarily.

During data migrations, **feature flags do not create compatibility by themselves**. If legacy instances still write the old column, a canary reading the new column will observe stale data. Control all writers and synchronize data before flipping read flags.

For rolling/canary deployments on Kubernetes, checking that a new Deployment is Ready is not enough. Account for Jobs, CronJobs, consumers, terminating pods, and rollback revisions in your inventory. Pooled connections or long-lived tasks can outlive router traffic drain.

## 10. Rollbacks and Recovery Strategies

Application rollback works during the expand phase so long as the expanded schema remains backward-compatible and legacy data stays accurately maintained. Conversely, after contracting and dropping the old column, rolling back to legacy code will almost certainly fail.

| Phase Where Failure Occurs | Viable Recovery Action |
| --- | --- |
| Expand DDL fails | Halt; inspect actual DDL and metadata state rather than blindly retrying |
| V1.5 dual-write causes errors | Roll back to v1 if legacy column remains intact; retain new column for investigation |
| Backfill stalls or fails | Resume from current checkpoint with idempotent batches; never drop old data |
| Reading new column causes errors | Switch reads back to old column if dual-writing is intact and invariants hold |
| V3 or post-contract drop | Favor a forward fix or rehearsed data recovery, as legacy code is incompatible |

**Schema rollback does not equal data rollback:** if a type change lost precision or new rows cannot be represented in the legacy schema, undoing DDL cannot restore the prior business state. Define the point of no return, backup/restore procedures, and decision authority upfront.

A release plan should specify: which steps are reversible, what state to snapshot before advancing, halt metrics, handling of in-flight requests, contract sign-off owners, and acceptable data loss thresholds (if any).

## 11. Testing Schema Changes Across Multiple Versions

Migration testing goes beyond verifying SQL runs cleanly. Observe real application behavior across transitional states:

| Test Type | Focus |
| --- | --- |
| Migration tests | SQL applies cleanly against real schemas/versions; backfill job idempotency |
| Compatibility tests | App v1 runs on expanded DB; v1.5 and v2 coexist per rules |
| Integration tests | Repositories, transactions, indexes, constraints, serialization, and background workers |
| Data reconciliation | Old and new values match rules; mismatch count equals 0 at gate |
| Performance/load tests | DDL/backfill/index builds stay within latency, lock, and lag budgets |
| Rollback rehearsals | Reverting to legacy code succeeds during expand/transition phases |
| Release smoke tests | Core user journeys pass across every deployment step |

Example integration test for v1.5: creating a user and updating their email writes both columns; when a transaction rolls back, neither column persists partial state. Example compatibility test: v1 updates an email on the expanded schema, reconciliation runs, and v2 reads the latest email accurately.

Avoid testing solely against empty databases. On tables with millions of rows, a migration that sails through empty test environments can trigger unexpected locks, WAL spikes, or replication lag on production data.

## 12. CI/CD Gates and Observability

A pipeline can enforce phase-transition gates:

**Before expand:** migration reviewed and rehearsed against exact engine/version; lock timeout abort configured.

**After expand:** new schema present; current app shows zero regressions; error rates and latencies remain stable.

**After bridge:** all instances/workers verified upgraded; zero legacy writers remain; dual-write active across all write paths.

**After backfill:** `remaining = 0` after final reconciliation, zero new divergence appearing, job checkpointed and complete.

**Before switching reads:** authoritative source rules clear; new data complete; canary and rollback paths verified working.

**Before contract:** zero remaining code, queries, jobs, consumers, dashboards, or integrations referencing old columns; rollback window closed; full post-change verification done.

Useful metrics: total rows backfilled, backfill rows/minute, `remaining` count, conversion errors, DB p95/p99 latency, lock wait times, WAL/replication lag, SQL errors by app version, API error rate, queue lag, and active legacy instance count. Set concrete thresholds from each system's SLOs and empirical measurements.

## 13. Common Mistakes and Fixes

**Renaming/dropping in one migration:** replace with `ADD` new column, multi-version app rollout, and `DROP` last.

**Adding NOT NULL too early:** keep new columns nullable while legacy instances omit them; tighten constraints only after all writers switch and data validates.

**Dual-writing yet reading the new column immediately:** risks reading stale values while legacy writers still run. Keep the old column authoritative until old writers drain and reconciliation completes.

**Backfilling via one full-table UPDATE:** creates long transactions, cannot pause easily, and spikes locks/WAL. Batch updates, measure progress/rate, and support resume.

**Checking only HTTP deployments:** overlooks schedulers, consumers, ETL pipelines, and external queries. Inventory every reader/writer before contracting.

**Assuming rollback equals running a down-script:** data may have transformed and schemas may be incompatible. Design per-phase rollbacks and identify the point of no return.

**Neglecting indexes/constraints:** data migrates yet uniqueness is lost or new queries run slow. Migrate constraints/indexes deliberately and benchmark queries.

**Skipping DDL tests on large tables:** identical `ALTER` statements exhibit varying lock behavior across DB versions. Rehearse and enforce lock timeouts.

## 14. Pre-Contract Checklist

- [ ] New structure exists and legacy app operated smoothly throughout the expand phase.
- [ ] Every legacy read/write path inventoried—including APIs, workers, schedulers, batches, admin tools, and integrations.
- [ ] All legacy writers stopped and final data reconciliation completed.
- [ ] All new data passes conversion rules with zero unexpected NULLs or mismatches.
- [ ] Uniqueness, indexes, foreign keys, and required constraints verified.
- [ ] New app and consumers hold zero references to legacy columns/tables.
- [ ] Intermediate states, operational impact, and corresponding rollback paths tested.
- [ ] Metrics, logs, alerts, and migration kill switches in place.
- [ ] Rollback window to previous versions officially closed per release decision.
- [ ] Post-contract backup/restore or forward-fix plan rehearsed.

## 15. Practice Exercise

Suppose Product Service currently stores **price_cents INT** and must transition to **price_amount DECIMAL(19,2)** while multiple old instances remain serving traffic. Design a rollout plan covering: exact conversion logic (cents to currency units), rounding, data types, and currency handling; whether the new column starts nullable; dual-writing approach; when to shift the authoritative read path; backfill and zero-loss verification; and prerequisites to drop `price_cents`.

Stress-test your plan assuming an old instance updates a price while the backfill runs. What happens if the new read path activates before old writers stop? Once contracted, can you still roll back to the legacy app? From this, explain why the **transition phase** is just as vital as expand and contract.

## Conclusion

Schema evolution in microservices is a problem of **compatibility across concurrently running versions**. Expand–Contract breaks a contract-breaking change into deployable, observable, and verifiable steps: expand structures so old code keeps running; transition writes, sync historical data, and shift reads; then contract once every dependency has left the old structure behind. Safety rests on managing readers/writers, data consistency, database DDL behavior, rollback readiness, and explicit release gates.
