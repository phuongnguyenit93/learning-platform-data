# Mapping Data and Responsible Services in Microservices

> **Topic:** Software Design Architecture → System Architecture → Microservices → Data Governance.
>
> **Primary Objective:** Identify **what data exists where, which service has authority over its canonical value, which systems hold copies, which APIs/events/jobs move the data, and who is responsible when data is wrong, changed, leaked, or needs to be deleted**. A data map (data ownership map) is not just a database diagram; it is an architectural, operational, security, and data lifecycle governance tool.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the concepts of **data owner, data steward, system of record, authoritative source, bounded context, data product, read model, data lineage**, and data contract in microservices.
2. Distinguish **business data ownership** from database administration privileges, physical access permissions, and infrastructure operations team responsibilities.
3. Catalog entities, critical attributes, authoritative data sources, copy storage locations, consuming systems, update mechanisms, and lifecycle policies.
4. Diagram synchronous and asynchronous data flows across REST/gRPC, event brokers, CDC, ETL/ELT, and analytical data.
5. Decide which service **is allowed to mutate the source value** and which services may only store projections/caches or send change requests.
6. Model ownership for shared data such as Customer, Order, Inventory, Payment, Address, and Product without creating an uncontrollable shared database.
7. Establish metadata for sensitivity classification, consent, IAM, retention, deletion, encryption, and access control per dataset.
8. Design versioning and contract tests to evolve schemas safely without breaking producers or consumers.
9. Build processes to detect data inconsistencies, reconcile, recover, and trace root causes using correlation IDs and audit logs.
10. Create documentation, checklists, and organizational practices so the data map **always reflects the actual implementation** rather than becoming an outdated diagram.

Examples in this lesson use an e-commerce platform context consisting of Customer, Catalog, Inventory, Order, Payment, Fulfillment, and Analytics. Table names, schemas, and APIs are illustrative; practical application must be based on the project's business model, legal agreements, and technology.

## 2. Why Do Microservices Need a Data Map?

In a monolithic architecture, many modules can read the Customer or Order tables in the same database. When splitting into microservices, assumptions that "any table can be JOINed" become dangerous:

- Multiple services write to the same field, creating **two sources of truth**.
- Service A reads Service B's tables directly, causing B's migrations to break A.
- Customer changes email, but Notification still stores the old email.
- Payment records a successful transaction, but Order has not transitioned state due to delayed events.
- A personal data deletion request completes in Customer, yet copies remain in Analytics.
- Revenue reports sum data from a source with unclear refund/cancel statuses.
- An incident has no team stepping up to take ownership because "this data is also in another service."

A good data map answers:

| Question | What You Need to Know |
| --- | --- |
| Where is the source data created? | The service/domain that decides the canonical value |
| Who has permission to modify it? | Business owner and write interface |
| Who is using it? | List of consumers, operations, and purposes |
| Where is the value stored? | DB, cache, search index, warehouse, backups, files |
| How are copies refreshed? | API pull, event, CDC, ETL, batch |
| How stale can the data be? | Freshness SLO, lag, and eventual consistency |
| What if the producer changes the schema? | Contract versions, compatibility, and consumer impact |
| What when data is wrong or needs deletion? | Correction runbook, retention, deletion propagation |
| Who handles incidents? | Owner, steward, on-call, escalation |
| Who is allowed to read/write? | IAM, classification, audit, consent |

**The goal is not to draw as many arrows as possible**, but to clarify **accountability and trust boundaries** for each type of data.

## 3. Foundational Terminology

### 3.1. Data owner

The **data owner** is the party accountable for the meaning, quality, policies, and key decisions of a dataset. In an organization, the owner may be an assigned business person or team, not necessarily the people directly running the database.

Example: the team responsible for the Customer Domain decides email verification rules and customer profile correctness.

### 3.2. Service owner

The **service owner** is the team responsible for the code, deployment, uptime, and operations of a service. The service owner and data owner may be the same team, though not always.

Example: the Platform Team operates a shared PostgreSQL cluster but **is not the owner of the payment balances** stored inside it.

### 3.3. Data steward

A **data steward** is the person/group caring for metadata, term definitions, quality, data correction request workflows, and policy compliance. Stewards coordinate with owners, consumers, and security/compliance when needed.

### 3.4. System of Record (SoR)

A **System of Record** is the recognized authoritative source for a type of data or an attribute within a defined scope. For example:

- Customer Service has authority over a customer's verified email.
- Order Service has authority over an order's business status.
- Payment Service has authority over reconciled internal payment status.
- Inventory Service has authority over available stock and the reservation ledger.

**There does not have to be a single SoR for the entire Customer entity from every perspective.** The shipping address of a placed order may be a snapshot owned by Order, whereas the current default address is owned by Customer.

### 3.5. Authoritative source and copies

The **authoritative source** answers the question: "If there is a conflict, which system is permitted to confirm and fix the source value?" Copies may be:

- Caches to reduce latency.
- Materialized read models to serve the UI.
- Search indexes for querying.
- Analytics warehouses for reporting.
- Historical snapshots to preserve the immutability of a transaction.
- Backups for data recovery.

Holding a copy does not mean a consumer is allowed to **write back** to the authoritative source.

### 3.6. Bounded context

In Domain-Driven Design, a **bounded context** is the boundary within which a domain model and business vocabulary have consistent meaning. A term like "Customer" may carry different meanings in Sales, Billing, and Support.

Bounded context boundaries help establish ownership; however, not every bounded context always maps one-to-one to a single deployable microservice.

### 3.7. Data contract

A **data contract** describes the interface, schema, and semantics that a producer provides to consumers: fields, types, nullability, constraints, version, freshness, quality, and change process. Contracts can apply to REST APIs, gRPC, event payloads, CDC streams, or analytical datasets.

### 3.8. Data lineage

**Data lineage** tracks provenance and transformations: where data originates, which processing steps it passes through, which tables/reports it lands in, and which systems depend on it. Lineage answers both **downstream impact** and **upstream provenance** questions.

## 4. Distinguishing Types of Ownership

Avoid the vague question "who owns this table?" without first distinguishing:

| Responsibility Type | What It Decides | Example |
| --- | --- | --- |
| **Business ownership** | Meaning/definition, business policy, quality level | What does available balance mean? |
| **Logical data ownership** | Authoritative data, valid write commands, lifecycle states | Payment decides payment status |
| **Service ownership** | API, implementation, deployment, SLO, runbook | Payment team builds Payment Service |
| **Physical data custody** | Where the database/storage is operated | DBA/Platform manages PostgreSQL |
| **Security ownership** | Access permissions, classification, encryption, audit | Security + service/data owner |
| **Stewardship** | Data catalog, data dictionary, quality issues | Data Governance Team |
| **Consumer responsibility** | Using data per contract, handling stale/duplicate data | Notification processes CustomerUpdated |

A platform engineer with DB admin privileges for backups does not thereby have the authority to decide to update payment states for business operations. Conversely, a data owner does not necessarily have root access to the cluster.

### 4.1. One data field can have different accountable parties

Example of the `shippingAddress` attribute:

- **Customer** owns the current address book.
- **Order** owns the **address snapshot on the order** at checkout time.
- **Fulfillment** owns fulfillment instructions and shipment tracking information.
- **Analytics** keeps a copy or pseudonymized projection for reporting.

If a customer changes their default address after placing an order, you cannot automatically change the address on an order already handed over to a carrier unless the business contract permits it.

**The map must explicitly state the meaning and point-in-time semantics of a value**, not just give fields the same name.

## 5. Domain-Based Data Ownership Architecture Pattern

Reference diagram:

~~~text
                    Client / API Gateway
                             │
             ┌───────────────┼─────────────────┐
             ▼               ▼                 ▼
       Customer Service   Order Service   Catalog Service
          │  SoR           │  SoR            │  SoR
          ▼                ▼                 ▼
       Customer DB       Order DB         Catalog DB
             │               │                 │
             │ Customer*     │ Order*          │ Product*
             ▼ events        ▼ events          ▼ events
          Event Broker / Schema Registry / Contract Catalog
             │               │                 │
             ├───────────────┼─────────────────┤
             ▼               ▼                 ▼
       Notification      Fulfillment       Search / Analytics
       read model        read model        projections/warehouse
~~~

In this example:

- Each domain has write authority over its own authoritative data.
- Other services receive copies via API or events.
- Consumers are not allowed to modify the owner's DB as if it were a shared table.
- A service may store a reference ID or an appropriately scoped snapshot without claiming ownership of the source entity.
- The event broker is a transport mechanism, **not by default the SoR for business state**; this differs only if the architecture intentionally uses event sourcing and the event log is designated as the authoritative source.

## 6. Entities to Include in the Map

Do not just list tables. Investigate at the following levels:

### 6.1. Business entities

