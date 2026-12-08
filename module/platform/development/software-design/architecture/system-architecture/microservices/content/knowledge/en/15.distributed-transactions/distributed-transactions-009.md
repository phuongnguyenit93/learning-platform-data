# Reconciliation, Remediation, and Manual Handling When Automated Recovery Fails

> **Topic:** Software Design Architecture System Architecture Microservices  
> **Knowledge Branch:** Distributed Transactions  
> **Focus:** Designing how to detect and recover business discrepancies when a transaction spans multiple services, messages, databases, or external partners—especially when retries, compensations, sagas, or automated recovery fail to return the system to a valid state.

## 1. Core problem: distributed systems do not always heal themselves

Suppose a customer places an order. The flow involves:

1. Ordering creates the order and records initial status.
2. Inventory reserves stock.
3. Payments captures or verifies payment.
4. Fulfillment creates a shipment.
5. Notifications sends confirmation.

Each service has its own data, database transactions, and processing lifecycle. A fault between steps can leave inconsistent states:

- Payments captured funds, while Ordering still shows "Unpaid."
- Inventory reserved stock, the order was cancelled, yet the stock-release command failed.
- The shipping carrier created a shipment, yet the HTTP response was lost; Fulfillment retried and created two shipments.
- `PaymentCaptured` was emitted twice; a non-idempotent consumer generated two fulfillment requests.
- The Saga sent a refund command, yet the payment provider has not confirmed it while the UI already displays "Refunded."
- A transaction passed its cancellation cutoff; compensating now is no longer equivalent to reversing the original step.

Systems need retries, timeouts, idempotency, outboxes, and sagas for standard recovery. However, no automated mechanism handles every failure mode. Some failures have **ambiguous outcomes**, some involve **conflicting data**, and some require **business decisions** or **human approval**.

Therefore, production systems need three complementary capabilities:

- **Reconciliation:** comparing evidence across authoritative sources to detect missing records, duplicates, monetary mismatches, status drift, incomplete workflows, or delayed data.
- **Remediation / correction:** selecting and executing authorized actions to bring the business to a consistent/acceptable state via compensations, adjustments, backfills, or investigations.
- **Manual intervention:** routing cases to authorized operators/business staff with full context, evidence, safe tooling, access control, audits, and outcome verification.

The goal is not forcing every service to display the exact same status string instantaneously; the goal is **never letting money, entitlements, inventory, documents, or customer commitments fall into an unowned limbo**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish retryable technical errors, compensatable business failures, and undetermined outcomes that require reconciliation first.
2. Explain why saga compensation is not equivalent to system-wide ACID rollback.
3. Design discrepancy detectors anchored on sources of truth, transaction IDs, states, and external evidence.
4. Model an exception case record with an owner, SLA, decisions, evidence, history, and lifecycle states.
5. Design idempotent remediation safe against duplicate messages, late callbacks, and operator races.
6. Build runbooks and manual operations with permission checks, risk-based approvals, and audit trails.
7. Define metrics, SLOs, alerts, and tests for reconciliation–remediation–manual handling capabilities.

## 2. Distributed transaction context

### 2.1. Why "commits in each service" are not enough

In one database transaction, multiple changes commit or roll back together. In distributed architectures, each service runs local transactions:

~~~text
[Ordering DB]    [Inventory DB]     [Payments DB]
 COMMIT order     COMMIT reserve     COMMIT capture
      |                |                  |
      +----------------+------------------+
              No automatic ACID rollback
                  across all three
~~~

When all three commit, the business transaction can complete. When only one or two commit, the system needs intermediate states, retries, compensation, and/or reconciliation.

External organizations add even more complexity: payment providers, shipping carriers, banks, email gateways, and document authorities. They rarely share a distributed transaction, enforce rate limits, change APIs, or respond unpredictably.

### 2.2. Sagas and compensation

**Saga** splits a workflow into local transactions paired with business-defined compensating actions.

Example:

~~~text
ReserveStock --> CapturePayment --> CreateShipment
    |                  |                 |
  releaseStock       refundPayment      cancelShipment
~~~

If `CreateShipment` fails after `CapturePayment`, the system can attempt a refund and release stock. However:

- A refund is **a new transaction** that does not erase the original capture history.
- Physically shipped goods may not be "rolled back" like a database row.
- Compensation commands can themselves time out or fail.
- Refund policies, fees, FX rates, and cut-off times may prevent exact symmetry with the original action.
- Partners may not support programmatic cancellation, requiring manual requests.

Sagas orchestrate recovery, yet **never guarantee automatic self-healing in every case**.

### 2.3. "Outcome unknown" states

A caller sends `CapturePayment`. The provider actually collects funds, yet the network drops before returning the response. The caller observes only a timeout.

~~~text
Payments service --> Provider: capture 500,000 VND
                         |
                         +-- funds captured successfully
                         |
                    response lost
                         |
Payments service <-- timeout (outcome unknown)
~~~

**A timeout does not prove the operation never happened.** Retrying immediately with a new idempotency key risks charging the customer twice.

The proper response is querying status via merchant reference, provider transaction ID, or the original idempotency key; if the provider remains uncertain, store `UNKNOWN`/`PENDING_RECONCILIATION` and wait for webhooks, settlement files, or periodic reconciliation. Issue a new command only when evidence and policy permit.

## 3. Types of discrepancies to detect

| Type | Example | What to Verify |
| --- | --- | --- |
| **Missing event** | Payment captured, yet no `PaymentCaptured` in Ordering | Does the source record exist? Where did outbox/consumer stop? |
| **Duplicate processing** | One order has two shipments for one dispatch intent | Two real side effects or two callbacks for one shipment? |
| **State divergence** | Ordering `CANCELLED`, Shipping `IN_TRANSIT` | What is the truth in each domain? Is compensation still possible? |
| **Amount mismatch** | Payments captured 490,000, Order amount 500,000 | Taxes, coupons, fees, currency, rounding, or partial capture? |
| **Orphaned resource** | Inventory hold exists for an invalid/expired order | Is the reservation still valid, or due for release/expiry? |
| **Stuck workflow** | Saga stuck in `COMPENSATING` over 24 hours | Dead worker, delayed callback, provider failure, or bad data? |
| **Unknown external outcome** | Refund command timed out | Was refund created? Check transaction ID or bank statement. |
| **Missed deadline** | Hold window expired, yet never released | Did scheduler run? Impact on available stock? |
| **Projection lag** | Payment report trails source by one hour | Slow read model or dropped event? |
| **Cross-version conflict** | Stale callback reverts an already completed state | Are version/sequence and transition guards enforced? |
| **Authorization mismatch** | Permissions revoked, yet projection lags | What is current auth source? Access risk? |
| **Partial business completion** | Customer charged, yet entitlement never granted | Must we fulfill or refund? Who decides? |

A discrepancy can be a **real bug** or a **valid temporary lag** from eventual consistency. Detectors must respect allowed propagation windows and never "fix" items still progressing normally.

## 4. Define "correct" before automating fixes

A reconciler cannot simply ask "do two status columns match?" Each bounded context owns distinct definitions and authority.

Examples:

- **Payments** is authoritative for recorded captures/refunds with providers and internal ledgers.
- **Inventory** is authoritative for reservations, movements, and available stock.
- **Ordering** is authoritative for order lifecycle and business acceptance/cancellation.
- **Shipping** is authoritative for shipments, dispatch, and carrier events.
- **Accounting/Ledger** may be authoritative for accounting balances—never inferred loosely from order statuses.

A status in Ordering is often a **projection** updated from Payments, never a substitute for provider payment evidence.

### 4.1. Distinguish source of truth from evidence sources

One system owns authority for a class of truth, yet reconciliation compares evidence across multiple sources:

- Internal transaction logs.
- Provider APIs, webhooks, and reconciliation reports.
- Bank statements or settlement files.
- Outbox/inbox event IDs.
- Workflow history.
- Operator audit logs.
- Customer-facing artifacts such as invoices or shipping labels.

Disagreement between internal and external sources does not automatically pick a winner. Precedence rules are needed—for example, when provider confirmation and settlement files prove money moved while an internal Payments record is missing. Such rules require sign-off from domain owners and relevant stakeholders.

### 4.2. Testable invariants

Examples depending on business rules:

1. Every accepted order reaches a known final payment outcome within its committed deadline, or an exception case with an owner.
2. Never two charges for **the same payment intent**, unless the domain supports multiple captures with distinct IDs.
3. Expired reservations never indefinitely reduce available inventory.
4. Every customer-promised refund stays tracked until confirmed by provider/ledger.
5. Shipments are created only under approved business preconditions.
6. Every monetary adjustment produces a linked ledger entry and audit record; never silently overwrite balances.

