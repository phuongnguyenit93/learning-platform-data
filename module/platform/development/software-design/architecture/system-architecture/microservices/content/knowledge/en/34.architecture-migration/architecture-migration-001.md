# Assessing the Current Architecture, Databases, and Change Flow

## 1. Why Assess Before Migrating an Architecture?

When a microservices system has been operating for several years, the initial architecture diagram often no longer reflects reality. A service may have had an extra worker split out, a database may be accessed by multiple applications, an old API may still be used by a consumer nobody remembers, and a change flow that seems to deploy only one service may actually require coordination across multiple teams.

If migration starts from an outdated diagram or the assumptions of a few individuals, the team may:
- Miss dependencies and disrupt business workflows.
- Split a service while accidentally moving data that multiple applications write to concurrently.
- Choose the wrong transaction or aggregate boundaries.
- Create migrations incompatible with running application versions.
- Underestimate synchronization, cutover, and rollback time.
- Lose traceability because logs, events, and data lack unified identifiers.
- Introduce new platforms or technologies when the root cause lies in ownership, release processes, or data.

**Current-state architecture assessment** is the activity of collecting, cross-checking, and documenting evidence about how a system is currently built, connected, stored, deployed, and changed. The results must show **what exists, how it works, who owns it, where the risks are, and the confidence level of each conclusion**.

This lesson focuses on three interconnected dimensions:
1. **Architecture:** components, service boundaries, communication, dependencies, runtime, and infrastructure.
2. **Databases:** data sources, schemas, ownership, access, transactions, migrations, replication, and backups.
3. **Change flow:** from requirements to code, testing, release, migration, deployment, observability, and rollback handling.

Current-state assessment is the foundation for migration decisions, not a step to rubber-stamp a pre-selected target design. The team should record architectural aspects that are already working well, intentional exceptions, and gaps where evidence is still insufficient.

## 2. Goals and Questions to Answer

A sufficiently thorough assessment must help decision-makers answer:

- What business capabilities does the system serve, and which flows are the most critical?
- What applications, services, workers, jobs, gateways, and resources are currently running?
- Who owns each component for code, data, operations, and change decisions?
- Do services communicate via HTTP, gRPC, events, files, or direct database access?
- Do service boundaries align with data ownership and business capabilities?
- Which database is the source of truth for each type of data? Are any tables read/written by multiple services?
- Which databases, brokers, and external providers does a business transaction pass through?
- In what order are schema, API, event, and configuration changes released?
- To what extent can components be independently deployed, independently rolled back, and data recovered?
- Where do bottlenecks as well as security, operational, performance, and organizational risks lie?
- Which conclusions have been verified, and which are merely hypotheses?

The **assessment scope** should be clearly defined before collecting data. For example, assessing an entire commerce platform may be too broad; the first phase might be limited to the checkout flow from the moment a user confirms the cart until the order is created, paid, and inventory is reserved. The scope must specify systems, environments, data time ranges, and out-of-scope components.

## 3. Evidence-Based Assessment Principles

### 3.1. Distinguish Declared Architecture from Running Architecture

There are at least four types of evidence:

| Evidence type | Examples | What it proves |
| --- | --- | --- |
| Declared | README, C4 diagram, ADR, API spec | Documented design or intent |
| Source code | Repository, dependencies, SQL, config | Behavior implemented in code |
| Runtime | Traces, network flows, Kubernetes, DB sessions | What is actually running at the time of observation |
| Operational | Pipelines, incidents, change tickets, runbooks | How the system is changed and handled in practice |

A diagram stating that order-service only calls inventory-service is not enough if traces show order-service also directly queries the inventory table. An OpenAPI file may be older than the production endpoint. A pipeline containing a migration step does not guarantee every deployment follows the same path.

When sources differ, record the discrepancy instead of arbitrarily picking the convenient source. State the observation timestamp, environment, and verification method.

### 3.2. Do Not Infer from Names

The name `customer-service` does not prove the service owns customer data. The name `shared-db` does not prove the database is shared by design. One repository can contain multiple deployable units; one deployment can run multiple processes or sidecars.

Everything must be verified through code, schemas, queries, deployments, and accountable owners.

### 3.3. Do Not Turn Assessment into Redesign

During the current-state phase, the goal is to describe **what exists and where problems are proven**. Potential options or open decisions can be noted, but do not silently change running architecture, schemas, or processes. Modifying production during assessment can invalidate the baseline and increase risk.

### 3.4. Record Confidence Levels and Gaps

Each conclusion should include:
- Evidence and source.
- Observed environment/scope.
- Date or commit/release inspected.
- Confirmer if applicable.
- Confidence level: verified, partially evidenced, hypothesis, unknown.
- Impact if the hypothesis is wrong.
- Next steps to verify.

Do not use the word "certain" for a conclusion based solely on a single code grep or a single interview.

## 4. Define Business Scope and Critical Flows

Start from **business capabilities** and user journeys rather than merely listing repositories. For example, an e-commerce platform includes:
- Product search and browsing.
- Pricing and promotion management.
- Cart and checkout.
- Inventory reservation.
- Payment.
- Order processing, shipping, and refunds.
- Notifications.
- Reconciliation and reporting.

Select representative flows by criticality, frequency, and risk. A checkout flow may involve multiple synchronous calls and asynchronous events; a reporting flow may be a nightly batch job. Assessing only a single CRUD API will miss coupling through events, jobs, or derived data.

### 4.1. Define Start and End Points

For each flow, record:
- Initiating actor or system.
- First request/event.
- Business outcome considered complete.
- Intermediate states.
- Side effects such as charging payment, reserving stock, or sending notifications.
- Failure conditions, retries, and compensation.
- Relevant SLI/SLOs if already defined.

For instance, `POST /checkout` returning HTTP 202 does not mean the order is complete. It must be traced until the order is created, payment is confirmed, or the saga completes according to the business definition.

### 4.2. Select Flows by Risk

Prioritize assessing:
- Flows that create/write critical data.
- Flows involving payments, access permissions, or sensitive data.
- Flows spanning many services and external providers.
- Flows with frequent incidents.
- Flows with complex deployments/migrations.
- Flows the team plans to split or replace.

It is not necessary to assess every edge case in the first pass. Document coverage boundaries so readers do not mistake a few flows for the entire system.

