# Migrating Data, Behavior, and Callers in a Safe Order

> **Chapter:** Refactoring Workflow  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to recognize code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover responsibility and maintainability risks; verify using context, tests, and metrics, then choose suitable refactoring techniques rather than editing mechanically.

A refactoring can be correct in a single commit and still cause an outage during deployment because the system runs multiple versions concurrently. The new version reads a newly renamed column in the database while the old version still writes to the old column; the API already returns a new structure while mobile apps have not updated; a new worker emits a new event schema while old consumers cannot parse it. **The order of changes across data, behavior, and callers determines whether a migration is safe.**

A safe approach typically breaks changes into compatible phases:

1. **Expand:** extend the schema or contract so old and new versions can coexist.
2. **Migrate:** transition data and deploy compatible code; verify completeness and consistency.
3. **Switch:** gradually shift readers, callers, or behavior onto the new contract.
4. **Contract:** remove old fields, APIs, or compatibility paths only after no consumers/writers need them and rollback windows have passed.

Common names are *expand-and-contract* or *parallel change*. This is not a formula to apply blindly. For an unpublished internal library, a single atomic change may suffice. For shared databases, multiple services, mobile apps, or event brokers, versions can coexist for days or months; in those cases, design a phased migration.

This lesson focuses on **migrating data, behavior, and callers in a safe order**. You will learn how to survey all consumers, lock behavior with tests, add new contracts while preserving old ones, backfill data in batches, switch readers/writers, observe fallbacks, and remove old paths. The running example is renaming an order cancellation deadline field in the database and API without disrupting running API servers, workers, or clients.

After this lesson, you can:

- Distinguish data structure changes, behavior changes, and caller contract changes.
- Locate writers, readers, consumers, jobs, and clients that may still use the old version.
- Design a migration following expand → migrate → switch → contract.
- Keep two code versions compatible during rolling deployments.
- Backfill data in idempotent, resumable batches.
- Switch readers and writers without letting old and new data diverge.
- Apply adapters, mappers, compatibility layers, and feature flags with appropriate scope.
- Test behavior, schemas, APIs, and event contracts across versions.
- Define stop conditions, rollbacks, and when to remove compatibility code.
- Measure migration progress using meaningful metrics rather than deployment success alone.

## 1. Three Things That Can Change Independently

When refactoring a module, we often touch three layers at once. Name them accurately to avoid bundling them into an unmanageable change.

| Component | Question | Example |
| --- | --- | --- |
| **Data** | How is information stored and represented? | Rename column `cancel_until_ms` to `cancellation_deadline_ms` |
| **Behavior** | What does the system decide or process? | At the exact deadline, the order can no longer be cancelled |
| **Callers/consumers** | Who calls the API, reads fields, or relies on contracts? | API controllers, workers, mobile apps, reports, integrations |

The three parts are related, yet they should not automatically change at the same time.

- You can rename a column while keeping behavior unchanged.
- You can fix behavior while keeping schema and API unchanged.
- You can migrate callers to a new API while the server still supports the old API.
- You can swap internal implementation without altering the public contract.
- You can add a new field and keep the old field during transition.

**Separating dimensions of change lets you pinpoint which step failed and where you can roll back.**

### 1.1. Data migration does not mean behavior change

For example, changing a cancellation deadline from epoch milliseconds to a timestamp type may strictly be a representation change. If the exact same instant in time is represented accurately, the business decision does not change.

However, if during the process you also change `now < deadline` to `now <= deadline`, behavior changed at the boundary instant. If an incident occurs, it is hard to tell whether the cause was data conversion or a rule change.

Practical rules:

- First establish current behavior with tests and boundary examples.
- If behavior needs fixing, document it as a separate change with owner sign-off.
- When migrating data only, preserve old semantics.
- If forced to combine them, separate commits/flags/rollouts and prove each part with tests.

### 1.2. Callers can exist outside the current repository

The caller list is not limited to what repository search finds:

- API controllers and internal services.
- Background workers, cron jobs, and scheduled tasks.
- Mobile or desktop apps that do not update simultaneously.
- Cached or CDN-deployed frontends.
- Message queue or event stream consumers.
- Operational scripts, data exports, and reporting.
- Partner integrations or webhook receivers.
- SQL views, stored procedures, ETL pipelines, and dashboards.
- An older application version still running during a rolling deployment.

If you do not know which callers remain, you cannot claim the old contract is safe to delete.

## 2. Case Study: Renaming the Order Cancellation Deadline Field

Suppose the `orders` table currently stores the cancellation deadline in `cancel_until_ms` as epoch milliseconds. Both the API and worker read this field.

A design change proposes a clearer name `cancellation_deadline_ms`, while the domain model moves to `cancellationDeadlineMs`. The public API also wants to expose `cancellationDeadline`.

### 2.1. Current contract

- `cancel_until_ms` is an integer in epoch milliseconds, or `NULL` if the order has no cancellation deadline.
- `status = 'PENDING'` is required for cancellation.
- Current policy rejects cancellation when `now >= cancel_until_ms`.
- Legacy API returns `cancelUntilMs`.
- Legacy worker reads `cancel_until_ms` from the database.
- Each order has a stable `id`.
- The database in this example is PostgreSQL.
- API servers and workers may deploy at different times.
- During rollout, old and new versions can run concurrently.

We want to rename the field to unify domain language, while **not changing cancellation rules** in this migration.

