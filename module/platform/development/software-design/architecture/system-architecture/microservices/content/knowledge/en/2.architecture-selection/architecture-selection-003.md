# Evaluating the Need for Independent Deployment per Capability

## 1. Objective and Context

When choosing a microservices architecture, the practical question is not "Can this function be split into a service?", but **"Does this business capability have sufficient need and readiness to be deployed independently?"**. A system can consist of many clear modules and still be deployed together; conversely, splitting into multiple processes, containers, or repositories does not automatically produce independence.

After this lesson, learners will be able to:
- Distinguish **independent deployment needs** from resource scaling needs, source-code access boundaries, and business domain boundaries.
- Gather evidence on release velocity, stability, teams, data, dependencies, and operational costs for each capability.
- Identify which boundaries can be released and rolled back without forcing other capabilities to change simultaneously.
- Make a reasoned choice among a module in a modular monolith, an independent service, or a phased transition.
- Document the decision, prerequisites, verification criteria, and re-evaluation triggers.

**Scope:** This lesson focuses on independent deployment decisions at the **business capability** level within system architecture and microservices. Detailed decisions on deployment technology, infrastructure platforms, or orchestration tools appear only when they directly affect independence.

## 2. Mental Model: Capability, Boundary, Deployment Unit

A **business capability** is what an organization needs to do to create value: product catalog management, pricing, shopping cart, ordering, payment, inventory management, shipping, or notifications. It describes *the ability to perform work*, not a screen, a database table, a Java class, or an endpoint.

A **business boundary** is the scope of responsibilities and rules held by a component. In domain-driven design, a bounded context can be a good candidate for a service boundary, but there is no rule stating "one bounded context must equal one microservice." A bounded context may contain multiple modules or continue running together within a single application.

A **deployment unit** is what is built, released, started, updated, and rolled back as one unit. A service is only truly independently deployable when its routine changes can go to production without forcing synchronized releases of other units.

Simple example:

    Capability: Payment
        |
        +-- Rules: payment authorization, refunds, reconciliation
        +-- Owned data: transactions and payment states
        +-- Contracts: charge requests, payment outcome events
        +-- Intended deployment unit: payment-service

If `payment-service` still requires `checkout-service` to bump its version on every change, or both write directly to a tightly constrained group of tables, independent deployment exists only on diagrams.

### Three Questions to Separate

| Question | What to evaluate | What not to infer |
|---|---|---|
| Should it have a **separate boundary**? | Are rules, vocabulary, data, and responsibilities genuinely distinct? | A clear boundary means it must have a separate process |
| Does it need **separate deployment**? | Do change frequency, release autonomy, fault isolation, and operational duties differ significantly? | Many commits mean you must have many services |
| Does it need **separate scaling**? | Do load, resources, latency, and growth handling differ? | High load always requires a microservice; workers, caches, or partitioning may work |

These three decisions are related but not identical. A module may have a very clean boundary without needing independent deployment yet. A background processing flow may need separate scaling before the entire capability needs extraction into a service.

## 3. Properly Defining "Independent Deployment"

Do not merely check whether there is a separate CI/CD pipeline, Docker image, or repository. For a small, routine change in capability X, ask:

1. Can X be **built and deployed** without forcing Y to be rebuilt and redeployed?
2. When X runs the new version while Y stays on the old version, do **APIs, events, messages, and schemas** remain compatible?
3. Can a faulty change in X be **rolled back or disabled** without forcing Y to roll back at the same time?
4. Does X have clear ownership over the **rules, data, and contracts** it modifies?
5. Does X have sufficient **observability, alerting, testing, and incident handling** for the owning team to take full accountability for the release?

If the answer is repeatedly "must wait for or change alongside Y," look for **dependencies forcing synchronized releases**: shared schemas, incompatible API calls, version-locked shared libraries, a single transaction spanning multiple services, or approval workflows requiring a joint release.

Three states can be recorded instead of a binary choice:
- **Currently independent:** Separate release and rollback have been verified in practice.
- **Potentially independent after resolving conditions:** Boundary is relatively clear, but contracts, data, or pipelines still need decoupling.
- **Not yet independent:** Changes frequently require synchronized releases; physical extraction now may only add cost.