Customer, Account, Product, SKU, Warehouse, StockReservation, Order, OrderLine, Payment, Refund, Shipment, Invoice, Subscription, LoyaltyPoint.

### 6.2. Critical attributes

- Identifiers/canonical keys.
- Statuses and state transitions.
- Amounts, currencies, taxes, rounding.
- Ownership/tenant IDs.
- Timestamps, effective dates, expirations.
- Addresses/emails/phones.
- Consent/preferences.
- Idempotency keys, event IDs, correlation IDs.

A large entity may occasionally need ownership split at the **attribute or business segment level**, but avoid overly granular splitting that forces a single operation across multiple services unnecessarily.

### 6.3. Technical datasets

- API responses.
- Topic/queue/event schemas.
- CDC streams and outboxes.
- Search indexes/materialized views.
- Cache keys and TTLs.
- Files/object storage.
- Warehouse tables, BI dashboards, and feature datasets.
- Audit logs, backups, and archives.

### 6.4. Data not visible in a DB diagram

- Secrets and certificates in config/secret managers.
- User identifiers in logs/traces.
- CSV exports sent to partners.
- Data in dead-letter queues.
- Copies in CDNs and client caches.
- Temporary data in memory or worker local filesystems.

A deletion request or data leak investigation will fail if the map only documents primary databases.

## 7. Choosing the SoR by Business Domain, Not by First Calling Service

Suppose the checkout flow is:

~~~text
Customer → Order → Payment → Fulfillment
          ↘ Inventory
~~~

Who owns "Order is paid"?

- **Payment** owns the collection/authorization/refund outcome of the payment transaction.
- **Order** owns the order status according to the business workflow.
- Order transitions to `PAID` only when it receives a trusted event/result from Payment per contract, including idempotency and reconciliation.

This does not create two sources of truth if semantics are clear:

| Value | SoR | What Other Services May Hold |
| --- | --- | --- |
| Payment transaction status | Payment | Order stores payment reference / aggregated status |
| Order lifecycle status | Order | Fulfillment/Customer UI holds a projection |
| Stock available/reserved | Inventory | Order receives reservation result |
| Current default shipping address | Customer | UI cache, Order holds snapshot |
| Shipment tracking status | Fulfillment | Order UI projection |

**Do not define the SoR by where data is copied most often** or where the UI reads fastest.

### 7.1. An SoR can be an external system

If a bank or payment partner is the authoritative source for final settlement results, Payment Service may be the **SoR for reconciled internal payment status**, while still needing to reconcile against provider statements. Clearly record the level of authority: internal view, provider-authoritative ledger, reconciled final state.

### 7.2. Data derived from multiple sources

"Customer 360" in Analytics may combine CRM, Support, and Order. Analytics has authority to define the **aggregated dataset** and transformation logic, but does not automatically become the SoR for verified emails, orders, or refunds.

## 8. Practical Data Ownership Matrix

Sample table for an e-commerce platform:

| Data / Meaning | Authoritative SoR / Service | Primary Store | Consumers | Delivery Channel | Update / Consistency |
| --- | --- | --- | --- | --- | --- |
| Current customer profile | Customer | Customer DB | Order, Support, Analytics | API + CustomerUpdated | Eventual for projections |
| Verified email | Identity/Customer per policy | Identity DB | Notification, Order | Versioned API/event | Per authoritative verification |
| Product title/price catalogue | Catalog/Pricing depending on domain | Catalog/Pricing DB | Search, Order UI | API + ProductChanged | Projection with freshness policy |
| Stock reservation | Inventory | Inventory DB/ledger | Order, Fulfillment | Command API + ReservationChanged | Confirmed at owner |
| Order state | Order | Order DB | Customer UI, Analytics | Order API + OrderStatusChanged | Committed at Order |
| Payment authorization | Payment | Payment DB/ledger | Order, Risk, Finance | API + PaymentAuthorized | Idempotent, reconciled |
| Refund state | Payment/Refund domain | Payment DB | Order, Support, Analytics | Refund API/event | Has pending/final states |
| Shipment tracking | Fulfillment | Fulfillment DB | Order UI, Support | API + ShipmentUpdated | Eventual |
| Search index | Search | Search storage | Client search | Query endpoint | Derived, rebuildable |
| Revenue report | Analytics/Finance data product | Warehouse | Finance/BI | Curated dataset | Per reporting cut-off |

**This table is a decision-making framework.** In another business, Pricing might be separated from Catalog, Identity separated from Customer, and the Payment ledger might be owned by the Finance domain. Record both the confirming owner and the review date.

## 9. Choosing the Map's Granularity

An overly coarse map like "Order depends on Customer" is insufficient when debugging. Conversely, recording every column of every table from day one creates heavy governance overhead.

Three recommended layers:

### 9.1. Domain/service layer

~~~text
Customer Domain ──► Order Domain ──► Payment Domain
                        │
                        └──────────► Fulfillment Domain
~~~

Used to understand ownership, user journeys, and responsibilities across teams.

### 9.2. Dataset/operation layer

~~~text
Order API:
  POST /orders             writes Order
  GET /orders/{id}         reads Order
  OrderCreated v2          publishes Order snapshot
  OrderPaymentConfirmed v1 consumes PaymentAuthorized v1
~~~

Used to evaluate contracts and change impact.

### 9.3. Field/lineage layer

~~~text
customer.email_verified
  → CustomerUpdated.emailVerified
  → Notification.customer_contact_projection.email_verified
  → send_email eligibility check
~~~

Used for sensitive data, critical calculations, consent, deletion, quality, and discrepancy investigations.

**Select field-level lineage selectively**: payment amounts, consent, PII, taxes, and business-critical fields need deeper coverage than non-critical display information.

## 10. Step-by-Step Mapping Process

### Step 1 — Define scope and business journeys

Start with a clear scope such as **Checkout**, **Customer onboarding**, or **Refund**, rather than trying to map the entire company at once.

Record:

- User journeys and the required correct outcomes.
- Services in the critical path.
- Events or batches that may complete after the initial request.
- Data created/read/updated/deleted.
- SLO, security, and legal objectives.

### Step 2 — List entities and sensitive fields

From domain models, API schemas, DB DDL, event definitions, and business documentation, classify fields that:

- Are identifiers / logical foreign keys.
- Affect money, permissions, inventory, or transaction state.
- Contain PII / sensitive data.
- Have specific retention/deletion requirements.
- Are read or copied in multiple places.

### Step 3 — Assign owners and provenance

For each entity/attribute:

- Who is allowed to create it?
- Who is allowed to update or cancel it?
- Who decides whether a field is valid?
- Is there an external source system?
- In a conflict, where lies final confirmation authority?
- Who receives escalations when data is wrong?

If you cannot answer, record an **ownership gap** and the owner needed to verify—do not assign a service just because it holds a copy.

### Step 4 — Discover storage locations and consumers

Use:

- Service catalogs and architecture docs.
- Database schemas and database accounts.
- API gateways / service discovery.
- Event broker topics/subscriptions.
- CDC pipelines, ETL jobs, data warehouses.
- Caches/search indexes and object storage.
- Logs, backups, exports, and external partners.

Do not draw conclusions solely by reading code; scheduled jobs or emergency tools may read data that normal runtime tracing never sees.

### Step 5 — Map flows and transformations

For each producer→consumer edge, record:

- Operation/protocol (HTTP, gRPC, event, CDC, batch).
- Schema/version and contract.
- Idempotency, ordering, retry, timeout.
- What data crosses and for what purpose.
- Freshness, latency, and expected lag.
- Data classification and access policy.
- Copy storage locations and deletion deadlines.
- Audit/correlation trails.

### Step 6 — Approve and place into repository/catalog

Owners and consumers confirm the graph is accurate; store metadata as versioned documentation or in a data catalog with an update workflow. Establish one authoritative location for metadata and a change process.

### Step 7 — Verify against runtime evidence

Cross-check with:

- Tracing/network flows.
- SQL access and database audits where appropriate.
- Broker subscriptions and consumer groups.
- Pipeline DAGs and lineage reports.
- Logs/deploy configs and secrets/IAM policies.

Runtime discovery can miss paths that only run quarterly; declared dependencies fill in unobserved edges.

### Step 8 — Maintain through changes

Every change involving datasets, schemas, service owners, or consumers should update the catalog/contract/lineage and pass the corresponding review. A map that is accurate today but stale after three releases can cause worse incidents than having no map.

## 11. Representing the Map with Tables and Graphs

### 11.1. Standard ownership table

Suggested columns:

~~~text
data_id
business_term
definition
domain
authoritative_service
physical_store
schema_or_contract_version
write_interface
consumer_services
replication_path
freshness_target
data_classification
retention_policy
deletion_procedure
business_owner
technical_owner
steward
last_verified_at
evidence
~~~

