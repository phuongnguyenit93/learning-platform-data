# Region Switching, Failover, and the Risk of Dual Writers

> **Topic:** Software Design Architecture → System Architecture → Microservices → Disaster Recovery.  
> **Objective:** design safe regional switching during infrastructure failures, understand the difference between shifting traffic and transferring write authority, prevent **split-brain** with quorum/fencing, manage replication lag and RPO/RTO, and execute failover, reconciliation, and failback with verifiable evidence.

## 1. The Problem: Both Regions Think They Are Primary

An e-commerce system runs across two deployment regions:

- **Region A:** primary region running Order Service, Payment Service, Inventory Service, and database writers.
- **Region B:** standby region with data replicas, compute, broker, and supporting infrastructure.
- **Global routing:** DNS or a global load balancer directs requests to the authorized serving region.
- **Data replication:** data flows from A to B via database replication.

At 10:00, connectivity between A and B breaks. B stops seeing heartbeats from A and assumes A is down. The system promotes the replica in B to writer, then shifts traffic to B.

Yet A is actually still running: some clients hold stale DNS caches, open TCP connections persist, partner webhooks still hit A's URL, and background workers continue processing. If both A and B can write to their own data copies, the system can experience:

- Two Orders using the same idempotency key with differing payloads or states.
- A single remaining unit of inventory reserved in both regions.
- A payment charged in A with no record in B due to replication lag.
- Two event streams emitting conflicting events.
- A user receiving success confirmations from both regions that cannot be reconciled by timestamp.

This is **split-brain**: multiple actors operating concurrently as valid leaders/writers for the same data without adequate coordination or fencing.

**Key takeaway:** Inability to reach Region A **does not prove A is dead**. Shifting traffic to B does not guarantee the old writer in A lost write permission. Safe recovery must address write authority, data freshness, and side effects.

## 2. Key Terminology

| Term | Explanation | Common misconception |
| --- | --- | --- |
| **Region** | Relatively independent infrastructure deployment area | Two regions do not sync data by default |
| **AZ / failure domain** | A domain that can fail independently | Node/AZ loss differs from full-region loss |
| **Failover** | Shifting service from a failed site to an alternate one | Not merely updating DNS |
| **Failback** | Returning serving authority to the original site post-recovery | Must transfer write authority like a fresh cutover |
| **Active-passive** | One primary, other region on standby | Passive may still run replicas/reads |
| **Active-active** | Two or more regions serving concurrently | Does not necessarily write all records everywhere |
| **Single writer** | One write authority per dataset at a time | Can still have multiple read replicas |
| **Multi-writer** | Multiple regions writing concurrently by design | Must solve consistency/conflicts |
| **Split-brain** | Multiple sides believing they are valid writers | Can produce divergent data |
| **Quorum** | Sufficient votes to decide per protocol | Health checks do not replace quorum |
| **Fencing** | Disabling write capability of the old writer | Rerouting traffic is not fencing |
| **Epoch/term** | Monotonically increasing leadership generation | Storage must reject stale epochs |
| **Replication lag** | Replica delay in logs/transactions | Follower Ready does not guarantee up-to-date data |
| **RPO** | Maximum acceptable data loss | Not automatically 0 just because replicas exist |
| **RTO** | Target recovery duration | Must be measured through real drills |

## 3. Objectives: Safety, Availability, and Recoverability

Three goals must be distinguished:

**Safety:** no two writers commit conflicting changes to the same data scope. A payment must never charge twice simply because a request retried to another region.

**Availability:** the service continues accepting and completing requests within SLO bounds when part of the infrastructure fails.

**Recoverability:** services and data can return to a valid business state, even if requiring restore, replay, or compensation.

During a network partition, a system needing **single-writer consistency** may force the side lacking quorum or authority to stop accepting writes. That choice protects data even at the cost of availability in that region.

If both regions must keep writing during a partition, data must be sharded by authority or follow a well-designed conflict-resolving multi-writer model. You cannot simultaneously obtain all three guarantees: always writable in both sites during partitions, zero coordination, and strict global invariants.

## 4. RPO and RTO Must Originate from the Business

**Recovery Point Objective (RPO)** is acceptable data regression after an incident. **Recovery Time Objective (RTO)** is the target time to restore functionality.

Illustrative examples:

| Flow | Target RTO | RPO considerations |
| --- | --- | --- |
| Product content and recommendations | Tens of minutes to hours | Rebuildable from canonical sources |
| Checkout API | Short target per business operations | Order creation data requires reconciliation |
| Payment ledger | Recover per financial control procedures | Cannot casually accept losing transactions |
| Analytics read model | Can tolerate longer delays | Rebuild from events/sources |
| Search index | Per UX needs | Rebuildable if source remains intact |

