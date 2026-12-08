# Evaluating When to Re-Consolidate Services

> **Topic:** Software Design · System Architecture · Microservices  
> **Knowledge Area:** Architecture Modernization  
> **Goal:** Determine when to consolidate microservices back into a larger deployment unit or a modular monolith, how to weigh benefits and risks, and how to transition safely while preserving domain boundaries, data ownership, and required resilience.

## 1. Why Is Re-Consolidating Services Sometimes Necessary?

Microservices are typically split so teams can develop, deploy, and scale independently. Over time, however, initial boundaries may stop making sense:

- A team creates too many tiny services, each holding only a few endpoints and minimal logic.
- Services chatter constantly over the network to finish one simple operation.
- A single business change requires editing and releasing multiple services simultaneously.
- Services share a database or mutate the same dataset, blurring ownership.
- One service cannot be tested without running four or five other services.
- CI/CD, dashboards, secrets, certificates, deployment manifests, and on-call overhead grow faster than the value of independence.
- Services share the same owner, same release cadence, same SLOs, and same load profile.
- Teams spend more time debugging network errors, version mismatches, and distributed traces than building business features.

Example order creation flow:

~~~text
Checkout API
    |
    v
Order Validation Service
    |
    v
Order Pricing Service
    |
    v
Order Rules Service
    |
    v
Order Persistence Service
    |
    v
Order Event Service
~~~

If all five services belong to one bounded context, share one team, frequently deploy together, and invoke one another within every request, splitting them into five processes creates more overhead than value.

An alternative organization:

~~~text
Order Module
  ├── Validation
  ├── Pricing orchestration
  ├── Business rules
  ├── Persistence
  └── Outbox/event publishing
          |
          v
     Other bounded contexts
~~~

`Order Module` can live inside a modular monolith or a unified deployment service while internal modules retain explicit responsibilities and APIs.

**Re-consolidating services is a boundary-design and operational decision.** It can cut distributed communication, shrink deployment unit counts, and simplify business transactions. Done poorly, it creates an oversized service, a broad blast radius, or forfeits independent scaling and release capability.

## 2. Distinguishing Deployment Consolidation from Domain Consolidation

At least three levels of change are often lumped together as "merging services":

| Level | Change | Outcome |
|---|---|---|
| **Deployment consolidation** | Multiple processes/containers packaged and released as one unit | Reduces deployment/operational overhead; modules may stay separated |
| **Runtime and communication consolidation** | Logic moves into the same process, replacing network calls with in-process calls | Cuts network hops and distributed failure points |
| **Domain/data ownership consolidation** | Merging business responsibilities, data models, or sources of truth | Alters bounded contexts, ownership, and semantics |

These three levels do not have to happen together.

For instance, two modules in the same bounded context can deploy inside one container while preserving package/API boundaries. One service can merge runtimes with another while keeping two schemas or two data modules until migration completes.

Conversely, placing two databases onto the same physical cluster does not automatically merge two domains. Distinguish **physical infrastructure**, **logical boundaries**, and **business ownership**.

## 3. Microservices, Modular Monoliths, and Distributed Monoliths

**Well-bounded microservices** typically feature clear domain ownership, contracted communication, owned data, controlled changes, and independent deployability when needed.

A **modular monolith** is a single deployment unit whose internals maintain explicit modules with clear responsibilities, dependencies, and internal APIs. It lowers network and deployment overhead while preserving domain structure.

A **distributed monolith** consists of multiple tightly coupled services/processes: forced simultaneous deployments, synchronized schema changes, dense synchronous chattering, and inability to operate independently. It pays both distributed system costs and monolithic coupling costs.

~~~text
Well-bounded microservices:
  Order  ---- contract ----> Payment
    |                         |
  own data                  own data
  deploy independently     deploy independently

Modular monolith:
  Application
    ├── Order module
    ├── Inventory module
    └── Reporting module
  Explicit module APIs and ownership

Distributed monolith:
  Service A <---- synchronous dependency ----> Service B
       ^                                         |
       +------------- lockstep release ----------+
~~~

The goal of consolidation is usually transforming a cluster of services behaving like a distributed monolith into **a single runtime with strong module boundaries**, or redesigning into genuinely independent services.

Never assume a modular monolith is a step backward. It is a valid architectural choice, especially when team scale, workloads, and domains do not yet warrant distribution.

## 4. Signals That Warrant Evaluating Consolidation

### 4.1. Overly Tiny Services with Little Independent Responsibility

A service might only:

- Forward requests to another service.
- Map a handful of fields without distinct domain logic.
- Read the same database as its caller.
- Deploy only when a parent service changes.
- Lack a dedicated owner or SLO.
- Lack distinct scaling or security needs.

A small service is not automatically wrong. Evaluate **whether the cost of a network boundary is justified by the independence it provides**.

### 4.2. Excessive Internal Communication

Signals:

- A single request requires many HTTP/gRPC hops within one domain workflow.
- Services call each other sequentially, compounding latency.
- Multiple RPCs exist solely to fetch data a single local transaction could read.
- Multi-layered retries and timeouts make flows unpredictable.
- Traces show significant time spent in network overhead or inter-service queueing.

