# Audit Trails and Change Provenance Tracking

In a microservices architecture, a record may be created in one service, updated by a background job, emitted through a message broker, aggregated in a data warehouse, and surfaced on another report or API. When a customer asks "Who changed the order status?", security asks "How was this access granted?", or data teams ask "Which tables produced this metric?", the system needs reliable evidence rather than scattered application log lines.

An **audit trail** records actions and changes requiring accountability: the acting principal, action, target object, timestamp, outcome, and context. **Change provenance / data lineage** shows which systems, versions, and processes created, transformed, and transmitted data to produce its current state.

The goal is not to dump "everything into one log," but to design an evidence chain that is **factually accurate, linkable, tamper-resistant, protective of sensitive data, queryable, and governed by a clear lifecycle**. Audit logs, distributed traces, transaction logs, and data lineage are related, yet each answers different questions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish audit trails, activity logs, operational logs, traces, event sourcing, CDC, and data lineage.
2. Determine the subjects, actions, outcomes, and granularity required for critical changes.
3. Design an audit event schema with `actor`, `subject`, `resource`, `action`, `outcome`, `eventId`, `timestamp`, `correlationId`, and `schemaVersion`.
4. Trace a change path across HTTP, RPC, message brokers, databases, CDC, ETL/ELT, and reports.
5. Understand atomicity and failure modes when writing business data concurrently with audit events.
6. Apply transactional outboxes, idempotent consumers, and versioning to prevent lost, duplicated, or out-of-order events.
7. Analyze append-only storage, access controls, integrity verification, retention, and auditing access to the audit log itself.
8. Record before/after values or diffs without exposing tokens, PII, secrets, or unnecessary business content.
9. Build queries, tests, and investigation workflows grounded in provenance-backed evidence.

## 2. Why Microservices Make Auditing Harder

A single transaction can span many components:

~~~text
Client
  |
  v
API Gateway (authentication)
  |
  v
Order Service ----------> Order DB
  |                           |
  |                           +-- CDC / Outbox
  |                                  |
  +--> Event Broker <----------------+
         |
         +--> Billing Service ---> Billing DB
         |
         +--> Notification Worker
         |
         +--> Analytics Pipeline ---> Warehouse ---> Dashboard
~~~

Questions that arise include:

- Who changed the shipping address, and what permissions did they hold at that moment?
- Did the `PAID` status come from an API call or a reconciliation job?
- Did an `OrderUpdated` event get replayed, causing duplicate writes?
- Which SQL transformation version is the revenue report using?
- When a dashboard metric shifts, which source table, event schema, or code deploy changed?
- When did an admin view sensitive data, and in which tenant?
- Can we prove no unauthorized edits or deletions happened to audit records?
- Which events are still sitting in the outbox awaiting delivery to the audit store?

A trace ID links calls within a request, yet traces are often sampled and short-lived. A database audit trigger sees row mutations, yet may not know the authenticated end user or business justification. A broker holds messages, yet retention and consumer replays do not automatically guarantee a complete history. Design linkage **by purpose**, rather than picking one log type and expecting it to solve everything.

## 3. Distinguishing Types of Evidence

| Mechanism | Primary Purpose | What It May Lack |
|---|---|---|
| **Audit trail** | Account for who did what, to which resource, with what outcome, and when | Does not fully describe performance or every low-level technical step |
| **Application/operational log** | Error diagnosis, alerts, runtime health | Lacks integrity, retention, and business context required for audits |
| **Distributed tracing** | Follow requests across services, pinpoint latency/errors | Sampling, short retention; not a ledger of every mutation |
| **Database transaction log / WAL** | Storage-level recovery and replication | Does not automatically attach business identity or action reason |
| **Change Data Capture (CDC)** | Stream database changes into event pipelines | Captures row diffs but often lacks authorized actor/reason |
| **Event sourcing** | Store domain event sequence as source to rebuild state | Does not inherently cover all read/admin actions |
| **Data lineage** | Trace data provenance/transforms across datasets/jobs | Does not always show who clicked edit on a single record |
| **Security access log** | Track logins, queries, permissions, and data access | Does not replace business object state history |
| **Deployment/change record** | Record which artifact/config/schema was deployed | Does not directly provide data lineage for a report row |

For example, `GET /users/42` returning 200 may be an operational access log. If reading sensitive profile data is an auditable action, emit an **audit access event** carrying resource class, governed purpose/justification, actor, and outcome—do not keep only `GET /users/42 200` and consider it sufficient proof.

**Principle:** define the legal, security, operational, and business purpose of each data category before deciding where to store it. Never assume every logging framework satisfies organizational audit requirements.

## 4. Scope of Actions Requiring Auditing

You do not need to record every read of every cache key, yet events impacting critical data or permissions generally merit review:

- Creating, modifying, deleting, transitioning state, or restoring business resources.
- Granting/revoking permissions, changing roles, locking/unlocking accounts, modifying access policies.
- Viewing, exporting, downloading, or sharing sensitive data when required by policy.
- Modifying production configuration, feature flags, secret references, or runtime identities.
- Financial transactions, refunds, reconciliations, manual data corrections.
- Migration jobs, backfills, corrections, bulk updates, and message replays.
- Approving, rejecting, overriding, or changing process ownership.
- Changing schemas, transformations, data quality rules, or report data sources.
- Querying/copying/exporting audit data or modifying retention policies.

### 4.1. Action matrix

| Resource Type | Example Action | Evidence to Store |
|---|---|---|
| Order | `ORDER_ADDRESS_CHANGED` | Actor, order ref, safely scoped changed fields, before/after version, outcome |
| Payment | `PAYMENT_REFUND_APPROVED` | Approver, role, approval ID, permitted reference numbers, outcome |
| Access Control | `ROLE_GRANTED` | Actor, target principal, role, scope, policy version, reason/approval |
| Profile | `CUSTOMER_RECORD_EXPORTED` | Actor, resource class, count/safe filters, purpose, approved destination |
| Configuration | `PROD_CONFIG_UPDATED` | Deploying identity, config revision, namespace/service, change ticket |
| Data Pipeline | `TRANSFORM_JOB_COMPLETED` | Input dataset versions, code commit, output version, job run, quality status |
| Bulk Data | `BULK_CORRECTION_APPLIED` | Change request, modified record count, batch ID, dry-run evidence, outcome |

Record only **fields genuinely needed for accountability**. Audit logging is not a license to collect arbitrary PII or secrets. Card numbers, passwords, tokens, raw request bodies, and credentials must never automatically enter audit events.

## 5. What Questions Must an Audit Event Answer?

An audit event can follow this structure:

~~~text
Who      = which human or service identity performed it?
What     = which action, on which resource type?
When     = at what time, by which clock?
Where    = service, environment, tenant, region?
Why      = which business reason, approval, or change request?
How      = which API/job/command, identity, auth context?
Outcome  = succeeded, denied, failed, pending?
Link     = which related event, request, trace, transaction, version?
~~~

Not every field is always present. Yet the schema must distinguish clearly between what was **observed**, what is **unknown**, and what was **merely self-asserted by the client**. Never take `userId` from a request body and treat it as a trusted actor if the request is unauthenticated.

### 5.1. JSON audit event example