## 4. Why Might a Capability Need Separate Deployment?

### 4.1. Different Change Cadence and Release Frequency

A team continuously experimenting with pricing, promotions, recommendation algorithms, or customer UI may need to release multiple times per day. Meanwhile, financial reconciliation may have longer testing and approval cycles.

**Valuable signals:** Releases of capability A frequently wait for B's release schedule; waiting accounts for a large share of time-to-production; joint releases create clear risk or coordination costs.

**Verification question:** Over the past 6–12 weeks, how many times was a change in A delayed *solely because* of a shared release? How long was each delay, and what was the customer or business impact?

**Limitation:** If the entire system releases infrequently, has a small team, and lacks coordination bottlenecks, adding multiple separate pipelines can slow operations down.

### 4.2. Fault Isolation and Blast Radius Limitation

A bug in email sending, image processing, or product recommendations should not bring down the order-placement flow. Separating runtimes can help isolate resources, restrict permissions, and apply fault-tolerance mechanisms.

However, splitting services **does not automatically isolate faults**. If checkout calls `recommendation-service` synchronously and waits indefinitely, a recommendation failure can still hang checkout. You need timeouts, concurrency limits, circuit breakers where appropriate, fallback responses, and graceful degradation.

**Verification question:** When capability A fails or slows down, can capability B continue delivering core functionality at an acceptable level? Can resource limits, network policies, and recovery policies be configured independently?

### 4.3. Different Load and Resource Characteristics

Search may require heavy indexing and querying; report generation may be CPU-intensive; image processing may use queues and workers; payment requires strict correctness control rather than unbounded thread scaling.

Separate releases allow tuning configuration, scaling speed, and update cycles per component as needed. Yet **separate scaling needs do not necessarily imply a separate business service**: a worker process, job queue, caching layer, read/write workload split, or data partitioning is sometimes sufficient.

**Required evidence:** Hourly load curves, CPU/RAM/I/O usage, p95/p99 latency, queue depth, resource limits, growth forecasts, and cost comparisons across options.

### 4.4. Ownership and Team Autonomy

A team can own the full lifecycle of a capability: design, implementation, deployment, on-call operations, and incident resolution. Independent deployment is valuable when it reduces cross-team waiting, supports clear accountability, and avoids contention in an oversized codebase.

Conversely, with 2–4 engineers maintaining many services, fragmentation can create more overhead in on-call rotation, version management, security, and testing than benefit. **Do not use team count or org charts as the sole justification**: business boundaries still need internal cohesion.

### 4.5. Different Security, Compliance, and Risk Levels

Payment capabilities, sensitive data, or critical transaction processing may require stricter access controls, auditing, release approvals, and dedicated data-retention policies. Separate deployment sometimes provides concrete control boundaries.

However, compliance differences do not automatically mandate microservices. Modules with explicit permissions, separate database schemas, distinct authentication policies, or separate governance checks within the same application can satisfy practical requirements. Verify with risk owners instead of assuming regulatory mandates.

### 4.6. Technology Evolution and Dependency Lifecycles

A capability with specialized requirements for runtime, libraries, storage engines, or processing models may benefit from a separate deployment lifecycle. However, **"wanting to try new technology"** on its own is a weak reason: polyglot stacks increase operational, observability, training, security, and incident-support costs.

## 5. Gathering Evidence Before Scoring Need

Separate **observed metrics**, **hypotheses**, **hard constraints**, and **design preferences**. Each capability should have a brief record:

| Evidence category | Practical questions | Example data |
|---|---|---|
| Changes and releases | How often does this capability change? How many releases must be bundled together? | Release calendar, PR history, lead time, blocked days |
| Change coupling | Does modifying A frequently require modifying B in the same batch? | Co-change PR/issue rate, dependency map |
| Incident impact | When A fails, must B fail as well? | Incidents, blast radius, call chain diagrams |
| Load and resources | Are load curves and resource profiles distinct? | RPS, latency, CPU, RAM, queues |
| Business ownership | Who decides rules and owns outcomes? | Capability map, owners, data boundaries |
| Data and transactions | Can A own its data? Are there cross-boundary invariants? | Schemas, cross-table queries, transactions, invariants |
| Contracts and compatibility | How do interfaces between A and B evolve? | OpenAPI, events, compatibility tests |
| Operational capability | Can the team handle on-call, alerts, rollback, and recovery independently? | SLOs, runbooks, pipelines, dashboards |
| Cost | How much does separate operation add in cost, and what benefit is gained? | Infrastructure, on-call, observability, coordination time |