Not every dataset needs every field on day one; define the **minimum required metadata** for each classification/risk tier.

### 11.2. Directed graph

~~~text
    Customer SoR ─────────CustomerUpdated─────────► Notification
          │                       │                      │
          │                       ▼                      ▼
          └──Customer API──────► Order             Email Provider
                                   │
                           OrderCreated event
                                   │
                                   ▼
                               Analytics
~~~

Arrows should carry **meaning**. Standardize on one convention: for example, producer→consumer for data flow and caller→callee for dependency. If both graph types appear on the same screen, use distinct labels/edges to prevent confusion.

### 11.3. Data flow diagram and trust boundaries

For PII/secrets, you can additionally show trust boundaries:

~~~text
[Public Client]
      │ authenticated request
      ▼
[API Gateway] ───► [Customer Service / Private Network]
                           │ encrypted DB connection
                           ▼
                      [Customer DB]
                           │ approved pseudonymized export
                           ▼
                    [Analytics Zone]
~~~

Every crossing of a trust boundary must have a purpose, access control, transport protection, and data minimization.

### 11.4. Versioned metadata in YAML

~~~yaml
dataAsset:
  id: customer.email_verified
  version: 1
  definition: "Email verified according to the Identity process"
  domain: customer-identity
  authoritativeService: identity-service
  classification: personal
  storage:
    type: postgresql
    logicalName: identity-db
  writeOperations:
    - verify-email
    - revoke-verification
  consumers:
    - service: notification-service
      contract: CustomerEmailVerified.v1
      purpose: transactional-notification
      refreshMode: event
      maxExpectedLagSeconds: 120
  governance:
    ownerTeam: identity-domain
    stewardTeam: data-governance
    retentionPolicyRef: identity-retention-policy
    deletionProcedureRef: erase-customer-contact
  evidence:
    lastVerifiedAt: "2026-11-12T02:00:00Z"
    sources:
      - api-schema
      - event-contract
      - production-observation
~~~

In this example, `maxExpectedLagSeconds: 120` is an illustrative target, not a claim that all event systems have a maximum lag of 120 seconds.

## 12. Database per Service: Logical and Physical Ownership Boundaries

The commonly recommended model:

~~~text
Customer Service → Customer-owned schema/database
Order Service    → Order-owned schema/database
Payment Service  → Payment-owned schema/database
~~~

Benefits:

- A service controls its own schema migrations and domain invariants.
- Consumers do not depend directly on internal tables.
- DB permissions can be scoped by service identity.
- Scaling, backups, and lifecycles can be separated appropriately.
- A bad query or migration is less likely to break other services via shared tables.

**Each service does not necessarily require a separate database machine.** You can use the same PostgreSQL cluster while logically separating databases/schemas/credentials and data ownership, depending on isolation and operational requirements.

### 12.1. When is a Shared DB an anti-pattern?

If Order runs:

~~~sql
SELECT o.id, c.email
FROM order_schema.orders o
JOIN customer_schema.customers c
  ON c.id = o.customer_id;
~~~

and Order has direct read access to Customer's internal schema, both teams become coupled to each other's DDL, deployments, and semantics. Customer changing its schema or switching DB engines breaks Order.

This is a form of coupling that must be identified on the map. During a migration phase a legacy shared DB may exist, but technical debt, owner, and a de-coupling roadmap must be explicitly documented.

### 12.2. DB access permissions

Only the service owner has write privileges to its source tables. Consumers receive data through managed APIs/events/data products rather than using DB admin accounts. Backup/migration/audit accounts need dedicated permissions separated from runtime request identities.

### 12.3. Cross-service foreign keys

In a database split per service, you cannot assume foreign keys across two databases are enforced like in a monolith. Order can hold `customerId` as a logical reference, validate via Customer API/event contracts, and define handling when a Customer is deleted.

The map should record **referential integrity ownership**: who validates the ID and when, and how idempotency/reconciliation works.

## 13. Distinguishing "Source Data", "Snapshot", and "Projection"

A single data source often has multiple valid representations.

### 13.1. Data source of truth

The current customer profile lives in Customer DB; Customer Service provides APIs to verify and edit email. This is the authoritative current data per contract.

### 13.2. Business snapshot

Order stores the shipping address, selling price, and tax **at the time the order was placed**. Even if Catalog or Customer changes later, the snapshot on the order may need to remain immutable for reconciliation, fulfillment, or legal compliance.

**Do not treat a snapshot differing from current data as a synchronization bug.** They have different temporal semantics.

### 13.3. Read model/projection

Notification stores `customer_email_projection` from CustomerUpdated to send notifications, Search stores a product index, and Analytics aggregates revenue. These are copies/derived datasets; they need metadata on source, update timing, lag, access control, and rebuild procedures.

### 13.4. Cache

Caches have TTL/eviction and are usually reconstructible data. If a cache fails, the system can read back from the source; however, cache stampede and sensitive data protection must be controlled.

### 13.5. Historical ledger

A transaction ledger may require append-only/correction entries instead of mutating old records. The data map should explicitly state "correct errors via compensating entry" rather than direct UPDATEs.

## 14. Synchronous Flows: API or gRPC

When Order needs to verify an existing Customer, it can call Customer API:

~~~text
POST /orders
      │
      ├──► Customer GET /customers/{id} (lookup)
      ├──► Inventory POST /reservations
      └──► Order DB commit
~~~

Advantages:

- Reads near-real-time data.
- No need to store copies for every consumer.
- Owner controls responses and authorization.
- Clear contracts can be defined.

Disadvantages:

- Runtime coupling on latency and availability.
- Fan-out slows down requests.
- Retries/timeouts can cause load amplification.
- Cannot guarantee atomic transactions across multiple services with synchronous APIs alone.

On the map, record:

- API operation and version.
- Caller/callee, auth scope, and purpose.
- Data returned/sent.
- Timeout/retry/idempotency.
- Fallback behavior.
- SLO and dependency criticality.

**Do not take an owner's API response and persist it permanently as new source data**, unless it is a snapshot with clear business meaning.

## 15. Asynchronous Flows: Domain Events

Example of Customer changing email:

~~~text
Customer Service
  1. Verify business rule
  2. Commit Customer update + outbox
  3. Publish CustomerEmailChanged.v1
             │
             ▼
         Message Broker
             │
         ┌───┴──────────┐
         ▼              ▼
   Notification       Analytics
   projection         dataset
~~~

An event should represent a **business occurrence that happened**: `CustomerEmailChanged`, not merely "please update the email column in table X."

### 15.1. Illustrative event contract

~~~json
{
  "eventId": "evt-10001",
  "eventType": "CustomerEmailChanged",
  "schemaVersion": 1,
  "aggregateId": "cust-123",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-12T02:15:00Z",
  "traceId": "trace-example",
  "data": {
    "emailVerified": true,
    "contactReference": "contact-456"
  }
}
~~~

Do not broadcast raw email to every consumer by default. Events should carry the minimum data consumers need; some consumers can receive a reference to query sensitive data through a controlled API.

### 15.2. What is the producer responsible for?

- Defining the event's contract and semantics.
- Emitting events only after the business change is truly durable.
- Including appropriate eventId, aggregateId, and version/correlation fields.
- Guaranteeing publish reliability via outbox/CDC or an equivalent mechanism.
- Publishing schema changes and compatibility rules.
- Handling provenance of data inside the payload.

### 15.3. What is the consumer responsible for?

- Idempotent processing because the broker may redeliver.
- Tolerating late, duplicate, or out-of-order events per contract.
- Maintaining version/offset/checkpoint or an appropriate dedup store.
- Monitoring lag, DLQ, and projection freshness.
- Not interpreting an older event as the current state when a newer aggregateVersion exists.
- Deleting or updating projections according to events and retention policies.

### 15.4. Events do not automatically synchronize everything instantaneously

Order and Analytics may observe different Customer states for a few seconds. That can be acceptable eventual consistency. What matters is **defining the freshness target and how consumers recognize stale copies**.

## 16. Transactional Outbox and Replayable Data

If Customer succeeds in writing to DB but fails to send the event to the broker:

~~~text
Customer DB commit = SUCCESS
Publish CustomerEmailChanged = FAILED
Notification projection remains stale
~~~

A **transactional outbox** design saves the state change record and the outbox event in the same transaction; a publisher reads the outbox and resends after errors.

~~~text
BEGIN
  UPDATE customer ...
  INSERT INTO outbox(event_id, type, payload, ...)
COMMIT
   │
   ▼
Outbox Publisher → Broker → Consumer Projection
~~~

Outbox reduces the risk of "DB commit with no event," but does not guarantee end-to-end exactly-once delivery. The publisher may send the same event multiple times if it crashes after sending and before marking published. Consumers need idempotent handling.