### 2.2. Pre-migration state

```text
Database:
  orders.cancel_until_ms

API v1:
  response.cancelUntilMs

Worker v1:
  reads cancel_until_ms

Domain:
  order.cancelUntilMs

Policy:
  status == PENDING && now < cancelUntilMs
```

Components are coupled to the old name. A direct rename can break queries in old workers or prevent API consumers from reading responses.

### 2.3. Target state after migration

```text
Database:
  orders.cancellation_deadline_ms

API:
  response.cancellationDeadline

Domain:
  order.cancellationDeadlineMs

Policy:
  preserve current semantics

Compatibility:
  old names continue working during transition
```

The new name only becomes the primary source after data is backfilled and old writers are handled.

## 3. Preparation Step: Survey Contracts and Callers

Do not start with SQL migrations. Map dependencies first.

### 3.1. Find all readers and writers

You can search across the repository:

```bash
rg -n "cancel_until_ms|cancelUntilMs|cancel_until" src/
rg -n "cancel_until_ms|cancelUntilMs|cancel_until" workers/
rg -n "cancel_until_ms|cancelUntilMs|cancel_until" tests/
```

Searching is discovery, not complete proof. Also inspect:

- Dynamically constructed queries or ORM mappings.
- SQL views, stored procedures, and migration scripts.
- Reports/ETLs in other repositories.
- External consumers calling the API.
- Legacy workers still running in any environment.
- Jobs that might retry with old payloads.
- Caches or persisted messages holding old schemas.

Build an ownership table:

| Consumer/writer | Reads old field? | Writes old field? | Deployed with API? | Owner |
| --- | --- | --- | --- | --- |
| API server | Yes | Yes | Yes | Order team |
| Expiration worker | Yes | No | No | Operations/Order |
| Reporting job | Yes | No | Own schedule | Data team |
| Mobile client | Reads API v1 | No | Asynchronous | Client team |
| Partner webhook | Reads old payload | No | Partner-controlled | Integration team |

Verify this table with owners. Never assume a consumer disappeared just because it does not appear in your repository.

### 3.2. Capture behavior with characterization tests

Current tests must lock semantics before changing representation:

```ts
type LegacyOrder = Readonly<{
  id: string;
  status: "PENDING" | "PAID" | "CANCELLED";
  cancelUntilMs: number | null;
}>;

function canCancelLegacy(
  order: LegacyOrder,
  nowMs: number
): boolean {
  return order.status === "PENDING"
    && order.cancelUntilMs !== null
    && nowMs < order.cancelUntilMs;
}
```

```ts
import { describe, expect, it } from "vitest";

describe("legacy cancellation behavior", () => {
  const deadline = 2_000_000;

  it("allows cancellation immediately before deadline", () => {
    expect(canCancelLegacy({
      id: "O-1",
      status: "PENDING",
      cancelUntilMs: deadline
    }, deadline - 1)).toBe(true);
  });

  it("rejects cancellation at the exact deadline", () => {
    expect(canCancelLegacy({
      id: "O-1",
      status: "PENDING",
      cancelUntilMs: deadline
    }, deadline)).toBe(false);
  });

  it("rejects cancellation after deadline", () => {
    expect(canCancelLegacy({
      id: "O-1",
      status: "PENDING",
      cancelUntilMs: deadline
    }, deadline + 1)).toBe(false);
  });

  it("rejects non-pending orders and missing deadlines", () => {
    expect(canCancelLegacy({
      id: "O-1",
      status: "PAID",
      cancelUntilMs: deadline
    }, deadline - 1)).toBe(false);

    expect(canCancelLegacy({
      id: "O-2",
      status: "PENDING",
      cancelUntilMs: null
    }, deadline - 1)).toBe(false);
  });
});
```

These are illustrative contract tests for the example. In a real system, use behavior confirmed by domain owners and existing tests; do not turn an old bug into a contract merely because it exists.

### 3.3. Define data invariants

Before migrating data, explicitly record conditions that must hold:

- Every order has an old deadline or `NULL`.
- If non-null, the deadline is epoch milliseconds, not seconds.
- The new value must equal the old value during a rename-only phase.
- Do not recompute deadline from `created_at` unless proven to have identical semantics.
- `NULL` must be preserved.
- Do not alter `status` or other fields.
- Backfill must not overwrite valid newly created values.
- Conversion must be resumable if the job stops.

Invariants help write verification queries and decide completion criteria.

## 4. The expand → migrate → switch → contract Model

```mermaid
flowchart TD
    A["Lock behavior and list callers"] --> B["EXPAND: add new field/contract"]
    B --> C["Deploy compatibility writers/readers"]
    C --> D["DRAIN: wait for old writers to stop"]
    D --> E["MIGRATE: backfill in batches"]
    E --> F["VERIFY: check parity and completeness"]
    F --> G["SWITCH: move readers/callers to new name"]
    G --> H["OBSERVE: monitor fallbacks, errors, and old consumers"]
    H --> I{"Old readers/writers remain?"}
    I -- "Yes" --> H
    I -- "No" --> J["CONTRACT: stop dual-write and drop old field/API"]
    J --> K["Post-migration checks and update documentation"]
```

The four phases have distinct goals:

- **Expand** makes room for the new version without breaking the old version.
- **Migrate** ensures the new data is complete and accurate.
- **Switch** shifts traffic and ownership to the new representation.
- **Contract** removes legacy compatibility once evidence shows nobody needs it.

