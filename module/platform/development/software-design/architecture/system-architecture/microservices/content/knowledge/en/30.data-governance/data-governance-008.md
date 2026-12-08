# Data Quality Reconciliation and Remediation Accountability

> **Topic:** Software Design · System Architecture · Microservices  
> **Domain:** Data Governance  
> **Focus:** Designing data quality rules, detecting and reconciling discrepancies across sources, assigning clear remediation accountability, and verifying outcomes without compromising business integrity.  
> **Scope:** Transactional databases, event-driven microservices, data pipelines, data warehouses, reports, and external systems.

## 1. Why Is Data Quality an Architectural Concern?

In a microservices system, the same business entity can appear across multiple representations:

- **Order Service** stores orders, payment status, totals, and outbox events.
- **Payment Service** stores transaction state, idempotency keys, and payment provider references.
- **Inventory Service** stores on-hand stock, reserved quantities, and reservation state history.
- **Fulfillment Service** stores shipments, handoff results, and returns.
- **Search/Reporting** builds materialized views, indexes, summary tables, or analytical datasets.
- **Data Warehouse** ingests via CDC, Kafka, batch ETL, and multiple source systems.

These copies or projections **are not always synchronized instantaneously**. Events can arrive late, arrive twice, drop temporarily, be applied out of version order, or data may be manually patched without emitting corresponding events.

Example:

~~~text
Order DB:    ORDER-1001, status=PAID, amount=590000 VND
Payment DB:  ORDER-1001, payment=SUCCEEDED, amount=590000 VND
Warehouse:   ORDER-1001, payment_status=PENDING
Dashboard:   Revenue has not included ORDER-1001 yet
~~~

At least three explanations exist:

1. The event has not yet reached the warehouse—still within **acceptable synchronization lag**.
2. The event arrived but failed processing—the warehouse genuinely lacks the record.
3. Two services interpret `PAID` and `SUCCEEDED` differently, breaking reporting mappings.

You cannot fix this by picking a random table and copying values over. You must know **which source is authoritative**, **how much lag is acceptable**, **what evidence proves a discrepancy**, and **who holds authority to decide the fix**.

> **Principle:** Reconciliation is the process of producing evidence of agreement or divergence across data representations; remediation is a decision constrained by ownership, consistency, security, and business consequences.

## 2. Foundational Terminology

| Term | Practical Definition |
|---|---|
| **Data quality (DQ)** | The degree to which data satisfies defined usage needs via measurable dimensions and rules |
| **Data contract** | Agreement on schema, semantics, quality, delivery timing, ownership, and change management between producers and consumers |
| **Reconciliation** | Comparing two or more datasets by key, timestamp, and business rules to surface differences |
| **Source of truth / System of record** | Authoritative source for a specific business fact within a defined scope |
| **Data lineage** | Provenance and transformation path: origin, intermediate steps, and downstream consumers |
| **Data owner** | Person/group accountable for dataset meaning, rules, and business decisions |
| **Data steward** | Operational/governance role defining rules, monitoring quality, and coordinating fixes |
| **Technical owner** | Team implementing and operating pipelines, schemas, APIs, databases, or tooling |
| **Data incident** | Situation where wrong, missing, stale, or untrusted data creates risk or breaches thresholds |
| **Remediation** | Action restoring quality: fixing sources, replaying events, backfilling, recomputing, offsetting entries, or cancelling errors |
| **Exception / discrepancy** | Identified divergence carrying an ID, evidence, impact scope, and resolution status |

**Data quality is not merely checking schema validity.** An `amount` field typed as non-null integer can still carry wrong units, be double-counted, or carry the wrong currency.

## 3. Six Common Data Quality Dimensions

### 3.1. Completeness

Is required data present? For instance, every paid order must have a payment reference or an explicit status explaining why one is absent.

~~~text
Completeness ratio
  = records passing completeness rule / records within inspection scope
~~~

Clearly define the **denominator**: include only completed orders, excluding drafts or pending orders that do not yet require references.

### 3.2. Accuracy

Do values reflect reality? Does the 590,000 VND amount in Order match the payment provider net of fees and refunds per business rules?

Accuracy typically requires **an external verification source beyond the record itself**. Two tables copying from the same buggy source match each other while still being wrong.

### 3.3. Consistency

Do related systems or fields obey shared invariants? Example:

~~~text
Order.status=PAID
  ⇒ a Payment exists with final outcome=SUCCEEDED
     or an acknowledged reconciliation/exception state
~~~

Invariants must account for intermediate states, refunds, chargebacks, and propagation windows rather than applying rigid rules blindly across all cases.

### 3.4. Timeliness / Freshness

Does data arrive at consumers fast enough? Operational reports might need 5-minute freshness, whereas month-end financial reports follow different schedules.

A record arriving 3 minutes late is normal under a 5-minute lag SLO; do not trigger a "mismatch" incident at second one.

### 3.5. Validity

Do values match contract types, domains, formats, ranges, and rules? For example, `currency` belongs to supported ISO currencies, `amount` uses contracted minor units, and `timestamp` is UTC with timezone offset.

### 3.6. Uniqueness

A payment attempt has a unique `provider_transaction_id` per provider and merchant account; `eventId` deduplicates deliveries. However, since one order can have multiple valid payment attempts, never demand `order_id` uniqueness inside an attempts table.

**Dimensions must align with usage**: never publish an aggregate "DQ=98%" dashboard when readers cannot tell which rules failed or who is affected.

## 4. Three Verification Layers: Pre-Write, In-Transit, and Post-Sync

Data protection requires defense in depth:

~~~text
Client / upstream
        |
        v
[Validation at write boundary]
  Schema, business rules, auth, uniqueness
        |
        v
Source of record (database)
        |
        v
[Outbox / CDC / event contract]
  Completeness, schema, delivery, idempotency
        |
        v
Consumer / projection / warehouse
        |
        v
[Reconciliation + quality monitoring]
  Freshness, counts, keyed comparisons, invariants
        |
        v
Incident / repair / verification
~~~

- **Prevention:** reject invalid data at write time and enforce database constraints.
- **Detection:** monitor delivery, lag, schema drift, row counts, and business invariants.
- **Correction:** resolve discrepancies via governed workflows while retaining evidence.

Downstream reconciliation **never replaces write-time validation**. Allowing APIs to persist negative amounts and then patching them daily with SQL wastes effort and creates unnecessary business damage.

## 5. Establishing Authority per Fact

An anti-pattern is declaring "Order DB is the source of truth for every field in an order." In practice:

| Fact | Likely Authoritative Source | Copies / Projections |
|---|---|---|
| Order items and price at purchase | Order domain | Reporting, search |
| Authorization/capture outcome | Payment ledger + external provider per contract | Order payment status, reporting |
| Current available inventory | Inventory domain | Product listing cache |
| Shipping status | Fulfillment / carrier integration | Order tracking UI |
| Customer email | Customer identity/profile domain | Order contact snapshot |
| Finalized revenue figures | Ledger/accounting per policy | BI dashboards |
| Feature configuration | Configuration management | Local config caches |

**Authority can depend on point-in-time and information type.** Order stores item prices at checkout as transaction evidence even after Product Catalog updates current prices. Never sync "latest price" backward into historical orders when invariants require locked prices.

For payments, a provider returning `AUTHORIZED` does not equal `CAPTURED`, and refunds alter net totals. Reconciliation rules must respect exact contractual state definitions.

### 5.1. Minimum ownership sheet

Every critical dataset should document:

~~~text
Dataset ID: order.transactions
Business owner: Order Domain Owner
Technical owner: Order Platform Team
Producer endpoint/event: Order API / OrderConfirmed v2
Consumers: Payment reconciliation, BI, customer portal
Source of truth: Order PostgreSQL + payment references
Critical fields: order_id, amount_minor, currency, status, updated_at
Freshness objective: <= 5 minutes for operational projection
Quality rules: uniqueness, valid status transition, referential integrity
Discrepancy owner: Order Data Steward / incident commander
Approved repair path: domain command or controlled backfill
Evidence retention: per approved policy
~~~