**The data map should explicitly document** which service holds the outbox, which topic it targets, what data flows through it, retry/DLQ policies, and rebuild procedures.

## 17. Data Contracts for APIs, Events, and Datasets

A data contract should include at least:

1. **Identity:** name, version, owner, and relevant consumers.
2. **Schema:** field names, types, required/optional, nullability.
3. **Semantics:** business meaning, units (VND, cents, UTC), enum values.
4. **Quality constraints:** uniqueness, non-negative amount, valid transitions.
5. **Operational properties:** latency, availability, freshness, retention.
6. **Privacy/security:** classification, purpose, data minimization.
7. **Change policy:** compatibility, deprecation period, migration path.
8. **Observability:** correlation, metrics, quality checks, and incident owner.

### 17.1. Simple schema contract example

~~~yaml
contract:
  name: OrderCreated
  version: 2
  producer: order-service
  ownerTeam: orders-domain
  fields:
    orderId:
      type: string
      required: true
      description: "Business identifier of Order"
    customerId:
      type: string
      required: true
      description: "Reference to authoritative Customer"
    amountMinorUnits:
      type: integer
      required: true
      minimum: 0
    currency:
      type: string
      required: true
      example: VND
    occurredAt:
      type: instant
      required: true
  compatibility:
    mode: backward-compatible-for-existing-consumers
  classification: internal
  retentionPolicyRef: order-events-policy
~~~

Some contracts require classification at the **field level**; `customerId` may be indirect personal data depending on linkability and organizational policy.

### 17.2. Be careful with units and numeric types

Sending `totalAmount: 100.0` without specifying units or rounding rules easily causes payment bugs. Use minor units or decimals with explicit precision/scale and clearly define currency/rounding.

### 17.3. Schema changes

- Adding an optional field is usually compatible, though strict-parser consumers may reject it.
- Renaming/removing a field in active consumer use is a breaking change in most contracts.
- Changing field meaning while keeping the old name is especially dangerous because systems may keep running with wrong results.
- Changing enums requires verifying how consumers handle unknown values.
- In event-driven systems, consumers may replay old events from months earlier.

Do not determine compatibility solely by JSON syntax; verify semantics.

## 18. Consumer-Driven Contract Testing

Common risk:

- Order expects Customer API to return `verifiedEmail`.
- Customer renamed the field to `emailStatus`.
- Order's unit tests still pass with the old stub.
- Production Order fails to parse.

Consumer-driven contract tests like Pact / Spring Cloud Contract or appropriate schema verification can:

1. Let consumers describe the interactions they rely on.
2. Run provider verification against the real provider to ensure it satisfies the interaction.
3. Enforce version compatibility at CI/deployment gates.
4. Flag affected consumers before the producer makes changes.

This does not replace end-to-end tests, security validation, performance tests, or data quality checks. Especially for data used in monetary calculations, contracts must validate both semantics and data quality invariants.

## 19. Data Lineage: Tracing Provenance and Change Impact

Suppose the KPI `net_revenue` is calculated as:

~~~text
Payment Transactions
  → Settlement Reconciliation
  → Finance Curated Payments
  ─┐
   ├→ Daily Net Revenue Report
  ─┘
Refund Transactions
  → Refund Reconciliation
  → Finance Curated Refunds
~~~

When Payment changes the meaning of `capturedAmount`, you need to know:

- Which pipelines use that field.
- Which reports might become incorrect.
- Which systems retain historical data.
- Who has authority to change transformations.
- Whether prior periods need backfill/recomputation.

### 19.1. Direct lineage

`OrderCreated.amountMinorUnits → analytics.raw_orders.amount_minor → finance.order_gmv`.

### 19.2. Transformational lineage

When computing `netRevenue = successfulCaptures − settledRefunds`, document the formula, filters, timezone, exchange-rate policy, and input datasets. Do not record only source columns because the formula determines the semantics.

### 19.3. Row/record-level lineage

Some systems require record-level traceability via eventId, transactionId, or lineage tokens. This requires data governance and security because identifiers can be sensitive. Do not place arbitrary record IDs into high-cardinality metrics.

### 19.4. Backward and forward impact

- **Backward lineage:** today's revenue is wrong → which raw data/transformations produced this number?
- **Forward impact:** planning to change the `paymentStatus` field → which dashboards, models, and consumers will be affected?

## 20. Data Lifecycle and Ownership Transitions

A dataset has a lifecycle:

~~~text
Create → Validate → Persist → Publish/Share → Use/Transform
       → Archive/Retain → Correct/Delete/Expire
~~~

Define for each step:

| Phase | Responsible Party | Questions |
| --- | --- | --- |
| Create | Producer/SoR | Who can create IDs and values? |
| Validate | Domain owner | Which business constraints are mandatory? |
| Persist | Service owner + storage custodian | What transactions, backups, and encryption apply? |
| Publish/Share | Producer and data governance | Which consumers may receive what data? |
| Use | Consumer | Used per purpose, version, and freshness? |
| Correct | Authoritative owner | Fixed via API/compensation or UPDATE? |
| Delete | Domain/privacy owner and all custodians | Where to delete, how to confirm? |
| Archive/Retain | Records/Compliance owner | Retention, legal hold, backup lifecycle? |

**A published business event cannot simply be "erased from history" across every broker and consumer** without appropriate architecture and handling policies. If personal data deletion is required, design data minimization upfront to limit long-lived sensitive payloads.

## 21. Data Classification and Access Control

Example classification tiers:

- **Public:** information approved for public release.
- **Internal:** non-public operational data.
- **Confidential:** contract information, special pricing, unreleased reports.
- **Personal/regulated:** identifying data or data subject to legal policies.
- **Secret:** tokens, private keys, credentials (generally stored in a secret manager, not as a business dataset).

Organizations may use a different classification scheme; what matters is that owners align on meanings and controls.

### 21.1. Field-level metadata

~~~yaml
fields:
  customerId:
    classification: personal-pseudonymous
    permittedPurposes:
      - customer-support
      - order-linkage
  email:
    classification: personal
    permittedPurposes:
      - account-contact
      - transactional-email
    accessPolicyRef: customer-contact-policy
  passwordHash:
    classification: security-sensitive
    permittedPurposes:
      - authentication-verification
    sharing: prohibited
~~~

### 21.2. Data minimization

Notification needing to send confirmation emails can receive a **contactReference** instead of the entire profile. Analytics may need a pseudonymous customer key without needing raw email/phone. Fewer PII copies simplify the map and reduce leak risk.

### 21.3. IAM and service-to-service access

Only callers with permitted scopes/purposes may access a dataset. With database per service, Notification's runtime identity should not have SELECT privileges on the entire Customer DB. Access goes through defined APIs/data products or approved export paths.

### 21.4. Audit

Track who changes permissions, exports data, uses sensitive APIs, or performs corrections. Audit logs require integrity protection and should avoid recording unnecessary raw secrets/PII. Retention and log access must also be covered by governance policies.

## 22. Privacy, Consent, and Deletion Requests

A data deletion request in Customer may need to affect:

~~~text
Customer DB (SoR)
   ├──► Notification contact projection
   ├──► Analytics warehouse / BI extract
   ├──► Search index
   ├──► Cache
   ├──► Partner data exports
   ├──► Object storage
   └──► Backups/logs per retention policy
~~~

The map helps list **all storage locations and all consumers** to categorize how to execute deletion, anonymization, processing restriction, or retention under legal obligations.

### 22.1. No single deletion mechanism applies to all data

- Account data may need deletion once eligible.
- Invoices or transaction records may need retention under legal obligations.
- Order snapshots may need retention with certain fields pseudonymized.
- Logs/backups may have separate retention and expiration mechanisms.
- Derived datasets may need rebuilding or emitting tombstone events.

Determine the laws and contracts applicable to the specific system; do not assume a universal retention rule.

### 22.2. Propagating deletion requests

An event or workflow:

~~~text
Privacy Request
      │
      ▼
Customer/Privacy Orchestrator
      │
      ├──► Customer SoR
      ├──► Notification projection
      ├──► Search/Analytics
      ├──► External processors
      └──► Evidence / completion tracking
~~~

Each consumer reports its processed status or valid exception. The orchestrator needs idempotency, retries, deadlines, escalation, and completion evidence—do not treat "published event" as "all copies deleted."

### 22.3. Consent changes

When a user revokes marketing consent, relevant services must stop processing for that purpose per policy. Do not change interpretation merely by deleting a column in Customer DB if downstream still holds stale subscriber lists.

### 22.4. Data residency

If data is restricted by country/region, the graph needs metadata on region, replication, and external processors. Cross-region failover or analytics exports can inadvertently move data across legal boundaries. Decisions must follow organizational contracts and legal guidance.

## 23. Data Quality: What Quality Is the Owner Responsible For?