Invariants need **explicit identifiers and verification criteria**, not vague statements like "all services stay in sync." Valid edge cases such as partial captures, split shipments, partial refunds, and backorders must be encoded explicitly.

## 5. When to retry, when to reconcile, and when to handle manually?

### 5.1. Three distinct paths

**Retry:** repeat an operation likely to succeed after a transient error, safely guarded against duplicates, within deadlines and retry budgets.

**Reconciliation:** inspect evidence and compute the true state before acting. Needed when prior outcomes are **unknown** or sources **conflict**.

**Manual intervention:** humans decide or act because automation lacks evidence, carries excessive risk, exceeded retry limits, missed deadlines, or lacks safe compensation APIs.

| Scenario | Preferred Path | Rationale |
| --- | --- | --- |
| HTTP 503 before command accepted; strong idempotency | Retry with backoff | Transient error, duplicate protection exists |
| Provider capture timeout, uncertain if charged | Status query / reconcile | Blind retry risks double-charging |
| Compensating stock release failed due to 2-minute DB outage | Bounded retry, monitor | Likely auto-recoverable |
| Stock release fails repeatedly due to manual data edits | Open exception case | Needs business judgment |
| Refund requested, provider permanently rejects | Manual review | May need alternate payout channel or customer outreach |
| Read model drifted, yet event log is intact and replayable | Safe rebuild/replay | Repairs projection without external side effects |
| Goods delivered and signed, yet saga wants to cancel shipment | Manual resolution | Cannot physically reverse via API |
| Funds potentially tied to fraud | Escalate via risk workflow | Never move money blindly |

### 5.2. Decision matrix

~~~text
Anomaly detected
      |
      v
Temporary lag within allowed window?
  | Yes --> Log and monitor; do not intervene early
  | No
  v
Sufficient evidence to know final outcome?
  | No  --> Query provider/ledger/status
  |             |
  |             +-- Still ambiguous --> PENDING_RECONCILIATION
  |                                        |
  |                                  deadline/owner
  v
Safe, idempotent auto-remediation available?
  | Yes --> Execute per policy, verify outcome
  |                         |
  |                         +-- persistent failure --> Manual case
  | No
  v
Manual case + RBAC + SLA + audit
      |
      v
Decision --> Controlled repair command --> Re-reconcile
~~~

Never turn a money-handling state machine into "on any error, retry five times and mark success." Every branch must require evidence and exit criteria.

## 6. Active and passive reconciliation

### 6.1. Event-driven reconciliation

Upon `PaymentCaptured`, a consumer updates Order payment status and checks related invariants. Upon finding a mismatch (missing order, wrong currency, stale version), it opens an exception case instead of silently dropping the event.

Pros: fast detection with event context. Limitation: if an event is completely lost, event consumers alone will never notice.

### 6.2. Scheduled reconciliation

A scheduled job scans transactions needing inspection:

- Payments `PENDING` past threshold.
- Refunds `REQUESTED` lacking final outcomes.
- Expired reservations not yet `RELEASED`.
- Shipment creations missing provider references.
- Sagas with no progress past deadlines.
- Order vs. Payment settlement mismatches.
- Event/outbox backlogs past allowed age.

Use partitioning, pagination, checkpoints, and rate limits so reconciliation jobs never overload production databases.

### 6.3. On-demand reconciliation

A support agent can click "Recheck payment" for a specific order. This should trigger an **identified reconciliation job** passing through auth, quotas, audits, deduplication, and the same logic as scheduled jobs.

Never give every agent a raw "Replay webhook" shortcut: it can trigger duplicate side effects if consumers lack proper guards.

### 6.4. Partner batch reconciliation

Banks/payment providers often deliver end-of-day settlement files. Processing typically needs:

1. Secure file ingestion, source authentication, and checksum/signature verification.
2. Parsing schema/version, currency, amount, fee, and timestamps.
3. Normalizing references and transaction IDs.
4. Diffing internal records against external records.
5. Classifying mismatches: missing internal, missing provider, amount mismatch, duplicate, late reversal, fee difference.
6. Creating cases and proposing actions; auto-fixing only where policy permits.
7. Persisting reports, audits, and checkpoints for safe reruns.

For money, compute in exact minor currency units or fixed-point decimals—never use binary floating point to compare monetary equality.

## 7. Designing data for a reconciliation engine

### 7.1. Essential identifiers

| Field | Role |
| --- | --- |
| `businessOperationId` | Identifies business intent across multiple steps |
| `orderId` / `bookingId` / `paymentId` | Domain entity identifiers |
| `providerReference` | Lookup key in external partner systems |
| `idempotencyKey` | Prevents executing the same intent multiple times |
| `eventId` | Recognizes redeliveries of the same event |
| `sagaId` / `workflowId` | Links steps and compensations |
| `attemptId` | Distinguishes a specific execution attempt |
| `reconciliationCaseId` | Identifies investigation/remediation cases |
| `correlationId` / `traceId` | Connects logs, traces, and cases |

One order can have multiple payment attempts, partial captures, and partial refunds. Never use `orderId` as a unique key asserting "an order has at most one transaction." Define identities around **real intents and actions**.

### 7.2. Sample reconciliation case data model

~~~json
{
  "caseId": "rc-82017",
  "caseType": "PAYMENT_CAPTURE_UNKNOWN",
  "priority": "HIGH",
  "businessOperationId": "checkout-742",
  "entityRefs": {
    "orderId": "ord-742",
    "paymentId": "pay-391",
    "providerReference": "merchant-req-814"
  },
  "detectedAt": "2026-11-11T09:00:00Z",
  "lastCheckedAt": "2026-11-11T09:03:00Z",
  "status": "AWAITING_EVIDENCE",
  "assignedTeam": "payments-operations",
  "attemptCount": 3,
  "evidence": [
    {
      "source": "internal_payment",
      "finding": "CAPTURE_REQUEST_SENT"
    },
    {
      "source": "provider_status",
      "finding": "UNKNOWN"
    }
  ],
  "deadline": "2026-11-11T10:00:00Z",
  "proposedAction": "HOLD_AND_RECHECK",
  "resolution": null
}
~~~

This is an illustrative model, not a mandatory schema. Evidence requires proper access control; never store raw card numbers, secrets, OTP codes, or unnecessary PII.

### 7.3. Data must be normalized before comparison

Monetary reconciliation requires understanding:

- Currency, minor units / decimal precision.
- Exchange rates and effective times when currency conversion applies.
- Fees, taxes, surcharges, partial payments, and fee reversals.
- Transaction types: authorization, capture, settlement, refund, chargeback.
- Provider transaction IDs vs. merchant references.
- Event time, processing time, and accounting date.
- Timezones, cut-offs, and business days.

If one side records 1,000,000 VND captured and the other records 995,000 VND settled net of a 5,000 VND fee, that may be a valid **semantic difference**. Reconcilers must compare like with like.

### 7.4. Comparing with versions and timing in mind

An Order projection lagging by 5 seconds is not necessarily broken. Rules can enforce a **settling window** before opening a case. In finance, final evidence often appears only after settlement batches; distinguish real-time provisional status from end-of-day settled status.

Never rely on raw cross-service timestamps as a single global clock without accounting for clock skew and event delays. Prefer per-aggregate versions/sequences when enforcing order.

## 8. Remediation is a new business transaction, not table editing

Remediation falls into two categories:

1. **Fixing derived representations:** updating read models, replaying dropped integration events, rebuilding projections, fixing non-side-effect metadata.
2. **Fixing business effects:** refunding, releasing stock, cancelling shipments, granting missed entitlements, issuing adjustment documents, posting ledger adjustments.

The second group requires explicit command contracts, permissions, idempotency, evidence, and audits. Never run ad-hoc SQL `UPDATE`s across distributed states if doing so falsifies history or bypasses domain rules.

### 8.1. Example: payment succeeded, Order projection lags

If provider and Payments ledger confirm a valid capture while Ordering remains `PENDING`:

- Verify `orderId`, `paymentId`, amount, and currency match.
- Check whether `PaymentCaptured` exists in the outbox.
- If the event exists yet the projection missed it, replay into an idempotent consumer or run a controlled projection repair.
- If missing from outbox due to a bug, emit an authoritative **recovery command/event** from the Payments owner after verifying truth.
- Re-reconcile Order and Payments.
- Log audit, root cause, and preventative fix.