Never skip the verify step between migrate and switch.

## 5. EXPAND: Add the New Structure Without Removing the Old One

### 5.1. Add the new column compatibly

For PostgreSQL, example migration:

```sql
ALTER TABLE orders
ADD COLUMN cancellation_deadline_ms BIGINT NULL;
```

The new column is nullable so existing rows remain valid. Do not rename or drop the old column in the same migration.

Before running in production, check PostgreSQL version, table size, lock behavior, migration duration, and deploy strategy. DDL statements may acquire locks; test on production-scale data and pick an appropriate maintenance/online strategy.

### 5.2. Deploy compatibility writers before switching readers

The compatible version still treats the old field as the source of truth while writing both columns in the same transaction:

```ts
type OrderDeadlineInput = Readonly<{
  orderId: string;
  cancelUntilMs: number | null;
}>;

interface OrderDeadlineStore {
  updateDeadline(input: OrderDeadlineInput): Promise<void>;
}

class CompatibleOrderDeadlineStore implements OrderDeadlineStore {
  constructor(private readonly db: Database) {}

  async updateDeadline(input: OrderDeadlineInput): Promise<void> {
    await this.db.transaction(async tx => {
      await tx.execute(
        "UPDATE orders " +
        "SET cancel_until_ms = $1, " +
        "cancellation_deadline_ms = $1 " +
        "WHERE id = $2",
        [input.cancelUntilMs, input.orderId]
      );
    });
  }
}
```

This example assumes both columns live in one database and one transaction. If updating two independent systems, do not assume a single transaction spans both; use outbox, retries, idempotency, and reconciliation.

### 5.3. Why not switch readers right away?

During a rolling deployment, old instances may still write `cancel_until_ms` without knowing about the new column. If new instances read `cancellation_deadline_ms` as the sole source, values can be `NULL` or stale.

Safe sequence:

1. Add the new column.
2. Deploy compatibility writers across all controlled writers.
3. Wait for instances writing only the old column to drain.
4. Backfill rows missing the new value.
5. Verify the data.
6. Only then switch readers to the new column.

During rolling deploys, the old column remains the source of truth. Compatibility writers update both to maintain parity.

### 5.4. If a temporary fallback reader is needed

An adapter can read the new column, fall back to the old column, and emit a metric:

```ts
type DeadlineRecord = Readonly<{
  cancellationDeadlineMs: number | null;
  cancelUntilMs: number | null;
}>;

type DeadlineRead = Readonly<{
  value: number | null;
  usedLegacyFallback: boolean;
}>;

function readCompatibleDeadline(row: DeadlineRecord): DeadlineRead {
  if (row.cancellationDeadlineMs !== null) {
    return {
      value: row.cancellationDeadlineMs,
      usedLegacyFallback: false
    };
  }

  return {
    value: row.cancelUntilMs,
    usedLegacyFallback: true
  };
}
```

Fallbacks are useful during rollout, but they can mask missing data. Therefore, track fallback counts, break them down by service/version, and set stop conditions. Never leave fallbacks in place indefinitely and consider the migration complete.

## 6. MIGRATE: Backfill Data in Batches

Backfilling moves legacy data to the new representation. On large tables, do not run an unbounded update during peak hours by default.

### 6.1. Backfills must be idempotent

An idempotent operation can be re-run without altering already-correct results. Here, copy the old value to the new column only when the new column lacks a value:

```sql
UPDATE orders
SET cancellation_deadline_ms = cancel_until_ms
WHERE cancellation_deadline_ms IS NULL
  AND cancel_until_ms IS NOT NULL;
```

This query can be re-run without overwriting new values. However, if the old field allows `NULL`, verify whether `NULL` means "no deadline" or "not yet backfilled." You may need a migration status marker or another predicate to distinguish them.

### 6.2. Batch backfilling in PostgreSQL

Example using a CTE and `FOR UPDATE SKIP LOCKED` so multiple workers do not process the same rows in a batch:

```sql
WITH batch AS (
  SELECT id
  FROM orders
  WHERE cancellation_deadline_ms IS NULL
    AND cancel_until_ms IS NOT NULL
  ORDER BY id
  LIMIT 500
  FOR UPDATE SKIP LOCKED
)
UPDATE orders AS target
SET cancellation_deadline_ms = target.cancel_until_ms
FROM batch
WHERE target.id = batch.id;
```

The job repeats the query until no rows remain. This is a PostgreSQL example; verify syntax and transaction behavior for your actual engine version and workload.

### 6.3. Choosing batch size

Batches that are too large can:

- Hold locks for too long.
- Generate excessive WAL.
- Increase replication lag.
- Cause I/O spikes.
- Impact application transaction latency.

Batches that are too small prolong migration and increase overhead. Start conservatively, measure latency/replication lag/lock waits, and tune accordingly. Pause or throttle the job when production load rises.

### 6.4. Track progress and checkpoints

A backfill job should record:

- Rows processed.
- Rows remaining matching the predicate.
- Errored or retried rows.
- Last processed key/checkpoint if using keyset pagination.
- Duration per batch.
- Processing throughput and replication lag.
- Job version and migration run ID.

Do not rely solely on "job exit code 0." Run verification queries on the data after the job finishes.

### 6.5. Do not backfill by guesswork

If the old deadline stores epoch milliseconds, copying it verbatim to a same-unit column is unambiguous. If converting to a timezone-aware timestamp, determine:

- Are old values in seconds or milliseconds?
- Is the epoch UTC or a converted local time?
- Is precision lost?
- What semantics do `NULL` and sentinel values have?
- Are there out-of-range values or corrupt data?

Wrong unit conversions can produce dates in the distant future or past. Write conversion tests with realistic timestamps before running across the full table.

## 7. VERIFY: Validate Parity and Completeness

After backfilling, verify the data with independent queries.

### 7.1. Count unmigrated rows

```sql
SELECT COUNT(*) AS rows_missing_new_deadline
FROM orders
WHERE cancel_until_ms IS NOT NULL
  AND cancellation_deadline_ms IS NULL;
```

Expected result is 0 once backfill finishes and all compatible writers are deployed.

### 7.2. Check whether the two columns differ

```sql
SELECT COUNT(*) AS mismatched_deadlines
FROM orders
WHERE cancellation_deadline_ms
      IS DISTINCT FROM cancel_until_ms;
```

PostgreSQL's `IS DISTINCT FROM` handles `NULL` comparisons properly, which is useful for parity checks. In other databases, use the verified equivalent syntax.

### 7.3. Check distributions and sample data

```sql
SELECT
  COUNT(*) AS total_orders,
  COUNT(cancel_until_ms) AS legacy_non_null,
  COUNT(cancellation_deadline_ms) AS new_non_null,
  MIN(cancellation_deadline_ms) AS earliest_deadline,
  MAX(cancellation_deadline_ms) AS latest_deadline
FROM orders;
```

Beyond aggregates, sample rows across timeframes, statuses, and tenants. Aggregates may show matching counts while hiding group-level discrepancies.

### 7.4. Cross-check at the application layer

You can run shadow reads: read both fields, return the result from the current source of truth, and compare old vs. new in logs/metrics. Do not let shadow paths cause side effects or alter responses.

Example:

```ts
type DeadlineComparison = Readonly<{
  legacy: number | null;
  candidate: number | null;
  matches: boolean;
}>;

function compareDeadlineValues(
  legacy: number | null,
  candidate: number | null
): DeadlineComparison {
  return {
    legacy,
    candidate,
    matches: legacy === candidate
  };
}
```

In production, avoid logging personal data or sensitive payloads. Log only appropriate internal IDs, mismatch categories, and controlled trace correlation.

### 7.5. Verification criteria must be defined upfront

Example acceptance criteria:

- Missing rows requiring migration = 0.
- Mismatches between columns = 0 within defined scope.
- All production writers running compatibility versions.
- Zero shadow comparison mismatches over a representative observation window.
- No queries/reports depending on the new field remain un-updated.
- Replication lag and latency remain within acceptable thresholds.
- Tested rollback plan exists.

Do not choose "wait a few minutes" if a consumer runs daily or mobile clients can stay offline for weeks. The observation window must match consumer lifecycles.

## 8. SWITCH: Move Readers and Callers to the New Contract

Switch read sources only after new data is complete and old writers can no longer write solely to the old column.

### 8.1. Switch the domain mapper before changing all callers

Create a compatible mapper:

```ts
type LegacyOrderRow = Readonly<{
  id: string;
  status: "PENDING" | "PAID" | "CANCELLED";
  cancel_until_ms: number | null;
}>;

type NewOrderRow = Readonly<{
  id: string;
  status: "PENDING" | "PAID" | "CANCELLED";
  cancellation_deadline_ms: number | null;
}>;

type Order = Readonly<{
  id: string;
  status: "PENDING" | "PAID" | "CANCELLED";
  cancellationDeadlineMs: number | null;
}>;

function mapNewOrderRow(row: NewOrderRow): Order {
  return {
    id: row.id,
    status: row.status,
    cancellationDeadlineMs: row.cancellation_deadline_ms
  };
}
```

The mapper acts as a boundary between persistence schema and domain model. Domain callers do not need to know SQL column names.

### 8.2. Switch readers by group

Instead of flipping everything at once:

1. Switch one query path or a canary worker to the new field.
2. Monitor results, fallbacks, and error rates.
3. Switch the API read path.
4. Switch verified reporting/ETLs.
5. Switch remaining callers by owner and release schedule.
6. After each step, verify parity and business metrics.

If using feature flags, flags should control **read source** or a clear rollout group. Never let one flag simultaneously alter schema, policy, and response contract such that causes cannot be isolated.

### 8.3. API contracts may require a separate compatibility phase

A new database column does not force an immediate API change. API v1 can keep returning:

```json
{
  "id": "O-1",
  "cancelUntilMs": 2000000
}
```

API v2 or an expanded response can add:

```json
{
  "id": "O-1",
  "cancelUntilMs": 2000000,
  "cancellationDeadline": 2000000
}
```

During transition, the server can map both fields from a single domain value. Avoid maintaining two separate values in memory without a single source of truth.

If a request supplies both old and new fields, clearly define:
- Which field takes precedence?
- If the two values differ, reject or pick by version?
- Is deprecation usage logged?
- When will the old field stop being accepted?

Never silently pick one value on conflict.

### 8.4. Caller migration can take longer than server migration

Web frontends deploy quickly, while mobile apps may be offline. Partner integrations have separate release schedules. Event consumers may run old versions until restarted.