Having data in a table without knowing whether it is right or wrong is insufficient for governance. You can track:

| Dimension | Question | Example Check |
| --- | --- | --- |
| Accuracy | Do values reflect reality? | Payment amount matches reconciliation ledger |
| Completeness | Are any fields/records missing? | Every PAID Order has a payment reference |
| Uniqueness | Are there duplicate records? | One idempotency key does not create two payments |
| Validity | Do values obey rules? | Quantity > 0; currency in allowed list |
| Consistency | Are sources compatible? | Order state aligns with Payment outcome |
| Timeliness/Freshness | Are copies updated fast enough? | Search index lag below threshold |
| Integrity | Are key and state relationships valid? | OrderLine references an existing Order |
| Traceability | Can source and transforms be traced? | Report has upstream lineage and version |

### 23.1. Quality SLO for projections

Example for Notification contact projection:

> Under normal broker and consumer operation, 99% of CustomerEmailChanged events are reflected in the projection within 60 seconds.

Measure using `event.occurredAt` and applied time, while accounting for clock skew, retries, and out-of-order delivery. These thresholds must be agreed upon between producer and consumer per use case.

### 23.2. Quality rules at owner and consumer

The producer is responsible for emitting data conforming to contracts and domain invariants. The consumer is responsible for mapping/transforming properly, validating accepted inputs, and handling stale/duplicate data. The analytics steward is responsible for the quality of curated datasets per contract.

A dataset having many consumers does not mean the producer must serve bespoke transformations for each consumer.

### 23.3. Quality incident

When an email in Notification is stale, determine:

1. Is Customer SoR currently correct?
2. Was the CustomerUpdated event committed/published?
3. Does the broker have backlog or DLQ items?
4. Did Notification receive the event?
5. Was the event processed with wrong version or out-of-order?
6. Was the projection updated while API/UI cache remained stale?
7. Who is responsible for each segment?

Graphs and lineage help pinpoint the owner of the **failure point**, not just where the user observed bad data.

## 24. Data Consistency and Eventual Consistency

Not every service must observe the exact same value within the same microsecond. Distinguish:

- **Strong consistency within the SoR boundary** for required transactions/invariants.
- **Eventual consistency** of projections and read models.
- **Historical snapshots** intentionally kept unchanged.
- **Unknown/pending state** of incomplete cross-service operations.
- **Reconciled state** once reconciled with external systems.

### 24.1. Payment authorization example

~~~text
Order status: PAYMENT_PENDING
      │
      ├─ Request Payment.authorize
      ▼
Payment authoritative operation
      │
      ├─ Approved + event → Order marks PAID
      ├─ Declined + event → Order marks PAYMENT_FAILED
      └─ Timeout/unknown → Order keeps PENDING, reconciles
~~~

Order must not mark itself `PAID` simply because an HTTP request was sent. Payment must not directly update Order DB. State updates go through the owner's contract.

### 24.2. Sagas and compensating transactions

When multiple SoRs must change within one business journey, you can use saga orchestration/choreography and compensation:

~~~text
Order.createPending
   → Inventory.reserve
   → Payment.authorize
   → Order.confirm
~~~

If Payment declines after Inventory reserved stock, a release-reservation command can be issued. Each domain executes its own transaction with idempotency.

Compensation **cannot always reverse every effect** (such as an email already sent or goods already shipped). The map should document irreversible side effects and business exception procedures.

### 24.3. Cross-service foreign key

An Order has a `customerId`, while Customer resides in another database. Order must define at what point the ID is verified, how to handle Customer deletion, and whether to snapshot info to preserve history. Never assume databases automatically enforce cross-service FKs.

## 25. Idempotency, Ordering, and Duplicate Delivery

As data moves through brokers/APIs, you may encounter:

- Producer duplicate publishes due to retries.
- Consumer completing processing but losing ack.
- Events arriving out of order.
- Two services attempting to mutate a value concurrently.
- Network timeout where downstream side effects actually committed.
- CDC replay from an older offset.

Useful metadata:

~~~json
{
  "eventId": "evt-789",
  "aggregateId": "order-123",
  "aggregateVersion": 12,
  "occurredAt": "2026-11-12T03:00:00Z",
  "correlationId": "checkout-456",
  "schemaVersion": 2
}
~~~

Consumers can store processed event IDs or aggregate versions to avoid applying older versions. When using version keys, understand ordering guarantees per aggregate/partition and concurrent changes. For side effects outside the DB, use provider-side idempotency keys or an appropriate outbox/inbox strategy.

**Do not confuse** "received an event" with "processed it exactly once." In many systems, the practical design is at-least-once delivery + idempotent processing.

## 26. Data Correction: Who Fixes It, and Where?

Suppose Analytics reports wrong revenue because a payment transaction was recorded twice.

A proper process:

1. **Determine semantics:** duplicate business transaction or duplicate event into the warehouse?
2. **Locate the SoR:** Payment ledger or Warehouse transformation?
3. **Verify upstream:** if Payment SoR is right, do not alter Payment just to match the report.
4. **Isolate the correction:** fix at the faulty layer via an audited API/correction workflow.
5. **Resync consumers:** replay events, rebuild projections, or backfill datasets.
6. **Reconcile:** compare record counts, amounts, versions, and reporting periods.
7. **Record evidence:** owner, approvals, correction event, timestamp, impacted datasets.

### 26.1. Do not patch copies to treat symptoms

If the Order projection is wrong due to a missing event, running a direct SQL UPDATE on Order DB to "match Payment data" can break the state machine or be overwritten by subsequent events. Evaluate event replay/reconciliation or a controlled domain command.

### 26.2. Intentional exceptions

Emergency break-glass corrections for production data may exist. However, they require approval authority, audit logging, backup/rollback, agreement with the owner, and a root-cause fix plan. Break-glass must never become the standard write API.

## 27. Managing Schema Changes and Consumer Impact

Example: Customer changes the email field from:

~~~json
{"email":"a@example.test"}
~~~

to:

~~~json
{"primaryContact":{"type":"EMAIL","value":"a@example.test"}}
~~~

If Order, Notification, and Analytics all read the old field, this is a breaking change unless the contract supports a transition period.

### 27.1. Expand–migrate–contract

1. **Expand:** producer supports both old and new fields or a new version.
2. **Migrate:** consumers are updated; required data is backfilled/reprojected.
3. **Verify:** contract tests, telemetry, and adoption metrics show consumers have migrated.
4. **Contract:** retire the old field/version per the published deprecation policy.

Check slow consumers, weekly batch jobs, and mobile clients that do not upgrade immediately.

### 27.2. Change impact from the map

When changing `Customer.email`, trace the edges:

~~~text
Customer.email → Customer API
               → CustomerUpdated event
               → Notification projection
               → Support UI
               → Analytics warehouse
               → External CRM export
~~~

Each edge has a team, contract/version, data classification, and SLA. This is why the data map should be version-controlled and included in pull request / architecture decision reviews.

### 27.3. Contracts and ownership do not mean consumers veto all changes

The owner holds authority over semantics within its bounded context, but must provide an agreed compatibility path. Consumers must follow the contract and upgrade within the deprecation window; governance resolves disputes over timelines and risk.

## 28. RACI Coordination for Ownership and Governance

RACI stands for:

- **R — Responsible:** directly executes the work.
- **A — Accountable:** holds ultimate accountability and approval authority.
- **C — Consulted:** needs to be consulted.
- **I — Informed:** needs to be kept informed.

Example for Customer profile:

| Activity | Customer Domain | Data Steward | Platform/DBA | Security/Privacy | Consumer Teams |
| --- | --- | --- | --- | --- | --- |
| Define emailVerified | A/R | C | I | C | C |
| Change API contract | A/R | C | I | C if sensitive | C/I |
| Operate PostgreSQL | C | I | A/R | C | I |
| Classify PII | R | C | I | A | C |
| Retention policy | R | C | I | A with relevant compliance role | C |
| Fix bad data at SoR | A/R | C | C | C when needed | I |
| Backfill projection | C | C | C | C per classification | A/R |
| Cross-service data incident | A by root cause | C/R on quality definition | R on infra if involved | C | R for consumer impact |

This is an illustrative template; organizations must decide a single accountable owner for each specific decision. **Avoid rows with multiple "A"s where it is unclear who signs off on the final decision.**

### 28.1. Ownership handoff

When a service transfers teams, hand over:

- Data catalog/dictionary.
- API/event contracts and consumers.
- SLOs, data quality checks, dashboards.
- Correction/deletion/replay runbooks.
- Backups/restore and RTO/RPO.
- Secrets/IAM/access reviews.
- Unresolved technical debts and ownership gaps.

### 28.2. Service owner leaves or team disbands

Critical datasets cannot be left "orphaned." The catalog should list an owning team and an organizational escalation contact, along with a reassignment process when org structures change.