These values are **illustrative templates**; actual owners and SLOs must be confirmed by your organization.

## 6. Data Contracts: Stopping Semantic Drift Before It Breaks Data

A contract covers more than field names and types:

~~~yaml
dataset: payment-outcomes
version: 2
owner: payment-domain
primaryKey: [provider, provider_transaction_id]
fields:
  order_id:
    type: string
    required: true
  amount_minor:
    type: integer
    required: true
    semantic: integer amount in minor currency units
  currency:
    type: string
    required: true
  outcome:
    type: string
    enum: [AUTHORIZED, CAPTURED, FAILED, REFUNDED]
  occurred_at:
    type: string
    format: date-time
quality:
  uniqueKey: [provider, provider_transaction_id, outcome]
  freshnessSloMinutes: 5
  reconciliationOwner: payment-domain
~~~

This is an **illustrative contract document**, not mandatory syntax for a specific schema registry tool. In practice, distinguish payment transactions from event state transitions; an event's unique key may be `event_id`, while a single provider transaction undergoes multiple valid state transitions.

Contracts must specify:

- **Meaning:** `amount_minor` represents minor currency units, not formatted decimal currency.
- **Timezone:** whether `occurred_at` uses UTC or another zone, plus clock-skew handling.
- **Null semantics:** whether null means "absent," "unknown," or "not applicable."
- **Allowed state transitions:** `CAPTURED` can transition to `REFUNDED`, never arbitrarily back to `CREATED`.
- **Delivery semantics:** at-least-once delivery, duplicate handling, ordering expectations.
- **Change policy:** how schema and semantic breaking changes are announced, versioned, and migrated.
- **Owner:** who approves semantic changes and resolves exceptions.

Renaming `amount_minor` to `amount` remains risky if unit interpretation shifts; passing a schema parser does not prove semantic compatibility holds.

## 7. Reconciliation Must Compare the Right Scope and Timestamp

Reconciling without temporal context breeds false positives.

Example:

~~~text
10:00:00  Payment accepted
10:00:02  Payment committed
10:00:04  Payment event published
10:00:20  Order projection updated
10:01:00  BI dashboard refreshed
~~~

At 10:00:03, Order not yet showing Payment success **can be completely normal** while the event is still in flight, rather than a data error.

Design must account for:

- **Allowed propagation lag** per projection.
- **Watermark:** the event boundary the pipeline has processed per explicit semantics.
- **Processing time vs. event time:** when the business event occurred vs. when the message was processed.
- **Late-arrival window:** how long late events remain acceptable.
- **Clock skew:** system clocks across nodes are never perfectly synchronized.
- **Business cut-off:** end-of-day / reconciliation boundary by timezone and rule version.
- **Correction window:** when a discrepancy is old enough to open a ticket or remediate.

Never join tables across replicas at `NOW()` expecting instant equality. Pick an **as-of point** or **eligible closed time window** suited to each pipeline.

## 8. Two Reconciliation Modes: Aggregate and Keyed

### 8.1. Control totals / aggregate reconciliation

Compare counts, amount sums, successful transaction counts, and breakdowns by currency/date/provider:

~~~text
Payment provider settlement batch:
  count=10,000
  sum=5,400,000,000 VND

Internal ledger expected settlement:
  count=9,998
  sum=5,399,400,000 VND

Difference:
  count=2
  amount=600,000 VND
~~~

Control totals are cheap and reveal **scope**. However, matching totals do not prove individual rows match: a +100,000 surplus on one transaction and -100,000 deficit on another cancel out.

### 8.2. Record-level / keyed reconciliation

Use stable business keys such as `provider_transaction_id + merchant_account + currency + event_type` by design to detect:

- Missing in source A.
- Missing in source B.
- Present in both, but amount or status differs.
- Unexpected duplicate unique keys.
- Same ID assigned to different tenants/providers.
- Records inside an immature window not yet ready for judgment.

**Combine both:** aggregates rapidly detect anomalies; keyed comparisons pinpoint affected records and repair paths.

### 8.3. Sampling does not replace exact reconciliation

Sampling helps spot systemic issues early on huge datasets or check latency/security, yet one rare bug on a payment ledger still causes real loss. For financial / high-integrity flows, enforce **full comparisons** or proofs via partitions, hashes, and control totals per obligations and measurement capacity. Never declare "zero discrepancies" based on a small random sample.

## 9. Reconciliation Keys Must Be Stable and Business-Meaningful

Common keys:

- Order: `order_id` within tenant/namespace scope.
- Payment: `provider, merchant_account, provider_transaction_id`.
- Payment attempt: `payment_attempt_id` or scoped idempotency key.
- Outbox event: `event_id`.
- Inventory reservation: `reservation_id + product/warehouse` if domain requires.
- Invoice: `invoice_number + legal_entity + tax_jurisdiction` per business rules.
- Warehouse event: `source_system + source_id + version`.

Never match solely on customer names or approximate timestamps except as a human-reviewed **candidate matching** step with confidence scores—never as automated proof.

An `order_id` can collide across tenants unless globally unique; scope joins properly, such as `tenant_id, order_id`.

**Missing stable keys is a source-architecture defect**, not something to "patch" quietly via fuzzy matching in the data warehouse without documenting the risk.

## 10. Discrepancy Types and Classification

| Illustrative Code | Meaning | Initial Triage Direction |
|---|---|---|
| **MISSING_IN_TARGET** | Record exists in source, missing in projection/consumer | Check lag, CDC, DLQ, and backfill |
| **ORPHAN_IN_TARGET** | Target holds record lacking matching source | Check tombstones, restores, bad imports |
| **VALUE_MISMATCH** | Amount, currency, or business field differs | Verify source of truth and transformations |
| **STATUS_MISMATCH** | Business states disagree | Inspect workflow, in-flight windows, state machine |
| **DUPLICATE_KEY** | Expected-unique identifier appears multiple times | Check retries, idempotency, constraints |
| **LATE_DATA** | Data arrived past SLO | Check queues, batches, watermarks |
| **INVALID_REFERENCE** | Referenced relation missing | Check joins, deletes, transactions/outbox |
| **SCHEMA_DRIFT** | Producer altered schema/type/semantics | Compare contract/version and deployments |
| **RECONCILIATION_GAP** | Unable to compare due to missing data/credentials | Mark `UNKNOWN`, never report `PASS` |
| **AUTHORIZATION_ERROR** | Data leaked or written under wrong privileges | Coordinate Security/Privacy incident response |

An `UNMATCHED` status is not automatically an `ERROR`. Separate **pending due to expected lag** from **confirmed discrepancy**. An in-flight transaction may simply need rechecking two minutes later.

## 11. SQL Example: Reconciling Source and Projection Tables

Suppose two tables `source_orders` and `reporting_orders` live in a test or authorized reconciliation environment. Both share the key `tenant_id, order_id` and sit at a closed cutoff point.

~~~sql
SELECT
    COALESCE(s.tenant_id, r.tenant_id) AS tenant_id,
    COALESCE(s.order_id, r.order_id) AS order_id,
    s.status AS source_status,
    r.status AS reporting_status,
    s.amount_minor AS source_amount,
    r.amount_minor AS reporting_amount,
    CASE
        WHEN s.order_id IS NULL THEN 'MISSING_IN_SOURCE'
        WHEN r.order_id IS NULL THEN 'MISSING_IN_TARGET'
        WHEN s.status IS DISTINCT FROM r.status
             OR s.amount_minor IS DISTINCT FROM r.amount_minor
          THEN 'VALUE_MISMATCH'
        ELSE 'MATCH'
    END AS reconciliation_result