Values are directional; organizations must set concrete targets per need. Never declare RPO=0 just because replication is on or three replicas exist.

During drills, measure **actual RTO** from when the function stopped serving until it serves accurately again, and **actual RPO** by log position or genuinely missing records. An HTTP health endpoint returning 200 does not prove complete data.

## 5. Baseline Multi-Region Architecture

Logical diagram:

    Client / Partner
            |
     Global DNS / LB
        /         \
    Region A     Region B
      API A        API B
        |            |
    DB Primary A <-> DB Replica B
        |            |
    Broker A      Broker B
        \            /
       External payments
       
    Coordination / authority / cluster manager
       -> manages leader, term, fencing
       
    Failure-domain-isolated backups
       -> restore/PITR capability

This diagram does not imply every database needs an external coordination service. Some distributed databases embed consensus; some relational HA setups rely on a cluster manager. What matters is whether the **concrete protocol** guarantees a single valid writer within the defined scope.

Do not conflate layers:

- Routing decides which region receives requests.
- Schedulers decide where processes run.
- Database authority decides which writes commit.
- Replication decides which data is copied.
- Backups decide which historical points can be restored.

No layer automatically fulfills another layer's responsibility.

## 6. DR Deployment Topologies

### Cold Standby

Region B holds only backups, images, and minimal infrastructure. During an outage, you must provision compute, restore databases, and configure routing. Costs less, yet RTO can be long depending on restore time and quota provisioning.

### Warm Standby

Region B runs reduced services and data replicas, requiring promotion and scaling. RTO is usually shorter than cold standby, yet replication lag, writer promotion, and traffic switching still carry risks.

### Hot Standby

Region B is nearly ready for traffic; compute and data replicas are running. However, **hot standby does not automatically eliminate split-brain**. Writer authority must still be governed.

### Active-Active Reads, Single-Writer Writes

A and B can both serve reads within freshness bounds, while writes for the same data go to a single writer. Stale reads, read-your-writes, and partitions must be handled.

### Active-Active Multi-Writer

Both regions can mutate the same or partitioned datasets by design. Requires defining consistency, conflict resolution, uniqueness, quotas, and side effects. This is a different domain and operational model, not just adding replicas.

## 7. A Network Partition Differs from a Full Region Outage

When a region genuinely shuts down, old processes stop running. During a **network partition**, a region may remain healthy to its own clients while unreachable from the other region. Signals such as ping timeouts or missing heartbeats are observations from one vantage point, not proof a process terminated.

Scenario:

    10:00 A and B lose connectivity.
    10:01 Client X still reaches A.
    10:02 Client Y only reaches B.
    10:03 System B assumes A is dead.
    10:04 If B self-promotes without fencing A,
          both A and B can accept writes.

An overly sensitive failure detector speeds up detecting real outages yet increases false positives on noisy networks. Quorum/fencing decouples **granting write authority** from an unreliable health signal.

## 8. Sources of Split-Brain

1. **Partition:** A is alive while B cannot see it.
2. **Stale leader lease:** A loses its lease yet keeps writing to the database.
3. **GC pause:** A checks authority, pauses for GC, B acquires authority, A wakes and writes.
4. **Restart from disk:** A restarts reading an old local config with `isPrimary=true`.
5. **Manual and automated promotion racing:** two workflows without a shared state machine.
6. **Two independent databases:** each maintains its own local `writer_authority` table.
7. **Stale DNS/caches:** clients keep routing requests to A.
8. **Background jobs:** job schedulers or consumers in A keep running after traffic shifted.
9. **Unstructured failback:** when A recovers, it unilaterally reclaims primary status.
10. **Uncontrolled multi-master replication:** updates accepted from multiple writers lacking a conflict model.

The common thread is **write authority not being enforced where data actually commits**.

## 9. Quorum and Majority

In a majority quorum model with N voters:

\[
Q = \left\lfloor\frac{N}{2}\right\rfloor + 1
\]

- N=3 requires 2 votes.
- N=5 requires 3 votes.
- N=2 requires 2 votes under standard majority.

With two regions holding one voter each, a partition prevents either side from achieving majority alone. A third voter/witness in an independent failure domain can be used, depending on the protocol.

    Region A voter --- Third-domain witness
           \               /
            \             /
             Region B voter

