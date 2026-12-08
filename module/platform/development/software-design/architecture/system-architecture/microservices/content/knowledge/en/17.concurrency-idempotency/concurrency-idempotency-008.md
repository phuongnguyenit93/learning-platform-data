# Distributed Locks, Leases, and the Role of Fencing Tokens

## 1. Context: Does a Lock Truly Stop Two Workers from Writing Data?

A microservices system typically runs multiple replicas concurrently polling jobs, managing a shard, or rebuilding shared data. An in-JVM mutex only synchronizes threads within that single process; it does not control other Pods. Consequently, teams often place a lock in Redis, a database, or a coordination system so only one worker acquires the right to handle a resource.

Example:

~~~text
                  Scheduler / Queue
                         |
         +---------------+---------------+
         |               |               |
      Worker A        Worker B        Worker C
         |               |               |
         +---------------+---------------+
                         |
                   Shared Storage
~~~

The difficulty arises when an old process **loses its right yet keeps running**:

1. Worker A acquires the lock for `report-42` and begins generating the report.
2. A pauses for a long time due to GC, VM suspension, CPU starvation, or slow networking.
3. The lock expires, so the coordinator grants ownership to B.
4. B writes the newer version of the report.
5. A resumes and writes its stale report, potentially overwriting B's result.

The coordinator did not necessarily grant two valid locks at the same time; the bug is that **a write from an expired holder was still accepted by the data store**.

To design properly, distinguish:

- **Distributed lock:** who the coordinator currently considers the owner.
- **Lease:** how long that authority lasts and how it is renewed.
- **Owner token:** identifies the exact holder during renewals or releases.
- **Fencing token:** generation number of ownership, allowing the sink to detect commands from stale holders.
- **Idempotency/version/invariant:** complementary mechanisms protecting data and business effects.

The goal of this lesson is knowing **when a distributed lock is needed, what a lock does not guarantee, and where protection must live** rather than dropping in a `SET NX` snippet and assuming the system is safe.

## 2. Concept Glossary

| Concept | Meaning | Example |
|---|---|---|
| Local mutex | Lock within a single process | `synchronized` or `ReentrantLock` in Java |
| Distributed lock | Mechanism coordinating authority across processes | Electing one leader to process a shard |
| Lease | Temporary time-bounded or session-bound right | 15-second lease, renewed periodically |
| Owner/session ID | Unique identifier of one ownership hold | Holder's UUID |
| Fencing token / epoch | Monotonically increasing generation issued on new grants | 105, 106, 107 |
| Stale worker | Worker that lost authority yet still sends commands | A waking up after a GC pause |
| Lock coordinator | Authority deciding lock grants | PostgreSQL, etcd, ZooKeeper, or lock service |
| Sink / protected resource | Final destination accepting mutations | Database, object store, write service |
| CAS/version guard | Conditional write based on state/version | `UPDATE WHERE version = 8` |
| Idempotency key | Identifies a logical operation so retries don't repeat effects | `paymentAttemptId` |
| Cancellation | Signal asking a worker to stop work | Context canceled |
| Linearizability | Operations share one consistent observable order per contract | Atomic acquire via compare-and-set |

**An owner UUID is not a fencing token.** A UUID shows who owns the lock, not which holder is newer. Fencing tokens carry increasing order, yet even a token is useless if the target resource never enforces it.

## 3. When Should Distributed Locks Be Used?

Situations that benefit:

- Picking one worker to run a periodic job per tenant.
- Electing a leader to coordinate a shard or a multi-step batch.
- Preventing multiple processes from concurrently running a migration or rebuilding the same index.
- Limiting how many coordinators simultaneously own a device or external integration.
- Orchestrating handoff of responsibility from a failed worker to a new worker.
- Avoiding duplicate expensive computations even if running twice does not corrupt data.

However, distributed systems do not require distributed locks for every problem. Many cases fit mechanisms already built into the data source:

| Requirement | Simpler Alternative |
|---|---|
| Never create two Orders for one business key | `UNIQUE` constraint / idempotency key |
| Update one row safely | Local transaction, atomic `UPDATE`, optimistic version |
| Never oversell stock | Reservations and invariants at the Inventory owner |
| Prevent duplicate event processing | Inbox/ledger and business identity |
| Run independent jobs from a queue | Consumer group + idempotent handler |
| Increment points or balances | Append-only ledger + atomic invariant |
| Update a document by version | Compare-and-swap / `If-Match` |
| Single cron execution across a cluster | Job controller with election/lease, plus protected side effects |

For example, Inventory can run `UPDATE ... WHERE quantity >= requested` instead of acquiring a Redis lock per SKU. Distributed locks add network hops and new failure modes; database invariants still require protection.

## 4. Safety and Liveness: Fundamental Trade-Offs

**Safety:** forbidden outcomes never happen, such as a stale writer overwriting newer state or two leaders committing conflicting operations.

**Liveness:** the system keeps making progress after a worker dies, a coordinator recovers, or a lease expires.

A lock that never expires can hold authority forever if the owner dies, stalling progress. Leases enable reassigning ownership, improving liveness. Yet lease expiration **does not kill the old process**, creating new safety requirements.

