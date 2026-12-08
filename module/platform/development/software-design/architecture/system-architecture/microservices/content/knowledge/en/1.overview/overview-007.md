# Essential Capabilities Required Before Operating a Distributed System

> **Context:** Software Design Architecture → System Architecture → Microservices → Overview.  
> **Audience:** Software architects, backend developers, platform engineers, SREs, tech leads, and teams preparing to run microservices in production.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why distributed systems require different operational capabilities than single-process applications.
2. Identify the capability groups to prepare: service design, data, network communication, reliability, observability, security, infrastructure, processes, and people.
3. Determine what evidence is needed before opening production traffic.
4. Build a capability roadmap aligned with scale and risk, avoiding adopting microservices purely because of trends.

## 1. The Real Challenge When a System Becomes Distributed

In a monolithic application, calls between modules typically execute inside one process, can share a database transaction, and follow one deployment mechanism. With microservices, components may run on different machines, deploy independently, own separate data stores, and communicate over the network. Consequently:

- **Networks experience partial failures:** service A keeps running while service B loses connectivity; a timeout does not prove a request failed.
- **Latency fluctuates:** a call that normally takes 20 ms can spike to several seconds during network congestion or downstream slowdowns.
- **Data does not synchronize instantaneously:** replicas and services can observe different states temporarily.
- **Cascading failures:** a slow dependency can exhaust connection pools and thread pools, causing chain-reaction stalls.
- **Changes do not roll out atomically:** old and new API/event versions coexist during a deployment.
- **Debugging is harder:** a single user request can traverse many services; logs on one machine cannot reveal the full root cause.
- **Accountability can fragment:** multiple teams participate in one business flow, yet incidents still need clear ownership.

**Design principle:** assume failures will happen; explicitly define system behavior when dependencies are slow, unreachable, return uncertain outcomes, or when data has not yet converged.

## 2. Map of Core Capabilities

| Capability | Key Question to Answer | Minimum Evidence |
|---|---|---|
| Service boundaries and ownership | Which business capability does each service own? | Context map, owners, APIs, and owned data |
| Distributed systems fundamentals | How are timeouts, duplicates, partitions, and eventual consistency handled? | Failure scenarios and expected behaviors |
| Communication contracts | How do APIs/events evolve without breaking consumers? | Schema versions, contract tests, compatibility policies |
| Data management | Who may write? How are cross-service workflows kept consistent? | Data ownership, outbox/saga, or alternatives |
| Reliability | How are slowness, failures, and overload contained? | Timeouts, bounded retries, circuit breakers, load shedding |
| Observability | Can you pinpoint the root cause of a failed request? | Metrics, logs, distributed traces, and correlation IDs |
| SLOs and incident response | When should alerts fire, who is on call, and which runbook applies? | SLIs/SLOs, alerts, on-call, runbooks, and drills |
| Security | How are services and users authenticated and authorized? | Identities, policies, secret rotation, audit trails |
| Infrastructure and delivery | Are rollouts, rollbacks, scaling, and configs reproducible? | CI/CD, IaC, health checks, rollout strategies |
| Recoverability | If a node, zone, or database is lost, how fast can you recover? | Backup restore tests, RTO/RPO, DR drills |
| Organization and operations | Who owns cost, quality, and incidents? | Service catalog, ownership, on-call rotation, periodic reviews |
| Realistic testing | Is there proof the system handles expected load and failures? | Saved results from load/soak/failover/chaos tests |

This table is a capability evaluation framework—not a claim that every small system immediately needs an orchestrator platform or a dedicated SRE team. Investment should match the business impact of service failures.

## 3. Understanding Distributed Fundamentals Before Choosing Technology

### 3.1. Partial Failure, Timeouts, and Uncertain Outcomes

Suppose Order Service sends a charge request to Payment Service. After 2 seconds, Order Service times out. At least three possibilities exist:

1. Payment Service never received the request.
2. Payment Service processed it successfully, but the response was lost.
3. Payment Service is still processing it, and the outcome is unknown.