The witness must participate in the consensus/leader protocol; a simple service reporting "A is alive" is insufficient. Voter placement must account for zone loss, region loss, and network partitions, not merely odd vs. even counts.

**Quorum does not automatically block writes on a database outside the protocol.** If A loses majority yet can still write directly to an isolated database, fencing or equivalent protection must be added.

## 10. What Is Fencing?

**Fencing** prevents a deposed writer from continuing to mutate critical data:

- **Storage fencing:** backend rejects a node/process that lost authority.
- **Database cluster semantics:** only the writer authorized by leader/quorum can commit per protocol.
- **STONITH/power fencing:** isolating or powering off the old node via supported mechanisms.
- **Credential/network fencing:** revoking write paths when enforcement is provable.
- **Fencing tokens:** each leadership transfer issues a monotonically increasing epoch; storage rejects older tokens.

Never treat deleting Pods or switching DNS as fencing when the old region is unreachable. Control commands might not reach the Pod, processes may keep running, or clients may hold open connections.

### 10.1. Monotonically Increasing Epochs

    Epoch 41: A holds write authority.
    Epoch 42: B is granted write authority.
    Write carrying epoch 41 -> rejected at storage.
    Write carrying epoch 42 -> evaluated per contract.

Safety conditions:

1. The authority issuing epochs must be **consistent and durable**, never incremented independently per region.
2. Epochs increase upon every ownership transfer.
3. Every valid write path is bound to an epoch.
4. Epoch checks and writes must be atomic or enforced equivalently at storage/database level.
5. Old writers cannot bump epochs themselves.
6. Without authority/quorum, reject writes requiring single-writer safety.

An in-memory boolean **`isLeader`** in RAM is not fencing.

## 11. Java Example: Enforcing Contracts at the Write Boundary

A Java abstraction illustrating the requirement:

    public record WriterPermit(
        String partitionId,
        String regionId,
        long epoch
    ) {}

    public record CreateOrder(
        String orderId,
        long totalMinor,
        String currency
    ) {}

    public interface FencedOrderStore {
        // Authority check and commit must be protected atomically
        // at authoritative storage, not merely checked locally.
        void insertOrder(WriterPermit permit, CreateOrder command);
    }

    public final class OrderWriter {
        private final FencedOrderStore store;

        public OrderWriter(FencedOrderStore store) {
            this.store = store;
        }

        public void create(WriterPermit permit, CreateOrder command) {
            store.insertOrder(permit, command);
        }
    }

This code illustrates interfaces without an implementation. If `insertOrder` checks the permit locally and then sends SQL to an unfenced database, a **time-of-check/time-of-use race** remains.

Within a **single authoritative database**, epoch checks can share the write transaction; conceptual SQL pattern:

    BEGIN;
    SELECT epoch FROM writer_authority
    WHERE partition_id = :partition_id FOR UPDATE;

    -- If epoch differs from :caller_epoch, ROLLBACK.
    -- Only then write inside the same transaction.

    INSERT INTO orders(id, amount_minor, currency)
    VALUES (:order_id, :amount_minor, :currency);
    COMMIT;

This SQL is conceptual only; use engine-appropriate isolation/locking, access controls, and failure handling. **Two separate `writer_authority` tables in partitioned databases do not form a global authority.**

## 12. Leader Leases and Paused Processes

Leases expire, yet expiration introduces races:

    A checks lease: still valid.
    A experiences a 20-second GC pause.
    A's lease expires; B acquires a new lease.
    A wakes up and executes the stale write.

If storage does not check epochs, A can still commit after losing authority. Thus app-layer leader leases are insufficient without **data-plane fencing**.

Kubernetes offers a **Lease** object usable for leader election, yet using Lease objects does not automatically cause external databases or off-cluster systems to reject old processes.

## 13. Async Replication and Loss of Acknowledged Commits

Under asynchronous replication:

    10:00:00.000 A commits order O123.
    10:00:00.020 A returns HTTP 201.
    10:00:00.050 Link A-B breaks.
    10:00:00.100 B has not received WAL containing O123.
    10:00:05.000 B is promoted.

Order `O123` is missing from B despite the client receiving success. This is the exact data loss or divergence that RPO and reconciliation must prepare for.

**Async advantage:** no waiting for WAN replicas on every commit, yielding lower write latency.  
**Trade-off:** a window of acknowledged writes not yet replicated.

Inspect last sent, received, flushed, and applied log positions/LSNs per your actual database; a stale lag metric does not prove replicas caught up.

## 14. Sync Replication and Availability Trade-offs