Do not wait for a perfect dataset. Mark items as "not yet measured" and prioritize measuring factors that could flip the decision. Interviews with product, engineering, and operations should provide context for metrics, not replace evidence.

## 6. Per-Capability Evaluation Process

### Step 1 — Map Capabilities, Do Not Start from Data Tables

List capabilities at an appropriate granularity: Catalog, Pricing, Cart, Ordering, Payment, Inventory, Shipping, Notifications. For each capability, record the value it provides, core rules, and consumers.

Avoid slicing too finely by CRUD operation, controller, or table. An "update address service," "validate coupon service," and "calculate total service" may simply be operations within the same business boundary. Rule cohesion usually matters more than endpoint count.

### Step 2 — Classify Dependencies

For each pair A–B, distinguish:
- **Data dependencies:** modifying the same tables, cross-domain foreign keys, direct join queries, accessing each other's internal schemas.
- **Transactional dependencies:** an invariant that must hold simultaneously, shared transactions, or immediate consistency requirements.
- **Contract dependencies:** client and server forced to upgrade together; message structure changes break receivers.
- **Runtime dependencies:** A calls B synchronously on the critical path; slow B prevents A from completing.
- **Organizational dependencies:** approval workflows, testing, operations teams, or release calendars forcing joint action.

Separating these types is essential because mitigations differ. An incompatible API contract can be fixed with transitional versioning; an invariant requiring atomic transactions across data sometimes makes physical separation unsuitable.

### Step 3 — Assess Necessity and Benefit

A **0–2** scale can clarify discussions—do not treat the total score as absolute truth:
- **0:** No specific need for independence observed.
- **1:** Some need exists, but infrequent or addressable by simpler options.
- **2:** Recurring need, significant impact, backed by evidence, and hard to solve with shared deployment.

Evaluate five criteria: (a) release bottlenecks; (b) fault isolation requirements; (c) load and resources; (d) team autonomy; (e) control/risk differences. Record **evidence, confidence level, and alternatives** for each score.

Total scores only prioritize discussion. Two capabilities both scoring 7 can still receive different decisions if one shares atomic transactions while the other has stable contracts and dedicated data ownership.

### Step 4 — Check Technical and Organizational Feasibility

Even when benefits are high, do not rush extraction until these conditions are addressed:

1. A person/team has **full ownership** over releases, on-call operations, and change decisions.
2. **Clear data ownership** is achievable; external access goes only through contracts, events, or intentionally designed read replicas.
3. Business rules can stay inside the boundary without excessive cross-calls at every step.
4. Contracts have a **compatible evolution path** while two versions coexist.
5. **Invariants and business workflows** can be preserved when a step fails: rejection, compensation, retry, manual handling, or transaction redesign.
6. Sufficient pipelines, logging, tracing, metrics, tests, and runbooks exist for independent operation.
7. Additional costs are acceptable and have an accountable owner.

If a condition is not met, a useful conclusion is "Need exists, but X and Y must be resolved before extracting," rather than forcing a binary "Yes" or "No."

### Step 5 — Compare Options for the Same Problem

| Option | Suitable when | Trade-offs |
|---|---|---|
| **Module in a modular monolith** | Small team, tight business dependencies, shared releases not painful; clear code boundaries needed | Shared deployment and shared runtime resources |
| **Module + separate worker or queue** | Bottleneck is mainly background load, async processing, or execution duration | Must manage queues, retries, and idempotency; release boundary may remain shared |
| **Extract an independent service** | Clear release/isolation benefits, stable contracts, relatively independent data and ownership | Networking, distributed systems, operations, new failure modes |
| **Phased extraction** | Real need exists, but data/contracts are still shared; change risk must be lowered | Temporary parallel operation, transitional mechanisms, and data controls |

Evaluate both the **cost of not splitting** (wait time, incident blast radius, innovation speed) and the **cost of splitting** (infrastructure, pipelines, network calls, security, observability, on-call, cross-service testing, and migration).