FROM source_orders s
FULL OUTER JOIN reporting_orders r
  ON s.tenant_id = r.tenant_id
 AND s.order_id = r.order_id
WHERE s.order_id IS NULL
   OR r.order_id IS NULL
   OR s.status IS DISTINCT FROM r.status
   OR s.amount_minor IS DISTINCT FROM r.amount_minor;
~~~

**Critical assumption:** Both tables have unique keys per tenant/order and identical amount semantics. If either table has duplicates, a `FULL OUTER JOIN` multiplies rows and skews results. Check uniqueness first. The query uses `IS DISTINCT FROM`, supported in PostgreSQL; adapt syntax for other DBMSs.

**Never run this comparison directly across two large production databases** via unbounded full-table copies. Partition by time, use streaming/CDC snapshots, read replicas, or dedicated reconciliation stores with resource and privilege controls.

### 11.1. Check for duplicates before joining

~~~sql
SELECT tenant_id, order_id, COUNT(*) AS cnt
FROM reporting_orders
GROUP BY tenant_id, order_id
HAVING COUNT(*) > 1;
~~~

Duplicate rows test a modeling assumption, though the cause might simply be that `reporting_orders` is an **event history** rather than a current-state projection. Never delete "duplicates" blindly if the domain permits multiple versions.

### 11.2. Time-windowed aggregate checks

~~~sql
SELECT DATE(event_time) AS event_day,
       COUNT(*) AS records,
       SUM(amount_minor) AS sum_amount_minor
FROM payment_settlements
WHERE event_time >= TIMESTAMP '2026-11-01 00:00:00'
  AND event_time <  TIMESTAMP '2026-11-02 00:00:00'
GROUP BY DATE(event_time);
~~~

Timestamps must be interpreted in a consistent designated timezone across sources; in PostgreSQL, watch `timestamptz` session timezone settings. Sum `amount_minor` **per currency**—never add VND and USD together as a single number.

## 12. Distinguishing Current State from Event History

A current-state table holds one row per order:

~~~text
orders:
ORDER-1001 | PAID | updated_at=10:05
~~~

Whereas event history holds:

~~~text
ORDER-1001 | OrderCreated     | 10:00
ORDER-1001 | PaymentRequested | 10:01
ORDER-1001 | PaymentSucceeded | 10:04
ORDER-1001 | OrderPaid        | 10:05
~~~

Comparing row counts across these two models is a **modeling mistake**. Reconciliation must know whether **a dataset represents a state snapshot or a log of transitions**.

For current-state projections, rebuild by folding events in version/order sequence. For audits/ledgers, historical entries are normally append-only—**never overwrite** them merely to "look like" current state.

The **source of truth** itself can be a state machine and ledger events rather than a single `latest_status` column.

## 13. Event-Driven Consistency: CDC, Outbox, Inbox, and Deduplication

A common flow:

~~~text
Order transaction
    |
    +--> update orders
    +--> insert outbox_event (same transaction)
    |
    v
Outbox relay / CDC
    |
    v
Kafka topic
    |
    v
Consumer (idempotent)
    |
    +--> inbox/dedup record
    +--> update materialized view
    |
    v
Reporting projection
~~~

Failure points and evidence to measure:

- Outbox row committed yet unpublished.
- Relay published successfully yet crashed before marking, triggering redelivery.
- Consumer received twice without deduplication logic.
- New event schema version fails parsing.
- Consumer committed offsets before durable projection updates.
- DLQ holds errored events, delaying reporting.
- Out-of-order events or skipped aggregate versions.

**At-least-once delivery routinely generates duplicates.** Never assume two event deliveries represent two real business transactions. Reconcile using **event IDs and processing outcomes** paired with state/ledgers.

### 13.1. Idempotent consumer

A proper handler typically:

1. Begins a consumer data transaction.
2. Attempts to insert `processed_event_id` under a unique constraint.
3. If already processed, exits cleanly.
4. If new, updates the projection and commits in the same transaction.
5. Acks the broker only after commit per contract.

If projection DB and dedup store cannot share a transaction, mitigate partial failures accordingly. **Never store only an in-memory `seenIds` set** and hope restarts or scaling never cause duplicates.

## 14. Watermarks and Reconciliation Windows Under Eventual Consistency

To curb false alarms, structure rules as:

~~~text
Source event happened at T0
Allowed propagation lag: 5 minutes
Reconciliation eligibility: T0 + 5 minutes + safety margin
After eligibility:
  - if target still absent → open discrepancy
  - if target present but changed value → compare semantics/version
~~~

Since `T0` may come from an untrusted producer clock, combine **event time, committed log position/LSN, broker timestamps, and processing watermarks**. In stream processing, a **watermark** is the engine's progress estimate per its semantics, not an absolute guarantee that all late events have arrived.

When reconciling two distinct pipelines, compare only data within the window **both pipelines have reliably processed up to**. If Pipeline A reached 10:00 while Pipeline B reached 10:15, comparing up to 10:15 creates artificial mismatches.

Expose `data_as_of`, `processing_watermark`, and `last_successful_sync` in reports so consumers understand data freshness.

## 15. Payment Reconciliation: Never Handle Money by Blindly Copying State

Simplified flow:

~~~text
Order O1001 created, amount=590000 VND
        |
        v
Payment attempt P901 initiated (idempotency key K)
        |
        v
Payment provider authorized/captured
        |
        v
Payment ledger records final outcome
        |
        v
Order projection becomes PAID
        |
        v
BI revenue recognition per accounting policy
~~~

A discrepancy:

~~~text
Order:    status=PAYMENT_PENDING
Payment:  status=CAPTURED, amount=590000
Provider: transaction=CAPTURED
~~~

Remediation steps:

1. Identify payment transaction/reference and idempotency key.
2. Query the provider via reconciliation API within permission and rate limits.
3. Inspect the Payment ledger, webhook deliveries, inbox/outbox, and consumer offsets.
4. Confirm Order can transition `PENDING → PAID` per state machine, checking for refunds, chargebacks, or duplicates.
5. Issue an audited **domain reconciliation command** or safe idempotent event replay—never edit a reporting column to mask the bug.
6. Verify Order view, ledger, outbox, reporting, and audits afterward.
7. If already refunded, the simple rule `CAPTURED ⇒ PAID` may no longer hold; examine timelines and terminal states.

**Never initiate a second payment charge just to make two tables show matching transaction counts.** On ambiguous outcomes, **lookup/reconcile before retrying**. Payment discrepancies affect real money and accounting obligations; require proper business-role approvals.

## 16. Inventory and Reservation Reconciliation

Common quantities:

~~~text
on_hand         = physical / recorded stock
reserved        = validly reserved stock
available       = on_hand - reserved - policy-defined adjustments
~~~

Example:

~~~text
Inventory DB:
  on_hand=100, reserved=30, available=70

Order projection:
  35 units marked RESERVED

Discrepancy candidate: 5 units
~~~

Do not rush to raise `reserved` to 35 because:

- Five orders may have cancelled and Order hasn't processed the release event yet.
- Another warehouse may track separate stock.
- Reservation events may be delayed.
- Cart reservation TTLs expired while Order projection has not refreshed.
- The two sources use **different time cutoffs**.

Proper reconciliation filters by `reservation_id`, SKU, warehouse, status, TTL, quantity unit, event version, and terminal state past allowed lag. Inventory adjustments impacting sellable stock must follow business policy with audits—never run silent SQL UPDATEs.

## 17. Data Warehouses and Reporting: Rebuild Rather Than Patch Manually

Warehouses hold **derived data** from transactional DBs/events. When an ETL partition breaks, **deterministic replay/backfill** beats manually editing 500 rows.

Example:

~~~text
Payment DB (source of truth)
       |
       v
