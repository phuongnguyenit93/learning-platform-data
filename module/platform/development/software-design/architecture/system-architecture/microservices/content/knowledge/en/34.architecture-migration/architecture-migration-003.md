# Choosing the First Service by Value, Risk, and Separability

When migrating a monolithic system or a tightly coupled architecture to microservices, the first difficult question is rarely whether to use Kubernetes, which message broker to pick, or which framework to write APIs in. A more important question is: **which part should be extracted first, and what evidence shows that choice is worth doing?**

Extracting the wrong component can create another service without reducing coupling: the new service still accesses a shared database, must release alongside the old application, depends on internal tables, and requires another team to modify code for every change. The organization then takes on extra network hops, deployment pipelines, alerts, operational costs, and failure modes without gaining improvements in velocity of change or ownership.

A suitable candidate balances three dimensions:

- **Value:** does extraction solve an important business or technical problem, yield measurable outcomes, and deliver sufficient benefit?
- **Risk:** if extraction goes wrong or an incident occurs, how severe is the impact on customers, data, security, and operations?
- **Separability:** can the business domain, data, contracts, release lifecycle, and ownership be separated with an acceptable level of coordination?

The goal is not to find the smallest or easiest service to rewrite. The goal is to select a slice that creates value, limits the blast radius, validates architectural hypotheses, and helps the organization learn how to extract subsequent parts.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why choosing the first service heavily influences the cost and outcome of a transformation program.
2. Distinguish business value, technical value, and organizational benefits of a candidate.
3. Identify risks across criticality, data, consistency, security, dependencies, and operational capability.
4. Evaluate separability based on bounded contexts, data ownership, contracts, deployment autonomy, and coupling.
5. Use a weighted scorecard without turning scores into mechanical decisions.
6. Compare candidates using evidence, baselines, and lifecycle costs.
7. Determine when to keep a modular monolith or improve internal boundaries before extracting a service.
8. Design incremental extraction with facades, anti-corruption layers, strangler routing, data migration, and rollout.
9. Set stop criteria, rollback paths, success metrics, and conditions for selecting the next candidate.
10. Organize a pilot that both delivers real outcomes and builds transformation capability.

## 2. Why Is the First Service a Strategic Decision?

The first service typically establishes templates for many subsequent decisions:

- How to define service boundaries and domain ownership.
- How a team designs API/event contracts.
- How to manage data once direct access to a shared database is gone.
- How to independently deploy, observe, roll back, and handle incidents.
- How to measure platform costs and the benefits of autonomy.
- How product, architecture, security, operations, and platform teams collaborate.

If the first candidate is too complex, the project may spend months on data migration, distributed transactions, and multi-team coordination before showing results. If the candidate is too trivial or lacks real demand, the team only proves it can create a new HTTP service, not that the architecture migration solved any problem.

A good pilot must answer two different questions:

1. **Product outcome:** what benefit do users or the business receive after the change?
2. **Capability outcome:** what did the organization learn about extracting, releasing, operating, and governing services?

Do not measure success solely by an increasing count of microservices. Splitting more services while lead time, reliability, and ownership fail to improve can make the architecture worse.

## 3. Start from the Problem, Not from the Org Chart

A request like "we need microservices to scale" is insufficient for selecting a candidate. Specify the concrete problem:

- Is one business area releasing slowly because it must wait for the entire monolith?
- Does a module experience traffic spikes and need to scale differently from the rest?
- Does a domain have constantly changing rules edited concurrently by multiple teams?
- Does a component have distinct security, residency, or availability requirements?
- Does a partner integration fail frequently and need separate isolation and retries?
- Does a batch job consume CPU/IO and degrade interactive requests?
- Does a team want to own a service lifecycle but currently cannot release independently?
- Do changes in one module frequently cause broad regressions due to unclear dependencies?

Each problem needs a **baseline**: lead time, deployment frequency, change failure rate, incident count, p95/p99 latency, resource consumption, ticket wait time, or number of cross-team handoffs. Without a baseline, after extraction it is hard to tell whether improvements came from the new architecture or simply from code refactoring and process improvements.

### Example of a Good Problem Statement

Insufficiently specific:

> "Catalog is inside the monolith, so it needs to be extracted into a microservice."

More verifiable:

> "Over the past three months, catalog changes waited an average of four days for shared releases; catalog import runs generate database load that increases checkout p95. The Catalog team has a dedicated owner, and product data already has relatively clear boundaries. We want to pilot extracting catalog read/update to release independently and isolate import load, without changing inventory/order confirmation paths."

The second statement identifies the pain point, baseline, assumed boundary, and what remains out of scope.

## 4. Three Dimensions for Evaluating Candidates

An overview:

~~~text
                   VALUE
       customer benefit / speed / scale
                    /\
                   /  \
                  /    \
                 /      \
                /        \
       SEPARABILITY ------ RISK
       domain/data/contract   blast radius,
       ownership/autonomy    data/security/ops
~~~

The three dimensions are not completely independent:

- High value with low separability may still be worth pursuing if there is a phased strategy to reduce coupling.
- High separability with low value is usually not a priority candidate, unless it is a required preparatory step or brings clear operational benefits.
- High value and separability with unacceptable data risk requires narrowing scope, adding guardrails, or picking another part.
- A high-risk candidate can become a sensible pilot after risk-reduction steps are taken first, but the first pilot should not test every new technique simultaneously.

**Do not sum scores and ignore mandatory prerequisites.** A candidate that cannot safely separate customer data or lacks an owner may be disqualified despite a very high value score.

## 5. Evaluating Business Value

Value should tie to outcomes cared about by product owners and users, not solely internal engineering convenience.

Questions:

1. Does this business area impact revenue, retention, conversion, or cost-to-serve?
2. Can features be released faster after extraction?
3. Are customer segments or business flows blocked by release coupling?
4. Will extraction reduce errors or outages actually felt by users?
5. Is there a need for independent scaling by traffic/CPU/IO?
6. Can product experiments, pricing, or policies change independently?
7. Will benefits appear soon enough to evaluate the pilot?
8. Who is accountable for confirming the benefits, and what data will prove it?

### 5.1. Value Categories to Consider

| Value category | Question | Evidence |
|---|---|---|
| Customer value | Does it improve experience or reliability? | Conversion, completion, support complaints, SLOs |
| Time-to-market | Does it reduce release wait times? | Lead time, release dependencies, wait time |
| Scalability | Is there a distinct load needing independent scaling? | CPU/IO profile, request volume, peak patterns |
| Resilience | Does it limit impact when dependencies fail? | Incident history, blast radius, recovery time |
| Team autonomy | Is there a team owning the domain and independent releases? | Ownership, change coordination, deployment data |
| Security/compliance | Is a separate trust boundary needed? | Data classification, access audits, policy requirements |
| Cost efficiency | Does it reduce overprovisioning or operational costs? | Cost per transaction, resource utilization |
| Innovation | Is separate technology or product experimentation needed? | Roadmap, experimentation frequency, delivery constraints |

Not every benefit can be converted to money. Quantitative metrics can be combined with strategic goals, while avoiding double counting: reducing lead time and increasing deployment frequency may be two manifestations of the same benefit.

### 5.2. Distinguish Real Benefits from Assumed Benefits

"Extracting will scale better" must be verified with load profiles. If Catalog uses only 5% of the monolith's CPU and has no distinct load pattern, creating a separate cluster/service may raise costs without improving anything.

"Extracting for team independence" requires verifying whether the team actually has authority to change contracts, data, and releases. If every change still requires the monolith team to alter shared tables, autonomy exists only on diagrams.

## 6. Evaluating Risk

Risk combines probability, impact, and detectability/recoverability. Do not look only at code size or technical difficulty.

### 6.1. Business Risks

- Is the service on the payment, checkout, login, or core data-processing path?
- Could it cause lost revenue, duplicate transactions, or unrecoverable data?
- Is there a workaround if the new service goes down?
- Can traffic be routed back to the old component without losing state?
- Does a failure affect all tenants or only one cohort?

### 6.2. Data Risks

- Does the data contain PII, financial, health, or restricted classifications?
- Do multiple writers update the same table concurrently?
- Are there transactions spanning multiple aggregates or services?
- Do stored procedures, triggers, batch jobs, or reports read directly?
- Do foreign keys or constraints link data across multiple domains?
- Are there requirements for ordering, idempotency, exactly-once business effects, or strong consistency?
- Can migrations run repeatably and resume safely?
- Have backups/restores been tested?

### 6.3. Technical and Operational Risks

- Does the new service have critical dependencies?
- Are API/event contracts stable yet?
- Could network latency/timeouts alter semantics?
- Are sufficient logs, metrics, traces, alerts, and runbooks in place?
- Are capacity and quotas available for the new service?
- Does the team have on-call coverage and operational skills?
- Is version compatibility handled when old/new run concurrently?
- Rolling back an image does not roll back data; is a roll-forward/compensation plan ready?

### 6.4. Organizational Risks

- Do multiple teams share ownership of the module or database?
- Do product owners and domain owners agree on boundaries?
- Does the receiving team have sufficient skills and capacity?
- Are there unchangeable vendor/legacy systems?
- Are there legal/business deadlines preventing incremental experimentation?
- Is there reliance on a few individuals holding undocumented knowledge?

A small component with many shared writers and manual processes can be riskier than a large module with clear domain boundaries.

## 7. Evaluating Separability

Separability asks: can responsibility be transferred to a new service without continually modifying multiple other components on every release?

### 7.1. Bounded Context

A strong candidate has its own business model and domain language:

- Relatively cohesive concepts, states, and business rules.
- Describable by a group of use cases with clear inputs/outputs.
- An owner who understands and decides those rules.
- No need to directly know internals of other domains to perform its core responsibility.
- Clear distinction between owned data and referenced data.

For example, Catalog owns product descriptions, categorization, and attributes. Inventory owns stock levels and reservations. Both domains mention SKUs, yet do not necessarily share the same write data model.

### 7.2. Data Ownership

This is often the decisive factor:

- Can the new service own its own data?
- Can the write path be migrated first, followed by read paths in phases?
- Which tables are queried directly by other services?
- Can cross-schema joins be replaced by APIs, events, or read models?
- Can a single source of truth be maintained for each data type?
- Is there a plan for consistency and eventual propagation?

A service with its own database that still lets multiple other services write directly to its tables does not yet have real data ownership.

### 7.3. Contracts and Dependencies

- Can inputs/outputs be defined as API/event contracts?
- Can consumers upgrade independently?
- Are there many synchronous calls along a single request path?
- Are there dependency cycles?
- Can errors be handled via timeouts, retry budgets, circuit breakers, or async workflows without altering business semantics?
- Are appropriate schema registries/contract tests or consumer-driven tests in place?

### 7.4. Deployment Autonomy

- Can the new service be built and deployed independently?
- Can old and new versions run side-by-side?
- Are configs and secrets separated by environment?
- Are runtime permissions and observability isolated?
- Can the team roll back/scale without requesting a full monolith release?

**Splitting code into a separate repository does not equal separating the lifecycle.** If every contract change requires synchronized releases of three consumers, autonomy remains low.

## 8. Signs of a Well-Separable Candidate

A candidate is usually favorable when:

- It has a clearly named business capability and relatively clear use-case boundaries.
- It has a long-term accountable team or owner.
- Its changes rarely require editing other domains.
- Data ownership can be assigned; shared writers are few or have a migration path.
- Contracts can be stabilized and versioned.
- It has distinct deployment, scaling, or reliability needs.
- Rollout can be scoped to a slice of traffic or a subset of features.
- It can migrate incrementally via facade/adapter/strangler patterns.
- Tests and telemetry suffice to compare old vs. new.
- Rollback/roll-forward options exist without corrupting data.

## 9. Signs Not to Extract Yet

Consider deferring or doing preparatory work first if:

- Nobody agrees on which service owns which business capability.
- The module directly depends on dozens of shared tables and stored procedures.
- Multiple services write to the same table without an owner.
- An atomic transaction spans the entire use case with no sensible decomposition yet.
- Inter-component contracts change constantly without versioning.
- Basic CI/CD, observability, on-call, or operational capacity are missing.
- The team lacks authority to deploy/roll back independently.
- The sole benefit is "following the microservices trend."
- No baseline exists to evaluate outcomes.
- Migration time exceeds achievable benefits within the current roadmap.
- Extraction forces an all-at-once migration with an overly broad scope.
- Test data or safe migration rehearsals cannot be created.

"Not extracting yet" does not mean doing nothing. You can refactor into explicit modules, remove dependency cycles, establish owners, introduce internal APIs, and route data access through repositories/interfaces first. This investment increases separability while keeping the system in one deployment.

## 10. Three-Dimensional Scorecard

A scorecard helps stakeholders speak a common language. Use a 1–5 scale for each criterion:

- **1:** highly unfavorable or lacking evidence.
- **2:** weak, significant obstacles remain.
- **3:** moderate, feasible with a risk-mitigation plan.
- **4:** favorable, backed by reliable evidence.
- **5:** very favorable, proven in practice.

### 10.1. Illustrative Weights

| Group | Criterion | Suggested weight |
|---|---|---:|
| Value | Customer/business impact | 20% |
| Value | Need for independent release/scaling/autonomy | 15% |
| Value | Measurability and time-to-benefit | 10% |
| Separability | Bounded context and ownership | 15% |
| Separability | Data ownership and migration path | 15% |
| Separability | Contract/dependency/deploy autonomy | 10% |
| Risk | Controllable business/data/security/operational risk | 15% |

Risk scores should be interpreted such that **higher score = easier-to-control risk**, so the formula is not inverted. Risk can be split into likelihood and impact if deeper analysis is needed. Weights are merely a starting point; organizations should adjust them to their goals and maturity.

### 10.2. Formula

If each criterion score ranges from 1 to 5 and weights sum to 1:

~~~text
Candidate Score = Σ (criterion_score × criterion_weight)
~~~

Example:

- Business impact: 4 × 0.20
- Independent change/scale: 5 × 0.15
- Measurable benefit: 4 × 0.10
- Domain ownership: 4 × 0.15
- Data separation: 3 × 0.15
- Contract/deploy autonomy: 4 × 0.10
- Risk controllability: 3 × 0.15

~~~text
Score = 0.80 + 0.75 + 0.40 + 0.60 + 0.45 + 0.40 + 0.45
      = 3.85 / 5
~~~

This is strictly an arithmetic example. Total score does not replace **hard gates**: missing an owner, lacking a data recovery path, or failing security requirements can place a candidate on HOLD even with a high total score.

## 11. Hard Gates Before Putting a Candidate into a Pilot

A candidate may score well yet remain unready for implementation. Certain gates should be mandatory:

| Gate | Question | If unmet |
|---|---|---|
| Domain owner | Is someone accountable for business and technical decisions? | HOLD, assign ownership |
| Data authority | Are source of truth and write permissions known? | HOLD, build data ownership map |
| Security | Are data classification and access models defined? | HOLD, conduct threat modeling |
| Recovery | Do rollback/roll-forward/restore paths exist? | HOLD, rehearse first |
| Observability | Can regressions be detected and old vs. new distinguished? | HOLD, add telemetry |
| Contract | Can consumers remain compatible during transition? | HOLD, version contracts |
| Capacity | Are on-call staff, resources, and budget ready? | HOLD, prepare operations |
| Business value | Are outcomes and baselines confirmed by a sponsor? | Do not prioritize for pilot |

Do not "compensate" for a failed hard gate with high scores elsewhere. Unacceptable risks must be mitigated or another candidate chosen.

## 12. Example Comparing Three Candidates

Suppose a retail system has three modules:

- **Catalog:** products, descriptions, categories, import feeds.
- **Inventory:** stock levels, reservations, post-transaction updates.
- **Reporting:** sales data aggregation and dashboards.

Hypothetical scorecard:

| Criterion | Catalog | Inventory | Reporting |
|---|---:|---:|---:|
| Business impact | 4 | 5 | 3 |
| Independent change/scale | 5 | 4 | 4 |
| Measurable benefit | 4 | 4 | 4 |
| Domain ownership | 4 | 3 | 4 |
| Data separation | 4 | 2 | 4 |
| Contract/deploy autonomy | 4 | 2 | 4 |
| Risk controllability | 4 | 2 | 4 |
| Weighted total | 4.15 | 3.15 | 3.80 |

Scores in this table illustrate how to structure discussion, not an actual evaluation. Catalog may be the first candidate if import feeds are degrading the monolith and Catalog has an owner. Reporting may also be a good pilot if it reads via CDC/snapshots and stays off the critical write path. Inventory carries high value but greater correctness and transaction risk; its domain/data boundaries may need preparation first.

**The conclusion is not always Catalog.** If Catalog has no real pain point, or Reporting carries higher strategic value with an already separated data pipeline, the order can flip. Always use concrete evidence and hard gates from the specific system.

## 13. Do Not Choose Candidates by Code Size Alone