### Step 6 — Record the Decision and Re-Evaluation Conditions

A good decision states **the rationale at the time of decision**, without turning the current choice into a permanent dogma. Record the date, participants, options, evidence, assumptions, consequences, action owners, and triggers for review.

Example re-evaluation triggers: blocked releases increase consistently across two cycles; dependency incidents exceed an agreed threshold; task volume exceeds workload-splitting capacity; or a new operations team gains capacity to own a separate service.

## 7. Illustrative Scenario: E-Commerce Platform

Suppose the system starts as a modular monolith with four capabilities: **Catalog**, **Checkout/Order**, **Payment**, and **Notification**. The figures below are *illustrative assumptions*, not universal standards.

| Capability | Assumed evidence | Initial decision |
|---|---|---|
| Catalog | Read-heavy; frequent product updates; caching meets demand; no significant release waiting | Keep as a separate module in the same application; optimize caching and queries first |
| Checkout/Order | Transactions hold multiple immediate invariants; changes alongside pricing/promotion rules; high business risk | Keep clear business boundaries; do not split if forced into cross-service synchronous transactions |
| Payment | Requires strict access control, reconciliation, and separate release workflow; clear owning team; stable API; risk isolation needed | Service extraction candidate, conditional on handling compatibility and data ownership |
| Notification | Sending volume spikes during campaigns; slowness or failure must not block ordering; asynchronous by nature | Prioritize extracting worker/queue; consider a separate service when release cadence and ownership justify it |

### Closer Analysis of Payment

Checkout needs to confirm an order; Payment owns payment rules and transaction state. If Checkout directly updates the `payment_transaction` table, then Payment having its own image and pipeline still lacks data autonomy. Before extracting, transition to a clear ownership interface, such as:

    Checkout --> payment request --> Payment
    Checkout <-- transaction ID / status -- Payment
    Payment  --> outcome event --> interested consumers

Design conditions:
- Payment owns transaction state and guarantees **idempotency** for requests that may be retried.
- Checkout does not interpret Payment's internal columns, relying instead on stable contracts and published business states.
- Callbacks or events may arrive late, duplicated, or out of order; receivers implement deduplication, state-transition rules, and reconciliation.
- A network error cannot be interpreted as "not charged"; the system must query status or reconcile before repeating financially impactful actions.
- Policies for order holds, expiration, refunds, compensation, and manual intervention must have a business owner.

If the problem requires strict atomicity across multiple Checkout and Payment tables with no viable way to redesign the business flow, record that as an **extraction blocker**. Do not replace an internal transaction with a chain of network calls simply to have a microservice.

### Closer Analysis of Notification

Notification can consume an "Order confirmed" event, enqueue work, and send notifications in batches. When the email provider fails, checkout still completes; jobs are retried with limits and moved to a dead-letter queue when intervention is needed.

Here the primary benefit is **workload isolation and fault tolerance**. Extracting a worker group consuming a queue can solve the problem even if template configuration remains a module in the original application. Create a separate `notification-service` only when release demands, data governance, team ownership, or multi-channel integration truly warrant it.

### Conclusion for the Example

There is no need to split all four capabilities into four services. The decision can be **a well-bounded modular monolith, an asynchronous worker pipeline, and a Payment candidate prepared for phased extraction**. When metrics change, the decision can change.

## 8. Decision Matrix for Architecture Meetings

Create one row per capability. Do not score by gut feel; every score requires an evidence source and a verifier.

| Capability | Release benefit (0–2) | Fault isolation (0–2) | Separate load (0–2) | Team autonomy (0–2) | Separate controls (0–2) | Key blocker | Option |
|---|---:|---:|---:|---:|---:|---|---|
| Catalog | 1 | 0 | 1 | 1 | 0 | Shared queries and cache | Module |
| Checkout/Order | 1 | 2 | 1 | 1 | 1 | Transactions and invariants | Module, enforce boundaries |
| Payment | 2 | 2 | 1 | 2 | 2 | Data ownership, contracts | Prepare service extraction |
| Notification | 1 | 2 | 2 | 1 | 0 | Retries and event delivery | Worker/queue; revisit later |