Example:

~~~text
A → B → C → D
~~~

If A, B, C, and D share one domain and every request traverses all four hops, converting some calls to in-process module calls cuts latency and failure points.

### 4.3. Frequent Synchronized Releases

If a simple change forces:

1. Releasing service A.
2. Waiting for service B compatibility.
3. Releasing service B.
4. Waiting for service C.
5. Updating configs across all three.
6. Rolling back all together if one fails.

then current boundaries fail to provide expected deployment independence.

However, **one coordinated deployment for a major migration** does not suffice to conclude a merge is needed. Examine frequency, root causes, and duration of the coupling.

### 4.4. Fragmented Data and Transactions

Signals:

- Two services write to tables belonging to one business operation.
- An operation needs distributed transactions or complex sagas despite essentially local logic.
- Services continually read each other's internal data over APIs.
- Nobody can tell which service is the source of truth.
- Every schema change forces multiple teams to edit concurrently.

If data belongs to one bounded context and frequently needs atomicity, consolidating runtimes or ownership simplifies the model. Yet if data represents two independent domains, wanting a single SQL transaction alone is insufficient reason to merge domains.

### 4.5. Operational Costs Exceed the Value of Independence

Measure costs:

- Number of deployment units, pipelines, manifests, and secrets.
- Number of dashboards, alerts, certificates, and service accounts.
- On-call handoffs and incident tickets from inter-service failures.
- Baseline compute cost of low-traffic services.
- Observability and network transfer costs.
- Build, test, release, and troubleshooting time.
- Engineering time spent coordinating rather than doing domain work.

A low-traffic service can still earn its keep if it guards a critical trust boundary or failure domain. Low cost is not the sole criterion.

## 5. Signals Against Consolidating

Some boundaries must remain even when running multiple services costs extra.

### 5.1. Different Bounded Contexts and Business Languages

Payment, Order, and Inventory have distinct concepts, states, and invariants. Merging them merely because one screen displays data from all three blurs ownership and breeds a bloated domain model.

### 5.2. Different Security or Compliance Requirements

A service handling payment details, sensitive identity data, or privileged admin tasks may need:

- Dedicated access privileges.
- Separate network isolation.
- Distinct auditing and retention.
- Separate release/approval workflows.
- Separate production access restrictions.

Consolidating can widen trust boundaries and enlarge the blast radius if a credential or process is compromised.

### 5.3. Different SLOs, Loads, and Scaling Profiles

For example, a Notification worker processes millions of background messages while Order API requires low latency. Sharing a process and resource pool lets batch workloads starve CPU, memory, connections, or threads on the request-serving path.

### 5.4. Required Fault Isolation

A service may intentionally be isolated so its crashes never take down other flows. Merging runtimes without bulkheads, resource limits, and failure isolation lets a local bug knock out the whole application.

### 5.5. Different Ownership and Development Cadences

Two teams with distinct release schedules, skills, goals, and accountabilities may need separate deployment boundaries. Merging codebases without resolving ownership invites contention and coordination friction.

**Never merge solely because a service has low traffic.** Identify which valuable boundary that service protects.

## 6. Decision Criteria: Multi-Dimensional Evaluation

Consolidation decisions should weigh at least these dimensions:

| Criterion | Favors consolidating when | Favors keeping separate when |
|---|---|---|
| Domain | Same bounded context, shared invariants | Different languages/domains |
| Cohesion | Logic frequently changes together | Changes independently |
| Coupling | Dense synchronous calls, lockstep releases | Stable contracts, loose coupling |
| Data ownership | Same owner and atomicity required | Each service has its own source of truth |
| Scaling | Similar load and resource profiles | One side needs distinct scaling |
| Availability | Can share a failure domain | Needs dedicated fault isolation |
| Security | Identical trust level | Differing data/permissions/compliance |
| Team | Same team, same lifecycle | Different owners, release autonomy matters |
| Operations | High overhead without commensurate value | Separation aids independent on-call/rollout |
| Cost | Measurable savings after migration costs | Consolidation and coupling costs exceed savings |
| Latency | Network hops create bottlenecks | Network boundary adds value cheaply |
| Evolution | Frequently changing identical contracts | Contracts need long-term stability |

Never rely on one criterion alone. Sharing a team and a database is a clue, yet not proof of sharing a domain.

## 7. Measuring Cohesion and Coupling Before Deciding

**Cohesion** reflects whether parts inside a service/module serve a unified business purpose.

**Coupling** reflects how strongly one part depends on changes or state in another.

Collect:

- Number of times Service A calls Service B per business transaction.
- Percentage of requests traversing multiple services in the same bounded context.
- Frequency two services are edited in the same change set.
- Frequency of coordinated deployments.
- Number of shared database tables or cross-service writes.
- Number of contract changes causing consumer failures.
- Share of incidents rooted in dependency chains.
- Number of service owners involved in a simple change.

Dependency graph example:

~~~text
Checkout
  ├── Order Validation
  ├── Pricing Rules
  ├── Tax Calculation
  ├── Order Persistence
  └── Event Publisher
~~~