Identify:
- Which consumers have support deadlines.
- Which consumers need API versioning.
- Which consumers need compatibility adapters.
- Which consumers must send version/schema IDs.
- Who confirms migration completion.
- Which metrics prove zero traffic remains on the old contract.

Do not delete an old response field merely because the server codebase no longer references it.

## 9. New Behavior Must Roll Out in Its Own Sequence

A data migration may accompany a desire to change behavior. For instance, the team wants to change policy from "cancel before deadline" to "cancel until end of day in the customer's timezone." That is no longer a field rename.

### 9.1. Separate behavior change from data migration

A common safe order:

1. Lock old behavior with tests.
2. Complete data/schema compatibility without changing outcomes.
3. Switch readers/callers to the new model.
4. Confirm the new behavior has specifications and an owner.
5. Deploy the new behavior separately with boundary tests.
6. Roll out behind a flag/canary if high risk.
7. Monitor metrics and errors.
8. Remove behavioral fallback only when rollback is no longer needed.

If forced to change representation and behavior at once, build a clear mapping between old/new versions and test every boundary. Do not use a new field name to sneak in a change in meaning.

### 9.2. Feature flags do not replace data compatibility

Flags can toggle read paths or policy decisions, but they cannot restore deleted data or teach old binaries to read a new schema. Before enabling a flag, ensure:
- Both code paths have valid data.
- Reader/writer compatibility is preserved.
- The flag has an owner, default, and removal date.
- Rollback has been tested.
- Metrics indicate which path requests take.

### 9.3. Canary and progressive rollouts

You can shift a small percentage of traffic or one tenant group first. Monitor:
- Error rates.
- Fallback rates.
- Mismatches between old/new paths.
- Business outcomes such as successful cancellation rates.
- Latency and database load.
- Error rate by app version/consumer.

Do not look only at system-wide aggregates, as a single tenant or legacy consumer can fail in isolation.

## 10. Shifting Behavior and Callers with Branch by Abstraction

When replacing a large implementation, you do not need a long-lived Git branch. **Branch by Abstraction** introduces a stable interface or seam, then swaps the implementation behind it incrementally.

### 10.1. Before: callers invoke the old implementation directly

```ts
class OrderService {
  async canCancel(orderId: string, nowMs: number): Promise<boolean> {
    const row = await this.db.findOrder(orderId);
    if (!row) return false;

    return row.status === "PENDING"
      && nowMs < row.cancel_until_ms;
  }
}
```

If the API, worker, and CLI all hold similar logic, each caller can drift into a variant.

### 10.2. Add an abstraction while preserving the contract

```ts
interface CancellationEligibility {
  canCancel(order: Order, nowMs: number): boolean;
}

class LegacyCancellationEligibility implements CancellationEligibility {
  canCancel(order: Order, nowMs: number): boolean {
    return order.status === "PENDING"
      && order.cancellationDeadlineMs !== null
      && nowMs < order.cancellationDeadlineMs;
  }
}
```

Callers depend on the interface. Initially, an adapter can wrap the old implementation so behavior stays unchanged.

### 10.3. Swap the new implementation behind the abstraction

```ts
class PolicyCancellationEligibility implements CancellationEligibility {
  constructor(private readonly policy: CancellationPolicy) {}

  canCancel(order: Order, nowMs: number): boolean {
    return this.policy.evaluate(order, nowMs).allowed;
  }
}
```

After testing and rollout, the composition root wires the new implementation. Callers do not have to change at the exact same time as the implementation.

### 10.4. When is Branch by Abstraction useful?

- Many callers depend on one legacy implementation.
- A service or repository needs gradual migration.
- Not all consumers can deploy simultaneously.
- You want to compare old vs. new behavior.
- Compatibility must hold during migration.

Do not create an interface just to wrap one method if there are no variants, boundaries, or real migration plans. Abstractions should express stable contracts, not mirror every implementation detail.

## 11. Event and Message Schemas Also Need Expand-and-Contract

Databases are not the only place holding versioned data. Message brokers may hold old messages in queues or replay historical events.

### 11.1. Consumer-first or producer-first?

If a producer emits a new field that old consumers do not understand, messages can be rejected or misprocessed. A common sequence:

1. Expand consumers to accept both old and new schemas.
2. Deploy compatible consumers.
3. Update producers to emit the new field (optionally keeping the old field).
4. Wait for old queues to drain or ensure consumers handle both versions.
5. Measure message counts by schema version.
6. Stop emitting the old field when no messages/consumers rely on it.
7. Remove compatibility code after retention/replay windows pass.

Exact ordering depends on schema registry, broker, and system guarantees. In some protocols, old consumers ignore unknown fields; in others, it is a breaking change. Verify actual compatibility rules.

### 11.2. Version events explicitly

```ts
type OrderCancelledV1 = Readonly<{
  type: "OrderCancelled";
  version: 1;
  orderId: string;
  cancelledAtMs: number;
}>;

type OrderCancelledV2 = Readonly<{
  type: "OrderCancelled";
  version: 2;
  orderId: string;
  cancelledAt: string;
  reason: "CUSTOMER_REQUEST" | "EXPIRED";
}>;
```

Consumers can parse by version and map into a unified internal command/event. Avoid scattering `if (version === 1)` across domain logic.

### 11.3. Idempotency and replay