Never issue a second capture just to "make Ordering see a payment."

### 8.2. Example: inventory held for a cancelled order

Inventory is authoritative for reservations. Reconciliation verifies the order is `CANCELLED` while the reservation stayed `ACTIVE` past its grace period:

- Check whether a release/cancel already ran.
- If idempotent release is still valid, send `ReleaseReservation` with a unique `operationId`.
- If Inventory reports the reservation is already `CONSUMED` due to fulfillment, never force release; investigate.
- If release ran yet the projection lagged, wait/repair the projection.
- Verify post-fix and mark the case `RESOLVED` only when business state is truly valid.

### 8.3. Example: carrier created shipment, callback lost

Creating a new shipment immediately risks duplicates. First query by **merchant shipment request ID** or provider reference. If found, update Fulfillment with the existing shipment. If the provider returns "not found" yet suffers indexing delays, wait a defined window before retrying. If no reliable lookup API exists, escalate to operations/partner support.

### 8.4. Use accounting entries for monetary fixes

In auditable ledgers, never delete or overwrite posted entries to balance totals. Use approved adjustment entries or compensating transactions referencing the original transaction and reason per accounting policy.

Distinguish "UI status fixed" from "money actually refunded/recorded." Closing a case is valid only once final conditions are verified.

## 9. State machine for remediation and manual handling

Reference state machine:

~~~text
DETECTED
   |
   v
VALIDATING_EVIDENCE
   |
   +--> WAITING_FOR_CONSISTENCY_WINDOW ----+
   |                                      |
   v                                      v
RECONCILING <----------------------------+
   |
   +--> NO_MISMATCH --> CLOSED_NO_ACTION
   |
   +--> AUTO_REMEDIATION_APPROVED
   |                  |
   |                  v
   |             REMEDIATING
   |               |      |
   |            success  unresolved / repeated failure
   |               |      |
   |               v      v
   |            VERIFYING  NEEDS_MANUAL_REVIEW
   |               |           |
   |               v           v
   |            RESOLVED   ASSIGNED / INVESTIGATING
   |                           |
   |                  decision + approval
   |                           |
   |                     MANUAL_ACTION
   |                           |
   +------------------------> VERIFYING
                                |
                          RESOLVED / ESCALATED
~~~

States may be tuned, yet must ensure:

- Never close a case when an action was **sent** whose outcome remains `UNKNOWN`.
- Never execute two conflicting remediations concurrently.
- Every case awaiting evidence has an owner and deadline.
- Closing as no-action requires explicit rationale and evidence.
- Terminal states have clear meaning without hiding unresolved side effects.
- Full transition history: actor/automation, timestamp, and version.

### 9.1. Case lifecycle differs from saga lifecycle

**Saga** tracks the primary business workflow. **Reconciliation case** tracks anomalies and remediation decisions. One saga can spawn multiple cases, and one case can span multiple services or provider references.

Do not overload a single `ERROR` status on the Saga to hold all investigation context; without owners, evidence, approvals, and audits, operations become unmanageable.

### 9.2. Deadlines and aging

Cases can be tiered:

- **Critical:** immediate monetary/order impact, suspected double charges, wrongful account locks.
- **High:** paid orders unfulfilled, long-pending refunds.
- **Medium:** orphaned holds, shipment metadata drift without direct customer harm.
- **Low:** delayed dashboards/projections that can be rebuilt.

Priority depends on monetary value, affected user count, customer commitments, provider deadlines, and legal risk. SLAs must be agreed by business/ops; tiers above are illustrative.

## 10. Designing a background reconciliation engine

### 10.1. High-level architecture

~~~text
  Domain Services / Provider APIs / Statements
        |             |             |
        +-------------+-------------+
                      |
              [Reconciliation Runner]
                   |          |
         discover anomalies   fetch evidence
                   |          |
                   +----+-----+
                        |
                 [Rules / Policy]
                        |
            +-----------+------------+
            |                        |
      Safe auto-fix             Needs decision
            |                        |
            v                        v
       [Command Bus]            [Case Store]
            |                        |
         Domain API               Ops Console
            |                        |
            +-----------+------------+
                        |
                 Verify / Audit
                        |
               Metrics + Alerts
~~~

Runners may be owned by Payments, Inventory, or a domain team over shared scheduler/case infrastructure. Avoid building a "global super-reconciliation service" with unrestricted read/write access across every database without security boundaries, ownership, and explicit contracts.

### 10.2. Discover: finding candidate anomalies

Query using targeted conditions:

- `status = PENDING` and `updated_at` older than threshold.
- Sagas in `WAITING`/`COMPENSATING` past deadline.
- Reservations with `expires_at < now` still unreleased.
- Outbox entries unpublished past SLA.
- Ledger entries carrying provider references without internal correlations.
- Callback messages in DLQ or sustained consumer lag.

Never scan entire large tables every minute. Use status/time indexes, keyset/cursor pagination, time/tenant partitions, watermarks, and rate limits.

### 10.3. Fetch evidence: gathering authoritative facts

A case needs point-in-time snapshots with source metadata and retrieval timestamps. Avoid hammering rate-limited provider APIs. Use timeouts, backoff retries, and caching for immutable evidence or well-defined TTLs.

Evidence can evolve (e.g., pending refund turns succeeded). Remediation commands must re-verify **preconditions at execution time**, never acting blindly on stale snapshots.

### 10.4. Evaluate: classify, never fix arbitrarily

A policy engine or application logic can output:

~~~json
{
  "caseId": "rc-82017",
  "classification": "CAPTURE_OUTCOME_UNKNOWN",
  "evidenceStatus": "INSUFFICIENT",
  "decision": "WAIT_AND_RECHECK",
  "nextCheckAt": "2026-11-11T09:15:00Z",
  "autoFixAllowed": false,
  "reasonCode": "PROVIDER_STATUS_NOT_FINAL"
}
~~~

Some discrepancies can only be resolved by humans or additional business rules. Never let "AI autonomously decide to move money" on insufficient evidence.

### 10.5. Execute: issue commands through the owner

Remediation commands must go through **authorized domain APIs/command handlers**, never directly mutating another context's source tables.

~~~text
Reconciliation Worker -> Inventory.ReleaseReservation
  operationId = "release-reservation-..."
  expectedReservationState = ACTIVE
  expectedVersion = 7
  reason = "ORDER_CANCELLED_RECONCILIATION"
  caseId = rc-...
~~~

The domain handler validates state/version/idempotency, executes its local transaction, and emits appropriate events/ledger entries. The caller receives the real outcome or `PENDING`; if it times out, continue reconciling rather than assuming the fix succeeded.

### 10.6. Verify: re-reconcile after action

A common mistake: closing a case as soon as an API returns 202 or a message publishes. Distinguish:

- **Action accepted:** repair request received.
- **Action executed:** domain owner confirmed the operation.
- **External effect confirmed:** provider/ledger confirmed when required.
- **All invariants satisfied:** data across related sources is valid.

A case transitions to `RESOLVED` per policy only with sufficient evidence at the required confirmation level. If only a projection lags, close the side-effect aspect and track the projection lag separately instead of leaving a "payment failure" case open indefinitely.

## 11. At-least-once delivery and idempotency in remediation

Reconciliation processes run in the background, retry, and can overlap:

- Two scheduler replicas trigger simultaneously.
- A worker crashes after sending a command and before updating case state.
- A message redelivers.
- An operator double-clicks because a page appears unresponsive.
- A runbook is executed twice across shift handovers.

Therefore, **both manual and automated repairs must be idempotent at side-effect boundaries**.

### 11.1. Intent-based idempotency keys

For "Release reservation R because order O was cancelled," derive a stable operation key from `action + reservationId + cancellationEventId` or case decision. Retries reuse the exact key. If a reservation ID can legitimately hold multiple eras, include version/attempt to avoid collisions.

### 11.2. CAS / optimistic locking

Repair commands typically require conditional updates:

~~~sql
UPDATE reservations
SET status = 'RELEASED', version = version + 1
WHERE reservation_id = :reservationId
  AND status = 'ACTIVE'
  AND version = :expectedVersion;
~~~

Zero affected rows is not necessarily an error: the reservation may already be `RELEASED`, `CONSUMED`, or updated to another version. The handler must reload and classify **already done**, **conflict needing investigation**, or **precondition no longer valid**.

### 11.3. Inbox deduplication

Event consumers can use a `processed_event` table with unique `(consumer, eventId)`. Commit the processed marker inside the same transaction as the business mutation when sharing a DB. Never ACK before committing critical state changes.

### 11.4. Fencing tokens and leases