Therefore, **a timeout does not mean business failure**. Retrying without idempotency can charge the customer twice. Designs need idempotency keys, explicit request states, status lookup capabilities, and reconciliation processes.

### 3.2. Consistency, Availability, and Network Partitions

When connectivity drops between nodes, a system cannot guarantee both strong consistency and full availability for every operation. Choices depend on business rules:

- Deducting balances or credit limits: typically prioritizes consistency controls to avoid approving invalid transactions.
- Product catalogs or view counters: can tolerate briefly stale data.
- Inventory checks: must clarify timing for reservations, deductions, expirations, and compensation when a step fails.

**CAP is not a static menu for picking two of three properties for all situations.** The practical question is: when a partition actually occurs, should each specific operation reject, wait, return stale data, or proceed under defined conditions?

### 3.3. Clocks, Event Ordering, and Duplicate Delivery

Nodes do not share a single absolute clock. Timestamps from two different services are insufficient to infer causal order without accounting for clock skew and versioning. Brokers typically offer ordering options per partition, not global ordering.

Systems should provide:

- Unique event IDs and stable business keys.
- Versions/sequences when business logic requires ordered processing.
- Consumers resilient to duplicates and replays.
- UTC conventions for stored timestamps, distinguishing event time from processing time.
- Policies to drop, buffer, or reprocess late-arriving events.

Labels like "at least once," "at most once," and "exactly once" must be understood within their exact technological scope. **Never assume end-to-end exactly-once semantics** across databases, brokers, and external services.

## 4. Designing Service Boundaries and Ownership

### 4.1. Partitioning by Business Capability

Use domain modeling and bounded contexts to define scopes of accountability. A sensible service has a clear business model, owns its data, changes relatively independently, and has an accountable operating team.

Avoid splitting services per database table or per technical layer such as Controller Service, Validation Service, or Repository Service. Such splits add network hops without delivering autonomy.

E-commerce example:

- **Catalog:** product info, categories, and display status.
- **Inventory:** available stock, reservations, and releases.
- **Order:** order lifecycle, placement, and cancellation states.
- **Payment:** payment requests, outcomes, and reconciliation.

Each service defines who may write data, who reads via APIs/events, and who resolves discrepancies across systems.

### 4.2. Contracts and Version Evolution

Capabilities required before production:

- Document APIs with OpenAPI or equivalent contracts; version event schemas explicitly.
- Specify error codes, expected timeouts, pagination, payload size limits, and idempotency semantics.
- Apply **expand → migrate → contract** for data/API changes: add compatible fields, migrate consumers, then remove old fields.
- Run contract tests between providers and consumers; verify old and new versions interoperate concurrently.
- Maintain a published deprecation policy with owners and timelines; never silently alter the meaning of existing fields.

Rule: consumers must not rely on uncommitted fields; providers must not quietly change the semantics of fields already in use.

### 4.3. Synchronous vs. Asynchronous

**Synchronous HTTP/gRPC** suits cases where the caller needs an immediate result; in exchange, the caller inherits the dependency's latency and availability.

**Asynchronous messaging** suits deferred work, event notifications, or smoothing traffic spikes; in exchange, you must manage duplicates, ordering, retries, dead-letter queues, and data convergence lag.

When choosing a mechanism, document: how fast users expect a response, how much staleness is acceptable, whether failures recover automatically or manually, and who owns dead-lettered messages.

## 5. Data Capabilities: Transactions, Idempotency, and State Recovery

### 5.1. Data Ownership and Transaction Boundaries

Each service should own the write logic for the business data it manages. Do not allow other services to write directly into internal tables simply because a database server is shared; doing so erodes boundaries and undermines independent releases.

Single-database ACID transactions have clear limits. When a business workflow spans multiple services, choose appropriate mechanisms:

- **Saga:** split into local steps with orchestration/choreography state and compensating actions when needed.
- **Transactional outbox:** write the business change and an event record in the same database transaction; a worker/CDC relays the event afterward.
- **Inbox/deduplication:** persist processed message IDs or apply conditional updates to guard against redelivery.
- **Reconciliation:** periodically compare states across parties and repair uncertain outcomes.

Outbox prevents the "database committed but event not sent" bug; however, consumers still need duplicate protection because redelivery can occur.

### 5.2. Example Order Flow

~~~text
Client
  -> Order Service: Create order (Idempotency-Key)
  -> Order DB: Save PENDING + outbox OrderPlaced
  -> Broker: Publish OrderPlaced
  -> Inventory Service: Reserve stock -> InventoryReserved / InventoryRejected
  -> Payment Service: Charge payment -> PaymentSucceeded / PaymentFailed
  -> Order Service: Confirm COMPLETED or run compensation
~~~

Questions that must be answered before going live:

1. If an event arrives twice, can state be corrupted?
2. If reservation succeeds but payment fails, who releases inventory?
3. If payment succeeds while Order Service disconnects, how is state checked and reconciled?
4. If a user submits order creation twice with the same idempotency key, how does the system return the same result?
5. If a consumer is down for 6 hours, does the broker retain enough history to catch up?

### 5.3. Minimal Event Contract Model

~~~json
{
  "eventId": "e6ac...",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "aggregateId": "order-4821",
  "occurredAt": "2026-11-11T09:30:00Z",
  "traceId": "6a1b...",
  "payload": {
    "orderId": "order-4821",
    "customerId": "customer-71"
  }
}
~~~

This is an illustrative example, not a mandatory convention for every system. Establish policies for sensitive payload data, schema history, retention, and replay before finalizing your format.

## 6. Preventing Cascading Failures

### 6.1. Timeouts and Deadlines

Every network call needs deliberate timeouts. Distinguish connection timeout, request/response timeout, and overall request deadline. Layer-by-layer timeouts must fit within the end-to-end time budget.

Example: target completion for a request is 800 ms. If the API Gateway takes 150 ms for network/serialization and Order Service takes 150 ms for local processing, only about 500 ms remains for dependencies. Never give a dependency a 3-second timeout when the caller only has 500 ms left.

When a deadline expires, cancel cancelable work, release resources, and return a clear outcome. Do not stack retries across every layer without tracking the remaining budget.

### 6.2. Retries, Backoff, Jitter, and Idempotency

Retry only potentially recoverable errors such as network glitches or appropriate overload responses. Use exponential backoff, jitter, bounded retry counts, deadlines, and retry budgets.

Illustrative example:

~~~text
attempt 1: call dependency
attempt 2: wait roughly 100–200 ms (with jitter)
attempt 3: wait roughly 200–400 ms (with jitter)
after deadline or retry budget: stop and return appropriate outcome
~~~

Never blindly retry payment creation, email sending, or order placement without idempotency. Multi-layer retries happening concurrently can amplify request volume and overwhelm a struggling dependency further.

### 6.3. Essential Resilience Mechanisms

| Mechanism | Purpose | What to Avoid |
|---|---|---|
| Circuit breaker | Temporarily stop calling a failing dependency to curb cascading failure | Tripping too aggressively and causing oscillation |
| Bulkhead | Isolate threads/connections/concurrency across workloads | Sharing one unquota'd pool across everything |
| Rate limiting | Cap request rates per user/tenant/service | Failing to document behavior when limits are exceeded |
| Load shedding | Selectively drop lower-priority work under overload | Processing everything until the whole system collapses |
| Bounded queue | Cap waiting tasks | Unbounded queues consuming all RAM |
| Fallback | Serve stale data or degraded modes where appropriate | Returning wrong data for workflows requiring strict accuracy |
| Graceful shutdown | Stop accepting new work and drain in-flight tasks | Abruptly killing processes and dropping active work |

