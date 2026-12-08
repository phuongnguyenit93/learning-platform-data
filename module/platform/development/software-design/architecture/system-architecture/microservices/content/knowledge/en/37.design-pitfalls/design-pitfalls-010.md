# Optimizing for Service Count Instead of Evolvability and Product Value

A mature microservices system is not measured by how many services, repositories, or running containers it has. Those numbers describe only deployment topology. Architectural value lies in whether the organization can **evolve the product safely, quickly, and under control**, deliver results to users, learn from real data, and operate the system at reasonable cost.

When an organization sets goals like "extract more microservices" or "increase the count of independent services," engineering teams easily optimize a countable metric instead of the real objective. One capability may be split into many tiny services, yet every change still edits multiple places, deploys on a shared schedule, waits on multi-team reviews, and requires tracing incidents across many boundaries. Conversely, a modular monolith with sound module boundaries sometimes lets a team ship features faster and more safely than a distributed system of dozens of services.

This lesson examines how to evaluate architecture by **evolvability and product value**, choose the right level of distribution, measure delivery and reliability outcomes, and evolve architectures based on evidence. The goal is not to shrink or inflate service count by formula, but to pick the structure that produces the best results given real staffing, domain, risk, and operational realities.

## 1. Learning Objectives

After this lesson, learners can:

- Explain why microservice count is not a direct measure of architectural quality.
- Distinguish technical outputs (services, repositories, deployments) from product outcomes (conversion, task completion, correctness, satisfaction).
- Evaluate evolvability via lead time, deployment independence, change failure rate, recovery time, and coordination cost.
- Analyze trade-offs across modular monoliths, service-oriented architecture, and microservices.
- Spot signs that an architecture is optimizing for service count over product needs.
- Define bounded contexts, ownership, data boundaries, and contracts around business behavior.
- Design balanced metrics across delivery, reliability, user experience, security, and cost.
- Use product experiments, telemetry, and user feedback to validate architectural decisions.
- Plan an evolutionary path from a monolith or distributed monolith toward a better-fitting structure.
- Avoid major architectural shifts driven solely by trends, vanity metrics, or org charts.

## 2. Technical Outputs vs. Product Outcomes

**Outputs** are what teams build or deploy. **Outcomes** are meaningful changes experienced by users or the business.

| Technical output | Outcome that matters |
|---|---|
| Creating 5 more microservices | Users complete journeys faster with fewer errors |
| Splitting a database | Data changes have clear owners, fewer incidents, and safer migrations |
| Adding an API gateway | Users enjoy reliable, secure, properly authorized access |
| Writing a platform SDK | Developers self-serve better with shorter onboarding time |
| Switching to event-driven | Workflows tolerate dependency outages and stay accurate |
| Increasing deployment frequency | Valuable features reach users sooner without raising errors |
| Building more dashboards | Teams detect and mitigate impacts faster |
| Creating more dedicated teams | Clearer decisions, shorter waits, fewer ownership gaps |

Service count can serve as inventory data, yet it never answers whether the organization is evolving better. A new service adds value only when it solves a concrete need: independent ownership, distinct scaling, failure isolation, security boundaries, or speed of change.

### 2.1. Comparing two architectures

**Architecture A:** 40 microservices across 12 teams. One checkout change needs 6 teams, 4 contract reviews, and 3 release windows. Time from request to production is 3 weeks. Incidents spend long stretches hunting for an owner.

**Architecture B:** 8 services aligned by bounded context, with some modules remaining in a modular monolith. The Checkout team ships most changes in 2 days backed by contract tests and canaries. End-to-end SLOs and business outcomes are measured.

Architecture B has fewer services yet delivers higher value. Conversely, if one service inside B must scale 20x independently or needs a separate security boundary, extracting it can be right. Count alone settles nothing.

## 3. Evolvability Is a System-Wide Property

A team may write code quickly yet wait days to release due to downstream consumers, database migrations, platform tickets, or approvals. Evolvability must be examined end-to-end:

~~~text
Product need / hypothesis
          |
          v
Design and decisions
          |
          v
Code + tests + contracts
          |
          v
Build + security checks
          |
          v
Deploy + rollout
          |
          v
Observe user outcomes
          |
          v
Learn / adjust
~~~

An architecture supports change when:

- Most changes stay inside one bounded context or one owning team.
- Contracts are stable so compatible changes do not force simultaneous consumer deploys.
- Data ownership is clear and migrations proceed incrementally.
- Automated tests guard critical boundaries and invariants.
- Teams can deploy, roll back, and observe their services within guardrails.
- Failure behaviors are explicit, avoiding uncontrolled retry chains or network cascades.
- Teams can test with small cohorts, measure impact, and stop changes when needed.

**Independent deployment does not mean zero coordination.** Changes to business contracts, shared data, security, or compliance still require review. The aim is cutting mandatory synchronization that creates no value.

## 4. Why Does Service Count Become a Vanity Metric?

A metric becomes a vanity metric when it looks impressive in reports yet fails to reflect outcomes the organization needs.

Examples:

- "Growing from 20 to 50 services" does not prove lead time dropped.
- "Every team owns 10 microservices" does not prove ownership is clear.
- "100% of services run on Kubernetes" does not prove the product is more reliable.
- "Every service has its own API" does not prove contracts can evolve independently.
- "All modules live in separate repositories" does not prove deployment boundaries make sense.

When service count becomes a KPI, organizations inadvertently incentivize:

1. Extracting tiny modules into services lacking independent operational needs.
2. Building APIs just to wrap single database tables.
3. Splitting controllers, business logic, and repositories into separate processes.
4. Spinning up new teams and on-call rotations before workload justifies them.
5. Pushing complexity onto platform, CI/CD, observability, and incident response.
6. Measuring success by polished architecture diagrams rather than user outcomes.

A sound architectural objective describes the product or operational problem to solve, never targeting a service count as the end goal.

## 5. Start from Product Value

Before extracting services or shifting architectures, map the user journey and desired outcomes.

Checkout example:

- Buyers finish orders in reasonable time.
- Prices, taxes, and fees display accurately.
- Payments are never double-charged.
- Inventory is never oversold.
- Order statuses stay clear even when dependencies time out.
- Users receive accurate notifications and can track orders.
- When one piece degrades, the rest degrades safely.

These outcomes guide architecture. If payment timeouts leave users unsure whether they were charged, adding another API service will not fix it. You need idempotency, unknown-outcome handling, reconciliation, telemetry, and a clear `Pending` UX.

### 5.1. North Star metrics and guardrail metrics

A product can pick a North Star metric capturing core value, paired with guardrails to prevent one-dimensional optimization.

Examples:

| Metric | Purpose |
|---|---|
| Completed checkouts per eligible user | Measures primary journey outcome |
| Payment duplicate rate | Protects transaction correctness |
| Checkout p95 latency | Protects speed experience |
| Inventory oversell incidents | Protects stock commitments |
| Refund/support contact rate | Detects post-transaction friction |
| Service availability/SLO | Protects service reliability |
| Cost per completed order | Tracks operational efficiency |
| Change failure rate | Tracks delivery risk |

Never let a North Star metric mask severe bugs. Boosting conversion by removing confirmation steps could spike erroneous charges; correctness and safety must act as hard guardrails.

## 6. Architecture Must Support the Product Learning Loop

Teams need to ship hypotheses to small production slices, observe outcomes, and iterate.

~~~text
Hypothesis:
  "Shortening address confirmation will lift checkout completion"

        |
        v
Design change inside Checkout boundary
        |
        v
Feature flag / experiment cohort
        |
        v
Controlled canary or A/B test
        |
        v
Measure conversion + latency + correctness + support
        |
        v
Decision: keep / adjust / roll back
~~~

If a tiny change requires 5 teams deploying simultaneously, the organization loses rapid experimentation. Equally, if splitting too many services adds pipeline and release overhead to each, experimentation slows down too.

Architectures that enable product discovery let teams:

- Change behavior within a small blast radius.
- Maintain compatibility with the rest of the system.
- Decouple experiments from full user rollouts.
- Measure outcomes with telemetry.
- Roll back fast and recover data safely.
- Track versions/configs to see exactly what each cohort experienced.

## 7. Choosing Boundaries by Evolvability and Bounded Contexts

A bounded context is the scope where a domain model and ubiquitous language hold consistent meaning. It is usually the best starting point for ownership.

Examples:

| Bounded context | Frequent changes |
|---|---|
| Catalog | Attributes, categorization, publication status |
| Pricing | Quotes, promotions, tax/fee policies |
| Cart | Temporary selections, cart merging |
| Order | Order lifecycle, item snapshots, cancel/confirm |
| Payment | Authorization, capture, refunds, ledger |
| Inventory | Reservations, allocation, stock |
| Shipping | Shipments, carriers, tracking |
| Notification | Consent, templates, delivery status |

You do not need one service per context right away. Start with modules in one deployable while the domain shifts or before independent scaling/releasing is needed.

A context earns its own service when justified by:

- Frequent, independent changes.
- Distinct scaling profiles.
- High value from failure isolation.
- Dedicated security/data access boundaries.
- Sufficient ownership and operational capacity.
- Stable enough contracts.
- Benefits of independence outweighing distributed systems overhead.

## 8. Modular Monolith, Service-Oriented Architecture, and Microservices

These three options are not a maturity contest. They are structures with distinct trade-offs.

| Criterion | Modular monolith | Service-oriented architecture | Microservices |
|---|---|---|---|
| Deployment | One or few deployables | Several coarse-grained services | Many fine-grained capability services |
| Module boundaries | Internal, enforceable | Between services | Between independent services |
| Network overhead | Low internally | Present | Present, often higher |
| Transactions | Easy inside one DB boundary | Distributed per service | Distributed per service |
| Scaling | Usually per deployable | Per service | Per service |
| Operational complexity | Lower | Medium | Higher |
| Release independence | Per module/deployable | Partial | Potentially high with good contracts |
| Team ownership | One or few teams | Per subsystem | Per capability/domain |
| Fits best when | Domain evolving / distribution unnecessary | Few distinct subsystems | Multiple capabilities needing true independence |

A modular monolith with strict module boundaries, architecture tests, and clear data ownership can be a major step up from a cluster of contractless microservices.

### 8.1. There is no final architecture

Products, organizations, and workloads evolve. A modular monolith can split into services as needs emerge; an over-fragmented system can consolidate pieces. Treat architecture as adaptable rather than an irreversible one-time choice.

## 9. Evaluating Architecture with Change Scenarios

A practical test is taking recent changes and asking how many boundaries they crossed.

Example change: "add a delivery status to orders":

- Which teams must edit code?
- How many repositories?
- How many contracts?
- How many database schemas?
- How many consumers?
- Are simultaneous deploys required?
- How many approvals are needed?
- How many days are spent waiting?
- Can each part roll back alone?
- Can outcomes be measured after rollout?