Migration consumers may receive duplicate messages from retries or replays. Processing must be idempotent or use appropriate deduplication keys. If the same event is interpreted differently after new code deploys, consider:
- Does the event carry a snapshot sufficient to preserve historical semantics?
- Should new consumers process old events under the new policy?
- Do you need an upcaster converting old schemas to the new internal schema?
- Can events be replayed safely?
- Will already-executed side effects be duplicated?

**Schema compatibility does not automatically guarantee behavioral compatibility.**

## 12. ROLLBACK: Returning to the Old Version Without Data Loss

Rollback must be designed before deployment. An older build may not read a new schema or understand new data.

### 12.1. Rollback by phase

| Phase | Can roll back code? | Conditions |
| --- | --- | --- |
| After expand | Usually yes | New column is not required by old code; old column intact |
| After compatibility writer | Yes | Writers still keep old field in sync |
| After backfill | Usually yes | Old column intact and data not deleted |
| After reader switch | Yes if compatibility remains | Old code still reads full old field |
| After stopping dual-write | Harder | Must reverse-backfill or keep compatible writers |
| After dropping old column | Cannot simply roll back | Requires restore/reverse migration; later data may be lost |

Rollback does not always mean running a reverse migration. For data migrations, a **forward fix** may be safer if data has already been written under the new schema.

### 12.2. Do not drop the old field too early

Keep the old field until:
- No old binaries can still run.
- No external readers/writers remain.
- Backfill and parity are confirmed.
- Consumer/API deprecation windows have ended.
- Snapshots/backups and restore paths have been tested.
- The team accepts that direct rollback to old binaries is no longer possible.

### 12.3. Flag rollback has limits

Turning off a feature flag routes traffic back to the old path, but if the old path is no longer written or the schema was dropped, the flag cannot save you. Flags must be tested both on and off at **every migration phase**.

## 13. CONTRACT: Remove Old Compatibility Paths

Contract is the phase most often delayed too long or done too early. Keeping compatibility indefinitely creates complex code; removing it before all consumers migrate causes downtime.

### 13.1. Preconditions before removal

- All repositories and consumer catalogs searched and verified.
- No writers remain that update only the old field.
- No legitimate readers/API clients require the old field.
- Usage metrics for the old contract equal zero over a representative window.
- Scheduled jobs, retry queues, and replay windows have elapsed.
- Data parity and backup/restore are verified.
- Consumer owners have confirmed migration.
- Post-drop rollback strategy is agreed upon.

### 13.2. Stop writing old before dropping old

Example sequence:

1. Switch all readers to the new field.
2. Switch all writers to the new field.
3. Stop old dual-writes once no old binaries/consumers remain.
4. Observe for a defined period.
5. Drop the old field in a dedicated migration.
6. Remove old mappers, DTO fields, and compatibility tests.
7. Update documentation/API schemas.

Never drop the old field in the first deployment that introduces the new field.

### 13.3. Clean up compatibility code

Once the old contract has no consumers, delete:
- Legacy read fallbacks.
- Dual-write logic.
- Old API aliases.
- Event upcasters serving only expired retention schemas.
- Feature flags and old code branches.
- Temporary deprecation metrics.

Document the decision and removal timing in the PR. Compatibility layers must not turn into permanent, unowned branches.

## 14. Testing Multi-Version Migrations

Testing a single version is insufficient for rolling-deployment migrations.

### 14.1. Compatibility matrix

| Writer | Reader | Expectation |
| --- | --- | --- |
| Old | Old | Old behavior works |
| Compatibility | Old | Old field always stays updated |
| Compatibility | New | New field valid after backfill |
| New | Compatibility | New adapter still supports old consumers |
| New | New | Final contract works |
| Old | New | Safe only if new reader has fallback or old writers have drained |

Adjust this matrix to your actual architecture. Do not assume every version pair must be compatible; explicitly identify which pairs can coexist during rollout.

### 14.2. SQL migration tests

Verify:
- Rows with old values copy correctly.
- `NULL` rows preserve semantics.
- Running backfill twice produces the same result.
- Backfill does not overwrite new values.
- Rows created during migration are updated by compatibility writers.
- Batch retries after rollback do not corrupt data.
- Unique/index/constraints are not violated.
- Migration runs cleanly on representative schema/data snapshots.

### 14.3. API compatibility tests

- Old responses still include the old field during deprecation.
- New responses include the new field with matching value.
- Old requests parse properly.
- New requests parse properly.
- When both fields appear with different values, the system follows the published contract.
- Error codes and statuses do not change unintentionally.

### 14.4. Tests ensuring behavior is not accidentally altered

Use contract tests and boundary cases. For the cancellation example:
- One millisecond before deadline.
- Exactly at deadline.
- One millisecond after deadline.
- `NULL` deadline.
- Non-pending orders.
- Bad clocks or out-of-range timestamps.
- API and worker calling the same policy.

### 14.5. Rollback and recovery tests

Simulate:
- Backfill interrupted mid-run.
- A batch retried.
- New version deployment failing.
- Old worker restarting from queue.
- Replication lag exceeding threshold.
- Feature flag turned off.
- A consumer sending the old field after switch starts.

Recovery tests reveal whether the migration can safely resume or return to a safe state.

## 15. Observing Migration in Production

### 15.1. Metrics to monitor