## 5. Technical Component Inventory

A useful inventory includes:

| Category | Objects to find | Information to record |
| --- | --- | --- |
| Entry point | Web/mobile API, gateway, ingress, webhook | Owner, route, auth, traffic, environment |
| Service | HTTP/gRPC application, worker | Purpose, repository, runtime, team, deployment |
| Scheduled job | Cron, batch, data pipeline | Schedule, trigger, idempotency, output |
| Event infrastructure | Broker, topic, queue, consumer group | Producer, consumer, schema, retention, lag |
| Data store | SQL/NoSQL, cache, search, object store | Owner, schema, access, backup, retention |
| Platform | Kubernetes, service mesh, DNS, IAM | Team, policy, shared dependency |
| External system | Payment, email, identity, logistics | Contract, quota, timeout, fallback |
| Delivery | CI, CD, registry, GitOps | Build, test, release, migration, rollback |
| Observability | Logs, metrics, traces, alerting | Coverage, retention, owner, dashboard |

Each object should have a stable identifier and lifecycle status. Specify the environment: dev/test/staging/production, region, cluster, namespace. Avoid collapsing all deployments of the same service into a single indistinguishable record.

### 5.1. Discover from Multiple Sources

- SCM/repository inventory and build files.
- Dockerfiles, Helm charts, Kubernetes manifests, Terraform/IaC.
- CI/CD pipelines and release history.
- API gateway routes, service mesh, DNS, and network policies.
- Database catalogs, schemas, grants, query logs.
- Broker topics, consumer groups, schema registry.
- Observability dashboards, traces, alerts, and incidents.
- Team directory, on-call schedules, ownership catalog.
- Interviews with service owners, platform, DBA, SRE, and product.

Do not use a single source for the entire inventory. Runtime inventory may show temporary workloads while missing business purpose; repository scans may show retired services.

## 6. Map the Current-State Architecture

Use multiple levels of abstraction instead of one massive diagram.

### 6.1. System Context

Show:
- Users/actors.
- The system under assessment.
- External systems/providers.
- Key trust boundaries.
- High-level data/business activity flows.

### 6.2. Container/Component View

Show applications/services, workers, gateways, databases, brokers, caches, and communication paths. Indicate protocol, call direction, sync/async, and environment.

### 6.3. Deployment/Runtime View

Show clusters, regions, namespaces, replicas, load balancers, database topology, and shared infrastructure. Distinguish logical components from concrete deployments.

Example illustrative current-state diagram:

~~~mermaid
flowchart LR
    U[Web / Mobile] --> GW[API Gateway]
    GW --> O[order-service]
    O --> I[inventory-service]
    O --> P[payment-service]
    O --> DB[(orders DB)]
    I --> IDB[(inventory DB)]
    P --> PDB[(payment DB)]
    O --> B[(Kafka)]
    B --> N[notification-worker]
    N --> X[Email/SMS provider]
~~~

This diagram is only a template, not an assertion about a real system. During assessment, every arrow must have evidence: route config, code call, trace, event schema, or owner confirmation.

### 6.4. Explicitly Mark Unknowns

If a connection has not been verified, draw a dashed line and label it `unverified`. Do not fill gaps with speculative arrows just to make the diagram look complete.

### 6.5. Define a Consistent Notation

For example:
- Solid arrow: synchronous call.
- Dashed arrow: event/message.
- Double border: external provider.
- Cylinder: datastore.
- Color labels/legend: production, staging, shared platform.
- Question mark: unverified dependency.

The legend must be clear; do not rely solely on color because documentation may be printed or viewed in monochrome.

## 7. Assess Microservice Boundaries and Ownership

Current service boundaries may be based on domain, team, monolith-splitting history, or technical constraints. They must be verified against data and behavior.

For each service, record:
- Business capabilities and main use cases.
- Aggregates/entities it owns.
- Tables/databases it writes to.
- APIs/events it provides and consumes.
- Services permitted to call or query its data.
- Team responsible for code, schema, and production.
- Release conditions and mandatory dependencies.
- Features that can degrade when dependencies fail.

### 7.1. Signs of Unclear Boundaries

- Multiple services write to the same business table.
- A service directly accesses another service's database.
- A service acts merely as a proxy without clear ownership or logic.
- Deploying one service forces deploying multiple consumers simultaneously.
- A schema change requires editing multiple repositories.
- Business logic is duplicated across places and yields inconsistent results.
- Teams cannot determine who bears final accountability when data is wrong.
- A shared library contains frequently changing domain logic, creating release coupling.

These are signals to investigate, not automatic conclusions that services must be merged or split. Valid reasons may exist, such as read models, temporary migrations, or contractually shared bounded contexts.

### 7.2. Service–Data Ownership Matrix

| Service | Database/schema | Read | Write | Data owner | Notes |
| --- | --- | --- | --- | --- | --- |
| order-service | orders | Yes | Yes | Order team | Order source of truth |
| checkout-service | orders | Yes | Yes? | Unclear | Need to verify write permissions |
| reporting-worker | orders replica | Yes | No | Order team | Read-only/reporting |
| payment-service | payments | Yes | Yes | Payment team | Independent of order DB |

The rows above are illustrative examples only. In a real assessment, check DB grants, query logs, stored procedures, ORM mappings, and code paths. This mapping table often reveals data coupling more clearly than a pure service diagram.

## 8. Assess Communication and Dependencies

### 8.1. Synchronous Communication

For HTTP/gRPC, record:
- Caller and callee.
- API/operation.
- AuthN/AuthZ.
- Timeout/deadline.
- Retry, backoff, circuit breaker.
- Payload/response size.
- Traffic rate, p95/p99, error rate.
- Version compatibility.
- Criticality: mandatory or optional.
- Fallback/degraded behavior.

A call may lie on the checkout critical path even if its baseline takes only 20 ms; if it fails, the entire transaction cannot complete. Distinguish average latency from tail latency, and examine retry amplification.

### 8.2. Asynchronous Communication

For brokers/events, record:
- Producer and event owner.
- Topic/queue, partitions, retention.
- Schema/version and compatibility policy.
- Consumer group and owner.
- Delivery semantics, retry, DLQ.
- Ordering scope and idempotency.
- Consumer lag, processing time, event age.
- Replay/backfill process.
- Data classification and retention.