~~~text
Permanent lock:
  + lower risk of losing ownership while owner is slow
  - risk of permanent deadlock if holder crashes

TTL-based lease:
  + holder dies -> ownership can transfer
  - holder pauses -> wakes up after losing authority
  => requires protecting effects at the write sink
~~~

No TTL can simultaneously guarantee no slow worker ever loses ownership and failovers happen instantaneously. Correctness must never rely on assuming "GC pauses are definitely under 5 seconds".

## 5. Stale Worker Timeline

Suppose ownership of `report-42` has a 10-second TTL:

~~~text
t=0   A acquires successfully, lease epoch=41
t=2   A begins computing
t=3   A hits a 15-second GC pause
t=10  A's lease expires at the coordinator
t=11  B acquires newly, epoch=42
t=13  B writes new result
t=18  A wakes up, still holding LeaseGrant(epoch=41)
t=19  A sends WRITE with stale result
~~~

If Storage accepts an unconditional `PUT`, B's result gets overwritten. This does not mean the coordinator mishandled the lease; it shows **authority was not enforced at the sink**.

Pauses come from more than GC: suspended processes, CPU-throttled containers, network partitions, queuing delays, blocking I/O, client retries after timeouts, delayed TCP packets, or jobs running overtime.

**Checking the lease before writing is not enough:** a worker can check cleanly at `t=2` and pause until `t=18`. That is a race between check time and use time (TOCTOU). High safety requires checking at the commit point under a reliably ordered protocol.

## 6. Leases: Temporary Ownership

Leases usually follow a lifecycle:

~~~text
NOT_OWNED
   |
   | acquire success
   v
OWNED (ownerId + epoch + expiry)
   |         |
   |         +---- renew success -> stay OWNED
   |
   +---- release ----------> NOT_OWNED
   |
   +---- expiry ----------- > NOT_OWNED
   |
   +---- renew uncertain --> UNKNOWN -> conservative action
~~~

A worker can lose ownership without being notified immediately. Thus client-side "I acquired it" was only true at grant time; it is not permanent privilege.

### 6.1. Acquire

- Use a stable resource key: `tenant:42:report:daily` or `shard:7`.
- Acquire must be atomic; never do separate `SELECT` then `INSERT`.
- Never let two processes both obtain valid ownership under the committed failure model.
- Return a fresh owner/session ID on every grant.
- If using fencing, return a **monotonically increasing** epoch bound to the successful acquire.
- Enforce wait timeouts, retry/backoff, and contention observability.

### 6.2. Renew

- Only the holder with the **exact owner ID and current epoch** may renew.
- An expired holder must never extend its old lease after another party may have acquired.
- When renew times out, the outcome can be `UNKNOWN`: the coordinator may have renewed while the response was lost, or failed to renew.
- Workers should stop initiating new side effects without proof of valid ownership.
- Renewal intervals must be sized from network, GC, coordinator latency, and TTL data.

### 6.3. Release

- Release must match owner/session and epoch; never delete locks purely by key name.
- If A expires and B takes ownership, A's release must never delete B's lock.
- Release is best-effort; process crashes must still recover via expiry/session cleanup.
- Never assume release failure means you still own the lock.

## 7. How Do Owner Tokens Differ from Fencing Tokens?

### 7.1. Random Owner Tokens

Example Redis key:

~~~text
key   = lock:report:42
value = 4f6a-...-9d8b (random UUID)
TTL   = 15000 ms
~~~

The owner value lets a release script verify:

~~~text
If Redis value is still A's UUID:
    A may delete the key
If value is now B's UUID:
    A must not delete the key
~~~

However, UUIDs do not represent newer/older generations. You cannot ask a storage service "Between UUID `4f6a` and UUID `81bc`, which one has newer write authority?" and get an ordered answer.

### 7.2. Monotonically Increasing Fencing Tokens

The coordinator issues a generation number:

~~~text
Grant A -> token 41
Grant B -> token 42
Grant C -> token 43
~~~

Every risky command carries the token:

~~~text
A -------- PUT(token=41) --------> Storage
B -------- PUT(token=42) --------> Storage
A -------- PUT(token=41) --------> Storage (stale)
~~~

Storage must enforce **accepting only valid generations**. Once it has observed generation 42 and protects state at 42, it rejects 41. Tokens must come from a trusted source ordered within the resource's scope, never incremented locally in each worker's RAM.

### 7.3. Critical: max-token-seen Is Not the Same as Current-Owner

If Storage stores **the highest token ever seen**, token 41 gets rejected **after** Storage receives token 42. Yet if B just acquired 42 and **has not sent any write to Storage yet**, and A sends token 41 first, Storage still sees highest token 40 and accepts 41.

Thus two contracts must be distinguished:

- **Monotonic fencing by observed token:** old commands cannot overwrite state already protected by a newer generation that the sink has seen.
- **Strict current-lease authorization:** every write must prove its token matches the current active lease right at the write decision, even if the new holder has never written yet.

The second contract requires the sink to check an **authoritative current epoch** within an appropriate atomic boundary, or a handoff protocol informing the sink of the new epoch before allowing mutations. Never promise strict exclusivity if you only track max-seen tokens.

## 8. Fencing Enforcement in Databases

Example report results table:

~~~sql
CREATE TABLE report_results (
    report_id TEXT PRIMARY KEY,
    payload JSONB NOT NULL,
    last_fencing_token BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

One way to check observed tokens:

~~~sql
UPDATE report_results
SET payload = :new_payload,
    last_fencing_token = :token,
    updated_at = NOW()
WHERE report_id = :report_id
  AND :token >= last_fencing_token;
~~~

Check **affected rows**:

- 1 row: token condition met, though invariants/idempotency still apply.
- 0 rows: stale token or missing record; handle error explicitly.

### 8.1. Using > or >=?

If each epoch commits **only one final result**, `token > last_token` blocks duplicates too. If one epoch writes multiple steps, `>=` may be needed, yet it **does not prevent repeating an operation** inside the same epoch.

For instance, two stock-deduction commands with the same token 42 can still deduct twice on timeout retries. Hence:

- **Fencing** answers "which holder/session is newer?"
- **Idempotency** answers "has this operation already been applied?"
- **Version/CAS** answers "is the baseline state I read still current?"
- **Domain invariants** answer "is this state valid?"

These mechanisms complement one another.

### 8.2. The Sink Must Enforce, Not Just Accept a Header

An `X-Fencing-Token` header is useless if the handler only logs it and executes an unconditional `UPDATE`. Enforce it directly at state mutation, ideally inside a transaction constraining session/epoch.

If a batch script or admin console bypasses the check, safety guarantees break. Audit **every write path** touching the same resource.

## 9. Redis SET NX PX: Useful, Yet Not Fencing

Example lock pattern:

~~~redis
SET lock:tenant-42:daily-report <random-owner-id> NX PX 15000
~~~

- `NX` sets only if the key does not exist.
- `PX 15000` sets a 15-second TTL.
- Random owner ID ensures only the holder releases.
- Successful `SET` proves acquisition under the semantics of the active Redis instance/deployment.

### 9.1. Safe Release with Lua

~~~lua
-- KEYS[1]: lock key
-- ARGV[1]: expected owner ID
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Atomically compares and deletes inside Redis. If the lock changed owners, A cannot delete B's key.

### 9.2. Safe Renew with Lua

~~~lua
-- KEYS[1]: lock key
-- ARGV[1]: expected owner ID
-- ARGV[2]: TTL in milliseconds
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ARGV[2])
end
return 0
~~~

Renewals must be confirmed. On RPC timeout, it is uncertain whether renewal succeeded.

### 9.3. Limits to Document Explicitly

This Redis pattern:

- **Does not provide monotonically increasing fencing epochs.**
- Does not stop an old worker from writing to a database after TTL.
- Does not cover PostgreSQL transactions or external HTTP APIs.
- Carries replication/failover risks if lock state is not durably replicated before primary failover.
- Does not guarantee exclusivity across arbitrary network partitions.
- Does not replace business idempotency.

It suits cache refreshes or safely rerunnable jobs. For payments, balances, or high-impact device control, use stronger mechanisms or data-source protections.

### 9.4. Why Calling INCR Then SET NX Is Insufficient

One idea is calling Redis `INCR` to get a token and then acquiring. Yet if the token is issued **before** the lock actually succeeds, a losing worker holds a higher token than the current holder. If the counter resets on failover or restore, tokens can regress. If the sink never checks it, the number protects nothing.

For a token to serve as fencing, prove:

1. Token binds to a **successful grant**.
2. Token issuance order has appropriate consistency.
3. Tokens are never reused after crashes, restores, or resource delete/recreate.
4. Sinks enforce the token in write operations.
5. The coordinator's failure model truly meets requirements.

Never treat UUIDs, local timestamps, or in-memory counters as safe fencing tokens just because they "rarely collide".

## 10. PostgreSQL Lease Rows and Atomically Incrementing Epochs

If domain state and lock metadata live in PostgreSQL, a database transaction can be better than a separate distributed lock.

### 10.1. Lease Table

~~~sql
CREATE TABLE resource_leases (
    resource_key TEXT PRIMARY KEY,
    owner_id UUID NOT NULL,
    lease_epoch BIGINT NOT NULL CHECK (lease_epoch >= 1),
    expires_at TIMESTAMPTZ NOT NULL
);
~~~

### 10.2. Acquire via Conditional UPSERT

~~~sql
INSERT INTO resource_leases (
    resource_key, owner_id, lease_epoch, expires_at
)
VALUES (
    :resource_key,
    :owner_id,
    1,
    clock_timestamp() + INTERVAL '15 seconds'
)
ON CONFLICT (resource_key) DO UPDATE
SET owner_id = EXCLUDED.owner_id,
    lease_epoch = resource_leases.lease_epoch + 1,
    expires_at = clock_timestamp() + INTERVAL '15 seconds'
WHERE resource_leases.expires_at <= clock_timestamp()
RETURNING resource_key, owner_id, lease_epoch, expires_at;
~~~

- Row returned by `RETURNING`: acquire succeeded and received `lease_epoch`.
- No row returned: resource still holds an active lease; skip or retry.
- Thanks to unique key/row lock, grant decision and epoch increment happen transactionally at the DB.
- **Never arbitrarily delete and recreate rows**, as that resets `lease_epoch` to 1.
- Never read from a stale replica to determine ownership.
- PostgreSQL `clock_timestamp()` uses the server's wall clock: monitor clock drift/failover and TTL limits. Do not confuse it with a monotonic clock.