| Metric | Question |
| --- | --- |
| Rows pending backfill | How much data remains unmigrated? |
| Rows mismatched | Do the two representations diverge? |
| Legacy fallback count | Are new readers still falling back to the old field? |
| Legacy API usage | Which consumers still call the old contract? |
| Old writer heartbeat/version | Are old binaries still running? |
| Backfill throughput | At what rate is the job progressing? |
| Replication lag | Is backfill impacting replicas? |
| DB lock/latency | Is migration affecting production queries? |
| Error rate by version | Which version is failing? |
| Business outcome | Did cancellation/error rates shift abnormally? |

### 15.2. Alerts and stop conditions

Set stop thresholds before rollout:
- Mismatches exceed 0 or an owner-approved threshold.
- Error rate rises noticeably in canary.
- Replication lag or lock waits exceed operational limits.
- Fallbacks rise after having been expected at 0.
- Business metrics shift unexpectedly.
- An unowned legacy consumer with no migration plan is found.

When stopped, pause backfill or rollout per runbook. Never keep pushing just because the job is halfway done.

### 15.3. Logs should explain which version was used

Logs/traces should include version, migration stage, path selection, and correlation ID. Avoid logging full payloads or personal data. For sensitive data, record status/mismatch codes rather than raw values.

## 16. Common Pitfalls in Phased Migrations

### 16.1. Direct rename/drop

Renaming a column and deploying new code in one shot breaks running old binaries. Use expand-and-contract when version overlap exists.

### 16.2. Switching readers before backfill finishes

New readers see `NULL` or stale data, leading to wrong decisions. Verify completeness/parity before switching.

### 16.3. Backfilling before controlling old writers

The job copies data, then old binaries keep updating only the old field, leaving the new field stale. Drain old writers or maintain a controlled compatibility strategy.

### 16.4. Non-atomic dual-writes

Writing to the old database succeeds while the new database fails, or vice versa. Within one DB, use transactions; across services/brokers, use outbox, retries, idempotency, and reconciliation instead of assuming distributed transactions.

### 16.5. Backfill overwriting newer data

A slow job copies an old snapshot over a newly updated value. Use conditional predicates, versions/checkpoints, or proper row locking; check races between app writers and backfill.

### 16.6. Fallbacks hiding incomplete migrations

Readers falling back to the old field make the app appear healthy while the new column remains incomplete. Track metrics and enforce fallback deadlines/stop conditions.

### 16.7. Changing behavior alongside schema

When outputs change, it is hard to distinguish conversion bugs from policy bugs. Keep semantics stable during structural migrations; ship behavior changes separately when possible.

### 16.8. Updating callers only within the same repository

Mobile apps, partners, reports, and consumers in other repositories may still rely on the old contract. Inventory consumers and track usage.

### 16.9. Removing feature flags while keeping untested legacy branches

An untested compatibility branch rots over time. Either keep it with an owner and tests, or remove it once no longer needed.

### 16.10. Rolling back after data loss

If the old column was dropped or conversion was lossy, reverting to old binaries cannot recover data. Identify the point of no direct rollback before contracting.

### 16.11. Using non-resumable migration scripts

A job without checkpoints or idempotency may have to scan the entire table again, causing heavy load. Design batches to be resumable and observable.

### 16.12. Ignoring persisted messages and caches

Queues, caches, search indices, and object storage can retain old schemas longer than deployments. Define retention, replay, and invalidation strategies.

## 17. Safe Migration Workflow

```mermaid
flowchart TD
    A["Describe data, behavior, and caller changes"] --> B["Survey all readers/writers/consumers"]
    B --> C["Lock contracts with tests and invariants"]
    C --> D["Expand schema/API compatibly"]
    D --> E["Deploy compatibility writers/readers"]
    E --> F["Drain old writers or control source of truth"]
    F --> G["Idempotent batched backfill"]
    G --> H["Verify completeness, parity, performance"]
    H --> I["Switch readers and callers by group"]
    I --> J["Observe fallbacks, versions, business metrics"]
    J --> K{"Old consumers still active?"}
    K -- "Yes" --> J
    K -- "No" --> L["Contract: stop dual-write, drop old field"]
    L --> M["Remove compatibility code and update docs"]
```

### Step 1 — Describe the three changes separately

Specify what data changes, what behavior changes, and which callers migrate. If renaming representation only, confirm behavior is unchanged.

### Step 2 — Inventory readers, writers, and consumers

Search code, queries, jobs, message queues, clients, and integrations. Record owners, release cadences, and usage measurement methods.

### Step 3 — Lock contracts and invariants

Write characterization tests, boundary tests, and data invariants. Confirm null semantics, units, precision, ordering, and side effects.

### Step 4 — Expand first

Add new fields/APIs/contracts in a way that keeps old versions working. Never drop or rename directly while old consumers exist.

### Step 5 — Deploy compatibility code

New readers/writers understand the old contract; writers update both representations when needed. Define the source of truth at each stage.

### Step 6 — Drain old writers

Confirm no binaries remain that write only old data, or prove another synchronization mechanism exists. Monitor heartbeats/versions, not just deploy timestamps.

### Step 7 — Backfill and verify

Run idempotent batches, monitor progress, verify mismatches and completeness, sample data, and check performance. Pause if stop conditions trigger.

### Step 8 — Switch callers/readers incrementally

Use owned canaries or feature flags. Keep compatibility mappings and monitor fallbacks/usage. Do not alter behavior outside confirmed scope.

### Step 9 — Observe and decide contraction

Wait through lifecycles of scheduled jobs, mobile clients, partners, or message retention windows. Collect owner sign-offs and usage metrics.