If two workers process the same case, a simple lease can expire while worker A stalls; B picks up the case; A wakes up and overwrites B.

Use monotonically increasing lease versions/fencing tokens. Every case state update validates the active token. For external side effects, domain-service or provider idempotency/preconditions remain essential.

### 11.5. External side effects

If a provider supports idempotency keys, persist and reuse the same key across retries. If not, rely on transaction lookups and a strict state machine to avoid issuing new requests while earlier outcomes remain undetermined. Never treat broker "exactly-once" as a guarantee that external money movement ran once.

## 12. Transactional outbox, inbox, and historical data

### 12.1. Outbox

Classic dual-write bug:

~~~text
1. COMMIT payment captured internally
2. PUBLISH PaymentCaptured event
~~~

If step 1 succeeds and step 2 fails, downstream stays unaware. Use a transactional outbox:

~~~text
BEGIN;
  UPDATE payment SET status = CAPTURED;
  INSERT INTO outbox(eventId, type, payload);
COMMIT;

Outbox relay -> event broker -> consumers
~~~

The relay may publish duplicates; consumers require idempotency. Reconciliation detects stale unpublished outbox rows or captured payments whose projections lagged.

### 12.2. Inbox

Consumers record processed messages in an inbox table to prevent duplicate side effects. Replaying events after a consumer code fix may require **rebuilding a projection** under a new consumer identity—never wipe production dedup markers and blindly replay everything.

### 12.3. Event logs and replay

When an issue affects only read models, projections can be rebuilt from event logs/CDC provided:

- Sufficient retention remains.
- Event schemas/versions remain readable.
- Consumers handle duplicates and out-of-order events.
- Replay will not re-trigger charges, shipments, or emails.
- Watermarks, completeness checks, and cutover plans exist.

**Replay is not a cure-all.** If the source event was never emitted, the log lacks it. If the source mutation was wrong, replay reproduces the bug.

## 13. Manual handling: part of architecture, not an invisible last resort

A system offering only a "Retry failed job" button and hoping on-call staff figure out the rest is incomplete. Manual intervention needs **dedicated UI, permissions, states, evidence, and safe tools**.

### 13.1. When is human escalation mandatory?

- Automation exhausted retries/deadlines with no safe next action.
- Provider outcome remains `UNKNOWN` past the reconciliation window.
- Evidence conflicts without enough certainty to choose an action.
- Compensation carries major financial or physical impact.
- Business rules changed after the workflow started.
- Suspected fraud, policy violation, or dispute.
- Partner lacks a programmatic remediation API, requiring support portals/contracts.
- Monetary/tax/document adjustments require formal approval.
- A case risks impacting large numbers of users.
- Another operator already took action and race resolution is needed.

### 13.2. Essential information in a case view

An Operations Console should display:

1. Case ID, anomaly type, severity, SLA, and owner.
2. Business operation, order/payment/reservation/shipment IDs.
3. Timeline of saga steps, retries, compensations, and callbacks.
4. Evidence from each source, verification status, freshness, and authorized log links.
5. Violated invariants and customer impact.
6. Whether eligible for auto-fix or requiring approval.
7. Permitted actions with preconditions and risks for each.
8. Operator, approver, reason code, and audit trail.
9. Execution outcomes and post-fix reconciliation verification.
10. Escalation paths to Payments/Inventory/Support/Compliance by ownership.

Never force operators to piece together logs from 20 services just to see why an order failed, and never grant raw read/write DB SQL access to every on-call shift.

### 13.3. Sample console layout

~~~text
CASE rc-82017  | HIGH | AWAITING_EVIDENCE
Order: ord-742        Payment: pay-391
Customer impact: May have been charged, order unconfirmed
Deadline: 10:00     Owner: Payments Operations

Timeline:
09:00 Capture requested, key=cap-814
09:00 Provider HTTP timeout
09:01 Status query UNKNOWN
09:03 Provider webhook not yet received
09:05 Automated reconciliation pending

Evidence:
[Internal payment attempt] [Provider query] [Ledger] [Trace]

Allowed actions:
[Recheck status]  [Escalate provider]  [Request manual review]

Forbidden until verified:
[Capture again] [Mark refunded] [Close as success]
~~~

Showing *why* a button is disabled helps operators understand system safety instead of seeking out-of-band workarounds.

### 13.4. Risk-based approvals

Not every case needs two-person sign-off. For actions touching money, permissions, or hard-to-reverse effects, consider requiring:

- Maker-checker / four-eyes approval.
- Role-based or attribute-based access control (RBAC/ABAC).
- Transaction limits and budget/threshold checks.
- Reason codes and impact descriptions.
- Separation of duties: requester cannot self-approve when policy forbids.
- Step-up authentication for sensitive actions.
- Rules for delegate approvers, approval expiration, and invalidation if underlying data changed between approval and execution.

Approvals rely on a **decision snapshot**, yet execution must re-verify live state. An action approved at 09:10 may no longer be valid at 09:30 after a webhook arrived.

## 14. What makes a manual repair command safe?

For example, "Mark external refund confirmed" must not be a raw `PATCH status=REFUNDED` typed by an operator. Use a contracted domain operation:

~~~http
POST /v1/refunds/ref-203/confirm-external-settlement
Authorization: Bearer <operator-token>
Idempotency-Key: manual-repair-rc-82017-v1
If-Match: "refund-version-11"
Content-Type: application/json

{
  "reconciliationCaseId": "rc-82017",
  "providerReference": "provider-ref-203",
  "settlementEvidenceId": "evidence-901",
  "reasonCode": "PROVIDER_CONFIRMED_OFFLINE",
  "approvalId": "approval-451"
}
~~~

Processing steps:

1. Authenticate operator and tenant scope.
2. Verify approval validity and matching action/amount.
3. Verify evidence comes from a trusted source and was not tampered with.
4. Verify current refund state, version, and transition eligibility.
5. Deduplicate idempotency key.
6. Write state/ledger/audit/outbox in the appropriate transaction.
7. Return `actionId` and status; if further confirmation is needed, keep `PENDING`.
8. Re-run reconciliation; close the case only when invariants hold.

**Never** fabricate fake provider transaction IDs or overwrite ledger rows to match expectations. If external data cannot be verified, keep the case undetermined or escalate.

### 14.1. Every action has preconditions

A valid action usually requires:

- Source state within the allowed set.
- Operation not yet executed, or already executed with the same outcome.
- Business deadline/cut-off has not forbidden the operation.
- Approval matches current amount, currency, and tenant.
- No competing case/action holds a valid lock.
- Downstream capability is reachable and authenticates identity.
- A verification and unknown-outcome plan exists post-command.

### 14.2. Interaction between auto-repair and operators

Once an operator claims a case, auto-repair does not necessarily have to halt all checks. **Read-only reconciliation** can continue, while side-effecting actions obey ownership/lease policies so two paths do not execute simultaneously.

If a provider webhook arrives while an agent investigates, the case must refresh evidence and invalidate stale proposed actions. Repairs enforce version checks at the domain owner.

## 15. Rules for financial transactions

Payment examples require stricter rigor than ordinary tasks.

### 15.1. Distinguish authorization, capture, settlement, and refund

Never use one boolean `paid` column for the whole lifecycle. A payment may be `AUTHORIZED` yet uncaptured, `CAPTURED` yet unsettled, or in `PARTIAL_REFUND`/`CHARGEBACK`.

~~~text
REQUESTED
   |
AUTHORIZED
   |
CAPTURED
   |
SETTLEMENT_PENDING
   |
SETTLED

From CAPTURED/SETTLED may branch:
  REFUND_REQUESTED -> REFUND_PENDING -> REFUNDED
                              |
                         REFUND_UNKNOWN / REFUND_FAILED
~~~

Exact state machines depend on the provider and product. Reconciliation must compare **states with matching definitions**, never expecting `capture amount == settlement amount` if the provider deducts fees and transfers net settlement.

### 15.2. Adjustment entries

Auditable ledgers must record money flows and corrections via new entries or reversals/adjustments rather than erasing original evidence. When correcting:

- Link the adjustment to the affected transaction.
- Record reason, evidence, actor, and approval.
- Preserve ledger balancing invariants.
- Validate amounts, currencies, and rounding.
- Prevent duplicate adjustments on retries.
- Re-reconcile against the provider and accounting reports.

### 15.3. Duplicate charges

A customer shows two captures for one merchant intent. Do not automatically refund one capture solely because "two records exist"—the business might support split payments, multiple partial captures, or distinct authorizations. Verify provider IDs, amounts, original intents, and business rules. If confirmed as a true duplicate, refunding may apply, or a separate dispute channel per policy.