## 29. Data Catalog and Automated Metadata

A governance map can live in a data catalog or metadata repository combining:

- Domain and data asset inventory.
- Owners/stewards and contacts.
- API/event schema registry.
- Data lineage.
- Quality SLOs and checks.
- Classifications, policies, and access requests.
- Change history and review timestamps.
- Links to service catalogs, runbooks, and dashboards.

### 29.1. Automated metadata sources

You can extract from:

- OpenAPI/protobuf schemas.
- Kafka topic/schema registries.
- PostgreSQL `information_schema` and migrations.
- Warehouse table metadata.
- DAGs from Airflow/dbt or equivalent ETL tools.
- OpenTelemetry traces and client call metrics.
- IAM grants and service account usage.
- Git repository manifests/owners.

### 29.2. Do not equate observed with authoritative

Discovering that Notification queries Customer DB directly does not prove Notification **is authorized to own** Customer data. It may be bad coupling that needs fixing.

Similarly, tracing failing to observe an edge may simply mean a job runs monthly or was sampled out. Combine **declared ownership**, **contracts**, and **runtime evidence**.

### 29.3. Metadata freshness

A data asset last verified a year ago may no longer be accurate. Set a risk-tiered review cadence, alert automatically when schemas/owners/consumers change, and audit before migrations.

## 30. Data Map for Analytics and BI

Microservices commonly emit business data to a warehouse:

~~~text
Customer DB → CDC/Events ─┐
Order DB    → CDC/Events ─┼─► Data Ingestion → Raw → Curated → BI
Payment DB  → CDC/Events ─┤
Refund DB   → CDC/Events ─┘
~~~

Key principles:

1. Analytics owns the **transformations, quality, and semantic layer** of curated datasets.
2. Domain services remain owners of the source business data.
3. ETL must record source table/topic, schema version, watermark, and data timestamps.
4. Late-arriving events, duplicates, updates, and deletes must be handled per contract.
5. Revenue must clarify canceled/refunded/settled and cut-off timezone; do not treat every OrderCreated as revenue.
6. Consumers may need historical snapshots distinct from current profiles.
7. PII in the warehouse needs separate classification, purpose, access policy, and retention.
8. Data in BI reports must also have an owner and lineage back to the authoritative source.

### 30.1. Data product example

~~~yaml
dataProduct:
  id: finance.net_revenue_daily
  ownerTeam: finance-data
  inputs:
    - payments.captured_transactions.v2
    - refunds.settled_refunds.v1
  output:
    table: curated.net_revenue_daily
    grain: date_currency
  semantics:
    timezone: UTC
    revenueDefinitionRef: finance-net-revenue-policy
  quality:
    freshnessTargetHours: 4
    reconcileWithLedger: true
  classification: confidential
  documentationRef: finance-data-catalog
~~~

This is a **derived dataset with its own owner**, which does not erase Payment/Refund ownership of the source data.

## 31. Mapping for Migration and Monolith Extraction

When extracting Order from a monolith, one major risk is two systems writing to the same table or both claiming to be the source of truth.

### 31.1. Legacy shared DB phase

~~~text
Monolith ── writes ──► legacy.orders
Order Service ── reads/writes ? ──► legacy.orders
~~~

The `?` is an ownership gap that must be resolved. Concurrent writers commonly cause lost updates, inconsistent validation, and painful rollbacks.

### 31.2. Phased responsibility transfer

An illustrative roadmap:

1. **Inventory:** list all readers/writers and jobs touching the orders table.
2. **Define authority:** designate the canonical write point for each phase.
3. **Create owner API:** encapsulate write operations inside the domain boundary.
4. **Shadow read/replication:** build projections from the legacy source and compare results.
5. **Cut over writes:** only one authoritative writer at a time, with a rollback plan.
6. **Migrate reads:** consumers move to APIs/read models or events.
7. **Retire direct DB access:** revoke grants, retire jobs coupled to old schemas.
8. **Reconcile:** verify counts, hashes, amounts, and business states.
9. **Update map:** source of truth, consumers, lineage, retention, and runbooks.

### 31.3. Dangerous dual-write

Letting both the monolith and Order write to two DBs without a shared transaction can cause divergence. If temporary dual-write is unavoidable, require outbox/CDC, idempotency, reconciliation, and a controlled cutover mechanism.

### 31.4. Strangler migration

You can migrate one operation at a time to Order Service by route, leaving the monolith to handle the rest. The data map must record **operation ownership** at each stage to avoid a state where "the new service owns Order" while update/refund routes still write straight to old data.

## 32. Handling Multi-Tenant Systems

In multi-tenant SaaS, a dataset may contain `tenantId`, but ownership also includes:

- Which service validates tenant scope?
- Can data mix across tenants in projections/ETL?
- Which datasets are affected by tenant deletion/cancellation?
- Are encryption keys, retention, and region segmented by tenant?
- Is Analytics permitted to aggregate cross-tenant?
- Can backups/restores recover a single tenant or only the whole cluster?
- Who has support/impersonation privileges and how is it audited?

A Customer Service may logically be the SoR for all tenants, while data residency or dedicated database-per-tenant adds physical partitioning. The map must capture both.

### 32.1. An ID does not prove authorization

A consumer holding a `customerId` does not automatically have permission to GET that customer's profile. The API owner must enforce authorization by caller/user/tenant and purpose, rather than relying on unguessable IDs.

## 33. Data Retention, Backups, and Recoverability

The data map should help answer:

- On what schedule is the source backed up?
- What are the RPO/RTO targets?
- To what point can snapshots or event logs be restored?
- Can projections be rebuilt from event history?
- Which events or data need longer retention for replay?
- Could a restore trigger duplicate side effects?
- Are there legal holds or mandatory non-deletable records?
- When deleted at the source, how do backups expire or get handled per policy?

### 33.1. Projection rebuild

If the Search index is corrupted, it can be rebuilt from Catalog SoR or sufficiently retained event history. The map should record:

~~~text
Search index:
  authoritative source: Catalog Service
  rebuild method: Catalog bulk export + live events
  watermark: last-applied-catalog-version
  owner: search-team
  SLO: search-index-freshness
~~~

Do not treat the index as an SoR merely because rebuilding takes a long time.

### 33.2. Restores rolling data back to an earlier version

If Customer DB is restored to an old snapshot while Notification projection sits at a newer version, the two diverge. You need a reconciliation procedure from the authoritative source, rather than blindly replaying every event.

### 33.3. RPO/RTO depend on the data path

Order API staying up after an AZ failure does not guarantee Order data met its target RPO. With async DB replication, recent transactions can be lost. The data map must attach recovery requirements to **each authoritative dataset** and its dependencies.

## 34. Observability and Drift Detection Against the Map

Dashboards and alerts can include:

| Group | Metric / Check | Meaning |
| --- | --- | --- |
| SoR availability | Error ratio/latency for write APIs | Can the owner accept mutations? |
| Event delivery | Outbox age, publish failures | Is committed data being published? |
| Consumer processing | Lag, retry, DLQ, apply failures | Are copies keeping up? |
| Freshness | Last-applied version, update lag | Is a projection excessively stale? |
| Data quality | Validation violations, duplicates, missing records | Data correctness |
| Reconciliation | Mismatch counts/amounts | Are two layers diverging? |
| Contract | Schema registry errors, consumer parsing failures | Are producer/consumer incompatible? |
| Privacy | Deletion completion, unauthorized access attempts | Are security policies enforced? |
| Metadata | Ownerless or unreviewed assets | Is the governance map stale? |
| DR | Backup age, restore test status | Is there recovery evidence? |

### 34.1. Checking for orphaned metadata

A data asset with no owner, no retention policy, or unknown consumers is a **governance risk**. Put it in the backlog with severity matching its classification and criticality.

### 34.2. Checking for runtime drift

If system traces reveal Notification querying Order DB directly outside any contract, flag it for review: it could be an undeclared read path or an unauthorized access pattern.

### 34.3. Do not mistake metric numbers for business proof

Outbox publish success=100% does not prove all consumers processed the event. Event consumed=100% does not prove the projection is right if consumers misparsed fields or applied stale data. Use end-to-end data correctness checks and reconciliation where risk is high.

## 35. Runbook: Data Mismatch Between Two Services

Example: Customer's current email changed, yet Notification still uses the old email.

**Step 1 — Confirm semantics:** do both values share the same meaning and point in time? Historical snapshots can legitimately differ.

**Step 2 — Find the SoR:** which email field does Customer/Identity own? Does the business rule require a verified email?

**Step 3 — Trace lineage:** Customer DB → CustomerEmailChanged outbox → broker → Notification consumer → contact projection → Email Provider.

**Step 4 — Check the source:** authoritative record, aggregate version, occurredAt, and audit trail.