If routine changes routinely touch 8 services and 5 teams, boundaries likely misalign with domains or contracts lack stability.

Not every cross-service change is bad. A new capability spanning Order, Payment, and Inventory legitimately needs coordination. What you want to shrink is the boundary count touched by internal changes that ought to belong to one owner.

## 10. Metrics for Measuring Evolvability

Delivery metrics illuminate how the work system performs:

| Metric | Meaning | Question to ask |
|---|---|---|
| Lead time for change | Time from start to production | Which step causes waiting? |
| Deployment frequency | Release cadence | Are deploys delivering value or just fragmented? |
| Change failure rate | Share of changes causing incidents/rollbacks | Are guardrails sufficient? |
| Time to restore service | Recovery duration after incidents | Are rollbacks and mitigations easy? |
| Coordinated release rate | Share of changes needing multi-service deploys | Do contracts lack compatibility? |
| Handoff count | Number of ownership transfers | Can teams self-serve? |
| Wait time | Time waiting on reviews/approvals/dependencies | Where are the bottlenecks? |
| Rework rate | Work redone due to missing info/contracts | Are discovery and testing broken? |
| Time to identify owner | Time to find the right responder | Is ownership metadata accurate? |

Metrics like lead time, deployment frequency, change failure rate, and time to restore form the DORA metrics. Track trends per team/service alongside product outcomes; never use them to rank individuals or mechanically compare systems carrying different risks.

### 10.1. Breaking down lead time

Suppose a feature takes 12 days:

~~~text
Design and code                 3 days
Waiting on contract review      2 days
Waiting on consumer team        3 days
Waiting on platform provisioning 2 days
Canary and observation          1 day
Post-feedback adjustment        1 day
Total                          12 days
~~~

Shaving coding from 3 days to 2 saves just 1 day overall. Attack wait times via contract tests, self-service, and release compatibility.

### 10.2. Deployment frequency is not an isolated goal

Higher deploy frequency shrinks batch sizes and feedback loops. Yet deploying more often without user outcomes—or while spiking incident rates—is no improvement.

Ask:

- Does the change deliver value or lower risk?
- Can it deploy small and roll back cleanly?
- Do SLOs stay steady?
- Are outcomes measurable?
- Does it add unnecessary operational overhead?

## 11. Metrics for Measuring Product Value

Tie architectural work to concrete outcomes:

- User task completion rate.
- Workflow completion duration.
- First-attempt operation success rate.
- Error volume reaching support.
- Share of transactions needing reconciliation.
- Data accuracy and invariant violation counts.
- Customer satisfaction or feedback.
- Cost per unit of completed value.

For instance, instead of reporting "split Payment into 3 services," report:

- Payment timeout rate dropped.
- Duplicate charges stayed at zero.
- Time to launch new provider integrations fell.
- Payment adapter rollbacks no longer require deploying Order.
- Cost per successful payment stayed within budget.

If no outcome improves, question whether extracting services actually solved the problem.

## 12. Reliability and Correctness Metrics

Availability alone does not define quality. An API can return HTTP 200 while booking wrong prices or double-charging.

Measure across layers:

| Layer | Example |
|---|---|
| Availability | Valid requests served |
| Latency | User journey p50/p95/p99 |
| Correctness | Accurate business outcomes, zero duplicates |
| Freshness | Read models updated within thresholds |
| Durability | Confirmed transactions never lost |
| Consistency | Related states obey invariants |
| Security | Zero unauthorized access or secret leaks |
| Recoverability | Tested backups/restores and failovers |

For Payment, correctness often outweighs fractions of a percent in availability. For Search, a few seconds of index lag is acceptable; for inventory reservations, overselling may be unacceptable. Align SLOs and guardrails to each domain.

## 13. Architectural Lifecycle Costs

Every new service introduces recurring costs:

- Repository, build, and dependency management.
- Pipelines, artifacts, and deployment configs.
- Runtimes, networking, DNS, and certificates.
- Logs, metrics, traces, alerts, and dashboards.
- Secrets, IAM, and vulnerability patching.
- Backups, recovery, and disaster recovery.
- On-call, runbooks, and incident routing.
- API/event versioning and compatibility.
- Capacity, scaling, and cost attribution.
- Onboarding and cognitive load.

Conceptual model:

~~~text
Total lifecycle cost =
  feature delivery cost
  + runtime/platform cost
  + coordination cost
  + reliability and incident cost
  + security/compliance cost
  + migration and compatibility cost
  + cognitive load
~~~

Extracting a service can lower code coupling while raising network, observability, and on-call costs. Compare total lifecycle costs, not merely initial build effort.

### 13.1. Cost per outcome

Useful metrics include cost per completed order or cost per successful payment. Account for every cost driver:

- Compute, databases, and storage.
- Brokers and networking.
- Observability.
- Support and on-call.
- Provider fees.
- Incidents and recovery.
- Engineering maintenance time.

Never cut costs by stripping redundancy or observability until SLOs break. Lower cloud bills paired with higher user harm is not optimization.

## 14. Architecture Decision Records Should Start from the Problem

An ADR should never merely state "we are moving to microservices." Capture:

~~~markdown
# ADR: Extracting Inventory from Commerce Application

## Context
- Stock reservation needs different scaling than checkout.
- Allocation changes are mostly driven by the Inventory team.
- Currently, Inventory changes force deploying the entire application.