### 15.4. Never report "refunded" before final evidence

You can display "Refund request recorded" after accepting the command. "Refunded" should follow authoritative sources and agreed definitions. While the provider remains pending, UI should communicate pending status and estimated timelines instead of premature completion.

## 16. Rules for inventory, fulfillment, and non-monetary entitlements

### 16.1. Inventory reservations

Reservations may be `ACTIVE`, `EXPIRED`, `RELEASED`, or `CONSUMED`. When a workflow fails:

- `ACTIVE` + order `CANCELLED`: release may apply.
- `CONSUMED` + order `CANCELLED`: investigate fulfillment; never force release.
- `EXPIRED` followed by late confirm callback: check version and never revive old hold.
- Partial shipment: adjust only the genuinely unfulfilled portion per rules.

### 16.2. Shipping

If shipment creation times out, query the carrier by request reference first. If the shipment exists, update internal records rather than creating a second one. If already delivered, you cannot cancel as a physical rollback; handle via return/refund or dispute processes.

### 16.3. Entitlements / access grants

Customer paid yet still lacks course/service access:

- Verify true payment status.
- Check whether entitlement exists or was granted doubly.
- If missing, grant access via an idempotent command referencing the payment.
- If payment reverses/chargebacks, apply revocation and grace-period policies.
- Audit timestamps of grants and revocations.

### 16.4. Notifications

Email/SMS may duplicate on event replay. A failed email usually does not justify rolling back a payment. However, when a notice is a legal/contractual obligation, cases must track delivery or fallback channels.

## 17. Preventing bad fixes caused by late data

### 17.1. Races with webhooks

A refund is `UNKNOWN`, and reconciliation prepares to send a new refund. At that instant, a webhook arrives reporting the old refund `SUCCEEDED`. Acting on a stale snapshot risks double refunding.

Ensure:

- Stable idempotency keys.
- Re-reading status and version right before execution.
- Checking provider transaction references.
- Locking/serializing business actions at the owner when needed.
- Never creating a new operation while an earlier outcome stays unknown.
- Enforcing event version/timestamp semantics so stale callbacks never overwrite newer states.

### 17.2. Out-of-order messages

A consumer may receive `RefundSucceeded` before `RefundRequested` from separate channels, or receive a retried event hours later. Define **business ordering**, monotonic state transitions, and orphan-event handling—never sort solely by timestamps from two different machines.

### 17.3. Consistency windows

A mismatch visible for a few seconds can just be normal eventual consistency. Detectors should apply:

- Grace periods for propagation/event lag.
- Watermarks/sequences when scanning projections.
- "Observed twice" checks or source verification prior to fixing where appropriate.
- Per-event and per-workflow SLAs.
- Never stretching grace periods so wide that real violations hide.

### 17.4. Detecting genuinely dropped events

If the lag window expires and an event is still absent, comparing the source, outbox, and inbox reveals whether the event never published, landed in a DLQ, or failed mapping. When repairing, preserve event identity/contract so consumers do not interpret it as a brand-new business event.

## 18. Case data and APIs require business-grade security

Reconciliation cases can hold payment details, addresses, documents, access logs, and sensitive decisions.

Enforce:

- Authorization by team, role, tenant, and sensitivity tier.
- Data masking and least-privilege access.
- Encryption and evidence provenance controls.
- Retention policies aligned with legal obligations and company rules.
- Never place secrets, raw payment cards, passwords, or private keys in cases/logs.
- Immutable or tamper-evident audits for critical decisions/actions.
- Distinguish user identity from service identity on every command.
- Time-bounded break-glass procedures with justification and post-use review.
- Rate limits and restricted permissions for re-drive/replay tools.
- Prevent SSRF/path injection if operator tools fetch partner URIs/files.

An overly broad repair tool can be riskier than the original system bug. Build **domain-specific repair endpoints** instead of granting arbitrary table `UPDATE` privileges.

## 19. Observability and SLOs for real-world recovery

### 19.1. Detection metrics

- Stuck transactions by state and age.
- New mismatches per minute by category and source.
- Outbox backlog/oldest age, inbox pendings, DLQ counts.
- Provider unknown-outcome rate.
- Saga compensation failure rate.
- Rate of event/projection lag exceeding thresholds.
- Latency from business action to verified outcome.

### 19.2. Resolution metrics

- **Time to detect (TTD):** duration from discrepancy onset to detection.
- **Time to reconcile:** duration to gather sufficient evidence.
- **Time to resolve (TTR):** duration from detection to valid business outcome.
- Rates of auto-resolved, manually resolved, escalated, and reopened cases.
- Percentage of unowned or SLA-breached cases.
- Failed manual actions or unintended side effects caused.
- Remaining `UNKNOWN` outcome rate.
- Monetary value, orders, or units impacted—not just case counts.
- Time from accepted correction to provider confirmation.
- Reconciliation false-positive rate if measurable.

### 19.3. Impact-weighted metrics

A 100-million-VND payment case carries different risk from a delayed notification. Segment dashboards by:

- Monetary/inventory value or affected customer count.
- Business type, tenant/product/region.
- Priority/severity and deadline.
- Unknown status, pending action, unresolved status.
- Partner channel and technical root cause.

Avoid ultra-high-cardinality metric labels like `caseId` or `orderId`; keep IDs in traces/logs/searchable case stores, aggregating metrics by category.

### 19.4. Sample SLOs

Illustrative targets, not defaults:

- 99.9% of capture outcomes known or tracked by an owned case within 10 minutes.
- Zero high-priority refund cases unclaimed past 1 hour.
- 99% of expired reservations released or flagged within 15 minutes.
- 100% of manual monetary adjustments carry evidence, reason, and audit.
- 99% of outbox events published within 30 seconds under normal load.
- Every `RESOLVED` case passes post-action verification per policy.

An API with 99.99% availability can still suffer a major business incident if money stalls without reconciliation. Measure SLOs on **business outcomes**.

### 19.5. Tracing

~~~text
customer checkout request
  | correlationId=checkout-742
  v
OrderCreated --> ReserveStock --> CapturePayment
                                       |
                                  timeout / UNKNOWN
                                       |
                            ReconciliationCase rc-82017
                                       |
                            Provider status lookup
                                       |
                           Manual review / resolution
                                       |
                              Post-fix verification
~~~

HTTP request traces expire long before manual cases close. Use correlation/business IDs to link logs, events, workflows, cases, and actions without keeping one span open for hours.

## 20. Runbook for handling an `UNKNOWN` payment case

### Phase 1 — Intake and risk containment

1. Claim case; verify severity and owner.
2. Identify customer/order/payment/provider references.
3. Check whether any new capture/refund request is currently in flight.
4. Block **unsafe duplicate commands** while prior outcome remains unknown.
5. Assess customer impact and committed deadlines.
6. Never announce "succeeded/refunded" without evidence.

### Phase 2 — Evidence collection

1. Read payment attempt state, ledger entries, and idempotency key.
2. Query provider status via merchant/provider reference.
3. Inspect webhook inbox, DLQ/outbox, and delivery state.
4. Check settlement files or authoritative reporting channels if needed.
5. Normalize amount, currency, transaction type, and timestamps.
6. Save evidence with source and retrieval timestamp.

### Phase 3 — Decision

| Finding | Potentially Appropriate Action |
| --- | --- |
| Provider confirms capture `SUCCEEDED`, internal `PENDING` | Repair internal state/event after verifying identities |
| Provider reliably confirms `FAILED`/`NOT_EXECUTED` per contract | May retry same intent with proper idempotency |
| Provider still `UNKNOWN` | Keep pending, schedule re-query, escalate |
| Provider shows two unintended captures | Investigate duplicate; decide refund/adjustment per policy |
| Ledger and provider conflict | Investigate settlement; never invent entries to pretty up UI |
| Suspected fraud | Route to Risk team per procedure |

### Phase 4 — Executing remediation

1. Create proposed action and verify role/approval.
2. Confirm version/preconditions still hold.
3. Invoke domain-specific action with a stable idempotency key.
4. Track `actionId` to terminal outcome.
5. If response times out, never retry with a new operation; query outcome.
6. Record audit, reason, evidence, and provider/ledger links.

### Phase 5 — Re-reconciliation and closure

1. Query authoritative sources post-repair.
2. Verify order/payment/ledger invariants.
3. Verify no duplicate side effects occurred.
4. Update customer/support per policy.
5. Close case with resolution code and evidence.
6. File root-cause issue if systemic.