Publishing an event does not mean consumers have processed it. A business flow may conclude after an event chain; completion conditions and reconciliation capabilities must be identified.

### 8.3. Hidden Coupling

Some coupling does not appear in the API graph:
- Shared database schemas.
- Shared Redis key namespaces.
- Shared object storage prefixes for writes.
- Consuming the same topic without a contract.
- Shared config tables or feature flags.
- Shared IAM roles/secrets.
- Shared libraries containing business logic.
- Shared batch files or SFTP.
- Triggering each other via cron/job schedulers.

The assessment must cover these paths, because decoupling APIs while missing data/event/identity coupling will not achieve independence.

## 9. Assess Databases: Inventory First, Evaluate Later

For each database or datastore, build a profile:
- Engine and version.
- Environment/region/cluster/instance.
- Database/schema/table count and storage size.
- Technical owner and business owner.
- Data classification, residency, retention.
- Read/write clients and service accounts.
- Connection pools, max connections, workload.
- Backup, PITR, replication, failover.
- Migration tool and schema version.
- Encryption, key management, and access audit.
- Monitoring, slow queries, locks/deadlocks.
- Restore/DR test and most recent result.

Do not just list database servers. One service may use multiple schemas, read replicas, Redis, search indices, and object storage; one database cluster may hold data from multiple bounded contexts.

### 9.1. Datastore Classification

| Type | Common purpose | What to assess |
| --- | --- | --- |
| Relational DB | Transactions and relational data | Schema, FKs, isolation, locks, migrations |
| Document DB | Flexible aggregates/documents | Document ownership, indexes, consistency |
| Key-value/cache | Caching, sessions, lookups | TTL, invalidation, persistence, key ownership |
| Search engine | Full-text, filtering | Source data, indexing lag, reindexing |
| Message broker | Events/jobs | Retention, ordering, replay, consumer offsets |
| Object storage | Files, artifacts, exports | Access, lifecycle, versioning, backup |
| Data warehouse | Analytics/reporting | ETL lineage, freshness, cross-domain access |
| Vector store | Embeddings/retrieval | Tenant filtering, provenance, deletion, rebuild |

### 9.2. Distinguish Source of Truth from Derived Copies

For each data type, record:
- System of record.
- Read replicas.
- Caches.
- Search projections.
- Analytics copies.
- Event logs.
- Exports/backups.

A search index may be a read model rebuilt from the source; an export file may become stored data with retention obligations. Do not label every copy a "deletable cache" if business processes depend on it.

## 10. Reading Schemas and Data Relationships

Schema assessment aims to understand **how the business model is stored** and which services have the authority to modify it.

### 10.1. Entities, Keys, and Relationships

For each important table, record:
- Primary key and identifier type.
- Foreign keys and relationships.
- Unique constraints.
- Nullable/default/check constraints.
- Indexes and partitions.
- Created/updated timestamps, version columns.
- Soft-delete/status/lifecycle columns.
- Tenant/customer scope if multi-tenant.
- Data classification and retention.

Do not draw conclusions solely from an auto-generated ERD. Cross-check the schema against actual queries and application logic. A foreign key may not exist even though code assumes the relationship; a `status` column may hold undocumented values.

### 10.2. Composite Keys and Ownership

If data is multi-tenant, determine whether the tenant key is included in PK/FK/indexes or enforced only at the application layer. If an order from tenant A can reference a customer from tenant B due to missing composite constraints, that is both a data integrity and authorization risk.

### 10.3. Denormalization and Duplicated Data

Record:
- Fields copied from other services.
- Data snapshots taken at transaction time.
- Counters/materialized aggregates.
- Search documents.
- Cache values.
- Event payloads containing projections.
- Synchronization and drift-detection processes.

Duplicated data is not inherently wrong. A price snapshot at order placement is necessary to preserve transaction history; the question is who is responsible and whether update/reconciliation rules are clear.

### 10.4. Constraints and Integrity

Evaluate where integrity is enforced:
- Database constraints.
- Application validation.
- Domain event contracts.
- Batch reconciliation.
- Manual operations.

If all constraints live only in application code while multiple services write to the DB, the risk of data corruption increases. If overly tight constraints complicate online migrations, document the trade-off and rollout plan rather than arbitrarily dropping constraints.

## 11. Assess Queries and Workloads

A clean schema does not prove the database can handle the load. Select critical queries by business flow:
- High-traffic queries.
- Queries with high p95/p99 latency.
- Queries scanning or sorting many rows.
- Queries running inside long transactions.
- Queries frequently timing out or locking.
- Reporting or batch queries that may cause noisy neighbor effects.
- Queries invoked across multiple services.

Collect:
- Execution plans and index usage.
- Estimated vs. actual rows.
- Buffer/cache hits and disk reads.
- CPU, I/O, lock waits.
- Active/idle/pending connection pool stats.
- Transaction duration.
- Deadlocks/retries.
- Query frequency and peak windows.
- Payload size and pagination.

Do not run heavy exploratory queries on production without assessing impact and permissions. Use read replicas, snapshots, or safe query plans where appropriate. If `EXPLAIN ANALYZE` executes the query, understand its side effects and resource costs; never run it arbitrarily on write statements.

### 11.1. Distinguish Causes of Slowness

| Symptom | Investigation direction |
| --- | --- |
| High DB CPU | Query plans, scans, joins, concurrency, missing/unused indexes |
| Rising pending connections | Pool sizing, leaks, long transactions, DB connection caps |
| High lock waits | Transaction overlap, hot rows, DDL, lock ordering |
| High I/O latency | Storage, checkpoints, index bloat, large scans |
| Fast queries but slow API | Network, thread pools, serialization, downstream calls |
| Rising replica lag | Write rate, replication bandwidth, long transactions |
| Rapid storage growth | Retention, indexes, duplicated data, audit/log volume |

Do not tune pool sizes or add indexes based on a single dashboard panel. Correlate API traces with DB metrics to identify the real bottleneck.

## 12. Transaction Boundaries and Data Consistency