CDC / export with stable checkpoint
       |
       v
Staging raw events
       |
       v
Transform + deduplicate + business mapping
       |
       v
Fact table daily_payment
       |
       v
Dashboard
~~~

When a dashboard misses transactions:

1. Isolate the divergent **partition/window** via control totals.
2. Inspect CDC checkpoints, raw ingest, and transform errors.
3. Find root cause: missing events, bad mappings, timezones, or schema drift.
4. Prepare a strictly scoped, **idempotent** backfill job.
5. Use staging/shadow tables or atomic partition swaps where technically supported.
6. Re-verify counts, sums, unique keys, and invariants before and after.
7. Update `data-as-of`, job ID, and lineage so dashboard users know what changed.

**Never patch derived data manually without fixing the pipeline**: the next scheduled run will reintroduce the bug, or reports become untraceable.

## 18. Reconciling Master / Reference Data

A customer may have records across CRM, Auth Service, and Billing. Fields like `email`, `legal_name`, `billing_address`, and `tax_id` carry distinct ownership and effective dates.

Scenarios:

- One customer receives two customer IDs from duplicate onboarding.
- Current billing address differs from the snapshot printed on an issued invoice.
- A legal name change takes effect only on a future date.
- CRM updates email while Auth waits for email verification.

Apply **entity resolution** with confidence scores and human review for risky merges—never automatically merge two people purely on matching names/emails. Merging IDs requires durable mappings, event history, access control alignment, and policy-compliant undo capability.

**Never rewrite historical documents** that must preserve point-in-time values; fields carry different **temporal semantics**.

## 19. Designing Verifiable DQ Rules as Contracts

A rule should capture these attributes:

~~~yaml
ruleId: PAYMENT_CAPTURED_HAS_PROVIDER_REF
dataset: payment.transactions
owner: payment-domain
dimension: completeness
description: Captured payment must have provider reference
scope:
  statuses: [CAPTURED]
  environments: [production]
  exclude:
    - legitimate-migration-window
severity: critical
evaluation:
  cadence: every_5_minutes
  consistencyWindowMinutes: 10
  expectedViolations: 0
actions:
  onFailure: open_reconciliation_case
  automaticMutation: false
~~~

This conceptual configuration is **not a mandatory schema for a specific tool**. Rules need:

- **Rule version** and effective date.
- **Dataset owner** and technical rule maintainer.
- Tested **query/check implementation**.
- Accurate **population and denominator**.
- **Lag tolerance** before declaring failure.
- **Thresholds** mapped to business impact.
- **Severity** paired with failure actions.
- Safe **evidence** and retention.
- **Exception processes** with owners and expirations.
- **Rollback/remediation policies**.

Ownerless rules fire alerts nobody acts on. Poorly scoped rules turn valid edge cases into noisy incidents, training teams to ignore alerts.

## 20. Measuring DQ: Error Rates, Lag, Coverage, and Business Impact

A dashboard can surface:

| Metric | Meaning |
|---|---|
| **DQ pass rate per rule** | Share of rows/partitions passing a specific check |
| **Open discrepancy count** | Unresolved discrepancies by severity and owner |
| **Age of oldest discrepancy** | Longest-lived unresolved divergence |
| **Freshness lag** | Source-to-consumer propagation time |
| **Missing event/record count** | Records missing past the allowed lag window |
| **Duplicate rate** | Share of records violating contract unique keys |
| **Reconciliation coverage** | Share of datasets/partitions actively checked |
| **MTTD** | Mean time to detect data incidents |
| **MTTR** | Mean time to resolve/recover, clearly defined |
| **Repair recurrence** | Discrepancies reappearing after fixes |
| **Business impact** | Customers, orders, or monetary exposure per policy |

Never collapse all rules into one **single quality score** that hides a critical payment failure behind thousands of valid catalog rows. Group by **criticality**, dataset, contract, and consumer purpose.

### 20.1. Data SLO examples

~~~text
Operational Order Projection:
  99.9% eligible orders reflected within 5 minutes
  100% confirmed paid orders have traceable payment reference
  No duplicate settlement key in financial ledger

Daily Finance Report:
  publish by 08:00 local time after cut-off and reconciliation
  all report partitions have reconciliation evidence
  any unresolved material discrepancy requires approved exception
~~~

These targets are illustrative; **eligible**, **confirmed**, **material discrepancy**, and cutoffs must be explicitly defined in contracts. Otherwise, 99.9% can be interpreted inconsistently across teams.

## 21. RACI: Who Is Accountable When Bad Data Appears?

During incidents, teams often argue "should the data team fix it or the service team?" Define roles upfront.

Illustrative assignment:

| Activity | Data Owner | Technical Owner | Data Steward | SRE/Platform | Security/Compliance |
|---|---|---|---|---|---|
| Define business invariants | A | C | R | I | C when sensitive |
| Write/maintain DQ checks | C | R | A/C | C | I |
| Operate pipelines/alerts | I | R | A/C | R/C | I |
| Designate source of truth | A | C | R | I | C when needed |
| Approve critical business data fixes | A | R/C | C | I | C per policy |
| Execute technical backfills | I | R | A/C | C | I |
| Recover infra/storage | I | C | I | A/R | C |
| Approve sensitive-data exceptions | C | C | R | I | A per policy |

**R = Responsible (executes), A = Accountable (final decision authority), C = Consulted, I = Informed.** This table illustrates one model where multiple organizational roles may collaborate; for any specific decision, designate **one clear accountable point of contact**.

Role distinctions:

- **Business/Data Owner:** decides canonical meaning, accepts data loss, or approves adjustment entries.
- **Technical Owner:** fixes code, pipelines, schemas/connectors, and executes safe remediation.
- **Data Steward:** coordinates cases, governs rules/evidence, and verifies closure.
- **SRE/Platform:** manages capacity, infrastructure, brokers, storage, and observability.
- **Security/Privacy/Compliance:** leads when discrepancies involve data leaks, access violations, retention mandates, or audits.

**Never let developers or data engineers edit ledgers or authoritative sources simply because they hold DB privileges.** Technical execution ability and business approval authority are separate things.

## 22. Pinpointing Responsibility: Producer, Transport, and Consumer

A missing record in the data warehouse can stem from any link in the chain:

~~~text
Producer → Outbox → CDC/Relay → Broker → Consumer → Warehouse
     A          B         C          D        E         F
~~~

Evidence-based triage:

1. **Producer:** did the source persist the transaction per domain invariants?
2. **Outbox:** was the event row committed atomically with the transaction?
3. **Relay:** was the event emitted with matching offsets/metadata?
4. **Broker:** did the topic/partition store the event and allow consumer reads?
5. **Consumer:** did it receive, parse, deduplicate, and commit to target?
6. **Warehouse:** are mappings, partitioning, merges, and materialized views accurate?

Remediation responsibility normally aligns with **where the root failure occurred**:

- Producer wrote bad business values → producer/domain owner fixes.
- Relay dropped publishing → integration/platform owner restores delivery.
- Consumer dropped fields on version upgrade → consumer owner fixes mapping/backfill.
- Warehouse transform used wrong timezone → analytics/transform owner fixes and recomputes.
- Ambiguous contract → data owner + producer/consumer jointly align and update contract.

**The team detecting an error is not automatically the team fixing it.** A data platform team may raise alerts without holding authority to alter payment ledgers.

## 23. Workflow for Handling a Discrepancy from Detection to Closure

~~~text
Detection
   |
   v
Classify (rule, dataset, severity, scope, age)
   |
   v
Check freshness/lag window
   |           |
   | pending   | confirmed
   v           v
Recheck later  Open case with evidence
                   |
                   v
             Identify owners
                   |
                   v
             Investigate lineage
                   |
                   v
             Propose remediation
                   |
                   v
             Approval / risk review
                   |
                   v
             Execute safe repair
                   |
                   v
             Independent verification
                   |
                   v
             Close + root cause action