**Usage:** This is a qualitative aid to structure discussion, not an automated ranking table. A high-scoring capability can still be deferred due to data blockers; a low-scoring capability may still need separation due to a verified compliance control requirement. Criteria may be tailored to organizational goals, but keep the criteria set fixed within an evaluation cycle to prevent rationalizing results after choosing a solution.

## 9. Blockers That Commonly Erode Independence After Splitting Services

### 9.1. Shared Data and Cross-Access

**Symptoms:** Service A modifies tables managed by B; multiple services share a single migration suite; schema changes force system-wide upgrades.

**Mitigation:** Designate the source of truth and data owner; route external access across boundaries via APIs/events; build read models for aggregated queries; apply compatible multi-step schema transitions before dropping old columns. "Database per service" is an ownership enforcement pattern, not necessarily a mandate for each service to run on its own physical database server.

### 9.2. Contracts Requiring Simultaneous Upgrades

**Symptoms:** Any JSON field rename or enum value change forces sender and receiver to deploy at the same time.

**Mitigation:** Favor backward-compatible changes, apply expand–migrate–contract, use consumer-driven contract tests where appropriate, and maintain a coexistence window for two versions. A system cannot release independently if "deploying in strict order within five minutes" is routinely required.

### 9.3. Long Synchronous Call Chains Across Services

**Symptoms:** A user request traverses multiple hops `A → B → C → D`; every hop must be available; latency in one hop delays everything.

**Mitigation:** Identify the critical path; call synchronously only when an immediate answer is required; use events/queues where suitable; define timeouts, budgeted retries, circuit breakers, load shedding, and fallback results. Do not force every interaction into async if the business genuinely needs an immediate consistent response.

### 9.4. Distributed Transactions and Data Consistency

**Symptoms:** One business step must update data owned by multiple services simultaneously, while the system assumes legacy ACID transactions still work across services.

**Mitigation:** Clarify which invariants must hold immediately and which tolerate eventual consistency. Where business rules allow, design stateful workflows, safe retries, compensation, and reconciliation. Transactional outbox helps persist data changes and outgoing messages in the same local transaction; receivers still must tolerate duplicate messages. Do not treat sagas as a direct drop-in replacement for every transaction.

### 9.5. Version-Locked Shared Libraries and Configurations

**Symptoms:** Updating a shared model forces dozens of services to upgrade a library on the same day; a single shared pipeline imposes a synchronized release schedule.

**Mitigation:** Share only stable, small, truly foundational libraries; avoid sharing domain models in place of contracts. Separate pipelines or release stages when doing so yields real autonomy, while maintaining necessary shared security and platform policies.

### 9.6. Independent on Diagrams but Lacking Operational Capability

**Symptoms:** Services have separate deployments, yet no one receives alerts, telemetry or rollback mechanisms are missing, or every deployment requires manual action from a single infrastructure team.

**Mitigation:** Establish a minimum baseline for CI/CD, smoke tests, cross-request tracing, core metrics, correlation-ID logs, routed alerts, runbooks, and rollback/roll-forward procedures. Autonomy must come with accountability.

## 10. Verification Before Declaring Independent Deployment

Run a trial in a production-representative environment using a small, compatible change in a candidate capability:

1. **Separate release test:** Deploy the new version of A while B remains on the old version. Confirm core functions work with no mandatory action on B.
2. **Bidirectional compatibility test:** During the transition window, both new A/old B and old A/new B behave compatibly across supported scenarios.
3. **Rollback or disable test:** When A fails, impact can be mitigated via rollback, roll-forward, or an appropriate feature flag without redeploying B.
4. **Fault isolation test:** Make A slow, temporarily unavailable, or return controlled errors; observe B's SLOs, timeouts, resources, and degradation behavior.
5. **Data test:** Verify schema migrations, late/duplicate events, retries, consistency, and reconciliation; do not run destructive tests on production data.
6. **Operational test:** The owning team can detect errors, trace requests, respond, and recover following the agreed runbook.

Record results as **pass / fail / unverified** along with supporting evidence. A single successful separate release does not prove all future changes will be independent; continue monitoring actual releases.

### Post-Decision Tracking Metrics