## 21. Java/Spring example: stateful reconciliation job

Structural pseudocode, not a standalone runnable package. Production requires transactions, repositories, security, network clients, metrics, and tests.

### 21.1. Modeling evidence via algebraic types

~~~java
sealed interface CaptureEvidence
        permits CaptureConfirmed, CaptureRejected, CaptureUnknown {}

record CaptureConfirmed(
        String providerTransactionId,
        BigDecimal amount,
        String currency) implements CaptureEvidence {}

record CaptureRejected(String providerCode)
        implements CaptureEvidence {}

record CaptureUnknown(String reason, Instant checkedAt)
        implements CaptureEvidence {}
~~~

Never treat an exception as "rejected" when it was merely a connection drop. For amounts, use domain monetary types with explicit currency and precision rules.

### 21.2. Reconciler querying before deciding

~~~java
public final class PaymentReconciler {
    private final PaymentRepository payments;
    private final ProviderGateway provider;
    private final ReconciliationCaseRepository cases;

    public void reconcile(String paymentId) {
        Payment payment = payments.load(paymentId);

        if (payment.isFinalAndVerified()) {
            cases.closeIfNoOpenAction(paymentId, "ALREADY_CONSISTENT");
            return;
        }

        CaptureEvidence evidence =
            provider.lookupCapture(payment.merchantReference());

        switch (evidence) {
            case CaptureConfirmed confirmed ->
                cases.recordProposedCorrection(
                    paymentId,
                    confirmed.providerTransactionId(),
                    "SYNC_CAPTURE_CONFIRMED");

            case CaptureRejected rejected ->
                cases.recordFinding(
                    paymentId,
                    "PROVIDER_REJECTED",
                    rejected.providerCode());

            case CaptureUnknown unknown ->
                cases.scheduleRecheckOrEscalate(
                    paymentId, unknown.reason());
        }
    }
}
~~~

Not every `CaptureRejected` permits creating a new capture; verify business deadlines and provider contracts. `recordProposedCorrection` **does not mark payment succeeded**: it records data for policies/handlers to decide and execute safely.

### 21.3. Domain command validating preconditions

~~~java
@Transactional
public RepairActionResult confirmCapture(
        ConfirmCaptureCommand cmd,
        OperatorIdentity operator) {

    security.requirePermission(operator, "payment.repair");
    approvalPolicy.validate(cmd.approvalId(), operator, cmd);

    Payment payment = payments.lockById(cmd.paymentId());

    // A retried request must return the same logical outcome.
    RepairActionResult existing =
        actions.findByIdempotencyKey(cmd.idempotencyKey());
    if (existing != null) return existing;

    payment.requireStateAllowedForCaptureRepair();
    payment.requireVersion(cmd.expectedVersion());
    evidenceVerifier.verifyProviderCapture(
        cmd.evidenceId(), payment);

    RepairAction action = payment.confirmExternalCapture(cmd);
    payments.save(payment);
    actions.save(action);
    outbox.save(PaymentCaptureReconciled.from(payment, action));

    return RepairActionResult.from(action);
}
~~~

Production logic must guard against unique-constraint races when two requests with the same key arrive concurrently; checking `find` before `insert` alone is insufficient. Strictly verify approvals and evidence, updating transactions/entries per the formal ledger model.

### 21.4. Batched and rate-limited scheduler

~~~java
public void scheduledPass() {
    for (PaymentId id : payments.findStalePendingPage(
            Instant.now().minus(Duration.ofMinutes(10)), 200)) {
        reconciliationQueue.enqueueIfNotActive(id);
    }
}
~~~

Sketch only. Across multiple replicas, enforce claiming/leases, idempotent enqueuing, pagination, and checkpoints to avoid scanning the same records infinitely. Use DB job tables or broker queues fitting scale and ops maturity.

### 21.5. Dedicated events for manual actions

Emit operational/audit events such as:

- `ReconciliationCaseOpened`
- `ReconciliationEvidenceUpdated`
- `RepairActionApproved`
- `RepairActionExecuted`
- `RepairActionVerificationFailed`
- `ReconciliationCaseResolved`

These are **audit/operational events** for tracking and integration—not every event belongs on public topics. Distinguish "repair approved" from "repair took effect" so consumers do not misinterpret them.

## 22. Illustrative SQL for anomaly discovery

### 22.1. Finding overdue pending payments

~~~sql
SELECT payment_id, merchant_reference, status, updated_at
FROM payments
WHERE status IN ('CAPTURE_PENDING', 'CAPTURE_UNKNOWN')
  AND updated_at < :cutoff
ORDER BY updated_at
LIMIT :batchSize;
~~~

On large DBs, index `(status, updated_at)`, use cursor/keyset pagination, and limit scan frequency. Never run unbounded scans on hot tables.

### 22.2. Finding expired yet still active reservations

~~~sql
SELECT reservation_id, order_id, expires_at, version
FROM inventory_reservations
WHERE status = 'ACTIVE'
  AND expires_at < :now
ORDER BY expires_at
LIMIT :batchSize;
~~~

An "`ACTIVE` past `expiresAt`" reservation is a reconciliation candidate, yet before releasing, verify policy and order/fulfillment state per contract.

### 22.3. Finding stuck outbox entries

~~~sql
SELECT event_id, aggregate_id, event_type, created_at
FROM outbox
WHERE published_at IS NULL
  AND created_at < :cutoff
ORDER BY created_at
LIMIT :batchSize;
~~~

Do not assume the broker never received an event solely because `published_at` is `NULL`; the relay may have published and crashed before marking it. Recovery may publish duplicates, so consumers must be idempotent.

### 22.4. Never fix directly with arbitrary `UPDATE`s

~~~sql
-- Do not use statements like this as a business operation:
UPDATE payments SET status = 'CAPTURED'
WHERE payment_id = :paymentId;
~~~

This bypasses evidence, ledgers, versions, idempotency, outboxes, audits, and business rules. If a severe outage forces DB-level data repair, require a dedicated runbook with backups, peer review, approval, bounded scope, action logs, and post-verification—never make it the default repair method.

## 23. Testing recovery: injecting faults at exact boundaries

A thorough test suite injects faults where **ambiguous states** arise, not merely returning 500 before any write.

### 23.1. Fault matrix

| Fault Injection Point | Risk | What to Verify |
| --- | --- | --- |
| Crash after DB commit, before event publish | Missing downstream signal | Outbox recovers and consumer is idempotent |
| Crash after publish, before marking outbox | Duplicate event | No duplicate side effects |
| Provider succeeds, response times out | Unknown outcome | Lookup before retry; no double charge |
| Compensation retry while earlier step runs | Race | State/lease/version guards protect |
| Stale callback arrives after terminal state | Regression | Monotonic transition/version checks |
| Operator double-clicks action button | Duplicate manual action | Idempotency and single approval |
| Auto-repair races with manual action | Conflicting fixes | Preconditions/locks/cancel policies |
| Provider returns two IDs for one intent | Duplicate external operation | Detection, investigation, safe resolution |
| Projection lags by one minute | False positive | Grace window / watermark |
| Event lands in DLQ | Silent partial completion | Alerts, owner, safe re-drive |
| Ledger missing adjustment entry | Accounting mismatch | Case stays open |
| Partner lookup API down | Evidence unavailable | Escalation within SLA |
| Approval expires prior to execution | Unauthorized action | Rejects and requires refreshed approval |
| Operator lacks tenant scope | Unauthorized read/write | Data hidden, attempt audited |
| Case `RESOLVED`, late event arrives | Reopened mismatch | Reopens or spawns new case per policy |
| Event log retention expired | Incomplete replay | Snapshot/backfill or manual recovery |

### 23.2. Testing invariants

- Never two real captures for the same intent outside business rules.
- No case marked `RESOLVED` simply because a command was enqueued.
- Provider timeouts never automatically turn into `REJECTED`.
- When evidence is `UNKNOWN`, auto-repair never sends an unsafe new monetary command.
- Manual actions always carry operator, reason code, evidence, and version.
- Retrying the same idempotency key never creates two adjustments.
- New cases get an owner or auto-assignment within SLA.
- Unverified read models never serve as proof a provider settled funds.
- Reconciliation retries never alter outcomes after a valid terminal resolution.
- When auto and manual race, only an action passing live preconditions takes effect.

### 23.3. Partner contract tests

Providers can change how they report pending, `NotFound`, settlement schedules, or IDs. Contract tests must distinguish:

- Transaction truly does not exist.
- Transaction is processing / not yet queryable.
- Transient system error.
- Final succeeded outcome.
- Final declined outcome.
- Duplicate or delayed callbacks.

In particular, a provider returning 404 during eventual-indexing windows does not prove "capture never happened." Base this on verified contract behavior, never guesswork.

### 23.4. Game days and drills

In safe isolated environments, rehearse:

1. Intentionally stalling a reconciliation job.
2. Delaying webhooks by a minute.
3. Killing a worker between DB write and ACK.
4. Simulating partner lookup downtime.
5. Having two operators open the same case concurrently.
6. Racing auto-repair just before manual claim.
7. Executing an approval whose underlying data mutated.
8. Re-driving a DLQ into a staging consumer.
9. Verifying dashboards, alerts, on-call routing, and audits.
10. Reconciling final monetary totals and states for zero duplicates.

Never trigger real-money transactions or mutate production customer data without formal approval and isolation.

## 24. Operating at scale: priority, capacity, and backlogs

### 24.1. A reconciliation backlog is a business queue

During an extended payment provider outage, hundreds of thousands of pending transactions can pile up. You cannot query the provider for all of them every second. Use:

- Batching and per-provider rate limits.
- Retries with exponential backoff and jitter.
- Priority by risk/value and deadlines.
- Tenant/customer fairness.
- Admission control and worker concurrency caps.
- Query schedules aligned with provider policies.
- Bulk reconciliation via settlement files when more reliable.
- Post-incident surge capacity to drain backlogs.

### 24.2. Simple capacity estimation

Suppose each reconciliation takes 2 seconds wall-clock on average and 20 effective workers run: theoretical throughput is ~10 checks/sec (600/min) absent rate limits or lock contention. With 30,000 backlogged cases, one pass takes at least ~50 minutes ideally—excluding multi-attempt cases and incoming traffic.

This is an illustrative calculation, not a guarantee. Real throughput is bounded by partner APIs, databases, retry counts, processing distributions, and financial/security limits.

### 24.3. Preventing starvation

Low-value cases must not starve forever behind high-value cases. Use aging priorities, per-class quotas, deadline queues, and escalation rules, with explicit SLOs per tier.

### 24.4. Case and evidence cleanup

Closing a case does not mean deleting it immediately. Keep retention/audits per policy. Once past retention, retain minimal summaries or purge sensitive data per regulations so evidence stores do not become long-term breach targets.

## 25. Detailed scenario: paid order, failed shipment

### 25.1. Sequence of events

1. Ordering creates `order-742` `PENDING`.
2. Inventory reserves stock successfully.
3. Payments captures 500,000 VND successfully.
4. Fulfillment sends `CreateShipment`; carrier creates `ship-9`.
5. `CreateShipment` response times out.
6. Saga assumes `CreateShipment` failed and tries to cancel; carrier returns "not found" due to indexing lag.
7. After several attempts, compensation status remains unclear.
8. Order stays `COMPENSATING`; customer sees money charged with no delivery schedule.

### 25.2. What NOT to do

- Never auto-create a new shipment under a fresh request ID without knowing whether `ship-9` exists.
- Never mark the order "cancelled" while payment refund remains `UNKNOWN`.
- Never release inventory holds if fulfillment already consumed the stock.
- Never send an "order delivered" email based on a timeout or stale projection.
- Never tell the customer to pay again simply because the UI missed `PaymentCaptured`.

### 25.3. Reconciliation flow

~~~text
Stuck saga detector
    |
    v
Case opened: SHIPMENT_OUTCOME_UNKNOWN
    |
    +--> Query Payments: capture confirmed 500,000 VND
    +--> Query Inventory: reservation active
    +--> Query carrier by merchant shipment key: ship-9 exists
    +--> Query carrier status: LABEL_CREATED, not dispatched
    |
    v
Policy: resume fulfillment with existing ship-9
    |
    v
Fulfillment.AttachExistingShipment (idempotent)
    |
    v
Ordering updates business state through valid events
    |
    v
Reconcile invariant, close case after verification
~~~

If the carrier lacks lookup APIs or states are too complex, route to manual review to contact the partner. If already dispatched or uncancellable, select an alternate business path instead of forcing the system back to pre-order state.

### 25.4. Manual decision tree

If the carrier confirms the shipment exists:

- Can we attach the existing shipment and continue?
- What is the parcel's actual physical status?
- Were label/carrier fees already incurred?
- Can it be cancelled without additional obligations?
- If the customer already requested cancellation, who approves refund vs. return?
- Should we proactively send an honest status update to the customer?

If the carrier cannot confirm:

- Escalate to carrier support.
- Place case in `AWAITING_PROVIDER_EVIDENCE` with a deadline.
- Restrict operations that could create duplicates.
- Agree on customer-service remediation if delays persist.

## 26. Another scenario: entitlement not granted after payment

An e-learning platform collects payment successfully, yet the user still cannot access the course. This may not be a payment error, but a dropped event or failing entitlement consumer.

Approach:

1. Verify payment capture at Payments/provider.
2. Check Entitlement DB by `userId`/`courseId`/purchase intent.
3. Inspect `PaymentCaptured` outbox and Entitlement inbox.
4. If the event was dropped, emit a recovery event/command with a stable ID via the domain owner.
5. If entitlement was granted yet its projection lags, rebuild the projection.
6. If the course was retired or the user is ineligible, decide on a refund or course transfer.
7. Notify "access granted" only after the entitlement owner confirms.
8. Audit lost-access duration and apply goodwill/compensation per policy if applicable.

Fast self-healing is possible if entitlement granting is idempotent and conditions hold. Otherwise, manual policy handling is required.

## 27. When is a separate reconciliation platform unnecessary?

In a small application, you may have:

- One database.
- Few or no external systems.
- Idempotent jobs where local rollbacks suffice.
- Very rare exception cases.

A scheduled query, an exception table, and a simple dashboard may suffice—no need to buy a workflow engine or build a shared platform.

Conversely, as transaction values, shipment volumes, partners, audit demands, and services grow, invest in an **owned reconciliation capability** with a case store, policies, alerts, safe remediation tools, and audits. Whether hosted standalone or inside a service does not change correctness requirements.

## 28. Organizational boundaries and responsibilities

### 28.1. Who owns what?

| Capability | Suggested Owner | Responsibility |
| --- | --- | --- |
| Payment outcomes | Payments/domain team | Provider contracts, ledger, idempotency |
| Refund decisions | Payments + business policy owner | Refund eligibility, approvals, obligations |
| Inventory holds | Inventory team | Reservation state and release semantics |
| Shipping state | Fulfillment team | Carrier APIs and shipments |
| Case operations | Authorized Operations/support | Investigation, approvals, runbook execution |
| Reconciliation platform | Platform or domain owner | Scheduler, case store, audit, dashboards |
| Incident response | On-call / Incident commander | Coordination, severity, customer comms |
| Accounting/compliance | Authorized finance/compliance team | Ledger reconciliation, adjustments, evidence retention |

Never let a "reconciliation team" hold global admin privileges to override every business domain unilaterally. Domain owners expose controlled repair commands; operational teams execute within delegated authority.

### 28.2. Useful escalation paths

- Insufficient evidence → domain owner / provider support.
- Monetary action above limits → Payments / Finance approval.
- Suspected fraud → Risk / Fraud team.
- Personal data or access issues → Security / Privacy.
- Multiple cases sharing one root cause → Incident response.
- Customer deadline breach → Customer Support and policy owner.

Effective escalation specifies **person, permissions, SLA, and expected output**, rather than sending a vague "please check" email.

## 29. Practice exercise A — payment with ambiguous outcome

**Context:** travel hotel-booking app. Booking initiates a 1,500,000 VND charge. Payment provider times out. A `CAPTURED` webhook arrives 30 minutes late; meanwhile, the saga attempted to cancel the booking and issued a refund, which also timed out.

**Requirements:**

1. Diagram states for `Booking`, `Payment`, `Refund`, and `ReconciliationCase`.
2. Explain why the timeout does not permit concluding payment `FAILED`.
3. Propose the IDs and idempotency keys that must be persisted.
4. Design reconciliation checks before retrying capture or refund.
5. Specify when automatic refund is permitted vs. requiring an operator.
6. When `CAPTURED` arrives after `Booking` is `CANCELLED`, which actions remain valid?
7. If the refund executed yet its callback dropped, how do you avoid double refunding?
8. Design honest user messaging while outcomes remain `UNKNOWN`.
9. Define `RESOLVED` criteria for the reconciliation case.
10. Propose 8 fault-injection tests across commit, publish, ACK, callback, and manual action boundaries.