Synchronous replication can require followers/quorum to confirm logs to a specified durability level before the primary confirms commit success.

- Reduces risk of losing acknowledged writes within the guaranteed failure model.
- Increases latency due to network/replica dependencies.
- Upon losing quorum or replication targets, you must choose between halting writes or lowering durability.
- Distinguish logs received in memory vs. durably flushed to disk.
- Semi-sync modes carry different guarantees.

Never assume "sync replication = RPO 0 across all failures". Examine commit semantics, durability, failover election, and DBMS timelines.

## 15. When Should a Replica Be Promoted?

Before promoting, check:

- Up to which LSN/offset has the replica received?
- How far are logs received, flushed, and applied?
- Are schemas/data formats compatible with running apps?
- Does another primary/replica hold newer logs?
- Were transactions acknowledged at A without reaching B?
- Could old writer A still accept clients?
- Can A be reliably fenced?
- Does potential RPO stay within approved bounds?
- What is the plan for pending payments/outbox/events post-promotion?

**Readiness checks at B are insufficient evidence.** B can boot cleanly with overly stale data, or get promoted while A continues writing.

With PostgreSQL, log sequence numbers/timelines matter, yet promote/rejoin operations must follow your PostgreSQL HA manager/operator and version; never improvise manual commands purely from a dashboard.

## 16. Shifting Traffic and Transferring Authority Are Different

Global routing commonly uses DNS failover, global load balancers, anycast, gateways, or client-side region selection. Yet stale traffic sources persist:

- DNS resolver caches lasting longer than expected.
- Open HTTP keep-alive or connection pools.
- Mobile apps caching regional endpoints.
- Partners hitting fixed callback URLs.
- Background jobs bypassing public load balancers.
- Event consumers still running in A.
- Internal services calling regional internal DNS directly.

A 30-second TTL does not guarantee all clients switch in 30 seconds. **Traffic switching is not write fencing.**

Once write authority moves to B, A must reject writes or be isolated per protocol; stray clients hitting A should receive meaningful redirects/errors, never new records committed to the old timeline.

## 17. Read-Only/Degraded Mode When Authority Is Unclear

If a network partition makes single-writer authority indeterminate, degrade functionality safely:

- Product catalogs can serve stale cached reads per policy.
- Order history can show data up to the recovery point alongside sync status notices.
- Checkout/payment should reject or pause when write authority cannot be verified.
- Mutations altering permissions/money/inventory must never be written in two regions just to preserve HTTP 200 rates.

Distinguish **UNAVAILABLE**, **READ_ONLY**, **PENDING**, and **SUCCESS** responses. Never mark a transaction successful before authoritative commit.

### 17.1. Read-Your-Writes

If a client creates an order in A and then reads from a lagging B, it may miss the record. Backend solutions include:

- Routing reads to the writer or a replica caught up to the commit version.
- Using consistency tokens/log positions where supported.
- Waiting for catch-up within a deadline.
- Returning an explicit pending status.

Never infer "payment never happened" just because a stale read replica lacks the record and charge again.

## 18. Cross-Region Idempotency in Payments

Suppose a client sends:

    POST /api/payments
    Idempotency-Key: pay-order-123
    Authorization: Bearer <access-token>

A charges the card, yet the response drops. The client retries to B after failover. If B lacks A's idempotency record, B could issue a second charge.

Measures:

1. Identify the logical operation by merchant/tenant, `orderId`, and permitted payload.
2. Persist idempotency keys and outcomes with consistency matching business RPO.
3. Query provider status via transaction ID/reference when the outcome is UNKNOWN.
4. Never issue a new key to re-charge before verifying the prior attempt.
5. Guard against races across regions and concurrent requests.
6. Retain keys long enough for retries, failover, and reconciliation.
7. Audit and reconcile transactions acknowledged externally yet missing local records.

**Idempotency is not just a header.** It is a contract identifying a single business operation across retries and regions.

## 19. Inventory and Overselling Under Two Writers

Inventory holds one unit of `SKU-1`, yet due to split-brain:

    Region A reads available=1 -> reserves for Order OA.
    Region B reads available=1 -> reserves for Order OB.

When connectivity heals, both promised the same physical unit. Last-write-wins cannot make two promises true.

Appropriate strategies include:

- Single writer per SKU/warehouse.
- Database transactions/quorum protecting quantity invariants.
- Warehouse ownership so each region draws from its own pool.
- **Escrow quotas:** pre-allocating regional sub-quotas without exceeding local budgets; quota transfers follow a protocol.
- Compensation when overselling occurs—though that is damage control after the fact.