**Choose mechanisms based on actual failure modes**, rather than slapping every pattern onto every endpoint. Every fallback must be business-approved; for example, checkout cannot "pretend success" before payment is confirmed.

## 7. Observability: Knowing What Is Happening Inside the System

A service having a `/health` endpoint does not mean the overall user journey is healthy. Combine three signal types:

### 7.1. Metrics and SLIs/SLOs

For critical APIs, monitor at least: request rate, error rate, latency percentiles (p50/p95/p99), resource saturation (CPU/memory/threads/connections/queues), and business success metrics.

- **SLI:** actual measurement, e.g., proportion of valid payment requests completing successfully.
- **SLO:** target over a time window, e.g., 99.9% of valid requests complete within defined latency over 30 days.
- **SLA:** customer commitment, often carrying contractual penalties if breached.
- **Error budget:** allowable deviation from the SLO, guiding release velocity vs. reliability investments.

An SLO must specify the measured request population, formula, time window, and exclusions. Page on user impact and error-budget burn rate; avoid paging merely on transient CPU spikes.

### 7.2. Logs, Traces, and Correlation

- **Structured logs:** JSON or equivalent with timestamp, service, environment, `traceId`, `requestId`, and meaningful error codes.
- **Distributed tracing:** propagate context across HTTP/gRPC and messages; inspect span trees and latency hotspots.
- **Correlation ID:** tie a business journey together across services, including asynchronous processing.
- **Telemetry hygiene:** standardize metric names and trace attributes; avoid unbounded-cardinality labels like `userId` on metrics.
- **Sensitive data:** never log passwords, tokens, payment card details, or excessive PII; enforce access controls and retention limits.

Tools can be OpenTelemetry with a suitable backend, yet **consistent instrumentation and traceability** matter far more than vendor choice.

### 7.3. Testing Troubleshooting Readiness

Run a drill: a user reports a stuck order, giving only `orderId` and approximate time. The on-call engineer must find the request from dashboards, follow the trace, identify the dependency, inspect event/queue state, and decide whether to recover or reconcile. If they must SSH into individual machines and grep uncorrelated logs, the team is not ready for large-scale distributed operations.

## 8. Infrastructure and Delivery Foundations

### 8.1. Runtime Environment Standards

Whether using VMs, containers, or orchestrators, maintain consistency across:

- **Service discovery/DNS:** services locate each other via stable names, never hard-coded IPs.
- **Configuration:** separate per environment, audit changes and secrets; keep configuration traceable.
- **Health probes:** distinguish liveness (needs restart?), readiness (ready for traffic?), and startup probes for slow-booting apps.
- **Resource limits:** CPU/memory requests and limits, connection and concurrency quotas, OOM and overload safeguards.
- **Autoscaling:** driven by signals close to real load; account for scale-up lag and downstream pressure.
- **Network policy:** open only necessary traffic paths; govern ingress/egress, DNS, and TLS.
- **Infrastructure as Code:** define infrastructure in code with code review, versioning, and rebuildability.

Kubernetes handles workload orchestration, not transaction design, idempotency, contracts, or on-call culture. Avoid adopting Kubernetes if the team lacks skills to operate it and scale does not demand it.

### 8.2. CI/CD, Rollout, and Rollback

A baseline pipeline should build, run unit/integration/contract tests, scan dependencies and images, produce immutable versioned artifacts, and deploy controllably.

Strategies to understand:

- **Rolling deployment:** swap instances gradually, requiring compatibility between old and new versions.
- **Canary:** shift a small slice of traffic to the new version and watch SLIs.
- **Blue-green:** maintain two environments and switch traffic once criteria pass.
- **Feature flags:** decouple feature activation from deployment, with clear owners and cleanup deadlines.

Rolling back application code does not automatically roll back schemas or data. Migrations should remain backward-compatible across multiple releases with a data recovery plan if anything goes wrong.

### 8.3. Capacity Planning Capability