## Problem
- High lead time for Inventory changes.
- An indexing bug degraded the checkout API.

## Options
- Keep as a module inside the modular monolith.
- Split deployment while sharing the database.
- Extract Inventory Service with separate data ownership.

## Decision
- Chosen option...
- Scope and rationale...

## Consequences
- New contracts, consistency, SLOs, costs, and on-call.
- Migration/rollback strategy.
- 90-day validation criteria.
~~~

ADRs separate goals from solutions and let the organization revisit choices when initial assumptions change.

## 15. Treating Architecture Changes as Testable Hypotheses

Frame a service extraction as a hypothesis:

> Extracting Inventory into a capability with its own owner and data boundary will let the Inventory team ship reservation changes independently, cutting lead time from 10 days to 4 days without increasing oversells, incidents, or exceeding cost guardrails.

From this hypothesis, specify:

- Current baseline.
- Scope and impacted consumers.
- Delivery metrics.
- Correctness/reliability metrics.
- Cost guardrails.
- Evaluation window.
- Rollback or stop conditions.
- Accountable owner.

If lead time fails to drop after the trial because Checkout and Order still deploy in lockstep, either the contract boundary is wrong or the split failed to deliver value.

## 16. Experiments and Canaries for Architectural Changes

Architectural shifts cannot always be A/B tested like UI tweaks, yet they can roll out in phases:

~~~text
Phase 0: Shadow/read-only validation
Phase 1: Internal users / synthetic traffic
Phase 2: Small cohort or single region
Phase 3: Expand traffic as guardrails pass
Phase 4: Full adoption
Phase 5: Remove legacy path after migration window
~~~

Monitor:

- User outcomes.
- Errors and latency.
- Data divergence.
- Queue lag.
- Cost and capacity.
- Rollback reliability.
- Dependency errors.
- Team coordination overhead.

Every canary needs stop conditions. If payment duplicates rise even while conversion improves, halt immediately. Never wait out an experiment window once a critical guardrail trips.

## 17. Feature Flags and Evolvable Architecture

Feature flags let teams swap implementations per cohort without redeploying, though flags accumulate debt too:

- Clear owner and purpose.
- Safe defaults.
- Auditing and change controls.
- Behavior when the flag service is unavailable.
- Review and expiration dates.
- Cleanup once migration completes.
- Never use feature flags as authorization/security controls.

Routing from `LegacyOrderAdapter` to `OrderService`:

~~~text
Order request
    |
    v
Feature routing
    +-- cohort A --> Legacy path
    +-- cohort B --> New Order Service
~~~

Ensure a single request never writes to both paths unexpectedly. If running shadow comparisons, keep the secondary path read-only or side-effect-free.

## 18. When a Modular Monolith Delivers More Value

A modular monolith fits well when:

- One team or a few closely aligned teams own the domain.
- Domain boundaries are still stabilizing.
- Many operations need shared internal transactions.
- Modules share scaling profiles and release cadences.
- The organization lacks operational capacity for many services.
- Teams burn excessive time managing pipelines and dependencies.
- Benefits of independent deployment remain unproven.

Module layout:

~~~text
commerce-app
  catalog/
    api/
    application/
    domain/
    infrastructure/
  order/
    api/
    application/
    domain/
    infrastructure/
  payment/
    api/
    application/
    domain/
    infrastructure/
~~~

Enforce dependency rules via Java modules, Gradle modules, or ArchUnit. Each module exposes clear internal APIs and never touches another module's repositories or private entities.

### 18.1. A modular monolith is not "throwing everything into one pile"

If every module writes to shared tables, imports internal classes freely, and forms circular dependencies, a monolith remains hard to change. Enforce module boundaries, data ownership, and internal contracts. You can keep one deployable while still organizing cleanly by capability.

## 19. When Microservices Deliver More Value

Extracting a service makes sense when:

- A capability needs substantially independent scaling.
- A team must release frequently without waiting on other domains.
- Dedicated security/compliance boundaries exist.
- Failure isolation sharply shrinks blast radius.
- Workloads or runtimes differ markedly.
- Data and invariants can be owned independently.
- Contracts are stable and consumers upgrade independently.
- The organization has CI/CD, observability, on-call, and recovery maturity.

Extracting Inventory because concurrency and allocation diverge from Checkout is a solid reason; extracting it merely because Inventory has its own table is not.

### 19.1. Accept added costs deliberately

Extracting a service requires adding:

- Network timeouts and deadlines.
- Retries and idempotency.
- Authentication and authorization.
- API/event versioning.
- Data consistency and reconciliation.
- SLOs and dependency budgets.
- Deployment, rollback, and migration workflows.
- Dashboards, alerts, runbooks, and on-call.
- Backups/restores and incident response.

If the team is unprepared for these obligations, splitting runtimes lowers reliability.

## 20. Anti-Pattern: Splitting Services to Pretty Up Diagrams

Signs:

- Proposals justify changes solely as "following microservices best practices."
- No concrete product or operational problem is stated.
- No baseline for lead time, SLOs, or cost.
- No new owner or on-call assignment.
- No clear data ownership or contracts.
- Only repositories and deployment units changed.
- Services still release simultaneously.
- No post-rollout evaluation criteria exist.

Fix: write the problem statement, hypothesis, baseline, trade-offs, owner, and success metrics upfront. If no clear outcome exists, hold off on changing the architecture.

## 21. Anti-Pattern: Gaming Deployment Frequency by Artificial Splitting