For money and finite stock, consistency choices must happen **before** defining active-active routing.

## 20. Active-Active Multi-Writer and Conflicts

Multi-writer fits data with designed merge semantics:

- Certain CRDT counters or sets.
- Metadata tolerating eventual consistency.
- Drafts/preferences with clear conflict resolution.

However, an additive CRDT counter cannot enforce a global quota when regions consume from a shared finite pool. Last-write-wins can silently drop a confirmed user action.

Before using multi-writer, answer:

1. Which invariants must hold strictly?
2. Are operations commutative/associative/idempotent?
3. How are uniqueness and ID generation governed?
4. Where are conflicts stored and resolved?
5. During partitions, do writes continue or halt?
6. How do users see temporary inconsistencies?
7. How do auditing and compensation handle unexpected merge outcomes?

**Active-active does not mean every site writes freely to the same tables.**

## 21. Ownership by Tenant or Shard

Another topology keeps both regions active while owning disjoint partitions:

    Tenant 1-500     -> Region A writer
    Tenant 501-1000  -> Region B writer

To migrate a tenant from A to B:

1. Identify partition/tenant and epoch.
2. Block or drain new writes at the old owner.
3. Fence A for that partition.
4. Sync data to an acceptable recovery point.
5. Grant a new epoch and write authority to B.
6. Update routing per ownership map.
7. Handle retries via idempotency.
8. Monitor stale requests and return errors/redirects.
9. Audit and design failback symmetrically.

The ownership map itself must reside in a consistent authority. Two partitioned independent maps could assign one tenant to both regions.

## 22. Queues, Kafka, and Event Processing

In event-driven systems, message processing authority and side effects matter as much as database write authority.

Example:

1. Consumer in A reads `PaymentRequested`.
2. A successfully calls the payment provider.
3. A fails before ack/offset commit.
4. B receives the message again after consumer failover.
5. Without dedup, B charges a second time.

Idempotent consumers, inbox/dedup, transaction states, and outbox/reconciliation are required. Consumer group assignments do not guarantee external side effects execute once.

Across two cross-region broker clusters, also specify:

- Which producers are authorized to emit events?
- How are offsets/sequences mapped during cluster switches?
- Could async replication create duplicates or gaps?
- Which messages did consumers already process?
- Are new event schemas compatible with older consumers?
- How will DLQs and backlogs be replayed?

Never blindly replay all messages on reconnect; Payment, Notification, or Inventory may already have executed side effects.

## 23. Other Dependencies Requiring a DR Plan

### Cache

Region B may start with cold caches, triggering a cache-miss storm against the newly promoted database. Use cache warm-up, request coalescing, bounded concurrency, rate limiting, and circuit breakers.

### Search/Read Models

Projections can rebuild from sources, provided event logs and replay semantics exist. Define freshness/lag bounds; never commit inventory off a stale search index.

### Object Storage

Cross-region replication may be asynchronous. An object just uploaded to A may not exist in B yet. Verify IAM, metadata, versioning, encryption keys, data residency, and reconciliation tools.

### Identity and Secrets

If B relies on KMS, secret managers, or identity providers only present in A, failover fails even when compute/DB are ready. Design key recovery and scoped access per threat model.

### External Providers

Payments, shipping, and webhook callbacks may bind to regional endpoints. Ensure providers accept shared transaction references and do not trigger duplicate effects if callbacks hit both regions.

## 24. Runbook: Detect, Isolate, Switch Writer

### Phase A — Detect and Declare

1. Gather alerts, SLOs, and synthetic probes from multiple vantage points.
2. Distinguish a full outage from a network partition.
3. Record incident ID, timeline, affected region, and owner.
4. Identify critical write workflows, pending operations, and event backlogs.
5. Freeze non-essential rollouts/changes.
6. Shift high-risk writes into degraded/read-only mode if authority is unclear.

### Phase B — Authority and Fencing

1. Determine current leader/epoch from the database cluster manager/consensus.
2. Never infer the old writer is dead from heartbeat timeouts alone.
3. Execute or verify **fencing** via supported mechanisms.
4. Verify old processes/connections cannot write.
5. Record promotion evidence and approvers.
6. Never unilaterally promote a single-writer database if fencing/quorum are unmet.

### Phase C — Inspect Data in B