### 10.3. Renew Matching Owner/Epoch

~~~sql
UPDATE resource_leases
SET expires_at = clock_timestamp() + INTERVAL '15 seconds'
WHERE resource_key = :resource_key
  AND owner_id = :owner_id
  AND lease_epoch = :lease_epoch
  AND expires_at > clock_timestamp()
RETURNING lease_epoch, expires_at;
~~~

Zero rows returned means the caller could not prove it still holds authority. Never renew by `resource_key` alone.

### 10.4. Release Matching Owner/Epoch

~~~sql
UPDATE resource_leases
SET expires_at = clock_timestamp()
WHERE resource_key = :resource_key
  AND owner_id = :owner_id
  AND lease_epoch = :lease_epoch;
~~~

A's release cannot alter B's lease once epoch/owner changed.

### 10.5. When the Database Fails Over

This depends on PostgreSQL durability and topology. If failover loses a committed acquire transaction that had not replicated synchronously per configuration, authority ordering may fail your contract. Verify sync replication, backup/restore, failover, and in-flight request handling in real infrastructure.

## 11. Verifying Authority Inside the Write Transaction

If `resource_leases` and business state share the same database, a very short transaction can hold a row lock on the lease to verify **current owner**, then commit the effect.

~~~sql
BEGIN;

SELECT lease_epoch
FROM resource_leases
WHERE resource_key = :resource_key
  AND owner_id = :owner_id
  AND lease_epoch = :lease_epoch
  AND expires_at > clock_timestamp()
FOR UPDATE;

-- Application must verify SELECT returned exactly one row.
-- Otherwise: ROLLBACK and reject STALE/LEASE_LOST.

UPDATE report_results
SET payload = :payload,
    last_fencing_token = :lease_epoch,
    updated_at = NOW()
WHERE report_id = :resource_key
  AND last_fencing_token <= :lease_epoch;

-- Check affected rows, business constraints, and versions.
COMMIT;
~~~

Important points:

- Acquire/renew/release on the same lease row must respect the row lock. Ownership cannot silently change between check and update when all parties follow the same protocol.
- Never compute a 10-minute report or call external HTTP APIs while holding `SELECT FOR UPDATE`.
- Commit writes in a short transaction after computation finishes.
- If a transaction runs too long, it can cross wall-clock expiry; bound transaction duration and business conditions. Row locks serialize ownership transfers; they do not promise side effects finish before an absolute wall-clock instant.
- If the target store is another database or cloud API, a transaction in the coordinator DB **is not atomic with that external side effect**.

When all state shares one DB, `SELECT FOR UPDATE` or optimistic versioning directly on business rows is often simpler than maintaining a separate `resource_leases` table.

## 12. Sinks in Other Systems: Issuing Epochs Is Not Enough

Suppose etcd issues epochs while workers write to Object Storage or another service:

~~~text
Lease Authority                   Worker                   Storage
     |                               |                         |
     +--- epoch 100 ---------------->|                         |
     |                               +--- write token 100 ---->|
     |                               |                         |
     +--- epoch 101 --> Worker B     |                         |
     |                               |      B write token 101 ->|
     |                               |                         |
     |                 Worker A ------+--- write token 100 ---->|
     |                                           reject stale   |
~~~

Mandatory questions:

1. With what logic does Storage validate the token?
2. Does Storage update the token and data **atomically**?
3. Is there an authoritative current epoch or only max-token-seen?
4. Can a stale request arrive **after a new acquire yet before a new write**?
5. If Storage has multiple replicas, how do replicas agree on the epoch?
6. Is there any direct write path bypassing the token?
7. Is the token bound to resource identity and service authorization?
8. Can operations repeat within the same epoch, and where is the idempotency key?

If the sink remembers only max-seen epoch, acknowledge the gap window noted earlier. If strictness is required, use current-epoch checks/ordered handoff protocols coordinated with the sink, or serialize writes at the owner service.

### 12.1. Passing Tokens via API Headers

~~~http
PUT /internal/reports/report-42
X-Lease-Resource: report-42
X-Fencing-Epoch: 1024
Idempotency-Key: report-run-2026-11-12
Authorization: Bearer <service-token>
Content-Type: application/json

{ "version": 19, "result": "ready" }
~~~

`X-Lease-Resource` and `X-Fencing-Epoch` are **custom-defined header** examples. The receiving service must authenticate the caller, verify the epoch belongs to the right resource, and enforce business idempotency. Headers sent by untrusted external clients must never be treated as permission to write.

## 13. etcd and ZooKeeper: Coordination Sources

### 13.1. etcd

etcd provides key-value storage, transactions/compare operations, and revisions with consistency semantics suited for many coordination tasks. Designs must distinguish:

- **Lease ID:** identifier of etcd's TTL/session mechanism.
- **Revision:** change sequence number in the store per etcd semantics.
- **Fencing epoch:** value derived from a successful acquisition, carried to the sink.

Do not blindly use lease ID as a monotonically increasing token. If deriving `revision` from an acquire transaction, ensure the token binds precisely to **the actual grant**, not an unrelated operation.