A business transaction may write to multiple tables in one database, or span multiple services/databases. The assessment must explicitly record:
- Where transactions start and end.
- Isolation levels and locking strategies.
- Whether optimistic/pessimistic concurrency is used.
- At which steps idempotency keys are used.
- Whether outbox/inbox patterns exist.
- Whether distributed transactions/2PC are used.
- How sagas/compensation are designed.
- When a step fails, which state is committed and which is not.

### 12.1. Checkout Example

~~~text
Client
  → checkout-service
  → pricing-service: verify price
  → inventory-service: reserve stock
  → payment-service: authorize
  → order-service: create order
  → Kafka: OrderCreated
  → notification-worker
~~~

This is an illustrative flow. During an actual assessment, determine the real order, whether calls are synchronous or asynchronous, which database each operation commits to, and the completion conditions.

If inventory reservation succeeds but payment fails, does the system release the reservation? If payment authorization succeeds but the order DB times out, can retries double-charge? If notification events are delivered twice, are consumers idempotent? These are questions of transaction semantics and recovery that cannot be answered by an API diagram alone.

### 12.2. Transactional Outbox and Event Consistency

If a service commits to the DB and publishes an event separately, there is a vulnerability window:
- DB commit succeeds but publishing fails.
- Event publishing succeeds but DB rolls back.
- Worker republishes the event causing duplicates.

An outbox writes the event in the same transaction as the business record, and a relay publishes it after commit. Assess the outbox table, polling/CDC, retries, idempotency, and event ordering. Do not assume "Kafka exactly-once" solves transactions across databases and all external side effects.

## 13. Data Ownership and Cross-Database Access

In microservices, the goal is usually for each service to own its business data. The current state may look different:
- Multiple services query the same schema.
- One service writes to tables created by another service.
- A shared database holds multiple domains.
- Stored procedures are called by multiple applications.
- A reporting service queries OLTP directly.
- Batch jobs update data outside the service owner.

Build a **service × database/schema/table × operation** matrix:
- Read.
- Insert.
- Update.
- Delete.
- DDL/migration.
- Export/restore.
- Admin access.

Distinguish database-granted permissions from actual runtime behavior. A service account having `UPDATE` privileges across an entire schema does not prove code uses that permission, but it represents the blast radius if credentials leak. Query logs show actual accesses but may not capture rarely executed code paths.

### 13.1. Signs of Data Coupling

- Service A needs to know Service B's internal table structure.
- B changes a column and A must be deployed immediately.
- Two services jointly own a status field.
- One batch job updates tables across multiple domains.
- A business transaction relies on a shared DB lock.
- Multiple applications share the same stored procedure.
- One domain cannot be restored without affecting another domain.

Record the level of certainty: verified, frequency, affected business flows, and change impact. Do not conclude a database must be split solely because multiple schemas share one instance; decisions must weigh consistency, operations, and cost.

## 14. Current Migrations and Schema Changes

Migrations are where data architecture and release processes meet. Identify:
- Tools (Flyway, Liquibase, custom migration scripts).
- Whether migrations run during build, deployment, or a separate job.
- Who holds production DDL privileges.
- Where migration versions are stored.
- Whether locks/serialization prevent two pipelines from running concurrently.
- Whether migrations are safely idempotent/repeatable.
- Whether backups/PITR are taken before destructive changes.
- Whether tests run against realistic data volumes.
- Whether expand, backfill, cutover, and contract phases are separated.
- Whether code rollbacks remain compatible with the new schema.

### 14.1. Expand–Migrate–Contract

A compatible process when old and new app versions run concurrently:
1. **Expand:** add columns/tables/indexes in a backward-compatible way.
2. Deploy new code capable of reading/writing both old and new structures as needed.
3. **Migrate/backfill:** migrate data in batches, measure progress, and validate.
4. Switch readers/writers to the new structure.
5. Wait until all old consumers stop accessing the old structure.
6. **Contract:** drop old columns/tables once verified safe.

Do not combine dropping a column and deploying new code in the same release if old instances are still running. A committed migration may be irreversible; rolling back the application does not automatically roll back the data.

### 14.2. Online Migrations and Lock Risks

Assess:
- Whether DDL locks tables.
- Index build duration.
- Table size and write rate.
- Lock timeout/statement timeout settings.
- Replication lag.
- Disk headroom.
- Whether backfills include throttling and checkpoints.
- Whether migrations can resume after a crash.

A staging environment with little data may finish a migration in 2 seconds, while production with billions of rows could lock for minutes. Benchmark on a representative-sized snapshot and check engine/version-specific behavior.

## 15. Current Change Flow from Request to Production

Do not just read CI files. Trace an actual change end-to-end, such as adding an API field:
1. Business request/ticket is created.
2. Owner and service scope are identified.
3. ADR or design is reviewed if architecture is affected.
4. Code/contract/schema is modified in the repository.
5. Pull request and reviewer approvals.
6. CI runs linting, unit, integration, contract, and security scans.
7. Artifact is built and signed/identified by digest.
8. Migration is generated and executed in order.
9. CD deploys to staging and verifies.
10. Production approval/release gate.
11. Canary/rolling/blue-green rollout.
12. Post-deploy metrics/alerts monitoring.
13. Rollback/roll-forward if errors occur.
14. Change record, release notes, and documentation are updated.

For each step, record **owner, tooling system, input/output, gates, duration, common failures, and evidence**. Compare the documented process against several real releases, including hotfixes and emergency changes.

### 15.1. Change Flow Matrix

| Stage | Input | Output | Responsible person/team | Evidence |
| --- | --- | --- | --- | --- |
| Request | Business need/incident | Scope/priority | Product + service owner | Ticket |
| Design | Scope, dependencies | ADR/contract | Architect/service team | Design review |
| Implement | Source/schema/spec | Commit/PR | Developer | Git history |
| Verify | Commit | Test/scan results | CI + reviewers | Pipeline run |
| Build | Source + toolchain | Artifact digest | CI identity | Build provenance |
| Migrate | Schema change | New compatible schema | DB/service owner | Migration record |
| Release | Artifact/config | Deployment | CD/release owner | Deployment event |
| Observe | Running workload | SLO/health result | On-call/SRE | Dashboard/alert |
| Close | Outcome | Release record/notes | Service owner | Change record |

### 15.2. Distinguish Code Changes, Config Changes, and Data Changes