If every node always changes together without independent scaling/security needs, this cluster is a consolidation candidate. If Tax Calculation serves many other domains with distinct semantics/ownership, keeping its boundary makes sense.

**Do not count HTTP calls and merge by a rigid threshold.** One cross-domain call can be a clean boundary; a hundred calls between modules in the same domain suggest poor design.

## 8. Use Operational Data Instead of Gut Feel

Before deciding, gather a baseline over a representative window:

- Request rates, peaks, and seasonality.
- p50/p95/p99 latencies by dependency.
- Network hops and bytes per transaction.
- Retries, timeouts, circuit-breaker trips, and bulkhead rejections.
- CPU/memory/GC and connection pool usage.
- Queue lag and background workloads.
- Deployment frequency and lead time.
- Change failure rate and rollback frequency.
- Incident counts, MTTR, and dependency-related incidents.
- Compute, network, broker, storage, and observability costs.
- Team coordination and on-call burden.

Compare **current cost** against **projected post-consolidation cost**, factoring in:

1. Saved runtime overhead.
2. Reduced network calls and transfers.
3. Reduced pipelines/monitoring/secrets.
4. Whether resource pooling improves efficiency or triggers contention.
5. Migration and data movement effort.
6. Test/release coordination.
7. Blast-radius and downtime risks.
8. Cost to revert or re-split if the decision proves wrong.

Without a baseline, you cannot prove consolidation improved the architecture.

## 9. Quantitative Evaluation Model

Each dimension can be scored 1–5, though scores guide discussion rather than replacing engineering judgment:

| Dimension | Score 1 | Score 5 |
|---|---|---|
| Shared bounded context | Clearly independent domains | Single domain/invariants |
| Co-change frequency | Rarely | Almost always |
| Internal communication | Sparse, async/stable contracts | Dense, synchronous, chatty |
| Data ownership | Clear boundaries | Shared writes/ambiguous ownership |
| Scaling profile | Vastly different | Nearly identical |
| Release independence | Essential | Minimal practical value |
| Security boundary | Isolation required | Identical trust level |
| Operational overhead | Low | High relative to received value |

Weighted tables tailored to organizational criticality can help, yet never mechanically sum a "merge score" to auto-merge. A hard-stop rule like **differing trust boundaries** or **needed fault isolation** outweighs any total score.

Sample decision record:

~~~text
Candidate services:
  order-validation
  order-pricing
  order-persistence

Evidence:
  Same bounded context: yes
  Shared owner: yes
  Lockstep releases: frequent
  Internal synchronous calls: high
  Independent scaling: no
  Separate security boundary: no

Potential benefits:
  fewer network hops
  simpler transaction handling
  fewer deployment units

Risks:
  larger process blast radius
  shared resource contention
  larger build/test scope

Decision:
  consolidate runtime into order-api
  preserve module interfaces and data ownership rules
  keep payment as independent domain service

Review after:
  two release cycles and one peak-load test
~~~

Values above are illustrative. Real decisions require traces, deployment history, cost data, and owners.

## 10. Distinguishing Service Boundaries from Code Module Boundaries

When consolidating runtimes, preserve module boundaries:

~~~text
order-api/
  order-domain/
    model/
    application/
    ports/
  pricing-module/
    api/
    model/
    application/
  persistence-adapter/
  event-publishing/
~~~

Principles:

- Modules access another module's data only via published interfaces.
- Never access private repositories/tables across modules arbitrarily.
- Never collapse domain types globally into one giant model.
- Maintain clear dependency direction: application/domain must not depend on concrete infrastructure.
- Zero circular dependencies.
- Keep module-level tests and internal contract tests.
- Assign clear package/module ownership.
- Keep future re-extraction feasible via existing interfaces.

**Consolidating processes is not a license to abandon encapsulation.** If every module edits every table and calls every class, a modular monolith decays rapidly into a big ball of mud.

## 11. Choosing the Target: Modular Monolith or a Larger Service?

### Modular Monolith

Fits when:

- Multiple capabilities share a bounded context.
- One team or tightly aligned group owns them.
- Frequent internal transactions are needed.
- Workloads do not yet require independent scaling.
- A single release unit is acceptable.
- You want lower distributed ops overhead while keeping module boundaries.

### Consolidated Service

Fits when:

- A service boundary and network API toward other domains remain necessary.
- Several tiny services inside one domain fit nicely as one process/deployment.
- You want to preserve domain-level API/service identity while cutting process count.
- Independent deployment from other domains remains valuable.

### Keep Separate Microservices

Fits when:

- Independent bounded contexts and ownership exist.
- Scaling profiles diverge clearly.
- Security/compliance/fault isolation demand separation.
- Contracts are stable with few lockstep changes.
- Teams have independent operational maturity and benefits are evidenced.

Hybrid topologies work well: a modular monolith for the Order domain, a separate Payment service, a separate Inventory service, and async Notification workers.

## 12. Costs to Calculate When Consolidating

Consolidating can reduce:

- Minimum pod counts and idle resources.
- Load balancers, service discovery records, and certificates.
- Network transfers and proxy hops.
- Pipelines, manifests, and secrets.
- Broker messages used solely for unnecessary internal chatter.
- Logs/traces and service-to-service ops overhead.
- Release coordination and management.