Conceptual pseudocode:

~~~text
grant lease
txn:
  IF lock-key currently absent:
       PUT lock-key = ownerID attached to lease
       receive successful revision / epoch under contract
  ELSE:
       fail acquire

worker uses epoch in protected writes
~~~

Real code depends on the library/version and how revisions are obtained. Verify read/txn consistency, session expiration handling, and failover behavior.

### 13.2. ZooKeeper

ZooKeeper supports ephemeral sequential nodes often used for election/lock recipes. Sequences under a parent node represent generation order; ephemeral nodes vanish when sessions expire.

- Handle session expiration: stale workers may still be running.
- Never treat watch notifications as proof that a worker's local timer stopped.
- Never delete and recreate the namespace in a way that breaks monotonicity if sinks retain older epochs.
- Use mature recipes/libraries handling lost watches, connection states, and herd effects.
- Carry the sequence/epoch to the site executing the effect and enforce it there.

A mature coordination system grants authority more reliably, yet still cannot protect another database if that database ignores tokens.

## 14. Clocks, TTLs, and Renewals

### 14.1. Who Measures Time?

Every machine's wall clock can drift. A worker should never self-declare a lease still valid merely because its local clock is earlier than a saved timestamp. The coordinator/authority must decide whether ownership remains valid.

Within one process, `System.nanoTime()` suits measuring elapsed intervals, yet never replaces coordinator lease state.

### 14.2. Sizing TTL and Renewal Intervals

Illustrative example:

~~~text
TTL:              15 seconds
Renew interval:    5 seconds
Work unit:         split into small checkpointed chunks
Network p99:       a few hundred milliseconds
~~~

Do not copy this example as production defaults. Measure:

- GC pauses and CPU starvation p99/p99.9.
- Coordinator latency, failovers, and unavailability windows.
- Network jitter and packet loss.
- Time to detect lost leases and halt workers.
- Failover delay cost if TTL is long.
- Renewal load across thousands of leases.
- Lock hold duration and business operation latency.

**Longer TTLs reduce false expirations yet slow recovery; shorter TTLs improve liveness yet are sensitive to pauses.** Regardless of TTL, sink-side safety remains essential.

### 14.3. Renewal Returns Timeout/UNKNOWN

If a worker sends a renewal and gets no response, it cannot tell whether the coordinator renewed. Conservative policy:

1. Do not start any new side effects.
2. Attempt bounded ownership verification via a reliable API.
3. If unconfirmed, treat the lease as lost client-side.
4. Stop new work/cooperatively cancel ongoing work.
5. Let the sink enforce authority at commit time.
6. Let recovery hand the job off via checkpoints and idempotency.

## 15. Java: LeaseGrant and ProtectedSink Models

Interfaces separating authority grants from write sinks:

~~~java
import java.time.Duration;
import java.util.UUID;

public record LeaseGrant(
    String resourceKey,
    UUID ownerId,
    long fencingEpoch
) {}

public interface LeaseCoordinator {
    LeaseGrant tryAcquire(String key, Duration ttl);
    boolean renew(LeaseGrant grant, Duration ttl);
    boolean release(LeaseGrant grant);
}

public interface ProtectedSink {
    boolean writeIfAuthorized(
        String resourceKey,
        long epoch,
        String operationId,
        byte[] result
    );
}
~~~

Example worker:

~~~java
public final class ReportWorker {
    private final LeaseCoordinator coordinator;
    private final ProtectedSink sink;

    public ReportWorker(
            LeaseCoordinator coordinator, ProtectedSink sink) {
        this.coordinator = coordinator;
        this.sink = sink;
    }

    public void run(String reportId, String jobRunId) {
        LeaseGrant lease = coordinator.tryAcquire(
            reportId, Duration.ofSeconds(15)
        );
        if (lease == null) {
            return;
        }

        try {
            byte[] result = computeReport(reportId);

            boolean accepted = sink.writeIfAuthorized(
                reportId,
                lease.fencingEpoch(),
                jobRunId,
                result
            );
            if (!accepted) {
                throw new IllegalStateException(
                    "Lease lost or write conflict"
                );
            }
        } finally {
            coordinator.release(lease);
        }
    }

    private byte[] computeReport(String reportId) {
        return new byte[0]; // Placeholder.
    }
}
~~~

This example illustrates **the required contract only**:

- It omits heartbeat/renewal for long jobs.
- `computeReport` is a placeholder, not real report generation.
- `writeIfAuthorized` **must check epoch and operation ID at the sink**; unconditional writes are unsafe.
- Release must verify owner/epoch; release failure does not mean authority continues.
- If strict current-owner checking is needed, the sink must participate in an appropriate protocol rather than merely receiving epochs.
- Retrying the same `jobRunId` needs business idempotency and durable job state.

Avoid slow HTTP calls inside a DB transaction holding row locks; compute first, then commit state briefly after verifying authority.

## 16. Leader Election and Zombie Leaders

A system uses locks to elect a leader for a shard:

~~~text
Shard 7:
  Leader A (epoch 200)
       |
       | session lost
       v
  Leader B (epoch 201)
       |
       | worker A wakes up
       v
  A tries to update old checkpoint
~~~

Proper flow:

1. B receives new authority from a trusted coordinator.
2. B receives epoch 201 and reads durable business checkpoints.
3. B determines which work committed; uncertain work must be reconciled.
4. Every commit to the shard carries `epoch`/`operationId`.
5. Sink blocks A's stale requests per published semantics.
6. A stops initiating new work upon detecting session/renewal failures.
7. An old callback from A must never bypass the new ownership session.

If checkpoints live only in A's RAM, B cannot tell what completed. Durable business records/checkpoints and idempotency are required so takeovers do not duplicate side effects.

## 17. Fencing and Message Queues

A Kafka consumer group assigns each partition to at most one member at a time per group assignment, yet an **old** member after a rebalance can still be finishing an in-flight handler. Brokers can redeliver before ACK/offset commit.

Therefore:

- Partition assignments do not replace business idempotency.
- Offset commits are not atomic with database writes by default.
- When a consumer loses assignment, stop new tasks and cancel running tasks when possible.
- If a partition owner drives shared state, generations/epochs at the sink may be needed.
- Protect message processing with inboxes/ledgers, unique keys, transactions, and then ACK.
- For events on the same aggregate, enforce ordering/version guards; fencing alone does not fix out-of-order deltas.

Do not add a distributed lock per message when the broker + database unique constraint already solves the problem. Every lock adds load, latency, and failure modes.

## 18. External APIs That Do Not Understand Tokens

Suppose a worker charges through a payment provider supporting only `POST /charge` with no awareness of fencing epochs. Expired A can still send a charge after B takes over.

Adding an `X-Fencing-Epoch` header helps only when **the provider or an authoritative adapter genuinely enforces it**. An adapter that merely checks a lease and then calls the provider still has a race between check and external side effect.

Design required:

- A stable business operation ID per charge.
- Provider idempotency key when supported.
- Outcome lookup API when requests time out after provider commit.
- Payment Service owner holding the ledger/state and serializing commands properly.
- Reconciliation and business-level compensation/void/refund.
- Never retry with a new ID while the old outcome is `UNKNOWN`.
- Authority checks at the point responsible for recording side effects or a true serialization protocol.

**A lease is not a transaction with the provider.** If deduplication and reconciliation are both impossible, re-evaluate provider capabilities or business rules.

## 19. Locking Multiple Resources and Deadlocks

Example:

~~~text
Worker A:
  acquire lock:order
  wait for lock:inventory

Worker B:
  acquire lock:inventory
  wait for lock:order
~~~

This is a deadlock scenario when holding two distributed locks. Mitigations:

1. Minimize the number of locks held simultaneously.
2. Enforce a fixed global acquisition order.
3. Bound wait times and overall request deadlines.
4. Release matching owner even when a step fails.
5. Use jittered backoff to avoid contenders hammering continuously.
6. Never hold locks while calling slow external APIs.
7. Consider consolidating invariants under one domain owner/local transaction.

Fencing handles stale ownership at the sink; it does not prevent deadlocks from inconsistent acquisition ordering.

## 20. Lock Keys: Global, Tenant, Shard, or Entity?

Lock scope determines throughput and risk:

| Scope | Pros | Cons |
|---|---|---|
| Global | Easy to reason about, one job system-wide | Bottleneck and wide blast radius |
| Per tenant | Independent tenants run in parallel | Requires trusted tenant context |
| Per shard | Fits leader/partition assignments | Needs proper shard migration and epochs |
| Per entity | High parallelism | Many locks, coordinator contention |
| Per job run | Stops two workers running one batch | Does not protect the same resource across runs |

Choose by **invariant**, not class diagrams. For example, if two orders draw from one customer's credit limit, a per-order lock does not protect the customer's aggregate limit. You may need an authoritative data source with atomic constraints rather than per-order locks.

## 21. Epoch Retention and Resource Lifecycles

Fencing requires generation numbers never to be reused while old commands for that resource may still exist.

If you delete `resource_leases` and recreate the same key starting at epoch 1, an old worker carrying token 500 can be misjudged (or the new worker rejected) if the sink still holds older generation metadata.

Determine:

- Can resource IDs be reused?
- Must epochs outlive job completion?
- Could restoring from backup roll counters backward?
- Does moving regions/shards change epoch namespaces?
- Should epochs pair with a durably managed **incarnation ID**?
- How long do sinks retain epoch watermarks?
- Can queued commands in brokers/DLQs reappear months later?
- When migrating coordinators, how do you prove new epochs follow old ones?

Do not inspect only the lock key's TTL; inspect **the lifetime of commands in flight across networks, brokers, retry queues, and workflows**.

## 22. Split-Brain and Network Partitions

Split-brain occurs when two sides both act as valid owners because the coordination system disagrees on authority.

~~~text
Region A                 Region B
Coordinator A            Coordinator B
   |                         |
Grant epoch=100          Grant epoch=100
   |                         |
Worker A                 Worker B
   |                         |
             Storage
~~~

If two independent coordinators both issue epoch 100, fencing cannot distinguish them at the sink. Crucial conditions:

- One logical authority for epoch ordering.
- Atomic grants and appropriately durable storage.
- Quorum/consensus when the design requires safety under partitions.
- Never read stale replicas to grant authority.
- Never initialize fresh counters after failovers/restores.
- Fail-closed rules when authority cannot be confirmed.
- Enforce authority across both data write paths and admin/batch paths.