A deployment may keep the image unchanged while modifying feature flags, secrets, routes, or resource limits. A migration may alter data even before code is deployed. The assessment must separately track:
- Code/artifact revision.
- Configuration revision.
- Database schema/data migration version.
- Infrastructure revision.
- Feature flag state.
- Release approval and deployment time.

Recording only the service's Git SHA makes it impossible to accurately reconstruct the full system state at the time of an incident.

## 16. Analyzing Change History and Release Frequency

Use 3–6 months of data (or an appropriate window) to examine:
- Deployment frequency per service.
- Lead time from merge to production.
- Change failure rate.
- Time to restore after a deployment incident.
- Hotfix/emergency change frequency.
- Migration failures and rollbacks.
- Number of services requiring coordination in a single release.
- Wait time for approvals/manual steps.
- Release windows and freeze periods.
- Failure distribution by change type.

These metrics are commonly associated with DORA/engineering effectiveness, but should not be used to rank teams without context. A service with few deploys may reflect a stable domain or an overly heavy process; examine lead time, risk, and business context.

### 16.1. Finding Coupling in Releases

Does a change in order-service force payment-service and inventory-service to deploy simultaneously? If so, is the reason:
- Breaking API contract?
- Shared database schema?
- Event schema incompatibility?
- Shared library?
- Config flag changed simultaneously?
- Non-backward-compatible migration?

Record the specific dependency causing synchronized releases. Do not merely count repositories in a release train; identify the technical constraint forcing them to move together.

## 17. Assess Testing and Release Gates

Inspect test layers:
- Unit tests and domain tests.
- Integration tests against real databases/brokers or test containers.
- Contract tests between producers/consumers.
- End-to-end business flow tests.
- Performance/load tests.
- Security/dependency/container scans.
- Migration tests on representative data.
- Post-deploy smoke tests.
- Canary analysis and SLO guardrails.

Record which tests are automated, which are manual, execution time, flaky rates, environments, and coverage. **Having a test suite does not mean the right risks are tested.** For example, unit tests may miss a missing tenant predicate or duplicate event handling in a consumer.

### 17.1. Current Release Gates

A table can record:
- Mandatory condition.
- Evaluation tool.
- Authorized bypass approver.
- Bypass audit trail.
- Behavior when the tool is unavailable.
- Rollback/roll-forward criteria.

If a production release depends on a single approver who is on leave, that is a process risk. If security scans only run on the main branch after deployment, that is a protection gap that must be clearly documented.

## 18. Observability and Change Traceability

To correlate changes with impact, assess:
- Do traces correlate across gateways, services, and brokers?
- Do metrics include service, environment, and version labels?
- Do logs have structured fields and request/job IDs?
- Do release markers appear on dashboards?
- Are alerts linked to owners/runbooks?
- Is retention sufficient for post-incident analysis?
- Are client, service, and dependency errors distinguished?
- Are there business metrics for business outcomes?

A service with local logs but no central collection will be difficult to investigate after pod restarts. Trace sampling may miss rare but severe requests; combine metrics, logs, and audits.

### 18.1. Linking Change Records to Runtime

A release record should include:
- Service ID.
- Commit SHA.
- Image digest.
- Config/infra revision.
- Migration version.
- Environment/region.
- Deployment time.
- Approver/automation identity.
- Test/scan evidence.
- Outcome and incident links if any.

Do not rely solely on mutable image tags. Artifact digests and config revisions allow exact comparison of what is running.

## 19. Assess Security and Access Controls

Key questions:
- How are service identities and user identities distinguished?
- What permissions do service accounts hold on DBs, brokers, and object storage?
- Are credentials shared across multiple services?
- Where are secrets stored and rotated?
- Does the database enforce RLS/tenant isolation or rely on app-only guards?
- Is network egress restricted?
- Do PII, payment data, or secrets appear in logs or events?
- Do migration/admin accounts have overly broad privileges?
- Is access and privileged operation auditing enabled?
- How are dependencies/libraries and base images managed?

An assessment does not require copying secrets or personal data into the report. Record only references, permission types, scopes, and findings at a safe abstraction level. Do not export query results containing PII unnecessarily; use schema metadata or sanitized data.

### 19.1. Data Lineage and Sensitive Data Flows

Map the path of data from ingestion:
- API/webhook/file.
- Processing service.
- Databases and caches.
- Event broker.
- Search/analytics.
- Exports and third-party providers.
- Logs/traces/backups.

For sensitive data, record purpose, classification, retention, encryption, access owner, region, and deletion path. A field deleted from the database may still persist in event archives or data warehouses.

## 20. Measure Performance and Capacity Baselines

An architecture assessment should not stop at topology. Establish baselines for:
- Requests/second and business throughput.
- p50/p95/p99 latency by route.
- Error/timeout/retry rates.
- CPU, memory, GC, thread pools.
- DB connections, query latency, locks, I/O.
- Broker arrival/processing rates, lag, and event age.
- Cache hits/misses/staleness.
- Network egress/latency and external quotas.
- Replica counts, autoscaling behavior, and resource requests/limits.

Record peak hours, traffic mix, and measurement conditions. Do not compare p95 between two environments with different traffic mixes or datasets and conclude an architecture change made it faster.

### 20.1. Capacity and Noisy Neighbors

For services sharing databases/clusters, identify resource-hogging tenants or workloads. Record:
- Top queries/workloads.
- Pool usage and max connections.
- Queue depth per consumer.
- Node/database CPU and I/O.
- Quotas/rate limits.
- Scalability behavior when a dependency degrades.

A service with low CPU but high latency may be waiting on the database or network. Traces are needed to identify the critical path.

## 21. Stakeholder Interviews and Assessment Workshops

Interviews should supplement evidence, not replace technical inspection.

### 21.1. Groups to Include

- Product/business owners: business flows, criticality, disruption tolerance.
- Service owners/developers: code, domain, APIs, events, data ownership.
- DBAs/data engineers: schemas, queries, migrations, backup/restore.
- Platform/SRE: deployment, networking, observability, on-call, capacity.
- Security/privacy: identity, data classification, compliance.
- QA/test engineers: test coverage, environments, regression.
- Support/operations: incident patterns, manual interventions, pain points.

### 21.2. Service Owner Interview Questions