Yet it can increase:

- Per-process CPU/RAM footprint.
- Build times and test scopes.
- Shared runtime contention.
- Blast radius from memory leaks or process crashes.
- Rollout duration and risk.
- Difficulty scaling one heavy module independently.
- Difficulty isolating internal access privileges.
- Organizational friction if team ownership is not redesigned.

Model:

~~~text
Net value of consolidation
  = avoidable infrastructure cost
  + avoidable operational cost
  + value of simpler transactions/latency
  - migration cost
  - additional shared-runtime cost
  - added failure/blast-radius risk
  - lost independent scaling/release value
~~~

Do not just compare total pod counts before and after. One merged service needing 8 CPU/16 GB and scaling to one module's peak can cost more than three small services with distinct resource profiles.

## 13. Transaction Boundaries Are a Strong Reason, Not the Only Reason

Suppose Order Validation, Pricing, and Persistence share a single business transaction:

~~~text
BEGIN
  validate order
  calculate final amount
  reserve order record
COMMIT
~~~

Across separate processes, they might need sagas or compensating writes despite sharing one domain and needing no independence.

Moving them into one runtime enables:

- Using an appropriate local database transaction.
- Eliminating network timeouts between steps.
- Simplifying rollbacks and exception handling.
- Reducing intermediate states and internal reconciliation.

Yet **never merge Payment into Order solely to share one database transaction** if Payment has a ledger, provider side effects, and independent audit requirements. Calls to external payment providers still cannot become atomic via a local DB transaction.

Distinguish:

- Internal transactions within one bounded context.
- Distributed transactions across multiple bounded contexts.
- External side effects like charges, emails, and shipments.
- Intentional eventual consistency.

Consolidating simplifies transactions when old boundaries artificially split logic belonging to one owner; it does not eliminate sagas across real domain boundaries.

## 14. Data Ownership and Databases After Consolidation

Three common options:

1. **Keep schemas/tables separated by module:** lower migration risk, clearer ownership, can share one DB engine/cluster.
2. **Merge schemas and data models:** suitable when domains truly unify, requiring migrations and new ownership.
3. **Share runtime while keeping separate databases:** removes inter-service network calls for logic while retaining separate persistence/failure boundaries; DB network hops still remain.

~~~text
Consolidated application
  ├── Order module ----> order schema
  ├── Pricing module --> pricing schema
  └── Rules module ----> rules schema
~~~

Even on a shared database instance, preserve:

- Table/schema ownership.
- Migration ownership.
- Access policies.
- Naming conventions.
- Data retention and classification.
- Query boundaries.
- Audit semantics.

Never let Module A join/update Module B's tables simply because they share a process. When a module needs outside data, use module APIs or published queries/read models.

## 15. API and Event Contracts Post-Consolidation

Once two services share a process, internal HTTP APIs can become module interfaces. However, contracts used by external consumers must remain stable or follow explicit migrations.

~~~text
Before:
  Checkout → Pricing HTTP API → Pricing DB

After:
  Checkout application
      |
      v
  Pricing module interface
      |
      v
  Pricing repository
~~~

Prerequisites:

- Classify APIs as public, internal, or deprecated.
- Preserve external API behavior during transition.
- Migrate internal consumers step by step.
- Never drop event contracts external consumers still rely on.
- Preserve event IDs, ordering, and idempotency semantics.
- Avoid publishing duplicate events from both the old service and new module without clear dedup/ownership.
- Version schemas and data transformations per contract.
- Update service catalogs, dependency graphs, and runbooks.

**Removing a network hop does not mean removing contracts.** Module boundaries still need semantic interfaces and tests.

## 16. Team Ownership and Organization

Services owned by one team are generally easier to merge when lifecycles align. Yet team structure alone is not proof of bounded contexts.

Before merging, clarify:

- Who owns code/modules post-consolidation?
- Who reviews changes per module?
- Who handles on-call for shared runtime failures?
- Who approves schemas and migrations?
- Who accesses production data?
- Can one team release changes to its module without blocking on another?
- Can code ownership and `CODEOWNERS` split by module?
- When one module needs separate scaling, who decides to re-split?

If two teams hold distinct business responsibilities, align ownership before merging deployments. Otherwise a single large runtime becomes shared turf for conflicts.

## 17. Scaling: Consolidation Can Raise Costs

Suppose:

- Pricing module needs 1 CPU.
- Reporting module needs 8 CPU.
- Running separately, Pricing stays at 2 replicas while Reporting scales with batches.
- Post-consolidation, every replica bundles both modules.

If Reporting needs 10 replicas at peak, you may end up running 10 Pricing instances unnecessarily. If batch workloads allocate heavy memory, Order API suffers GC pressure.

Mitigations if still consolidating:

- Keep worker workloads out of request-serving processes.
- Use resource pools/bulkheads and bounded concurrency.
- Never run heavy batches on request-path executors.
- Use controlled feature flags or deployment profiles if a module need not run on every replica.
- Track cost per request and saturation post-merge.
- Keep runtime separation feasible if scaling profiles diverge further.