An organization can inflate deploy counts by splitting one change across multiple services without improving user outcomes. Metrics look prettier while:

- Pipeline counts climb.
- Rollouts and alert noise increase.
- Coordination costs climb.
- Rollbacks grow brittle.
- Consumer version skew widens.

Read deployment frequency alongside lead time, change failure rate, restore time, user outcomes, and costs. High frequency only matters when changes are small, safe, and backed by fast feedback.

## 22. Anti-Pattern: Cutting Lead Time by Skipping Reviews

When reviews slow delivery, skipping all reviews is the wrong reaction. Distinguish:

- High-value reviews: security, data loss, breaking contracts, financial correctness.
- Automatable checks: formatting, static analysis, schema compatibility, policy checks.
- Delays from missing owners: fix with clear catalogs and escalation.
- Delays from excessive sign-offs: delegate authority inside clear guardrails.

Aim to **eliminate wait waste while keeping essential controls**, never trading correctness for raw speed.

## 23. Anti-Pattern: Splitting Databases Without Splitting Ownership

Giving every service its own database box on a diagram while services still read/write each other's schemas creates zero data independence. Require:

- Clear logical owners.
- Write authority limited to the owner.
- Consumers using APIs, events, or read models.
- Contract-governed migrations.
- Reconciliation for replicated data.
- Clear backup and retention accountability.

Database-per-service is an ownership and coupling rule, not a quota of physical database servers.

## 24. Anti-Pattern: Platformizing Everything

Platforms provide runtimes, CI/CD, observability, secrets, and policy engines. Putting business rules into shared platform libraries turns the platform into a bottleneck and blurs domain ownership.

For instance, discount policies, refund eligibility, and inventory allocation do not belong inside a common starter simply because several services need them. Platforms provide mechanisms; domain teams own policies and semantics.

## 25. Anti-Pattern: Measuring Only Infrastructure Signals

CPU, memory, pod counts, request counts, and deploy counts are technical signals. They never prove the product is working well.

Connect signals end-to-end:

~~~text
Infrastructure signals
  CPU, memory, queues, DB, network
             |
             v
Service behavior
  errors, latency, saturation
             |
             v
User journey
  success, correctness, completion time
             |
             v
Product/business outcome
  conversion, retention, support, cost/value
~~~

A healthy cluster showing wrong payment statuses is still a failure. Fast API latency while users call support to confirm orders is still a product defect.

## 26. Product Teams and Architecture Decide Together

Architecture is not solely the domain of a platform group or architect. Product, domain owners, engineering, and reliability should co-determine:

- Which user problem to solve.
- Which behaviors must change.
- Acceptable risk levels.
- Data correctness and compliance constraints.
- Release and rollout strategies.
- Outcomes and guardrails to track.
- Long-term operational costs.
- Which assumptions are testable.

Product need not dictate database engines or broker partitions; engineering should not drop a payment confirmation step without understanding conversion and fraud impact. Let the right owners decide the right concerns.

## 27. Team Topology Directly Shapes Evolvability

When one change crosses many teams because each owns a technical layer, lead time climbs. Organizing around stream-aligned/domain teams keeps ownership close to user value streams.

Example:

- Checkout Team owns orchestration and the user journey.
- Payment Team owns the payment lifecycle and ledger.
- Inventory Team owns reservations and stock.
- Platform Team supplies runtimes, deployments, observability, and self-service.
- SRE/Security contribute specialized expertise and guardrails.

You do not need a 1:1 ratio of teams to services. One team can own multiple related services as long as cognitive load and on-call stay sustainable. Aim to reduce mandatory handoffs, not maximize team count.

## 28. Ownership Must Pair with Authority and Tooling

A team cannot own lead time or reliability unless it can:

- Inspect logs, traces, metrics, and deploy histories.
- Deploy and roll back within policy.
- Manage domain schema migrations.
- Tune timeouts, feature flags, and rate limits within guardrails.
- Verify backups/restores and data correctness.
- Receive alerts and escalations.
- View costs and capacity.
- Evolve its service contracts.

If every routine change requires a central ticket, splitting services brings no autonomy. Platforms should provide self-service and guardrails so owners act safely.

## 29. DORA Metrics: Signals, Not Leaderboards

Four commonly tracked metrics:

- **Deployment frequency:** how often changes ship to production.
- **Lead time for changes:** time from commit/work start to production under a chosen definition.
- **Change failure rate:** share of deploys causing degradation needing remediation or rollback.
- **Time to restore service:** time to recover after change-induced or operational incidents.

Align definitions, scopes, and data sources before comparing. A team deploying hundreds of minor config tweaks is not automatically better than a team deploying less often for a high-stakes batch system.

Never use these metrics to pressure individuals into inflating deploy counts or hiding incidents. Use them to locate bottlenecks in the delivery system and test whether architectural changes improve delivery and reliability.

## 30. Error Budgets and Investment Trade-Offs

SLOs and error budgets help product and engineering balance feature work against reliability investments.

Suppose an API has a 99.9% SLO over 30 days. If the budget burns too fast, teams can:

- Pause risky rollouts.
- Prioritize fixing recurring errors.
- Add capacity or fix dependency behavior.
- Tighten retry/timeout semantics.
- Improve observability and recovery paths.
- Accept controlled degraded modes.

Never spend an error budget on severe correctness bugs like double-charging or data loss by arguing "it is within 0.1%." Critical invariants demand hard guardrails and dedicated controls.