**Step 5 — Check publishing:** unsent outbox rows, invalid schema, broker auth, missing topic, producer retries.

**Step 6 — Check consumer:** lag, DLQ, parse failure, idempotency/dedup, out-of-order delivery, permission denied.

**Step 7 — Check projection:** did the update succeed? Is there a stale cache or a query using the wrong key/tenant?

**Step 8 — Choose remediation:** replay event, rebuild projection, fix mapping, roll back schema, or correct at SoR based on evidence.

**Step 9 — Re-verify:** test with an authorized customer key, check projection version/freshness and user-facing behavior. Never print raw PII in incident logs.

**Step 10 — Postmortem:** root cause, blast radius, divergence window, other copies at risk, fixes to contracts/alerts/runbooks and assigned owners.

## 36. Runbook: Incomplete Data Deletion Request

An erasure request may originate from a privacy workflow and fan out across many systems.

1. **Validate scope and legal basis:** identity, legal/retention policies, permitted exceptions.
2. **List assets:** per catalog/lineage, including search, analytics, caches, backups, exports, and external processors.
3. **Segment data:** fields to delete, anonymize, restrict processing, or retain under obligation.
4. **Execute at SoR:** audited domain APIs or deletion workflows.
5. **Dispatch downstream:** versioned events/commands with idempotency keys and deadlines.
6. **Collect completion evidence:** each consumer reports results, exceptions, and pending tasks.
7. **Handle DLQ/retries:** do not ignore offline consumers.
8. **Reconcile copies:** ensure raw PII does not linger in search/caches/exports.
9. **Track backups:** apply approved retention/expiry/restore controls.
10. **Close request:** only when policy completion conditions are met or exceptions are formally approved.

**Never treat deleting a single row in Customer DB as sufficient** if downstream copies remain unhandled or laws require retaining parts of the record differently.

## 37. Runbook: Contract Change Causing a Data Incident

Symptoms:

- Spike in JSON deserialization errors.
- Spike in DLQ and consumer lag immediately after producer deployment.
- A critical field starts arriving as null.
- BI reports miss revenue even though the source has transactions.

Procedure:

1. Check producer/consumer contract versions and deployment history.
2. Identify changed field semantics: type, nullability, enum, unit, timezone.
3. Isolate consumers running affected versions.
4. Pause rollout, roll back, or deploy a compatibility adapter per policy.
5. Do not endlessly replay events into a consumer failing to parse them.
6. Deploy contract and consumer fixes with verification tests.
7. Reprocess events/DLQ with idempotency and version guards.
8. Backfill corrupted or missing projections/reports.
9. Verify record counts, business amounts, and freshness SLOs.
10. Update data map, schema registry rules, and change-review checklists.

## 38. Example Data Map Design for Checkout

### 38.1. Business flow

~~~text
CheckoutRequest
  │
  ▼
Order Service
  ├── Validate Customer reference
  ├── Reserve inventory in Inventory Service
  ├── Create Pending Order in Order DB
  ├── Authorize payment in Payment Service
  ├── Update Order state by domain policy
  └── Publish OrderStateChanged
            │
            ├──► Fulfillment read model
            ├──► Notification read model
            └──► Analytics warehouse
~~~

### 38.2. Detailed responsibility table

| Data Component | Authoritative Owner | Required Fields | Contract | Consumer Projections |
| --- | --- | --- | --- | --- |
| Order | Order | orderId, customerId, state, amount | Order API, OrderStateChanged | Fulfillment, Analytics |
| Reservation | Inventory | reservationId, sku, qty, expiry | Reserve API, ReservationUpdated | Order |
| Payment authorization | Payment | paymentId, amount, currency, status | Authorize API, PaymentAuthorized | Order, Finance |
| Customer identity | Customer/Identity | customerId, verified contact | Customer API/events | Notification |
| Product price at checkout | Order snapshot per Pricing result | productId, price, tax | Pricing API → Order snapshot | Finance, Invoice |
| Shipment | Fulfillment | shipmentId, carrier, tracking, status | Shipment API/events | Order UI, Support |

### 38.3. Possible discrepancies

- Inventory reserved, but Order failed to persist.
- Payment authorized, but Order timed out before receiving the response.
- Order created, but outbox publisher failed.
- Notification consumer received the event late.
- Analytics calculated revenue from OrderCreated instead of settled payments.
- Order snapshot and Catalog current price differ legitimately per semantics.
- Customer deleted account, yet Order must retain permitted transaction records.

### 38.4. Safeguards

- Domain owners control write interfaces.
- Idempotency keys across retries.
- Sagas/compensation for multi-service workflows.
- Transactional outbox for events.
- Contract tests for APIs/events.
- Versioned projections + reconciliation.
- Audit trail for corrections and deletions.
- Data catalog/lineage updated whenever schemas or owners change.

## 39. Pseudocode Example: Only the Owner Updates Source Data

Application-level Java/Spring Boot design:

~~~java
public interface CustomerRepository {
    Customer findById(String customerId);
    void save(Customer customer);
}

public interface CustomerEventOutbox {
    void add(CustomerEvent event);
}

public final class ChangeCustomerContactService {
    private final CustomerRepository customers;
    private final CustomerEventOutbox outbox;

    public ChangeCustomerContactService(
            CustomerRepository customers,
            CustomerEventOutbox outbox) {
        this.customers = customers;
        this.outbox = outbox;
    }

    // Invoked within a transaction managed by the application adapter.
    public void changeEmail(
            String customerId,
            String verifiedEmail,
            String requestId) {
        Customer customer = customers.findById(customerId);
        customer.changeVerifiedEmail(verifiedEmail);
        customers.save(customer);
        outbox.add(new CustomerEmailChanged(
                customerId,
                customer.version(),
                requestId));
    }
}
~~~

`Customer` and `CustomerEmailChanged` are illustrative domain types. The snippet shows that **authority to modify the source email resides inside the Customer domain**. To guarantee atomicity, repository save and outbox add must execute in the **same real transaction** with an appropriate persistence adapter; a comment in code does not create a transaction.

Notification Consumer can look like:

~~~java
public final class CustomerContactProjectionHandler {
    private final ContactProjectionRepository projection;

    public CustomerContactProjectionHandler(
            ContactProjectionRepository projection) {
        this.projection = projection;
    }

    public void on(CustomerEmailChanged event) {
        projection.applyIfNewer(
                event.customerId(),
                event.aggregateVersion(),
                event);
    }
}
~~~

`applyIfNewer` needs an atomic/idempotent implementation against the real database to prevent races when two consumers process events for the same customer. The consumer updates only **its own projection**, never mutating Customer's authoritative record.

## 40. SQL for Discovering Technical Ownership

During the mapping phase, you can inspect DDL and DB grants to see who holds permissions on schemas. For example, a PostgreSQL system supports metadata queries like:

~~~sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_type = 'BASE TABLE'
  AND table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name;
~~~

Column query:

~~~sql
SELECT table_schema, table_name, column_name,
       data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'customer'
ORDER BY table_name, ordinal_position;
~~~

**Note:** PostgreSQL metadata reflects physical storage structure; it does not tell you who the business owner is, who uses which field, or what retention policy applies. DB grants do not guarantee the application actually uses those exact permissions; verify against code/config/runtime and confirm with owners.

When scanning metadata, avoid exporting sensitive production data or using privileges beyond inventory needs.

## 41. Testing Data Ownership and Data Flows

### 41.1. Unit/domain tests

- Customer updates email only when verified.
- Valid Order state transitions.
- Accurate Payment amount/rounding policy.
- Deletions/corrections follow lifecycle rules.

### 41.2. API contract tests

- Consumer calls the expected endpoint, version, and fields.
- Provider satisfies the contract.
- Authn/authz and tenant isolation.
- Validation and error semantics.

### 41.3. Event schema tests

- Producer emits the right version/payload.
- Consumer reads old and new events within the compatibility window.
- Unknown enums, nullable fields, and schema evolution.
- Duplicates/out-of-order delivery and idempotency.

### 41.4. Integration tests

- DB transaction and outbox atomicity.
- Broker delivery/ack/retry/DLQ.
- CDC/ETL watermarks and transformations.
- Projection rebuilds and reconciliation.

### 41.5. Data quality tests

- Unique keys, required fields, validity.
- Freshness/delay.
- Record counts and amount totals.
- Referential integrity and business invariants.
- Privacy deletion propagation.

### 41.6. Disaster recovery tests

- Restore SoR and rebuild projections.
- Reconcile event offsets after restore.
- No duplicate side effects on replay.
- RTO/RPO targets achieved.

**Do not use mocks to claim you tested real DB constraints/transactions.** Tests must pick the right boundary capable of catching the target bug.

## 42. Common Anti-Patterns

**1. Multiple services writing to the same authoritative field.** Causes lost updates and ambiguity over who decides the final value.