No distributed lock system should ever be claimed unconditionally safe across all fault models without stating its assumptions. Trading off availability, a system may have to stop granting new leases when quorum is lost.

## 23. Thundering Herds and Fairness

When a lease expires, many contenders racing for authority can cause:

- Thundering herd: hundreds of workers wake up simultaneously.
- Hot key: one resource continuously contended.
- Lock convoy: a slow holder stalls the entire queue.
- Starvation: one worker never succeeds in acquiring.
- Coordinator saturation from dense renewals/polls.
- Livelock when workers retry in lockstep.

Mitigations:

- Jittered backoff.
- Watches/notifications instead of polling if supported.
- Bound contenders and concurrency.
- Partition by tenant/shard when invariants permit.
- Short critical sections.
- Set deadlines on acquire attempts.
- Track `lock_wait_duration`, success rate, and retry counts.
- Pick fairness policies if business requires.

Never shrink TTLs so aggressively that you overload the coordinator just to look like "faster failover".

## 24. Observability and Alerting

| Metric | Purpose |
|---|---|
| `lock_acquire_success`/`failure` | Track grant ability |
| `lock_wait_duration` p95/p99 | Assess contention |
| `lease_renew_failure` | Detect lost authority or network faults |
| `lease_expired_count` | Track holders failing to renew in time |
| `lease_remaining_at_commit` | Risk of committing right near expiry |
| `coordinator_unavailable_duration` | Authority availability |
| `fencing_stale_rejected_count` | Number of stale writes blocked |
| `stale_write_accepted_incidents` | Critical safety violations |
| `epoch_reuse`/`regression` | Detect regressing or duplicate tokens |
| `in_flight_work_after_loss` | Zombie tasks still executing |
| `job_takeover_duration` | Recovery time after holder death |
| `business_duplicate_count` | Verify idempotency |
| DB `lock_wait`/`deadlocks` | Impact of row locks |
| `hot_resource_keys` | Identify heavily contended resources |
| `external_unknown_outcomes` | Side effects needing reconciliation |

Names are internal instrumentation examples. Correlate **resourceKey, owner/session ID, epoch, operationId, coordinator revision, write result, and trace ID** in authorized traces/logs. Never use raw customer IDs, secrets, or PII-bearing resource keys as high-cardinality metric labels.

Distinguish **stale writes rejected** (defenses working) from **stale writes accepted** (safety incident).

## 25. Testing Matrix

| Scenario | Setup | Expected Outcome |
|---|---|---|
| Two workers acquire concurrently | Barrier before acquire | Only one valid grant per authority |
| Holder crashes | Kill A after acquire | Lease expires, B takes over |
| Pause longer than TTL | Pause A, B acquires and writes | A does not overwrite B's state |
| Late unlock | A releases after B owns | B's lock is not deleted |
| Late renew | A renews after expiry | Renew rejected |
| Lost renew response | Drop response | Worker handles `UNKNOWN` conservatively |
| Coordinator restart | Restart after grant | Epoch does not decrease/reuse |
| Coordinator failover | Simulate primary failover | No two grants violate contract |
| Clock skew | Shift test clocks | Observe limits; workers never self-decide |
| Reordered writes | Token 42 arrives before 41 | 41 rejected after 42 per max-seen rule |
| New grant has not written yet | B acquires 42, A sends 41 before B writes | Evaluate strict current-epoch check |
| Duplicate operation | Send same `operationId` twice | Only one business effect |
| Two epochs, same operation | Retry after takeover | Business unique constraint blocks duplicates |
| Worker lease lost | Block renew mid-job | Stop new work; proper checkpoint/recovery |
| DB commit then crash before ACK | Message redelivery | Inbox/idempotency blocks duplicate |
| External API timeout | Provider commits yet response lost | Reconcile, never send new operation ID |
| Bypass writer | Admin directly runs `UPDATE` | Permissions/enforcement block or audit |
| Multi-resource locks | A/B acquire in opposite order | Timeout/backoff, no infinite deadlock |
| High contention | Many contenders on one key | Backoff, no authority overload |

Never run dangerous fault injection in production without safeguards. For critical data systems, test both the coordinator and **sink enforcement**, not merely that `acquire` returns true.

## 26. Practice Exercises

### Exercise 1: Stale Worker

Lease TTL is 12 seconds:

~~~text
t=0   A acquires epoch=7
t=4   A pauses for 20 seconds
t=12  A's lease expires
t=13  B acquires epoch=8
t=15  B writes result token=8
t=24  A wakes up, sends write token=7
~~~

Explain:

1. Did the coordinator grant two valid leases simultaneously?
2. If Storage does not check tokens, what can go wrong?
3. If Storage already saved `maxToken=8`, what must happen to the `token=7` request?
4. If A releases the Redis key via `DEL` without checking owner, what is the risk?
5. If A sends its request **after t=13 yet before B's first write**, does a max-seen-token check guarantee rejection?
6. What extra design is needed for strict current-owner authorization?

### Exercise 2: Redis vs. Database

A company uses Redis `SET NX PX` to stop two crons from running together, writing results to PostgreSQL. Do the following:

- Write a Lua compare-and-delete script.
- Propose how to issue fencing epochs reliably without resets.
- Explain why an owner UUID is not a fencing epoch.
- Design the database-side write predicate.
- List failure modes if the Redis primary loses an unreplicated lock.
- Propose an approach using only PostgreSQL row locks/CAS instead of a distributed lock.
- Compare network cost, isolation, operations, and recovery.

### Exercise 3: Long Job

Eight replicas run daily exports across many tenants; each job takes eight minutes. Design:

1. Resource key and `jobRunId`.
2. Data-driven TTL and renewal interval.
3. Checkpoints and takeover by a new worker.
4. Fencing for manifest/object output.
5. Idempotency when uploading/exporting and sending notifications.
6. Behavior on renewal timeout.
7. Three metrics and two stop conditions.
8. How to prevent tenants from blocking each other under an unnecessary global lock.

### Exercise 4: Spot the Bugs

Pseudocode:

~~~java
if (redis.setNx("lock", "locked", 15000)) {
    try {
        paymentProvider.charge(customer, amount);
    } finally {
        redis.del("lock");
    }
}
~~~

Identify at least six flaws: missing owner identity, mistaken release, no fencing, provider outside transaction, duplicate charge possible after timeout, missing operation ID, missing reconciliation, and Redis failover potentially losing lock state.

### Exercise 5: Protecting Writes via Transaction

Design a PostgreSQL transaction checking `resource_leases` with `SELECT FOR UPDATE`, verifying owner/epoch/expiry, then updating `report_results` with a business version guard and committing. Explain why a `GET lease` outside the transaction followed by an unguarded `UPDATE` is insufficient.

## 27. Lease/Fencing Contract Template

~~~markdown
# Distributed Lease Contract: <resource>

## Scope
- Resource and business invariant:
- Why local transactions/CAS are not used:
- Side effects to protect:
- Tenant/shard/job key:

## Coordinator
- Technology and deployment:
- Failure model and consensus/replication:
- Atomic acquire semantics:
- Owner/session identity:
- Fencing epoch issuance mechanism:
- Durability across failover/restore:
- Current owner lookup consistency:

## Lease
- TTL and renew interval:
- Behavior on renew UNKNOWN:
- Conditional release rules:
- Local cancellation:
- Backoff and contention policy:

## Sink
- Database/service/object store:
- Max-seen vs. current epoch check:
- Where atomic enforcement occurs:
- Potential remaining stale-write window:
- Business CAS/idempotency:
- Bypass writers and authorization:

## Recovery
- Durable checkpoints:
- Job operationId:
- Takeover procedure by new owner:
- Unknown external outcomes:
- Crash reconciliation:
- Owner, incident runbook:

## Validation
- Pause, network, failover tests:
- Delayed/reordered write tests:
- Metrics and alerts:
- Guardrail thresholds:
- Review date:
~~~

## 28. Pre-Production Checklist

- [ ] Genuine invariant requiring exclusive processing authority.
- [ ] Considered `UNIQUE`, CAS/version, local DB transactions, and idempotency first.
- [ ] Resource key has right granularity and stability.
- [ ] Acquire is atomic against a trusted authority.
- [ ] Distinct owner ID per lease grant.
- [ ] Renew/release verify exact owner and epoch.
- [ ] Lease TTL grounded in load/GC/network measurements, not arbitrary.
- [ ] Worker stops new work when lease is lost or uncertain.
- [ ] Handled pauses exceeding TTL, zombie workers, and network partitions.
- [ ] Fencing token increases monotonically per successful acquire.
- [ ] Epochs never reset on restart, restore, or resource recreate.
- [ ] Sink enforces token at commit step.
- [ ] Distinguished max-token-seen from strict current-epoch authorization.
- [ ] No unchecked bypass write paths exist.
- [ ] Commands carry idempotency/operation IDs.
- [ ] Business invariants remain protected at the data owner.
- [ ] External APIs have status lookups or reconciliation.
- [ ] Long jobs have checkpoints and takeover policies.
- [ ] Tested lease expiry, renew timeouts, late releases, and reordered writes.
- [ ] Tested coordinator failover and DB/object-storage failover.
- [ ] Metrics, traces, and runbooks exist for stale writers/split-brain.
- [ ] An owner is assigned to review protocols and TTL changes.

## 29. Key Takeaways

**Distributed locks** coordinate ownership across multiple processes. **Leases** let ownership expire when a holder dies so the system keeps moving; however, they do not force the old worker to stop immediately. A paused worker can wake up after losing authority and send commands to the resource.

**Fencing tokens** are monotonically increasing ownership generations passed to the sink to reject commands from stale generations. Tokens must be issued in a reliable order, never regress across failovers, and be **enforced at the write site**. Checking max-token-seen protects against stale commands arriving after the sink learns of the new generation, yet does not automatically forbid every stale write from the exact instant new authority is granted.

In critical workflows, combine leases/fencing with **idempotency, versions/CAS, local transactions, checkpoints, observability, and reconciliation**. The goal is not making it impossible for two workers to ever overlap; the goal is ensuring pauses, retries, or ownership handoffs **never corrupt data or trigger uncontrolled side effects**.