## 31. Measuring Coordination Cost of a Change

A lightweight change log template:

~~~markdown
# Change Coordination Record

## Change
- Capability:
- User outcome:
- Owner team:

## Scope
- Services/repositories:
- Data schemas:
- API/event contracts:
- Teams required:
- Teams consulted/informed:

## Timing
- Start:
- Code complete:
- Review complete:
- Dependency ready:
- Production:
- Total wait time:
- Total execution time:

## Release
- Coordinated deploys:
- Compatibility checks:
- Rollback plan:

## Outcome
- User metric:
- Reliability guardrails:
- Cost:
- Follow-up:
~~~

Use this data to spot changes stuck waiting repeatedly. Avoid manual forms for every ticket when delivery tooling already tracks timestamps; reserve templates for cross-team changes.

## 32. Architecture Fitness Functions

A fitness function is an automated or periodic check verifying that an architectural property holds.

Examples:

- No service directly queries another domain's schema.
- Every production service has an owner, SLO, dashboard, and runbook.
- Breaking API changes require compatibility reports.
- Every deployable can roll back within target time.
- Zero circular dependencies across domain modules.
- New services declare data classification and backup policies.
- Critical user journeys have synthetic checks.
- Consumers handle duplicate events per contract.
- Platform templates enforce support windows and version pinning.

Fitness functions need not all be unit tests. They can be policy gates, dashboards, periodic reviews, or game days. What matters is checking a property tied to outcomes.

## 33. Evolutionary Architecture: Changing Step by Step

Never redesign the entire system in one sweep. An evolutionary path:

1. Inventory capabilities, services, data, and current owners.
2. Identify user journeys and evidence-backed pain points.
3. Pick one high-impact boundary.
4. Write a hypothesis and baseline.
5. Design contracts and data ownership.
6. Trial the change in a narrow scope.
7. Canary or roll out to a cohort.
8. Measure outcomes, reliability, and coordination cost.
9. Adjust or roll back if guardrails fail.
10. Expand once evidence holds.
11. Retire legacy paths after migration windows.
12. Update catalogs, runbooks, and ADRs.

This limits big-bang migration risk and helps the organization learn from each step.

## 34. Refactoring When You Already Have Too Many Tiny Services

Suppose a checkout flow traverses 18 services, mostly wrapping single tables, forcing frequent cross-team coordination.

Approach:

**Step 1 — Categorize services.** Identify capabilities, data owners, consumers, workloads, SLOs, and change frequencies.

**Step 2 — Find co-changing clusters.** Use commit/deploy histories and change scenarios to spot services always edited and deployed together.

**Step 3 — Identify invariants and transactions.** Which tables must mutate atomically? Which state transitions belong to one domain?

**Step 4 — Pick target boundaries.** Consolidate CRUD services into domain-aligned modules or services.

**Step 5 — Design contracts and ownership.** Block direct writes, publish APIs/events, and draft migration plans.

**Step 6 — Shift traffic incrementally.** Use controlled strangler routing or adapters.

**Step 7 — Reconcile data.** Verify records, totals, status transitions, and business invariants.

**Step 8 — Consolidate operations.** Update deployments, dashboards, alerts, on-call, and cost allocation.

**Step 9 — Retire legacy services.** Only after zero consumers remain and recovery/rollback is proven.

Never preserve a service solely because months went into building it. Sunk cost does not justify keeping a boundary that creates continuous overhead.

## 35. Refactoring a Monolith When True Independence Is Needed

When part of a monolith genuinely needs independent scaling or release cadence:

1. Establish module boundaries inside the monolith first.
2. Move domain models and persistence ownership into the module.
3. Replace direct accesses with internal interfaces/contracts.
4. Add tests for invariants and module dependencies.
5. Measure workloads and release constraints.
6. Extract only the piece with clear gains.
7. Define API/event contracts.
8. Separate database ownership and migrations.
9. Deploy the new service alongside via the strangler pattern.
10. Canary and compare behavior.
11. Cut over writes and traffic.
12. Remove the legacy module when safe.

Do not extract every module simply because packages exist. Parts can remain inside the monolith long term whenever that is economically and operationally sound.

## 36. Using the Strangler Pattern Under Control

~~~text
                 API Gateway / Router
                         |
                 Routing decision
                   /          \
                  v            v
            Legacy module   New service
                  |             |
                  +---- data ---+
                    migration
~~~

Conditions:

- One authoritative write source per phase.
- Consistent routing by key or cohort.
- No ad-hoc dual writes.
- Idempotency, outboxes, and reconciliation where sync is needed.
- Telemetry comparing outcomes.
- Stop conditions and rollbacks.
- Sunset dates for legacy paths.

A feature flag alone does not prevent data divergence. Whenever two paths accept writes, consistency must be engineered explicitly.

## 37. When Not to Add Another Service

Do not extract a service simply because:

- A new database table appeared.
- A class grew long or gained methods.
- Someone wants a different framework for a small function.
- Diagrams look richer with more boxes.
- A team wants another repository to signal ownership.
- A function is reused in several places before semantics are clear.
- An endpoint has minimal code.
- "Microservices are best practice" without an actual pain point.

Consider keeping an internal module, creating a small technical library, or extending an existing domain API. When no independent operational boundary is needed, adding a service costs more than it returns.

## 38. When Splitting Makes Sense Even with Many Existing Services

Equally, never use "we already have too many services" to block valid changes. Extracting a capability can be right when:

- A domain needs a separate security boundary.
- Workloads have starkly different throughput or latency profiles.
- A subsystem needs independent scaling.
- A team needs frequent independent releases.
- Failure isolation adds high value.
- Clear data owners and contracts are achievable.
- The team has operational capacity to run it.

Decisions must rest on outcomes and trade-offs, never on hitting an arbitrary low or high service count.

## 39. Case Study: Extracting Inventory for Business Needs

**Context:** Inventory logic lives inside the Commerce Application. Flash sales spike stock-reservation contention; deploying catalog updates frequently disrupts checkout.

**Hypothesis:** Extracting Inventory with its own owner and storage boundary will improve reservation throughput and shrink blast radius without increasing oversells.

**Key decisions:**

- Inventory Team owns stock, allocation, and reservations.
- Order/Checkout calls `ReserveInventory` with an idempotency key.
- Reservations have explicit states and expiries.
- `Reserved`/`Released` events are versioned.
- Order never writes directly to inventory tables.
- Platform supports runtimes, brokers, databases, and observability.
- SLOs track reservation success/latency and oversell guardrails.

**Post-rollout measurements:**

- p95 reservation latency.
- Reservation conflict rate.
- Oversell incidents.
- Checkout completion.
- Lead time for Inventory changes.
- Deployment independence.
- Cost per reservation.
- Time to recover when Inventory degrades.

If throughput rises yet checkout completion drops due to network timeouts, adjust contracts, timeouts, and fallbacks. Never declare victory solely because the new service handles higher raw QPS.

## 40. Case Study: Keeping Pricing in a Modular Monolith

**Context:** Pricing and Checkout belong to the same small team. Rules change daily, many steps share transactions with cart snapshots, traffic is moderate, and no independent scaling is required.

Keeping Pricing as a module inside the same deployable makes sense, provided:

- The module keeps its own domain model and internal API.
- Checkout never queries Pricing's private tables directly.
- Internal contracts have tests.
- Rule versions and quote snapshots are explicit.
- It remains extractable later if requirements shift.
- No network hop is introduced just to call an internal function.

This is not "outdated." It preserves evolvability while minimizing operational overhead for the current context.

## 41. Case Study: Fewer Services, Higher Evolvability

A company runs 30 services, 10 of which are thin CRUD wrappers. After analysis, they consolidate into three domain services and a modular monolith for remaining capabilities.

Evaluate success not as "shrunk from 30 to 12," but by:

- Time from code complete to production dropped.
- Order changes no longer require 5 synchronized releases.
- Order header/item atomicity is preserved cleanly.
- Owners and on-call are clear.
- Network calls fell.
- User journey SLOs held or improved.
- Runtime savings were kept or reinvested in reliability.
- Rollbacks and recovery became easier to control.

If reducing service count creates one bloated deployable where every change queues behind others, the goal was missed. Count is merely one data point among many.

## 42. Case Study: More Services, Smaller Blast Radius

A Payment capability needs isolated credentials, compliance boundaries, and distinct scaling. The organization extracts Payment from Commerce Application even though service count rises.

Measure success by:

- Payment credentials and data access have dedicated owners and permissions.
- Checkout cannot read or write the Payment ledger.
- Payment has independent SLOs and on-call.
- Payment provider integrations roll out and roll back independently.
- Unknown outcomes and reconciliation work cleanly.
- Payment incidents do not expose or destabilize Order's database.
- Added operational cost stays within accepted thresholds.

Raising service count here delivers concrete value. The lesson: optimize neither upward nor downward by count—optimize for achieving real goals.

## 43. Product Discovery and Architecture Learn Together

Architectural choices rest on assumptions about load, user behavior, and boundaries. Product discovery validates those assumptions:

- Watch user journeys and drop-off points.
- Interview users and support teams.
- Trial new flows with small cohorts.
- Measure latency and correctness in real traffic.
- Inspect actual workloads and access patterns.
- Analyze support tickets and manual workarounds.
- Update domain models as new insights emerge.

When product needs shift, architectural boundaries can shift too. Never keep a service boundary purely because an ADR approved it years ago.

## 44. Governance and Guardrails Without Killing Autonomy

Shared guardrails protect the organization:

- Identity/IAM and least privilege.
- Encryption, secrets, and certificate management.
- Artifact provenance/signing and dependency scanning.
- Data classification, retention, and backups.
- API/event compatibility.
- SLOs, incident response, and auditing.
- Network policies and resource quotas.

Automate guardrails wherever possible. Domain teams still decide business behavior within their scope. Platforms should not approve every business change; product teams must not bypass security/compliance just to deploy faster.

## 45. Organizing Architectural Roadmaps by Outcome

Tie architectural initiatives to measurable goals:

| Goal | Architectural initiative | Outcome metric |
|---|---|---|
| Low checkout completion from dependency latency | Trim critical-path calls, improve timeouts/fallbacks | Completion rate, p95 latency |
| Order changes wait days on consumers | Additive contracts, consumer compatibility | Lead time, coordinated releases |
| Incidents waste time finding owners | Service catalog, on-call routing, trace context | Time to identify owner |
| Payment duplicate risk | Idempotency ledger, reconciliation | Duplicate charge count |
| Frequent database migration failures | Expand-contract, migration tests | Change failure rate |
| High platform ticket backlog | Self-service provisioning | Provisioning time, manual handoffs |
| Rising cost per order | Capacity/caching/architecture review | Cost per completed order |