~~~

Every case should record:

- **Case ID** and detection rule/version.
- Dataset, tenant/currency scope, affected time window, record keys.
- First seen, last checked, watermark/as-of time.
- Expected value, observed value, and **authoritative proof source** (not guesses).
- Severity, business impact, records/amount at risk.
- Assigned owner, technical owner, approver.
- Root-cause hypothesis and per-layer evidence.
- Remediation plan, blast radius, rollback/compensation.
- Execution ID, verification outcome, and closure timestamp.

This is a **data-remediation workflow**, not QA metadata for creating documentation.

## 24. Discrepancy States Must Be Transparent

Pragmatic lifecycle:

~~~text
DETECTED
   |
   +--> PENDING_PROPAGATION
   |       |
   |       +--> RESOLVED_BY_NORMAL_SYNC
   |       +--> CONFIRMED
   |
   +--> CONFIRMED
           |
           +--> INVESTIGATING
           |
           +--> AWAITING_APPROVAL
           |
           +--> REPAIR_IN_PROGRESS
           |
           +--> VERIFYING
           |
           +--> RESOLVED
           |
           +--> ACCEPTED_RISK / DEFERRED (owner, expiry, reason)
~~~

If checks cannot run due to expired credentials, never transition cases to `RESOLVED`. Use `UNKNOWN`/`BLOCKED_VERIFICATION` and alert on lost observability.

Prevent a single record from having two conflicting repair cases simultaneously using serialization, locks, or workflow coordination.

## 25. Choosing Remediation by Source and Risk Level

| Discrepancy Type | Appropriate Remediation | Avoid |
|---|---|---|
| Consumer missed event | Replay from checkpoint/offset with idempotent handler | Patching projection without capturing cause |
| Stale materialized view | Recompute/backfill partition | Unrepeatable row-by-row updates |
| Producer validation bug | Fix validation + migrate/correct data with approval | Only adding a filter in the warehouse |
| Duplicate event delivery | Dedup/inbox + audit side effects | Randomly deleting valid records |
| Wrong ledger entry | Accounting reversal/adjustment per policy | Overwriting history without audit |
| Currency/amount unit mismatch | Fix contract/mapping and rerun transforms | Unscoped `× 100` updates on production |
| Missing object attachments | Restore objects from source/backups, check checksums | Marking present while files remain missing |
| Wrong customer merge | Domain-reviewed split/undo mapping | Automated fuzzy re-merging |
| Backup/restore divergence | Reconcile to recovery point | Infinite replay of all events |

Fix **root causes first**, then repair affected data and verify. Fixing data while buggy code keeps running guarantees recurrence.

## 26. When Is Automated Remediation Safe?

**Auto-remediation** is appropriate when correctness is provable, side effects are safe, and operations are idempotent.

Candidates for automation:

- Rebuilding search indexes from a verified source of truth.
- Replaying missed events using `eventId` dedup and bounded retries.
- Refreshing derived caches or materialized views from a valid snapshot.
- Retrying ingestion of an ETL partition with no external side effects beyond derived data.
- Quarantining invalid records before they enter serving tables.

Examples requiring human approval or specialized workflows:

- Modifying a Payment ledger or marking amounts paid/unpaid.
- Merging or splitting customer profiles.
- Deleting or redacting personal data.
- Altering accounting, tax, or credit-limit records.
- Rewriting historical events impacting multiple consumers.
- Adjusting inventory counts tied to physical shipments.

Never let a system blindly pick "latest timestamp wins" when sources hold **different semantics**.

### 26.1. Minimum conditions for auto-repair

~~~text
Known source of truth?
Deterministic transformation?
Clear target scope?
No unreviewed external side effect?
Idempotent and retry-safe?
Can record before/after evidence?
Can verify independently?
Has rate limit, dry run, rollback/compensation?
If any critical answer is NO → manual approval / escalation
~~~

A service account having privilege to execute a job does not make that job authorized to approve business mutations.

## 27. Remediation Needs Idempotency, Checkpoints, and Repeatability

A backfill job can restart, retry after timeouts, or be re-invoked by orchestrators. Include:

- **Idempotency key:** e.g., `repair_case_id + target_record_id + rule_version` per design.
- **Scoped checkpoints:** track progress per partition/offset/batch.
- **Expected version:** optimistic concurrency prevents clobbering newer updates.
- **Before-images / change logs:** record applied adjustments where policy permits.
- **Dry runs:** count and preview affected sums/records before mutating.
- **Rate limiting:** prevent backfills from overwhelming DBs or producers.
- **Atomicity:** commit in bounded batches rather than one massive transaction.
- **Partial failure handling:** pause, resume, or roll back/compensate per policy.
- **Audit:** record actor, reason, payload hash, timestamps, and outcomes.

**Retry-safe does not mean side-effect-free.** An email may have sent right before a caller timed out; retrying without deduplication sends duplicates.

## 28. PostgreSQL Example: Repairing a Projection from the Authoritative Source

Suppose `orders_projection` is rebuildable derived data while `orders_source` is the source of truth, sharing normalized versions and unique keys. Controlled technical repair:

~~~sql
-- Illustrative example for test environments only.
-- Production requires dry runs, appropriate backups/snapshots, and approvals.
BEGIN;

UPDATE orders_projection p
SET status = s.status,
    amount_minor = s.amount_minor,
    source_version = s.version,
    refreshed_at = CURRENT_TIMESTAMP
FROM orders_source s
WHERE p.tenant_id = s.tenant_id
  AND p.order_id = s.order_id
  AND p.source_version < s.version
  AND p.order_id IN ('ORDER-1001', 'ORDER-1002');

-- Inspect affected row counts, constraints, and expected impact.
-- COMMIT only after verifying per approved procedures.
ROLLBACK;
~~~

Ending with `ROLLBACK` avoids providing copy-paste SQL that directly mutates real data. Guarding with `source_version` stops stale snapshots from overwriting newer projections, though you must still handle deletes/tombstones rather than only updating existing rows.

In production, prefer running **standard pipeline rebuilds/backfills** to preserve lineage and transformation versions rather than manual SQL whenever possible. For ledgers or sources of truth, direct SQL UPDATEs are usually inappropriate; use governed **domain commands, reversals, or correction events**.

### 28.1. Why not unconditional MERGE/UPSERT?

If source copies involve deleted records, tombstones may be needed. If `source_version` is not strictly monotonic, latest-timestamp-wins can pick wrong values. If consumers trigger side effects on insert, raw database UPSERTs bypass business hooks. Understand the domain model before picking a repair mechanism.

## 29. Repair via Domain APIs/Commands Instead of Direct DB Edits

For critical business sources, a **reconciliation command** is often the right path:

~~~text
Reconciliation Operator
        |
        | approved correction case
        v
Payment Domain API
        |
        +--> validate state transition
        +--> check provider transaction status
        +--> enforce idempotency
        +--> write audit + ledger adjustment
        +--> append outbox event
        |
        v
Consumers update projections
~~~

Benefits:

- Preserves invariants and authorization.
- Emits events so downstream projections resync cleanly.
- Leaves audit trails and reversible business operations.
- Respects designed integration hooks.

Limitation: single-record API commands can be too slow for millions of rows. For bulk fixes, build **batched domain processing** honoring invariants and checkpoints rather than opening unrestricted SQL UPDATEs.

## 30. Root Cause Analysis: Fixing Data and Fixing the System Are Two Tasks

Closing a discrepancy case does not mean the underlying bug is gone. Distinguish:

- **Data correction:** restoring affected datasets to accurate state.
- **System correction:** fixing code, contracts, pipelines, permissions, or processes causing the bug.
- **Detection improvement:** adding rules/alerts to catch regressions earlier next time.
- **Prevention:** DB constraints, transactional outboxes, schema evolution plans, idempotency.
- **Operational improvement:** runbooks, ownership, observability, replay capacity.