**2. Treating a shared database as an internal API.** Consumers JOIN another service's tables directly, coupling deployments and migrations.

**3. "Whichever service holds a copy owns the data."** Search, caches, and Analytics are usually derived data.

**4. Failing to distinguish historical snapshots from current values.** An Order's price at transaction time differing from Catalog's current price can be completely correct.

**5. A data map containing only DB tables.** Ignoring APIs, event topics, caches, backups, logs, exports, and external processors.

**6. No ownership on critical fields.** Email verification, consent, or monetary amounts lack clear policies.

**7. Consumers guessing enum/field meanings.** Valid schema but wrong semantics causes silent corruption.

**8. Broadcasting raw PII in every event.** Increases storage footprint, deletion complexity, and leak risk.

**9. Using an event broker as the source database without adopting event sourcing.** Lacks rebuild strategy and retention planning.

**10. Treating publish success as all consumers updated.** DLQ/lag can leave projections stale.

**11. Not guarding against out-of-order or duplicate events.** Copies revert to stale values or repeat side effects.

**12. Sharing one admin DB credential across all services.** Fails to enforce write boundaries and breaks auditing.

**13. Failing to update the map after migrations/deployments.** Diagrams accurate at design time become wrong during incidents.

**14. Not documenting report transformations.** KPIs are wrong with no traceability to formulas or sources.

**15. Deleting data at the SoR and claiming it is deleted everywhere.** Search/caches/warehouses/backups/processors still retain copies.

**16. Patching a projection without fixing the source of divergence.** Subsequent events overwrite the patch, recurring the bug.

**17. Assuming one owner means one team does everything.** Stewards, service owners, custodians, and consumers carry distinct duties.

**18. Relying solely on service tracing to discover data flows.** Batch/CDC/IdP/caches and cold paths may not show up.

**19. Changing fields overnight without checking legacy consumers.** Batch jobs and mobile apps may still rely on old contracts.

**20. Lacking quality/freshness SLOs for read models.** Projections stay broken or stale for days while HTTP APIs still return 200.

## 43. Practice Exercises

### Exercise A — Choosing the source of truth

Customer Service stores the current default address. Order Service stores the shipping address on placed orders. A user edits their default address after an order has been handed to the carrier.

**Question:** Which service has authority to change the shipping address on the order?

**Hint:** Customer owns the default address; Order/Fulfillment owns the address along the order and shipment workflow. Changing the order address must go through the owner's business contract rather than auto-syncing the default address into historical snapshots.

### Exercise B — Shared database coupling

Notification Service directly SELECTs `customer_db.customers.email`; Customer renames the field and Notification breaks immediately.

**Question:** What is the anti-pattern and what mechanism should replace it?

**Hint:** Consumer reading an internal schema outside a contract; move to an API or a ContactProjection fed by versioned events, restrict DB permissions, and add contract tests.

### Exercise C — Delayed projection

Customer changed an email, but Notification still uses the old value. The outbox has the event, and broker consumer lag is rising.

**Question:** Which owner needs to investigate first?

**Hint:** Source data belongs to Customer; delivery/projection lag requires coordinating Messaging and Notification owners. Pinpoint the exact failure point before patching the SoR directly.

### Exercise D — Schema adding a field

Catalog adds an optional `manufacturerCountry` field. The Search consumer uses a strict parser that rejects unknown fields.

**Question:** Is this truly a backward-compatible change?

**Hint:** Compatibility cannot be assumed from "optional field" alone; contract compatibility depends on how consumers parse payloads. Provider/consumer verification must cover strict parsers.

### Exercise E — Amount mismatch

Order emits `totalAmount: 100.50`; Finance interprets it as VND while Payment interprets it as USD.

**Question:** What metadata is missing?

**Hint:** Currency, unit, decimal precision/scale, rounding rules, and amount semantics. Contracts must define these consistently and tests must verify them.

### Exercise F — Right to erasure

Privacy requests deleting a customer; Customer DB deletes the row, yet Search Index and Notification contact cache still hold PII.

**Question:** What needs fixing in the data map and workflow?

**Hint:** Declare all replicas, retention, and deletion consumers; implement idempotent propagation, completion confirmations, DLQ handling, and backup policies.

### Exercise G — Retries creating duplicate records

Order's call to Payment times out; Payment already committed, but the client retries against another instance, creating a second authorization.

**Question:** How does ownership clarify the solution?

**Hint:** Payment owns payment authorization; idempotency keys/unique constraints must be enforced at the Payment SoR. Order must not edit Payment DB directly, but reconcile through the Payment API.

### Exercise H — Analytics differing from production data

Finance reports 1,200 in revenue, while the Payment ledger shows only 1,000 settled. The cause may be that the report includes pending transactions.

**Question:** Where should you trace this?

**Hint:** Follow lineage from the report back to the curated dataset, transformations, Payment ledger, and refund/settlement semantics. Fix the definition/transform and backfill—never alter real transactions to match a report.

### Exercise I — Ownership gap

A `CustomerTierUpdated` topic is published by both the legacy monolith and Customer Service during migration.

**Question:** What needs to be decided?

**Hint:** Designate the authoritative writer per phase, define ID/version/ordering, prevent uncontrolled dual writers, establish a cutover procedure, and ensure consumers know the trusted source.

### Exercise J — Data product

Marketing wants a dataset of "customers likely to make a second purchase" built from Orders, Catalog, and Customer.

**Question:** Who is the owner?

**Hint:** Each domain retains ownership of source data; the data product / Marketing Analytics team owns the derived dataset logic, data quality, classification, purpose, privacy, and lineage.

## 44. Data Governance Implementation Checklist

### Ownership and architecture

- [ ] Every critical business dataset has a clear authoritative service/domain.
- [ ] Business owner, technical owner, and steward (or equivalent roles) are assigned.
- [ ] No uncontrolled dual writers exist for the same authoritative state.
- [ ] Consumers are cataloged with explicit purposes and contracts.
- [ ] DB schemas and access permissions respect ownership boundaries.
- [ ] Snapshots, projections, caches, and warehouses are distinguished from source data.
- [ ] The map shows regions/AZs/tenants where they affect access or DR.

### Flows and contracts

- [ ] API/event/CDC/batch flows specify direction, version, owner, and protocol.
- [ ] Field semantics clarify units, timezones, nullability, enums, and state transitions.
- [ ] Producer/consumer contract verification is in place for critical changes.
- [ ] Outbox or reliable publishing mechanism is designed where needed.
- [ ] Consumers are idempotent with out-of-order/duplicate handling policies.
- [ ] Freshness/lag targets and projection rebuild runbooks exist.
- [ ] Data lineage is documented for critical KPIs and sensitive fields.

### Security and lifecycle

- [ ] Classification applied at dataset and sensitive-field levels.
- [ ] IAM/least privilege, authn/authz, and tenant isolation are tested.
- [ ] Event payloads enforce data minimization; no widespread secrets/PII.
- [ ] Policies cover retention, deletion/erasure, pseudonymization, and legal hold.
- [ ] Logs, search indexes, caches, backups, and exports are included in the data map.
- [ ] Audit trails exist for corrections, exports, and permission changes.
- [ ] Data residency and external processors are documented where applicable.

### Quality and operations

- [ ] Data quality rules cover accuracy/completeness/uniqueness/freshness.
- [ ] Reconciliation runs between SoR and derived datasets for critical values.
- [ ] Dashboards monitor outbox, consumer lag/DLQ, and projection freshness.
- [ ] Runbooks exist for fixing inconsistent data and running replay/backfill.
- [ ] Owners/escalations exist for data incidents and ownership gaps.
- [ ] Backup/restore, RTO/RPO, and projection rebuilds are tested.
- [ ] Metadata is reviewed whenever code, schemas, or ownership change.

## 45. Summary

In microservices, **data can live in many places, but authority over the canonical value must remain unambiguous**. Mapping data and responsible services separates three concerns that are often conflated:

1. **Who owns the meaning and write authority of source data?** — Data owner, bounded context, authoritative service.
2. **Where is data transported, copied, and transformed?** — APIs/events/CDC/ETL, projections, caches, and data lineage.
3. **Who safeguards data quality, security, and lifecycle?** — Service owner, steward, privacy/security, consumer responsibilities, and data governance.

An effective map covers **entities/attributes, SoRs, readers/writers, contracts, storage locations, lineage, freshness, ownership, and retention**. It is verified against code, runtime evidence, and change reviews. When data diverges, the map guides investigation from the authoritative source down to copies and identifies the right place for correction; when schemas change or erasure is requested, it uncovers the full downstream impact.

**Principle to remember:** *a piece of data may have many copies serving many needs; every business decision about its canonical value must have clear accountability, and every copy must know where it came from, when it updates, what it is used for, and how it will be corrected or deleted.*