1. Check received/flushed/applied log positions.
2. Measure replication lag and missing-data window.
3. Assess potential RPO against approved thresholds.
4. Verify schemas, application versions, and event contracts.
5. Inspect outbox, pending payments, idempotency, and queue gaps.
6. Choose whether to promote, wait longer, or execute an alternate recovery strategy.

## 25. Runbook: Promote, Route, Reconcile

### Phase D — Promote

1. Promote B using the official database/operator procedure.
2. Issue a new epoch/term if required by architecture.
3. Confirm **only one valid writable authority exists**.
4. Run safe synthetic write/read tests.
5. Confirm stale epochs are rejected.
6. Never run manual commands bypassing the cluster manager.

### Phase E — Traffic

1. Ensure B has compute, connections, quotas, and capacity.
2. Verify TLS/KMS/identity/secrets/downstream connectivity.
3. Shift global routing per runbook.
4. Monitor lingering connections and requests still reaching A.
5. Control retries, idempotency, and side effects.
6. Watch p95/p99, error rates, backlog, DB writes, and cache misses.

### Phase F — Reconciliation

1. Compare log/data timelines once A is safely reachable.
2. Identify unreplicated commits.
3. Reconcile Order, Payment, Inventory, outbox, and event IDs.
4. Repair or compensate via idempotent, checkpointed jobs.
5. Record actual RTO/RPO and unresolved items.
6. Keep A fenced until a separate rejoin/failback plan executes.

**Failover is not complete just because a page returned 200 in B.** It completes when authority, data, and transactions satisfy acceptance criteria.

## 26. Failback: A Recovering Old Region Must Not Self-Declare Primary

Suppose B was promoted at epoch 42 and accepted 10,000 new writes. A comes back with stale data and potentially some unreplicated writes.

If A boots under its old `isPrimary=true` configuration, it creates a divergent history or overwrites valid state.

Procedure:

1. Keep A fenced/read-only.
2. Inspect timelines and writes unique to A.
3. Never merge payments/inventory by picking the larger `updatedAt`.
4. Rebuild/rewind/reseed A from authoritative B using database-supported mechanisms.
5. Reconcile transactions needing compensation or incorporation into canonical data.
6. Rejoin A as a follower and wait for catch-up.
7. Verify schemas, data integrity, and consumer compatibility.
8. If genuinely needed, hand authority back from B to A via a **planned handoff**: fence B, issue epoch, verify writer, switch routes.
9. Monitor stale clients, workers, and logs.
10. Document audits and postmortem.

Failing back immediately once A regains networking is unnecessary. Keeping B as primary temporarily is often safer.

## 27. Reconciliation After Data Divergence

An incident can produce two timelines:

    Region A:
      O100 created
      P100 charged
      O101 created

    Region B:
      O100 created with different payload
      P100 charged again
      O102 created

No universal merge algorithm fits all business workflows. Investigation procedure:

- Preserve WAL/logs, backups, event IDs, and transaction references.
- Determine authoritative payment status from provider/ledger.
- Classify records as replayable, compensatable, or manual review.
- Never re-charge when prior status is UNKNOWN.
- Execute idempotent repairs with checkpoints, optimistic locking, and before/after audits.
- Emit correction events if needed without erasing reconciliation history.
- Verify business invariants such as zero double charges and zero overselling.

**API RTO and time to finish data repair are separate quantities.** Post-incident transactions needing reconciliation may remain after traffic stabilizes.

## 28. Backup, Restore, and PITR

Replication does not replace backups. Accidental DELETEs or corruption can propagate to all replicas.

Requirements:

- Backups in appropriate failure domains with separated delete permissions.
- Encryption, KMS/key recovery, and clear retention.
- WAL/transaction log archiving and PITR where supported.
- Periodic restore drills verifying checksums/invariants.
- Coordinate recovery points per database; restoring Order without Payment causes divergence.
- Reconcile transactions and outbox/events past recovery points.
- Measure actual RPO/RTO instead of trusting backup schedules blindly.

A backup job reporting success does not prove the backup can restore. Test restoring in an isolated environment and verify data.

## 29. Kubernetes and Controller Limits

Kubernetes provides Deployments, StatefulSets, PVCs, Services, Ingress/Gateway, Leases, PodDisruptionBudgets, and operators. Yet by itself it does not guarantee:

- Safe cross-region database replication.
- Global single-writer authority across two independent databases.
- Fencing old processes when the control plane is unreachable.
- Conflict resolution for active-active writes.
- Exactly-once external side effects.
- Cross-service reconciliation and DR targets.

A StatefulSet with three PostgreSQL Pods is not automatically PostgreSQL HA: replication, leader election, quorum, failover, and fencing require dedicated database/cluster-manager mechanics.