A 2,000-line module may depend on 20 tables and be called directly across the monolith. A 40,000-line module may own a clear domain, dedicated data model, and independent team. Line count does not reflect separability.

More useful signals:

- Dependency graph fan-in/fan-out.
- Number of direct database readers/writers.
- Co-change frequency with other modules.
- Number of teams needing coordination per release.
- Number of stabilized API/event contracts.
- Degree of shared transactions and data models.
- Proportion of use cases traversable across a clean boundary.
- Module-level testability and observability.

A small module tightly woven into the monolith may need internal refactoring first. Do not split just to meet a target like "every service under X lines."

## 14. Domain Map and Dependency Map Before Deciding

Draw two separate maps:

1. **Domain map:** business capabilities, owners, data, and rules belonging to each domain.
2. **Dependency map:** runtime calls, accessed tables, events, jobs, shared libraries, and release dependencies.

Example:

~~~text
DOMAIN MAP
Catalog Team       -> Product descriptions, categories
Inventory Team     -> Stock, reservation
Order Team         -> Order lifecycle
Reporting Team     -> Aggregated analytics

DEPENDENCY MAP
Order -> Inventory API
Order -> Payment API
Catalog -> Product DB
Inventory -> Product DB (direct read: legacy coupling)
Reporting -> Order DB (direct query)
Reporting -> Inventory DB (direct query)
~~~

The domain map states Catalog owns product descriptions, while the dependency map shows Inventory and Reporting still query Product DB directly. Thus business boundaries may be clear, yet technical boundaries are not ready.

Coupling-reduction steps:

- Designate the authoritative writer.
- Convert direct writes into owned APIs/commands or events.
- Create suitable read models for consumers.
- Use compatibility views/adapters during transition if needed.
- Monitor usage and eliminate direct queries once consumers migrate.
- Separate databases/ownership only after dependency paths are addressed.

## 15. Start with a Modular Monolith if Boundaries Are Unclear

Not every module must become a microservice right away. You can design a modular monolith with:

- Clear module boundaries enforced at build/test time.
- Domain interfaces instead of internal class access.
- Each module owning a separate schema or table group by convention.
- Prohibitions against other modules directly writing owned data.
- Module-level contract tests.
- Dependency graphs free of policy-violating cycles.
- Shared artifact releases while modules evolve logically independently.

A modular monolith validates boundaries without introducing network failures, deployment overhead, and distributed data consistency. Once a module achieves stable ownership, contracts, and data separation, extracting it into a service costs much less.

**A module can be a good candidate yet not a good service right now.** Separate logical boundaries first, then use operational evidence to decide whether process/deployment extraction is needed.

## 16. Choose the Smallest Scope Delivering Measurable Outcomes

Pilot scope should be large enough to solve a real problem yet small enough to control:

- Choose a single capability or clear read/write flow, not an entire domain at once.
- Keep complex consistency flows in the old system until safe handling exists.
- Do not simultaneously change frameworks, database engines, cloud providers, and team ownership.
- Separate one data type or API group before splitting an entire schema.
- Cap cohort/traffic or batch sizes so you can stop safely.
- Prepare representative test data and failure scenarios.

For example, Catalog can start with a **read API for product descriptions** and a separate import feed, while Order continues using the existing canonical source for inventory/checkout decisions. Once read paths and ownership are proven, expand to write functions under a separate plan.

## 17. Extraction Strategies

### 17.1. Strangler Pattern

A facade/gateway sits in front of legacy functionality, gradually routing select requests to the new service:

~~~text
Client
  |
  v
Facade / API Gateway
  |
  +--> old monolith (default)
  |
  +--> new service (selected routes/cohort)
~~~

Benefits: shift traffic per endpoint or cohort, observe outcomes, and revert when needed. Limitations: the facade becomes a control point requiring route, auth, timeout, and compatibility management; if domain logic remains split without clear owners, complexity can linger.

### 17.2. Branch by Abstraction

Introduce an interface in existing code, keep the current implementation, then add an implementation calling the new service. Switch traffic via config/feature flags:

~~~text
Business use case
      |
      v
Domain interface
      |
      +--> Legacy implementation
      |
      +--> Remote service adapter
~~~

This fits step-by-step replacement of internal dependencies. Equivalent semantics must be maintained, both paths tested, and switching must never cause duplicate side effects.

### 17.3. Anti-Corruption Layer (ACL)

An ACL translates legacy models into new contracts, preventing the new domain from depending directly on legacy concepts:

~~~text
Legacy data/model
       |
       v
Anti-corruption adapter
       |
       v
New service domain model
~~~

An ACL is useful when the monolith has field names, statuses, or historical rules ill-suited to the new domain. It also handles mapping, validation, and compatibility during transition. However, the ACL should not absorb business logic from both sides.

### 17.4. Event-Driven Extraction

A service can start by consuming domain events, building its own read model, or handling an async capability. This requires outbox/CDC, schema versioning, idempotency, ordering semantics, retry/DLQ, and reconciliation. Do not move to async merely to avoid defining APIs; message delivery introduces extra state and failure modes.

## 18. Data Ownership: The Core Prerequisite

A service truly owns data when:

- It holds authority to decide valid changes.
- Consumers use contracts rather than accessing internal tables.
- Schemas and migrations have an owner.
- Derived/read-model data is distinguished from the source of truth.
- Mechanisms exist to sync and repair when events/CDC lag.
- Appropriate backup, retention, restore, and deletion controls are in place.

### 18.1. Do Not Create a Separate Database Just to Have Another Database

If the new service and the monolith both write to the same database table, ownership remains unclear. A separate database copying from the old DB without versions/watermarks also creates two sources of truth.

Design an **ownership transition**:

1. Designate the current writer and target writer.
2. Define the canonical source during parallel operation.
3. Establish data contracts and sync mechanisms.
4. Transfer write authority at a controlled milestone.
5. Reconcile data and resolve discrepancies.
6. Migrate consumers to the new API/read model.
7. Revoke old direct access privileges.
8. Retire the legacy path only after proving zero remaining consumers.

## 19. Data Migration Patterns

### 19.1. Snapshot Then CDC

A common flow:

~~~text
Legacy database
   |
   +--> consistent snapshot (baseline)
   |
   +--> CDC stream from checkpoint
              |
              v
         New service store
              |
              v
       Reconcile versions/counts
              |
              v
         Cut over writes/reads
~~~

You must know the exact point the snapshot was taken and the exact checkpoint CDC begins from so no gap occurs. Reconciliation does not compare row counts alone; verify primary keys, versions, totals, nulls, constraints, and business invariants.

### 19.2. Dual-Write

Having the application write to both old and new DBs in the same request sounds simple yet is hard to guarantee:

- Old write succeeds, new write fails.
- New write succeeds, old write fails.
- Request retries write duplicates.
- Both stores update in different orders.
- One side times out despite having committed.

If forced to use dual-write during transition, you need idempotency, versioning, retry/reconciliation, and a designated authoritative source. Usually a single writer emitting events/outbox so consumers update replicas/read models is preferable.

### 19.3. Expand–Migrate–Contract

1. **Expand:** add new schemas/fields compatible with old code.
2. **Migrate:** backfill and sync data with checkpoints.
3. **Switch:** shift consumers/writers in stages.
4. **Verify:** check invariants, traffic, and error rates.
5. **Contract:** remove old schemas/paths once no consumers remain.

Do not drop columns/tables immediately after deploying new code; old pods, background jobs, and reports may still read them. Decommissioning requires evidence from query telemetry and owner confirmation.

## 20. Design Contracts Before Extraction

API/event contracts must express:

- Resource identity and tenant scope.
- Operation semantics, not just endpoint names.
- Validation, errors, and retryability.
- Idempotency keys for side-effecting commands.
- Pagination/filtering and payload limits.
- Timeouts/deadlines and rate limits.
- Versioning and backward compatibility.
- Authentication/authorization.
- Observability/correlation metadata.
- Deprecation and consumer migration.

API example:

~~~http
GET /v1/products/{productId}
Accept: application/json
~~~

Response:

~~~json
{
  "id": "product-42",
  "name": "Blue Shirt",
  "categoryRef": "category-7",
  "revision": 18
}
~~~

Domain event example:

~~~json
{
  "eventId": "evt-01",
  "eventType": "ProductDescriptionChanged",
  "schemaVersion": 1,
  "productRef": "product-42",
  "aggregateVersion": 18,
  "occurredAt": "2026-11-12T03:15:24Z"
}
~~~

These are simplified examples. Do not include raw PII/secrets in events, and do not assume a response `revision` field equals a database transaction version unless defined by the contract.

## 21. Do Not Extract Something Solely Because of High Load

High load can be solved with less complex options:

- Optimize queries/indexes and connection pools.
- Add caches with proper TTL/invalidation.
- Use read replicas or materialized views.
- Use queues/batches to smooth bursts.
- Scale stateless replicas if compute is the bottleneck.
- Split worker processes while sharing the modular monolith/artifact.
- Serve static/public content via CDN.

Microservices can allow independent scaling, yet also add network, serialization, remote failure, identity, and operational costs. Compare the **cost of extraction** against internal optimization options.

## 22. Organizing Teams and Ownership Before Extraction

A service should not be created without knowing who owns it:

- Product/domain owner empowered to decide semantics.
- Engineering owner accountable for code, releases, and reliability.
- Data owner managing schema, quality, access, and lifecycle.
- On-call rotation with runbooks, alerts, and escalation.
- Platform/security supporting runtime, identity, and guardrails.
- Consumer owners committed to contract/version migrations.

Without a team owner, a service can become an "orphan service": code exists, yet nobody prioritizes vulnerabilities, upgrades runtimes, answers alerts, or decides decommissioning.

### 22.1. Team Topology and Service Boundaries

One team owning multiple services can still stay independent if domains are clear and workload is reasonable. One microservice does not strictly require one dedicated team. However, if service boundaries cut across business decision-making authority, every change requires multi-team coordination and autonomy benefits erode.

Evaluate:

- Does the team have sufficient on-call capacity?
- Is domain knowledge shared across the team or concentrated in one person?
- Are service APIs/contracts stable enough for consumers to self-integrate?
- Who is accountable for network/platform vs. data failures?
- Can it release and roll back outside the monolith's release schedule?

## 23. Operational Readiness Before Extraction

A new service minimally needs:

- Health/readiness/liveness probes matching semantics.
- Resource requests/limits and autoscaling policies.
- Structured logs, metrics, traces, and correlation IDs.
- SLIs/SLOs, alert thresholds, and dashboards.
- Timeouts, retry budgets, circuit breakers/bulkheads per dependency.
- Authentication, authorization, and workload identity.
- Secrets/configuration lifecycles.
- Backups/restores if stateful.
- Runbooks, on-call, escalation, and incident response.
- CI/CD, artifact digests, rollout/rollback.
- Capacity, cost owner, and quotas.
- Security scanning, patching, and vulnerability response.

Not every service requires the same SLO or topology. Profiles must match criticality. A batch job may not need an HTTP readiness probe, yet needs job success/failure metrics, checkpoints, and retry policies.

## 24. Establish Baselines and Define Pilot Outcomes

Before changing anything, capture baselines over a representative period:

| Group | Measurable baseline |
|---|---|
| Delivery | Lead time, deployment frequency, release coordination |
| Reliability | SLOs, incident count, MTTR, change failure rate |
| Performance | p95/p99, throughput, CPU/IO, database load |
| Data | Data mismatches, replication lag, reconciliation exceptions |
| Autonomy | Number of teams/tickets needing coordination, approval wait time |
| Cost | Compute, database, network, observability, and engineering effort |
| Quality | Defect rate, contract test failures, rollback frequency |

After the pilot, compare using identical definitions and workloads. If traffic shifts significantly, normalize per request/transaction or compare identical cohorts.

### Example Success Criteria

- Catalog read path deploys independently at least several times without releasing the monolith.
- p95 of affected flows does not regress beyond the agreed threshold.
- No data mismatches exceed tolerance and no invariants are violated.
- Rollback/traffic switching completes within the tested target time.
- Cross-team coordination for catalog changes decreases.
- Cost and on-call load remain within acceptable budgets.
- The team can resolve a simulated incident using the new runbook.

Exact numbers must come from SLOs and baselines. Never set "100% microservices adoption" as a pilot's success criterion.

## 25. Phased Pilot Plan

### Phase 1 — Discovery and Boundaries

- Interview product/domain owners and consumers.
- Draw domain/dependency/data maps.
- Define pain points, baselines, and outcomes.
- Select a small scope and hard gates.
- Finalize team owner and sponsor.

### Phase 2 — Modularize Inside the Existing System

- Create module boundaries and interfaces.
- Move logic into the owning module.
- Eliminate dependency cycles.
- Isolate data access and record direct readers/writers.
- Add tests protecting internal contracts.

### Phase 3 — Create Service Shell and Contracts

- Scaffold repository/pipeline.
- Define API/event schemas.
- Configure identity, security, and observability.
- Create target database/schema if needed.
- Run integration/contract tests with the monolith.

### Phase 4 — Migrate Data and Traffic Incrementally

- Execute snapshot/CDC/backfill per plan.
- Reconcile and verify invariants.
- Switch one route/cohort/batch.
- Monitor old/new metrics and mismatches.
- Keep stop/rollback switches ready.

### Phase 5 — Transfer Ownership

- Transfer writer authority.
- Migrate consumers.
- Revoke old direct DB access.
- Hand over on-call and documentation.
- Observe the independent service across multiple releases.

### Phase 6 — Evaluate and Decide Next Steps

- Compare results against baseline.
- Document lessons learned and incurred costs.
- Identify reusable patterns.
- Refine the scorecard and guardrails.
- Select the next candidate or halt expansion if benefits are insufficient.

## 26. Promotion Gates and Stop Criteria

An extraction roadmap needs explicit rules for when expansion is allowed:

- **PASS:** contract tests, data reconciliation, SLIs, and business invariants pass; sufficient samples and fresh telemetry exist.
- **FAIL:** business errors, data mismatches, access violations, duplicate side effects, or SLO regressions exceed thresholds.
- **UNKNOWN:** missing metrics, too few samples, unstable replication lag, or unverified consumers.

When UNKNOWN, hold the current scope and investigate. Never treat a blank dashboard as PASS.

### Example Stop Criteria

- Data mismatches exceed tolerance.
- Duplicate charges/orders or non-idempotent event processing.
- Canary errors exceed stable baseline by the configured threshold.
- Database saturation rises without capacity fallback.
- Rollback path becomes incompatible with altered schemas.
- Team owner or on-call unavailable.
- Security policy bypassed or secret leaked.
- Metrics/traces cannot separate old vs. new traffic.

Thresholds must be defined upfront with someone authorized to abort. Never prolong a pilot simply due to sunk effort.

## 27. Rollback Is Not Always Reverting to Old Code

There are three categories of changes:

1. **Reversible:** routing/feature flags or images can revert without affecting state.
2. **Compensatable:** side effects occurred yet business compensation exists, such as canceling a reservation or emitting a correction event.
3. **Irreversible or hard to reverse:** schema contracts broken, old data deleted, transactions settled, or external partners already processed them.

Before cutover, determine which category applies. Stateful migrations need a roll-forward plan and restore/reconciliation. Async events may require replay or compensating events. APIs must preserve compatibility for old/new clients during transition.

### Example Write-Authority Transfer

~~~text
Phase A: Monolith is the sole writer
Phase B: Monolith writes DB + outbox, new service consumes
Phase C: New service handles commands/writes, monolith reads via API/read model
Phase D: All consumers migrate to the new service
Phase E: Revoke old write privileges and decommission legacy path
~~~

Each phase has its own invariants and stop points. Avoid letting both sides accept commands and write independently without clear ownership/versioning mechanisms.

## 28. When to Choose Read-First Extraction?

A read-first extraction reduces risk by deferring write authority transfer:

- Create a new API/query model.
- Copy/stream data via snapshot/CDC.
- Run shadow reads to compare outputs.
- Shift a slice of read traffic.
- Monitor freshness and mismatches.
- Evaluate command/write paths only after stabilization.

Yet read-first is not always risk-free: responses may contain sensitive data requiring equivalent authorization; stale reads can drive wrong business decisions; dual reads increase DB load; and both sources may differ semantically.

Explicitly define the **read contract**: allowed staleness, displayed watermark/freshness, where permissions are enforced, and behavior when the new service is unavailable.

## 29. Shadow Traffic and Old/New Comparison

A helpful technique is sending a copy of requests to the new service while returning only the old system's response:

~~~text
Client Request
    |
    v
Legacy Path ------------------------> Client Response
    |
    +---- shadow copy -------------> New Service
                                         |
                                         v
                                  Compare safe outputs
~~~

Use only for non-side-effecting requests or with the new service in read-only/test-safe mode. Never duplicate payments, emails, order creations, or external API calls just to compare. Apply redaction, sampling, and data protection policies.