Suppose a consumer dropped `currency` after an event schema change. Merely backfilling data leaves the door open for the next deployment to fail identically. Long-term fixes include **contract tests** for event versions, migration policies, and alerts on quarantined events.

Postmortems should describe **systemic conditions enabling the failure**, not blame individuals—while still assigning **clear owners and approvers** for execution and accountability.

## 31. Architecture of a Reconciliation Service

Reference architecture:

~~~text
Sources: DB snapshots / CDC / API / object manifests
                         |
                         v
              Extract with watermarks
                         |
                         v
               Normalization layer
          - units, timezone, keys
          - contract/schema version
                         |
                         v
               Reconciliation engine
          - aggregate control totals
          - keyed compare/invariants
          - late-arrival allowance
                         |
             +-----------+-----------+
             |                       |
           MATCH                 DISCREPANCY
             |                       |
             v                       v
       Evidence store        Discrepancy registry
                                     |
                                     v
                              Owner / triage
                                     |
                                     v
                         Approved repair workflows
                                     |
                                     v
                           Independent verification
                                     |
                                     v
                           Audit + scorecards
~~~

### 31.1. Separating control plane and data plane

**Control plane:** rule registry, ownership, schedules, thresholds, policies, approvals, exception lifecycles.

**Data plane:** extract jobs, watermark tracking, keyed comparisons, sampling/exact scans, backfills/replays, verification.

This separation stops anyone from casually editing a production rule while triggering high-privilege batch data mutations simultaneously. Enforce versioned configuration and approvals.

### 31.2. Do not turn the reconciliation store into a new source of truth

The registry needs **keys, sufficient evidence, outcomes, and workflow states**. Avoid duplicating full PII or payment details into quality tooling unnecessarily. Store hashes/references and trace back to authoritative sources via authorized access.

## 32. Optimizing Reconciliation on Large Datasets

You cannot full-scan billions of transactions on the production primary every minute. Strategies:

1. **Partition by event/business date**, tenant/tier, or domain boundary.
2. **Incremental reconciliation** via checkpoints/CDC positions.
3. **Control totals** to flag suspicious partitions for targeted drill-down.
4. **Chunked keyed comparisons** with bounded memory.
5. **Hashes / Merkle-style digests** to narrow search scope, with strict canonicalization and collision awareness.
6. **Read replicas/snapshots** or isolated compute to shield OLTP.
7. **Rate-limit** queries, cap concurrency/timeouts, and avoid long table locks.
8. **Persist reconciliation runs** with input snapshot IDs, rule versions, and results.
9. **Deterministic reruns** when fixing rule bugs or waiting out delayed data.
10. **Windowed backfills** saving progress for safe resumption.

**Hash equality** over canonicalized data strongly signals dataset parity; however, if canonicalization omits a vital field, hashes match while business data diverges. Define field sets, sorting, null semantics, and encoding carefully.

## 33. Queries Must Never Overload Sources

A data quality job can degrade the source database if it runs a `FULL OUTER JOIN` over hundreds of millions of rows during peak traffic.

Safeguards:

- Index join keys and time partitions.
- Avoid holding long transaction snapshots that block vacuum/retention.
- Scope scans with explicit as-of boundaries.
- Enforce query timeouts and parallelism caps.
- Monitor CPU, I/O, locks, replication lag, and connection pools.
- Avoid unbounded memory-heavy joins in CDC streams.
- Offload large comparisons to analytical compute where suitable.
- Automatically throttle or pause when production saturation rises.

**Quality control needs a resource budget** like any other workload. A reconciliation job causing a production outage defeats data governance.

## 34. Data Observability: Catching Divergence Before Customer Tickets

Pipeline observability should track:

~~~text
source_committed_records_total
outbox_pending_events
cdc_source_lag_seconds
broker_consumer_lag
dead_letter_messages_total
transform_rejected_records_total
projection_freshness_seconds
reconciliation_eligible_records
reconciliation_mismatch_records_total
reconciliation_last_success_timestamp
remediation_cases_open
remediation_case_age_seconds
repair_verification_failures_total
~~~

These are **illustrative metric names** to map onto your instrumentation stack. Restrict labels to `service`, `dataset`, `rule`, `severity`, `environment`—never put `order_id` or `trace_id` into metric labels due to cardinality explosions.

Alerts must distinguish:

- **Confirmed mismatch:** past propagation window and verified by rule.
- **Lag/backlog:** delayed data still within tolerance.
- **Unknown quality:** job failed to run, lost permissions, or missed a source.
- **Rule regression:** rule version changed and flagged an unexpected spike.
- **Repair failure:** remediation job or post-repair verification failed.

**No alerts does not mean healthy data** if the monitoring job itself is down. Dashboards must display `last checked`, `coverage`, and `evidence freshness`.

## 35. SLOs and Error Budgets for Data Quality

SLOs measure what users actually rely on.

Operational projection example:

~~~text
SLI = % of eligible Order events appearing in reporting
      within 5 minutes of source commit

SLO = >= 99.9% over a rolling 30-day window

Error budget = allowable shortfall before halting risky
               deploys, draining backlogs, or improving
               pipeline reliability
~~~

Clarify carefully:

- Which events count as eligible?
- Does event time measure from source commit or broker receipt?
- How does the denominator handle source outages?
- Are duplicate deliveries counted extra?
- When a correction event arrives, did the prior state count as a violation?
- Do legally/financially critical subsets carry **zero tolerance** or separate processes?

A 99.9% freshness SLO **never excuses dropping a high-value payment transaction**. Combine **percentage SLIs, business impact thresholds, and strict invariants**.

## 36. Actionable Data Quality Scorecards

A per-dataset scorecard might look like:

| Dataset | Freshness | Completeness | Keyed Match | Open Critical | Owner |
|---|---|---|---|---|---|
| Order projection | Per SLO | Per rule | Per closed window | Case count | Order team |
| Payment ledger reporting | Per settlement cycle | Per provider refs | Per batch IDs | Case count / amount | Payment/Finance |
| Inventory reservation view | Per reservation TTL | Per SKU/warehouse | Per reservation IDs | Case count | Inventory team |
| Customer identity mapping | Per verification rules | Per field semantics | Per canonical ID | Case count | Identity team |

**Never report GREEN if reconciliation could not run.** Missing sources or failed jobs must display `NO DATA` / `UNKNOWN` with last check time, distinct from "0 discrepancies."

Scorecards should permit authorized drill-down into exception IDs and lineage without exposing PII or raw payment data publicly.

## 37. Incident Severity Based on Business Impact

Triage tiers:

- **P0/P1:** bad financial data causing wrong charges/payouts, cross-tenant leaks, loss of source of truth, compliance breaches, or halting core operations.
- **P2:** missing/late data breaking operational dashboards or affecting customer cohorts with bounded workarounds.
- **P3:** quality issues without direct customer impact, scheduled in backlog.

This is an **illustrative classification**, not a replacement for organizational severity policies. Evaluate:

~~~text
severity = f(
  domain criticality,
  affected users/transactions,
  monetary exposure,
  data loss/privacy risk,
  age and propagation,
  ability to recover,
  regulatory obligations
)
~~~

Never rank solely by row count: **one** corrupted payment ledger entry can be far more severe than millions of analytics rows delayed by minutes.

The incident commander coordinates recovery while the data owner approves semantics/adjustments per policy. Any decision to "temporarily accept a discrepancy" must be explicitly logged.

## 38. Approvals, Audit Trails, and Segregation of Duties

For high-impact corrections:

1. Proposer documents the mismatch, sources, and proof of expected state.
2. Authorized business owner approves the **expected state / correction intent**.
3. Technical owner prepares the migration/backfill command, dry run, and impact estimate.
4. Independent peer/team review occurs when required by policy.
5. Execution runs under a least-privilege identity inside an approved change window.
6. Outcomes are **re-validated** by an independent rule.
7. Case logs actor, approver, timestamps, before/after hashes, record counts, job ID, and rollback plan.
8. System fixes generate RCA tickets tracked to closure.

**Audit logs must be append-only/tamper-evident by design**, with scoped read permissions and proper retention. Never let the actor modifying records delete the adjustment trail.

For ledgers, prefer **reversal/adjustment entries** over overwriting original entries, subject to domain rules and regulations.

## 39. Security and Privacy in Reconciliation

Reconciliation datasets often carry **names, emails, transaction details, and customer IDs**. Key rules:

- **Least privilege:** reconciliation jobs read only required datasets/fields; repair accounts stay separate from read-only check accounts.
- **Data minimization:** case registries store keys/tokenized references and necessary proof rather than copying full payloads.
- **Encryption:** protect data in transit and at rest appropriately.
- **Row-level/tenant isolation:** never mix Tenant A data when fixing Tenant B due to a missing tenant join key.
- **PII redaction:** keep raw sensitive info out of logs, tickets, and alerts.
- **Retention:** exception evidence and snapshots follow approved lifecycles.
- **Access review:** elevated repair grants carry expirations and audits.
- **Consent/deletion:** restoring or backfilling older data must respect deletion/tombstone policies rather than resurrecting erased records.
- **Incident handling:** discrepancies involving leaks or unauthorized access trigger dedicated Security/Privacy workflows.

Never share one DB admin credential letting any data engineer run arbitrary correction scripts. Having technical ability to mutate does not grant authority to mutate.

## 40. Late Data, Duplicate Events, and Unknown Outcomes

Three distinct states often conflated:

**Late but valid:** event arrives within allowed lag; data is not yet erroneous.

**Duplicate delivery:** broker delivers twice; idempotent projections stay accurate—never equate delivery counts with business operations.

**Unknown outcome:** provider call timed out leaving commit state uncertain; never infer failure purely from timeout.

Especially for payments:

~~~text
Order → Payment provider: authorize 590000
Network timeout while waiting response
          |
          v
Outcome UNKNOWN, not definitely FAILED
          |
          v
Lookup by idempotency/reference
          |
     +----+-----------+
     |                |
  SUCCEEDED       NOT FOUND/FAILED
     |                |
     v                v
 Reconcile state   Apply retry policy
                   only when safe
~~~

Distinguish **absence of evidence** from **evidence of absence**. A reconciliation tool failing a query due to missing permissions must never log "Payment missing."

## 41. Data Quality in CI/CD and Schema Evolution

Prevent regressions with CI/CD quality gates:

1. **Schema validation:** required fields, types, and enums conform to contracts.
2. **Compatibility checks:** producer/consumer updates do not break active versions.
3. **Database constraints:** PKs, FKs, unique/check constraints, and migration rehearsals.
4. **Transformation tests:** fixed input snapshots yield expected outputs.
5. **Business invariants:** paid orders carry payment references; inventory never oversells past policy rules.
6. **Replay/idempotency tests:** repeated events never multiply side effects.
7. **Late/out-of-order tests:** older order versions never overwrite newer states.
8. **Cross-tenant security tests:** mappings never mix tenants.
9. **Backfill dry-run tests:** rerunning jobs yields stable, deterministic outcomes.
10. **Observability checks:** missing/lagging DQ jobs never silently report PASS.

Deploy additive schema changes via **expand–migrate–contract**: support reading both old and new schemas, backfill, confirm old usage dropped to zero, and only then contract.

**Schema compatibility does not guarantee semantic compatibility.** Changing an amount from VND to minor units while keeping it an integer is a critical bug invisible to type checkers.

## 42. Disaster Recovery and Post-Restore Reconciliation

A clean DB-engine restore does not ensure all microservices sit at a consistent business point:

~~~text
Order DB restored through 10:00
Payment DB restored through 10:05
Kafka contains events through 10:10
External payment provider reflects actual state through 10:15
~~~

Post-recovery steps:

1. Record recovery points and backup IDs per dataset.
2. Pause/gate side-effecting consumers until resume/replay decisions settle.
3. Map the **discrepancy window** across recovery points.
4. Reconcile using stable transaction IDs and provider references.
5. Flag ambiguous states as **unknown** rather than assuming `FAILED`.
6. Execute safe, domain-approved corrections/compensations.
7. Rebuild projections and verify business invariants.
8. Verify audits, counts, sums, event offsets, and customer-facing flows.
9. Gradually reopen traffic and monitor recurrence.

**Per-database PITR does not create a distributed transaction across microservices.** Reconciliation and idempotency are core pillars of DR readiness.

## 43. End-to-End Rule Design Example: Order–Payment Reconciliation

Requirement:

> Every order in `PAID` status for over 10 minutes must have a corresponding captured payment with a valid captured amount, subject to defined partial capture/refund rules.

### 43.1. Inputs

~~~text
Order source:
  tenant_id, order_id, amount_minor, currency, status, paid_at

Payment ledger:
  tenant_id, order_id, provider_txn_id, amount_minor,
  currency, status, event_version, updated_at

Provider statement:
  merchant_account, provider_txn_id, settled_amount,
  currency, settlement_status
~~~

### 43.2. Eligibility

Compare only `PAID` orders whose `paid_at` sits prior to the closed watermark minus allowed lag, scoped to contracted merchants, currencies, and tenants.

### 43.3. Matching

- Join `tenant_id, order_id` to correlate payment attempts.
- Join `provider_txn_id + merchant_account` against provider statements.
- Aggregate partial captures and partial refunds along lifecycle rules rather than demanding one-to-one rows.
- Keep `authorized`, `captured`, `settled`, and `refunded` distinct per business semantics.
- Never compare amounts across currencies without an explicit FX policy and matching timestamp.

### 43.4. Output

~~~json
{
  "caseId": "DQ-EXAMPLE-1001",
  "ruleId": "PAID_ORDER_CAPTURE_RECON_V3",
  "tenantScope": "example-tenant",
  "orderId": "ORDER-1001",
  "asOf": "2026-11-12T10:00:00Z",
  "classification": "VALUE_MISMATCH",
  "expectedMinor": 590000,
  "observedMinor": 580000,
  "currency": "VND",
  "severity": "HIGH",
  "status": "INVESTIGATING",
  "recommendedOwner": "payment-domain"
}
~~~

This is an **illustrative record**, not production data. Expected values require a **verified authoritative source** per policy; never blindly pull `expected` from the Order table if the ledger/provider is authoritative for captured amounts.

### 43.5. Remediation

1. Inspect provider and ledger to confirm the real transaction, fees/refunds, and timestamps.
2. Data owner decides whether to adjust Order state, post a ledger entry, or record a chargeback/partial capture.
3. Technical owner executes the domain command or adjustment entry with idempotency and audit.
4. Rerun the rule on the case and aggregate settlement batch.
5. Confirm zero lingering divergence post-repair and notify relevant consumers.

## 44. Testing Reconciliation Systems