Pod Ready does not equal write authority. In DR architectures, design appropriate **read health**, **write health**, and authority validation.

## 30. Security During Failover

Emergencies are never an excuse to drop mandatory controls:

- Region B has proper IAM/service accounts and least privilege.
- TLS/mTLS, certificates, and secret rotation keep working.
- Backups and replication are encrypted.
- KMS/identity do not depend solely on the failing region.
- Promote, failback, and restore privileges have owners/approvals/audits.
- Never store plaintext credentials in runbooks.
- Never add flags bypassing authentication or authorization to "recover faster".
- Verify data residency, tenant isolation, and data access permissions in the standby region.
- Alert when APIs or storage reject stale-epoch/double-writer attempts.

A DR plan that restores APIs quickly yet leaks data or loses write-authority control is not a success.

## 31. Metrics and Tracing to Prove True Recovery

| Group | What to measure |
| --- | --- |
| Routing | Traffic by region, old-region requests, connection drain |
| Authority | Leader/epoch/quorum, fencing state, stale-writer rejections |
| Database | Logs sent/received/flushed/applied, replication lag, commit errors |
| Service | 5xx, p95/p99, timeouts, queues, overloaded/downstream errors |
| Payments | Pending/UNKNOWN, duplicate attempts, reconciliation backlog |
| Inventory | Oversell candidates, stuck reservations |
| Events | Outbox backlog, consumer lag, DLQs, duplicate deliveries |
| Security | Unexpected write permissions, stale credentials, audit changes |
| DR | Detect time, fence time, promote time, traffic convergence, actual RPO/RTO |
| Backup | Age, successful restore drills, missing WAL/logs |

Never place raw `orderId`, `userId`, or tokens into high-cardinality metric labels. Trace individual transactions via distributed tracing and controlled audit logs.

Any **dual-writer attempt** requires a critical alert, even if requests return 200. Monitoring availability alone while ignoring write authority detects split-brain too late.

## 32. Rehearsing Failure Modes

DR drills should test:

1. A completely down.
2. A↔B partitioned while A still accepts clients.
3. A loses leader lease and wakes after a GC pause.
4. B suffers 10 minutes of replication lag.
5. DNS caches/long-lived connections keep hitting A.
6. Payment charged while response timed out.
7. Control plane/witness unavailable.
8. A recovers abruptly and attempts to reclaim authority.
9. Automated and manual failovers triggered near-simultaneously.
10. Cold cache in B triggers a cache stampede.
11. Broker replays events and consumers risk duplicate side effects.
12. Backups need restoring in another region when KMS/secret manager in A is down.
13. Region B hits compute quota when scaling.
14. Tenant/shard ownership transfers during concurrent requests.

Each drill requires an owner, test scope, expected invariants, abort conditions, telemetry, and postmortem. Never trigger repeated real charges for testing.

**Crucially, test network partitions while the old region remains alive**, not just powering down cluster A completely.

## 33. Common Mistakes

1. Relying on pings to declare the primary dead.
2. Only updating DNS without fencing the old writer.
3. Making two independent DBs writable and calling it HA.
4. Using Kubernetes Leases while storage fails to reject stale epochs.
5. Letting the old region reclaim primary status after restart.
6. Promoting async followers without checking lag and RPO.
7. Trusting `lag=0` metrics without checking log positions/measurement windows.
8. Using last-write-wins for money or inventory.
9. Lacking cross-failover idempotency.
10. Retrying charges on timeouts without checking status.
11. Forgetting background workers, webhooks, mobile endpoints, and partner direct URLs.
12. Letting both regions process the same events, creating duplicate side effects.
13. Skipping backups because replicas exist.
14. Restoring individual DBs without reconciling other services.
15. Skipping schema/event version checks before promoting.
16. Neglecting cache cold-start load and region B quotas.
17. Failing back by switching DNS immediately when A comes back up.
18. Mixing automated and manual failovers without unified state machines/audits.
19. Failing to verify KMS/identity in the standby region.
20. Temporarily disabling authorization to boost availability.
21. Watching only HTTP 200 instead of business correctness.
22. Never rehearsing partitions with a live old writer.
23. Failing to record actual RPO/RTO and unresolved records post-incident.

## 34. Implementation Checklist

### Data Safety