1. Which use cases is this service responsible for?
2. Which data does the service own, and who else writes to it?
3. Which APIs/events are public contracts?
4. Which dependencies are mandatory, and which have fallbacks?
5. Which components does a critical request traverse?
6. When the database or broker fails, what is the current behavior?
7. How are schema/API changes released?
8. Who is on-call, and which runbooks are currently used?
9. What was the most recent incident, its root cause, and lessons learned?
10. If a rollback is needed, what cannot be reversed?
11. Which parts of the current diagram are no longer accurate?
12. Which conclusions can be verified via traces, queries, or pipelines?

### 21.3. How to Record Workshop Findings

Attach to each finding:
- Clear statement.
- Confirmer/role.
- Evidence link or source.
- Confidence level.
- Disagreements between parties.
- Follow-up owner and due date.
- Verified scope.

If Team A claims their service owns the orders table while the DBA says checkout-service also updates it, do not immediately declare one side "right." Record the discrepancy and inspect permissions/query history.

## 22. Assessing Risk and Impact

Findings should be classified by **impact × likelihood × detectability** or an organization-approved risk-scoring method. Avoid assigning false precision scores when data is lacking.

Example risk register:

| Finding | Impact | Likelihood | Evidence | Remediation priority |
| --- | --- | --- | --- | --- |
| Multiple services write to orders table | Data corruption, hard migrations | Medium/high depending on frequency | DB grants + query logs | High |
| No owner for consumer | Prolonged incidents, contract breaks | Ongoing/unclear | Catalog missing owner | High |
| Non-idempotent payment retry | Duplicate charges | Low/medium but high impact | Code + test gap | Very high |
| Migration drops column in same release | Downtime/rollback failure | Per release | Pipeline + migration | High |
| Dashboard lacks version labels | Slow triage | High during incidents | Dashboard labels | Medium |
| Read replica lag unmeasured | Stale data | Unclear | Missing telemetry | Needs verification |

These rows are illustrative. The assessment must separate **realized risks**, **design weaknesses**, **missing evidence**, and **improvement proposals**.

### 22.1. Severity vs. Priority

Severity describes the impact when an incident occurs. Priority also accounts for timing, cost, remediation capacity, and dependencies within the transformation program. A documentation gap may have low severity but high priority if a DR drill is approaching. A shared DB architecture may have high impact yet cannot be split immediately; it requires a phased roadmap.

## 23. Deliverables of an Assessment

A useful deliverable package typically includes:

1. **Scope & assumptions:** systems, environments, flows, and assessment boundaries.
2. **System inventory:** services, jobs, gateways, datastores, brokers, external dependencies.
3. **Current-state diagrams:** context, container/component, deployment, and data flow.
4. **Service ownership matrix:** teams, data owners, on-call, lifecycle.
5. **API/event dependency map:** interfaces, consumers, versions, contracts.
6. **Database inventory:** engines, schemas, tables, access, workloads, backups.
7. **Data ownership matrix:** read/write/DDL by service and datastore.
8. **Transaction and consistency map:** commit flows, sagas, outbox, idempotency.
9. **Change/release flow:** from PR to production, migration, rollback.
10. **Operational baseline:** SLOs, metrics, capacity, incidents.
11. **Risk and gap register:** findings, evidence, impact, confidence, owner.
12. **Open questions:** unverified items and resolution plan.
13. **Decision log:** agreed and unresolved assessment decisions.
14. **Transformation inputs:** constraints and prerequisites to resolve before choosing a target architecture.

These do not all need to be separate documents. A linked portal or repository works well, provided readers can trace sources and see when data was last updated.

## 24. Current-State Service Profile Template

Markdown template:

~~~markdown
# Service: order-service

## Identity
- Service ID:
- Business domain:
- Purpose:
- Lifecycle:
- Owner team:
- Data owner:
- On-call / escalation:

## Code and delivery
- Repository:
- Runtime / framework:
- Build pipeline:
- Artifact / image digest:
- Deployment environments:
- Release strategy:
- Migration mechanism:
- Rollback constraints:

## Interfaces
- Provided APIs:
- Consumed APIs:
- Published events:
- Consumed events:
- External integrations:

## Data
- Source-of-truth database:
- Schemas / tables owned:
- Other services with read access:
- Other services with write access:
- Cache / search / object storage:
- Transaction boundary:
- Backup / RPO / restore evidence:

## Operations
- SLI / SLO:
- Dashboard:
- Logs / traces:
- Alerts:
- Runbook:
- Capacity baseline:
- Recent incidents:

## Evidence and confidence
- Sources:
- Observed environment:
- Last verified:
- Confirmed facts:
- Assumptions:
- Unknowns:
~~~

Adapt the template to the organization's catalog standards. Never record passwords, tokens, private keys, raw PII, or production snapshots in documentation.

## 25. Database Assessment Template

| Field | Content to fill |
| --- | --- |
| Database ID | Stable identifier |
| Engine/version | PostgreSQL, MySQL, MongoDB... |
| Owner | Service/team responsible for data |
| Infra owner | Team managing engine/cluster |
| Environment/region | Deployment location |
| Schema | List of schemas and versions |
| Tables/entities | Key entities and descriptions |
| Clients | Accessing services/jobs/users/roles |
| Read/write matrix | Operations by client |
| Transaction | Isolation, boundaries, locking |
| Workload | QPS, query latency, storage, connections |
| Backup/replication | Snapshots, PITR, lag, retention |
| Migration | Tool, order, compatibility, approval |
| Security | Grants, encryption, audit, classification |
| Recovery | RTO/RPO, restore tests, owner |
| Evidence | Queries, configs, dashboards, confirmers |

## 26. Change Flow Assessment Template

For a representative change, record:

~~~text
Change ID:
Business reason:
Affected service(s):
Affected database/schema:
Affected API/event:
Code owner/reviewer:
ADR/design review:
Test layers:
Build artifact and digest:
Migration plan and order:
Staging verification:
Production approval:
Deployment strategy:
Observability/rollback:
Result:
Evidence links:
Unknowns / follow-up:
~~~

Select at least:
- A routine release.
- A schema change.
- An API/event change affecting consumers.
- A hotfix or emergency change.
- A rollback/incident if available.

A process assessing only the happy path misses the manual steps and exceptions that usually pose the greatest risk.

## 27. Step-by-Step Evidence Collection Method