| Scenario | Expected Outcome |
|---|---|
| Source and target match cleanly | Zero confirmed discrepancies |
| Event arrives late within allowed window | Held `PENDING`, no premature alert |
| Event arrives past allowed window | Classified as discrepancy per rule and watermark |
| Consumer receives duplicate event | Projection avoids duplicate side effects via dedup |
| Out-of-order events | Versions/checkpoints protect newer state |
| Transaction missing at target | Keyed reconciliation detects it |
| Totals match while two transactions offset | Record-level comparison catches both |
| Target contains duplicate keys | Uniqueness check catches before joining |
| Identical `order_id` across two tenants | Joins never mix tenants |
| Amounts in different currencies | Never added/subtracted across mismatched units |
| Provider timeout after charge committed | Outcome `UNKNOWN`; lookup/reconcile before retry |
| Outbox relay crashes post-publish | Replay stays idempotent |
| Schema changes semantics | Contract tests or invariants detect it |
| Data source unavailable | Run marked `UNKNOWN`, never false `PASS` |
| Backfill restarts midway | Resumes idempotently from checkpoint |
| Record mutates after dry-run | Expected version blocks stale overwrite |
| Repair approved yet verification fails | Case stays open |
| Reconciliation spikes DB load | Resource caps/timeouts shield OLTP |
| Event replay post-DR restore | No duplicate payments or emails |
| Previously erased data reappears | Deletion/tombstone policy catches and suppresses it |
| Unauthorized user triggers repair | RBAC/policy denies and audits |
| Buggy rule triggers false alarm storm | Versioning/rollout and owner reviews contain it |
| Dashboard hasn't run today | Clearly displays `last checked` / `UNKNOWN` |

**Test both detection and remediation.** A detector that spots bugs accurately paired with a buggy repair script that edits the wrong tenant can cause worse damage than the original defect.

## 45. Short Runbook on Receiving a Data Discrepancy Alert

### Step 1 — Validate the signal

Record `ruleId`, dataset, `runId`, scope, watermark, `firstSeen`, `lastChecked`, and record count. Verify the job has credentials, sources are reachable, and metrics are fresh.

### Step 2 — Separate lag from corruption

Check pipeline lag, event age, backlogs/DLQs, and allowed windows. Do not declare a data-corruption incident while data sits within valid propagation lag, though keep monitoring.

### Step 3 — Quantify impact

Count affected records, time windows, tenants, currencies, and monetary exposure if relevant. Should settlements, reports, or features pause? Follow severity policies.

### Step 4 — Trace lineage

Inspect correlation/event IDs, outbox status, CDC checkpoints, broker offsets, consumer logs, transform versions, and query plans to locate the failing layer.

### Step 5 — Establish authority

Who is the data owner? Which source proves the "true" value? Are valid exceptions or state transitions involved?

### Step 6 — Choose remediation

Replay, backfill, recompute, domain correction, accounting adjustment, quarantine, or accepted-risk exception. Prepare dry runs, rollback/compensation, and approvals.

### Step 7 — Execute safely

Run strictly within scope, throttle throughput, monitor transactions/offsets, and record execution IDs and evidence. Halt immediately on unexpected impact.

### Step 8 — Verify independently

Rerun the rule, verify control totals, keyed comparisons, downstream consumers, and business flows. Never close a case solely because a repair script exited with status 0.

### Step 9 — Close and prevent recurrence

Document RCA, owners, code/contract/pipeline fixes, new DQ rules, tests, deadlines, and evidence links per policy.

## 46. Anti-Patterns to Avoid

**1. Comparing only row counts.** Counts can match while values differ or missing rows hide behind duplicates.

**2. Comparing data across mismatched timestamps.** Ignoring watermarks and allowed lag generates false positives under eventual consistency.

**3. Not defining field-level sources of truth.** Picking whichever record has a newer timestamp can overwrite accurate data.

**4. Patching reports to turn dashboards green while leaving producer bugs intact.** Errors return on the next ETL run.

**5. Letting every data engineer UPDATE ledgers.** Destroys audits, invariants, and segregation of duties.

**6. Using overly simplistic status rules.** `Authorized`, `captured`, `settled`, and `refunded` are distinct states.

**7. Replaying events without idempotency.** Triggers duplicate side effects.

**8. Joining on `order_id` without tenant scope.** Mixes customer records across tenants.

**9. Auto-merging customer profiles by name/email.** Erroneously merges distinct individuals.

**10. Reporting DQ PASS when jobs didn't run.** Missing observability is `UNKNOWN`, never accurate data.

**11. Marking every mismatch critical.** Alert fatigue erodes team trust.

**12. Running peak-hour full scans on OLTP.** Quality jobs become outage triggers.

**13. Not recording rule versions and recovery points.** Reconciliation runs become irreproducible.

**14. Missing owners/approvers.** Discrepancies bounce between teams with no decision.

**15. Fixing bad rows without fixing code/pipelines.** Ensures high recurrence.

**16. Retrying payments blindly on unknown outcomes.** Causes double charges or corrupted accounting entries.

**17. Ignoring historical data and temporal semantics.** Overwrites locked invoices with current prices.

**18. Dumping raw PII into tickets/metrics.** Creates new security leaks inside DQ tooling.

**19. Backfilling without checkpoints/idempotency.** Mid-run crashes leave half-repaired datasets.

**20. Closing cases when a script returns exit code 0.** Lacks independent verification and business sign-off.

## 47. Checklist for Designing a DQ and Reconciliation System

1. **Which datasets are critical?** Inventoried and tiered by criticality?
2. **What is the authoritative source per field?** Any unresolved domain disputes?
3. **What temporal semantics govern projections?** State, event history, ledger, or snapshot?
4. **Are business/data owners and technical owners clear?** Who approves corrections?
5. **Do data contracts cover schemas and semantics?** Currency units, timezones, nulls, states?
6. **Are keys stable and properly tenant-scoped?**
7. **Are API/DB validations early and pipeline contract checks active?**
8. **Do reconciliations share consistent as-of boundaries/watermarks?**
9. **Is allowed lag respected before flagging mismatches?**
10. **Are both aggregate controls and keyed comparisons used where appropriate?**
11. **Do large datasets have partitioning/incremental strategies?**
12. **Could reconciliation overload sources?** Are rate limits enforced?
13. **When sources are unavailable, do runs report UNKNOWN instead of PASS?**
14. **Do discrepancies carry case IDs, evidence, and appropriate severities?**
15. **Are owner/approver workflows separated from execution privileges?**
16. **Is auto-remediation restricted strictly to safe idempotent actions?**
17. **Do payment/ledger fixes follow domain-approved paths?**
18. **Do backfills/replays enforce checkpoints, dry runs, rollback/compensation, and audits?**
19. **Are repairs independently verified including downstream consumers?**
20. **Do freshness/completeness/accuracy SLOs match business use cases?**
21. **Do scorecards and alerts route to owners without hiding UNKNOWNs?**
22. **Do RCAs drive preventive changes so bugs do not recur?**
23. **Are DR/replays and privacy deletions verified?**
24. **Do CI tests cover schemas, semantics, idempotency, and migrations?**
25. **Do report consumers see `data-as-of` and exception statuses?**

## 48. Conclusion

**Data quality governance is not just building a report counting broken rows.** It is an architectural discipline inside microservices, where each piece of data carries distinct semantics, authority, lifecycles, and consumers.

A sustainable reconciliation program combines:

- **Clear definitions:** data contracts, business invariants, keys, and sources of truth.
- **Accurate measurement:** completeness, accuracy, consistency, freshness, validity, and uniqueness within scoped windows.
- **Reliable detection:** control totals + keyed reconciliation, watermarks, allowed lag, and lineage.
- **Safe remediation:** RACI, approval authority, idempotency, domain commands, audits, and independent verification.
- **Recurrence prevention:** root-cause fixes, CI contract tests, monitoring/SLOs, and clear ownership.
- **Data protection:** least privilege, tenant isolation, privacy, and controlled side effects.

**Self-check question:** *If Payment Service says an order is paid while Order Service and dashboards say otherwise, can your system tell whether it is normal lag or a real discrepancy, which source holds authority, who decides the fix, which command repairs it without charging the customer twice, and what evidence confirms all systems agree again?*

When you can answer that with **contracts, runbooks, owners, and concrete technical evidence**, the organization has moved from "data looks okay" to **verifiable data quality with end-to-end accountability**.