- [ ] Authoritative writer defined per partition/dataset.
- [ ] Single-writer protocol or multi-writer conflict model in place.
- [ ] Quorum/fencing enforced at the write boundary.
- [ ] Old region cannot unilaterally reclaim authority.
- [ ] Replication lag and log positions measured.
- [ ] RPO/RTO have owners and empirical verification.
- [ ] Idempotency, uniqueness, and ledger invariants hold across failovers.
- [ ] Backups/restores/reconciliation designed.

### Routing and Dependencies

- [ ] All routes inventoried: DNS, regional URLs, webhooks, workers.
- [ ] Degraded/read-only mode exists when authority is unclear.
- [ ] Region B has sufficient compute, quotas, storage, and networking.
- [ ] KMS, TLS, identity, secrets work in B.
- [ ] Brokers, object storage, search/caches have DR plans.
- [ ] Schemas and application versions are compatible.
- [ ] Metrics track old-region traffic and stale-epoch rejections.

### Operations

- [ ] Clear detect → fence → promote → route → reconcile runbook.
- [ ] Manual and automated paths share a single source of truth.
- [ ] Owners/approvals/audits exist for promotions and restores.
- [ ] Dedicated failback plan instead of blindly flipping DNS.
- [ ] Chaos tests cover network partitions and old-region recovery.
- [ ] Actual RPO/RTO measured and drill lessons documented.

## 35. Self-Check Questions

**1. If Region B cannot ping A, does that prove A is dead?**  
No; it may be a network partition.

**2. Does switching DNS to B stop A from writing?**  
No; stale clients, open connections, and background jobs can still hit A.

**3. What is split-brain?**  
Multiple parties simultaneously acting as valid writers/leaders for the same data, creating conflicting write histories.

**4. How do fencing tokens help when A suffers a GC pause?**  
A wakes up with an old epoch and is rejected at the write boundary, even though its process is still alive.

**5. Is quorum sufficient if the database still accepts writes from the old writer?**  
No. Enforcement must exist where data is actually written.

**6. Which records can async replication lose?**  
Records acknowledged by the primary that have not yet replicated to the promoted region.

**7. Does synchronous replication always guarantee RPO=0?**  
You cannot infer that from the name alone; inspect commit mechanics, durability, and failover specifics.

**8. Does active-active mean both regions write to the payment ledger?**  
No. You can have active-active reads with single-writer writes; multi-writer requires dedicated design.

**9. Why is last-write-wins dangerous for inventory?**  
It can overwrite a confirmed reservation, violating fulfillment commitments.

**10. What should be done when A recovers after failing over to B?**  
Keep A fenced, sync/reconcile, and only transfer authority via a planned failback if necessary.

**11. Why does Payment need cross-region idempotency?**  
Retries to B can arrive after a successful charge in A whose record has not replicated yet.

**12. Does replication replace backup?**  
No; deletions/corruption can propagate via replication.

**13. If write authority is indeterminate during a partition, should both sides write?**  
No for data needing single-writer safety; pause writes instead.

**14. Why is testing a complete shutdown of A insufficient?**  
Because split-brain typically arises when A remains alive yet partitioned.

**15. When is failover genuinely complete?**  
When a single authority, routing, RPO/RTO, data correctness, and reconciliation satisfy business criteria—not just APIs returning 200.

## 36. References

- Google SRE Workbook — Disaster Recovery Planning: https://sre.google/workbook/disaster-recovery/
- Google SRE Book — Addressing Cascading Failures: https://sre.google/sre-book/addressing-cascading-failures/
- Martin Kleppmann — Designing Data-Intensive Applications: https://dataintensive.net/
- Kubernetes — Leases: https://kubernetes.io/docs/concepts/architecture/leases/
- Kubernetes — StatefulSets: https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/
- PostgreSQL — High Availability, Load Balancing and Replication: https://www.postgresql.org/docs/current/high-availability.html
- PostgreSQL — Continuous Archiving and Point-in-Time Recovery: https://www.postgresql.org/docs/current/continuous-archiving.html
- PostgreSQL — Replication Protocol: https://www.postgresql.org/docs/current/protocol-replication.html
- Apache Kafka — Documentation: https://kafka.apache.org/documentation/
- Microsoft — Compensating Transaction Pattern: https://learn.microsoft.com/en-us/azure/architecture/patterns/compensating-transaction
- AWS Well-Architected Reliability Pillar: https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/welcome.html

**Remember:** Safe multi-region failover requires **verifiable transfer of write authority**, **fencing the old writer**, validating data against **RPO**, maintaining cross-region **idempotency**, and reconciling side effects. Fast traffic switching cannot substitute for these guarantees; failback must likewise be a controlled authority transition.