**Step 1 — Define scope.** Select business flows, systems, environments, timeframes, and assessment goals. Agree on participants and sensitive-data handling rules.

**Step 2 — Build a preliminary inventory.** Gather repositories, deployments, databases, APIs, events, jobs, and resources from existing sources. Attach sources and timestamps.

**Step 3 — Interview owners.** Confirm business capabilities, ownership, exceptions, and unclear areas.

**Step 4 — Trace runtime flows.** Use traces, gateways, brokers, query logs, and network metadata to verify call paths and data paths in authorized environments.

**Step 5 — Assess databases.** Inspect schemas, grants, queries/workloads, transactions, migrations, replication, and backups.

**Step 6 — Trace real changes.** Pick representative PRs/releases/migrations and follow them from ticket to production, including approvals, gates, and rollbacks.

**Step 7 — Cross-check sources.** Compare diagrams, code, runtime, pipelines, and interviews; record discrepancies.

**Step 8 — Evaluate baselines and risks.** Measure latency, errors, capacity, coupling, data consistency, and operational gaps.

**Step 9 — Validate findings.** Review with owners to avoid misinterpretation; separate facts, hypotheses, and decisions.

**Step 10 — Hand over results.** Deliver diagrams, inventories, ownership matrices, database maps, change flows, risk registers, and open questions with owners.

## 28. Assessment Techniques to Use

### 28.1. Static Analysis and Repository Inspection

Look for:
- Build modules and deployable artifacts.
- Inter-module dependencies.
- REST/gRPC clients, Feign, WebClient, RestTemplate.
- Kafka producers/consumers, listeners, queues.
- ORM entities, repositories, JDBC/SQL, stored procedures.
- Migration scripts and schema versions.
- Config keys, feature flags, secret references.
- Dockerfiles, Helm, Kubernetes, IaC.
- Test classes, contract tests, and CI workflows.

Static scans help identify candidates but may miss dynamic routing, reflection, config injection, dynamically generated SQL, and traffic from services outside the repository.

### 28.2. Runtime Tracing

Distributed traces help reveal actual call graphs, critical paths, retries, and downstream latency. When using tracing:
- Choose a representative window and workload.
- Check sampling rates.
- Include async context propagation.
- Distinguish client/server and parent/child spans.
- Do not sum nested durations incorrectly.
- Protect trace attributes from PII/secrets.

Traces show where requests went, not necessarily every rarely used path or batch jobs running outside the observation window.

### 28.3. Database Metadata and Query Telemetry

Can utilize:
- System catalogs/information schema.
- Grants/roles and ownership.
- Migration history.
- Query statistics.
- Slow query logs.
- Connection/lock metrics.
- Replication status.
- Backup catalogs and restore records.

Access privileges must be appropriate; avoid running full table scans or unnecessarily exporting production data.

### 28.4. CI/CD and Git History

Cross-check:
- Commits, PRs, reviewers, branch policies.
- Pipeline definitions and run histories.
- Artifact digests.
- Deploy events and environments.
- Migration executions.
- Approvals, exceptions, and manual actions.
- Rollback/roll-forward records.

A pipeline file shows what is configured; run history shows how it was actually executed.

## 29. Common Mistakes During Assessment

1. **Reading only design docs:** misses runtime drift and manual operations.
2. **Only grepping repositories:** misses traffic from external clients, jobs, and dynamic config.
3. **Interviewing only one architect:** misses exceptions that on-call engineers and DBAs handle daily.
4. **Omitting timestamps:** comparing this week's trace against last year's diagram without noticing drift.
5. **Treating the database server as the data owner:** failing to identify which service holds business accountability.
6. **Only listing tables:** ignoring queries, grants, triggers, stored procedures, and batch writers.
7. **Skipping events:** missing asynchronous dependencies and replay behavior.
8. **Reviewing only happy-path pipelines:** missing emergency releases, migrations, and rollbacks.
9. **Lumping all issues into technical debt:** failing to distinguish actual risks from optional improvements.
10. **Drawing overly detailed diagrams upfront:** spending time without answering decision questions.
11. **Automating inventory without verifying owners:** producing neat lists with wrong accountability.
12. **Proposing target architecture before understanding current state:** biasing the assessment toward a favored solution.
13. **Putting secrets/PII into evidence:** turning the assessment report into a new leak vector.
14. **Not identifying unknowns:** creating a false sense of certainty.
15. **Failing to review findings with relevant teams:** drawing wrong conclusions about boundaries and processes.

## 30. From Current-State Assessment to Transformation Decisions

Only after gathering evidence should decisions be categorized:
- **Keep as-is:** structure works well, has clear ownership, and meets objectives.
- **Improve in place:** lacking observability, automation, tests, or guardrails.
- **Split boundaries:** data/ownership coupling impedes releases or scaling.
- **Consolidate:** artificially fragmented components that change together and share ownership.
- **Replace:** technology/application is end-of-life or fails requirements.
- **Migrate data:** requires schema, database engine, or ownership changes.
- **Decommission:** components with no remaining consumers or business value.

Each decision needs:
- Current-state evidence.
- Objectives/constraints.
- Expected benefits.
- Risks and costs.
- Dependency/migration sequence.
- Owner and approval.
- Success criteria and rollback/recovery plan.

Not every problem needs a new microservice. A shared database can be improved via ownership, permissions, schema boundaries, and migration processes before physically splitting databases. A slow service may stem from poor queries rather than monolith vs. microservices architecture.

## 31. End-to-End Example: Assessing the Current Order System

Suppose a system has order-service, checkout-service, inventory-service, payment-service, and notification-worker. Documentation diagrams claim each service has its own database. Through assessment, the team discovers:
- order-service writes to the orders table.
- checkout-service also updates the `payment_status` column in orders.
- reporting-worker queries the orders DB directly.
- payment-service publishes the PaymentAuthorized event.
- order-service consumes the event without an explicit idempotency key.
- Migrations for orders DB run when order-service pods start up.
- Checkout pipeline deploys before migrations without checking schema compatibility.
- Dashboards tag only service name, omitting image version.
- The payment escalation runbook links to a retired on-call rotation.

### 31.1. What Was Verified

The read/write matrix and query logs confirm two writers to the orders table. Consumer code confirms payment events have retries. Pipelines and migration scripts confirm DDL executes on the startup path. This is current-state evidence, not merely interview claims.