### Reference solution hints

Persist stable payment intent and provider references; query provider to verify capture without creating a second capture while `UNKNOWN`. Refund commands use a dedicated idempotency key for the same refund intent. Payments/refunds can have multiple attempts yet one business outcome. Close the case only once booking/payment/refund satisfy final policy. If booking was cancelled while capture succeeded, confirmed refund may apply depending on service/partner terms. Late webhooks require version/state preconditions so bookings are never unintentionally resurrected.

## 30. Practice exercise B — inventory held after order cancellation

**Context:** system handles 30,000 reservations daily. A scheduler releases expired holds. A deployment halts the job for 2 hours; on restart, many reservations already changed state because fulfillment executed.

**Requirements:**

1. Query candidate holds using indexed lookups.
2. Design a grace window to prevent false positives.
3. Distinguish `ACTIVE`, `RELEASED`, `EXPIRED`, `CONSUMED`, and `UNKNOWN`.
4. Propose `ReleaseReservation` with `expectedVersion`.
5. Run multiple reconciliation workers without duplicate releases.
6. Should all overdue reservations be force-released?
7. When Inventory and Fulfillment disagree, what evidence must be gathered?
8. Under what conditions should a manual case open?
9. Define backlog, oldest age, auto-repair success, and manual escalation metrics.
10. Design a backlog drain rollout that avoids overloading Inventory DB.

### Reference solution hints

Scan by status/expiry using batched keyset pagination, worker concurrency caps, and idempotent releases. Check reservation state/version and link to fulfillment. Never force-release `CONSUMED` records or holds with active dispatch commands. When uncertain, open an owned case with a deadline and close only after verification.

## 31. Practice exercise C — payment ledger discrepancy

**Context:** end-of-day internal records show 9,800 captures while the provider settlement file lists 9,795 rows. Some transactions are partial captures and some settlements deduct fees.

**Requirements:**

1. Explain why comparing row counts and raw sum totals fails.
2. Identify IDs, currencies, fees, transaction types, and accounting dates to normalize.
3. Design mismatch categories and classification rules.
4. Describe storing evidence without leaking sensitive data.
5. How do you handle a capture with a provider reference missing from the ledger?
6. Should the internal database be edited directly to match the file?
7. Explain the role of manual approvals in ledger adjustments.
8. Design reports for unresolved amounts and case aging.
9. Propose idempotent reconciliation reruns that never duplicate adjustments.
10. Define completion criteria for end-of-day reconciliation.

### Reference solution hints

Compare matching transaction types and values in the same currency, accounting for partials and fees per contract. Log and triage mismatches. For monetary corrections, use authorized ledger adjustments/reversals, re-reconcile, and audit. Reruns must be idempotent by batch ID, transaction ID, and adjustment intent; never tweak statuses just to make charts look clean.

## 32. Sample ADR: reconciliation and manual intervention for payment Sagas

~~~markdown
# ADR: Reconciliation and Exception Handling When Saga Auto-Recovery Fails

## Context
Checkout coordinates Order, Inventory, Payments, and Shipping.
Compensations do not always succeed and external timeouts
can leave UNKNOWN outcomes. Currently some PENDING cases
lack owners, reconciliation lags, and staff intervene via SQL.

## Decision
- Domain services retain sources of truth and repair via command APIs.
- Every workflow keeps stable correlation/business operation IDs.
- Add scheduled reconciliation for overdue states.
- Before retrying external side effects, query outcome by reference.
- Enforce outbox/inbox/idempotency and version preconditions.
- Open ReconciliationCase for unrecovered mismatches or unknowns.
- Auto-repair only per approved policy, with post-action verification.
- Manual repair runs through Ops Console with RBAC, evidence, reason, and audit.
- Monetary adjustments use ledger entries/approvals, never direct SQL updates.
- Track stuck age, unknown outcomes, and unresolved cases.

## Options Considered
A. Simply increase retries / retry infinitely.
B. Ad-hoc SQL fixes and free-form tickets.
C. Reconciliation jobs + case management + repair commands.
D. Switch entire workflow to global distributed transactions.

## Rationale
Option C ensures owned, observable, audited recovery without assuming
external providers share transactions or compensations always succeed.

## Consequences
- Adds case store, scheduler, dashboards, and runbooks.
- Requires RBAC/approvals for manual actions.
- Requires keys/versions and producer/consumer idempotency.
- Incurs provider reconciliation and evidence retention costs.

## Metrics and Validation
- SLO on knowing outcomes or assigning owners for overdue transactions.
- Time to detect / time to resolve per case type.
- Auto-fix vs. manual-escalation rates.
- Tests for unknown outcomes, late callbacks, duplicates, and operator races.
- Ledger/provider/Order reconciliation after every monetary action.

## Review Triggers
- Case volume exceeds manual handling capacity.
- Provider introduces new lookup or idempotency APIs.
- New discrepancy classes or compliance requirements emerge.
~~~

## 33. Pre-production checklist

**Business definitions and evidence sources**

- [ ] Every transaction type has a clear source of truth and owner.
- [ ] `UNKNOWN` outcomes are distinct from `FAILED`.
- [ ] Testable invariants exist for money, stock, and entitlements.
- [ ] Settling windows, deadlines, and priorities are defined.
- [ ] Valid partial captures/refunds/shipments are accounted for.

**Detection and recording**

- [ ] Business operation IDs, provider references, event IDs, and saga IDs exist.
- [ ] Outbox/inbox or equivalent loss/duplicate protections are in place.
- [ ] Scheduled reconciliation detects stuck/expired/mismatched items.
- [ ] Event-based detection and batch settlement checks exist where needed.
- [ ] Reconciliation jobs have retries, backoff, quotas, and checkpoints.
- [ ] Case store tracks evidence, owners, SLAs, and lifecycles.

**Safe remediation**

- [ ] Auto-repair runs only under approved policies with sufficient evidence.
- [ ] Repair commands route through domain owners—no cross-database SQL.
- [ ] Idempotency keys and version/preconditions are checked at execution time.
- [ ] Clear behavior exists when repair responses time out or providers stay `UNKNOWN`.
- [ ] Post-action verification runs before marking `RESOLVED`.
- [ ] Monetary adjustments carry ledger entries, reasons, and risk-based approvals.
- [ ] Late callbacks/events cannot improperly overwrite terminal states.

**Manual intervention**

- [ ] Ops Console shows timeline, evidence, root cause, and allowed actions.
- [ ] RBAC, tenant isolation, and complete audits are enforced.
- [ ] Sensitive actions enforce maker-checker or formal approval flows.
- [ ] Alerts fire when cases breach SLAs or lack owners.
- [ ] Clear escalation paths reach domain/provider/risk/finance teams.
- [ ] Manual actions tolerate double-clicks, retries, and races with automation.
- [ ] Break-glass procedures exist for emergencies, logged and reviewed.

**Operations and verification**

- [ ] Track count, age, value, and severity of unresolved cases.
- [ ] SLOs cover detection/resolution and `UNKNOWN` outcomes.
- [ ] Tested crashes between DB commit–publish, ACKs, external timeouts, and late callbacks.
- [ ] Tested duplicate retries, compensation failures, and manual/auto races.
- [ ] Recovery runbooks and safe procedures exist for provider outages.
- [ ] Periodic reconciliation compares repair outcomes against authoritative sources.
- [ ] Postmortems drive fixes preventing recurring anomalies.

## 34. Summary

In distributed transactions, **retries, idempotency, sagas, and compensations form the first automated layer of recovery**, not a guarantee that every workflow returns cleanly to perfection. When external outcomes are ambiguous, sources conflict, or compensations fail, systems need a clear workflow to **reconcile truth, choose safe repairs, and hand off cleanly to humans**.

This capability must be designed from the start:

- **Detection:** never let `PENDING`, `UNKNOWN`, `COMPENSATING`, or discrepancies linger unseen forever.
- **Evidence literacy:** understand sources of truth, identifiers, terminal states, latencies, and limits of every system.
- **Safe remediation:** use domain-owned commands, idempotency, preconditions, and re-verification instead of arbitrary data edits.
- **Human in the loop:** provide cases, permissions, approvals, audits, SLAs, escalations, and decision-support UIs.
- **Track business outcomes:** do not stop at message ACKs or HTTP 200—verify whether funds, goods, and entitlements actually reached acceptable states.

A mature architecture does not demand that **every failure heal automatically**. It guarantees that **when automated recovery fails, the system still preserves evidence, clear accountability, and a safe, verifiable path to remediation**.