Measure real traffic and model peaks by requests/second, fan-out factor, payload sizes, connections, queue lag, and data growth. One user request fanning out to 5 dependencies does not mean the backend handles only 1 request. Account for concurrency, headroom, and external provider quotas.

Run load, stress, and soak tests with representative traffic models; track throughput alongside p95/p99 latency and error rates. Base capacity targets strictly on measured numbers.

## 9. Security and Cross-Service Access Control

Every service introduces a new security perimeter. At minimum implement:

1. **Identity:** authenticate users at the edge and authenticate workloads/services for internal communication.
2. **Authorization:** enforce permissions inside the service owning the business logic; never assume the API Gateway checked enough.
3. **Least privilege:** grant accounts, service accounts, database roles, and message topics only strictly necessary permissions.
4. **Secret management:** store tokens/keys in a secret manager with rotation schedules and revocation procedures.
5. **Encryption:** enforce TLS on traffic and encryption at rest where required; manage certificates and key lifecycles.
6. **Supply chain:** scan dependencies and images, track SBOMs where appropriate, sign artifacts, and restrict pipeline privileges.
7. **Audit:** log critical actions, config changes, sensitive data access, and recovery operations.
8. **Threat modeling:** evaluate service impersonation, privilege escalation, token leakage, event replay, and webhook spoofing.

For example: even if the gateway validates a JWT, Inventory Service must still verify that Order Service is authorized to issue a reserve command while guarding against replays/duplicates per contract.

## 10. Incident Response and Recovery

### 10.1. Incident Response Needs Accountable Owners

Before production, establish clearly:

- Primary/secondary on-call rotations, schedules, and escalation paths.
- Severity levels tied to user/revenue impact rather than log noise.
- Runbooks for common failures: full databases, queue backlogs, dependency timeouts, bad deployments, expired certs, quota exhaustion, data drift.
- Clear authority to halt rollouts, shed traffic, disable features, scale safely, restore backups, and roll back.
- An incident commander/coordinator when incidents span multiple teams.
- Blameless postmortems focused on systemic causes and preventive action items with owners and due dates.

A good alert pages the right person, states symptoms/impact, links relevant dashboards or queries, references a runbook, and defines recovery verification criteria.

### 10.2. RTO, RPO, Backups, and Disaster Recovery

- **RTO (Recovery Time Objective):** maximum acceptable recovery time.
- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time.
- **Backups:** scheduled, encrypted, access-controlled, with explicit retention policies.
- **Restore tests:** restore into an isolated environment and verify data and applications actually work.
- **Failover drills:** rehearse losing a node, broker, primary database, or availability zone commensurate with risk.

Having backups without ever testing restores provides **zero proof of recoverability**. Record measured restore times and actual data loss against RTO/RPO targets.

### 10.3. Failure Drills Before Real Incidents

Start in staging/test environments, then progress toward production once blast-radius limits, abort criteria, and owners are established. Typical drills: killing a pod, injecting dependency latency, temporarily disconnecting a broker, losing a replica, misconfiguring DNS, sending poison messages to consumers. Verify whether timeouts, retries, alerts, runbooks, and data recovery work as designed.

## 11. Organizational Capability: People Operate the System

Technical distribution often leads to distributed accountability. An architecture is ready only when teams know who decides and who responds:

- **Service owner:** team owning a service from design and release through operations and cost.
- **Service catalog:** documents purpose, upstream/downstream dependencies, APIs, dashboards, repositories, on-call, SLOs, and recovery guides.
- **Platform enablement:** provides standard CI/CD templates, observability, secrets, networking, runtimes, and a "paved road" so teams do not reinvent everything.
- **Change management:** reviews cross-service contract changes and migrations; enforces compatibility rules.
- **Incident learning:** shares postmortem lessons, updates runbooks, and tracks corrective actions.
- **Cost ownership:** monitors compute, observability storage, message brokers, log/trace retention, and cross-zone network traffic.

Conway's Law reminds us that an organization's communication structure shapes its system design. If multiple teams must synchronize deployment schedules for minor changes, either service boundaries are misaligned or inter-team contracts need improvement.