Comparisons must check semantics, not just JSON equality. List ordering, rounding, timezones, defaults, and permission filtering may differ even when both responses are valid. Mismatches must be categorized and assigned an owner.

## 30. Evaluating Total Cost

Extracting services introduces costs that are often overlooked:

- Runtime/compute, networking, and load balancers.
- Databases, brokers, caches, storage, and backups.
- Logging/metrics/tracing retention.
- CI/CD, registries, security scanning, and artifact storage.
- On-call, incident response, and dependency upgrades.
- Engineering time for contracts, migrations, and compatibility.
- Coordination costs when domain boundaries remain unclear.
- Data duplication and reconciliation costs.
- Compliance/region isolation costs.

Compare against benefits:

~~~text
Net Value =
  Customer/business benefit
+ Delivery/autonomy benefit
+ Reliability/scalability benefit
- New infrastructure cost
- Operational/support cost
- Migration and coordination cost
- Residual risk
~~~

You do not need exact dollar figures for every component, yet assumptions and owners must be documented. If benefits materialize only years later while operational costs jump immediately, reconsider the strategy and roadmap.

## 31. Anti-Patterns When Choosing the First Service

### 31.1. Picking the Easiest Module with Zero Value

Extracting a peripheral feature just for a demo teaches the team how to deploy a service, yet fails to prove the architectural problem was solved. If used as a learning spike, label it accurately and do not report it as a business transformation win.

### 31.2. Picking the Most Critical Domain Regardless of Risk

Payment or Order may offer high value, yet transactions, data correctness, and compliance make them dangerous first pilots. Prepare boundaries, idempotency, and reconciliation first, or start with a less critical capability to build competence.

### 31.3. Picking by Current Team Boundaries

A team owning a module does not mean that module is a bounded context. Team boundaries may be historical rather than domain-aligned. Verify ownership against business rules and dependencies.

### 31.4. Picking by New Technology

Extracting a module to try Kubernetes, Rust, or event streaming mixes architectural goals with technology experiments. To test new tech, run a scoped spike with separate success criteria; do not expose customers to unnecessary risk.

### 31.5. Extracting a Service While Keeping Shared Database Coupling

The new service gets its own endpoints, yet multiple services still read/write the same tables. One service's schema changes continue breaking multiple consumers; ownership never transferred.

### 31.6. Changing Too Many Things at Once

A pilot simultaneously changing domain, database, framework, message broker, cloud provider, and team owner makes root-cause analysis impossible when failures occur. Change in layers and validate one hypothesis at a time.

### 31.7. Measuring Success by Service Count

More services do not mean more autonomy, reliability, or business value. Measure outcomes and lifecycle costs.

## 32. Detailed Example: Catalog or Inventory?

Suppose a retail monolith has Catalog and Inventory with these hypothetical traits:

| Trait | Catalog | Inventory |
|---|---|---|
| Business changes | Attributes, categories, import feeds | Stock, reservations, reconciliation |
| Change frequency | High in imports/admin, low in product reads | High per transaction |
| Critical path | Listing/search; checkout reads info | Checkout and order confirmation |
| Data ownership | Descriptions/categories separable | Many writers and transactions |
| Consumers | Web/mobile, search index, reporting | Orders, warehouse, replenishment |
| Consistency | Reads tolerate brief staleness | Reservations/commits need high correctness |
| Team | Dedicated Catalog team | Multiple teams involved |
| Pilot risk | Moderate if read-first | High if migrating writes immediately |

If the pain point is Catalog imports causing contention, a good scope may be **Catalog ingestion and read API**. Inventory needs further preparation: establishing source of truth, reservation semantics, idempotency, and transaction boundaries.

Yet if Catalog is stable and Reporting can be split into an independent read-only pipeline, Reporting might be a lower-risk first pick. Decisions must tie back to goals and evidence.

## 33. Detailed Example: When Reporting Is the First Candidate

Reporting often offers advantages:

- Primarily reads data, off the transaction commit path.
- Can consume snapshots/CDC rather than writing to the source DB.
- Has its own output and freshness SLOs.
- Can run in parallel to compare figures.
- Rolling back routing to old dashboards/reports is fairly simple if outputs are versioned.

Risks still exist:

- Personal/financial data requires classification and access controls.
- Backfills can load databases or warehouses.
- Metric semantics may differ between old and new reports.
- Late/duplicate events can skew totals.
- Downstream exports or finance reconciliation may depend on reports.

A good Reporting pilot defines input snapshots, transformation revisions, output versions, reconciliation checks, and who signs off on numbers. Never ignore data correctness simply because it is read-only.

## 34. Scorecard Template for Selection Workshops

~~~markdown
# Candidate assessment

## Candidate
- Name:
- Domain:
- Sponsor:
- Proposed owner:
- Scope of first extraction:

## Problem and value
- Current pain:
- Baseline evidence:
- Expected outcome:
- Time to measurable value:
- Business/customer impact:

## Separability
- Bounded context:
- Data owner/source of truth:
- Shared writers/readers:
- API/event contract:
- Dependency cycles:
- Deployment autonomy:
- Team/on-call readiness:

## Risk
- Business criticality:
- Data sensitivity:
- Consistency requirements:
- Security/compliance:
- Migration/rollback:
- Dependency blast radius:
- Operational maturity:

## Hard gates
- Domain owner confirmed:
- Data ownership agreed:
- Security model approved:
- Observability ready:
- Recovery plan tested:
- Contract compatibility proven:

## Score
- Value:
- Separability:
- Risk controllability:
- Weighted score:
- Evidence confidence:

## Decision
- SELECT / HOLD / REJECT / PREPARE FIRST
- Scope:
- Conditions:
- Stop criteria:
- Success measures:
- Review date:
~~~