### 31.2. Risks and Open Questions

- Who is the ultimate owner of `payment_status`?
- Is there transaction/locking logic preventing races between checkout and order?
- Can duplicate events transition state incorrectly?
- When multiple replicas restart, does the migration lock work properly?
- Is code rollback compatible with the newly migrated schema?
- Do reporting queries impact transaction latency?
- Who is on-call for payment-service after the old rotation was retired?

### 31.3. Inputs for Transformation

The team may propose:
- Establishing state ownership and API/event contracts.
- Moving migrations to controlled pipelines/jobs.
- Adding idempotency and consumer deduplication.
- Separating reporting workloads via replicas/read models if appropriate.
- Attaching versions/digests to dashboards and deployment records.
- Restoring on-call/runbook links.

These proposals are directions to be designed and approved after the assessment. Do not automatically apply them during the inventory phase.

## 32. Presenting the Report to Leadership and Engineering Teams

A current-state report should have two layers:

**Executive view:**
- Scope and objectives.
- Number of identified services/databases/dependencies.
- Critical business flows.
- Top risks and business impact.
- Aspects currently working well.
- Decisions required from leadership/owners.
- Confidence levels and unassessed areas.

**Engineering appendix:**
- C4 diagrams.
- Service/data ownership matrix.
- API/event/dependency graph.
- Schema/query/transaction findings.
- CI/CD/change flow.
- Runtime metrics, capacity, and incident evidence.
- Risk register, open questions, links.

Do not dump hundreds of inventory rows into the executive summary. Every brief conclusion should link to detailed evidence so engineering teams can verify it.

### 32.1. How to Phrase Findings

Recommended phrasing:
> Over 4 weeks of production observation, both checkout-service and order-service hold UPDATE privileges on the orders table. Query logs record both services updating the payment_status column. No ownership contract describing write ordering has been found. The risk is that status may be overwritten during event retries or concurrent requests. Confirmation from Order and Checkout owners is required before choosing a migration path.

Avoid writing:
> The database is badly designed and must be split immediately.

The first states scope, evidence, risk, and verification questions; the second is an unproven conclusion/solution.

## 33. Practical Exercise

A retail platform has:
- An API gateway and five Java microservices.
- One PostgreSQL cluster with three schemas.
- Shared Redis.
- Kafka with topics order-created, payment-result, and inventory-updated.
- Two nightly batch jobs.
- One data warehouse receiving CDC.
- CI/CD deploys each service, but migrations run in startup code.
- Teams report they can deploy independently, yet a recent incident required deploying three services simultaneously.

**Task A — Define scope:** choose two critical business flows, documenting start/end, state transitions, and external side effects.

**Task B — Inventory:** list services, workers, APIs, events, databases, caches, batches, external dependencies, and owners. Attach sources/evidence/timestamps.

**Task C — Architecture:** draw context, container, and runtime views. Distinguish synchronous, asynchronous, and direct database access. Mark unverified dependencies.

**Task D — Data ownership:** build a read/write/DDL matrix by service/schema/table. Identify tables written by multiple services and verify via grants, code, and query logs.

**Task E — Databases:** pick key tables, inspect PK/FK/indexes/constraints, query workloads, transaction boundaries, backups, replication, and migration paths.

**Task F — Change flow:** trace one API change, one migration, and one hotfix from ticket to production. Identify which step forced three services to release together.

**Task G — Risks:** distinguish verified findings, hypotheses, and gaps. Prioritize by business impact, likelihood, and effort.

**Task H — Deliverables:** produce current-state diagrams, service catalog extract, database map, change flow, risk register, and open questions. Do not deploy production changes.

A strong output enables someone who did not participate in the assessment to understand the current system, trace the evidence, and know exactly what must be verified before making transformation decisions.

## 34. Self-Check Questions

1. Why is it necessary to cross-check diagrams, source code, runtime, and change history?
2. How does a service inventory differ from a dependency graph?
3. How can one service exist in multiple deployments, and one repository contain multiple services?
4. Why does a service name not prove data ownership?
5. What evidence is needed to determine which services are writing to a table?
6. Why must a database inventory include caches, brokers, search indices, and object storage?
7. How do you distinguish a source of truth from read replicas, caches, and analytics projections?
8. When does a schema change require expand–migrate–contract?
9. Why can running migrations during application startup create risks when scaling multiple replicas?
10. How can hidden coupling not shown in API diagrams be discovered?
11. Why are traces alone insufficient to prove a complete dependency graph?
12. What information must be traced from ticket to deployment?
13. How do you distinguish code, config, infrastructure, and data changes?
14. Why does rolling back an application not equal rolling back the database?
15. Which metrics must be collected to establish a performance baseline?
16. How should a discrepancy between interview statements and runtime evidence be recorded?
17. Why are confidence levels and timestamps required for each finding?
18. How do you prevent a desired target architecture from biasing the assessment?
19. Which artifacts help incident responders quickly understand a service?
20. When should a component be kept as-is, improved, split, consolidated, or replaced?
21. Why might a release described as independent still require deploying multiple services in practice?
22. What evidence proves a backup can be restored, not just that it completed successfully?
23. Which operations in production should be avoided during assessment?
24. When are assessment results trustworthy enough to make transformation decisions?

## 35. Key Takeaways

- **Current-state assessment starts from evidence**, not from assuming documented architecture reflects runtime.
- **Architecture, databases, and change flows must be assessed together** because service boundaries, data ownership, and release autonomy are interdependent.
- **Data ownership must be proven via schemas, grants, code, queries, and accountable owners**, not inferred from database or repository names.
- **Dependencies include APIs, events, databases, caches, batches, files, IAM, and external providers**; drawing only HTTP calls misses critical coupling.
- **Transactions, idempotency, migrations, and rollbacks** determine the ability to change safely, especially when multiple services participate in a business flow.
- **Change flows must be traced through real releases**, including approvals, migrations, configs, deployments, observability, and emergency paths.
- **Every finding needs a source, timestamp, scope, and confidence level**; hypotheses and unknowns must be explicitly documented.
- **Assessment describes the existing system and proven risks**; target architecture decisions should be made after fully understanding constraints and trade-offs.