**Scaling independence is real architectural value.** Do not trade it away if lowering service counts forces scaling every module to the heaviest module's peak.

## 18. Fault Isolation and Blast Radius

When multiple services share one process:

- One crash can bring down all modules.
- A memory leak in one module affects the entire process.
- Deadlocks or thread starvation can block multiple endpoints.
- A bad deploy impacts all bundled capabilities.
- A leaked credential grants broader access unless privileges stay separated.

Reduce risk with:

- Bounded thread/connection pools.
- Bulkheads for heavy workloads.
- Timeouts and cancellation.
- Resource limits/quotas.
- Separate worker deployments for long jobs.
- Feature flags/canaries and rollbacks.
- Process-level isolation for modules with distinct risk profiles.
- Least privilege at DB/schema/secret and API boundaries.

Still, in-process bulkheads are not identical to process isolation. If a module requires strict fault containment, keeping it in its own service makes sense.

## 19. Security Boundaries When Consolidating

Before merging, evaluate:

- Is there sensitive data only one service may access?
- Are there dedicated workload identities with narrow scopes?
- Are there distinct network policies or egress restrictions?
- Are actor/domain audit trails required?
- Must separate secrets/certificates remain isolated?
- Are there differing data residency or compliance requirements?
- Does one module perform privileged admin actions others must not?
- Can authorization checks stay enforced at module boundaries?

A shared process can elevate effective privileges across all in-process code if everything shares one credential. DB roles/schema grants and module-level policies help, yet few languages/runtimes strongly sandbox modules inside one process.

**If consolidation weakens privilege separation or auditing, treat that loss as an architectural risk.**

## 20. Latency and Networking: Measure Real Gains

Suppose a request traverses three sequential services:

~~~text
A → B: 25 ms
B → C: 30 ms
C → D: 20 ms
Processing: 40 ms
Total: ~115 ms excluding queueing/retries
~~~

Moving B, C, and D into one process within the same domain removes network hops and connection management. Total latency still depends on database queries, locks, CPU, and algorithms.

Never estimate end-to-end p95 by summing individual hop p95s when distributions and correlations vary. Use distributed traces to examine critical paths.

Post-merge, measure:

- End-to-end p50/p95/p99.
- CPU time and DB time.
- Network calls/bytes.
- GC pauses and thread contention.
- Lock waits and connection pool saturation.
- Error rates and rollback frequency.

If latency barely improves, consolidation value may lie in lower operational cost or simpler ownership. Record accurate goals instead of claiming unproven performance wins.

## 21. Migration Strategy: Consolidating Step by Step

You do not need to merge everything at once. A phased roadmap:

1. **Baseline:** measure dependencies, traffic, deploy history, costs, and SLOs.
2. **Target boundary:** define modules, public contracts, data ownership, and failure boundaries.
3. **Create target module:** bring code into the new module without shifting traffic yet.
4. **Characterization tests:** lock in current behavior, including errors and edge cases.
5. **Compatibility adapters:** keep existing APIs running while migrating consumers.
6. **Data plan:** retain schemas, migrate, or consolidate with checkpoints.
7. **Shadow validation:** run new logic on representative inputs and compare outputs without side effects.
8. **Canary routing:** shift a slice of traffic or a group of use cases.
9. **Expand:** gradually move consumers, workers, and scheduled jobs.
10. **Decommission:** shut down old services once zero traffic/dependencies are proven.
11. **Observe:** track SLOs, costs, incidents, and resource contention post-merge.
12. **Review:** decide whether to keep the layout, adjust modules, or re-split if evidence dictates.

Select reversible steps and never let two places hold simultaneous write authority over the source of truth.

## 22. Strangler Pattern When Moving Logic into a Consolidated Service

Use a facade/router to shift capabilities incrementally:

~~~text
External API
     |
     v
Compatibility Facade
     |
     +---- old route ----> Legacy Service
     |
     +---- new route ----> Consolidated Module
~~~

Over time, traffic shifts to the new module while the facade preserves external contracts during migration.

Guidelines:

- Routing must remain deterministic per request/tenant/operation; never split randomly when consistency is needed.
- Never allow both implementations to write to the same source of truth.
- Carry correlation IDs for comparison.
- Shadow mode must never fire external side effects.
- Rollback routes must understand which version wrote existing data.
- Maintain compatibility long enough for legacy consumers.
- Delete the facade only once usage telemetry confirms zero remaining consumers.

## 23. Data Migration: Avoiding Uncontrolled Dual-Writes

When merging databases/schemas, the biggest risk is data changing mid-move.

A safe workflow:

~~~text
Old source of truth
       |
       | snapshot + CDC/change log
       v
New target schema
       |
       v
Backfill historical data
       |
       v
Catch up incremental changes
       |
       v
Compare counts, keys, sums, invariants
       |
       v
Controlled write cutover
       |
       v
Verify and retire old writer
~~~

Principles:

- Use stable keys, mappings, and versions.
- Ensure backfills have checkpoints, retries, and idempotency.
- Compare counts, aggregate totals, keyed records, and business invariants.
- Transfer write authority at an explicit point.
- Handle events/transactions arriving inside the cutover window.
- Maintain backups and rollback/compensation plans.
- Never keep two parallel writers indefinitely.