Roadmaps need owners, effort estimates, dependencies, risks, and review dates. Never list "split 10 services" without tying it to a real problem and outcome.

## 46. An Architectural Decision Process

Before altering boundaries:

1. Describe the concrete product or operational problem.
2. Define target user outcomes and guardrails.
3. Gather current baselines.
4. List options: keep as-is, refactor modules, consolidate, extract a service, adopt platform capabilities.
5. Estimate lifecycle costs and coordination costs.
6. Identify domain/data owners and contracts.
7. Assess failure modes, security, and recovery.
8. Pick the smallest experiment capable of testing the hypothesis.
9. Set stop conditions and rollback paths.
10. Measure post-rollout.
11. Record an ADR and update the service catalog.
12. Expand or reverse based on evidence.

Not every change needs heavy ceremony. Small refactors need only code review; changing database or payment boundaries warrants ADRs, migration rehearsals, and cross-team reviews.

## 47. Practice Exercises

### Exercise A — Evaluating a service-count KPI

Leadership asks to raise microservice count from 25 to 60 in one quarter. Write a problem statement, identify vanity-metric risks, and propose outcome and guardrail alternatives.

### Exercise B — Measuring evolvability

A feature takes 14 days: 3 days coding, 2 days review, 4 days waiting on consumers, 3 days waiting on a deploy window, and 2 days canarying. Compute execution vs. wait time, pinpoint bottlenecks, and propose ways to cut lead time without dropping controls.

### Exercise C — Modular monolith vs. microservices

A 7-person team owns Catalog, Pricing, and Cart. Modules change together and share transactions. Propose a current structure and define conditions that would justify extracting one capability later.

### Exercise D — Extracting Inventory

Inventory needs independent scaling for flash sales. Design ownership, APIs, data boundaries, idempotency, reservation expiry, SLOs, and migration. State outcomes and guardrails for evaluating success.

### Exercise E — Measuring Payment extraction value

Payment was split out of a monolith, yet duplicate charges did not drop and lead time stayed flat. Identify flawed hypotheses, lingering dependencies, and next steps.

### Exercise F — DORA metrics

A team triples deployment frequency while doubling its change failure rate. Propose how to interpret these metrics alongside SLOs and user outcomes; list actions to avoid.

### Exercise G — Cost per outcome

A new architecture raises compute costs 20% while lifting checkout completion 8% and cutting support tickets 30%. Propose how to evaluate economics, guardrails, and missing data.

### Exercise H — Architecture fitness functions

Design five automated checks guarding data ownership, API compatibility, service ownership, SLO instrumentation, and rollback readiness.

### Exercise I — Strangler migration

A legacy order module needs gradual extraction. Design cohort rollouts, authoritative write paths, reconciliation, rollbacks, and criteria to delete the legacy path.

### Exercise J — Reviewing a proposal

A proposal states "every database table will become a microservice to scale better." List the questions on workloads, domains, ownership, transactions, contracts, SLOs, costs, and evidence to ask before deciding.

### Exercise K — Product experiment

A team wants to shorten checkout by removing a confirmation step. Design the experiment, North Star metric, correctness/security guardrails, rollout, and stop conditions.

### Exercise L — Consolidating services

Ten small services always deploy together. Analyze whether to merge them into a modular monolith or a larger domain service, and which metrics prove the move paid off.

## 48. Checklist: What Is the Architecture Optimizing For?

- [ ] Architectural goals begin with an evidence-backed product or operational problem.
- [ ] Measurable outcomes and guardrails exist before changing anything.
- [ ] Service count is never used as a standalone success KPI.
- [ ] Bounded contexts and data owners are identified.
- [ ] Every new service has a rationale in ownership, scaling, security, release, or failure isolation.
- [ ] Contracts and compatibility permit independent change where appropriate.
- [ ] Teams hold authority, telemetry, deployment, and rollback capabilities.
- [ ] SLOs measure availability, latency, and correctness per domain.
- [ ] Product outcomes link back to service behavior.
- [ ] Costs account for runtime, coordination, on-call, and maintenance.
- [ ] Modular monoliths are treated as a legitimate option.
- [ ] Baselines cover lead time, wait time, and coordinated releases.
- [ ] Rollouts have canaries, stop conditions, and rollbacks.
- [ ] Migrations include data reconciliation and one authoritative write source.
- [ ] ADRs record assumptions, options, and consequences.
- [ ] Fitness functions protect boundaries.
- [ ] Post-rollout reviews rely on real data.
- [ ] Boundaries can merge or split again as assumptions evolve.
- [ ] Delivery metrics never incentivize hiding bugs or fake deploys.
- [ ] Architecture helps teams learn faster and serve users better.

## 49. Conclusion

Microservice count is a deployment characteristic, not a product goal. Having many services delivers value only when boundaries let the organization change independently, protect data, contain failures, and ship capabilities to users faster. If every change still requires multiple teams, synchronized releases, and manual operational steps, increasing service count merely expands complexity.

Evaluate architecture by **safe evolvability, user outcomes, reliability, lifecycle cost, and learning speed**. Use bounded contexts to define ownership, contracts to cut coupling, platforms to cut toil, SLOs to protect reliability, and experiments to verify value. Modular monoliths, service-oriented architecture, and microservices each have a place; the best choice is the one that fits current needs while leaving an evolutionary path as needs change.

A service split succeeds not because a diagram gained another box. It succeeds when users receive better value, teams change what they own with less waiting, the system preserves correctness and reliability, and total operational costs remain sustainable for the organization.