Workshops should include product, service owners, data, security, operations, and platform representatives. If a group cannot attend, document assumptions and owners to confirm later; never turn unknowns into high scores.

## 35. Handling Close Scores Between Two Candidates

If two candidates score closely, do not argue over 0.1 points. Compare:

1. Which candidate solves a pain point with a clearer sponsor and baseline?
2. Which candidate yields measurable results sooner?
3. Which candidate builds reusable patterns for subsequent steps?
4. Which candidate already meets hard gates?
5. Which candidate has a smaller blast radius during trial?
6. Which candidate has a clearer rollback/restore path?
7. Which candidate teaches the organization missing skills?
8. What is the opportunity cost of delaying each candidate?

You may pick one candidate as a **technical spike** and another as a **business pilot**, provided objectives stay distinct and you do not run two major production migrations simultaneously.

## 36. Stage-Gate Decision Process

A selection roadmap can follow:

~~~text
DISCOVERY
  |
  v
PROBLEM + BASELINE
  |
  v
DOMAIN / DATA / DEPENDENCY MAP
  |
  v
VALUE-RISK-SEPARABILITY SCORECARD
  |
  v
HARD GATES
  |
  +-- Not ready --> PREPARE / HOLD
  |
  v
PILOT SCOPE + SUCCESS/STOP CRITERIA
  |
  v
REHEARSAL + TESTS
  |
  v
STAGED EXTRACTION
  |
  v
MEASURE OUTCOMES
  |
  +-- Benefit proven --> Select next candidate
  |
  +-- Benefit weak --> Reconsider architecture/strategy
~~~

Each gate requires an authorized decision-maker, evidence, and a review date. Never let a scorecard automatically pick a service without domain and data-ownership workshops.

## 37. Case Study: Choosing the First Service for an E-Commerce System

A monolith has these modules:

- Customer Profile: user info and preferences.
- Catalog: products, categories, descriptions.
- Inventory: stock and reservations.
- Order: order lifecycle.
- Payment: payment gateway integration.
- Reporting: revenue and operational reports.

Context:

- Catalog imports run hourly, occasionally spiking DB CPU.
- Order and Inventory both read/write several shared tables.
- Payment has strict audit and idempotency requirements.
- Reporting can run read-only yet queries the monolith DB directly.
- Catalog team has 5 people, a clear owner, and on-call coverage.
- Reporting team has 2 people and lacks a lineage pipeline.
- Production lacks CDC today, though it can be deployed in staging.

### Questions

1. Choose Catalog, Reporting, or another module as the pilot? What additional evidence is needed?
2. Which Catalog values can be measured before/after?
3. Why might Payment be unsuitable as a first pilot despite high business criticality?
4. Is read-only Reporting truly low risk when data is sensitive and metrics feed finance?
5. Should Catalog start with a read API, import pipeline, or write ownership? Why?
6. Which shared DB readers/writers must be inventoried before extraction?
7. Which hard gates are needed before shifting traffic?
8. When data mismatches occur, where do you stop and who holds abort authority?
9. Which success metrics reflect business outcomes and team autonomy?
10. If the pilot fails to cut lead time or operational costs jump sharply, what next?

### Analysis Hints

- Catalog has an owner and a concrete import pain point; it may be a strong candidate if data boundaries are clear enough.
- Reporting touches the transaction path less, yet requires lineage, freshness, privacy, and reconciliation; it is not automatically low risk.
- Payment has high criticality and side effects; prepare idempotency, reconciliation, and recovery before piloting it first.
- Inventory shared writers/transactions lower separability; refactor domain boundaries first.
- Keep scope narrow: extract the import/read path or one endpoint group, not all of Catalog and its database at once.
- Success criteria need baselines for DB load, import duration, p95, deployment lead time, data mismatches, and on-call effort.
- If benefits fall short, keep the module in a modular monolith or adjust boundaries; do not force further extraction just because a service was created.

## 38. Practical Exercise: Building a Dependency Inventory

Pick a candidate module and build a table:

| Consumer | Dependency type | Resource | Access direction | Frequency | Owner | Plan |
|---|---|---|---|---|---|---|
| Order API | SQL | product table | Read | High | Order | Replace with API/read model |
| Admin portal | HTTP | Catalog API | Read/write | Medium | Catalog | Keep contract |
| Import job | SQL | product table | Write | Batch | Catalog | Move to new service |
| Reporting | SQL | product view | Read | Hourly | Data | CDC/read model |
| Search indexer | Event | ProductChanged | Consume | High | Search | Version event schema |

Then answer:

- Are there direct writers outside the domain owner's control?
- Are there cross-domain SQL joins?
- Are there off-hours batch jobs missing from the deployment inventory?
- Are there ownerless consumers?
- Are there dependency cycles?
- Are there unversioned contracts?
- Can usage be measured to confirm old paths are no longer called?

Never proceed to cutover without understanding hidden access paths such as cron jobs, stored procedures, BI tools, scripts, and support operations.

## 39. Conclusion

Choosing the first service is an exercise in **optimizing value while controlling risk and separability**, not picking the smallest, trendiest, or most talked-about module. Value must tie to pain points and baselines; risk must account for business/data/security/operations; separability must be proven through domain ownership, data authority, contracts, and independent release capability.

If boundaries remain unclear, build a modular monolith, remove dependency cycles, and clarify ownership first. When a candidate is ready, extract a narrow slice using strangler/branch-by-abstraction patterns, manage data migration and contract compatibility, roll out incrementally, monitor business invariants, and maintain explicit stop criteria. After the pilot, measure both outcomes and operational costs before deciding the next step.

**A good first service does not merely run in its own process; it proves that a capability can be owned, changed, deployed, and operated independently with real benefits while keeping risks within accepted limits.**