## 12. Production Readiness Checklist for a Business Flow

Apply this table to **one specific critical flow** (such as order creation) rather than checking off the entire system generically. Every item must link to verifiable evidence.

| Category | Readiness Question | Acceptable Evidence |
|---|---|---|
| Business logic | If a step fails, what is the final state and who owns it? | State diagram, compensation scenarios, and owner |
| Boundaries | Which service owns the data and API for each step? | Context map, service catalog |
| Contracts | Do existing consumers keep working after a new deployment? | Cross-version contract/integration tests |
| Duplicates | Do retries or replays generate duplicate transactions? | Idempotency tests and duplicate-event tests |
| Partial failure | When a dependency times out or disconnects, what does the caller do? | Failure tests, deadlines, and defined fallbacks |
| Load | Does projected peak traffic meet SLOs? | Load/soak tests and headroom metrics |
| Observability | Can one transaction be traced end-to-end? | Dashboards, sample trace, correlated logs |
| Alerting | Is the on-call team paged when users are impacted? | SLO alert tests, routing, and runbooks |
| Security | Are service permissions and secrets controlled? | Permission reviews, token rotation, audits |
| Releases | What happens if a canary fails or a migration breaks compatibility? | Rollback/roll-forward rehearsal |
| Data | Are backups and recovery reconciliation tested? | Restore report, replay/reconciliation tests |
| People | Who is on call, who approves rollback, who updates customers? | On-call roster, escalation path, incident drill |

**How to conclude:** mark items as "Pass / Fail / N/A" with links to evidence and accountable owners. For any "Fail," either remediate prior to launch or record an explicit risk-acceptance sign-off with mitigations. This is a technical operational gate, not a substitute for organizational business approvals.

## 13. Maturity-Based Capability Roadmap

### Stage A — Foundations Before Extracting Services

- Clear business drivers for splitting: team size, independent release needs, domain boundaries, or diverging scaling profiles.
- Start with a modular monolith if the team is not ready for distributed overhead.
- Standardize CI/CD, metrics/logging, configuration management, database migrations, backups, ownership, and on-call.
- Measure baseline throughput, latency, error rates, and cost of the current application.

**Exit criteria:** identified concrete bottlenecks or autonomy needs; established domain model and baseline operational capabilities.

### Stage B — A Few Services with Simple Paths

- Extract one bounded context with clear ownership; limit fan-out and avoid shared databases.
- Standardize API contracts, timeouts, tracing, health checks, and deployment pipelines.
- Implement idempotency for side-effecting operations, reconciliation plans, and basic runbooks.
- Test network disconnects and rollbacks on that flow.

**Exit criteria:** the team can detect, diagnose, and recover from typical failures without relying on one heroic individual.

### Stage C — Many Services, High Traffic, High Change Rate

- Introduce messaging, outbox, schema governance, and automated compatibility checks as real needs emerge.
- Measure end-to-end SLOs, forecast capacity, and adopt signal-driven rollouts.
- Maintain a service catalog, clear ownership, standardized observability, and cost governance.
- Conduct periodic incident and disaster-recovery drills; automate toil via shared platform tooling.

**Sustainment criteria:** teams deploy independently while maintaining SLOs, recovering cleanly from incidents, and controlling risk and cost.

## 14. Common Mistakes and How to Correct Them

**"Deploying Kubernetes means we're ready for microservices."**  
Orchestrators solve part of workload lifecycle management; you still need data consistency, idempotency, observability, security, and operational ownership. Remedy: build readiness criteria around business journeys.

**"Retry every failed call three times."**  
Retries can multiply load and duplicate side effects. Remedy: classify errors, bound total deadlines, add jitter, and protect operations with idempotency.

**"Adding a queue makes the system asynchronous and eliminates dependencies."**  
Consumers can still lag, brokers can fill up, backlogs can grow, and data can remain inconsistent. Remedy: monitor queue lag, DLQs, retention, replay, and capacity; design explicit behavior for delayed events.