**Dual-writing** two independent databases risks one succeeding while the other fails. When temporary dual-write is unavoidable, require outbox/change logs, retries, reconciliation, and authoritative source rules.

## 24. Event Migration and Consumer Safety

When two legacy services emitted events, post-merge a single module may publish them. Avoid:

- Duplicate events fired by both old and new services.
- Dropped events from an unmigrated outbox.
- Changed event ordering from altered partition keys.
- Consumers failing to parse new schemas.
- Replays from old offsets causing duplicate side effects.
- Lost trace/correlation context.

A migration plan:

1. Assign publisher authority per event type.
2. Preserve `eventId` and `aggregateId` semantics.
3. Use the target runtime's outbox or verified delivery path.
4. Keep consumer contracts independent of internal module calls.
5. Track old/new publisher metrics.
6. Establish cutover watermarks and reconciliation.
7. Disable old publishers only after verifying target emits complete events.
8. Monitor consumer lag and DLQs post-cutover.

Never delete topics or shorten retention before confirming consumer and DR/replay needs.

## 25. Compatibility and Versioning During Transition

External consumers may keep calling old endpoints after logic moves into the new module. Keep compatible facades/adapters:

- Preserve methods/paths and response shapes.
- Preserve error codes/statuses.
- Preserve authorization/audiences and tenant semantics.
- Preserve idempotency keys and retry behavior.
- Preserve pagination/ordering guarantees.
- Preserve event schemas and delivery semantics.
- Maintain deprecation schedules for obsolete endpoints.
- Track consumer versions and actual traffic.

Internal APIs can gradually turn into module interfaces, while **consumer-facing contracts** change strictly under versioning and migration policies.

## 26. Testing Strategy for Consolidation

Verify across multiple levels:

### Unit/Module Tests

- Domain invariants and state transitions.
- Module interfaces and dependency direction.
- Data access ownership.
- Validation and error mapping.

### Contract Tests

- External APIs remain compatible.
- Events preserve valid schemas/semantics.
- Existing consumers keep passing.
- Idempotency and retry behaviors hold.

### Integration Tests

- Database transactions and migrations.
- Outbox/consumer flows.
- Authentication/authorization.
- Configs, secrets, and external adapters.

### Performance/Load Tests

- Peak traffic and bursts.
- Resource contention between modules.
- DB connection pools and thread pools.
- GC/heap and startup times.
- Latency vs. baseline.
- Scale-up/scale-down behavior.

### Resilience Tests

- Database/network timeouts.
- Broker outages and backlogs.
- One heavy or failing module.
- Process restarts and deployment rollbacks.
- Dependency unavailability.
- Failover/restore if scope is impacted.

**Tests must prove more than just that the new app boots.** They must prove critical behaviors and SLOs still pass under the changed runtime boundaries.

## 27. Rollout and Rollback

A controlled rollout:

~~~text
Build target application
       |
       v
Deploy dark / no production traffic
       |
       v
Smoke + contract + integration tests
       |
       v
Shadow traffic (read-only / side-effect disabled)
       |
       v
Canary small traffic slice
       |
       v
Compare SLO and business outcomes
       |
       +---- bad --> route back / rollback
       |
       +---- good --> gradually expand
                       |
                       v
                  full cutover
                       |
                       v
                  decommission old units
~~~

Rollback must answer:

- Has the database already migrated or written under new schemas?
- Can the old version still read new data?
- Can old consumers understand emitted events?
- Did external side effects already fire?
- Can traffic route back without duplicating writes?
- Is forward-fix or a compensating transaction required instead of DB restore?

Rolling back a deployment does not automatically undo data migrations. **Code rollback and data rollback are two separate plans.**

## 28. Signs Consolidation Succeeded

Post-merge, check:

- Network hops and internal RPC calls dropped as planned.
- p95/p99 latency improved or stayed within SLOs.
- Deployment units/pipelines/secrets/alerts genuinely decreased.
- Team release coordination became simpler.
- Data ownership and module APIs became clearer.
- Incidents from shared processes or resource contention did not increase.
- Module tests and contract tests remain fast and easy to run.
- One module can change without touching every other module.
- Compute/network/observability costs dropped or yielded clear net benefits.
- Rollback and recovery remain viable.
- No legacy consumers or jobs quietly call decommissioned services.

Do not measure success solely by reducing service count from 8 to 3. Service count is a structural metric, not a business outcome.

## 29. Example: Consolidating Small Services in the Order Domain

Suppose four services exist:

| Service | Current responsibility | Observation |
|---|---|---|
| Order Validation | Validates inputs and states | Used only inside Order |
| Order Pricing Adapter | Orchestrates pricing | Calls Pricing Rules over network |
| Order Persistence | Writes Order DB | Serves only Order |
| Order Event Publisher | Reads outbox and emits events | Same owner/lifecycle |

They share one team, deploy cadence, and SLOs, and frequently change together. Checkout calls these services sequentially.

A sound decision may consolidate them into **Order API** containing modules:

~~~text
Order API
  ├── Validation module
  ├── Pricing orchestration module
  ├── Order repository module
  └── Outbox publisher module
~~~

Expected benefits:

- Fewer network hops within the same domain.
- Local transactions for order state + outbox.
- Fewer deployment units and secrets.
- Simpler integration tests.
- End-to-end ownership by one team.

Boundaries preserved:

- Pricing Rules may stay an independent domain service if shared by multiple domains.
- Payment stays independent for ledger/provider side effects and security boundaries.
- Outbox publisher can keep a separate worker/process if background load scales differently.
- Module APIs and table ownership remain explicit.
- Schemas are not collapsed into one shared table.

## 30. Example: Never Merge Payment and Order Simply Because They Share a Screen

Checkout needs Payment status to display order state. That does not put Order and Payment in the same domain.

Payment may require:

- An append-only ledger.
- Provider reconciliation.
- PCI/security controls depending on processing scope.
- Dedicated privileges and audits.
- Idempotency for charges/refunds.
- Different SLOs and incident responses.
- Multiple payment provider integrations.
- Independent releases for compliance/security patches.

Order can own the order lifecycle and hold a **projection/reference** of payment status. Both services communicate via appropriate contracts/events.

Merging just to save one HTTP call breaks the boundary protecting money and enlarges blast radius. Latency can be improved with read models or API composition while keeping Payment independent.

## 31. Example: Consolidating Services While Keeping Dedicated Workers

Suppose Order Validation and Order Calculation merge into Order API, yet PDF generation is CPU-heavy and takes several seconds.

~~~text
Order Application
   |
   +--> Synchronous request modules
   |
   +--> Durable job queue
             |
             v
        PDF Worker Deployment
          - separate concurrency
          - CPU optimized
          - bounded queue
~~~

Sharing a domain does not force sharing one process. Workloads with distinct resource profiles can retain separate deployments while code/domain modules live in the same repository or bounded context.

**Runtime boundaries should mirror scaling and fault-isolation needs**, not merely source-code boundaries.

## 32. Risks of Creating an Oversized Service

Post-consolidation, watch for:

- Growing build/test times.
- Slow startup and readiness.
- Rising heap/GC pressure.
- One bug taking down multiple capabilities.
- Shared resource pools and starvation.
- Deployments requiring multi-team coordination.
- Overly broad security permissions.
- Blurred code ownership.
- Eroded module dependencies.
- Scaling the entire app to the heaviest workload.
- Complex rollbacks spanning multiple schemas and consumers.

If these symptoms emerge, re-extracting a slice may be warranted. The goal is not minimizing service counts at all costs; it is matching boundaries to domains, teams, scaling, and failure models.

## 33. When to Re-Split After Consolidation?

Consolidating may be right today and stop fitting as the system evolves.

Re-evaluate splitting when:

- One module clearly needs independent scaling.
- One module has divergent SLO or availability requirements.
- One team/domain needs its own release cadence.
- Security/compliance demands an isolated trust boundary.
- A module has a sufficiently independent dependency graph and stable contracts.
- Shared runtime contention or blast radius becomes unacceptable.
- A module has evidenced technical reasons for a different language/runtime/platform.

Re-splitting follows the inverse migration flow: verify module boundaries, build API/event contracts, transfer data ownership, instrument, canary, and retire old internal code.

**Never view re-splitting as failure.** Architecture should evolve as workloads, teams, and business demands evolve.

## 34. Sample Architecture Decision Record

~~~text
Title:
  Consolidate order-validation and order-persistence

Status:
  Proposed / Accepted / Superseded

Context:
  Current deployment units, dependencies, incidents and cost.
  Business capability and bounded context.

Evidence:
  Calls per transaction
  p95/p99 latency
  Co-change and lockstep deploy frequency
  Shared data/transaction needs
  Scaling and resource profiles
  Security/failure boundaries
  Current and forecast costs

Options:
  A. Keep services independent
  B. Consolidate runtime, preserve modules
  C. Modular monolith
  D. Redesign contracts without consolidation

Decision:
  Selected option and rationale.

Consequences:
  Expected savings and benefits
  Lost independence and new risks
  Ownership and SLO changes

Migration:
  Steps, data plan, compatibility, canary, rollback

Guardrails:
  Performance, security, availability and cost limits

Review:
  Date or trigger after peak-load / release cycles
~~~

ADRs must document real evidence and trade-offs, not merely "the team thinks it feels simpler."

## 35. Anti-Patterns to Avoid

**1. Merging just to lower service count.** Fewer services do not automatically yield better architecture.

**2. Merging by team ownership while ignoring bounded contexts.** One team may own multiple domains that belong apart.

**3. Folding Payment into Order to save a network call.** Risks breaking ledger ownership, audits, and security boundaries.

**4. Merging modules into one process while sharing every thread/connection pool.** Heavy workloads starve interactive requests.

**5. Merging deployments and erasing module boundaries.** Code rapidly degrades into an unchangeable tangle.

**6. Merging databases before establishing sources of truth.** Causes duplicate writes and conflicting semantics.