- **Independent release ratio:** Number of A deployments without forcing other components to deploy / total A deployments.
- **Dependency wait time:** Time A releases are blocked by other teams, schedules, or versions.
- **Lead time and deployment frequency:** Track whether autonomy actually shortens time-to-value for customers.
- **Change failure rate and recovery time:** Monitor whether higher release frequency introduces new risks.
- **Incident blast radius:** Which capabilities still meet SLOs when A is unhealthy.
- **Operational cost per capability:** Infrastructure, observability, on-call, licensing, testing, and maintenance effort.

Interpret metrics together: rising deployment counts alongside rising cross-service incidents and resolution times may not represent an improvement.

## 11. Common Misconceptions

**"Every business capability must be a microservice."** No. A capability map identifies responsibilities; deployment boundaries also depend on change needs, cohesion, and operational capacity.

**"A service with its own repo, Docker image, and database is already independent."** Insufficient. If schemas, contracts, or processes force synchronized deployments, autonomy remains constrained.

**"Splitting services always isolates faults."** No. Synchronous network calls, shared infrastructure, shared resources, and misconfigured retries can amplify incidents.

**"Smaller splits always make teams faster."** When services are too small, communication overhead, contract changes, cross-service tests, and on-call duties can exceed feature-coding time.

**"Different load profiles mean business logic must be split."** Workers, caches, batch processors, storage, or configurations may need separation first. Match the solution to the measured root cause.

**"Choosing a modular monolith means failing at microservices."** A modular monolith can be a deliberate, effective, and evolvable choice. Good module boundaries also make future extraction easier when justified.

**"Matrix scores replace architectural judgment."** Scores clarify disagreements and prioritize investigation; feasibility and business invariants can outweigh raw totals.

## 12. Architecture Decision Record (ADR) Template

Use the following template for **a single capability**. Populate it with metrics and constraints from the specific system:

    ADR: Evaluating independent deployment for <capability name>
    Date / decision makers:
    Context and observed impact:
    Business boundary and owned data:
    Dependencies with other capabilities:
    Release, incident, and load metrics:
    Options:
      A. Module within the current application
      B. Extract workload/worker
      C. Extract independent service
      D. Phased extraction after resolving dependencies
    Decision and rationale:
    Assumptions / risks / costs:
    Prerequisites and accountable owner:
    Independent deployment verification test:
    Tracking metrics and review thresholds:
    Re-evaluation date:

Brief example: "Not extracting Catalog this quarter because the main issue is read load, already addressable by cache optimization, with no significant release wait times recorded. Revisit when caching fails to meet latency targets or when Catalog changes routinely block Checkout releases." This is a **testable hypothesis**, rather than a permanent declaration.

## 13. Decision-Making Exercise

A course registration system has three capabilities:
- **Enrollment:** Register students, verify prerequisites, reserve seats.
- **Billing:** Generate invoices, receive payment outcomes, process refunds.
- **Email:** Send confirmations and schedule reminders.

Assumptions: Enrollment and Billing change pricing rules together monthly; Email experiences traffic spikes and the mail provider frequently errors; all three currently share one database and deploy weekly.

**Tasks:**
1. List at least three additional pieces of data to collect before deciding whether to extract each capability.
2. Identify which dependencies force synchronized changes and classify them as data, contract, transactional, runtime, or organizational.
3. Propose an option for each capability: keep as module, extract worker, or extract service; state one specific benefit and one specific cost.
4. Describe an independent release test for the capability with the highest extraction likelihood.
5. State one condition that would make you reverse or revise the decision after three months.

**Self-check hints:** Email is usually a strong candidate for extracting an asynchronous flow to shield Enrollment from mail-provider failures, though that does not automatically require a dedicated `email-service`. For Enrollment–Billing, clarify data boundaries, enrollment/payment invariants, and handling of late or duplicate payments before deciding to split. There is no single right answer without release, incident, and resource metrics.

## 14. Takeaways to Apply

Decide in this order: **understand capability → measure differing needs → analyze dependencies → compare options → verify operational readiness → test independent release → review with metrics**.

Extracting a capability into a microservice only pays off when the organization gains the autonomy or isolation it **genuinely needs**, while connection and operational costs remain under control. When the need is not yet clear enough, building strong module boundaries, data ownership, and contracts in a modular monolith is usually a valuable step forward, preserving the option to split physically when evidence emerges.