**"Just log everything."**  
Disconnected logs cannot reconstruct a journey; verbose logging also inflates cost and risks exposing sensitive data. Remedy: trace propagation, SLO metrics, structured logs, and PII redaction policies.

**"Giving each service its own database makes data automatically consistent."**  
Distributed data requires deliberate design for transactions, lag, and compensation. Remedy: clarify owners, apply outbox/saga where appropriate, and build reconciliation.

**"Autoscaling alone handles overload."**  
Scaling out can shift pressure onto a bounded database or downstream service. Remedy: capacity testing, concurrency limits, backpressure, rate limiting, and knowing system bottlenecks.

**"More services are always better than a modular monolith."**  
Distribution raises network, deployment, security, monitoring, and coordination costs. Remedy: justify extraction benefits against operational overhead; prefer the simplest architecture that satisfies requirements.

## 15. Practical Exercise: Order Checkout Incident Drill

**Scenario:** a system comprises an API Gateway, Order Service, Inventory Service, Payment Service, and a message broker. A new order is created and inventory is reserved, but Payment Service responds slowly.

**Tasks:**

1. Draw sequence diagrams for the happy path and two failure paths: timeout before payment executes, and timeout after payment has already succeeded.
2. Specify idempotency keys for order creation and payment; describe the order state when payment status is uncertain.
3. Propose an overall deadline, per-hop timeouts, max retries, and how to prevent a retry storm.
4. Define at least three SLIs: valid order creation success rate, p95 order creation latency, and max age of unreconciled payments.
5. Choose metrics, log fields, and trace context needed to locate a failed order within minutes.
6. Write runbooks for growing queue backlogs, Payment Service 5xx errors, and losing one replica of Order Service's database.
7. Test duplicate events, consumer restarts, and replays; verify final order, payment, and inventory reservation states.
8. Rehearse rolling back an Order Service version while consumers still run the older event contract.

**Deliverables:** architecture/sequence diagrams, failure-mode table, API/event contracts, sample dashboard, runbooks, test report, and open-risk list. Success is measured by proven failure behavior and recovery—not simply all containers showing `Running`.

## 16. Self-Check Questions

1. Why does a timeout not prove an operation failed? Distinguish safe retries from retries causing duplicate side effects.
2. When is eventual consistency acceptable, and where do business rules require strong consistency?
3. Why does transactional outbox not eliminate the need for consumer idempotency?
4. Which telemetry signals are needed to trace a single request traversing both HTTP and a message broker?
5. How do SLI, SLO, SLA, and error budget differ?
6. Can rolling back application code fix every database migration error?
7. Why do autoscaling, rate limiting, and backpressure complement one another?
8. Once backups exist, what evidence is needed before committing to RTO/RPO targets?
9. What signals indicate that service boundaries are forcing teams to deploy together?
10. In what situations is keeping a modular monolith the better decision?

## Conclusion

Operating a distributed system is the capability to **anticipate and contain partial failures, uphold business invariants, detect user impact, recover rapidly, and learn from incidents**. Before scaling out microservices, prove these capabilities on a real business flow: clear owners, compatible contracts, disciplined data ownership, safe timeouts/retries, end-to-end observability, defined SLOs, on-call ownership, and rehearsed recovery. Technology creates value only when the team can sustain these commitments in day-to-day operations.

## Further Reading

- Google, *Site Reliability Engineering* and *The Site Reliability Workbook*: https://sre.google/books/
- Google Cloud, *Reliability patterns*: https://cloud.google.com/architecture
- AWS, *Well-Architected Reliability Pillar*: https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/
- Microsoft, *Cloud Design Patterns*: https://learn.microsoft.com/azure/architecture/patterns/
- OpenTelemetry, instrumentation and trace context documentation: https://opentelemetry.io/docs/
- CNCF, cloud-native ecosystem documentation: https://www.cncf.io/