~~~json
{
  "eventId": "2df5101d-fd53-4bba-b090-4da9788b8c68",
  "schemaVersion": 2,
  "eventType": "ORDER_SHIPPING_METHOD_CHANGED",
  "occurredAt": "2026-11-12T03:15:24.112Z",
  "recordedAt": "2026-11-12T03:15:24.285Z",
  "environment": "production",
  "service": "order-service",
  "tenantRef": "tenant-42",
  "actor": {
    "type": "USER",
    "subjectRef": "user-ref-7b91",
    "authenticationMethod": "OIDC",
    "onBehalfOf": null
  },
  "resource": {
    "type": "ORDER",
    "reference": "order-ref-7812",
    "versionBefore": 17,
    "versionAfter": 18
  },
  "action": "UPDATE",
  "outcome": "SUCCEEDED",
  "changes": [
    {
      "field": "shippingMethod",
      "before": "STANDARD",
      "after": "EXPRESS"
    }
  ],
  "reasonCode": "CUSTOMER_REQUEST",
  "requestId": "req-8b72",
  "traceId": "acbd18db4cc2f85cedef654fccc4a4d8",
  "changeRequestId": null,
  "origin": {
    "entryPoint": "HTTP_API",
    "operation": "PATCH /orders/{id}"
  }
}
~~~

The identifiers above are illustrative and contain no real data. Fields like `subjectRef`, `tenantRef`, and `orderRef`, even if harmless-looking, may still link to individuals; govern them with access control, retention, and retrieval rules. `traceId` aids technical debugging but **is not authentication proof**.

### 5.2. Schema rules

- `eventId` is globally unique enough for deduplication, typically a UUID or policy-defined identifier.
- `schemaVersion` lets consumers interpret older and newer structures.
- `eventType` and `action` use bounded enums; avoid turning arbitrary text messages into categories.
- `occurredAt` is when the business action happened; `recordedAt` is when the audit system received or stored it.
- `actor` is populated from the verified security context—may be `USER`, `SERVICE`, `JOB`, or `ADMIN`.
- `resource.reference` identifies the target; if that ID is sensitive, use a controlled reference.
- `versionBefore`/`versionAfter` establish mutation order for **a single entity**.
- `outcome` reflects actual results; never mark `SUCCEEDED` before transaction commit.
- `reasonCode` supports accountability; never insert raw customer content or tokens.
- `traceId`, `requestId`, `causationId` support cross-system correlation without replacing the actor.
- `origin` records controlled entry points; avoid raw URLs containing query parameters or headers.

Never treat an audit event as an object dump holding full before/after records. When tracking changed fields, an allowlist of fields with classified values is far safer.

## 6. Who Is the Actor When a Change Traverses Multiple Services?

Multiple identities exist in a single request chain:

~~~text
End user:         user-ref-7b91
       |
       v
API Gateway:      gateway-service
       |
       v
Order Service:    orders-service-account
       |
       v
Async Worker:     reconciliation-worker
~~~

When Order Service records an order on a user's request, the business actor is typically the **authenticated end user**, while the executor is the workload. If `reconciliation-worker` proactively fixes data during a nightly job, the actor can be `SERVICE/JOB`, while the audit may record `initiatedBy` as the scheduler or change ticket.

Distinguish these scenarios:

- User directly performing an action.
- Admin acting **on behalf of** a customer via an authorized workflow.
- Automation service executing a pre-approved change.
- Scheduled batch job running independently of any user request.
- Events arriving from an external partner under their own credentials.
- Worker reprocessing a message originating from an earlier transaction.

### 6.1. Never trust client-supplied actor fields

Avoid:

~~~java
String actor = request.getHeader("X-User-Id");
audit.setActor(actor); // Any client can forge this header.
~~~

Retrieve identity from the **authenticated principal/security context** at a trusted boundary. When gateways forward identity downstream, enforce inter-service verification such as properly scoped token audiences, mTLS/workload identities, and stripping/overwriting untrusted inbound headers.

Never treat `traceparent`, `baggage`, or `requestId` as authentication sources, since callers can supply arbitrary values. These fields serve correlation, not proving who acted.

### 6.2. Delegation trails

If an admin mutates data on someone else's behalf, the audit may require:

~~~json
{
  "actor": {
    "type": "ADMIN",
    "subjectRef": "admin-ref-12"
  },
  "onBehalfOf": "customer-ref-83",
  "delegation": {
    "approvalId": "approval-2049",
    "scope": "ORDER_CORRECTION",
    "expiresAt": "2026-11-12T04:00:00Z"
  }
}
~~~

Reasons and approvals must originate from actual workflows, not arbitrary strings entered to legitimize actions. An audit event stating "approved" proves nothing if you cannot query the approval decision or policy active at that time.

## 7. A Single Operation Has Multiple Timestamps

An action begins, completes, and lands in audit storage at distinct moments:

~~~text
10:00:00.000 Request accepted
10:00:00.080 Database committed
10:00:00.095 Outbox event created (same transaction)
10:00:00.300 Message published
10:00:02.000 Audit sink ingested
10:00:03.100 Warehouse updated
~~~

Timestamps need clear semantics:

- `requestedAt`: request received.
- `occurredAt`: business event occurrence time.
- `committedAt`: database commit time, if provided and needed.
- `publishedAt`: broker publication time.
- `ingestedAt`: audit sink ingestion time.
- `processedAt`: consumer application time.

**Clocks across nodes can skew**, and messages can arrive out of order. Therefore, global event ordering cannot rely on timestamps alone. To reconstruct an entity's mutations, include an entity version, sequence number, or logical ordering. Across distinct entities/transactions, a single global order may not exist or may be prohibitively expensive to enforce.

### Avoid timezone mistakes

Store timestamps in an unambiguous format with explicit offsets, typically UTC ISO 8601. UIs can convert to viewer timezones, while storage and queries must stay unambiguous. Distinguish client-reported times from server-verified timestamps to prevent forged "past" timestamps.

## 8. Before/After and Diffs: What Should Be Stored?

An audit event describing a change may include:

1. **Changed field names only:** low sensitivity, though unable to show prior/new values.
2. **Normalized enum/bucket values:** helpful when not overly granular.
3. **Reference to a protected snapshot:** keeps raw data out of the audit system.
4. **Version/digest:** proves which version is referenced without exposing contents.
5. **Full diff:** used only when genuinely required, under strict access control, encryption, masking, and retention.

For example, changing shipping method can store:

~~~json
{
  "field": "shippingMethod",
  "before": "STANDARD",
  "after": "EXPRESS"
}
~~~

However, changing a shipping address should not dump full name, street number, phone number, and delivery notes into an audit record readable by many teams. Instead, record:

~~~json
{
  "field": "shippingAddress",
  "changeType": "UPDATED",
  "beforeRevision": 6,
  "afterRevision": 7,
  "sensitiveValue": "OMITTED"
}
~~~

If reconstructing old values is mandatory, store versions in an appropriately authorized record vault and put only the reference/version and reason in the audit log. Never treat unsalted hashes of emails/addresses as "anonymized," as they are vulnerable to dictionary attacks.

## 9. Designing Extensible Schemas

Audit event schemas should be versioned with compatibility rules:

~~~yaml
auditEvent:
  schemaVersion: 3
  required:
    - eventId
    - occurredAt
    - eventType
    - actor
    - resource
    - outcome
  optional:
    - requestId
    - traceId
    - causationId
    - approvalRef
    - changeSet
    - dataLineage
~~~

This is conceptual YAML, not an executable schema registry definition. A JSON Schema, Protobuf, or Avro schema can be managed in a registry with versioning and compatibility policies.

Changing field types or repurposing existing fields breaks consumers—especially since audit records may need to be read years later. Adding optional fields with clear semantics, consumer defaults, and stable enum meanings is much safer. When breaking changes are unavoidable, introduce a new event type/version with a migration/legacy-reader plan.

### Version is part of the evidence

An `ORDER_UPDATED` record with `schemaVersion=1` must not be interpreted using `version=4` business rules if semantics evolved. Accurate investigations may also need:

- Event schema version.
- Producer service artifact revision/commit.
- Data model/schema revision.
- Transformation version if processed through a pipeline.
- Policy/authorization rule version where relevant.
- Reference to the change/deployment record.

## 10. Three Common Audit Capture Strategies

### 10.1. Direct write from the application

The business service invokes an audit repository in the request path. Pros: full awareness of actor, reason, outcome, and domain semantics. Cons: easy to miss across different code paths; synchronous calls to external audit systems add latency or risk losing events on connection failures.

~~~text
HTTP Request
   |
   v
Business handler
   +--> update order
   +--> write audit record
~~~

Decide whether it uses **one transaction or two**. Writing the audit record after business commit means an audit sink outage leaves an unaudited order commit. Writing the audit record before DB commit risks recording `SUCCEEDED` even if the business transaction subsequently rolls back.

### 10.2. Database triggers or history tables

Triggers can emit history rows on every DB INSERT/UPDATE/DELETE. Pros: covers all DB mutation paths, including direct scripts. Cons: lacks business actor unless the app passes trusted context; adds write overhead; trigger logic is hard to maintain and misses read-only or non-DB API calls.

Triggers cannot automatically distinguish "customer-requested address edit" from "data-correction job." If applications share a DB account, transaction-level context must be securely sourced; never trust a session variable any DB user can arbitrarily set without enforcing privilege boundaries.

### 10.3. CDC from the transaction log

CDC streams committed changes from WAL/binlog into event pipelines. It works well for propagating row changes to build materialized views or data lineage. However, raw CDC sees "table/column changed" without knowing *why* or *who* the authenticated actor was.

Do not expose entire sensitive rows onto an audit topic simply because CDC is easy to configure. For business auditing, persist **minimized domain audit/outbox events** and let CDC relay that outbox table.

## 11. The Dual-Write Problem and Transactional Outbox

Suppose Order Service updates order state in PostgreSQL and then publishes `ORDER_STATUS_CHANGED` to a broker:

~~~text
BEGIN TRANSACTION
  UPDATE orders ...
COMMIT

PUBLISH audit event
~~~

If the process crashes **after DB commit and before publish**, the business record changed while the downstream audit sink never received the event.

Reversing the order is also unsafe:

~~~text
PUBLISH audit event
BEGIN TRANSACTION
  UPDATE orders ...
ROLLBACK
~~~

The audit sink may record "success" even though the data update rolled back. This is the **dual-write problem**: there is no default atomic transaction spanning a DB and a message broker.

### 11.1. Transactional outbox

Persist both the business change and the outbox event in the **same DB transaction**:

~~~text
Order Service
    |
    v
BEGIN TRANSACTION
    |
    +--> UPDATE orders SET status = ...
    |
    +--> INSERT INTO audit_outbox (...)
    |
COMMIT
    |
    v
Outbox Relay / CDC
    |
    v
Broker -> Audit Consumer -> Audit Store
~~~

When the transaction commits, both the business mutation and outbox row persist together; on rollback, both vanish. A relay reads the outbox and publishes asynchronously. If the relay crashes between publishing and marking sent, the message may be redelivered; **consumers must be idempotent**.

Pros: eliminates lost audit events caused by crashing mid-dual-write. Limits: does not guarantee end-to-end exactly-once delivery across broker and sink, does not establish global ordering across services, and does not protect against DB mutations bypassing the outbox write path.

### 11.2. At-least-once delivery and deduplication

Each event carries a unique `eventId`. The audit consumer can enforce a unique constraint:

~~~sql
CREATE TABLE audit_events (
    event_id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_ref TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_ref TEXT NOT NULL,
    resource_version BIGINT,
    outcome TEXT NOT NULL,
    payload JSONB NOT NULL
);
~~~

When receiving duplicate deliveries, inserting on `event_id` prevents duplicate records. Do not confuse "same `eventId`" with "two similar actions": never deduplicate solely on `orderId` or `action`, as a single order can legitimately undergo multiple updates.

### 11.3. Event ordering

Given two consecutive changes:

~~~text
Order 7812:
  version 17 -> 18  event A
  version 18 -> 19  event B
~~~

Network delays and retries can deliver B before A. Consumers can sort by `resourceVersion` when reconstructing history, but should only assert ordering within **the same resource** using monotonic versions assigned by a trusted source. When events lack versions, document ordering limitations rather than inferring truth solely from ingestion timestamps.

## 12. SQL Example: Business Table and Outbox

Suppose PostgreSQL stores orders and the outbox:

~~~sql
CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    tenant_ref TEXT NOT NULL,
    status TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE audit_outbox (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_audit_outbox_unpublished
  ON audit_outbox (occurred_at)
  WHERE published_at IS NULL;
~~~

The application runs a single transaction:

~~~sql
BEGIN;

UPDATE orders
   SET status = 'PAID',
       version = version + 1,
       updated_at = now()
 WHERE order_id = :order_id
   AND version = :expected_version;

-- Only INSERT into outbox if UPDATE affected exactly one row.
-- All actor, outcome, and version data must come from
-- the verified execution path and actual DB result.

INSERT INTO audit_outbox (
    event_id, aggregate_type, aggregate_id,
    aggregate_version, event_type, schema_version,
    occurred_at, payload
) VALUES (
    :event_id, 'ORDER', :order_id,
    :new_version, 'ORDER_STATUS_CHANGED', 2,
    now(), :safe_audit_payload
);

COMMIT;
~~~

This is illustrative SQL; `:order_id`, `:expected_version`, and `:safe_audit_payload` are application/driver placeholders, not literal psql syntax. The `version` check implements optimistic concurrency control: if `UPDATE` did not affect exactly one row, never emit a success audit record.

In production, determine relay privileges, batch sizes, locking, retries, poison-pill handling, cleanup, and backlog retention. Do not delete outbox rows before confirming publication, and expect redeliveries after errors.

## 13. Java Spring Boot Example: Emitting Audit Records per Domain Action

One pattern separates audit event types from business entities. The snippet below illustrates constructing a **safe payload** and persisting it transactionally; repositories and entities must be built for the project.

~~~java
public record ActorContext(
        String subjectRef,
        String actorType,
        String tenantRef) {}

public record AuditPayload(
        String eventType,
        String outcome,
        String resourceType,
        String resourceRef,
        long versionBefore,
        long versionAfter,
        String reasonCode,
        String actorRef,
        String actorType,
        String tenantRef,
        String correlationId) {}
~~~

Service handling the mutation:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
public class OrderStateService {
    private final OrderRepository orders;
    private final AuditOutboxRepository auditOutbox;

    public OrderStateService(
            OrderRepository orders,
            AuditOutboxRepository auditOutbox) {
        this.orders = orders;
        this.auditOutbox = auditOutbox;
    }

    @Transactional
    public void markPaid(
            UUID orderId,
            ActorContext actor,
            String correlationId) {

        Order order = orders.findByIdForUpdate(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        long oldVersion = order.getVersion();

        // Domain validation happens here:
        // actor is authorized and transition is valid.
        order.transitionToPaid();
        orders.save(order);

        AuditPayload payload = new AuditPayload(
                "ORDER_STATUS_CHANGED",
                "SUCCEEDED",
                "ORDER",
                order.getAuditReference(),
                oldVersion,
                oldVersion + 1,
                "PAYMENT_CONFIRMED",
                actor.subjectRef(),
                actor.actorType(),
                actor.tenantRef(),
                correlationId
        );

        auditOutbox.insert(
                UUID.randomUUID(),
                "ORDER",
                orderId,
                oldVersion + 1,
                payload
        );
    }
}
~~~

This is an architectural illustration, not a standalone compilable Java file; `OrderRepository`, `Order`, `AuditOutboxRepository`, and exceptions are project-defined types. When using JPA optimistic locking, actual versions may increment upon flush; do not guess `oldVersion + 1` unless mapping guarantees it. Read back the persisted version or execute a conditional UPDATE to capture the exact version.

Key invariants to preserve:

- Actor comes from the verified security context, never raw user-supplied headers.
- Business write and outbox write share the **same real transaction**.
- Domain payload contains only necessary enums/references/versions, never a full Order entity dump.
- `SUCCEEDED` events exist only upon transaction commit; failed/denied attempts requiring auditing go through a separate channel with explicit semantics.
- Relays forward post-commit; consumers deduplicate on `eventId`.
- Correlation IDs link related logs/traces without serving as authentication.

### 13.1. Auditing failed attempts

A denied request has no business transaction to commit. Nevertheless, security audits frequently require logging `ACCESS_DENIED` or `ADMIN_ACTION_REJECTED`.

Design a separate audit channel for attempts/outcomes with reliable persistence, timeouts, and outage policies. Distinguish:

- `ATTEMPTED`: who initiated the action.
- `DENIED`: system rejected per policy.
- `FAILED`: execution started but errored.
- `SUCCEEDED`: change committed or action completed per definition.

Never emit `SUCCEEDED` before commit. For actions with mandatory audit obligations, explicitly decide **fail-closed vs. degrade-open** if the audit sink fails; never silently swallow events in a `catch (Exception ignored)`.

## 14. Audit Trails Differ from Event Sourcing

An **audit trail** records evidence of actions/changes for accountability. **Event sourcing** treats a sequence of domain events as the source of truth to reconstruct state. They may share certain events, yet they are not identical.

Event sourcing example:

~~~text
OrderPlaced
  |
PaymentAuthorized
  |
OrderConfirmed
  |
ShipmentCreated
~~~

Reconstructing an aggregate replays events in sequence. Yet the system may still need audits for `AdminViewedOrder`, `PermissionDenied`, `PolicyUpdated`, `ExportRequested`, and who approved overrides. Those events are not domain events used to rebuild Order state.

Event sourcing also introduces event schema evolution, snapshots, replay side-effect management, retention, and data erasure complexities. Never adopt event sourcing merely "to get auditing" when the actual need is a transactional action history.

## 15. Data Lineage: Provenance and Transformation Paths

A revenue report can draw from multiple datasets:

~~~text
Order DB (orders, order_lines)
           |
           +--> CDC
                    |
                    v
             Bronze Orders Events
                    |
                    v
           Normalize + Deduplicate
                    |
                    v
             Silver Orders Table
                    |
                    +-----------> Join Payments
                    |                    |
                    v                    v
             Revenue Transformation (SQL/model v7)
                    |
                    v
              Gold Revenue Daily
                    |
                    v
                 Dashboard
~~~

When users see total revenue jump unexpectedly, lineage helps answer:

- Which datasets/tables feed this metric?
- Which pipelines/jobs produced it?
- When did the job run, and with which input snapshots/watermarks?
- Which transformation SQL/code revision and schema version were applied?
- Did any quality check fail, or was data backfilled?
- Who altered the metric calculation logic?
- Can a specific day be recomputed from older input versions?

**Lineage is more than a diagram of arrows.** Investigation requires metadata with stable IDs, versions, timestamps, dataset ownership, job runs, and input→output relationships.

### 15.1. Granularity levels of lineage

| Level | Question | Example |
|---|---|---|
| **System-level** | Which source/target systems are involved? | PostgreSQL → Kafka → Warehouse |
| **Dataset/table-level** | Which tables/datasets build another? | `orders` + `payments` → `revenue_daily` |
| **Column-level** | Which input columns feed an output column? | `net_revenue` from `paid_amount` and `refund_amount` |
| **Record-level** | Which input records produced an output record? | `daily_total_2026-11-12` from processed order IDs |
| **Run/version-level** | Which job/version produced the result? | Job run `etl-7831`, model `v7`, watermark `T` |

Not every pipeline warrants the cost of full row-level lineage. Table/column lineage paired with batch IDs, watermarks, and object versions covers most needs, reserving record-level tracking for high-reconciliation flows.

## 16. Metadata of a Lineage Event

Pipeline completion event example:

~~~json
{
  "lineageEventId": "lin-20261112-001",
  "jobName": "revenue-daily-build",
  "jobRunId": "etl-7831",
  "producer": "analytics-pipeline",
  "startedAt": "2026-11-12T02:00:00Z",
  "finishedAt": "2026-11-12T02:04:11Z",
  "codeRevision": "git:8cf13b0",
  "transformationVersion": "revenue-model-v7",
  "inputs": [
    {
      "dataset": "silver.orders",
      "snapshot": "2026-11-12T01:59:00Z"
    },
    {
      "dataset": "silver.payments",
      "snapshot": "2026-11-12T01:59:00Z"
    }
  ],
  "outputs": [
    {
      "dataset": "gold.revenue_daily",
      "partition": "date=2026-11-11",
      "version": "run-etl-7831"
    }
  ],
  "quality": {
    "schemaValidated": true,
    "reconciliationResult": "PASS"
  }
}
~~~

This is illustrative metadata, not a mandatory standard format. Use IDs and snapshots/watermarks with clear semantics; if inputs mutate after a job runs without immutable snapshots or reproducible sources, identical reproduction cannot be guaranteed.

### 16.1. Lineage in streaming environments

In streaming, "inputs" can include:

- Topic/partition/offset ranges.
- Event schema versions.
- Consumer groups and code revisions.
- Processing checkpoints or stream state versions.
- Watermarks and late-event handling rules.
- Output topic/partition or DB transaction IDs.

A pipeline can reprocess events or update the same aggregate multiple times. Lineage must therefore distinguish **event time**, **processing time**, **replay/backfill runs**, and impacts on output versions.

## 17. Tracing a Change Across HTTP, RPC, and Message Brokers

Example of a customer updating their shipping address:

~~~text
Client PATCH /orders/{id}
       |
       v
Gateway
  authenticated subject = user-ref-7b91
  requestId = req-8b72
  traceId = trace-A
       |
       v
Order Service
  writes order version 18
  outbox eventId = event-001
       |
       v
Broker
  messageId = msg-201
  causationId = event-001
       |
       +--> Notification Worker
       |      eventId = event-002
       |      causationId = event-001
       |
       +--> Analytics Consumer
              lineage input = event-001
              output batch = etl-7831
~~~

Each identifier serves a distinct role:

- **`requestId`:** correlates an entire API request.
- **`traceId`:** correlates technical spans in distributed tracing; may be incomplete under sampling.
- **`eventId`:** identifies a single domain/audit event; used for deduplication.
- **`causationId`:** points to the immediate event/command that triggered the current event.
- **`correlationId`:** ties together steps of a longer business workflow.
- **`transactionId`:** identifies a transaction at one source, not necessarily system-wide.
- **`jobRunId`:** identifies a pipeline/batch execution.
- **`resourceVersion`:** orders mutations of a single entity at the source.

Never conflate all IDs; never use secrets or user emails as correlation IDs. Using unvalidated client-supplied IDs invites log injection, resource enumeration, or collisions; validate or regenerate at trust boundaries as needed.

### 17.1. W3C Trace Context and baggage

HTTP/gRPC instrumentation commonly propagates `traceparent` and `tracestate` to stitch traces. W3C Baggage can carry arbitrary configured key-values. **Never put secrets, access tokens, raw user identifiers, or PII into baggage** for auditing; it propagates across services and can cross trust boundaries.

Actor/authorization context must travel via verified security mechanisms, never baggage. Audit trails treat trace IDs as supplementary evidence pointers, not replacements for durable audit events.

### 17.2. Message replays and causality

An event may be processed multiple times due to at-least-once delivery, retries, or incident replays. If consumers apply idempotency on `eventId`/`commandId`, auditing should distinguish:

- The original event emitted once by the source.
- Delivery attempts 1, 2, 3...
- Whether the consumer applied it or duplicate-suppressed it.
- Whether new consequent events were emitted.

Recording every retry as a valid mutation in domain audit history pollutes the timeline. Operational **processing attempts** can be audited separately if needed, while domain state history should reflect real state transitions only.

## 18. Proving Audit Log Integrity

Audit records can be altered or deleted if overly privileged users access storage. To serve as evidence, protect **confidentiality, integrity, and availability**:

- **Append-only:** applications may only append; no arbitrary update/delete of audit events.
- **Separation of duties:** business services emit events; audit writer persists; audit reader queries; retention admins act under separate policy.
- **Immutable/WORM storage where required:** retention locks reduce unauthorized alteration/deletion.
- **Encryption:** TLS in transit, encrypted storage/backups, proper key management and rotation.
- **Auditing audit access:** reads, exports, retention updates, and policy edits generate their own logs.
- **Monitoring:** detect gaps, dropped events, volume anomalies, or unusual exports.
- **Integrity verification:** hash chains, signatures, or immutable checkpoints as required.

Never assume a database table that simply "disallows UPDATE in the app API" is truly immutable. DB admins, backup operators, or infrastructure admins can alter data without independent controls.

### 18.1. Hash chains: useful yet bounded

Illustrative design:

~~~text
recordHash[0] = H(canonical(record[0]))
recordHash[1] = H(recordHash[0] || canonical(record[1]))
recordHash[2] = H(recordHash[1] || canonical(record[2]))
...
~~~

Each record includes the previous hash to detect mid-chain tampering or omissions **when anchored by a trusted checkpoint**. This requires deterministic canonical serialization, approved hash algorithms, and strict write ordering; concurrent writers must coordinate chaining or partition into per-batch/partition chains.

**Important limitation:** an attacker able to edit both records and hashes can recompute the entire chain unless a root hash, signature, or checkpoint is stored in an independent location outside their control. A bare hash chain does not prove who created an event, does not replace authorization, and does not prove events were never dropped at the source.

Stronger options include:

- Digital signatures using private keys inaccessible to the audit writer.
- Periodic digests/checkpoints stored in an independent or WORM store.
- Merkle trees for large batches with trusted root anchoring/publishing.
- Key rotation while maintaining verification across key versions.
- Gap detection over event sequences or source checkpoints.

Define your threat model clearly: accidental modification, account compromise, privileged insider, or full-region loss? No single hashing scheme protects against all layers.

## 19. Audit Storage and Retention

Audit logs often require longer retention than operational logs, though exact durations depend on business, contractual, and legal requirements plus data classification. Never apply one default TTL to every event type.

Retention design must specify:

1. Event category and sensitivity tier.
2. Purpose and storage basis.
3. Duration needed for investigations or reconciliations.
4. Read/export permissions, storage regions, and backups.
5. Archival, deletion, or legal hold procedures where applicable.
6. Integrity preservation across the full lifecycle.
7. Handling personal data deletion/correction requests alongside mandatory retention obligations.
8. Proving compliant deletion without destroying required evidence.

**Longer audit retention is not automatically better.** Holding raw PII indefinitely creates privacy exposure; conversely, purging mandatory events early undermines investigations. The solution is minimizing event data, segregating sensitive vaults, enforcing access controls, encryption, and policy-driven retention.

### 19.1. Resolving "immutable" vs. "right to erasure"

If identifying fields must be erased while preserving change evidence, design events without raw PII upfront, use references with separate lifecycles, and apply vetted pseudonymization, tokenization, or crypto-shredding rules. Never claim hashed emails are anonymous or key destruction satisfies all legal obligations without evaluating the threat model, copies, and applicable rules.

## 20. Access Control for Querying and Exporting Audits

Audit system users span multiple roles:

| Role | Suggested Permissions |
|---|---|
| Service writer | Submit events matching schema/scope; cannot read full history |
| Service owner | Read events for authorized services/resources |
| Security investigator | Query security actions scoped to an investigation |
| Compliance/audit reviewer | Read approved evidence and evidence bundles |
| Platform operator | Administer infrastructure; no default access to all sensitive contents |
| Retention administrator | Execute retention/legal holds via audited workflows |
| Key administrator | Manage cryptographic keys; separated from arbitrary event editing |

Enforcement:

- Strong authentication, least privilege, and tenant/environment/resource scoping.
- Row-level/attribute-level access control where needed.
- Time-window and export-volume caps on queries.
- Masking sensitive fields before UI/API output, paired with storage/pipeline safeguards.
- Auditing queries, exports, and permission changes themselves.
- Time-bounded break-glass access with justification and post-use review.

An API like `GET /audit?tenantId=...` is not secure merely because it accepts a `tenantId` query parameter; the backend must verify tenant scope against the authenticated principal rather than trusting client-side filtering.

## 21. Typical Queries When Investigating Changes

An investigation often starts from a resource reference and time window:

~~~sql
SELECT
    event_id,
    occurred_at,
    event_type,
    actor_ref,
    resource_version,
    outcome,
    payload ->> 'reasonCode' AS reason_code
FROM audit_events
WHERE resource_type = 'ORDER'
  AND resource_ref = :order_ref
  AND occurred_at >= :window_start
  AND occurred_at < :window_end
ORDER BY resource_version, occurred_at, event_id;
~~~

For versioned entities, prioritize `resource_version` to reconstruct state transitions; `occurredAt` provides temporal reference. Queries must pass through an **authorization** layer validating user/tenant/resource scope—never allow arbitrary client SQL concatenation.

### An illustrative investigation sequence

1. Identify the order reference and current version from the business source.
2. Query audit events altering state within the relevant time window.
3. Check consecutive version increments for gaps or duplicates.
4. Inspect recorded actor and policy/approval references at execution time.
5. Use `requestId`/`traceId` to find technical steps, noting tracing may be sampled.
6. For async events, follow `eventId`/`causationId` to consumers and downstream stores.
7. If report numbers look wrong, follow lineage `jobRunId` from output back to input versions and transformation revisions.
8. Document which sources were verified, which were unavailable, and the bounds of your conclusions.

Never conclude "the action never happened" merely because no event showed up if the pipeline is lagging or retention expired. Inspect audit ingestion health, outbox backlogs, clock windows, and query partitions.

## 22. Auditing Permission Changes and Data Access

Role grants, revocations, and data exports carry elevated risk:

~~~text
Admin requests role grant
        |
        v
AuthZ policy evaluation
        |
        +-- DENIED --> Audit denial attempt
        |
        v
Approval check
        |
        +-- FAILED --> Audit rejection
        |
        v
Write role membership
        |
        v
Audit role granted (policy version, actor, target, scope)
~~~

Notes:

- The subject receiving permissions and the actor granting them are distinct roles.
- Record both requested scope and effective scope after policy evaluation when relevant.
- Temporary grants require expiration timestamps and approval reasons.
- Policy edits can alter effective permissions without emitting direct role-grant events.
- When permissions are cached, auditing policy commit time does not prove all services enforced it instantly; monitor propagation and correctness.
- Sensitive data access may require auditing **reads/exports**, not just writes.

Audit events must never store access tokens or full JWT permission claims. Recording role/policy version identifiers and actor references usually suffices to trace the decision in a protected identity store.

## 23. Auditing Schema, Configuration, and Deployment Changes

Data can change due to new code or migrations rather than a person editing a record directly.

A release record can contain:

~~~json
{
  "changeType": "DATABASE_MIGRATION_APPLIED",
  "service": "order-service",
  "environment": "production",
  "migrationId": "V20261112_03__add_order_revision",
  "sourceCommit": "git:8cf13b0",
  "artifactDigest": "sha256:<verified-digest>",
  "changeRequestRef": "chg-204",
  "executor": "deploy-job-service",
  "outcome": "SUCCEEDED",
  "occurredAt": "2026-11-12T03:10:00Z"
}
~~~

Never embed raw secrets or sensitive config values. For migrations/backfills, track:

- Job run, migration script revision, and schema version.
- Expected vs. affected record counts, checkpoints, error counts.
- Pre/post data quality and integrity checks.
- Rollback/roll-forward or restore options.
- Source input snapshot/backup references where applicable.
- Who approved and who executed via CI/CD.

If a pipeline runs updated SQL under the same `jobName`, outputs can diverge even when inputs stay identical. Lineage therefore needs the **code revision**, not merely the pipeline name.

## 24. Audit Events for High-Volume Operations

Backfilling millions of records generates massive audit volume if every single row logs full before/after payloads.

Strategies:

- **Per-record events** when forensic row-level detail is mandated.
- **Batch summary events** containing batch ID, approved query/filter, row counts, versions, and output checkpoints.
- **Snapshot/manifest references** pointing to a protected list of affected row IDs when reconstruction is required.
- **Hybrid:** batch-level events plus detailed events for privileged/exceptional changes.
- **Chunked migration:** each chunk carries an ID, range, checksum, and status supporting resume.

Trade-off: storing only row counts cannot prove which specific rows changed; storing raw values in audits violates minimization. Pick granularity based on risk, proof obligations, and storage cost.

### A safe batch event

~~~json
{
  "eventType": "BULK_CORRECTION_COMPLETED",
  "batchId": "correction-287",
  "resourceType": "ORDER",
  "selectionRef": "approved-query-19",
  "recordsAttempted": 1200,
  "recordsUpdated": 1187,
  "recordsRejected": 13,
  "sourceSnapshotRef": "snapshot-20261112-001",
  "changeRequestRef": "chg-204",
  "outcome": "PARTIAL_SUCCESS"
}
~~~

On partial success, define how failed records are identified and retried without duplicating events for already-updated records. Distinguish attempted, actually changed, skipped, and failed counts.

## 25. Sensitive Data in the Audit Trail

Audits may be accessed by wider teams than operational stores, making minimization a design imperative.

**Never place directly** into audits: passwords, API keys, session cookies, access/refresh tokens, private keys, OTPs, card numbers, security codes, raw authorization headers, unclassified request/response bodies, or SQL parameters containing PII.

Instead use:

- Allowlisted field names.
- Status enums / reason codes.
- Versions and appropriate references.
- Tenant identifiers protected in query indexes.
- Protected snapshot/record references when authorized APIs must retrieve historical values.
- Bounded aggregate metadata without raw customer content.

### 25.1. Masking and hashing are not magic bullets

Partially masking emails can still identify users in small datasets; unkeyed hashes of emails/phones can be dictionary-attacked. Keyed HMACs or tokenization lower certain risks, yet still demand key management, retention, linkability analysis, and access controls. Never store secret hashes thinking they are universally safe, especially for low-entropy secrets.

### 25.2. Organizational and tenant boundaries

A central audit sink ingesting events from dozens of services/tenants must validate: which producer may emit events for which resource scopes? If producer A can arbitrarily set `tenantRef=B`, the system can forge evidence or leak data across APIs. Separate authenticated producer identity, tenant scope, and resource ownership to cross-check at ingestion.

## 26. When the Audit Sink Is Unavailable

Architecture must explicitly resolve trade-offs between serving business operations and guaranteeing audits:

| Scenario | Risk | Strategy |
|---|---|---|
| Synchronous audit API times out | Business request slows or fails | Avoid synchronous external dual writes; use outbox where suitable |
| Broker rejects messages | Events wait undelivered | Outbox persists durably; relay retries with bounds and alerts |
| Audit consumer fails deserialization | Potential dropped events | Dead-letter/quarantine and fix/replay without dropping events |
| Audit database fills up | Ingestion lag spikes | Capacity alerts, backpressure, governed retention/archival |
| Relay crashes post-publish | Duplicate events | Idempotent consumer keyed on `eventId` |
| Source DB transaction rolls back | Must not emit success audit | Write outbox inside the same DB transaction |
| Security denial with no DB mutation | Missed attempts if relying solely on business outbox | Dedicated attempts audit channel with durability and policy |
| Cross-region network outage | Delayed/out-of-order audit events | Safe buffering, ordering by `resourceVersion`, watermarks, and lag metrics |

Certain security or legal actions must **halt if durable auditing fails** (fail closed). Low-risk public reads might proceed in degraded mode. Define this policy per event class rather than defaulting implicitly inside exception handlers.

### 26.1. Never swallow errors

Avoid:

~~~java
try {
    auditClient.write(event);
} catch (Exception ignored) {
    // Drop event and keep going.
}
~~~

Audit write paths require retries/queues/outboxes or policy-defined fail-closed behavior, backed by metrics and alerts. Even with an outbox, monitor backlog to detect "committed yet not in the audit sink."

## 27. Observability for the Audit Pipeline Itself

Without verifying the audit pipeline is healthy, "no events observed" is not proof that no actions occurred.

Illustrative metrics:

| Metric | Meaning |
|---|---|
| `audit_events_created_total{event_type}` | Events created successfully at source |
| `audit_outbox_pending_total{service}` | Unpublished outbox rows |
| `audit_outbox_oldest_age_seconds` | Age of oldest unsent event |
| `audit_relay_publish_total{outcome}` | Relay publish successes/failures |
| `audit_consumer_ingest_total{outcome}` | Sink ingestion outcomes |
| `audit_duplicate_events_total` | Detected duplicate events |
| `audit_schema_rejections_total{reason}` | Events failing schema validation |
| `audit_event_lag_seconds` | Source-to-sink time delta |
| `audit_sequence_gaps_total` | Sequence gaps detected per entity/partition |
| `audit_integrity_verification_total{result}` | Hash/signature/checkpoint verification outcomes |
| `lineage_job_runs_total{outcome}` | Pipeline runs and statuses |
| `lineage_output_freshness_seconds` | Output dataset freshness |

Metric names are illustrative. Labels must stay low-cardinality; never put `eventId`, `resourceId`, user email, raw tenant ID, or tokens into labels. Use security-scoped logs/traces for detailed investigation.

### Alerts that can matter more than HTTP error rates

- Outbox backlog fails to drain across multiple retries.
- Audit sink ingestion lags past SLO.
- Sudden spike in denied role-grants or data exports.
- Schema rejections appear after a new producer rollout.
- Zero audit events emitted while business mutations continue occurring.
- Integrity checkpoint chain fails verification.
- Lineage job succeeds while data quality or reconciliation fails.
- Actor references unexpectedly turning `UNKNOWN` in a service.

## 28. Testing Completeness and Correctness

Tests should verify **events are actually persisted when business operations succeed**, not merely unit-test serializers.

### 28.1. Unit tests

- Accurate mapping from domain actions to `eventType` and `outcome`.
- No forbidden fields in payloads.
- Actor sourced from trusted security context.
- Missing principals classified explicitly rather than spoofed as users.
- Schema enforces required fields and valid enums.
- Sensitive field edits log only `changeType`/versions, never raw values.

### 28.2. Integration tests

- Business transaction succeeds → entity version increments and outbox row commits atomically.
- Business transaction fails → zero success events exist.
- Optimistic lock failure → no phantom version event recorded.
- Relay publish succeeds → audit sink receives exact event.
- Relay crashes post-publish → consumer handles duplicates via `eventId`.
- Audit sink temporarily unavailable → outbox persists and retries upon recovery.
- Consumer encounters unsupported schema → quarantined/DLQ'd, never silently discarded.
- Replayed event → never mutates domain state a second time if already handled.
- Spoofed actor/tenant in request headers → rejected/ignored.
- Audit query by user from another tenant → denied.
- Post-migration or bulk update → batch summaries and row evidence align per policy.

### 28.3. Fault-injection tests

Simulate:

1. Killing the service right after business commit.
2. Timing out the broker during outbox relay publishing.
3. Killing the relay between publish and marking published.
4. Injecting duplicate messages in various orders.
5. Taking the audit store offline for a safe test interval.
6. Clock skew across multiple services.
7. Concurrent old/new schema versions during rollouts.
8. Growing backlogs to test alerts and capacity.
9. Recovery/replays after failover.
10. Attempting unauthorized edits/deletions on audit records.

Never attempt to delete production audit data just to test immutability policies. Use test environments/identities, synthetic data, guardrails, and approved permissions.

## 29. Measuring Audit Trail Completeness

You cannot claim "100% audit coverage" just because requests pass through middleware. Reconcile against the **authoritative set of mutations**.

Example:

~~~text
Within one hour:
  Auditable business commits: 1,000
  Outbox events created:      1,000
  Unique events at sink:        995
  Pending events:                 5
~~~

If five events remain in the outbox within the ingestion SLO, the pipeline is merely lagging rather than losing events. If they remain missing past the deadline, investigate the gap. Reconcile using trusted transaction/event IDs and deduplication rules rather than raw counts, since duplicates can mask missing events.

### Partition or window reconciliation

- Source transaction IDs or version ranges.
- Outbox event IDs and commit timestamps.
- Broker offsets/watermarks.
- Unique sink event IDs.
- Gap/duplicate counts.
- Pipeline job runs/checkpoints.
- Output data quality checks.

When criteria pass, persist reconciliation evidence. A dashboard glowing "audit healthy" does not prove past completeness unless the verification scope is defined.

## 30. Procedure to Investigate an Unexpectedly Changed Record

Suppose a customer reports their shipping address changed without their action.

### Step 1 — Preserve context

Record the order reference, time window, discovery time, record version, and intake handler. Never copy real addresses into wide-access investigation channels.

### Step 2 — Query audit history

Retrieve `ORDER_SHIPPING_ADDRESS_CHANGED` events by `resourceRef`, version, and timestamp. Record `eventId`, actor type, `subjectRef`, `reasonCode`, and `outcome`.

### Step 3 — Verify identity

Verify the principal and authentication decision at mutation time. If the actor was an admin acting-on-behalf-of, check delegation/approval. If a service, inspect `jobRunId`/change ticket.

### Step 4 — Trace causality

Use `requestId`/`traceId` and `causationId` to locate the API call, async processing, retries, and consequent events. Do not rely solely on traces if sampling dropped spans.

### Step 5 — Reconcile versions and sources

Compare resource versions in the DB, outbox events, unique sink IDs, and replication status. Look for gaps, duplicates, or out-of-order events.

### Step 6 — Determine downstream impact

Did the event cause Notification Worker to send emails or Analytics pipelines to update datasets? Follow lineage or event chains; list which systems hold old vs. new data.

### Step 7 — Remediate per policy

If unauthorized mutation is confirmed, lock/revoke permissions, run a security investigation, restore data through audited business operations, and execute notification obligations if applicable. Never alter old audit history to "erase tracks"; emit a correction event with reason instead.

### Step 8 — Conclude with clear bounds

Distinguish "no event found" from "proven event did not occur." Note missing telemetry, expired retention, non-API mutation paths, clock skew, or gaps if present.

## 31. Lineage for Reports Changed After a Backfill

One day, a revenue report shifts from 1.2B to 1.15B after the data team runs a backfill.

Investigation path:

~~~text
Dashboard metric version
       |
       v
Gold revenue partition date=D
       |
       v
Transform run R2 / code revision v7
       |
       +--> Silver orders snapshot S1
       |
       +--> Silver payments snapshot S2
       |
       +--> Deduplication policy P3
       |
       v
Source event offsets / CDC commits
~~~

Clarify:

- Was the original report computed by run R1 or R2?
- Did input snapshots/watermarks differ?
- Did SQL/models change?
- Was source data corrected after R1?
- Did event deduplication rules change?
- Was R2 approved under a change record?
- Did quality reconciliation pass?
- Can before and after results be reproduced from exact input versions?

Knowing only "the pipeline ran at 2 AM" without input versions and code revisions makes proving metric provenance nearly impossible. Audits of SQL edits and lineage of run R2 must be linked.

## 32. Preventing Forged History and Controlling Event Producers

A central audit service may ingest events from dozens of microservices. If any service can assert any `eventType` and `actorRef`, source spoofing becomes easy.

Controls include:

- Producer authentication via mTLS or workload identity.
- Authorizing allowed event types and resource scopes per producer.
- Schema validation and rejecting/quarantining malformed payloads.
- Validating actor claims against trusted context rather than raw JSON strings.
- Rate limits and quotas so a misbehaving service cannot crash the sink.
- Attaching authenticated producer identity at ingestion rather than blindly trusting a self-reported `service` field.
- Linking `eventId` to source transactions/outboxes where possible.
- Separating writer privileges from retention/integrity admin privileges.

You can distinguish `claimedActor` from the domain and `authenticatedProducer` from transport to separate the two trust layers; never silently conflate both into one identity.

## 33. Indexing and Querying at Scale

Audit events grow with transaction volume. An audit store must serve common queries:

- By `resourceRef` + `occurredAt`.
- By `actorRef` + time window.
- By `eventType`/`outcome` + time window.
- By tenant/environment within authorized scope.
- By `requestId`/`traceId`/`eventId`.
- By `jobRunId`, data pipeline, or `schemaVersion`.
- By approval/change request reference.

Indexes must balance write throughput, storage overhead, retention, and tenant filtering. At high volume, partition appropriately by time or tenant, ensuring investigations never force unbounded full-history scans.

### Query safety

- Enforce mandatory time-window and result-count limits.
- Enforce server-side authorization before querying.
- Cap exports, paginate results, and audit query access.
- Never log raw SQL parameters/PII in query diagnostics.
- Never let untrusted clients pick arbitrary table or column names.
- Maintain archival/retention strategies so older data remains retrievable through governed procedures.

Never rely on general observability tools as the sole audit store unless they meet defined integrity, access control, and retention requirements.

## 34. Process for Adding Auditing/Lineage to a New Microservice

**Step 1 — Define accountability questions.** Who changed data, why, which source, which permissions, and what retention? Categorize mandatory actions.

**Step 2 — Design event schemas.** Required fields, enums, actor, resource, outcome, version, correlation, causation, and excluded sensitive data.

**Step 3 — Establish trust boundaries.** Where principals originate, how service identities work, where tenant scope is checked, and whether special admin/job paths exist.

**Step 4 — Select capture mechanisms.** Application domain events, database triggers, CDC, or outboxes; separate business audit needs from row-level history.

**Step 5 — Guarantee transaction/delivery semantics.** Atomic business commit + outbox on shared DBs; at-least-once relays, idempotent consumers, and recovery paths.

**Step 6 — Choose the audit store.** Append-only policies, encryption, RBAC, integrity verification, backups, and retention.

**Step 7 — Design indexes/queries and access.** Resource/actor/time lookups, tenant isolation, export controls, and auditing audit reads.

**Step 8 — Connect data lineage.** Dataset IDs, `jobRunId`s, input snapshots/watermarks, code revisions, output versions, and quality checks.

**Step 9 — Write tests.** Success/failure/denial, rollbacks, retries, duplicates, out-of-order delivery, sink outages, schema upgrades, and actor spoofing.

**Step 10 — Monitor and reconcile.** Source commits ↔ outbox ↔ broker ↔ sink, lag, gaps, and integrity checkpoints.

**Step 11 — Run investigation drills.** Inject a synthetic change in staging and verify the team can trace back to actor, reason, and downstream impact.

**Step 12 — Review periodically.** Whenever new services, event schemas, APIs, pipelines, or privacy rules arrive, update coverage and policies before real incidents occur.

## 35. Case Study Exercise: Order Mutation and Revenue Reporting

A system includes:

~~~text
Gateway
  |
  v
Order Service ----> PostgreSQL orders
  |                       |
  |                       +-- CDC --> Kafka --> Warehouse
  |
  +--> Kafka OrderUpdated
                    |
                    +--> Billing Service
                    |
                    +--> Notification Worker
~~~

An admin updates an order status from `CANCELLED` to `PAID` following a reconciliation request. Revenue reports subsequently rise. Two days later, the customer disputes having agreed to the change.

Design the system to answer:

1. Who made the change, with what role/approval? How do you prevent spoofing actors via HTTP headers?
2. Is recording `ORDER_UPDATED` enough, or are `reasonCode`, version, outcome, and field diffs required?
3. If Order DB commits while Kafka is unavailable, how do you avoid losing the audit event?
4. When the relay sends the same event three times, how does the audit sink prevent duplicate history?
5. If Notification Worker processes event B before event A, how do you infer an order's change order?
6. If addresses or payment details sit in the Order object, should the entire object be placed in audit JSON?
7. Which `jobRunId`, code revision, input versions, and output partitions must revenue dashboard lineage record?
8. If an operator deletes an audit record using DB admin privileges, can it be detected?
9. If the audit sink is down for 20 minutes, must the system halt all actions or can it use an outbox?
10. When a customer requests a correction, should you edit/delete the old audit event or emit a new correction event?

### Analysis guidance

- Actor must derive from the authenticated principal; admin acting-on-behalf-of requires approval/delegation evidence.
- Audit event records action enum, state, before/after versions, `reasonCode`, and `outcome`; only allowlisted fields.
- Transactional outbox commits alongside business DB changes; relay forwards asynchronously while monitoring backlog.
- Consumer deduplicates on `eventId` using a unique constraint.
- Use aggregate/resource versions or trusted sequences; event time and ingest time do not guarantee global ordering.
- Never dump Order objects containing PII/secrets; use references and sensitive-field change markers.
- Lineage records input sources/snapshots/offsets, transformation code revision, run ID, output version, and quality checks.
- Append-only/RBAC + immutable checkpoints/signatures detect or deter tampering depending on threat model.
- Fail-closed vs. outbox buffering is a policy decision per event class and audit obligation; never silently lose events.
- Corrections require a new event linked to old records—preserving accountability without concealing history while protecting privacy.

## 36. Common Mistakes

1. **Using debug logs as an audit trail:** operational logs face sampling, short retention, or lack actors and business outcomes.
2. **Trusting `userId` from request bodies/headers:** actors can be forged; extract from verified security contexts at trust boundaries.
3. **Writing `SUCCEEDED` audits before DB commit:** transactions roll back leaving false evidence.
4. **Writing DB then publishing to broker without outbox:** crashes between steps lose events.
5. **Assuming brokers guarantee end-to-end exactly-once:** consumers/sinks still must handle duplicates and replays.
6. **Ordering everything purely by timestamps:** clock skew and out-of-order delivery break ordering; use `resourceVersion`.
7. **Dumping entire before/after objects:** leaks passwords, tokens, and PII; design allowlists.
8. **Omitting schema versions:** old audit records get misread by newer readers.
9. **Conflating actor and executor:** workers acting on a user's behalf get misrecorded as "direct user action."
10. **Omitting denied attempts:** tracking only business commits misses unauthorized access attempts.
11. **Granting writers delete rights on audits:** makes covering tracks easy; separate privileges and enforce integrity controls.
12. **Assuming bare hash chains are unalterable:** without independent checkpoints, privileged attackers can recompute chains.
13. **Treating `traceId` as auth proof:** trace IDs exist solely for correlation.
14. **Using one generic `eventType` for all edits:** lacks semantics and complicates queries.
15. **Letting audit sinks lag unmonitored:** "no events found" gets misinterpreted.
16. **Lineage tracking only table names:** lacking input snapshots, code revisions, and job runs prevents report reproduction.
17. **Forgetting backfills/replays:** reports change with no visibility into job reruns.
18. **Leaving audit query/export unrestricted:** the audit store becomes a concentrated sensitive data leak point.
19. **Retaining audits indefinitely:** creates unnecessary privacy risk and storage cost.
20. **Editing old events to legitimize outcomes:** destroys accountability; emit linked correction events instead.
21. **Skipping coverage reconciliation:** green ingestion metrics do not prove every business commit was audited.
22. **Mixing tenants in keys/indexes/queries:** leaks history across customers.
23. **Ignoring audit throughput during bulk updates:** overloads cause backlogs or lost data.
24. **Never testing restores and integrity verification:** discovering untrustworthy history or checkpoints only during real incidents.

## 37. Implementation Checklist

- [ ] Identify actions requiring auditing and assign owners.
- [ ] Distinguish domain changes, security attempts, operational changes, and lineage metadata.
- [ ] Source actors from authenticated contexts; never trust raw user claims.
- [ ] Events include unique IDs, `schemaVersion`, `occurredAt`/`recordedAt`, `outcome`, and resource versions.
- [ ] Include reason/approval/causation where required by business policy.
- [ ] Record only allowlisted data fields; strip secrets, tokens, and unnecessary PII.
- [ ] Success events reflect actual transaction commits.
- [ ] Dual writes handled via outbox/CDC or an equivalent reliable mechanism.
- [ ] Delivery/replay has clear deduplication and ordering semantics.
- [ ] Failed/denied attempts have dedicated channels and policies.
- [ ] Audit store enforces append-only, encryption, RBAC, and export controls.
- [ ] Integrity mechanisms/checkpoints match the threat model.
- [ ] Retention, archival, and personal data handling workflows are defined.
- [ ] Producer identity, tenant scope, and schema verified at ingestion.
- [ ] Query paths support resource, actor, time, `eventId`, and correlation lookups.
- [ ] Lineage records dataset IDs, input versions, `jobRunId`, code revisions, and output versions.
- [ ] Metrics monitor backlog, lag, duplicates, schema rejections, and integrity.
- [ ] Reconciliation verifies source commits vs. outbox vs. sink.
- [ ] Tested sink outages, relay crashes, replays, out-of-order events, and spoofed actors.
- [ ] Conducted a change investigation drill using synthetic data.

## 38. Conclusion

A microservices system can answer "what happened?" using logs and traces, yet explaining **who changed which data, why, what version resulted, and whether the evidence is complete and trustworthy** requires a structured audit trail. Explaining "where did this data result come from?" adds lineage across datasets, messages, transformations, and job runs.

Effective audit trails must **bind accurate identities and outcomes, respect transaction semantics, carry versions/correlations, prevent lost or duplicate events, and resist unauthorized tampering**. Data lineage must **trace outputs back to inputs and code/pipeline revisions**, not just system names. Combining audits, outboxes, CDC, lineage, access control, retention, and reconciliation enables accurate change investigations without turning observability into a vault of leaked secrets.