**7. Indefinite dual-write.** One side succeeds while the other fails without clear reconciliation.

**8. Switching 100% traffic in one shot.** Hard to isolate defects and roll back.

**9. Running shadow traffic with side effects.** Triggers duplicate charges, emails, or shipments.

**10. Decommissioning services before auditing consumers.** Hidden jobs or old clients break silently.

**11. Deleting contract tests after switching to in-process calls.** Module boundaries still need verification.

**12. Benchmarking only happy paths.** Misses queueing, GC, DB locks, and peak loads.

**13. Ignoring divergent resource profiles.** A batch module forces the whole API to over-scale.

**14. Leaving broader secrets and permissions post-merge.** Expands credential blast radius.

**15. Rolling back code while forgetting data migrations.** Older versions cannot read newer schemas.

**16. Treating a shared database as proof domains merged.** Physical co-location does not determine ownership.

**17. Dumping all modules into one repo and calling it a modular monolith.** A modular monolith needs real dependency rules and boundaries.

**18. No clear owner post-merge.** Incidents and migrations get bounced between teams.

## 36. Checklist for Deciding Whether to Consolidate

1. Do the services belong to the same bounded context and business invariants?
2. Is there a single end-to-end accountable owner?
3. How often do these services change and release together?
4. Are there excessive unnecessary synchronous network calls between them?
5. Are internal transactions frequently fragmented?
6. Are there shared writes or ambiguous sources of truth?
7. Do workloads share scaling profiles and resource needs?
8. Are separate security, compliance, or fault isolation boundaries required?
9. Do teams genuinely need release/deployment independence?
10. Are current compute/network/broker/observability costs measured?
11. Are post-merge migration, testing, and ops costs estimated?
12. Can module boundaries remain clear post-consolidation?
13. Are external API/event contracts preserved?
14. Does data migration include checkpoints, idempotency, reconciliation, and rollback?
15. Is there a plan preventing two places from firing duplicate side effects?
16. Are peak loads, dependency failures, and resource contention tested?
17. Are canary and traffic rollback paths ready?
18. Are data and security change owners/approvers designated?
19. Are success criteria and post-merge review dates set?
20. Is re-splitting feasible if scaling, team, or security needs change?

## 37. Post-Consolidation Checklist

- [ ] Module boundaries and dependency rules enforced.
- [ ] No internal traffic mistakenly calls old services.
- [ ] External API/event contracts remain compatible.
- [ ] Database/table ownership clear with zero policy-violating cross-module writes.
- [ ] Outbox, event delivery, and idempotency verified.
- [ ] Secrets, workload identities, and authorization remain least privilege.
- [ ] p95/p99, throughput, and error rates within SLOs.
- [ ] CPU, memory, GC, threads, and DB connections unsaturated.
- [ ] Batch/background workloads isolated from request paths.
- [ ] Deployment, canary, and rollback tested.
- [ ] Dashboards, alerts, service catalogs, and runbooks updated.
- [ ] Owners and on-call rotations assumed accountability.
- [ ] Old services receive zero traffic and can decommission safely.
- [ ] Before/after costs reconciled against baseline.
- [ ] ADR records review triggers and lessons learned.

## 38. Self-Check Questions

**Scenario:** A system has four small services in the Order domain. Every checkout invokes all four sequentially. They share one owner, one database cluster, release together frequently, and need no independent scaling. Payment Service, however, maintains its own ledger, external provider integrations, and audits.

Answer:

1. Should the four Order services become a modular monolith or one deployment unit? Which evidence must be gathered?
2. Which module boundaries must remain to prevent shared code/data coupling?
3. Should Payment be consolidated just to eliminate one network hop? Why or why not?
4. If migrating Order data into a new schema, how do you preserve a single write authority and avoid dual-write?
5. Which contracts/APIs must remain compatible for existing clients?
6. Which tests prove latency, cost, and fault isolation post-merge?
7. What conditions would lead the team to split a module back out later?

A strong answer explicitly addresses **domain ownership, operational evidence, failure/security boundaries, data migration, and rollback**, rather than counting services alone.

## 39. Conclusion

**Re-consolidating services makes sense when current distributed boundaries create more cost than the value of independence they deliver.** Strong signals include shared bounded contexts, co-changing lifecycles, dense internal chattering, fragmented transactions, and lack of independent scaling/security/release needs.

A durable decision requires:

- **Evidence:** traces, deployment history, data ownership, costs, and workload measurements.
- **Right boundaries:** preserving valuable module APIs, domain semantics, and security boundaries.
- **Safe migration:** compatibility, checkpoints, idempotency, reconciliation, canaries, and rollbacks.
- **Verification:** post-merge SLOs, performance, resilience, costs, and developer workflows.
- **Adaptability:** watching signals to re-split once genuine independence needs arise.

**Core question:** *If two services routinely change together, call each other on every request, and do not need to scale independently, what measurable value does keeping them in two processes still provide—and if merged, how are data boundaries, access privileges, fault isolation, and re-split readiness protected?*

Good architecture does not maximize microservice count. It picks **boundaries matching domains, teams, workloads, and failure models today**, while staying adaptable when those conditions change.