### Step 10 — Contract and clean up

Stop dual-writes, drop old aliases/fields/adapters in a separate migration, delete flags, and update documentation. Verify code searches and database schemas after deployment.

## 18. Practice Exercises

### Exercise A — Renaming a column during rolling deployment

A new API server reads `new_name`, while an old worker still reads `old_name`. What deploy order is safe?

*Hint:* Expand new column; deploy compatibility writer; drain old workers; backfill/verify; switch readers; wait for old consumers, then contract.

### Exercise B — Concurrent backfill and app writes

A backfill job copies old values while the API updates new deadlines. How do you stop backfill from overwriting newer values?

*Hint:* Writers update both in a transaction; backfill updates only rows where the new field is `NULL` or uses appropriate versioning/locking; test races and parity.

### Exercise C — `NULL` with two meanings

In the old schema, `cancel_until_ms = NULL` means no deadline. In the new schema, `NULL` marks rows not yet backfilled. Can you copy directly?

*Hint:* One value cannot distinguish two meanings. You need a migration marker, separate status, or explicit mapping; do not infer from `NULL`.

### Exercise D — Behavior change right at the deadline

While renaming the field, the team wants to allow cancellation right at the deadline. Can this go in the same migration?

*Hint:* That is a behavior change. Lock old semantics, finish the representation migration, and then release the new policy with boundary tests and a separate rollout or clear versioning.

### Exercise E — Offline mobile clients

The API server removed the old field, yet some mobile clients stay offline for weeks. How do you handle this?

*Hint:* Keep the response alias or old API version through a deprecation window; measure usage by client version; announce deadlines; do not delete fields based solely on server deployment.

### Exercise F — Dual-writes across two services

A request must write to both the order database and the billing system. Can you issue two sequential writes and treat it as success if neither returns an error?

*Hint:* There is no atomicity across two systems. Consider outbox/saga, idempotency, retries, reconciliation, and partial-success states.

### Exercise G — New event schema

The producer wants to change `cancelledAtMs` to an ISO string `cancelledAt`. Old consumers are not deployed yet. What order is safe?

*Hint:* Expand consumers first to understand both schemas; then update producers to emit the new/dual field; measure consumer versions and wait for replay/retention windows before dropping the old field.

### Exercise H — Fallbacks are still hit

After switching, metrics show 8% of requests still fall back to the old column. Can you drop the old column?

*Hint:* Not yet. Identify which consumers, versions, or rows are missing; check backfill, old writers, and code paths. Assign owners and require fallback to hit 0 before contracting.

### Exercise I — Backfill stopped halfway

A job processed 60% of the table before the process was killed. What design lets it resume safely?

*Hint:* Idempotent predicates, batch checkpoints, retries, row counts, and remaining-row queries. Do not rely on simple offsets that skip rows when data changes.

### Exercise J — Rollback after stopping dual-writes

The new version writes only the new field; later, rolling back to the old binary is needed. What preparation is required?

*Hint:* Reverse-backfill or keep dual-writes during the rollback window. If the old field was dropped, rollback requires migration/restore; mark the point where simple rollback becomes impossible.

### Exercise K — Changing policy and schema at once

One PR renames columns, changes timezone semantics, and alters boundary conditions. Reviewers struggle to trace failures. How should it be split?

*Hint:* Separate representation migration, policy change, and caller migration into steps with separate contracts/tests. If forced to combine, use a test matrix and rollout controls for each dimension.

### Exercise L — Consumer lacks telemetry

A partner reads the old field without sending client versions or usage events. How do you verify it is safe to delete the field?

*Hint:* Coordinate confirmation with the partner, check appropriate gateway/access logs, or use deprecated endpoints/versions. Lack of telemetry is not proof of zero consumers.

### Migration planning worksheet

```text
Change:                      Data / Behavior / Caller
Current contract:            Input, output, errors, side effects
Target contract:             Schema, API/event, domain model
Source of truth per phase:
Readers:                     Services, jobs, clients, reports, partners
Writers:                     APIs, workers, scripts, integrations
Owners/release cadence:      Responsible teams and deploy schedules
Expand:                      New fields/APIs, compatibility plan
Compatibility version:       Read/write mapping and transactions
Drain condition:             Evidence old writers have stopped
Backfill:                    Predicate, batch size, checkpoint, retry
Verification:                Completeness, parity, sampling, performance
Switch:                      Canaries, flags, caller groups, fallback
Behavior change:             Separate or versioned
Rollback:                    Code/data rollback and point of no return
Contract condition:          Old consumers = 0 in representative window
Cleanup:                     Drop fields, aliases, adapters, flags, docs
Owner/on-call:               Decision maker for pause/rollback
```

## Key Takeaways

**Migrate data, behavior, and callers in a safe order by expanding contracts first, transitioning under control, verifying, and only then removing old paths.** Survey every reader/writer/consumer; lock behavior and invariants with tests; add new schemas/APIs while keeping old versions working; deploy compatibility writers; drain old writers; run idempotent batched backfills; verify completeness and parity; switch readers/callers in groups; observe fallbacks and business metrics; and only at the end contract old fields, APIs, or events. Keep behavior changes separate from representation migrations whenever possible. Design rollbacks, retries, idempotency, and stop conditions before touching production. A good outcome is that **old and new versions can coexist during transition, no data is lost or corrupted, and old contracts are removed only with evidence that all consumers have moved off**.
